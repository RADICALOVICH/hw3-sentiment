#!/usr/bin/env python3
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPConnection, HTTPException
import time
from urllib.parse import urlencode

parser = argparse.ArgumentParser(description="Bounded load on the local HW3 Ingress.")
parser.add_argument("--port", required=True, type=int)
parser.add_argument("--seconds", type=int, default=130, choices=range(30, 241), metavar="30..240")
parser.add_argument("--workers", type=int, default=24, choices=range(1, 49), metavar="1..48")
args = parser.parse_args()
examples = (
    "i love the excellent quality and the wonderful design ",
    "the awful quality and terrible service made this a bad experience ",
    "the meeting starts at noon and the package is on the desk ",
)
paths = [
    "/api/sentiment?" + urlencode({"text": text * (1850 // len(text))})
    for text in examples
]
deadline = time.monotonic() + args.seconds


def drive(worker):
    connection = HTTPConnection("127.0.0.1", args.port, timeout=6)
    stats = Counter()
    try:
        while time.monotonic() < deadline:
            try:
                path = paths[(worker + sum(stats.values())) % len(paths)]
                connection.request("GET", path, headers={"Host": "sentiment.local"})
                response = connection.getresponse()
                response.read()
                stats["ok" if response.status == 200 else str(response.status)] += 1
            except (OSError, HTTPException):
                stats["connection_error"] += 1
                connection.close()
                time.sleep(0.1)
    finally:
        connection.close()
    return stats


print(f"Sending real inference requests for {args.seconds}s with {args.workers} workers", flush=True)
with ThreadPoolExecutor(max_workers=args.workers) as pool:
    totals = sum(pool.map(drive, range(args.workers)), Counter())
print(f"HTTP 200: {totals.pop('ok', 0)}, errors: {sum(totals.values())} {dict(totals)}")
