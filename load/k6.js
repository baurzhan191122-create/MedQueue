// ЗС 11: k6 баламасы.  k6 run -e BASE=http://127.0.0.1:8000 load/k6.js
import http from 'k6/http';
import { check, sleep } from 'k6';

export const options = {
  stages: [{ duration: '30s', target: 50 }, { duration: '2m', target: 200 }, { duration: '30s', target: 0 }],
  thresholds: { http_req_duration: ['p(95)<800'], http_req_failed: ['rate<0.01'] },  // NFR-01, NFR-02
};
const BASE = __ENV.BASE || 'http://127.0.0.1:8000';

export default function () {
  const day = new Date(Date.now() + 3 * 864e5).toISOString().slice(0, 10);
  check(http.get(`${BASE}/`), { 'home 200': (r) => r.status === 200 });
  check(http.get(`${BASE}/api/slots?doctor_id=${1 + Math.floor(Math.random() * 6)}&date=${day}`), { 'slots ok': (r) => r.status === 200 });
  check(http.get(`${BASE}/api/queue`), { 'queue 200': (r) => r.status === 200 });
  sleep(1 + Math.random() * 3);
}
