"""
Database Migration System for Supabase

Provides versioned migrations with checksums, rollback support, and schema verification.
"""
import hashlib
import json
import os
import re
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from app.core.logging import get_logger
from app.db.supabase import get_supabase_client

logger = get_logger(__name__)


MIGRATIONS_TABLE = "schema_migrations"
MIGRATIONS_DIR = Path(__file__).parent.parent.parent.parent / "database" / "migrations"


@dataclass
class Migration:
    """Represents a database migration."""
    version: str
    name: str
    filename: str
    checksum: str
    content: str
    applied_at: Optional[datetime] = None
    execution_time_ms: Optional[int] = None
    success: bool = False
    
    @classmethod
    def from_file(cls, filepath: Path) -> "Migration":
        """Create migration from file."""
        content = filepath.read_text()
        checksum = hashlib.sha256(content.encode()).hexdigest()
        
        # Parse version from filename (e.g., 001_create_apps.sql)
        match = re.match(r"^(\d+)_(.+)\.sql$", filepath.name)
        if not match:
            raise ValueError(f"Invalid migration filename: {filepath.name}")
        
        version = match.group(1)
        name = match.group(2).replace("_", " ").title()
        
        return cls(
            version=version,
            name=name,
            filename=filepath.name,
            checksum=checksum,
            content=content
        )


@dataclass
class MigrationResult:
    """Result of migration execution."""
    success: bool
    message: str
    migrations_applied: List[str] = field(default_factory=list)
    migrations_failed: List[str] = field(default_factory=list)
    total_time_ms: int = 0


