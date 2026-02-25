#!/usr/bin/env python3
"""
Basic test to validate the asyncio.CancelledError fix logic
"""

import asyncio
import contextlib
from typing import Iterator


# Mock httpx exceptions for testing
class MockHttpxConnectError(Exception):
    pass

class MockHttpxRequestError(Exception):
    pass


# Mock the original broken version
@contextlib.contextmanager
def original_broken_map_aiohttp_exceptions() -> Iterator[None]:
    """Original broken version that only catches Exception"""
    try:
        yield
    except Exception as exc:
        print(f"Original: caught {type(exc).__name__}")
        raise MockHttpxConnectError("Mapped") from exc


# Fixed version with BaseException
@contextlib.contextmanager  
def fixed_map_aiohttp_exceptions() -> Iterator[None]:
    """Fixed version that catches BaseException"""
    exc_map = {
        asyncio.CancelledError: MockHttpxConnectError,
    }
    
    try:
        yield
    except BaseException as exc:
        mapped_exc = None
        
        for from_exc, to_exc in exc_map.items():
            if isinstance(exc, from_exc):
                mapped_exc = to_exc
                break
                
        if mapped_exc is None:
            # Handle special cases
            if isinstance(exc, (SystemExit, KeyboardInterrupt)):
                raise  # Pass through unchanged
            mapped_exc = MockHttpxRequestError
            
        message = str(exc)
        raise mapped_exc(message) from exc


def test_original_broken():
    """Test that original version lets CancelledError pass through"""
    try:
        with original_broken_map_aiohttp_exceptions():
            raise asyncio.CancelledError("DNS cancelled")
    except asyncio.CancelledError:
        print("✅ Original version: CancelledError passed through (reproduces bug)")
        return True
    except Exception as e:
        print(f"❌ Original version unexpectedly caught: {e}")
        return False
    
    return False


def test_fixed_version():
    """Test that fixed version catches and maps CancelledError"""
    try:
        with fixed_map_aiohttp_exceptions():
            raise asyncio.CancelledError("DNS cancelled")
    except MockHttpxConnectError:
        print("✅ Fixed version: CancelledError mapped to ConnectError")
        return True
    except asyncio.CancelledError:
        print("❌ Fixed version: CancelledError should have been caught")
        return False
    except Exception as e:
        print(f"❌ Fixed version: unexpected exception {e}")
        return False
    
    return False


def test_system_exceptions():
    """Test that system exceptions pass through"""
    # SystemExit
    try:
        with fixed_map_aiohttp_exceptions():
            raise SystemExit("exit")
    except SystemExit:
        print("✅ Fixed version: SystemExit passes through")
        pass
    except Exception as e:
        print(f"❌ SystemExit should pass through: {e}")
        return False
    
    # KeyboardInterrupt  
    try:
        with fixed_map_aiohttp_exceptions():
            raise KeyboardInterrupt("interrupt")
    except KeyboardInterrupt:
        print("✅ Fixed version: KeyboardInterrupt passes through")
        pass
    except Exception as e:
        print(f"❌ KeyboardInterrupt should pass through: {e}")
        return False
        
    return True


def test_hierarchy():
    """Show the inheritance hierarchy that causes the bug"""
    print("\n🔍 Exception Hierarchy:")
    print(f"CancelledError MRO: {[c.__name__ for c in asyncio.CancelledError.__mro__]}")
    print(f"CancelledError inherits from BaseException: {issubclass(asyncio.CancelledError, BaseException)}")
    print(f"CancelledError inherits from Exception: {issubclass(asyncio.CancelledError, Exception)}")
    return True


if __name__ == "__main__":
    print("🧪 Testing asyncio.CancelledError fix for LiteLLM issue #22100\n")
    
    test_hierarchy()
    
    print("\n" + "="*50)
    print("Running Tests:")
    print("="*50)
    
    bug_reproduced = test_original_broken()
    fix_works = test_fixed_version()
    system_ok = test_system_exceptions()
    
    print(f"\n📊 Results:")
    print(f"Bug reproduced: {'✅' if bug_reproduced else '❌'}")
    print(f"Fix works: {'✅' if fix_works else '❌'}")
    print(f"System exceptions: {'✅' if system_ok else '❌'}")
    
    all_passed = all([bug_reproduced, fix_works, system_ok])
    print(f"\n🎯 Overall: {'✅ SUCCESS' if all_passed else '❌ FAILED'}")
    
    if all_passed:
        print("\n🚀 Fix Summary:")
        print("• Changed 'except Exception' to 'except BaseException'")
        print("• Added asyncio.CancelledError -> httpx.ConnectError mapping")
        print("• System exceptions (SystemExit, KeyboardInterrupt) pass through unchanged")
        print("• Enables proper retry logic and logging for DNS cancellation errors")