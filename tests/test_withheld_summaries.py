"""Bills whose text was replaced: the plain-English summaries that described an earlier version are
withheld everywhere, and the page says when a bill's text was replaced. Real data."""
import json
import re
from pathlib import Path

import pytest

import sync
from app import render
from app.main import _bill_meta, _og_title
from app.routers.bills import LIST_FIELDS
from app.routers.search import _bill_matches
from app.services.data_service import CHECKED_AMENDMENTS, SUMMARIES_WRITTEN, DataService

ROOT = Path(__file__).parent.parent
SYNCED = ROOT / "data" / "synced"

# Bill -> the headline that described a version since replaced. The tests look for this text, not
# for the flag, so a new and correct summary may take its place.
WRONG_HEADLINES = {
    "117-hr-803": "Set aside lands in Colorado as protected wilderness areas",
    "117-hr-1187": "Require public companies to report environmental, social, and governance data to shareholders",
    "117-hr-1456": "Extend Peace Corps funding and expand benefits and protections for volunteers",
    "117-hr-2543": "Require the Federal Reserve to track and reduce racial gaps in jobs and wealth",
    "117-hr-3807": "Add $60 billion to a fund that gives money to restaurants hurt by COVID-19",
    "117-hr-3843": "Change the fees companies pay to the government before completing a merger",
    "117-hr-4040": "Make COVID-era telehealth rules permanent for Medicare patients",
    "117-hr-4502": "Fund the Departments of Labor, Health and Human Services, and Education for 2022",
    "117-hr-4521": "Create a government research program for engineering biology",
    "117-hr-5118": "Finish buying land to complete the Continental Divide National Scenic Trail by 2028",
    "117-hr-5119": "Give tribal governments more time to spend COVID relief money",
    "117-hr-5129": "Extend and update a federal program that funds local antipoverty services",
    "117-hr-5746": "Extend NASA's authority to lease its property through 2031",
    "117-hr-6448": "Give grants to local and tribal police departments with under 200 officers",
    "117-hr-7606": "Create a federal office to investigate unfair practices in the meat and poultry industry",
    "117-hr-8294": "Fund federal transportation and housing agencies for the year starting October 2022",
    "117-s-1260": "Create a technology research office and fund innovation programs",
    "118-hr-1023": "Cancel the Greenhouse Gas Reduction Fund",
    "118-hr-1669": "Make permanent a program that trains veterans in computer and tech jobs",
    "118-hr-3334": "Ban Chinese Communist Party leaders and their families from entering the U.S.",
    "118-hr-3724": "Change the rules colleges must follow to keep their accreditation",
    "118-hr-5339": "Require retirement plan managers to base investment choices only on financial risk and return",
    "118-s-2073": "Make federal agencies list outdated reports in their budget requests",
    "119-hconres-14": "Set federal spending rules and tell committees to write budget bills",
    "119-hr-980": "Remove requirement that VA workers provide job and school help on college campuses",
    "119-hr-2616": "Require schools to get parent permission before changing a student's gender records",
    "119-hr-3383": "Remove SEC limits on how much investment funds can put into private funds",
    "119-hr-3944": "Fund military construction and veterans programs for 2026",
    "119-hr-5334": "Let pre-K teachers deduct up to $300 in classroom expenses on their taxes",
    "119-hr-6500": "Extend no-tax imports from 32 African countries through 2028",
    "119-hr-6504": "Extend duty-free rules for clothing imports from Haiti through 2028",
    "119-hr-6644": "Expand federal housing programs and increase government funding for housing",
    "119-hr-6703": "Let groups of employers from different industries share one health insurance plan",
    "119-hr-7147": "Fund homeland security agencies for the year starting October 2025",
    "119-hr-7613": "Require military and civilian aircraft to share location signals and strengthen air safety rules",
    "119-hr-7726": "Require the federal government to cut funding to states that misuse child care money",
    "119-hr-9237": "Expand VA benefits, health care options, and pay for veterans and their families",
    "119-s-1318": "Find Jewish veterans buried abroad under wrong grave markers and notify their families",
    "119-s-1383": "Create a committee to improve VA access for veterans with disabilities",
}


