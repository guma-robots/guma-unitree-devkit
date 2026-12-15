# Read-Only State Monitor: `unitree_sdk2_python` (Unitree G1 / Go2)

Minimal **read-only** `rt/lowstate` telemetry subscriber and heartbeat/thermal watchdog template built for official [`unitree_sdk2_python`](https://github.com/unitreerobotics/unitree_sdk2_python). Never writes `LowCmd_` motor frames.

## 1. Zero-Dependency Offline Watchdog Simulation

```bash
python3 recipes/sdk2_g1_state_monitor/g1_go2_state_monitor.py --simulate --robot g1
```

## 2. Live Read-Only Telemetry on an EDU Robot

> **Supported Environments & `cyclonedds==0.10.2` Prerequisite**:
> - **Recipe target**: Offline `--simulate` runs on Python `3.10+` across Linux/macOS/Windows; live DDS telemetry requires an **EDU** tier Unitree robot (`AIR`/`PRO` consumer tiers do not expose SDK2) connected over wired Ethernet on Linux (`Python 3.10+`).
> - **Upstream wheel availability**: `unitree_sdk2_python` pins `cyclonedds==0.10.2`, whose PyPI wheels cover select targets up to CPython `3.10` (no Linux `aarch64` or CPython `3.11+` wheels). On platforms without matching wheels, build native CycloneDDS `0.10.2` first and export `CYCLONEDDS_HOME` / `CMAKE_PREFIX_PATH` per [unitree_sdk2_python#installation](https://github.com/unitreerobotics/unitree_sdk2_python#installation).

```bash
git clone https://github.com/unitreerobotics/unitree_sdk2_python.git
pip install -e unitree_sdk2_python

# Replace eth0 with your robot-facing Ethernet interface
python3 recipes/sdk2_g1_state_monitor/g1_go2_state_monitor.py --robot g1 --iface eth0 --watchdog-ms 100 --duration-s 10
```

---

## Companion Open-Source Ecosystem & Online Workbenches

- **Zero-Login Online Workbenches**: [Robots Studio](https://www.lllrobots.com/studio-demo/) · [Motion Studio](https://www.lllrobots.com/motion-demo/) · [DAQ Center](https://www.lllrobots.com/daq-demo/)
- **Open Tools & Benchmark Data**: [`humanoid-daq-audit`](https://github.com/guma-robots/humanoid-daq-audit) (Episode QA) · [`awesome-unitree-robotics`](https://github.com/guma-robots/awesome-unitree-robotics) (Curated Index) · [Hugging Face `zbr/unitree-sim2real-preflight-bench`](https://huggingface.co/datasets/zbr/unitree-sim2real-preflight-bench)
- **Hardware & Fleet Sourcing**: [GUMA Robots](https://www.lllrobots.com/) · [GoomRobot](https://goomrobot.com/) · [Robsbao](https://robsbao.com/)
