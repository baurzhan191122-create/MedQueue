// Кезек таблосы: /api/queue әр 10 секунд сайын сұралады
(() => {
  const board = document.getElementById('board');
  const dateInput = document.getElementById('boardDate');
  const updated = document.getElementById('boardUpdated');
  const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  dateInput.value = new Date(Date.now() + 5 * 3600 * 1000).toISOString().slice(0, 10);

  async function refresh() {
    try {
      const res = await fetch('/api/queue?date=' + encodeURIComponent(dateInput.value));
      if (!res.ok) throw new Error();
      const data = await res.json();
      board.innerHTML = data.board.map((d) => `
        <div class="board-card">
          <div class="role">${esc(d.role)}</div>
          <h3>${esc(d.doctor)}</h3>
          <small>${esc(d.clinic)}</small>
          <div class="board-current ${d.current ? '' : 'idle'}">${d.current ? esc(d.current) : 'Шақырылған жоқ'}</div>
          <div class="muted">Келесі:</div>
          <div class="board-next">${d.next.length ? d.next.map((n) => `<span>${esc(n.queue_no)} · ${esc(n.time)}</span>`).join('') : '<span>—</span>'}</div>
          <div class="board-meta"><span>Күтуде: ${d.waiting}</span><span>Қабылданды: ${d.done}</span></div>
        </div>`).join('');
      updated.textContent = 'Жаңартылды: ' + data.updated;
    } catch {
      updated.textContent = 'Байланыс үзілді, қайта қосылуда...';
    }
  }
  dateInput.addEventListener('change', refresh);
  refresh();
  setInterval(refresh, 10000);
})();
