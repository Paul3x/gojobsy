#forms.py
from django import forms

from accounts.models import AppUser
from .models import Rating

from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.core.cache import cache
from django.core.exceptions import ValidationError

from locations.utils import get_client_ip

# Lock out repeated failed log-ins, per username and per IP (higher, since IPs can be shared).
LOGIN_FAILURES_PER_USER = 5
LOGIN_FAILURES_PER_IP = 20
LOGIN_LOCKOUT_SECONDS = 15 * 60


class ThrottledAuthenticationForm(AuthenticationForm):
    """AuthenticationForm with a limit on failed attempts."""

    def _counters(self):
        username = (self.data.get('username') or '').strip().lower()
        return [(f'login_fail:user:{username}', LOGIN_FAILURES_PER_USER),
                (f'login_fail:ip:{get_client_ip(self.request)}', LOGIN_FAILURES_PER_IP)]

    def clean(self):
        counters = self._counters()
        if any(cache.get(key, 0) >= limit for key, limit in counters):
            raise ValidationError('Too many failed log-in attempts. Please wait 15 minutes and try again.',
                                  code='too_many_attempts')
        try:
            cleaned_data = super().clean()
        except ValidationError:
            for key, _ in counters:
                cache.add(key, 0, LOGIN_LOCKOUT_SECONDS)
                try:
                    cache.incr(key)
                except ValueError:  # window expired
                    cache.set(key, 1, LOGIN_LOCKOUT_SECONDS)
            raise
        cache.delete(counters[0][0])  # reset the username on success
        return cleaned_data

class ProfileForm(forms.ModelForm):
    email = forms.EmailField(required=True)

    class Meta:
        model = AppUser
        fields = ['is_pro', 'profile_image', 'first_name', 'last_name', 'phone_number', 'intro', 'email']
        labels = {
            'first_name': 'First', 
            'last_name': 'Last', 
            'phone_number': 'Phone', 
            'profile_image': 'Profile image', 
            'intro': 'Introduction', 
            'email': 'Email',
            'is_pro': 'I am a service provider'
        }
        widgets = {
            'profile_image': forms.FileInput(),
            'first_name': forms.Textarea(attrs={'cols': 40, 'rows': 1}),
            'last_name': forms.Textarea(attrs={'cols': 40, 'rows': 1}),
            'phone_number': forms.Textarea(attrs={'cols': 20, 'rows': 1}),
            'intro': forms.Textarea(attrs={'cols': 40, 'rows': 5}),
            'email': forms.EmailInput(),  # Make email read-only
            'is_pro': forms.CheckboxInput()
        } 

class CustomUserCreationForm(UserCreationForm):
    email = forms.EmailField(required=True)

    class Meta:
        model = AppUser
        fields = ('username', 'first_name', 'last_name', 'email', 'password1', 'password2')

class RatingForm(forms.ModelForm):
    class Meta:
        model = Rating
        fields = ['score', 'comment']
        widgets = {
            'comment': forms.Textarea(attrs={'rows': 3, 'placeholder': 'Leave a comment...'}),
        }

    score = forms.ChoiceField(choices=[(i, str(i)) for i in range(1, 6)], widget=forms.RadioSelect(attrs={'class': 'star-rating'}))

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['score'].widget = forms.RadioSelect()
