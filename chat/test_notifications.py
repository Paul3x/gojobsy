from datetime import timedelta

import pytest
from django.core import mail
from django.core.mail import EmailMultiAlternatives
from django.core.management import call_command
from django.urls import reverse
from django.utils import timezone

from accounts.models import AppUser
from chat.models import Interaction, Message
from chat.notifications import FIRST_DELAY, message_received, send_due_notifications, unsubscribe_token

pytestmark = pytest.mark.django_db


@pytest.fixture
def bob(other_user):
    other_user.email_verified = True
    other_user.last_login = timezone.now()
    other_user.save()
    return other_user


@pytest.fixture
def chat(user, bob):
    conversation = Interaction.objects.create(pair_key=f'{user.pk}-{bob.pk}')
    conversation.participants.set([user, bob])
    return conversation


def message_bob(conversation, sender, bob, now):
    """A message to Bob at time `now`, as the chat view records it."""
    message = Message.objects.create(conversation=conversation, sender=sender, text='Private details')
    message.mark_as_unread(bob)
    message_received([bob.pk], now)


def fresh(user):
    return AppUser.objects.get(pk=user.pk)


def test_sending_a_message_schedules_an_email_15_minutes_later(alice_client, chat, bob):
    before = timezone.now()
    alice_client.post(reverse('chat:conversation', kwargs={'conversation_id': chat.id}), {'message': 'Hi Bob'})

    due = fresh(bob).notification_due
    assert before + FIRST_DELAY <= due <= timezone.now() + FIRST_DELAY
    assert fresh(bob).last_notified is None


def test_email_is_sent_once_when_due(chat, user, bob):
    now = timezone.now()
    message_bob(chat, user, bob, now)

    assert send_due_notifications(now + timedelta(minutes=14)) == (0, 0)
    assert send_due_notifications(now + FIRST_DELAY) == (1, 0)
    assert send_due_notifications(now + timedelta(minutes=30)) == (0, 0)

    [email] = mail.outbox
    assert email.to == [bob.email]
    assert '1 unread message' in email.subject
    assert 'Private details' not in email.body and 'Private details' not in email.alternatives[0][0]  # no message text in email
    assert reverse('chat:conversations') in email.body
    assert email.extra_headers['List-Unsubscribe'].startswith('<http')


def test_more_messages_do_not_push_the_email_back(chat, user, bob):
    now = timezone.now()
    message_bob(chat, user, bob, now)
    message_bob(chat, user, bob, now + timedelta(minutes=10))

    assert fresh(bob).notification_due == now + FIRST_DELAY


@pytest.mark.parametrize('view', ['conversations', 'conversation'])
def test_opening_the_inbox_cancels_the_email(client, chat, user, bob, view):
    now = timezone.now()
    message_bob(chat, user, bob, now)

    client.force_login(bob)
    kwargs = {'conversation_id': chat.id} if view == 'conversation' else {}
    client.get(reverse(f'chat:{view}', kwargs=kwargs))

    assert fresh(bob).notification_due is None
    assert send_due_notifications(now + FIRST_DELAY) == (0, 0)


def test_reminder_at_most_daily_while_messages_keep_coming(chat, user, bob):
    now = timezone.now()
    message_bob(chat, user, bob, now)
    send_due_notifications(now + FIRST_DELAY)

    message_bob(chat, user, bob, now + timedelta(hours=12))
    assert send_due_notifications(now + timedelta(hours=12, minutes=15)) == (0, 0)

    later = now + timedelta(days=1, hours=1)
    message_bob(chat, user, bob, later)
    assert send_due_notifications(later + FIRST_DELAY) == (1, 0)
    assert len(mail.outbox) == 2


def test_no_reminder_without_new_messages(chat, user, bob):
    now = timezone.now()
    message_bob(chat, user, bob, now)
    send_due_notifications(now + FIRST_DELAY)

    assert send_due_notifications(now + timedelta(days=3)) == (0, 0)


def test_reminder_only_weekly_once_away_a_week(chat, user, bob):
    now = timezone.now()
    AppUser.objects.filter(pk=bob.pk).update(last_login=now - timedelta(days=10))
    message_bob(chat, user, bob, now)
    send_due_notifications(now + FIRST_DELAY)

    message_bob(chat, user, bob, now + timedelta(days=2))
    assert send_due_notifications(now + timedelta(days=2, minutes=15)) == (0, 0)

    message_bob(chat, user, bob, now + timedelta(days=8))
    assert send_due_notifications(now + timedelta(days=8, minutes=15)) == (1, 0)


@pytest.mark.parametrize('field, value', [('receive_notifications', False), ('email_verified', False),
                                          ('is_active', False)])
def test_no_email_when_opted_out_unverified_or_inactive(chat, user, bob, field, value):
    AppUser.objects.filter(pk=bob.pk).update(**{field: value})
    now = timezone.now()
    message_bob(chat, user, bob, now)

    assert send_due_notifications(now + FIRST_DELAY) == (0, 0)


def test_no_email_once_messages_are_read(chat, user, bob):
    now = timezone.now()
    message_bob(chat, user, bob, now)
    Message.objects.get().mark_as_read(bob)

    assert send_due_notifications(now + FIRST_DELAY) == (0, 0)


def test_failed_send_is_retried_next_run(chat, user, bob, monkeypatch):
    now = timezone.now()
    message_bob(chat, user, bob, now)

    real_send = EmailMultiAlternatives.send
    monkeypatch.setattr(EmailMultiAlternatives, 'send', lambda self: (_ for _ in ()).throw(OSError('SES down')))
    assert send_due_notifications(now + FIRST_DELAY) == (0, 1)

    monkeypatch.setattr(EmailMultiAlternatives, 'send', real_send)
    assert send_due_notifications(now + timedelta(minutes=30)) == (1, 0)


def test_command_sends_due_emails(chat, user, bob, capsys):
    message_bob(chat, user, bob, timezone.now() - FIRST_DELAY)

    call_command('notify_unread')

    assert '1 sent, 0 failed' in capsys.readouterr().out
    assert len(mail.outbox) == 1


def test_unsubscribe_asks_then_turns_emails_off(client, bob):
    url = reverse('accounts:unsubscribe', kwargs={'token': unsubscribe_token(bob)})

    assert client.get(url).status_code == 200
    assert fresh(bob).receive_notifications

    client.post(url)
    assert not fresh(bob).receive_notifications


def test_unsubscribe_rejects_a_bad_token(client, bob):
    url = reverse('accounts:unsubscribe', kwargs={'token': unsubscribe_token(bob) + 'x'})

    assert client.post(url).status_code == 404
    assert fresh(bob).receive_notifications
