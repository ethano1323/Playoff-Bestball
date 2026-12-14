"""
DK NFL Playoff Best Ball - data builder (runs free in GitHub Actions).

Outputs data/data.json with:
  - team ratings (market-implied from nflverse spread lines)
  - N simulated regular-season finishes -> playoff seeds per sim (full NFL tiebreakers)
  - QB/RB/WR/TE DraftKings-scored projections (points per game)
  - injury / roster status + default "back by" playoff-round estimates

Usage:  python scripts/build_data.py [--sims 10000] [--season 2026] [--local DIR]
"""
import argparse, json, math, re, sys, time
from datetime import datetime, timezone
from io import StringIO
from pathlib import Path

import numpy as np
import pandas as pd
import requests

GAMES_URL = "https://raw.githubusercontent.com/nflverse/nfldata/master/data/games.csv"
REL = "https://github.com/nflverse/nflverse-data/releases/download"
STATS_URL = REL + "/stats_player/stats_player_week_{s}.csv"
INJ_URL = REL + "/injuries/injuries_{s}.csv"
ROSTER_URL = REL + "/weekly_rosters/roster_weekly_{s}.csv"
SNAP_URL = REL + "/snap_counts/snap_counts_{s}.csv"
PLAYERS_URL = REL + "/players/players.csv"

DIVS = {
    "AFC East": ["BUF", "MIA", "NE", "NYJ"], "AFC North": ["BAL", "CIN", "CLE", "PIT"],
    "AFC South": ["HOU", "IND", "JAX", "TEN"], "AFC West": ["DEN", "KC", "LAC", "LV"],
    "NFC East": ["DAL", "NYG", "PHI", "WAS"], "NFC North": ["CHI", "DET", "GB", "MIN"],
    "NFC South": ["ATL", "CAR", "NO", "TB"], "NFC West": ["ARI", "LA", "SEA", "SF"],
}
TEAMS = [t for d in DIVS.values() for t in d]                     # fixed order, 32
IDX = {t: i for i, t in enumerate(TEAMS)}
DIV_OF = np.array([k for k, d in DIVS.items() for _ in d])
CONF_OF = np.array([k[:3] for k in DIV_OF])

HFA = 1.5            # home-field points when no market line exists
GAME_SD = 12.0       # sd of final margin around the line (2026 market residual sd = 11.9)
RATING_SD = 1.5      # per-sim team-strength uncertainty for games without a posted line
HALF_LIFE_WK = 6     # recency weighting for the rating fit
SEASON_END_KEYWORDS = re.compile(r"acl|achilles|torn|rupture|season", re.I)


# ----------------------------------------------------------------------------- io
def load_csv(url, local_dir=None):
    if local_dir:
        p = Path(local_dir) / url.rsplit("/", 1)[1]
        if p.exists():
            return pd.read_csv(p, low_memory=False)
    for attempt in range(3):
        try:
            r = requests.get(url, timeout=120)
            if r.status_code == 404:
                return None
            r.raise_for_status()
            return pd.read_csv(StringIO(r.text), low_memory=False)
        except requests.RequestException as e:
            if attempt == 2:
                raise
            print(f"retry {url}: {e}")
            time.sleep(5)


# ------------------------------------------------------------------------ ratings
def fit_ratings(g):
    """Least squares: spread_line = r_home - r_away + hfa*(not neutral). Ridge, recency-weighted."""
    d = g[g.spread_line.notna()].copy()
    if d.empty:
        return np.zeros(32), HFA
    max_wk = d.week.max()
    w = 0.5 ** ((max_wk - d.week) / HALF_LIFE_WK)
    X = np.zeros((len(d), 33))
    for k, (h, a, loc) in enumerate(zip(d.home_team, d.away_team, d.location)):
        X[k, IDX[h]] = 1
        X[k, IDX[a]] = -1
        X[k, 32] = 0 if loc == "Neutral" else 1
    y = d.spread_line.values
    W = np.sqrt(w.values)
    lam = 0.5
    A = np.vstack([X * W[:, None], np.sqrt(lam) * np.hstack([np.eye(32), np.zeros((32, 1))]),
                   np.hstack([np.ones((1, 32)) * 10, np.zeros((1, 1))])])     # sum-to-zero
    b = np.concatenate([y * W, np.zeros(32), [0]])
    coef, *_ = np.linalg.lstsq(A, b, rcond=None)
    return coef[:32], float(coef[32])


