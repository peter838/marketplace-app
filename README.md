# Marketplace Apps Platform

A platform for third-party app integrations with SourceSage marketplace platforms.

## Overview

Marketplace Apps enables developers to build, publish, and manage apps that integrate with SourceSage's marketplace ecosystem. Apps can request capabilities such as API access, webhooks, OAuth2.0 SSO, and product push functionality.

## Tech Stack

### Backend
- **Framework:** FastAPI (Python 3.11+)
- **Database:** PostgreSQL 15+
- **ORM:** SQLAlchemy 2.0
- **Migrations:** Alembic
- **Task Queue:** Celery + Redis
- **Authentication:** JWT + OAuth2

### Frontend
- **Framework:** Next.js 14 (App Router)
- **UI Library:** Tailwind CSS + shadcn/ui
- **State Management:** Zustand
- **API Client:** TanStack Query

## Project Structure

```
marketplace-apps/
├── backend/                 # FastAPI backend
│   ├── app/
│   │   ├── api/            # API routes
│   │   ├── models/         # Database models
│   │   ├── services/       # Business logic
│   │   ├── core/           # Config, auth, middleware
│   │   └── main.py         # Application entry
│   ├── alembic/            # Database migrations
│   └── requirements.txt
├── frontend/               # Next.js frontend
│   └── src/
│       ├── app/           # App Router pages
│       ├── components/    # React components
│       ├── lib/           # Utils, API clients
│       └── hooks/         # Custom hooks
├── database/              # SQL schemas, seeds
├── docs/                  # Documentation
└── docker-compose.yml     # Local development
```

## Features

### App Lifecycle
- Developer registration & app submission
- Admin approval workflow
- Version management & rollback
- Sandbox testing environment

### Capabilities
| Capability | Description |
|------------|-------------|
| `api_access` | REST API with scoped permissions |
| `webhook` | Real-time event notifications |
| `oauth2` | SSO integration |
| `product_push` | Supplier product sync |

### First App: Supplier Product Push
- Push products from supplier ERP to marketplace
- Field mapping & transformation
- Real-time inventory sync
- Order webhook notifications

## Quick Start

### Prerequisites
- Python 3.11+
- Node.js 18+
- PostgreSQL 15+
- Redis 7+

### Backend Setup
```bash
cd backend
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload
```

### Frontend Setup
```bash
cd frontend
npm install
npm run dev
```

### Docker (Recommended)
```bash
docker-compose up -d
```

## API Documentation

Once running, API docs available at:
- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc

## Database Schema

See `database/schema.sql` for full schema definition.

## Contributing

1. Fork the repository
2. Create a feature branch
3. Submit a pull request

## License

GPL-3.0
