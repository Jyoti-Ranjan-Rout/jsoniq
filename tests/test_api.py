import pytest

from app import create_app


@pytest.fixture()
def client():
    return create_app({"TESTING": True, "MAX_CONTENT_LENGTH": 10_000}).test_client()


def post(client, path, **body):
    return client.post(path, json=body)


def test_index_renders_and_has_security_headers(client):
    res = client.get("/")
    assert res.status_code == 200 and b"JSONIQ" in res.data
    assert res.headers["X-Content-Type-Options"] == "nosniff"
    assert "default-src 'self'" in res.headers["Content-Security-Policy"]


def test_format_success(client):
    res = post(client, "/api/format", json='{"a":1}', indent=4)
    data = res.get_json()
    assert res.status_code == 200 and data["success"] and data["output"] == '{\n    "a": 1\n}'


def test_minify_success(client):
    assert post(client, "/api/minify", json='{ "a": 1 }').get_json()["output"] == '{"a":1}'


def test_invalid_json_is_422_with_details(client):
    res = post(client, "/api/format", json='{"a": 1,}')
    data = res.get_json()
    assert res.status_code == 422 and data["success"] is False
    assert data["error"]["line"] == 1 and "trailing comma" in data["error"]["hint"]


def test_validate_reports_both_states_with_200(client):
    ok = post(client, "/api/validate", json="[1]")
    bad = post(client, "/api/validate", json="[1")
    assert ok.status_code == bad.status_code == 200
    assert ok.get_json()["valid"] is True and bad.get_json()["valid"] is False


def test_empty_input_is_400(client):
    res = post(client, "/api/format", json="  ")
    assert res.status_code == 400 and res.get_json()["error"]["type"] == "EmptyInput"


@pytest.mark.parametrize("body", [{}, {"json": 5}, {"json": "{}", "indent": 99}, {"json": "{}", "sort_keys": "yes"}])
def test_bad_requests_are_400(client, body):
    assert client.post("/api/format", json=body).status_code == 400


def test_non_json_body_is_400(client):
    res = client.post("/api/format", data="not json", content_type="text/plain")
    assert res.status_code == 400


def test_too_large_is_413(client):
    res = post(client, "/api/format", json="[" + "1," * 10_000 + "1]")
    assert res.status_code == 413 and res.get_json()["error"]["type"] == "PayloadTooLarge"


def test_wrong_method_and_unknown_route_return_json_errors(client):
    assert client.get("/api/format").status_code == 405
    assert client.get("/api/nope").get_json()["success"] is False


def test_unexpected_error_is_generic_500(client, monkeypatch):
    import app as app_module

    def boom(*a, **k):
        raise RuntimeError("secret internals")

    monkeypatch.setattr(app_module, "format_json", boom)
    local = create_app({"TESTING": False}).test_client()
    res = local.post("/api/format", json={"json": "{}"})
    assert res.status_code == 500 and "secret" not in res.get_data(as_text=True)
