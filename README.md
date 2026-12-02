# MedQueue KZ — дәрігерге онлайн жазылу және электрондық кезек

[![CI/CD](https://github.com/baurzhan191122-create/MedQueue/actions/workflows/ci.yml/badge.svg)](https://github.com/baurzhan191122-create/MedQueue/actions/workflows/ci.yml)

«IT-жобаларды басқару» пәнінің курстық (тұтас) жобасы · Л.Н. Гумилев атындағы ЕҰУ, Ақпараттық жүйелер кафедрасы · **Тоганасов Бауыржан, ИС 45**

Flask + SQLite + HTML/CSS/JS, қазақ тілінде. Барлық PM-артефакттар (ЗС 1–15) — **[docs/README.md](docs/README.md)**.

> ⚠ Оқу-демонстрациялық жоба. Дәрігерлер мен емханалар ойдан шығарылған; демо-стендке нақты дербес деректерді енгізбеңіз.

## Мүмкіндіктер

**Пациент үшін**
- **Тіркелу және кіру** (ұялы телефон + құпиясөз), жеке кабинет: алдағы қабылдаулар, тарих, бас тарту, аккаунтты жою
- Дәрігерлерді мамандық бойынша сүзу (6 мамандық)
- Дәрігердің кестесі бойынша **тек бос уақыттар** (30 мин слоттар, түскі үзіліс, демалыс күндері), 30 күн алға
- Жазылу → **талон коды** (`MQ-7KD2QX`) + **кезек нөмірі** (`Т-03`); бір слотқа қос жазылу мүмкін емес (DB деңгейінде)
- **«Қай маманға бару керек?»** көмекшісі (kk/ru): белгілер бойынша маман ұсынады, шұғыл белгілерде — 103/112
- Тіркелуде ДД өңдеуге келісім, [құпиялылық саясаты](templates/privacy.html), құпиясөз тек scrypt-хэшпен, 90 күннен кейін жазылуларды жою

**Тіркеу бөлімі үшін** (`/admin`) — `admin` аккаунты бірінші іске қосқанда автоматты құрылады
- Күндік кезек, дәрігер бойынша сүзгі, KPI (no-show %)
- Статустар: Күтілуде → Шақырылды → Қабылданды / Келмеді / Бас тартылды
- Тіркелген пациенттер тізімі, құпиясөзді ауыстыру, CSV экспорт, аудит журналы, CSRF-қорғау

**Холл үшін** — `/queue` кезек таблосы: аты-жөнсіз, тек нөмірлер, әр 10 с жаңарады.

**Пайдалану:** `/healthz`, JSON-логтар (ДД-сыз), rate limit, CSP және қауіпсіздік тақырыптары, Docker (root емес), Uptime Kuma.

## Скриншоттар
| Басты бет | Тіркелу | Жеке кабинет |
|---|---|---|
| ![](docs/img/1_home.png) | ![](docs/img/7_register.png) | ![](docs/img/8_account.png) |
| **Жазылу (бос слоттар)** | **Тіркеу бөлімі** | **Кезек таблосы** |
| ![](docs/img/3_booking.png) | ![](docs/img/4_admin.png) | ![](docs/img/5_queue.png) |
| **Маман таңдау көмекшісі** | **Мобильді** | |
| ![](docs/img/2_helper.png) | ![](docs/img/6_mobile.png) | |

## Жергілікті іске қосу
```bash
python -m venv .venv
# Windows: .venv\Scripts\activate     macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python app.py
```
Браузерде: http://127.0.0.1:5000 · тіркелу: `/register` · жеке кабинет: `/account` · табло: `/queue`

### Тіркеу бөлімі (әкімші)
| | |
|---|---|
| Адрес | `/admin/login` |
| Логин | `admin` |
| Құпиясөз | `MEDQUEUE_ADMIN_PASSWORD` орнатылса — сол; әйтпесе демо **`admin2026`** |

Демо-құпиясөзбен кірсеңіз, панель қызыл ескерту көрсетеді — «Құпиясөзді ауыстыру» батырмасымен ауыстырыңыз. **Интернетке шыққан стендте (Render) `MEDQUEUE_ADMIN_PASSWORD` міндетті түрде орнатыңыз.**

Docker + мониторинг: `docker compose up -d --build` → қосымша :8000, Uptime Kuma :3001.

## Орта айнымалылары
| Айнымалы | Мағынасы | Әдепкі |
|---|---|---|
| `MEDQUEUE_SECRET_KEY` | Сессия кілті (prod-та міндетті) | кездейсоқ (қайта іске қосқанда сессиялар жойылады) |
| `MEDQUEUE_ADMIN_PASSWORD` | `admin` аккаунтының құпиясөзі (әр іске қосқанда қолданылады) | бос → демо `admin2026` |
| `MEDQUEUE_DB` | SQLite файлының жолы | `./medqueue.db` |
| `MEDQUEUE_RETENTION_DAYS` | ДД сақтау мерзімі | 90 |
| `MEDQUEUE_SECURE_COOKIES` | HTTPS-те `1` | 0 |
| `MEDQUEUE_RATELIMIT` | Rate limit қосу/өшіру | 1 |

## Render-де жариялау
1. Репозиторийді GitHub-қа жүктеңіз → Render → **New → Blueprint** → осы репозиторий (`render.yaml` автоматты оқылады).
2. Environment бөлімінде `MEDQUEUE_ADMIN_PASSWORD` орнатыңыз.
3. CI арқылы деплой (ұсынылады): Render → Settings → Deploy Hook URL-ін GitHub → Settings → Secrets → `RENDER_DEPLOY_HOOK` ретінде сақтап, Render-де Auto-Deploy өшіріңіз. Толығы: [docs/10-cicd-dora/pipeline.md](docs/10-cicd-dora/pipeline.md).

**Маңызды:** Render тегін тарифінде файлдық жүйе уақытша — SQLite деректері қайта іске қосылғанда жойылады (RAID R-05). Пилот/prod — ҚР-дағы VPS: `docker-compose.prod.yml` (ADR-003).

## Тестілер
```bash
pip install -r requirements-dev.txt
pytest                                   # 57 unit/integration тест
python -m playwright install chromium && pytest -m e2e tests/e2e   # 3 E2E
ruff check .
python ai/evals/run_eval.py --min-accuracy 0.80                    # AI сапа қақпасы
python load/quick_load.py --users 200 --think 2.5                  # жүктеме (NFR-01)
```

## Құрылым
```
app.py                 кіру нүктесі (gunicorn app:app)
medqueue/              қосымша: views (беттер, API), auth (тіркелу, кіру, кабинет), admin, db, security, triage, clock, data
templates/ static/     HTML, CSS, JS (inline JS жоқ — CSP)
tests/                 pytest + Playwright e2e
ai/                    eval-жиынтықтар, eval-скрипт, инференс құны
load/                  Locust, k6, жылдам жүктемелік өлшеу
pm/                    PM-құралдары: қаржы моделі, Монте-Карло, DORA, ағын метрикалары, дашборд, статус-ассистент
docs/                  ЗС 1–15 артефакттары (қазақ тілінде)
.github/               CI/CD, DORA, статус-есеп workflow-лары; PR/issue үлгілері; Dependabot
```

## AI пайдалану
[docs/AI_USAGE.md](docs/AI_USAGE.md)
