"""ЗС 4: docs/04-requirements/backlog.csv → GitHub Issues (+ белгілер), GitHub Projects тақтасына қосу.

Талап: gh CLI орнатылған және `gh auth login` жасалған.
  python pm/tracker/import_backlog.py --repo baurzhan191122-create/MedQueue --dry-run
  python pm/tracker/import_backlog.py --repo baurzhan191122-create/MedQueue --project 1 --owner baurzhan191122-create
"""

from __future__ import annotations

import argparse
import csv
import subprocess
from pathlib import Path

CSV = Path(__file__).resolve().parents[2] / "docs" / "04-requirements" / "backlog.csv"


def run(cmd: list[str], dry: bool) -> str:
    print("$", " ".join(cmd))
    if dry:
        return ""
    return subprocess.run(cmd, check=True, capture_output=True, text=True).stdout.strip()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True)
    ap.add_argument("--project", help="GitHub Projects нөмірі (міндетті емес)")
    ap.add_argument("--owner", help="Project иесі (user/org)")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    rows = list(csv.DictReader(open(CSV, encoding="utf-8")))
    labels = {"story": "1d76db"} | {f"sp:{r['sp']}": "c5def5" for r in rows} | {f"release:{r['release']}": "0e8a16" for r in rows} \
        | {f"moscow:{r['moscow']}": "fbca04" for r in rows} | {r["epic"].split()[0]: "5319e7" for r in rows}
    for name, color in labels.items():
        run(["gh", "label", "create", name, "--repo", args.repo, "--color", color, "--force"], args.dry_run)

    for r in rows:
        body = (f"**Тарихша:** {r['story']}\n\n**Қабылдау өлшемдері:**\n{r['acceptance']}\n\n"
                f"**Эпик:** {r['epic']} · **SP:** {r['sp']} · **MoSCoW:** {r['moscow']} · **Релиз:** {r['release']}\n\n"
                + (f"**Дәлел (тест):** `{r['evidence']}`\n" if r["evidence"] else ""))
        cmd = ["gh", "issue", "create", "--repo", args.repo, "--title", f"{r['id']}: {r['story'][:90]}", "--body", body,
               "--label", ",".join(["story", f"sp:{r['sp']}", f"release:{r['release']}", f"moscow:{r['moscow']}",
                                    r["epic"].split()[0]])]
        url = run(cmd, args.dry_run)
        if r["status"] == "Done" and url:
            run(["gh", "issue", "close", url, "--comment", "R1/R2 аясында орындалды"], args.dry_run)
        if args.project and url:
            run(["gh", "project", "item-add", args.project, "--owner", args.owner, "--url", url], args.dry_run)


if __name__ == "__main__":
    main()
