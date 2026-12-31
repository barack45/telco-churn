"""Lab observer in front of the Telco churn API.

The observer forwards POST /predict, records status and elapsed time, and
exposes Prometheus metrics. It does not score customers and it does not log
request payloads.
"""

from __future__ import annotations

import json
import os
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

API_BASE = os.environ.get("API_BASE", "http://telco-churn:80")
LISTEN_PORT = int(os.environ.get("PORT", "8080"))
DELAY_HEADER = "X-TP08-Delay-Ms"
BUCKETS = (0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.4, 0.5, 0.75, 1.0, 2.5, 5.0)


class Metrics:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.requests: dict[tuple[str, str], int] = {}
        self.buckets: dict[tuple[str, str, str], int] = {}
        self.sums: dict[tuple[str, str], float] = {}
        self.counts: dict[tuple[str, str], int] = {}

    def observe(self, route: str, status: str, elapsed_seconds: float) -> None:
        key = (route, status)
        with self._lock:
            self.requests[key] = self.requests.get(key, 0) + 1
            self.sums[key] = self.sums.get(key, 0.0) + elapsed_seconds
            self.counts[key] = self.counts.get(key, 0) + 1
            for bound in BUCKETS:
                bucket_key = (route, status, _format_bound(bound))
                if elapsed_seconds <= bound:
                    self.buckets[bucket_key] = self.buckets.get(bucket_key, 0) + 1
            inf_key = (route, status, "+Inf")
            self.buckets[inf_key] = self.buckets.get(inf_key, 0) + 1

    def render(self) -> str:
        lines = [
            "# HELP tp8_http_requests_total Predict requests counted by the lab observer.",
            "# TYPE tp8_http_requests_total counter",
        ]
        with self._lock:
            for (route, status), value in sorted(self.requests.items()):
                lines.append(
                    f'tp8_http_requests_total{{route="{route}",status="{status}"}} {value}'
                )
            lines.extend(
                [
                    "# HELP tp8_http_request_duration_seconds Predict latency.",
                    "# TYPE tp8_http_request_duration_seconds histogram",
                ]
            )
            keys = sorted({(route, status) for route, status, _le in self.buckets})
            for route, status in keys:
                for bound in [_format_bound(item) for item in BUCKETS] + ["+Inf"]:
                    value = self.buckets.get((route, status, bound), 0)
                    lines.append(
                        "tp8_http_request_duration_seconds_bucket"
                        f'{{route="{route}",status="{status}",le="{bound}"}} {value}'
                    )
                lines.append(
                    "tp8_http_request_duration_seconds_sum"
                    f'{{route="{route}",status="{status}"}} {self.sums.get((route, status), 0.0)}'
                )
                lines.append(
                    "tp8_http_request_duration_seconds_count"
                    f'{{route="{route}",status="{status}"}} {self.counts.get((route, status), 0)}'
                )
        return "\n".join(lines) + "\n"


METRICS = Metrics()


def _format_bound(bound: float) -> str:
    return f"{bound:.3f}".rstrip("0").rstrip(".") if bound >= 0.1 else str(bound)


class ObserverHandler(BaseHTTPRequestHandler):
    def log_message(self, format: str, *args) -> None:
        return

    def do_GET(self) -> None:
        if self.path == "/health":
            self._write(200, b'{"status":"ok"}', "application/json")
            return
        if self.path == "/metrics":
            self._write(200, METRICS.render().encode("utf-8"), "text/plain; version=0.0.4")
            return
        self._write(404, b'{"detail":"not found"}', "application/json")

    def do_POST(self) -> None:
        if self.path != "/predict":
            self._write(404, b'{"detail":"not found"}', "application/json")
            return
        request_id = self.headers.get("X-Request-ID") or str(uuid.uuid4())
        length = int(self.headers.get("Content-Length", "0"))
        body = self.rfile.read(length)
        delay_ms = _delay_ms(self.headers.get(DELAY_HEADER))
        started = time.perf_counter()
        if delay_ms:
            time.sleep(delay_ms / 1000)
        status, payload, content_type = _forward(body)
        elapsed = time.perf_counter() - started
        METRICS.observe("/predict", str(status), elapsed)
        print(
            json.dumps(
                {
                    "request_id": request_id,
                    "route": "/predict",
                    "status": status,
                    "elapsed_ms": round(elapsed * 1000, 3),
                    "delay_ms": delay_ms,
                }
            ),
            flush=True,
        )
        self._write(status, payload, content_type, request_id)

    def _write(
        self,
        status: int,
        payload: bytes,
        content_type: str,
        request_id: str | None = None,
    ) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(payload)))
        if request_id:
            self.send_header("X-Request-ID", request_id)
        self.end_headers()
        self.wfile.write(payload)


def _delay_ms(raw: str | None) -> int:
    if not raw:
        return 0
    try:
        value = int(raw)
    except ValueError:
        return 0
    return max(value, 0)


def _forward(body: bytes) -> tuple[int, bytes, str]:
    request = Request(
        f"{API_BASE}/predict",
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urlopen(request, timeout=10) as response:
            return response.status, response.read(), response.headers.get_content_type()
    except HTTPError as exc:
        return exc.code, exc.read(), exc.headers.get_content_type()
    except URLError:
        return 502, b'{"detail":"churn API unavailable"}', "application/json"


def main() -> None:
    server = ThreadingHTTPServer(("0.0.0.0", LISTEN_PORT), ObserverHandler)
    print(json.dumps({"event": "observer_started", "port": LISTEN_PORT}), flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
