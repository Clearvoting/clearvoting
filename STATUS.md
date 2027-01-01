# ClearVote (ClearVoting) — Status

**What:** Unbiased congressional voting records with AI-generated plain-language bill summaries
**State:** Deployed to Render (auto-deploys from `main` on GitHub)
**URL:** ClearVoting.org
**Elevated:** Co-primary project (Mar 2026) based on LinkedIn traction

## CURRENT STATE (2027-01-01) — read this first

**Live.** The September 2026 redesign was merged on October 22, 2026 (PR #34) and has been live since October 23. `main`
deploys to Render on every push. The weekly data sync runs on Saturdays and has lately finished anywhere between 10 AM and
9 PM Eastern, so don't merge on a Saturday.

**Live since December 29, 2026: `january-update`.** It prepares the site for the 120th Congress, which starts at noon
Eastern on Sunday, January 3, 2027:
- The site switches by itself at that moment. A California, Florida or Texas ZIP code then shows the senators and a link to
  house.gov, not a House member, because our ZIP table still uses the old district lines.
- The "Seats on the ballot" section disappears at the same moment.
- The weekly checks keep passing when members leave or a seat is empty.
- Eight plain-English summaries of replaced bill text are withheld, with an entry under Corrections on the methodology page.
- A withheld summary now says it was withheld, on the bill page and in every list. Bills that never had one keep their wording.
- Five bills say when their text was replaced (S. 1383, S. 1318, H.R. 4521, H.R. 7147, H.R. 6500). The titles of S. 1383 and
  S. 1318 say so too.
- A saved California, Florida or Texas district is deleted on the reader's next visit after the switch.
- The AI job runs by hand only, and fails if no credential is set.

**Live since December 31, 2026: `outcome-claims`.** It corrects what bill pages say about outcomes:
- Seventeen summaries that misstated what had happened are withheld, with an entry under Corrections that lists them. One
  line that would stop being true on January 3 is gone from H.R. 139.
- The summary heading says "What it would do" unless the bill became law, or is a resolution that needs no signature and
  was adopted.
- A resolution adopted without a roll call (by voice vote, for example) counts as adopted when its published text says so.
- "No final vote yet" drops "yet" once our newest bills belong to a later Congress.
- "The official summary is below" appears only when there is one.
- A test now fails if a shown summary opens with "Congress voted...", "Congress used..." and the like about a bill both
  chambers did not pass.

**Live since January 1, 2027: `replaced-texts`.** In December the Senate replaced the text of four bills, after our summaries were
written. The home page named the newest vote after the old text. Found on January 1 by a review:
- Thirty-two more summaries are withheld. Thirty-one described an earlier version of the bill than the last one Congress voted on
  (the corrections log on /methodology lists them), and H.Res. 1009 (118th) is a debate rule.
- Seven more bills say on their page when the text was replaced, or added to (S. 1353). Which votes came before the change is
  worked out from the votes on the page (`text_replaced_note` in `app/render.py`).
- About 460 bill pages now say that Congress.gov's own summary describes the bill before a chamber passed or changed it.
- Five more titles carry a mark in lists, in front of the name (`TITLE_MARKS`, seven in all): four because some votes beside them were on another
  text, and S. 1353 because its name covers only one part of the bill. The mark on S. 1383 now names the SAVE America Act.
- When a chamber accepted the other chamber's changes and added more, the vote's sentence now says so (eleven votes).
- A summary is withheld by itself once Congress.gov lists a text that a chamber passed ("Engrossed ...") after the one the
  summary was written from, or while the sync has not been able to list a bill's newest text. A new summary names the day of
  its text (`text_date`); the ones without it count as written on October 30, 2026. After reading a passed text that leaves
  the summary true, add the bill and the text's date to `CHECKED_AMENDMENTS` in `app/services/data_service.py`.
- The rule misses a change Congress.gov does not list (S. 1353): add that bill to `TEXT_REPLACED`, which counts too.
- Thirty of the 32 are left over from before July 2, 2026. Until then the AI writer was given the first official description of a
  bill, the introduced version. That was fixed (#25) and the laws were redone on July 7 (#27), but not the bills that did not
  become law.

**Next.** Until a data sync runs after January 3, the site lists the members of the 119th Congress, with the date of that
list. The first scheduled sync is Saturday, January 9. To update sooner, run the weekly sync by hand once Congress.gov lists
the new members. If it fails at "Sync members", that list was still incomplete: the site keeps the old one, and the sync can
be run again. The January 2 sync makes one very large data commit (about 95,000 lines), which is expected.

**Not done yet.**
- Compare the summaries still shown with the text Congress last voted on. Of the 1,472, 1,134 have the words they had before the
  July 2 fix. For this update they were only screened. A full reading began the same day and is finding more wrong ones.
- Five older laws have the opposite problem: the headline of the final law also stands over earlier votes on a different text
  (H.R. 1437, 4346, 6833 and 7776, and S. 2938, all 117th).
- New summaries for the 57 bills withheld in these three updates (needs an AI run; the AI job skips a bill that already has one). Two more have lines that are out of date:
  H.Res. 24 and H.Res. 1512 of the 117th. S.J.Res. 82 and S.J.Res. 84 (119th) say a rule no longer applies, though neither
  took effect.
- Four concurrent resolutions that both chambers adopted name only the chamber that took a roll call (S.Con.Res. 5 and 14 of
  the 117th, H.Con.Res. 25 and 57 of the 118th).
- H.Con.Res. 86 (119th) was adopted by both chambers without the President's signature. Whether that binds the President
  is disputed, and its page doesn't say so.
- ZIP data on the new district lines for California, Florida and Texas. The Census Bureau's ready-made ZIP table is due in
  2027, but its block-by-block file for the 120th Congress is already posted, so the table could be built from that.
- H.R. 5334 has Senate votes from before its text changed, and its page doesn't say so.

The session notes below are history. The operational notes, weekly jobs and key files are still current.

## SESSION HANDOFF (2026-09-26) — REDESIGN BUILT & VERIFIED (history)

**State.** All 40 plan tasks built and reviewed on branch `redesign/2026-09` (worktree `~/.clearvote-worktrees/redesign-2026-09`),
plus two QA fixes (district pages no longer repeat their h1 — `71d55b5`; the ZIP finder says "5-digit ZIP code" — `1d4908c`).
Tests 370 → 1,489 passing. QA report: `docs/reviews/2026-09-26-redesign-qa-report.md` (verdict Pass). `main`'s weekly-sync data
merged in (`789609e`, merge not rebase — the permission classifier refuses rebases) and derived files regenerated (`1539a7a`).
All six cut-first extras landed; nothing was cut. Backup ref of the pre-merge head: `backup/pre-main-merge-2026-09-26`.

**Next.** (1) Push `redesign/2026-09` and open the PR with body `~/.clearvote-worktrees/tools/qa/pr-body-final.md` (needs
Joseph's OK — outward-facing; `gh` was denied by the permission layer on 2026-09-26). (2) Joseph: VoiceOver pass on the branch
(steps in the PR body), then merge — Render auto-deploys `main`. (3) Joseph at merge: Cloudflare Cache Rule + HIT check (PR
body "Ops steps"). (4) After the first weekly sync post-merge: confirm the new votes-index / state-overview / share-card steps ran.
If `main` gains more weekly-sync commits before merge: `git merge --no-ff origin/main`, then `sync.py --step votes-index` and
`--step state-overview` (CONGRESS_API_KEY=offline-rebuild), pytest, commit.

**Optional cleanup (not this PR).** `data/synced/member_votes/C001127.json` is an orphan (no entry in members.json; on main since
cb27fb4) — validate warns, does not fail.

## SESSION HANDOFF (2026-09-22) — (previous)

**Where the work lives.** Branch `redesign/2026-09` in the worktree `/Users/josephgarcia/.clearvote-worktrees/redesign-2026-09`
(off origin/main f1dc535; frontend identical to live). The main checkout at `Projects/Non-Profit/ClearVote` is untouched and
~49 commits behind — do not work there. Persistent helper artifacts (outside the repo, survive scratchpad wipes):
`/Users/josephgarcia/.clearvote-worktrees/tools/` — `shots/shoot.mjs` (Playwright batch screenshots, desktop 1280 + mobile 375,
prints scrollWidth), `data/zip_districts.json` + `build_zip_crosswalk.py` (+ `raw/` Census files), `data/senate_2026.json`
(verified against senate.gov 2026-09-19: Cornyn TX regular, Moody FL special), `design/` (four proposals + mockups + judge
screenshots), `plan/index_tasks.py`. Launchable workflow scripts (must live under the vault): `~/Claude/.claude/workflows/clearvote/`
— `design-workflow.js`, `spec-critique-workflow.js`, `plan-workflow.js`, `build-workflow.js`.

**Done (all committed on the branch).**
1. Review — `docs/reviews/2026-09-10-redesign-review.md`: 63 verified findings (2 P0, 18 P1, 35 P2, 8 P3), 18 protect-this items,
   8 themes, guardrails, Appendix C (independent critic: gaps, unverified claims, contradictions). Brief: `…-review-brief.md`.
2. Design panel — `docs/superpowers/specs/2026-09-18-design-panel/` (README has the scores): Spine 135, Broadsheet 133, Share 130,
   Evolve 130; winner votes citizen+PM → Spine, designer → Broadsheet.
3. Design spec — `docs/superpowers/specs/2026-09-18-clearvoting-redesign-design.md` (659 lines, 12 sections: IA/URLs, page specs
   with every fallback state, ZIP feature, tokens with computed contrast, glossary, WCAG list, reach, 19 backend touches, F01–F63
   coverage, deferrals). **Critique done 2026-09-22** (`795b22f`): 4 critics (feasibility/user/trust/F01–F63 traceability) raised
   115 issues (10 blocker, 52 major), all fixed (9 partial fixes declined with reasons, §2.5); a completeness check made 10 inline
   fixes → "ready with notes". Spec is now 1,107 lines; adds sync-time `votes_index.json`, merge-by **2026-10-13** + cut-first list (§10.3).
4. Baseline: 370 tests pass from the worktree with the main checkout's venv; app boots locally (`uvicorn app.main:app --port 8011`).

**Plan done 2026-09-25** (`04d9e39`): `docs/superpowers/plans/2026-09-18-clearvoting-redesign.md` (40 tasks, ids `T<step>.<n>`, 11 phases =
spec §10.3 commit order) + `docs/reviews/2026-09-18-redesign-plan-review.md` (verdict **Ready**; 141 issues, 2 P0/54 P1 all resolved).
Task index: `~/.clearvote-worktrees/tools/plan/tasks.json` (build positions n=1..40; cut-first = n 31, 33–37; minimum shippable = the rest).
Plan working files (fragments, map.json, review-log.json, assemble_plan.py) live in `~/.clearvote-worktrees/tools/plan/` (a git repo).
Build launched 2026-09-25 with `start: 1` — see `docs/reviews/build-2026-09/` for per-task reviews and `git log` for progress.

**Not done.** Build (+ adversarial plan review) → build → QA → push + PR (Joseph merges).

**Next session, in order (each is one Workflow call; the scripts carry all context).**
1. ~~Spec critique~~ — done 2026-09-22 (`795b22f`, `5cdc26e`). ~~Plan~~ — done 2026-09-25 (`04d9e39`).
   Plan workflow launched 2026-09-22 as run `wf_4ddf70c2-75c` (resumable only in that session; otherwise relaunch fresh).
2. Plan: `Workflow({scriptPath: ".../plan-workflow.js"})` — architect map → parallel task writers → assembled plan at
   `docs/superpowers/plans/2026-09-18-clearvoting-redesign.md` → 3 adversarial reviewers → revised plan + review doc at
   `docs/reviews/2026-09-18-redesign-plan-review.md`. Read the review's readiness verdict before building. Commit both.
3. Build: `python3 ~/.clearvote-worktrees/tools/plan/index_tasks.py <plan.md> > ~/.clearvote-worktrees/tools/plan/tasks.json`, then
   `Workflow({scriptPath: ".../build-workflow.js", args: {tasks: <contents of tasks.json as a JSON array>, start: 1}})` — sequential:
   fresh implementer per task (TDD, smoke, commit) → reviewer → up to two fix rounds; stops on ANY task that does not pass review
   (never builds on a failed task); returns `next_start`. Tasks titled "(cut-first)" can be skipped with `start`/`stop` if behind on Oct 6.
   Relaunch with `start: <next_start>` after any stop. Per-task reviews land in `docs/reviews/build-2026-09/`.
4. QA (`/qa` against the local server, all pages at 375/768/1280 + every fallback state), update this STATUS + NOW.md, push the branch,
   open the PR (Joseph merges; Render auto-deploys main).

**PM decisions — all confirmed by Joseph 2026-09-22 and baked into plan-workflow.js.** Spec §2.5 adds: (A) member narratives withdrawn
(34/150 used "leans" stance labels) and `/summary` deleted; (B) "Key votes 4 yes + 4 no" → "Recent votes" (8 newest decisive, any position);
(C) the 115 `needs_review` summaries (failed the site's own grader) withheld; (D) merge-by 2026-10-13, cut extras if behind on Oct 6. Earlier:
(a) About page names "Joseph Garcia" as maintainer; contact = the feedback form only, no email published. (b) No Render plan change
in this PR (cold start deferred to ops). (c) The AI "supporters say / critics say" module is removed (unsourced text is not content);
campaign money is one dated 2024-cycle sentence with an FEC link for the 80 members who have data. (d) "On the ballot" copy always
describes the seat, never the person.

**Gotchas that cost days.** Workflow resume replay is keyed by agent-call ORDER: parallel agents that finish in a different order on replay miss the cache, so keep long runs sequential (the build is) and persist results to files; cap live agents (~4); split any agent that cannot finish inside one usage window. Usage-limit windows cut workflows mid-run: resume with `resumeFromRunId` in the SAME session; after a
session-id rotation the journal is gone — scripts accept `args.done` / `args.start` to skip finished work. Keep verifiers cheap
(grep/curl first, ≤2 screenshots, effort medium; ~200k tokens per screenshot-heavy agent). Never keep phase artifacts only in the
scratchpad. `Workflow({scriptPath})` only accepts paths under the vault. Do not use the Playwright MCP inside workflow agents (shared
browser) — use `tools/shots/shoot.mjs`. Deploy is PR → Joseph merges; direct push and self-merge are blocked.

## SESSION HANDOFF (2026-07-02) — (previous)

Full project/UI review + both P0 fixes + votes refresh + AI backfill: **shipped, merged,
and live.** One open PR (#24, docs-only: the review report + this STATUS update).

### What shipped this session (2026-07-01/02)
- **Full project review** (53 verified findings, 8 dimensions): see
  `docs/reviews/2026-07-01-full-project-ui-review.md` — it contains the prioritized
  week-by-week plan for what's next. Read it before starting new work.
- **PR #21 — waitlist emails persist to Google Sheets** ("Notify Signups" tab, auto-created).
  They previously died on Render's ephemeral disk every deploy.
- **PR #22 — vote dates stored as ISO 8601** → member vote records finally sort
  chronologically (was lexicographic: September 2021/2025 interleaved, June 2026 buried).
  Same-day votes tiebreak by roll-call number. Rebuilds no longer wipe AI scorecards.
  Shared `formatVoteDate()` in vote.js renders dates on member/bill pages.
- **PR #23 — votes refresh + AI backfill**: Senate through #192, House through #233,
  25 new bills (1,550 total), and **coverage back to 1,550/1,550 (100%)** — 29 summaries
  + 29 argument sets + Gallagher narrative generated via claude CLI on the Max plan
  (149/149 narratives). Member votes rebuilt so plain one-liners reach member pages.

### Top next-session priorities (in order)
1. **ANTHROPIC_API_KEY secret on GitHub** (Settings → Secrets → Actions) — unchanged #1.
   Saturday's sync adds bills; without the secret they sit summary-less until someone
   repeats this session's manual CLI run (which also required an interactive
   `claude auth login` — expired CLI tokens 401 silently).
2. **Homepage "Latest Vote" hero** renders raw official titles (broken grammar) even though
   plain one-liners exist — static/js/app.js `_build_latest_vote`; worst on mobile. (P1 in
   the review; highest-visibility remaining bug.)
3. **Regenerate member narratives/scorecards** — they were generated from the pre-fix
   mis-sorted vote lists; the data layer is fixed, narratives still reflect arbitrary
   samples. Scorecards are empty for 148/149 members (rebuild-wipe bug, now fixed).
4. **Trust pages** — footer Privacy/Methodology links point to /about which has neither,
   while the site collects emails. Review doc has the details.
5. **Rate limiting is inert in production** (limiter keys on proxy IP; one uvicorn flag).
6. Orphan cleanup: `member_votes/C001127.json` (member left Congress ~April).

### Operational notes / gotchas (still true)
- **Deploy = PR → merge → Render auto-deploys main.** Direct push AND self-merge of
  Claude-authored PRs are blocked; Joseph merges (or explicitly authorizes a merge).
- **The old `redesign/v4-homepage` stale-checkout hazard is RESOLVED** — the main checkout
  was reset to main on 2026-07-02 after salvaging this STATUS.md (the June 20 handoff had
  never been committed). Still: prefer fresh worktrees off origin/main for code edits.
- Local `mockups/` folder (v4 design reference) is untracked-local — don't delete.
- Lesson kept: read the actual rendered page, not just the metrics.

### Weekly GitHub Actions
- weekly-sync.yml (Saturdays) — government data sync, reliable.
- ai-sync.yml (started by hand; no schedule) — AI generation; fails with a message until the
  CLAUDE_CODE_OAUTH_TOKEN secret exists (Max subscription, preferred) or ANTHROPIC_API_KEY
  (pay-per-token). Put the Sunday schedule back when one is added.
- tests.yml — pytest on every push/PR.
- Party affiliations hidden by default. "Facts only. No opinions. No spin."

## P0 Fixes Shipped (2026-06-10, pending merge)
1. **Member pagination** — live site had only 20 members/state and ZERO senators (API
   first-page truncation). Now 148 members incl. senators, with sanity floors that abort
   the sync on truncated data.
2. **Model retirement** — all 9 AI call sites pinned claude-sonnet-4-20250514 (retires
   Jun 15). Now a shared CLAUDE_MODEL constant = claude-sonnet-4-6.
3. **Bill-vote matching** — "H.R. 1" substring-matched H.R. 1002 etc. and ignored
   congress; also rescanned 4,605 files per request (seconds, event-loop blocking).
   Now an exact in-memory index: HR 1 went 268 wrong votes/12MB → 24 right votes/7KB.
4. **Vote cap** — 500/session cap silently truncated 5 sessions; raised to 1500
   (backfill happens via weekly sync).
5. **Health endpoint** now reports record counts + summary coverage (was invisible).
6. Repo reconciled: April's stranded work (no-overall-stats narratives) committed;
   docs reorganized into docs/archive + docs/reviews.

## Data (2026-10-30, Sunday AI job run locally on the Max plan)
4 states (NY, FL, CA, TX), 150 members incl. senators, 1,658 bills, 1,658 AI summaries
(100%; 129 flagged needs_review and withheld, incl. 119-sres-852), argument sets and member
narratives withdrawn by the redesign, vote dates ISO 8601 & chronologically sorted, donations
2024 cycle (stale — see open items). Votes through House roll call 314 (Sep 16) and Senate
256 (Sep 30). The cloud Sunday AI job still has no secret (7-second no-op runs).

**AI model: Claude Sonnet 5.5** (switched 2026-10-30 from Sonnet 4.6). On the 2 bills compared,
5.5 drafts had 0 confirmed factual errors vs 2 for 4.6, and won 8/8 blind judge votes. The 5.5
grader is stricter: expect a higher needs_review rate than 4.6's ~7%. The grader rubric no longer
asks for outside facts ("if publicly known"), which contradicted the writer's source-only rule.

**2026-09-28 member-profile refresh:** the 106 bills voted on since July had no summaries
(member profiles showed raw titles for 95%+ of Jul–Sep votes). Generated all 106 via the
pipeline, then fact-checked every one against its source text (2 lenses + 3 skeptics per
finding): 34 had verified errors (7 critical, e.g. a rule resolution described as the bill
it schedules; a "consider adopting" standard described as a mandate). Rewrote with the
verified errors as feedback and re-checked until clean (34 → 12 → 3 → 0 bills with verified errors). Also
fixed the grader never seeing the bill text (it flagged true details as "fabricated").

## Open Items (priority order)
1. **Add CLAUDE_CODE_OAUTH_TOKEN secret** on GitHub (Settings → Secrets → Actions)
   → ai-sync.yml takes over generation in the cloud on the Max subscription ($0/mo;
   token from `claude setup-token`, lasts ~1 year). Keeps summaries current as the
   weekly sync adds bills. This is the single biggest remaining infra fix — the
   manual laptop loop won't self-heal. (ANTHROPIC_API_KEY still works as the
   pay-per-token fallback, ~$5-10/mo.) **Evidence it matters:** ai-sync ran every
   Sunday Jul–Sep, exited in ~7s as "success" (no secret), and 106 bills went
   unsummarized for 11 weeks without any alert.
2. **Analytics** (P1): Plausible/Fathom + Search Console — SEO shipped (server-side
   meta/OG/sitemap/robots), but nothing measures it yet; North Star is unmeasurable.
3. **Donations**: 2026 cycle + House office-filter bug + monthly CI step (still 2024).
4. **Trust pages**: privacy policy, methodology/corrections (needed before email capture
   collects addresses via /api/notify).
5. **House votes on bill pages** (synced but never rendered; 83% of bills affected)
6. Donations: 2026 cycle + House office-filter bug + monthly CI step
7. Trust pages: privacy policy, who-runs-this, corrections/methodology

## API Keys
- `CONGRESS_API_KEY` in `.env` (valid)
- `ANTHROPIC_API_KEY` placeholder locally; ai-sync.yml prefers the
  `CLAUDE_CODE_OAUTH_TOKEN` GitHub secret (Max subscription via `claude setup-token`)

## Key Files
- `sync.py` — data sync pipeline (`--step members|bills|...`, `--ai-only`, `--skip-ai`)
- `app/services/grader_common.py` — shared CLAUDE_MODEL constant
- `app/services/ai_summary.py` — bill summary prompt (12 neutrality rules)
- `.github/workflows/` — weekly-sync.yml, ai-sync.yml (new), tests.yml (new)
- `data/synced/` — all synced JSON data

## Sync Notes
- `sync.py --step members --states NY,FL,CA,TX` — pass all states (overwrites members.json)
- Member count floors abort sync on truncated data (vacant seats tolerated)
- Senate/House votes and bills are incremental; AI steps skip existing items
- Bill summaries ONLY (skips narratives/scorecards/arguments that `--ai-only` would also run):
  `python -c "import asyncio, sync; asyncio.run(sync.sync_bill_summaries(sync.SYNC_DIR, None))"`,
  then `--step member-votes` and `--step validate`. The local CLI needs `claude auth login`
  when it 401s; Max-plan session limits pause runs (incremental, just rerun).

## Virtualenv
`.venv`, Python 3.13 — recreated 2026-06-10 (`python3 -m venv .venv && .venv/bin/pip install -r requirements.txt`)

## Date Created
2026-03-05 · Last updated 2026-09-28
