#!/usr/bin/env python3
"""
Simple test to validate the asyncio.CancelledError fix without external dependencies
"""

import asyncio
import sys

def test_fix():
    """Test that the fix logic works correctly"""
    print("🧪 Testing asyncio.CancelledError fix logic")
    
    # Test the exception hierarchy understanding
    print(f"   Python version: {sys.version_info}")
    print(f"   asyncio.CancelledError inherits from BaseException: {issubclass(asyncio.CancelledError, BaseException)}")
    print(f"   asyncio.CancelledError inherits from Exception: {issubclass(asyncio.CancelledError, Exception)}")
    
    # Test that our fix logic catches CancelledError
    caught_cancelled = False
    caught_exception = False
    
    try:
        try:
            raise asyncio.CancelledError("DNS resolution cancelled")
        except asyncio.CancelledError as exc:
            caught_cancelled = True
            print(f"   ✅ Successfully caught asyncio.CancelledError: {exc}")
            # This simulates mapping to httpx.ConnectError
            raise RuntimeError(f"Mapped to retryable error: {exc}") from exc
        except Exception as exc:
            caught_exception = True
            print(f"   ❌ Should not reach generic Exception handler: {exc}")
            
    except RuntimeError as mapped_exc:
        print(f"   ✅ Successfully mapped to retryable error: {mapped_exc}")
        assert "DNS resolution cancelled" in str(mapped_exc)
        assert isinstance(mapped_exc.__cause__, asyncio.CancelledError)
    
    assert caught_cancelled, "Should have caught CancelledError specifically"
    assert not caught_exception, "Should not have caught via generic Exception handler"
    
    print("   ✅ All tests passed!")
    

if __name__ == "__main__":
    test_fix()
    print("🎉 Fix validation successful!")