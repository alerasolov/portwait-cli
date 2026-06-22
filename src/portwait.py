'''Target parsing helpers for the port waiter.'''
from typing import Tuple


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
