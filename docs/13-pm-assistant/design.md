# PM-нің AI-ассистенті: апталық статус-есеп (ЗС 13)

## Автоматтандырылатын процесс
**Бұрын (қолмен):** жұма сайын PM трекерді, репозиторийді, RAID-ты қарап, демеушіге бір беттік статус жазады. Бағалау бойынша ~40–60 минут (нақты уақытты 2 апта хронометраждап, [verification-log.md](verification-log.md)-ке жазу керек).

**Енді:**
```mermaid
flowchart LR
    A[GitHub API:<br/>issues, PR, CI runs,<br/>in-progress age] --> F[facts.json<br/>детерминистік]
    B[backlog.csv,<br/>raid.csv, git log] --> F
    F --> G{LLM бапталған ба?}
    G -- иә --> L[Ollama жергілікті /<br/>тегін API] --> D[Нобай]
    G -- жоқ --> T[Шаблон] --> D
    D --> V[verify_numbers:<br/>фактілерде жоқ сандар ⚠]
    V --> H[PM тексереді,<br/>бағдаршам қояды,<br/>жібереді]
```

- **Іске асыру:** [pm/assistant/status_report.py](../../pm/assistant/status_report.py), промпт — [prompt_template.md](../../pm/assistant/prompt_template.md).
- **Кесте:** GitHub Actions cron, жұма 08:00 (Астана) — [pm-status-report.yml](../../.github/workflows/pm-status-report.yml); нәтиже — workflow артефакты.
- **Модель:** әдепкі — жергілікті Ollama (`qwen2.5:7b`, 16 ГБ ЖЖҚ-да жұмыс істейді); балама — OpenAI-үйлесімді тегін API (Groq, OpenRouter). Бәрі тегін.
- **Кепілдіктер:** (1) сандарды LLM есептемейді — фактілер скриптпен жиналады; (2) `verify_numbers` есептегі фактілерде жоқ әр санды ⚠ белгілейді; (3) промптта телефон/құпия табылса — жіберу тоқтатылады (`FORBIDDEN`); (4) бағдаршам мен «шешім қажет» бөлімін тек адам толтырады.

## Іске қосу
```bash
# жергілікті, GitHub-сыз (git + CSV):
python pm/assistant/status_report.py --local --days 7
# GitHub деректерімен + жергілікті LLM:
GITHUB_TOKEN=... OLLAMA_URL=http://127.0.0.1:11434 LLM_MODEL=qwen2.5:7b \
  python pm/assistant/status_report.py --repo baurzhan191122-create/MedQueue --days 7
```

Мысал шығыс (шаблон режимі, 2026-12-03, нақты репозиторий деректері): [example_status_report.md](example_status_report.md).
