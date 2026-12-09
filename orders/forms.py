from django import forms
from accounts.models import validate_indian_phone, validate_indian_pincode


class CheckoutForm(forms.Form):
    shipping_full_name = forms.CharField(max_length=150)
    shipping_email = forms.EmailField()
    shipping_phone = forms.CharField(max_length=20, validators=[validate_indian_phone])
    shipping_address_line_1 = forms.CharField(max_length=255)
    shipping_address_line_2 = forms.CharField(max_length=255, required=False)
    shipping_landmark = forms.CharField(max_length=150, required=False)
    shipping_city = forms.CharField(max_length=100)
    shipping_state = forms.CharField(max_length=100)
    shipping_pincode = forms.CharField(max_length=10, validators=[validate_indian_pincode])
    billing_same_as_shipping = forms.BooleanField(required=False, initial=True)
    billing_full_name = forms.CharField(max_length=150, required=False)
    billing_address_line_1 = forms.CharField(max_length=255, required=False)
    billing_city = forms.CharField(max_length=100, required=False)
    billing_state = forms.CharField(max_length=100, required=False)
    billing_pincode = forms.CharField(max_length=10, required=False)
    payment_method = forms.ChoiceField(
        choices=[("RAZORPAY", "Razorpay"), ("COD", "Cash on Delivery")],
        initial="RAZORPAY",
    )
    customer_notes = forms.CharField(required=False, widget=forms.Textarea(attrs={"rows": 2}))
