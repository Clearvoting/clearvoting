"""Bills whose text was replaced: the eight plain-English summaries that described an earlier
version are withheld everywhere, and the page says when a bill's text was replaced. Real data."""
import json
import re
from pathlib import Path

import pytest

import sync
from app import render
from app.main import _bill_meta
from app.services.data_service import DataService

ROOT = Path(__file__).parent.parent
SYNCED = ROOT / "data" / "synced"

# Bill -> the headline that described a version since replaced. The tests look for this text, not
# for the flag, so a new and correct summary may take its place.
WRONG_HEADLINES = {
    "117-hr-4521": "Create a government research program for engineering biology",
    "117-hr-5118": "Finish buying land to complete the Continental Divide National Scenic Trail by 2028",
    "117-hr-5746": "Extend NASA's authority to lease its property through 2031",
    "119-hr-5334": "Let pre-K teachers deduct up to $300 in classroom expenses on their taxes",
    "119-hr-6500": "Extend no-tax imports from 32 African countries through 2028",
    "119-hr-7147": "Fund homeland security agencies for the year starting October 2025",
    "119-s-1318": "Find Jewish veterans buried abroad under wrong grave markers and notify their families",
    "119-s-1383": "Create a committee to improve VA access for veterans with disabilities",
}
SUFFIX = " (text later replaced)"


@pytest.fixture(scope="module")
def real_service():
    return DataService(SYNCED)


def _page(ds: DataService, bill_id: str) -> dict:
    congress, bill_type, number = bill_id.split("-")
    return ds.get_bill_page(int(congress), bill_type, int(number))


def _shows(headline: str, text: str) -> bool:
    return headline in text or render.h(headline) in text


@pytest.mark.parametrize("bill_id", WRONG_HEADLINES)
def test_eight_wrong_summaries_are_withheld(real_service, bill_id):
    wrong = WRONG_HEADLINES[bill_id]
    assert (real_service.displayable_summary(bill_id) or {}).get("one_liner") != wrong
    page = _page(real_service, bill_id)
    assert not _shows(wrong, render.render_bill_page(page, "2026-10-30"))
    assert not _shows(wrong, json.dumps(_bill_meta(page)))


@pytest.mark.parametrize("chamber, bill_ids", [
    ("House", list(WRONG_HEADLINES)),
    ("Senate", [bill_id for bill_id in WRONG_HEADLINES if bill_id != "117-hr-5118"]),  # no Senate roll call
])
def test_member_records_do_not_show_the_wrong_headlines(real_service, chamber, bill_ids):
    seen = set()
    for member in real_service._members:
        if not str(member.get("chamber")).startswith(chamber):
            continue
        votes = [v for v in real_service.get_member_votes(member["bioguideId"])["votes"]
                 if v.get("bill_id") in bill_ids]
        for group in real_service._record_from_votes(votes, [], None, None, False)["groups"]:
            assert group["headline"] != WRONG_HEADLINES[group["bill_id"]], member["bioguideId"]
            seen.add(group["bill_id"])
        if seen == set(bill_ids):
            return
    pytest.fail(f"no {chamber} member voted on {set(bill_ids) - seen}")


@pytest.mark.asyncio
@pytest.mark.parametrize("withheld", [True, False])
async def test_member_vote_rows_honor_the_withheld_flag(tmp_path, withheld):
    """A withheld summary reads like a missing one in the rows sync.py builds: the official title."""
    summary = {"one_liner": "A headline", "provisions": ["One"], "direction": "expands"}
    if withheld:
        summary["needs_review"] = True
    vote = {"congress": 119, "session": 1, "vote_number": 1, "vote_date": "2026-02-11", "document": "S. 1",
            "question": "On Passage", "result": "Passed"}
    house = {**vote, "members": [{"bioguide_id": "A000001", "state": "NY", "vote": "Yea"}]}
    senate = {**vote, "members": [{"last_name": "Beta", "state": "NY", "vote": "Yea"}]}
    files = {
        "members.json": {"members": [
            {"bioguideId": "A000001", "name": "Alpha, Ann", "stateCode": "NY", "chamber": "House of Representatives"},
            {"bioguideId": "B000002", "name": "Beta, Bea", "stateCode": "NY", "chamber": "Senate"}]},
        "bills.json": {"bills": [{"congress": 119, "type": "S", "number": "1", "title": "Official Title Act"}]},
        "ai_summaries.json": {"119-s-1": summary},
        "votes/house/119_1_00001.json": house,
        "votes/senate/119_1_00001.json": senate,
    }
    for name, payload in files.items():
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(payload))
    await sync.build_member_votes(tmp_path)
    for bioguide in ("A000001", "B000002"):
        row, = json.loads((tmp_path / "member_votes" / f"{bioguide}.json").read_text())["votes"]
        expected = ("Official Title Act", False, None) if withheld else ("A headline", True, "expands")
        assert (row["one_liner"], row["has_plain_summary"], row["direction"]) == expected


