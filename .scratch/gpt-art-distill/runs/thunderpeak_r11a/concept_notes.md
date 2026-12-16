# thunderpeak — concept notes

Concept 1536x1024. Foreground bbox x 189..1359, y 20..939 (W:H 1.27 incl. soft ground shadow).
Rock base on the ground spans px 225..1305 (10.8 m), cloud top py 30, ground py ~900.
Mapping used in the build: X = (px - 760) / 100, Z = (900 - py) / 100 (metres), front = -Y.
L (largest dimension) ≈ 10.8 m.

## Components
- Primary: main peak (right of centre), left peak.
- Secondary: front shoulder slab under the bolt, lintel block over the tunnel, two tunnel buttresses,
  stepped rock tiers left (4) and right (5), boulders at the foot, back/side chunks, three clouds.
- Tertiary: lightning bolt strip, glowing tunnel frame, tunnel recess, two-board wooden sign
  (mushroom icon, hourglass + dashes, rivets), two hanging lanterns, 7 grass tufts.

## Proportion sheet (fractions of total W=1170 px / H=919 px of the bbox; heights from ground)
- Main peak rock tip: px (905, 140) → x 0.61 W, height 0.83 H (Z 7.6). Cloud on it to the top (Z 8.7).
- Left peak rock tip: px (565, 280) → x 0.32 W, height 0.68 H (Z 6.2). Its cloud top py 195 (Z 7.05).
- Top profile: 0.06 at left edge, 0.36 at x 0.10, 0.49 at 0.15, 0.79 at 0.30 (left cloud),
  dip 0.75 at 0.40, 1.0 at 0.60-0.63, 0.96 at 0.70, 0.87 at 0.775, 0.48 at 0.85, 0.27 at 0.925.
- Right rock outline: X 2.85@Z6.85, 3.4@Z5.7, 4.05@Z4.4, 4.9@Z2.6, 5.45@Z0.2.
- Left rock outline: X -2.9@Z5.6, -3.3@Z4.6, -4.6@Z2.8, -5.05@Z0.2.
- Shoulder ridge top edge: (520,455)→(980,360)→(1100,440): Z 4.45 → 5.4 → 4.6.
- Tunnel opening (inside frame): bottom X -1.10..1.00, widest X -1.35..1.35 at Z 1.75, top X -0.95..0.95 at Z 2.35
  → width 0.19-0.23 W, height 0.26 H. Frame band ~0.45 m, flared.
- Sign: upper gabled board X -1.1..1.1, Z 3.3..4.15 (mushroom icon); lower board X -1.23..1.2, Z 2.5..3.3
  (hourglass + 4 dashes); rivets at corners.
- Lanterns: hang from the lower board at X -0.77 and 0.70, body Z 1.55..2.3.
- Bolt centreline (px): (925,165) (830,275) (960,262) (680,455) (775,462) (905,545) (885,645) → frame right jamb.
  3 zigzag turns above the sign, then down the right side of the sign into the frame. Band ~0.38 m.
- Clouds: main px 685..1112 × 30..215 (4.3 × 1.85 m, flat underside Z 6.85);
  left 400..685 × 195..340 (2.85 × 1.45 m, underside Z 5.6); small right 968..1145 × 268..335 (1.8 × 0.67 m).
- Grass tufts (px): (420,445) (635,385) (420,630) (505,893) (1060,543) (1160,730) (965,903).

## Hierarchy
- Primary: main peak, left peak.
- Secondary: shoulder slab, lintel, buttresses, tier chunks, boulders, clouds.
- Tertiary: bolt, frame, sign, lanterns, grass.

## Signature features
1. Lightning bolt from the main summit (under the cloud) zigzagging down to the tunnel, full length.
2. Glowing slanted (hexagonal) tunnel frame with a deep dark opening.
3. Wooden two-board sign with lanterns over the tunnel.
4. Low-poly clouds capping both peaks.

## Surface style
- Rock (peaks, chunks): hard faceted — big flat planes, chamfered blocky edges. Sharp at 35°.
- Clouds: round low-poly — soft round lobes, medium planes visible. Sharp at 20°.
- Sign / lantern: hard (cut wood, metal), bevelled edges. Sharp at 35°.
- Bolt / frame: hard raised strip, bevelled sides.
- Grass: smooth curved blades.
