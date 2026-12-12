# DK NFL Playoff Best Ball Draft Assistant, v2

This is a static web app (GitHub Pages) plus a free daily data job (GitHub Actions). While you draft, it ranks every available player by **expected value (EV) to your roster**: his value now plus the expected value of your next pick. Who will still be there is simulated from ADP.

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
| Right panel | Position EV, build planner, Super Bowl targets, round outlook + final-round range, your SB paths, team stacks, pick log |

## Contest rules the model uses (DK flagship format)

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
                 game weight = recency (half-life 6 games) × Π over key teammates [present ? a : 1 − a]
                               × snap-share similarity (role change; floor 25%) × 0.5 if he was on another team
                 a = chance the teammate plays in the playoffs (his Health setting, weighted by round weights)
                 key teammate = same team, overlapping position (RB↔RB, WR/TE↔WR/TE, starting QB↔everyone),
                                average snap share ≥ 35% RB / 45% WR,TE / starting QB
                 fill-in rule: if he never played WITH a returning starter, he keeps only RB 45% / WR 60% / TE 50% / QB 5%
                 shrunk toward last season (2 games' weight) when he played 4+ games last year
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
EV             = Now+ + E[best Now+ at your next pick | he's on your roster]     (200 ADP draws; sd = max(2.5, 22% of ADP))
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

## Right panel

| Section | What it shows |
|---|---|
| My roster | Picks, plus team counts by conference |
| Position EV | Best value now vs. expected best at your next pick, by position. **Wait cost** = what waiting loses |
| Build planner | 10 simulated finishes per build (pure EV, 1-team heavy, 2-team AFC + NFC, 3-team, 1-conference). Shows finished-roster EV ± noise, Final-ready %, Round-1 starters, typical build and the plan's pick right now |
| Super Bowl targets | AFC × NFC pairs: chance, field exposure (↑ = leverage), your SB lineup if you build it from players ADP says you can still get, and who you'd add |
| Round outlook | Expected starters and lineup per round, roster EV so far, Final-ready %, SB-round score range (median / 90th / 99th), Round-1 guardrail |
| Your SB paths · Team stacks · Pick log | Your roster's best matchups; each team's SB odds, field exposure and players likely there at your next pick; your picks with the model's rank and EV at the time |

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
| Super Bowl threshold | % of a full-strength lineup your SB lineup must beat before it counts. Higher = more stacking and ceiling | 85% |
| Field leverage strength | 0 = ignore field exposure | 50% |
| Playoff matchup scaling | On/off | On |
| 2-pick EV lookahead | Off = rank by Now+ only | On |
| Likely taken: min picks / % past ADP | Auto-drop cutoff | 14 picks / 50% |
| ADP anchor at 1st / last pick | Optional pull toward ADP order | 0 / 0 |
| Hide teams below | Playoff % under which a team never appears | 0.1% |
| Drafters / Rounds | Contest size | 6 / 12 |

## Speed

| Step | Typical time |
|---|---|
| Board ranking | about 15 ms |
| EV lookahead | about 0.3 s after each pick |
| Build planner | about 1.3 s |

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
