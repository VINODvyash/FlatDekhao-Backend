# FlatDekhao backend: status and roadmap

## Where the project stands

| Area | Status |
|---|---|
| Core API (accounts, properties, inquiries, favorites) | Done and tested |
| Authentication and authorization | Done (JWT rotation, logout, change password, ownership checks, roles) |
| Input validation and upload safety | Done |
| Automated tests | 137 API tests, about 93% coverage |
| CI/CD checks | Done (lint, tests, security scans, Docker build) |
| Monitoring (health, metrics, dashboards, alerts, logs, Sentry) | Done, needs a real deployment to prove |
| Containerisation | Done (Dockerfile + compose; compose file validated, image build runs in CI) |
| Deployment | Not done |
| Email, password reset, email verification | Not done |
| Media storage for production | Not done (files live on a local volume) |
| Search at scale, caching, background jobs | Not done |

## Next steps, in order

### Step 1: Deploy it (1 to 2 days)
- [ ] Pick a host (Render, Railway, Fly.io, or a VPS with Caddy/nginx for HTTPS).
- [ ] Set `DEBUG=False`, a new `SECRET_KEY`, `ALLOWED_HOSTS`, `ADMIN_URL`, `BEHIND_PROXY=True`, `REDIS_URL`, PostgreSQL variables.
- [ ] Put HTTPS in front (the app redirects HTTP and sends HSTS).
- [ ] Open `/health/ready/` from the load balancer; scrape `/metrics` with `METRICS_TOKEN`.
- [ ] Rotate every credential that was ever committed (`admin123`, the old secret keys).

### Step 2: Real media storage (half a day)
- [ ] Move uploads to S3 / Cloudinary (`django-storages` or `django-cloudinary-storage`), because containers lose local files on redeploy.
- [ ] Generate thumbnails so listing pages load fast.

### Step 3: Accounts people expect (1 to 2 days)
- [ ] Email verification and password reset (needs an email provider).
- [ ] Optional: login with Google.
- [ ] Profile update endpoint and profile image upload.

### Step 4: Product features (3 to 5 days)
- [ ] Owner can see and mark inquiries as handled; email the owner on a new inquiry (background task).
- [ ] Property moderation by admins (approve before listing).
- [ ] Location search (latitude/longitude, "near me") and saved searches.
- [ ] Rent vs sale specific fields (deposit, availability date, floor, age of property).

### Step 5: Performance and scale (as traffic grows)
- [ ] Celery + Redis for emails and thumbnails.
- [ ] Cache the public listing endpoint (short TTL) and add `ETag`s.
- [ ] PostgreSQL full-text search (or Meilisearch/Elasticsearch) instead of `icontains`.
- [ ] Load test with Locust or k6 and set the latency alert thresholds from real numbers.

### Step 6: Operations
- [ ] Alertmanager (or Grafana alerting) to send the Prometheus alerts to email / Slack / WhatsApp.
- [ ] Log shipping to Loki / ELK / CloudWatch and a "trace by X-Request-ID" saved query.
- [ ] Database backups with a tested restore.
- [ ] Staging environment that deploys from `main`; production deploys from tags.
- [ ] OpenTelemetry tracing if the system grows beyond one service.
- [ ] Upgrade Django to 6.1 once `django-prometheus` supports it (it caps Django below 6.1 today).

### Step 7: API quality
- [ ] Version the API (`/api/v1/`).
- [ ] Publish the OpenAPI schema and a Postman collection; add example requests.
- [ ] Contract tests for the frontend.
