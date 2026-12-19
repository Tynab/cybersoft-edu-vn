from app.rate_limit import SlidingWindowRateLimiter


class Clock:
    def __init__(self) -> None:
        self.now = 1_000.0

    def __call__(self) -> float:
        return self.now


def test_limiter_blocks_after_limit_and_recovers_after_window() -> None:
    clock = Clock()
    limiter = SlidingWindowRateLimiter(2, window_seconds=60, clock=clock)

    assert limiter.retry_after("a") is None
    assert limiter.retry_after("a") is None
    assert limiter.retry_after("a") == 61
    assert limiter.retry_after("b") is None

    clock.now += 60
    assert limiter.retry_after("a") is None


def test_limiter_with_zero_limit_is_disabled() -> None:
    limiter = SlidingWindowRateLimiter(0)

    assert not limiter.enabled
    assert all(limiter.retry_after("a") is None for _ in range(100))
