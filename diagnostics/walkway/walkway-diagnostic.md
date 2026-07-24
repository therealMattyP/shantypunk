# Walkway Assembly Diagnostic

Source:

```text
D:\Documents\GitHub\shantypunk\diagnostics\walkway\Walkway_Training_01.lxo
```

Diagnostic date: 2026-07-23

## Executive summary

The walkway is a live procedural Modo assembly, not a conventional baked model. Two input locators establish its span and orientation. A central `Walkway Controller` exposes the user-facing dimensions and feature switches. Those channels drive a large network of Curve Point Generators, curve sweeps, constraints, MeshOps, replicators, and mesh merges. The network resolves into a single published assembly output named `Walkway_OutputMesh`.

Modo successfully opened the scene headlessly and executed three diagnostic scripts. The assembly is structurally intact enough for Modo 16.1v9 to load, enumerate, and query it.

## Runtime verification

Modo reported:

```text
Application: modo_cl
Version: 16.1v9
Build: 941592
Headless: true
Python: 3.9.10
Scene: Walkway_Training_01.lxo
```

The scene takes roughly one minute to initialize in `modo_cl`. This explains much of the earlier apparent command-line hanging.

Modo emitted a Perl locale warning because `C.UTF-8` is unavailable in this Windows environment. It fell back to locale `C`. The diagnostic scripts still completed, so this warning is not presently blocking the assembly.

## Scale and complexity

The scene contains 2,265 items:

| Item type | Count |
|---|---:|
| Schematic nodes | 693 |
| Translation transforms | 195 |
| Rotation transforms | 195 |
| Scale transforms | 195 |
| Basic math channel modifiers | 111 |
| Meshes | 93 |
| Stack operators | 91 |
| Mesh merges | 48 |
| Locators | 45 |
| Delete MeshOps | 25 |
| Group locators | 23 |
| Curve sweeps | 14 |
| Replicators | 11 |
| Path constraints | 16 |
| Locator-to-array modifiers | 15 |
| Assembly items | 1 |

The assembly graph contains 92 mesh members. `Walkway Controller` directly drives 124 downstream graph items.

## Published assembly interface

### Inputs

The assembly receives two published input locators:

```text
Locator_Input1
Locator_Input2
```

These inputs participate in position, direction, path, and matrix constraint chains. They establish the endpoints and orientation from which the walkway skeleton is derived.

### Controller

The public control surface is centralized on:

```text
Walkway Controller
```

Its user channels are organized into these functional groups:

- Plank dimensions and randomization
- Stringers and joists
- Left/right railings and handrails
- Start/end supports
- Horizontal and X-brace details
- Lateral supports

### Output

The published assembly output is:

```text
Walkway_OutputMesh
```

The assembly's `assemblyLinks` graph points to this mesh, and the mesh links back to `Walkway Assembly`.

## How the assembly works

### 1. Build the controlling path

The two input locators feed constraint and matrix nodes. These establish a procedural center path named:

```text
walkway_Curve
```

The path is the primary geometric dependency for the rest of the asset.

Direct consumers include:

```text
Curve Sweep (18)
Curve Sweep_StringerCurves
cpg_Nails
cpg_Joists
```

The curve therefore drives both continuous geometry and discrete placement.

### 2. Generate the deck

`Walkway Controller` supplies plank width, length, thickness, chamfer, jitter, seed, and deletion percentage.

The network creates a procedural plank source (`plank01`), distributes points along the walkway curve, and feeds:

```text
Replicator_Planks
Replicator_Planks_Nail
```

The `Replicator_Planks` particle graph connects forward to `plank01`, confirming that the mesh is the replicated source. Its reverse particle connection comes from `nailsCPG`, which is part of the distribution chain.

Deck components are combined through MeshOps and mesh merges such as `planksMerged_001`.

### 3. Generate stringers and joists

The main walkway curve generates offset stringer curves:

```text
stringer_CurveLeft
stringer_CurveRight
stringerCenter
```

Curve sweeps turn these paths into dimensional stringers. Controller math channels supply stringer width, depth, spacing, and offset.

Joist points are generated from the walkway curve through `cpg_Joists`, then consumed by `Replicator_Joists`.

### 4. Generate railings

Left and right railing curves are derived from the walkway geometry:

```text
railingCurve_left
railingCurve_right
railingRight_Curve
```

Curve Point Generators and random point modifiers distribute railing posts and top components. Separate replicators produce left/right posts, railing tops, and nails. Curve sweeps generate continuous handrail geometry.

The controller independently enables left and right railings and controls thickness, height, spacing, handrail dimensions, random rotation, random seed, and random deletion.

### 5. Generate supports and braces

Start and end supports are driven by constraint meshes and geometry constraints that read vertex positions and normals:

