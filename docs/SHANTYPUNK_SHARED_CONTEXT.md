# Shantypunk shared project context

Last updated: 2026-08-01

This file is the common project briefing for Matt, ChatGPT, Codex, Claude, and other agents working on Shantypunk. It records decisions and constraints, not a transcript of brainstorming.

## Status vocabulary

| Status | Meaning |
|---|---|
| **Confirmed** | Matt has explicitly chosen this direction. Treat it as authoritative until changed. |
| **Active experiment** | Being tested now; collect evidence before promoting it. |
| **Candidate** | Plausible idea that is not committed scope. |
| **Deferred** | Intentionally saved for a later version. |
| **Superseded** | Replaced by a newer decision; do not quietly reintroduce it. |

## Product identity

**Confirmed**

Shantypunk is an artist-first system for constructing improvised architecture, settlements, towers, platforms, circulation, infrastructure, and environmental storytelling. Its design language includes shanties, informal settlements, river and stilt villages, hillside construction, dense urban accretion, refugee and post-collapse settlements, treehouses, and related improvised building traditions.

The system should interpret an artist's curves, volumes, terrain, and tagged assets. It should not reduce the work to a random-building button. Procedural controls should expose architectural intent, permit manual intervention, and preserve authorship.

Modularity, proceduralism, kitbashing, semantic relationships, construction logic, circulation, and change over time are central themes.

## Product tracks

### Blender add-on and Superhive release

**Confirmed**

The Shantypunk Blender add-on is a procedural authoring product. Curve-based creation is its primary MVP foundation. The add-on is a separate track from the Fab asset kits.

The working release plan targets a Shantypunk pre-release/MVP on Superhive in late 2026. Dates are planning targets, not permission to absorb every candidate feature into the MVP.

### Fab kits

**Confirmed**

The planned Fab release consists of four static-mesh asset kits. They are not four procedural generators. Do not estimate or design the Fab scope as though four separate generator systems must ship.

Unreal PCG scenes, exposed decay controls, lights, Blueprints, and future HDAs may complement the assets, but they must not silently become prerequisites for the initial static-mesh kits.

### Later procedural products

**Candidate / Deferred**

Wizard Towers, masonry/castle systems, procedural interiors, Unreal PCG systems, and Houdini Digital Assets can share ideas and infrastructure with Shantypunk. They remain distinguishable products or later tracks unless Matt explicitly merges scope.

## Current priorities

**Confirmed**

1. Establish reliable curve-driven building, tower, and settlement generation.
2. Make the add-on useful enough that it accelerates production of saleable asset kits.
3. Build training and diagnostic workflows that let Matt correct generated architecture and let agents learn the project's rules from files.
4. Preserve a narrow MVP while documenting larger ideas for later.
5. Produce convincing examples, not only technical demonstrations.

## Curve-based creation

**Confirmed**

Curves are the primary creation language.

- A lateral ground curve can generate a shack, row, settlement, cloister-like run, courtyard edge, or other inhabited band.
- A vertical curve can guide a tower or stacked building.
- A single polyline may describe a wide, stacked shanty with units oriented perpendicular to the path.
- Multiple curves can form courtyards and other enclosed or branching arrangements.
- Curves may be drawn on or interpreted against terrain.
- Users must remain able to place buildings and assets by other methods; curve-based creation is foundational, not exclusive.

### Height and section controls

**Confirmed**

- Skyline curves can adjust building and settlement rooflines.
- Multiple skyline curves may influence height with falloff.
- Elevation-changing curves can modify floor heights partway through a building.
- Ends should be capped automatically when appropriate.
- Tight corners require overlap handling; merging room boundaries is preferable to blindly stacking unusable volumes.
- Minimum dimensions and accessibility rules should be exposed as architectural constraints rather than hidden magic numbers.

### Current dimensional assumptions

**Active experiment**

- Minimum unit width: approximately 12 feet.
- Minimum floor height: approximately 5 feet for constrained improvised conditions.
- These values require testing by building type, circulation, use, and target realism. Do not universalize them without evidence.

## Terrain and growth

**Confirmed**

The conceptual sequence is:

1. Host terrain or construction surface.
2. Primary circulation spine.
3. Reachable cells and building volumes.
4. Architectural interpretation, structure, enclosure, circulation, and detail.

