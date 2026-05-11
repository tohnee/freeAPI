import time
import pytest
from app.middleware.rate_limit import TokenBucket


class TestTokenBucket:
    def test_initial_burst(self):
        bucket = TokenBucket(rate=10, burst=5)
        for _ in range(5):
            assert bucket.consume() is True
        assert bucket.consume() is False

    def test_refills_over_time(self):
        bucket = TokenBucket(rate=10, burst=5)
        for _ in range(5):
            bucket.consume()
        time.sleep(0.2)
        assert bucket.consume() is True

    def test_multiple_tokens(self):
        bucket = TokenBucket(rate=1, burst=10)
        assert bucket.consume(tokens=5) is True
        assert bucket.consume(tokens=5) is True
        assert bucket.consume(tokens=1) is False