```text
supportStart1vertConst
supportStart2vertConst
supportEnd1vertConst
supportEnd2vertConst
```

The resulting curves and planes feed support MeshOps, chamfers, stringer support planes, walls, and nail replicators.

Optional detail systems produce:

- Horizontal bars
- X-bars
- Cross braces
- Left and right lateral supports

### 6. Merge the result

Numerous `pmodel.meshmerge` items combine the procedural branches. The final merged result is routed to `Walkway_OutputMesh`, which is the assembly's published output.

## Saved controller defaults

The following values were read directly from `Walkway Controller`. Linear values appear to be stored in Modo scene units, normally meters.

| Control | Saved value |
|---|---:|
| Flip direction | Off |
| Plank width | 2.8575000763 |
| Plank length | 0.6096000075 |
| Plank thickness | 0.0507999994 |
| Plank chamfer | 0.0045719999 |
| Plank random-deletion percentage | 0.200000003 |
| Plank random seed | 401 |
| Joists | On |
| Joist spacing | 1.828799963 |
| Center stringer | On |
| Stringer width | 0.152400002 |
| Stringer depth | 0.254000008 |
| Stringer spacing | -0.194999993 |
| Stringer offset | -0.517525017 |
| Left railing | On |
| Right railing | On |
| Railing thickness | 0.076200001 |
| Railing height | 1.371600032 |
| Railing spacing | 1.219200015 |
| Handrail width | 0.076200001 |
| Handrail thickness | 0.0381000005 |
| Railing random seed | 401 |
| Start support | On |
| End support | On |
| Support width | 0.304800004 |
| Start support Y offset | -3.632200003 |
| End support Y offset | -3.632200003 |
| Horizontal bars | Off |
| X-bars | Off |
| Lateral support count | 10 |
| Left lateral supports | Off |
| Right lateral supports | Off |

Group-header channels such as `PlankJitter`, `StringerControls`, and `RailingSettings` return Modo object values rather than ordinary numeric controls; they appear to be UI grouping controls.

## Findings and risks

## Mesh visibility audit

Modo reported 93 mesh items:

- 28 are effectively visible in the viewport.
- 65 are effectively invisible in the viewport.
- 57 are explicitly set to `allOff`.
- 8 inherit invisibility from a hidden parent group.
- All 93 have render visibility set to `default`.

“Effectively visible” below means that the mesh is not explicitly `allOff` and no ancestor group is `allOff`.

### Effectively visible meshes

```text
curve_PlanksNail
EndSupport_Out
joists_Merged
Mesh
nailsCPG
planksMerged_001
railingLeft
railingLeft_Merged
railingLeftVerts
railingRight_Merged
railingRightVerts
railingTopsLeft
railingTopsRIght
stringer_CurveLeft
stringer_CurveRight
stringerCenter
stringerCurves
stringers_Sides
supportChamfered (4)
supportLateral
supportLateral_2
supports_Lateral_CurveLeft
supports_Lateral_CurveLeft (2)
Walkway.lxp (mesh)
walkway_Curve
Walkway_OutputMesh
xBarCurveEnd
xBarCurveEnd2
```

Several visible entries are construction or intermediate meshes rather than intended customer-facing output, including `walkway_Curve`, stringer curves, lateral curves, vertex lists, and X-bar endpoint meshes. In this training scene, their visibility may be intentional so the procedural construction can be studied. In a customer-facing preset, the intended presentation should be checked against that goal.

### Explicitly invisible meshes

```text
alignment
alignmentCrossEnd
alignmentCrossStart
brace1
brace2
brace3
brace4
crossBar_End01
crossBar_End02
crossBrace_1
crossBrace_1 (2)
crossPath1
crossPath2
endPlane
hbar_Curve
hbar_Curve (2)
hbar_Start
hbar_Start (2)
joists
nail_CrossBars
nail_Stringers
nail_Stringers (2)
nailRailing01
nails_Planks
nails_Planks (2)
plank01
railing
railing (2)
railing_Left
railing_Right
railingCurve_left
railingCurve_right
railingRight_Curve
startPlane
StartSupport_Out
Support_StringerPlane01
Support_StringerPlane2
Support_StringerPlane3
Support_StringerPlane4
support_Wall_Plane
support_Wall_Plane (2)
support_Wall_Plane (3)
support_Wall_Plane (4)
supportChamfered
supportChamfered (2)
supportChamfered (3)
supportCurve_Left
supportCurve_Right
supportCurves_StartMerged
wraps (2)
wraps3
wraps3 (2)
wraps3 (3)
wraps3 (4)
wraps3 (5)
wraps3 (6)
wraps3 (7)
```

### Invisible through parent groups

These meshes remain at `default` themselves but inherit invisibility:

