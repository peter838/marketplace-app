"""
Tests for decorators module
"""
import pytest
import asyncio
import time
from unittest.mock import patch, MagicMock

from app.utils.decorators import (
    timer,
    retry,
    log_execution,
    cache_result,
)


class TestTimerDecorator:
    """Test timer decorator"""
    
    def test_timer_sync_function(self):
        """Test timing a synchronous function"""
        @timer()
        def slow_function():
            time.sleep(0.01)
            return "done"
        
        with patch('app.utils.decorators.logger') as mock_logger:
            result = slow_function()
            assert result == "done"
            mock_logger.debug.assert_called_once()
            log_message = mock_logger.debug.call_args[0][0]
            assert "slow_function" in log_message
            assert "took" in log_message
    
    def test_timer_with_custom_name(self):
        """Test timer with custom name"""
        @timer(name="custom_operation")
        def my_function():
            return "done"
        
        with patch('app.utils.decorators.logger') as mock_logger:
            my_function()
            log_message = mock_logger.debug.call_args[0][0]
            assert "custom_operation" in log_message
    
    @pytest.mark.asyncio
    async def test_timer_async_function(self):
        """Test timing an async function"""
        @timer()
        async def async_function():
            await asyncio.sleep(0.01)
            return "done"
        
        with patch('app.utils.decorators.logger') as mock_logger:
            result = await async_function()
            assert result == "done"
            mock_logger.debug.assert_called_once()
            log_message = mock_logger.debug.call_args[0][0]
            assert "async_function" in log_message
    
    def test_timer_preserves_function_metadata(self):
        """Test that timer preserves function name and docstring"""
        @timer()
        def my_function():
            """My docstring"""
            return "done"
        
        assert my_function.__name__ == "my_function"
        assert my_function.__doc__ == "My docstring"
    
    def test_timer_logs_even_on_exception(self):
        """Test that timer logs even when function raises"""
        @timer()
        def failing_function():
            raise ValueError("Test error")
        
        with patch('app.utils.decorators.logger') as mock_logger:
            with pytest.raises(ValueError):
                failing_function()
            mock_logger.debug.assert_called_once()


