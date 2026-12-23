import io
import logging
import sys
import time
from datetime import date, timedelta
from types import SimpleNamespace

import breach_watch as bw

ITEMS = [
    {"title": "Yazio data breach exposes personal data of 26.5 million users",
     "url": "https://example.com/yazio", "source": "DataBreaches.net", "date": "Dec 22, 2026",
     "summary": "The company confirmed the breach on Monday. Attackers used a stolen password to log in."},
    {"title": "AI tool pipeline abused", "url": "https://example.com/ai", "source": "The Hacker News",
     "date": "Dec 22, 2026", "summary": "A gang says it took 1,200 developer keys."},
]


def incident(**over):
    return {
        "indices": [0], "ai_related": False, "headline": "Diet app leaks user data",
        "what": "Personal data of 26.5 million users was exposed.",
        "how": "They logged in with a stolen password.", "how_quote": "used a stolen password to log in",
        "why": "One password can open everything.", "action": "Turn on two-step login.",
        "status": "confirmed", "status_quote": "The company confirmed the breach",
    } | over


def test_renders_with_link_source_and_date_from_the_item():
    out = bw.build_section([incident(url="https://evil.example")], ITEMS)
    assert out.startswith("## Breach Watch\n\n### Diet app leaks user data")
    assert "[Full report at DataBreaches.net](https://example.com/yazio)" in out and "evil" not in out
    assert "DataBreaches.net" in out and "Dec 22, 2026" in out
    # one row each, not run together on a line that wraps badly in the PDF
    assert (f"\n\n**Status:** {bw.STATUS_TEXT['confirmed']}\n\n**Source:** DataBreaches.net"
            "\n\n**Published:** Dec 22, 2026\n\n") in out
    assert "**What to do:** Turn on two-step login." in out


def test_drops_invented_or_altered_figures():
    for what in ("30 million users hit.", "26.5 billion users hit.", "About 26 million users hit."):
        assert bw.build_section([incident(what=what)], ITEMS) == ""
    assert bw.build_section([incident(action="Reset passwords every 90 days.")], ITEMS) == ""


def test_figures_written_in_words_are_dropped():
    for what in ("Twenty six point five million users hit.", "Over nine thousand files.", "Two hundred thousand hit."):
        assert bw.build_section([incident(what=what)], ITEMS) == ""
    assert bw.build_section([incident(what="Millions of users, and thousands of firms, were hit.")], ITEMS)


def test_figure_formatting_differences_are_accepted():
    assert bw._figures("1,200 keys, 26.5M users, 5 percent") == bw._figures("1200 keys, 26.5 million, 5%")


def test_unsupported_confirmation_is_downgraded():
    for quote in ("", "the CEO confirmed everything"):
        out = bw.build_section([incident(status_quote=quote)], ITEMS)
        assert bw.STATUS_TEXT["reported"] in out and bw.STATUS_TEXT["confirmed"] not in out


def test_attacker_claim_is_labelled():
    assert bw.STATUS_TEXT["claimed"] in bw.build_section([incident(status="claimed")], ITEMS)


def test_unsupported_method_is_replaced():
    out = bw.build_section([incident(how="A phishing email.", how_quote="phishing email sent")], ITEMS)
    assert "phishing" not in out and bw.HOW_UNKNOWN in out


def test_bad_indices_and_incomplete_entries_are_dropped():
    for bad in ([], [9], [-1], ["0"], None, [True]):
        assert bw.build_section([incident(indices=bad)], ITEMS) == ""
    assert bw.build_section([incident(why=""), "junk"], ITEMS) == ""


def test_ai_first_and_at_most_two():
    ai = incident(indices=[1], ai_related=True, headline="AI keys taken", what="1,200 keys.")
    out = bw.build_section([incident(), incident(headline="Second"), ai], ITEMS)
    assert out.count("### ") == 2
    assert out.index("AI keys taken") < out.index("Diet app")


def test_hyphens_do_not_become_pdf_bullets():
    assert " - " not in bw.build_section([incident(why="Passwords - even good ones - leak.")], ITEMS)


def test_section_opens_the_digest():
    text = "## Today's AI Snapshot\n\nHi.\n\n## Top Stories\n\n### A\n"
    out = bw.insert_section(text, "## Breach Watch\n\n### B\n")
    assert out.startswith("## Breach Watch\n\n### B\n\n## Today's AI Snapshot")
    assert out.endswith(text)
    assert bw.insert_section(text, "") == text