@pytest.fixture(scope="module")
def real_service():
    return DataService(SYNCED)


def _page(ds: DataService, bill_id: str) -> dict:
    congress, bill_type, number = bill_id.split("-")
    return ds.get_bill_page(int(congress), bill_type, int(number))


def _shows(headline: str, text: str) -> bool:
    return headline in text or render.h(headline) in text


@pytest.mark.parametrize("bill_id", WRONG_HEADLINES)
def test_wrong_summaries_are_withheld(real_service, bill_id):
    wrong = WRONG_HEADLINES[bill_id]
    assert (real_service.displayable_summary(bill_id) or {}).get("one_liner") != wrong
    page = _page(real_service, bill_id)
    assert not _shows(wrong, render.render_bill_page(page, "2026-10-30"))
    assert not _shows(wrong, json.dumps(_bill_meta(page)))


# Bill -> a sentence that said something had happened when it had not. The tests look for the
# text, not for the flag, so a new and correct summary may take its place.
FALSE_OUTCOMES = {
    "118-hjres-24": "Congress canceled that DC law",                      # passed only the House
    "118-hjres-165": "Congress uses a law called the Congressional Review Act",  # passed only the House
    "118-hres-1061": "Passes the Senate version of H.R. 4366",            # amended it, so it went back
    "118-hres-1102": "sending it to the President to sign",               # amended it, so it went back
    "118-hres-1344": "The House of Representatives voted to find Attorney General",  # rejected 204-210
    "118-sjres-38": "Before this resolution passed",                      # the veto stood
    "118-sjres-60": "Congress used a joint resolution",                   # rejected 13-79
    "119-hr-139": "is waiting for a Senate vote",                         # untrue once the 119th Congress ends
    "119-sjres-69": "Congress voted to cancel",                           # rejected 25-72
    "119-sjres-103": "Congress used a law called the Congressional Review Act",  # rejected 48-50
    "119-sjres-139": "Congress used the Congressional Review Act",        # rejected 46-52
    "119-sjres-141": "Congress is using its power",                       # rejected 50-50
    # House debate rules: these are effects of the bills they brought to the floor, not of the rule.
    "118-hres-1009": "Cancels rules that limit selling natural gas",
    "119-hres-122": "Changes the law to let Congress vote",
    "119-hres-432": "Cancels Executive Order 14251",
    "119-hres-916": "Cuts federal money to schools",
    "119-hres-1075": "Cancels rebates for people",
    "119-hres-1115": "Stops the federal government from banning lead bullets",
    # The pay is held during a shutdown and paid when it ends.
    "119-sres-526": "make Senators lose pay",
}


@pytest.mark.parametrize("bill_id", FALSE_OUTCOMES)
def test_pages_do_not_claim_what_did_not_happen(real_service, bill_id):
    page = _page(real_service, bill_id)
    assert not _shows(FALSE_OUTCOMES[bill_id], render.render_bill_page(page, "2026-10-30"))
    assert not _shows(FALSE_OUTCOMES[bill_id], json.dumps(_bill_meta(page)))


def test_no_shown_summary_says_congress_acted_on_a_bill_it_did_not_pass(real_service):
    """Real data. A sentence that opens with "Congress voted to cancel...", "Congress used..." and the
    like is a claim about the outcome, so both chambers must have passed the bill. An override
    vote means they had."""
    acted = re.compile(r"^Congress (?:has |is )?(?:used|uses|using|voted|cancell?ed|blocked|overturned|repealed|stopped)\b")
    passed = ("Became law", "Passed both chambers", "Veto overrid")
    wrong = []
    for bill_id in real_service._ai_summaries:
        summary = real_service.displayable_summary(bill_id)
        if not summary or not any(acted.match(p) for p in summary.get("provisions") or []):
            continue
        page = _page(real_service, bill_id)
        if page and not page["status"]["text"].startswith(passed):
            wrong.append(bill_id)
    assert wrong == []


