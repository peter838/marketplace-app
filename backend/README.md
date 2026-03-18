# Marketplace APP Backend

Serverless FastAPI backend for the Marketplace App platform.

## Quick Start

1. **Setup virtual environment:**
```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

2. **Initialize database:**
```bash
python init_db.py
```

3. **Run the server:**
```bash
python -m uvicorn app.main:app --reload --port 8000
```

4. **Visit:**
- API docs: http://localhost:8000/docs
- Health: http://localhost:8000/health

## Install Flow APIs

The following endpoints are now available:

- `POST /api/marketplace/apps/{slug}/install` - Install an app
- `DELETE /api/marketplace/apps/{slug}/install` - Uninstall an app
- `GET /api/marketplace/my-installs` - Get user's installed apps
- `GET /api/marketplace/apps/{slug}/install-status` - Check install status

## Testing

Run tests:
```bash
pytest test_install_service.py -v
pytest test_install_api.py -v
```

Manual verification:
```bash
python manual_install_test.py
```

## Database

- SQLite for development (auto-created in `marketplace.db`)
- MySQL for production (configure in `.env`)

See `DEVELOPMENT.md` for detailed setup instructions.
