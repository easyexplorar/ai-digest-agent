def test_prompt_has_numbers_section_before_big_picture():
    from digest import DIGEST_PROMPT
    from tracker import NUMBERS_SECTION
    assert NUMBERS_SECTION in DIGEST_PROMPT
    assert DIGEST_PROMPT.index(NUMBERS_SECTION) < DIGEST_PROMPT.index("## The Big Picture")
    assert "{recent_concepts}" in DIGEST_PROMPT


def test_drops_unfilled_numbers_section_with_header():
    from digest import _drop_bad_numbers_section
    text = (
        "## China AI Watch\n\n- **Lab:** text\n\n"
        "## The Numbers Behind the News\nNo headline numbers worth unpacking today.\n\n"
        "## The Big Picture\n\nSummary.\n"
    )
    out = _drop_bad_numbers_section(text)
    assert "Numbers Behind" not in out
    assert "## China AI Watch" in out and "## The Big Picture\n\nSummary." in out


def test_keeps_filled_numbers_section():
    from digest import _drop_bad_numbers_section
    text = (
        "## The Numbers Behind the News\n\n**Concept:** Base rates\n\n"
        "**The number:** 95%.\n\n## The Big Picture\n\nSummary.\n"
    )
    assert _drop_bad_numbers_section(text) == text


def test_drops_numbers_section_with_invented_threshold():
    from digest import _drop_bad_numbers_section
    text = (
        "## The Numbers Behind the News\n\n**Concept:** Daily price move\n\n"
        "**The number:** ARM rose 2.8% and ORCL rose 3.0% (market data).\n\n"
        "**What it really tells you:** A gain of roughly 3.0% is common.\n\n"
        "**How to read claims like this:** Treat any one-day move under 5% as noise.\n\n"
        "## The Big Picture\n\nSummary.\n"
    )
    assert "Numbers Behind" not in _drop_bad_numbers_section(text)


def test_keeps_numbers_section_that_reuses_quoted_figure():
    from digest import _drop_bad_numbers_section
    text = (
        "## The Numbers Behind the News\n\n**Concept:** Base rates\n\n"
        "**The number:** The model flagged 95% of fraud cases.\n\n"
        "**What it really tells you:** Catching 95% of fraud says nothing about false alarms.\n\n"
        "**How to read claims like this:** Ask how often it is wrong, not just right.\n\n"
        "## The Big Picture\n\nSummary.\n"
    )
    assert _drop_bad_numbers_section(text) == text


def test_removed_sections_are_gone_from_the_prompt():
    from digest import DIGEST_PROMPT
    for gone in ("Capital Markets", "Skills Gap", "market data", "stock", "Frontier Voices"):
        assert gone not in DIGEST_PROMPT


def test_generate_digest_fills_in_the_reviewed_probability_text(monkeypatch):
    from types import SimpleNamespace as NS
    import digest
    from probability import CONCEPTS
    sent = {}
    reply = ("## China AI Watch\n\nx\n\n## Probability in Practice\n\n**In today's news:** It fits.\n\n"
             "## The Big Picture\n\nEnd.")

    def fake(client, **kw):
        sent["prompt"] = kw["messages"][0]["content"]
        return NS(choices=[NS(message=NS(content=reply))])

    monkeypatch.setattr(digest, "generate_content_with_retry", fake)
    out = digest.generate_digest([], "key", concept=CONCEPTS[1])
    assert CONCEPTS[1].name in sent["prompt"] and CONCEPTS[1].real_world in out
    assert out.index("China AI Watch") < out.index("It fits.") < out.index("The Big Picture")
