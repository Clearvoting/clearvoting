"""The 120th Congress (January 2027). The DATE decides whether a ZIP or a saved district can
name a House member; the MEMBER LIST decides whether a district number is printed on a vote."""
import json
import re
import shutil
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from httpx import ASGITransport, AsyncClient

import sync
from app import render
from app.main import app
from app.services.data_service import DataService
from tests.test_formatter_parity import _SITE_JS, _SLOT_SCRIPT, needs_node

ROOT = Path(__file__).parent.parent
FIXTURES = Path(__file__).parent / "fixtures" / "synced"
_NODE = shutil.which("node")

JAN2 = datetime(2027, 1, 2, 12, tzinfo=timezone.utc)
BEFORE = datetime(2027, 1, 3, 16, 59, tzinfo=timezone.utc)
SWITCH = datetime(2027, 1, 3, 17, tzinfo=timezone.utc)      # noon Eastern
JAN4 = datetime(2027, 1, 4, 12, tzinfo=timezone.utc)
JAN9 = datetime(2027, 1, 9, 16, tzinfo=timezone.utc)
APR1 = datetime(2027, 4, 1, 12, tzinfo=timezone.utc)
OUTSIDE_73949 = "About 86 % of ZIP 73949's land area is outside California, Florida, New York and Texas"


async def _get(path: str, now: datetime, data_dir: Path = FIXTURES):
    from app.dependencies import get_data_service
    with patch("app.dependencies.get_data_dir", return_value=data_dir), patch("app.main._now", return_value=now):
        get_data_service.cache_clear()
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.get(path)
    get_data_service.cache_clear()
    return response


def _section(markup: str, opening: str) -> str:
    return markup.split(opening, 1)[1].split("</section>", 1)[0]


def _yours(markup: str) -> str:
    return _section(markup, '<section class="yours"')


@pytest.fixture
def data(tmp_path):
    """A writable copy of the fixture data."""
    return Path(shutil.copytree(FIXTURES, tmp_path / "synced"))


def _edit(path: Path, change) -> None:
    payload = json.loads(path.read_text())
    change(payload)
    path.write_text(json.dumps(payload))


def _seat_new_congress(data: Path) -> None:
    """The first roster of the 120th: every member's list of terms gains one that starts in 2027."""
    def change(payload):
        for member in payload["members"]:
            member["terms"]["item"].append({"chamber": member["chamber"], "startYear": 2027})
    _edit(data / "members.json", change)


# --- The clock ---

@pytest.mark.parametrize("now, congress", [
    (datetime(2026, 11, 3, tzinfo=timezone.utc), 119),
    (JAN2, 119),
    (BEFORE, 119),
    (SWITCH, 120),
    (JAN4, 120),
    (JAN9, 120),
    (APR1, 120),
    (datetime(2028, 1, 1, tzinfo=timezone.utc), 120),
    (datetime(2029, 1, 3, 16, 59, tzinfo=timezone.utc), 120),
    (datetime(2029, 1, 3, 17, tzinfo=timezone.utc), 121),
    (datetime(2027, 1, 3, 17), 120),                                        # no zone: read as UTC
    (datetime(2027, 1, 3, 12, tzinfo=timezone(timedelta(hours=-5))), 120),  # noon in New York
])
def test_current_congress_switches_at_noon_eastern(now, congress):
    assert render.current_congress(now) == congress


@pytest.mark.parametrize("state, now, expected", [
    ("TX", None, False),       # no clock passed: the older behaviour stands
    ("TX", BEFORE, False), ("TX", SWITCH, True), ("CA", JAN4, True), ("fl", APR1, True),
    ("NY", JAN4, False), (None, JAN4, False),
])
def test_new_lines_rule(state, now, expected):
    assert render.new_lines_in_force(state, now) is expected


# --- ZIP lookups ---

def test_new_map_zip_names_no_house_member():
    ds = DataService(FIXTURES)
    after = ds.lookup_zip("73949", now=JAN4)
    assert after["kind"] == "new_lines" and after["covered_share"] == 0.1367
    match, = after["matches"]
    assert (match["state"], match["state_name"], match["district"], match["member_ids"]) == ("TX", "Texas", None, [])
    assert match["senator_ids"] == ["C001056"]
    assert ds.lookup_zip("73949", now=BEFORE) == ds.lookup_zip("73949")
    assert ds.lookup_zip("73949", now=BEFORE)["kind"] == "partial"
    # New York keeps its lines, and a ZIP with no match is still not found.
    new_york = ds.lookup_zip("10001", now=JAN4)
    assert new_york["kind"] == "single" and new_york["matches"][0]["district"] == 12
    assert ds.lookup_zip("88430", now=JAN4)["kind"] == "none"


