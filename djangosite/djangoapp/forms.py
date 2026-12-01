import os

from django import forms
from django.conf import settings
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User
from django.core.validators import RegexValidator

from .models import Document, Feedback, Order, Payment, Product, Profile


class SignupForm(UserCreationForm):
    """Public signup. Role is NOT selectable here: new accounts are always
    Customers, so nobody can make themselves an Admin. Admins promote users."""

    email = forms.EmailField(required=True)

    class Meta:
        model = User
        fields = ('username', 'email', 'password1', 'password2')

    def clean_email(self):
        email = self.cleaned_data['email']
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError('An account with this email already exists.')
        return email

    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.cleaned_data['email']
        if commit:
            user.save()
        return user


class ProductForm(forms.ModelForm):
    class Meta:
        model = Product
        fields = ['name', 'category', 'price', 'unit', 'stock', 'description', 'image']
        widgets = {'description': forms.Textarea(attrs={'rows': 3})}

    def clean_price(self):
        price = self.cleaned_data['price']
        if price <= 0:
            raise forms.ValidationError('Price must be greater than zero.')
        return price

    def clean_image(self):
        image = self.cleaned_data.get('image')
        if image and hasattr(image, 'size') and image.size > settings.MAX_UPLOAD_SIZE:
            raise forms.ValidationError('Image is too large (max 5 MB).')
        return image


class RoleForm(forms.ModelForm):
    class Meta:
        model = Profile
        fields = ['role']


class DocumentForm(forms.ModelForm):
    class Meta:
        model = Document
        fields = ['title', 'file']

    def clean_file(self):
        f = self.cleaned_data['file']
        if f.size > settings.MAX_UPLOAD_SIZE:
            raise forms.ValidationError('File is too large (max 5 MB).')
        ext = os.path.splitext(f.name)[1].lstrip('.').lower()
        if ext not in settings.ALLOWED_DOCUMENT_EXTENSIONS:
            raise forms.ValidationError(
                'File type ".%s" is not allowed. Allowed: %s.'
                % (ext, ', '.join(settings.ALLOWED_DOCUMENT_EXTENSIONS)))
        return f


class CheckoutForm(forms.ModelForm):
    phone = forms.CharField(
        max_length=10,
        validators=[RegexValidator(r'^\d{10}$', 'Enter a 10-digit phone number.')],
    )
    payment_method = forms.ChoiceField(choices=Payment.METHOD_CHOICES, initial=Payment.COD)

    class Meta:
        model = Order
        fields = ['full_name', 'phone', 'address']
        widgets = {'address': forms.Textarea(attrs={'rows': 3})}

class FeedbackForm(forms.ModelForm):
    class Meta:
        model = Feedback
        fields = ['name', 'email', 'rating', 'comments']
        widgets = {
            'name': forms.TextInput(attrs={'id': 'name'}),
            'email': forms.EmailInput(attrs={'id': 'email'}),
            'rating': forms.Select(attrs={'id': 'rating'}),
            'comments': forms.Textarea(attrs={'id': 'comments', 'rows': 4}),
        }

class ProfileImageForm(forms.ModelForm):
    """Upload or replace your own profile picture. Only the image field is editable,
    so this form can never change a role."""

    ALLOWED_FORMATS = {'JPEG', 'PNG', 'WEBP'}

    class Meta:
        model = Profile
        fields = ['image']
        widgets = {
            'image': forms.FileInput(attrs={'accept': 'image/jpeg,image/png,image/webp'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['image'].required = True        
        self.fields['image'].label = 'Profile picture'

    def clean_image(self):
        image = self.cleaned_data['image']
        if not hasattr(image, 'image'):
            raise forms.ValidationError('Choose a picture to upload.')
        if image.size > settings.MAX_UPLOAD_SIZE:
            raise forms.ValidationError('Picture is too large (max 5 MB).')
        if image.image.format not in self.ALLOWED_FORMATS:
            raise forms.ValidationError('Use a JPG, PNG or WEBP picture.')
        return image