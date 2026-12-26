#forms.py
import time

from django import forms

from accounts.models import AppUser
from .models import Rating

from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.core import signing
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
        fields = ['is_pro', 'profile_image', 'first_name', 'last_name', 'phone_number', 'intro', 'email', 'receive_notifications']
        labels = {
            'first_name': 'First', 
            'last_name': 'Last', 
            'phone_number': 'Phone', 
            'profile_image': 'Profile image', 
            'intro': 'Introduction', 
            'email': 'Email',
            'is_pro': 'I am a service provider',
            'receive_notifications': 'Email me when I have unread messages',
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

SIGNUP_MIN_SECONDS = 3            # people can't fill the form faster than this; scripts do
SIGNUP_MAX_AGE = 24 * 60 * 60     # a form older than a day must be reloaded
SIGNUP_FORM_SALT = 'accounts.signup-form'
BOT_MESSAGE = 'Sorry, we could not create your account. Please reload the page and try again.'
SIGNUPS_PER_IP = 5                # accounts one IP can create per window
SIGNUP_WINDOW_SECONDS = 60 * 60


def _signup_key(request):
    return f'signup:ip:{get_client_ip(request)}'


def count_signup(request):
    """Record an account created from this IP."""
    key = _signup_key(request)
    cache.add(key, 0, SIGNUP_WINDOW_SECONDS)
    try:
        cache.incr(key)
    except ValueError:  # window expired
        cache.set(key, 1, SIGNUP_WINDOW_SECONDS)


def signup_form_token():
    """The time the form was shown, signed so it can't be forged."""
    return signing.dumps(time.time(), salt=SIGNUP_FORM_SALT)


class CustomUserCreationForm(UserCreationForm):
    email = forms.EmailField(required=True)

    # Bot traps: "website" is hidden from people (bots fill every field); form_token records when the form was shown.
    website = forms.CharField(required=False, label='Leave this empty', widget=forms.TextInput(
        attrs={'autocomplete': 'off', 'tabindex': '-1'}))
    form_token = forms.CharField(required=False, widget=forms.HiddenInput)

    class Meta:
        model = AppUser
        fields = ('username', 'first_name', 'last_name', 'email', 'password1', 'password2')

    def __init__(self, *args, request=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.request = request
        if not self.is_bound:
            self.fields['form_token'].initial = signup_form_token()

    def clean(self):
        if self.cleaned_data.get('website'):
            raise ValidationError(BOT_MESSAGE, code='bot')
        try:
            shown_at = signing.loads(self.cleaned_data.get('form_token') or '', salt=SIGNUP_FORM_SALT,
                                     max_age=SIGNUP_MAX_AGE)
        except signing.BadSignature:  # missing, tampered with, or older than a day
            raise ValidationError(BOT_MESSAGE, code='bot')
        if time.time() - shown_at < SIGNUP_MIN_SECONDS:
            raise ValidationError(BOT_MESSAGE, code='bot')
        if self.request and cache.get(_signup_key(self.request), 0) >= SIGNUPS_PER_IP:
            raise ValidationError('Too many accounts were created from your network. Please try again in an hour.',
                                  code='too_many_signups')
        return super().clean()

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