Terrain behavior includes paths, terraces, split levels, carving, and buildings embedded into slopes. Initial filling should favor reachable horizontal development before uncontrolled vertical growth.

Growth can be authored through seed- and curve-based methods. Fungal, tree, coral, crystal, lichen, and river-delta patterns are useful behavioral references, not mandatory visual styles.

## Circulation

**Confirmed**

Circulation is structural project knowledge, not decoration added after generation.

Relevant types include:

- walkways
- ramps
- conventional stairs
- ship stairs
- ladders
- landings
- bridges
- alleys
- interior or party-wall hallways
- roof access

Party walls and hallways may connect multi-unit levels, including apartment- or hotel-like arrangements. Hallways can be omitted during early teaching exercises so Matt can add and demonstrate them.

### Circulation learning workflow

**Confirmed**

The supervised learning sequence has two phases:

1. An agent creates buildings or curve-generated settlements without circulation. Matt adds stairs, paths, platforms, landings, hallways, and related corrections. The agent analyzes the corrected scenes.
2. The agent proposes circulation on new buildings. Matt corrects it. The agent compares the versions and records the learned rules.

Tests should increasingly use curve-generated settlements, towers, and buildings because curves are the product foundation.

### Clearance diagnostics

**Active experiment**

Use a swept human-clearance or “people volume” along paths to detect collisions, low ceilings, blocked stairs, and impossible transitions. Nested clearance volumes may distinguish comfortable, constrained, and invalid passage.

## Semantics

**Confirmed**

Semantics should be authored in Blender and remain directly inspectable. Early semantics are valuable even on grayboxes and abandoned branches because they make decisions, relationships, and failures legible to humans and agents.

A small Semantic Inspector should allow viewing and editing fields such as:

- type
- building
- level
- host
- material class
- generated versus manual status

Semantics should describe objects and relationships such as hosting, adjacency, support, circulation, access, level membership, and generation provenance. Geometry, tags, custom properties, scene organization, and diagnostic outputs can work together; no single storage mechanism has yet been declared universal.

An open semantic vocabulary for interactive virtual environments is a long-term ambition. It is not required for the Shantypunk MVP.

## Materials and construction language

**Confirmed**

Core construction families include:

- plywood and board goods
- sheet and corrugated metal
- rough brick
- concrete and masonry
- timber and bamboo
- tarps, fabric, lashings, and improvised membranes
- reused doors, windows, containers, frames, and infrastructure

The project should learn construction logic from raw materials and assemblies rather than only scattering finished “shanty” models.

Authenticity matters. Material choices, brick types, retaining strategies, structure, climate response, and infrastructure should be appropriate to a biome or settlement context rather than combined indiscriminately.

## Biomes and references

**Confirmed as design territory, not equal MVP obligations**

Reference territories include Johannesburg and South African informal construction, Rio hillside settlements, Dharavi and dense South Asian construction, river-edge and coastal stilt villages, Kowloon-like accretion, treehouses, refugee camps, post-collapse settlements, and Bedouin or desert tent cities.

Preset language has included Desert, Hillside, and River's Edge. These should control coherent systems of terrain, construction, material, circulation, infrastructure, and detail—not act as superficial style filters.

Cyberpunk, Fallout, Diablo, post-apocalyptic, and other fictional references may influence mood in controlled proportions. They should not erase the observed architectural logic of real settlements.

## Architectural program and entrances

**Confirmed**

Generated areas may include residential, commercial, hospitality, mixed-use, utility, storage, medical, and other district programs.

- Storefronts primarily address active public fronts.
- Side and rear entrances remain important.
- Utility and storage spaces may require multiple entrances.
- Large doors need working pads, docks, or approach clearances.
- Users should be able to tag storefronts and other programmatic conditions.
- Courtyards and light wells should respond to density rather than appearing randomly.

## Roofs, seams, and accumulation

**Confirmed direction; implementation depth varies**

Roofs need seam treatment and environmental accumulation to disguise repetition and explain construction. Flashing, leaves, sand, trash, patches, and related elements may cover intersections.

Tarp coverage is envisioned as a continuum from no tarp through partial draping and repair to near-complete enclosure. Physical attachment modes may include pegs, nails, ties, wrapping, and weighted corners.

**Deferred for MVP**

Advanced cloth simulation, elaborate tearing, and exhaustive tarp topology. Initial tearing and damage should remain simple and robust.

## Interface model

