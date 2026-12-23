"""Probability in Practice — one probability idea a day, and why it matters
for judging AI.

The explanations are a fixed, human-reviewed list. Any figures in them are
worked examples introduced with "Imagine", never claims about real products,
and the arithmetic is checked in tests/test_probability.py. The digest model
adds only the "In today's news" line, which is dropped if it isn't usable.
"""

import json
import re
from datetime import date
from pathlib import Path
from typing import NamedTuple

PROBABILITY_SECTION = "## Probability in Practice"
NO_LINK = "NONE"
USED_FILE = "probability_used.json"  # not matched by retention.PRUNE_PATTERNS


class Concept(NamedTuple):
    name: str  # also identifies the concept in saved digests, so keep it unique
    idea: str
    in_ai: str
    real_world: str
    ask: str


CONCEPTS = [
    Concept("AI predicts, it does not look up",
        "A probability distribution is a list of possible outcomes with a likelihood attached to each one.",
        "A chatbot writes by estimating which word is likely to come next, choosing one, and repeating. It is producing a likely answer, not fetching a stored fact.",
        "That is why a reply can read perfectly and still be wrong. Treat it like a draft from a fluent new colleague: useful, but check names, dates and figures.",
        "Is this answer backed by a source, or does it only sound likely?"),
    Concept("Base rates",
        "How common something is to begin with changes what an alarm means.",
        "A detector can be accurate and still be wrong most of the times it raises a flag, if what it looks for is rare.",
        "Imagine 1,000 job applications, 20 of them fake. A tool catches all 20 but also wrongly flags 5 in every 100 genuine ones, which is 49 people. Of 69 flagged applicants, 49 did nothing wrong.",
        "Out of everyone the tool flags, how many are real cases?"),
    Concept("Calibration",
        "A forecaster is well calibrated if the things they call 70% likely happen about 70% of the time.",
        "AI systems often attach a confidence score to an answer. The score helps only if it matches how often the system is actually right.",
        "Weather forecasters improve because the next day proves them right or wrong. Do the same with an AI tool: record its confident answers for a month and count how many were correct.",
        "When this system says it is sure, how often is it right?"),
    Concept("Small mistakes add up",
        "When every step must go right, the chances multiply, so a long chain is weaker than any single link.",
        "AI agents carry out many steps in a row. A small error rate at each step can become a large one by the end.",
        "Imagine an agent that gets each step right 95% of the time, with each step independent of the others. Over 10 steps, the whole task succeeds only about 60% of the time. Checkpoints along the way matter more than one check at the end.",
        "How many steps run before a person checks the work?"),
    Concept("False alarms and missed cases",
        "Every yes-or-no decision can fail in two ways: raising an alarm for nothing, or missing the real thing. Reducing one usually increases the other.",
        "Whoever sets up an AI filter chooses where to draw the line, so the setting is a business decision and not only a technical one.",
        "A strict spam filter hides a client's email, and a loose one lets a scam through. In hiring, a strict screen quietly rejects good people, and nobody sees the mistake.",
        "Which mistake costs us more, and who chose the setting?"),
    Concept("Sample size",
        "A few results can look impressive by luck alone. More results give a steadier picture.",
        "Product demos show a handful of successes. They say little about how a tool behaves across thousands of ordinary cases.",
        "Imagine flipping a fair coin three times. It lands heads every time in 1 of every 8 attempts, with no skill involved. Three good answers from an AI tool are encouraging, not proof.",
        "How many cases was this tested on, and were they like ours?"),
    Concept("Updating your beliefs",
        "Good judgement starts with a reasonable estimate and adjusts it as evidence arrives. Statisticians call this Bayesian thinking.",
        "Many AI systems work this way, for example a spam filter that becomes more suspicious with each warning sign it finds in a message.",
        "One poor interview answer should lower your view of a strong candidate a little, not erase their record. Likewise, one bad AI answer is a reason to test more, not to abandon the tool.",
        "How much should this one piece of evidence change my mind?"),
    Concept("Rare does not mean never",
        "An unlikely event becomes almost certain when there are enough chances for it to happen.",
        "An AI system used by millions of people will meet its rarest failures every day, even if a tester never sees one.",
        "Imagine an assistant that makes a serious mistake once in every 10,000 emails. A company that sends 50,000 emails a day should expect about 5 a day. Plan for the mistake instead of hoping to avoid it.",
        "At our volume, how often will the rare failure happen?"),
    Concept("Biased samples",
        "If the examples you study are not typical, your conclusions will not be typical either, however many examples you have.",
        "AI learns from the data it is given. If some groups or situations are missing from that data, its results for them will be less reliable.",
        "A hiring tool trained on a company's past hires learns who was chosen before, not who would have done well. More data of the same kind repeats the pattern.",
        "Who or what is missing from the data?"),
    Concept("Correlation is not causation",
        "Two things can move together without one causing the other.",
        "AI is very good at finding patterns, but a pattern does not tell you what would happen if you changed something.",
        "Ice cream sales and sunburn rise together because of sunny weather. In the same way, if staff who use AI tools perform better, the tools may help, or the strongest staff may simply adopt them first.",
        "What else could explain this pattern?"),
    Concept("Why the same question gets different answers",
        "A random process can give different results each time, even when nothing about it has changed.",
        "Chatbots usually choose among several likely words with a touch of randomness, which keeps the writing natural but makes answers vary.",
        "Before relying on an AI answer for something important, ask the same question several times. If the answers disagree, that tells you how uncertain the system is.",
        "Would I get the same answer if I asked again?"),
    Concept("Expected value",
        "To compare choices under uncertainty, weigh each outcome by how likely it is, not only by how good or bad it is.",
        "A tool that is usually right can still be a poor choice if its rare mistakes are very expensive.",
        "Imagine a tool that saves $10 on each of 99 tasks and causes a $2,000 loss on the 100th. It saved $990 and still left you $1,010 worse off.",
        "What does it cost when this goes wrong, and how often will it?"),
    Concept("Relative and absolute risk",
        "\"Cuts the risk in half\" can describe a huge change or a tiny one, depending on where you started.",
        "AI announcements often quote improvements as percentages without giving the starting point.",
        "Imagine errors falling from 2 in every 1,000 cases to 1 in every 1,000. That is a 50% cut, and also just one fewer error per 1,000 cases. Both are true, but only the second tells you what will change.",
        "Half of what?"),
    Concept("Margin of error",
        "A measured score is an estimate, so small differences between two scores may be noise.",
        "AI models are ranked on standard tests, and a narrow lead may disappear if the test is run again with different questions.",
        "Opinion polls publish a margin of error for this reason. When two products are nearly level, choose on price, support and fit instead of the ranking.",
        "Is this gap bigger than the normal wobble in the test?"),
    Concept("Trying many times until something works",
        "If you test enough ideas, one will look successful by luck.",
        "Teams may try many versions of an AI system and report the best one, so its first score is often flattering.",
        "Imagine testing 20 useless tools, each with a 5% chance of looking good by luck. You should expect about one of them to look like a winner. Test the winner again on fresh cases before you buy.",
        "How many versions were tried before this result?"),
    Concept("Memorising is not learning",
        "A model can fit past examples so closely that it fails on new ones. This is called overfitting.",
        "An AI system may score well on questions it has effectively seen before and stumble on your own cases.",
        "A student who memorises last year's exam paper looks brilliant until the questions change. Try AI tools on your own recent work, not on the seller's examples.",
        "Was it tested on examples it had never seen?"),
    Concept("Are the checks really independent?",
        "Two opinions add confidence only if they do not share the same blind spots.",
        "Asking one AI to check another similar AI gives less protection than it seems, because both may have learned from the same material and make the same mistake.",
        "Two references written by the same friend are really one reference. A person, a different source or a simple rule makes a better second check.",
        "Would the checker make the same mistake?"),
    Concept("When the world changes",
        "Predictions rest on the past looking like the future.",
        "An AI system trained on yesterday's data can lose accuracy without warning when customers, prices or rules change.",
        "A salary guide built before a hiring freeze is still neat and still precise, but wrong. Put a review date on every AI tool, as you would on a contract.",
        "When was this last checked against current results?"),
    Concept("Averages hide differences",
        "One overall figure can hide very different results for different groups.",
        "An AI system can perform well on average and poorly for one language, accent or region.",
        "A river that is shallow on average can still have a deep middle. If your clients write in Cantonese and English, check the results for each language separately.",
        "How does it perform for the people we serve?"),
    Concept("Survivorship bias",
        "If you look only at the winners, you miss what the losers had in common with them.",
        "Success stories about AI come from the projects that worked. The failed ones rarely publish a case study.",
        "Copying the habits of three famous founders ignores everyone who had the same habits and failed. Ask sellers about customers who left as well as those who stayed.",
        "Where are the cases that did not work out?"),
    Concept("Regression to the mean",
        "An unusually good or bad result tends to be followed by a more ordinary one, because luck rarely repeats.",
        "A new AI tool introduced after a terrible month may get the credit for a recovery that was coming anyway.",
        "The top salesperson of one quarter is often closer to average the next. Compare several months before and after a change, not just the worst one and the next one.",
        "Would this have improved without the tool?"),
    Concept("Context changes the odds",
        "The chance of something depends on what you already know. This is called conditional probability.",
        "It is why clear instructions work. Each detail you give an AI makes suitable answers more likely and unsuitable ones less likely.",
        "\"Write a job advert\" could mean anything. Adding the role, the reader, the tone and the length narrows the possibilities before the first word is written.",
        "What does the AI not know that would change its answer?"),
    Concept("The law of large numbers",
        "One result is unpredictable, but the average of many similar results settles down.",
        "This is why AI is best judged on its record over many tasks, not on one brilliant or embarrassing answer.",
        "A casino cannot predict one spin but can rely on the average of a million. Track an AI tool's results over weeks before you expand it or drop it.",
        "Am I judging a track record or a single moment?"),
    Concept("Likely is not certain",
        "A 90% chance still fails one time in ten, and one failure does not prove that the forecast was wrong.",
        "AI predictions are often shown as plain yes-or-no answers, which hides the uncertainty behind them.",
        "Carrying an umbrella on a day with a 30% chance of rain is sensible even if it stays dry. Judge a decision by what was known at the time, not only by how it turned out.",
        "What will we do if the less likely outcome happens?"),
]

