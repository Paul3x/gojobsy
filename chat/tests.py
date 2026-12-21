import pytest
from django.urls import reverse

from chat.models import Interaction, Message
from conftest import make_user

pytestmark = pytest.mark.django_db


def start_chat(client, username):
    return client.get(reverse('chat:message_user', kwargs={'username': username}))


def send(client, conversation, text):
    return client.post(reverse('chat:conversation', kwargs={'conversation_id': conversation.id}), {'message': text})


def test_message_user_creates_one_conversation_per_pair(client, user, other_user):
    client.force_login(user)
    start_chat(client, 'bob')
    start_chat(client, 'bob')

    client.force_login(other_user)
    start_chat(client, 'alice')

    conversation = Interaction.objects.get()
    assert set(conversation.participants.all()) == {user, other_user}


def test_cannot_message_yourself(alice_client):
    response = start_chat(alice_client, 'alice')

    assert response.url == reverse('chat:conversations')
    assert not Interaction.objects.exists()


def test_message_unknown_user(alice_client):
    assert start_chat(alice_client, 'nobody').status_code == 404


def test_send_message_marks_it_unread_for_the_other_user(alice_client, user, other_user):
    start_chat(alice_client, 'bob')
    conversation = Interaction.objects.get()

    response = send(alice_client, conversation, 'Hi Bob')

    assert response.status_code == 302
    message = Message.objects.get()
    assert message.sender == user
    assert list(message.unread_by.all()) == [other_user]
    assert Message.get_unread_count(other_user) == 1
    assert Message.get_unread_count(user) == 0


def test_empty_message_is_not_sent(alice_client, other_user):
    start_chat(alice_client, 'bob')

    send(alice_client, Interaction.objects.get(), '')

    assert not Message.objects.exists()


def test_opening_a_conversation_marks_messages_read(client, user, other_user):
    client.force_login(user)
    start_chat(client, 'bob')
    conversation = Interaction.objects.get()
    send(client, conversation, 'Hi Bob')

    client.force_login(other_user)
    response = client.get(reverse('chat:conversation', kwargs={'conversation_id': conversation.id}))

    assert response.status_code == 200
    assert [m['message'].text for m in response.context['chat_messages']] == ['Hi Bob']
    assert Message.get_unread_count(other_user) == 0


def test_chat_text_is_escaped_and_not_shown_as_an_alert(client, user, other_user):
    """Chat messages must not reach the page's flash-message alerts, which render unescaped."""
    client.force_login(user)
    start_chat(client, 'bob')
    conversation = Interaction.objects.get()
    send(client, conversation, '<img src=x onerror=alert(1)>')

    client.force_login(other_user)
    html = client.get(reverse('chat:conversation', kwargs={'conversation_id': conversation.id})).content.decode()

    assert '<img src=x onerror=alert(1)>' not in html
    assert '&lt;img src=x onerror=alert(1)&gt;' in html
    assert 'is_new_sender' not in html


def test_outsider_cannot_read_or_post_to_a_conversation(client, user, other_user):
    client.force_login(user)
    start_chat(client, 'bob')
    conversation = Interaction.objects.get()
    send(client, conversation, 'Private')

    client.force_login(make_user('eve'))
    url = reverse('chat:conversation', kwargs={'conversation_id': conversation.id})

    assert client.get(url).status_code == 404
    assert client.post(url, {'message': 'Intruder'}).status_code == 404
    assert Message.objects.count() == 1


def test_conversations_list_shows_other_user_and_unread_flag(client, user, other_user):
    client.force_login(user)
    start_chat(client, 'bob')
    send(client, Interaction.objects.get(), 'Hi Bob')

    client.force_login(other_user)
    [entry] = client.get(reverse('chat:conversations')).context['conversation_data']

    assert entry['other_users'] == [user]
    assert entry['has_unread_messages']


def test_unread_count_appears_on_every_page(client, user, other_user):
    client.force_login(user)
    start_chat(client, 'bob')
    send(client, Interaction.objects.get(), 'Hi Bob')

    client.force_login(other_user)

    assert client.get(reverse('gojobsy:index')).context['total_unread_messages'] == 1


@pytest.mark.parametrize('url', ['/chat/messages/', '/chat/messages/1/', '/chat/messages/bob/'])
def test_chat_requires_login(client, db, url):
    assert client.get(url).url.startswith(reverse('accounts:login'))
