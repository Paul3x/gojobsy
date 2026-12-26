#models.py
from django.db import models
from django.db.models import Avg
from django.contrib.auth.models import AbstractUser

from django.core.validators import RegexValidator
from locations.models import Address

class ModerationStatus(models.TextChoices):
    PUBLISHED = 'published', 'Published'
    UNPUBLISHED = 'unpublished', 'Unpublished'
    SUPPRESSED = 'suppressed', 'Suppressed'
    CENSORED = 'censored', 'Censored'

class AppUser(AbstractUser):

    profile_image = models.ImageField(upload_to='users', blank=False, default="defaultm_150.jpg")
    intro = models.CharField(max_length=1000, blank=True)
    address = models.ForeignKey(Address, on_delete=models.SET_NULL, null=True, blank=True)
    address_book = models.ManyToManyField(Address, related_name='app_user', blank=True)

    phone_regex = RegexValidator(regex=r'^\+?1?\d{9,15}$', message="Phone number must be entered in the format: '+999999999'. Up to 15 digits allowed.")
    phone_number = models.CharField(validators=[phone_regex], max_length=17, blank=True) # Validators should be a list
    email_verified = models.BooleanField(default=False)
    last_verification_email_sent = models.DateTimeField(null=True, blank=True)

    is_pro = models.BooleanField(default=False)

    # Unread-message emails (chat/notifications.py)
    receive_notifications = models.BooleanField(default=True)
    notification_due = models.DateTimeField(null=True, blank=True, db_index=True)
    last_notified = models.DateTimeField(null=True, blank=True)

    def average_rating(self):
        """Average published rating to 1 decimal place (0 if none)."""
        avg = self.ratings_received.filter(status=ModerationStatus.PUBLISHED).aggregate(avg=Avg('score'))['avg']
        return round(avg, 1) if avg is not None else 0

    def __str__(self):
        return f"{self.username} ({self.first_name} {self.last_name})"
    
class Rating(models.Model):
    user = models.ForeignKey(AppUser, related_name='ratings_given', on_delete=models.CASCADE)
    rated_user = models.ForeignKey(AppUser, related_name='ratings_received', on_delete=models.CASCADE)
    was_hired = models.BooleanField(default=False)
    score = models.IntegerField(choices=[(i, str(i)) for i in range(1, 6)])  # Rating from 1 to 5
    comment = models.TextField(blank=True, null=True)
    rated_user_response = models.TextField(blank=True, null=True)  # Response field for rated user
    status = models.CharField(max_length=20, choices=ModerationStatus.choices, default=ModerationStatus.PUBLISHED)
    is_highlighted = models.BooleanField(default=False)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('user', 'rated_user')

    def __str__(self):
        return f"{self.user.username} rated {self.rated_user.username} - {self.score}"
    
    def count_votes(self):
        up_votes = self.helpfulness_votes.filter(is_helpful=True).count()
        down_votes = self.helpfulness_votes.filter(is_helpful=False).count()
        return up_votes, down_votes

class RatingHelpful(models.Model):
    rating = models.ForeignKey(Rating, related_name='helpfulness_votes', on_delete=models.CASCADE)
    user = models.ForeignKey(AppUser, related_name='helpfulness_votes', on_delete=models.CASCADE)
    is_helpful = models.BooleanField(default=None, null=True, blank=True)  # True for helpful, False for unhelpful, None for no opionion

    class Meta:
        unique_together = ('rating', 'user')

    def __str__(self):
        return f"{self.user.username} marked rating {self.rating.id} as {'helpful' if self.is_helpful else 'unhelpful'}"


class RatingImage(models.Model):
    rating = models.ForeignKey(Rating, related_name='images', on_delete=models.CASCADE)
    image = models.ImageField(upload_to='feedback_images/', blank=True, null=True)

    def __str__(self):
        return f"Image for review from {self.rating.user.username}"