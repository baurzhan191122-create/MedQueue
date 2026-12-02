// MedQueue KZ — басты беттің клиенттік логикасы (inline-обработчиктерсіз, CSP: script-src 'self')
(() => {
  'use strict';

  const $ = (sel, root = document) => root.querySelector(sel);
  const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));

  const escapeHtml = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
  }[c]));

  // Қазақстан уақыты (UTC+5) бойынша бүгінгі күн
  const kzToday = () => new Date(Date.now() + 5 * 3600 * 1000).toISOString().slice(0, 10);
  const addDays = (iso, n) => { const d = new Date(iso + 'T00:00:00Z'); d.setUTCDate(d.getUTCDate() + n); return d.toISOString().slice(0, 10); };

  async function api(url, options = {}) {
    const res = await fetch(url, {
      headers: { 'Content-Type': 'application/json' },
      ...options,
      body: options.body ? JSON.stringify(options.body) : undefined,
    });
    let data = null;
    try { data = await res.json(); } catch { /* бос жауап */ }
    if (!res.ok) throw new Error((data && data.error) || 'Қате орын алды, кейінірек қайталаңыз.');
    return data;
  }

  function notify(message) {
    const t = $('#toast');
    t.textContent = message;
    t.classList.add('show');
    clearTimeout(notify.timer);
    notify.timer = setTimeout(() => t.classList.remove('show'), 4000);
  }

  // ---------- Модальдық терезелер ----------
  const overlays = { booking: $('#bookingOverlay'), history: $('#historyOverlay') };
  let lastFocus = null;

  function openModal(name, doctorId) {
    lastFocus = document.activeElement;
    if (name === 'booking') resetBooking(doctorId);
    if (name === 'history') prefillHistory();
    overlays[name].classList.add('show');
    document.body.style.overflow = 'hidden';
    $('#mobileMenu').classList.remove('show');
    setTimeout(() => { const f = $('select, input', overlays[name]); if (f) f.focus(); }, 30);
  }

  function closeModal(overlay) {
    overlay.classList.remove('show');
    if (!$('.overlay.show')) document.body.style.overflow = '';
    if (lastFocus) lastFocus.focus();
  }

  document.addEventListener('click', (e) => {
    const opener = e.target.closest('[data-open]');
    if (opener) { e.preventDefault(); openModal(opener.dataset.open, opener.dataset.doctor); return; }
    const closer = e.target.closest('[data-close]');
    if (closer) { closeModal(closer.closest('.overlay')); return; }
    if (e.target.classList.contains('overlay')) closeModal(e.target);
  });
  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') $$('.overlay.show').forEach(closeModal);
  });

  $('#hamb').addEventListener('click', () => {
    const menu = $('#mobileMenu');
    menu.classList.toggle('show');
    $('#hamb').setAttribute('aria-expanded', menu.classList.contains('show'));
  });

  // ---------- Дәрігерлер сүзгісі ----------
  $$('.filter').forEach((btn) => btn.addEventListener('click', () => {
    $$('.filter').forEach((b) => b.classList.remove('active'));
    btn.classList.add('active');
    $$('.doctor-card').forEach((card) => {
      card.style.display = (btn.dataset.role === 'Барлығы' || card.dataset.role === btn.dataset.role) ? '' : 'none';
    });
  }));

  // ---------- Жазылу ----------
  const form = $('#bookingForm');
  const dateInput = $('#visitDate');
  const slotsBox = $('#slots');
  const timeInput = $('#visitTime');
  dateInput.min = kzToday();
  dateInput.max = addDays(kzToday(), 30);

  function nextWorkday(iso) {
    let d = iso;
    for (let i = 0; i < 7; i++) {
      const wd = new Date(d + 'T00:00:00Z').getUTCDay();
      if (wd !== 0 && wd !== 6) return d;
      d = addDays(d, 1);
    }
    return iso;
  }

  function resetBooking(doctorId) {
    form.reset();
    form.classList.remove('hidden');
    $('#bookingSuccess').classList.add('hidden');
    $('#bookingError').textContent = '';
    dateInput.value = nextWorkday(kzToday());
    timeInput.value = '';
    if (doctorId) form.doctor_id.value = String(doctorId);
    loadSlots();
  }

  async function loadSlots() {
    timeInput.value = '';
    const doctorId = form.doctor_id.value;
    const date = dateInput.value;
    if (!doctorId || !date) {
      slotsBox.innerHTML = '<span class="slots-hint">Алдымен дәрігер мен күнді таңдаңыз</span>';
      return;
    }
    slotsBox.innerHTML = '<span class="slots-hint">Жүктелуде...</span>';
    try {
      const data = await api(`/api/slots?doctor_id=${encodeURIComponent(doctorId)}&date=${encodeURIComponent(date)}`);
      if (!data.slots.length) {
        slotsBox.innerHTML = `<span class="slots-hint">${escapeHtml(data.note || 'Бұл күні бос уақыт жоқ.')}</span>`;
        return;
      }
      const free = data.slots.filter((s) => s.free).length;
      slotsBox.innerHTML = data.slots.map((s) =>
        `<button type="button" class="slot" data-time="${s.time}" ${s.free ? '' : 'disabled'}>${s.time}</button>`
      ).join('') + (free ? '' : '<span class="slots-hint">Бұл күнге бос уақыт қалмады — басқа күнді таңдаңыз.</span>');
    } catch (err) {
      slotsBox.innerHTML = `<span class="slots-hint">${escapeHtml(err.message)}</span>`;
    }
  }

  form.doctor_id.addEventListener('change', loadSlots);
  dateInput.addEventListener('change', loadSlots);
  slotsBox.addEventListener('click', (e) => {
    const b = e.target.closest('.slot');
    if (!b || b.disabled) return;
    $$('.slot', slotsBox).forEach((x) => x.classList.remove('selected'));
    b.classList.add('selected');
    timeInput.value = b.dataset.time;
  });

  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    const err = $('#bookingError');
    err.textContent = '';
    if (!form.doctor_id.value) { err.textContent = 'Дәрігерді таңдаңыз.'; return; }
    if (!timeInput.value) { err.textContent = 'Бос уақытты таңдаңыз.'; return; }
    if (form.patient.value.trim().length < 3) { err.textContent = 'Аты-жөніңізді жазыңыз.'; return; }
    if (!form.consent.checked) { err.textContent = 'Дербес деректерді өңдеуге келісім беріңіз.'; return; }

    const btn = $('[type=submit]', form);
    btn.disabled = true;
    btn.textContent = 'Жіберілуде...';
    try {
      const r = await api('/api/appointments', {
        method: 'POST',
        body: {
          doctor_id: Number(form.doctor_id.value), date: dateInput.value, time: timeInput.value,
          patient: form.patient.value, phone: form.phone.value, consent: form.consent.checked,
        },
      });
      form.classList.add('hidden');
      $('#bookingSuccess').classList.remove('hidden');
      $('#successTicket').textContent = r.ticket;
      $('#successInfo').innerHTML = `Кезек нөмірі: <strong>${escapeHtml(r.queue_no)}</strong><br>${escapeHtml(r.doctor)} · ${escapeHtml(r.role)}<br>${escapeHtml(r.clinic)}<br>${escapeHtml(r.date)} · ${escapeHtml(r.time)}`;
      try { localStorage.setItem('mq_last', JSON.stringify({ phone: form.phone.value, ticket: r.ticket })); } catch { /* жеке режим */ }
    } catch (ex) {
      err.textContent = ex.message;
      loadSlots();
    } finally {
      btn.disabled = false;
      btn.textContent = 'Жазылуды растау ↗';
    }
  });

  $('#copyTicket').addEventListener('click', async () => {
    try { await navigator.clipboard.writeText($('#successTicket').textContent); notify('Талон коды көшірілді'); }
    catch { notify('Кодты қолмен көшіріңіз'); }
  });

  // ---------- Менің жазылуларым ----------
  const historyForm = $('#historyForm');
  function prefillHistory() {
    try {
      const last = JSON.parse(localStorage.getItem('mq_last') || 'null');
      if (last && !$('#historyPhone').value) { $('#historyPhone').value = last.phone; $('#historyTicket').value = last.ticket; }
    } catch { /* localStorage жоқ (жеке режим) */ }
  }

  historyForm.addEventListener('submit', (e) => { e.preventDefault(); loadHistory(); });

  async function loadHistory() {
    const phone = $('#historyPhone').value.trim();
    const ticket = $('#historyTicket').value.trim().toUpperCase();
    const box = $('#historyResults');
    box.textContent = 'Жүктелуде...';
    try {
      const items = await api('/api/appointments/lookup', { method: 'POST', body: { phone, ticket } });
      box.innerHTML = items.map((a) => `
        <div class="history-item status-${escapeHtml(a.status)}">
          <strong>${escapeHtml(a.ticket)} · ${escapeHtml(a.queue_no)} · ${escapeHtml(a.status_label)}</strong>
          <p>${escapeHtml(a.doctor)} (${escapeHtml(a.role)})<br>${escapeHtml(a.clinic)}<br>${escapeHtml(a.visit_date)} · ${escapeHtml(a.visit_time)}</p>
          ${a.cancellable ? `<button type="button" data-cancel="${escapeHtml(a.ticket)}">Жазылудан бас тарту</button>` : ''}
        </div>`).join('');
      $$('[data-cancel]', box).forEach((b) => b.addEventListener('click', () => cancelBooking(b, phone)));
    } catch (err) {
      box.textContent = err.message;
    }
  }

  async function cancelBooking(button, phone) {
    if (button.dataset.confirm !== '1') {
      button.dataset.confirm = '1';
      button.textContent = 'Растау үшін тағы басыңыз';
      return;
    }
    try {
      await api(`/api/appointments/${encodeURIComponent(button.dataset.cancel)}/cancel`, { method: 'POST', body: { phone } });
      notify('Жазылудан бас тартылды');
      loadHistory();
    } catch (err) {
      notify(err.message);
    }
  }

  // ---------- Маман таңдау көмекшісі ----------
  const helperForm = $('#helperForm');
  const helperText = $('#helperText');
  const helperResult = $('#helperResult');

  $$('[data-example]').forEach((chip) => chip.addEventListener('click', () => {
    helperText.value = chip.dataset.example;
    helperForm.requestSubmit();
  }));

  helperForm.addEventListener('submit', async (e) => {
    e.preventDefault();
    helperResult.classList.remove('hidden', 'emergency');
    helperResult.textContent = 'Талдануда...';
    try {
      const r = await api('/api/triage', { method: 'POST', body: { text: helperText.value } });
      if (r.emergency) {
        helperResult.classList.add('emergency');
        helperResult.innerHTML = `<strong>⚠ Шұғыл жағдай болуы мүмкін</strong><p>${escapeHtml(r.disclaimer)}</p>`;
        return;
      }
      const doctors = (r.doctors || []).map((d) =>
        `<button type="button" class="doctor-btn" data-open="booking" data-doctor="${d.id}">${escapeHtml(d.name)}-ға жазылу <span>↗</span></button>`
      ).join('');
      helperResult.innerHTML = `
        <div class="kicker">ҰСЫНЫС</div>
        <h3>${escapeHtml(r.role)}</h3>
        <p>${r.fallback ? 'Нақты белгі анықталмады — алдымен терапевтке көрінген дұрыс.' : 'Анықталған белгілер: ' + r.matched.map(escapeHtml).join(', ')}</p>
        ${doctors}
        <p class="helper-disclaimer">${escapeHtml(r.disclaimer)}</p>`;
    } catch (err) {
      helperResult.textContent = err.message;
    }
  });
})();
