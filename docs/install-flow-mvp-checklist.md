# Install Flow MVP Checklist

## Overview
This checklist defines concrete implementation requirements for the Marketplace App install flow MVP, grounded in the Definition of Done and chosen design options from `install-flow-requirements-capture.md`.

---

## API Contracts

### POST /marketplace/apps/{app_slug}/install
**Purpose:** Install an app for the current user

**Request:**
- Method: `POST`
- Path: `/marketplace/apps/{app_slug}/install`
- Headers:
  - `Authorization`: Bearer {token} (required for auth)
  - `Content-Type`: `application/json`

**Success Response (200 OK):**
```json
{
  "success": true,
  "app_slug": "invoice-app",
  "install_id": "123e4567-e89b-12d3-a456-426614174000",
  "installed_at": "2026-03-18T04:00:00Z",
  "message": "App installed successfully"
}
```

**Error Responses:**
- `400 Bad Request`: App not found or already installed
- `401 Unauthorized`: Authentication required
- `500 Internal Server Error`: Server error

**Validation:**
- `app_slug` must match pattern: `^[a-z0-9-]+$`
- Must be authenticated (user_id required)
- App must exist
- User must not already have this app installed

---

### DELETE /marketplace/apps/{app_slug}/install
**Purpose:** Uninstall an app for the current user

**Request:**
- Method: `DELETE`
- Path: `/marketplace/apps/{app_slug}/install`
- Headers:
  - `Authorization`: Bearer {token} (required for auth)

**Success Response (200 OK):**
```json
{
  "success": true,
  "app_slug": "invoice-app",
  "uninstalled_at": "2026-03-18T04:00:00Z",
  "message": "App uninstalled successfully"
}
```

**Error Responses:**
- `400 Bad Request`: App not found or not installed
- `401 Unauthorized`: Authentication required
- `500 Internal Server Error`: Server error

**Validation:**
- `app_slug` must match pattern: `^[a-z0-9-]+$`
- Must be authenticated (user_id required)
- User must have this app installed

---

### GET /marketplace/my-installs
**Purpose:** Get all apps installed by the current user

**Request:**
- Method: `GET`
- Path: `/marketplace/my-installs`
- Headers:
  - `Authorization`: Bearer {token} (required for auth)

**Success Response (200 OK):**
```json
{
  "success": true,
  "apps": [
    {
      "slug": "invoice-app",
      "app_name": "Invoice App",
      "installed_at": "2026-03-18T04:00:00Z"
    },
    {
      "slug": "report-generator",
      "app_name": "Report Generator",
      "installed_at": "2026-03-17T10:00:00Z"
    }
  ]
}
```

**Error Responses:**
- `401 Unauthorized`: Authentication required
- `500 Internal Server Error`: Server error

---

### GET /marketplace/apps/{app_slug}/install-status
**Purpose:** Check if current user has a specific app installed

**Request:**
- Method: `GET`
- Path: `/marketplace/apps/{app_slug}/install-status`
- Headers:
  - `Authorization`: Bearer {token} (required for auth)

**Success Response (200 OK):**
```json
{
  "success": true,
  "app_slug": "invoice-app",
  "is_installed": true,
  "installed_at": "2026-03-18T04:00:00Z"
}
```

**Success Response (200 OK - Not Installed):**
```json
{
  "success": true,
  "app_slug": "invoice-app",
  "is_installed": false
}
```

**Error Responses:**
- `401 Unauthorized`: Authentication required
- `404 Not Found`: App not found
- `500 Internal Server Error`: Server error

---

## Database Schema

### user_installs Table

```sql
CREATE TABLE user_installs (
  id VARCHAR(36) PRIMARY KEY,
  user_id VARCHAR(255) NOT NULL,
  app_slug VARCHAR(100) NOT NULL,
  installed_at TIMESTAMP(3) WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP(3),

  CONSTRAINT ix_user_installs_user_app UNIQUE (user_id, app_slug)
);

CREATE INDEX ix_user_installs_user_id ON user_installs(user_id);
CREATE INDEX ix_user_installs_app_slug ON user_installs(app_slug);
CREATE INDEX ix_user_installs_installed_at ON user_installs(installed_at);
```

**Fields:**
- `id`: UUID primary key
- `user_id`: Foreign key to user table (from auth)
- `app_slug`: App slug being installed
- `installed_at`: When the app was installed

**Indexes:**
- `ix_user_installs_user_app`: Composite unique index for fast lookups
- `ix_user_installs_user_id`: Index on user_id for get_my_installs queries
- `ix_user_installs_app_slug`: Index on app_slug for install status checks
- `ix_user_installs_installed_at`: Index on installed_at for ordering

---

## Frontend Implementation

### InstallContext Component

**Location:** `frontend/src/components/InstallContext.tsx`

**Purpose:** React context for install state management

**State:**
- `isInstalled: boolean`
- `installedAt: string | undefined`
- `loading: boolean`

