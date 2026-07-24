# Modo Assembly Stage-Two Study

Run date: 2026-07-23  
Modo: 16.1.9, build 941592  
Source corpus: `mp_Assemblies`  
Source files modified: **none**

## Scope

This study went beyond scene loading. It:

- Opened all 48 `.lxp` assemblies in persistent headless Modo sessions.
- Inventoried controller-style input channels on locator, group-locator, and
  assembly items.
- Recorded channel values, storage/evaluation types, and graph linkage.
- Applied bounded mutations to safely writable integer, boolean, and floating
  controls, one at a time.
- Measured evaluated mesh count, vertices, polygons, edges, and bounding boxes
  after each mutation.
- Restored original channel values after each test and closed every imported
  assembly without saving.
- Exported baseline and strongest-response variants.
- Wrote evaluated geometry directly to OBJ when Modo's ordinary Wavefront
  saver did not bake procedural mesh stacks.

## Channel inventory

- Assemblies inventoried: 48/48
- Controller items found: 52
- Exposed input channels: 730
- Channel read errors: 0

Channel types:

| Type | Count |
|---|---:|
| Distance (float) | 394 |
| Boolean | 144 |
| Integer | 101 |
| Percent (float) | 38 |
| Angle (float) | 23 |
| Generic float | 15 |
| Gradient | 15 |

The 15 gradient channels were inventoried but not mutated. The remaining 715
numeric/boolean controls were eligible for bounded testing, subject to the
hazard exclusion below.

## Mutation results

- Eligible numeric/boolean controls: 715
- Mutations executed: 682
- Geometry-responsive mutations: 377
- Assemblies with at least one responsive control: 40
- Mutation command errors: 0
- Assemblies with no exposed controller inputs: 3
- Assemblies with controller inputs but no measured geometry response: 4
- Assemblies excluded from mutation after a hazard: 1

Examples with complete or near-complete response:

| Assembly | Responsive / tested | Strongest observed control |
|---|---:|---|
| `BlockStrip_FromCurve.lxp` | 9 / 9 | `BlockWidth` |
| `Archway.lxp` | 9 / 9 | `ColumnsEnable` |
| `Archway_01.lxp` | 9 / 9 | `ColumnsEnable` |
| `Balcony_01.lxp` | 6 / 6 | `RailingSpacing1` |
| `Tile Floor Grid.lxp` | 18 / 18 | `StepEnable` |
| `tuscanColumn_01.lxp` | 5 / 5 | `Pedestal` |
| `Tropism Assemblies/Fern Assembly.lxp` | 15 / 16 | `FrondCount` |
| `Tropism Assemblies/Trunk Curve Gen.lxp` | 16 / 19 | `TrunkLength` |

The complete per-assembly table is in `stage2_assembly_index.csv`. Individual
JSON records include every tested control, original and variant values,
response metrics, item-type histograms, export records, and errors.

## Evaluated model exports

Modo's standard `wf_OBJ` saver wrote all requested files, but 37 of the first
88 baseline/variant files contained no vertex or face records because the saver
did not bake several procedural stacks. Those files are retained as evidence
but are not the preferred analysis corpus.

The second exporter reads each mesh's evaluated/deformed geometry and writes
that geometry directly:

- Valid evaluated baseline OBJs: 45
- Default-state zero-geometry assemblies: 3
- Valid evaluated variant OBJs: 40
- Baseline vertices: 395,696
- Baseline faces: 365,476
- Variant vertices: 283,370
- Variant faces: 273,978
- Evaluated OBJ corpus size: approximately 39.6 MB
- Baseline/variant pairs with different SHA-256 hashes: 40/40
- Export errors: 0

The three assemblies with no polygonal output in their default state are:

- `603010_Parts.lxp`
- `CurveToStone_Gen.lxp`
- `mp_FloorBoards_From2d.lxp`

Their empty evaluated exports are intentional records of the default state.
They likely require user-provided input geometry or a different operating
context.

## Hazards and unstable evaluation

### Runaway procedural evaluation

A bounded mutation in `stairs_Piranesi01_Main.lxp` caused sustained evaluation
with approximately 28.8 GB working memory and no checkpoint progress. The
headless process was terminated. The assembly was reopened cleanly, its 33
controller inputs were inventoried, and its unmodified evaluated baseline was
exported at 193,077 vertices and 187,879 faces. Further automated mutation was
disabled for this assembly.

### Non-idempotent metric restoration

Thirty-four of 682 mutations did not reproduce the exact pre-mutation aggregate
metric signature after the original value was restored. They are concentrated
in four procedural/randomized assemblies:

| Assembly | Metric mismatches |
|---|---:|
| `arch_StoneStackerBezier_01.lxp` | 5 |
| `Bricks_MP_01.lxp` | 10 |
| `Stone_Tile_Path.lxp` | 1 |
| `Tile Floor Grid.lxp` | 18 |

These were rerun with the comparison baseline recalibrated after export. The
mismatches remained, indicating procedural resampling or other non-idempotent
evaluation rather than an exporter-only artifact. No source file was saved or
overwritten.

## Assemblies with limited automated coverage

No exposed controller input channels:

- `603010_Parts.lxp`
- `Tropism Assemblies/Tropism Roots 1.lxp`
- `Tropism Assemblies/Tropism Roots 2.lxp`

Inputs found but no aggregate mesh response under the bounded mutations:

- `BookCase_Assembly01.lxp`
- `CurvesToBooks.lxp`
- `CurveToStone_Gen.lxp`
- `mp_FloorBoards_From2d.lxp`

These results do not prove that the controls are ineffective. Some assemblies
require input curves, selections, external assets, or a specific scene context;
some controls may alter data not represented by aggregate topology/bounds.

## Tropism subset

All seven Tropism assemblies opened and were inventoried. Five produced
responsive mutations and evaluated baseline/variant exports. The two root
assemblies exposed no controller-style input channels but each exported a
145-vertex, 144-face baseline. Missing-kit warnings did not prevent this level
of analysis.

## Primary artifacts

- `stage2_summary.json` — complete mutation and geometry summary.
- `stage2_exposed_channels.json` — all 730 exposed controller inputs.
- `stage2_assembly_index.csv` — compact per-assembly index.
- `assemblies/*.json` — detailed record for each assembly.
- `evaluated_models/evaluated_export_manifest.json` — evaluated OBJ manifest.
- `evaluated_models/*/*.obj` — preferred baseline and variant analysis models.
- `models/*/*.obj` — ordinary Modo Wavefront exports, retained for comparison.
- `stage2_console*.log`, `evaluated_export_console.log`, and
  `channel_inventory_console.log` — unfiltered console evidence.

## Interpretation limits

The harness tests one bounded alternative per eligible numeric/boolean channel,
not a full combinatorial sweep. Geometry response means topology or aggregate
bounding metrics changed; it does not by itself prove visual correctness.
Materials, UV quality, self-intersections, manifoldness, and rendered
appearance require separate targeted analysis.
