# portwait-cli

`portwait-cli` is a small TCP port waiter. It tries a host and port, sleeps with capped backoff, and exits when the port opens or the timeout runs out. It uses only the Python standard library, so it is a good project for learning how CLI tools, sockets, and tests fit together.

## Quick start

Run from a checkout without installing:

```sh
PYTHONPATH=src python -m portwait localhost:5432 --timeout 10 --interval 0.25
```

A successful wait prints one line and exits with code 0:

```text
localhost:5432 is open after 0.52s (3 attempts)
```

If the port stays closed, the command exits with code 1 and writes the last connection error to stderr.

## Flags

| Flag | Default | What it does |
| --- | --- | --- |
| `target` | required | Host and port in `host:port` form. IPv6 addresses can use `[::1]:443`. |
| `--timeout` | `30` | Total seconds to keep trying. Use `0` for a single immediate check. |
| `--interval` | `0.5` | First sleep between attempts, in seconds. |
| `--max-interval` | `5` | Upper bound for the backoff delay. |
| `--json` | off | Print a JSON result instead of a human-readable line. |
| `--quiet` | off | Suppress normal output. Exit codes still tell the story. |
| `--help` | - | Show the generated argparse help text. |

The delay grows by a factor of 1.5 after each failed attempt, then stops at `--max-interval`. The waiter checks immediately before the first sleep, so a local port that is already open returns without waiting.

## Exit codes

| Code | Meaning |
| --- | --- |
| `0` | The port accepted a TCP connection. |
| `1` | The timeout expired before the port opened. |
| `2` | The target or timing options were invalid. |

## JSON output

Use `--json` when another script needs the result:

```sh
PYTHONPATH=src python -m portwait localhost:5432 --timeout 2 --json
```

```json
{"attempts": 3, "elapsed": 0.52, "error": null, "host": "localhost", "open": true, "port": 5432, "target": "localhost:5432"}
```

The `error` field is `null` on success. On timeout it contains the last exception type and message.

## Tests

```sh
PYTHONPATH=src python -m unittest discover -s tests -v
```

The tests use fake clocks and fake connectors, so they do not open real sockets or wait for real time.
