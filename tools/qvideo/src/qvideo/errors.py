"""What went wrong, in words for the person at the keyboard."""


class QvideoError(Exception):
    """Something a person can put right; the message says what it is."""


class Busy(QvideoError):
    """Another qvideo is working on the vault."""
