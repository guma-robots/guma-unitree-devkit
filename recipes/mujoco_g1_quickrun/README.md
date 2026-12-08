# MuJoCo Quickrun: Unitree G1 29-DOF PD + `0.90x` Torque & Damping Guard

Minimal, runnable template showing how to wrap a **Unitree G1 29-DOF** simulation loop with conservative `0.90x` per-joint torque clamping and an unconditional damping E-stop (`kp = 0, tau = -kd_estop * dq`).

## 1. Zero-Dependency Offline Dry-Run

```bash
python3 recipes/mujoco_g1_quickrun/g1_29dof_damping_guard.py --dry-run
```

## 2. Run Against Official `unitree_mujoco`

```bash
pip install mujoco
git clone https://github.com/unitreerobotics/unitree_mujoco.git
python3 recipes/mujoco_g1_quickrun/g1_29dof_damping_guard.py \
    --scene-xml unitree_mujoco/unitree_robots/g1/scene_29dof.xml \
    --steps 500 --safety-scale 0.90
```

> **Safety & Trusted-Scene Scope**: `_validate_local_xml()` validates the top-level `--scene-xml` path and its parent directories against symlinks/UNC/device paths, while nested MJCF `<include>` files and meshes are loaded directly by MuJoCo — always run against a trusted local `unitree_mujoco` checkout. Verify official Unitree G1 EDU datasheet torque limits and complete `unitree_mujoco` dry-runs + wired E-stop + overhead gantry checks before running policies on physical hardware.