@pytest.mark.asyncio
async def test_districts_api_after_the_switch():
    after = (await _get("/api/districts/73949", JAN4)).json()
    assert after["kind"] == "new_lines" and after["matches"][0]["district"] is None
    assert (await _get("/api/districts/73949", BEFORE)).json()["kind"] == "partial"
    assert (await _get("/api/districts/10001", JAN4)).json()["kind"] == "single"


# --- The state page ---

@pytest.mark.asyncio
@pytest.mark.parametrize("code, district, senators", [("TX", 13, ["C001056"]), ("FL", 19, ["S001217"])])
async def test_new_map_district_url_shows_senators_and_the_note(code, district, senators):
    url = f"/state?code={code}&district={district}"
    after = await _get(url, JAN4)
    assert after.status_code == 200
    yours = _yours(after.text)
    assert '<h2 id="yours-h">Your senators</h2>' in yours
    assert render.NEW_LINES_NOTE in yours
    assert "Look up your district by street address on house.gov →" in yours
    for bioguide in senators:
        assert f'data-bioguide="{bioguide}"' in yours
    assert f'data-district="{district}"' not in yours
    assert "land area" not in yours                       # no ZIP was given
    assert 'id="remember-district"' not in after.text
    assert "This is my district" not in after.text
    assert '<p class="kicker">By district, 1–' in after.text   # the full House list is open
    before = await _get(url, BEFORE)
    assert render.NEW_LINES_NOTE not in before.text
    assert f'data-district="{district}"' in _yours(before.text)


@pytest.mark.asyncio
async def test_new_map_zip_page_shows_senators_and_the_note():
    after = await _get("/state?code=TX&zip=73949", JAN4)
    assert after.status_code == 200
    yours = _yours(after.text)
    assert render.NEW_LINES_NOTE in yours and OUTSIDE_73949 in yours
    assert 'data-bioguide="C001056"' in yours and "This is my district" not in after.text
    assert 'value="73949"' in after.text                  # the ZIP field keeps what was typed


@pytest.mark.asyncio
async def test_new_map_zip_redirect_has_no_mine():
    response = await _get("/state?zip=73949", JAN4)
    assert response.status_code == 302
    assert response.headers["location"] == "/state?code=TX&zip=73949"


@pytest.mark.asyncio
async def test_new_york_is_unchanged_after_the_switch():
    response = await _get("/state?zip=10001", JAN4)
    assert response.status_code == 302
    assert response.headers["location"] == "/state?code=NY&district=12#mine"
    page = (await _get("/state?code=NY&district=4", JAN4)).text
    assert 'data-bioguide="G000602"' in _yours(page) and 'id="remember-district"' in page
    assert render.NEW_LINES_NOTE not in page


@pytest.mark.asyncio
async def test_plain_state_page_and_unknown_district_are_unchanged_after_the_switch():
    plain = (await _get("/state?code=TX", JAN4)).text
    assert '<section class="senate"' in plain and '<section class="yours"' not in plain
    unknown = (await _get("/state?code=TX&district=99", JAN4)).text
    assert "We don't have a District 99 in Texas" in unknown and '<section class="yours"' not in unknown


@pytest.mark.parametrize("as_of, query", [
    ("2027-01-02", '{"congress":119,"member-state":"Texas"}'),
    ("2027-01-09", '{"congress":120,"member-state":"Texas"}'),
    (None, '{"member-state":"Texas"}'),
])
def test_congress_gov_link_follows_the_roster_date(as_of, query):
    from html import escape
    from urllib.parse import quote
    foot = render._state_foot("Texas", as_of)
    assert f'href="{escape("https://www.congress.gov/members?q=" + quote(query))}"' in foot


@pytest.mark.asyncio
async def test_one_senator_wording(data):
    # An empty Senate seat, or a new senator Congress.gov has not listed yet.
    two = (await _get("/state?code=NY", JAN9, data)).text
    assert '<p class="kicker">Both represent all of New York</p>' in two
    one = (await _get("/state?code=TX", JAN9, data)).text
    assert '<p class="kicker">Represents all of Texas</p>' in one and "Both represent" not in one


