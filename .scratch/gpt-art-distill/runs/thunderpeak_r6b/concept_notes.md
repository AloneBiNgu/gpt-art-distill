# thunderpeak — concept notes

Concept: `concepts/thunderpeak.png`, 1536x1024. Measured with `scratch/measure.py` and a 50 px grid (`scratch/grid.png`).
Scale: 100 px = 1 m. X = (px - 765)/100, Z = (895 - py)/100, ground at py 895. Front faces -Y.

## 1. Components
- Main peak (right-centre, tallest) — primary.
- Left peak (smaller, behind-left) — primary.
- Rock chunks: tiered blocks wrapping the base on both sides, a central sloped ledge between the peaks, a portal block that holds the tunnel — secondary.
- Tunnel opening with dark interior (liner) — secondary/feature.
- Glowing jamb frame left and right of the tunnel (chevron bent strips) — signature.
- Lightning bolt from the main summit down to the tunnel — signature.
- Clouds x3: big cloud on main summit, cloud on left summit, small cloud on right flank — secondary.
- Wooden sign over the tunnel: pediment top board with mushroom icon, wide lower board with hourglass + dashes, rails and rivets — tertiary prop.
- Lanterns x2 hanging under the sign — tertiary prop.
- Grass tufts x7 (yellow) — tertiary.

## 2. Proportion sheet (px on concept)
- Foreground bbox x 189..1359, y 20..939 (includes the soft ground shadow); rock base x 225..1305 → 10.8 m wide.
- Overall width : height (rock base width : cloud top to ground) = 1080 : 860 ≈ 1.26.
- Main peak apex ~ (930, 150) under the cloud → X 1.65, Z 7.45 = 0.87 of total height. Right ridge: Z 6.45 @ X 2.95, Z 5.65 @ X 3.35, Z 4.45 @ X 3.75, Z 3.35 @ X 4.35.
- Left peak apex (570, 270) → X -1.95, Z 6.25 = 0.73 of height. Left ridge: Z 5.65 @ X -2.65, Z 4.45 @ X -3.35. Valley between peaks ~ Z 5.2 @ X -0.75.
- Main cloud x 685..1112, y 35..215 → X -0.8..3.47, Z 6.8..8.6 (4.27 x 1.8, 2.4:1). Left cloud x 400..685, y 195..340 → X -3.65..-0.8, Z 5.55..7.0 (2.85 x 1.45). Small cloud x 968..1145, y 268..355 → X 2.03..3.8, Z 5.4..6.27.
- Tunnel opening (inside the jambs): bottom X ±1.0 at Z 0, widest X -1.55..1.5 at Z 1.65, top X ±0.95 at Z 2.5 → 0.28 of total height, 0.28 of width.
- Glow jambs: left centre line (650,660)→(590,730)→(645,890); right (880,660)→(935,735)→(880,890); stroke width ~42 px (0.42 m).
- Sign: upper pediment board x 650..870, y 485..575 (peak at y 485); lower board x 637..880, y 572..640 → X -1.28..1.15, Z 2.55..4.1, centred X -0.05.
- Lanterns: x 683 and 833, hanging from y 650, body y 670..745 → X -0.82 / 0.68, Z 1.5..2.25.
- Bolt centre line (px): (915,165) → (815,272) → (950,262) → (668,452) → (765,462) → (905,540) → behind sign → joins right jamb top. Width ~46 px. 3 zig tips (left tip at 815, right at 950, left at 668). Runs from the summit cloud to the tunnel frame.
- Grass tufts (px): (420,445), (635,385), (420,630), (510,895), (1035,545), (1160,730), (965,900).

## 3. Hierarchy
- Primary: main peak, left peak.
- Secondary: tiered rock chunks, central ledge, portal block, clouds, tunnel.
- Tertiary: sign, lanterns, grass, bolt and jamb strips (signature but thin), rivets/icons.

## 4. Signature features
1. Lightning bolt from the summit (under the cloud) down across the main peak and the central ledge to the tunnel frame, 3 zig tips, full length.
2. Glowing chevron jambs framing a tunnel that bulges wider at mid height (hexagonal opening), dark deep interior.
3. Two faceted purple peaks with white low-poly clouds on their tips.
4. Wooden two-tier sign with mushroom icon and two hanging lanterns over the tunnel.

## 5. Surface style
- Peaks and rock chunks: hard faceted (big flat planes, hard creases).
- Clouds: round low-poly (soft round outline, medium visible planes).
- Bolt and jambs: hard faceted raised strips.
- Sign and lanterns: hard faceted (cut wood / metal, small chamfers).
- Grass: smooth curved blades.
