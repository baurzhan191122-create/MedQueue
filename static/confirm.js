// data-confirm бар батырмалар: екінші басуда ғана жіберіледі (alert/confirm диалогтарынсыз)
document.querySelectorAll('[data-confirm]').forEach((btn) => {
  btn.addEventListener('click', (e) => {
    if (btn.dataset.armed === '1') return;
    e.preventDefault();
    btn.dataset.armed = '1';
    btn.textContent = btn.dataset.confirm + ' — растау үшін тағы басыңыз';
  });
});
