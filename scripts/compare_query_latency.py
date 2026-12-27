"""Compare two rerank pools against a running FinTrace API, one request at a time."""
import argparse
from time import perf_counter

import httpx


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", default="http://localhost:8001")
    parser.add_argument("--question", default="What was the total income of Reliance Industries in FY2025?")
    args = parser.parse_args()
    with httpx.Client(base_url=args.base.rstrip("/"), timeout=200) as client:
        client.get("/api/v1/health").raise_for_status()
        for pool in (10, 20):
            started = perf_counter()
            print(f"Rerank pool {pool}", flush=True)
            try:
                response = client.post("/api/v1/query", json={
                    "question": args.question, "limit": 5, "candidate_limit": 20,
                    "rerank_limit": pool,
                })
            except httpx.HTTPError as exc:
                print(type(exc).__name__, f"after {perf_counter()-started:.1f}s")
                continue
            print("HTTP", response.status_code, f"{perf_counter()-started:.1f}s",
                  "request", response.headers.get("x-request-id", "unknown"))
            if not response.is_success:
                reason = response.headers.get("x-parse-reason")
                if reason:
                    print("Model output error:", reason)
                else:
                    print("Check backend logs.")
                continue
            if "server-timing" not in response.headers:
                raise SystemExit("Missing timings. Check that the API is running the patched code.")
            print(response.headers["server-timing"])
            data = response.json()
            print("Answer:", data["answer"])
            print("Abstained:", data["abstained"], "Verification:", data["verification"]["decision"])
            print("Citations:", [item["chunk_id"] for item in data["citations"]])


if __name__ == "__main__":
    main()
