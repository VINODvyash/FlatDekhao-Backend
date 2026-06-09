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

* User Registration
* User Login
* JWT Access Token
* JWT Refresh Token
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
* Filter by Property Type
* Filter by Price Range
* Sort by Price
* Sort by Latest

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

* Future Feature

core/

* Project Settings
* URL Routing

---

## API Endpoints

### Accounts

POST /api/accounts/register/

POST /api/accounts/login/

POST /api/accounts/token/refresh/

GET /api/accounts/profile/

---

### Properties

GET /api/properties/

GET /api/properties/<id>/

POST /api/properties/create/

PUT /api/properties/update/<id>/

DELETE /api/properties/delete/<id>/

POST /api/properties/upload-image/

PUT /api/properties/sold/<id>/

GET /api/properties/dashboard/

---

### Inquiries

POST /api/inquiries/create/

GET /api/inquiries/

GET /api/inquiries/my/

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

