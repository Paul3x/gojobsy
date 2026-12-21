import datetime
import re

from django import forms
from .models import ProviderInfo, JobType, JobRequest, RecurringOption

from locations.utils import distance_unit


class JobRequestForm(forms.ModelForm):

    distance_options = [(3, '3 miles'), (5, '5 miles'), (10, '10 miles'), (15, '15 miles')]
    TRANSPORTATION_CHOICES = [
        ('meet_at_address', 'The worker must transport themselves to the above address'),
        ('can_pick_up', 'I am willing to provide transportation'),
    ]

    transportation_preference = forms.ChoiceField(choices=TRANSPORTATION_CHOICES, widget=forms.RadioSelect, label="Transportation Preference")
    can_pick_up_distance = forms.ChoiceField(choices=distance_options, required=False, label="I can pickup the worker within", widget=forms.Select(attrs={'class': 'form-control'}))
    must_provide_transportation = forms.BooleanField(required=False, label="Helper must also provide additional transportation from the above address to the job site")

    recurring = forms.ChoiceField(choices=RecurringOption.choices, required=False, label='Repeats')
    job_dates = forms.CharField(widget=forms.TextInput(attrs={'class': 'flatpickr', 'placeholder': 'Select dates...'}), required=False, label='Date(s)')

    class Meta:
        model = JobRequest
#        fields = '__all__'
        fields = ['description', 'address', 'recurring', 'job_dates', 'transportation_preference', 'can_pick_up', 'can_pick_up_distance', 'requires_on_job_transportation']
        widgets = {
            'address': forms.Select(),
        }
        labels = {
            'address' : 'Location',
            'requires_on_job_transportation' : 'The worker must bring their own vehicle to use for the job (e.g. hauling, moving)',
        }

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        if user is not None:
            # Only the user's own addresses are valid (rejects other submitted ids).
            self.fields['address'].queryset = user.address_book.all()
            self.fields['address'].empty_label = None
        # Same ", " separator the date picker uses, so an unchanged edit reads back the same dates.
        self.fields['job_dates'].initial = ', '.join(self.instance.job_dates) if self.instance.job_dates else None
        # Set the default value for transportation preference
        if self.instance.pk:
            # Use the instance's value to set initial value for `can_pick_up`
            if self.instance.can_pick_up:
                self.initial['transportation_preference'] = 'can_pick_up'
            else:
                self.initial['transportation_preference'] = 'meet_at_address'
        else:
            self.initial['transportation_preference'] = 'meet_at_address'
        self.fields['can_pick_up'].widget.attrs.update({'class': 'form-control'})
        self.fields['requires_on_job_transportation'].widget.attrs.update({'class': 'form-check-input'})
        # Pick-up distance uses the job country's units (primary address for a new job).
        if self.instance.pk:
            unit = self.instance.distance_unit
        else:
            unit = distance_unit(user.address.country.code if user is not None and user.address else None)
        self.fields['can_pick_up_distance'].choices = [(n, f'{n} {unit}') for n, _ in self.distance_options]

    def clean_job_dates(self):
        """'YYYY-MM-DD' dates separated by commas or whitespace -> sorted unique list, or None."""
        dates = set()
        for text in re.split(r'[,\s]+', self.cleaned_data['job_dates']):
            if not text:
                continue
            try:
                dates.add(datetime.date.fromisoformat(text).isoformat())
            except ValueError:
                raise forms.ValidationError(f'"{text}" is not a valid date (use YYYY-MM-DD).')
        return sorted(dates) or None
   
    def clean(self):
        cleaned_data = super().clean()
        transportation_preference = cleaned_data.get('transportation_preference')
        
        if transportation_preference == 'can_pick_up':
            cleaned_data['can_pick_up'] = True
        else:
            cleaned_data['can_pick_up'] = False
        
        return cleaned_data

class ProviderInfoForm(forms.ModelForm):
    job_types = forms.ModelMultipleChoiceField(
        queryset=JobType.objects.all(),
        widget=forms.CheckboxSelectMultiple,
        required=False,
    )

    class Meta:
        model = ProviderInfo
        fields = ['needs_ride', 'can_provide_ride', 'vehicle_type', 'job_types']
        labels = {
            'needs_ride': 'I require transportation to the job site', 
            'can_provide_ride': 'I can provide transportation for use on the job', 
            'vehicle_type': 'I can provide this vehicle type for use on the job'
        }