# --- The methodology page ---

@pytest.mark.asyncio
async def test_methodology_after_the_switch():
    before = (await _get("/methodology", BEFORE)).text
    assert 'id="ballot"' in before and "elected their House members on new district lines" not in before
    after = (await _get("/methodology", SWITCH)).text
    assert 'id="ballot"' not in after and "elected their House members on new district lines" in after
    for page in (before, after):   # no in-page link points at a section the page does not have
        for anchor in re.findall(r'href="#([\w-]+)"', page):
            assert f'id="{anchor}"' in page, anchor


def test_methodology_zip_section_explains_the_new_lines():
    sentence = ("California, Florida and Texas elected their House members on new district lines that took "
                "effect in January 2027. Our ZIP table still uses the old lines, so a ZIP in those states "
                "shows the two senators and a link to house.gov, not a House member.")
    assert sentence in render._methodology_zip({}, SWITCH)
    assert sentence not in render._methodology_zip({}, BEFORE)
    assert sentence not in render._methodology_zip({})


# --- Saved districts (site.js under node) ---

_SAVED_SCRIPT = r"""
const data = {};
const local = { getItem: (k) => (k in data ? data[k] : null), setItem: (k, v) => { data[k] = String(v); },
                removeItem: (k) => { delete data[k]; } };
globalThis.window = { localStorage: local, sessionStorage: local,
                      location: { hash: '', search: '', pathname: '/', origin: 'https://clearvoting.org' } };
globalThis.document = { referrer: '', readyState: 'loading', addEventListener() {} };
Date.now = () => Number(process.argv[2]);
const s = require(process.argv[1]);
const out = { note: s.STRINGS.newLines, force: ['CA', 'FL', 'NY', 'TX'].filter((c) => s.newLinesInForce(c)) };
data['cv-home'] = JSON.stringify({ state: 'TX', district: 7, savedAt: '2026-11-01' });
out.savedTexas = s.readHome();
out.texasKept = 'cv-home' in data;
out.newTexas = s.rememberDistrict('tx', 7);
data['cv-home'] = JSON.stringify({ state: 'NY', district: 4, savedAt: '2026-11-01' });
out.savedNewYork = s.readHome();
out.newYorkKept = 'cv-home' in data;
out.newNewYork = s.rememberDistrict('NY', 4);
process.stdout.write(JSON.stringify(out));
"""


def _node(script: str, *args) -> dict:
    done = subprocess.run([_NODE, "-e", script, str(_SITE_JS), *map(str, args)], capture_output=True, text=True,
                          check=True, timeout=60)
    return json.loads(done.stdout)


def _ms(when: datetime) -> int:
    return int(when.timestamp() * 1000)


@needs_node
def test_js_ignores_saved_new_map_districts():
    after = _node(_SAVED_SCRIPT, _ms(SWITCH))
    assert after["force"] == sorted(render.NEW_MAP_STATES)
    assert after["note"] == render.NEW_LINES_NOTE
    assert after["savedTexas"] is None and after["newTexas"] is None
    assert after["savedNewYork"]["district"] == 4 and after["newNewYork"]["district"] == 4
    before = _node(_SAVED_SCRIPT, _ms(BEFORE))
    assert before["force"] == []
    assert before["savedTexas"]["district"] == 7 and before["newTexas"]["district"] == 7


@needs_node
def test_js_deletes_a_saved_district_on_the_old_lines():
    # No page offers Forget for a district it ignores, so the site has to remove it.
    after = _node(_SAVED_SCRIPT, _ms(SWITCH))
    assert after["texasKept"] is False and after["newYorkKept"] is True
    before = _node(_SAVED_SCRIPT, _ms(BEFORE))
    assert before["texasKept"] is True and before["newYorkKept"] is True


