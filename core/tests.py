import hashlib
import hmac
import json
from decimal import Decimal
from django.conf import settings
from django.test import Client, TestCase
from django.urls import reverse
from accounts.models import User
from catalog.models import Category, NeemIdolDetail, Product, ProductVariant
from inventory.models import StockMovement
from orders.models import Order
from payments.models import PaymentTransaction
from promotions.models import Coupon


class KaliaDoriEcommerceTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.category = Category.objects.create(
            name="DARU — Neem Wood Idols", slug="daru", code="DARU"
        )
        self.product = Product.objects.create(
            category=self.category,
            name="Puri Neem Wood Jagannath Idol",
            slug="puri-neem-wood-jagannath-idol",
            sku="KD-TEST-001",
            description="Hand-carved seasoned neem wood idol.",
            base_price=Decimal("3000.00"),
            discount_price=Decimal("2500.00"),
            purchase_cost=Decimal("1200.00"),
        )
        self.neem = NeemIdolDetail.objects.create(
            product=self.product,
            artisan_info="Puri Master Carver",
            wood_provenance="Seasoned neem timber.",
        )
        self.variant = ProductVariant.objects.create(
            product=self.product,
            sku="KD-TEST-001-9IN",
            size="9 Inch",
            colour="Natural",
            stock_quantity=10,
        )
        self.coupon = Coupon.objects.create(
            code="PURI10",
            discount_type="PERCENT",
            discount_value=Decimal("10.00"),
            min_order_amount=Decimal("1000.00"),
        )
        self.customer = User.objects.create_user(
            username="patron@example.com",
            email="patron@example.com",
            password="StrongPassword123!",
            first_name="Subham",
        )
        self.staff = User.objects.create_user(
            username="staff@kaliadori.com",
            email="staff@kaliadori.com",
            password="StaffPassword123!",
            is_staff=True,
        )

    def test_registration_and_login(self):
        res = self.client.post(
            reverse("accounts:register"),
            {
                "first_name": "Meera",
                "last_name": "Das",
                "email": "meera@example.com",
                "phone": "9876543210",
                "password1": "ComplexPass123!",
                "password2": "ComplexPass123!",
            },
        )
        self.assertEqual(res.status_code, 302)
        self.assertTrue(User.objects.filter(email="meera@example.com").exists())

    def test_product_and_variants_catalogue(self):
        res = self.client.get(reverse("catalog:shop"))
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, self.product.name)
        res_pdp = self.client.get(self.product.get_absolute_url())
        self.assertEqual(res_pdp.status_code, 200)
        self.assertContains(res_pdp, "DARU PROVENANCE")

    def test_cart_operations_and_coupon_validation(self):
        res = self.client.post(
            reverse("cart:add_to_cart"),
            json.dumps({"variant_id": self.variant.id, "quantity": 2}),
            content_type="application/json",
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()["item_count"], 2)

        res_coupon = self.client.post(
            reverse("cart:apply_coupon"), {"code": "PURI10"}
        )
        self.assertEqual(res_coupon.status_code, 302)

    def test_cod_checkout_and_stock_reduction_and_cancellation(self):
        self.client.force_login(self.customer)
        self.client.post(
            reverse("cart:add_to_cart"),
            {"variant_id": self.variant.id, "quantity": 2},
        )
        res = self.client.post(
            reverse("orders:checkout"),
            {
                "shipping_full_name": "Subham Mohanty",
                "shipping_email": "patron@example.com",
                "shipping_phone": "9876543210",
                "shipping_address_line_1": "Grand Road, Puri",
                "shipping_city": "Puri",
                "shipping_state": "Odisha",
                "shipping_pincode": "752001",
                "billing_same_as_shipping": "on",
                "payment_method": "COD",
            },
        )
        self.assertEqual(res.status_code, 302)
        order = Order.objects.first()
        self.assertIsNotNone(order)
        self.assertEqual(order.status, "CONFIRMED")
        self.variant.refresh_from_db()
        self.assertEqual(self.variant.stock_quantity, 8)
        self.assertTrue(StockMovement.objects.filter(variant=self.variant, movement_type="SALE").exists())

        # Cancel order and verify restock
        self.client.post(reverse("orders:cancel_order", args=[order.order_number]))
        order.refresh_from_db()
        self.variant.refresh_from_db()
        self.assertEqual(order.status, "CANCELLED")
        self.assertEqual(self.variant.stock_quantity, 10)

    def test_razorpay_backend_verification_and_duplicate_prevention(self):
        self.client.force_login(self.customer)
        self.client.post(
            reverse("cart:add_to_cart"),
            {"variant_id": self.variant.id, "quantity": 1},
        )
        res = self.client.post(
            reverse("orders:checkout"),
            {
                "shipping_full_name": "Subham Mohanty",
                "shipping_email": "patron@example.com",
                "shipping_phone": "9876543210",
                "shipping_address_line_1": "Grand Road",
                "shipping_city": "Puri",
                "shipping_state": "Odisha",
                "shipping_pincode": "752001",
                "billing_same_as_shipping": "on",
                "payment_method": "RAZORPAY",
            },
        )
        self.assertEqual(res.status_code, 200)
        order = Order.objects.first()
        tx = PaymentTransaction.objects.get(order=order)
        self.variant.refresh_from_db()
        self.assertEqual(self.variant.reserved_quantity, 1)

        # Invalid signature rejected
        bad_res = self.client.post(
            reverse("payments:razorpay_verify"),
            json.dumps({
                "order_number": order.order_number,
                "razorpay_order_id": tx.razorpay_order_id,
                "razorpay_payment_id": "pay_test_123",
                "razorpay_signature": "invalid_sig",
            }),
            content_type="application/json",
        )
        self.assertEqual(bad_res.status_code, 400)

        # Valid HMAC signature succeeds
        pay_id = "pay_test_999"
        sig = hmac.new(
            settings.RAZORPAY_KEY_SECRET.encode("utf-8"),
            f"{tx.razorpay_order_id}|{pay_id}".encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
        ok_res = self.client.post(
            reverse("payments:razorpay_verify"),
            json.dumps({
                "order_number": order.order_number,
                "razorpay_order_id": tx.razorpay_order_id,
                "razorpay_payment_id": pay_id,
                "razorpay_signature": sig,
            }),
            content_type="application/json",
        )
        self.assertEqual(ok_res.status_code, 200)
        order.refresh_from_db()
        self.variant.refresh_from_db()
        self.assertEqual(order.payment_status, "PAID")
        self.assertEqual(order.status, "CONFIRMED")
        self.assertEqual(self.variant.stock_quantity, 9)
        self.assertEqual(self.variant.reserved_quantity, 0)

        # Duplicate payment verification is idempotent and does NOT double-deduct stock
        dup_res = self.client.post(
            reverse("payments:razorpay_verify"),
            json.dumps({
                "order_number": order.order_number,
                "razorpay_order_id": tx.razorpay_order_id,
                "razorpay_payment_id": pay_id,
                "razorpay_signature": sig,
            }),
            content_type="application/json",
        )
        self.assertEqual(dup_res.status_code, 200)
        self.variant.refresh_from_db()
        self.assertEqual(self.variant.stock_quantity, 9)

    def test_admin_dashboard_permissions(self):
        self.client.force_login(self.customer)
        res_cust = self.client.get(reverse("dashboard:overview"))
        self.assertEqual(res_cust.status_code, 302)

        self.client.force_login(self.staff)
        res_staff = self.client.get(reverse("dashboard:overview"))
        self.assertEqual(res_staff.status_code, 200)
