"""Thread-safe rate limiter to prevent overloading exchange APIs."""

import time
import threading


class RateLimiter:
    """Ensures a minimum interval between API calls from multiple threads."""

    def __init__(self, interval_seconds: float = 3.0):
        self.interval = interval_seconds
        self._lock = threading.Lock()
        self._last_request: float = 0.0

    def wait(self):
        """Block until enough time has passed since the last call."""
        with self._lock:
            elapsed = time.time() - self._last_request
            if elapsed < self.interval:
                time.sleep(self.interval - elapsed)
            self._last_request = time.time()