# The slot script's page and fetch stubs, with this file's own steps in place of its last block.
_NEW_LINES_SLOT_SCRIPT = _SLOT_SCRIPT.split("(async () => {", 1)[0] + r"""
Date.now = () => Date.UTC(2027, 0, 4, 12);
DISTRICTS['73949'] = { zip: '73949', kind: 'new_lines', covered_share: 0.1367,
                       matches: [{ state: 'TX', district: null, share: null }] };
DISTRICTS['75001'] = { zip: '75001', kind: 'single', covered_share: 1,
                       matches: [{ state: 'TX', district: 13, share: 1 }] };
DISTRICTS['75002'] = { zip: '75002', kind: 'split', covered_share: 1, matches: [
  { state: 'TX', district: 3, share: 0.7 }, { state: 'TX', district: 4, share: 0.3 }] };
DISTRICTS['10001'] = { zip: '10001', kind: 'single', covered_share: 1,
                       matches: [{ state: 'NY', district: 12, share: 1 }] };
DISTRICTS['73950'] = { zip: '73950', kind: 'partial', covered_share: 0.1367,
                       matches: [{ state: 'TX', district: 13, share: 0.1367 }] };
(async () => {
  const out = {};
  const status = nodes['reps-zip-status'];
  body.appendChild(form);   // the server sends the form inside the slot
  s.initZipInPlace();
  await submit('73949');
  out.text = body.textContent; out.stored = home(); out.focus = focused;
  const again = button('Try another ZIP code');
  if (again) {
    out.formGone = !body.querySelector('form');
    status.textContent = 'an old status line';
    again.listeners.click[0]();
    out.again = { text: body.textContent, status: status.textContent, focus: focused, stored: home() };
    const fresh = body.querySelector('form');   // the box it brought back, not the first one
    fresh.input.value = '10001';
    for (const fn of fresh.listeners.submit || []) await fn({ preventDefault() {} });
    out.retry = body.textContent;
    local.removeItem('cv-home');
  }
  out.cached = {};
  for (const zip of ['75001', '75002', '73950']) {   // answers the browser cached before the switch
    await submit(zip);
    out.cached[DISTRICTS[zip].kind] = { text: body.textContent, stored: home() };
  }
  await submit('11201');   // New York's lines did not change
  out.newYorkSplit = body.textContent;
  local.setItem('cv-home', JSON.stringify({ state: 'NY', district: 4, savedAt: '2026-11-01' }));
  await submit('73949');   // a Texas ZIP typed by a reader whose saved district is in New York
  out.otherText = body.textContent; out.otherStored = home();
  local.removeItem('cv-home');
  local.setItem = () => { throw new Error('refused'); };   // private browsing
  await submit('10001');
  out.refused = body.textContent;
  process.stdout.write(JSON.stringify(out));
})().catch((e) => { console.error(e); process.exit(1); });
"""


@needs_node
def test_bill_slot_new_lines():
    out = _node(_NEW_LINES_SLOT_SCRIPT)
    cached = out["cached"]
    assert set(cached) == {"single", "split", "partial"}
    for text in (out["text"], out["otherText"], *(answer["text"] for answer in cached.values())):
        assert render.NEW_LINES_NOTE in text
        assert not re.search(r"District \d", text)
        assert "vacant" not in text and "Test Member" not in text and "Remembered" not in text
    assert "couldn't match ZIP" not in out["text"]
    assert OUTSIDE_73949 in out["text"]
    assert OUTSIDE_73949.replace("73949", "73950") in cached["partial"]["text"]
    assert not any("land area" in cached[kind]["text"] for kind in ("single", "split"))
    assert out["stored"] is None and all(answer["stored"] is None for answer in cached.values())
    assert "ZIP 11201 spans two House districts" in out["newYorkSplit"]
    assert out["otherStored"]["state"] == "NY"            # the saved district is left alone
    assert out["focus"] == "your-reps-h"


@needs_node
def test_bill_slot_offers_another_zip_after_the_new_lines_note():
    # An answer that was not saved has no Change or Forget to undo a mistyped ZIP.
    label = "Try another ZIP code"
    out = _node(_NEW_LINES_SLOT_SCRIPT)
    assert out["formGone"] is True
    assert out["text"].index(OUTSIDE_73949) < out["text"].index(label)     # the button comes last
    assert out["again"] == {"text": "", "status": "", "focus": "reps-zip-form-field", "stored": None}
    assert "Remembered: New York, District 12" in out["retry"]             # the box it brings back works
    assert label not in out["retry"]                                       # a saved answer has Change and Forget
    assert label in out["otherText"]                                       # Texas typed, New York saved
    assert label in out["refused"] and "Remembered" not in out["refused"]  # the browser refused to save it


