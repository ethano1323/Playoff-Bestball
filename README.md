# NFL Playoff Best Ball Draft Assistant (DraftKings + Underdog), v2.14.2

This is a static web app (GitHub Pages) plus a free daily data job (GitHub Actions). While you draft, it ranks every available player by **expected value (EV) to your roster**: his value now plus the expected value of your next pick. Who will still be there is simulated from ADP.

## What's new in v2.14.2: hundreds of saved drafts

**Room:** each saved draft takes about 1.6 KB, so 500 drafts take 0.8 MB, against a browser database limit measured at 10.7 GB (Chrome allows a share of free disk space). Nothing needs to be raised.

**Speed:** My Drafts used to re-score every saved draft against today's data (**EV now**) each time you opened the tab, refreshing the whole model once per draft: 3.5 s with 500 drafts. Now:

| 500 saved drafts | Before | v2.14.2 |
|---|---|---|
| Open My Drafts, first time after a data / settings / override change | 3.5 s (page frozen) | **0.05 s**; EV now fills in the background (~2 s, progress shown in the KPI) |
| Open again | 3.5 s | **0.03 s** (cached) |

The cache resets on its own when the data, Settings, team or player overrides, or your ADP file change.

## What's new in v2.14.1: saved drafts no longer get overwritten

**Problem:** My Drafts stopped at about 7 and new saves replaced old ones. All saved drafts sat inside one browser-storage entry with the whole ADP file, the draft in progress and settings, and it was rewritten on every pick. Two things could wipe drafts:
1. **Another open tab or window** of the site wrote its older copy of the whole list back on its next pick.
2. **The browser's ~5 MB storage limit,** which every app on your `github.io` address shares (your other models included). Once full, saves failed **silently**, and a reload showed the last copy that fit.

**Fix:**
- **Separate records:** each saved draft is its own record in the browser's database (IndexedDB, far larger limit). Saving or deleting one draft never touches the others, so other tabs can't overwrite them.
- **Existing drafts move over automatically** on first load. They stay in the old place until the move is confirmed.
- **Each site keeps its own list** (DraftKings / Underdog).
- **Storage-full warning:** if the browser's storage fills up again, a warning bar says your draft in progress or settings aren't being saved, instead of failing silently.
- **Fallback:** if a browser blocks the database, drafts get their own separate storage entry.

Tested: 7 old-format drafts moved over, then saved to 20. Two tabs saving at once kept every draft (19 of 19). Saving while storage was completely full worked and survived a reload. Delete, Delete all, Export and Import all worked, and the DK and UD lists stayed separate.

**Drafts already overwritten can't be recovered,** unless a tab that still shows them is open (Export from it first) or you exported a backup.

## What's new in v2.14: your own seeds

**Teams & Odds** has two new override columns, so you can draft for the bracket you expect:

| Control | What it does |
|---|---|
| **Lock seed** (auto · 1–7 · Out) | Puts the team in that seed in **every** one of the 10,000 simulations; it swaps seeds with whoever held it there. **Out** gives its seed to a non-playoff team from its conference, picked in proportion to that team's playoff odds. Playoff games are then re-simulated, so all 10,000 brackets stay in play |
| **Seed %** (click to edit) | Your chance of each seed, e.g. BUF 1 seed 70%. Blank = auto; blank seeds share what's left. Uses the same reweighting as Playoffs / Plays Conf / Plays SB % |
| **Copy team overrides from DraftKings / Underdog** | Each site keeps its own overrides; one click copies the other site's |

- **What follows from your seeds:** Wild Card matchups (2v7, 3v6, 4v5), byes (1 seed scores 0 in DK R1), home field, the reseeded bracket, round and Super Bowl odds, and all board values. Example: lock JAX 4 and KC 5 and they meet in 100% of Wild Card games (was 26.5%), so KC players drop in value for a JAX stack (see the 4-vs-5 check: Walker −36% vs −16% for a control).
- **Why locks don't reweight:** filtering to the simulations where JAX is already the 4 seed and KC the 5 left about 2,300 effective simulations; adding PIT out left about 250. That made each bracket outcome count far too much. Swapping keeps 10,000 (tested: effective simulations 10,000 with 3 locks).
- **Warnings:**
  - Two teams locked into the same seed (the later one wins the tie).
  - Division-mates both locked into seeds 1–4 (only one can win the division).
  - Seed % adding up to more than 100% (or more than a Playoffs % override).
  - Any override the simulations can't match.
  - Fewer than 400 effective simulations left by reweighting.
