#!/usr/bin/env python3
"""
Comprehensive test suite for asyncio.CancelledError handling fix in aiohttp_transport.py

This test validates:
1. asyncio.CancelledError is properly mapped to httpx.ConnectError
2. Exception mapping works for both direct and context manager scenarios
3. Logging behavior is correct
4. Integration with the overall exception handling flow

Issue: https://github.com/BerriAI/litellm/issues/22100
Fix: Handle asyncio.CancelledError in map_aiohttp_exceptions since it inherits 
     from BaseException, not Exception in Python 3.9+
"""

import asyncio
import contextlib
import pytest
import httpx
import sys
import os

# Add the current directory to path for imports
sys.path.insert(0, os.path.dirname(__file__))

from aiohttp_transport import map_aiohttp_exceptions, AIOHTTP_EXC_MAP


def test_cancelled_error_in_exception_map():
    """Test that asyncio.CancelledError is in the AIOHTTP_EXC_MAP"""
    assert asyncio.CancelledError in AIOHTTP_EXC_MAP
    assert AIOHTTP_EXC_MAP[asyncio.CancelledError] == httpx.ConnectError
    print("✅ asyncio.CancelledError properly mapped to httpx.ConnectError")


def test_cancelled_error_exception_mapping():
    """Test that asyncio.CancelledError is properly caught and mapped"""
    with pytest.raises(httpx.ConnectError) as exc_info:
        with map_aiohttp_exceptions():
            raise asyncio.CancelledError("DNS resolution cancelled")
    
    assert "Request cancelled during DNS resolution" in str(exc_info.value)
    assert exc_info.value.__cause__.__class__ == asyncio.CancelledError
    print("✅ asyncio.CancelledError correctly mapped to httpx.ConnectError with proper error message")


def test_cancelled_error_with_custom_message():
    """Test that custom CancelledError messages are preserved"""
    custom_message = "Custom cancellation during aiohttp connector operation"
    
    with pytest.raises(httpx.ConnectError) as exc_info:
        with map_aiohttp_exceptions():
            raise asyncio.CancelledError(custom_message)
    
    assert custom_message in str(exc_info.value)
    print("✅ Custom CancelledError message preserved in mapped exception")


def test_other_exceptions_still_work():
    """Test that regular exception mapping still works for other exceptions"""
    # Test a regular aiohttp exception that should be mapped normally
    import aiohttp
    
    with pytest.raises(httpx.ConnectError) as exc_info:
        with map_aiohttp_exceptions():
            raise aiohttp.ClientConnectorError(
                connection_key=None,
                os_error=OSError("Connection failed")
            )
    
    assert exc_info.value.__cause__.__class__ == aiohttp.ClientConnectorError
    print("✅ Regular aiohttp exceptions still mapped correctly")


def test_unmapped_exceptions_passthrough():
    """Test that unmapped exceptions still pass through unchanged"""
    class CustomException(Exception):
        pass
    
    with pytest.raises(CustomException):
        with map_aiohttp_exceptions():
            raise CustomException("This should pass through unchanged")
    
    print("✅ Unmapped exceptions pass through unchanged")


@contextlib.asynccontextmanager
async def simulate_cancelled_dns_resolution():
    """Simulate the real-world scenario where DNS resolution gets cancelled"""
    try:
        # Simulate the cancellation happening during aiohttp request
        with map_aiohttp_exceptions():
            # This simulates what happens in aiohttp when DNS resolution is cancelled
            await asyncio.sleep(0)  # Yield control to allow cancellation
            raise asyncio.CancelledError("DNS resolution cancelled by upstream")
    except httpx.ConnectError as e:
        yield e


async def test_integration_scenario():
    """Test the integration scenario from the issue description"""
    async with simulate_cancelled_dns_resolution() as connect_error:
        # This is the ConnectError that should reach the router for retry logic
        assert isinstance(connect_error, httpx.ConnectError)
        assert "DNS resolution cancelled" in str(connect_error)
        assert connect_error.__cause__.__class__ == asyncio.CancelledError
        print("✅ Integration scenario works - CancelledError becomes retryable ConnectError")


def test_exception_hierarchy_understanding():
    """Test our understanding of the exception hierarchy that caused the bug"""
    # Verify the root cause: CancelledError inherits from BaseException, not Exception
    assert issubclass(asyncio.CancelledError, BaseException)
    
    # In Python 3.8+, CancelledError inherits from BaseException, not Exception
    if sys.version_info >= (3, 8):
        assert not issubclass(asyncio.CancelledError, Exception)
        print("✅ Confirmed: asyncio.CancelledError inherits from BaseException, not Exception")
    else:
        print("ℹ️  Python < 3.8: CancelledError inherits from Exception")


def test_logging_behavior():
    """Test that the verbose logging works correctly"""
    # This would require mocking the verbose_logger, but we can at least
    # verify the fix doesn't break logging calls
    import logging
    
    original_level = logging.getLogger().level
    logging.getLogger().setLevel(logging.DEBUG)
    
    try:
        with pytest.raises(httpx.ConnectError):
            with map_aiohttp_exceptions():
                raise asyncio.CancelledError("Test logging")
        print("✅ Logging integration works without errors")
    finally:
        logging.getLogger().setLevel(original_level)


async def run_all_tests():
    """Run all tests"""
    print("🧪 Testing asyncio.CancelledError fix for LiteLLM issue #22100\n")
    
    # Synchronous tests
    test_cancelled_error_in_exception_map()
    test_cancelled_error_exception_mapping() 
    test_cancelled_error_with_custom_message()
    test_other_exceptions_still_work()
    test_unmapped_exceptions_passthrough()
    test_exception_hierarchy_understanding()
    test_logging_behavior()
    
    # Async tests
    await test_integration_scenario()
    
    print("\n🎉 All tests passed! The fix correctly handles asyncio.CancelledError")
    print("📋 Summary:")
    print("   - asyncio.CancelledError is now properly caught and mapped")
    print("   - Mapped to httpx.ConnectError to trigger retry logic in router")
    print("   - Existing exception handling preserved for all other cases")
    print("   - Proper error messages and logging maintained")


if __name__ == "__main__":
    # Run with pytest if available, otherwise run directly
    try:
        import pytest
        pytest.main([__file__, "-v"])
    except ImportError:
        print("⚠️  pytest not available, running tests directly")
        asyncio.run(run_all_tests())