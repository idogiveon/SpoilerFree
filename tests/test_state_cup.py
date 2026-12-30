"""גביע המדינה: ליגה ידנית לגמרי — הלוח מהבעלים, התקציר מכתבות ספורט 1."""
from fastapi.testclient import TestClient

import main

HTML = open("index.html", encoding="utf-8").read()
PAGE = """
<a href="/israeli-soccer/national-cup/article/1/">שמינית גמר הגביע: הפועל תל אביב מול מכבי פתח תקוה, כל הפרטים</a>
<a href="/israeli-soccer/national-cup/article/2/">צפו בתקציר הפועל תל אביב ניצחה את מכבי פתח תקוה ועלתה לרבע הגמר</a>
<a href="/israeli-soccer/national-cup/article/3/">הפועל ירושלים - מכבי חיפה: ההרכבים</a>
"""


def _serve(monkeypatch, body=PAGE):
    class R:
        status_code = 200
        text = body
    main._site_cache.clear()
    monkeypatch.setattr(main.requests, "get", lambda *a, **k: R())


def _link(home, away):
    w = main.LEAGUES["statecup"]["web_sources"][0]
    return main.find_web_highlight(w["scrape_pages"], w["link_pattern"],
                                   main._he_names(home), main._he_names(away),
                                   base=w["base"],
                                   must_say_highlight=w["must_say_highlight"])


def test_the_round_is_eight_games_of_sixteen_known_teams():
    rows = [r for r in main.MANUAL_FIXTURES["statecup"] if r[0] == 16]
    teams = [t for r in rows for t in (r[3], r[4])]
    assert len(rows) == 8 and len(set(teams)) == 16
    for t in teams:
        assert main.display_team(t, "he") != t, f"{t} בלי שם עברי"


def test_startup_puts_the_round_in_the_day_view_and_is_idempotent(db):
    main._apply_manual_leagues()
    main._apply_manual_leagues()
    c = TestClient(main.app)
    day = c.get("/matches/by_date/2027-01-12").json()["matches"]
    assert [(m["home_name"], m["time"]) for m in day if m["league_key"] == "statecup"] == [
        ("עירוני קריית שמונה", "19:00"), ("הפועל עכו", "19:15"),
        ("הפועל רמת גן", "19:45"), ("הפועל תל אביב", "20:00")]


def test_refreshing_needs_no_network_and_marks_the_league_fresh(db, monkeypatch):
    def boom(*a, **k):
        raise AssertionError("אין מה לשלוף")
    monkeypatch.setattr(main.requests, "get", boom)
    r = TestClient(main.app).get("/matches/statecup?refresh=true").json()
    assert r["count"] == 8 and r["stale"] is False


def test_a_preview_article_is_not_a_highlight(monkeypatch):
    _serve(monkeypatch)
    assert _link("Hapoel Tel-Aviv", "Maccabi Petah Tikva").endswith("/article/2/")
    assert _link("Hapoel Jerusalem", "Maccabi Haifa") is None


def test_no_link_yet_reads_as_not_uploaded(db, monkeypatch):
    """לא "מקור לליגה זו עדיין לא הוגדר" — יש מקור, הוא פשוט עוד לא פרסם."""
    _serve(monkeypatch, "")
    main._apply_manual_leagues()
    db.execute("UPDATE matches SET status='FINISHED' WHERE league_key='statecup'")
    db.commit()
    mid = db.execute("SELECT id FROM matches WHERE league_key='statecup'").fetchone()["id"]
    r = TestClient(main.app).get(f"/highlights/{mid}").json()
    assert r["has_web_source"] is True and r["web_links"] == []
    assert "!webBtns.length && !data.has_web_source" in HTML


def test_the_client_treats_it_as_a_cup_without_fetching():
    assert "MANUAL_CUPS = new Set(['statecup'])" in HTML
    assert "isCup(league) && !MANUAL_CUPS.has(league)" in HTML
