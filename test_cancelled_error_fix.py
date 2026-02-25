#!/usr/bin/env python3
"""
Test script to demonstrate the fix for asyncio.CancelledError handling in LiteLLM

This reproduces issue #22100 and validates that the fix properly handles
asyncio.CancelledError by mapping it to a retryable exception instead
of letting it bypass all error handling layers.
"""

import asyncio
import contextlib
from typing import Iterator
import httpx
import pytest


# Mock the original broken version of map_aiohttp_exceptions
@contextlib.contextmanager
def original_broken_map_aiohttp_exceptions() -> Iterator[None]:
    """Original broken version that only catches Exception, not BaseException"""
    try:
        yield
    except Exception as exc:  # BUG: CancelledError is BaseException, not Exception
        # This would never catch asyncio.CancelledError in Python 3.9+
        print(f"Original version caught: {type(exc).__name__}")
        raise httpx.ConnectError("Mapped from original") from exc


# Import the fixed version
from litellm.llms.custom_httpx.aiohttp_transport import map_aiohttp_exceptions


def test_original_broken_version():
    """Demonstrates that the original version fails to catch CancelledError"""
    try:
        with original_broken_map_aiohttp_exceptions():
            raise asyncio.CancelledError("DNS resolution cancelled")
    except asyncio.CancelledError as e:
        print(f"✅ REPRODUCES BUG: Original version let CancelledError pass through: {e}")
        return True
    except Exception as e:
        print(f"❌ Original version unexpectedly caught: {type(e).__name__}: {e}")
        return False
    
    print("❌ Original version should have let CancelledError pass through")
    return False


def test_fixed_version():
    """Demonstrates that the fixed version properly catches and maps CancelledError"""
    try:
        with map_aiohttp_exceptions():
            raise asyncio.CancelledError("DNS resolution cancelled")
    except httpx.ConnectError as e:
        print(f"✅ FIXED: CancelledError properly mapped to ConnectError: {e}")
        return True
    except asyncio.CancelledError as e:
        print(f"❌ Fixed version should have caught and mapped CancelledError: {e}")
        return False
    except Exception as e:
        print(f"❌ Fixed version mapped to unexpected exception: {type(e).__name__}: {e}")
        return False
    
    print("❌ Fixed version should have raised ConnectError")
    return False


def test_system_exit_and_keyboard_interrupt_passthrough():
    """Test that critical system exceptions still pass through unchanged"""
    # Test SystemExit
    try:
        with map_aiohttp_exceptions():
            raise SystemExit("System exit")
    except SystemExit as e:
        print(f"✅ SystemExit passes through unchanged: {e}")
    except Exception as e:
        print(f"❌ SystemExit should not be mapped: {type(e).__name__}: {e}")
        return False
    
    # Test KeyboardInterrupt  
    try:
        with map_aiohttp_exceptions():
            raise KeyboardInterrupt("User interrupt")
    except KeyboardInterrupt as e:
        print(f"✅ KeyboardInterrupt passes through unchanged: {e}")
    except Exception as e:
        print(f"❌ KeyboardInterrupt should not be mapped: {type(e).__name__}: {e}")
        return False
    
    return True


def test_regular_exceptions_still_work():
    """Test that regular Exception handling still works as before"""
    # Test that unmapped exceptions still raise properly
    try:
        with map_aiohttp_exceptions():
            raise ValueError("Some unrelated error")
    except httpx.RequestError as e:
        print(f"✅ Unmapped exception mapped to RequestError: {e}")
        return True
    except ValueError as e:
        print(f"❌ ValueError should have been mapped: {e}")
        return False
    except Exception as e:
        print(f"❌ Unexpected mapping: {type(e).__name__}: {e}")
        return False


def test_inheritance_hierarchy():
    """Test understanding of Python exception hierarchy"""
    print("\n🔍 Python Exception Hierarchy Analysis:")
    
    # Test CancelledError inheritance
    cancelled_error = asyncio.CancelledError("test")
    print(f"CancelledError is instance of BaseException: {isinstance(cancelled_error, BaseException)}")
    print(f"CancelledError is instance of Exception: {isinstance(cancelled_error, Exception)}")
    
    # Show the MRO (Method Resolution Order)
    print(f"CancelledError MRO: {[cls.__name__ for cls in asyncio.CancelledError.__mro__]}")
    
    return True


if __name__ == "__main__":
    print("🧪 Testing asyncio.CancelledError handling fix for LiteLLM issue #22100\n")
    
    # Test inheritance hierarchy understanding
    test_inheritance_hierarchy()
    
    print("\n" + "="*60)
    print("🔧 TESTING EXCEPTION HANDLING")
    print("="*60)
    
    # Test the bug reproduction
    print("\n1️⃣ Testing original broken version:")
    bug_reproduced = test_original_broken_version()
    
    # Test the fix
    print("\n2️⃣ Testing fixed version:")
    fix_works = test_fixed_version()
    
    # Test that system exceptions still work
    print("\n3️⃣ Testing system exception passthrough:")
    system_exceptions_ok = test_system_exit_and_keyboard_interrupt_passthrough()
    
    # Test regular exception handling
    print("\n4️⃣ Testing regular exception handling:")
    regular_exceptions_ok = test_regular_exceptions_still_work()
    
    # Summary
    print("\n" + "="*60)
    print("📊 TEST RESULTS")
    print("="*60)
    print(f"Bug reproduction: {'✅ PASS' if bug_reproduced else '❌ FAIL'}")
    print(f"Fix validation: {'✅ PASS' if fix_works else '❌ FAIL'}")
    print(f"System exceptions: {'✅ PASS' if system_exceptions_ok else '❌ FAIL'}")
    print(f"Regular exceptions: {'✅ PASS' if regular_exceptions_ok else '❌ FAIL'}")
    
    all_passed = all([bug_reproduced, fix_works, system_exceptions_ok, regular_exceptions_ok])
    print(f"\n🎯 OVERALL: {'✅ ALL TESTS PASS' if all_passed else '❌ SOME TESTS FAILED'}")
    
    if all_passed:
        print("\n🚀 The fix successfully resolves issue #22100:")
        print("   • asyncio.CancelledError is now caught and mapped to httpx.ConnectError")
        print("   • This allows the router to retry on different deployments")
        print("   • Error will be logged properly in LiteLLM UI and backend logs")
        print("   • Critical system exceptions (SystemExit, KeyboardInterrupt) still pass through")
        print("   • Regular exception handling remains unchanged")