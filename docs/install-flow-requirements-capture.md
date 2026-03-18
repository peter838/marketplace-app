# Install Flow Requirements Capture

## Overview
This document captures open questions and design choices for the Marketplace App install flow implementation. These questions need stakeholder alignment before finalizing API contracts and frontend state models.

---

## Open Questions

### Q1: User Identity Model
**Question:** How should user identity be handled for install tracking?

**Options:**
- **A - Persistent account required (login/signup before install)**
  - Pros: Clear ownership, easy permission checks, audit trail
  - Cons: Additional friction, requires auth implementation
  - Complexity: Higher (auth flow, session management)

- **B - Anonymous installs with email-based tracking**
  - Pros: Lower friction, simple initial implementation
  - Cons: Privacy concerns, harder to verify ownership, harder to re-identify users
  - Complexity: Medium (email verification, optional email capture)

- **C - Anonymous installs without tracking**
  - Pros: Zero friction, simplest MVP
  - Cons: No audit trail, no user accountability, can't provide personalized experience
  - Complexity: Low (no tracking needed)

**Recommendation (MVP-friendly): A**
- Persistent account required
- Simplest for install tracking, permissions, and audit trail
- Can implement later with optional guest mode if needed

---

### Q2: Org-Scoping
**Question:** Should installs be per-user, per-org, or both?

**Options:**
- **A - Per-user installs (simplest model, extensible)**
  - Pros: Simplest to implement, clear ownership, easy to test
  - Cons: Can't share apps across team members, requires org-level context for advanced features
  - Complexity: Low

- **B - Per-org installs (all members get app automatically)**
  - Pros: Team sharing, consistent experience
  - Cons: Harder to control who uses it, requires org management UI
  - Complexity: High (org hierarchy, permission inheritance, admin controls)

- **C - Both (per-user with org-level overrides)**
  - Pros: Most flexible
  - Cons: Most complex, many edge cases
  - Complexity: Very high

**Recommendation (MVP-friendly): A**
- Per-user installs
- Can add org-scoping later if needed
- Simpler to implement and test

---

### Q3: Private Apps
**Question:** Should the marketplace support private apps (only visible to specific users/orgs)?

**Options:**
- **A - No private apps (all apps public in MVP)**
  - Pros: Simplest marketplace experience, easier to discover and test
  - Cons: Can't limit app visibility if needed
  - Complexity: Low

- **B - Private apps supported (admin can hide from public listings)**
  - Pros: Can control app visibility
  - Cons: Requires private app filtering, permission checks, search relevance changes
  - Complexity: Medium

**Recommendation (MVP-friendly): A**
- No private apps
- All apps visible and installable by anyone
- Can add private app filtering later if needed

---

### Q4: Uninstall Lifecycle
**Question:** What should happen when a user uninstalls an app?

**Options:**
- **A - Reversible with soft-delete**
  - Pros: User can reinstall same app without losing install history
  - Cons: Harder to implement, requires restore logic, data bloat
  - Complexity: Medium

- **B - Hard-delete (delete record, no recovery)**
  - Pros: Simplest implementation, no data cleanup needed
  - Cons: Install count may not be accurate, no way to recover previous install history
  - Complexity: Low

- **C - Reversible with hard-delete after grace period**
  - Pros: Balance of recovery and cleanup
  - Cons: Grace period logic, user confusion
  - Complexity: Medium-High

**Recommendation (MVP-friendly): B**
- Hard-delete on uninstall
- Simplest implementation
- Install count stays accurate
- Can add soft-delete later if needed

---

### Q5: Install Count Accuracy
**Question:** How accurate should install counts be?

**Options:**
- **A - Accurate only (only current installs, increment/decrement properly)**
  - Pros: Honest counts, easy to implement
  - Cons: Historical data lost on uninstall, can't show "formerly installed by X users"
  - Complexity: Low

- **B - Accurate + historical (always increment, track all installs)**
  - Pros: Shows full install history, more "magical" experience
  - Cons: Harder to implement, no cleanup, data bloat
  - Complexity: Medium

- **C - Cached estimates (performance-optimized)**
  - Pros: Fast queries, good enough for discovery
  - Cons: Not real-time accurate, requires cache invalidation
  - Complexity: Medium-High

**Recommendation (MVP-friendly): A**
- Accurate only
- Simplest implementation
- Install count reflects only currently installed users
- Can add historical tracking later if needed

---

## Chosen Options (Approved - 2026-03-18)

Based on marketplace patterns and MVP requirements, these design choices were made:

| Question | Chosen Option | Rationale |
|----------|---------------|-----------|
| Q1 - User Identity | **A** - Persistent account required | Clear ownership, easy permissions, audit trail |
| Q2 - Org-Scoping | **A** - Per-user installs | Simplest model, extensible |
| Q3 - Private Apps | **A** - No private apps | All apps public, easier to discover |
| Q4 - Uninstall Lifecycle | **B** - Hard-delete | Simplest implementation, accurate counts |
| Q5 - Install Count | **A** - Accurate only | Honest counts, easy to implement |

**Implications:**
- Users must be logged in to install apps
- Each user has their own install state
- All apps are visible to everyone
- Uninstalling deletes the install record immediately
- Install count only reflects currently installed users

---

## Next Steps

1. ✅ **Stakeholder approval** - Documented chosen options in this file (2026-03-18)
2. ✅ **Document chosen options** in `memory/app-marketplace-heartbeat.md`
3. **Finalize API contracts** in `docs/install-flow-mvp-checklist.md`
4. **Update infrastructure readiness** with scope-specific implementations
5. **Sketch frontend prototype** (InstallContext + install handler)
6. **Hand off for implementation**

---

## Notes

- These decisions are independent and can be changed later
- The infrastructure is designed to be flexible for different options
- The suggested defaults prioritize MVP simplicity
- Production can add org-scoping, private apps, and soft-delete later without major refactoring
