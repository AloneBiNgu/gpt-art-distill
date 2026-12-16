# Mushroom house — concept notes

Concept: `concepts/mushroom.png` (1369x1149). Foreground bbox x 42..1327, y 20..1103 → 1285 x 1083 px.
Coordinates below: fx = fraction of width from the left edge, fz = fraction of height from the ground.
World scale: H = 6.0 m, W = 7.12 m, trunk centre at fx 0.48 → x = (fx - 0.48) * 7.12, z = fz * 6.0. Front = -Y.

## 1. Components
- Primary: main cap (red), trunk/stem (cream, fluted, flared root base).
- Secondary: main gills (cream radial pleats under cap), left side mushroom (cap, gills, stem), right side mushroom (cap, gills, stem), tunnel opening (stepped arch, dark back).
- Tertiary: cap spots (2 on main front, more on back; 1 per side cap), sign upper board (arched, mushroom emblem), sign lower board (hourglass + 4 dashes, corner bolts), 2 hanging lanterns, 4 leaf bushes, 3 rocks, 3 tiny mushrooms.

## 2. Proportion sheet (measured)
- Overall W : H = 1.19.
- Main cap: spans fx 0.00..1.00. Top plateau fz 1.0 at fx 0.50-0.60 (peak fx 0.55). Outline: fx 0.014 → 0.65, 0.14 → 0.77, 0.26 → 0.86, 0.39 → 0.96, 0.70 → 0.96, 0.82 → 0.88, 0.95 → 0.82, 1.0 → 0.70-0.75. Left shoulder lower and longer than right (cap rolled ~4° down-left).
- Cap lower edge (lip): left fz ~0.52-0.56 (fx 0.07), right ~0.585 (fx 0.93); front lip (red/gill boundary) fz ~0.66 at centre; gills meet trunk at fz ~0.54.
- Trunk: width 0.29 W at fz 0.48-0.53 (narrowest), 0.34 W at 0.40, 0.41 W at 0.30, 0.58 W at 0.19, 0.69 W at ground (fx 0.135..0.83).
- Left side mushroom: cap fx 0.086..0.31, top fz 0.49, lip fz 0.345; stem enters trunk ~fx 0.33, fz 0.25. Tilted outward (left).
- Right side mushroom: cap fx 0.62..0.95, top fz 0.61, lip fz 0.38; stem enters trunk ~fx 0.70, fz 0.27. Tilted outward (right).
- Tunnel: outer arch fx 0.34..0.63, top fz 0.27; inner opening fx 0.40..0.565, top fz 0.21; base at ground.
- Sign upper board: fx 0.38..0.585, fz 0.37..0.47 (arched top, mushroom emblem in centre).
- Sign lower board: fx 0.36..0.60, fz 0.27..0.37 (hourglass left, 4 dashes right, bolts at corners).
- Lanterns: hang below lower board at fx 0.395 and 0.565, body fz 0.18..0.27.
- Spots: big spot fx 0.45..0.72, fz 0.79..0.98 (≈0.27 W); left spot fx 0.15..0.285, fz 0.69..0.83; right side cap spot fx 0.82..0.90 fz 0.48..0.55; left side cap spot fx 0.137..0.205 fz 0.44..0.49.
- Bushes: left mid fx 0.10..0.20 fz 0.13..0.25; left ground fx 0.165..0.26 fz 0..0.15; right mid fx 0.765..0.86 fz 0.13..0.26; right ground fx 0.64..0.82 fz 0..0.14.
- Rocks: fx 0.138..0.20 (h 0.07), fx 0.29..0.33 (h 0.05), fx 0.645..0.715 (h 0.06).
- Tiny mushrooms: fx 0.20..0.25 top fz 0.07; fx 0.23..0.31 top fz 0.11; fx 0.70..0.76 top fz 0.09.

## 3. Hierarchy
- Primary: main cap, trunk.
- Secondary: gills, side mushrooms, tunnel opening.
- Tertiary: spots, sign boards and glyphs, lanterns, bushes, rocks, tiny mushrooms.

## 4. Signature features
1. Huge red low-poly cap with big cream spots (the big spot on the top-front-right).
2. Fan of cream radial gills under the main cap, visible from the front.
3. Two smaller red mushrooms branching off the trunk left (small, low) and right (bigger, higher).
4. Tunnel door at the base with a two-board wooden sign and two lanterns above it.

## 5. Surface style per component
- Main cap, side caps, tiny mushroom caps: **round low-poly** (medium planes visible, round outline, no hard creases). 16-20 radial segments, sharp by angle ~20°.
- Trunk, side stems: **smooth** (gradient shading, carved vertical grooves, no planes).
- Gills: **smooth** rounded pleats.
- Spots: **smooth** raised pads.
- Sign boards, lantern frames: **hard faceted** (cut wood, metal), sharp 35°.
- Rocks: **round low-poly**.
- Leaves: smooth closed leaves.
