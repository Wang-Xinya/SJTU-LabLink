from django import forms

from .models import AdvisorProfile, Lab


class AdvisorForm(forms.ModelForm):
    class Meta:
        model = AdvisorProfile
        fields = ("name", "title", "department", "direction", "bio", "public_email")


class LabForm(forms.ModelForm):
    class Meta:
        model = Lab
        fields = ("name", "department", "direction", "description", "public_email")
