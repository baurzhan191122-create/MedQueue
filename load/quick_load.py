"""Тәуелділіксіз жылдам жүктемелік өлшеу (Locust/k6 орнатылмаған жағдайда).

Қосымшаны көп ағынды WSGI-серверде (werkzeug threaded) өз процесінде көтереді де,
N параллель «пайдаланушы» негізгі GET-сценарийлерді шақырады. Нәтиже — p50/p95/p99 және қателер үлесі.

  python load/quick_load.py --users 200 --requests 3000

Ескерту: бұл әзірлеушінің ноутбугіндегі индикативті өлшем, өндірістік (gunicorn + Render) стендтегі
Locust тестін алмастырмайды.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import random
import statistics
import sys
import tempfile
import threading
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--users", type=int, default=200)
    ap.add_argument("--requests", type=int, default=3000)
    ap.add_argument("--think", type=float, default=0.0,
                    help="Пайдаланушының сұраныстар арасындағы орташа ойлану уақыты, с (0 = стресс-режим)")
    ap.add_argument("--base", help="Дайын серверге қарсы өлшеу (мысалы, https://medqueue-kz.onrender.com)")
    ap.add_argument("--out", default="load/out/quick_load.json")
    args = ap.parse_args()

    if args.base:
        base = args.base.rstrip("/")
    else:
        from werkzeug.serving import make_server

        from medqueue import create_app
        app = create_app({"TESTING": True, "RATELIMIT_ENABLED": False,
                          "DATABASE": str(Path(tempfile.mkdtemp()) / "load.db")})
        server = make_server("127.0.0.1", 0, app, threaded=True)
        import logging
        logging.getLogger("werkzeug").setLevel(logging.ERROR)
        app.logger.setLevel(logging.WARNING)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{server.server_port}"

    day = dt.date.today() + dt.timedelta(days=3)
    while day.weekday() >= 5:
        day += dt.timedelta(days=1)
    paths = (["/"] * 5 + [f"/api/slots?doctor_id={i}&date={day}" for i in range(1, 7)] * 1 + ["/api/queue"] * 3
             + ["/healthz"])

    def hit(_):
        if args.think:
            time.sleep(random.uniform(0.5 * args.think, 1.5 * args.think))
        path = random.choice(paths)
        t0 = time.perf_counter()
        try:
            with urllib.request.urlopen(base + path, timeout=10) as r:
                ok = r.status == 200
                r.read()
        except Exception:
            ok = False
        return (time.perf_counter() - t0) * 1000, ok, path.split("?")[0]

    t_start = time.perf_counter()
    with ThreadPoolExecutor(max_workers=args.users) as pool:
        results = list(pool.map(hit, range(args.requests)))
    elapsed = time.perf_counter() - t_start

    lat = sorted(r[0] for r in results)
    q = statistics.quantiles(lat, n=100)
    summary = {
        "date": dt.datetime.now().isoformat(timespec="seconds"),
        "target": base if args.base else "local werkzeug threaded server",
        "users": args.users, "think_time_s": args.think, "requests": args.requests, "elapsed_s": round(elapsed, 2),
        "rps": round(args.requests / elapsed, 1),
        "p50_ms": round(q[49], 1), "p95_ms": round(q[94], 1), "p99_ms": round(q[98], 1), "max_ms": round(lat[-1], 1),
        "error_rate_pct": round(sum(not r[1] for r in results) / len(results) * 100, 2),
        "by_path_p95_ms": {
            p: round(statistics.quantiles(sorted(r[0] for r in results if r[2] == p), n=100)[94], 1)
            for p in sorted({r[2] for r in results})
        },
        "nfr_01_p95_lt_800ms": q[94] < 800,
    }
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
