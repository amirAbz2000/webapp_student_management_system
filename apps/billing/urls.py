# apps/billing/urls.py
from django.urls import path

from apps.billing.views import CheckoutView, MySubscriptionView, ZibalCallbackView

urlpatterns = [
    path("checkout/", CheckoutView.as_view(), name="billing-checkout"),
    path("callback/", ZibalCallbackView.as_view(), name="billing-zibal-callback"),
    path("me/", MySubscriptionView.as_view(), name="billing-my-subscription"),
]