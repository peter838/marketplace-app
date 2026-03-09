# Developer Experience (DX) Guide

## Quick Start

```bash
# Clone and setup
git clone https://github.com/SourceSage/marketplacee-app.git
cd marketplacee-app

# One-command setup
make setup

# Start development
make dev
```

## 🛠️ Development Tools

### Makefile Commands

```makefile
# Installation
make install          # Install all dependencies
make install-backend  # Install Python dependencies
make install-frontend # Install Node dependencies

# Development
make dev              # Start all dev servers
make dev-backend      # Start FastAPI dev server
make dev-frontend     # Start Vite dev server

# Testing
make test             # Run all tests
make test-backend     # Run pytest
make test-frontend    # Run Jest tests
make test-e2e         # Run Playwright tests
make test-watch       # Run tests in watch mode

# Code Quality
make lint             # Run all linters
make lint-backend     # Run ruff, black, mypy
make lint-frontend    # Run ESLint
make format           # Format all code
make type-check       # Run type checkers

# Building
make build            # Build for production
make build-frontend   # Build frontend bundle
make build-docs       # Build documentation

# Database
make db-migrate       # Run database migrations
make db-seed          # Seed database with sample data
make db-reset         # Reset database

# Utilities
make clean            # Clean build artifacts
make docker-build     # Build Docker images
make docker-up        # Start Docker services
make help             # Show all available commands
```

### VS Code Configuration

```json
// .vscode/settings.json
{
  "editor.formatOnSave": true,
  "editor.codeActionsOnSave": {
    "source.fixAll.eslint": "explicit",
    "source.organizeImports": "explicit"
  },
  "python.formatting.provider": "black",
  "python.linting.enabled": true,
  "python.linting.mypyEnabled": true,
  "python.linting.ruffEnabled": true,
  "typescript.preferences.importModuleSpecifier": "relative",
  "files.exclude": {
    "**/__pycache__": true,
    "**/*.pyc": true,
    "**/node_modules": true,
    "**/dist": true,
    "**/.coverage": true
  }
}
```

```json
// .vscode/extensions.json
{
  "recommendations": [
    "ms-python.python",
    "ms-python.black-formatter",
    "charliermarsh.ruff",
    "ms-python.mypy-type-checker",
    "bradlc.vscode-tailwindcss",
    "esbenp.prettier-vscode",
    "dbaeumer.vscode-eslint",
    "ms-vscode.vscode-typescript-next",
    "github.copilot",
    "github.copilot-chat",
    "eamodio.gitlens",
    "usernamehw.errorlens"
  ]
}
```

```json
// .vscode/launch.json
{
  "version": "0.2.0",
  "configurations": [
    {
      "name": "Backend: FastAPI",
      "type": "python",
      "request": "launch",
      "module": "uvicorn",
      "args": ["app.main:app", "--reload", "--port", "8000"],
      "cwd": "${workspaceFolder}/backend",
      "jinja": true
    },
    {
      "name": "Frontend: Chrome",
      "type": "chrome",
      "request": "launch",
      "url": "http://localhost:5173",
      "webRoot": "${workspaceFolder}/frontend"
    },
    {
      "name": "Frontend: Edge",
      "type": "msedge",
      "request": "launch",
      "url": "http://localhost:5173",
      "webRoot": "${workspaceFolder}/frontend"
    }
  ]
}
```

## 🔧 Environment Setup

### Local Development Environment

```bash
# Create environment files
cp backend/.env.example backend/.env
cp frontend/.env.example frontend/.env.local

# Edit with your values
# backend/.env
SUPABASE_URL=https://your-project.supabase.co
SUPABASE_KEY=your-anon-key
SUPABASE_SERVICE_KEY=your-service-key
SECRET_KEY=$(openssl rand -base64 32)
ADMIN_API_KEY=$(openssl rand -base64 32)

# frontend/.env.local
VITE_API_URL=http://localhost:8000
VITE_ENVIRONMENT=development
```

