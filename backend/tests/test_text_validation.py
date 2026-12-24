import pytest

URL = "/api/v1/validate/text"


@pytest.mark.parametrize("value", ["sample text.", "हैलो 🌏", "a\n b\tc", "a"*50000, "x "*5000])
def test_counts(client, value):
    response = client.post(URL, json={"text":value})
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["word_count"] == len(value.split())
    assert data["character_count"] == len(value)
    assert "text" not in data


@pytest.mark.parametrize("value,code", [(None,422),(4,422),([],422),({"secret":1},422),
                                       ("",400),(" \n",400),("x "*5001,413),("x"*50001,413)])
def test_bad_text(client, value, code):
    response = client.post(URL, json={"text": value})
    assert response.status_code == code
    assert "secret" not in response.text
    assert response.json()["error_code"]


def test_missing(client):
    assert client.post(URL, json={}).status_code == 422
    assert client.post(URL, content=b"{", headers={"Content-Type":"application/json"}).status_code == 400
