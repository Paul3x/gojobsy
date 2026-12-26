from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from accounts.models import AppUser, Rating
from chat.models import Interaction, Message
from locations.models import Address
from services.models import JobRequest, ProviderInfo, JobCategory, JobType


@admin.register(AppUser)
class AppUserAdmin(UserAdmin):
    """Django's user admin: hashes passwords and gives a proper 'change password' form."""
    fieldsets = UserAdmin.fieldsets + (
        ('GoJobsy', {'fields': ('is_pro', 'email_verified', 'last_verification_email_sent',
                                'profile_image', 'intro', 'phone_number', 'address', 'address_book')}),
    )
    list_display = ('username', 'email', 'first_name', 'last_name', 'is_pro', 'email_verified', 'is_active',
                    'date_joined', 'last_login')
    list_filter = UserAdmin.list_filter + ('is_pro', 'email_verified', 'date_joined')
    ordering = ('-date_joined',)  # newest accounts first
    filter_horizontal = UserAdmin.filter_horizontal + ('address_book',)


admin.site.register(Rating)
admin.site.register(Interaction)
admin.site.register(Message)
admin.site.register(Address)
admin.site.register(JobRequest)
admin.site.register(ProviderInfo)
admin.site.register(JobCategory)
admin.site.register(JobType)
