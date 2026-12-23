from datetime import date, timedelta

import pytest

import probability as pr
from retention import PRUNE_PATTERNS

C = pr.CONCEPTS[0]


def draft(line, heading=pr.PROBABILITY_SECTION):
    return f"## China AI Watch\n\nx\n\n{heading}\n\n{line}\n\n## The Big Picture\n\nEnd."


def concept(name):
    return next(c for c in pr.CONCEPTS if c.name == name)


def test_list_is_well_formed():
    assert len({c.name for c in pr.CONCEPTS}) == len(pr.CONCEPTS) > 20  # over four weeks of weekdays
    for c in pr.CONCEPTS:
        assert all(c) and " - " not in " ".join(c), c.name
        assert c.ask.endswith("?")
        # figures in the examples are always introduced as imagined ones
        assert "$" not in c.real_world or c.real_world.startswith("Imagine"), c.name


def test_worked_examples_add_up():
    assert (1000 - 20) * 5 // 100 == 49 and 49 + 20 == 69
    assert round(0.95 ** 10, 1) == 0.6
    assert 0.5 ** 3 == 1 / 8
    assert 50_000 / 10_000 == 5
    assert 99 * 10 == 990 and 2000 - 990 == 1010
    assert 20 * 5 / 100 == 1
    for name, bits in {
        "Base rates": ("1,000", "20", "49", "69"), "Small mistakes add up": ("95%", "10 steps", "60%"),
        "Sample size": ("1 of every 8",), "Rare does not mean never": ("10,000", "50,000", "about 5"),
        "Expected value": ("$10", "99", "$2,000", "$990", "$1,010"),
        "Trying many times until something works": ("20", "5%", "about one"),
    }.items():
        assert all(b in concept(name).real_world for b in bits), name


def test_reviewed_text_replaces_whatever_the_model_wrote():
    out = pr.insert_probability_section(draft("Made-up theory.\n\n**In today's news:** The voice agent story fits."), C)
    assert "Made-up theory" not in out and C.idea in out
    assert "**In today's news:** The voice agent story fits." in out
    assert out.count(pr.PROBABILITY_SECTION) == 1
    assert out.index("China AI Watch") < out.index(C.name) < out.index("## The Big Picture")


@pytest.mark.parametrize("line", ["**In today's news:** NONE", "**In today's news:** NONE.",
                                  "**In today's news:** Fails 40% of the time.", "", "**In today's news:**"])
def test_unusable_news_line_is_left_out(line):
    out = pr.insert_probability_section(draft(line), C)
    assert "In today's news" not in out and C.ask in out


def test_section_is_added_even_if_the_model_skipped_it():
    out = pr.insert_probability_section("## China AI Watch\n\nx\n\n## The Numbers Behind the News\n\ny\n\n## The Big Picture\n\nz", C)
    assert out.index("China") < out.index(C.name) < out.index("## The Numbers") < out.index("## The Big")
    assert C.name in pr.insert_probability_section("## Only\n\nx", C)


def test_rotates_through_every_concept_on_weekdays_despite_pruning(tmp_path, monkeypatch):
    class Clock(date):
        now = date(2026, 12, 24)
        @classmethod
        def today(cls):
            return cls.now
    monkeypatch.setattr(pr, "date", Clock)
    names = []
    while len(names) < len(pr.CONCEPTS) * 3:
        if Clock.now.weekday() < 5:
            c = pr.pick_concept(str(tmp_path))
            assert pr.pick_concept(str(tmp_path)) is c  # an unsaved run uses nothing up
            pr.record_concept(pr.insert_probability_section(draft(""), c), str(tmp_path))
            assert pr.pick_concept(str(tmp_path)) is c  # a same-day re-run repeats its pick
            names.append(c.name)
        Clock.now += timedelta(days=1)
    assert names == [c.name for c in pr.CONCEPTS] * 3
    assert not any((tmp_path / pr.USED_FILE).match(p) for p in PRUNE_PATTERNS)


def test_damaged_record_starts_again(tmp_path):
    for bad in ("{oops", "[1]"):
        (tmp_path / pr.USED_FILE).write_text(bad, encoding="utf-8")
        assert pr.pick_concept(str(tmp_path)) is pr.CONCEPTS[0]
