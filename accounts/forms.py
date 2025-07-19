from django import forms
from django.contrib.auth.forms import UserCreationForm, AuthenticationForm
from django.utils.translation import gettext_lazy as _
from .models import User

class UserRegistrationForm(UserCreationForm):
    email = forms.EmailField(required=True)
    USER_TYPE_CHOICES = (
        # ('admin', 'Admin'),
        ('student', 'Student'),
        ('instructor', 'Instructor'),
    )
    user_type_choices = forms.ChoiceField(choices=USER_TYPE_CHOICES)
    class Meta:
        model = User
        fields = ['username', 'email', 'password1', 'password2', 'user_type_choices']
    
    def save(self, commit=True):
        user = super(UserRegistrationForm, self).save(commit=False)
        user.email = self.cleaned_data['email']
        user.user_type = self.cleaned_data['user_type_choices']
        if commit:
            user.save()
        return user


class UserProfileForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ['first_name', 'last_name', 'email', 'bio', 'profile_picture']



class CustomAuthenticationForm(AuthenticationForm):
    username = forms.CharField(
        label=_("Username or Email"),
        widget=forms.TextInput(attrs={'autofocus': True})
    )
    
    error_messages = {
        'invalid_login': _(
            "Please enter a correct %(username)s and password. Note that both "
            "fields may be case-sensitive."
        ),
        'inactive': _("This account is inactive."),
    }

    def confirm_login_allowed(self, user):
        if not user.is_active:
            raise forms.ValidationError(
                self.error_messages['inactive'],
                code='inactive',
            )
        # Add any additional custom validation here
        # For example, you could check user.user_type
        if not user.is_student() and not user.is_instructor() and not user.is_admin():
            raise forms.ValidationError(
                _("This user type cannot log in through this form."),
                code='invalid_user_type',
            )