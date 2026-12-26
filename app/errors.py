class BadData(Exception):
    """The lead itself is wrong. Retrying won't help, so a person must look."""


class TemporaryError(Exception):
    """Another system is down or busy. Worth trying again later."""


class PermanentError(Exception):
    """Another system refused the request. Trying again won't change that."""
