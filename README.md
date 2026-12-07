# GUMA Unitree Devkit (`guma-unitree-devkit`)

**`guma-unitree-devkit` (`v1.2.0`)** is a zero-runtime-dependency, pure-Python 3.10+ stdlib unified CLI (`guma`) exposing **10 offline subcommands** (`catalog`, `doctor`, `map`, `teleop`, `retarget`, `bench`, `can`, `brain-v1`, `mission`, `sim2real`) verified by **60 offline unit tests** across all **10 flagship code repositories** (`11` public repos including `.github`) under the **GUMA Robots** open-source engineering suite (`github.com/guma-robots`) for complete Unitree platforms (G1, G1 EDU, G1+, H2 / H2-X, R1, Go2 EDU, Go2-W, As2 EDU, As2-W, B2, and B2-Ex). Every subcommand runs strictly offline on local regular files (capped at `2 MiB`, rejecting symlinks, UNC/device paths, duplicate JSON keys, lone UTF-16 surrogates, nonstandard `NaN`/`Infinity`, and XML `<!DOCTYPE`/`<!ENTITY>`) with zero application network calls and zero actuator writes.

## 1. Per-Command Support Matrix (`10` Subcommands)

| Command | Sibling Repository & License | Supported Profiles / Scope | Offline Verification Coverage |
| --- | --- | --- | --- |
| `guma catalog` | [`guma-robots`](https://github.com/guma-robots) (`10` code repos · `Apache-2.0` / `MIT` / `AGPL-3.0`) | All listed complete Unitree platforms (humanoid + quadruped) | Filter all 10 code repos (incl. `unitree-app-bridge-sdk`, `unitree-quadruped-inspection-mission`, `unitree-sim2real-preflight-bench`) & detect local checkouts (`--workspace`) |
| `guma doctor` | Host SDK2 / ROS 2 / CycloneDDS `0.10.2` | Generic ROS 2 host | Python >= 3.10, ASCII `ROS_DOMAIN_ID` (`0..101`), `rmw_cyclonedds_cpp`, strict CycloneDDS `0.10.2` subset XML & lease syntax |
| `guma map` | [`unitree-layered-semantic-map`](https://github.com/guma-robots/unitree-layered-semantic-map) (`Apache-2.0`) | 2D floor plans (G1 / Go2 / As2 / B2) | `L1`–`L9` containers, exact `Decimal -> Fraction` coords, simple polygon rings, boundary intersection & full containment |
| `guma teleop` | [`unitree-sonic-quest3-teleop`](https://github.com/guma-robots/unitree-sonic-quest3-teleop) (`MIT`) | Single 6-DoF VR snapshot | Unit quaternion, strict Boolean `dead_man` / `estop`, overflow-safe scaled velocity caps (`--safety-scale`) |
| `guma retarget` | [`humanoid-motion-retarget-cluster`](https://github.com/guma-robots/humanoid-motion-retarget-cluster) (`Apache-2.0`) | `g1_edu` (29-DoF), `h2_x` (31-DoF) | Synthetic QA default caps for FPS, DoF, peak joint velocity/torque, and torso tilt |
| `guma bench` | [`unitree-box-carrying-bench`](https://github.com/guma-robots/unitree-box-carrying-bench) (`Apache-2.0`) | `g1_edu`, `h2_x` replay traces | 7-state FSM transitions, terminal `place`/`safe_abort` check (`--allow-partial`), synthetic QA payload/reach |
| `guma can` | [`dexhand-can-protocol-tools`](https://github.com/guma-robots/dexhand-can-protocol-tools) (`MIT`) | Classic CAN 2.0 (`0x200`–`0x2FF`) | Strict 11/29-bit ID widths, per-stream heartbeat (`>=2` frames), SMBus CRC-8 (`0x07`), ISO 11898-1 FD/RTR validation |
| `guma brain-v1` | [`unitree-embodied-brain-v1`](https://github.com/guma-robots/unitree-embodied-brain-v1) (`AGPL-3.0`) | Single-robot skill plans | Strict param schemas, stale-heartbeat E-stop latching, default `read_only`, plan-level motion suppression |
| `guma mission` | [`unitree-quadruped-inspection-mission`](https://github.com/guma-robots/unitree-quadruped-inspection-mission) (`Apache-2.0`) | `b2`, `b2_ex`, `as2_w`, `go2_w` missions | Zone-1 Ex & heavy-duty fire gates, exact rational `<=0.05 m` dock loop closure (`--allow-open-loop`), exact hazard polygon checks, `estop_tested` guard |
| `guma sim2real` | [`unitree-sim2real-preflight-bench`](https://github.com/guma-robots/unitree-sim2real-preflight-bench) (`Apache-2.0`) | `g1_29dof`, `h2_x_31dof`, `go2_12dof`, `b2_12dof` | Exact rational `0.90x` PD `kp`/`kd`/torque caps, exact `low_level_hz % policy_hz == 0` decimation, undamped guard, `wxyz`/`xyzw` remap & gantry checklist |

## 2. Architecture & Clean-Room Safety Diagrams

![guma-unitree-devkit Unified CLI Architecture](docs/arch_pipeline.svg)

![Fail-Closed Pre-Flight Safety Boundary](docs/safety_gate_flow.svg)

![Open-Source Devkit vs Optional Commercial Software](docs/opencore_scope.svg)

## 3. Quickstart & One-Line Install (`pip` / Pure Stdlib)

- **Runtime requirement**: **Python 3.10+ standard library only** (`dependencies = []`, zero third-party runtime packages).
- **One-line install into a virtualenv**:

```bash
# Install directly from GitHub (zero third-party runtime dependencies)
pip install --no-deps git+https://github.com/guma-robots/guma-unitree-devkit.git
# Or from a local clone (using `--no-build-isolation` requires `setuptools>=68` in the active env):
pip install --no-deps --no-build-isolation .

# Verify the installed `guma` console entrypoint
guma --version
guma --help
guma catalog
```

```bash
# Run all 9 offline validators against bundled synthetic examples (--strict CI mode)
guma doctor --dds-xml examples/sample_cyclonedds.xml --strict
guma map examples/sample_semantic_map.json --strict
guma teleop examples/sample_teleop_frame.json --strict
guma retarget examples/sample_motion_descriptor.json --strict
guma bench examples/sample_box_episode.json --strict
guma can examples/sample_candump.log --strict
guma brain-v1 examples/sample_brain_plan.json --strict
guma mission examples/sample_quadruped_mission.json --strict
guma sim2real examples/sample_sim2real_bundle.json --strict

# Execute the offline unit test suite without installing (zero bytecode written)
python3 -IB -m unittest discover -s tests -v
```

### Structured Exit Codes

- `0`: All checks passed (or non-strict report mode completed without input errors).
- `1`: Semantic, schema, or safety check failed under `--strict`.
- `2`: Fail-closed argument or input error (invalid CLI flag, `NaN`/negative threshold, missing file, symlink/UNC/device path, >2 MiB file, binary NUL byte, duplicate JSON key, lone surrogate, or malformed JSON), emitted as structured JSON (`ensure_ascii=True, allow_nan=False`).

## 4. Open-Source Suite vs. Optional Commercial Software (`GUMA Robots`)

- **Open-Source (`Apache-2.0`, this repository)**: Offline CLI validators, JSON/XML/candump/mission/Sim2Real diagnostics, and synthetic QA fixtures under [`LICENSE`](LICENSE) and [`NOTICE`](NOTICE). Sibling repositories are governed by their own checked-in `LICENSE` files (`MIT`, `Apache-2.0`, or `GNU AGPL-3.0`).
- **Optional Commercial Software**: **GUMA Robots Studio** (commercial fleet mapping, electronic geofencing, and showroom navigation console) and **GUMA Motion Studio** (commercial 7-mode choreography console with simulation-screened motion workflows; physical floor rehearsal required before live stage events). See [`COMMERCIAL_LICENSE.md`](COMMERCIAL_LICENSE.md).

## 5. Live 3D Sandbox, Experience Center & Commercial Desk

- **Open-Source Ecosystem Hub**: <https://www.lllrobots.com/en/opensource-hub.html?utm_source=github&utm_medium=readme&utm_campaign=guma-unitree-devkit>

- **Zero-Login 3D Virtual Sandbox**: [Launch GUMA Robots Studio 3D Sandbox](https://www.lllrobots.com/studio-demo/?lang=en&utm_source=github&utm_medium=readme&utm_campaign=guma-unitree-devkit)

- **Shanghai Experience Center**: [Book an On-Site Visit or Video Walkthrough](https://www.lllrobots.com/en/shanghai-showroom.html?utm_source=github&utm_medium=readme&utm_campaign=guma-unitree-devkit) — 1F, Bldg 3, Zone B, Lane 188 Yizhou Rd, Shanghai

- **Request a Written Unitree Complete-Robot Quote (EXW / FOB / DDP)**: <https://www.lllrobots.com/en/contact.html?source=g1-edu&utm_source=github&utm_medium=readme&utm_campaign=guma-unitree-devkit#rfq-form>

- **Overseas WhatsApp Business**: [+86 199 0379 9558](https://wa.me/8619903799558?text=Hi%20GUMA%20Robots%2C%20I%20found%20guma-unitree-devkit%20on%20GitHub%20and%20would%20like%20a%20Unitree%20quote.) · **Hotline**: `+86 400-160-6010`

## 6. Honest Engineering & Physical Safety Boundaries

Numeric profile limits in `retarget`, `bench`, `mission`, and `sim2real` are **synthetic offline QA defaults**, not vendor-certified hardware ratings, and `teleop` validates a single serialized snapshot rather than a live runtime stream. Physical robot deployment remains `PENDING` until validated against model-specific Unitree SKU sheets, hazardous-zone Ex certifications (such as `Unitree B2-Ex` site permits), `unitree_mujoco` dry-runs, a wired hardware emergency stop, and a load-rated overhead gantry for bipedal humanoids. Unitree H2 / H2-X remains scoped to bipedal research and static display rather than commercial stage dancing.
