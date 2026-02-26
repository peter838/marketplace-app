# Marketplace Apps Platform

A serverless platform for third-party app integrations with SourceSage marketplace platforms.

## Architecture

### AWS Infrastructure
| Service | Purpose |
|---------|---------|
| **CloudFront** | CDN for React frontend |
| **S3** | Static website hosting |
| **API Gateway** | HTTP API for Lambda |
| **Lambda** | FastAPI serverless backend |
| **RDS MySQL** | Primary database |
| **ElastiCache Redis** | Caching & task queue |
| **S3** | File storage (logos, screenshots) |
| **CodePipeline** | CI/CD automation |

### Tech Stack

#### Backend
- **Framework:** FastAPI (Python 3.11)
- **Runtime:** AWS Lambda (Mangum adapter)
- **API:** API Gateway HTTP API
- **Task Queue:** Celery + Redis

#### Frontend
- **Framework:** React 18 + Vite
- **Build:** Static SPA for CloudFront
- **UI:** Tailwind CSS + shadcn/ui

#### Database
- **Primary:** AWS RDS MySQL 8.0
- **Cache:** ElastiCache Redis
- **Migrations:** Alembic

## Project Structure

```
marketplace-apps/
├── backend/                 # FastAPI Lambda backend
│   ├── app/
│   │   ├── api/            # API routes
│   │   ├── models/         # SQLAlchemy models (MySQL)
│   │   ├── services/       # Business logic
│   │   ├── core/           # Config, auth
│   │   └── main.py         # Lambda handler
│   ├── alembic/            # Database migrations
│   ├── tests/              # Pytest tests
│   ├── requirements.txt
│   └── Dockerfile          # Lambda container
├── frontend/               # React SPA
│   ├── src/
│   │   ├── components/     # React components
│   │   ├── pages/          # Route pages
│   │   ├── lib/            # API clients, utils
│   │   └── App.tsx
│   ├── public/
│   ├── index.html
│   └── vite.config.ts
├── infrastructure/         # Terraform / CDK
│   ├── terraform/          # AWS resources
│   └── scripts/            # Deploy scripts
├── .github/
│   └── workflows/          # CI/CD pipelines
│       ├── backend-deploy.yml
│       └── frontend-deploy.yml
├── database/
│   └── schema.sql          # MySQL schema
└── docker-compose.yml      # Local development
```

## Local Development

### Prerequisites
- Python 3.11+
- Node.js 18+
- Docker & Docker Compose
- AWS CLI configured

### Start Local Stack
```bash
docker-compose up -d
# MySQL, Redis running locally
```

### Backend
```bash
cd backend
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

### Frontend
```bash
cd frontend
npm install
npm run dev
```

## CI/CD GitHub Actions

### Backend Deployment
- **Trigger:** Push to `master` branch
- **Steps:**
  1. Run tests (pytest)
  2. Build Docker image
  3. Push to ECR
  4. Deploy Lambda function
  5. Run database migrations

### Frontend Deployment
- **Trigger:** Push to `master` branch
- **Steps:**
  1. Run tests (vitest)
  2. Build static assets
  3. Sync to S3
  4. Invalidate CloudFront cache

## AWS Deployment

### Prerequisites
1. AWS account with CLI access
2. Terraform installed
3. GitHub secrets configured:
   - `AWS_ACCESS_KEY_ID`
   - `AWS_SECRET_ACCESS_KEY`
   - `AWS_REGION`
   - `DATABASE_URL`

### Deploy Infrastructure
```bash
cd infrastructure/terraform
terraform init
terraform apply
```

### Manual Deploy
```bash
# Backend
./scripts/deploy-backend.sh

# Frontend
./scripts/deploy-frontend.sh
```

## Environment Variables

### Backend (.env)
```
DATABASE_URL=mysql+aiomysql://user:pass@host:3306/marketplace_apps
REDIS_URL=redis://host:6379/0
SECRET_KEY=your-secret-key
AWS_REGION=ap-southeast-1
```

### Frontend (.env)
```
VITE_API_URL=https://api.yourdomain.com
VITE_COGNITO_CLIENT_ID=xxx
```

## API Documentation

Once deployed:
- Swagger UI: `https://api.yourdomain.com/docs`
- ReDoc: `https://api.yourdomain.com/redoc`

## Database Schema

See `database/schema-mysql.sql` for full MySQL schema.

Key tables:
- `apps` - App registry
- `app_categories` - Categories
- `capabilities` - API/webhook/OAuth configs
- `api_credentials` - Client credentials
- `product_push_configs` - Supplier sync settings

## License

GPL-3.0
