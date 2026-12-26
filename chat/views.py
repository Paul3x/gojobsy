from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages as django_messages
from django.http import Http404

from .models import Interaction, Message
from accounts.models import AppUser
from gojobsy.utils import enable_back_button
from .notifications import inbox_visited, message_received

@login_required
def conversations(request):
    """Show all conversations."""
    inbox_visited(request.user)
    conversations = Interaction.objects.filter(participants=request.user).order_by('-last_updated')
    conversation_data = []
    for conversation in conversations:
        participants = conversation.participants.all()
        other_users = []
        for user in participants:
            if user.username != request.user.username:
                other_users.append(user)
        conversation_data.append(
            {'conversation': conversation, 
             'other_users': other_users, 
             'has_unread_messages': conversation.has_unread_messages(request.user), 
             }
        )

    context = {'conversation_data': conversation_data}
    return render(request, 'chat/conversations.html', context)

def __process_messages__(messages):
    if messages:
        messages.reverse()
        messages[0]['is_new_sender'] = True           
    return messages

@login_required
def conversation(request, conversation_id):
    """Show a single conversation and all its messages."""
    conversation = get_object_or_404(Interaction, id=conversation_id)

    # Ensure the conversation is associated with the current user.
    if not conversation.has_participant(request.user):
        raise Http404("You are not a participant in this conversation.")
    inbox_visited(request.user)

    # Get the other people in the conversation
    participants = conversation.participants.all()
    other_users = []
    for user in participants:
        if user != request.user:
            other_users.append(user)

    if request.method == 'POST':
        # Handle message sending
        text = request.POST.get('message')
        if text:
            conversation.save()
            message = Message.objects.create(
                conversation=conversation,
                sender=request.user,
                text=text
            )
            for user in other_users:
                message.mark_as_unread(user)
            message_received([user.pk for user in other_users])

        return redirect('chat:conversation', conversation_id=conversation_id)

    messages = conversation.message_set.order_by('-date_added')

    # Prepare message data for template
    processed_messages = []
    unprocessed_messages = []
    read_users = []
    last_sender = None
    for message in messages:
        unread_users_set = set(message.unread_by.all())
        for user in other_users:
            if user not in unread_users_set and user not in read_users:
                read_users.append(user)
        if message.sender.username != last_sender:
            # start a new group of messages, and process the message group
            last_sender = message.sender.username
            processed_messages.extend(__process_messages__(unprocessed_messages))
            unprocessed_messages = []
        unprocessed_messages.append(
            {'message': message, 
             'is_new_sender': False, 
             'is_unread': message.unread_by.contains(request.user),
             'readers' : read_users.copy(),
             }
        )
        message.mark_as_read(request.user)
    # process any remaining messages
    processed_messages.extend(__process_messages__(unprocessed_messages))

    context = {'chat_messages': processed_messages, 'other_users': other_users, 'enable_back_button': enable_back_button(request) }
    return render(request, 'chat/conversation.html', context)

@login_required
def message_user(request, username):
    """Message a specific user."""
    other_user = get_object_or_404(AppUser, username=username)
    if other_user == request.user:
        django_messages.warning(request, "You can't message yourself.")
        return redirect('chat:conversations')

    low, high = sorted([request.user.id, other_user.id])
    interaction, created = Interaction.objects.get_or_create(pair_key=f"{low}-{high}")
    if created:
        interaction.participants.set([low, high])

    return conversation(request, interaction.id)