# --- The line and the title for bills whose text was replaced ---

def test_replaced_text_bills():
    assert set(render.TEXT_REPLACED) == {"117-hr-4521", "119-s-1318", "119-s-1383"}
    assert set(render.REPLACED_TITLES) == {"119-s-1318", "119-s-1383"}


@pytest.mark.parametrize("bill_id", ["117-hr-4521", "119-s-1318", "119-s-1383"])
def test_replaced_text_line_and_title(real_service, bill_id):
    page = _page(real_service, bill_id)
    sentence = render.TEXT_REPLACED[bill_id]
    html = render.render_bill_page(page, "2026-10-30")
    head = html.split('<header class="bill-header">', 1)[1].split("</header>", 1)[0]
    assert f'</h1><p class="note">{render.h(sentence)}</p>' in head
    meta = _bill_meta(page)
    assert meta["description"] == sentence
    # The old name is marked for as long as Congress.gov uses it; a new name stands alone.
    raw = {DataService._bill_id_of(b): b["title"] for b in json.loads((SYNCED / "bills.json").read_text())["bills"]}
    assert not raw[bill_id].endswith(SUFFIX)
    old_name = render.REPLACED_TITLES.get(bill_id) == raw[bill_id]
    assert page["title"] == raw[bill_id] + (SUFFIX if old_name else "")
    if old_name:
        assert f'<h1 class="official">{render.h(page["title"])}</h1>' in head
        assert f"{page['title']} | ClearVoting" in meta["title"]   # not cut inside the brackets


def test_other_bills_carry_no_replaced_text_line(real_service):
    page = _page(real_service, "119-hr-7147")
    html = render.render_bill_page(page, "2026-10-30")
    assert "text later replaced" not in html and "replaced" not in html.split("</header>", 1)[0]


def test_replaced_text_line_also_stands_above_a_summary():
    """A later, correct summary keeps the line: it is a fact about the bill, not about the summary."""
    page = {"bill_id": "119-s-1383", "congress": 119, "bill_type": "s", "number": 1383, "title": "New name",
            "has_summary": True, "one_liner": "A correct headline"}
    head = render.render_bill_head(page)
    assert head.index("A correct headline") < head.index("Officially: New name") < head.index('<p class="note">')


def test_title_suffix_needs_the_old_name(tmp_path):
    bills = [{"congress": 119, "type": "S", "number": "1383", "title": "SAVE America Act"},
             {"congress": 119, "type": "S", "number": "1318", "title": render.REPLACED_TITLES["119-s-1318"]}]
    (tmp_path / "bills.json").write_text(json.dumps({"bills": bills}))
    titles = {b["number"]: b["title"] for b in DataService(tmp_path)._bills}
    assert titles == {"1383": "SAVE America Act", "1318": render.REPLACED_TITLES["119-s-1318"] + SUFFIX}


# --- What the site says about it ---

def test_corrections_log_names_the_eight_bills():
    html = (ROOT / "static" / "methodology.html").read_text()
    log = html.split('<ol class="corrections">', 1)[1].split("</ol>", 1)[0]
    day, shown = re.search(r'<li><time datetime="([\d-]+)">([^<]+)</time> — ', log).groups()
    assert shown == render.format_date(day)
    assert "No corrections logged yet." not in html
    for bill_id in WRONG_HEADLINES:
        _, bill_type, number = bill_id.split("-")
        assert render.format_bill_code(bill_type, number) in log
