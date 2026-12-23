from datetime import date, timedelta

import pytest

import asia_breaches as ab


def ago(days):
    return f"{date.today() - timedelta(days=days):%Y-%m-%d}"


def incident(org="Shop", country="JP", days=1, records=None, url="https://www.securityweek.com/a", **over):
    return {"org_name": org, "org_country": country, "disclosed_date": ago(days), "first_seen": ago(days),
            "evidence_level": "press_report", "records_affected": records, "sources": [{"url": url}]} | over


def test_counts_and_most_recent():
    out = ab.build_table([
        incident("Old", days=20), incident("New", days=2, records=2_240_000),
        incident("Clinic", "HK", days=5, records=7_500), incident("Bank", "HK", days=3),
        incident("Ancient", days=31), incident("Elsewhere", "US"),
    ])
    day = date.today() - timedelta(days=2)
    assert f"| Japan | 1 | 2 | [New](https://www.securityweek.com/a) | {day.day} {day:%b} | 2.2 million |" in out
    assert "| Hong Kong | 2 | 2 | [Bank]" in out and "| Not stated |" in out
    assert "| **Total** | **3** | **4** |" in out
    assert out.index("Hong Kong") < out.index("Japan")
    assert "Ancient" not in out and "Elsewhere" not in out
    assert ab.HOME_URL in out and ab.LICENCE_URL in out  # both required by the licence


@pytest.mark.parametrize("over", [
    {"evidence_level": "actor_claimed"}, {"url": "https://infosec.exchange/@x/1"},
    {"url": "https://securityweek.com.evil.example/a"}, {"url": "http://www.securityweek.com/a"},
    {"url": "https://www.securityweek.com/a)[x](https://evil.example"}, {"sources": None},
    {"disclosed_date": None}, {"disclosed_date": ago(-3)}, {"org_name": None},
])
def test_untrusted_or_unusable_entries_are_left_out(over):
    assert ab.recent_breaches([incident(**over)]) == []


def test_same_organisation_is_counted_once():
    got = ab.recent_breaches([
        incident("Konami Style Japan", days=4, records=2_240_000), incident("Konami", days=1),
        incident("Konami", "KR"), incident("Kurly"),
    ])
    assert sorted((b["org"], b["market"]) for b in got) == [
        ("Konami", "Japan"), ("Konami", "South Korea"), ("Kurly", "Japan")]
    assert next(b for b in got if b["market"] == "Japan" and b["org"] == "Konami")["records"] == 2_240_000


def test_claimed_figures_are_not_shown_as_fact():
    got = ab.recent_breaches([incident(records=9, summary="A threat actor claimed to be selling 9 records.")])
    assert got[0]["records"] is None


def test_no_table_when_the_dataset_stops_updating_or_is_empty():
    assert ab.build_table([incident(days=ab.STALE_AFTER_DAYS + 1)]) == ""
    assert ab.build_table([]) == ""


def test_only_on_mondays(monkeypatch):
    class Clock(date):
        now = None
        @classmethod
        def today(cls):
            return cls.now
    monkeypatch.setattr(ab, "date", Clock)
    monkeypatch.setattr(ab, "fetch_incidents", lambda: ["data"])
    monkeypatch.setattr(ab, "build_table", lambda data: "table")
    shown = []
    for day in range(21, 28):  # Monday 21 to Sunday 27 December 2026
        Clock.now = date(2026, 12, day)
        shown.append(ab.generate_asia_table())
    assert shown == ["table"] + [""] * 6


def test_markup_in_names_cannot_break_the_table():
    out = ab.build_table([incident("A|B](x) *C*")])
    assert "| [AB(x) C](" in out


def test_table_renders_to_a_real_pdf(tmp_path):
    from email_sender import md_to_pdf
    long_name = "Llanfairpwllgwyngyllgogerychwyrndrobwllllantysiliogogogoch " * 2
    md = "## Breach Watch\n\n" + ab.build_table([
        incident(long_name, "PH", records=25_410_000), incident(records=5), incident("Bank", "HK")])
    assert md_to_pdf(md, tmp_path / "t.pdf") and (tmp_path / "t.pdf").stat().st_size > 1000


def test_table_becomes_a_styled_table_in_the_pdf_html():
    from email_sender import _body_html
    html = _body_html(ab.build_table([incident()]))
    assert html.count("<tr>") == 3 and html.count("width=") == 19 and 'class="data-table"' in html
