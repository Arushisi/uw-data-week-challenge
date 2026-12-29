#!/usr/bin/env python3
"""
Build pre-aggregated, publication-ready JSON datasets for the
UW Love Data Week 2027 / BTAA Data Viz Championship entry:
"The Geometry of Modern Women's Basketball"

Data source: Official 2027 BTAA LDW NCAA Women's Basketball Dataset
(SportsDataverse wehoop-wbb-data / ESPN).
"""

import json
import math
import os
import numpy as np
import pandas as pd
import pyarrow.parquet as pq

BASE_DIR = "/Users/arushisingh/.gemini/antigravity/scratch/uw-love-data-week-2027"
DATA_DIR = os.path.join(BASE_DIR, "data")
OUT_DIR = os.path.join(BASE_DIR, "site", "data")
os.makedirs(OUT_DIR, exist_ok=True)

ZONES = ["At the Rim", "Corner 3", "Above-the-Break 3", "Paint (Non-Rim)", "Mid-Range"]
UW_ID = 264


def classify_zones(dx: np.ndarray, dy: np.ndarray, score_val: np.ndarray) -> np.ndarray:
    dist = np.hypot(dx, dy)
    z = np.full(len(dx), "Mid-Range", dtype=object)
    is_3 = score_val == 3
    is_corner3 = is_3 & (dy <= 8.0) & (np.abs(dx) >= 20.0)
    is_atb3 = is_3 & (~is_corner3)
    is_rim = (~is_3) & (dist <= 4.5)
    is_paint = (~is_3) & (~is_rim) & (np.abs(dx) <= 6.5) & (dy <= 15.0) & (dy >= -5.5)
    z[is_rim] = "At the Rim"
    z[is_paint] = "Paint (Non-Rim)"
    z[is_corner3] = "Corner 3"
    z[is_atb3] = "Above-the-Break 3"
    return z


def zone_stats_dict(df: pd.DataFrame) -> list:
    total = len(df)
    out = []
    for z in ZONES:
        sub = df[df["zone"] == z]
        att = int(len(sub))
        makes = int(sub["made"].sum())
        pts = int(sub["pts"].sum())
        out.append({
            "zone": z,
            "attempts": att,
            "makes": makes,
            "pts": pts,
            "share": round(att / total * 100, 2) if total else 0.0,
            "fg_pct": round(makes / att * 100, 2) if att else 0.0,
            "pps": round(pts / att, 3) if att else 0.0,
        })
    return out


def spatial_bins(df: pd.DataFrame, step: float = 2.0) -> list:
    """
    Bin shots into a clean 2ft x 2ft court grid over x in [0, 50], y in [-5, 35].
    Returns compact list of [x_center, y_center, attempts, makes, pts].
    """
    valid = df[
        (df["coordinate_x_raw"] >= 0) & (df["coordinate_x_raw"] <= 50) &
        (df["coordinate_y_raw"] >= -5) & (df["coordinate_y_raw"] <= 35)
    ].copy()
    if valid.empty:
        return []
    bx = np.floor(valid["coordinate_x_raw"].to_numpy() / step) * step + step / 2.0
    by = np.floor((valid["coordinate_y_raw"].to_numpy() + 5.0) / step) * step - 5.0 + step / 2.0
    g = pd.DataFrame({
        "bx": bx,
        "by": by,
        "made": valid["made"].to_numpy(),
        "pts": valid["pts"].to_numpy(),
    }).groupby(["bx", "by"], as_index=False).agg(
        att=("made", "count"),
        makes=("made", "sum"),
        pts=("pts", "sum"),
    )
    return [
        [round(float(r.bx), 1), round(float(r.by), 1), int(r.att), int(r.makes), int(r.pts)]
        for r in g.itertuples(index=False)
    ]


def safe_corr(x, y):
    mask = np.isfinite(x) & np.isfinite(y)
    if mask.sum() < 5:
        return 0.0
    return round(float(np.corrcoef(x[mask], y[mask])[0, 1]), 3)