@pytest.mark.parametrize("chamber", ["House", "Senate"])
def test_member_records_do_not_show_the_wrong_headlines(real_service, chamber):
    bill_ids = {bill_id for bill_id in WRONG_HEADLINES
                if chamber.lower() in {rc["chamber"] for rc in _page(real_service, bill_id)["roll_calls"]}}
    seen = set()
    for member in real_service._members:
        if not str(member.get("chamber")).startswith(chamber):
            continue
        votes = [v for v in real_service.get_member_votes(member["bioguideId"])["votes"]
                 if v.get("bill_id") in bill_ids]
        for group in real_service._record_from_votes(votes, [], None, None, False)["groups"]:
            assert group["headline"] != WRONG_HEADLINES[group["bill_id"]], member["bioguideId"]
            seen.add(group["bill_id"])
        if seen == bill_ids:
            return
    pytest.fail(f"no {chamber} member voted on {bill_ids - seen}")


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


# --- A withheld summary says so; a summary never written keeps its own words ---

WITHHELD_LABEL = "Plain-English summary withheld"
MISSING_LABEL = "No plain-English summary yet"
WITHHELD_NOTE = ("We are withholding our plain-English summary until it passes our "
                 '<a href="/methodology#ai">accuracy checks</a>')
MISSING_NOTE = "We haven't written a plain-English summary for this bill yet"


def _states_dir(tmp_path) -> DataService:
    """S. 1 has a summary, S. 2's is withheld, S. 3 never had one. All three were voted on."""
    numbers = ("1", "2", "3")
    files = {
        "members.json": {"members": [{"bioguideId": "B000002", "name": "Beta, Bea", "stateCode": "NY",
                                      "state": "New York", "chamber": "Senate"}]},
        "bills.json": {"bills": [
            {"congress": 119, "type": "S", "number": n, "title": f"Official Title {n}", "introducedDate": f"2026-01-0{n}",
             "latestAction": {"actionDate": "2026-02-11"}, "sponsors": [{"bioguideId": "B000002"}]} for n in numbers]},
        "ai_summaries.json": {"119-s-1": {"one_liner": "A headline", "provisions": ["One"]},
                              "119-s-2": {"one_liner": "A wrong headline", "provisions": ["Two"], "needs_review": True}},
        "votes_index.json": {"latest": "senate/119_2_00002", "bills": {}, "roll_calls": {
            f"senate/119_2_0000{n}": {"document": f"S. {n}", "bill": f"119-s-{n}", "class": "D", "date": "2026-02-11",
                                      "question": "On Passage of the Bill", "plain": "Final vote to pass",
                                      "result": "Bill Passed", "counts": {"yeas": 60, "nays": 40, "present": 0, "absent": 0}}
            for n in numbers}},
        "member_votes/B000002.json": {"votes": [
            {"congress": 119, "session": 2, "vote_number": int(n), "chamber": "Senate", "vote": "Yea", "date": "2026-02-11",
             "bill_id": f"119-s-{n}", "policy_area": "Health", "result": "Bill Passed"} for n in numbers]},
    }
    for name, payload in files.items():
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(payload))
    return DataService(tmp_path)


def _labels(html: str) -> tuple[int, int]:
    return html.count(WITHHELD_LABEL), html.count(MISSING_LABEL)


def test_every_real_bill_page_gives_the_true_reason(real_service):
    seen = {True: 0, False: 0}
    for bill_id in real_service._bill_lookup():
        if real_service.displayable_summary(bill_id):
            continue
        withheld = bill_id in real_service._ai_summaries
        page = _page(real_service, bill_id)
        what = render.render_what_it_does(page, None)
        assert ((WITHHELD_NOTE in what), (MISSING_NOTE in what)) == (withheld, not withheld), bill_id
        assert _labels(render.render_bill_head(page)) == (int(withheld), int(not withheld)), bill_id
        if withheld:  # never points at an official summary the page doesn't have
            assert ("the official summary is below" in what) == bool(page["official_summary"]), bill_id
        seen[withheld] += 1
    assert seen[True] == real_service.coverage_counts()["withheld"]
    assert seen[False] == real_service.coverage_counts()["missing"]