def test_home_js_has_one_saved_district_reader():
    home_js = (ROOT / "static" / "js" / "app.js").read_text()
    assert "function readHome" not in home_js and "localStorage" not in home_js
    assert "readHome()" in home_js


# --- District numbers on votes ---

HOUSE_VOTE = "house/119_2_00295"


def _vote_page(ds: DataService) -> dict:
    page = ds.get_bill_page(119, "hr", 4795)
    return next(rc for rc in page["roll_calls"] if rc["key"] == HOUSE_VOTE)


def _api_districts(ds: DataService, congress: int) -> dict:
    rows = [{"bioguide_id": "G000602", "state": "NY"}]
    ds.annotate_roll_call_members(rows, False, congress)
    return rows[0]["district"]


def test_old_votes_lose_district_numbers_when_the_roster_changes(data):
    ds = DataService(data)
    assert ds.roster_congress() == 119
    rc = _vote_page(ds)
    assert {r["district"] for r in rc["members"] if r["covered_id"] == "G000602"} == {4}
    html = render._rc_block(rc, True)
    assert 'data-current="1"' in html and '<span class="rc-seat">District 4</span>' in html
    assert _api_districts(ds, 119) == 4

    _seat_new_congress(data)
    ds = DataService(data)
    assert ds.roster_congress() == 120
    rc = _vote_page(ds)
    assert all(r["district"] is None for r in rc["members"])
    html = render._rc_block(rc, True)
    assert 'data-current="0"' in html and "District" not in html
    assert _api_districts(ds, 119) is None and _api_districts(ds, 120) == 4


def test_new_votes_wait_for_the_new_roster():
    # The members step can fail its floor while the vote steps still run: a 120th vote with the
    # 119th's member list prints no district.
    assert _api_districts(DataService(FIXTURES), 120) is None


def test_roster_without_terms_reads_as_the_119th(tmp_path):
    (tmp_path / "members.json").write_text(json.dumps({"members": [{"bioguideId": "G000602"}]}))
    assert DataService(tmp_path).roster_congress() == 119


# --- The weekly sync ---

def test_vote_list_has_both_sessions_of_the_120th():
    assert {(119, 1), (119, 2), (120, 1), (120, 2)} <= set(sync.CONGRESSES)


@pytest.mark.asyncio
@pytest.mark.parametrize("today, congress, refetched", [
    ("2026-12-26", 119, True),
    ("2027-01-09", 119, True),
    ("2027-01-09", 118, False),
    ("2027-03-27", 119, True),    # the last Saturday inside the 90 days
    ("2027-04-03", 119, False),
    ("2027-04-03", 120, True),
])
async def test_refresh_window(tmp_path, today, congress, refetched):
    """The Congress that just ended is re-checked for 90 days: bills passed in its last weeks
    become law after January 3."""
    bill = {"congress": congress, "type": "HR", "number": "1", "title": "A bill", "fetchedDate": "2026-06-01",
            "latestAction": {"actionDate": "2026-06-01"}}
    (tmp_path / "bills.json").write_text(json.dumps({"bills": [bill]}))
    votes = tmp_path / "votes" / "house"
    votes.mkdir(parents=True)
    (votes / f"{congress}_1_00001.json").write_text(json.dumps(
        {"congress": congress, "session": 1, "vote_number": 1, "vote_date": "2026-05-01", "document": "H.R. 1"}))
    client = MagicMock()
    client.get_bill = AsyncMock(return_value={"bill": {**bill, "title": "Fresh"}})
    client.get_bill_summary = AsyncMock(return_value={"summaries": []})
    await sync.sync_bills_from_votes(client, tmp_path, today=today)
    assert bool(client.get_bill.await_count) is refetched


@pytest.mark.asyncio
@pytest.mark.parametrize("now, congress", [(BEFORE, 119), (JAN9, 120)])
async def test_member_without_votes_is_in_the_current_congress(tmp_path, now, congress):
    member = {"bioguideId": "Z000999", "name": "New, Member", "stateCode": "NY", "district": 4,
              "chamber": "House of Representatives"}
    (tmp_path / "members.json").write_text(json.dumps({"members": [member]}))
    await sync.build_member_votes(tmp_path, now=now)
    record = json.loads((tmp_path / "member_votes" / "Z000999.json").read_text())
    assert record["congresses"] == [congress] and record["votes"] == []
