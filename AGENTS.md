# Repository instructions for AI agents

Before making changes in this repository, read:

- `docs/SHANTYPUNK_SHARED_CONTEXT.md`
- Any task-specific documentation referenced from that file
- The relevant source files and Blender assets for the task

## Authority and scope

- Treat entries marked **Confirmed** as the current product direction.
- Treat **Active experiment** entries as hypotheses to test, not settled implementation requirements.
- Treat **Candidate** and **Deferred** entries as out of committed scope unless Matt explicitly promotes them.
- Do not silently turn brainstormed features into MVP requirements.
- Do not conflate the procedural Blender add-on/Superhive product with the four static-mesh Fab kits.
- When the repository conflicts with conversation context, identify the conflict before changing established behavior.

## Keeping shared knowledge current

When Matt confirms, reverses, defers, or rejects a material project decision:

1. Update `docs/SHANTYPUNK_SHARED_CONTEXT.md`.
2. Preserve the distinction between confirmed scope and exploration.
3. Add the date when a decision materially changes.
4. Keep implementation details close to the relevant code or system document; keep the shared-context file concise.
5. Never paste raw chat transcripts into project documentation. Record conclusions, constraints, and open questions.

## Working style

- Inspect the current Blender file, generated artifacts, tests, and diagnostics before drawing conclusions about geometry behavior.
- Prefer small, reversible experiments with explicit success criteria.
- Preserve authored geometry, UVs, semantics, and user changes unless the task explicitly replaces them.
- Report assumptions and unresolved design choices instead of silently guessing.
