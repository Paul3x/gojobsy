from django import forms

class QueryForm(forms.Form):
    user_input = forms.CharField(
        label='How can we help?',
        max_length=200,
        widget=forms.TextInput(attrs={'class': 'form-control form-control-lg',
                                      'placeholder': 'e.g. fix a leaky faucet'})
    )
