#!/usr/bin/env python3
import argparse
from collections import Counter
import json
from pathlib import Path
import time
import urllib.error
import urllib.parse
import urllib.request

parser = argparse.ArgumentParser(description="Check the local sentiment API, Ingress, and Prometheus.")
parser.add_argument("--ingress-port", type=int, required=True)
parser.add_argument("--prometheus-port", type=int, required=True)
parser.add_argument("--prometheus-timeout", type=int, default=120,
                    help="maximum wait for Prometheus targets and metrics, in seconds")
args = parser.parse_args()
if args.prometheus_timeout <= 0:
    parser.error("--prometheus-timeout must be positive")
base = f"http://127.0.0.1:{args.ingress_port}"
prometheus = f"http://127.0.0.1:{args.prometheus_port}"


def get_api(path, host="sentiment.local", params=None):
    query = "?" + urllib.parse.urlencode(params) if params else ""
    request = urllib.request.Request(base + path + query, headers={"Host": host})
    try:
        with urllib.request.urlopen(request, timeout=8) as response:
            return response.status, response.headers.get("X-Served-By"), response.read()
    except urllib.error.HTTPError as error:
        return error.code, None, error.read()


def check(condition, message):
    if not condition:
        raise SystemExit(f"FAIL: {message}")


path = "/api/sentiment"
status, pod, hello = get_api(path, params={"text": "hello"})
check(status == 200 and json.loads(hello) == {"sentiment": "positive"} and pod,
      "GET /api/sentiment?text=hello")
print(f"GET {path}?text=hello -> HTTP {status} {hello.decode()}")
print(f"X-Served-By: {pod}")

fixtures = Path(__file__).with_name("check-cases.tsv")
correct = Counter()
totals = Counter()
disagreements = []
for row in fixtures.read_text(encoding="utf-8").splitlines():
    expected, text = row.split("\t", maxsplit=1)
    status, _, body = get_api(path, params={"text": text})
    check(status == 200, f"fixture returned HTTP {status}")
    actual = json.loads(body)["sentiment"]
    check(actual in {"positive", "negative", "neutral"}, f"invalid class: {actual}")
    totals[expected] += 1
    correct[expected] += actual == expected
    if actual != expected:
        disagreements.append((text, expected, actual))

overall = sum(correct.values())
print(f"Illustrative fixtures: {overall}/{sum(totals.values())}")
for label, count in totals.items():
    print(f"  {label}: {correct[label]}/{count}")
for text, expected, actual in disagreements:
    print(f"  {text!r}: expected {expected}, got {actual}")
check(all(correct[label] > 0 for label in totals), "each class must be demonstrated")

status, _, _ = get_api(path, params={"text": "   "})
check(status == 400, "blank text should give 400")
status, _, _ = get_api(path, params={"text": "a" * 2049})
check(status == 400, "2049 characters should give 400")
status, _, _ = get_api(path)
check(status == 400, "missing text should give 400")
status, _, _ = get_api("/actuator/prometheus")
check(status == 404, "management port must not be routed through Ingress")
status, _, _ = get_api(path, host="unexpected.local", params={"text": "hello"})
check(status == 404, "Ingress must match sentiment.local")
print("Blank, missing or oversized text: HTTP 400")
print("Management path and wrong Ingress host: HTTP 404")

hits = Counter()
for _ in range(60):
    status, pod, _ = get_api(path, params={"text": "hello"})
    check(status == 200 and pod, f"load-balancing probe returned {status} or no pod")
    hits[pod] += 1

print("Ingress and Service, 60 separate HTTP connections:")
for pod, count in sorted(hits.items()):
    print(f"  {count:2}  {pod}")
check(len(hits) >= 3, "fewer than 3 replicas answered")

def prometheus_data(endpoint, deadline):
    timeout = min(8, deadline - time.monotonic())
    if timeout <= 0:
        raise TimeoutError("Prometheus check reached its deadline")
    with urllib.request.urlopen(f"{prometheus}/api/v1/{endpoint}", timeout=timeout) as response:
        return json.load(response)["data"]


def check_prometheus(deadline):
    targets = [
        item for item in prometheus_data("targets", deadline)["activeTargets"]
        if item["scrapePool"].startswith("podMonitor/hw3/sentiment/")
    ]
    up = sum(item["health"] == "up" for item in targets)
    target_status = f"{up}/{len(targets)} application targets UP"
    if up < 3 or up != len(targets):
        return target_status

    values = {}
    for name, query in [
        ("Request counter", 'sum(http_server_requests_seconds_count{namespace="hw3",uri="/api/sentiment"})'),
        ("Inference histogram", 'count(sentiment_inference_seconds_bucket{namespace="hw3"})'),
        ("Ready replicas", 'kube_deployment_status_replicas_ready{namespace="hw3",deployment="sentiment"}'),
        ("HPA desired replicas", 'kube_horizontalpodautoscaler_status_desired_replicas{namespace="hw3",horizontalpodautoscaler="sentiment"}'),
    ]:
        parameters = urllib.parse.urlencode({"query": query})
        series = prometheus_data(f"query?{parameters}", deadline)["result"]
        if len(series) != 1 or not (float(series[0]["value"][1]) > 0):
            return f"missing {name}"
        values[name] = series[0]["value"][1]

    print(f"Prometheus: {target_status}")
    for item in sorted(targets, key=lambda target: target["labels"]["pod"]):
        print(f"  {item['health']}  {item['labels']['pod']}  {item['scrapeUrl']}")
    for name, value in values.items():
        print(f"{name}: {value}")
    return None


deadline = time.monotonic() + args.prometheus_timeout
pending = "no metrics response"
while time.monotonic() < deadline:
    try:
        pending = check_prometheus(deadline)
    except urllib.error.HTTPError as error:
        check(error.code >= 500, f"Prometheus request failed ({error})")
        pending = str(error)
    except OSError as error:
        pending = str(error)
    if pending is None:
        break
    remaining = deadline - time.monotonic()
    if remaining > 0:
        print(f"Waiting for Prometheus ({pending})", flush=True)
        time.sleep(min(3, remaining))
check(pending is None, f"Prometheus not ready after {args.prometheus_timeout}s ({pending})")
