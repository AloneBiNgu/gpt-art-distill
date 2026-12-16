# mushroom — concept notes

Image 1369x1149, foreground bbox x 42-1327, y 20-1096 → W:H = 1.194.
Fractions below: u = across width from left (0..1), v = height from ground (0..1).
Build scale: H = 8 m → W = 9.55 m. x = (u-0.5)*9.55, z = v*8.

## 1. Components
- main cap (red, cream spots), main gills (cream radial ribs under cap)
- trunk (tan, flared root base, vertical fibre grooves), tunnel opening cut in trunk base
- left side mushroom (cap, gills, bent stem from trunk), right side mushroom (same, bigger)
- cap spots: main cap 2 front (big top, left) + back ones; 1 on each side cap
- sign: upper board (arched top, mushroom icon), lower board (hourglass + dashes, rails, corner plates)
- lanterns x2 hanging from the lower board
- tunnel frame (stepped arch lip), tunnel back wall (dark)
- base props: rocks x3 + pebbles, mini mushrooms x3, leaf clumps x4

## 2. Proportion sheet (measured with scratch/measure.py)
- Overall W:H 1.19.
- Main cap: spans u 0.00-1.00. Top (incl. spot) v 1.00 at u ≈ 0.55; red top v 0.977 over u 0.43-0.66.
  Leftmost point u 0.00 at v 0.58; rightmost u 1.00 at v 0.70 → cap leans down-left ≈ 6°.
  Rim underside: left v ≈ 0.51, right v ≈ 0.58. Gills visible from rim up to v ≈ 0.66 at the stem.
  Untilted outline (r = fraction of cap radius → v): 0→1.0, 0.24→0.967, 0.36→0.93, 0.5→0.87, 0.66→0.83, 0.78→0.80, 0.9→0.755, 1.0→0.64, rim bottom 0.565.
- Trunk (centre u 0.48): half-width at v 0.55 = 0.15 W (r 1.45 m); v 0.41 → 1.6 m; v 0.29 → 1.9 m; v 0.18 → 2.45 m; v 0.09 → 3.0 m; base v 0 spans u 0.135-0.85 (r ≈ 3.4 m). Root lobes left and right of the tunnel.
- Left side cap: u 0.088-0.31 (centre x -2.86, R 1.05 m), top v 0.49, rim bottom v 0.34. Stem bends down-right into trunk at v ≈ 0.24.
- Right side cap: u 0.62-0.95 (centre x 3.06, R 1.58 m), top v 0.60 (tucks under main rim), rim bottom v 0.375. Stem r ≈ 0.5 m, into trunk at v ≈ 0.24.
- Tunnel: outer arch u 0.35-0.625, top v 0.27; inner dark arch u 0.40-0.574, top v 0.21; floor at v 0.
- Sign: upper board u 0.38-0.586, v 0.36-0.46 (arched top); lower board u 0.364-0.60, v 0.27-0.37.
- Lanterns: centres u 0.40 and 0.57, v 0.17-0.26, hung from lower board bottom edge.
- Spots: main-cap big top spot u 0.45-0.73, v 0.79-1.0 (≈ 2.7 m wide); left spot u 0.15-0.29, v 0.69-0.83; right cap spot u 0.815-0.90, v 0.51-0.58; left cap spot u 0.135-0.205, v 0.43-0.48.
- Base props: rocks u 0.14-0.19 (h v 0.09), u 0.29-0.33, u 0.64-0.71 (h v 0.07); mini mushrooms u 0.23-0.31 (top v 0.10), u 0.20-0.25 (v 0.06), u 0.70-0.75 (v 0.085);
  leaf clumps u 0.10-0.20 v 0.12-0.25, u 0.765-0.86 v 0.13-0.26, u 0.165-0.26 v 0-0.15, u 0.64-0.82 v 0-0.13.

## 3. Hierarchy
- Primary: main cap, trunk with flared base.
- Secondary: side mushrooms (cap + stem), gills, tunnel opening, root lobes.
- Tertiary: spots, sign + icons, lanterns, rocks, mini mushrooms, leaves, trunk grooves.

## 4. Signature features
1. Huge red cap with big cream spots (big one on top, one on the left), leaning down-left, thick rolled rim.
2. Radial cream gills visible under the main cap and the side caps.
3. Two side mushrooms branching off the trunk (left small/low, right big/high).
4. Arched tunnel at the trunk base with stepped rim, sign boards above it and two hanging lanterns.

## 5. Surface style
- Caps (all): round low-poly — round outline, medium visible planes → 16-20 segments, sharp ≈ 20°.
- Spots: smooth raised pads.
- Gills: round low-poly ribs.
- Trunk + stems: smooth with soft vertical grooves → smooth, sharp only at the boolean cut (60°).
- Rocks: round low-poly pebbles. Sign/lantern: hard faceted man-made (30-40°). Leaves: low-poly cards (closed lens).
