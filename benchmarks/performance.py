"""Run against an idle local scripts/dev process. Creates and removes only its own sessions."""
import asyncio
import json
import math
import os
from pathlib import Path
from time import monotonic, perf_counter_ns

import httpx
from backend.app.detection import detect
from backend.app.main import library


def proc_tree(root):
    paths=[root]
    rss=cpu=0
    for pid in paths:
        try:
            proc=Path("/proc")/str(pid)
            stat=(proc/"stat").read_text().rsplit(")",1)[1].split()
            rss+=int(stat[21])*os.sysconf("SC_PAGE_SIZE")/1048576
            cpu+=(int(stat[11])+int(stat[12]))/os.sysconf("SC_CLK_TCK")
            paths.extend(map(int,(proc/f"task/{pid}/children").read_text().split()))
        except FileNotFoundError:
            pass
    return rss,cpu


def p95(values):
    return round(sorted(values)[math.ceil(.95*len(values))-1],3)


async def measure(root, backend, port):
    latencies=[]
    lines=[step["text"] for case in library for step in case["steps"] if "text" in step]
    detection=[]
    for _ in range(25):
        for text in lines:
            start=perf_counter_ns()
            detect(text)
            detection.append((perf_counter_ns()-start)/1e6)
    async with httpx.AsyncClient(base_url=f"http://127.0.0.1:{port}/api/",
                                 trust_env=False,timeout=8) as health_client:
        health=(await health_client.get("health")).raise_for_status().json()

    async def client_run():
        async with httpx.AsyncClient(base_url=f"http://127.0.0.1:{port}/api/",trust_env=False,timeout=8) as client:
            path="sessions/"+(await client.post("sessions")).raise_for_status().json()["id"]
            try:
                (await client.post(path+"/consent",json={"state":"active"})).raise_for_status()
                for n in range(1,21):
                    start=perf_counter_ns()
                    response=await client.post(path+"/messages",json={"speaker":"caller","text":lines[n%len(lines)],"number":n})
                    assert response.raise_for_status().json()["turn"]==n
                    latencies.append((perf_counter_ns()-start)/1e6)
            finally:
                (await client.delete(path)).raise_for_status()

    idle,cpu0=proc_tree(root)
    backend_idle=proc_tree(backend)[0]
    started=monotonic()
    run=asyncio.gather(*(client_run() for _ in range(25)))
    peak=idle
    while not run.done():
        peak=max(peak,proc_tree(root)[0])
        await asyncio.sleep(.02)
    await run
    elapsed=monotonic()-started
    _,cpu1=proc_tree(root)
    return dict(concurrent_sessions=25,validated_api_turns=len(latencies),api_p95_ms=p95(latencies),
                detection_samples=len(detection),detection_p95_ms=p95(detection),backend_idle_MiB=round(backend_idle,1),
                app_idle_MiB=round(idle,1),sampled_peak_app_MiB=round(peak,1),wall_seconds=round(elapsed,2),
                app_cpu_percent_one_core=round((cpu1-cpu0)*100/elapsed,1),llm_calls=health["llm_calls"],
                estimated_tokens=health["estimated_tokens"])


if __name__=="__main__":
    import sys
    print(json.dumps(asyncio.run(measure(int(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3]) if len(sys.argv)>3 else 8000)),indent=2))
