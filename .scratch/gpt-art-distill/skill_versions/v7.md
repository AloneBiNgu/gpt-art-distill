---
name: blender-3d-asset
description: Build a game-ready stylized 3D asset in Blender (headless Python) from a concept image, to art-team quality: concept-matched silhouette, clean topology, split parts. Use for any concept-to-model request in Blender.
---

# Blender 3D asset from a concept

The bar is a model the art team can use as it comes out of the build, without fixes. Teams reject a model for three reasons, in this order: it does not look like the concept (proportion, silhouette, key features), the mesh is dirty, or the file is one fused blob. The workflow below catches each one with a measurement, not by eye.

Tools (run from the repo root, one Blender job at a time):

| Tool | Command | Gives |
|---|---|---|
| silhouette | `blender -b <blend> --python tools/silhouette.py -- <prefix> <concept.png> <out_dir>` | `silhouette.json`: `iou` (0-1) and the best `yaw` and `pitch` (searched -30..30° and -10..30°), plus `iou_front` (best at yaw 0); `silhouette_overlap.png`: white = both, red = the model is missing it, blue = extra in the model |
| critic | `python tools/critic.py <concept.png> <render_dir> <prefix>` | a fresh-eyes art lead (a separate model call that sees only the concept and your 5 renders) lists the 5 most important problems, each with a fix |
| audit | `blender -b <blend> --python tools/mesh_audit.py -- <out.json>` | per-object tris, quad/tri/ngon, islands, boundary, non-manifold, zero-area, UVs |
| renders | `blender -b <blend> --python tools/render_views.py -- <prefix> <out_dir> 640` | gray clay front, side, back, 3/4 and 3/4 wireframe |
| pieces | `blender -b <blend> --python tools/island_stats.py -- <prefix> <out.json>` | every connected piece: size, tris, facet angles; used to check the piece-scale mix in section 3 |

Blender: `C:/Program Files/Blender Foundation/Blender 5.2/blender.exe`, launched as `-b --factory-startup --python <script>`. Keep the whole build in one script that rebuilds from an empty scene, so every fix is a re-run.

## 1. Read the concept before modelling

Write `concept_notes.md` next to your script before any geometry:

1. **Component list.** Name every distinct thing: main mass, sub-masses, props, and decorations. Each becomes its own object later.
2. **Proportion sheet, measured in pixels on the concept image** (open it with a short Python/PIL script or read the PNG):
   - overall width : height;
   - the height of each peak or top as a fraction of the total height;
   - the x-position of each peak;
   - the size and position of each feature (door or tunnel opening, sign, emissive strokes), as fractions of the total width and height.

   These numbers are the targets. Eyeballing them is what drifts.
3. **Hierarchy.**
   - Primary forms: the 1-3 masses that make the silhouette.
   - Secondary forms: ledges, rock blocks, cap, roots.
   - Tertiary forms: sign, lanterns, grass, spots, cracks.
4. **Signature features.** The 2-4 things a viewer would name first (for example "a lightning bolt from the summit down to the tunnel", "a slanted tunnel arch", "a red cap with cream spots"). Each must run the full extent it has in the concept. A shortened or missing signature feature fails the review on its own.
5. **Surface style, per component.** Look at how the concept paints each component, not at what the object is. A mushroom cap can be any of the three:
   - **Hard faceted:** large flat planes, hard creases, an angular outline. Typical of rock, crystal, cut wood and metal.
   - **Round low-poly:** the outline is round and soft, but you can see medium-sized flat planes across the form, with no hard creases. Stylized low-poly art paints caps, clouds, bushes and trunks this way.
   - **Smooth:** shading flows in gradients, and you can see no plane boundaries at all.

   One asset often mixes them. Getting this wrong is the most expensive mistake:
   - a round low-poly or smooth part built hard-faceted looks crude;
   - a hard-faceted part built smooth looks like a blob;
   - a round low-poly part built smooth loses the concept's style and reads puffy.

   Write the classification into the notes and follow it in sections 3-5.

## 2. Blockout, then match the silhouette

- Build the forms that make the outline (usually the primary forms plus the biggest secondary ones), at the measured proportions. Scale: about 1 unit = 1 m. Ground at z = 0, front facing -Y.
- Run `silhouette.py` and open `silhouette_overlap.png`. Fix the biggest red (missing) or blue (extra) area first: peak height, width at base, shoulder position. Re-run until IoU stops rising, usually 3-5 passes, and aim for ≥ 0.85 before adding detail.
- **Camera height.** The tool searches the camera height, and the reported `pitch` tells you how high the concept's camera sits: -10 means slightly below, 30 means from above. Model the true 3D form; never lift, tilt or lower parts to suit one view.
- **IoU is a floor, not a target.** Once IoU is above 0.85, a change that raises it but makes a shape read less like the concept is wrong: a dome made conical, a cap swallowing the stem, side parts hidden. Keep every signature feature visible from the front and 3/4 renders.
- Re-check the silhouette after each later stage. Secondary forms often push the outline (for example blocks that stand taller than the peaks).
- **Front view first.** If the best yaw sits at the edge of the range (±30) or `iou_front` is more than 0.03 below `iou`, the front view is wrong. Fix the front.