# ------------------------------------------------------------- season simulation
class Season:
    def __init__(self, g):
        self.h = g.home_team.map(IDX).values
        self.a = g.away_team.map(IDX).values
        self.n = len(g)
        self.div_game = DIV_OF[self.h] == DIV_OF[self.a]
        self.conf_game = CONF_OF[self.h] == CONF_OF[self.a]
        G = np.zeros((32, 32))
        np.add.at(G, (self.h, self.a), 1)
        np.add.at(G, (self.a, self.h), 1)
        self.G = G                                   # games between i and j
        self.games = G.sum(1)
        same_div = DIV_OF[:, None] == DIV_OF[None, :]
        same_conf = CONF_OF[:, None] == CONF_OF[None, :]
        self.Gdiv = G * same_div
        self.Gconf = G * same_conf
        self.opp_sets = [set(np.nonzero(G[i])[0]) for i in range(32)]

    def standings(self, home_pts):
        """home_pts: per game 1 home win, 0 away win, 0.5 tie -> W[i,j] = i's wins over j."""
        W = np.zeros((32, 32))
        np.add.at(W, (self.h, self.a), home_pts)
        np.add.at(W, (self.a, self.h), 1 - home_pts)
        return W


def pct(num, den):
    return np.divide(num, den, out=np.full_like(num, 0.0, dtype=float), where=den > 0)


