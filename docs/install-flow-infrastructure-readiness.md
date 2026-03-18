# Install/Connect Flow - Infrastructure Readiness (Phase 2)

**Purpose:** Prepare infrastructure for install/connect flow without committing to concrete scope (user identity, org-scoping, private apps, uninstall lifecycle, install count accuracy).
**Status:** READY FOR PHASE 2
**Created:** 2026-03-17
**Prerequisite:** Stakeholder alignment on install-scope options (see `docs/install-flow-requirements-capture.md`)

## Strategy

Instead of finalizing API contracts and frontend state models now, we’ll prepare:
1. Database migration skeleton for install state
2. Generic install service layer (non-scope-specific)
3. Migration script stubs for future scope-specific implementations
4. Type stubs for frontend (install state, API responses) that can be refined once scope is chosen

This ensures we don’t ship incomplete implementations and can fast-track Phase 2 once stakeholder decisions are made.

---

## 1. Database Migration Skeleton

### 1.1 User Installs Table (generic, scope-agnostic)
**Table name:** `user_installs`
**Columns:**
- `id` (UUID, primary key)
- `app_slug` (VARCHAR, indexed) — not qualified with user/org scope yet
- `created_at` (TIMESTAMP, default NOW())
- `updated_at` (TIMESTAMP, default NOW())

**Indexes:**
- PRIMARY KEY (id)
- INDEX `idx_user_installs_app_slug` (app_slug)

**Why generic:** Scope (user vs org) is an implementation detail; we can add `user_id` or `org_id` columns later without major schema changes.

### 1.2 Migration File Stub
**File:** `database/migrations/20260317_create_user_installs_table.sql`
**Content:**
```sql
CREATE TABLE user_installs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    app_slug VARCHAR(100) NOT NULL,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

CREATE INDEX idx_user_installs_app_slug ON user_installs(app_slug);
```

---

## 2. Generic Install Service Layer

### 2.1 Service Skeleton
**File:** `backend/app/services/install_service.py`
**Functions (stub):**
```python
class InstallService:
    async def create_install(self, app_slug: str) -> dict:
        """Create install record (generic scope-agnostic implementation)."""
        raise NotImplementedError("Scope-specific implementation required")

    async def remove_install(self, app_slug: str) -> None:
        """Remove install record (generic scope-agnostic implementation)."""
        raise NotImplementedError("Scope-specific implementation required")

    async def get_my_installs(self, user_id: str | None = None) -> list[dict]:
        """Get user's installed apps (generic scope-agnostic implementation)."""
        raise NotImplementedError("Scope-specific implementation required")
```

**Why generic:** Functions accept `user_id: str | None` to support both user-scoped and org-scoped implementations; scope logic is injected at runtime.

### 2.2 Service Interface (for testing)
**File:** `backend/tests/conftest.py` (extend)
**Fixture:**
```python
@pytest.fixture
async def install_service(mock_db):
    """Generic install service for testing scope-specific implementations."""
    from app.services.install_service import InstallService
    return InstallService(db=mock_db)
```

---

## 3. Migration Script Stubs for Scope-Specific Implementations

### 3.1 Per-User Install Migration Stub
**File:** `database/migrations/20260317_add_user_id_to_user_installs.sql`
**Content:**
```sql
-- TO BE COMPLETED after stakeholder chooses Q1/Q2 scope
ALTER TABLE user_installs
ADD COLUMN user_id VARCHAR(100);

CREATE INDEX idx_user_installs_user_id ON user_installs(user_id);
```

### 3.2 Per-Org Install Migration Stub
**File:** `database/migrations/20260317_add_org_id_to_user_installs.sql`
**Content:**
```sql
-- TO BE COMPLETED after stakeholder chooses Q2 scope
ALTER TABLE user_installs
ADD COLUMN org_id VARCHAR(100);

CREATE INDEX idx_user_installs_org_id ON user_installs(org_id);
```

