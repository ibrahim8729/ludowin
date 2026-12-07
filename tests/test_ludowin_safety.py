import os
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

# Keep module-import initialization isolated from any real Railway database.
os.environ["ADMIN_PASSWORD"] = "test-only-admin-password"
os.environ["ADMIN_USER"] = "admin"
os.environ["DB_PATH"] = str(Path(tempfile.gettempdir()) / "ludowin-test-import.db")

import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest
from fastapi.testclient import TestClient
import main


@pytest.fixture()
def app_client(tmp_path, monkeypatch):
    db_path = tmp_path / "ludowin-test.db"
    monkeypatch.setattr(main, "DB", str(db_path))
    main.init()
    main.ensure_match_schema()
    with TestClient(main.app) as client:
        yield client, db_path


def setup_admin_and_players(client):
    login = client.post("/api/admin/login", json={
        "phone": "admin", "password": "test-only-admin-password"
    })
    assert login.status_code == 200
    key = login.json()["admin_key"]
    headers = {"x-admin-key": key}

    players = []
    for name, phone in (("Player One", "01711111111"), ("Player Two", "01722222222")):
        r = client.post("/api/signup", json={
            "username": name, "phone": phone, "password": "pass123"
        })
        assert r.status_code == 200
        players.append(r.json()["token"])

    game = client.post("/api/admin/games", headers=headers, json={
        "name": "Test Ludo", "join_fee": 50, "winning_price": 80, "app_fee": 20
    })
    assert game.status_code == 200
    game_id = game.json()["id"]

    request_ids = []
    for token, trx in zip(players, ("FAKETEST123456", "FAKETEST654321")):
        r = client.post("/api/deposit", headers={"Authorization": f"Bearer {token}"}, json={
            "amount": 100, "method": "bkash", "wallet": "01733333333", "trx": trx
        })
        assert r.status_code == 200
        history = client.get("/api/admin/requests", headers=headers).json()
        request_ids.append(next(x["id"] for x in history if x["trx"] == trx))
    for rid in request_ids:
        assert client.post(f"/api/admin/requests/{rid}", headers=headers,
                           json={"action": "approve"}).status_code == 200
    return headers, players, game_id, request_ids


def balance(client, token):
    return client.get("/api/me", headers={"Authorization": f"Bearer {token}"}).json()["balance"]


def test_wallet_approval_is_idempotent_and_duplicate_txid_rejected(app_client):
    client, _ = app_client
    headers, players, _, request_ids = setup_admin_and_players(client)

    duplicate = client.post("/api/deposit", headers={"Authorization": f"Bearer {players[0]}"}, json={
        "amount": 100, "method": "bkash", "wallet": "01733333333", "trx": "FAKETEST123456"
    })
    assert duplicate.status_code == 409

    replay = client.post(f"/api/admin/requests/{request_ids[0]}", headers=headers,
                         json={"action": "approve"})
    assert replay.status_code == 409
    assert balance(client, players[0]) == 110


