# services.models.py
from django.db import models

from locations.utils import distance_unit
from locations.models import Address
from django.utils.translation import gettext_lazy as _
from accounts.models import AppUser

class RecurringOption(models.TextChoices):
    NEVER = '', _('Never')
    DAILY = 'D', _('Daily')
    WEEK_DAYS = 'K', _('Weekdays')
    WEEK_ENDS = 'E', _('Weekends')
    WEEKLY = 'W', _('Weekly')
    BI_WEEKLY = 'B', _('Bi-Weekly')
    MONTHLY = 'M', _('Monthly')

class VehicleType(models.TextChoices):
    CAR = 'Car', _('Car')
    TRUCK = 'Truck', _('Truck')
    SUV = 'SUV', _('SUV')
    MINIVAN = 'Minivan', _('Minivan')
    WORK_VAN = 'Work Van', _('Work Van')

class ProviderInfo(models.Model):

    owner = models.OneToOneField(AppUser, on_delete=models.CASCADE)
    needs_ride = models.BooleanField(default=False)
    can_provide_ride = models.BooleanField(default=False)
    vehicle_type = models.CharField(max_length=20, choices=VehicleType.choices, blank=True, null=True)
    job_types = models.ManyToManyField('JobType', blank=True)

    def __str__(self):
        return f"ProviderInfo for {self.owner.username}"

class JobCategory(models.Model):
    name = models.CharField(max_length=100, unique=True)  # Name of the category (e.g., "Construction")
    description = models.TextField(blank=True, null=True)  # Optional description of the category
    is_visible = models.BooleanField(default=True)

    def __str__(self):
        return self.name

class JobType(models.Model):
    name = models.CharField(max_length=100)  # Name of the job type (e.g., "Plumbing")
    category = models.ForeignKey(JobCategory, on_delete=models.CASCADE, related_name='jobtypes')  # Link to JobCategory
    description = models.TextField(blank=True, null=True)  # Optional description of the JobType
    is_visible = models.BooleanField(default=True)

    class Meta:
        unique_together = ('name', 'category')  # Ensure unique combinations of name and category

    def __str__(self):
        return self.name

class JobRequest(models.Model):

    owner = models.ForeignKey(AppUser, on_delete=models.CASCADE)
    job_type = models.ForeignKey(JobType, on_delete=models.CASCADE, related_name='service_requests')    
    created_at = models.DateTimeField(auto_now_add=True)
    description = models.TextField(max_length=200)
    address = models.ForeignKey(Address, on_delete=models.CASCADE, related_name='service_requests')
    recurring = models.CharField(max_length=1, choices=RecurringOption.choices, blank=True, null=True)
    job_dates = models.JSONField(default=list, blank=True, null=True)  
    can_pick_up = models.BooleanField(default=False)
    can_pick_up_distance = models.IntegerField(blank=True, null=True, default=0)
    requires_on_job_transportation = models.BooleanField(default=False)

    def __str__(self):
        return f"{self.job_type} request by {self.owner.username} at {self.address}"

    @property
    def distance_unit(self):
        """'miles' or 'km', based on the job address's country."""
        return distance_unit(self.address.country.code if self.address else None)

class FlaggedRequest(models.Model):
    """Model to track users' interest in requests."""
    interested_user = models.ForeignKey(AppUser, on_delete=models.CASCADE)
    job_request = models.ForeignKey(JobRequest, on_delete=models.CASCADE)
    is_interested = models.BooleanField(default=False)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['interested_user', 'job_request'], name='unique_flag_per_user_request')]

