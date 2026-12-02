"""ЗС 6: Монте-Карло notebook-ын құрастырып, орындап, нәтижелерімен сақтау.

Jupyter/nbformat-сыз жұмыс істейді: ұяшықтар ортақ namespace-те орындалады, stdout пен
matplotlib графиктері ұяшық шығысына жазылады. Notebook Colab/Jupyter-де қайта толық орындалады.

  python pm/montecarlo/build_notebook.py   → docs/06-estimation/montecarlo.ipynb (+ PNG, results.json)
"""

from __future__ import annotations

import base64
import contextlib
import io
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT_DIR = ROOT / "docs" / "06-estimation"

CELLS = [
    ("md", """# ЗС 6. Мерзімдердің ықтималдық болжамы (Монте-Карло) — MedQueue KZ

**Сұрақ:** R3 бэклогының қалған тарихшалары (US-15…US-22) қашан аяқталады?

**Әдіс:** апталық throughput-тың тарихи үлестірімінен 10 000 рет кездейсоқ таңдау (bootstrap) → бэклог біткенше апталар саны → P50/P70/P85/P95.

**Деректер (reference class):** командамыздың өз throughput тарихы әлі қысқа (2 инкремент), сондықтан ашық репозиторийдің нақты тарихы алынды — `fastapi/fastapi`, `main` бұтағындағы feature/bugfix/refactor/performance PR-лары (2025-06-01 — 2026-11-30, `git log` экспорты: `data/reference_throughput_fastapi.csv`). Команданың өз деректері жиналғанда (GitHub Issues → `closed_at`) 2-ұяшықтағы `SOURCE` ауыстырылады.

Орындау: Jupyter немесе Google Colab, Python 3.11+, `pandas numpy matplotlib`."""),
    ("code", """import pandas as pd, numpy as np, matplotlib.pyplot as plt, json, datetime as dt
from pathlib import Path

ROOT = Path.cwd()
while not (ROOT / 'data').exists() and ROOT != ROOT.parent:
    ROOT = ROOT.parent
SOURCE = ROOT / 'data' / 'reference_throughput_fastapi.csv'
df = pd.read_csv(SOURCE, parse_dates=['merged_date'])
print(f'Жазбалар: {len(df)}, кезең: {df.merged_date.min():%Y-%m-%d} — {df.merged_date.max():%Y-%m-%d}')
print(df.type.value_counts().to_string())"""),
    ("md", "## 1. Апталық throughput (нөлдік апталарды қоса)"),
    ("code", """weekly = (df.set_index('merged_date').resample('W-MON', label='left', closed='left').size())
weekly = weekly.loc[weekly.index >= '2025-06-02']
print('Апталар:', len(weekly), '| орташа:', round(weekly.mean(), 2), '| медиана:', weekly.median(),
      '| нөлдік апталар:', int((weekly == 0).sum()))
fig, ax = plt.subplots(figsize=(9, 3))
weekly.plot(kind='bar', ax=ax, color='#00897b', width=0.85)
ax.set_title('Апталық throughput (feature/bugfix/refactor/perf PR)'); ax.set_xlabel('')
ax.set_xticks(range(0, len(weekly), 8)); ax.set_xticklabels([d.strftime('%Y-%m') for d in weekly.index[::8]], rotation=0)
ax.spines[['top', 'right']].set_visible(False); plt.tight_layout(); plt.show()"""),
    ("md", """## 2. Бэклог және симуляция

Қалған тарихшалар `docs/04-requirements/backlog.csv`-тен алынады (`status != Done`). Бастау күні — 2027-01-11 (қысқы сессиядан кейінгі бірінші дүйсенбі)."""),
    ("code", """backlog = pd.read_csv(ROOT / 'docs' / '04-requirements' / 'backlog.csv')
remaining = backlog[backlog.status != 'Done']
N = len(remaining); SP = int(remaining.sp.sum())
START = dt.date(2027, 1, 11)
print(f'Қалған тарихшалар: N = {N} ({SP} SP):', ', '.join(remaining.id))

rng = np.random.default_rng(42)
samples = weekly.values
RUNS = 10_000

def weeks_to_finish(n_items):
    done, weeks = 0, 0
    while done < n_items:
        done += rng.choice(samples)
        weeks += 1
    return weeks

sim = np.array([weeks_to_finish(N) for _ in range(RUNS)])
pct = {p: int(np.percentile(sim, p)) for p in (50, 70, 85, 95)}
dates = {p: START + dt.timedelta(weeks=w) for p, w in pct.items()}
for p in pct:
    print(f'P{p}: {pct[p]} апта → {dates[p]:%Y-%m-%d} дейін')"""),
    ("code", """fig, axes = plt.subplots(1, 2, figsize=(11, 3.6))
vals, counts = np.unique(sim, return_counts=True)
axes[0].bar(vals, counts / RUNS * 100, color='#00897b')
axes[0].set_title(f'Аяқталу уақытының таралуы ({RUNS:,} жүгіру)'.replace(',', ' '))
axes[0].set_xlabel('апталар'); axes[0].set_ylabel('% жүгірулер')
for p, c in zip((50, 85), ('#3949ab', '#e53935')):
    axes[0].axvline(pct[p], color=c, ls='--', lw=1.2, label=f'P{p} = {pct[p]} апта')
axes[0].legend(frameon=False)
cum = np.cumsum(counts) / RUNS * 100
axes[1].step(vals, cum, where='post', color='#3949ab')
for p in (50, 70, 85, 95):
    axes[1].scatter(pct[p], p, color='#e53935', zorder=3); axes[1].annotate(f'P{p}', (pct[p], p), xytext=(4, -10), textcoords='offset points')
axes[1].set_title('Кумулятивтік ықтималдық'); axes[1].set_xlabel('апталар'); axes[1].set_ylabel('%')
for ax in axes: ax.spines[['top', 'right']].set_visible(False)
plt.tight_layout(); plt.savefig(ROOT / 'docs' / '06-estimation' / 'montecarlo.png', dpi=130); plt.show()"""),
    ("md", """## 3. Детерминистік бағалаумен салыстыру

Команданың «story points + велосити» бағалауы: R1–R2-де 44 SP орындалды (CR-01 аккаунттарын қоса). Егер бұл ~10 жұмыс аптасына созылды десек (жорамал), велосити ≈ 4,4 SP/апта."""),
    ("code", """velocity = 44 / 10   # ЖОРАМАЛ: R1–R2 ұзақтығы ~10 апта
det_weeks = SP / velocity
print(f'Детерминистік бағалау: {SP} SP / {velocity:.1f} SP/апта = {det_weeks:.1f} апта → {START + dt.timedelta(weeks=round(det_weeks)):%Y-%m-%d}')
print(f'Монте-Карло P50 = {pct[50]} апта, P85 = {pct[85]} апта')
prob_det = (sim <= round(det_weeks)).mean() * 100
print(f'Детерминистік мерзімде аяқталу ықтималдығы (reference class бойынша): {prob_det:.0f} %')"""),
    ("md", """## 4. Сезімталдық: команда reference class-тан баяу болса

Студенттік команданың throughput-ы ашық жобаның мейнтейнерлерінен төмен болуы мүмкін. Throughput-ты 0,5 және 0,75 есе масштабтап тексереміз."""),
    ("code", """sens = {}
for k in (1.0, 0.75, 0.5):
    def wtf(n):
        done, w = 0.0, 0
        while done < n:
            done += rng.choice(samples) * k; w += 1
        return w
    s = np.array([wtf(N) for _ in range(RUNS)])
    sens[k] = {p: int(np.percentile(s, p)) for p in (50, 85)}
    print(f'throughput × {k}: P50 = {sens[k][50]} апта, P85 = {sens[k][85]} апта → {START + dt.timedelta(weeks=sens[k][85]):%Y-%m-%d}')

results = {'N': N, 'SP': SP, 'start': str(START), 'runs': RUNS, 'weeks': pct, 'dates': {p: str(d) for p, d in dates.items()},
           'deterministic_weeks': round(det_weeks, 1), 'prob_deterministic_pct': round(prob_det),
           'weekly_mean': round(float(weekly.mean()), 2), 'weekly_weeks': int(len(weekly)),
           'sensitivity': {str(k): v for k, v in sens.items()}, 'seed': 42, 'source': str(SOURCE.relative_to(ROOT))}
(ROOT / 'docs' / '06-estimation' / 'montecarlo_results.json').write_text(json.dumps(results, ensure_ascii=False, indent=2))
print(json.dumps(results, ensure_ascii=False, indent=1))"""),
    ("md", """## 5. Тұжырым (ықтималдық терминдерімен)

Сандар жоғарыдағы шығыстан және `montecarlo_results.json`-нан (seed = 42, қайталанады).

- Reference class бойынша 8 тарихша 50 % ықтималдықпен **6 аптада**, 85 % ықтималдықпен **10 аптада** (2027-03-22 дейін) бітеді.
- Детерминистік бағалау (7,3 апта) бұл деректерде шамамен P70-ке тең (69 % ықтималдық) — уәде ретінде жеткіліксіз. Бірақ reference class-тың апталық throughput-ы (2,28 тарихша) біздің велоситиден (~1,8 тарихша/апта) жоғары, сондықтан сезімталдық талдауы маңызды.
- Сезімталдық: throughput 0,5 есе болса, P85 = 16 апта (2027-05-03). Сондықтан тапсырыс берушіге **«85 % ықтималдықпен наурыз–мамыр аралығы, нақтылау — 4 аптадан кейін өз деректеріміз бойынша»** деп жеткіземіз.
- Команданың өз throughput деректері 4–6 апта жиналғанда болжам қайта есептеледі (қайта қарау күні — 2027-02-08)."""),
]


