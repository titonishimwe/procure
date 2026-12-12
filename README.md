# Digital Procurement Ecosystem

**Tagline:** *From Tender to Delivery. All in One.*

A clean, modular B2B procurement web application built with **Python Django**, **Bootstrap 5**, **Bootstrap Icons**, and **ReportLab**, connecting **Bidders / Tenderers** with **Producers / Suppliers** for transparent product discovery, side-by-side price & specification comparison, and structured Request for Quotation (RFQ) & official Quotation management.

---

## Core Workflow

1. **Supplier creates account** and registers their business profile.
2. **Supplier lists products/services** with prices, descriptions, technical specifications, stock availability, and images.
3. **Administrator moderates** product listings and verifies suppliers.
4. **Bidder searches & filters** approved products across categories, brands, locations, and price ranges.
5. **Bidder compares prices & specifications** side by side across multiple suppliers.
6. **Bidder submits RFQs** to one or multiple suppliers.
7. **Supplier responds** with an official itemized quotation (unit prices, delivery costs, taxes, validity, and terms).
8. **Bidder reviews, compares, downloads PDF quotations**, and accepts the best offer.

---

## Project Architecture

```text
PROCURE/
├── manage.py
├── requirements.txt
├── .env.example
├── README.md
├── config/          # Settings, root URLs, validators, ASGI/WSGI
├── accounts/        # Custom User (BIDDER/SUPPLIER/ADMIN), BidderProfile, auth & role permissions
├── suppliers/       # SupplierProfile, public directory, supplier profile management
├── products/        # ProductCategory, Product, ProductImage, search, comparison & CSV export
├── quotations/      # RFQ, RFQItem, Quotation, QuotationItem, comparison & ReportLab PDF export
├── notifications/   # In-app notifications & optional email alerts
├── dashboard/       # Role-based dashboards & custom Admin platform management
├── templates/       # Bootstrap 5 responsive templates & reusable includes
├── static/          # Custom CSS, JS interactivity, SVG logo
└── media/           # Uploaded product images, company logos, and attachments
```

---

## Database ER Diagram

```mermaid
erDiagram
    User ||--o| BidderProfile : "has"
    User ||--o| SupplierProfile : "owns"
    User ||--o{ RFQ : "submits"
    User ||--o{ Quotation : "receives"
    User ||--o{ Notification : "receives"

    SupplierProfile ||--o{ Product : "lists"
    SupplierProfile ||--o{ RFQ : "receives"
    SupplierProfile ||--o{ Quotation : "issues"

    ProductCategory ||--o{ ProductCategory : "parent"
    ProductCategory ||--o{ Product : "categorizes"

    Product ||--o{ ProductImage : "has gallery"
    Product ||--o{ RFQItem : "referenced in"
    Product ||--o{ QuotationItem : "quoted in"

    RFQ ||--|{ RFQItem : "contains"
    RFQ ||--o{ Quotation : "answered by"
    RFQItem ||--o{ QuotationItem : "maps to"

    Quotation ||--|{ QuotationItem : "contains"
```

---

## Implemented URLs

