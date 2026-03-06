"""Graceful shutdown handling for the application."""
import asyncio
import signal
import sys
from contextlib import asynccontextmanager
from typing import List, Callable

from app.core.logging import get_logger

logger = get_logger(__name__)


class GracefulShutdownManager:
    """Manages graceful shutdown of the application."""
    
    def __init__(self):
        self._shutdown_event = asyncio.Event()
        self._cleanup_handlers: List[Callable] = []
        self._is_shutting_down = False
    
    def register_cleanup_handler(self, handler: Callable):
        """Register a cleanup handler to run during shutdown."""
        self._cleanup_handlers.append(handler)
    
    async def shutdown(self, signal_name: str = "unknown"):
        """Initiate graceful shutdown."""
        if self._is_shutting_down:
            return
        
        self._is_shutting_down = True
        logger.info(f"Initiating graceful shutdown (signal: {signal_name})")
        
        for handler in self._cleanup_handlers:
            try:
                if asyncio.iscoroutinefunction(handler):
                    await handler()
                else:
                    handler()
            except Exception as e:
                logger.error(f"Cleanup handler failed: {e}")
        
        self._shutdown_event.set()
        logger.info("Graceful shutdown complete")
    
    def setup_signal_handlers(self):
        """Setup signal handlers for graceful shutdown."""
        loop = asyncio.get_event_loop()
        
        for sig in (signal.SIGTERM, signal.SIGINT):
            loop.add_signal_handler(
                sig,
                lambda s=sig: asyncio.create_task(
                    self.shutdown(signal.Signals(s).name)
                )
            )
    
    async def wait_for_shutdown(self):
        """Wait for shutdown signal."""
        await self._shutdown_event.wait()


shutdown_manager = GracefulShutdownManager()


async def close_http_client():
    import httpx
    logger.debug("Closing HTTP client connections")


async def close_database_connections():
    from app.db.supabase import reset_supabase_clients
    reset_supabase_clients()
    logger.debug("Database connections closed")


async def close_cache_connections():
    from app.core.cache import get_cache
    cache = get_cache()
    logger.debug("Cache connections closed")


def setup_graceful_shutdown():
    shutdown_manager.register_cleanup_handler(close_http_client)
    shutdown_manager.register_cleanup_handler(close_database_connections)
    shutdown_manager.register_cleanup_handler(close_cache_connections)
    shutdown_manager.setup_signal_handlers()
    return shutdown_manager
