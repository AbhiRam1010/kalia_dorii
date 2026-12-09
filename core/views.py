from django.contrib import messages
from django.core.validators import validate_email
from django.core.exceptions import ValidationError
from django.http import HttpResponse, JsonResponse
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST
from catalog.models import Artisan, Category, Product
from content.models import CraftStory, FAQItem, InstagramPost, Testimonial
from core.models import ContactMessage
from promotions.models import HeroBanner, NewsletterSubscriber


def home(request):
    """Editorial homepage showcasing KALIA DORI collections and Puri craft."""
    banners = HeroBanner.objects.filter(is_active=True)[:3]
    categories = Category.objects.filter(is_active=True, is_featured=True).order_by(
        "display_order"
    )[:4]
    base_products = (
        Product.objects.filter(is_active=True)
        .select_related("category", "artisan")
        .prefetch_related("images", "variants")
    )
    bestsellers = base_products.filter(is_bestseller=True)[:4]
    if not bestsellers:
        bestsellers = base_products[:4]
    new_arrivals = base_products.filter(is_new_arrival=True).order_by("-created_at")[:4]
    neem_idols = base_products.filter(category__code="DARU")[:4]
    culture_edit = base_products.filter(category__code="CULTURE_EDIT")[:4]
    artisans = Artisan.objects.filter(is_featured=True)[:3]
    stories = CraftStory.objects.filter(is_published=True)[:3]
    testimonials = Testimonial.objects.filter(is_featured=True)[:3]
    instagram_posts = InstagramPost.objects.filter(is_active=True)[:4]

    return render(
        request,
        "core/home.html",
        {
            "banners": banners,
            "hero": banners.first(),
            "categories": categories,
            "bestsellers": bestsellers,
            "new_arrivals": new_arrivals,
            "neem_idols": neem_idols,
            "culture_edit": culture_edit,
            "artisans": artisans,
            "stories": stories,
            "testimonials": testimonials,
            "instagram_posts": instagram_posts,
        },
    )


@require_POST
def switch_language(request):
    """Switch active UI language between English ('en') and Odia ('or')."""
    lang = request.POST.get("lang", "en")
    if lang not in {"en", "or"}:
        lang = "en"
    request.session["kd_language"] = lang
    if request.user.is_authenticated:
        request.user.preferred_language = lang
        request.user.save(update_fields=["preferred_language"])
    next_url = request.POST.get("next", "/")
    if not url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}):
        next_url = "/"
    return redirect(next_url)


@require_POST
def newsletter_subscribe(request):
    """Subscribe email to KALIA DORI atelier dispatches."""
    email = (request.POST.get("email") or "").strip().lower()
    name = (request.POST.get("name") or "").strip()
    is_ajax = request.headers.get("X-Requested-With") == "XMLHttpRequest"

    try:
        validate_email(email)
    except ValidationError:
        msg = "Please enter a valid email address."
        if is_ajax:
            return JsonResponse({"success": False, "message": msg}, status=400)
        messages.error(request, msg)
        return redirect("core:home")

    sub, created = NewsletterSubscriber.objects.get_or_create(
        email=email, defaults={"name": name, "is_active": True}
    )
    if not created and not sub.is_active:
        sub.is_active = True
        sub.save(update_fields=["is_active"])

    msg = "Welcome to the KALIA DORI Puri Atelier journal."
    if is_ajax:
        return JsonResponse({"success": True, "message": msg})
    messages.success(request, msg)
    return redirect("core:home")


def about(request):
    return render(request, "core/about.html")


def artisans(request):
    artisans_list = Artisan.objects.all()
    stories = CraftStory.objects.filter(is_published=True)
    return render(
        request,
        "core/artisans.html",
        {"artisans": artisans_list, "stories": stories},
    )


def craftsmanship(request):
    stories = CraftStory.objects.filter(is_published=True)
    return render(request, "core/craftsmanship.html", {"stories": stories})


def contact(request):
    if request.method == "POST":
        name = (request.POST.get("name") or "").strip()
        email = (request.POST.get("email") or "").strip()
        phone = (request.POST.get("phone") or "").strip()
        subject = (request.POST.get("subject") or "").strip()
        message_body = (request.POST.get("message") or "").strip()

        errors = []
        if not name:
            errors.append("Name is required.")
        try:
            validate_email(email)
        except ValidationError:
            errors.append("A valid email address is required.")
        if not subject or not message_body:
            errors.append("Subject and message are required.")

        if errors:
            for err in errors:
                messages.error(request, err)
        else:
            ContactMessage.objects.create(
                name=name,
                email=email,
                phone=phone,
                subject=subject,
                message=message_body,
            )
            messages.success(
                request,
                "Thank you for writing to KALIA DORI. Our Puri concierge will respond within 24 hours.",
            )
            return redirect("core:contact")

    return render(request, "core/contact.html")


