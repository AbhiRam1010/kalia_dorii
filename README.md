# KALIA DORI — Puri Heritage Cultural E-Commerce Platform

> **"Rooted in Faith. Crafted in Puri."**

A production-ready Django 5.x e-commerce platform for **KALIA DORI**, celebrating Puri heritage across four collections:
- **DARU** — Pure Seasoned Neem Wood Idols (with wood provenance & artisan records)
- **ARADHANA** — Brass Puja Essentials & Shankha
- **VASTRA** — Traditional Puri Handloom Clothing
- **THE CULTURE EDIT** — Contemporary Gen-Z Streetwear

## Tech Stack
- **Backend:** Python 3.12+, Django 5.2, Django REST Framework, ReportLab (PDF Invoices)
- **Payments:** Razorpay (UPI, Cards, NetBanking, Wallets + Webhooks + HMAC-SHA256 verification) & Cash on Delivery
- **Database:** SQLite (local dev) / PostgreSQL (`DATABASE_URL` in production)
- **Media & Static:** WhiteNoise, Pillow, optional Cloudinary storage

## Quick Start (Local Development)

```powershell
cd C:\Users\abhir\.gemini\antigravity\scratch\kalia_dori
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py seed_kalia_dori
.\.venv\Scripts\python.exe manage.py runserver
```

- **Storefront:** `http://127.0.0.1:8000/`
- **Custom Admin Studio:** `http://127.0.0.1:8000/dashboard/` (Demo staff login: `admin@kaliadori.com` / `KaliaDoriAdmin2026!`)
- **Sitemap:** `http://127.0.0.1:8000/sitemap.xml`

## Running Tests

```powershell
.\.venv\Scripts\python.exe manage.py test
```
