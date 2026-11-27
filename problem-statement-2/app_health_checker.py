#!/usr/bin/env python3
"""Application Health Checker (Problem Statement 2 - Objective 4).

Checks HTTP/HTTPS endpoint availability, status codes, and response latency
using only the Python 3 standard library.
"""

from __future__ import annotations

import argparse
import logging
import os
import socket
import ssl
import sys
import time
import urllib.error
import urllib.request
from typing import List, Optional, Tuple


class AppHealthLogger:
    """Writes timestamped [INFO] and [ALERT] records to a log file."""

    def __init__(self, log_file: str) -> None:
        log_dir = os.path.dirname(os.path.abspath(log_file))
        if log_dir:
            os.makedirs(log_dir, exist_ok=True)

        self.logger = logging.getLogger("app_health_checker")
        self.logger.setLevel(logging.INFO)
        self.logger.handlers.clear()

        handler = logging.FileHandler(log_file, encoding="utf-8")
        formatter = logging.Formatter(
            fmt="%(asctime)s [%(levelname_tag)s] %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )
        handler.setFormatter(formatter)
        self.logger.addHandler(handler)

    def info(self, msg: str) -> None:
        self.logger.info(msg, extra={"levelname_tag": "INFO"})

    def alert(self, msg: str) -> None:
        self.logger.error(msg, extra={"levelname_tag": "ALERT"})


def check_endpoint(
    url: str, timeout: float, insecure: bool
) -> Tuple[bool, Optional[int], float, str]:
    """Perform a single HTTP(S) GET check.

    Returns:
        (is_up, status_code, latency_ms, detail_message)
    """
    ssl_context = None
    if url.lower().startswith("https://"):
        if insecure:
            ssl_context = ssl.create_default_context()
            ssl_context.check_hostname = False
            ssl_context.verify_mode = ssl.CERT_NONE
        else:
            ssl_context = ssl.create_default_context()

    req = urllib.request.Request(
        url,
        headers={"User-Agent": "Wisecow-AppHealthChecker/1.0"},
        method="GET",
    )

    start = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=ssl_context) as resp:
            latency_ms = (time.perf_counter() - start) * 1000.0
            status = resp.getcode()
            if 200 <= status <= 299:
                return True, status, latency_ms, "Application is functioning correctly"
            return False, status, latency_ms, f"Unexpected HTTP status {status}"
    except urllib.error.HTTPError as err:
        latency_ms = (time.perf_counter() - start) * 1000.0
        return False, err.code, latency_ms, f"HTTP Error {err.code}: {err.reason}"
    except urllib.error.URLError as err:
        latency_ms = (time.perf_counter() - start) * 1000.0
        reason = err.reason
        if isinstance(reason, ssl.SSLError):
            return False, None, latency_ms, f"SSL Error: {reason}"
        if isinstance(reason, socket.timeout):
            return False, None, latency_ms, f"Request timed out after {timeout}s"
        return False, None, latency_ms, f"Connection error: {reason}"
    except (socket.timeout, TimeoutError):
        latency_ms = (time.perf_counter() - start) * 1000.0
        return False, None, latency_ms, f"Request timed out after {timeout}s"
    except ssl.SSLError as err:
        latency_ms = (time.perf_counter() - start) * 1000.0
        return False, None, latency_ms, f"SSL Error: {err}"
    except Exception as err:
        latency_ms = (time.perf_counter() - start) * 1000.0
        return False, None, latency_ms, f"Unexpected error: {err}"


def parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Check HTTP/HTTPS application health, status code, and latency."
    )
    parser.add_argument(
        "--url",
        type=str,
        default="https://wisecow.local",
        help="Target URL to check (default: https://wisecow.local)",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=5.0,
        help="Request timeout in seconds (default: 5.0)",
    )
    parser.add_argument(
        "--insecure",
        action="store_true",
        help="Skip TLS certificate verification (for self-signed certs)",
    )
    parser.add_argument(
        "--retries",
        type=int,
        default=2,
        help="Number of retries on failure (default: 2)",
    )
    parser.add_argument(
        "--log-file",
        type=str,
        default=os.path.join("problem-statement-2", "app_health.log"),
        help="Path to log file (default: problem-statement-2/app_health.log)",
    )
    return parser.parse_args(argv)


def main() -> int:
    args = parse_args()
    logger = AppHealthLogger(args.log_file)

    attempts = max(1, 1 + args.retries)
    is_up = False
    status_code: Optional[int] = None
    latency_ms = 0.0
    detail = ""

    for attempt in range(1, attempts + 1):
        is_up, status_code, latency_ms, detail = check_endpoint(
            args.url, args.timeout, args.insecure
        )
        if is_up:
            break
        if attempt < attempts:
            time.sleep(1.0)

    timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
    status_text = "UP" if is_up else "DOWN"
    code_display = str(status_code) if status_code is not None else "N/A"

    print(f"=== Application Health Check ({timestamp}) ===")
    print(f"URL         : {args.url}")
    print(f"Status      : {status_text}")
    print(f"HTTP Code   : {code_display}")
    print(f"Latency     : {latency_ms:.2f} ms")
    print(f"Detail      : {detail}")

    log_msg = (
        f"URL={args.url} | STATUS={status_text} | "
        f"HTTP_CODE={code_display} | LATENCY={latency_ms:.2f}ms | {detail}"
    )
    if is_up:
        logger.info(log_msg)
        return 0

    logger.alert(log_msg)
    return 1


if __name__ == "__main__":
    sys.exit(main())
