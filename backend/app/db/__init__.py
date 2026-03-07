"""Database module."""
# Try to use compatibility layer first for tests
try:
    from app.db.supabase_compat import Client, create_client
except ImportError:
    from supabase import Client, create_client

from app.db.supabase import (
    get_supabase_client,
    get_supabase_admin_client,
    reset_supabase_clients,
    build_search_filter,
    build_category_filter,
    SupabaseClientPool,
)

__all__ = [
    'Client',
    'create_client',
    'get_supabase_client',
    'get_supabase_admin_client',
    'reset_supabase_clients',
    'build_search_filter',
    'build_category_filter',
    'SupabaseClientPool',
]
