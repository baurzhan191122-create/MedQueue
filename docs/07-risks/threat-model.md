# Қатерлер моделі — STRIDE (ЗС 7)

**Компонент:** «Жазылу және жазылуға қол жеткізу» модулі (`/api/appointments`, `/api/appointments/lookup`, `/api/appointments/<ticket>/cancel`) және тіркеу бөлімінің аутентификациясы (`/admin/login`).

Модель OWASP Threat Dragon-да қайталанады (`threat-model.json` — Threat Dragon v2 форматында экспорттап, осы папкаға салыңыз). Төменде — репозиторийде оқылатын нұсқа.

## Деректер ағынының диаграммасы (DFD)

```mermaid
flowchart LR
    P([Пациент браузері]) -- "HTTPS: аты-жөні, телефон, слот" --> API[Flask API]
    R([Тіркеуші браузері]) -- "HTTPS: құпиясөз, сессия cookie, CSRF" --> ADM[Әкімші панелі]
    S([Холлдағы табло]) -- "HTTPS GET /api/queue" --> API
    API -- SQL --> DB[(SQLite / PostgreSQL)]
    ADM -- SQL --> DB
    API -- JSON-лог (ДД-сыз) --> LOG[[stdout логтар]]
    subgraph TB1 [Сенім шекарасы: сервер]
      API
      ADM
      DB
      LOG
    end
```

## STRIDE талдауы

| ID | STRIDE | Қатер | Қай жерде | Ықтималдық / әсер | Шара | Мәртебе |
|---|---|---|---|---|---|---|
| T-01 | **S**poofing | Шабуылдаушы бөтен жазылудан бас тартады | `/cancel` | Орташа / жоғары | Талон коды (32⁶) + телефон сәйкестігі қажет | ✅ |
| T-02 | **S**poofing | Әкімші құпиясөзін теру (brute force) | `/admin/login` | Орташа / жоғары | Rate limit 10/мин, `hmac.compare_digest`, аудитте `login_failed` | ✅; R3 — жеке аккаунттар (US-19) |
| T-03 | **I**nformation disclosure | Бөтен телефон бойынша кімнің қай маманға баратынын білу | `/lookup` | Жоғары / жоғары | Телефон + талон коды (ADR-004), аты бүркемеленген, телефон жауапта жоқ | ✅ |
| T-04 | **I**nformation disclosure | Табло арқылы пациенттің аты-жөні ашылады | `/api/queue` | Орташа / орташа | Тек кезек нөмірі | ✅ тест |
| T-05 | **I**nformation disclosure | Логтарда телефон нөмірі / симптом мәтіні | логтар | Орташа / орташа | Query string логқа жазылмайды; `/api/triage` мәтіні сақталмайды | ✅ |
| T-06 | **T**ampering | XSS: аты-жөн өрісіне скрипт | форма → панель | Орташа / жоғары | Сервер валидациясы (тек әріптер), Jinja autoescape, фронтендте `escapeHtml`, CSP `script-src 'self'` | ✅ тест |
| T-07 | **T**ampering | CSRF: әкімші атынан статусты өзгерту | `/admin/...` POST | Төмен / орташа | CSRF токені, `SameSite=Lax`, сессия кірген соң жаңартылады | ✅ тест |
| T-08 | **T**ampering | Бір слотқа жарыс жағдайындағы қос жазылу | INSERT | Орташа / орташа | UNIQUE ішінара индекс | ✅ тест |
| T-09 | **R**epudiation | Тіркеуші «мен өзгертпедім» дейді | панель | Орташа / төмен | audit_log (уақыт, әрекет, талон); R3 — нақты пайдаланушы | ⚠ ішінара |
| T-10 | **D**enial of service | Боттармен барлық слоттарды жаппай брондау | `/api/appointments` | Орташа / жоғары | Rate limit 10/мин/IP; R3 — SMS/Telegram растау | ⚠ ішінара (R-09) |
| T-11 | **D**enial of service | Үлкен сұраныс денесі | барлық POST | Төмен / орташа | `MAX_CONTENT_LENGTH` 32 KB, мәтін ≤ 500 таңба | ✅ |
| T-12 | **E**levation of privilege | Контейнерден хостқа шығу | Docker | Төмен / жоғары | root емес пайдаланушы (uid 10001), slim образ, Trivy | ✅ |
| T-13 | **E**levation of privilege | Әкімші панеліне құпиясөзсіз кіру (env орнатылмаған) | конфигурация | Төмен / жоғары | Құпиясөз жоқ болса — панель өшірулі | ✅ тест |

## Жеткізу тізбегінің қауіпсіздігі
- Тәуелділіктер минимум (Flask, gunicorn); Dependabot апта сайын; Trivy (fs + image) CI-де; SBOM (Syft, SPDX) артефакт ретінде сақталады.
- Құпиялар тек орта айнымалыларында (`MEDQUEUE_SECRET_KEY`, `MEDQUEUE_ADMIN_PASSWORD`), gitleaks CI-де.
- Негізгі бұтақты қорғау: PR + 1 ревью + CI жасыл ([10-cicd-dora/branch-protection.md](../10-cicd-dora/branch-protection.md)).
