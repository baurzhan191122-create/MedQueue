"""ЗС 13: PM-нің AI-ассистенті — апта сайынғы статус-есептің нобайы.

1. ФАКТІЛЕРДІ ЖИНАУ (детерминистік, LLM-сіз):
   - GitHub API (--repo): соңғы N күнде жабылған/ашылған issues, біріктірілген PR, CI іске қосулары,
     In Progress-те ұзақ тұрған (age) элементтер;
   - немесе жергілікті режим (--local): git log + docs/04-requirements/backlog.csv + docs/07-risks/raid.csv.
2. НОБАЙ (міндетті емес LLM): фактілер JSON-ы промпт үлгісімен LLM-ге беріледі — тек мәтінді құрастыру үшін.
   LLM жоқ болса — дәл сол құрылымдағы шаблон фактілерден толтырылады.
3. ТЕКСЕРУ: шығыстағы әр сан facts.json-мен салыстырылады (`verify_numbers`) — сәйкес келмейтін сандар
   есепке «⚠ ТЕКСЕРІЛМЕГЕН» белгісімен шығады. Қорытынды тексеруді адам жасайды (verification-log.md).

Тыйым салынған деректер LLM-ге жіберілмейді: пациенттердің аты-жөні/телефоны, құпиялар, .env, prod логтары
(фактілерде тек issue тақырыптары, сандар және тәуекел ID-лары бар).

  python pm/assistant/status_report.py --local --days 7 --out pm/assistant/out
  GITHUB_TOKEN=... python pm/assistant/status_report.py --repo owner/name --days 7
  # LLM (міндетті емес): OLLAMA_URL=http://127.0.0.1:11434 LLM_MODEL=qwen2.5:7b ...
  #                    немесе LLM_API_URL=https://api.groq.com/openai/v1 LLM_API_KEY=... LLM_MODEL=...
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import os
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PROMPT_FILE = Path(__file__).with_name("prompt_template.md")
FORBIDDEN = re.compile(r"(\+?7\s?7\d{2}[\s-]?\d{3}[\s-]?\d{2}[\s-]?\d{2})|(MEDQUEUE_[A-Z_]+=)|(password|secret|token)\s*[:=]", re.I)


# ---------------- 1. Фактілер ----------------

def short(text: str, limit: int = 70) -> str:
    """Мәтінді сөз шекарасымен қысқарту (verification-log #1 бойынша түзету)."""
    if len(text) <= limit:
        return text
    return text[:limit].rsplit(" ", 1)[0] + "…"


def facts_local(days: int) -> dict:
    since = (dt.date.today() - dt.timedelta(days=days)).isoformat()
    log = subprocess.run(["git", "-C", str(ROOT), "log", f"--since={since}", "--format=%h|%ad|%s", "--date=short"],
                         capture_output=True, text=True).stdout.strip().splitlines()
    commits = [dict(zip(("sha", "date", "subject"), line.split("|", 2), strict=False)) for line in log if line]
    kinds: dict[str, int] = {}
    for c in commits:
        k = c["subject"].split(":")[0].split("(")[0] if ":" in c["subject"] else "other"
        kinds[k] = kinds.get(k, 0) + 1
    backlog = list(csv.DictReader(open(ROOT / "docs/04-requirements/backlog.csv", encoding="utf-8")))
    raid = list(csv.DictReader(open(ROOT / "docs/07-risks/raid.csv", encoding="utf-8")))
    open_risks = sorted([r for r in raid if r["status"] == "Ашық"], key=lambda r: -int(r["score"]))
    done = [b for b in backlog if b["status"] == "Done"]
    return {
        "mode": "local", "period_days": days, "since": since, "generated": dt.date.today().isoformat(),
        "commits_total": len(commits), "commits_by_type": kinds,
        "commits": [f"{c['sha']} {c['subject']}" for c in commits[:15]],
        "backlog_total": len(backlog), "backlog_done": len(done),
        "sp_done": sum(int(b["sp"]) for b in done), "sp_total": sum(int(b["sp"]) for b in backlog),
        "next_items": [f"{b['id']} {short(b['story'])}" for b in backlog if b["status"] != "Done"][:5],
        "top_risks": [f"{r['id']} ({r['score']}) {r['risk']} — иесі: {r['owner']}" for r in open_risks[:5]],
        "stale_in_progress": [],
    }


def facts_github(repo: str, days: int) -> dict:
    import requests

    headers = {"Accept": "application/vnd.github+json"}
    if os.environ.get("GITHUB_TOKEN"):
        headers["Authorization"] = f"Bearer {os.environ['GITHUB_TOKEN']}"
    since_dt = dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=days)
    since = since_dt.isoformat()

    def get(url, **params):
        r = requests.get(f"https://api.github.com/repos/{repo}/{url}", headers=headers, params=params, timeout=30)
        r.raise_for_status()
        return r.json()

    issues = [i for i in get("issues", state="all", since=since, per_page=100) if "pull_request" not in i]
    closed = [i for i in issues if i["closed_at"] and i["closed_at"] >= since]
    opened = [i for i in issues if i["created_at"] >= since]
    prs = [p for p in get("pulls", state="closed", per_page=50) if p.get("merged_at") and p["merged_at"] >= since]
    runs = get("actions/runs", per_page=50, created=f">={since_dt:%Y-%m-%d}").get("workflow_runs", [])
    in_progress = [i for i in get("issues", state="open", labels="in-progress", per_page=100)]
    now = dt.datetime.now(dt.timezone.utc)
    stale = []
    for i in in_progress:
        age = (now - dt.datetime.fromisoformat(i["updated_at"].replace("Z", "+00:00"))).days
        if age >= 3:
            stale.append(f"#{i['number']} {i['title'][:60]} — {age} күн өзгеріссіз")
    base = facts_local(days)
    base.update({
        "mode": "github", "repo": repo,
        "issues_closed": len(closed), "issues_opened": len(opened),
        "closed_titles": [f"#{i['number']} {i['title'][:70]}" for i in closed[:10]],
        "prs_merged": len(prs),
        "ci_runs": len(runs), "ci_failed": sum(1 for r in runs if r.get("conclusion") == "failure"),
        "stale_in_progress": stale,
    })
    return base


