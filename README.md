# WorldForge

WorldForge turns a versioned room description into an editable Blender scene and GLB and FBX exports on a cloud Linux host. The sample is a furnished writer's study with modeled trim, a window opening, drawer hardware, upholstered seating, a stocked bookcase and fabric details. Blender runs in background mode. ChatGPT can draft a single plan and edit camera images for optional Trompe projection. There are no model API keys or model requests in the scripts.

## Cloud setup

Use a Linux cloud workspace with Bash, Git, Python 3.10+, and Blender 4.3+ available on the host. Node.js 24 and npm are needed only for Trompe. Blender can be a system install or an unpacked distribution on the cloud host. Set `BLENDER=/absolute/path/to/blender` for the latter. On the test host Blender 4.3.2 was available as `/usr/bin/blender`. No Blender or rendering software is required on your personal computer.

```sh
scripts/setup.sh base
python3 forge.py study --render
```

The first build writes `runs/study/rev-0001/` and `runs/study/state.json`. The revision contains `room.blend`, `room.glb`, `room.fbx`, `scene.json`, and when requested, `preview.png`. Keep the complete run directory to resume it on another host. `WORLD_FORGE_THREADS` controls CPU threads and defaults to four. The optional setup modes `assets`, `mcp`, `trompe`, and `all` populate `.cache/`. Reuse that cache to avoid fetching pinned upstream code, packages, and models again. On Linux x86-64 the Trompe setup can install the pinned npm Chromium fallback with SwiftShader. To use a compatible Chromium elsewhere, set `TROMPE_CHROME=/absolute/path/to/chromium` during setup and runs.

## Planning and revisions

Use `examples/study.json` as the concrete schema for one rectangular cutaway room. The scene uses meters, Blender XY on the floor, positive Z up, and yaw in degrees. Each unique item ID maps to its own editable collection. For a new brief, give ChatGPT the sample and request one version 1 JSON plan with unique IDs, practical meter-scale dimensions, asset names from the sample, and explicit positions. Alternatively give it `examples/constraints.json` and ask for one ordered list of requests. Review the plan before building.

```sh
python3 forge.py study --scene edited.json --render
# To include edits already made to a particular Blender file on the cloud host:
python3 forge.py study --scene edited.json --from-blend edited.blend --render
```

An identical recipe reuses the completed revision. Changed or deleted item IDs are rebuilt or removed, and unchanged collection edits and unmanaged objects are preserved when reading the previous Blender file. Existing revision directories remain available. Use a separate job for a static scene that should stay independent while you iterate. If the procedural geometry code changes, the next build regenerates from its recipe. Explicit positions and decorative placements are trusted as authored and can overlap. The original defaults include two wall sides and an open ceiling for viewing the interior. The generated meshes have material assignments. This sample does not include game-engine-specific collision, LODs, or physics.

## Holodeck adaptation and licensed assets

WorldForge ports the floor placement pattern from AI2 Holodeck. It evaluates a 15 cm grid, room bounds, reserved rectangles, non-overlapping footprints, cardinal orientations, and scores for edge, middle, near, and facing relationships. The solver is greedy and order-sensitive, so it may fail on a layout that a more exhaustive solver could find. It makes no model calls.

```sh
mkdir -p .cache/plans
python3 worldforge/holodeck.py solve examples/constraints.json .cache/plans/solved.json
python3 forge.py constraints --scene .cache/plans/solved.json

scripts/setup.sh assets
python3 worldforge/holodeck.py import examples/holodeck-scene.json .cache/plans/imported.json \
  --asset-map examples/holodeck-assets.json
python3 forge.py holodeck-study --scene .cache/plans/imported.json
```

The importer accepts Holodeck's `rooms[].floorPolygon` and `objects[].assetId/position/rotation` fields, converts Y-up positions to Blender, and uses an explicit asset map for floor origins and dimensions. It supports one axis-aligned rectangular room and yaw. Door and window records, pitched objects, nested objects, multi-room ProcTHOR scenes, AI2-THOR and Objathor retrieval are outside this adapter. The sample input is a Holodeck-format fixture. The integrated CC0 catalog entries are Khronos Water Bottle and Kenney Coin, both with pinned asset hashes. Setup embeds the Kenney palette in the cached coin GLB. To add another asset, use an embedded GLB with independently verified redistribution terms, put it in `.cache/assets/ASSET.glb`, and specify its height in meters in the scene and asset map.

## MCP for Blender

```sh
scripts/setup.sh mcp
scripts/inspect.sh runs/study/rev-0001/room.blend inspection.json --object writing-desk
```

The wrapper loads the pinned upstream add-on into the Blender process and runs its scene and object inspection handlers. It uses no MCP server, open port, generative provider, or remote execution handler. Use the report as structured input for a subsequent ChatGPT planning pass. The upstream scene summary caps its preview list at ten objects but reports the full count.

## AI texturing with Trompe and ChatGPT

Export a separate joined projection mesh with an atlas UV layout. The editable source file stays separate and still contains the individual furniture parts and modifiers.

```sh
scripts/setup.sh trompe
mkdir -p runs/study
"${BLENDER:-blender}" -b --disable-autoexec runs/study/rev-0001/room.blend --python-exit-code 1 \
  --python worldforge/projection_mesh.py -- runs/study/projection.glb
scripts/texture.sh init --job runs/study/texture --source runs/study/projection.glb \
  --cameras examples/cameras.json --atlas 512
```

Attach the pending reference and mask to ChatGPT Images and paste the pending prompt file. The mask is a visual guide. Review camera alignment, then save a square result and apply it with its pending view index.

```sh
scripts/texture.sh apply --job runs/study/texture --view 0 --image generated.png
scripts/texture.sh next --job runs/study/texture
scripts/texture.sh export --job runs/study/texture
"${BLENDER:-blender}" -b --factory-startup --disable-autoexec --python-exit-code 1 \
  --python worldforge/textured_fbx.py -- runs/study/texture/textured.glb runs/study/texture/textured.fbx
```

For multiple cameras, project each result before generating the next so the reference can show existing paint. Keep the complete texture directory to continue or re-export without fresh image generation. If a hard stop leaves the texture job's empty `.lock` directory, remove it only after confirming no process is running the job. The adapter uses Trompe's reprojection, seam correction and GLB export code. The browser uses software WebGL by default and is restricted to the loopback app without provider endpoints. Larger atlases and many views are unbenchmarked. The automatic ground planner failed on the small cutaway room, so the tested run used an explicit camera. Camera JSON uses glTF Y-up positions, yaw and pitch in radians, vertical FOV in degrees. For a geometry edit, start a new texture job, since the previous cameras and projections reference the copied source GLB. The joined textured outputs have a base-color atlas, and the original editable room retains its separate material assignments. A square edit can still shift edges. Unseen surfaces are incomplete, and some shading can be baked into generated color.

See [TESTING.md](TESTING.md) for observed results and [THIRD_PARTY.md](THIRD_PARTY.md) for pins and licensing.
