"""Playwright E2E: пациент жазылады → талон алады → жазылуын табады → тіркеуші шақырады → таблода көрінеді.

Іске қосу:  pytest -m e2e tests/e2e   (Chromium қажет: `python -m playwright install chromium`)
"""

import re
import threading

import pytest

from medqueue import create_app

pw = pytest.importorskip("playwright.sync_api")
pytestmark = pytest.mark.e2e


@pytest.fixture(scope="module")
def base_url(tmp_path_factory):
    from werkzeug.serving import make_server

    app = create_app({
        "TESTING": True,
        "DATABASE": str(tmp_path_factory.mktemp("e2e") / "e2e.db"),
        "ADMIN_PASSWORD": "e2e-pass",
        "RATELIMIT_ENABLED": False,
        "SECRET_KEY": "e2e",
    })
    server = make_server("127.0.0.1", 0, app)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()


@pytest.fixture(scope="module")
def browser():
    with pw.sync_playwright() as p:
        b = p.chromium.launch()
        yield b
        b.close()


@pytest.fixture()
def page(browser):
    context = browser.new_context(viewport={"width": 1280, "height": 900})
    pg = context.new_page()
    errors = []
    # Сыртқы шрифттер (Google Fonts) желісіз ортада жүктелмеуі мүмкін — бұл қосымшаның қатесі емес
    pg.on("console", lambda m: errors.append(m.text) if m.type == "error" and "net::ERR_" not in m.text else None)
    pg.errors = errors
    yield pg
    context.close()


def test_full_patient_and_registry_flow(base_url, page):
    # 1. Тіркелмеген пациент жазылғысы келеді → кіру/тіркелу ұсынылады
    page.goto(base_url)
    page.click("#doctors .doctor-card >> nth=0 >> .doctor-btn")
    page.wait_for_selector("#authPrompt")
    page.click("#authPrompt a:has-text('Тіркелу')")

    # 2. Тіркелу
    page.fill("input[name=name]", "Бауыржан Тоганасов")
    page.fill("input[name=phone]", "+7 777 123 45 67")
    page.fill("input[name=password]", "Parol2026")
    page.fill("input[name=password2]", "Parol2026")
    page.check("input[name=consent]")
    page.click("form.auth-form [type=submit]")
    page.wait_for_url("**/#doctors")

    # 3. Жазылу
    page.click("#doctors .doctor-card >> nth=0 >> .doctor-btn")
    page.wait_for_selector(".slot:not([disabled])")
    page.click(".slot:not([disabled]) >> nth=1")
    page.click("#bookingForm [type=submit]")
    page.wait_for_selector("#bookingSuccess:not(.hidden)")
    ticket = page.inner_text("#successTicket").strip()
    assert re.fullmatch(r"MQ-[A-Z0-9]{6}", ticket)
    info = page.inner_text("#successInfo")
    queue_no = re.search(r"Т-\d\d", info).group(0)
    visit_date = re.search(r"\d{4}-\d\d-\d\d", info).group(0)

    # 4. Жеке кабинет
    page.goto(base_url + "/account")
    assert ticket in page.inner_text("main")

    # 5. Маман таңдау көмекшісі
    page.goto(base_url + "/#helper")
    page.fill("#helperText", "Терімде қышитын бөртпе пайда болды")
    page.click("#helperForm [type=submit]")
    page.wait_for_selector("#helperResult h3")
    assert page.inner_text("#helperResult h3") == "Дерматолог"

    # 6. Шығу → тіркеу бөлімі: admin кіреді → шақырады
    page.click("header form button:has-text('Шығу')")
    page.goto(base_url + "/admin/login")
    page.fill("input[name=password]", "e2e-pass")
    page.click("form.auth-form [type=submit]")
    page.goto(f"{base_url}/admin/?date={visit_date}")
    page.click(f"tr:has-text('{ticket}') button:has-text('Шақыру')")
    assert "Шақырылды" in page.inner_text(f"tr:has-text('{ticket}')")
    page.goto(base_url + "/admin/patients")
    assert "Бауыржан Тоганасов" in page.inner_text("main")

    # 7. Кезек таблосы
    page.goto(base_url + "/queue")
    page.fill("#boardDate", visit_date)
    page.dispatch_event("#boardDate", "change")
    page.wait_for_selector(f".board-current:has-text('{queue_no}')")
    assert "Бауыржан" not in page.inner_text("#board")
    assert not page.errors, page.errors


def test_mobile_layout_has_no_horizontal_scroll(base_url, browser):
    pg = browser.new_page(viewport={"width": 390, "height": 844})
    for path in ("/", "/queue", "/privacy", "/register", "/login", "/admin/login"):
        pg.goto(base_url + path)
        overflow = pg.evaluate("document.documentElement.scrollWidth - window.innerWidth")
        assert overflow <= 1, path
    pg.close()


def test_stylesheet_is_applied(base_url, browser):
    """INC-002 регрессия тесті: CSS файлы 200 қайтарса да, бұзылған синтаксистен стильдер қолданылмауы мүмкін."""
    pg = browser.new_page()
    pg.goto(base_url)
    bg = pg.evaluate("getComputedStyle(document.querySelector('.btn-primary')).backgroundColor")
    header_h = pg.evaluate("document.querySelector('.header').getBoundingClientRect().height")
    pg.close()
    assert bg == "rgb(0, 140, 124)", bg   # --green: #008c7c
    assert header_h == 88