_NEWS_LINE = re.compile(r"^\*{0,2}In today['’]s news:\*{0,2}[ \t]*(.+?)[ \t]*$", re.M | re.I)


def _section(text: str) -> str:
    return text.partition(PROBABILITY_SECTION)[2].split("\n## ", 1)[0]


def _load_used(output_dir: str) -> dict[str, str]:
    try:
        used = json.loads((Path(output_dir) / USED_FILE).read_text(encoding="utf-8"))
        return {str(k): str(v) for k, v in used.items()}
    except (OSError, ValueError, AttributeError):
        return {}


def pick_concept(output_dir: str = "output") -> Concept:
    """The concept shown longest ago, never-shown ones first in list order.
    A re-run on the same day repeats its pick."""
    used = _load_used(output_dir)
    today = f"{date.today():%Y%m%d}"
    return min(CONCEPTS, key=lambda c: (used.get(c.name) != today, used.get(c.name, "")))


def record_concept(digest_text: str, output_dir: str = "output") -> None:
    """Remember the concept in a saved digest. Kept in its own file because a
    full cycle outlasts the 30 days that digests are kept."""
    match = re.search(r"(?m)^### (.+)$", _section(digest_text))
    if match:
        used = _load_used(output_dir) | {match.group(1).strip(): f"{date.today():%Y%m%d}"}
        (Path(output_dir) / USED_FILE).write_text(json.dumps(used, indent=2, ensure_ascii=False), encoding="utf-8")