# ---------------- 2. Нобай ----------------

def template_report(f: dict) -> str:
    risks = "\n".join(f"- {r}" for r in f["top_risks"]) or "- —"
    nxt = "\n".join(f"- {x}" for x in f["next_items"]) or "- —"
    stale = "\n".join(f"- {x}" for x in f["stale_in_progress"]) or "- жоқ"
    gh = ""
    if f["mode"] == "github":
        gh = (f"- Жабылған issue: **{f['issues_closed']}**, жаңа: {f['issues_opened']}, біріктірілген PR: {f['prs_merged']}\n"
              f"- CI іске қосулары: {f['ci_runs']}, сәтсіз: {f['ci_failed']}\n")
    kinds = ", ".join(f"{k}: {v}" for k, v in sorted(f["commits_by_type"].items())) or "—"
    return f"""# Апталық статус-есеп (нобай) — MedQueue KZ

Кезең: {f['since']} — {f['generated']} · Дереккөз: {f['mode']} · ⚠ Бұл — автоматты нобай, PM тексеріп, бағдаршамды өзі қояды.

## Не істелді
- Коммиттер: **{f['commits_total']}** ({kinds})
{gh}- Бэклог: {f['backlog_done']} / {f['backlog_total']} тарихша орындалды ({f['sp_done']} / {f['sp_total']} SP)

## Келесі кезеңге
{nxt}

## Тәуекелдер (топ-5 ашық)
{risks}

## Қатып қалған жұмыстар (In Progress ≥ 3 күн)
{stale}

## Бағдаршам (PM толтырады)
Мерзім: ☐🟢 ☐🟡 ☐🔴 · Бюджет: ☐🟢 ☐🟡 ☐🔴 · Скоуп: ☐🟢 ☐🟡 ☐🔴 · Сапа: ☐🟢 ☐🟡 ☐🔴

## Демеушінің шешімі қажет
- [PM толтырады]
"""


def llm_report(f: dict) -> str | None:
    prompt = PROMPT_FILE.read_text(encoding="utf-8").replace("{{FACTS_JSON}}", json.dumps(f, ensure_ascii=False, indent=1))
    if FORBIDDEN.search(prompt):
        raise SystemExit("Промптта тыйым салынған деректер бар (телефон / құпия) — жіберу тоқтатылды")
    import requests

    if os.environ.get("OLLAMA_URL"):
        r = requests.post(f"{os.environ['OLLAMA_URL']}/api/generate", timeout=300, json={
            "model": os.environ.get("LLM_MODEL", "qwen2.5:7b"), "prompt": prompt, "stream": False, "options": {"temperature": 0.2}})
        r.raise_for_status()
        return r.json()["response"]
    if os.environ.get("LLM_API_URL") and os.environ.get("LLM_API_KEY"):
        r = requests.post(f"{os.environ['LLM_API_URL'].rstrip('/')}/chat/completions", timeout=120,
                          headers={"Authorization": f"Bearer {os.environ['LLM_API_KEY']}"},
                          json={"model": os.environ.get("LLM_MODEL", ""), "temperature": 0.2,
                                "messages": [{"role": "user", "content": prompt}]})
        r.raise_for_status()
        return r.json()["choices"][0]["message"]["content"]
    return None


# ---------------- 3. Тексеру ----------------

def verify_numbers(report: str, facts: dict) -> list[str]:
    """Есептегі әр санды фактілердегі сандармен салыстырады; табылмағандарын қайтарады."""
    allowed = set()

    def walk(x):
        if isinstance(x, bool):
            return
        if isinstance(x, (int, float)):
            allowed.add(str(x))
        elif isinstance(x, str):
            allowed.update(re.findall(r"\d+", x))
        elif isinstance(x, dict):
            for k, v in x.items():
                walk(k)
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)

    walk(facts)
    allowed.update({"5", "3", "1", "2", "0"})  # шаблонның өз сандары (топ-5, ≥3 күн т.б.)
    found = re.findall(r"(?<![\w-])\d+(?![\w-])", report)
    return sorted({n for n in found if n not in allowed}, key=int)


def main() -> None:
    ap = argparse.ArgumentParser()
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--repo")
    src.add_argument("--local", action="store_true")
    ap.add_argument("--days", type=int, default=7)
    ap.add_argument("--out", default="pm/assistant/out")
    args = ap.parse_args()

    facts = facts_local(args.days) if args.local else facts_github(args.repo, args.days)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "facts.json").write_text(json.dumps(facts, ensure_ascii=False, indent=2), encoding="utf-8")

    draft = llm_report(facts)
    source = "llm"
    if draft is None:
        draft, source = template_report(facts), "template"
    unverified = verify_numbers(draft, facts)
    if unverified:
        draft += f"\n\n> ⚠ ТЕКСЕРІЛМЕГЕН САНДАР (фактілерде жоқ): {', '.join(unverified)} — PM қолмен тексеруі тиіс.\n"
    (out / "status_report.md").write_text(draft, encoding="utf-8")
    print(f"Нобай ({source}) → {out / 'status_report.md'}; тексерілмеген сандар: {unverified or 'жоқ'}")


if __name__ == "__main__":
    main()
