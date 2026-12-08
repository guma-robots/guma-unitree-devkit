<div align="center">
  <img src="https://www.lllrobots.com/assets/github-media/hero_banner_guma_unitree.png" alt="GUMA Unitree Toolkit — Open-Source Stack for Unitree Robots" width="100%">
  <h1>GUMA Unitree Toolkit (<code>guma-unitree-devkit</code>)</h1>
  <p><strong>The all-in-one open-source engineering stack for Unitree G1, G1+, H2-X, R1, Go2, As2-W &amp; B2-Ex robots — from Quest 3 whole-body teleoperation and 9-layer 3D semantic maps to motion retargeting, Sim2Real checks, and industrial quadruped patrol.</strong></p>
  <p>
    <span>🌎 <strong>English</strong></span> |
    <a href="README_zh.md">🇨🇳 简体中文</a>
  </p>
  <p>
    <a href="LICENSE"><img src="https://img.shields.io/badge/License-Apache_2.0-2563EB?style=flat-square" alt="Apache-2.0 License"></a>
    <a href="https://www.python.org/"><img src="https://img.shields.io/badge/Python-3.10+-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python 3.10+"></a>
    <img src="https://img.shields.io/badge/Unitree-G1%20%7C%20H2--X%20%7C%20R1%20%7C%20Go2%20%7C%20As2--W%20%7C%20B2--Ex-0F172A?style=flat-square" alt="Unitree Whole Robots">
    <a href="https://www.lllrobots.com/studio-demo/?lang=en&utm_source=github&utm_medium=readme&utm_campaign=guma-unitree-devkit"><img src="https://img.shields.io/badge/3D_Sandbox-Try_Free_Online-16A34A?style=flat-square" alt="Zero-Login 3D Sandbox"></a>
    <a href="https://www.lllrobots.com/en/opensource-hub.html?utm_source=github&utm_medium=readme&utm_campaign=guma-unitree-devkit"><img src="https://img.shields.io/badge/Docs-Open_Source_Hub-7C3AED?style=flat-square" alt="Open Source Hub"></a>
  </p>
  <p>
    <a href="#-live-robot-demos"><strong>Live Demos</strong></a> ·
    <a href="#-quickstart-30-seconds"><strong>Quickstart</strong></a> ·
    <a href="#-architecture"><strong>Architecture</strong></a> ·
    <a href="#-supported-unitree-robots"><strong>Supported Robots</strong></a> ·
    <a href="#-whats-included"><strong>Modules</strong></a> ·
    <a href="#-guma-commercial-studios"><strong>GUMA Studios</strong></a>
  </p>
</div>

## 🎬 Live Robot Demos

> Click any live GIF below to watch the full **1080p MP4** real-hardware / real-engine clip.

<table>
  <tr>
    <td align="center" width="50%">
      <a href="https://www.lllrobots.com/assets/github-media/vid_g1_stage_choreo_1080p.mp4"><img src="https://www.lllrobots.com/assets/github-media/gif_g1_stage_choreo.gif" width="100%" alt="Unitree G1 Multi-Robot Stage Choreography"></a><br>
      <strong>Unitree G1 Multi-Robot Stage Choreography</strong><br><sub>Synchronized multi-unit Unitree G1 stage performance (click for 1080p)</sub>
    </td>
    <td align="center" width="50%">
      <a href="https://www.lllrobots.com/assets/github-media/vid_g1_battle_1080p.mp4"><img src="https://www.lllrobots.com/assets/github-media/gif_g1_battle.gif" width="100%" alt="Unitree G1-Boxing Live Ring Battle"></a><br>
      <strong>Unitree G1-Boxing Live Ring Battle</strong><br><sub>Dual Unitree G1 whole-body dynamic combat &amp; balance (click for 1080p)</sub>
    </td>
  </tr>
  <tr>
    <td align="center" width="50%">
      <a href="https://www.lllrobots.com/assets/github-media/vid_g1_box_carrying_1080p.mp4"><img src="https://www.lllrobots.com/assets/github-media/gif_g1_box_carrying.gif" width="100%" alt="Unitree G1 Autonomous Box Carrying"></a><br>
      <strong>Unitree G1 Autonomous Box Carrying</strong><br><sub>Bimanual loco-manipulation &amp; showroom transport workflow (click for 1080p)</sub>
    </td>
    <td align="center" width="50%">
      <a href="https://www.lllrobots.com/assets/github-media/vid_g1_teleop_sonic_1080p.mp4"><img src="https://www.lllrobots.com/assets/github-media/gif_g1_teleop_sonic.gif" width="100%" alt="Unitree G1 Quest 3 + SONIC Teleoperation"></a><br>
      <strong>Quest 3 + SONIC Whole-Body Teleop</strong><br><sub>30–120 Hz UDP bridge with URDF joint clamping &amp; E-stop watchdog (click for 1080p)</sub>
    </td>
  </tr>
  <tr>
    <td align="center" width="50%">
      <a href="https://www.lllrobots.com/assets/github-media/vid_semantic_map_studio_1080p.mp4"><img src="https://www.lllrobots.com/assets/github-media/gif_semantic_map_studio.gif" width="100%" alt="GUMA Robots Studio 9-Layer Semantic Map"></a><br>
      <strong>9-Layer 3D Semantic SLAM Map</strong><br><sub>Waypoints, geofences &amp; multi-zone indoor navigation (click for 1080p)</sub>
    </td>
    <td align="center" width="50%">
      <a href="https://www.lllrobots.com/assets/github-media/vid_motion_studio_retarget_1080p.mp4"><img src="https://www.lllrobots.com/assets/github-media/gif_motion_studio_retarget.gif" width="100%" alt="GUMA Motion Studio Physics Retargeting"></a><br>
      <strong>Physics-Screened Motion Retargeting</strong><br><sub>Video-to-Unitree G1 whole-body motion retargeting &amp; clustering (click for 1080p)</sub>
    </td>
  </tr>
  <tr>
    <td align="center" width="50%">
      <a href="https://www.lllrobots.com/assets/github-media/vid_as2w_oilfield_mission_1080p.mp4"><img src="https://www.lllrobots.com/assets/github-media/gif_as2w_oilfield_mission.gif" width="100%" alt="Unitree As2-W Oilfield Inspection Digital Twin"></a><br>
      <strong>Unitree As2-W Oilfield Patrol Digital Twin</strong><br><sub>Autonomous hazard-zone routing &amp; inspection mission workflows (click for 1080p)</sub>
    </td>
    <td align="center" width="50%">
      <a href="https://www.lllrobots.com/assets/github-media/vid_g1_sim2real_robustness_1080p.mp4"><img src="https://www.lllrobots.com/assets/github-media/gif_g1_sim2real_robustness.gif" width="100%" alt="Unitree G1 Sim2Real Push Recovery"></a><br>
      <strong>Unitree G1 Push-Recovery &amp; Sim2Real</strong><br><sub>Isaac Lab / MuJoCo / CycloneDDS alignment &amp; disturbance recovery (click for 1080p)</sub>
    </td>
  </tr>
