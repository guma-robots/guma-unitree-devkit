<!-- LIVE_DEMO_LINE1:START -->
> **1-Unit Demo to 100+ Fleet (Browser, No Login)**: [**Quote & Export Calculator (EU / UAE / SEA / AU / JP / KR) ->**](https://goomrobot.com/en/wholesale-quote.html?utm_source=github&utm_medium=readme_line1_demo&utm_campaign=guma-unitree-devkit) | [**Robots Studio 3D Sandbox ->**](https://www.lllrobots.com/studio-demo/?utm_source=github&utm_medium=readme_line1_demo&utm_campaign=guma-unitree-devkit) | [**48-Pt Used Valuation (`robsbao.com`) ->**](https://robsbao.com/en/guides/used-unitree-g1-go2-b2-valuation.html?utm_source=github&utm_medium=readme_line1_demo&utm_campaign=guma-unitree-devkit) | [**2026 Spec & Lead-Time Sheet ->**](https://www.lllrobots.com/docs/unitree-2026-price-leadtime-sheet.html?utm_source=github&utm_medium=readme_line1_demo&utm_campaign=guma-unitree-devkit) | [**3D Motion Studio Demo ->**](https://www.lllrobots.com/motion-demo/?utm_source=github&utm_medium=readme_line1_demo&utm_campaign=guma-unitree-devkit)
> **High-Frequency SDK2 / ROS 2 / BMS Troubleshooting**: [CycloneDDS Silent `/lowstate` & UDP Drops](https://github.com/guma-robots/guma-unitree-devkit/blob/main/docs/troubleshooting/cyclonedds-no-lowstate-and-udp-drops.md) | [Go2 AIR/PRO SDK2 Lockout & IP67 vs B2-Ex](https://github.com/guma-robots/guma-unitree-devkit/blob/main/docs/troubleshooting/go2-air-pro-vs-edu-sdk2-lowcmd-locked.md) | [G1/R1 Sim2Real Torque Fault & 35 mV BMS Check](https://github.com/guma-robots/guma-unitree-devkit/blob/main/docs/troubleshooting/g1-r1-sim2real-torque-fault-and-bms-sag.md)
<!-- LIVE_DEMO_LINE1:END -->

<!-- JIFUBAO_TOP_DESK:START -->
> **Engineer & Buyer Direct Desk**: WhatsApp [**`+86 199 0379 9558`**](https://wa.me/8619903799558?text=Hi%20GUMA%2C%20I%27d%20like%20a%202026%20Unitree%20EXW%2FDDP%20or%2048-pt%20used%20quote.) | [**3-Field Quote & Email Desk**](https://www.lllrobots.com/en/contact.html?utm_source=github&utm_medium=readme_top&utm_campaign=guma-unitree-devkit) | CN `400-160-6010` / Pre-Owned `400-110-1606`
> **New Unitree Export & Custom Dev**: [**goomrobot.com Wholesale Quote (EXW-DDP)**](https://goomrobot.com/en/wholesale-quote.html?utm_source=github&utm_medium=readme_top&utm_campaign=guma-unitree-devkit) | [**Robots Studio & Nav2 Dev**](https://www.lllrobots.com/studio.html?utm_source=github&utm_medium=readme_top&utm_campaign=guma-unitree-devkit) | [**Shanghai Showroom**](https://www.lllrobots.com/en/shanghai-showroom.html?utm_source=github&utm_medium=readme_top&utm_campaign=guma-unitree-devkit)
> **48-Pt Checked Pre-Owned Unitree**: [**JiFuBao (`robsbao.com`) 48-Pt Video Inspection**](https://robsbao.com/en/guides/48-point-video-inspection.html?utm_source=github&utm_medium=readme_top&utm_campaign=guma-unitree-devkit) | [**Used Valuation Guide**](https://robsbao.com/en/guides/used-unitree-g1-go2-b2-valuation.html?utm_source=github&utm_medium=readme_top&utm_campaign=guma-unitree-devkit)
> **Hardware Boundaries**: Stage choreography runs on **G1 / R1** only (`H1-2 / H2 / H2-X` are research & static display only); standard `B2 / B2-W / Go2-W` are `IP67` weatherproof only (`!= B2-Ex`, Zone 1/2 needs certified `B2-Ex`); `Go2 AIR / PRO` lack low-level `unitree_sdk2` (use `Go2 EDU`).

| Quick Spec | Verified Scope |
|---|---|
| **Stack** | ROS 2 Humble/Jazzy, CycloneDDS, unitree_sdk2, Python 3.10+ |
| **Local Check** | `python3 -m unittest discover -s tests` |
<!-- JIFUBAO_TOP_DESK:END -->

<!-- HERO_VISUAL_30S:START -->
<div align="center">
  <table>
    <tr>
      <td width="33%" align="center"><img src="https://www.lllrobots.com/assets/media/poster_motion_real_showcase.webp" alt="Unitree G1 and R1 multi-robot stage choreography"><br><sub><strong>G1 &amp; R1 Fleet Motion</strong> (<a href="https://www.lllrobots.com/motion-demo/?utm_source=github&utm_medium=readme_hero&utm_campaign=guma-unitree-devkit">Motion Studio Demo</a>)</sub></td>
      <td width="33%" align="center"><img src="https://www.lllrobots.com/assets/media/studio_feat_01_auto_explore.webp" alt="Robots Studio spatial exploration and ROS 2 Nav2 mapping"><br><sub><strong>ROS 2 Nav2 Spatial Mapping</strong> (<a href="https://www.lllrobots.com/studio-demo/?utm_source=github&utm_medium=readme_hero&utm_campaign=guma-unitree-devkit">Robots Studio Demo</a>)</sub></td>
      <td width="33%" align="center"><img src="https://robsbao.com/api/v1/assets/real-shots/g1-edu-hz-head.webp" alt="Unitree G1 EDU 48-point pre-owned bench inspection"><br><sub><strong>G1 EDU 48-Pt Inspection</strong> (<a href="https://robsbao.com/en/guides/48-point-video-inspection.html?utm_source=github&utm_medium=readme_hero&utm_campaign=guma-unitree-devkit">JiFuBao Catalog</a>)</sub></td>
    </tr>
  </table>
  <p><strong>30-Second Tryout:</strong> <code>git clone https://github.com/guma-robots/guma-unitree-devkit.git &amp;&amp; cd guma-unitree-devkit &amp;&amp; python3 -m unittest discover -s tests</code> &nbsp;|&nbsp; <a href="https://www.lllrobots.com/daq-demo/?utm_source=github&utm_medium=readme_hero&utm_campaign=guma-unitree-devkit"><strong>Open DAQ Center (No Login)</strong></a> &nbsp;|&nbsp; <a href="https://www.lllrobots.com/en/contact.html?utm_source=github&utm_medium=readme_hero&utm_campaign=guma-unitree-devkit"><strong>Custom Fleet / Demo Quote</strong></a></p>
</div>
<!-- HERO_VISUAL_30S:END -->

<!-- R85_DECISION_AND_TROUBLESHOOTING:START -->
## 1-Unit Demo vs. Fleet vs. 48-Pt Used (Quick Hardware Check)

| Path | Best Fit | Hardware & SDK Notes | Direct Link |
|---|---|---|---|
| **1-Unit Lab / Demo** | Single Go2 EDU, G1 EDU, R1, R1-7a, As2, or B2 unit shipped direct from China (EXW / FOB / DDP to EU, UAE, Saudi Arabia, Singapore, Malaysia, Australia, Japan, South Korea, Latin America) | `Go2 AIR / PRO` lock out low-level `unitree_sdk2`; order `Go2 EDU / As2 / B2 / G1 EDU` for custom ROS 2 or RL policies | [Quote & Export Calculator](https://goomrobot.com/en/wholesale-quote.html?utm_source=github&utm_medium=readme_r85_matrix&utm_campaign=guma-unitree-devkit) |
| **Multi-Unit Fleet (3–100+)** | Commercial shows (`G1 / R1` choreography only; `H1-2 / H2 / H2-X` are research & static display only), campus labs, or industrial inspection fleets | Standard `B2 / B2-W / Go2-W` carry `IP67` weather sealing only (`!= B2-Ex`); Zone 1/2 explosive sites need certified `B2-Ex` | [Fleet Quote Desk](https://goomrobot.com/en/wholesale-quote.html?utm_source=github&utm_medium=readme_r85_matrix&utm_campaign=guma-unitree-devkit) · [Robots Studio 3D](https://www.lllrobots.com/studio-demo/?utm_source=github&utm_medium=readme_r85_matrix&utm_campaign=guma-unitree-devkit) |
| **48-Pt Checked Used** | Lower upfront capex for university labs, SLAM tests, or backup units with serial-matched bench video before shipping | Every JiFuBao (`robsbao.com`) unit logs 3-minute load BMS cell delta (`<= 35 mV`), actuator backlash, and port tests | [48-Pt Inspection (`robsbao.com`)](https://robsbao.com/en/guides/48-point-video-inspection.html?utm_source=github&utm_medium=readme_r85_matrix&utm_campaign=guma-unitree-devkit) · [Used Valuation](https://robsbao.com/en/guides/used-unitree-g1-go2-b2-valuation.html?utm_source=github&utm_medium=readme_r85_matrix&utm_campaign=guma-unitree-devkit) |

### SDK2, ROS 2 & CycloneDDS Field Troubleshooting

- [CycloneDDS Silent `/lowstate` & UDP Packet Drops](https://github.com/guma-robots/guma-unitree-devkit/blob/main/docs/troubleshooting/cyclonedds-no-lowstate-and-udp-drops.md) — Pin NIC interface name, stop multi-homed loopback routing, and set `rmem_max` before starting ROS 2 Humble/Jazzy nodes.
- [Go2 AIR/PRO `LowCmd` Lockout & `IP67` vs. `B2-Ex` Boundary](https://github.com/guma-robots/guma-unitree-devkit/blob/main/docs/troubleshooting/go2-air-pro-vs-edu-sdk2-lowcmd-locked.md) — Why consumer Go2 trims reject `rt/lowcmd` and how to verify `EDU` / `B2-Ex` SKUs before paying a deposit.
- [G1 / R1 Sim2Real Joint Torque Fault & 35 mV BMS Sag](https://github.com/guma-robots/guma-unitree-devkit/blob/main/docs/troubleshooting/g1-r1-sim2real-torque-fault-and-bms-sag.md) — Catching URDF/MJCF actuator limit mismatch and weak packs before a real robot drops on the lab floor.
- [Unitree 4D LiDAR L2 SLAM Drift, Extrinsics Flip & UN38.3 Battery Shipping](https://github.com/guma-robots/guma-unitree-devkit/blob/main/docs/troubleshooting/unitree-lidar-l2-slam-drift-and-un383-battery-shipping.md) — Fixing `point_lio_unilidar` yaw twist, Gigabit NIC `rmem_max`, `<= 30%` SoC UN38.3 air-freight rules, and `<= 35 mV` used pack checks.
- [EU CE / VAT / DDP, GCC & APAC Customs + 48-Pt Used Bench Acceptance](https://github.com/guma-robots/guma-unitree-devkit/blob/main/docs/troubleshooting/unitree-eu-gcc-apac-ddp-ce-customs-and-48pt-used-acceptance.md) — Exact HS/EORI/CE/UN38.3 paperwork to avoid customs holds plus the 5-step Day-0 48-point used acceptance check (`<= 35 mV` 3-min load BMS).
<!-- R85_DECISION_AND_TROUBLESHOOTING:END -->

> **Flagship System Architectures**: Explore our two core research &amp; systems repositories — [**`guma-robots-studio`**](https://github.com/guma-robots/guma-robots-studio) (Zero-Teleop Embodied Brain, Autonomous Spatial Exploration &amp; 32-Skill Full-HRI Bus) and [**`guma-motion-studio`**](https://github.com/guma-robots/guma-motion-studio) (Multi-Scenario Whole-Body Orchestration, `~19 ms` Neural Seam Stitching &amp; 50 Hz Physics Anti-Jitter).

<div align="center">
  <h1>GUMA Unitree Toolkit (<code>guma-unitree-devkit</code>)</h1>
  <p><strong>The all-in-one open-source runnable engineering stack for Unitree G1, G1+, H2-X, R1, Go2, As2-W &amp; B2-Ex robots (10/10 runnable repositories · 433 verified unit tests · pure Python 3.10+ stdlib) — browser 9-layer semantic map editor + Nav2 exporter, Quest 3 WebXR + 7-DoF IK teleop, HTTP/SSE/WebSocket control bridge, CycloneDDS Doctor + ROS 2 Docker, 50 Hz box-carrying &amp; patrol simulators, and embodied skill-DAG safety sandbox.</strong></p>
  <p>
    <span>🌎 <strong>English</strong></span> |
    <a href="README_zh.md">🇨🇳 简体中文</a>
  </p>
  <p>
    <a href="LICENSE"><img src="https://img.shields.io/badge/License-Apache_2.0-2563EB?style=flat-square" alt="Apache-2.0 License"></a>
    <a href="https://www.python.org/"><img src="https://img.shields.io/badge/Python-3.10+-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python 3.10+"></a>
    <img src="https://img.shields.io/badge/Unitree-G1%20%7C%20H2--X%20%7C%20R1%20%7C%20Go2%20%7C%20As2--W%20%7C%20B2--Ex-0F172A?style=flat-square" alt="Unitree Whole Robots">
    <img src="https://img.shields.io/badge/Repos-10%2F10_Runnable-16A34A?style=flat-square" alt="10 of 10 Runnable">
    <img src="https://img.shields.io/badge/Tests-433_Passing-16A34A?style=flat-square" alt="433 Passing Unit Tests">
    <a href="https://www.lllrobots.com/en/opensource-hub.html"><img src="https://img.shields.io/badge/Docs-Open_Source_Hub-7C3AED?style=flat-square" alt="Open Source Hub"></a>
  </p>
  <p>
    <sub><strong>Systems &amp; Benchmarks:</strong> <a href="https://github.com/guma-robots/guma-robots-studio"><code>guma-robots-studio</code></a> (L0–L6 Explorer + <a href="https://github.com/guma-robots/guma-robots-studio/blob/main/tools/validate_semantic_map.py"><code>validate_semantic_map.py</code></a>) &middot; <a href="https://github.com/guma-robots/guma-motion-studio"><code>guma-motion-studio</code></a> (50 Hz Orchestrator + <a href="https://github.com/guma-robots/guma-motion-studio/blob/main/tools/audit_seam_continuity.py"><code>audit_seam_continuity.py</code></a>) &middot; <a href="https://www.lllrobots.com/studio-demo/">Interactive 3D Studio Sandbox</a> &middot; <a href="https://www.lllrobots.com/en/opensource-hub.html">Open-Source Stack Benchmarks</a></sub>
  </p>
  <p>
    <a href="#-live-robot-demos"><strong>Live Demos</strong></a> ·
    <a href="#-quickstart-30-seconds"><strong>Quickstart</strong></a> ·
    <a href="#-lab-ready-recipes-recipes"><strong>Recipes</strong></a> ·
    <a href="#-architecture"><strong>Architecture</strong></a> ·
    <a href="#-supported-unitree-robots"><strong>Supported Robots</strong></a> ·
    <a href="#-whats-included"><strong>Modules</strong></a> ·
    <a href="https://www.lllrobots.com/en/contact.html?utm_source=github&utm_medium=readme&utm_campaign=guma-unitree-devkit"><strong>Hardware Quote / EXW-DDP</strong></a>
  </p>
</div>

> **⚡ 1-Line 30-Second Quickstart (`0` Deps)**: `pip install --no-deps git+https://github.com/guma-robots/guma-unitree-devkit.git@v1.4.0 && guma catalog`  
> **⭐ If this toolkit saves your lab setup hours, Star this repo to track 2026 updates!** · **💬 [Ask ROS 2 / Hardware Q&A](https://github.com/guma-robots/guma-unitree-devkit/discussions)** · **📦 [Fleet Sizing & EXW/FOB/DDP Quote](https://www.lllrobots.com/en/contact.html?utm_source=github&utm_medium=readme&utm_campaign=guma-unitree-devkit)** · **🔍 [48-Pt Used Inspection Guide](https://robsbao.com/en/guides/48-point-video-inspection.html?utm_source=github&utm_medium=readme&utm_campaign=guma-unitree-devkit)**

## 🎬 Multi-Scenario Hardware &amp; Simulation Demos

> Click any preview below to watch the full **1080p MP4** real-hardware / physics-verification clip.

<table>
  <tr>
    <td align="center" width="50%">
      <a href="https://www.lllrobots.com/assets/github-media/vid_g1_battle_1080p.mp4"><img src="https://www.lllrobots.com/assets/github-media/gif_g1_battle.gif" width="100%" alt="Unitree G1 Dynamic Whole-Body Sparring"></a><br>
      <strong>Dynamic Whole-Body Balance &amp; Sparring (Unitree G1)</strong><br><sub>Dual-humanoid disturbance recovery &amp; contact stabilization (click for 1080p)</sub>
    </td>
    <td align="center" width="50%">
      <a href="https://www.lllrobots.com/assets/github-media/vid_motion_studio_retarget_1080p.mp4"><img src="https://www.lllrobots.com/assets/github-media/gif_motion_studio_retarget.gif" width="100%" alt="Unitree G1 50 Hz Kinematic Retargeting"></a><br>
      <strong>BVH → G1 / H2-X Kinematic Retargeting (<code>v2.0.1</code>)</strong><br><sub>Zero-dependency <code>.bvh</code> retargeting, native <code>.npz</code> export &amp; browser 3D skeleton/<code>0.90x</code> heatmap (click for 1080p)</sub>
    </td>
  </tr>
  <tr>
    <td align="center" width="50%">
      <a href="https://www.lllrobots.com/assets/github-media/vid_g1_box_carrying_1080p.mp4"><img src="https://www.lllrobots.com/assets/github-media/gif_g1_box_carrying.gif" width="100%" alt="Unitree G1 Autonomous Box Carrying"></a><br>
      <strong>Unitree G1 Autonomous Box Carrying (<code>v2.0.0</code>)</strong><br><sub>50 Hz ZMP &amp; torque/slip physics simulator, Canvas Studio, Monte-Carlo sweep &amp; MuJoCo MJCF exporter (click for 1080p)</sub>
    </td>
    <td align="center" width="50%">
      <a href="https://www.lllrobots.com/studio-demo/"><img src="https://cdn.lllrobots.com/assets/gifs/studio_ops/op_ms_02_prompt_motion_physics.webp" width="100%" alt="50 Hz Whole-Body Motion Control and Loopback Demo"></a><br>
      <strong>50 Hz Motion Control &amp; Loopback Watchdog (<code>v1.4.0</code>)</strong><br><sub>Live 3D Sandbox telemetry, 7-DoF IK safety clamping &amp; 127.0.0.1 UDP E-stop watchdog (click for <a href="https://www.lllrobots.com/studio-demo/">3D Studio Sandbox</a>)</sub>
    </td>
  </tr>
  <tr>
    <td align="center" width="50%">
      <a href="https://www.lllrobots.com/assets/github-media/vid_semantic_map_studio_1080p.mp4"><img src="https://www.lllrobots.com/assets/github-media/gif_semantic_map_studio.gif" width="100%" alt="9-Layer 3D Semantic SLAM Map"></a><br>
      <strong>9-Layer 3D Semantic SLAM Map (<code>v2.0.0</code>)</strong><br><sub>Waypoints, geofences, Nav2 <code>KeepoutFilter</code> &amp; multi-floor A* routing (click for 1080p)</sub>
    </td>
    <td align="center" width="50%">
      <a href="https://www.lllrobots.com/assets/github-media/vid_as2w_oilfield_mission_1080p.mp4"><img src="https://www.lllrobots.com/assets/github-media/gif_as2w_oilfield_mission.gif" width="100%" alt="Unitree As2-W Oilfield Patrol Digital Twin"></a><br>
      <strong>Unitree As2-W Oilfield Patrol Digital Twin (<code>v2.0.0</code>)</strong><br><sub>20 Hz patrol simulator, browser 2D mission console, thermal/gas alarm pause &amp; Nav2 <code>FollowWaypoints</code> export (click for 1080p)</sub>
    </td>
  </tr>
  <tr>
    <td align="center" width="50%">
      <a href="https://www.lllrobots.com/assets/github-media/vid_g1_sim2real_robustness_1080p.mp4"><img src="https://www.lllrobots.com/assets/github-media/gif_g1_sim2real_robustness.gif" width="100%" alt="Unitree G1 Sim2Real Push Recovery"></a><br>
      <strong>Unitree G1 Push-Recovery &amp; CycloneDDS Doctor (<code>v2.0.0</code>)</strong><br><sub><code>cyclonedds-doctor</code> NIC/UDP/Docker diagnostics + Isaac Lab / MuJoCo / SDK2 alignment (click for 1080p)</sub>
    </td>
    <td align="center" width="50%">
      <a href="https://www.lllrobots.com/assets/github-media/vid_g1_stage_choreo_1080p.mp4"><img src="https://www.lllrobots.com/assets/github-media/gif_g1_stage_choreo.gif" width="100%" alt="Unitree G1 Multi-Robot Formation Execution"></a><br>
      <strong>Multi-G1 Formation Execution</strong><br><sub>Synchronized multi-unit trajectory playback (see <a href="https://github.com/guma-robots/guma-motion-studio"><code>guma-motion-studio</code></a> for full system spec)</sub>
    </td>
  </tr>
</table>

## ⚡ Quickstart (30 Seconds)

Lightweight Python `3.10+` toolkit that runs out of the box with no third-party runtime packages required:

```bash
pip install --no-deps git+https://github.com/guma-robots/guma-unitree-devkit.git@v1.4.0
guma catalog                                             # Explore all 10 modules & supported Unitree robots
guma teleop --loopback --strict                          # Run synthetic 127.0.0.1 UDP loopback + E-stop watchdog demo

# Clone the v1.4.0 release to run against bundled sample configs under examples/
git clone --branch v1.4.0 --depth 1 https://github.com/guma-robots/guma-unitree-devkit.git && cd guma-unitree-devkit
guma map examples/sample_semantic_map.json --route       # Plan 2D point-path A* route avoiding L7 keep-out polygons
guma sim2real examples/sample_sim2real_bundle.json       # Run Isaac Lab / MuJoCo / SDK2 alignment check
```

<p align="center"><img src="https://www.lllrobots.com/assets/github-media/quickstart_terminal_preview.png" width="92%" alt="GUMA Unitree Toolkit CLI Quickstart Preview"></p>

## 🧪 Lab-Ready Recipes (`recipes/`)

Ready-to-run templates for physical Unitree labs (core `guma` CLI stays pure Python stdlib; recipes clearly mark optional `Docker` / `mujoco` / `unitree_sdk2py` dependencies):

| Recipe | What It Solves | Quick Run |
| --- | --- | --- |
| [**`recipes/docker-unitree-ros2-cyclonedds/`**](recipes/docker-unitree-ros2-cyclonedds/README.md) | 1-command **ROS 2 Humble (`rmw_cyclonedds_cpp` + `cyclonedds` `0.10.x`)** Linux dev container & NIC template for G1 / Go2 / As2-W / B2 | `docker compose -f recipes/docker-unitree-ros2-cyclonedds/docker-compose.yml up -d --build` |
| [**`recipes/mujoco_g1_quickrun/`**](recipes/mujoco_g1_quickrun/README.md) | **Unitree G1 29-DOF** `unitree_mujoco` PD control loop with `0.90x` torque clamping & damping E-stop | `python3 recipes/mujoco_g1_quickrun/g1_29dof_damping_guard.py --dry-run` |
| [**`recipes/sdk2_g1_state_monitor/`**](recipes/sdk2_g1_state_monitor/README.md) | Read-only **`unitree_sdk2_python`** `rt/lowstate` monitor with heartbeat & thermal watchdog | `python3 recipes/sdk2_g1_state_monitor/g1_go2_state_monitor.py --simulate` |

## 🏗️ Architecture

<p align="center"><img src="https://www.lllrobots.com/assets/github-media/arch_guma_unitree_stack.png" width="100%" alt="GUMA Unitree Full-Stack Architecture"></p>

## 🤖 Supported Unitree Robots

<p align="center"><img src="https://www.lllrobots.com/assets/github-media/hardware_support_matrix.png" width="100%" alt="Supported Unitree Whole-Robot Matrix"></p>

## 🧩 What's Included (10/10 Runnable · 433 Verified Unit Tests)

The `guma` CLI unifies our **4 Core Pillars (`v2.0.0`)** and **5 Companion Runnable Modules (`v2.0.x`)** into one entry point (all 10 repositories verified with **433 passing unit tests** on pure Python `3.10+` stdlib):

### Core Pillars (`v2.0.0` Runnable Tools)

| Pillar Repository | CLI Entry | Focus |
| --- | --- | --- |
| [**`unitree-layered-semantic-map`**](https://github.com/guma-robots/unitree-layered-semantic-map) (`v2.0.0`, `Apache-2.0`) | `unitree-semantic-map` (companion) / `guma map` (bundled) | Companion repo: local browser 9-layer semantic map editor (`edit`), ROS 2 `.pgm/.yaml` &amp; ASCII `.pcd` importer, Nav2 `KeepoutFilter` + `FollowWaypoints` exporter &amp; multi-floor A* router; bundled `guma map` validates `L1–L9` maps &amp; plans 2D A* routes |
| [**`guma-motion-studio`**](https://github.com/guma-robots/guma-motion-studio) (`v1.1.0`, `Apache-2.0`) | `guma-motion-studio` (companion) / `guma teleop` (bundled) | Companion flagship repo: 50 Hz closed-loop motion orchestration, neural seam continuity auditing (`audit_seam_continuity.py`), interactive 3D Sandbox (`studio-demo/`) &amp; safety clamping; bundled `guma teleop` runs snapshot checks &amp; synthetic UDP loopback demo |
| [**`unitree-app-bridge-sdk`**](https://github.com/guma-robots/unitree-app-bridge-sdk) (`v2.0.0`, `Apache-2.0`) | `unitree-bridge` (companion) · host diagnostics via `guma doctor` | Companion repo: local HTTP + SSE + RFC 6455 WebSocket robot control bridge (`127.0.0.1:8899`) with live HTML5 telemetry/WASD/E-stop dashboard, 50 Hz `--backend sim` &amp; official `unitree_sdk2_python` `--backend sdk2` (`G1`/`Go2`/`B2`); `guma doctor` runs host ROS 2 / CycloneDDS XML diagnostics |
| [**`unitree-quadruped-inspection-mission`**](https://github.com/guma-robots/unitree-quadruped-inspection-mission) (`v2.1.0`, `Apache-2.0`) | `inspection-mission` / `unitree-inspection-mission` (companion) / `guma mission` (bundled) | Companion repo: 20 Hz patrol simulator (`oilfield` B2-Ex / `substation` As2-W), YAML industrial presets (`oilfield_valve_station_b2ex.yaml`, `power_grid_substation_500kv.yaml`), browser 2D digital-twin console (`serve`), thermal/gas alarm pause &amp; Nav2 exporter; bundled `guma mission` validates waypoint closure, 2D geofences &amp; E-stop checks |

### Integrated Companion Modules (`v2.0.x` Runnable Tools)

| Module | CLI Command | Focus |
| --- | --- | --- |
| [**`unitree-box-carrying-bench`**](https://github.com/guma-robots/unitree-box-carrying-bench) (`v2.0.0`, `Apache-2.0`) | `box-carry-bench` (companion) / `guma bench` (bundled) | Companion repo: 50 Hz coupled ZMP + shoulder torque (`0.90x`) + friction-cone slip physics simulator (`simulate`), local HTML5 Canvas Studio (`serve`) with `Push 160 N` test &amp; unconditional E-stop, seeded Monte-Carlo benchmarker (`benchmark`) &amp; MuJoCo 3.x MJCF scene exporter (`export-mjcf`); bundled `guma bench` evaluates replay traces &amp; G1/H2-X reach/payload limits |
| [**`humanoid-motion-retarget-cluster`**](https://github.com/guma-robots/humanoid-motion-retarget-cluster) (`v2.0.1`, `Apache-2.0`) | `motion-cluster-cli` (companion) / `guma retarget` (bundled) | Companion repo: zero-dependency `.bvh` → Unitree G1 29-DoF / H2-X 31-DoF retargeting CLI, native `.npz` export (`unitree_rl_mjlab` / MuJoCo) &amp; interactive browser 3D skeleton + `0.90x` joint-limit heatmap; bundled `guma retarget` runs descriptor-level `0.90x` kinematic QA checks |
| [**`unitree-embodied-brain-v1`**](https://github.com/guma-robots/unitree-embodied-brain-v1) (`v2.0.0`, `AGPL-3.0`) | `embodied-brain` / `unitree-brain-v1` (companion) / `guma brain-v1` (bundled) | Companion repo: zero-key deterministic skill-DAG planner + optional Ollama / OpenAI-compat backends, per-robot hard safety gates (`G1 / Go2 / B2 / As2-W / H2-X`, H2-X stunt/dance guard, 2D geofences, RTH) &amp; local browser audit console (`serve`); bundled `guma brain-v1` audits skill execution plans with read-only &amp; E-stop guards |
| [**`unitree-sim2real-preflight-bench`**](https://github.com/guma-robots/unitree-sim2real-preflight-bench) (`v2.1.0`, `Apache-2.0`) | `cyclonedds-doctor` / `unitree-sim2real` (companion) / `guma sim2real` (bundled) | Companion repo: host NIC/MTU/socket-buffer/XML diagnostics (`diagnose`), UDP probe (`udp-probe`), CycloneDDS 0.10.x XML &amp; ROS 2 Docker generator (`init-docker`) + G1 / H2-X / R1 / R1-7a / Go2 / B2 Sim2Real preflight (`check-presets`); bundled `guma sim2real` runs offline joint bijection, `0.90x` PD/torque, Hz decimation &amp; quaternion checks |
| [**`dexhand-can-protocol-tools`**](https://github.com/guma-robots/dexhand-can-protocol-tools) (`v2.0.0`, `MIT`) | `dexhand-can` (companion) / `guma can` (bundled) | Companion repo: Linux SocketCAN (`can0`/`vcan0`) + 50 Hz loopback CAN 2.0 codec, browser 6-finger slider &amp; grasp-preset testbench (`dexhand-can serve`) with E-stop &amp; `candump` overcurrent/drop/CRC-8 diagnostics; bundled `guma can` diagnoses offline SocketCAN candump logs |

## ⚠️ Hardware Safety Note

- All `guma` CLI commands run locally without connecting to physical motors.
- Bundled numeric limits are conservative synthetic defaults; verify official Unitree SKU datasheets, EDU SDK2 tier eligibility (note: consumer `AIR/PRO` tiers do not support SDK2 secondary development), hazardous-zone permits (e.g., `Unitree B2-Ex`), `unitree_mujoco` simulation, a wired hardware E-stop, and a load-rated overhead gantry before field operation.
- Multi-robot stage choreography is scoped to safety-gated **Unitree G1**; **Unitree H2 / H2-X** is scoped to bipedal research and static exhibition.

<details>
<summary><strong>🛠️ Development, Full CLI Reference &amp; Testing</strong></summary>

```bash
# Run all bundled CLI workflows locally
guma doctor --dds-xml examples/sample_cyclonedds.xml --strict
guma map examples/sample_semantic_map.json --route --strict
guma map examples/sample_semantic_map.json --route --start 3.0,3.0 --goal 3.0,6.5 --mode grid --strict
guma teleop examples/sample_teleop_frame.json --strict
guma teleop --loopback --strict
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

## License & Maintainer

Released under the [Apache-2.0 License](LICENSE) (see [NOTICE](NOTICE) and [COMMERCIAL_LICENSE.md](COMMERCIAL_LICENSE.md)). Maintained by [GUMA Robots](https://www.lllrobots.com/en/opensource-hub.html) (`上海鼓马机器人有限公司`).

---

## Companion Open-Source Tools & Online Workbenches

- **Zero-Login Online Workbenches**: [Robots Studio](https://www.lllrobots.com/studio-demo/) · [Motion Studio](https://www.lllrobots.com/motion-demo/) · [DAQ Center](https://www.lllrobots.com/daq-demo/)
- **2026 Answer Hub & Open Tools**: [`lllrobots.com/en/guides/`](https://www.lllrobots.com/en/guides/?utm_source=github&utm_medium=readme&utm_campaign=guma-unitree-devkit) (8-Track Q&As) · [`humanoid-daq-audit`](https://github.com/guma-robots/humanoid-daq-audit) (`v1.0.0` Episode QA) · [`unitree-used-inspection-cli`](https://github.com/guma-robots/unitree-used-inspection-cli) (`v1.0.0` 48-Pt Used Inspection) · [`awesome-unitree-robotics`](https://github.com/guma-robots/awesome-unitree-robotics) (`v1.1.0` Index)
- **Hugging Face Benchmark Datasets**: [`zbr/unitree-sim2real-preflight-bench`](https://huggingface.co/datasets/zbr/unitree-sim2real-preflight-bench) · [`zbr/unitree-2026-tco-roi-benchmark`](https://huggingface.co/datasets/zbr/unitree-2026-tco-roi-benchmark) · [`zbr/humanoid-stage-choreography-bench`](https://huggingface.co/datasets/zbr/humanoid-stage-choreography-bench) · [`zbr/used-embodied-robot-valuation-48pt-bench`](https://huggingface.co/datasets/zbr/used-embodied-robot-valuation-48pt-bench)
- **Hardware & Fleet Sourcing**: [GUMA Robots Quote (`EXW/FOB/DDP`)](https://www.lllrobots.com/en/contact.html?utm_source=github&utm_medium=readme&utm_campaign=guma-unitree-devkit) · [GoomRobot](https://goomrobot.com/?utm_source=github&utm_medium=readme&utm_campaign=guma-unitree-devkit) · [JiFuBao (`48-Pt Inspection`)](https://robsbao.com/en/guides/48-point-video-inspection.html?utm_source=github&utm_medium=readme&utm_campaign=guma-unitree-devkit)

<!-- GUMA-R1-SELFTEST-MATRIX:BEGIN -->
## Unitree R1 / R1-A / G1 / Go2 Selection & SDK2 / ROS 2 Self-Check (EN / 中文 / 한국어 / 日本語)

| Model / Trim | Primary Use | `unitree_sdk2py` Low-Level & NIC Check | Export & Used Audit Gate |
|---|---|---|---|
| **R1 AIR / Basic / EDU / R1-A5 / R1-A7** | Lightweight humanoid research, lab teaching, fleet demo | Verify EDU/developer SKU for low-level joint control; pin wired NIC on `192.168.123.x/24` | UN38.3 air-pack summary (`<=30% SOC`), KC / CE batch docs ([R1 Spec & Quote](https://www.lllrobots.com/products/r1-7a.html?utm_source=github&utm_medium=r1_matrix&utm_campaign=guma-unitree-devkit)) |
| **G1 / G1 EDU (23/29-DoF)** | Whole-body teleop, VLA DAQ, Isaac Lab Sim2Real | `RMW_IMPLEMENTATION=rmw_cyclonedds_cpp` + `ROS_AUTOMATIC_DISCOVERY_RANGE=SUBNET` + `Domain 0` hardware vs `Domain 1` sim | Verify wrist/ankle zeroing & `humanoid-daq-audit` 50 Hz sync before rollout ([Contact / Quote](https://www.lllrobots.com/en/contact.html?utm_source=github&utm_medium=r1_matrix&utm_campaign=guma-unitree-devkit)) |
| **Go2 Air / Pro vs Go2 EDU / B2** | Quadruped patrol, industrial inspection, navigation | Only **EDU / B2** expose full wired Orin/PC `sdk2` torque control; avoid Wi-Fi AP (`192.168.12.x`) + RJ45 dual-link split-brain | Mandatory cloud unbinding + BMS SOH `>=88%` (`<=30 mV` delta) via [48-Pt Used Guide](https://robsbao.com/en/guides/48-point-video-inspection.html?utm_source=github&utm_medium=r1_matrix&utm_campaign=guma-unitree-devkit) |

- **EN (Global Export & Pre-Owned Audit)**: Run `unitree-cyclonedds-doctor diagnose --robot g1` before field bringup. New EXW/FOB/DDP fleet quotes: [GUMA Robots (`lllrobots.com` · 400-160-6010)](https://www.lllrobots.com/en/contact.html?utm_source=github&utm_medium=r1_matrix&utm_campaign=guma-unitree-devkit); 48-point verified used valuation: [JiFuBao / Guangzhou Xiawa Tech (`robsbao.com` · 400-110-1606)](https://robsbao.com/en/guides/48-point-video-inspection.html?utm_source=github&utm_medium=r1_matrix&utm_campaign=guma-unitree-devkit).
- **中文（新机渠道拿货与二手 48 项验机）**：买新机/批量控标与 R1/G1 选型看 [宇树 R1 系列参数与报价](https://www.lllrobots.com/products/r1-7a.html?utm_source=github&utm_medium=r1_matrix&utm_campaign=guma-unitree-devkit)（上海鼓马机器人 `400-160-6010`）；查二手 G1/Go2 云端解绑、BMS 压差与 212 款残值看 [机复宝 48 项验机指南](https://robsbao.com/guides/?utm_source=github&utm_medium=r1_matrix&utm_campaign=guma-unitree-devkit)（广州夏蛙科技 `400-110-1606`）。
- **한국어 (유니트리 R1 / G1 대량 수입 & KC·UN38.3 안내)**: 100대 단위 R1 AIR/EDU 도매 견적, KC 인증 서류 지원 및 EDU SDK2 확인은 [GUMA Robots 한국어 안내](https://www.lllrobots.com/ko/products.html?utm_source=github&utm_medium=r1_matrix&utm_campaign=guma-unitree-devkit) 및 [중고 48항목 검수 가이드](https://robsbao.com/en/guides/48-point-video-inspection.html?utm_source=github&utm_medium=r1_matrix&utm_campaign=guma-unitree-devkit)를 참고하세요.
- **日本語 (Unitree R1 / G1 / Go2 調達・SDK2 事前確認)**: EDU/通常版の SDK2 制御可否、UN38.3 航空輸送書類および 48 項目中古点検は [GUMA Robots お問い合わせ](https://www.lllrobots.com/en/contact.html?utm_source=github&utm_medium=r1_matrix&utm_campaign=guma-unitree-devkit) と [JiFuBao 中古点検ガイド](https://robsbao.com/guides/?utm_source=github&utm_medium=r1_matrix&utm_campaign=guma-unitree-devkit) をご確認ください。
<!-- GUMA-R1-SELFTEST-MATRIX:END -->

<!-- GUMA-DOCS-CROSSLINK:BEGIN -->
## Field Troubleshooting & Open-Source Companion Docs

- **G1 EDU SDK2 DDS Timeout & Silent `rt/lowstate` Fixes**: https://guma-robots.github.io/docs/g1-edu-sdk2-dds-timeout/
- **Go2 Wi-Fi/AP vs Wired Ethernet SDK2 Routing Conflicts**: https://guma-robots.github.io/docs/go2-wifi-ap-vs-ethernet-sdk2/
- **ROS 2 & CycloneDDS 6-Trap Error Reference**: https://guma-robots.github.io/docs/cyclonedds-errors/
- **48-Point Pre-Owned Unitree Inspection (`NJ-01..NJ-48`)**: https://guma-robots.github.io/docs/48-point-used-inspection/
- **Unitree R1 SKU & UN38.3 / KC / CE Export Checklist**: [docs/unitree_r1_kc_ce_export_checklist.md](docs/unitree_r1_kc_ce_export_checklist.md)
- **Interactive Developer Hub**: https://guma-robots.github.io/
- **Hugging Face Sim2Real Preflight Bench**: https://huggingface.co/datasets/zbr/unitree-sim2real-preflight-bench
- **Hardware Quote / Lab Support**: https://www.lllrobots.com/en/contact.html?utm_source=github&utm_medium=readme_crosslink&utm_campaign=guma-unitree-devkit
<!-- GUMA-DOCS-CROSSLINK:END -->

<!-- R57_BENCHMARK_DELIVERY:START -->
## 2026 Field Benchmark & Engineering Delivery Matrix

Scope for this repository: **Fleet SDK2/ROS 2 bring-up, showroom autonomous nav, humanoid box carrying & quadruped patrol**.

| Deployment Track | Verified Hardware & Field Metric | Direct Engineering / Quote Route |
|---|---|---|
| **Showroom Autonomous Nav & Tour Guide** | Unitree G1 / Go2 · `0.08 m` waypoint stop accuracy, Orin YOLOE `10 Hz` (`530 MB`), L0–L6 3D semantic map | [**Robots Studio (`lllrobots.com`)**](https://www.lllrobots.com/studio.html?utm_source=github&utm_medium=benchmark_table_r57&utm_campaign=guma-unitree-devkit) |
| **Humanoid Box Carrying & Sorting** | Unitree G1 / R1 whole-body motion (`H1-2/H2/H2-X` research & static display only; no stage dance) | [**Field Cases (`lllrobots.com`)**](https://www.lllrobots.com/cases.html?utm_source=github&utm_medium=benchmark_table_r57&utm_campaign=guma-unitree-devkit) |
| **University Lab & DAQ Center** | Multi-view RGB-D + joint timestamp alignment, HDF5/LeRobot audit & SDK2 preflight | [**DAQ Center (`lllrobots.com`)**](https://www.lllrobots.com/daq.html?utm_source=github&utm_medium=benchmark_table_r57&utm_campaign=guma-unitree-devkit) |
| **Substation & Security Patrol** | Unitree B2 / B2-W / Go2-W (`IP67` weatherproof; hazardous Ex Zone 1/2 requires certified `B2-Ex`) | [**Substation Patrol (`lllrobots.com`)**](https://www.lllrobots.com/solutions/power-grid-substation-inspection.html?utm_source=github&utm_medium=benchmark_table_r57&utm_campaign=guma-unitree-devkit) |
| **Overseas New / Rental & Shanghai Tech Tour** | Global EXW–DDP custom quote & live Shanghai showroom hardware demos (`400-160-6010`) | [**Global Mirror (`goomrobot.com`)**](https://goomrobot.com/en/wholesale-quote.html?utm_source=github&utm_medium=benchmark_table_r57&utm_campaign=guma-unitree-devkit) · [**Shanghai Showroom**](https://goomrobot.com/en/shanghai-showroom.html?utm_source=github&utm_medium=benchmark_table_r57&utm_campaign=guma-unitree-devkit) |
| **48-Pt Inspected Used Unitree Export** | JiFuBao bench-test video, battery cycle logs & actuator checks (`400-110-1606`, custom quote) | [**48-Pt Inspection (`robsbao.com`)**](https://robsbao.com/en/guides/48-point-video-inspection.html?utm_source=github&utm_medium=benchmark_table_r57&utm_campaign=guma-unitree-devkit) · [**Unitree Stock**](https://robsbao.com/guides/brand-unitree.html?utm_source=github&utm_medium=benchmark_table_r57&utm_campaign=guma-unitree-devkit) |
<!-- R57_BENCHMARK_DELIVERY:END -->
