"""Standalone evaluation runner.

Triggers the /api/eval/run endpoint on the running API, which executes every stored
eval case against the agent, judges each response, and returns a pass/fail summary.

Usage:
    python run_eval.py                       # uses http://localhost:8000
    python run_eval.py --url http://host:8000
"""

import argparse
import sys

import requests


def main() -> int:
    parser = argparse.ArgumentParser(description="Run the agent evaluation suite.")
    parser.add_argument("--url", default="http://localhost:8000", help="Base URL of the running API")
    parser.add_argument("--timeout", type=int, default=600, help="Request timeout in seconds")
    args = parser.parse_args()

    endpoint = f"{args.url.rstrip('/')}/api/eval/run"
    print(f"Running evaluation via {endpoint} ...\n")

    try:
        resp = requests.post(endpoint, timeout=args.timeout)
        resp.raise_for_status()
    except requests.RequestException as e:
        print(f"ERROR: could not reach the API: {e}")
        return 2

    data = resp.json()
    results = data.get("results", [])

    for r in results:
        status = "PASS" if r["passed"] else "FAIL"
        mark = "\u2713" if r["passed"] else "\u2717"
        print(f"[{mark} {status}] {r['client_id']} — {r['query']}")
        if not r["passed"]:
            print(f"        expected: {r['expected_answer']}")
            print(f"        actual  : {r['actual_answer'][:160]}")
            print(f"        reason  : {r['reason']}")

    print("\n" + "=" * 60)
    print(f"Total : {data['total']}")
    print(f"Passed: {data['passed']}")
    print(f"Failed: {data['failed']}")
    print(f"Pass %: {data['pass_pct']}%")
    print(f"Time  : {data['elapsed_ms'] / 1000:.1f}s")
    print("=" * 60)

    return 0 if data["failed"] == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
