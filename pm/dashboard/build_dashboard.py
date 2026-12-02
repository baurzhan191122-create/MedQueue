"""ЗС 14: басшылыққа арналған жоба дашборды (бір HTML файл, графиктер ішіне енгізілген).

Деректер репозиторийдегі нақты файлдардан алынады:
  backlog.csv (белестер бойынша ілгерілеу) · raid.csv (топ-тәуекелдер) · dependencies.md (тәуелділіктер)
  docs/10-cicd-dora/dora/metrics.json (DORA) · docs/06-estimation/montecarlo_results.json (болжам)
  MedQueue_finance_model.xlsx (бюджет жоспары) · docs/09-sprints/out/flow_metrics.json (бар болса — ағын)

  python pm/dashboard/build_dashboard.py  →  docs/14-portfolio-status/dashboard/index.html
GitHub Pages арқылы жариялауға болады (Settings → Pages → /docs).
"""

from __future__ import annotations

import base64
import csv
import datetime as dt
import html
import io
import json
import re
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
DOCS = ROOT / "docs"
OUT = DOCS / "14-portfolio-status" / "dashboard" / "index.html"
TEAL, INDIGO, RED, GREY, AMBER = "#00897b", "#3949ab", "#e53935", "#b0bec5", "#f9a825"


def fig_to_img(fig) -> str:
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=120, bbox_inches="tight")
    plt.close(fig)
    return f'<img alt="" src="data:image/png;base64,{base64.b64encode(buf.getvalue()).decode()}">'


def style(ax):
    ax.spines[["top", "right"]].set_visible(False)


