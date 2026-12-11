# DK NFL Playoff Best Ball Draft Assistant, v1

This is a static web app (GitHub Pages) plus a free daily data job (GitHub Actions). While you draft, it ranks every available player by how well he fits **your** roster's path to a competitive Super Bowl-round lineup, with ADP as the anchor.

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
| Playoff round odds | Simulated in your browser from the seeds plus ratings. Edit ratings on the Teams tab | Live |
| Projections (DK pts/game) | nflverse weekly stats → DK scoring. 60% season / 40% last 4, shrunk toward last season (k = 3 games) | Daily |
| Injury / "back by" round | nflverse injury report plus IR lists | Daily (you can override per player) |
| **ADP** | **You: CSV upload (Name, Position, ADP, Team)** | Whenever ADP moves |
| Your picks / players taken | Your clicks, plus auto-removal from your slot and ADP | Live |

## Model

```
Simulations   = regular-season seeds (Python, daily) → playoff bracket (browser, reseeding, higher seed hosts, SB neutral)
                game win prob = Φ((rating diff ± home field) / 12)        home field = fitted (1.43 pts in 2026)
Player, round = proj DK/g × P(plays that round | health)               0 if his team isn't playing that round
Lineup        = best QB + RB + 2 WR + TE + FLEX from your eligible players, in every simulation and round
Round value   = R1–R3: expected lineup points
                R4 (Super Bowl): points ABOVE a threshold only, rescaled ×(Lref ÷ (Lref − T))
                  Lref = a full-strength 6-man lineup (average of top-8 QB/RB/TE, top-16 WR, FLEX) from the pool
                  T    = SB threshold % × Lref × (your picks + 1) ÷ 12        (rises as your roster fills)
Value+        = Σ round weight × (roster value with player − without)
Rank          = α × ADP + (1 − α) × model position                       model position = ADP of the player at that value rank
                α falls linearly from 85% (your pick 1) to 10% (your pick 12)
```

**Why stacks rise automatically.** A Super Bowl lineup with 2 starters almost never clears the threshold. One with 5–6 starters clears it easily. So after you take McCaffrey, 49ers players add a lot of SB-round value and 49ers-adjacent teams in the NFC add little. Nothing forces "one team per conference." A 9–10 player build on 1–2 teams from one conference scores well if those teams usually reach the Super Bowl. Teams that rarely get that far add little late in the draft.

**ADP guardrail.** At 85% ADP weight, an ADP-45 player whom the model loves at #3 lands at position ≈ 0.85 × 45 + 0.15 × 3 = 38.7. That's nowhere near the top 10 early, but he can climb as ADP weight fades.

**Auto-removal.** At overall pick N, others have made N − 1 − (your picks) selections. That many top-ADP players move to the shaded "Likely taken" list, minus a buffer of about 20% of those picks (capped at 3). The buffered players stay on the board in amber. Snake math: odd rounds pick (round − 1) × 6 + slot, even rounds round × 6 − slot + 1, so slot 5's 3rd pick is #17.

**Health defaults** (each is editable when you click a player name):

| Status | Back by | Chance he plays |
|---|---|---|
| No designation | Wild Card | 97% |
| Questionable | Wild Card | 94% |
| Doubtful / Out | Wild Card | 88% / 85% (70% / 65% if under 2 weeks before the playoffs) |
| IR, designated to return | Wild Card | 75% |
| IR, eligible by Wild Card (4 games missed) | Wild Card | 40% |
| IR, not yet eligible | First round after eligibility | 35% |
| Injury text says ACL, Achilles, torn, rupture, season | Out for season | 0% |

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
2. **Upload the files.** Unzip the download. Click **Add file → Upload files** and drag in `index.html`, `README.md`, `requirements.txt` and the `data` and `scripts` folders. Commit.
   - The `.github` folder is hidden on Mac/Windows. Create it by hand: **Add file → Create new file**, name it `.github/workflows/update-data.yml`, paste in the file's contents, and commit.
3. **Allow the workflow to save data.** Go to **Settings → Actions → General → Workflow permissions**, choose **Read and write permissions**, and save.
4. **Turn on the site.** Go to **Settings → Pages → Source: Deploy from a branch → `main` / `(root)`** and save. Your site is `https://<username>.github.io/dk-playoff-bestball/` (it takes 1–2 minutes).
5. **Run the data job once.** Go to **Actions → Update model data → Run workflow**. After that it runs daily at about 7am ET.

## Draft-day workflow

1. **Export ADP** from DK into a CSV with columns **Name, Position, ADP, Team** and upload it (top right). Re-upload when ADP shifts. Your draft state is kept.
2. **Teams & Odds tab (optional):** override any team's rating, playoff % or Super Bowl %, or paste odds from another source. Overrides reweight the simulations, so seeds, collisions and round odds stay internally consistent.
3. **Set your slot** (1–6) on the Draft tab.
4. **On your turn:** take the top-ranked player or anyone near him, then click **Draft**.
   - **Value+** = how much he adds to your roster. **Fit** shows "Stack SF +2" or "Same conf as BUF."
   - **Gone by next** = the chance he's gone before your next pick (from ADP). A high number means take him now; a low number means he'll likely come back.
5. **Fix the board in one click:** **Taken** removes a player who's gone. In "Likely taken," **Still there** brings back a player who fell.
6. **Watch the right panel:**
   - **Round outlook:** expected starters and lineup per DK round. **Final-ready** = % of simulations where your SB lineup clears the threshold.
   - **Round-1 guardrail** warns if fewer than 4 of 6 starters are expected to play Wild Card weekend.
   - **Super Bowl paths:** which matchups carry your roster and your lineup in each one.

## Settings

| Setting | Plain meaning | Default |
|---|---|---|
| Round weights (R1–R4) | How much each DK round counts | 15 / 10 / 25 / 50 |
| Super Bowl threshold | % of a full-strength lineup your SB lineup must beat before it counts. Higher = more stacking | 60% |
| ADP weight at your 1st / last pick | How tightly rankings hug ADP | 85% → 10% |
| Auto-gone buffer | Max number of "should be gone" players kept visible (amber) | 3 |
| Hide teams below | Playoff % under which a team never appears on the board | 0.1% |
| Drafters / Rounds | Contest size | 6 / 12 |

## Troubleshooting

| Problem | Fix |
|---|---|
| No "Update model data" in the Actions tab | The workflow must be at exactly `.github/workflows/update-data.yml`. |
| Fails at **Check repo layout** | The red message names the missing file. Upload it at that path. |
| Fails at **Commit updated data** (403) | **Settings → Actions → General → Read and write permissions.** |
| "Could not load data/data.json" | Run the workflow, then hard-refresh (Ctrl/Cmd + Shift + R). |
| A player shows "No nflverse stats match" | The name or team in your CSV differs from nflverse. Click his name and type a projection, or fix the CSV spelling. |
| A team is missing from the board | Its playoff chance is below "Hide teams below." Check the Teams tab. |
| A stale board after a re-upload | Hard-refresh. Picks are stored in your browser (per device). |

Data: nflverse (CC-BY 4.0).
