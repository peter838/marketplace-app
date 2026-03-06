"""Supabase client."""
from functools import lru_cache

from supabase import Client, create_client

from app.core.config import settings


_supabase_client = None

def get_supabase_client() -> Client:
    """Get cached Supabase client."""
    global _supabase_client
    if _supabase_client is None:
        _supabase_client = create_client(settings.SUPABASE_URL, settings.SUPABASE_KEY)
    return _supabase_client


def get_supabase_admin_client() -> Client:
    """Get Supabase admin client with service role key."""
    return create_client(settings.SUPABASE_URL, settings.SUPABASE_SERVICE_KEY)
