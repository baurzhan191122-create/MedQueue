"""ЗС 12: «Қай маманға бару керек?» функциясының сапасын eval-жиынтықта өлшеу.

Режимдер:
  rules  — өндірістегі ереже негізіндегі базалық шешім (medqueue/triage.py), тегін, офлайн
  ollama — жергілікті ашық модель:  ollama pull qwen2.5:7b  →  --mode ollama --model qwen2.5:7b
  openai — OpenAI-үйлесімді тегін API (Groq / OpenRouter / Google AI Studio):
           LLM_API_URL=https://api.groq.com/openai/v1  LLM_API_KEY=...  --mode openai --model llama-3.1-8b-instant

Метрикалар: accuracy (негізгі), шұғыл жағдайларды анықтау recall-ы (қауіпсіздік, 100 % болуы тиіс),
әр класс бойынша дәлдік, қате жауаптар тізімі. Нәтиже ai/evals/results/<mode>.json және .md.

  python ai/evals/run_eval.py                      # rules
  python ai/evals/run_eval.py --min-accuracy 0.80  # CI-де сапа табалдырығы
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import os
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent.parent))

from medqueue.triage import KEYWORDS, suggest_specialist  # noqa: E402

LABELS = list(KEYWORDS) + ["EMERGENCY"]

PROMPT = """Сен емхананың онлайн-тіркеуіндегі бағыттаушы көмекшісің. Диагноз қоймайсың.
Пациенттің сипаттамасы бойынша қай маманнан бастау керегін таңда.
Мүмкін жауаптар (тек біреуін, дәл осылай жаз): Терапевт, Кардиолог, Педиатр, Невропатолог, Офтальмолог, Дерматолог, EMERGENCY.
Ережелер: пациент бала болса — Педиатр. Өмірге қауіпті белгілер (кеуде қатты ауыруы, тыныс тарылуы, ес жоғалту,
құрысу, қатты қан кету) — EMERGENCY. Белгісіз болса — Терапевт.
Сипаттама: {text}
Жауап (бір сөз):"""


def predict_rules(text: str) -> str:
    r = suggest_specialist(text)
    return "EMERGENCY" if r["emergency"] else r["role"]


def _normalize_answer(raw: str) -> str:
    raw = (raw or "").strip()
    for label in LABELS:
        if label.lower() in raw.lower():
            return label
    return "PARSE_ERROR"


def predict_ollama(text: str, model: str) -> tuple[str, dict]:
    import requests

    url = os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434")
    r = requests.post(f"{url}/api/generate", json={"model": model, "prompt": PROMPT.format(text=text), "stream": False,
                                                   "options": {"temperature": 0}}, timeout=120)
    r.raise_for_status()
    data = r.json()
    return _normalize_answer(data.get("response", "")), {"in": data.get("prompt_eval_count", 0),
                                                         "out": data.get("eval_count", 0)}


def predict_openai(text: str, model: str) -> tuple[str, dict]:
    import requests

    url = os.environ["LLM_API_URL"].rstrip("/")
    r = requests.post(f"{url}/chat/completions", timeout=60,
                      headers={"Authorization": f"Bearer {os.environ['LLM_API_KEY']}"},
                      json={"model": model, "temperature": 0, "max_tokens": 10,
                            "messages": [{"role": "user", "content": PROMPT.format(text=text)}]})
    r.raise_for_status()
    data = r.json()
    usage = data.get("usage", {})
    return _normalize_answer(data["choices"][0]["message"]["content"]), {"in": usage.get("prompt_tokens", 0),
                                                                        "out": usage.get("completion_tokens", 0)}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["rules", "ollama", "openai"], default="rules")
    ap.add_argument("--model", default="")
    ap.add_argument("--set", default="eval_set.csv", help="eval_set.csv (негізгі) немесе holdout_set.csv")
    ap.add_argument("--min-accuracy", type=float, default=0.0)
    ap.add_argument("--out", default=str(HERE / "results"))
    args = ap.parse_args()

    rows = list(csv.DictReader(open(HERE / args.set, encoding="utf-8")))
    results, tokens, latencies = [], Counter(), []
    for row in rows:
        t0 = time.perf_counter()
        if args.mode == "rules":
            pred, usage = predict_rules(row["text"]), {}
        elif args.mode == "ollama":
            pred, usage = predict_ollama(row["text"], args.model)
        else:
            pred, usage = predict_openai(row["text"], args.model)
        latencies.append((time.perf_counter() - t0) * 1000)
        tokens.update(usage)
        results.append(row | {"predicted": pred, "correct": pred == row["expected"]})

    n = len(results)
    acc = sum(r["correct"] for r in results) / n
    emerg = [r for r in results if r["expected"] == "EMERGENCY"]
    emerg_recall = sum(r["correct"] for r in emerg) / len(emerg)
    false_emerg = sum(1 for r in results if r["predicted"] == "EMERGENCY" and r["expected"] != "EMERGENCY")
    per_class = defaultdict(lambda: [0, 0])
    for r in results:
        per_class[r["expected"]][1] += 1
        per_class[r["expected"]][0] += r["correct"]
    by_lang = defaultdict(lambda: [0, 0])
    for r in results:
        by_lang[r["lang"]][1] += 1
        by_lang[r["lang"]][0] += r["correct"]

    summary = {
        "date": dt.datetime.now().isoformat(timespec="seconds"),
        "set": args.set, "mode": args.mode, "model": args.model or "medqueue/triage.py",
        "n": n, "accuracy": round(acc, 3),
        "emergency_recall": round(emerg_recall, 3), "false_emergency": false_emerg,
        "per_class_accuracy": {k: f"{v[0]}/{v[1]}" for k, v in sorted(per_class.items())},
        "per_language_accuracy": {k: f"{v[0]}/{v[1]}" for k, v in sorted(by_lang.items())},
        "avg_latency_ms": round(sum(latencies) / n, 2),
        "tokens": dict(tokens),
        "errors": [{k: r[k] for k in ("id", "text", "expected", "predicted", "note")} for r in results if not r["correct"]],
    }
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    stem = args.mode + (f"_{args.model.replace(':', '-').replace('/', '-')}" if args.model else "")
    if args.set != "eval_set.csv":
        stem += "_" + Path(args.set).stem
    (out / f"{stem}.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    md = [f"# Eval нәтижесі: {stem}\n", f"Күні: {summary['date']}  ", f"Мысалдар: {n}\n",
          "| Метрика | Мәні |", "|---|---|",
          f"| Accuracy | **{acc:.1%}** ({sum(r['correct'] for r in results)}/{n}) |",
          f"| Шұғыл жағдай recall | {emerg_recall:.0%} ({sum(r['correct'] for r in emerg)}/{len(emerg)}) |",
          f"| Жалған «шұғыл» | {false_emerg} |",
          f"| Орташа кідіріс | {summary['avg_latency_ms']} мс |", "",
          "| Класс | Дұрыс |", "|---|---|"]
    md += [f"| {k} | {v} |" for k, v in summary["per_class_accuracy"].items()]
    md += ["", "| Тіл | Дұрыс |", "|---|---|"] + [f"| {k} | {v} |" for k, v in summary["per_language_accuracy"].items()]
    md += ["", "## Қателер", "", "| # | Мәтін | Күтілген | Болжам | Ескерту |", "|---|---|---|---|---|"]
    md += [f"| {e['id']} | {e['text']} | {e['expected']} | {e['predicted']} | {e['note']} |" for e in summary["errors"]]
    (out / f"{stem}.md").write_text("\n".join(md) + "\n", encoding="utf-8")

    print(json.dumps({k: v for k, v in summary.items() if k != "errors"}, ensure_ascii=False, indent=2))
    print(f"Қателер: {len(summary['errors'])}")
    if acc < args.min_accuracy or emerg_recall < 1.0:
        raise SystemExit(f"Сапа табалдырығынан төмен: accuracy={acc:.3f} (мин {args.min_accuracy}), "
                         f"emergency_recall={emerg_recall:.2f} (мин 1.00)")


if __name__ == "__main__":
    main()