class Tiebreaker:
    """Implements NFL division + wild-card tiebreaking procedures through strength of schedule,
    then a coin toss (random). Points-based steps are skipped (they almost never decide seeds)."""

    def __init__(self, S, W, rng):
        self.S, self.W, self.rng = S, W, rng
        wins = W.sum(1)
        self.win_pct = pct(wins, S.games)
        self.div_pct = pct((W * (S.Gdiv > 0)).sum(1), S.Gdiv.sum(1))
        self.conf_pct = pct((W * (S.Gconf > 0)).sum(1), S.Gconf.sum(1))
        self.sov = pct((W * wins[None, :]).sum(1), (W * S.games[None, :]).sum(1))
        self.sos = pct((S.G * wins[None, :]).sum(1), (S.G * S.games[None, :]).sum(1))
        self.div_rank_cache = {}

    def h2h(self, T):
        sub_w = self.W[np.ix_(T, T)].sum(1)
        sub_g = self.S.G[np.ix_(T, T)].sum(1)
        return pct(sub_w, sub_g), sub_g

    def common(self, T):
        common = set.intersection(*[self.S.opp_sets[t] for t in T]) - set(T)
        if not common:
            return None, 0
        c = np.array(sorted(common))
        w = self.W[np.ix_(T, c)].sum(1)
        n = self.S.G[np.ix_(T, c)].sum(1)
        return pct(w, n), n.min()

    def _keep_best(self, T, vals):
        m = np.max(vals)
        return [t for t, v in zip(T, vals) if abs(v - m) < 1e-9]

    def best_division(self, T):
        T = list(T)
        while len(T) > 1:
            n0 = len(T)
            steps = [lambda T: self.h2h(T)[0], lambda T: self.div_pct[T],
                     lambda T: self.common(T)[0], lambda T: self.conf_pct[T],
                     lambda T: self.sov[T], lambda T: self.sos[T]]
            for f in steps:
                v = f(T)
                if v is None:
                    continue
                T = self._keep_best(T, v)
                if len(T) < n0:
                    break
            if len(T) == n0:                         # still fully tied -> coin toss
                return T[self.rng.integers(len(T))]
        return T[0]

    def rank_division(self, div):
        if div in self.div_rank_cache:
            return self.div_rank_cache[div]
        teams = [IDX[t] for t in DIVS[div]]
        order = []
        while teams:
            m = max(self.win_pct[t] for t in teams)
            tied = [t for t in teams if abs(self.win_pct[t] - m) < 1e-9]
            b = self.best_division(tied)
            order.append(b)
            teams.remove(b)
        self.div_rank_cache[div] = order
        return order

    def best_wildcard(self, T):
        # only the highest-ranked club from each division may take part
        by_div = {}
        for t in T:
            d = DIV_OF[t]
            rank = self.rank_division(d).index(t)
            if d not in by_div or rank < by_div[d][0]:
                by_div[d] = (rank, t)
        T = [v[1] for v in by_div.values()]
        while len(T) > 1:
            n0 = len(T)
            # step 1: head-to-head (2 clubs: if they played; 3+: sweep only)
            if len(T) == 2:
                v, games = self.h2h(T)
                if games.min() > 0:
                    T = self._keep_best(T, v)
            else:
                sweeper = loser = None
                for t in T:
                    others = [o for o in T if o != t]
                    played = all(self.S.G[t, o] > 0 for o in others)
                    if played and all(self.W[t, o] >= self.S.G[t, o] for o in others):
                        sweeper = t
                    if played and all(self.W[t, o] <= 0 for o in others):
                        loser = t
                if sweeper is not None:
                    return sweeper
                if loser is not None:
                    T = [t for t in T if t != loser]
            if len(T) < n0:
                continue
            for f in (lambda T: self.conf_pct[T], "common", lambda T: self.sov[T], lambda T: self.sos[T]):
                if f == "common":
                    v, nmin = self.common(T)
                    if v is None or nmin < 4:
                        continue
                else:
                    v = f(T)
                T = self._keep_best(T, v)
                if len(T) < n0:
                    break
            if len(T) == n0:
                return T[self.rng.integers(len(T))]
        return T[0]

    def seeds(self):
        """returns array(32) with seed 1-7 or 0"""
        out = np.zeros(32, dtype=np.int8)
        for conf in ("AFC", "NFC"):
            divs = [d for d in DIVS if d.startswith(conf)]
            winners = [self.rank_division(d)[0] for d in divs]
            pool = list(winners)
            s = 1
            while pool:
                m = max(self.win_pct[t] for t in pool)
                tied = [t for t in pool if abs(self.win_pct[t] - m) < 1e-9]
                b = self.best_wildcard(tied) if len(tied) > 1 else tied[0]
                out[b] = s; s += 1; pool.remove(b)
            rest = [i for i in range(32) if CONF_OF[i] == conf and i not in winners]
            while s <= 7:
                m = max(self.win_pct[t] for t in rest)
                tied = [t for t in rest if abs(self.win_pct[t] - m) < 1e-9]
                b = self.best_wildcard(tied) if len(tied) > 1 else tied[0]
                out[b] = s; s += 1; rest.remove(b)
        return out


def simulate_seasons(g, ratings, hfa, n_sims, seed=7):
    rng = np.random.default_rng(seed)
    S = Season(g)
    played = g.result.notna().values
    res = g.result.values
    base = np.where(res > 0, 1.0, np.where(res < 0, 0.0, 0.5))           # played results
    line = g.spread_line.values
    has_line = ~np.isnan(line)
    neutral = (g.location == "Neutral").values
    model_mean = ratings[S.h] - ratings[S.a] + np.where(neutral, 0, hfa)
    rem = np.nonzero(~played)[0]
    seeds = np.zeros((n_sims, 32), dtype=np.int8)
    if len(rem) == 0:
        n_sims_eff = 1
    else:
        n_sims_eff = n_sims
    for s in range(n_sims_eff):
        hp = base.copy()
        if len(rem):
            noise = rng.normal(0, RATING_SD, 32)
            mean = np.where(has_line[rem], line[rem],
                            model_mean[rem] + noise[S.h[rem]] - noise[S.a[rem]])
            margin = rng.normal(mean, GAME_SD)
            hp[rem] = (margin > 0).astype(float)
        W = S.standings(hp)
        seeds[s] = Tiebreaker(S, W, rng).seeds()
    if n_sims_eff == 1:
        seeds[:] = seeds[0]
    return seeds


# ------------------------------------------------------------------ projections
def norm_name(n):
    n = str(n).lower().replace(".", "").replace("'", "").replace("-", " ")
    n = re.sub(r"\b(jr|sr|ii|iii|iv|v)\b", "", n)
    return re.sub(r"\s+", " ", n).strip()


