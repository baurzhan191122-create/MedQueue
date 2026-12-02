def test_pages_render(client):
    for url in ("/", "/queue", "/privacy", "/admin/login"):
        assert client.get(url).status_code == 200, url


def test_index_lists_all_specialties(client):
    html = client.get("/").get_data(as_text=True)
    for role in ("Терапевт", "Кардиолог", "Педиатр", "Невропатолог", "Офтальмолог", "Дерматолог"):
        assert f'data-role="{role}"' in html


def test_no_inline_handlers_for_csp(client):
    html = client.get("/").get_data(as_text=True)
    assert "onclick=" not in html
    assert "style=" not in html


def test_security_headers(client):
    r = client.get("/")
    assert "script-src 'self'" in r.headers["Content-Security-Policy"]
    assert r.headers["X-Frame-Options"] == "DENY"
    assert r.headers["X-Content-Type-Options"] == "nosniff"


def test_healthz(client):
    r = client.get("/healthz")
    assert r.status_code == 200
    assert r.json["db"] == "ok"
