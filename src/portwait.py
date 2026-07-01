'''Wait for a TCP port to accept connections with capped backoff.'''
from __future__ import annotations

import argparse
import json
import socket
import sys
import time
from dataclasses import dataclass
from typing import Callable, Optional, Sequence, Tuple

DEFAULT_TIMEOUT = 30.0
DEFAULT_INTERVAL = 0.5
DEFAULT_MAX_INTERVAL = 5.0
BACKOFF_FACTOR = 1.5
CONNECT_TIMEOUT_CAP = 2.0
CONNECT_TIMEOUT_FLOOR = 0.1


@dataclass(frozen=True)
class WaitResult:
    '''Outcome of one wait operation.'''

    target: str
    host: str
    port: int
    open: bool
    attempts: int
    elapsed: float
    error: Optional[str] = None


def parse_target(value: str) -> Tuple[str, int]:
    '''Split a host:port string and validate the port range.'''
    if not value or ':' not in value:
        raise ValueError('target must be host:port')
    host, raw_port = value.rsplit(':', 1)
    if host.startswith('[') and host.endswith(']'):
        host = host[1:-1]
    if not host:
        raise ValueError('target host must not be empty')
    try:
        port = int(raw_port)
    except ValueError as exc:
        raise ValueError('target port must be an integer') from exc
    if port < 1 or port > 65535:
        raise ValueError('target port must be between 1 and 65535')
    return host, port


def format_target(host: str, port: int) -> str:
    '''Render a host and port, keeping IPv6 addresses readable.'''
    if ':' in host and not host.startswith('['):
        return f'[{host}]:{port}'
    return f'{host}:{port}'


def validate_options(timeout: float, interval: float, max_interval: float) -> None:
    '''Reject timing values that would make the wait loop confusing.'''
    if timeout < 0:
        raise ValueError('timeout must be zero or greater')
    if interval <= 0:
        raise ValueError('interval must be greater than zero')
    if max_interval < interval:
        raise ValueError('max interval must be at least the initial interval')


def wait_for_port(
    target: str,
    timeout: float = DEFAULT_TIMEOUT,
    interval: float = DEFAULT_INTERVAL,
    max_interval: float = DEFAULT_MAX_INTERVAL,
    connector: Callable[..., object] = socket.create_connection,
    clock: Callable[[], float] = time.monotonic,
    sleep: Callable[[float], None] = time.sleep,
) -> WaitResult:
    '''Try to connect until the port opens or the deadline is reached.'''
    host, port = parse_target(target)
    validate_options(timeout, interval, max_interval)
    start = clock()
    deadline = start + timeout
    attempts = 0
    delay = interval
    last_error: Optional[str] = None

    while True:
        attempts += 1
        connect_timeout = min(max(delay, CONNECT_TIMEOUT_FLOOR), CONNECT_TIMEOUT_CAP)
        try:
            connection = connector((host, port), timeout=connect_timeout)
            close = getattr(connection, 'close', None)
            if callable(close):
                close()
            return WaitResult(
                target=format_target(host, port),
                host=host,
                port=port,
                open=True,
                attempts=attempts,
                elapsed=clock() - start,
            )
        except OSError as exc:
            last_error = f'{type(exc).__name__}: {exc}'

        now = clock()
        remaining = deadline - now
        if remaining <= 0:
            return WaitResult(
                target=format_target(host, port),
                host=host,
                port=port,
                open=False,
                attempts=attempts,
                elapsed=now - start,
                error=last_error,
            )
        sleep(min(delay, remaining))
        delay = min(delay * BACKOFF_FACTOR, max_interval)


def build_parser() -> argparse.ArgumentParser:
    '''Create the command line parser.'''
    parser = argparse.ArgumentParser(
        prog='portwait',
        description='Wait for a TCP port to accept connections.',
    )
    parser.add_argument('target', help='host:port to wait for')
    parser.add_argument('--timeout', type=float, default=DEFAULT_TIMEOUT)
    parser.add_argument('--interval', type=float, default=DEFAULT_INTERVAL)
    parser.add_argument('--max-interval', type=float, default=DEFAULT_MAX_INTERVAL)
    parser.add_argument('--json', action='store_true', help='print a JSON result')
    parser.add_argument('--quiet', action='store_true', help='suppress normal output')
    return parser


def result_to_dict(result: WaitResult) -> dict:
    '''Convert a wait result into a JSON-friendly mapping.'''
    return {
        'target': result.target,
        'host': result.host,
        'port': result.port,
        'open': result.open,
        'attempts': result.attempts,
        'elapsed': round(result.elapsed, 3),
        'error': result.error,
    }


def main(argv: Optional[Sequence[str]] = None, waiter: Callable[..., WaitResult] = wait_for_port) -> int:
    '''Run the CLI and return the process exit code.'''
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        validate_options(args.timeout, args.interval, args.max_interval)
        result = waiter(
            args.target,
            timeout=args.timeout,
            interval=args.interval,
            max_interval=args.max_interval,
        )
    except ValueError as exc:
        print(f'portwait: {exc}', file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps(result_to_dict(result), sort_keys=True))
    elif not args.quiet:
        if result.open:
            print(
                f'{result.target} is open after {result.elapsed:.2f}s '
                f'({result.attempts} attempts)'
            )
        else:
            print(
                f'{result.target} did not open within {args.timeout:.2f}s '
                f'({result.attempts} attempts)',
                file=sys.stderr,
            )
            if result.error:
                print(f'last error: {result.error}', file=sys.stderr)
    return 0 if result.open else 1


if __name__ == '__main__':
    raise SystemExit(main())