- **Checked:** workers vs one core with 3 locks + a seed %: 0.0 difference in every Draft EV and 2-pick EV. Locks survive a reload and ⟳ Refresh data (they're re-applied to the new simulations).

## What's new in v2.13.2: Super Bowl outs

**Problem:** once a position was covered, the model blocked every player at it, including the one piece that finishes a second Super Bowl pairing. Example: McCaffrey, Kittle, Smith-Njigba, P. Washington, Lawrence, Deebo, J. Meyers, Darnold, J. Warren. RB was covered (McCaffrey + Warren), so Emanuel Wilson, Chris Rodriguez and J.K. Dobbins were all blocked. The simulations never tried a 3rd RB, so SEA vs JAX could never get an RB.

**Fix:** every AFC × NFC pairing of teams you've stacked (2+ players each) is an **SB out**. If that pairing is still missing a starter, a player from either team who fills the slot stays draftable, even at a covered position, up to the position max.
- **Starter slots:** DraftKings RB 1 · WR 2 · TE 1; Underdog RB 1 · W/T 2.
- **QB is never an out:** a covered QB is still never recommended (a 2nd QB is your call).
- **Roster minimums still win:** when your remaining picks are needed for minimums, outs wait.
- **Simulated properly:** out-fillers get a 2-pick EV and a Draft EV, and the simulated drafts can take them.
- **Board tag:** a purple **SB out** tag on the player; hover to see which pairing he completes.

| Example roster, pick 58 | Before | v2.13.2 |
|---|---|---|
| Chris Rodriguez Jr. (JAX RB) | blocked (#34) | **#8, top RB** (Draft EV 45.8) |
| Emanuel Wilson (SEA RB) | blocked (#38) | #12 |
| J.K. Dobbins (JAX RB) | blocked (#43) | #16 |
| Non-stack RBs (e.g. Jordan Mason) | blocked | still blocked (RB covered) |

- **TEs:** TE wasn't covered (Kittle's SF likely has a Wild Card bye), so TEs were never blocked. Strange and Barner now carry the SB out tag.
- **Why Likely still ranks above Strange:** Isaiah Likely projects 16.0 to Strange's 8.3, Strange is listed Out 85%, and DK's TE max of 2 means one TE pick fills it. SEA vs JAX is about a 1.8% Super Bowl (SEA 10% × JAX 18%).
- **Tested and dropped:** a top-heavy (squared) Super Bowl payoff. It moved these values by less than 0.5 and would have re-calibrated the whole model, so scoring is unchanged.

## What's new in v2.13.1

**Board filters by site:** DraftKings All · QB · RB · WR · TE · **Flex**; Underdog All · QB · RB · W/T · **Flex** (Flex = any RB, WR or TE).

**Teams & Odds → Plays Conf %** override, next to Playoffs % and Plays SB %. Like the others it reweights the simulations, so every other number (other teams' odds, seeds, matchups, values) stays consistent. A warning appears if overrides contradict each other (e.g. Plays SB 70% > Plays Conf 60%). Coverage table columns are evenly spaced.

## What's new in v2.13: position coverage replaces draft capital

**Old:** picks weighted by round (1 / .75 / .5 / .3 / .15) vs starting slots; covered at 85%.
**New:** projected playoff value vs a typical roster.

| Item | Rule |
|---|---|
| Required starters | DraftKings QB 1 · RB 1 · WR 2 · TE 1 · Underdog QB 1 · RB 1 · W/T 2 (FLEX is your choice, not required) |
| Your value per round | Expected points of your best k players at the position whose team plays that round (projection × health × matchup). A likely 1 seed is worth ≈0 on Wild Card weekend (multiplied by his chance to play, not his bye chance) |
| Baseline | The same for the **starters** of 48 ADP-drafted rosters (their first QB, RB, 2 WR/W-T, TE drafted), so one elite starter can cover his slot; your depth still helps (a 2nd RB on a Wild Card team covers a bye) |
| Covered | **Full tournament ≥ 100%** (all 4 rounds, equal weight, so it doesn't re-count Super Bowl odds your settings already weigh) **and Wild Card ≥ 75%** of baseline. Both adjustable: Settings → Roster rules |
| Effect | Covered positions stop at your roster minimum; a **covered QB is never recommended again** (a 2nd QB is your call). Roster max and team limits unchanged |
| Display | My roster → **Position coverage**: Have · Tourney % · Wild Card % (green = met) · Status (covered / need Wild Card / need N / open). Hover a row for round-by-round points |

Checked (Underdog): Burrow alone → QB 111% / WC 171%, covered. CMC + Purdy + Kittle + Evans → QB 136% / WC 21%, RB 124% / WC 17%: "need Wild Card". Allen-led BUF build at round 8 → QB 133% / WC 80%, covered (raise the Wild Card bar to 85% to keep asking for a Wild Card QB with a likely bye QB). No speed change.

## What's new in v2.12.1: no Likely taken

You enter every pick, so the **Likely taken** section and its auto-removal are gone. Players leave the board only when you click **Draft** or **Taken**; anyone past his ADP keeps a ↓. **Undo** now reverses your last Draft *or* Taken click (in order). The "Likely taken" settings (min picks / % past ADP) are removed. Simulated opponents still draft by ADP, as before.

## What's new in v2.12: uses all your CPU cores (same results, 2–4× faster)

| Change | Effect |
|---|---|
| **Web Workers** | 2-pick EV, Best Build and Draft EV simulations are split across your CPU cores (cores − 1, up to 6). Each worker runs this same script on its own copy of the model with the same seeds, so results are **identical** to one core (verified: 0.0 difference in every 2-pick EV, Draft EV and build simulation, both sites, after settings/odds/projection changes and after picks) |
| 2-pick EV re-scores only possible next picks | Top 60 by current value + the candidate's teammates, instead of the whole board (identical results, ~30% less work) |
| Responsiveness | The page no longer does the heavy lifting, so clicks and scrolling stay smooth while EV computes. The status shows "(N cores)" |
| Fallback | If workers can't start or one fails, the page quietly uses one core as before |

**Measured on a 2-core test machine, projected for more cores:**

| Spot | Before | 3 workers (4-core) | 5 workers (6-core) | 7 workers (8-core) |
|---|---|---|---|---|
| Round 7 | 5.4 s | ~1.7 s | ~1.3 s | ~1.1 s |
| Round 5 | 8.4 s | ~2.3 s | ~1.7 s | ~1.4 s |
| Pick 1 | 10.9 s | ~3.1–4.1 s | ~2.2–2.9 s | ~1.8–2.4 s |

Memory: each worker holds its own model copy (~15–25 MB). Troubleshooting: to force one core, run `localStorage.setItem("pbb_workers","0")` in the browser console and reload (`removeItem("pbb_workers")` to undo; a number sets the worker count).

## What's new in v2.11.3: Best Build shows only builds you can still make

Candidate builds now have to fit the roster you already have (valuation unchanged):
1. **Your existing stacks join every build** (own 2 JAX → every build has JAX ≥ 2).
2. **Other targets shrink to fit your picks**: total of all stack targets + one-offs you already own ≤ rounds (10 Underdog / 12 DraftKings). They never shrink below what you own or below 2.
3. **Builds over your stack or team limit are dropped** (Settings → Roster rules).

Checked: 2 JAX (Underdog round 3), BUF 4 + CHI 2 (round 7), 4 stacks of 2 with 2 picks left (only 4 builds possible, 4 shown), and 2 JAX + SF 1 (DraftKings): every build shown fits.

## What's new in v2.11.2: players on new teams

Last season normally counts as 2 extra games in a projection. For a player who changed teams since, it's skipped: his old role doesn't carry over. The data job now records **last season's team** (`prior_team`, the team of his last game last year). A player with no games yet this season still uses last season. 116 of 433 players changed teams; 12 draftable Underdog players (14 DraftKings) moved 0.3+ points, each toward his current-team production:

| Player (Underdog) | Move | Before | After | This season | Last season |
|---|---|---|---|---|---|
| Kenneth Walker III | SEA → KC | 17.0 | **18.7** | 21.0 | 10.4 |
| Isaiah Likely | BAL → NYG | 11.3 | **13.1** | 12.9 | 4.0 |
| Kirk Cousins | ATL → MIN | 14.7 | **15.5** | 17.5 | 10.9 |
| Michael Pittman Jr. | IND → PIT | 6.1 | **2.6** | 3.5 | 9.6 |

The player panel shows it: "last yr 10.38 (SEA, not used)". Takes effect after the data job runs with the new `scripts/build_data.py`.

## What's new in v2.11.1: teammate influence fix

**Bug:** any teammate in the same position group with a 45%+ snap share was a "key teammate," and a game without a 97%-likely teammate counted only 3%. A low-scoring WR3 could wipe out most of a star's season. Ja'Marr Chase (Underdog) was projected 14.9 because Andrei Iosivas (4 games, ~4 pts) played only Weeks 1, 2, 12 and 13, so Chase's projection was essentially his Week 1–2 average.

**Fix:** a teammate's influence = (his projection ÷ this player's)², capped at 100%; the starting QB is always 100%. Game weight = 1 − influence × (1 − a) when he played, 1 − influence × a when he didn't (a = his chance to play in the playoffs). The fill-in cut applies only when influence ≥ 36%, scaled by influence. Teammates under 2% influence are ignored.

| Player (Underdog) | Before | After | Season avg |
|---|---|---|---|
| Ja'Marr Chase | 14.9 | **18.1** | 16.1 |
| Tee Higgins | 11.4 | **15.6** | 15.6 |
| D.J. Moore | 6.7 | **9.2** | 9.5 |
| Jonah Coleman | 12.5 | **14.5** | 14.5 |
| Justin Jefferson | 15.9 | **14.2** | 13.3 |

19 of 125 Underdog players moved 0.5+ points (21 of 160 on DraftKings); the rest are unchanged. Walker → Emmett Johnson (the case this rule exists for) is unchanged at full influence. The player panel now shows each teammate's influence and how much games without him count.

## What's new in v2.11: cleaner draft screen (display only, no model changes)

| Area | Change |
|---|---|
| Rankings | Removed **Fit**, **2-pick** and **Gone next** columns. **Team path → Seed**: likeliest seed only (hover for playoff, bye and round odds). The filter row wraps, so the board is narrower and the side columns get the space |
| Position EV | Panel removed |
| Round outlook | Renamed **Round-by-Round Analysis**, moved directly under My roster. Compact columns (Wt · Start · Pts · Adv); typical-roster advance rates on one line under the table |
| Best Build | Name = stacked teams and counts only (e.g. **SF 5 + DEN 4**; everything else is one-offs). Removed the 1/2/3/4-team pill, the "JAX 0→4" plan line, the grey gap-to-#1, the **R1** column and the second pick; shows the one best pick now |
| Best Team to Build | Removed "Key pieces still gettable" |
| Team stacks | Removed "Likely there at your next pick" |

The model still computes everything it did before (2-pick EV feeds the board estimates, Position EV logic remains in the code).

## What's new in v2.10.1

Hide teams below now goes up to **30%** (was 15%).

## What's new in v2.10: Refresh data button

**⟳ Refresh data** (header) rebuilds the model data on demand: odds from the latest spreads, playoff/seed simulations, injuries, stats. Your draft, settings and overrides are kept.

| Mode | What the button does |
|---|---|
| **With a GitHub token** (Settings → Data refresh) | Starts the **Update model data** Action → shows progress (Queued / Building data… ~1–2 min) → downloads the new `data.json` straight from the repo (no waiting for Pages) → reloads |
| Without a token | Loads the newest `data.json` the daily run already built, or tells you you're current |

After every refresh a **"Data refreshed"** box shows teams whose playoff or Super Bowl odds moved 2+ points, and injury/status changes for players in your ADP file. The header shows the data's age in orange when it's 24+ hours old.

**Token setup (once, ~2 min):** GitHub → Settings → Developer settings → Personal access tokens → **Fine-grained tokens** → Generate. Repository access: **only this repo**. Repository permissions: **Actions: Read and write**, **Contents: Read-only** (Metadata read is automatic). Expiration 90 days. Paste it in Settings → Data refresh → **Save → Test connection**. It's stored only in that browser (shared by both site modes) and can only start this repo's Actions and read its files. Revoke it on GitHub any time.

| Error | Meaning |
|---|---|
| GitHub 401 | Token wrong or expired; make a new one |
| GitHub 403 | Token missing **Actions: Read and write** (or not given this repo) |
| GitHub 404 | Owner / repo / workflow file name wrong (auto-filled from the site's address; editable) |
| Run ended as "failure" | Open Actions → Update model data; the red step says why (same fixes as Troubleshooting) |

## What's new in v2.9: Wild Card survival

**Problem:** rounds were added together, so Super Bowl value counted in full even in simulations where your roster couldn't get out of Wild Card weekend. Builds on two likely 1 seeds (BUF + SF) looked great while fielding 2–3 starters in Round 1.

**Fix:** each round now counts only as far as you get through the earlier ones, in every simulation.

```
value = Σ_s w_s [ w1·L1 + S1·w2·L2 + S1·S2·w3·L3 + S1·S2·S3·w4·LEV·SBexcess ]
S_r   = 1 + strength × ((P_r / typical P_r)^0.5 − 1) × (picks made / rounds)
P_r   = P(your lineup is top k of n in round r)        k, n from Settings → advancement
field = 48 opponent rosters drafted by noisy ADP, preferring teams they own (3 picks per teammate, max 3):
        top stack 4.1, 2nd 2.3, 5.2 teams (Underdog). R2/R3 field weighted by its own survival.
noise = lineup score sd 25% of expected; field spread from the 48 rosters in that simulation
```

| Change | What it does |
|---|---|
| Survival in the engine | Board, Draft EV and Best Build all use it. Byes hurt in exactly the simulations where they happen, and the field also suffers when popular teams have byes |
| Square-root damping | Undamped, three compounding gates swing up to ×150 and 10-rollout averages turn into lottery tickets. With R1 alone, the model over-diversified (6 teams, 6% Final-ready). Square root on all three gates: balanced |
| Phased in by roster size | A 1-player roster's "advance chance" means nothing; survival reaches full strength at your last pick |
| Partial rosters vs field at the same stage | Your roster after n picks is compared with opponents' rosters after n picks |
| **Wild Card survival** setting | Settings → Model, default 100%. 0% = the old additive model |
| Round outlook | New **Advance · typical** column (R1–R3), **Reach the final**, and a **Wild Card risk** warning when your R1 advance is 20%+ below typical |
| Inactive players | A "healthy" player who missed his team's last 3+ games drops to 25% to play (benched or quietly hurt). Example: Kyler Murray (last game Week 8) no longer makes Kirk Cousins a 3-point fill-in |
| Speed | About 9–11 s at your first pick (every simulated draft runs all rounds), 5–7 s mid-draft, 1–5 s late. Rollouts use 800 simulations for greedy picks; finished rosters are still scored on all 10,000 |

**Checks (Underdog, your ADP):**
- *Your draft at round 7* (Allen, Cook, Moore, Kincaid, Odunze, Monangai; R1 advance 22% vs 33% typical): Bo Nix (Wild Card QB) #1. Finished rosters: your Cousins / Hockenson / A. Jones / Concepcion path **25.4** vs Shakir-then-Cousins **22.2** (old model had them 25.9 vs 26.5, preferring Shakir).
- *Pick 4, empty:* SF + BUF dual builds drop out of the top 5 builds.
- *Full auto-draft from slot 3:* Mega SF 5 + CAR 3 (with Bryce Young) + DEN + CHI: Final-ready 25%, R1 advance 40% vs 33%, reach final 7.4% vs 0.67% typical.

## What's new in v2.8: Underdog mode

A **DraftKings | Underdog** switch sits in the header. Each site keeps its own ADP file, draft, settings and saved drafts (browser storage `dkpbb_v1` / `udpbb_v1`), so switching never touches the other site. `?site=ud` in the URL opens Underdog directly.

| | DraftKings | Underdog |
|---|---|---|
| Draft | 6 drafters × 12 rounds | 6 drafters × 10 rounds |
| Lineup | QB, RB, WR, WR, TE, FLEX (6) | QB, RB, W/T, W/T, FLEX (5); no TE slot |
| Scoring | Full PPR, +3 at 300 pass / 100 rush / 100 rec yds, fumble −1 | Half PPR, no bonuses, fumble −2 |
| Advancement (default) | 1 of 6 → 1 of 6 → 1 of 6 → final | **2 of 6** → 2 of 14 → 1 of 8 → final (editable) |
| Round weights (default) | 15 / 10 / 25 / 50 | **11 / 11 / 28 / 50** (from advancement, see below) |
| Roster rules (default) | QB 2, RB 2–4, WR 4–6, TE 2 | QB 2, RB 2–4, W/T 4–6 |
| Team limits (default) | 4 stacks, 6 teams, 6 per team | 4 stacks, 6 teams, **5 per team** (lineup is 5) |
| Build shapes | Mega 6 · 5+5 / 6+4 · 6+3+2 / 4+4+3 · 3·3+3·3 | Mega 5 · 4+4 / 5+4 · 5+3+2 / 4+3+3 · 3·2+3·2 |
| Position capital (starters) | QB 1, RB 2, WR 3, TE 1 | QB 1, RB 1.5, W/T 2.5 |
| "Useful piece" (pts/g) | QB 10, RB 7, WR 6, TE 5 | QB 10, RB 6, W/T 5 |

**What changed under the hood**
- **Data job:** every game log now carries Underdog points too (`[week, dk, snap, team, ud]`), plus Underdog projections, priors and its own CV/correlation fits (half PPR lowers QB→WR3/TE correlation slightly: WR3 .27 vs .32). Until the Action runs once, Underdog points are estimated from DK points and the header says so.
- **Underdog CSV:** upload Underdog's rankings download as-is (`id, playerId, firstName, lastName, adp, …, slotName, teamName, …`). "W/T" players are split into WR/TE from the stats file (TEs keep the blue tag), full team names become abbreviations, rows with no team are skipped. Players with no ADP ("-") are kept only if they're real contributors (≥ the useful-piece level); the field never drafts them, they never count toward exposure, and the board shows "–" for ADP. Underdog ADP stops at 60 (6 × 10).
- **Advancement settings + suggested weights:** Settings → *Underdog advancement* (or *DraftKings advancement*) takes "top k of n" for R1–R3. **Set R1–R3 from advancement** scales the DK-calibrated weights (15/10/25 at 1 of 6) by how much a point moves your chance of clearing each gate. Point value vs a 1-of-6 gate: 2 of 6 = **0.75×**, 1 of 5 = 0.92×, 2 of 14 = 1.15×, 1 of 8 = 1.12×. R4 is left alone (the Super Bowl bar handles the final).
- **Rankings Export (Underdog):** load your Underdog file (or click **Use my ADP file**, same file) → **Download UD-format CSV** keeps every row and column, re-ordered by the model, with Underdog's quoting, ready for Rankings → CSV Upload/Download → Upload. Tested: 1,448 rows in, 1,448 out, every row unchanged.
- Players with no stats match now fall back to a 20th-percentile projection (was 30th), so unknowns like fullbacks stop getting drafted late.

## What's new in v2.7

| Change | What it does |
|---|---|
| **Rankings Export tab** | Upload a CSV with DK player IDs first (**ID, Name, Position, ADP, Team**; header optional, matched by name if present). Ranks every player with the board's pre-draft logic (value to an empty roster: teammate-aware projections, health, playoff/bye odds, matchups, SB ceiling and correlation, price vs chances) blended with ADP (ADP weight, default = your ADP anchor). Downloads: **DK-format CSV** (your exact columns and header, re-ordered) and a **detailed CSV** (rank, ID, model value, projection, health, SB %, bye %, vs ADP, price vs chances). Hidden-team and out-for-season players go to the bottom; non-QB/RB/WR/TE rows stay at the end. The Draft tab board is restored after ranking |
| Hide teams below | Now goes up to 15% |
| Delete drafts | Labeled **Delete** buttons in All drafts and View a draft, plus **Delete all** (each confirms) |

## What's new in v2.6

| Change | What it does |
|---|---|
| vs ADP column | ADP rank (among available) minus model rank: + green = the model likes him more than the market, − red = less |
| BYE tag | On Team path and Team stacks when a team has a 35%+ chance of the 1 seed (Wild Card bye = 0 points in DK R1) |
| **My Drafts tab** | **Save to My Drafts** (turns green when your roster is full) stores the exact roster in this browser. Panels: KPIs; **View a draft** dropdown (full roster, pick vs ADP, EV at draft → now); all drafts; team exposure (own any / stacked / avg stack / mega 5+ / you vs field / EV when stacked / SB now); AFC × NFC stack pairings (count, avg EV, today's SB matchup odds); build shapes, stack sizes, positional builds; player exposure (avg pick vs ADP). **Export/Import** JSON to back up or move devices |

## What's new in v2.5

| Change | What it does |
|---|---|
| Matchup-relative Super Bowl bar | Each AFC × NFC matchup's bar = 75% (Settings) of the best possible lineup from those two teams, which is what the strongest finalists holding them field. Thin builds missing a team's QB/RB1 stop counting; near-complete stacks pay off |
| Team value credited by contribution | A matchup's value is split between its two teams by how much of your built lineup each supplies, so a partner team no longer rides on your stack |
| Leverage = price vs chances | Team ratio = SB odds share ÷ draft-exposure share (default strength 75%). Underpriced teams get boosted, overpriced get cut; popularity alone isn't penalized |
| Team stacks colors | Team abbreviation green (ratio ≥ 1.25, drafted below chances), red (≤ 0.8, above), white otherwise |
| Position EV | Sorted by wait cost (biggest drop to your next pick first) |
| One-scale board | Players without a simulated Draft EV get an estimate (grey ~) from their 2-pick EV, so the board sorts on one scale |
| Situation check | Gibbs + Amon-Ra start; CMC, Allen, Cook, Purdy gone: SF build value −65%, BUF −76%, **Mega DET 5** = #1 build, Goff #1 pick; + Evans, Kittle gone: SF −90%; deep SF one-offs fall to #14+ |

## What's new in v2.4

| Change | What it does |
|---|---|
| Backup QBs | One starter per team (best projection × chance he plays). Backups score only in games where the starter is out, at their starting level. Example: Mac Jones counts in 14% of SF games while Purdy is 85% to play. Backups never count as a stack's QB in plans, matchups or team build, and carry a "backup" tag |
| Realistic builds | A team's build target is capped at your players + useful pieces you can still get: a starting QB, RB ≥7, WR ≥6, TE ≥5 DK pts/g, take-now plus likely there at your next pick. Example: with Purdy, Kittle, Evans and Deebo gone, no build targets more than 4 SF |
| Max 6 from one team | Builds top out at 6. A 7th player only shows if he's worth 1.5× the best alternative (Settings → Roster rules) |
| Super Bowl odds weight | Default 60%: matchup odds enter the final round as P^0.6 (renormalized), so a strong build you can complete beats a thin build of the most likely team. 100% = pure probability |
| Highlights | No more amber rows. Falling players get a ↓ next to their ADP, and only Best Build picks are highlighted ("Build #1") |
| Layout | Descriptions moved to a section at the bottom. Best SB Matchups sits above Round outlook. Renamed: Build planner → **Best Build**, Best team to build → **Best Team to Build**, Your best remaining paths → **Best SB Matchups** |

## What's new in v2.3

| Change | What it does |
|---|---|
| Draft capital by position | Picks weighted by round (R1–2 1.0 · R3–4 .75 · R5–6 .5 · R7–8 .3 · R9+ .15) vs starting slots (QB 1 · RB 2 · WR 3 · TE 1). At 85%, the position is **covered**: no more beyond your minimum. RB round 1 + RB round 3 = 1.75 / 2, covered. Shown in My roster → Position capital; on the board, "RB covered" |
| Team limits | Max 4 stacks (teams with 2+) and 6 teams total, in every simulation and on the board ("5th stack" / "team #7" tags). Editable in Settings → Roster rules |
| Stacks first | Simulated drafts keep building stacks you've started. Draft EV follows the best build that includes each candidate's team (shown in its tooltip), so the board's #1 matches the best plan |
| Build planner = top 5 specific builds | About 20 candidates across 1-team mega · 2-team (5/5 or 7/3) · 3-team (mega + 2 small opposite-conference, or 4/4/3) · 4-team (3/3/3/3), from your teams + the most buildable teams. All get 4 simulated finishes, the best 8 get 8, and the **5 highest-EV builds overall** are shown with exact teams and targets ("Plan: JAX 2→6 · DET 1→3 · CHI 0→2"), gap ± noise and best pick now |
| Flow | 2-pick EV (≈0.3 s) → build planner (20 builds, two rounds) → Draft EV under each candidate's best build (≈4.5 s total) |

## What's new in v2.2

| Change | What it does |
|---|---|
| Roster rules | Min/max per position (default QB 2/2 · TE 2/2 · RB 2/4 · WR 4/6). Simulated drafts obey them. On the board, full positions sink with a "QB full" / "need TE" tag |
| Build planner = routes | "Pure EV" removed. Routes come from your teams + the most buildable teams left (Best team to build): top AFC + NFC pairs, team-heavy, one-conference. Each route takes its own teams' players unless one is worth < 20% of the best pick. 8 paired simulations per route, with the gap to the best route shown ± noise |
| ADP anchor | Back to a small role: 15% at your 1st pick, fading to 0% at your last. ADP also drives availability in every simulation |
| Example check | Gibbs, Washington, Tuten start, JAX/DET pieces intact: JAX 39% of AFC build value, DET 49% of NFC; Lawrence and Amon-Ra rank #1/#2; JAX + DET and JAX + CHI are top routes within noise |

## What's new in v2.1

| Change | What it does |
|---|---|
| **Draft EV** (main ranking) | For the top ~8 candidates plus the best at each position: take him now, simulate the rest of your draft 10× (same opponent picks for every candidate), and score the finished roster. A backup QB/TE only ranks high if it beats what that pick would add later. Teams you can't complete fall automatically |
| Best team to build | Replaces Super Bowl targets. Each team's share of your remaining SB EV within its conference, with QB status (owned ✓ / % there at your next pick / "now or never" / gone) and key pieces still available |
| Best remaining paths | Replaces "Your SB paths". Your matchups' lineup now vs. if built from players still available (60 ADP simulations). The QB column shows how often you land one, and from which team |
| "· no QB" warning | In the Fit column, for players whose team has no starting-caliber QB left for you |
| Speed | Integer-keyed engine cache and lighter simulations: the full refresh takes about 4 s after each pick. 2-pick EV shows after about 0.3 s |

## What's new in v2

| Change | What it does |
|---|---|
| EV ranking (2-pick lookahead) | EV = value added now + expected best value at your next pick. Who's left is simulated 200× from ADP. ADP is now the model of your opponents, not a ranking anchor (the anchor is optional, default 0) |
| Teammate-aware projections | Games that don't match the expected playoff lineup count less. Example: Emmett Johnson 16.8 → 8.1 with Walker 85% to return (7.8 DK/g with Walker vs 28.3 without). Set Walker out for the season and he goes back to 28.0, live |
| Ceiling + correlation | The Super Bowl round uses each player's boom/bust range, with the QB tied to his WR1–3/TE1/RB1 at measured correlations |
| Field leverage | Under-drafted Super Bowl matchups (from your ADP CSV) count more |
| Playoff matchup scaling | Team points scaled by likely playoff opponents vs. the regular-season schedule |
| Role-change detection | Games far from a player's usual snap share count less (nflverse snap counts) |
| Likely taken | Auto-drops only after ADP + max(14 picks, 50% of ADP). Newest drops first; **marked taken** at the bottom |
| EV panels | Position EV, build planner, Super Bowl targets, round outlook + final-round range, your SB paths, team stacks, pick log |

## Contest rules the model uses (DK flagship format; Underdog differences in v2.8 above)

| Item | Rule |
|---|---|
| Draft | 6-person snake, 12 rounds (72 picks) |
| Weekly lineup | QB, RB, WR, WR, TE, FLEX (RB/WR/TE). Auto-set from your 12 players |
| Scoring | DK classic: pass TD 4, 0.04/yd, 300+ bonus 3, INT −1; rush/rec TD 6, 0.1/yd, 100+ bonus 3, 1 PPR; fumble lost −1; 2-pt +2 |
| DK rounds | R1 Wild Card (1 of 6 advance) → R2 Divisional (1 of 6) → R3 Conf Champ (1 of 6) → R4 Super Bowl final |
| NFL seeding | 7 per conference; division winners are seeds 1–4, wild cards 5–7. WC games are 2v7, 3v6, 4v5. **The 1 seed has a bye, so its players score 0 in DK R1.** The 1 seed then plays the lowest remaining seed, and the higher seed always hosts |

## What's automated vs. manual

| Input | Source | Refresh |
|---|---|---|
| Team ratings | Market-implied from nflverse spread lines (recency-weighted, half-life 6 weeks) | Daily |
| Playoff and seed odds | 10,000 simulated finishes of the regular season with full NFL tiebreakers (H2H, division, common games, conference, SOV, SOS) | Daily |
| Playoff round odds + opponents | Simulated in your browser from the seeds plus ratings | Live |
| Game logs (DK pts, snap share, team) | nflverse weekly stats + snap counts | Daily |
| Correlation + boom/bust fits | Refit every run from the last 3 seasons of nflverse logs | Daily |
| Injury / "back by" round | nflverse injury report plus IR lists | Daily (override per player) |
| **ADP** | **You: CSV upload (Name, Position, ADP, Team)** | Whenever ADP moves |
| Your picks / players taken | Your clicks, plus auto-removal from ADP | Live |

## Model

```
Projection     = weighted mean of his games this season
                 game weight = recency (half-life 6 games) × Π over key teammates [present ? 1 − s(1 − a) : 1 − s·a]
                 s = influence = (teammate proj ÷ player proj)², max 1; starting QB = 1
                               × snap-share similarity (role change; floor 25%) × 0.5 if he was on another team
                 a = chance the teammate plays in the playoffs (his Health setting, weighted by round weights)
                 key teammate = same team, overlapping position (RB↔RB, WR/TE↔WR/TE, starting QB↔everyone),
                                average snap share ≥ 35% RB / 45% WR,TE / starting QB
                 fill-in rule: if he never played WITH a returning starter, he keeps only RB 45% / WR 60% / TE 50% / QB 5%
                 shrunk toward last season (2 games' weight) when he played 4+ games last year on the same team
Boom/bust      = his game-to-game spread, blended with his position's (6 games' weight)
                 position medians (2024–26): QB 48% · RB 58% · WR 64% · TE 66% of the player's average
Correlation    = QB score = Σ α × (WR1, WR2, WR3, TE1, RB1 shocks) + β × own shock     (lognormal draws, 256 per player)
                 measured QB1 r: WR1 0.35 · WR2 0.36 · WR3 0.32 · TE1 0.31 · RB1 0.10   (WR1–WR2 only 0.02)
Matchup        = team points × (1 + 0.023 × [expected margin vs likely playoff opponents − regular-season expected margin]),
                 capped at ±15%
Round value    = R1–R3: expected best-ball lineup (QB, RB, WR, WR, TE, FLEX from players whose team plays)
                 R4: mean over draws of max(0, lineup − T) × Lref ÷ (Lref − T)
                     T = SB threshold % × Lref × (picks + 1) ÷ 12      Lref = a full-strength 6-man lineup from the pool
                     × leverage = (avg field exposure of SB pairs ÷ this pair's exposure)^strength, capped at 0.5–2
                     exposure = Σ P(drafted by pick 72) of the team's players ÷ 6, from your ADP CSV
Now+           = Σ round weight × (roster value with him − without)
2-pick EV      = Now+ + E[best Now+ at your next pick | he's on your roster]     (200 ADP draws; sd = max(2.5, 22% of ADP))
Draft EV       = mean finished-roster value over 10 paired draft simulations: take him now, opponents pick by noisy ADP,
                 you take the best Now+ each later pick; finished roster scored on all 10,000 sims  ← board ranking
Likely taken   = current pick > ADP + max(14, 50% × ADP)                     amber "falling" between ADP and that cutoff
```

**Why stacks rise automatically.** A Super Bowl lineup with 2 starters almost never clears the threshold. One with 5–6 correlated starters clears it often. So after you take McCaffrey, 49ers players gain a lot of SB-round value. Nothing forces "one team per conference." A 9–10 player one-conference build scores well if those teams usually reach the Super Bowl. Teams that rarely get that far add little.

**Health defaults** (each is editable when you click a player name; teammates' health also moves projections):

| Status | Back by | Chance he plays |
|---|---|---|
| No designation | Wild Card | 97% |
| Questionable | Wild Card | 94% |
| Doubtful / Out | Wild Card | 88% / 85% (70% / 65% if under 2 weeks before the playoffs) |
| IR, designated to return | Wild Card | 75% |
| IR, eligible by Wild Card (4 games missed) | Wild Card | 40% |
| IR, not yet eligible | First round after eligibility | 35% |
| Injury text says ACL, Achilles, torn, rupture, season | Out for season | 0% |

## Layout

| Area | Contents |
|---|---|
| Left | Rankings (sized to its content), then Likely taken, then Pick log |
| Bottom | Descriptions of every chart |
| My Drafts tab | Saved rosters and exposure analysis across your drafts |
| Rankings Export tab | Upload a DK-ID CSV, download model-ranked CSVs |
| Middle column | My roster (with Position capital), Round-by-Round Analysis, Best SB Matchups |
| Right column | Best Build, Best Team to Build, Team stacks |

**Resize columns:** drag the ⋮ handle between any two columns (it turns blue). Double-click a handle to reset it. Widths are saved in your browser.

Below 1750px wide, the middle and right columns stack into one. Below 1250px, everything stacks.

## Panels

| Section | What it shows |
|---|---|
| My roster | Picks, plus team counts by conference |
| Position EV | Best value now vs. expected best at your next pick, by position. **Wait cost** = what waiting loses |
| Build planner | The 5 most favorable specific builds (of about 20 tested across 1- to 4-team shapes) for your roster and who's still available: exact teams and targets, finished-roster EV, gap ± noise, Final-ready %, R1 starters, best pick now |
| Best team to build | Each team's share of your remaining SB EV within its conference (all its matchups × the lineup you can still build × leverage), QB status, key pieces still available |
| Round outlook | Expected starters and lineup per round, roster EV so far, Final-ready %, SB-round score range (median / 90th / 99th), Round-1 guardrail |
| Best remaining paths | Matchups involving your teams: lineup now → if built (60 ADP simulations), which QB you'd land and how often, and pieces still to get |
| Team stacks · Pick log | Each team's SB odds, field exposure and players likely there at your next pick; your picks with the model's rank and EV at the time |

## Repo layout (must match exactly)

```
index.html
README.md
requirements.txt
data/data.json            (rebuilt daily by the workflow)
data/adp_example.csv      (made-up ADP for testing. NOT real DK ADP)
scripts/build_data.py
.github/workflows/update-data.yml
```

## Setup (about 10 minutes)

1. **Create the repo.** On GitHub go to **New repository**, name it e.g. `dk-playoff-bestball`, select **Public**, and click **Create**.
2. **Upload the files.** Use Chrome or Edge and drag the `data` and `scripts` **folders** (not the files inside them) plus `index.html`, `README.md` and `requirements.txt` onto **Add file → Upload files**. Commit.
   - The `.github` folder is hidden on Mac/Windows. Create it by hand: **Add file → Create new file**, name it `.github/workflows/update-data.yml`, paste in the file's contents, and commit.
   - A file that landed in the wrong place: open it, click the pencil, and type the folder in front of its name (e.g. `data/adp_example.csv`).
3. **Allow the workflow to save data.** Go to **Settings → Actions → General → Workflow permissions**, choose **Read and write permissions**, and save.
4. **Turn on the site.** Go to **Settings → Pages → Source: Deploy from a branch → `main` / `(root)`** and save. Then on the repo page, click the About ⚙️ → check **Use your GitHub Pages website**.
5. **Run the data job once.** Go to **Actions → Update model data → Run workflow**. After that it runs daily at about 7am ET.

## Draft-day workflow

1. **Upload your DK ADP CSV** (top right). Re-upload when ADP shifts. Your draft state is kept.
2. **Teams & Odds tab (optional):** override ratings, playoff % or Super Bowl %, or paste odds. Overrides reweight the simulations.
3. **Set your slot** (1–6).
4. **On your turn:** the board is sorted by **EV**.
   - **Now+** = value this pick adds by itself.
   - **Gone next** = the chance he's gone before your next pick.
   - Amber rows are past ADP and may already be gone.
   - Check **Position EV** (which position can wait) and the **Build planner** (which path is best right now).
5. **Fix the board in one click:** **Taken** puts a player at the bottom of Likely taken. **Still there** brings back an auto drop.
6. **Click any name** to see his projection context (which teammates move his number), boom/bust spread, correlation slot and matchup factors. You can also set his projection, "back by" round or chance he plays. Teammates' projections update instantly.

## Settings

| Setting | Plain meaning | Default |
|---|---|---|
| Round weights (R1–R4) | How much each DK round counts | 15 / 10 / 25 / 50 |
| Super Bowl bar | % of each matchup's best possible lineup your SB lineup must beat before it counts | 75% |
| Leverage strength | Boost/cut by SB-odds share ÷ draft-exposure share | 75% |
| Playoff matchup scaling | On/off | On |
| 2-pick EV lookahead | Off = rank by Now+ only | On |
| ADP anchor at 1st / last pick | Pull toward ADP order | 15% / 0% |
| Roster rules (min / max) | Usual finished roster | QB 2/2 · TE 2/2 · RB 2/4 · WR 4/6 |
| Position covered: tourney / Wild Card | Value vs a typical roster's starters | 100% / 75% |
| Max stacks / max teams / max from one team | Team limits | 4 / 6 / 6 |
| Wild Card survival | How strongly later rounds depend on getting through earlier ones (0% = additive) | 100% |
| Super Bowl odds weight | How much SB likelihood counts in the final round | 60% |
| Hide teams below | Playoff % under which a team never appears (0–30%) | 0.1% |
| Drafters / Rounds | Contest size | 6 / 12 |

## Speed

| Step | Typical time |
|---|---|
| Board ranking | about 15 ms |
| 2-pick EV | about 0.3 s after each pick |
| Draft EV + build planner | about 4 s total |

All three run in your browser in the background, so the board stays clickable.

## Troubleshooting

| Problem | Fix |
|---|---|
| No "Update model data" in the Actions tab | The workflow must be at exactly `.github/workflows/update-data.yml`. |
| Fails at **Check repo layout** | The red message names the missing file. Move or upload it to that path. |
| Fails at **Commit updated data** (403) | **Settings → Actions → General → Read and write permissions.** |
| "Could not load data/data.json" | Run the workflow, then hard-refresh (Ctrl/Cmd + Shift + R). |
| A player shows "No nflverse stats match" | The name or team in your CSV differs from nflverse. Click his name and type a projection, or fix the CSV spelling. |
| A player I set "Out for season" vanished | Untick **Hide out-for-season** to see and edit him again. |
| A team is missing from the board | Its playoff chance is below "Hide teams below." Check the Teams tab. |

Data: nflverse (CC-BY 4.0).
