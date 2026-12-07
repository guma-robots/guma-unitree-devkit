# GUMA Unitree Devkit (`guma-unitree-devkit`)

**`guma-unitree-devkit`** is a zero-runtime-dependency, pure-Python 3.10+ stdlib unified CLI (`guma`) exposing **8 offline subcommands** (`catalog`, `doctor`, `map`, `teleop`, `retarget`, `bench`, `can`, `brain-v1`) verified by **47 offline unit tests** across the **GUMA Robots** open-source engineering suite (`github.com/guma-robots`) for complete Unitree platforms (G1, G1 EDU, G1+, H2 / H2-X, R1, Go2 EDU, As2 EDU, and B2). Every subcommand runs strictly offline on local regular files (capped at `2 MiB`, rejecting symlinks, UNC/device paths, duplicate JSON keys, nonstandard `NaN`/`Infinity`, and XML `<!DOCTYPE`/`<!ENTITY>`) with zero network calls and zero actuator writes.

## 1. Per-Command Support Matrix (`8` Subcommands)

| Command | Sibling Repository & License | Supported Profiles / Scope | Offline Verification Coverage |
| --- | --- | --- | --- |
| `guma catalog` | [`guma-robots`](https://github.com/guma-robots) (`Apache-2.0` / `MIT` / `AGPL-3.0`) | All listed complete Unitree platforms | Filter catalog by `--robot` or `--license` and detect sibling checkouts (`--workspace`) |
| `guma doctor` | Host SDK2 / ROS 2 / CycloneDDS `0.10.2` | Generic ROS 2 host | Python >= 3.10, ASCII `ROS_DOMAIN_ID` (`0..101`), `rmw_cyclonedds_cpp`, CycloneDDS `0.10.2` XML & lease syntax |
| `guma map` | [`unitree-layered-semantic-map`](https://github.com/guma-robots/unitree-layered-semantic-map) (`Apache-2.0`) | 2D floor plans (G1 / Go2 / As2 / B2) | `L1`–`L9` containers, bounded finite coords, simple polygon rings, boundary intersection & full containment |
| `guma teleop` | [`unitree-sonic-quest3-teleop`](https://github.com/guma-robots/unitree-sonic-quest3-teleop) (`MIT`) | Single 6-DoF VR snapshot | Unit quaternion, strict Boolean `dead_man` / `estop`, overflow-safe scaled velocity caps (`--safety-scale`) |
| `guma retarget` | [`humanoid-motion-retarget-cluster`](https://github.com/guma-robots/humanoid-motion-retarget-cluster) (`Apache-2.0`) | `g1_edu` (29-DoF), `h2_x` (31-DoF) | Synthetic QA default caps for FPS, DoF, peak joint velocity/torque, and torso tilt |
| `guma bench` | [`unitree-box-carrying-bench`](https://github.com/guma-robots/unitree-box-carrying-bench) (`Apache-2.0`) | `g1_edu`, `h2_x` replay traces | 7-state FSM transitions, terminal `place`/`safe_abort` check (`--allow-partial`), synthetic QA payload/reach |
| `guma can` | [`dexhand-can-protocol-tools`](https://github.com/guma-robots/dexhand-can-protocol-tools) (`MIT`) | Classic CAN 2.0 (`0x200`–`0x2FF`) | Strict 11/29-bit ID widths, per-stream heartbeat cadence (`>=2` frames), SMBus CRC-8 (`0x07`), FD/RTR rejection |
| `guma brain-v1` | [`unitree-embodied-brain-v1`](https://github.com/guma-robots/unitree-embodied-brain-v1) (`AGPL-3.0`) | Single-robot skill plans | Strict param schemas, stale-heartbeat E-stop latching, default `read_only`, plan-level motion suppression |

## 2. Architecture & Clean-Room Safety Diagrams

![guma-unitree-devkit Unified CLI Architecture](docs/arch_pipeline.svg)

![Fail-Closed Pre-Flight Safety Boundary](docs/safety_gate_flow.svg)

![Open-Source Devkit vs Optional Commercial Software](docs/opencore_scope.svg)

## 3. Quickstart (Runtime vs. Optional Packaging)

- **Runtime requirement**: **Python 3.10+ standard library only** (zero third-party runtime packages).
- **Optional editable install**: `pip install -e . --no-build-isolation` uses `setuptools>=68` as declared in `pyproject.toml`.

```bash
# 1. Inspect the GUMA Robots open-source catalog
PYTHONPATH=src python3 -m guma_devkit catalog

# 2. Run all 7 offline validators against bundled synthetic examples (--strict CI mode)
PYTHONPATH=src python3 -m guma_devkit doctor --dds-xml examples/sample_cyclonedds.xml --strict
PYTHONPATH=src python3 -m guma_devkit map examples/sample_semantic_map.json --strict
PYTHONPATH=src python3 -m guma_devkit teleop examples/sample_teleop_frame.json --strict
PYTHONPATH=src python3 -m guma_devkit retarget examples/sample_motion_descriptor.json --strict
PYTHONPATH=src python3 -m guma_devkit bench examples/sample_box_episode.json --strict
PYTHONPATH=src python3 -m guma_devkit can examples/sample_candump.log --strict
PYTHONPATH=src python3 -m guma_devkit brain-v1 examples/sample_brain_plan.json --strict

# 3. Execute the offline unit test suite (zero bytecode written)
python3 -IB -m unittest discover -s tests -v
```

### Structured Exit Codes

- `0`: All checks passed (or non-strict report mode completed without input errors).
- `1`: Semantic, schema, or safety check failed under `--strict`.
- `2`: Fail-closed argument or input error (invalid CLI flag, `NaN`/negative threshold, missing file, symlink/UNC path, >2 MiB file, binary NUL byte, duplicate JSON key, or malformed JSON), emitted as structured JSON (`allow_nan=False`).

## 4. Open-Source Suite vs. Optional Commercial Software (`GUMA Robots`)

- **Open-Source (`Apache-2.0`, this repository)**: Offline CLI validators, JSON/XML/candump diagnostics, and synthetic QA fixtures under [`LICENSE`](LICENSE) and [`NOTICE`](NOTICE). Sibling repositories are governed by their own checked-in `LICENSE` files (`MIT`, `Apache-2.0`, or `GNU AGPL-3.0`).
- **Optional Commercial Software**: **GUMA Robots Studio** (commercial fleet mapping, electronic geofencing, and showroom navigation console) and **GUMA Motion Studio** (commercial 7-mode choreography console with simulation-screened motion workflows; physical floor rehearsal required before live stage events). See [`COMMERCIAL_LICENSE.md`](COMMERCIAL_LICENSE.md).

## 5. Live 3D Sandbox, Experience Center & Commercial Desk

- **Open-Source Ecosystem Hub**: <https://www.lllrobots.com/en/opensource-hub.html?utm_source=github&utm_medium=readme&utm_campaign=guma-unitree-devkit>

- **Zero-Login 3D Virtual Sandbox**: [Launch GUMA Robots Studio 3D Sandbox](https://www.lllrobots.com/studio-demo/?lang=en&utm_source=github&utm_medium=readme&utm_campaign=guma-unitree-devkit)

- **Shanghai Experience Center**: [Book an On-Site Visit or Video Walkthrough](https://www.lllrobots.com/en/shanghai-showroom.html?utm_source=github&utm_medium=readme&utm_campaign=guma-unitree-devkit) — 1F, Bldg 3, Zone B, Lane 188 Yizhou Rd, Shanghai

- **Request a Written Unitree Complete-Robot Quote (EXW / FOB / DDP)**: <https://www.lllrobots.com/en/contact.html?source=g1-edu&utm_source=github&utm_medium=readme&utm_campaign=guma-unitree-devkit#rfq-form>

- **Overseas WhatsApp Business**: [+86 199 0379 9558](https://wa.me/8619903799558?text=Hi%20GUMA%20Robots%2C%20I%20found%20guma-unitree-devkit%20on%20GitHub%20and%20would%20like%20a%20Unitree%20quote.) · **Hotline**: `+86 400-160-6010`

## 6. Honest Engineering & Physical Safety Boundaries

Numeric profile limits in `retarget` and `bench` are **synthetic offline QA defaults**, not vendor-certified hardware ratings, and `teleop` validates a single serialized snapshot rather than a live runtime stream. Physical robot deployment remains `PENDING` until validated against model-specific Unitree SKU sheets, `unitree_mujoco` dry-runs, a wired hardware emergency stop, and a load-rated overhead gantry for bipedal humanoids. Unitree H2 / H2-X (25p9) remains scoped to bipedal research and static display rather than commercial stage dancing.
