# DineOS: The Operating System for Modern Restaurants
## Run the backend
    cd backend && python -m venv .venv && . .venv/bin/activate
    pip install -r requirements.txt
    docker compose up -d      # local PostgreSQL 16 (development password only)
    export DEBUG=1            # PowerShell: $env:DEBUG="1"
    python manage.py migrate && python manage.py test core
    python manage.py runserver
## API (Bearer token)
POST /api/auth/{register,login,refresh}/ (login field `username` = email), GET /api/auth/me/,
GET|PATCH /api/restaurants/{id}/, CRUD /api/restaurants/{id}/{categories,items}/
Phase 2: tables CRUD, tables/{id}/{qr,rotate}/, invites/, staff/, onboarding/, POST /api/auth/accept-invite/, GET /api/public/tables/{token}/
## Layout
backend/ (Django API), frontend/ (Next.js, next phases)
## Deployment
Set the variables in .env.example, use managed PostgreSQL with daily backups, serve over HTTPS.
## Phases
1 foundation (done) · 2 tables, QR, staff APIs (done; onboarding screens pending) · 3 customer menu, orders · 4 dashboards, real-time · 5 analytics, hardening · 6 deploy

## Run the pilot build
    cd backend && python manage.py migrate && python manage.py demo && python manage.py runserver
    cd frontend && npm install && npm run dev      # second terminal
Staff screen: http://localhost:3000/staff
## Production
Backend: DEBUG=0, then `python manage.py migrate` and `gunicorn config.wsgi`. Frontend: set API_URL at build time, `npm run build && npm start`.
Use HTTPS and managed PostgreSQL with daily backups.

Owners: register at /register/, then set up at /admin/.
