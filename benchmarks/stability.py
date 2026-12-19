"""Sustained local API exercise; default duration is four hours."""
import argparse
import asyncio
import json
import resource
from time import monotonic

import httpx


async def run(duration, interval, port):
    async with httpx.AsyncClient(
        base_url=f"http://127.0.0.1:{port}/api/",
        trust_env=False,
        timeout=8,
    ) as client:
        sessions = []
        for _ in range(25):
            response = await client.post("sessions")
            response.raise_for_status()
            path = f"sessions/{response.json()['id']}"
            sessions.append(path)
            response = await client.post(f"{path}/consent", json={"state": "active"})
            response.raise_for_status()

        started = monotonic()
        errors = []
        requests = 0

        async def exercise(path):
            nonlocal requests
            number = 0
            while monotonic() - started < duration:
                number += 1
                try:
                    response = await client.post(
                        f"{path}/messages",
                        json={"number": number, "speaker": "caller",
                              "text": "Good afternoon."},
                    )
                    response.raise_for_status()
                    if response.json()["turn"] != number:
                        raise RuntimeError("Turn sequence mismatch")
                    requests += 1
                except Exception as error:
                    errors.append(type(error).__name__)
                    return
                await asyncio.sleep(interval)

        try:
            await asyncio.gather(*(exercise(path) for path in sessions))
        finally:
            for path in sessions:
                response = await client.delete(path)
                response.raise_for_status()

    return {
        "duration_seconds": round(monotonic() - started, 2),
        "concurrent_sessions": 25,
        "successful_turn_requests": requests,
        "failed_session_workers": len(errors),
        "error_types": sorted(set(errors)),
        "evaluation_client_peak_rss_mib": resource.getrusage(
            resource.RUSAGE_SELF).ru_maxrss / 1024,
        "application_peak_rss_mib": "measure externally via /proc",
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--duration-seconds", type=float, default=4 * 60 * 60)
    parser.add_argument("--interval-seconds", type=float, default=3)
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    if args.duration_seconds <= 0 or args.interval_seconds < 3:
        parser.error("duration must be positive and interval must be at least 3 seconds")
    print(json.dumps(asyncio.run(run(
        args.duration_seconds, args.interval_seconds, args.port)), indent=2))