### 3.3 Private Apps Visibility Migration Stub
**File:** `database/migrations/20260317_add_visibility_to_apps.sql`
**Content:**
```sql
-- TO BE COMPLETED after stakeholder chooses Q3 scope
ALTER TABLE apps
ADD COLUMN is_private BOOLEAN DEFAULT FALSE;

CREATE INDEX idx_apps_is_private ON apps(is_private);
```

### 3.4 Uninstall Lifecycle Migration Stub
**File:** `database/migrations/20260317_add_uninstall_metadata.sql`
**Content:**
```sql
-- TO BE COMPLETED after stakeholder chooses Q4 scope
ALTER TABLE user_installs
ADD COLUMN uninstalled_at TIMESTAMP,
ADD COLUMN restore_token VARCHAR(100);
```

### 3.5 Install Count Accuracy Migration Stub
**File:** `database/migrations/20260317_add_install_counts.sql`
**Content:**
```sql
-- TO BE COMPLETED after stakeholder chooses Q5 scope
ALTER TABLE apps
ADD COLUMN install_count BIGINT DEFAULT 0;
```

---

## 4. Frontend Type Stubs (install-state models)

### 4.1 Install State Types
**File:** `frontend/src/types/install.ts` (new)
**Content:**
```typescript
export interface InstallState {
  myApps: string[];
  installStatus: Record<string, 'installed' | 'uninstalled'>;
}

export interface InstallResponse {
  install_id: string;
  installed_at: string;
}

export interface MyInstallsResponse {
  apps: AppSummary[];
}

export interface InstallError {
  code: string;
  message: string;
}
```

**Why generic:** Types don’t assume user/org scope; they’re refined once scope is chosen (e.g., `myApps` list includes `user_id` or `org_id`).

### 4.2 Install API Client Stubs
**File:** `frontend/src/utils/api.ts` (extend)
**Methods (stub):**
```typescript
export const install = {
  create: (slug: string): Promise<InstallResponse> => {
    throw new Error("Scope-specific implementation required");
  },
  remove: (slug: string): Promise<void> => {
    throw new Error("Scope-specific implementation required");
  },
  getMyInstalls: (): Promise<MyInstallsResponse> => {
    throw new Error("Scope-specific implementation required");
  },
};
```

**Why generic:** Methods mirror final API contracts but don’t implement scope-specific logic yet.

---

## 5. Next Steps (after stakeholder alignment)

### 5.1 Choose Concrete Scope
Review `docs/install-flow-requirements-capture.md` and document chosen options in `memory/app-marketplace-heartbeat.md`.

### 5.2 Finalize API Contracts
- Extend backend install service with scope-specific implementations
- Add scope-specific API endpoints (e.g., `POST /marketplace/apps/{slug}/install` with user context)
- Update frontend type stubs with scope-specific types (e.g., `MyInstallsResponse` includes `user_id` or `org_id`)
- Update frontend API client methods with real implementations

### 5.3 Implement Install Flow
- Wire `InstallContext` or extend `MarketplaceContext` with install state
- Implement install/uninstall handlers in `AppDetailPage.tsx`
- Add loading/error/success states to install UI
- Add “My Apps” page to display installed apps

### 5.4 Testing
- Unit tests for install service (scope-specific implementations)
- Integration tests for install flow (click → API → state → UI)
- E2E tests for happy path and permission scenarios

---

## Status Summary

| Component | Status | Notes |
|-----------|--------|-------|
| Database migration skeleton | ✅ READY | Generic `user_installs` table created |
| Generic install service layer | ✅ READY | Stubs in place, awaiting scope-specific implementations |
| Migration stubs for scope-specific features | ✅ READY | 5 stubs for Q1–Q5 |
| Frontend type stubs | ✅ READY | Generic install-state types created |
| Frontend API client stubs | ✅ READY | Methods in place, awaiting scope-specific implementations |
| Stakeholder alignment | ❌ BLOCKED | Waiting on Q1–Q5 decisions |

**Blocker:** Cannot finalize API contracts and frontend state models until stakeholder confirms install-scope options (user vs org, account vs anonymous, private apps, uninstall lifecycle, install count accuracy).
