"""Sustained local API exercise; default duration is four hours."""
import argparse
import asyncio
import json
import resource
from collections import Counter
from pathlib import Path
from time import monotonic

import httpx


async def run(duration, interval, port, backend_pid=None):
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
        latency_bins = Counter()
        rss = []
        def sample_memory():
            if backend_pid:
                values = dict(line.split(":",1) for line in Path(f"/proc/{backend_pid}/status").read_text().splitlines() if ":" in line)
                rss.append((round(monotonic()-started), int(values["VmRSS"].split()[0]), int(values["VmSwap"].split()[0])))
        sample_memory()

        async def exercise(path):
            nonlocal requests
            number = 0
            while monotonic() - started < duration:
                number += 1
                try:
                    start_request = monotonic()
                    text = "Send your OTP" if path == sessions[0] and number == 1 else "Good afternoon."
                    response = await client.post(
                        f"{path}/messages",
                        json={"number": number, "speaker": "caller",
                              "text": text},
                    )
                    response.raise_for_status()
                    payload=response.json()
                    if payload["id"] != path.split("/")[-1] or bool(payload["risk"]) != (path==sessions[0]):
                        raise RuntimeError("Session isolation failure")
                    if payload["turn"] != number:
                        raise RuntimeError("Turn sequence mismatch")
                    requests += 1
                    latency_bins[int((monotonic()-start_request)*1000)+1] += 1
                    if path == sessions[0] and (not rss or monotonic()-started-rss[-1][0] >= 60):
                        sample_memory()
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

    sample_memory()
    cumulative = 0
    p95 = None
    for ms,count in sorted(latency_bins.items()):
        cumulative += count
        if cumulative >= requests*0.95:
            p95 = ms
            break
    return {
        "duration_seconds": round(monotonic() - started, 2),
        "concurrent_sessions": 25,
        "successful_turn_requests": requests,
        "failed_session_workers": len(errors),
        "error_types": sorted(set(errors)),
        "evaluation_client_peak_rss_mib": resource.getrusage(
            resource.RUSAGE_SELF).ru_maxrss / 1024,
        "api_p95_upper_ms": p95,
        "backend_rss_samples_seconds_kib_swap_kib": rss,
        "application_peak_rss_mib": max((sample[1]/1024 for sample in rss), default=None),
        "rss_growth_mib": (rss[-1][1]-rss[0][1])/1024 if rss else None,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--duration-seconds", type=float, default=4 * 60 * 60)
    parser.add_argument("--interval-seconds", type=float, default=3)
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--backend-pid", type=int)
    args = parser.parse_args()
    if args.duration_seconds <= 0 or args.interval_seconds < 3:
        parser.error("duration must be positive and interval must be at least 3 seconds")
    print(json.dumps(asyncio.run(run(
        args.duration_seconds, args.interval_seconds, args.port, args.backend_pid)), indent=2))
