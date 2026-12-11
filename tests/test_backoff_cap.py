import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))

from portwait import wait_for_port


class Clock:
    def __init__(self):
        self.now = 0.0
        self.sleeps = []

    def clock(self):
        return self.now

    def sleep(self, seconds):
        self.sleeps.append(seconds)
        self.now += seconds


class Connector:
    def __init__(self, outcomes):
        self.outcomes = list(outcomes)

    def __call__(self, address, timeout):
        outcome = self.outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome


class BackoffCapTest(unittest.TestCase):
    def test_delay_stops_at_max_interval(self):
        clock = Clock()
        connector = Connector([OSError('refused'), OSError('refused'), OSError('refused'), object()])
        result = wait_for_port(
            'localhost:80',
            timeout=20,
            interval=1.0,
            max_interval=2.0,
            connector=connector,
            clock=clock.clock,
            sleep=clock.sleep,
        )
        self.assertTrue(result.open)
        self.assertEqual(clock.sleeps, [1.0, 1.5, 2.0])


if __name__ == '__main__':
    unittest.main()
