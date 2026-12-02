"""ЗС 10: DORA-ның төрт метрикасын репозиторийдің нақты деректері бойынша есептеу.

Екі дереккөз режимі:
  --source github  GitHub REST API: `CI/CD` workflow-ының main бұтағындағы іске қосулары = деплой әрекеттері.
                   (GITHUB_TOKEN және --repo owner/name қажет; GitHub Actions-те автоматты түрде бар.)
  --source git     Жергілікті git тарихы: main-дегі әр first-parent коммит = деплой (Render auto-deploy),
                   «fix/hotfix/revert» коммиттері = сәтсіз өзгерісті түзету. API-сіз жұмыс істейді.

Шығыс: metrics.json, dora.md, dora.png, index.html (дашборд).

Мысалдар:
  python pm/dora/dora_metrics.py --source git --out pm/dora/out
  GITHUB_TOKEN=... python pm/dora/dora_metrics.py --source github --repo baurzhan191122-create/MedQueue
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import statistics
import subprocess
from pathlib import Path

FIX_RE = re.compile(r"^(fix|hotfix|revert)(\(.+\))?!?:|^Revert ", re.IGNORECASE)


# ---------------- Деректерді жинау ----------------

def from_git(branch: str) -> dict:
    fmt = "%H|%at|%ct|%s"
    out = subprocess.run(["git", "log", "--first-parent", branch, f"--format={fmt}"],
                         capture_output=True, text=True, check=True).stdout
    deploys = []
    for line in reversed(out.strip().splitlines()):
        sha, author_ts, commit_ts, subject = line.split("|", 3)
        deploys.append({
            "sha": sha[:7],
            "at": dt.datetime.fromtimestamp(int(commit_ts), dt.timezone.utc),
            # git режимінде lead time = коммит авторлық уақыты → main-ге түскен уақыт
            "lead_hours": (int(commit_ts) - int(author_ts)) / 3600,
            "failed": False,
            "subject": subject,
        })
    # Сәтсіз өзгеріс: келесі деплой fix/revert болса, алдыңғы деплой сәтсіз деп есептеледі
    restores = []
    for prev, cur in zip(deploys, deploys[1:], strict=False):
        if FIX_RE.match(cur["subject"]):
            prev["failed"] = True
            restores.append((cur["at"] - prev["at"]).total_seconds() / 3600)
    return {"deploys": deploys, "restores": restores, "source": f"git log --first-parent {branch}"}


def from_github(repo: str, workflow: str = "ci.yml") -> dict:
    import requests

    token = os.environ.get("GITHUB_TOKEN")
    headers = {"Accept": "application/vnd.github+json", **({"Authorization": f"Bearer {token}"} if token else {})}
    runs, page = [], 1
    while page <= 10:
        r = requests.get(f"https://api.github.com/repos/{repo}/actions/workflows/{workflow}/runs",
                         headers=headers, params={"branch": "main", "event": "push", "per_page": 100, "page": page},
                         timeout=30)
        r.raise_for_status()
        batch = r.json().get("workflow_runs", [])
        runs += batch
        if len(batch) < 100:
            break
        page += 1

    def ts(s: str) -> dt.datetime:
        return dt.datetime.fromisoformat(s.replace("Z", "+00:00"))

    deploys = []
    for run in sorted(runs, key=lambda x: x["created_at"]):
        if run["status"] != "completed" or run["conclusion"] in ("cancelled", "skipped"):
            continue
        commit_time = ts(run["head_commit"]["timestamp"])
        finished = ts(run["updated_at"])
        deploys.append({
            "sha": run["head_sha"][:7],
            "at": finished,
            "lead_hours": (finished - commit_time).total_seconds() / 3600,
            "failed": run["conclusion"] != "success",
            "subject": run["head_commit"]["message"].splitlines()[0],
        })
    restores, broken_since = [], None
    for d in deploys:
        if d["failed"] and broken_since is None:
            broken_since = d["at"]
        elif not d["failed"] and broken_since is not None:
            restores.append((d["at"] - broken_since).total_seconds() / 3600)
            broken_since = None
    return {"deploys": deploys, "restores": restores, "source": f"GitHub API: {repo} / {workflow} (main, push)"}


# ---------------- Есептеу ----------------

def level(metric: str, value: float | None) -> str:
    """DORA деңгейлері (State of DevOps есептеріндегі шекаралар, жеңілдетілген)."""
    if value is None:
        return "деректер жоқ"
    if metric == "freq":       # деплой/апта
        return "Elite" if value >= 7 else "High" if value >= 1 else "Medium" if value >= 0.25 else "Low"
    if metric == "lead":       # сағат
        return "Elite" if value < 24 else "High" if value < 24 * 7 else "Medium" if value < 24 * 30 else "Low"
    if metric == "cfr":        # %
        return "Elite" if value <= 5 else "High" if value <= 10 else "Medium" if value <= 15 else "Low"
    if metric == "mttr":       # сағат
        return "Elite" if value < 1 else "High" if value < 24 else "Medium" if value < 24 * 7 else "Low"
    return ""


def compute(data: dict) -> dict:
    deploys = data["deploys"]
    if not deploys:
        return {"source": data["source"], "deploys": 0}
    first, last = deploys[0]["at"], deploys[-1]["at"]
    weeks = max((last - first).total_seconds() / (7 * 86400), 1 / 7)
    leads = [d["lead_hours"] for d in deploys]
    failed = sum(d["failed"] for d in deploys)
    m = {
        "source": data["source"],
        "period": f"{first:%Y-%m-%d} — {last:%Y-%m-%d}",
        "deploys": len(deploys),
        "deploy_frequency_per_week": round(len(deploys) / weeks, 2),
        "lead_time_median_hours": round(statistics.median(leads), 2),
        "lead_time_p85_hours": round(sorted(leads)[int(0.85 * (len(leads) - 1))], 2),
        "change_failure_rate_pct": round(failed / len(deploys) * 100, 1),
        "time_to_restore_median_hours": round(statistics.median(data["restores"]), 2) if data["restores"] else None,
        "failed_deploys": failed,
    }
    m["levels"] = {
        "deploy_frequency": level("freq", m["deploy_frequency_per_week"]),
        "lead_time": level("lead", m["lead_time_median_hours"]),
        "change_failure_rate": level("cfr", m["change_failure_rate_pct"]),
        "time_to_restore": level("mttr", m["time_to_restore_median_hours"]),
    }
    return m


# ---------------- Шығару ----------------

def render(data: dict, m: dict, out: Path) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    out.mkdir(parents=True, exist_ok=True)
    (out / "metrics.json").write_text(json.dumps(m, ensure_ascii=False, indent=2), encoding="utf-8")

    deploys = data["deploys"]
    fig, axes = plt.subplots(1, 2, figsize=(11, 3.6))
    days: dict[str, list[int]] = {}
    for d in deploys:
        key = d["at"].strftime("%Y-%m-%d")
        days.setdefault(key, [0, 0])[1 if d["failed"] else 0] += 1
    keys = sorted(days)
    axes[0].bar(keys, [days[k][0] for k in keys], color="#00897b", label="сәтті")
    axes[0].bar(keys, [days[k][1] for k in keys], bottom=[days[k][0] for k in keys], color="#e57373", label="сәтсіз")
    axes[0].set_title("Деплойлар күндер бойынша")
    axes[0].legend(frameon=False)
    axes[0].tick_params(axis="x", rotation=45, labelsize=8)
    axes[1].plot(range(1, len(deploys) + 1), [d["lead_hours"] for d in deploys], marker="o", color="#3949ab")
    axes[1].set_title("Lead time for changes, сағат")
    axes[1].set_xlabel("деплой №")
    for ax in axes:
        ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(out / "dora.png", dpi=130)
    plt.close(fig)

    rows = [
        ("Deployment frequency", f"{m['deploy_frequency_per_week']} / апта", m["levels"]["deploy_frequency"]),
        ("Lead time for changes (медиана)", f"{m['lead_time_median_hours']} сағ (p85 {m['lead_time_p85_hours']})",
         m["levels"]["lead_time"]),
        ("Change failure rate", f"{m['change_failure_rate_pct']} % ({m['failed_deploys']} / {m['deploys']})",
         m["levels"]["change_failure_rate"]),
        ("Time to restore service (медиана)",
         "—" if m["time_to_restore_median_hours"] is None else f"{m['time_to_restore_median_hours']} сағ",
         m["levels"]["time_to_restore"]),
    ]
    md = [f"# DORA метрикалары\n\nДереккөз: `{m['source']}`  \nКезең: {m['period']}, деплойлар: {m['deploys']}\n",
          "| Метрика | Мәні | Деңгейі |", "|---|---|---|"]
    md += [f"| {a} | {b} | {c} |" for a, b, c in rows]
    md.append("\n![DORA](dora.png)\n")
    md.append("| Коммит | Уақыты (UTC) | Lead time, сағ | Сәтсіз? | Хабарлама |\n|---|---|---|---|---|")
    md += [f"| `{d['sha']}` | {d['at']:%Y-%m-%d %H:%M} | {d['lead_hours']:.2f} | {'иә' if d['failed'] else ''} | "
           f"{d['subject'][:70]} |" for d in deploys]
    (out / "dora.md").write_text("\n".join(md) + "\n", encoding="utf-8")

    cards = "".join(f"<div class='c'><span>{a}</span><b>{b}</b><i>{c}</i></div>" for a, b, c in rows)
    html = f"""<!doctype html><html lang="kk"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>DORA — MedQueue KZ</title><style>body{{font-family:system-ui,sans-serif;margin:24px;color:#172b3c;background:#fff}}
.g{{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:12px}}.c{{border:1px solid #e3eaec;border-radius:12px;padding:14px}}
.c span{{display:block;font-size:12px;color:#6b7c87}}.c b{{display:block;font-size:20px;margin:6px 0}}.c i{{font-size:12px;color:#00897b;font-style:normal}}
img{{max-width:100%}}small{{color:#6b7c87}}</style>
<h1>DORA метрикалары — MedQueue KZ</h1><small>{m['source']} · {m['period']}</small><div class="g">{cards}</div>
<p><img src="dora.png" alt="DORA графиктері"></p></html>"""
    (out / "index.html").write_text(html, encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", choices=["git", "github"], default="git")
    ap.add_argument("--repo", help="owner/name (github режимі үшін)")
    ap.add_argument("--branch", default="main")
    ap.add_argument("--out", default="pm/dora/out")
    args = ap.parse_args()
    data = from_github(args.repo) if args.source == "github" else from_git(args.branch)
    m = compute(data)
    if not m.get("deploys"):
        raise SystemExit("Деплойлар табылмады")
    render(data, m, Path(args.out))
    print(json.dumps(m, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
