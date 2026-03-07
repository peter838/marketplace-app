"""
Supabase compatibility layer to handle pyiceberg import issues.
This module provides a workaround for the pyiceberg dependency issue in storage3.
"""
import sys
from unittest.mock import MagicMock

# Mock pyiceberg before importing supabase
sys.modules['pyiceberg'] = MagicMock()
sys.modules['pyiceberg.catalog'] = MagicMock()
sys.modules['pyiceberg.catalog.rest'] = MagicMock()
sys.modules['pyroaring'] = MagicMock()

# Now import supabase
from supabase import Client, create_client

__all__ = ['Client', 'create_client']
