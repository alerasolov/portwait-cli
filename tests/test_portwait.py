import io
import json
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))

from portwait import WaitResult, main, parse_target, wait_for_port


class FakeClock:
    def __init__(self):
        self.now = 0.0
        self.sleeps = []

    def clock(self):
        return self.now

    def sleep(self, seconds):
        self.sleeps.append(seconds)
        self.now += seconds


class ScriptedConnector:
    def __init__(self, outcomes):
        self.outcomes = list(outcomes)
        self.calls = []

    def __call__(self, address, timeout):
        self.calls.append((address, timeout))
        outcome = self.outcomes.pop(0) if self.outcomes else OSError('refused')
        if isinstance(outcome, Exception):
            raise outcome
        return outcome


class ParseTargetTest(unittest.TestCase):
    def test_host_and_port(self):
        self.assertEqual(parse_target('localhost:5432'), ('localhost', 5432))

    def test_ipv6_brackets(self):
        self.assertEqual(parse_target('[::1]:443'), ('::1', 443))

    def test_missing_port(self):
        with self.assertRaises(ValueError):
            parse_target('localhost')

    def test_bad_port(self):
        with self.assertRaises(ValueError):
            parse_target('localhost:70000')


class WaitForPortTest(unittest.TestCase):
    def test_immediate_success(self):
        clock = FakeClock()
        connector = ScriptedConnector([object()])
        result = wait_for_port(
            'localhost:80',
            timeout=5,
            interval=0.5,
            connector=connector,
            clock=clock.clock,
            sleep=clock.sleep,
        )
        self.assertTrue(result.open)
        self.assertEqual(result.attempts, 1)
        self.assertEqual(clock.sleeps, [])

    def test_retry_then_success(self):
        clock = FakeClock()
        connector = ScriptedConnector([OSError('refused'), OSError('refused'), object()])
        result = wait_for_port(
            'localhost:80',
            timeout=5,
            interval=0.5,
            max_interval=1.0,
            connector=connector,
            clock=clock.clock,
            sleep=clock.sleep,
        )
        self.assertTrue(result.open)
        self.assertEqual(result.attempts, 3)
        self.assertEqual(clock.sleeps, [0.5, 0.75])

    def test_timeout(self):
        clock = FakeClock()
        connector = ScriptedConnector([])
        result = wait_for_port(
            'localhost:80',
            timeout=1.0,
            interval=0.4,
            max_interval=0.5,
            connector=connector,
            clock=clock.clock,
            sleep=clock.sleep,
        )
        self.assertFalse(result.open)
        self.assertGreaterEqual(result.attempts, 3)
        self.assertIn('OSError', result.error or '')

    def test_rejects_zero_interval(self):
        with self.assertRaises(ValueError):
            wait_for_port('localhost:80', interval=0)


class MainTest(unittest.TestCase):
    def make_result(self, open_port=True):
        return WaitResult(
            target='localhost:80',
            host='localhost',
            port=80,
            open=open_port,
            attempts=2,
            elapsed=0.4,
            error=None if open_port else 'ConnectionRefusedError: refused',
        )

    def test_success_output(self):
        output = io.StringIO()
        with redirect_stdout(output):
            code = main(['localhost:80'], waiter=lambda *args, **kwargs: self.make_result())
        self.assertEqual(code, 0)
        self.assertIn('is open after', output.getvalue())

    def test_json_output(self):
        output = io.StringIO()
        with redirect_stdout(output):
            code = main(
                ['localhost:80', '--json'],
                waiter=lambda *args, **kwargs: self.make_result(),
            )
        payload = json.loads(output.getvalue())
        self.assertEqual(code, 0)
        self.assertTrue(payload['open'])
        self.assertEqual(payload['port'], 80)

    def test_timeout_exit_code(self):
        error = io.StringIO()
        with redirect_stderr(error):
            code = main(
                ['localhost:80'],
                waiter=lambda *args, **kwargs: self.make_result(False),
            )
        self.assertEqual(code, 1)
        self.assertIn('did not open', error.getvalue())

    def test_invalid_timeout_exit_code(self):
        error = io.StringIO()
        with redirect_stderr(error):
            code = main(['localhost:80', '--timeout', '-1'])
        self.assertEqual(code, 2)
        self.assertIn('timeout', error.getvalue())


if __name__ == '__main__':
    unittest.main()