## 3. Forms, in order

- **Primary first, then secondary, then tertiary.** Never add a tertiary form while a primary proportion is still off.
- **Hard-faceted masses (rock, cliffs): build from few, large, overlapping chunks.** This rule applies only to hard-faceted masses, not to round low-poly or smooth forms, and not to props. Measure every piece by its largest dimension relative to the asset's largest dimension L (`island_stats.py`). A reference rocky landmark the art team accepted splits like this:
  - 1-2 pieces larger than 0.5 L: the main body or peaks.
  - About 20-25 pieces at 0.25-0.5 L: big rock chunks that overlap and sink into the body by a third of their size or more.
  - About 15 pieces at 0.1-0.25 L.
  - Everything smaller than 0.1 L is tertiary only: grass, sign parts, rivets, lantern parts.

  Many mid-size blocks (0.1-0.25 L) standing on a body read as pillars or tombstones. Fix that by merging neighbours into bigger chunks, not by adding more. In the reference, a big chunk has only 46-60 tris, with a mean angle of 27-37° between neighbouring faces: a few large planes, not many small facets.
- **Round low-poly and smooth forms: merged, with a round outline.**
  - **One mesh per item.** Each item (a cloud, a cap, a cushion) is ONE watertight mesh, never a cluster of separate spheres.
    - Build it as overlapping lobes merged into one surface. Metaballs converted to a mesh, then decimated, merge the lobes reliably; a voxel remesh of separate spheres often still reads as balls.
    - In the reference, each cloud is one mesh of 150-450 tris, with a flat underside and width:height about 1.8:1.
    - Leaf clumps may be separate closed leaves inside one object.
  - **Round low-poly resolution:** medium planes that read.
    - Use about 12-20 radial segments on a large cap or trunk.
    - The mean angle between neighbouring faces is about 15-25°; the reference clouds measure 20-22° (check with `island_stats.py`, `mean_dihedral`).
    - Jitter the vertices slightly so the planes vary in size.
  - **Smooth resolution:** about 24-32 radial segments on a large cap or trunk, so no planes show.
  - **Rolled rims.** Rims and lips are rolled or bevelled with 2-3 segments, in both styles.
  - **Raised details.** Spots and similar details are raised, rounded pads that follow the surface, never flat cut polygons.
- **No primitive look.** Every rock or block is irregular: taper it, lean it, vary its facets, use asymmetric widths. A good generator for faceted rock is a convex hull of jittered points per rock, then a planar dissolve so the facets read large. Avoid scaled cubes and cylinders with uniform segments.
- **Intentional asymmetry.** Mirror nothing except man-made props (signs, lanterns), and offset even those slightly in placement.
- **Soft transitions.** Masses overlap and tuck into each other with a lip or a smaller connecting block. Nothing touches at a single point, and nothing floats. Check the side and back renders for gaps and floaters.
- **Signature features follow the surface.** An emissive stroke (bolt, crack, rune) is a shallow inset channel or a raised strip that follows the facets it crosses. Build it by projecting its path onto the mass, not as a flat card. Keep its full length and its zigzag count from the concept.
- **Openings (door, tunnel) keep the concept's shape**: a slanted arch, a round arch, or tapered jambs. Give them depth: a recessed back wall at least 1/3 of the opening height deep. Use a dark material, and a flared frame where the concept shows one.

## 4. Topology

- **Booleans:** use the `MANIFOLD` solver. `EXACT` can silently do nothing on these shapes, and `MANIFOLD` silently does nothing when an input is not a valid manifold (for example, end caps wound the wrong way).
  - Make the script fail if a boolean leaves the vertex count unchanged on an object whose bounding box overlaps the cutter's.
  - Call `bpy.context.view_layer.update()` after creating or moving objects, before any boolean or raycast: `matrix_world` is stale until then.

  After every boolean, clean up:
  - merge by distance;
  - dissolve degenerate faces;
  - convert ngons with `bmesh.ops.triangulate` on the ngon faces only (or turn them into quads);
  - recalculate normals.
