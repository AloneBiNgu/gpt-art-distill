# Thunderpeak — concept notes

Concept: `concepts/thunderpeak.png`, 1536×1024. Foreground bbox (BG_DIST 0.04 mask) x 189–1359, y 20–939 px
→ W 1170 px, H 919 px, **W:H = 1.27**. Ground line ≈ y 930.
Mapping used for the model (front plane): `x = (px − 774)/100`, `z = (930 − py)/100` (1 px = 1 cm) → asset ≈ 11.7 m wide, 9.1 m tall.
Camera sits a little above (top faces of every ledge visible), ≈ 10–15° pitch.

## 1. Components
| Component | Object(s) | Notes |
|---|---|---|
| Main peak (body) | `thunderpeak_peak_main_01` | tall right-of-centre pyramid |
| Left peak | `thunderpeak_peak_left_01` | lower, narrower, behind the left tiers |
| Rock chunks | `thunderpeak_rock_NN` | stepped ledges left, shoulder slabs, portal mass, right blocks, front boulders, back/side chunks |
| Clouds ×3 | `thunderpeak_cloud_01..03` | main summit cloud, left-peak cloud, small right cloud |
| Lightning bolt | `thunderpeak_bolt_01` | glowing zig-zag, summit → sign |
| Tunnel | `thunderpeak_tunnel_frame_01` (glowing jambs) + dark cavity cut into rock | |
| Sign | `thunderpeak_sign_01` | two wooden boards, posts, rivets, mushroom icon, hourglass + dashes |
| Lanterns ×2 | `thunderpeak_lantern_01..02` | hang under the lower board |
| Grass tufts ×7 | `thunderpeak_grass_01..07` | yellow blades on ledges |

## 2. Proportion sheet (px → fraction of W/H, from bbox left / ground)
Silhouette top profile (x frac → top frac): 0.055→0.25, 0.11→0.40, 0.16→0.52, 0.19→0.71 (left cloud), 0.33→0.81 (left cloud top), 0.41→0.73 (gap), 0.60→1.00 (main cloud top), 0.77→0.88, 0.79→0.70 (small cloud), 0.82→0.52, 0.88→0.39, 0.93→0.26, 0.96→0.09.
Row widths: h0.1 0.03–0.95, h0.3 0.07–0.92, h0.5 0.17–0.84, h0.7 0.19–0.79.

- **Main peak** rock summit ≈ (930,150) px → x frac 0.63, top frac 0.85 (z 7.8 m); hidden in the main cloud.
- **Left peak** summit ≈ (565,265) → x frac 0.32, top 0.72 (z 6.65 m); hidden in the left cloud.
- **Main cloud** bbox (685–1112, 35–215): x frac 0.42–0.79, h frac 0.78–0.98; w:h 2.4:1.
- **Left cloud** (405–685, 195–337): x frac 0.18–0.42, h 0.65–0.80; w:h 2.0:1.
- **Small cloud** (968–1143, 268–337): x frac 0.67–0.82, h 0.65–0.72; w:h 2.5:1.
- **Tunnel opening** (dark): x 655–870 px (frac 0.40–0.58), z 0–2.8 m (h frac 0–0.31); hexagonal: widest at z≈2.0, narrower at floor and top.
- **Glowing jambs**: outer 575–945 px at z 2.05 (frac 0.33–0.65); band ≈ 0.45 m wide; follow the opening on both sides from the sign corners to the ground.
- **Sign**: upper board 650–875 × 485–570 px (roof-shaped top, mushroom icon), lower board 638–880 × 570–650 (hourglass + 4 dashes). Centre x frac 0.49, z 2.8–4.45 m (h frac 0.31–0.49).
- **Lanterns**: hang at x ≈ 688 and 834 px, body 0.45 × 0.65 m, z 1.85–2.75.
- **Bolt** centreline: (920,165) → (815,272) → (945,268) → (672,455) → (812,458) → (912,535) → behind sign → becomes the jambs. 3 zig-zags above the sign, width ≈ 0.45 m.
- Grass tufts at ≈ (630,385), (410,450), (410,630), (1045,545), (1160,730), (505,900), (955,905).

## 3. Hierarchy
- Primary: main peak, left peak, the stepped rock mass around the tunnel.
- Secondary: big rock chunks (left tiers, shoulder slab, portal, right blocks, front boulders), clouds, tunnel opening.
- Tertiary: bolt strip, jamb frame, sign, lanterns, grass, icons, rivets.

## 4. Signature features
1. A glowing lightning bolt running from the summit (inside the cloud) down the face to the sign, 3 zig-zags.
2. The bolt continuing as glowing angular jambs around a dark hexagonal tunnel.
3. A wooden two-board sign with mushroom icon over the tunnel, two lanterns hanging under it.
4. Two purple peaks with low-poly clouds capping them, plus a small cloud on the right flank.

## 5. Surface style per component
- Rock (peaks, chunks): **hard faceted** — big flat planes, hard creases, angular blocky ledges with chamfered tops.
- Clouds: **round low-poly** — soft round outline, medium flat planes visible, flat underside.
- Bolt / jambs: **hard faceted** flat strips, raised from the rock.
- Sign boards, posts: **hard faceted** cut wood with small bevels; rivets small.
- Lanterns: **hard faceted** metal/glass.
- Grass: **round low-poly** curved blades (single-sided cards).