def test_home_and_browse_lists_tell_withheld_from_missing(tmp_path):
    ds = _states_dir(tmp_path)
    rows = {b["number"]: b for b in ds.get_bills()["bills"]}
    assert [rows[n]["summary_withheld"] for n in "123"] == [False, True, False]
    assert "summary_withheld" in LIST_FIELDS   # the browse list in app.js reads it
    assert _labels(render._record_row(rows["2"])) == _labels(render._record_lead(rows["2"])) == (1, 0)
    assert _labels(render._record_row(rows["3"])) == _labels(render._record_lead(rows["3"])) == (0, 1)
    assert _labels(render._record_row(rows["1"])) == (0, 0)


def test_home_stamp_is_true_of_withheld_and_missing_summaries(tmp_path):
    rows = {b["number"]: b for b in _states_dir(tmp_path).get_bills()["bills"]}
    both = render.render_record([rows["1"], rows["2"], rows["3"]], None)
    assert "2 of the 3 bills below show their official title instead of a plain-English summary." in both
    one = render.render_record([rows["1"], rows["2"]], None)
    assert "1 of the 2 bills below shows its official title instead of a plain-English summary." in one
    assert "summary yet and" not in both + one


def test_latest_vote_card_says_withheld(tmp_path):
    vote = _states_dir(tmp_path).get_latest_vote()
    assert _labels(render.render_latest_vote_card(vote)) == (1, 0)
    assert _labels(render.render_latest_vote_card({**vote, "summary_withheld": False})) == (0, 1)


def test_member_pages_and_state_rows_say_withheld(tmp_path):
    ds = _states_dir(tmp_path)
    page = ds.get_member_page("B000002")
    assert _labels(render.render_sponsored(page["sponsored"], "Bea Beta", "B000002")) == (1, 1)
    nodes = {g["bill_id"]: json.dumps(render._mp_bill_group_node(g)) for g in page["record"]["groups"]}
    assert [_labels(nodes[f"119-s-{n}"]) for n in "123"] == [(0, 0), (1, 0), (0, 1)]
    seals = [render._latest_vote_fields({"bill_id": f"119-s-{n}", "position": "Yea", "date": "2026-02-11"}, ds)["seal"]
             for n in "123"]
    assert seals == ["", WITHHELD_LABEL, MISSING_LABEL]


# --- The line and the title for bills whose text was replaced ---

def test_replaced_text_bills():
    assert set(render.TEXT_REPLACED) == {
        "117-hr-4521", "118-s-2073", "119-hr-3944", "119-hr-6500", "119-hr-6504", "119-hr-6703", "119-hr-7147", "119-hr-7613",
        "119-hr-9237", "119-s-1318", "119-s-1353", "119-s-1383"}
    assert {bill_id: mark for bill_id, (_, mark) in render.TITLE_MARKS.items()} == {
        "119-s-1383": "(text later replaced by the SAVE America Act)", "119-s-1318": "(text later replaced)",
        "119-hr-3944": "(text replaced in August 2025)",
        "119-hr-6504": "(text replaced in December 2026)", "119-hr-6703": "(text replaced in December 2026)",
        "119-hr-7613": "(text replaced in December 2026)", "119-s-1353": "(also extends FISA surveillance powers)"}
    assert set(render.TITLE_MARKS) <= set(render.TEXT_REPLACED)    # the bill page leaves the mark to the note


