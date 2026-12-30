"""Keeps login sessions within their time limits.

A session is a random token in the browser's cookie. It ends 30 minutes after its last use or 12
hours after the login, whichever comes first, and when the page restarts.
"""

import secrets
import threading
import time

IDLE_LIMIT_S = 30 * 60
TOTAL_LIMIT_S = 12 * 60 * 60


def now():
    """The clock, kept in a function so that tests can move time on."""
    return time.monotonic()


def has_expired(start, last_use):
    return now() - last_use >= IDLE_LIMIT_S or now() - start >= TOTAL_LIMIT_S


class Sessions:
    def __init__(self):
        # Each token maps to its start and its last use.
        self.times = {}
        # The page serves each request in its own thread.
        self.lock = threading.Lock()

    def start(self):
        """A token for a new session. Expired sessions go now, so the map stays small."""
        with self.lock:
            for token, (start, last_use) in list(self.times.items()):
                if has_expired(start, last_use):
                    del self.times[token]
            token = secrets.token_urlsafe(32)
            started = now()
            self.times[token] = (started, started)
            return token

    def is_valid(self, token, counts_as_use=True):
        """Whether token names a live session. A use moves its idle limit on."""
        with self.lock:
            if token not in self.times:
                return False
            start, last_use = self.times[token]
            if has_expired(start, last_use):
                del self.times[token]
                return False
            if counts_as_use:
                self.times[token] = (start, now())
            return True

    def end(self, token):
        with self.lock:
            self.times.pop(token, None)

    def end_all(self):
        with self.lock:
            self.times.clear()
