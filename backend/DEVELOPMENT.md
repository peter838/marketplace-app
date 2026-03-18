# Backend Development Guide

## Setup

### Prerequisites
- Python 3.11+
- Redis (optional, for rate limiting)
- SQLite (included in requirements)

### Install Dependencies
```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### Environment Variables
Copy `.env.example` to `.env` and configure as needed:
```bash
cp .env.example .env
```

### Database Setup
```bash
# Initialize database (creates tables)
python init_db.py

# Run database migrations
alembic upgrade head
```

### Start Server
```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

API will be available at `http://localhost:8000`

## Running Tests
```bash
# Unit tests
python -m pytest test_install_service.py -v

# API tests
python -m pytest test_install_api.py -v

# All tests
python -m pytest -v
```

## Project Structure
```
backend/
├── app/
│   ├── __init__.py
│   ├── main.py              # FastAPI app entry point
│   ├── core/                # Core configuration and utilities
│   │   ├── config.py
│   │   ├── security.py
│   │   └── logging.py
│   ├── api/                 # API endpoints
│   │   ├── __init__.py
│   │   ├── marketplace.py   # Marketplace endpoints
│   │   └── install.py       # Install endpoints
│   ├── schemas/             # Pydantic schemas
│   │   ├── __init__.py
│   │   ├── marketplace.py
│   │   └── install.py
│   ├── services/            # Business logic
│   │   ├── __init__.py
│   │   ├── marketplace_service.py
│   │   └── install_service.py
│   ├── models/              # Database models
│   │   ├── __init__.py
│   │   ├── app.py
│   │   ├── install.py
│   │   └── category.py
│   └── database/            # Database connection
│       └── __init__.py
├── database/
│   ├── migrations/          # Alembic migrations
│   └── schema-mysql.sql     # MySQL schema
├── test_*.py                # Test files
├── init_db.py               # Database initialization script
├── alembic.ini              # Alembic configuration
├── .env                     # Environment variables
├── requirements.txt         # Python dependencies
├── alembic.ini              # Alembic config
└── README.md
```

## API Endpoints

### Marketplace
- `GET /api/marketplace/apps` - List published apps
- `GET /api/marketplace/apps/{slug}` - Get app details
- `GET /api/marketplace/categories` - List categories
- `GET /api/marketplace/apps/{slug}/stats` - Get app statistics

### Install Flow
- `POST /api/marketplace/apps/{app_slug}/install` - Install an app
- `DELETE /api/marketplace/apps/{app_slug}/install` - Uninstall an app
- `GET /api/marketplace/my-installs` - Get user's installed apps
- `GET /api/marketplace/apps/{app_slug}/install-status` - Check install status

## Development

### Adding a New Endpoint
1. Create schema in `app/schemas/`
2. Create service method in `app/services/`
3. Create endpoint in `app/api/`
4. Update documentation

### Running Migrations
```bash
# Create new migration
alembic revision --autogenerate -m "description"

# Apply migrations
alembic upgrade head

# Rollback migration
alembic downgrade -1
```

## Testing

### Test Files
- `test_install_service.py` - Unit tests for install service
- `test_install_api.py` - API endpoint tests

### Running Specific Tests
```bash
# Service tests only
python -m pytest test_install_service.py -v

# API tests only
python -m pytest test_install_api.py -v
```
