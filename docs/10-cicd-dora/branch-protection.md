# Негізгі бұтақты қорғау және ревью ережелері (ЗС 10)

GitHub → Settings → Branches → Add branch ruleset (немесе classic protection rule), бұтақ: `main`.

| Баптау | Мәні | Неге |
|---|---|---|
| Require a pull request before merging | ✅, 1 approval | Төрт көз принципі |
| Dismiss stale approvals when new commits are pushed | ✅ | Ревьюден кейінгі өзгеріс қайта қаралады |
| Require review from Code Owners | ✅ ([CODEOWNERS](../../.github/CODEOWNERS)) | Модуль иесі міндетті түрде көреді |
| Require status checks to pass | ✅ `lint-test`, `security`, `e2e`, `image` | Сынған код main-ге түспейді |
| Require branches to be up to date | ✅ | Біріктіру алдында соңғы main-мен тексеріледі |
| Require conversation resolution | ✅ | Ревью пікірлері жабылуы тиіс |
| Require linear history | ✅ (squash merge) | DORA lead time есебі қарапайым |
| Block force pushes / deletions | ✅ | Тарих өзгертілмейді |

**Жұмыс ағыны (trunk-based):** қысқа бұтақтар `feat/US-16-schedule`, `fix/...` (≤ 2 күн), PR шаблоны DoD чек-парағымен ([pull_request_template.md](../../.github/pull_request_template.md)), squash merge, коммит хабарламалары Conventional Commits форматында (`feat:`, `fix:`, `docs:` …) — DORA скрипті `fix:/revert:` бойынша сәтсіз өзгерістерді табады.

> Жеке репозиторийде тегін тарифта branch protection шектеулі болуы мүмкін — репозиторийді public қылу немесе GitHub Student Pack (GitHub Pro) қолдану.
