# Metadars (متادرس) Backend

Modular-monolith Django 5 + DRF backend for the Metadars educational consulting platform.

## Local Quickstart
1. `cp .env.example .env`
2. `docker compose up -d --build`
3. `docker compose exec web python manage.py migrate`
4. `docker compose exec web python manage.py seed_metadars`
5. Open Swagger UI: `http://localhost:8000/api/docs/`

## Running Tests & Linter
- `docker compose exec web ruff check .`
- `docker compose exec web pytest`