def dk_points(s):
    f = lambda c: s[c].fillna(0) if c in s else 0
    pts = (0.04 * f("passing_yards") + 4 * f("passing_tds") - f("passing_interceptions")
           + 3 * (f("passing_yards") >= 300)
           + 0.1 * f("rushing_yards") + 6 * f("rushing_tds") + 3 * (f("rushing_yards") >= 100)
           + f("receptions") + 0.1 * f("receiving_yards") + 6 * f("receiving_tds")
           + 3 * (f("receiving_yards") >= 100)
           - (f("sack_fumbles_lost") + f("rushing_fumbles_lost") + f("receiving_fumbles_lost"))
           + 2 * (f("passing_2pt_conversions") + f("rushing_2pt_conversions") + f("receiving_2pt_conversions"))
           + 6 * (f("special_teams_tds") + f("fumble_recovery_tds")))
    return pts


def ud_points(s):
    """Underdog: half PPR, no yardage bonuses, fumbles lost -2."""
    f = lambda c: s[c].fillna(0) if c in s else 0
    return (0.04 * f("passing_yards") + 4 * f("passing_tds") - f("passing_interceptions")
            + 0.1 * f("rushing_yards") + 6 * f("rushing_tds")
            + 0.5 * f("receptions") + 0.1 * f("receiving_yards") + 6 * f("receiving_tds")
            - 2 * (f("sack_fumbles_lost") + f("rushing_fumbles_lost") + f("receiving_fumbles_lost"))
            + 2 * (f("passing_2pt_conversions") + f("rushing_2pt_conversions") + f("receiving_2pt_conversions"))
            + 6 * (f("special_teams_tds") + f("fumble_recovery_tds")))


def fit_corr_cv(frames, scorer=None):
    """From weekly logs (several seasons): position CV and QB1 <-> pass-catcher / RB1 correlations.
    z = (dk - player season mean) / player season sd, among players with 6+ games and 6+ DK/g."""
    s = pd.concat(frames)
    s = s[(s.season_type == "REG") & s.position.isin(["QB", "RB", "WR", "TE"])].copy()
    s["dk"] = (scorer or dk_points)(s)
    g = s.groupby(["season", "player_id"])
    s["n"] = g.dk.transform("size"); s["mu"] = g.dk.transform("mean"); s["sd"] = g.dk.transform("std")
    s = s[(s.n >= 6) & (s.mu >= 6)].copy()
    one = s.drop_duplicates(["season", "player_id"])
    cv = (one.sd / one.mu).groupby(one.position).median().round(3).to_dict()
    s["z"] = (s.dk - s.mu) / s.sd
    r = one[["season", "player_id", "team", "position", "mu"]].copy()
    r["rk"] = r.groupby(["season", "team", "position"]).mu.rank(ascending=False, method="first")
    s = s.merge(r[["season", "player_id", "rk"]], on=["season", "player_id"])
    s["role"] = s.position + s.rk.astype(int).astype(str)
    P = s.pivot_table(index=["season", "week", "team"], columns="role", values="z")
    alpha = {}
    for slot in ["WR1", "WR2", "WR3", "TE1", "RB1"]:
        d = P[["QB1", slot]].dropna()
        alpha[slot] = round(float(max(0.0, d.QB1.corr(d[slot]))), 3) if len(d) > 200 else 0.0
    wrwr = P[["WR1", "WR2"]].dropna()
    return dict(cv=cv, alpha=alpha, n_games=int(len(P)),
                wr1_wr2=round(float(wrwr.WR1.corr(wrwr.WR2)), 3))


def team_margins(g):
    """Average market-expected margin per team this season (spread lines, team perspective)."""
    d = g[g.spread_line.notna()]
    m = {t: [] for t in TEAMS}
    for h, a, sp in zip(d.home_team, d.away_team, d.spread_line):
        m[h].append(sp); m[a].append(-sp)
    return {t: round(float(np.mean(v)), 2) if v else 0.0 for t, v in m.items()}


