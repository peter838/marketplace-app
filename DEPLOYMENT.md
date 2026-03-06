# Deployment Guide

## Prerequisites

- Python 3.11+
- Node.js 20+
- Vercel CLI (for deployment)
- Supabase account
- Redis (optional, for production caching)

## Environment Variables

### Backend (.env)
```bash
# Required
SUPABASE_URL=your_supabase_url
SUPABASE_KEY=your_supabase_anon_key
SUPABASE_SERVICE_KEY=your_supabase_service_key
SECRET_KEY=your_jwt_secret_key
ADMIN_API_KEY=your_admin_api_key

# Optional
REDIS_URL=redis://localhost:6379/0
SENTRY_DSN=your_sentry_dsn
ENVIRONMENT=production
LOG_LEVEL=INFO
```

### Frontend (.env)
```bash
VITE_API_URL=https://your-api-url.vercel.app
```

## Local Development

### Backend
```bash
cd backend
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

### Frontend
```bash
cd frontend
npm install
npm run dev
```

## Testing

### Backend
```bash
cd backend
pytest tests/ -v --cov=app
```

### Frontend
```bash
cd frontend
npm test
```

## Deployment

### Vercel (Recommended)

1. Install Vercel CLI:
```bash
npm i -g vercel
```

2. Login to Vercel:
```bash
vercel login
```

3. Deploy:
```bash
vercel --prod
```

### Manual Deployment

#### Backend
```bash
cd backend
pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

#### Frontend
```bash
cd frontend
npm install
npm run build
# Serve dist/ folder with your preferred static file server
```

## Database Migrations

Using Alembic:
```bash
cd backend
alembic revision --autogenerate -m "Description"
alembic upgrade head
```

## Monitoring

- Health checks: `/health`, `/health/ready`, `/health/live`
- Metrics: `/metrics` (Prometheus format)
- Logs: Structured JSON logging in production

## Security Checklist

- [ ] Change default SECRET_KEY
- [ ] Set strong ADMIN_API_KEY
- [ ] Enable HTTPS
- [ ] Configure CORS properly
- [ ] Set up rate limiting
- [ ] Enable Sentry for error tracking
- [ ] Review CSP headers
- [ ] Rotate API keys regularly

## Troubleshooting

### Common Issues

1. **Database connection errors**: Check SUPABASE_URL and keys
2. **CORS errors**: Verify CORS_ORIGINS in backend config
3. **Rate limiting**: Check RATE_LIMIT_STORAGE_URL
4. **Cache errors**: Verify Redis connection if using Redis

### Support

For issues, check:
1. Application logs
2. Sentry error tracking
3. Health check endpoints
4. Metrics endpoint