class TestRetryDecorator:
    """Test retry decorator"""
    
    @pytest.mark.asyncio
    async def test_retry_async_success_first_attempt(self):
        """Test async function succeeds on first attempt"""
        call_count = 0
        
        @retry(max_attempts=3, delay=0.01)
        async def async_function():
            nonlocal call_count
            call_count += 1
            return "success"
        
        result = await async_function()
        assert result == "success"
        assert call_count == 1
    
    @pytest.mark.asyncio
    async def test_retry_async_success_after_retries(self):
        """Test async function succeeds after retries"""
        call_count = 0
        
        @retry(max_attempts=3, delay=0.01)
        async def async_function():
            nonlocal call_count
            call_count += 1
            if call_count < 3:
                raise ValueError("Temporary error")
            return "success"
        
        result = await async_function()
        assert result == "success"
        assert call_count == 3
    
    @pytest.mark.asyncio
    async def test_retry_async_exhausts_all_attempts(self):
        """Test async function exhausts all retry attempts"""
        call_count = 0
        
        @retry(max_attempts=3, delay=0.01)
        async def async_function():
            nonlocal call_count
            call_count += 1
            raise ValueError("Persistent error")
        
        with pytest.raises(ValueError, match="Persistent error"):
            await async_function()
        assert call_count == 3
    
    @pytest.mark.asyncio
    async def test_retry_async_specific_exceptions(self):
        """Test retry only catches specified exceptions"""
        call_count = 0
        
        @retry(max_attempts=3, delay=0.01, exceptions=(IOError,))
        async def async_function():
            nonlocal call_count
            call_count += 1
            raise ValueError("Not retryable")
        
        with pytest.raises(ValueError, match="Not retryable"):
            await async_function()
        assert call_count == 1  # No retries for ValueError
    
    def test_retry_sync_success_first_attempt(self):
        """Test sync function succeeds on first attempt"""
        call_count = 0
        
        @retry(max_attempts=3, delay=0.01)
        def sync_function():
            nonlocal call_count
            call_count += 1
            return "success"
        
        result = sync_function()
        assert result == "success"
        assert call_count == 1
    
    def test_retry_sync_success_after_retries(self):
        """Test sync function succeeds after retries"""
        call_count = 0
        
        @retry(max_attempts=3, delay=0.01)
        def sync_function():
            nonlocal call_count
            call_count += 1
            if call_count < 3:
                raise ValueError("Temporary error")
            return "success"
        
        result = sync_function()
        assert result == "success"
        assert call_count == 3
    
    def test_retry_sync_exhausts_all_attempts(self):
        """Test sync function exhausts all retry attempts"""
        call_count = 0
        
        @retry(max_attempts=3, delay=0.01)
        def sync_function():
            nonlocal call_count
            call_count += 1
            raise ValueError("Persistent error")
        
        with pytest.raises(ValueError, match="Persistent error"):
            sync_function()
        assert call_count == 3
    
    def test_retry_with_backoff(self):
        """Test retry with exponential backoff"""
        call_count = 0
        sleep_calls = []
        
        @retry(max_attempts=3, delay=0.1, backoff=2.0)
        def sync_function():
            nonlocal call_count
            call_count += 1
            if call_count < 3:
                raise ValueError("Error")
            return "success"
        
        with patch('time.sleep', side_effect=lambda x: sleep_calls.append(x)):
            sync_function()
        
        # Should sleep with exponential backoff: 0.1, 0.2
        assert sleep_calls == [0.1, 0.2]
    
    @pytest.mark.asyncio
    async def test_retry_async_with_backoff(self):
        """Test async retry with exponential backoff"""
        call_count = 0
        sleep_calls = []
        
        @retry(max_attempts=3, delay=0.1, backoff=2.0)
        async def async_function():
            nonlocal call_count
            call_count += 1
            if call_count < 3:
                raise ValueError("Error")
            return "success"
        
        async def mock_sleep(x):
            sleep_calls.append(x)
        
        with patch('asyncio.sleep', side_effect=mock_sleep):
            await async_function()
        
        assert sleep_calls == [0.1, 0.2]
    
    def test_retry_logs_warning(self):
        """Test that retry logs warning on failure"""
        @retry(max_attempts=2, delay=0.01)
        def failing_function():
            raise ValueError("Error")
        
        with patch('app.utils.decorators.logger') as mock_logger:
            with pytest.raises(ValueError):
                failing_function()
            # Should log warning for retry attempt
            mock_logger.warning.assert_called()


class TestLogExecutionDecorator:
    """Test log_execution decorator"""
    
    def test_log_sync_function_success(self):
        """Test logging sync function success"""
        @log_execution(level="info")
        def my_function():
            return "done"
        
        with patch('app.utils.decorators.logger') as mock_logger:
            result = my_function()
            assert result == "done"
            assert mock_logger.info.call_count == 2
            assert "Entering my_function" in mock_logger.info.call_args_list[0][0][0]
            assert "Exiting my_function successfully" in mock_logger.info.call_args_list[1][0][0]
    
    def test_log_sync_function_error(self):
        """Test logging sync function error"""
        @log_execution(level="info")
        def failing_function():
            raise ValueError("Test error")
        
        with patch('app.utils.decorators.logger') as mock_logger:
            with pytest.raises(ValueError):
                failing_function()
            mock_logger.info.assert_called_once()
            mock_logger.error.assert_called_once()
            assert "with error" in mock_logger.error.call_args[0][0]
    
    @pytest.mark.asyncio
    async def test_log_async_function_success(self):
        """Test logging async function success"""
        @log_execution(level="debug")
        async def async_function():
            return "done"
        
        with patch('app.utils.decorators.logger') as mock_logger:
            result = await async_function()
            assert result == "done"
            assert mock_logger.debug.call_count == 2
    
    @pytest.mark.asyncio
    async def test_log_async_function_error(self):
        """Test logging async function error"""
        @log_execution(level="info")
        async def failing_function():
            raise ValueError("Test error")
        
        with patch('app.utils.decorators.logger') as mock_logger:
            with pytest.raises(ValueError):
                await failing_function()
            mock_logger.error.assert_called_once()
    
    def test_log_with_different_levels(self):
        """Test logging with different log levels"""
        @log_execution(level="warning")
        def my_function():
            return "done"
        
        with patch('app.utils.decorators.logger') as mock_logger:
            my_function()
            mock_logger.warning.assert_called()


