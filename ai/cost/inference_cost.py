"""ЗС 12: AI-функцияның пайдалану құнын қағаз жүзінде есептеу.

Токендер tiktoken (o200k_base) арқылы саналады; ол орнатылмаған болса — таңба санына негізделген
бағалау қолданылады (кириллица үшін ~2,5 таңба/токен) және бұл нәтижеде анық белгіленеді.

  pip install tiktoken && python ai/cost/inference_cost.py
"""

from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from ai.evals.run_eval import PROMPT  # noqa: E402

# --- Тарифтер (ресми беттерден, тексерілген күні көрсетілген) ---
PRICES = {
    "openai_gpt-4.1-mini": {"in_per_m": 0.40, "out_per_m": 1.60, "currency": "USD",
                            "source": "developers.openai.com/api/docs/models/gpt-4.1-mini", "checked": "2026-12-03"},
}
GPU_SERVER = {"name": "Hetzner GEX45 (RTX PRO 4000, 24 GB VRAM)", "monthly_eur": 214.0, "setup_eur": 209.0,
              "source": "hetzner.com/dedicated-rootserver (GEX45 беті)", "checked": "2026-12-03"}
USD_KZT, EUR_KZT = 480, 550  # ЖОРАМАЛ: дөңгелектенген бағам, nationalbank.kz бойынша жаңарту
EUR_USD = EUR_KZT / USD_KZT

# --- Жүктеме жорамалдары ---
BOOKINGS_PER_MONTH = 4200          # қаржы моделі: 500 × 40 % × 21
TRIAGE_SHARE = 0.35                # ЖОРАМАЛ: жазылушылардың 35 %-ы көмекшіні пайдаланады
OUTPUT_TOKENS = 5                  # бір сөз (мамандық атауы)


def count_tokens(text: str) -> tuple[int, str]:
    try:
        import tiktoken
        return len(tiktoken.get_encoding("o200k_base").encode(text)), "tiktoken o200k_base"
    except ImportError:
        return max(1, round(len(text) / 2.5)), "БАҒАЛАУ: len(text)/2.5 (tiktoken орнатылмаған)"


def main() -> None:
    rows = list(csv.DictReader(open(ROOT / "ai/evals/eval_set.csv", encoding="utf-8")))
    counts = [count_tokens(PROMPT.format(text=r["text"])) for r in rows]
    avg_in = sum(c[0] for c in counts) / len(counts)
    method = counts[0][1]
    requests = BOOKINGS_PER_MONTH * TRIAGE_SHARE
    result = {"token_method": method, "avg_input_tokens": round(avg_in, 1), "output_tokens": OUTPUT_TOKENS,
              "requests_per_month": requests, "scenarios": []}
    p = PRICES["openai_gpt-4.1-mini"]
    for mult in (1, 10, 100):
        req = requests * mult
        usd = req * (avg_in * p["in_per_m"] + OUTPUT_TOKENS * p["out_per_m"]) / 1e6
        result["scenarios"].append({"load": f"x{mult}", "requests": req, "api_usd_month": round(usd, 3),
                                    "api_kzt_month": round(usd * USD_KZT), "gpu_eur_month": GPU_SERVER["monthly_eur"],
                                    "gpu_kzt_month": round(GPU_SERVER["monthly_eur"] * EUR_KZT)})
    per_req_usd = (avg_in * p["in_per_m"] + OUTPUT_TOKENS * p["out_per_m"]) / 1e6
    result["break_even_requests_per_month"] = round(GPU_SERVER["monthly_eur"] * EUR_USD / per_req_usd)
    result["prices"] = PRICES
    result["gpu_server"] = GPU_SERVER
    out = ROOT / "ai/cost/inference_cost.json"
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
