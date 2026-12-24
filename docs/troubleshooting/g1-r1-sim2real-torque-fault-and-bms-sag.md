# Fix: Unitree G1 / R1-7A Sim2Real Over-Current Faults, 50 Hz Floor Slip & Used BMS Cell Sag (`> 35 mV`)

> **Browser 50 Hz & DAQ Sandboxes (No Login)**: [Motion Studio 3D Preview ->](https://www.lllrobots.com/motion-demo/?utm_source=github&utm_medium=docs_troubleshooting&utm_campaign=devkit_r84_troubleshooting) | [DAQ Center Episode Auditor ->](https://www.lllrobots.com/daq-demo/?utm_source=github&utm_medium=docs_troubleshooting&utm_campaign=devkit_r84_troubleshooting) | [1-Unit to 100+ Fleet Quote ->](https://goomrobot.com/en/wholesale-quote.html?utm_source=github&utm_medium=docs_troubleshooting&utm_campaign=devkit_r84_troubleshooting) | [48-Pt Used Check (`robsbao.com`) ->](https://robsbao.com/en/guides/48-point-video-inspection.html?utm_source=github&utm_medium=docs_troubleshooting&utm_campaign=devkit_r84_troubleshooting)

## Symptom

1. An Isaac Lab or MuJoCo policy walks cleanly in simulation, then trips joint over-current protection within 2 seconds on a real **G1 EDU** or **R1-7A**.
2. Multi-unit G1/R1 routines skate sideways on polished marble or stage vinyl.
3. A pre-owned **G1 / Go2 / B2** battery looks full at idle, then drops to low-voltage shutoff ten minutes into a demo.

## Direct Engineering Fixes

- **Audit URDF/MJCF joint order, sign, and `kp`/`kd` limits offline**: Simulation XMLs often widen velocity/torque bounds beyond real firmware clamps. Check drift before flashing hardware using [unitree-urdf-mjcf-drift-auditor](https://github.com/guma-robots/unitree-urdf-mjcf-drift-auditor) and [unitree-joint-torque-thermal-budget-sim](https://github.com/guma-robots/unitree-joint-torque-thermal-budget-sim).
- **Clamp 50 Hz foot-slip velocity & spacing for live stages**: Run single-host wired 50 Hz playback with `>= 0.45 m` inter-robot clearance on **G1 / R1** (note: **H1-2 / H2 / H2-X** are research/static only, never stage dancers). Lint timelines offline with [unitree-choreography-bpm-timeline-linter](https://github.com/guma-robots/unitree-choreography-bpm-timeline-linter).
- **Catch cooked used packs with a 3-minute load test**: Require a continuous squat-and-trot video plus BMS log; healthy packs hold cell voltage delta `<= 35 mV` under torque load with symmetric left/right knee temperatures. Check logs offline with [unitree-battery-bms-health-audit](https://github.com/guma-robots/unitree-battery-bms-health-audit).
- **Audit LeRobot / HDF5 teleop datasets before GPU training**: Catch camera-joint timestamp drift (`> 15 ms`) and dropped frames with [humanoid-daq-audit](https://github.com/guma-robots/humanoid-daq-audit).

---
Back to [`guma-unitree-devkit`](../../README.md) | [Request Direct China Export Quote (EU / UAE / SEA / AU / JP / KR)](https://goomrobot.com/en/wholesale-quote.html?utm_source=github&utm_medium=docs_troubleshooting&utm_campaign=devkit_r84_troubleshooting) | [Used Unitree Valuation (`robsbao.com`)](https://robsbao.com/en/guides/used-unitree-g1-go2-b2-valuation.html?utm_source=github&utm_medium=docs_troubleshooting&utm_campaign=devkit_r84_troubleshooting)
