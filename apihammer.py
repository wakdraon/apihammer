"""apihammer — HTTP load testing CLI using Python stdlib."""

from __future__ import annotations

import argparse
import statistics
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field

__version__ = "0.1.0"


@dataclass
class RequestResult:
    status_code: int | None = None
    latency: float = 0.0
    error: str | None = None

    @property
    def success(self) -> bool:
        return self.error is None and self.status_code is not None


@dataclass
class BenchmarkResult:
    url: str
    method: str
    total: int
    results: list[RequestResult] = field(default_factory=list)
    duration: float = 0.0

    @property
    def successes(self) -> int:
        return sum(1 for r in self.results if r.success)

    @property
    def errors(self) -> int:
        return self.total - self.successes

    @property
    def rps(self) -> float:
        return self.total / self.duration if self.duration > 0 else 0.0

    @property
    def latencies(self) -> list[float]:
        return [r.latency for r in self.results if r.success]

    @property
    def status_counts(self) -> dict[int, int]:
        counts: dict[int, int] = {}
        for r in self.results:
            if r.status_code is not None:
                counts[r.status_code] = counts.get(r.status_code, 0) + 1
        return counts


def _build_request(
    url: str,
    method: str,
    headers: dict[str, str],
    body: str | None,
    timeout: float,
) -> urllib.request.Request:
    data = body.encode("utf-8") if body else None
    req = urllib.request.Request(url, data=data, method=method)
    for key, value in headers.items():
        req.add_header(key, value)
    return req


def _do_request(req: urllib.request.Request, timeout: float) -> RequestResult:
    start = time.monotonic()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            resp.read()
            return RequestResult(
                status_code=resp.status,
                latency=time.monotonic() - start,
            )
    except urllib.error.HTTPError as exc:
        return RequestResult(
            status_code=exc.code,
            latency=time.monotonic() - start,
            error=str(exc),
        )
    except Exception as exc:
        return RequestResult(
            latency=time.monotonic() - start,
            error=str(exc),
        )


def run_benchmark(
    url: str,
    method: str = "GET",
    num_requests: int = 100,
    concurrency: int = 10,
    headers: dict[str, str] | None = None,
    body: str | None = None,
    timeout: float = 30.0,
) -> BenchmarkResult:
    headers = headers or {}
    req = _build_request(url, method.upper(), headers, body, timeout)
    result = BenchmarkResult(url=url, method=method.upper(), total=num_requests)

    start = time.monotonic()
    with ThreadPoolExecutor(max_workers=concurrency) as pool:
        futures = [_do_request(req, timeout) for _ in range(num_requests)]
        # Actually submit
        futs = [pool.submit(_do_request, req, timeout) for _ in range(num_requests)]
        for fut in as_completed(futs):
            result.results.append(fut.result())
    result.duration = time.monotonic() - start
    return result


def _percentile(data: list[float], pct: float) -> float:
    if not data:
        return 0.0
    sorted_data = sorted(data)
    k = (len(sorted_data) - 1) * (pct / 100.0)
    f = int(k)
    c = f + 1
    if c >= len(sorted_data):
        return sorted_data[-1]
    return sorted_data[f] + (k - f) * (sorted_data[c] - sorted_data[f])


def _format_ms(seconds: float) -> str:
    return f"{seconds * 1000:.2f}ms"


def print_results(result: BenchmarkResult) -> None:
    lats = result.latencies

    print(f"\napihammer results for {result.url}")
    print("─" * 50)
    print(f"  Method:     {result.method}")
    print(f"  Requests:   {result.total} total, {result.successes} success, {result.errors} errors")
    print(f"  Duration:   {result.duration:.2f}s")
    print(f"  RPS:        {result.rps:.2f}")

    if lats:
        print(f"\n  Latency:")
        print(f"    p50:      {_format_ms(_percentile(lats, 50))}")
        print(f"    p95:      {_format_ms(_percentile(lats, 95))}")
        print(f"    p99:      {_format_ms(_percentile(lats, 99))}")
        print(f"    min:      {_format_ms(min(lats))}")
        print(f"    max:      {_format_ms(max(lats))}")
        print(f"    mean:     {_format_ms(statistics.mean(lats))}")

    if result.status_counts:
        print(f"\n  Status codes:")
        for code, count in sorted(result.status_counts.items()):
            print(f"    {code}:      {count}")

    print()


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="apihammer",
        description="HTTP load testing CLI",
    )
    parser.add_argument("-u", "--url", required=True, help="Target URL")
    parser.add_argument("-n", "--num-requests", type=int, default=100, help="Total requests (default: 100)")
    parser.add_argument("-c", "--concurrency", type=int, default=10, help="Concurrent workers (default: 10)")
    parser.add_argument("-m", "--method", default="GET", choices=["GET", "POST"], help="HTTP method (default: GET)")
    parser.add_argument("-H", "--header", action="append", default=[], help='Header "Key: Value" (repeatable)')
    parser.add_argument("-d", "--data", default=None, help="Request body (for POST)")
    parser.add_argument("-t", "--timeout", type=float, default=30.0, help="Timeout in seconds (default: 30)")
    parser.add_argument("-V", "--version", action="version", version=f"%(prog)s {__version__}")

    args = parser.parse_args()

    headers: dict[str, str] = {}
    for h in args.header:
        if ":" in h:
            key, value = h.split(":", 1)
            headers[key.strip()] = value.strip()
        else:
            print(f"Warning: ignoring malformed header '{h}'", file=sys.stderr)

    result = run_benchmark(
        url=args.url,
        method=args.method,
        num_requests=args.num_requests,
        concurrency=args.concurrency,
        headers=headers,
        body=args.data,
        timeout=args.timeout,
    )

    print_results(result)


if __name__ == "__main__":
    main()