def test_recent_incidents_reads_only_this_section_on_previous_days(tmp_path):
    def save(day, name):
        (tmp_path / f"digest_{day:%Y%m%d}_1000.md").write_text(
            f"## Top Stories\n\n### Other\n\nhttps://example.com/other\n\n## Breach Watch\n\n"
            f"### {name}\n\n**Read more:** [Full report at X](https://example.com/{name})\n\n---\n\n"
            f"{bw.TABLE_HEADING}\n\n[List](https://example.com/list)\n\n## Next\n\n### No\n",
            encoding="utf-8")
    today = date.today()
    save(today, "today"); save(today - timedelta(days=1), "recent"); save(today - timedelta(days=20), "old")
    assert bw.recent_incidents(str(tmp_path)) == ({"https://example.com/recent"}, ["recent"])


def test_fetch_skips_old_undated_and_survives_a_failed_feed(monkeypatch):
    now = time.time()
    entry = lambda title, ts: {"title": title, "link": f"https://example.com/{title}",
                               "summary": "<b>Hi</b>", "published_parsed": ts and time.gmtime(ts)}

    def fake(url):
        if url == "bad":
            raise OSError("down")
        return SimpleNamespace(entries=[entry("new", now), entry("old", now - 9 * 86400), entry("undated", None)])

    monkeypatch.setattr(bw, "FEEDS", {"Good": "good", "Bad": "bad"})
    monkeypatch.setattr(bw, "parse_feed_with_retry", fake)
    items = bw.fetch_breach_news()
    assert [i["title"] for i in items] == ["new"] and items[0]["summary"] == "Hi"


def test_covered_urls_are_not_sent_to_the_model(monkeypatch, tmp_path):
    monkeypatch.setattr(bw, "recent_incidents", lambda d: ({i["url"] for i in ITEMS}, []))
    monkeypatch.setattr(bw, "fetch_breach_news", lambda: ITEMS)
    monkeypatch.setattr(bw, "generate_content_with_retry", lambda *a, **k: 1 / 0)
    assert bw.generate_breach_watch("key", str(tmp_path)) == ""


def test_names_every_outlet_but_links_the_main_report():
    out = bw.build_section([incident(indices=[0, 1])], ITEMS)
    assert "DataBreaches.net, The Hacker News" in out
    assert "example.com/yazio" in out and "example.com/ai" not in out


def test_run_digest_adds_section_and_survives_its_failure(monkeypatch, tmp_path):
    # run_digest re-wraps stdout/stderr on import, which would close pytest's
    # own streams, and opens the log file; give it throwaway ones instead.
    # It also loads .env, whose real settings would leak into other tests.
    import dotenv
    import logging_setup
    monkeypatch.setattr(dotenv, "load_dotenv", lambda *a, **k: False)
    monkeypatch.setattr(logging_setup, "setup_logging", lambda: logging.getLogger("test_run_digest"))
    monkeypatch.setattr(sys, "stdout", io.TextIOWrapper(io.BytesIO(), encoding="utf-8"))
    monkeypatch.setattr(sys, "stderr", io.TextIOWrapper(io.BytesIO(), encoding="utf-8"))
    monkeypatch.delitem(sys.modules, "run_digest", raising=False)
    import run_digest as rd
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("XAI_API_KEY", "x")
    for name in ("SMTP_USER", "SMTP_PASS", "EMAIL_TO"):
        monkeypatch.setenv(name, "")
    item = {"title": "t", "source": "s", "url": "https://example.com/t", "summary": "", "score": 1}
    monkeypatch.setattr(rd, "fetch_all", lambda: [item])
    monkeypatch.setattr(rd, "rank_items", lambda items, key: items)
    monkeypatch.setattr(rd, "generate_digest", lambda *a, **k: "## Top Stories\n\n### A\n\n## Also Worth Knowing\n")
    monkeypatch.setattr(rd, "send_windows_notification", lambda *a: None)
    monkeypatch.setattr(rd, "is_friday", lambda: False)
    monkeypatch.setattr(rd, "record_concept", lambda text: None)
    saved = []
    monkeypatch.setattr(rd, "save_digest", lambda text: saved.append(text) or "x.md")

    monkeypatch.setattr(rd, "generate_breach_watch", lambda key: "## Breach Watch\n\n### B\n")
    monkeypatch.setattr(rd, "generate_asia_table", lambda: "### Asia table\n")
    rd.main()
    monkeypatch.setattr(rd, "generate_breach_watch", lambda key: 1 / 0)
    rd.main()
    assert saved[0].startswith("## Breach Watch") and "## Also Worth Knowing" in saved[0]
    assert saved[0].index("### B") < saved[0].index("### Asia table") < saved[0].index("## Top Stories")
    assert saved[1].startswith("## Breach Watch\n\n### Asia table")  # the table doesn't need an incident
    monkeypatch.setattr(rd, "generate_asia_table", lambda: 1 / 0)
    rd.main()
    assert saved[2].startswith("## Top Stories")
