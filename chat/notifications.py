"""Email people about unread messages.

A new message sets notification_due on each recipient; opening the inbox clears it.
The notify_unread command, run every 15 minutes, sends one email when it's due.
"""
import logging
from datetime import timedelta

from django.conf import settings
from django.core import signing
from django.core.mail import EmailMultiAlternatives
from django.db.models import F, Q
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils import timezone
from django.utils.html import strip_tags

from accounts.models import AppUser

logger = logging.getLogger(__name__)

FIRST_DELAY = timedelta(minutes=15)  # time to read the message before we email
DAY = timedelta(days=1)
WEEK = timedelta(weeks=1)
UNSUBSCRIBE_SALT = 'chat.unsubscribe'


def message_received(recipient_ids, now=None):
    now = now or timezone.now()
    recipients = AppUser.objects.filter(pk__in=recipient_ids)
    # Still unread since the last email: remind at most daily, or weekly once they've been away a week.
    # (Runs before the first-email update below, which would otherwise match these rows.)
    waiting = recipients.filter(notification_due__isnull=False, last_notified__isnull=False)
    waiting.filter(last_login__gt=now - WEEK, last_notified__lt=now - DAY).update(notification_due=now)
    waiting.exclude(last_login__gt=now - WEEK).filter(last_notified__lt=now - WEEK).update(notification_due=now)
    recipients.filter(notification_due__isnull=True).update(notification_due=now + FIRST_DELAY)


def inbox_visited(user):
    AppUser.objects.filter(pk=user.pk, notification_due__isnull=False).update(notification_due=None)


def unsubscribe_token(user):
    return signing.dumps(user.pk, salt=UNSUBSCRIBE_SALT)


def user_from_unsubscribe_token(token):
    try:
        pk = signing.loads(token, salt=UNSUBSCRIBE_SALT)
    except signing.BadSignature:
        return None
    return AppUser.objects.filter(pk=pk).first()


def users_to_notify(now):
    return (AppUser.objects
            .filter(notification_due__lte=now, receive_notifications=True, email_verified=True, is_active=True)
            .filter(Q(last_notified__isnull=True) | Q(last_notified__lt=F('notification_due')))
            .filter(unread_messages__isnull=False)
            .distinct())


def send_notification(user):
    unread = user.unread_messages.count()
    unsubscribe_link = settings.SITE_URL + reverse('accounts:unsubscribe', kwargs={'token': unsubscribe_token(user)})
    html = render_to_string('chat/email/unread_messages.html', {
        'user': user,
        'unread': unread,
        'inbox_link': settings.SITE_URL + reverse('chat:conversations'),
        'unsubscribe_link': unsubscribe_link,
    })
    email = EmailMultiAlternatives(
        f"You have {unread} unread message{'s' if unread != 1 else ''} on GoJobsy",
        strip_tags(html),
        None,  # From: DEFAULT_FROM_EMAIL
        [user.email],
        headers={'List-Unsubscribe': f'<{unsubscribe_link}>',
                 'List-Unsubscribe-Post': 'List-Unsubscribe=One-Click'},
    )
    email.attach_alternative(html, 'text/html')
    email.send()


def send_due_notifications(now=None):
    """Email everyone who is due; returns (sent, failed)."""
    now = now or timezone.now()
    sent = failed = 0
    for user in users_to_notify(now):
        try:
            send_notification(user)
        except Exception:  # SMTP or SES errors; try again next run
            logger.exception('Could not send unread-message email to user id=%s', user.pk)
            failed += 1
            continue
        AppUser.objects.filter(pk=user.pk).update(last_notified=now)
        sent += 1
    return sent, failed
