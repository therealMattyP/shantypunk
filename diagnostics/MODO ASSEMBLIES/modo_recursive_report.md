# Modo Recursive Diagnostics Report

Run date: 2026-07-22  
Modo: 16.1.9, build 941592  
Mode: persistent headless `modo_cl` session

## Result

- Files discovered: 57
- `.lxp` assemblies: 48
- `.lxo` scenes: 9
- Successfully opened and evaluated: 57
- Open/evaluation errors: 0
- Scene-close errors: 0
- Total queried scene items: 19,206
- Item-count range: 28–996
- Corpus processing time after Modo startup: 20.102 seconds

All files reached a successful `scene.open` and complete-scene item query. The seven
assemblies under `Tropism Assemblies` also loaded successfully. No Octane messages,
Python exceptions, Modo command errors, or missing-kit errors were emitted.

## Actionable warnings

Three presentation scenes contain seven unresolved external image references:

### `Presentation/01_particleSphere.lxo`

- `asset:Images/AssetSharing/Materials/VIZPARK_Real_Trees/VP_Acer Rubrum_branch_01_diffuse.png`
- `asset:Images/AssetSharing/Materials/VIZPARK_Real_Trees/VP_Acer Rubrum_branch_01_bump.png`
- `asset:Images/AssetSharing/Materials/VIZPARK_Real_Trees/VP_Acer Rubrum_leaf_01_diffuse.png`
- `asset:Images/AssetSharing/Materials/VIZPARK_Real_Trees/VP_Acer Rubrum_leaf_03_diffuse.png`
- `asset:Images/AssetSharing/Materials/VIZPARK_Real_Trees/VP_Acer Rubrum_leaf_01_opacity.png`

### `Presentation/02_Orders_Tuscan_007.lxo`

- `G:My Drive/2dAssets/textures/Concrete/Concrete_New/ConcreteNew0012_1_L.jpg`

### `Presentation/06b_Commercial_Lab_andOffice_01.lxo`

- `X:Google Drive (not syncing)/2dAssets/hdri/VP_HDRI_II/VP_Skydome_14/VP Skydome 14/02 HDRI skydome/VP_hdri_skydome_14.hdr`

These scenes still opened and evaluated successfully; the warnings affect referenced
surface/environment imagery rather than basic scene loading.

## Expected noise excluded

- Repeated selection messages such as `No Items`, `No Pivots`, and `No Centers`.
- Headless save prompts created when an imported `.lxp` becomes a modified `.lxo`.
  Modo took the non-saving close path, and no source files were overwritten.
- The process exit code of 1 after a successful `app.quit`; Modo emitted `@exit` and
  the runner's `RUN_END completed=57` marker before termination.

## Artifacts

- `modo_recursive_summary.json`: per-file status, item count, load duration, and errors.
- `modo_recursive_console.log`: complete unfiltered Modo console transcript.
- `modo_recursive_diagnostics.py`: reusable in-Modo batch runner.
- `modo_recursive_commands.txt`: persistent-session command input.
- `../modo_recursive_launcher.py`: no-space-path launcher required by Modo's script parser.
