"""Errors that services raise. main.py turns them into HTTP responses.

This keeps HTTP out of the services, so they can also be used from scripts.
"""


class NotFoundError(Exception):
    """Becomes a 404 response."""


class ConflictError(Exception):
    """Becomes a 409 response: a duplicate, or something still in use."""