**Confirmed direction**

The interface is organized around contextual pie menus:

- Creation
- Modify
- Detail
- Time
- Analysis / Diagnostics
- Export

The latest recalled high-level contents include:

### Creation

Growth has a primary Creation position, with seed- and curve-based creation underneath it. Terrain, massing, ground curves, vertical curves, elevations/plans, subtraction, and related creation actions belong here. Ruin was moved out of Creation.

### Modify

- Boolean
- Ruin
- Infrastructure
- Circulation
- Terrain
- Presets
- Themes
- Growth in a modification context

### Detail

Current detail territory includes decals, vines, trash, catenary lights, power poles and boxes, Grease Pencil shack/detail authoring, scatter, and signage.

### Time

Growth, decay, construction state, and simulation playback belong here.

### Analysis / Diagnostics

Diagnostics should support fast, bookmarkable views: front, side, top, bottom, perspective overview, close-ups, object-bounds framing, scene-bounds framing, cropped and full views, collision sweeps, and semantic inspection.

### Export

Export targets include Blender-native delivery plus Unreal, USD/Omniverse, and appropriate mesh manufacturing or interchange formats. Preserve authored UVs and provide deterministic generated UV behavior.

**Active experiment**

Exact counts, labels, gestures, hotkeys, nesting, and menu membership remain subject to usability testing. Do not treat an older eight-item list as permanently frozen.

## Asset and UV principles

**Confirmed**

- Preserve authored UVs.
- Generated geometry should have deterministic UV behavior.
- Distinguish high- and low-resolution or bake surfaces where appropriate.
- Support Unreal pivots, collision, material assignments, and static-mesh delivery.
- Generated objects should be valid hosts for later systems.
- Hidden skeleton, guide, proxy, and controller geometry must be semantically identified and safely excluded from export when appropriate.

## Diagnostic and agent-training principles

**Confirmed**

- Prefer test scenes that isolate one architectural question.
- Use comparable before/after files for Matt's corrections.
- Capture settings, random seeds, versions, and diagnostic views.
- Analyze failures, not only successful outputs.
- Ten related objects in one scene may be efficient when shared context matters; split scenes when isolation, crash recovery, versioning, or clean comparisons matter more.
- Early grayboxes and rejected branches remain useful training evidence when labeled correctly.
- Command-line batch testing is useful for repetitive, deterministic checks.
- Visual and supervised review remains essential for circulation, proportion, architectural plausibility, and storytelling.

## Guardrails

**Confirmed**

- Do not confuse ideation with committed product scope.
- Do not promise a release date based only on a feature list.
- Do not generate inaccessible architectural forms and call them complete.
- Do not use decorative clutter to hide unresolved massing, circulation, or construction logic.
- Do not overwrite authored assets or user corrections without explicit intent.
- Do not assume Blender, Modo, Houdini, Unreal, and Omniverse share the same graph or semantic model; define translations.
- Do not build four procedural Fab generators when the committed Fab deliverables are four static-mesh kits.

## Open decisions

The following require evidence or an explicit decision:

- Exact identity and contents of the four initial Fab kits.
- Final MVP boundary and whether “November” means private milestone, public pre-release, or marketplace release.
- Which semantic fields are mandatory in version 1.
- Canonical storage and interchange format for semantic relationships.
- Exact curve-corner merge rules.
- Minimum dimensional rules by building and circulation type.
- How much interior floor-plan generation belongs in the first release.
- Which Unreal PCG, Blueprint, lighting, and decay features accompany initial Fab assets.
- Final pie-menu labels, membership, and hotkeys.
- Supported Blender versions for release.
- Required automated tests and sample scenes.

## Updating this file

Update this document when a material decision changes. Prefer short amendments that identify:

- the decision
- its status
- the date
- what it supersedes
- implications for implementation and release scope

Move detailed specifications into focused documents as systems stabilize, for example:

- `docs/PROJECT_STATE.md`
- `docs/PRODUCT_SCOPE.md`
- `docs/CURVE_SYSTEM.md`
- `docs/CIRCULATION_SYSTEM.md`
- `docs/SEMANTICS.md`
- `docs/PIE_MENUS.md`
- `docs/DESIGN_RULES.md`
- `docs/DECISIONS.md`

This shared-context file should remain the index and common briefing, not become a substitute for code, Blender scenes, tests, or focused specifications.
