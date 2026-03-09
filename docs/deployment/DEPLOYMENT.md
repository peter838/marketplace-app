# Deployment Guide

## Prerequisites

- Python 3.11+
- Node.js 20+
- Vercel CLI (for deployment)
- Supabase account
- Redis (optional, for production caching)
- Terraform (optional, for infrastructure)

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
ADMIN_IP_ALLOWLIST=10.0.0.0/8,192.168.1.0/24
OTLP_ENDPOINT=https://your-otel-collector.com
```

### Frontend (.env)
```bash
VITE_API_URL=https://your-api-url.vercel.app
VITE_ENVIRONMENT=production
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

### Docker Compose (Full Stack)
```bash
# Start all services
docker-compose up -d

# View logs
docker-compose logs -f

# Stop services
docker-compose down
```

## Testing

### Backend
```bash
cd backend
pytest tests/ -v --cov=app

# Run specific test file
pytest tests/test_security.py -v

# Run with coverage report
pytest tests/ --cov=app --cov-report=html
```

### Frontend
```bash
cd frontend
npm test

# Run with coverage
npm test -- --coverage

# Run E2E tests
npm run test:e2e
```

## Deployment

### Option 1: Vercel CLI (Quick)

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
# Deploy backend
cd backend
vercel --prod

# Deploy frontend
cd frontend
vercel --prod
```

### Option 2: Terraform (Infrastructure as Code)

1. Configure variables:
```bash
cd infrastructure/terraform
cp terraform.tfvars.example terraform.tfvars
# Edit terraform.tfvars with your values
```

2. Initialize Terraform:
```bash
terraform init
```

3. Plan deployment:
```bash
terraform plan
```

4. Apply deployment:
```bash
terraform apply
```

### Option 3: GitHub Actions (CI/CD)

The repository includes GitHub Actions workflows for automated deployment:

1. Push to `main` branch triggers staging deployment
2. Create a release tag triggers production deployment
3. Pull requests trigger preview deployments

Configure secrets in GitHub:
- `VERCEL_TOKEN`
- `VERCEL_ORG_ID`
- `VERCEL_PROJECT_ID`
- `SUPABASE_ACCESS_TOKEN`

## Database Migrations

Using Alembic:
```bash
cd backend

# Create new migration
alembic revision --autogenerate -m "Description"

# Apply migrations
alembic upgrade head

# Rollback one migration
alembic downgrade -1

# View current version
alembic current
```

## Monitoring

### Health Checks
- Basic: `/health`
- Readiness: `/health/ready`
- Liveness: `/health/live`
- Detailed: `/health/detailed`

### Metrics
- Prometheus: `/metrics`
- Tracing: OpenTelemetry integration
- Logs: Structured JSON logging in production

### Alerts
Configure alerts in your monitoring system:
- High error rate (>1%)
- High latency (p99 > 500ms)
- Low cache hit rate (< 80%)
- Database connection issues

## Security Checklist

### Pre-Deployment
- [ ] Change default SECRET_KEY
- [ ] Set strong ADMIN_API_KEY
- [ ] Enable HTTPS
- [ ] Configure CORS properly
- [ ] Set up rate limiting
- [ ] Enable Sentry for error tracking
- [ ] Review CSP headers
- [ ] Rotate API keys regularly
- [ ] Configure IP allowlist for admin
- [ ] Enable RLS policies in database

### Post-Deployment
- [ ] Verify health endpoints
- [ ] Test API endpoints
- [ ] Check security headers
- [ ] Verify rate limiting
- [ ] Test error handling
- [ ] Monitor logs for errors

## Blue-Green Deployment

For zero-downtime deployments:

```bash
# 1. Deploy to "green" environment
vercel --target=production --meta version=green

# 2. Run smoke tests
./scripts/smoke-tests.sh

# 3. Switch traffic (using Vercel dashboard or CLI)
vercel promote green-deployment-url

# 4. Monitor for issues
# If issues detected, rollback immediately
vercel rollback
```

## Rollback Procedures

### Quick Rollback
```bash
# Rollback to previous deployment
vercel rollback

# Or rollback to specific deployment
vercel rollback [deployment-id]
```

### Database Rollback
```bash
# Rollback migrations
alembic downgrade -1

# Or restore from backup
psql $SUPABASE_URL < backup_YYYYMMDD.sql
```

## Troubleshooting

### Common Issues

1. **Database connection errors**
   - Check SUPABASE_URL and keys
   - Verify network access
   - Check connection pool settings

2. **CORS errors**
   - Verify CORS_ORIGINS in backend config
   - Check frontend API URL
   - Ensure credentials flag is set

3. **Rate limiting**
   - Check RATE_LIMIT_STORAGE_URL
   - Verify Redis connection
   - Review rate limit headers

4. **Cache errors**
   - Verify Redis connection if using Redis
   - Check cache TTL settings
   - Review cache key patterns

5. **Build failures**
   - Check Node.js version (20+)
   - Clear node_modules and reinstall
   - Check for TypeScript errors

### Debug Commands

```bash
# Check Vercel logs
vercel logs --all

# Check deployment status
vercel list

# Inspect environment variables
vercel env ls

# Test API locally
curl http://localhost:8000/health/detailed

# Test with production data
vercel env pull .env.production.local
```

## Performance Optimization

### Before Deployment
1. Run Lighthouse audit
2. Check bundle size
3. Verify image optimization
4. Test with throttled connection

### After Deployment
1. Monitor Core Web Vitals
2. Check API response times
3. Review cache hit rates
4. Monitor error rates

## Support

For deployment issues:
1. Check application logs: `vercel logs`
2. Review Sentry errors
3. Check health endpoints
4. Contact: eng-lead@sourcesage.co

## Infrastructure Diagram

```
┌─────────────────────────────────────────────────────────────┐
│                        Vercel Edge                          │
│                   (CDN + SSL Termination)                   │
└─────────────────────┬───────────────────────────────────────┘
                      │
        ┌─────────────┴──────────────┐
        │                            │
┌───────▼────────┐          ┌────────▼───────┐
│   Frontend     │          │    Backend     │
│  (React/Vite)  │◄────────►│    (FastAPI)   │
└────────────────┘   API    └───────┬────────┘
                                    │
                    ┌───────────────┼───────────────┐
                    │               │               │
            ┌───────▼──────┐ ┌──────▼─────┐ ┌──────▼─────┐
            │  Supabase    │ │   Redis    │ │   Sentry   │
            │ (PostgreSQL) │ │   (Cache)  │ │  (Errors)  │
            └──────────────┘ └────────────┘ └────────────┘
```

## Environment-Specific Configurations

### Development
```bash
ENVIRONMENT=development
LOG_LEVEL=DEBUG
CORS_ORIGINS=http://localhost:5173,http://localhost:3000
```

### Staging
```bash
ENVIRONMENT=staging
LOG_LEVEL=INFO
CORS_ORIGINS=https://staging-marketplace.sourcesage.co
```

### Production
```bash
ENVIRONMENT=production
LOG_LEVEL=WARNING
CORS_ORIGINS=https://marketplace.sourcesage.co
ADMIN_IP_ALLOWLIST=10.0.0.0/8
```
