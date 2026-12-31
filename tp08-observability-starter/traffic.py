"""Drive the TP08 traffic phases against the lab observer."""

from __future__ import annotations

import argparse
import json
import time
import uuid
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

DELAY_HEADER = "X-TP08-Delay-Ms"


def main() -> int:
    parser = argparse.ArgumentParser(description="Send TP08 traffic through the observer.")
    parser.add_argument("phase", choices=["baseline", "mixed", "slow"])
    parser.add_argument("--sample", type=Path, required=True)
    parser.add_argument("--seconds", type=float, default=75)
    parser.add_argument("--port", type=int, default=8004)
    parser.add_argument("--rate", type=float, default=2.0)
    args = parser.parse_args()

    sample = json.loads(args.sample.read_text(encoding="utf-8"))
    interval = 1.0 / args.rate
    deadline = time.time() + args.seconds
    counts: dict[str, int] = {}
    example_ids: dict[str, str] = {}
    index = 0

    print(f"phase={args.phase} seconds={args.seconds} port={args.port}", flush=True)
    while time.time() < deadline:
        payload = dict(sample)
        headers = {
            "Content-Type": "application/json",
            "X-Request-ID": str(uuid.uuid4()),
        }
        if args.phase == "mixed" and index % 4 == 0:
            payload.pop("Contract", None)
        if args.phase == "slow":
            headers[DELAY_HEADER] = "400"
        status, request_id = _post(args.port, payload, headers)
        key = str(status)
        counts[key] = counts.get(key, 0) + 1
        example_ids.setdefault(key, request_id)
        index += 1
        time.sleep(interval)

    print(f"requests={index}")
    for status, count in sorted(counts.items()):
        print(f"status_{status}={count} example_request_id={example_ids[status]}")
    return 0


def _post(port: int, payload: dict, headers: dict[str, str]) -> tuple[int, str]:
    request = Request(
        f"http://127.0.0.1:{port}/predict",
        data=json.dumps(payload).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    try:
        with urlopen(request, timeout=10) as response:
            return response.status, response.headers.get("X-Request-ID", headers["X-Request-ID"])
    except HTTPError as exc:
        return exc.code, exc.headers.get("X-Request-ID", headers["X-Request-ID"])
    except URLError:
        return 0, headers["X-Request-ID"]


if __name__ == "__main__":
    raise SystemExit(main())
