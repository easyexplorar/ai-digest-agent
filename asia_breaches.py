"""Recent data breaches in Asia — the statistics table that closes Breach Watch
in Monday's digest.

Counted in code, never by a model, from Breach Vectors: a public GitHub
dataset of breach reports, rebuilt daily (github.com/thesubtlety/breach-tracker,
CC BY-SA 4.0: credit and share-alike required). Attackers' unproven claims,
social-media-only reports and repeat entries are left out.
"""

import re
from datetime import date, datetime, timedelta
from urllib.parse import urlparse

import requests

TABLE_HEADING = "### Recent data breaches in Asia"
DATA_URL = "https://www.thesubtlety.com/breach-tracker/incidents.json"
HOME_URL = "https://github.com/thesubtlety/breach-tracker"
LICENCE_URL = "https://creativecommons.org/licenses/by-sa/4.0/"
STALE_AFTER_DAYS = 7  # the dataset is one person's project; drop the table if it stops

MARKETS = {
    "HK": "Hong Kong", "CN": "Mainland China", "JP": "Japan", "KR": "South Korea",
    "TW": "Taiwan", "SG": "Singapore", "IN": "India", "ID": "Indonesia",
    "MY": "Malaysia", "TH": "Thailand", "VN": "Vietnam", "PH": "Philippines",
}
# An entry counts only if one of these outlets reported it.
TRUSTED_OUTLETS = {
    "beyondmachines.net", "bleepingcomputer.com", "bloomberg.com", "channelnewsasia.com",
    "cyberscoop.com", "darkreading.com", "databreaches.net", "hongkongfp.com",
    "japantimes.co.jp", "koreaherald.com", "krebsonsecurity.com", "reuters.com", "scmp.com",
    "securityweek.com", "straitstimes.com", "techcrunch.com", "therecord.media", "theregister.com",
}


def fetch_incidents() -> list[dict]:
    response = requests.get(DATA_URL, headers={"User-Agent": "ai-digest-agent"}, timeout=60)
    response.raise_for_status()
    data = response.json()
    return data if isinstance(data, list) else data["incidents"]


def _trusted_link(incident: dict) -> str | None:
    for source in incident.get("sources") or []:
        url = source.get("url") or ""
        host = (urlparse(url).hostname or "").removeprefix("www.")
        if host in TRUSTED_OUTLETS and re.fullmatch(r"https://[^\s()|<>]+", url):
            return url
    return None


def _words(name: str) -> set[str]:
    return set(re.findall(r"\w+", name.lower()))


def recent_breaches(incidents: list[dict], days: int = 30) -> list[dict]:
    """Usable Asian incidents, newest first, one per organisation: "Konami"
    and "Konami Style Japan" in the same market count once."""
    today = f"{date.today():%Y-%m-%d}"
    oldest = f"{date.today() - timedelta(days=days):%Y-%m-%d}"
    usable = []
    for i in incidents:
        day, name = i.get("disclosed_date") or "", re.sub(r"[\[\]|*_<>`\\]", "", i.get("org_name") or "").strip()
        name = name if len(name) <= 45 else name[:44].rstrip() + "…"
        link = _trusted_link(i)
        if (
            i.get("org_country") in MARKETS and name and link
            and re.fullmatch(r"\d{4}-\d\d-\d\d", day) and oldest <= day <= today
            and i.get("evidence_level") != "actor_claimed"
        ):
            records = i.get("records_affected")
            if re.search(r"\b(?:claim|alleg)", i.get("summary") or "", re.I):
                records = None  # may be the attacker's figure
            usable.append({
                "market": MARKETS[i["org_country"]], "org": name, "date": day, "link": link,
                "records": records if type(records) is int and records > 0 else None,
            })
    usable.sort(key=lambda i: i["date"], reverse=True)

    kept: list[dict] = []
    for i in usable:
        for k in kept:
            a, b = _words(i["org"]), _words(k["org"])
            if i["market"] == k["market"] and (a <= b or b <= a):
                k["records"] = k["records"] or i["records"]
                break
        else:
            kept.append(i)
    return kept


def _records(n: int | None) -> str:
    if n is None:
        return "Not stated"
    return f"{n / 1e6:,.1f} million" if n >= 1e6 else f"{n:,}"


def build_table(incidents: list[dict]) -> str:
    """The table as markdown, or "" when the data has gone stale or is empty."""
    fresh = f"{date.today() - timedelta(days=STALE_AFTER_DAYS):%Y-%m-%d}"
    if max((i.get("first_seen") or "" for i in incidents), default="") < fresh:
        return ""
    breaches = recent_breaches(incidents)
    if not breaches:
        return ""
    week_ago = f"{date.today() - timedelta(days=7):%Y-%m-%d}"
    groups: dict[str, list[dict]] = {}
    for b in breaches:
        groups.setdefault(b["market"], []).append(b)

    def in_week(group):
        return sum(b["date"] >= week_ago for b in group)

    rows = []
    for market, group in sorted(groups.items(), key=lambda g: (-len(g[1]), -in_week(g[1]))):
        newest = group[0]
        day = datetime.strptime(newest["date"], "%Y-%m-%d")
        rows.append(
            f"| {market} | {in_week(group)} | {len(group)} | [{newest['org']}]({newest['link']}) "
            f"| {day.day} {day:%b} | {_records(newest['records'])} |"
        )
    return (
        f"{TABLE_HEADING}\n\n"
        "| Market | Last 7 days | Last 30 days | Most recent | Reported | Records affected |\n"
        "|---|---|---|---|---|---|\n"
        + "\n".join(rows)
        + f"\n| **Total** | **{in_week(breaches)}** | **{len(breaches)}** | | | |\n\n"
        f"*Organisations with a reported breach, counted from [Breach Vectors]({HOME_URL}), a public dataset read "
        "from news reports by software. We left out hackers' unproven claims, social media posts and repeats. "
        f"Records are as reported and may be upper limits. Not a complete list. This table: [CC BY-SA 4.0]({LICENCE_URL}).*\n"
    )


def generate_asia_table() -> str:
    """The table on Mondays, "" on other days: about ten breaches a week are
    reported in Asia, so a daily table would hardly change."""
    if date.today().weekday() != 0:
        return ""
    return build_table(fetch_incidents())
