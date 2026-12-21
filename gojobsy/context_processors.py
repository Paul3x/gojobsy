from chat.models import Message

def unread_messages_count(request):
    total_unread_messages = Message.get_unread_count(request.user)
    return {
        'total_unread_messages': total_unread_messages,
    }