@pytest.mark.parametrize("bill_id", render.TEXT_REPLACED)
def test_replaced_text_line_and_title(real_service, bill_id):
    page = _page(real_service, bill_id)
    sentence = render.text_replaced_note(page)
    assert sentence.startswith(render.TEXT_REPLACED[bill_id][1])
    html = render.render_bill_page(page, "2026-10-30")
    head = html.split('<header class="bill-header">', 1)[1].split("</header>", 1)[0]
    assert f'<p class="note">{render.h(sentence)}</p>' in head
    meta = _bill_meta(page)
    assert meta["description"] == sentence
    # A listed name is marked for as long as Congress.gov uses it; another name stands alone.
    raw = {DataService._bill_id_of(b): b["title"] for b in json.loads((SYNCED / "bills.json").read_text())["bills"]}
    listed, mark = render.TITLE_MARKS.get(bill_id, (None, ""))
    marked = bool(mark) and listed == raw[bill_id]
    # In front of the name: lists cut long names, and the home card and the state pages cut them early.
    assert page["title"] == (f"{mark} {listed}" if marked else raw[bill_id])
    if marked and not page["has_summary"]:     # a new summary's own headline takes the title's place
        assert f'<h1 class="official">{render.h(listed)}</h1>' in head      # the note below it says more
        assert meta["title"].endswith(f" {mark} | ClearVoting")   # not cut inside the brackets
        assert _og_title(meta["title"]).endswith(f" {mark}") and len(_og_title(meta["title"])) <= 90


@pytest.mark.parametrize("query, bill_id", [
    ("save america", "119-s-1383"), ("fisa", "119-s-1353"), ("america the beautiful", "119-hr-6703")])
def test_search_finds_a_bill_by_what_its_mark_says(query, bill_id):
    listed, mark = render.TITLE_MARKS[bill_id]
    assert _bill_matches({"title": f"{mark} {listed}"}, query)


def test_hr_4521_line_explains_the_listed_name(real_service):
    page = _page(real_service, "117-hr-4521")
    line, title = render.text_replaced_note(page), page["title"]
    assert line.startswith(f"Congress.gov lists this bill as the {title}. Its text was replaced twice. ")


def _vote_days(ds: DataService, bill_id: str) -> list[tuple[str, str]]:
    return sorted((rc["date"][:10], rc["chamber"]) for rc in _page(ds, bill_id)["roll_calls"])


def test_hr_7147_line_matches_the_votes_on_its_page(real_service):
    line = render.text_replaced_note(_page(real_service, "119-hr-7147"))
    assert "The Senate replaced this bill's text on March 27, 2026." in line
    assert "Every vote on this page came before that change." in line
    votes = _vote_days(real_service, "119-hr-7147")
    assert votes and all(day < "2026-03-27" for day, _ in votes)


def test_hr_6500_line_matches_the_votes_on_its_page(real_service):
    line = render.text_replaced_note(_page(real_service, "119-hr-6500"))
    assert "The Senate replaced this bill's text before its vote on August 8, 2026." in line
    assert _vote_days(real_service, "119-hr-6500") == [
        ("2026-01-12", "house"), ("2026-08-03", "senate"), ("2026-08-08", "senate"), ("2026-09-01", "house")]
    assert "The votes on January 12 and August 3, 2026 came before that change." in line
    assert "The votes on August 8 and September 1, 2026 came after it." in line


@pytest.mark.parametrize("days, votes", [
    (["2026-01-12", "2026-12-21"], "The vote on January 12, 2026 came before that change. The vote on December 21, 2026 came after it."),
    (["2026-12-11"], "Every vote on this page came after that change."),     # the day of the change is after it
    (["2026-01-12"], "Every vote on this page came before that change."),
    (["2025-12-18", "2026-01-12", "2026-01-13", "2026-12-21", "2026-12-30"],
     "The votes on December 18, 2025, January 12, 2026 and January 13, 2026 came before that change. The votes on "
     "December 21 and December 30, 2026 came after it."),
    ([], ""),
])
def test_the_line_places_every_vote_on_the_page(days, votes):
    # Read from the votes, so a late vote on one of these bills can't make the line false.
    note = render.text_replaced_note({"bill_id": "119-hr-6504", "roll_calls": [{"date": f"{d}T00:00:00"} for d in days]})
    assert note == " ".join(filter(None, [render.TEXT_REPLACED["119-hr-6504"][1], votes]))


