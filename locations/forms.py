from django import forms
from .models import Address

class AddressForm(forms.ModelForm):
    class Meta:
        model = Address
        fields = ['name', 'street_address', 'city', 'state', 'postal_code', 'country']  # coordinates are set by the server
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'My Address'}),
            'street_address': forms.TextInput(attrs={'class': 'form-control', 'placeholder': '123 Main St'}),
            'city': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'City'}),
            'state': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'State / Province (if any)'}),
            'postal_code': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Postal code'}),
            'country': forms.Select(attrs={'class': 'form-control'}),
        }
