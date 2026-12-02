"""ЗС 9: ағын метрикалары — throughput, cycle time (орташа, p85), WIP, work item age, CFD.

Кіріс — тақтадан экспорт (CSV), әр жолы бір жұмыс элементі:
    id,title,created,started,review,done,sprint
    US-15,Еске салғыш,2027-01-11,2027-01-12,2027-01-14,2027-01-15,S1
(күндер ISO форматында; әлі басталмаған/бітпеген қадамдар бос қалады)

GitHub Projects-тен алу:
  - Projects → ⋯ → Export view (CSV) немесе
  - `--from-github owner/repo` — issues-тің created_at/closed_at мәндері + «in-progress»/«review» белгілерінің
    қосылған уақыты (issue events API) бойынша автоматты құрастырады.

  python pm/flow/flow_metrics.py --csv board_export.csv --out pm/flow/out
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import os
import statistics
from pathlib import Path

STATES = ["created", "started", "review", "done"]
LABELS = {"created": "To Do", "started": "In Progress", "review": "Review", "done": "Done"}


def parse(d: str) -> dt.date | None:
    return dt.date.fromisoformat(d[:10]) if d else None


def load_csv(path: Path) -> list[dict]:
    items = []
    for row in csv.DictReader(open(path, encoding="utf-8")):
        items.append({"id": row["id"], "title": row.get("title", ""), "sprint": row.get("sprint", ""),
                      **{s: parse(row.get(s, "")) for s in STATES}})
    return items


def load_github(repo: str) -> list[dict]:
    import requests

    headers = {"Accept": "application/vnd.github+json"}
    if os.environ.get("GITHUB_TOKEN"):
        headers["Authorization"] = f"Bearer {os.environ['GITHUB_TOKEN']}"
    issues = requests.get(f"https://api.github.com/repos/{repo}/issues", headers=headers, timeout=30,
                          params={"state": "all", "per_page": 100, "labels": "story"}).json()
    items = []
    for it in issues:
        if "pull_request" in it:
            continue
        events = requests.get(it["events_url"], headers=headers, timeout=30, params={"per_page": 100}).json()
        labeled = {e["label"]["name"]: e["created_at"] for e in events if e.get("event") == "labeled"}
        items.append({"id": f"#{it['number']}", "title": it["title"], "sprint": "",
                      "created": parse(it["created_at"]), "started": parse(labeled.get("in-progress", "")),
                      "review": parse(labeled.get("review", "")), "done": parse(it.get("closed_at") or "")})
    return items


def p85(values: list[float]) -> float:
    s = sorted(values)
    return s[min(len(s) - 1, int(round(0.85 * (len(s) - 1))))] if s else 0.0


def compute(items: list[dict], today: dt.date) -> dict:
    done = [i for i in items if i["done"] and i["started"]]
    cycle = [(i["done"] - i["started"]).days + 1 for i in done]          # күнтізбелік күндер, екі шетін қоса
    by_week: dict[str, int] = {}
    for i in done:
        wk = (i["done"] - dt.timedelta(days=i["done"].weekday())).isoformat()
        by_week[wk] = by_week.get(wk, 0) + 1
    in_progress = [i for i in items if i["started"] and not i["done"]]
    ages = {i["id"]: (today - i["started"]).days + 1 for i in in_progress}
    sprints = sorted({i["sprint"] for i in items if i["sprint"]})
    per_sprint = {}
    for s in sprints:
        sd = [i for i in done if i["sprint"] == s]
        sc = [(i["done"] - i["started"]).days + 1 for i in sd]
        per_sprint[s] = {"throughput": len(sd), "cycle_avg": round(statistics.mean(sc), 1) if sc else None,
                         "cycle_p85": p85(sc) if sc else None}
    return {
        "items": len(items), "done": len(done),
        "throughput_per_week": by_week,
        "cycle_time_avg_days": round(statistics.mean(cycle), 1) if cycle else None,
        "cycle_time_p85_days": p85(cycle) if cycle else None,
        "wip_now": len(in_progress), "work_item_age_days": ages,
        "per_sprint": per_sprint,
    }


def cfd(items: list[dict]) -> tuple[list[dt.date], dict[str, list[int]]]:
    dates = [d for i in items for s in STATES if (d := i[s])]
    if not dates:
        return [], {}
    start, end = min(dates), max(dates)
    days = [start + dt.timedelta(days=k) for k in range((end - start).days + 1)]
    series = {s: [] for s in STATES}
    for day in days:
        for s in STATES:
            series[s].append(sum(1 for i in items if i[s] and i[s] <= day))
    return days, series


def render(items: list[dict], m: dict, out: Path) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    out.mkdir(parents=True, exist_ok=True)
    (out / "flow_metrics.json").write_text(json.dumps(m, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    days, series = cfd(items)
    if days:
        fig, ax = plt.subplots(figsize=(9, 3.8))
        colors = {"created": "#cfd8dc", "started": "#ffb74d", "review": "#64b5f6", "done": "#26a69a"}
        for s in STATES:  # жинақталған қисықтар: әр қабат = сол күйге жеткен элементтер
            ax.fill_between(days, series[s], step="post", color=colors[s], label=LABELS[s])
        ax.set_title("Кумулятивтік ағын диаграммасы (CFD)")
        ax.legend(loc="upper left", frameon=False)
        ax.spines[["top", "right"]].set_visible(False)
        fig.autofmt_xdate()
        fig.tight_layout()
        fig.savefig(out / "cfd.png", dpi=130)
        plt.close(fig)


def main() -> None:
    ap = argparse.ArgumentParser()
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--csv", type=Path)
    src.add_argument("--from-github", metavar="OWNER/REPO")
    ap.add_argument("--today", default=dt.date.today().isoformat())
    ap.add_argument("--out", default="pm/flow/out")
    args = ap.parse_args()
    items = load_csv(args.csv) if args.csv else load_github(args.from_github)
    m = compute(items, dt.date.fromisoformat(args.today))
    render(items, m, Path(args.out))
    print(json.dumps(m, ensure_ascii=False, indent=2, default=str))


if __name__ == "__main__":
    main()
