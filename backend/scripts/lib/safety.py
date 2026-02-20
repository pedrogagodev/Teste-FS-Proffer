"""Safety Guard Module for SmartPrice Load Testing.

This module prevents accidental execution of load testing and data generation
scripts in production environments. It requires explicit environment markers
to confirm the target environment is safe for destructive operations.

Usage:
    # As a decorator
    @require_test_environment
    async def run_load_test():
        ...

    # As a manual check
    SafetyGuard.check()  # Raises SafetyError if not in test environment

    # For cleanup operations
    if SafetyGuard.confirm_cleanup():
        await cleanup_data()

Environment Requirements:
    Set LOAD_TEST_ENVIRONMENT=true to mark environment as safe for testing.
"""

import asyncio
import functools
import os
from typing import Any, Callable, TypeVar

F = TypeVar("F", bound=Callable[..., Any])


class SafetyError(RuntimeError):
    """Exception raised when safety checks fail.

    This error indicates that an operation was attempted in an unsafe
    environment (e.g., production) without proper safeguards.
    """

    pass


class SafetyGuard:
    """Prevents accidental execution in production environments.

    This class provides mechanisms to verify that the current environment
    is safe for load testing, data generation, and other potentially
    destructive operations.

    Attributes:
        FORBIDDEN_ENVIRONMENTS: Set of environment names that are strictly
            prohibited for testing operations (case-insensitive).
        REQUIRED_MARKER: Environment variable name that must be set to
            confirm the environment is safe for testing.
    """

    FORBIDDEN_ENVIRONMENTS: set[str] = {"production", "prod", "prd"}
    REQUIRED_MARKER: str = "LOAD_TEST_ENVIRONMENT"

    @classmethod
    def check(cls) -> None:
        """Validate that the current environment is safe for testing.

        Raises:
            SafetyError: If any of the following conditions are met:
                - Environment variable matches a forbidden environment
                - Required safety marker is not set
                - Required safety marker is set but not "true"

        Example:
            >>> SafetyGuard.check()  # OK if LOAD_TEST_ENVIRONMENT=true
            >>> # Raises SafetyError if marker not set
        """
        env_name = os.environ.get("ENVIRONMENT", "").lower()

        if env_name in cls.FORBIDDEN_ENVIRONMENTS:
            raise SafetyError(
                f"CRITICAL: Attempted to run load test in '{env_name}' environment. "
                f"This operation is FORBIDDEN in: {', '.join(sorted(cls.FORBIDDEN_ENVIRONMENTS))}. "
                f"If you really need to run tests here, unset ENVIRONMENT or change it."
            )

        marker_value = os.environ.get(cls.REQUIRED_MARKER, "").lower()

        if marker_value != "true":
            raise SafetyError(
                f"CRITICAL: Load testing requires explicit confirmation. "
                f"Set {cls.REQUIRED_MARKER}=true to proceed. "
                f"Current value: '{marker_value or '(not set)'}'"
            )

    @classmethod
    def confirm_cleanup(cls) -> bool:
        """Request explicit confirmation before destructive cleanup operations.

        This method checks the safety environment first, then prompts the user
        for explicit confirmation before proceeding with cleanup operations.

        Returns:
            True if the user confirms cleanup, False otherwise.

        Raises:
            SafetyError: If the environment is not marked as safe for testing.

        Example:
            >>> if SafetyGuard.confirm_cleanup():
            ...     await delete_all_test_data()
        """
        cls.check()

        print("\n" + "=" * 60)
        print("WARNING: DESTRUCTIVE OPERATION")
        print("=" * 60)
        print("You are about to perform a cleanup/deletion operation.")
        print("This action may remove data and cannot be undone.")
        print("=" * 60 + "\n")

        try:
            response = input("Type 'yes' to proceed with cleanup: ").strip().lower()
            if response == "yes":
                print("Cleanup confirmed.")
                return True
            else:
                print("Cleanup cancelled by user.")
                return False
        except (EOFError, KeyboardInterrupt):
            print("\nCleanup cancelled (no input available).")
            return False


def require_test_environment(func: F) -> F:
    """Decorator that ensures a function only runs in test environments.

    This decorator wraps a function with a safety check that verifies
    the LOAD_TEST_ENVIRONMENT marker is set before execution.

    Args:
        func: The function to decorate. Can be sync or async.

    Returns:
        A wrapped function that performs safety checks before execution.

    Raises:
        SafetyError: If the environment is not properly configured for testing.

    Example:
        >>> @require_test_environment
        ... def generate_seed_data():
        ...     print("Generating data...")

        >>> @require_test_environment
        ... async def run_load_test():
        ...     await simulate_load()
    """

    @functools.wraps(func)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        SafetyGuard.check()
        return func(*args, **kwargs)

    @functools.wraps(func)
    async def async_wrapper(*args: Any, **kwargs: Any) -> Any:
        SafetyGuard.check()
        return await func(*args, **kwargs)

    if asyncio.iscoroutinefunction(func):
        return async_wrapper  # type: ignore[return-value]
    return wrapper  # type: ignore[return-value]
