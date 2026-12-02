# Runbook: MedQueue KZ пайдалану сценарийлері (ЗС 11)

## 1. Сайт ашылмайды / Uptime Kuma «DOWN»
1. `curl -s https://<домен>/healthz` — жауап бар ма?
   - `{"status":"ok"}` → мәселе желіде/DNS-те немесе клиентте; Caddy логтарын қараңыз: `docker compose -f docker-compose.prod.yml logs --tail=100 caddy`.
   - `503 {"db":"error"}` → §3 (дерекқор).
   - Жауап жоқ → 2-қадам.
2. `docker compose -f docker-compose.prod.yml ps` — `app` контейнері `healthy` ме?
   - `restarting` → `docker compose ... logs --tail=200 app` → Python қатесі болса — соңғы релизді кері қайтару ([release-plan.md](../10-cicd-dora/release-plan.md#кері-қайтару-rollback-чек-парағы)).
3. Диск толы ма: `df -h /srv` (> 90 % → ескі көшірмелерді тазалау: `find /srv/medqueue/backups -mtime +14 -delete`).
4. 15 минутта қалпына келмесе — тіркеу бөліміне хабарлау: «Онлайн жазылу уақытша қолжетімсіз, телефон арқылы жазылыңыз»; PM-ге эскалация.
5. Қалпына келгеннен кейін — инцидент жазбасы, 2 жұмыс күні ішінде postmortem.

## 2. Тіркеуші панельге кіре алмайды
1. «Тым көп сұраныс» → 1 минут күту (rate limit).
2. Құпиясөз ұмытылды → әкімші `.env`-те `MEDQUEUE_ADMIN_PASSWORD` ауыстырады → `docker compose ... up -d app`. Жаңа құпиясөз тек жеке арна арқылы беріледі.
3. Аудитте `login_failed` көп болса (> 20/сағ) — R-10 триггері, PM-ге хабарлау.

## 3. Дерекқорды қалпына келтіру (RPO ≤ 24 сағ, RTO ≤ 4 сағ)
1. Қосымшаны тоқтату: `docker compose -f docker-compose.prod.yml stop app`.
2. Ағымдағы файлды сақтау: `cp /srv/medqueue/data/medqueue.db /srv/medqueue/data/medqueue.db.broken-$(date +%F-%H%M)`.
3. Соңғы көшірмені алу: `ls -t /srv/medqueue/backups | head -1` (немесе резервтік VPS-тен `rsync`).
4. Қалпына келтіру: `gunzip -c /srv/medqueue/backups/<файл>.db.gz > /srv/medqueue/data/medqueue.db`.
5. Тұтастықты тексеру: `sqlite3 /srv/medqueue/data/medqueue.db "PRAGMA integrity_check; SELECT COUNT(*) FROM appointments;"`.
6. Іске қосу: `docker compose ... start app` → `/healthz` → smoke.
7. Көшірмеден кейінгі (соңғы 24 сағ) жазылулар жоғалуы мүмкін → тіркеу бөліміне сол күннің жазылуларын қағаз/телефон журналымен салыстыруды сұрау.

**Айлық қалпына келтіру тесті:** 3-бөлімді стейджинг VPS-те орындау, уақытты өлшеу (RTO), нәтижені осы бетке жазу.

| Күні | Көшірме | Қалпына келтіру уақыты | Нәтиже | Кім |
|---|---|---|---|---|
| | | | | |
