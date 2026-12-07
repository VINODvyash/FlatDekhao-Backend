# FlatDekhao - Real Estate Backend API

## Overview

FlatDekhao is a Real Estate Backend Application built using Django and Django REST Framework.

The platform allows property owners to list properties, upload images, manage inquiries, and track property status. Customers can browse properties, search and filter listings, and submit inquiries.

This project demonstrates backend engineering concepts such as authentication, authorization, CRUD operations, REST APIs, filtering, media handling, and database relationships.

---

## Tech Stack

* Python 3
* Django
* Django REST Framework (DRF)
* JWT Authentication (SimpleJWT)
* SQLite
* Git & GitHub

---

## Features

### Authentication

* User Registration (owner / tenant)
* User Login (JWT access + refresh token, rate limited)
* Refresh-token rotation with blacklisting
* Logout (revokes the refresh token)
* Change Password (revokes all existing sessions)
* User Profile API

### Property Management

* Create Property
* Update Property
* Delete Property
* Property Detail
* Property Listing
* Property Images Upload

### Search & Filtering

* Search by Title
* Search by City
* Search by Sector
* Filter by State
* Filter by City
* Filter by Property Type and Listing Type (rent / sale)
* Filter by Price Range (`min_price`, `max_price`)
* Sort by Price or Latest (`sort=price_low|price_high|newest|oldest`)
* Pagination (`page`, `page_size`, max 50)

### Inquiry Management

* Create Inquiry
* View All Inquiries
* View Owner Inquiries

### Owner Dashboard

* Total Properties
* Available Properties
* Sold Properties
* Total Inquiries

### Property Status

* Mark Property as Sold

---

## Project Structure

flat_dekhao/

accounts/

* Custom User Model
* Authentication APIs

properties/

* Property Model
* Property Images
* Search & Filters
* Dashboard APIs

inquiries/

* Inquiry Management

favorites/

* Save / remove favourite properties

core/

* Project Settings
* URL Routing

---

## API Endpoints

### Accounts

POST /api/accounts/register/

POST /api/accounts/login/

POST /api/accounts/token/refresh/   (returns a NEW refresh token; the old one stops working)

POST /api/accounts/logout/   body: {"refresh": "<token>"}

POST /api/accounts/change-password/   body: {"old_password": "...", "new_password": "..."}

GET /api/accounts/profile/

---

### Properties

GET /api/properties/?search=&state=&city=&area=&property_type=&listing_type=&min_price=&max_price=&sort=&page=&page_size=

GET /api/properties/<id>/

POST /api/properties/create/

PUT|PATCH /api/properties/update/<id>/

DELETE /api/properties/delete/<id>/

POST /api/properties/upload-image/

PUT /api/properties/sold/<id>/

GET /api/properties/dashboard/

---

### Inquiries

POST /api/inquiries/create/   (public, rate limited)

GET /api/inquiries/   (authenticated: your own; admins: all)

GET /api/inquiries/my/

---

### Favorites

POST /api/favorites/add/<property_id>/

GET /api/favorites/

DELETE /api/favorites/remove/<property_id>/

---

### API docs (DEBUG only)

GET /swagger/

---

## Database Relationships

User
|
└── Property
|
├── PropertyImage
|
└── Inquiry

---

## Setup

```bash
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env        # edit values
python manage.py migrate
python manage.py runserver
```

Roles: `owner` and `tenant` can self-register; only owners (and admins) can create listings. `admin` accounts are created with `createsuperuser` / the Django admin.

## Security

* JWT access tokens last 30 min; refresh tokens rotate on every use and are blacklisted after use, on logout and on password change
* Passwords validated (min 10 chars, not common / numeric / similar to username)
* Roles enforced: self-registration is owner/tenant only, only owners can create listings
* Object-level ownership checks on update, delete, mark-sold and image upload; `owner` is always taken from the token
* Customer inquiries are visible only to the owner of the property (or an admin)
* Rate limiting: global per-IP limits plus tighter limits on login, register, inquiries, uploads and password change
* Uploads: JPEG / PNG / WebP only, real format verified, max 5 MB and 8000 px per side, max 10 per property, stored under random file names
* Secrets and settings come from environment variables; the app refuses to start with `DEBUG=False` and no `SECRET_KEY`
* Production: JSON-only API, HTTPS redirect, HSTS, secure cookies, `X-Frame-Options: DENY`, `nosniff`, configurable admin URL, request size limits
* Dependencies are pinned to versions that pass `pip-audit`; re-run it regularly:

```bash
pip install pip-audit bandit
pip-audit -r requirements.txt
bandit -r accounts properties inquiries favorites core -x "*/tests.py,*/migrations/*"
DEBUG=False SECRET_KEY=... ALLOWED_HOSTS=example.com python manage.py check --deploy
```

## Testing

```bash
python manage.py test
```

The suite uses DRF's `APITestCase` and covers authentication (login, refresh, invalid tokens), authorization (owner-only update/delete/sold, role checks), validation (400s), not-found (404s), data isolation between users, filtering / search / sorting / pagination, image upload rules, rate limiting, token rotation / logout / password-change revocation, upload hardening, security headers, and N+1 query protection.

---

## Learning Outcomes

During this project I learned:

* Django Models
* Serializers
* REST APIs
* JWT Authentication
* Permissions
* Query Filtering
* File Uploads
* Database Relationships
* Error Handling
* Git & GitHub Workflow

---

## Future Enhancements

* Favorites System
* Email Notifications
* PostgreSQL
* Docker
* AWS Deployment
* Redis
* Celery

---

## Author

Vinod Vyash

Backend Developer (Django & Python)

