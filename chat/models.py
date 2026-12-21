from django.db import models
from accounts.models import AppUser

class Interaction(models.Model):
    """ an interaction between two or more users """
    participants = models.ManyToManyField(AppUser, related_name='interactions')
    last_updated = models.DateTimeField(auto_now=True)
    # "lowId-highId" for 2-person chats (one conversation per pair); empty for group chats.
    pair_key = models.CharField(max_length=50, unique=True, null=True, blank=True)

    def __str__(self):
        """Return a string representing the interaction."""
        users = ", ".join([user.username for user in self.participants.all()])
        return f"Interaction between {users}"

    def has_participant(self, user):
        """Check if the user is a participant in the interaction."""
        return self.participants.filter(id=user.id).exists()

    def has_unread_messages(self, user):
        """Check if the user has any unread messages."""
        return self.message_set.filter(unread_by=user).exists()

class Message(models.Model):
    """Message from a user."""
    conversation = models.ForeignKey(Interaction, on_delete=models.CASCADE)
    sender = models.ForeignKey(AppUser, on_delete=models.CASCADE)
    text = models.TextField()
    date_added = models.DateTimeField(auto_now_add=True)
    unread_by = models.ManyToManyField(AppUser, related_name='unread_messages')

    def mark_as_read(self, user):
        """Mark the message as read by the specified user."""
        self.unread_by.remove(user)

    def mark_as_unread(self, user):
        """Mark the message as unread by the specified user."""
        self.unread_by.add(user)

    @staticmethod
    def get_unread_count(user):
        if user.is_authenticated:
            return Message.objects.filter(unread_by=user).count()
        
        return 0 

    def __str__(self):
        """Return a simple string representing the message."""
        return f"{self.text[:50]}..."
