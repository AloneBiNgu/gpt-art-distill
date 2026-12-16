# thunderpeak — concept notes

Concept 1536x1024 px. Model extent in px: x 222..1310 (rock base), y 25 (big cloud top) .. 910 (ground).
Ground shadow (counted by the silhouette mask) runs x 189..1359, y to 939.
Scale: 885 px = 10 m -> s = 0.0113 m/px. X = (px - 766)*s, Z = (910 - py)*s, front = -Y.

## Components
- peak_01 big right peak (primary), peak_02 left peak (primary)
- rock_NN chunks: tiered boulders/blocks around the base and on the flanks (secondary)
- cloud_01 big cloud on peak_01, cloud_02 on peak_02, cloud_03 small cloud on peak_01 right flank
- bolt_01 lightning bolt, summit -> behind the sign (signature)
- tunnel_frame_01 glowing zigzag jambs around the tunnel (signature, continues the bolt)
- tunnel_01 dark tunnel liner with back wall
- sign_01 two-board wooden sign above tunnel (+ rivets, brackets), sign_icon_01 mushroom (cream), sign_icon_02 hourglass + dashes (yellow)
- lantern_01/02 hanging under the sign
- grass_01..07 yellow tufts

## Proportion sheet (px -> fraction of W=1088, H=885)
- overall W:H = 1088:885 = 1.23 (rock base width : total height incl. cloud)
- big cloud top: H 1.00 at x 0.55 (px 900); cloud x 685..1115 (0.43..0.82), z 0.79..1.00
- big peak: visible rock width at cloud bottom (z 0.79) x 730..1030; at z 0.52 x 615..1130; apex hidden in cloud, ~x 905 (0.63)
- left peak apex ~ (545, 265) -> z 0.73, x 0.30; left cloud x 400..688 (0.16..0.43), z 0.64..0.81
- notch between peaks at (690, 350) -> z 0.63
- right small cloud x 965..1148 (0.68..0.85), z 0.63..0.73
- tunnel opening x 632..908 (w 0.25), height to z 0.34 (py 645); hexagon-ish: narrow arch top, widest at py 730 (z 0.20)
- glow frame legs: left (688,640)->(608,728)->(622,912); right (872,640)->(930,730)->(893,912); width ~40 px
- sign: upper board x 655..865, py 492..575 (house shape); lower board x 637..880, py 570..640
- lanterns: x 685 and 830, body py 670..745 (0.95 m tall), hung from sign bottom
- bolt centreline: (930,150)->(815,272)->(955,268)->(680,455)->(790,462)->(905,590 behind sign); width ~45-55 px; 3 zig corners
- tiers: left blocks tops at z 0.34 (py 640) and 0.52 (py 450); lower-left boulder top z 0.17; right mid block top z 0.40 (py 560); far-right column top z 0.51; right upper block top z 0.63 (py 350)
- grass at px (420,450) (640,385) (425,630) (1045,540) (1160,725) (510,895) (965,900)

## Hierarchy
- Primary: peak_01, peak_02 (+ the base mass of tiered rock blocks)
- Secondary: rock blocks/ledges, clouds, tunnel opening
- Tertiary: bolt strip, frame, sign, lanterns, grass, rivets, icons

## Signature features
1. Zigzag lightning bolt from under the big cloud down to the sign (3 corners), continuing as the glowing zigzag tunnel frame.
2. Dark tunnel with the "<  >" bent glowing jambs.
3. Wooden two-board sign with mushroom icon and two hanging lanterns.
4. Two purple peaks capped by puffy low-poly clouds.

## Surface style
- rock (peaks, blocks): hard faceted — big flat planes, chamfered top edges, flat tiers
- clouds: round low-poly — soft round outline, medium visible planes
- bolt / frame: flat emissive raised strip with chamfered edge
- sign: cut wood, hard faceted with small chamfers; rivets/icons small raised pads
- lanterns: man-made hard faceted
- grass: smooth curved blades (cards)
