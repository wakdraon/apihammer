# apihammer

A fast HTTP load testing CLI built with Python's standard library.

## Features

- Concurrent HTTP requests using `concurrent.futures.ThreadPoolExecutor`
- Configurable concurrency level and total request count
- Supports GET and POST methods with custom headers and body
- Reports: requests per second, latency percentiles (p50/p95/p99), error rate
- Zero dependencies — uses only Python stdlib (`urllib`, `concurrent.futures`)

## Installation

```bash
pip install apihammer
```

## Usage

```bash
# Basic GET request
apihammer -u https://example.com/api -n 100 -c 10

# POST with headers and body
apihammer -u https://example.com/api -m POST \
  -H "Content-Type: application/json" \
  -d '{"key": "value"}' \
  -n 200 -c 20

# Options
#   -u, --url         Target URL (required)
#   -n, --num-requests  Total number of requests (default: 100)
#   -c, --concurrency   Number of concurrent workers (default: 10)
#   -m, --method        HTTP method: GET or POST (default: GET)
#   -H, --header        Custom header (repeatable), format: "Key: Value"
#   -d, --data          Request body (for POST)
#   -t, --timeout       Request timeout in seconds (default: 30)
```

## Example Output

```
apihammer results for https://example.com/api
──────────────────────────────────────────────
  Requests:   100 total, 98 success, 2 errors
  Duration:   2.34s
  RPS:        42.74

  Latency:
    p50:      18.23ms
    p95:      54.12ms
    p99:      89.41ms
    min:      5.12ms
    max:      102.34ms

  Status codes:
    200:      98
    500:      2
```

## License

MIT
