# Тестілеу нәтижелері (2026-12-03)

Барлық сандар осы күнгі нақты іске қосулардан алынған.

| Тексеріс | Команда | Нәтиже |
|---|---|---|
| Unit + integration | `pytest` | **57 passed** (2026-12-03, аккаунттар қосылғаннан кейін) |
| E2E | `pytest -m e2e tests/e2e` | **3 passed** |
| Линтер | `ruff check .` | All checks passed |
| AI eval (негізгі, v2) | `python ai/evals/run_eval.py` | accuracy 100 % (42/42), шұғыл recall 100 % — [нәтиже](../../ai/evals/results/rules_v2.md) |
| AI eval (holdout, v1 → v2) | `--set holdout_set.csv` | 58,3 % → 100 %; шұғыл recall 50 % → 100 % ([v1](../../ai/evals/results/rules_v1_holdout.md)) |
| Жүктеме: 200 пайдаланушы, ойлану 1,25–3,75 с | `python load/quick_load.py --users 200 --think 2.5 --requests 4000` | 76,8 RPS, **p95 = 3,6 мс**, қате 0 % — [json](../../load/out/users_200_think_2_5s.json) |
| Стресс: 200 параллель сұраныс, ойланусыз | `python load/quick_load.py --users 200 --requests 3000` | 558,6 RPS, **p95 = 1 025,6 мс**, p50 = 195 мс, қате 0 % — [json](../../load/out/stress_200_no_think.json) |

## Талдау
- **NFR-01 орындалды** нақты пайдаланушы моделінде (ойлану уақытымен): p95 = 3,6 мс ≪ 800 мс.
- **Стресс-режимде** (бір мезгілде 200 сұраныс үздіксіз) p95 = 1,03 с — 800 мс шегінен асады, бірақ қате жоқ. Бұл ~560 RPS жүктеме, емхананың нақты шыңынан (бағалау: < 5 RPS) екі ретке жоғары. Тар жер — бір процестегі Python (GIL) + SQLite. Тәуекел R-18 ретінде тіркелген; prod-та gunicorn + PostgreSQL-ге көшкенде қайта өлшенеді.
- **Шектеу:** өлшем әзірлеушінің машинасында werkzeug көп ағынды серверінде жүргізілді, gunicorn/Render-де емес. Стейджингте Locust-пен қайталау қажет: `locust -f load/locustfile.py --users 200 --spawn-rate 20 --run-time 3m --headless`.
- **AI v2 нәтижесі оптимистік** — ережелер осы жиынтықтардағы қателер бойынша түзетілді (ADR-005, US-22).
