#!/usr/bin/env python3
"""
Database Migration Script for App Marketplace
Handles schema migrations, seeding, and maintenance
"""

import os
import sys
import argparse
import asyncio
from datetime import datetime
from typing import Optional

# Add backend to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'backend'))

from supabase import create_client, Client


class DatabaseMigration:
    """Database migration manager"""
    
    def __init__(self):
        self.supabase_url = os.getenv('SUPABASE_URL')
        self.supabase_key = os.getenv('SUPABASE_SERVICE_KEY')
        
        if not self.supabase_url or not self.supabase_key:
            raise ValueError("SUPABASE_URL and SUPABASE_SERVICE_KEY must be set")
        
        self.client: Client = create_client(self.supabase_url, self.supabase_key)
    
    async def create_migrations_table(self) -> None:
        """Create migrations tracking table"""
        sql = """
        CREATE TABLE IF NOT EXISTS schema_migrations (
            id SERIAL PRIMARY KEY,
            version VARCHAR(255) NOT NULL UNIQUE,
            applied_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
            checksum VARCHAR(64),
            execution_time_ms INTEGER
        );
        """
        
        try:
            self.client.rpc('exec_sql', {'sql': sql}).execute()
            print("✓ Migrations table created")
        except Exception as e:
            print(f"✗ Failed to create migrations table: {e}")
    
    async def get_applied_migrations(self) -> list:
        """Get list of applied migrations"""
        try:
            result = self.client.table('schema_migrations').select('version').execute()
            return [row['version'] for row in result.data]
        except Exception:
            return []
    
    async def apply_migration(self, version: str, sql: str, description: str) -> bool:
        """Apply a single migration"""
        import hashlib
        
        start_time = datetime.now()
        checksum = hashlib.sha256(sql.encode()).hexdigest()
        
        try:
            # Execute migration
            self.client.rpc('exec_sql', {'sql': sql}).execute()
            
            execution_time = int((datetime.now() - start_time).total_seconds() * 1000)
            
            # Record migration
            self.client.table('schema_migrations').insert({
                'version': version,
                'checksum': checksum,
                'execution_time_ms': execution_time
            }).execute()
            
            print(f"✓ Applied {version}: {description} ({execution_time}ms)")
            return True
            
        except Exception as e:
            print(f"✗ Failed to apply {version}: {e}")
            return False
    
    async def run_migrations(self) -> None:
        """Run all pending migrations"""
        await self.create_migrations_table()
        
        applied = await self.get_applied_migrations()
        
        migrations = [
            # Add new migrations here
            # ('20240307_001_add_indexes', 'CREATE INDEX idx_apps_slug ON apps(slug);', 'Add slug index'),
        ]
        
        applied_count = 0
        for version, sql, description in migrations:
            if version not in applied:
                if await self.apply_migration(version, sql, description):
                    applied_count += 1
        
        if applied_count == 0:
            print("No pending migrations")
        else:
            print(f"\nApplied {applied_count} migration(s)")
    
    async def rollback_migration(self, version: str) -> bool:
        """Rollback a specific migration"""
        # This would require storing rollback SQL
        print(f"Rollback not yet implemented for {version}")
        return False
    
    async def verify_schema(self) -> bool:
        """Verify database schema integrity"""
        checks = [
            ('apps table exists', "SELECT EXISTS (SELECT FROM information_schema.tables WHERE table_name = 'apps')"),
            ('categories table exists', "SELECT EXISTS (SELECT FROM information_schema.tables WHERE table_name = 'categories')"),
            ('apps have slug index', "SELECT EXISTS (SELECT FROM pg_indexes WHERE indexname = 'idx_apps_slug')"),
        ]
        
        all_passed = True
        print("\nSchema verification:")
        
        for name, sql in checks:
            try:
                result = self.client.rpc('exec_sql', {'sql': sql}).execute()
                passed = result.data[0]['exists'] if result.data else False
                status = "✓" if passed else "✗"
                print(f"  {status} {name}")
                if not passed:
                    all_passed = False
            except Exception as e:
                print(f"  ✗ {name}: {e}")
                all_passed = False
        
        return all_passed
    
    async def seed_data(self) -> None:
        """Seed database with initial data"""
        from app.db.seed import seed_database
        seed_database()
        print("✓ Database seeded")


async def main():
    parser = argparse.ArgumentParser(description='Database migration tool')
    parser.add_argument('command', choices=['migrate', 'rollback', 'verify', 'seed', 'status'])
    parser.add_argument('--version', help='Migration version for rollback')
    
    args = parser.parse_args()
    
    migrator = DatabaseMigration()
    
    if args.command == 'migrate':
        await migrator.run_migrations()
    elif args.command == 'rollback':
        if not args.version:
            print("Error: --version required for rollback")
            sys.exit(1)
        await migrator.rollback_migration(args.version)
    elif args.command == 'verify':
        success = await migrator.verify_schema()
        sys.exit(0 if success else 1)
    elif args.command == 'seed':
        await migrator.seed_data()
    elif args.command == 'status':
        applied = await migrator.get_applied_migrations()
        print(f"Applied migrations: {len(applied)}")
        for version in applied:
            print(f"  - {version}")


if __name__ == '__main__':
    asyncio.run(main())