### Docker Development

```yaml
# docker-compose.dev.yml
version: '3.8'
services:
  backend:
    build:
      context: ./backend
      dockerfile: Dockerfile.dev
    volumes:
      - ./backend:/app
      - /app/__pycache__
    ports:
      - "8000:8000"
    environment:
      - ENVIRONMENT=development
      - REDIS_URL=redis://redis:6379
    depends_on:
      - redis
      - db

  frontend:
    build:
      context: ./frontend
      dockerfile: Dockerfile.dev
    volumes:
      - ./frontend:/app
      - /app/node_modules
    ports:
      - "5173:5173"
    environment:
      - VITE_API_URL=http://localhost:8000

  redis:
    image: redis:7-alpine
    ports:
      - "6379:6379"

  db:
    image: postgres:15-alpine
    environment:
      POSTGRES_USER: marketplace
      POSTGRES_PASSWORD: password
      POSTGRES_DB: marketplace
    ports:
      - "5432:5432"
    volumes:
      - postgres_data:/var/lib/postgresql/data

volumes:
  postgres_data:
```

## 📝 Code Generation

### API Client Generation

```bash
# Generate TypeScript client from OpenAPI
npx openapi-typescript http://localhost:8000/openapi.json \
  --output frontend/src/api/types.ts

# Generate Python client (for external use)
datamodel-codegen \
  --input http://localhost:8000/openapi.json \
  --output clients/python/marketplace_client \
  --input-file-type openapi
```

### Component Scaffolding

```bash
# Create new component
make component name=UserProfile

# Creates:
# - frontend/src/components/UserProfile.tsx
# - frontend/src/components/UserProfile.test.tsx
# - frontend/src/components/UserProfile.stories.tsx

# Create new page
make page name=Settings

# Creates:
# - frontend/src/pages/SettingsPage.tsx
# - frontend/src/pages/SettingsPage.test.tsx
```

### API Endpoint Scaffolding

```bash
# Create new API endpoint
make endpoint name=analytics

# Creates:
# - backend/app/api/analytics.py
# - backend/tests/test_analytics.py
```

## 🧪 Testing Workflow

### Test-Driven Development

```bash
# 1. Write test
make test-watch

# 2. See it fail

# 3. Write implementation

# 4. See it pass

# 5. Refactor
make lint
make format
```

### Snapshot Testing

```bash
# Update snapshots
npm test -- --updateSnapshot

# Run specific test file
pytest backend/tests/test_security.py -v

# Run with coverage
pytest --cov=app --cov-report=html
open htmlcov/index.html
```

### E2E Testing with Playwright

```typescript
// e2e/marketplace.spec.ts
import { test, expect } from '@playwright/test';

test.describe('Marketplace', () => {
  test('user can browse apps', async ({ page }) => {
    await page.goto('/');
    await expect(page.locator('h1')).toContainText('App Marketplace');
    
    await page.fill('[data-testid="search-input"]', 'Kumpulan');
    await expect(page.locator('[data-testid="app-card"]')).toHaveCount(1);
  });
  
  test('admin can create app', async ({ page }) => {
    await page.goto('/admin/login');
    await page.fill('[name="apiKey"]', process.env.ADMIN_API_KEY!);
    await page.click('[type="submit"]');
    
    await page.goto('/admin/apps/new');
    await page.fill('[name="name"]', 'Test App');
    await page.click('[type="submit"]');
    
    await expect(page.locator('.toast')).toContainText('App created');
  });
});
```

## 🔍 Debugging

### Backend Debugging

```python
# Add breakpoint
import pdb; pdb.set_trace()

# Or use ipdb for better experience
import ipdb; ipdb.set_trace()

# FastAPI debug logging
import logging
logging.basicConfig(level=logging.DEBUG)
```

### Frontend Debugging