**Methods:**
- `refreshStatus()`: Reload install status
- `installApp(slug: string)`: Install an app
- `uninstallApp(slug: string)`: Uninstall an app
- `getMyInstalls()`: Get user's installed apps

**Children Components:**
- `InstallButton`: Interactive install/uninstall button

### AppDetailPage Integration

**Location:** `frontend/src/pages/AppDetailPage.tsx`

**Changes:**
1. Wrap page in `InstallProvider` with `appSlug` prop
2. Replace static "Install App" button with `<InstallButton appSlug={slug} />`
3. No additional state needed (InstallContext handles it)

---

## Service Layer

### InstallService

**Location:** `backend/app/services/install_service.py`

**Methods:**
- `create_install(app_slug: str) -> InstallResponse`
- `remove_install(app_slug: str) -> UninstallResponse`
- `get_my_installs() -> MyInstallsResponse`
- `get_install_status(app_slug: str) -> InstallStatusResponse`

**Business Logic:**
1. Validate app exists
2. Check if already installed (for install)
3. Create install record
4. Increment app.install_count
5. Commit transaction
6. Return appropriate response

**User ID Extraction:**
- TODO: Implement actual authentication middleware
- Current: Placeholder `placeholder-user-id`
- Future: JWT, session, or OAuth token

---

## Schemas

### Install Response Schemas

**Location:** `backend/app/schemas/install.py`

**Classes:**
- `InstallResponse`: Success response after installation
- `UninstallResponse`: Success response after uninstallation
- `MyInstallsResponse`: List of user's installed apps
- `InstallStatusResponse`: Install status check
- `InstallError`: Error response structure

---

## API Router

**Location:** `backend/app/api/install.py`

**Endpoints:**
- `POST /marketplace/apps/{app_slug}/install`
- `DELETE /marketplace/apps/{app_slug}/install`
- `GET /marketplace/my-installs`
- `GET /marketplace/apps/{app_slug}/install-status`

**Rate Limiting:**
- Install/Uninstall: 10 requests/minute per user
- Get my installs: 60 requests/minute per user
- Get install status: 60 requests/minute per user

---

## Implementation Order

### Phase 1: Backend Infrastructure (COMPLETED)
- [x] Create `user_installs` table migration
- [x] Create `InstallService` with business logic
- [x] Create install schemas
- [x] Create install API endpoints
- [x] Integrate install router into marketplace router

### Phase 2: Frontend Context (COMPLETED)
- [x] Create `InstallContext` component
- [x] Create `InstallButton` sub-component
- [x] Add install API methods to `api.ts`
- [x] Update `types.ts` with install types
- [x] Update `AppDetailPage` with install button

### Phase 3: Testing
- [ ] Test install flow (happy path)
- [ ] Test uninstall flow (happy path)
- [ ] Test install status checks
- [ ] Test error handling (not found, already installed)
- [ ] Test rate limiting
- [ ] Test auth (user_id extraction)

### Phase 4: UI Polish
- [ ] Add loading states
- [ ] Add error messages
- [ ] Add success feedback (toast/notification)
- [ ] Add install count update
- [ ] Test on different screen sizes

### Phase 5: Integration & QA
- [ ] End-to-end install flow test
- [ ] Admin: Verify install counts update correctly
- [ ] Admin: Verify install/uninstall history
- [ ] User: Verify install button state changes
- [ ] User: Verify install counts update
- [ ] Regression test: Marketplace listing still works

---

## Testing Scenarios

### Happy Path Install
1. User navigates to app detail page
2. Install button shows "Install"
3. User clicks Install
4. Loading state shows
5. Success message appears
6. Button changes to "Uninstall"

### Happy Path Uninstall
1. User navigates to app detail page
2. Install button shows "Uninstall"
3. User clicks Uninstall
4. Loading state shows
5. Success message appears
6. Button changes to "Install"

### Install Status Check
1. User navigates to app detail page
2. Install button shows correct state (Install/Uninstall)
3. Refreshing page preserves state

### Error Handling
1. User tries to install non-existent app → 404 error
2. User tries to install already installed app → Already installed error
3. User uninstalls non-installed app → Not installed error

---

## Open Questions / Future Considerations

1. **Auth Implementation**: How to extract user_id from JWT/session?
2. **Private Apps**: Can we hide apps from marketplace listing?
3. **Org-Scoping**: Can we support team installs?
4. **Soft Delete**: Can we recover uninstalled apps?
5. **Install Count Accuracy**: Can we track historical installs?
6. **Permissions**: Can admins control app access?
7. **Push Notifications**: Can users get notified when new app versions released?

---

## Definition of Done (Final Checklist)

The Marketplace APP is finished when:

- [x] Install flow endpoints exist and documented
- [x] Install context component exists
- [x] App detail page has working install button
- [ ] Install status persists correctly
- [ ] Auth/permissions are handled properly (TODO: auth implementation)
- [ ] Loading/empty/error/success states implemented
- [ ] Install/uninstall counts update correctly
- [ ] QA/UAT critical scenarios pass
- [ ] Documentation complete
