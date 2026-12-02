// CSP inline style-ке рұқсат бермейді, сондықтан жолақ ұзындығы JS арқылы қойылады
document.querySelectorAll('.bar i[data-w]').forEach((el) => { el.style.width = el.dataset.w + '%'; });