def policy_page(request, policy_type):
    """Render editorial policy pages cleanly."""
    policies = {
        "shipping": {
            "title": "Shipping Policy",
            "eyebrow": "DISPATCH & DELIVERY",
            "intro": "Every KALIA DORI piece is packed by hand at our Puri atelier with moisture-resistant heritage wrapping and insured transit across India.",
            "sections": [
                (
                    "Dispatch Timeline",
                    "Ready-to-ship Daru idols, Aradhana brassware, Vastra, and Culture Edit apparel are dispatched within 24–48 business hours. Customised gifting or bespoke carvings carry a 5–7 day crafting lead time noted on the product page.",
                ),
                (
                    "Shipping Rates Across India",
                    "Complimentary insured shipping on orders above ₹2,499. Orders under ₹2,499 carry a flat ₹79 fee within Odisha and ₹149 across the rest of India.",
                ),
                (
                    "Estimated Delivery & Tracking",
                    "Odisha orders typically arrive in 2–3 business days; metro and pan-India deliveries arrive in 4–7 business days. A live tracking number is shared via email and in your customer account upon dispatch.",
                ),
                (
                    "International Shipping Readiness",
                    "We are preparing insured international corridors to the US, UK, UAE, and Singapore. Write to our Puri concierge for bespoke international dispatch quotes.",
                ),
            ],
        },
        "returns": {
            "title": "Return & Refund Policy",
            "eyebrow": "CARE & ASSURANCE",
            "intro": "We stand behind the integrity of every Puri craft creation. If your order arrives damaged or does not meet expectations, our concierge resolves it promptly.",
            "sections": [
                (
                    "7-Day Return & Exchange Window",
                    "Unworn Vastra and Culture Edit garments (with original tags intact) and sealed Aradhana brassware are eligible for return or size exchange within 7 days of delivery.",
                ),
                (
                    "Handcrafted Daru Neem Wood Idols",
                    "Each neem wood idol carries natural grain variations unique to seasoned wood. While custom-engraved idols are final sale, any transit damage is replaced at zero cost if reported within 48 hours of delivery with unboxing photos.",
                ),
                (
                    "Refund Processing",
                    "Once inspected at our Puri studio, prepaid Razorpay refunds are initiated back to your original UPI, card, or bank account within 5–7 business days. COD order refunds are settled via NEFT/UPI.",
                ),
            ],
        },
        "privacy": {
            "title": "Privacy Policy",
            "eyebrow": "DATA STEWARDSHIP",
            "intro": "KALIA DORI respects your privacy and handles personal, shipping, and payment data with strict confidentiality.",
            "sections": [
                (
                    "Information We Collect",
                    "We collect only the details needed to fulfill your order, personalize your bilingual experience, and provide customer support: name, email, phone, shipping/billing addresses, and order history.",
                ),
                (
                    "Payment Security",
                    "All online payments are processed via Razorpay's PCI-DSS compliant checkout. KALIA DORI never stores your full card numbers, CVV, or UPI PIN on our servers.",
                ),
                (
                    "Communication Preferences",
                    "Transactional emails (order confirmations, invoices, tracking updates) are sent for active orders. Newsletter dispatches can be unsubscribed at any time.",
                ),
            ],
        },
        "terms": {
            "title": "Terms & Conditions",
            "eyebrow": "HOUSE TERMS",
            "intro": "Welcome to KALIA DORI. By browsing or purchasing from our platform, you agree to the following transparent terms.",
            "sections": [
                (
                    "Independent Cultural Craft House",
                    "KALIA DORI is an independent Puri-based cultural lifestyle brand celebrating Odisha heritage. We do not claim official affiliation with, or endorsement by, any temple trust or administration.",
                ),
                (
                    "Pricing, Stock & Order Confirmation",
                    "All prices are listed in Indian Rupees (INR). Inventory is reserved in real time during checkout and confirmed upon backend payment verification or COD confirmation.",
                ),
                (
                    "Governing Law",
                    "These terms are governed by the laws of India, with jurisdiction in Puri, Odisha.",
                ),
            ],
        },
    }
    data = policies.get(policy_type, policies["shipping"])
    return render(request, "core/policy.html", {"policy": data})


def faq(request):
    faqs = FAQItem.objects.filter(is_active=True)
    return render(request, "core/faq.html", {"faqs": faqs})


def robots_txt(request):
    lines = [
        "User-agent: *",
        "Allow: /",
        "Disallow: /dashboard/",
        "Disallow: /django-admin/",
        "Disallow: /cart/",
        "Disallow: /orders/checkout/",
        f"Sitemap: {request.build_absolute_uri('/sitemap.xml')}",
    ]
    return HttpResponse("\n".join(lines), content_type="text/plain")
