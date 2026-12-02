# CI/CD құбыржолы (ЗС 10)

Файл: [.github/workflows/ci.yml](../../.github/workflows/ci.yml). Репозиторий ашық (public) болса, GitHub Actions минуттары шектеусіз.

```mermaid
flowchart LR
    PR[push / PR] --> L[lint-test<br/>ruff · pytest · AI eval ≥ 0.80]
    PR --> S[security<br/>gitleaks · Trivy fs · SBOM]
    L --> E[e2e<br/>Playwright]
    L --> I[image<br/>docker build · Trivy image · /healthz smoke]
    S --> I
    I --> D{main?}
    E --> D
    D -- иә --> P[GHCR-ге жариялау + Render deploy hook<br/>environment: production]
    P --> H[деплойдан кейінгі /healthz тексеру]
```

| Кезең | Не тексеріледі | Құлау шарты |
|---|---|---|
| Линтер | `ruff check .` (E, F, W, I, B) | кез келген ескерту |
| Тестілер | 47 unit/integration тест (pytest), JUnit есебі артефакт ретінде | бір тест құласа |
| AI сапа қақпасы | `ai/evals/run_eval.py --min-accuracy 0.80` | accuracy < 0,80 немесе шұғыл recall < 1,0 |
| E2E | Playwright: жазылу → іздеу → көмекші → тіркеуші шақырады → табло; мобильді вёрстка | сценарий құласа |
| Құпиялар | gitleaks (бүкіл тарих) | құпия табылса |
| Осалдықтар | Trivy fs (vuln, secret, misconfig) және образ | CRITICAL/HIGH (түзетуі бар) |
| SBOM | Syft → SPDX JSON артефакт | — |
| Образ | `docker build`, контейнерді іске қосып `/healthz` | 20 с ішінде ok жоқ |
| Жариялау | `ghcr.io/<owner>/medqueue:<sha>` және `:latest` | — |
| Деплой | Render deploy hook (`RENDER_DEPLOY_HOOK` құпиясы), `environment: production` → GitHub Deployments жазбасы | 5 мин ішінде `/healthz` ok емес |

## Баптау (бір рет)
1. Settings → Secrets and variables → Actions: `RENDER_DEPLOY_HOOK` (Render → Settings → Deploy Hook); Variables: `PRODUCTION_URL` (мыс. `https://medqueue-kz.onrender.com`).
2. Render-де «Auto-Deploy» өшіріледі — деплойды тек CI жасайды (сәтсіз құрастыру prod-қа түспейді).
3. [Негізгі бұтақты қорғау](branch-protection.md).

## Іске қосу нәтижесі
| Іске қосу | Коммит | Нәтиже | Себебі / түзету |
|---|---|---|---|
| [#1](https://github.com/baurzhan191122-create/MedQueue/actions/runs/46980619462) | `65d7ba1` | ❌ | `aquasecurity/trivy-action@0.28.0` тегі табылмады |
| [#2](https://github.com/baurzhan191122-create/MedQueue/actions/runs/46982049040) | `570ae13` | ❌ | `trivy-action@v0.28.0` ішкі `setup-trivy@v0.2.1` тегіне сілтейді — ол жоқ |
| [#3](https://github.com/baurzhan191122-create/MedQueue/actions/runs/46982841454) | `bdad383` | ✅ барлық 5 job | Trivy ресми `aquasec/trivy:0.58.1` Docker-образы арқылы |

Сабақ: үшінші тарап action-дарына тәуелділік — жеткізу тізбегінің тәуекелі (RAID R-11); тегтер өзгеруі немесе жойылуы мүмкін. Деплой job-ы жасыл, бірақ `RENDER_DEPLOY_HOOK` құпиясы орнатылмағандықтан деплой өткізіліп жіберілді.
