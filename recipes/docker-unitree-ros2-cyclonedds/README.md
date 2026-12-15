# Docker Quickstart: Unitree ROS 2 Humble (`rmw_cyclonedds_cpp` + `cyclonedds`)

One-command Linux dev environment for **Unitree G1 / Go2 / As2-W / B2** secondary development — pre-configured with ROS 2 Humble's distribution `ros-humble-rmw-cyclonedds-cpp` RMW wrapper and underlying `cyclonedds` library, explicit UDP NIC binding, a multi-stage built `guma` CLI wheel, and `guma doctor` verification.

## 1. Check Your Robot-Facing Ethernet Interface

```bash
ip -br link
```

Edit `cyclonedds.xml` and replace `eth0` with your wired Ethernet NIC connected to the Unitree robot (for example `enp3s0` or `enx...`).

## 2. Validate Your CycloneDDS XML Before Launching

```bash
guma doctor --dds-xml recipes/docker-unitree-ros2-cyclonedds/cyclonedds.xml --strict
```

## 3. Start the Dev Container

```bash
cd recipes/docker-unitree-ros2-cyclonedds
docker compose up -d --build
docker compose exec unitree-dev bash
```

Inside the container, verify ROS 2 + CycloneDDS alignment:

```bash
source /opt/ros/humble/setup.bash
guma doctor --dds-xml /etc/cyclonedds/cyclonedds.xml --strict
ros2 topic list
```

> **Middleware Version & Reproducibility Note**: This `Dockerfile` is a local development template that installs ROS 2 Humble's distribution `ros-humble-rmw-cyclonedds-cpp` RMW wrapper (e.g. `1.3.x`) together with its underlying `cyclonedds` library package (Humble's `0.10.x` series, e.g. `0.10.5`) on official mutable base tags. For immutable CI/production builds, pin both `FROM ...@sha256:<digest>` digests and APT package versions. If your `unitree_ros2` C++ workspace requires exact `0.10.2` ABI pinning for the underlying **CycloneDDS library**, build `cyclonedds` `tags/0.10.2` from `https://github.com/eclipse-cyclonedds/cyclonedds` in a colcon underlay before building `unitree_ros2`.

---

## Companion Open-Source Ecosystem & Online Workbenches

- **Zero-Login Online Workbenches**: [Robots Studio](https://www.lllrobots.com/studio-demo/) · [Motion Studio](https://www.lllrobots.com/motion-demo/) · [DAQ Center](https://www.lllrobots.com/daq-demo/)
- **Open Tools & Benchmark Data**: [`humanoid-daq-audit`](https://github.com/guma-robots/humanoid-daq-audit) (Episode QA) · [`awesome-unitree-robotics`](https://github.com/guma-robots/awesome-unitree-robotics) (Curated Index) · [Hugging Face `zbr/unitree-sim2real-preflight-bench`](https://huggingface.co/datasets/zbr/unitree-sim2real-preflight-bench)
- **Hardware & Fleet Sourcing**: [GUMA Robots](https://www.lllrobots.com/) · [GoomRobot](https://goomrobot.com/) · [Robsbao](https://robsbao.com/)
