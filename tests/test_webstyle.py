"""Shared branded page shell."""

from integrations.webstyle import page, doc_page


def test_page_renders_brand_shell():
    resp = page("Test Title", "<h1 class=\"pg-title\">Hello</h1>")
    assert resp.status == 200
    body = resp.text
    assert "AKILI — Test Title" in body
    assert "/web/css/brand.css" in body
    assert "/web/assets/symbol.svg" in body
    assert 'class="pg-mark"' in body
    assert "Hello" in body


def test_page_status_and_variants():
    assert page("X", "", status=404).status == 404
    assert 'pg-box--wide' in page("X", "", wide=True).text
    assert 'pg-box--center' in page("X", "", center=True).text


def test_doc_page():
    resp = doc_page("Privacy Policy", "<h1>Privacy Policy</h1>")
    assert resp.status == 200
    assert "Privacy Policy — AKILI" in resp.text
    assert 'class="doc"' in resp.text