| Area | URL Path | Purpose |
| :--- | :--- | :--- |
| Public Home | `/` | Hero search, categories, featured/recent products, featured suppliers |
| Registration | `/accounts/register/`, `/accounts/register/bidder/`, `/accounts/register/supplier/` | Role selection & registration |
| Authentication | `/accounts/login/`, `/accounts/logout/`, `/accounts/password-reset/`, `/accounts/password-change/` | Email login & password flows |
| User Profile | `/accounts/profile/` | Role-aware profile management |
| Suppliers | `/suppliers/`, `/suppliers/<slug>/`, `/suppliers/profile/edit/` | Directory, public profile, edit profile |
| Products | `/products/`, `/products/categories/`, `/products/<slug>/` | Search/filter/sort, categories, detail |
| Price Comparison | `/products/compare/`, `/products/compare/export/` | Side-by-side comparison & CSV export |
| Supplier Products | `/products/manage/`, `/products/manage/add/`, `/products/manage/<id>/edit/` | Supplier product CRUD |
| RFQs | `/quotations/rfq/create/`, `/quotations/my-rfqs/`, `/quotations/supplier/rfqs/`, `/quotations/rfq/<ref>/` | Submit, track, view, cancel/decline RFQs |
| Quotations & PDF | `/quotations/received/`, `/quotations/compare/`, `/quotations/<ref>/`, `/quotations/<ref>/pdf/`, `/quotations/<ref>/print/` | Submit, compare, accept/decline, PDF & print |
| Notifications | `/notifications/`, `/notifications/<id>/read/`, `/notifications/mark-all-read/` | In-app notifications |
| Dashboards | `/dashboard/`, `/dashboard/bidder/`, `/dashboard/supplier/`, `/dashboard/admin/` | Role-specific overview dashboards |
| Admin Management | `/dashboard/admin/users/`, `/dashboard/admin/suppliers/`, `/dashboard/admin/products/`, `/dashboard/admin/categories/`, `/dashboard/admin/rfqs/`, `/dashboard/admin/quotations/`, `/dashboard/admin/reports/`, `/dashboard/admin/settings/` | Daily platform administration |
| Django Admin | `/admin/` | Built-in Django admin backend |

---

## Local Development Setup

### 1. Prerequisites
- Python 3.11+ (tested on Python 3.15.3 with Django 6.1.4)
- Virtual environment (`venv` already present in workspace)

### 2. Install Dependencies
```powershell
.\venv\Scripts\python.exe -m pip install -r requirements.txt
```

### 3. Configure Environment Variables
Copy `.env.example` to `.env` (a local `.env` is already configured for SQLite development):
```powershell
Copy-Item .env.example .env
```

### 4. Apply Database Migrations & Seed Categories
```powershell
.\venv\Scripts\python.exe manage.py migrate
.\venv\Scripts\python.exe manage.py seed_categories
```

### 4b. (Optional) Populate Demo Data
To explore the platform locally with pre-populated bidders, suppliers, products, images, RFQs, and quotations:
```powershell
.\venv\Scripts\python.exe manage.py seed_demo_data
```
Demo credentials (local development only):
- **Admin**: `admin@procure.local` / `AdminPass123!`
- **Bidder**: `procurement@horizonbuilders.rw` / `BidderPass123!`
- **Supplier**: `sales@cimerwadistributors.rw` / `SupplierPass123!` (or `info@technovaltd.rw`)

### 5. Create a Platform Administrator (Superuser)
```powershell
.\venv\Scripts\python.exe manage.py createsuperuser
```

### 6. Collect Static Files (Optional locally, required in production)
```powershell
.\venv\Scripts\python.exe manage.py collectstatic --noinput
```

### 7. Run the Development Server
```powershell
.\venv\Scripts\python.exe manage.py runserver
```
Open `http://127.0.0.1:8000/` in your browser.

---

## Production Notes (PostgreSQL)

1. Install PostgreSQL driver: `pip install "psycopg[binary]>=3.2"`.
2. In `.env`, set `DEBUG=False`, a strong `SECRET_KEY`, `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS`, and:
   ```ini
   DB_ENGINE=postgresql
   DB_NAME=digital_procurement
   DB_USER=postgres
   DB_PASSWORD=your-password
   DB_HOST=localhost
   DB_PORT=5432
   ```
3. Run `python manage.py migrate` and `python manage.py collectstatic`.

---

## Running Automated Tests

```powershell
.\venv\Scripts\python.exe manage.py test --verbosity=2
```

---

## Scope & Limitations

- Intentionally excludes payment processing, logistics/shipment tracking, ERP accounting, and government e-tendering integrations to keep the procurement workflow focused and easy to use.
- Email notifications default to Django's `console.EmailBackend` in local development; configure SMTP credentials in `.env` for live email delivery.