- **Deliver with 0 ngons, 0 non-manifold edges and vertices, and 0 zero-area faces** (`mesh_audit.py`). Open boundary edges are acceptable only on single-sided cards (grass blades, leaves) by design. Every other part is watertight.
- Every edge loop has a job: it carries silhouette, a facet break or a bevel. No dense uniform grids, and no subdivision for its own sake.
- **Tris budget by role**, as a ceiling and never a target (never pad to reach a number):
  - hero building or landmark prop: up to 8,000;
  - mid prop: up to 2,000;
  - small decoration: up to 300.

  Spend tris on the silhouette, on the curvature of soft forms, and on the signature features, in that order. Thin strokes and inlays (a bolt, a crack, a rune) need few tris: a few vertices per straight segment, about 300 tris or less for the whole stroke.

## 5. Delivery structure

The art team wants to move, hide, swap and animate parts. One fused object fails, even when the mesh is clean.

- One object per component from the concept notes, never joined at the end. Repeated items stay separate objects: each cloud, each lantern, each grass tuft (or a linked duplicate).
- Name objects `<asset>_<component>_<NN>` (for example `thunderpeak_lantern_01`). Group them in collections per component type, all parented to one root empty `<asset>_root` at the world origin.
- Put each object's origin at its contact or pivot point (base centre, hanging point for lanterns). Apply scale and rotation.
- **Shading follows the surface style from section 1** (sharp edges via `Mesh.set_sharp_from_angle`):
  - **Hard faceted:** shade smooth, with sharp edges by angle at 30-40°.
  - **Round low-poly:** shade smooth, with sharp edges by angle at about 18-22°. The planes read, and the outline stays soft.
  - **Smooth:** shade smooth with no sharp edges.
  - Never flat-shade a whole asset.
- **UVs:** give every mesh a UV map (smart project is acceptable), and use one material per surface type (rock, wood, metal, glow, cloud) with flat base colours that match the concept.

## 6. Self-check loop (repeat until nothing is left to fix)

You cannot judge your own model reliably: after hours of building it, your eye fills in what you meant to make. Two builds from the same instructions have scored very differently, and both builders thought their model matched the concept. The critic is your fresh eye.

1. Run `render_views.py`, then `critic.py` on those renders.
2. **Check each critic item before you act on it.** The critic can be wrong; for example, it may call a part missing that is there.
   - **Size, position and count claims** ("trunk 20% too wide", "move the crown right", "15 mushrooms"): measure them on the concept and on the model. If your measurement disproves the claim, drop it.
   - **Read claims** ("gills don't show", "rim reads thin", "looks like a pillar", "seam"): these are true by definition. The review renders are what reviewers see, so a feature that doesn't read there counts as missing, however right it is in 3D. Make it read without breaking the measured proportions. Never drop a read claim because of a measurement.
   - **Contradictions:** if an item reverses advice from an earlier round (for example "too flat" after "too tall"), keep whichever version matches your measurements and the concept. Don't flip back and forth.
   - **Merge requests** ("union the rock into one shell", "delete the buried faces", "merge the stems into the trunk"): never merge components; the split-parts rule in section 5 wins. Read the request as a read claim about the joint, and make the joint read as one form:
     - sink chunks deeper and overlap them more;
     - use fewer, larger chunks;
     - flare the base of one part into the next.
   - **Other items:** drop the false ones. For each true item, make the fix it names, or a better one.
3. Run `silhouette.py`. IoU must not fall below its blockout value, and must stay above 0.85. Run `mesh_audit.py`: the gates from section 4 must hold, and the tris must be within budget. Run `island_stats.py` too: the piece-scale mix from section 3 must hold for hard-faceted rock.
4. Repeat from step 1.

**Stopping rule.** The critic always finds 5 things, so stop on whichever comes first:
- the latest list holds no true item about proportion, silhouette, a signature feature, primitive look, transitions or surface style, only polish, contradictions and items your measurements disprove;
- 12 critic rounds are done.

Run at least 6 critic rounds: more rounds have scored better. A problem the critic raises in two rounds, and your measurements don't disprove, is real: fix it. After your last critic round, make only the fixes that round asked for.

**Before you deliver**, whatever stopped the loop, run `mesh_audit.py` one last time. Every gate must hold, and the total tris must be within the ceiling from section 4. Over the ceiling, cut tris from props and hidden geometry first, never from the silhouette. Keep enough of your run for this final pass.

## The team's 11 rules (all apply)

1. Analyse the concept and its proportions before modelling.
2. Prioritise silhouette, volume and curvature.
3. Intentional, natural asymmetry.
4. Soft, logical transitions between masses.
5. No visible primitive assembly.
6. Detail hierarchy: Primary, Secondary, Tertiary forms.
7. Every edge and loop shapes the form.
8. Clean topology, edge flow follows curvature, no excess mesh.
9. The model looks good in plain gray material, untextured.
10. Self-render Front, Side, Back, 3/4 and Wireframe; self-review and fix until it matches the sample.
11. Optimise tris for the model's size and gameplay role.
