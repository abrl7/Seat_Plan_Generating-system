"""Errors that services raise. main.py turns them into HTTP responses.

This keeps HTTP out of the services, so they can also be used from scripts.
"""


class AppError(Exception):
    """The base of all our own errors. The message is shown to the user."""


class BadRequestError(AppError):
    """400: the request makes no sense, although each field is valid."""


class NotLoggedInError(AppError):
    """401: we don't know who is asking."""


class ForbiddenError(AppError):
    """403: we know who is asking, and they may not do this."""


class NotFoundError(AppError):
    """404: it doesn't exist, or this admin may not know that it does."""


class ConflictError(AppError):
    """409: a duplicate, or something still in use."""