| Mesh | Hidden parent |
|---|---|
| `supportCurveEnd01` | `SupportCurves` |
| `supportCurveEnd02` | `SupportCurves` |
| `supportCurveStart01` | `SupportCurves` |
| `supportCurveStart02` | `SupportCurves` |
| `supportEnd1vertConst` | `supportVertConstraintMeshes` |
| `supportEnd2vertConst` | `supportVertConstraintMeshes` |
| `supportStart1vertConst` | `supportVertConstraintMeshes` |
| `supportStart2vertConst` | `supportVertConstraintMeshes` |

The `wraps` group is also `allOff`, but all eight wrap meshes beneath it are already explicitly `allOff`.

### Skeleton geometry interpretation

The invisible meshes are largely consistent with the procedural concept of **skeleton geometry**: geometry created to define paths, orientations, profiles, constraint targets, replication sources, or intermediate merged states without being part of the intended visible result.

In this assembly, skeleton geometry includes several functional categories:

- **Path geometry:** `walkway_Curve`, stringer curves, railing curves, support curves, cross paths, and H/X-bar curves.
- **Constraint geometry:** start/end planes, alignment meshes, and the `support*vertConst` meshes used for vertex-position and vertex-normal constraints.
- **Source geometry:** `plank01`, nail meshes, railing source meshes, brace meshes, and support primitives consumed by replicators or MeshOps.
- **Intermediate results:** chamfered supports, wrap meshes, merged curves, railing merges, plank merges, and other stages used before the final output.
- **Published result:** `Walkway_OutputMesh`, which is the intended assembly output.

Visibility therefore describes presentation, not participation. An invisible skeleton mesh may still be essential to the evaluated result, and deleting or disabling it could break downstream procedural operations.

All meshes retain render visibility at `default`, but that is not automatically a defect. Skeleton meshes may be excluded by their item visibility, hierarchy, procedural role, or because only their derived/merged result reaches the published output. The appropriate validation is to render or export the final assembly and confirm that only the intended result appears.

The actionable visibility question is not “why are these meshes invisible?” It is:

> Are all construction meshes hidden or exposed intentionally for the training/customer-facing use case, while continuing to contribute correctly to `Walkway_OutputMesh`?

### 1. The asset is highly procedural

All queried base mesh containers reported zero stored polygons. This does not mean the visible assembly is empty. The scene is built through MeshOps and replicators, so ordinary base-geometry queries do not capture the evaluated result.

A render, procedural bake, or export test is still required to verify the final evaluated polygon output.

### 2. An absolute development path is embedded

The scene contains:

```text
G:\My Drive\3d_Projects\Kits\Modo_Kit_Assemblies\Modo_Kit_Assemblies\PUBLIC\20231114\Walkway.lxp
```

This is a portability risk. Even if the relevant data is embedded, a customer machine will not have this path. The assembly should be tested with `G:` unavailable and inspected for unresolved external references.

### 3. Complexity creates maintenance risk

The asset has hundreds of schematic and transform nodes, many generically named math nodes, and many duplicate-suffixed names such as `(2)`, `(3)`, and `(4)`. This makes troubleshooting and future revisions difficult.

The graph is functional enough to load and enumerate, but a cleaned naming scheme and subsystem documentation would materially improve maintainability.

### 4. Headless success still returns process code 1

Modo produced `@start`, executed the scripts, wrote complete reports, ran `app.quit`, and emitted `@exit`, but the process returned exit code 1. Automated pipelines should not treat Modo's process code alone as the success signal. Verify an expected report/output artifact as well.

### 5. Startup is slow

Each headless load took about one minute. The asset's 2,265-item graph is the likely dominant cost. Performance profiling should distinguish scene loading, graph evaluation, and final geometry generation.

## Recommended next diagnostics

1. Render one frame headlessly and confirm that the final walkway is visible.
2. Export or freeze `Walkway_OutputMesh` and count evaluated points/polygons.
3. Move or temporarily disconnect the `G:` drive, reopen the scene, and capture missing-reference messages.
4. Vary one controller family at a time:
   - plank dimensions and jitter,
   - stringer/joist toggles,
   - left/right railings,
   - start/end supports,
   - H/X bars,
   - lateral supports.
5. Record load and evaluation time for each configuration.
6. Verify that both input locators can be moved, rotated, crossed, and vertically offset without flipping or collapsing the generated geometry.
7. Test zero-length and very short spans, sharp slope changes, and reversed input order.

## Diagnostic artifacts

Raw machine-readable reports were generated in the task workspace:

```text
work\walkway_diagnostic.json
work\walkway_items.json
work\walkway_values.json
work\walkway_visibility.json
```

The source `.lxo` file was read only and was not modified.