def load_json(path: Path) -> dict | None:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def main() -> None:
    backlog = list(csv.DictReader(open(DOCS / "04-requirements/backlog.csv", encoding="utf-8")))
    raid = list(csv.DictReader(open(DOCS / "07-risks/raid.csv", encoding="utf-8")))
    mc = load_json(DOCS / "06-estimation/montecarlo_results.json")
    dora = load_json(DOCS / "10-cicd-dora/dora/metrics.json")
    flow = load_json(DOCS / "09-sprints/out/flow_metrics.json")

    # --- белестер бойынша ілгерілеу ---
    releases = sorted({b["release"] for b in backlog})
    done_sp = [sum(int(b["sp"]) for b in backlog if b["release"] == r and b["status"] == "Done") for r in releases]
    all_sp = [sum(int(b["sp"]) for b in backlog if b["release"] == r) for r in releases]
    fig, ax = plt.subplots(figsize=(5, 2.6))
    ax.barh(releases, all_sp, color=GREY, label="жоспар, SP")
    ax.barh(releases, done_sp, color=TEAL, label="орындалды, SP")
    for i, (d, a) in enumerate(zip(done_sp, all_sp, strict=True)):
        ax.text(a + 0.3, i, f"{d}/{a} SP · {round(d / a * 100)} %", va="center", fontsize=9)
    ax.invert_yaxis()
    ax.set_xlim(0, max(all_sp) * 1.45)
    ax.legend(frameon=False, fontsize=8, loc="upper center", bbox_to_anchor=(0.5, -0.12), ncol=2)
    ax.set_title("Story points: жоспар / орындалды", fontsize=10)
    style(ax)
    progress_img = fig_to_img(fig)

    # --- бюджет: жоспар (12 ай) ---
    budget_img, budget_note = "", ""
    try:
        from openpyxl import load_workbook

        ws = load_workbook(DOCS / "03-business-case/MedQueue_finance_model.xlsx", data_only=True)["Бюджет_12ай"]
        total_row = next(r for r in ws.iter_rows(values_only=True) if r[0] == "БЮДЖЕТ БАРЛЫҒЫ")
        plan = [v or 0 for v in total_row[1:13]]
        cum, s = [], 0
        for v in plan:
            s += v
            cum.append(s / 1e6)
        fig, ax = plt.subplots(figsize=(5, 2.6))
        ax.plot(range(1, 13), cum, marker="o", color=INDIGO, label="жоспар (жинақталған)")
        ax.plot([1], [0], marker="s", color=RED, label="факт: 0 ₸ (курс — тегін стек)")
        ax.set_xticks(range(1, 13))
        ax.set_ylabel("млн ₸")
        ax.set_title(f"Пилот бюджеті: {s:,.0f} ₸ (резервтермен)".replace(",", " "), fontsize=10)
        ax.legend(frameon=False, fontsize=8)
        style(ax)
        budget_img = fig_to_img(fig)
        budget_note = "Пилот бюджеті әлі басталмаған (2027-01-11). Курс аясындағы нақты шығыс — 0 ₸: тек тегін және ашық құралдар."
    except Exception as exc:  # дашборд бюджетсіз де құрастырылады
        budget_note = f"Бюджет файлы оқылмады: {exc}"

    # --- DORA ---
    dora_html = "<p class='muted'>DORA деректері жоқ: <code>python pm/dora/dora_metrics.py --out docs/10-cicd-dora/dora</code></p>"
    if dora:
        lv = dora["levels"]
        dora_html = f"""<div class="kpis">
          <div><b>{dora['deploy_frequency_per_week']}</b><span>деплой / апта · {lv['deploy_frequency']}</span></div>
          <div><b>{dora['lead_time_median_hours']} сағ</b><span>lead time (медиана) · {lv['lead_time']}</span></div>
          <div><b>{dora['change_failure_rate_pct']} %</b><span>change failure rate · {lv['change_failure_rate']}</span></div>
          <div><b>{'—' if dora['time_to_restore_median_hours'] is None else str(dora['time_to_restore_median_hours']) + ' сағ'}</b>
               <span>time to restore · {lv['time_to_restore']}</span></div></div>
          <p class="muted">Дереккөз: {html.escape(dora['source'])} · {dora['period']} · деплойлар: {dora['deploys']}</p>"""

    # --- ағын ---
    flow_html = ("<p class='muted'>Ағын метрикалары 1-спринттен кейін пайда болады "
                 "(<code>pm/flow/flow_metrics.py --from-github … --out docs/09-sprints/out</code>).</p>")
    if flow:
        flow_html = (f"<div class='kpis'><div><b>{flow['done']}</b><span>орындалды</span></div>"
                     f"<div><b>{flow['cycle_time_avg_days']} / {flow['cycle_time_p85_days']}</b><span>cycle time, орт. / p85 (күн)</span></div>"
                     f"<div><b>{flow['wip_now']}</b><span>WIP қазір</span></div></div>")

    # --- болжам ---
    mc_html = ""
    if mc:
        mc_html = (f"<p>R3: {mc['N']} тарихша ({mc['SP']} SP), бастау {mc['start']}.<br>"
                   f"<b>50 %</b> — {mc['dates']['50']} · <b>85 %</b> — {mc['dates']['85']} · 95 % — {mc['dates']['95']}<br>"
                   f"<span class='muted'>Throughput 0,5× болса, P85 = {mc['sensitivity']['0.5']['85']} апта.</span></p>")

    # --- тәуекелдер ---
    open_risks = sorted([r for r in raid if r["status"] == "Ашық"], key=lambda r: -int(r["score"]))[:5]
    risk_rows = "".join(
        f"<tr><td>{r['id']}</td><td>{html.escape(r['risk'])}</td><td class='{'red' if int(r['score']) >= 15 else 'amber'}'>"
        f"{r['score']}</td><td>{html.escape(r['owner'])}</td><td>{html.escape(r['trigger'])}</td></tr>" for r in open_risks)

    # --- тәуелділіктер ---
    dep_md = (DOCS / "05-planning/dependencies.md").read_text(encoding="utf-8")
    deps = [line.split("|")[1:-1] for line in dep_md.splitlines() if re.match(r"^\| D-\d\d", line)]
    dep_rows = "".join(f"<tr><td>{d[0].strip()}</td><td>{html.escape(d[1].strip())}</td><td>{html.escape(d[5].strip())}</td>"
                       f"<td>{html.escape(d[6].strip())}</td></tr>" for d in deps)

    done = sum(1 for b in backlog if b["status"] == "Done")
    today = dt.date.today().isoformat()
    page = f"""<!doctype html>
<html lang="kk"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>MedQueue KZ — жоба дашборды</title>
<style>
:root{{--ink:#172b3c;--muted:#6b7c87;--line:#e3eaec;--bg:#f6f9fa}}
body{{margin:0;font-family:system-ui,-apple-system,"Segoe UI",sans-serif;color:var(--ink);background:var(--bg)}}
header{{background:#fff;border-bottom:1px solid var(--line);padding:18px 24px}}
h1{{margin:0;font-size:22px}} h2{{font-size:15px;margin:0 0 10px}}
main{{display:grid;grid-template-columns:repeat(auto-fit,minmax(340px,1fr));gap:16px;padding:16px 24px 40px}}
section{{background:#fff;border:1px solid var(--line);border-radius:14px;padding:16px;min-width:0}}
section.wide{{grid-column:1/-1}}
img{{max-width:100%;height:auto}} .muted{{color:var(--muted);font-size:12px}}
.kpis{{display:grid;grid-template-columns:repeat(auto-fit,minmax(130px,1fr));gap:10px}}
.kpis div{{border:1px solid var(--line);border-radius:10px;padding:10px}} .kpis b{{display:block;font-size:20px}}
.kpis span{{font-size:11px;color:var(--muted)}}
table{{width:100%;border-collapse:collapse;font-size:12px}} td,th{{text-align:left;padding:7px 6px;border-top:1px solid var(--line);vertical-align:top}}
th{{color:var(--muted);font-weight:600;border-top:0}} .red{{color:#c62828;font-weight:700}} .amber{{color:#b26a00;font-weight:700}}
.light span{{display:inline-block;padding:3px 9px;border-radius:12px;font-size:12px;font-weight:700;margin-right:6px}}
.g{{background:#e0f2f1;color:#00695c}} .y{{background:#fff8e1;color:#8d6e00}}
@media(max-width:600px){{main{{padding:12px}} header{{padding:14px 16px}}}}
</style></head><body>
<header><h1>MedQueue KZ — жоба дашборды</h1>
<div class="muted">Жаңартылды: {today} · Деректер репозиторийден автоматты жиналды (pm/dashboard/build_dashboard.py)</div></header>
<main>
<section><h2>Жалпы мәртебе</h2>
<div class="light"><span class="g">Скоуп R2 ✓</span><span class="g">Сапа: CI тестілері</span><span class="y">Тәуекел резерві &lt; EMV</span></div>
<p>Тарихшалар: <b>{done} / {len(backlog)}</b> орындалды. R1 және R2 белестері жабылды, R3 — пилотқа дайындық.</p>{mc_html}</section>
<section><h2>Белестер бойынша ілгерілеу</h2>{progress_img}</section>
<section><h2>Бюджет: жоспар және факт</h2>{budget_img}<p class="muted">{budget_note}</p></section>
<section><h2>DORA метрикалары</h2>{dora_html}</section>
<section><h2>Ағын метрикалары</h2>{flow_html}</section>
<section class="wide"><h2>Топ-5 ашық тәуекел</h2><table><tr><th>ID</th><th>Тәуекел</th><th>Балл</th><th>Иесі</th><th>Триггер</th></tr>{risk_rows}</table></section>
<section class="wide"><h2>Тәуелділіктер</h2><table><tr><th>ID</th><th>Тәуелділік</th><th>Күтілетін күн</th><th>Мәртебе</th></tr>{dep_rows}</table></section>
</main></body></html>"""
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(page, encoding="utf-8")
    print("OK:", OUT)


if __name__ == "__main__":
    main()