def run_cells() -> list[dict]:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    os.chdir(ROOT)
    ns: dict = {}
    nb_cells = []
    exec_count = 0

    def fake_show(*_a, **_k):
        buf = io.BytesIO()
        plt.gcf().savefig(buf, format="png", dpi=100, bbox_inches="tight")
        plt.close("all")
        images.append(base64.b64encode(buf.getvalue()).decode())

    plt.show = fake_show
    for kind, src in CELLS:
        lines = [line + "\n" for line in src.split("\n")]
        lines[-1] = lines[-1].rstrip("\n")
        if kind == "md":
            nb_cells.append({"cell_type": "markdown", "metadata": {}, "source": lines})
            continue
        exec_count += 1
        images: list[str] = []
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            exec(compile(src, f"cell{exec_count}", "exec"), ns)
        outputs = []
        if out.getvalue():
            outputs.append({"output_type": "stream", "name": "stdout", "text": out.getvalue().splitlines(keepends=True)})
        for img in images:
            outputs.append({"output_type": "display_data", "metadata": {}, "data": {"image/png": img, "text/plain": ["<Figure>"]}})
        nb_cells.append({"cell_type": "code", "execution_count": exec_count, "metadata": {}, "outputs": outputs, "source": lines})
    return nb_cells


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    nb = {"cells": run_cells(), "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
                                              "language_info": {"name": "python", "version": "3.12"}},
          "nbformat": 4, "nbformat_minor": 5}
    (OUT_DIR / "montecarlo.ipynb").write_text(json.dumps(nb, ensure_ascii=False, indent=1), encoding="utf-8")
    print("OK:", OUT_DIR / "montecarlo.ipynb")


if __name__ == "__main__":
    main()
