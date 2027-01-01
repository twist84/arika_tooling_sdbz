# What Rust does for the Python tools

`native/build.py` builds the library that `arika/backend.py` loads. Build it again after an update: an older one
lacks what newer code asks for, and there is no Python version to fall back to.

```bat
python native/build.py
cd native
cargo test --lib
```

GitHub runs the tests of both on Windows and Linux (`.github/workflows/tests.yml`).

## Native gizmo quaternion composition

The hybrid scene editor routes quaternion multiplication used by local/world
rotation handles through `arika_backend` (Rust f64, glTF XYZW order).
Euler conversion and handle geometry remain in Python.

Additional f64 native operations now include Euler XYZ ↔ quaternion (with a stable
pitch singularity convention), quaternion inverse, row-major local TRS matrices,
and 4x4 parent/world matrix composition. The hybrid gizmo uses native Euler
conversion/inversion, and `arika_stage_view3d.prepare` uses native matrix
composition while retaining its existing row-major Python matrix interface.

The remaining general model import/export helpers in `arika/formats/models.py` still
implement their own matrix math; those paths are not silently switched until
broader parity tests are in place.

```bat
python -m unittest discover -s tests -p 'test_gizmo.py' -v
python -m unittest discover -s tests -p 'test_stage_view3d.py' -v
```

## Native model hierarchy and inverse-bind transforms

The model exporter/importer now uses the same native row-major f64 matrix
primitives as the stage viewport. `arika_models.local_matrix`,
`multiply`, and `inverse` delegate to `arika_backend` (including
partial-pivot Gauss-Jordan inversion). Python retains skeleton graph
traversal, cycle detection, animation parsing, and glTF serialization.
Singular inverse-bind matrices are still rejected.

## Batched native skeleton evaluation

`arika_models.world_matrices(nodes)` now delegates all nodes to one native
`arika_skeleton_world_matrices` call rather than crossing the Python/Rust
boundary for every local and parent matrix. The input layout is per-node
translation xyz, glTF quaternion xyzw, and scale xyz, with parent indices
referring to the original node list. It supports parents appearing after
children and multiple roots. The Rust implementation rejects invalid parents,
nonfinite transforms, and cycles before returning any matrices. It uses
iterative ancestor evaluation to handle deep hierarchies without Rust
recursion.

The existing API still returns a list of row-major 4×4 Python matrices and
raises `ValueError` for malformed skeletons. It imposes a 100,000-node
defensive limit. Skeleton parsing, glTF export and animation remain in Python.

## Native MOT2 pose sampling

The hybrid backend now exposes `arika_models.sample_motion_pose(motion, seconds)`
and `sample_motion_world_matrices(motion, skeleton_nodes, seconds)`.
The first operation samples all translation/rotation/scale tracks in **one**
Rust call; the second matches RFSM bone names (when assigned), preserves
unmatched skeleton transforms, and feeds the sampled local TRS data to the
batched world-matrix evaluator.

Translation/scale tracks use linear interpolation, quaternion tracks use
shortest-path spherical interpolation with normalized output, and times
outside the authored span clamp to the nearest key. Bad key ordering,
nonfinite values, or invalid quaternions are rejected instead of producing
an invalid pose. This is a reusable sampling API, **not yet a live
animation player in the editor**. glTF export still writes original
animation keys rather than baking sampled frames.

## Zero-rebuild animation scrubbing

The WebGPU scene renderer now retains vertex/index buffers, textures and
skinned vertex buffers when switching between the authored scene and its
read-only animation preview. The preview changes only local node TRS values:
the renderer recomputes world transforms and writes freshly skinned vertices
without recreating immutable GPU resources each time playback starts or stops.

Geometry is reused only when scene resource arrays are shared by identity
and node mesh/skin bindings and hierarchy links have not changed. Different
projects, changed geometry or altered material resources trigger the existing
full rebuild. The regression suite checks reuse and rebuild decisions without
requiring a physical GPU. Live playback still needs a visual smoke test.

## CPU skinning correctness checks

The WebGPU CPU skinning path validates each joint palette index and finite,
nonnegative weight before writing skinned vertices to the GPU. Per-vertex
weights are normalized (matching the static character baker), avoiding
geometry distortion when source weights do not sum exactly to one. The
joint transformation remains `inverse(mesh_world) * joint_world * inverse_bind`.
Tests include weighted two-bone translation, invalid palette indices,
zero/nonfinite/negative weights and the actual vertex-buffer upload bytes,
without requiring a graphics device.

```bat
python native/build.py
python -m unittest discover -s tests -p 'test_skinning.py' -v
```