def _news_line(section: str) -> str:
    """The model's link to today's news, or "" if missing or not usable. No
    digits are allowed, so it can't add figures nobody has checked."""
    match = _NEWS_LINE.search(section)
    line = match.group(1).strip("*[] ") if match else ""
    if not line or line.upper().startswith(NO_LINK) or re.search(r"\d", line):
        return ""
    return line.replace(" - ", " – ")


def insert_probability_section(digest_text: str, concept: Concept) -> str:
    """Swap the model's draft section for the reviewed text plus its news
    line. Placed before the Numbers section or The Big Picture."""
    news = _news_line(_section(digest_text))
    parts = [p for p in re.split(r"(?m)^(?=## )", digest_text) if not p.startswith(PROBABILITY_SECTION)]
    section = (
        f"{PROBABILITY_SECTION}\n\n### {concept.name}\n\n"
        f"**The idea:** {concept.idea}\n\n"
        f"**Why it matters in AI:** {concept.in_ai}\n\n"
        f"**In the real world:** {concept.real_world}\n\n"
        + (f"**In today's news:** {news}\n\n" if news else "")
        + f"**A question to ask:** {concept.ask}\n\n"
    )
    at = next((i for i, p in enumerate(parts)
               if p.startswith(("## The Numbers Behind the News", "## The Big Picture"))), len(parts))
    if at and not parts[at - 1].endswith("\n\n"):
        parts[at - 1] = parts[at - 1].rstrip("\n") + "\n\n"
    return "".join(parts[:at] + [section] + parts[at:])