def main():
    print("1. Loading teams & rankings...")
    teams_df = pq.read_table(
        f"{DATA_DIR}/teams.parquet",
        columns=["team_id", "display_name", "short_name", "abbreviation", "color",
                 "alternate_color", "logo", "conference_name", "conference_short_name"]
    ).to_pandas().drop_duplicates(subset=["team_id"])
    teams_df["is_b1g"] = teams_df["conference_name"].str.contains("Big Ten", case=False, na=False)
    b1g_ids = set(teams_df[teams_df["is_b1g"]]["team_id"].tolist())
    team_meta = teams_df.set_index("team_id").to_dict(orient="index")

    rankings_df = pq.read_table(
        f"{DATA_DIR}/rankings.parquet",
        columns=["name", "current", "team_id", "team_location", "team_name", "record_summary", "points"]
    ).to_pandas()
    ap_df = rankings_df[
        rankings_df["name"].str.contains("AP", case=False, na=False) &
        (rankings_df["current"] >= 1) & (rankings_df["current"] <= 25)
    ].sort_values("current")
    ap_rank_map = {int(r.team_id): int(r.current) for r in ap_df.itertuples(index=False)}
    top5_non_b1g = [int(r.team_id) for r in ap_df.itertuples(index=False) if int(r.team_id) not in b1g_ids][:5]
    print(f"   Big Ten teams: {len(b1g_ids)}, AP ranked: {len(ap_rank_map)}, Top-5 non-B1G: {top5_non_b1g}")

    print("2. Loading 2017–2026 team_box for 10-year spacing trends & 2026 team stats...")
    tb = pq.read_table(
        f"{DATA_DIR}/team_box.parquet",
        columns=[
            "game_id", "season", "team_id", "team_display_name", "team_home_away",
            "team_score", "opponent_team_score", "team_winner",
            "field_goals_made", "field_goals_attempted",
            "three_point_field_goals_made", "three_point_field_goals_attempted",
            "free_throws_made", "free_throws_attempted",
            "assists", "total_rebounds", "turnovers", "offensive_rebounds", "defensive_rebounds"
        ]
    ).to_pandas()
    tb_modern = tb[tb["season"] >= 2017].copy()

    def agg_trend(sub_df):
        rows = []
        for season, g in sub_df.groupby("season"):
            fga = g["field_goals_attempted"].sum()
            fgm = g["field_goals_made"].sum()
            tpa = g["three_point_field_goals_attempted"].sum()
            tpm = g["three_point_field_goals_made"].sum()
            n = len(g)
            rows.append({
                "season": int(season),
                "team_games": int(n),
                "ppg": round(float(g["team_score"].mean()), 2),
                "fga_pg": round(float(fga / n), 2),
                "tpa_pg": round(float(tpa / n), 2),
                "tpm_pg": round(float(tpm / n), 2),
                "three_pt_rate": round(float(tpa / fga * 100), 2) if fga else 0.0,
                "three_pt_pct": round(float(tpm / tpa * 100), 2) if tpa else 0.0,
                "fg_pct": round(float(fgm / fga * 100), 2) if fga else 0.0,
                "efg_pct": round(float((fgm + 0.5 * tpm) / fga * 100), 2) if fga else 0.0,
                "win_pct": round(float(g["team_winner"].mean() * 100), 1),
            })
        return rows

    trends = {
        "ncaa": agg_trend(tb_modern),
        "big_ten": agg_trend(tb_modern[tb_modern["team_id"].isin(b1g_ids)]),
        "uw": agg_trend(tb_modern[tb_modern["team_id"] == UW_ID]),
    }

    # 2026 Team Box Aggregates
    tb26 = tb[tb["season"] == 2026].copy()
    t26_agg = tb26.groupby("team_id").agg(
        games=("game_id", "count"),
        wins=("team_winner", "sum"),
        ppg=("team_score", "mean"),
        opp_ppg=("opponent_team_score", "mean"),
        fgm=("field_goals_made", "sum"),
        fga=("field_goals_attempted", "sum"),
        tpm=("three_point_field_goals_made", "sum"),
        tpa=("three_point_field_goals_attempted", "sum"),
        ftm=("free_throws_made", "sum"),
        fta=("free_throws_attempted", "sum"),
        ast_pg=("assists", "mean"),
        reb_pg=("total_rebounds", "mean"),
        tov_pg=("turnovers", "mean"),
    ).reset_index()

    print("3. Loading 2026 play_by_play field goals (707k shots)...")
    pbp26 = pq.read_table(
        f"{DATA_DIR}/play_by_play.parquet",
        columns=[
            "game_id", "shooting_play", "scoring_play", "score_value", "type_text",
            "coordinate_x_raw", "coordinate_y_raw", "team_id", "athlete_id_1",
            "period_number", "end_game_seconds_remaining", "home_score", "away_score",
            "home_team_id", "away_team_id"
        ],
        filters=[("season", "=", 2026), ("shooting_play", "=", True)]
    ).to_pandas()

    fgs = pbp26[
        pbp26["score_value"].isin([2, 3]) &
        pbp26["coordinate_x_raw"].notna() &
        pbp26["coordinate_y_raw"].notna()
    ].copy()
    fgs["dx"] = fgs["coordinate_x_raw"] - 25.0
    fgs["dy"] = fgs["coordinate_y_raw"]
    fgs["made"] = fgs["scoring_play"].astype(int)
    fgs["pts"] = fgs["made"] * fgs["score_value"]
    fgs["zone"] = classify_zones(fgs["dx"].to_numpy(), fgs["dy"].to_numpy(), fgs["score_value"].to_numpy())
    print(f"   Total 2026 mapped FGs: {len(fgs):,}")

    # Pre-shot score margin for Clutch Time (Period >= 4, <= 120s remaining, pre-shot margin <= 5)
    # Note: home_score/away_score in ESPN PBP reflect score AFTER the play, so subtract pts from scoring team
    is_home_shot = fgs["team_id"] == fgs["home_team_id"]
    pre_home = fgs["home_score"] - np.where(is_home_shot, fgs["pts"], 0)
    pre_away = fgs["away_score"] - np.where(~is_home_shot, fgs["pts"], 0)
    pre_margin = np.abs(pre_home - pre_away)
    is_clutch = (fgs["period_number"] >= 4) & (fgs["end_game_seconds_remaining"] <= 120) & (pre_margin <= 5)
    fgs["is_clutch"] = is_clutch
    print(f"   Clutch shots: {int(is_clutch.sum()):,} ({is_clutch.mean()*100:.2f}%)")

    clutch_summary = {
        "regular": {
            "total": int((~is_clutch).sum()),
            "pps": round(float(fgs.loc[~is_clutch, "pts"].mean()), 3),
            "fg_pct": round(float(fgs.loc[~is_clutch, "made"].mean() * 100), 2),
            "zones": zone_stats_dict(fgs[~is_clutch]),
        },
        "clutch": {
            "total": int(is_clutch.sum()),
            "pps": round(float(fgs.loc[is_clutch, "pts"].mean()), 3),
            "fg_pct": round(float(fgs.loc[is_clutch, "made"].mean() * 100), 2),
            "zones": zone_stats_dict(fgs[is_clutch]),
        },
    }

    print("4. Computing team-level 2026 spatial shot profiles & correlations...")
    # Pivot zone stats per team
    tz = fgs.groupby(["team_id", "zone"]).agg(
        att=("made", "count"),
        makes=("made", "sum"),
        pts=("pts", "sum"),
    ).reset_index()
    team_totals = fgs.groupby("team_id").agg(
        total_fgs=("made", "count"),
        total_pts=("pts", "sum"),
    ).to_dict(orient="index")

    tz_map = {}
    for r in tz.itertuples(index=False):
        tz_map.setdefault(int(r.team_id), {})[r.zone] = (int(r.att), int(r.makes), int(r.pts))

    teams_out = []
    for r in t26_agg.itertuples(index=False):
        tid = int(r.team_id)
        if tid not in team_meta or r.games < 15:
            continue
        m = team_meta[tid]
        tot_fg = team_totals.get(tid, {}).get("total_fgs", 0)
        tot_pts = team_totals.get(tid, {}).get("total_pts", 0)
        if tot_fg < 400:
            continue
        zm = tz_map.get(tid, {})

        def z_get(zname):
            att, makes, pts = zm.get(zname, (0, 0, 0))
            return {
                "att": att,
                "share": round(att / tot_fg * 100, 2) if tot_fg else 0.0,
                "fg": round(makes / att * 100, 1) if att else 0.0,
                "pps": round(pts / att, 3) if att else 0.0,
            }

        z_rim = z_get("At the Rim")
        z_c3 = z_get("Corner 3")
        z_atb3 = z_get("Above-the-Break 3")
        z_paint = z_get("Paint (Non-Rim)")
        z_mid = z_get("Mid-Range")
        modern_share = round(z_rim["share"] + z_c3["share"] + z_atb3["share"], 2)

        win_pct = round(float(r.wins / r.games * 100), 1)
        efg_pct = round(float((r.fgm + 0.5 * r.tpm) / r.fga * 100), 2) if r.fga else 0.0
        three_pt_rate = round(float(r.tpa / r.fga * 100), 2) if r.fga else 0.0
        three_pt_pct = round(float(r.tpm / r.tpa * 100), 2) if r.tpa else 0.0
        fg_pct = round(float(r.fgm / r.fga * 100), 2) if r.fga else 0.0

        teams_out.append({
            "team_id": tid,
            "name": m["display_name"],
            "short_name": m["short_name"] or m["display_name"],
            "abbrev": m["abbreviation"],
            "conference": m["conference_short_name"] or m["conference_name"] or "Other",
            "is_b1g": bool(m["is_b1g"]),
            "is_uw": tid == UW_ID,
            "color": f"#{m['color']}" if m["color"] and not str(m["color"]).startswith("#") else (m["color"] or "#334155"),
            "alt_color": f"#{m['alternate_color']}" if m["alternate_color"] and not str(m["alternate_color"]).startswith("#") else "#ffffff",
            "logo": m["logo"] or "",
            "ap_rank": ap_rank_map.get(tid, None),
            "games": int(r.games),
            "wins": int(r.wins),
            "losses": int(r.games - r.wins),
            "win_pct": win_pct,
            "ppg": round(float(r.ppg), 1),
            "opp_ppg": round(float(r.opp_ppg), 1),
            "efg_pct": efg_pct,
            "fg_pct": fg_pct,
            "three_pt_rate": three_pt_rate,
            "three_pt_pct": three_pt_pct,
            "ast_pg": round(float(r.ast_pg), 1),
            "reb_pg": round(float(r.reb_pg), 1),
            "tov_pg": round(float(r.tov_pg), 1),
            "mapped_fgs": int(tot_fg),
            "overall_pps": round(tot_pts / tot_fg, 3) if tot_fg else 0.0,
            "modern_share": modern_share,
            "zones": {
                "rim": z_rim,
                "corner3": z_c3,
                "atb3": z_atb3,
                "paint": z_paint,
                "mid": z_mid,
            },
        })

    teams_out.sort(key=lambda x: (-x["win_pct"], -x["efg_pct"]))
    print(f"   Qualifying D1 teams in 2026: {len(teams_out)}")

    # Compute honest Pearson correlations across all qualifying D1 teams
    win_arr = np.array([t["win_pct"] for t in teams_out])
    correlations = {
        "efg_vs_win": safe_corr(np.array([t["efg_pct"] for t in teams_out]), win_arr),
        "modern_share_vs_win": safe_corr(np.array([t["modern_share"] for t in teams_out]), win_arr),
        "three_pt_rate_vs_win": safe_corr(np.array([t["three_pt_rate"] for t in teams_out]), win_arr),
        "three_pt_pct_vs_win": safe_corr(np.array([t["three_pt_pct"] for t in teams_out]), win_arr),
        "rim_pps_vs_win": safe_corr(np.array([t["zones"]["rim"]["pps"] for t in teams_out]), win_arr),
        "mid_share_vs_win": safe_corr(np.array([t["zones"]["mid"]["share"] for t in teams_out]), win_arr),
        "n_teams": len(teams_out),
    }
    print("   Correlations with Win %:", correlations)

    print("5. Building spatial court bins (NCAA, Big Ten, 18 Big Ten teams, Top-5 Non-B1G)...")
    court_entities = {}
    court_entities["ncaa"] = {
        "id": "ncaa",
        "label": "All NCAA Division I (2026)",
        "group": "Benchmark",
        "total_fgs": int(len(fgs)),
        "pps": round(float(fgs["pts"].mean()), 3),
        "fg_pct": round(float(fgs["made"].mean() * 100), 2),
        "zones": zone_stats_dict(fgs),
        "bins": spatial_bins(fgs, step=2.0),
    }
    b1g_fgs = fgs[fgs["team_id"].isin(b1g_ids)]
    court_entities["big_ten"] = {
        "id": "big_ten",
        "label": "Big Ten Conference (18 Teams)",
        "group": "Benchmark",
        "total_fgs": int(len(b1g_fgs)),
        "pps": round(float(b1g_fgs["pts"].mean()), 3),
        "fg_pct": round(float(b1g_fgs["made"].mean() * 100), 2),
        "zones": zone_stats_dict(b1g_fgs),
        "bins": spatial_bins(b1g_fgs, step=2.0),
    }

    featured_team_ids = sorted(b1g_ids) + [tid for tid in top5_non_b1g if tid not in b1g_ids]
    for tid in featured_team_ids:
        sub = fgs[fgs["team_id"] == tid]
        if len(sub) < 100:
            continue
        m = team_meta[tid]
        court_entities[f"team_{tid}"] = {
            "id": f"team_{tid}",
            "team_id": tid,
            "label": m["display_name"],
            "abbrev": m["abbreviation"],
            "group": "UW Huskies" if tid == UW_ID else ("Big Ten" if tid in b1g_ids else "AP Top 5"),
            "color": f"#{m['color']}" if m["color"] and not str(m["color"]).startswith("#") else "#334155",
            "logo": m["logo"] or "",
            "total_fgs": int(len(sub)),
            "pps": round(float(sub["pts"].mean()), 3),
            "fg_pct": round(float(sub["made"].mean() * 100), 2),
            "zones": zone_stats_dict(sub),
            "bins": spatial_bins(sub, step=2.0),
        }

    print("6. Building featured 2026 players (UW Huskies, Big Ten stars, National stars)...")
    gb26 = pq.read_table(
        f"{DATA_DIR}/game_box.parquet",
        columns=[
            "athlete_id", "athlete_display_name", "athlete_position_abbreviation",
            "athlete_headshot_href", "team_id", "team_display_name", "team_abbreviation",
            "points", "field_goals_made", "field_goals_attempted",
            "three_point_field_goals_made", "three_point_field_goals_attempted",
            "assists", "rebounds", "minutes", "did_not_play"
        ],
        filters=[("season", "=", 2026)]
    ).to_pandas()
    gb26 = gb26[gb26["did_not_play"] != True].copy()
    p_agg = gb26.groupby(["athlete_id", "team_id"]).agg(
        name=("athlete_display_name", "first"),
        pos=("athlete_position_abbreviation", "first"),
        headshot=("athlete_headshot_href", "first"),
        team_name=("team_display_name", "first"),
        team_abbrev=("team_abbreviation", "first"),
        games=("points", "count"),
        pts=("points", "sum"),
        fgm=("field_goals_made", "sum"),
        fga=("field_goals_attempted", "sum"),
        tpm=("three_point_field_goals_made", "sum"),
        tpa=("three_point_field_goals_attempted", "sum"),
        ast=("assists", "sum"),
        reb=("rebounds", "sum"),
    ).reset_index()
    p_agg = p_agg[(p_agg["games"] >= 15) & (p_agg["fga"] >= 150)].copy()
    p_agg["ppg"] = p_agg["pts"] / p_agg["games"]
    p_agg["is_b1g"] = p_agg["team_id"].isin(b1g_ids)
    p_agg["is_uw"] = p_agg["team_id"] == UW_ID

    uw_players = p_agg[p_agg["is_uw"]].sort_values("ppg", ascending=False).head(6)
    b1g_players = p_agg[p_agg["is_b1g"] & (~p_agg["is_uw"])].sort_values("ppg", ascending=False).head(12)
    nat_players = p_agg[~p_agg["is_b1g"]].sort_values("ppg", ascending=False).head(8)
    selected_players = pd.concat([uw_players, b1g_players, nat_players]).drop_duplicates(subset=["athlete_id"])

    players_out = []
    for r in selected_players.itertuples(index=False):
        aid = int(r.athlete_id)
        tid = int(r.team_id)
        pshots = fgs[(fgs["athlete_id_1"] == aid) & (fgs["team_id"] == tid)]
        if len(pshots) < 80:
            continue
        valid_shots = pshots[
            (pshots["coordinate_x_raw"] >= 0) & (pshots["coordinate_x_raw"] <= 50) &
            (pshots["coordinate_y_raw"] >= -5) & (pshots["coordinate_y_raw"] <= 35)
        ]
        # Store individual shot dots [x, y, made(0/1), pts(0/2/3)]
        dots = [
            [round(float(s.coordinate_x_raw), 1), round(float(s.coordinate_y_raw), 1), int(s.made), int(s.score_value)]
            for s in valid_shots.itertuples(index=False)
        ]
        m = team_meta.get(tid, {})
        players_out.append({
            "athlete_id": aid,
            "name": r.name,
            "pos": r.pos or "G",
            "headshot": r.headshot or "",
            "team_id": tid,
            "team_name": r.team_name,
            "team_abbrev": r.team_abbrev,
            "color": f"#{m.get('color', '334155')}" if not str(m.get("color", "")).startswith("#") else m.get("color", "#334155"),
            "group": "UW Huskies" if r.is_uw else ("Big Ten" if r.is_b1g else "National Stars"),
            "games": int(r.games),
            "ppg": round(float(r.ppg), 1),
            "rpg": round(float(r.reb / r.games), 1),
            "apg": round(float(r.ast / r.games), 1),
            "fg_pct": round(float(r.fgm / r.fga * 100), 1) if r.fga else 0.0,
            "three_pt_pct": round(float(r.tpm / r.tpa * 100), 1) if r.tpa else 0.0,
            "efg_pct": round(float((r.fgm + 0.5 * r.tpm) / r.fga * 100), 1) if r.fga else 0.0,
            "three_pt_rate": round(float(r.tpa / r.fga * 100), 1) if r.fga else 0.0,
            "mapped_fgs": int(len(pshots)),
            "pps": round(float(pshots["pts"].mean()), 3),
            "zones": zone_stats_dict(pshots),
            "shots": dots,
        })
    print(f"   Exported {len(players_out)} featured players with exact shot coordinates.")

    # Write JSON files
    summary_payload = {
        "meta": {
            "total_2026_fgs": int(len(fgs)),
            "total_pbp_rows_all_seasons": 19190743,
            "total_team_games_2017_2026": int(len(tb_modern)),
            "total_d1_teams_2026": len(teams_out),
            "big_ten_teams": len(b1g_ids),
            "seasons_covered": "2017–2026 (full coverage)",
            "source": "2027 BTAA Love Data Week NCAA Women's Basketball Dataset (SportsDataverse wehoop / ESPN)",
        },
        "zone_summary": {
            "ncaa": court_entities["ncaa"]["zones"],
            "big_ten": court_entities["big_ten"]["zones"],
            "uw": court_entities[f"team_{UW_ID}"]["zones"],
        },
        "trends": trends,
        "clutch": clutch_summary,
        "correlations": correlations,
    }

    with open(f"{OUT_DIR}/summary.json", "w") as f:
        json.dump(summary_payload, f, separators=(",", ":"))
    with open(f"{OUT_DIR}/court_bins.json", "w") as f:
        json.dump(court_entities, f, separators=(",", ":"))
    with open(f"{OUT_DIR}/teams_2026.json", "w") as f:
        json.dump(teams_out, f, separators=(",", ":"))
    with open(f"{OUT_DIR}/players_2026.json", "w") as f:
        json.dump(players_out, f, separators=(",", ":"))

    for fn in ["summary.json", "court_bins.json", "teams_2026.json", "players_2026.json"]:
        sz = os.path.getsize(f"{OUT_DIR}/{fn}") / 1024
        print(f"   Wrote {fn}: {sz:.1f} KB")

    print("\n--- KEY DISCOVERIES ---")
    print("Clutch vs Regular:")
    for k in ["regular", "clutch"]:
        c = clutch_summary[k]
        print(f"  {k.upper()}: n={c['total']:,}, PPS={c['pps']}, FG%={c['fg_pct']}%")
        for z in c["zones"]:
            print(f"    {z['zone']:20s}: share={z['share']:5.1f}%, FG%={z['fg_pct']:5.1f}%, PPS={z['pps']:.3f}")

    print("\nTop 5 UW Huskies 2026 players:")
    for p in [x for x in players_out if x["group"] == "UW Huskies"][:5]:
        print(f"  {p['name']:24s} ({p['pos']}) | {p['ppg']} PPG | {p['efg_pct']}% eFG | {p['mapped_fgs']} shots")


if __name__ == "__main__":
    main()
