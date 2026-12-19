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


def test_client_key_groups_ipv6_by_64_and_keeps_ipv4() -> None:
    from app.rate_limit import client_key

    assert client_key("203.0.113.7") == "203.0.113.7"
    assert client_key("2001:db8:1:2:aaaa::1") == client_key("2001:db8:1:2:ffff::9") == "2001:db8:1:2::/64"
    assert client_key("2001:db8:1:3::1") != client_key("2001:db8:1:2::1")
    assert client_key("::ffff:198.51.100.4") == "198.51.100.4"
    assert client_key("testclient") == "testclient"
    assert client_key(None) == "unknown"