def build_players(stats, prior, roster, inj, cur_week, weeks_to_wc, snaps=None):
    pos_ok = ["QB", "RB", "WR", "TE"]
    stats = stats[(stats.season_type == "REG") & stats.position.isin(pos_ok)].copy()
    stats["dk"] = dk_points(stats)
    stats["ud"] = ud_points(stats)
    stats = stats.sort_values("week")
    cur = stats.groupby("player_id").agg(
        name=("player_display_name", "last"), pos=("position", "last"), team=("team", "last"),
        gp=("dk", "size"), dk_season=("dk", "mean"), last_week=("week", "max"))
    cur["dk_l4"] = stats.groupby("player_id").dk.apply(lambda x: x.tail(4).mean())
    cur["ud_season"] = stats.groupby("player_id").ud.mean()
    cur["ud_l4"] = stats.groupby("player_id").ud.apply(lambda x: x.tail(4).mean())
    if prior is not None:
        prior = prior[(prior.season_type == "REG") & prior.position.isin(pos_ok)].copy()
        prior["dk"] = dk_points(prior)
        prior["ud"] = ud_points(prior)
        tcol = "team" if "team" in prior else "recent_team"
        prior = prior.sort_values("week")
        pr = prior.groupby("player_id").agg(prior_team=(tcol, "last"),prior_gp=("dk", "size"), dk_prior=("dk", "mean"), prior_sd=("dk", "std"),
                                            ud_prior=("ud", "mean"), prior_sd_ud=("ud", "std"),
                                            prior_name=("player_display_name", "last"),
                                            prior_pos=("position", "last"))
    else:
        pr = pd.DataFrame(columns=["prior_team", "prior_gp", "dk_prior", "prior_sd", "ud_prior", "prior_sd_ud", "prior_name", "prior_pos"])

    # current roster (latest week) decides team + status
    rw = roster[roster.week == roster.week.max()]
    rw = rw[rw.position.isin(pos_ok) & rw.status.isin(["ACT", "RES", "INA"])]
    rw = rw.drop_duplicates("gsis_id", keep="last").set_index("gsis_id")
    # weeks on reserve (consecutive, counting back from latest week)
    res_weeks = {}
    rr = roster[roster.gsis_id.isin(rw.index)].sort_values("week")
    for pid, grp in rr.groupby("gsis_id"):
        n = 0
        for st in grp.status.values[::-1]:
            if st == "RES":
                n += 1
            else:
                break
        res_weeks[pid] = n

    inj = inj.sort_values("week")
    last_inj = inj.groupby("gsis_id").last()
    last_inj_week = inj.groupby("gsis_id").week.max()

    # per-game logs: [week, dk, offense snap share, team, underdog pts]
    logs = {}
    st = stats[["player_id", "week", "dk", "ud", "team"]].copy()
    if snaps is not None and len(snaps):
        sn = snaps[snaps.week <= stats.week.max()]          # stats lag snaps by a few days
        sn = sn[["gsis_id", "week", "offense_pct", "team"]].rename(columns={"gsis_id": "player_id", "team": "team_s"})
        st = st.merge(sn, on=["player_id", "week"], how="outer")
        st["team"] = st.team.fillna(st.team_s)
        st = st[(st.dk.notna()) | (st.offense_pct.fillna(0) > 0)]
        st["dk"] = st.dk.fillna(0.0)
        st["ud"] = st.ud.fillna(0.0)
    else:
        st["offense_pct"] = np.nan
    for pid, grp in st.sort_values("week").groupby("player_id"):
        logs[pid] = [[int(w), round(float(d), 1), None if pd.isna(sp) else round(float(sp), 2), t, round(float(u), 1)]
                     for w, d, sp, t, u in zip(grp.week, grp.dk, grp.offense_pct, grp.team, grp.ud)]

    ids = set(rw.index)
    df = pd.DataFrame(index=sorted(ids))
    df = df.join(cur, how="left").join(pr, how="left")
    out = []
    for pid, r in df.iterrows():
        ros = rw.loc[pid]
        name = ros.full_name if isinstance(ros.full_name, str) else r["name"]
        pos = ros.position
        gp = 0 if pd.isna(r.gp) else int(r.gp)
        if gp == 0 and pd.isna(r.dk_prior):
            continue
        season = None if gp == 0 else float(r.dk_season)
        l4 = None if gp == 0 else float(r.dk_l4)
        prior_v = None if pd.isna(r.dk_prior) else float(r.dk_prior)
        # last season's team (team of his last game last year); on a new team, last season's role doesn't carry over
        prior_team = r.prior_team if isinstance(r.prior_team, str) and r.prior_team else None
        moved = prior_team is not None and prior_team != ros.team
        # projection: 60/40 season/last-4, shrunk toward last season (k = 3 games) when available and he's on the same team
        def project(season, l4, prior_v):
            if gp:
                recent = 0.6 * season + 0.4 * l4 if gp >= 4 else season
                return (gp * recent + 3 * prior_v) / (gp + 3) if (prior_v is not None and not moved) else recent
            return prior_v
        proj = project(season, l4, prior_v)
        nn = lambda v: None if pd.isna(v) else float(v)
        ud_s, ud_l, ud_p = (None if gp == 0 else nn(r.ud_season)), (None if gp == 0 else nn(r.ud_l4)), nn(r.ud_prior)
        proj_ud = project(ud_s, ud_l, ud_p) if (gp == 0 or ud_s is not None) else proj
        # injury status
        status = "Healthy"
        detail = ""
        back, chance = "WC", 0.97
        roster_code = ros.status_description_abbr
        if pid in last_inj.index and last_inj_week[pid] >= cur_week - 2:
            li = last_inj.loc[pid]
            detail = li.report_primary_injury if isinstance(li.report_primary_injury, str) else ""
            if isinstance(li.report_status, str) and last_inj_week[pid] >= cur_week - 1:
                status = li.report_status
        if ros.status == "RES":
            wk = res_weeks.get(pid, 0)
            status = "IR-DTR" if roster_code == "R48" else "IR"
            if pid in last_inj.index and not detail:
                li = last_inj.loc[pid]
                detail = li.report_primary_injury if isinstance(li.report_primary_injury, str) else ""
            eligible_by_wc = wk + weeks_to_wc >= 4
            if roster_code == "R48":
                back, chance = "WC", 0.75
            elif SEASON_END_KEYWORDS.search(detail or ""):
                back, chance = "NEVER", 0.0
            elif eligible_by_wc:
                back, chance = "WC", 0.40
            else:
                need = 4 - (wk + weeks_to_wc)
                back = ["WC", "DIV", "CONF", "SB"][min(3, need)]
                chance = 0.35
        elif status == "Out":
            back, chance = "WC", 0.85 if weeks_to_wc >= 2 else 0.65
        elif status == "Doubtful":
            back, chance = "WC", 0.88 if weeks_to_wc >= 2 else 0.70
        elif status == "Questionable":
            back, chance = "WC", 0.94
        out.append(dict(
            id=pid, name=name, key=norm_name(name), pos=pos, team=ros.team,
            gp=gp, dk_season=None if season is None else round(season, 2),
            dk_l4=None if l4 is None else round(l4, 2),
            dk_prior=None if prior_v is None else round(prior_v, 2), prior_team=prior_team,
            proj=round(float(proj), 2), status=status, injury=detail or "",
            prior_gp=0 if pd.isna(r.prior_gp) else int(r.prior_gp),
            prior_sd=None if pd.isna(r.prior_sd) else round(float(r.prior_sd), 2),
            g=logs.get(pid, []),
            ud_season=None if ud_s is None else round(ud_s, 2), ud_l4=None if ud_l is None else round(ud_l, 2), ud_prior=None if ud_p is None else round(ud_p, 2),
            proj_ud=None if proj_ud is None else round(float(proj_ud), 2),
            prior_sd_ud=nn(r.prior_sd_ud) if "prior_sd_ud" in r else None,
            roster_code=roster_code, back=back, chance=chance,
        ))
    return out


