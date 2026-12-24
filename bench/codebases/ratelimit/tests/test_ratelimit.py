import pytest

from ratelimit.bucket import TokenBucket
from ratelimit.config import ConfigError, Limit, load_limits, parse_limit
from ratelimit.limiter import RateLimiter


class Clock:
    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now


def test_bucket_allows_a_burst_then_refills():
    clock = Clock()
    bucket = TokenBucket(capacity=2, rate=1, clock=clock)
    assert bucket.try_take() and bucket.try_take()
    assert not bucket.try_take()
    assert bucket.wait_time() == pytest.approx(1.0)
    clock.now = 1.0
    assert bucket.try_take()


def test_bucket_never_holds_more_than_its_capacity():
    clock = Clock()
    bucket = TokenBucket(capacity=3, rate=10, clock=clock)
    clock.now = 100.0
    assert [bucket.try_take() for _ in range(4)] == [True, True, True, False]


def test_a_clock_going_backwards_does_not_add_tokens():
    clock = Clock()
    clock.now = 10.0
    bucket = TokenBucket(capacity=1, rate=1, clock=clock)
    bucket.try_take()
    clock.now = 5.0
    assert not bucket.try_take()


@pytest.mark.parametrize("text, expected", [("60/minute", Limit(60, 60.0)), (" 5/second ", Limit(5, 1.0))])
def test_parses_limits(text, expected):
    assert parse_limit(text) == expected


@pytest.mark.parametrize("text", ["60", "60/day", "x/minute", "0/second", "-1/hour"])
def test_rejects_bad_limits(text):
    with pytest.raises(ConfigError):
        parse_limit(text)


def test_loads_a_config_file(tmp_path):
    path = tmp_path / "limits.ini"
    path.write_text("[limits]\ndefault = 60/minute\nreports = 5/second\n")
    assert load_limits(path)["reports"] == Limit(5, 1.0)


def test_limiter_keeps_clients_apart_and_bounded():
    clock = Clock()
    limiter = RateLimiter({"default": Limit(1, 1.0)}, max_clients=2, clock=clock)
    assert limiter.allow("a") and limiter.allow("b")
    assert not limiter.allow("a")
    limiter.allow("c")
    assert len(limiter._buckets) == 2
