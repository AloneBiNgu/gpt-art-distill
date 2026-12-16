# thunderpeak — concept notes

Concept 1536x1024; foreground bbox x 193-1353, y 20-933 (W 1160 px, H 913 px).
Fractions: x = (px-193)/1160 (0 = left edge), h = (933-py)/913 (0 = ground).
Model scale: H = 10 m, W = 12.7 m; X = (x-0.5)*12.7, Z = h*10. Front = -Y.

## 1. Components
- Primary: main peak (right/centre, tallest), left peak (smaller, behind left).
- Secondary: ~16 big faceted rock blocks/ledges stepping down the front and sides (hex-ish blocks with flat sloped tops), a portal block holding the tunnel, back/side chunks, a few small boulders at the base; 3 clouds (main on summit, left on left peak, small right on main peak flank).
- Signature/props: lightning bolt (glow), glowing tunnel frame legs (glow), tunnel opening with dark recess, wooden two-board sign over the tunnel, 2 hanging lanterns.
- Tertiary: sign icons (cream mushroom on top board; yellow hourglass + 4 dashes on lower board), board frames/rivets, 7 yellow grass tufts.

## 2. Proportion sheet (measured with PIL, scratch/measure*.py)
- Overall W:H = 1.27 (clouds included).
- Main peak summit x 0.62, rock ~h 0.88 (under cloud); main cloud x 0.437-0.793, h 0.77-0.995.
- Left peak summit x 0.30, h ~0.73 (under cloud); left cloud x 0.187-0.436, h 0.66-0.81.
- Right small cloud x 0.675-0.821, h 0.65-0.75.
- Saddle between peaks x 0.41, h ~0.67 (rock).
- Width per height: h0.1 x 0.03-0.96; h0.3 0.07-0.92; h0.5 0.16-0.85; h0.6 0.22-0.79.
- Right flank steep (summit -> x 0.80 at h 0.56), then stepped blocks out to x 0.96.
- Tunnel dark opening x 0.416-0.563 (0.147 W), h 0.08-0.30; slanted jambs.
- Glow frame legs: left (0.395,0.30)->(0.355,0.22)->(0.39,0.06); right (0.58,0.30)->(0.625,0.22)->(0.59,0.06); width ~0.025 W.
- Sign: x 0.358-0.626, h 0.28-0.495; lower board wider (h 0.30-0.40), top board x ~0.39-0.60 (h 0.40-0.49).
- Lanterns at x 0.42 and 0.555, h 0.20-0.29, hanging from the lower board.
- Bolt centreline: (0.614,0.825) -> (0.545,0.737) -> (0.64,0.71) -> (0.42,0.515) -> (0.60,0.44) -> (0.59,0.40) into the sign. Two Z-bends, width ~0.03 W.
- Grass tufts at (0.37,0.60), (0.19,0.54), (0.19,0.34), (0.26,0.05), (0.66,0.05), (0.83,0.23), (0.73,0.43).

## 3. Hierarchy
- Primary: main peak, left peak.
- Secondary: rock blocks/ledges, portal block, back chunks, clouds, sign boards.
- Tertiary: bolt-adjacent glow legs, lanterns, icons, rivets, grass.

## 4. Signature features
1. Lightning bolt running from the summit (out of the cloud) down to the sign, two zigzags, full length.
2. Glowing slanted tunnel frame ("<  >" legs) around a deep dark tunnel.
3. Clouds capping both peaks (+ small cloud on the right flank).
4. Wooden two-board sign with lanterns over the tunnel.

## 5. Surface style
- Rock (peaks, blocks): hard faceted — big flat planes, hard creases. Sharp at ~35 deg.
- Clouds: round low-poly — soft outline, medium visible planes. Sharp at ~20 deg.
- Sign boards / lanterns: hard (cut wood / metal), chamfered edges.
- Glow strips: hard, flat strips.
- Grass: single-sided curved blade cards.
