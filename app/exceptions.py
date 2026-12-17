"""Custom exceptions for the PlayArena back-office application."""


class PlayArenaError(Exception):
    """Base class for all business-rule errors raised by this app."""


class BatchFullError(PlayArenaError):
    """Raised when enrolling into a batch that is full or closed."""


class InvalidAgeError(PlayArenaError):
    """Raised when a student is younger than the minimum age (5)."""


class DuplicateEnrollmentError(PlayArenaError):
    """Raised when a student is already enrolled in the chosen batch."""
