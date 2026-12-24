# Fix: `unitree_sdk2` `rt/lowcmd` Ignored — Go2 AIR / PRO Trim Lockout & Hardware Safety Boundaries

> **1-Unit Demo to 100+ Fleet Hardware & Testing**: [Direct Quote Calculator ->](https://goomrobot.com/en/wholesale-quote.html?utm_source=github&utm_medium=docs_troubleshooting&utm_campaign=devkit_r84_troubleshooting) | [48-Pt Used EDU Verification (`robsbao.com`) ->](https://robsbao.com/en/guides/48-point-video-inspection.html?utm_source=github&utm_medium=docs_troubleshooting&utm_campaign=devkit_r84_troubleshooting) | [Robots Studio Sandbox ->](https://www.lllrobots.com/studio-demo/?utm_source=github&utm_medium=docs_troubleshooting&utm_campaign=devkit_r84_troubleshooting)

## Symptom

You connect via Ethernet, send low-level joint torque/position commands on `rt/lowcmd` via `unitree_sdk2`, and the robot either ignores every frame or throws a sport-mode / motion-switcher lease rejection.

## Root Cause & Hardware Boundaries

- **Go2 AIR / Go2 PRO lack low-level `unitree_sdk2`**: Consumer trims restrict low-level joint control. For custom RL, ROS 2 Nav2, or torque-level control you must run **Go2 EDU**, **Go2-W (EDU SDK)**, **As2 / As2-W**, **B2 / B2-W**, or **G1 EDU**.
- **Active sport-mode lease conflict**: Even on **Go2 EDU** or **G1 EDU**, built-in sport service holds actuator control until `MotionSwitcherClient` releases the default motion mode before publishing `rt/lowcmd`.
- **Outdoor IP67 vs. Hazardous Explosion-Proof (`B2-Ex`)**: Standard **B2**, **B2-W**, and **Go2-W** are **IP67** weatherproof (rain and dust only). Hazardous **Zone 1 / Zone 2** chemical or oil-and-gas sites strictly require factory-certified **B2-Ex**.
- **Humanoid Stage Choreography vs. Research Display**: Dynamic multi-robot stage choreography runs on **G1 / R1** only. Full-size **H1-2 / H2 / H2-X** units are strictly for research and static display (no stage dance routines).

## Verification Before Buying a Pre-Owned EDU Unit

Never buy a secondhand **Go2 EDU** or **G1 EDU** from photos alone — confirm the seller runs an Ethernet `unitree_sdk2` low-state echo test on camera and checks BMS health under load: [robsbao.com 48-Pt Used Video Inspection](https://robsbao.com/en/guides/48-point-video-inspection.html?utm_source=github&utm_medium=docs_troubleshooting&utm_campaign=devkit_r84_troubleshooting) | [Used Valuation Guide](https://robsbao.com/en/guides/used-unitree-g1-go2-b2-valuation.html?utm_source=github&utm_medium=docs_troubleshooting&utm_campaign=devkit_r84_troubleshooting).

---
Back to [`guma-unitree-devkit`](../../README.md) | [Quote 1-Unit Demo to 100+ Fleet](https://goomrobot.com/en/wholesale-quote.html?utm_source=github&utm_medium=docs_troubleshooting&utm_campaign=devkit_r84_troubleshooting) | [Open Robots Studio Sandbox](https://www.lllrobots.com/studio-demo/?utm_source=github&utm_medium=docs_troubleshooting&utm_campaign=devkit_r84_troubleshooting)
