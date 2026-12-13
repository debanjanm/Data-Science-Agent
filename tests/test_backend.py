import io

from fastapi.testclient import TestClient

from backend.app.main import app

client = TestClient(app)

CSV = "x,y,label\n" + "\n".join(f"{i},{i % 3},{'a' if i % 2 else 'b'}" for i in range(60))


def _upload(target="label"):
    r = client.post(
        "/datasets/upload",
        files={"file": ("t.csv", io.BytesIO(CSV.encode()))},
        data={"target": target},
    )
    assert r.status_code == 200, r.text
    return r.json()["id"]


def test_health_and_builtin_list():
    assert client.get("/health").json() == {"status": "ok"}
    assert "iris" in client.get("/datasets/builtin").json()


def test_upload_profile_clean_train_predict():
    did = _upload()
    assert client.get(f"/datasets/{did}/profile").json()["schema"][0]["column"] == "x"
    assert client.post(f"/datasets/{did}/clean?dry_run=true").json()["applied"] is False
    train = client.post(f"/datasets/{did}/train", json={}).json()
    assert train["task_type"] == "classification" and train["leaderboard"]
    preds = client.post(f"/datasets/{did}/predict", json={"rows": [{"x": 5, "y": 2}]}).json()
    assert preds[0]["prediction"] in ("a", "b")


def test_errors():
    assert client.get("/datasets/nope/profile").status_code == 404
    assert client.post("/datasets/builtin/nope").status_code == 404
    bad = client.post(
        "/datasets/upload",
        files={"file": ("t.csv", io.BytesIO(CSV.encode()))},
        data={"target": "zzz"},
    )
    assert bad.status_code == 400
    did = _upload()
    assert client.post(f"/datasets/{did}/predict", json={"rows": []}).status_code == 409


def test_ask_requires_api_key(monkeypatch):
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    did = _upload()
    assert client.post(f"/datasets/{did}/ask", json={"question": "hi"}).status_code == 503
