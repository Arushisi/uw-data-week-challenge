# The Geometry of Modern Women's Basketball

**University of Washington–Seattle Student Entry · 2027 Love Data Week / Big Ten Academic Alliance (BTAA) Data Visualization Championship**

![Dashboard Preview](submission-thumbnail.png)

An interactive scrollytelling and spatial analytics dashboard exploring **707,416 mapped field goals** from the 2026 NCAA Division I Women's Basketball season alongside **10 seasons (2017–2026)** of spacing trends across Division I, the Big Ten Conference, and the UW Huskies.

---

## Key Findings

- **The 1.77× Shot Value Gap:** Across 707,416 field goals in 2026, shots **At the Rim** return **1.140 points per shot (57.0% FG)** and **Corner 3s** return **0.978 PPS (32.6% FG)**, while **Mid-Range** jumpers yield just **0.643 PPS (32.2% FG)**.
- **Volume Alone Doesn't Win (`r = +0.073`):** Across 361 qualifying Division I teams, 3-point attempt rate has virtually zero correlation with win percentage. Winning is strongly associated with shot-making efficiency—**Effective FG% (`r = +0.732`)**, **3-Point Accuracy (`r = +0.604`)**, and **At-the-Rim PPS (`r = +0.592`)**.
- **UW Huskies Spotlight (22–11):** Washington runs one of the Big Ten's most disciplined modern-spacing offenses—taking **68.5%** of shots at the rim or from three (vs. 63.9% NCAA average), including **10.7%** from the corners at **1.074 PPS**, while limiting mid-range shots to **10.5%**.
- **The Clutch-Time Paradox (`n = 10,801`):** In the final two minutes of a 5-point game (Q4/OT), **Above-the-Break 3s** rise in share (26.1% → 27.7%) while efficiency drops sharply (**−0.084 PPS**), whereas **At-the-Rim** finishing improves (**+0.043 PPS**, 57.0% → 59.1% FG).

---

## Interactive Chapters

1. **The Shot Value Landscape** — True-to-scale NCAA women's half-court spatial shot map (50 ft × 40 ft, 22'1.75" 3-point arc) with toggles for *Points/Shot*, *vs. NCAA Avg*, and *Shot Volume*, covering All NCAA D1, Big Ten, all 18 Big Ten programs, AP Top 5, and **25 featured players** in individual made/missed shot-dot mode.
2. **The 10-Year Spacing Revolution (2017–2026)** — Longitudinal comparison of 3-Point Attempt Rate, 3PA/game, and eFG% across NCAA D1, Big Ten, and UW Huskies, with explicit coverage and COVID-19 context notes.
3. **Myth vs. Reality: Do Teams That Shoot More Threes Win More?** — 361-team D1 scatter quadrant with live OLS trendline, Pearson *r* readout, conference/AP filters, and team search.
4. **Big Ten Tactical Fingerprints & UW Huskies Spotlight** — Sortable 18-team shot-diet breakdown and interactive Head-to-Head spatial comparator.
5. **When the Game Is on the Line: The Clutch-Time Paradox** — Dumbbell comparison of regular-time vs. clutch-time efficiency across all five court zones.

---

## Project Structure

```text
.
├── site/                        # Zero-build static web app (ready for GitHub Pages / Netlify / Vercel)
│   ├── index.html               # Semantic HTML5 layout + accessible data tables
│   ├── styles.css               # Editorial design system (WCAG AA/AAA contrast, responsive)
│   ├── app.js                   # Interactive D3.js v7 visualizations
│   └── data/                    # Pre-aggregated static JSON (633 KB total)
│       ├── summary.json         # KPIs, 5-zone benchmarks, 2017–2026 trends, clutch & correlations
│       ├── court_bins.json      # 2×2 ft spatial shot bins for NCAA, Big Ten, 18 B1G teams & AP Top 5
│       ├── teams_2026.json      # 361 qualifying D1 teams' box & spatial profiles
│       └── players_2026.json    # 25 featured players with exact (x, y) shot coordinates
├── scripts/
│   └── build_data.py            # Reproducible Python/PyArrow pipeline from Parquet -> site/data/*.json
└── submission-thumbnail.png     # Preview image for UW Love Data Week submission
```

> **Note on Raw Data:** The official 2027 BTAA dataset archive (~8.5 GB uncompressed / ~709 MB Parquet) is excluded from this repository. Running `scripts/build_data.py` against the extracted Parquet files regenerates all JSON files in `site/data/`.

---

## Running Locally

Because the dashboard is a zero-build static web app, any local static server works:

```bash
cd site
python3 -m http.server 8765
```

Then open `http://localhost:8765/` in your browser.

---

## Deploying to GitHub Pages

1. Go to your repository **Settings → Pages**.
2. Under **Build and deployment**, choose **Deploy from a branch** (`main`).
3. If `index.html` is at the repository root, select `/ (root)`; if you kept the `site/` folder structure, either move `site/*` to the root or publish via a GitHub Actions static Pages workflow pointing to `./site`.

---

## Data Sources, Methodology & Ethics

- **Data Source:** Official 2027 BTAA Love Data Week NCAA Women's Basketball Dataset, derived from ESPN via the SportsDataverse `wehoop-wbb-data` pipeline (`play_by_play.parquet`, `team_box.parquet`, `game_box.parquet`, `teams.parquet`, `rankings.parquet`).
- **Coordinate System:** 2026 field goals use half-court normalized coordinates (`coordinate_x_raw` ∈ [0, 50] ft; `coordinate_y_raw` relative to hoop center at (25, 0)). Free throws are excluded from spatial field-goal charts.
- **Visual Integrity & Accessibility:** All bar charts start strictly at `0.00`, correlations are reported with explicit Pearson *r* and sample sizes without claiming causation, diverging court scales use a colorblind-safe blue–ivory–amber palette, and expandable HTML data tables provide screen-reader access.
- **AI Disclosure:** AI-assisted tools were used during data pipeline development, code authoring, and visual layout refinement, disclosed per UW and BTAA Love Data Week guidelines.