def test_an_official_summary_of_an_earlier_text_says_so(tmp_path):
    """Congress.gov can take months to summarize a new text, or never do it."""
    amended, house, senate = ("Engrossed Amendment Senate", "2026-12-11"), ("Engrossed in House", "2026-01-12"), ("Engrossed in Senate", "2026-01-12")
    cases = [   # the official summary's version and day, the texts, what the page says happened after it
        ("Passed House", "2026-01-12", [house, amended], "the text changed"),
        ("Introduced in House", "2025-12-30", [house, amended], "the text changed"),
        ("Introduced in House", "2025-12-30", [house], "the House passed it"),
        ("Reported to Senate", "2025-12-30", [senate], "the Senate passed it"),
        ("Passed House", "2026-01-12", [house], None),
        ("Passed Senate", "2026-01-11", [senate], None),      # the text can carry the next day's date
        ("Public Law", "2026-12-20", [house, amended], None),
        ("Introduced in House", "2025-12-30", [("Enrolled Bill", None)], None),
        ("Other Summary Version, House", "2026-12-10", [house, amended], None),   # a draft of the new text (H.R. 1520)
    ]
    bills = [{"congress": 119, "type": "HR", "number": str(n), "title": f"Bill {n}",
              "summaries": [{"actionDesc": desc, "actionDate": day, "text": "<p>What it does.</p>"}],
              "textVersions": [{"type": kind, "date": date and f"{date}T05:00:00Z"} for kind, date in versions]}
             for n, (desc, day, versions, _) in enumerate(cases, 1)]
    (tmp_path / "bills.json").write_text(json.dumps({"bills": bills}))
    ds = DataService(tmp_path)
    for n, (_, day, _, before) in enumerate(cases, 1):
        page = ds.get_bill_page(119, "hr", n)
        sentence = f" It describes the bill as of {render.format_date(day)}, before {before}."
        for html in (render.render_what_it_does(page, None),
                     render.render_official_summary_slot({**page, "has_summary": True, "one_liner": "A headline"})):
            assert ("It describes the bill as of" in html) is bool(before), (n, html)
            assert before is None or sentence.strip() in html, (n, html)


# --- A summary waits when a chamber amends the bill after it was written ---

def test_a_summary_waits_when_the_bill_was_amended_after_it(tmp_path):
    def bill(number, *versions):
        return {"congress": 119, "type": "HR", "number": str(number), "title": f"Bill {number}",
                "textVersions": [{"type": kind, "date": f"{day}T05:00:00Z"} for kind, day in versions]}
    senate, house = "Engrossed Amendment Senate", "Engrossed Amendment House"
    bills = [bill(1, (senate, "2026-12-11")), bill(2, (senate, SUMMARIES_WRITTEN)),
             bill(3, (senate, "2026-12-11")), bill(4, (senate, "2026-12-11"), (house, "2026-12-14")),
             bill(5, ("Enrolled Bill", "2026-12-20")), {**bill(6), "textVersions": {"count": 2}},
             {**bill(7), "textVersions": {"count": 0}},
             bill(8, ("Introduced in House", "2026-11-02"), ("Engrossed in House", "2026-12-16")),
             bill(9, ("Introduced in House", "2026-11-02"), ("Engrossed in House", "2026-12-16"), ("Received in Senate", "2026-12-17"))]
    summaries = {f"119-hr-{n}": {"one_liner": f"Headline {n}", "provisions": ["One"]} for n in range(1, 10)}
    for n in (3, 4):
        summaries[f"119-hr-{n}"]["text_date"] = "2026-12-11"      # written from the Senate's text
    summaries["119-hr-8"]["text_date"] = "2026-11-02"   # written after the vote, before the passed text was published
    summaries["119-hr-9"]["text_date"] = "2026-12-16"
    (tmp_path / "bills.json").write_text(json.dumps({"bills": bills}))
    (tmp_path / "ai_summaries.json").write_text(json.dumps(summaries))
    ds = DataService(tmp_path)
    shown = [n for n in range(1, 10) if ds.displayable_summary(f"119-hr-{n}")]
    assert shown == [2, 3, 5, 7, 9]     # 6: a text is on its way, and nobody knows yet what it is
    assert [n for n in range(1, 10) if ds.summary_withheld(f"119-hr-{n}")] == [1, 4, 6, 8]
    assert ds.coverage_counts()["withheld"] == 4


