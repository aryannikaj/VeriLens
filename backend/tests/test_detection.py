import pytest


@pytest.mark.parametrize("name", ["unknown"])
def test_unavailable(client, name):
    response = client.post("/api/v1/detect/" + name, content=b"unparsed")
    assert response.status_code == (404 if name == "unknown" else 501)
    body = response.json()
    assert not body["success"]
    assert "data" not in body
    assert body["request_id"] == response.headers["x-request-id"]
    assert body["error_code"] == ("UNSUPPORTED_MODALITY" if name == "unknown" else "DETECTOR_NOT_AVAILABLE")
