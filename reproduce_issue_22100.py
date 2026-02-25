#!/usr/bin/env python3
"""
Reproduction script for LiteLLM issue #22100

This script demonstrates the asyncio.CancelledError handling issue and shows
how the fix resolves it.

Issue: asyncio.CancelledError in aiohttp transport bypasses retry logic, 
       logging, and exception mapping

Root Cause: asyncio.CancelledError inherits from BaseException (Python 3.9+), 
            not Exception, so it bypasses all Exception handlers

Original Problem:
1. map_aiohttp_exceptions catches Exception → CancelledError passes through
2. router._acompletion catches Exception → CancelledError never retried/logged  
3. Client gets bare 500 Internal Server Error

Fix: Catch asyncio.CancelledError specifically and map to httpx.ConnectError
"""

import asyncio
import sys
import contextlib
from typing import Iterator

# Simulate the ORIGINAL (buggy) exception handler
@contextlib.contextmanager
def buggy_map_aiohttp_exceptions() -> Iterator[None]:
    """Original implementation - only catches Exception"""
    try:
        yield
    except Exception as exc:
        print(f"🐛 BUGGY: Caught Exception: {exc}")
        # In real code, this would map to httpx exceptions
        raise RuntimeError(f"Mapped: {exc}") from exc


# Our FIXED exception handler (from the fix)
@contextlib.contextmanager
def fixed_map_aiohttp_exceptions() -> Iterator[None]:
    """Fixed implementation - handles asyncio.CancelledError specifically"""
    try:
        yield
    except asyncio.CancelledError as exc:
        # Handle asyncio.CancelledError specifically since it inherits from BaseException
        # in Python 3.9+, not Exception. Map it to a retryable ConnectError.
        message = f"Request cancelled during DNS resolution or connection: {str(exc)}"
        print(f"✅ FIXED: Caught asyncio.CancelledError: {message}")
        # In real code, this would be: raise httpx.ConnectError(message) from exc
        raise RuntimeError(f"Retryable connection error: {message}") from exc
    except Exception as exc:
        print(f"✅ FIXED: Caught other Exception: {exc}")
        raise RuntimeError(f"Mapped: {exc}") from exc


def test_exception_hierarchy():
    """Demonstrate the root cause of the issue"""
    print("🔬 Exception Hierarchy Analysis:")
    print(f"   asyncio.CancelledError.__bases__ = {asyncio.CancelledError.__bases__}")
    print(f"   isinstance(CancelledError(), Exception) = {isinstance(asyncio.CancelledError(), Exception)}")
    print(f"   isinstance(CancelledError(), BaseException) = {isinstance(asyncio.CancelledError(), BaseException)}")
    print(f"   Python version: {sys.version_info}")
    print()


def test_buggy_behavior():
    """Demonstrate how the original code fails to catch CancelledError"""
    print("🐛 Testing ORIGINAL (buggy) behavior:")
    
    try:
        with buggy_map_aiohttp_exceptions():
            raise asyncio.CancelledError("DNS resolution cancelled")
    except asyncio.CancelledError as e:
        print(f"   ❌ CancelledError passed through uncaught: {e}")
        print("   ❌ This would bypass retry logic and logging!")
    except Exception as e:
        print(f"   ✅ Caught and mapped: {e}")
    print()


def test_fixed_behavior():
    """Demonstrate how the fixed code properly catches CancelledError"""
    print("✅ Testing FIXED behavior:")
    
    try:
        with fixed_map_aiohttp_exceptions():
            raise asyncio.CancelledError("DNS resolution cancelled")
    except RuntimeError as e:
        print(f"   ✅ CancelledError properly caught and mapped: {e}")
        print("   ✅ This would trigger retry logic in router!")
    except Exception as e:
        print(f"   ❓ Unexpected exception: {e}")
    print()


def test_regular_exceptions():
    """Verify that regular exceptions still work correctly"""
    print("🧪 Testing regular exception handling:")
    
    # Test with the fixed handler
    try:
        with fixed_map_aiohttp_exceptions():
            raise ValueError("Regular exception")
    except RuntimeError as e:
        print(f"   ✅ Regular exception properly handled: {e}")
    except Exception as e:
        print(f"   ❓ Unexpected: {e}")
    print()


async def simulate_real_world_scenario():
    """Simulate the real-world aiohttp scenario from the issue"""
    print("🌍 Simulating real-world aiohttp DNS cancellation scenario:")
    
    async def simulate_aiohttp_dns_resolution():
        """Simulate what happens in aiohttp during DNS resolution"""
        print("   📡 Starting DNS resolution...")
        await asyncio.sleep(0.001)  # Simulate some async work
        
        # Simulate cancellation during DNS resolution (the real issue)
        print("   ⚡ DNS resolution cancelled!")
        raise asyncio.CancelledError("DNS resolution cancelled during connector operation")
    
    # Test with buggy handler
    print("\n   🐛 With ORIGINAL handler:")
    try:
        with buggy_map_aiohttp_exceptions():
            await simulate_aiohttp_dns_resolution()
    except asyncio.CancelledError:
        print("   ❌ CancelledError not caught - would bypass router retry logic")
    except Exception as e:
        print(f"   ✅ Mapped exception: {e}")
    
    # Test with fixed handler  
    print("\n   ✅ With FIXED handler:")
    try:
        with fixed_map_aiohttp_exceptions():
            await simulate_aiohttp_dns_resolution()
    except RuntimeError as e:
        print(f"   ✅ CancelledError caught and mapped: {e}")
        print("   ✅ Router would retry on different deployment!")
    except Exception as e:
        print(f"   ❓ Unexpected: {e}")
    
    print()


def show_impact_summary():
    """Show the impact of the fix"""
    print("📊 Impact Summary:")
    print()
    print("BEFORE (Buggy):")
    print("   ❌ asyncio.CancelledError bypasses all exception handling")
    print("   ❌ No retry on alternative deployments")
    print("   ❌ No logging in proxy logs or UI")  
    print("   ❌ Client gets bare 500 Internal Server Error")
    print("   ❌ num_retries and fallbacks completely bypassed")
    print()
    print("AFTER (Fixed):")
    print("   ✅ asyncio.CancelledError caught and mapped to httpx.ConnectError")
    print("   ✅ Router retries on alternative deployments") 
    print("   ✅ Proper logging in proxy logs and UI")
    print("   ✅ Client gets helpful error or successful retry")
    print("   ✅ Full retry/fallback logic triggered")
    print()


async def main():
    """Run the full demonstration"""
    print("🚀 LiteLLM Issue #22100 - asyncio.CancelledError Fix Demonstration")
    print("=" * 70)
    print()
    
    test_exception_hierarchy()
    test_buggy_behavior()
    test_fixed_behavior()
    test_regular_exceptions()
    await simulate_real_world_scenario()
    show_impact_summary()
    
    print("🎯 Conclusion:")
    print("   The fix ensures asyncio.CancelledError is properly handled,")
    print("   enabling retry logic and proper error reporting for production")
    print("   LiteLLM deployments with multiple Azure OpenAI endpoints.")


if __name__ == "__main__":
    asyncio.run(main())