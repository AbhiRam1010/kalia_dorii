from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST
from django_ratelimit.decorators import ratelimit
from accounts.forms import AddressForm, CustomerRegistrationForm, ProfileUpdateForm
from accounts.models import Address, User
from cart.services import merge_session_cart_into_user
from catalog.models import WishlistItem
from orders.models import Order


@ratelimit(key="ip", rate="20/h", method="POST", block=True)
def register_view(request):
    if request.user.is_authenticated:
        return redirect("accounts:profile")
    if request.method == "POST":
        form = CustomerRegistrationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            merge_session_cart_into_user(request, user)
            messages.success(request, "Welcome to KALIA DORI. Your account is ready.")
            return redirect("accounts:profile")
    else:
        form = CustomerRegistrationForm()
    return render(request, "accounts/register.html", {"form": form})


@ratelimit(key="ip", rate="30/h", method="POST", block=True)
def login_view(request):
    if request.user.is_authenticated:
        return redirect("accounts:profile")
    if request.method == "POST":
        identifier = (request.POST.get("username") or "").strip()
        password = request.POST.get("password") or ""
        user = authenticate(request, username=identifier, password=password)
        if user is None and "@" in identifier:
            matched = User.objects.filter(email__iexact=identifier).first()
            if matched:
                user = authenticate(request, username=matched.username, password=password)
        if user is not None:
            login(request, user)
            merge_session_cart_into_user(request, user)
            messages.success(request, f"Welcome back, {user.first_name or user.username}.")
            next_url = request.POST.get("next") or request.GET.get("next") or "/accounts/profile/"
            if not url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}):
                next_url = "/accounts/profile/"
            return redirect(next_url)
        messages.error(request, "Invalid email/username or password.")
    return render(request, "accounts/login.html", {"next": request.GET.get("next", "")})


@require_POST
def logout_view(request):
    logout(request)
    messages.info(request, "You have been signed out.")
    return redirect("core:home")


@login_required
def profile_view(request):
    if request.method == "POST":
        form = ProfileUpdateForm(request.POST, instance=request.user)
        if form.is_valid():
            user = form.save()
            request.session["kd_language"] = user.preferred_language
            messages.success(request, "Profile updated successfully.")
            return redirect("accounts:profile")
    else:
        form = ProfileUpdateForm(instance=request.user)

    recent_orders = Order.objects.filter(user=request.user)[:5]
    addresses = Address.objects.filter(user=request.user)
    return render(
        request,
        "accounts/profile.html",
        {
            "form": form,
            "recent_orders": recent_orders,
            "addresses": addresses,
        },
    )


@login_required
def address_manage(request, pk=None):
    instance = get_object_or_404(Address, pk=pk, user=request.user) if pk else None
    if request.method == "POST":
        form = AddressForm(request.POST, instance=instance)
        if form.is_valid():
            addr = form.save(commit=False)
            addr.user = request.user
            addr.save()
            messages.success(request, "Address saved.")
            return redirect("accounts:profile")
    else:
        form = AddressForm(instance=instance)
    return render(
        request,
        "accounts/address_form.html",
        {"form": form, "editing": instance is not None},
    )


@login_required
@require_POST
def address_delete(request, pk):
    addr = get_object_or_404(Address, pk=pk, user=request.user)
    addr.delete()
    messages.info(request, "Address deleted.")
    return redirect("accounts:profile")


@login_required
def order_history(request):
    orders = Order.objects.filter(user=request.user).prefetch_related("items")
    return render(request, "accounts/orders.html", {"orders": orders})


@login_required
def wishlist_view(request):
    items = WishlistItem.objects.filter(user=request.user).select_related(
        "product", "product__category"
    ).prefetch_related("product__images", "product__variants")
    return render(request, "accounts/wishlist.html", {"wishlist_items": items})