class TestCacheResultDecorator:
    """Test cache_result decorator"""
    
    def test_cache_sync_function(self):
        """Test caching sync function results"""
        call_count = 0
        
        @cache_result(ttl_seconds=60)
        def expensive_function(x):
            nonlocal call_count
            call_count += 1
            return x * 2
        
        result1 = expensive_function(5)
        result2 = expensive_function(5)
        
        assert result1 == 10
        assert result2 == 10
        assert call_count == 1  # Function only called once
    
    def test_cache_different_args(self):
        """Test caching with different arguments"""
        call_count = 0
        
        @cache_result(ttl_seconds=60)
        def expensive_function(x):
            nonlocal call_count
            call_count += 1
            return x * 2
        
        result1 = expensive_function(5)
        result2 = expensive_function(10)
        
        assert result1 == 10
        assert result2 == 20
        assert call_count == 2  # Called twice for different args
    
    def test_cache_with_kwargs(self):
        """Test caching with keyword arguments"""
        call_count = 0
        
        @cache_result(ttl_seconds=60)
        def expensive_function(x, y=1):
            nonlocal call_count
            call_count += 1
            return x * y
        
        result1 = expensive_function(5, y=2)
        result2 = expensive_function(5, y=2)
        
        assert result1 == 10
        assert result2 == 10
        assert call_count == 1
    
    def test_cache_expires(self):
        """Test that cache expires after TTL"""
        call_count = 0
        
        @cache_result(ttl_seconds=0)  # Immediate expiration
        def expensive_function(x):
            nonlocal call_count
            call_count += 1
            return x * 2
        
        result1 = expensive_function(5)
        result2 = expensive_function(5)
        
        assert result1 == 10
        assert result2 == 10
        assert call_count == 2  # Called twice because cache expired
    
    @pytest.mark.asyncio
    async def test_cache_async_function(self):
        """Test caching async function results"""
        call_count = 0
        
        @cache_result(ttl_seconds=60)
        async def async_function(x):
            nonlocal call_count
            call_count += 1
            return x * 2
        
        result1 = await async_function(5)
        result2 = await async_function(5)
        
        assert result1 == 10
        assert result2 == 10
        assert call_count == 1
    
    def test_cache_clear(self):
        """Test clearing the cache"""
        call_count = 0
        
        @cache_result(ttl_seconds=60)
        def expensive_function(x):
            nonlocal call_count
            call_count += 1
            return x * 2
        
        expensive_function(5)
        expensive_function.clear_cache()
        expensive_function(5)
        
        assert call_count == 2
    
    def test_cache_different_functions(self):
        """Test that different functions have separate caches"""
        call_count1 = 0
        call_count2 = 0
        
        @cache_result(ttl_seconds=60)
        def function1(x):
            nonlocal call_count1
            call_count1 += 1
            return x * 2
        
        @cache_result(ttl_seconds=60)
        def function2(x):
            nonlocal call_count2
            call_count2 += 1
            return x * 3
        
        function1(5)
        function2(5)
        function1(5)
        function2(5)
        
        assert call_count1 == 1
        assert call_count2 == 1
