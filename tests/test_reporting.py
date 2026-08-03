import json

import server


def test_search_all_accounts_returns_json(monkeypatch):
    monkeypatch.setattr(server.db, "list_accounts", lambda: ["a@example.com", "b@example.com"])

    def fake_search(account, query, max_results):
        return [{
            "account": account,
            "id": f"{account}-1",
            "thread_id": "thread-1",
            "subject": "Interview request",
            "from": "vendor@example.com",
            "to": account,
            "date": "Mon, 03 Aug 2026 10:00:00 -0400",
            "snippet": "Please share availability",
        }], None

    monkeypatch.setattr(server, "_search_one_account", fake_search)

    payload = json.loads(server.search_all_accounts("interview"))

    assert payload["accounts_checked"] == ["a@example.com", "b@example.com"]
    assert payload["total_found"] == 2
    assert payload["errors"] == {}
    assert payload["messages"][0]["account"] == "a@example.com"


def test_weekly_pipeline_report_groups_categories(monkeypatch):
    monkeypatch.setattr(server.db, "list_accounts", lambda: ["owner@example.com"])

    def fake_search(account, query, max_results):
        if "interview" in query:
            return [{
                "account": account,
                "id": "msg-1",
                "thread_id": "thread-1",
                "subject": "Interview",
                "from": "client@example.com",
                "to": account,
                "date": "Mon, 03 Aug 2026 10:00:00 -0400",
                "snippet": "Interview tomorrow",
            }], None
        return [], None

    monkeypatch.setattr(server, "_search_one_account", fake_search)

    payload = json.loads(server.weekly_pipeline_report(days=7))

    assert payload["period"] == "newer_than:7d"
    assert payload["summary"]["interviews"] == 1
    assert payload["categories"]["interviews"]["messages"][0]["id"] == "msg-1"
    assert "owner_summary" in payload