class MigrationManager:
    """Manages database migrations."""
    
    def __init__(self):
        self.supabase = get_supabase_client()
        self._ensure_migrations_table()
    
    def _ensure_migrations_table(self) -> None:
        """Ensure migrations tracking table exists."""
        # This would typically be done via a bootstrap migration
        # For Supabase, we'd use the SQL editor or migrations
        pass
    
    def _calculate_checksum(self, content: str) -> str:
        """Calculate SHA256 checksum of content."""
        return hashlib.sha256(content.encode()).hexdigest()
    
    async def _get_applied_migrations(self) -> Dict[str, Dict]:
        """Get all applied migrations from database."""
        try:
            response = self.supabase.table(MIGRATIONS_TABLE).select("*").execute()
            return {m["version"]: m for m in response.data}
        except Exception as e:
            logger.error("Failed to get applied migrations", error=str(e))
            return {}
    
    async def _record_migration(self, migration: Migration) -> None:
        """Record migration as applied."""
        try:
            self.supabase.table(MIGRATIONS_TABLE).insert({
                "version": migration.version,
                "name": migration.name,
                "filename": migration.filename,
                "checksum": migration.checksum,
                "applied_at": datetime.utcnow().isoformat(),
                "execution_time_ms": migration.execution_time_ms,
                "success": migration.success
            }).execute()
        except Exception as e:
            logger.error("Failed to record migration", version=migration.version, error=str(e))
            raise
    
    def _parse_migration_file(self, filepath: Path) -> Tuple[str, Optional[str]]:
        """
        Parse migration file into up and down sections.
        
        Returns:
            Tuple of (up_sql, down_sql or None)
        """
        content = filepath.read_text()
        
        # Look for -- migrate:up and -- migrate:down sections
        up_match = re.search(r"--\s*migrate:up\s*\n(.*?)(?=--\s*migrate:down|$)", content, re.DOTALL | re.IGNORECASE)
        down_match = re.search(r"--\s*migrate:down\s*\n(.*?)(?=--\s*migrate:up|$)", content, re.DOTALL | re.IGNORECASE)
        
        up_sql = up_match.group(1).strip() if up_match else content.strip()
        down_sql = down_match.group(1).strip() if down_match else None
        
        return up_sql, down_sql
    
    async def get_pending_migrations(self) -> List[Migration]:
        """Get list of pending migrations."""
        applied = await self._get_applied_migrations()
        pending = []
        
        if not MIGRATIONS_DIR.exists():
            logger.warning("Migrations directory not found", path=str(MIGRATIONS_DIR))
            return pending
        
        # Get all migration files
        migration_files = sorted(MIGRATIONS_DIR.glob("*.sql"))
        
        for filepath in migration_files:
            migration = Migration.from_file(filepath)
            
            if migration.version in applied:
                # Verify checksum hasn't changed
                applied_migration = applied[migration.version]
                if applied_migration["checksum"] != migration.checksum:
                    logger.warning(
                        "Migration checksum mismatch",
                        version=migration.version,
                        expected=applied_migration["checksum"],
                        actual=migration.checksum
                    )
            else:
                pending.append(migration)
        
        return pending
    
    async def migrate(self, target_version: Optional[str] = None) -> MigrationResult:
        """
        Run pending migrations.
        
        Args:
            target_version: Optional specific version to migrate to
            
        Returns:
            MigrationResult with details of applied migrations
        """
        start_time = time.time()
        pending = await self.get_pending_migrations()
        
        if target_version:
            pending = [m for m in pending if int(m.version) <= int(target_version)]
        
        if not pending:
            logger.info("No pending migrations")
            return MigrationResult(
                success=True,
                message="No pending migrations",
                migrations_applied=[],
                total_time_ms=0
            )
        
        applied = []
        failed = []
        
        for migration in pending:
            logger.info(
                "Applying migration",
                version=migration.version,
                name=migration.name
            )
            
            migration_start = time.time()
            
            try:
                up_sql, _ = self._parse_migration_file(Path(MIGRATIONS_DIR) / migration.filename)
                
                # Execute migration
                # Note: In production, you'd use a proper SQL execution method
                # This is simplified for Supabase
                result = self.supabase.rpc("exec_sql", {"sql": up_sql}).execute()
                
                migration.execution_time_ms = int((time.time() - migration_start) * 1000)
                migration.success = True
                migration.applied_at = datetime.utcnow()
                
                await self._record_migration(migration)
                
                applied.append(migration.version)
                logger.info(
                    "Migration applied successfully",
                    version=migration.version,
                    execution_time_ms=migration.execution_time_ms
                )
                
            except Exception as e:
                migration.execution_time_ms = int((time.time() - migration_start) * 1000)
                migration.success = False
                
                failed.append(migration.version)
                logger.error(
                    "Migration failed",
                    version=migration.version,
                    error=str(e)
                )
                
                # Stop on first failure
                break
        
        total_time_ms = int((time.time() - start_time) * 1000)
        
        return MigrationResult(
            success=len(failed) == 0,
            message=f"Applied {len(applied)} migrations, {len(failed)} failed",
            migrations_applied=applied,
            migrations_failed=failed,
            total_time_ms=total_time_ms
        )
    
    async def rollback(self, steps: int = 1) -> MigrationResult:
        """
        Rollback migrations.
        
        Args:
            steps: Number of migrations to rollback
            
        Returns:
            MigrationResult with details of rolled back migrations
        """
        applied = await self._get_applied_migrations()
        
        # Sort by version descending
        versions = sorted(applied.keys(), reverse=True)[:steps]
        
        rolled_back = []
        failed = []
        
        for version in versions:
            migration_data = applied[version]
            filepath = MIGRATIONS_DIR / migration_data["filename"]
            
            if not filepath.exists():
                logger.error("Migration file not found for rollback", version=version)
                failed.append(version)
                continue
            
            try:
                _, down_sql = self._parse_migration_file(filepath)
                
                if down_sql:
                    # Execute rollback
                    self.supabase.rpc("exec_sql", {"sql": down_sql}).execute()
                
                # Remove from applied migrations
                self.supabase.table(MIGRATIONS_TABLE).delete().eq("version", version).execute()
                
                rolled_back.append(version)
                logger.info("Migration rolled back", version=version)
                
            except Exception as e:
                logger.error("Rollback failed", version=version, error=str(e))
                failed.append(version)
        
        return MigrationResult(
            success=len(failed) == 0,
            message=f"Rolled back {len(rolled_back)} migrations, {len(failed)} failed",
            migrations_applied=[],
            migrations_failed=failed
        )
    
    async def status(self) -> Dict:
        """Get migration status."""
        applied = await self._get_applied_migrations()
        pending = await self.get_pending_migrations()
        
        # Get all migration files
        all_migrations = []
        if MIGRATIONS_DIR.exists():
            for filepath in sorted(MIGRATIONS_DIR.glob("*.sql")):
                migration = Migration.from_file(filepath)
                all_migrations.append({
                    "version": migration.version,
                    "name": migration.name,
                    "filename": migration.filename,
                    "status": "applied" if migration.version in applied else "pending",
                    "applied_at": applied.get(migration.version, {}).get("applied_at"),
                    "checksum": migration.checksum,
                })
        
        return {
            "total_migrations": len(all_migrations),
            "applied_count": len(applied),
            "pending_count": len(pending),
            "migrations": all_migrations
        }
    
    async def verify(self) -> Dict:
        """Verify migration integrity."""
        applied = await self._get_applied_migrations()
        issues = []
        
        for version, migration_data in applied.items():
            filepath = MIGRATIONS_DIR / migration_data["filename"]
            
            if not filepath.exists():
                issues.append({
                    "version": version,
                    "issue": "file_missing",
                    "message": f"Migration file {migration_data['filename']} not found"
                })
                continue
            
            # Verify checksum
            content = filepath.read_text()
            current_checksum = self._calculate_checksum(content)
            
            if current_checksum != migration_data["checksum"]:
                issues.append({
                    "version": version,
                    "issue": "checksum_mismatch",
                    "message": "Migration file has been modified since application"
                })
        
        return {
            "valid": len(issues) == 0,
            "issues": issues,
            "total_checked": len(applied)
        }
    
    async def create_migration(self, name: str, content: str = "") -> str:
        """Create a new migration file."""
        if not MIGRATIONS_DIR.exists():
            MIGRATIONS_DIR.mkdir(parents=True)
        
        # Get next version number
        existing = list(MIGRATIONS_DIR.glob("*.sql"))
        if existing:
            versions = [int(re.match(r"^(\d+)", f.name).group(1)) for f in existing if re.match(r"^(\d+)", f.name)]
            next_version = max(versions) + 1 if versions else 1
        else:
            next_version = 1
        
        version_str = f"{next_version:03d}"
        filename = f"{version_str}_{name.lower().replace(' ', '_')}.sql"
        filepath = MIGRATIONS_DIR / filename
        
        default_content = content or f"""-- Migration: {name}
-- Created at: {datetime.utcnow().isoformat()}

-- migrate:up
-- Add your up migration here

-- migrate:down
-- Add your down migration here (optional)
"""
        
        filepath.write_text(default_content)
        
        logger.info("Migration created", filename=filename, version=version_str)
        
        return str(filepath)


# Global migration manager
migration_manager = MigrationManager()


# CLI-friendly functions
async def migrate_database(target_version: Optional[str] = None) -> MigrationResult:
    """Run all pending migrations."""
    return await migration_manager.migrate(target_version)


async def rollback_migrations(steps: int = 1) -> MigrationResult:
    """Rollback migrations."""
    return await migration_manager.rollback(steps)


async def get_migration_status() -> Dict:
    """Get current migration status."""
    return await migration_manager.status()


async def verify_migrations() -> Dict:
    """Verify migration integrity."""
    return await migration_manager.verify()


async def create_new_migration(name: str, content: str = "") -> str:
    """Create a new migration file."""
    return await migration_manager.create_migration(name, content)