# ------------------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sims", type=int, default=10000)
    ap.add_argument("--season", type=int, default=None)
    ap.add_argument("--local", default=None, help="folder with pre-downloaded csvs (testing)")
    ap.add_argument("--out", default="data/data.json")
    args = ap.parse_args()

    t0 = time.time()
    games = load_csv(GAMES_URL, args.local)
    season = args.season or int(games[games.result.notna()].season.max())
    g = games[(games.season == season) & (games.game_type == "REG")].reset_index(drop=True)
    played = g.result.notna()
    last_week = int(g[played].week.max()) if played.any() else 0
    max_week = int(g.week.max())
    weeks_to_wc = max_week - last_week                 # regular-season weeks left before Wild Card
    print(f"season {season}: {played.sum()} played, {(~played).sum()} left, through week {last_week}")

    ratings, hfa = fit_ratings(g)
    print(f"ratings fit (hfa {hfa:.2f}); top: " +
          ", ".join(f"{TEAMS[i]} {ratings[i]:+.1f}" for i in np.argsort(-ratings)[:5]))

    seeds = simulate_seasons(g, ratings, hfa, args.sims)
    print(f"simulated {args.sims} seasons in {time.time()-t0:.0f}s")

    stats = load_csv(STATS_URL.format(s=season), args.local)
    prior = load_csv(STATS_URL.format(s=season - 1), args.local)
    prior2 = load_csv(STATS_URL.format(s=season - 2), args.local)
    roster = load_csv(ROSTER_URL.format(s=season), args.local)
    inj = load_csv(INJ_URL.format(s=season), args.local)
    snaps = load_csv(SNAP_URL.format(s=season), args.local)
    ids = load_csv(PLAYERS_URL, args.local)
    if snaps is not None and ids is not None:
        idmap = ids[["gsis_id", "pfr_id"]].dropna().drop_duplicates("pfr_id")
        snaps = snaps[snaps.game_type == "REG"].merge(idmap, left_on="pfr_player_id", right_on="pfr_id", how="inner")
    fits = fit_corr_cv([f.assign(season=y) for f, y in ((stats, season), (prior, season - 1), (prior2, season - 2))
                        if f is not None])
    print(f"fits: cv {fits['cv']} alpha {fits['alpha']} (WR1-WR2 r={fits['wr1_wr2']}, {fits['n_games']} team-games)")
    fits_ud = fit_corr_cv([f.assign(season=y) for f, y in ((stats, season), (prior, season - 1), (prior2, season - 2))
                           if f is not None], scorer=ud_points)
    print(f"fits (Underdog): cv {fits_ud['cv']} alpha {fits_ud['alpha']}")
    players = build_players(stats, prior, roster, inj, last_week + 1, weeks_to_wc, snaps)
    print(f"{len(players)} players")

    wins_now = {t: 0.0 for t in TEAMS}; losses_now = dict(wins_now)
    for h, a, r in zip(g.home_team, g.away_team, g.result):
        if pd.isna(r):
            continue
        wins_now[h] += 1 if r > 0 else 0.5 if r == 0 else 0
        wins_now[a] += 1 if r < 0 else 0.5 if r == 0 else 0
        losses_now[h] += 1 if r < 0 else 0.5 if r == 0 else 0
        losses_now[a] += 1 if r > 0 else 0.5 if r == 0 else 0

    teams = []
    for i, t in enumerate(TEAMS):
        sd = [(seeds[:, i] == k).mean() for k in range(1, 8)]
        teams.append(dict(team=t, conf=CONF_OF[i], div=DIV_OF[i], rating=round(float(ratings[i]), 2),
                          w=wins_now[t], l=losses_now[t],
                          p_playoffs=round(float((seeds[:, i] > 0).mean()), 4),
                          seed_probs=[round(float(x), 4) for x in sd]))

    data = dict(
        updated=datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        season=season, through_week=last_week, weeks_to_wc=weeks_to_wc,
        field_set=bool(weeks_to_wc == 0), hfa=round(hfa, 2), game_sd=GAME_SD,
        team_order=TEAMS, teams=teams, n_sims=int(seeds.shape[0]),
        fits=fits, fits_ud=fits_ud, team_margin=team_margins(g),
        seeds="".join("".join(map(str, row)) for row in seeds.tolist()),
        players=players,
    )
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(json.dumps(data, separators=(",", ":")))
    print(f"wrote {args.out} ({Path(args.out).stat().st_size/1e6:.2f} MB) in {time.time()-t0:.0f}s")


if __name__ == "__main__":
    main()
