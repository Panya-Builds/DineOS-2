# DineOS: The Operating System for Modern Restaurants
## Run the backend
    cd backend && python -m venv .venv && . .venv/bin/activate
    pip install -r requirements.txt
    export DEBUG=1            # SQLite unless DATABASE_URL is set
    python manage.py migrate && python manage.py test core
    python manage.py runserver
## API (Bearer token)
POST /api/auth/{register,login,refresh}/ (login field `username` = email), GET /api/auth/me/,
GET|PATCH /api/restaurants/{id}/, CRUD /api/restaurants/{id}/{categories,items}/
## Layout
backend/ (Django API), frontend/ (Next.js, next phases)
## Deployment
Set the variables in .env.example, use managed PostgreSQL with daily backups, serve over HTTPS.
## Phases
1 foundation (done) · 2 onboarding, tables, QR, staff · 3 customer menu, orders · 4 dashboards, real-time · 5 analytics, hardening · 6 deploy
