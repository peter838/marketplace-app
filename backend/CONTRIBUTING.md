# Contributing to Marketplace APP Backend

## Development Setup

1. **Clone the repository**
2. **Setup virtual environment:**
```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

3. **Configure environment:**
```bash
cp .env.example .env
# Edit .env with your configuration
```

4. **Initialize database:**
```bash
python init_db.py
```

## Code Style

- Follow PEP 8 style guide
- Use type hints for all functions
- Write docstrings for all public functions
- Use meaningful variable and function names
- Keep functions small and focused

## Testing

1. **Run unit tests:**
```bash
pytest test_install_service.py -v
pytest test_install_api.py -v
```

2. **Run tests with coverage:**
```bash
pytest --cov=app --cov-report=html
```

3. **Run manual verification:**
```bash
python manual_install_test.py
```

## Database Migrations

1. **Make changes to models:**
```bash
# Edit your models in app/models/
```

2. **Generate migration:**
```bash
alembic revision --autogenerate -m "description"
```

3. **Review migration file in alembic/versions/**

4. **Apply migration:**
```bash
alembic upgrade head
```

5. **Rollback if needed:**
```bash
alembic downgrade -1
```

## Commit Message Format

Use conventional commits:
- `feat:` New feature
- `fix:` Bug fix
- `docs:` Documentation changes
- `test:` Test additions or changes
- `refactor:` Code refactoring
- `chore:` Build process or auxiliary tool changes

Example:
```
feat(install): add install/uninstall endpoints

- Add POST /api/marketplace/apps/{slug}/install
- Add DELETE /api/marketplace/apps/{slug}/install
- Add GET /api/marketplace/my-installs
- Add GET /api/marketplace/apps/{slug}/install-status

Closes #123
```

## Pull Request Process

1. **Create a branch:**
```bash
git checkout -b feature/your-feature-name
```

2. **Make your changes and commit:**

3. **Push to your fork:**
```bash
git push origin feature/your-feature-name
```

4. **Create a pull request** on GitHub

5. **Wait for review and merge**

## Questions?

Open an issue or contact the maintainers.
