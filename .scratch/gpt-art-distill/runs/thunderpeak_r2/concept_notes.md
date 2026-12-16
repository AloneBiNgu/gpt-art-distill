# Thunderpeak — concept notes

Concept: `concepts/thunderpeak.png`, 1536 x 1024 px, cream background (0.99, 0.93, 0.87).
Mapping used for the build: X_m = (px - 780) / 100, Z_m = (920 - py) / 100 (1 px = 1 cm, ground line py = 920).

## 1. Components
| Component | Object(s) |
|---|---|
| Main peak (tall right summit) | `thunderpeak_peak_01` |
| Left peak (lower summit) | `thunderpeak_peak_02` |
| Rock chunks / ledges / shoulders (front, sides, back) | `thunderpeak_rock_NN` |
| Small boulders at the tunnel mouth | `thunderpeak_boulder_NN` |
| Tunnel portal (rock mass with the blind tunnel pocket, dark interior) | `thunderpeak_tunnel_01` |
| Glowing tunnel jambs (chevron frame, left/right) | `thunderpeak_jamb_01/02` |
| Lightning bolt (emissive strip summit → sign) | `thunderpeak_bolt_01` |
| Sign: gabled upper plank, lower plank, icons (mushroom, hourglass, dashes) | `thunderpeak_sign_01..` |
| Lanterns (2, hanging under the sign) | `thunderpeak_lantern_01/02` |
| Clouds (main summit, left summit, small right) | `thunderpeak_cloud_01..03` |
| Grass tufts (7) | `thunderpeak_grass_01..07` |

## 2. Proportion sheet (measured with PIL on the foreground / colour masks)
- Foreground bbox incl. soft ground shadow: x 189-1359, y 20-939. Asset without shadow: x 250-1305, y 23-920 → **W : H = 1055 : 897 = 1.18**.
- Main cloud top y 23 → 1.00 H. Main peak rock tip (under cloud) ≈ y 140 → **0.87 H**, at x ≈ 905 (**0.62 W** from left).
- Left peak rock tip ≈ y 270 → **0.72 H**, at x ≈ 545 (**0.28 W**). Left cloud top y 195 → 0.81 H.
- Valley between peaks ≈ (675, 270).
- Main cloud: x 685-1110, y 23-215 (0.40 W x 0.21 H). Left cloud: x 400-685, y 195-340 (0.27 W x 0.16 H). Right cloud: x 968-1145, y 268-335 (0.17 W x 0.07 H), touching the main peak's right flank.
- Right flank profile (top y per x): 1149→459, 1181→490, 1213→585, 1245→649, 1277→698, 1309→860 — stepped blocks.
- Left flank: 285→646, 317→573, 349→498, 381→461, then left-peak flank up to the cloud.
- Front shoulder ridge (in front of the main peak, carries the bolt's lower zigzag): x 520-970, top y 360-440, rising to the right.
- **Tunnel opening** (inner edge of glow jambs): top y 650 (under the sign), widest at y 725, floor y 900.
  Inner hexagon: (-1.12, 2.65) (-1.54, 1.95) (-1.20, 0) (0.84, 0) (1.12, 1.95) (0.71, 2.65) m. Width 0.19-0.24 W, height 0.28 H.
  Glow jambs ≈ 40 px wide, chevron bend at y 725.
- **Sign**: x 635-880, y 515-655 (0.23 W x 0.16 H). Gabled upper plank y 515-572 with mushroom icon; lower plank y 572-650 with yellow hourglass + 4 dashes; corner rivets, beam ends.
- **Lanterns**: centres x 685 and 830, y 660-745 (0.09 H tall), hanging from the lower sign beam.
- **Lightning bolt**: starts under the main cloud at (900-940, 148), zigzag: down-left to (802, 280), right along a bar to (958, 268), long diagonal down-left to the tip (660, 460), back right-down to (880, 585) behind the sign's right edge, then continues as the right glow jamb. 3 direction changes (2 full Z zigzags). Stroke width 40-60 px.
- Grass tufts at (410,450), (635,385), (420,630), (1040,545), (1160,730), (510,890), (965,900).

## 3. Hierarchy
- Primary: main peak, left peak, broad stepped base mass (front shoulder + portal mass).
- Secondary: big faceted rock chunks/ledges stepping down both flanks and around the back, boulders at the tunnel mouth, the three clouds, the tunnel portal and jambs.
- Tertiary: sign and icons, lanterns, grass tufts.

## 4. Signature features
1. Glowing yellow lightning bolt from the main summit (under the cloud) zigzagging down to the sign/tunnel — full length, 2 Z-zigzags.
2. Tunnel with chevron-shaped glowing jambs (bent outward at 1/3 height), dark deep interior.
3. Wooden sign with gabled top above the tunnel, two hanging lanterns.
4. Low-poly puffy white clouds capping both peaks (+ small one on the right flank).

## 5. Style
Stylized low-poly: large planar facets, chunky columnar blocks with flat sloped tops and chamfered edges, soft shading (smooth + sharp by angle). Purple rock (≈ 0.42, 0.36, 0.75), lavender-white clouds, yellow-orange glow, brown wood, yellow grass.