def test_a_change_recorded_by_hand_counts_as_an_amendment(tmp_path):
    """Congress.gov lists no text for the House's change to S. 1353, so a summary written from the newest text it
    lists (November 12) would describe only the memorial."""
    bills = [{"congress": 119, "type": "S", "number": "1353", "title": "A bill",
              "textVersions": [{"type": "Engrossed in Senate", "date": "2026-11-12T05:00:00Z"}]}]
    for text_date, shown in (("2026-11-12", False), ("2026-12-16", True)):
        (tmp_path / "bills.json").write_text(json.dumps({"bills": bills}))
        (tmp_path / "ai_summaries.json").write_text(json.dumps(
            {"119-s-1353": {"one_liner": "Update a memorial", "provisions": ["One"], "text_date": text_date}}))
        assert bool(DataService(tmp_path).displayable_summary("119-s-1353")) is shown


def test_a_summary_the_rule_withholds_says_nothing_untrue(real_service):
    """Nobody has looked at it yet, and Congress.gov's own summary may describe the old text too."""
    page = {**_page(real_service, "119-hr-4795"), "has_summary": False, "one_liner": None, "summary_withheld": True,
            "official_summary_date": "2026-01-12", "official_summary_before": "the text changed"}
    html = render.render_what_it_does(page, "2026-10-30")
    assert WITHHELD_NOTE in html and "didn't pass" not in html
    assert "It describes the bill as of January 12, 2026, before the text changed." in html


def test_checked_amendments_still_hold(real_service):
    """Real data. Each was read by hand on the day of its newest amendment; a later one ends the exception."""
    bills = {DataService._bill_id_of(b): b for b in real_service._bills}
    for bill_id, day in CHECKED_AMENDMENTS.items():
        if not isinstance(bills[bill_id]["textVersions"], list) or real_service._ai_summaries[bill_id].get("needs_review"):
            continue    # a new text is on its way, or a person withheld the summary
        newest = max(v["date"][:10] for v in bills[bill_id]["textVersions"]
                     if v["type"].startswith("Engrossed Amendment") and v.get("date"))
        assert (newest > day) is real_service.summary_withheld(bill_id)


def test_a_new_summary_names_the_day_of_the_text_the_writer_read(tmp_path):
    house = {"type": "Engrossed in House", "date": "2026-04-14T04:00:00Z", "text": "The House's text"}
    senate = {"type": "Engrossed Amendment Senate", "date": "2026-12-10T05:00:00Z"}
    enrolled = {"type": "Enrolled Bill", "date": None}
    official = [{"actionDesc": "Introduced in House", "actionDate": "2026-03-02", "text": "<p>As introduced.</p>"}]
    reference = {"count": 3, "url": "https://api.congress.gov/"}
    for versions, summaries, day in (
            ([house, {**senate, "text": "The Senate's text"}, enrolled], [], "2026-12-10"),
            ([house, senate, enrolled], [], "2026-04-14"),      # the Senate's text is listed, its body was not read
            ([senate], official, "2026-03-02"), (reference, official, "2026-03-02"),    # no body: the official summary
            ([senate], [], ""), (reference, [], "")):
        bill = {"congress": 119, "type": "HR", "number": "1", "title": "A bill", "textVersions": versions, "summaries": summaries}
        assert sync._summary_text_date(bill) == day
        (tmp_path / "bills.json").write_text(json.dumps({"bills": [bill]}))
        (tmp_path / "ai_summaries.json").write_text(json.dumps(
            {"119-hr-1": {"one_liner": "A headline", "provisions": ["One"], "text_date": day}}))
        assert bool(DataService(tmp_path).displayable_summary("119-hr-1")) is (day == "2026-12-10"), (versions, summaries)
    assert (ROOT / "sync.py").read_text().count('["text_date"] = _summary_text_date(bill)') == 2    # both steps that write one