</table>

## ⚡ Quickstart (30 Seconds)

Lightweight Python `3.10+` toolkit that runs out of the box with no third-party runtime packages required:

```bash
pip install --no-deps git+https://github.com/guma-robots/guma-unitree-devkit.git
guma catalog                                             # Explore all modules & supported Unitree robots
guma sim2real examples/sample_sim2real_bundle.json       # Run Isaac Lab / MuJoCo / SDK2 alignment check
```

<p align="center"><img src="https://www.lllrobots.com/assets/github-media/quickstart_terminal_preview.png" width="92%" alt="GUMA Unitree Toolkit CLI Quickstart Preview"></p>

## 🏗️ Architecture

<p align="center"><img src="https://www.lllrobots.com/assets/github-media/arch_guma_unitree_stack.png" width="100%" alt="GUMA Unitree Full-Stack Architecture"></p>

## 🤖 Supported Unitree Robots

<p align="center"><img src="https://www.lllrobots.com/assets/github-media/hardware_support_matrix.png" width="100%" alt="Supported Unitree Whole-Robot Matrix"></p>

## 🧩 What's Included

The `guma` CLI unifies our **3 Core Pillars** and **6 Companion Modules** into one star-concentrated entry point:

### Core Pillars

| Pillar Repository | CLI Entry | Focus |
| --- | --- | --- |
| [**`unitree-sonic-quest3-teleop`**](https://github.com/guma-robots/unitree-sonic-quest3-teleop) (`MIT`) | `guma teleop` / `sonic-quest3-teleop` | Local `127.0.0.1` UDP loopback teleop bridge (`30–120 Hz`), URDF per-joint `0.90x` soft clamping &amp; E-stop watchdog for Unitree G1 / H2-X |
| [**`unitree-layered-semantic-map`**](https://github.com/guma-robots/unitree-layered-semantic-map) (`Apache-2.0`) | `guma map` | 9-layer 3D semantic maps, obstacle geofences &amp; autonomous navigation waypoints for Unitree G1, Go2, As2-W &amp; B2 fleets |
| [**`unitree-quadruped-inspection-mission`**](https://github.com/guma-robots/unitree-quadruped-inspection-mission) (`Apache-2.0`) | `guma mission` | Autonomous patrol mission planner, 3D hazard zones &amp; thermal/gas workflows for Unitree B2, B2-Ex, As2-W &amp; Go2-W |

### Integrated Companion Modules

| Module | CLI Command | Focus |
| --- | --- | --- |
| [**`unitree-box-carrying-bench`**](https://github.com/guma-robots/unitree-box-carrying-bench) (`Apache-2.0`) | `guma bench` | Humanoid loco-manipulation &amp; 7-state box-carrying benchmark for Unitree G1 / H2-X |
| [**`humanoid-motion-retarget-cluster`**](https://github.com/guma-robots/humanoid-motion-retarget-cluster) (`Apache-2.0`) | `guma retarget` | Motion retargeting, joint-limit QA &amp; choreography clustering for Unitree G1 / H2-X |
| [**`unitree-embodied-brain-v1`**](https://github.com/guma-robots/unitree-embodied-brain-v1) (`AGPL-3.0`) | `guma brain-v1` | Open robot skill registry &amp; LLM/VLM tool-calling schema with safe execution defaults |
| [**`unitree-sim2real-preflight-bench`**](https://github.com/guma-robots/unitree-sim2real-preflight-bench) (`Apache-2.0`) | `guma sim2real` | Isaac Lab 3.0, MuJoCo &amp; CycloneDDS joint-mapping, PD gain &amp; quaternion alignment |
| [**`unitree-app-bridge-sdk`**](https://github.com/guma-robots/unitree-app-bridge-sdk) (`Apache-2.0`) | `guma doctor` | Host ROS 2 / CycloneDDS `0.10.2` diagnostics &amp; App/DDS bridge utilities |
| [**`dexhand-can-protocol-tools`**](https://github.com/guma-robots/dexhand-can-protocol-tools) (`MIT`) | `guma can` | Classic CAN 2.0A/2.0B frame encoding, CRC-8 verification &amp; SocketCAN log replay |

## 🚀 GUMA Commercial Studios (Turnkey Hardware + Software)

<p align="center"><img src="https://www.lllrobots.com/assets/github-media/studio_ui_showcase.png" width="100%" alt="GUMA Robots Studio and GUMA Motion Studio UI"></p>

| Layer | Open-Source Toolkit (`Apache-2.0`, This Repo) | Optional Commercial `GUMA Robots Studio` &amp; `GUMA Motion Studio` |
| --- | --- | --- |
| **Engineering CLI &amp; Core Modules** | Included: unified `guma` CLI, 10 offline workflow commands, URDF/DDS/Sim2Real checks &amp; sample configs | Commercial fleet orchestration, multi-session 3D map alignment, geofencing &amp; remote engineering support |
| **Performance &amp; Complete-Robot Supply** | Open simulation &amp; developer diagnostics (no live motor writes) | **GUMA Motion Studio** 7-mode Unitree G1 choreography console + complete Unitree G1 / H2-X / R1 / Go2 / As2-W / B2-Ex supply |

- **Zero-Login 3D Virtual Sandbox**: [Launch GUMA Robots Studio 3D Sandbox](https://www.lllrobots.com/studio-demo/?lang=en&utm_source=github&utm_medium=readme&utm_campaign=guma-unitree-devkit)
- **Shanghai Experience Center**: [Book an On-Site Visit or Live Video Demo](https://www.lllrobots.com/en/shanghai-showroom.html?utm_source=github&utm_medium=readme&utm_campaign=guma-unitree-devkit) — 1F, Bldg 3, Zone B, Lane 188 Yizhou Rd, Shanghai
- **Complete Unitree Robot Quotes (EXW / FOB / DDP)**: [Request a Written Quote Within 1 Business Day](https://www.lllrobots.com/en/contact.html?source=g1-edu&utm_source=github&utm_medium=readme&utm_campaign=guma-unitree-devkit#rfq-form)
- **Overseas WhatsApp Business**: [+86 199 0379 9558](https://wa.me/8619903799558?text=Hi%20GUMA%20Robots%2C%20I%20found%20guma-unitree-devkit%20on%20GitHub%20and%20would%20like%20a%20Unitree%20quote.) · **Hotline**: `+86 400-160-6010`

## ⚠️ Hardware Safety Note

- All `guma` CLI commands run locally without connecting to physical motors.
- Bundled numeric limits are conservative synthetic defaults; verify official Unitree SKU datasheets, EDU SDK2 tier eligibility (note: consumer `AIR/PRO` tiers do not support SDK2 secondary development), hazardous-zone permits (e.g., `Unitree B2-Ex`), `unitree_mujoco` simulation, a wired hardware E-stop, and a load-rated overhead gantry before field operation.
- Multi-robot stage choreography is scoped to safety-gated **Unitree G1**; **Unitree H2 / H2-X** is scoped to bipedal research and static exhibition.

<details>
<summary><strong>🛠️ Development, Full CLI Reference &amp; Testing</strong></summary>

```bash
# Run all bundled CLI workflows locally
guma doctor --dds-xml examples/sample_cyclonedds.xml --strict
guma map examples/sample_semantic_map.json --strict
guma teleop examples/sample_teleop_frame.json --strict
guma retarget examples/sample_motion_descriptor.json --strict
guma bench examples/sample_box_episode.json --strict
guma can examples/sample_candump.log --strict
guma brain-v1 examples/sample_brain_plan.json --strict
guma mission examples/sample_quadruped_mission.json --strict
guma sim2real examples/sample_sim2real_bundle.json --strict

# Run the offline unit test suite (Python 3.10+ stdlib only)
python3 -IB -m unittest discover -s tests -v
```

See [`SECURITY.md`](SECURITY.md), [`LICENSE`](LICENSE), [`NOTICE`](NOTICE), and [`COMMERCIAL_LICENSE.md`](COMMERCIAL_LICENSE.md) for security boundaries and licensing details.

</details>
