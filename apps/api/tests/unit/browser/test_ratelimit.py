from kural.browser.ratelimit import TokenBucket


class FakeClock:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


def test_twenty_immediate_grants_then_waits() -> None:
    clock = FakeClock()
    bucket = TokenBucket(capacity=20, clock=clock)
    immediate = 0
    waits = 0
    for _ in range(25):
        if bucket.try_acquire():
            immediate += 1
        else:
            waits += 1
            delay = bucket.wait_time()
            assert delay > 0
            clock.advance(delay)
            assert bucket.try_acquire()
    assert immediate == 20
    assert waits == 5
