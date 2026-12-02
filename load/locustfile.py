"""ЗС 11: жүктемелік тест (Locust).

  pip install locust
  locust -f load/locustfile.py --host http://127.0.0.1:8000 --users 200 --spawn-rate 20 --run-time 3m --headless \
         --csv load/out/locust
NFR-01 тексеріледі: 200 бір мезгілдегі пайдаланушыда негізгі сценарийлердің p95 < 800 мс, қателер < 1 %.
"""

import datetime as dt
import random

from locust import HttpUser, between, task


def workday() -> str:
    d = dt.date.today() + dt.timedelta(days=random.randint(1, 20))
    while d.weekday() >= 5:
        d += dt.timedelta(days=1)
    return d.isoformat()


class Patient(HttpUser):
    wait_time = between(1, 4)

    @task(5)
    def home(self):
        self.client.get("/")

    @task(8)
    def slots(self):
        self.client.get(f"/api/slots?doctor_id={random.randint(1, 6)}&date={workday()}", name="/api/slots")

    @task(3)
    def queue(self):
        self.client.get("/api/queue", name="/api/queue")

    @task(2)
    def triage(self):
        self.client.post("/api/triage", json={"text": "басым жиі ауырады, ұйқым нашар"})

    @task(1)
    def book(self):
        slot = random.choice(["09:00", "09:30", "10:00", "10:30", "11:00", "11:30", "12:00", "14:00", "14:30", "15:00"])
        phone = "+7701" + str(random.randint(1000000, 9999999))
        with self.client.post("/api/appointments", name="/api/appointments", catch_response=True, json={
            "patient": "Жүктеме Тест", "phone": phone, "doctor_id": random.randint(1, 6),
            "date": workday(), "time": slot, "consent": True,
        }) as r:
            if r.status_code in (201, 409):   # 409 — слот бос емес, бұл бизнес-жауап, қате емес
                r.success()
