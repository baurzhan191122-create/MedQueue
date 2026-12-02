# MedQueue KZ — PM артефакттарының портфолиосы

«IT-жобаларды басқару» пәні (2026/2027), 15 апталық тұтас жоба. Жоба менеджері: **Тоганасов Бауыржан, ИС 45**.
Белгілер: ✅ дайын (нақты деректермен) · 🧩 құрылым/үлгі дайын, команда нақты іс-шарадан кейін толтырады.

| # | Портфолио талабы | Артефакттар | ЗС | Мәртебе |
|---|---|---|---|---|
| 1 | Жоба жарғысы және TCO/ROI моделі бар бизнес-кейс | [charter.md](03-business-case/charter.md) · [business-case.md](03-business-case/business-case.md) · [MedQueue_finance_model.xlsx](03-business-case/MedQueue_finance_model.xlsx) | 3 | ✅ |
| 2 | ADR-журнал (≥ 3 шешім) | [delivery-model.md](02-delivery-model/delivery-model.md) · [ADR-001…007](02-delivery-model/adr/) | 2 | ✅ 7 шешім |
| 3 | Мүдделі тараптар матрицасы және коммуникациялар жоспары | [stakeholders.md](04-requirements/stakeholders.md) | 4 | ✅ |
| 4 | Story map, бэклог, NFR спецификациясы | [story-map.md](04-requirements/story-map.md) · [backlog.md](04-requirements/backlog.md) (26 тарихша) · [nfr.md](04-requirements/nfr.md) (18 талап) · [interviews.md](04-requirements/interviews.md) | 4 | ✅ / 🧩 сұхбаттар |
| 5 | WBS, релиздер жоспары, тәуелділіктер картасы, RACI | [wbs.md](05-planning/wbs.md) · [release-plan.md](05-planning/release-plan.md) · [dependencies.md](05-planning/dependencies.md) · [raci.md](05-planning/raci.md) · [capacity.md](05-planning/capacity.md) | 5 | ✅ |
| 6 | Мерзімдердің ықтималдық бағалауы (Монте-Карло, notebook) | [montecarlo.ipynb](06-estimation/montecarlo.ipynb) · [forecast.md](06-estimation/forecast.md) · [planning-poker.md](06-estimation/planning-poker.md) | 6 | ✅ / 🧩 покер |
| 7 | RAID-журнал, қатерлер моделі, сәйкестік чек-парағы | [raid.md](07-risks/raid.md) (21 тәуекел) · [threat-model.md](07-risks/threat-model.md) · [compliance-checklist.md](07-risks/compliance-checklist.md) | 7 | ✅ |
| 8 | SoW, SLA/SLO, бюджет және юнит-экономика | [sow.md](08-contract-budget/sow.md) · [sla-slo.md](08-contract-budget/sla-slo.md) · [budget.md](08-contract-budget/budget.md) | 8 | ✅ |
| 9 | 2 спринт бойынша ағын метрикалары, ретро хаттамалары | [board-setup.md](09-sprints/board-setup.md) · [sprint-report.md](09-sprints/sprint-report.md) · `pm/flow/flow_metrics.py` | 9 | 🧩 спринттерден кейін |
| 10 | CI/CD-құбыржол және DORA дашборды | [ci.yml](../.github/workflows/ci.yml) · [pipeline.md](10-cicd-dora/pipeline.md) · [DORA есебі](10-cicd-dora/dora/dora.md) · [release-plan.md](10-cicd-dora/release-plan.md) · [branch-protection.md](10-cicd-dora/branch-protection.md) | 10 | ✅ (push-тан кейін Actions-та іске қосылады) |
| 11 | Тестілеу жоспары, UAT хаттамасы, postmortem, runbook | [test-strategy.md](11-quality/test-strategy.md) · [test-report.md](11-quality/test-report.md) · [uat.md](11-quality/uat.md) · [postmortem-INC-002.md](11-quality/postmortem-INC-002.md) · [runbook.md](11-quality/runbook.md) | 11 | ✅ / 🧩 UAT өткізу |
| 12 | AI-функция карточкасы, eval-жиынтық, инференс құны | [ai-feature-card.md](12-ai-feature/ai-feature-card.md) · [eval_set.csv](../ai/evals/eval_set.csv) · [нәтижелер](../ai/evals/results/) · [inference_cost.json](../ai/cost/inference_cost.json) · ADR-005 | 12 | ✅ (LLM жүгіртілмеген) |
| 13 | PM-процесті автоматтандыру + тексеру журналы | [design.md](13-pm-assistant/design.md) · [guide.md](13-pm-assistant/guide.md) · [verification-log.md](13-pm-assistant/verification-log.md) · `pm/assistant/status_report.py` | 13 | ✅ / 🧩 LLM іске қосулары |
| 14 | WSJF кестесі, басшы дашборды, статус-есеп | [wsjf.md](14-portfolio-status/wsjf.md) · [dashboard](14-portfolio-status/dashboard/index.html) · [status-report.md](14-portfolio-status/status-report.md) · [sponsor-options.md](14-portfolio-status/sponsor-options.md) · [change-management.md](14-portfolio-status/change-management.md) | 14 | ✅ / 🧩 рөлдік ойын |
| 15 | Алынған сабақтар және қорғау презентациясы | [defense-outline.md](15-closing/defense-outline.md) · [lessons-learned.md](15-closing/lessons-learned.md) · [resume-bullets.md](15-closing/resume-bullets.md) | 15 | ✅ / 🧩 ретро |

Қосымша: [ЗС 1 — жоба карточкасы, құзыреттер картасы, сәтсіз жоба кейсі](01-start/) · [AI пайдалануды ашып көрсету](AI_USAGE.md)

## Артефакттарды қайта құрастыру
```bash
python pm/finance/build_finance_model.py          # қаржы моделі (.xlsx, формулалармен)
python pm/montecarlo/build_notebook.py            # Монте-Карло notebook + графиктер
python ai/evals/run_eval.py                       # AI eval
python ai/cost/inference_cost.py                  # инференс құны
python pm/dora/dora_metrics.py --out docs/10-cicd-dora/dora
python pm/dashboard/build_dashboard.py            # басшы дашборды
python pm/assistant/status_report.py --local      # апталық статус нобайы
```
