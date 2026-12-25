"""What went wrong, in words for the person at the keyboard."""


class QaudioError(Exception):
    """Something a person can put right; the message says what it is."""


class Busy(QaudioError):
    """Another qaudio is working on the vault."""