def test_matchmaking_refund_and_exit_settlement_exactly_once(app_client, monkeypatch):
    client, db_path = app_client
    headers, players, game_id, _ = setup_admin_and_players(client)
    p1, p2 = players

    first = client.post("/api/matches/join", headers={"Authorization": f"Bearer {p1}"},
                        json={"game_id": game_id})
    assert first.status_code == 200 and first.json()["status"] == "waiting"
    again = client.post("/api/matches/join", headers={"Authorization": f"Bearer {p1}"},
                        json={"game_id": game_id})
    assert again.json()["match_id"] == first.json()["match_id"]

    second = client.post("/api/matches/join", headers={"Authorization": f"Bearer {p2}"},
                         json={"game_id": game_id})
    match_id = first.json()["match_id"]
    assert second.status_code == 200 and second.json()["match_id"] == match_id
    assert second.json()["status"] == "matched"
    assert balance(client, p1) == 60
    assert balance(client, p2) == 60

    leave = client.post(f"/api/matches/{match_id}/leave",
                        headers={"Authorization": f"Bearer {p1}"})
    assert leave.status_code == 200 and leave.json()["status"] == "cancelled"
    assert balance(client, p1) == 110
    assert balance(client, p2) == 110
    # A second leave must not issue a second refund.
    replay_leave = client.post(f"/api/matches/{match_id}/leave",
                               headers={"Authorization": f"Bearer {p1}"})
    assert replay_leave.status_code == 200
    assert balance(client, p1) == 110
    assert balance(client, p2) == 110

    # New match: a real first move followed by exit awards the opponent once.
    a = client.post("/api/matches/join", headers={"Authorization": f"Bearer {p1}"},
                    json={"game_id": game_id}).json()
    b = client.post("/api/matches/join", headers={"Authorization": f"Bearer {p2}"},
                    json={"game_id": game_id}).json()
    match_id = a["match_id"]
    assert b["match_id"] == match_id
    monkeypatch.setattr(main.secrets, "randbelow", lambda n: 5)  # deterministic test six
    rolled = client.post(f"/api/matches/{match_id}/roll",
                         headers={"Authorization": f"Bearer {p1}"})
    assert rolled.status_code == 200 and rolled.json()["dice"] == 6
    moved = client.post(f"/api/matches/{match_id}/move?token_index=0",
                        headers={"Authorization": f"Bearer {p1}"})
    assert moved.status_code == 200

    quit_match = client.post(f"/api/matches/{match_id}/leave",
                             headers={"Authorization": f"Bearer {p1}"})
    assert quit_match.status_code == 200 and quit_match.json()["winner_id"] is not None
    assert balance(client, p1) == 60
    assert balance(client, p2) == 140
    # Completed match cannot pay again.
    again = client.post(f"/api/matches/{match_id}/leave",
                        headers={"Authorization": f"Bearer {p1}"})
    assert again.status_code == 200
    assert balance(client, p2) == 140

    with main.db() as conn:
        assert conn.execute("SELECT COUNT(*) FROM platform_ledger WHERE match_id=?", (match_id,)).fetchone()[0] == 1
        assert conn.execute("SELECT payout_done FROM matches WHERE id=?", (match_id,)).fetchone()[0] == 1


def test_legacy_waiting_match_expires_using_created_timestamp(app_client):
    client, _ = app_client
    headers, players, game_id, _ = setup_admin_and_players(client)
    token = players[0]
    waiting = client.post("/api/matches/join", headers={"Authorization": f"Bearer {token}"},
                          json={"game_id": game_id}).json()
    old = (datetime.utcnow() - timedelta(minutes=11)).isoformat()
    with main.db() as conn:
        conn.execute("UPDATE matches SET updated=NULL,created=? WHERE id=?", (old, waiting["match_id"]))
    active = client.get("/api/matches/active", headers={"Authorization": f"Bearer {token}"})
    assert active.status_code == 200 and active.json()["match_id"] is None
    with main.db() as conn:
        status = conn.execute("SELECT status FROM matches WHERE id=?", (waiting["match_id"],)).fetchone()[0]
    assert status == "cancelled"


def test_admin_session_is_12_hours_and_offer_sync(app_client):
    client, _ = app_client
    headers, _, _, _ = setup_admin_and_players(client)
    with main.db() as conn:
        row = conn.execute("SELECT expires_at,created FROM admin_sessions").fetchone()
    created = datetime.fromisoformat(row["created"])
    expires = datetime.fromisoformat(row["expires_at"])
    assert timedelta(hours=11, minutes=59) <= expires - created <= timedelta(hours=12, seconds=1)

    created_offer = client.post("/api/admin/offers", headers=headers, json={
        "title": "Test offer", "description": "Test only", "expires_at": ""
    })
    assert created_offer.status_code == 200
    public = client.get("/api/offers")
    assert any(x["title"] == "Test offer" for x in public.json())


def test_customer_and_admin_use_custom_dialogs_and_home_shortcuts():
    customer = Path("static/index.html").read_text(encoding="utf-8")
    admin = Path("static/admin.html").read_text(encoding="utf-8")
    import re
    for source in (customer, admin):
        assert not re.search(r"\b(?:alert|confirm|prompt)\s*\(", source)
    assert 'onclick="go(\'wallet\');showMoney(\'deposit\')"' in customer
    assert 'onclick="go(\'wallet\');showMoney(\'withdraw\')"' in customer
    assert "leaveLiveMatch()" in customer
