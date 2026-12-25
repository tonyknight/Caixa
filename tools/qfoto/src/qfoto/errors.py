"""What went wrong, in words for the person at the keyboard."""


class QfotoError(Exception):
    """Something a person can put right; the message says what it is."""


class Busy(QfotoError):
    """Another qfoto is working on the library."""
