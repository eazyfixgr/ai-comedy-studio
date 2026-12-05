"""Core exceptions shared by workers and services."""

from __future__ import annotations


class JobCancelled(RuntimeError):
    """Raised by a running job when the user cancels it."""


class BudgetExceeded(RuntimeError):
    """Raised before a generation when the configured budget is exhausted."""