def test_other_bills_carry_no_replaced_text_line(real_service):
    page = _page(real_service, "119-hr-4795")
    html = render.render_bill_page(page, "2026-10-30")
    assert "text later replaced" not in html and "replaced" not in html.split("</header>", 1)[0]


def test_replaced_text_line_also_stands_above_a_summary():
    """A later, correct summary keeps the line: it is a fact about the bill, not about the summary."""
    page = {"bill_id": "119-s-1383", "congress": 119, "bill_type": "s", "number": 1383, "title": "New name",
            "has_summary": True, "one_liner": "A correct headline"}
    head = render.render_bill_head(page)
    assert head.index("A correct headline") < head.index("Officially: New name") < head.index('<p class="note">')


@pytest.mark.parametrize("bill_id, day, marked", [
    ("119-hr-6504", "2026-01-12", True),      # the new text's name, beside a vote on the old text
    ("119-hr-6504", "2026-12-21", False),     # and beside one on the new text, which it fits
    ("119-s-1383", "2026-02-11", True),       # the old text's name, beside a vote on the new text
    ("119-s-1353", "2026-12-20", True),       # the name of one part
])
def test_the_latest_vote_has_the_mark_only_where_the_name_misleads(tmp_path, bill_id, day, marked):
    congress, bill_type, number = bill_id.split("-")
    listed, mark = render.TITLE_MARKS[bill_id]
    key = f"senate/{congress}_2_00001"
    (tmp_path / "bills.json").write_text(json.dumps({"bills": [
        {"congress": int(congress), "type": bill_type.upper(), "number": number, "title": listed}]}))
    (tmp_path / "votes_index.json").write_text(json.dumps({"latest": key, "bills": {}, "roll_calls": {key: {
        "document": render.format_bill_code(bill_type, number), "bill": bill_id, "class": "D", "date": day,
        "question": "On Passage of the Bill", "plain": "Final vote to pass", "result": "Bill Passed",
        "counts": {"yeas": 60, "nays": 40, "present": 0, "absent": 0}}}}))
    ds, shown = DataService(tmp_path), f"{mark} {listed}" if marked else listed
    assert ds.get_latest_vote()["bill"]["title"] == shown
    assert render._latest_vote_fields({"bill_id": bill_id, "position": "Yea", "date": day}, ds)["headline"] == shown


def test_title_mark_needs_the_old_name(tmp_path):
    bills = [{"congress": 119, "type": "S", "number": "1383", "title": "SAVE America Act"},
             {"congress": 119, "type": "S", "number": "1318", "title": render.TITLE_MARKS["119-s-1318"][0]}]
    (tmp_path / "bills.json").write_text(json.dumps({"bills": bills}))
    titles = {b["number"]: b["title"] for b in DataService(tmp_path)._bills}
    assert titles == {"1383": "SAVE America Act",
                      "1318": "(text later replaced) Fallen Servicemembers Religious Heritage Restoration Act"}


# --- What the site says about it ---

def test_corrections_log_names_the_bills():
    html = (ROOT / "static" / "methodology.html").read_text()
    log = html.split('<ol class="corrections">', 1)[1].split("</ol>", 1)[0]
    day, shown = re.search(r'<li><time datetime="([\d-]+)">([^<]+)</time> — ', log).groups()
    assert shown == render.format_date(day)
    assert "No corrections logged yet." not in html
    for bill_id in [*WRONG_HEADLINES, "118-hres-1009", "119-s-1353"]:
        _, bill_type, number = bill_id.split("-")
        assert render.format_bill_code(bill_type, number) in log