```typescript
// React DevTools
// Install browser extension

// Redux DevTools (if using Redux)
// Install browser extension

// Console utilities
// Log grouped data
console.group('API Response');
console.log('Data:', data);
console.log('Status:', status);
console.groupEnd();

// Measure performance
console.time('operation');
await fetchData();
console.timeEnd('operation');
```

### Network Debugging

```bash
# Monitor API calls
# Use browser DevTools Network tab

# Or use HTTPie for CLI testing
http :8000/marketplace/apps

# With authentication
http :8000/admin/apps "X-API-Key:your-key"

# WebSocket debugging
wscat -c ws://localhost:8000/ws
```

## 📚 Documentation

### API Documentation

```bash
# Generate OpenAPI spec
curl http://localhost:8000/openapi.json > api-spec.json

# Serve Swagger UI
make docs

# Generate markdown docs
npx @openapitools/openapi-generator-cli generate \
  -i openapi.json \
  -g markdown \
  -o docs/api
```

### Component Documentation

```bash
# Start Storybook
npm run storybook

# Build static Storybook
npm run build-storybook
```

## 🔄 Git Workflow

### Branch Naming

```
feature/APP-123-add-user-profile
bugfix/APP-456-fix-login-redirect
hotfix/security-patch
docs/api-documentation
refactor/simplify-auth
```

### Commit Convention

```bash
# Format: type(scope): subject

feat(api): add user authentication
fix(ui): resolve button alignment issue
docs(readme): update installation instructions
refactor(db): optimize query performance
test(auth): add login flow tests
chore(deps): update dependencies
```

### Pull Request Template

```markdown
## Description
Brief description of changes

## Type of Change
- [ ] Bug fix
- [ ] New feature
- [ ] Breaking change
- [ ] Documentation update

## Testing
- [ ] Unit tests added/updated
- [ ] Integration tests added/updated
- [ ] Manual testing performed

## Checklist
- [ ] Code follows style guidelines
- [ ] Self-review completed
- [ ] Documentation updated
- [ ] No new warnings
```

## 🚀 Deployment

### Staging Deployment

```bash
# Deploy to staging
make deploy-staging

# Or manually
vercel --target=preview
```

### Production Deployment

```bash
# 1. Create release
make release version=1.2.0

# 2. Deploy
make deploy-production

# 3. Verify
make health-check
```

### Rollback

```bash
# Rollback to previous version
vercel rollback

# Or specific deployment
vercel --target=production DEPLOYMENT_ID
```

## 📊 Monitoring Development

### Local Metrics

```bash
# View test coverage
make coverage

# View bundle analysis
make analyze

# View performance metrics
make perf
```

### Logs

```bash
# Backend logs
tail -f backend/logs/app.log

# Frontend dev server
npm run dev 2>&1 | tee frontend.log

# Docker logs
docker-compose logs -f
```

## 🎯 Common Tasks

### Adding a New Feature

1. Create feature branch
2. Write tests
3. Implement feature
4. Run tests: `make test`
5. Run linters: `make lint`
6. Update documentation
7. Create PR
8. Merge after review

### Database Changes

```bash
# Create migration
make migration name=add_user_preferences

# Apply migration
make migrate

# Rollback
make migrate-down
```

### Environment Variables

```bash
# Add to backend/.env.example
NEW_VARIABLE=default_value

# Add validation in config.py
NEW_VARIABLE: str = Field(default="default_value")

# Update documentation
```

## 🆘 Troubleshooting

### Common Issues

```bash
# Port already in use
lsof -ti:8000 | xargs kill -9

# Node modules issues
rm -rf frontend/node_modules
make install-frontend

# Python environment issues
rm -rf backend/venv
make install-backend

# Database connection issues
make db-reset

# Cache issues
redis-cli FLUSHALL
```

### Getting Help

1. Check documentation: `make docs`
2. Search issues: GitHub Issues
3. Ask in Slack: #engineering-help
4. Check logs: `make logs`
