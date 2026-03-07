# Backup and Disaster Recovery Procedures

## Overview

This document outlines the backup and disaster recovery procedures for the SourceSage Marketplace platform.

## Backup Strategy

### 1. Database Backups (Supabase)

#### Automated Backups
- **Frequency:** Daily at 00:00 UTC
- **Retention:** 7 days for daily backups, 30 days for weekly, 90 days for monthly
- **Type:** Full database dumps

#### Manual Backup Procedure
```bash
# Using Supabase CLI
supabase db dump --db-url $SUPABASE_DB_URL -f backup_$(date +%Y%m%d).sql

# Or using pg_dump directly
pg_dump $SUPABASE_DB_URL -f backup_$(date +%Y%m%d).sql --clean --if-exists
```

#### Point-in-Time Recovery
Supabase provides point-in-time recovery (PITR) for the last 7 days:
1. Go to Supabase Dashboard → Database → Backups
2. Select "Point in Time" tab
3. Choose the recovery point
4. Click "Restore"

### 2. File/Asset Backups

#### Storage Buckets
- Icons and screenshots stored in Supabase Storage
- Backup via Supabase Storage API or CLI

```bash
# List all buckets
supabase storage list

# Sync bucket to local backup
supabase storage cp -r ss://icons ./backup/icons_$(date +%Y%m%d)
```

### 3. Configuration Backups

#### Environment Variables
- Store in secure secret manager (e.g., AWS Secrets Manager, HashiCorp Vault)
- Document all required variables in `.env.example`
- Version control infrastructure code

#### Terraform State
```bash
# Backup state
cp terraform.tfstate terraform.tfstate.backup.$(date +%Y%m%d)

# If using S3 backend, enable versioning on the state bucket
aws s3api put-bucket-versioning \
  --bucket marketplace-terraform-state \
  --versioning-configuration Status=Enabled
```

## Disaster Recovery Procedures

### Scenario 1: Database Corruption

#### Detection
- Health check failures
- Error spikes in Sentry
- Data integrity check failures

#### Recovery Steps
1. **Stop Writes**
   ```bash
   # Enable maintenance mode
   vercel env add MAINTENANCE_MODE production
   # Set to "true"
   ```

2. **Assess Damage**
   ```bash
   # Check last known good state
   supabase db dump --data-only -f current_state.sql
   # Compare with expected schema
   ```

3. **Restore from Backup**
   ```bash
   # Option A: Restore from automated backup
   # Use Supabase Dashboard → Backups → Restore
   
   # Option B: Restore from manual dump
   psql $SUPABASE_DB_URL < backup_YYYYMMDD.sql
   ```

4. **Verify Data Integrity**
   ```bash
   # Run data validation scripts
   python scripts/validate_data.py
   ```

5. **Resume Service**
   ```bash
   # Disable maintenance mode
   vercel env rm MAINTENANCE_MODE production
   ```

### Scenario 2: Complete Infrastructure Loss

#### Recovery Steps

1. **Infrastructure Recreation**
   ```bash
   cd infrastructure/terraform
   terraform init
   terraform plan
   terraform apply
   ```

2. **Database Restoration**
   ```bash
   # Create new Supabase project
   # Restore from latest backup
   psql $NEW_SUPABASE_URL < latest_backup.sql
   ```

3. **Application Deployment**
   ```bash
   # Deploy backend
   vercel --prod
   
   # Deploy frontend
   cd frontend && vercel --prod
   ```

4. **Verify Endpoints**
   ```bash
   curl https://your-domain.com/health
   curl https://your-domain.com/health/detailed
   ```

### Scenario 3: Ransomware/Data Breach

#### Immediate Actions
1. **Isolate Systems**
   - Revoke all API keys
   - Disable user access
   - Enable maintenance mode

2. **Preserve Evidence**
   ```bash
   # Create forensic snapshot
   supabase db dump -f forensic_$(date +%Y%m%d_%H%M%S).sql
   
   # Export audit logs
   psql $SUPABASE_URL -c "COPY audit_logs TO STDOUT CSV" > audit_logs.csv
   ```

3. **Rotate Secrets**
   ```bash
   # Generate new keys
   python scripts/rotate_secrets.py
   
   # Update environment variables
   vercel env add SECRET_KEY production
   vercel env add ADMIN_API_KEY production
   vercel env add SUPABASE_SERVICE_KEY production
   ```

4. **Restore Clean Data**
   - Identify last known clean backup
   - Restore database
   - Verify no malicious data

5. **Security Review**
   - Audit all access logs
   - Review RLS policies
   - Update firewall rules

## Recovery Time Objectives (RTO)

| Scenario | RTO | RPO |
|----------|-----|-----|
| Database Corruption | 1 hour | 24 hours |
| Infrastructure Loss | 4 hours | 24 hours |
| Security Breach | 8 hours | 24 hours |

## Recovery Testing

### Monthly DR Drills
1. Schedule maintenance window
2. Simulate failure scenario
3. Execute recovery procedure
4. Document lessons learned
5. Update procedures

### Automated Testing
```bash
# Test backup restoration (weekly)
python scripts/test_backup_restore.py

# Test failover (monthly)
python scripts/test_failover.py
```

## Contact Information

| Role | Contact | Escalation |
|------|---------|------------|
| Primary On-Call | oncall@sourcesage.co | +1 hour |
| Engineering Lead | eng-lead@sourcesage.co | +4 hours |
| Security Team | security@sourcesage.co | Immediate |

## Runbook Commands

### Quick Reference

```bash
# Enable maintenance mode
vercel env add MAINTENANCE_MODE true --yes

# Database backup
supabase db dump -f backup.sql

# Check health
curl https://api.sourcesage.co/health/detailed

# View logs
vercel logs --all

# Rollback deployment
vercel rollback

# Scale up (if needed)
# Contact Vercel support for enterprise scaling
```
