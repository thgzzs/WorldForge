# Cloud smoke tests

| Check | Observed result |
| --- | --- |
| Cloud host | Linux x86-64, nine logical CPU cores, 9.7 GiB visible memory, about 12 GiB workspace free at start, and no /dev/dri GPU device. |
| Blender baseline | Blender 4.3.2, background mode and Cycles CPU, 720×600 preview, 417 editable meshes and 3,796 base faces. GLB and FBX reimported with 417 meshes and UV layers. |
| CPU rendering | The distribution build reported no OpenImageDenoise support. Disabled denoising and rendered the preview at 24 samples. Draco was unavailable. The uncompressed GLB exported and reimported. |
| Incremental editing | Changed the lounge chair's position while preserving a hand edit on the desk. Added an external GLB in a separate revision and retained the desk edit. The identical recipe returned the cached revision. |
| Holodeck placement | Two solver runs produced byte-identical structured plans. The solved room exported from Blender with 335 meshes. |
| Holodeck interchange | An axis-aligned Holodeck-format fixture mapped built-ins, Khronos Water Bottle and Kenney Coin into Blender. Both imported catalog entries had actual mesh children. Setup verified input and repackaged assets against pinned SHA-256 hashes. |
| MCP for Blender | Pinned add-on's in-process scene and object handlers inspected the saved study and returned the expected scene count and writing desk. |
| Trompe camera and generation | Default automatic planning on the cutaway failed to find a standing point. A fixed camera produced an aligned reference and mask. One ChatGPT Images edit returned a 1254×1254 square image. |
| Trompe export | Chromium 143 with SwiftShader projected one view onto the furnished room. Atlas coverage reached 22.88%. A fresh texture job reused the cached generated image, reproduced the reference and exported a byte-identical GLB. TypeScript checked and all 17 upstream unit tests passed. |
| Textured formats | Textured GLB and FBX reimported into Blender as one UV mesh, each with a packed 512×512 image attached to its material. |

The single-camera test leaves unseen texels incomplete. Atlas coverage measures projection occupancy and does not score visual alignment, lighting consistency, or game-engine performance. Multi-view texturing, large layouts, engine import benchmarks, and multi-room Holodeck scenes were outside this smoke test.
