"""PM-скрипттерінің логикасын тексеру (синтетикалық деректерде — нақты метрикалар емес)."""

import datetime as dt
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pm" / "flow"))
sys.path.insert(0, str(ROOT / "pm" / "dora"))

import dora_metrics  # noqa: E402
import flow_metrics  # noqa: E402


def test_flow_metrics_on_synthetic_board():
    items = flow_metrics.load_csv(ROOT / "tests" / "fixtures" / "board_export_synthetic.csv")
    m = flow_metrics.compute(items, dt.date(2027, 1, 14))
    assert m["done"] == 2
    assert m["cycle_time_avg_days"] == 5.0          # (3 + 7) / 2
    assert m["wip_now"] == 1 and m["work_item_age_days"]["X-3"] == 3
    assert m["per_sprint"]["S1"]["throughput"] == 2


def test_dora_levels():
    assert dora_metrics.level("freq", 8) == "Elite"
    assert dora_metrics.level("lead", 30) == "High"
    assert dora_metrics.level("cfr", 12) == "Medium"
    assert dora_metrics.level("mttr", None) == "деректер жоқ"


def test_dora_from_git_runs_on_this_repo():
    if subprocess.run(["git", "-C", str(ROOT), "rev-parse"], capture_output=True).returncode != 0:
        return
    branch = subprocess.run(["git", "-C", str(ROOT), "branch", "--show-current"], capture_output=True, text=True).stdout.strip()
    if not branch:
        return
    data = dora_metrics.from_git(branch)
    assert data["deploys"]
    m = dora_metrics.compute(data)
    assert m["deploys"] == len(data["deploys"])


def test_assistant_flags_invented_numbers():
    sys.path.insert(0, str(ROOT / "pm" / "assistant"))
    import status_report

    facts = {"commits_total": 9, "top_risks": ["R-03 (16) ..."]}
    assert status_report.verify_numbers("Коммиттер: 9, R-03 (16)", facts) == []
    assert status_report.verify_numbers("Коммиттер: 12, прогресс 80", facts) == ["12", "80"]


def test_assistant_blocks_personal_data():
    sys.path.insert(0, str(ROOT / "pm" / "assistant"))
    import status_report

    assert status_report.FORBIDDEN.search("пациент +7 777 123 45 67")
    assert status_report.FORBIDDEN.search("MEDQUEUE_ADMIN_PASSWORD=x")
    assert not status_report.FORBIDDEN.search("US-15 еске салғыш, R-03 (16)")
