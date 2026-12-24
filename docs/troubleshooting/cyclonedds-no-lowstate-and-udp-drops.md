# Fix: `rmw_cyclonedds_cpp` Silent `/lowstate` & 500 Hz UDP Packet Drops on Unitree G1 / Go2 EDU / R1 / B2

> **Need hardware or a browser testbed first? (1-Unit Demo to 100+ Fleet)**: [Robots Studio 3D Nav Sandbox (No Login) ->](https://www.lllrobots.com/studio-demo/?utm_source=github&utm_medium=docs_troubleshooting&utm_campaign=devkit_r84_troubleshooting) | [Direct Export Quote (EU / UAE / SEA / AU / JP / KR) ->](https://goomrobot.com/en/wholesale-quote.html?utm_source=github&utm_medium=docs_troubleshooting&utm_campaign=devkit_r84_troubleshooting) | [48-Pt Used Unitree Inspection ->](https://robsbao.com/en/guides/48-point-video-inspection.html?utm_source=github&utm_medium=docs_troubleshooting&utm_campaign=devkit_r84_troubleshooting)

## Symptom

1. `ping` to the robot Ethernet IP works, your ROS 2 Humble/Jazzy workspace builds cleanly, yet `ros2 topic hz /lowstate` prints nothing (`no new messages`).
2. Or `rt/lowstate` starts streaming, then drops frames and jitters the moment L1 / Mid-360 LiDAR point clouds turn on.

## Root Cause

- **Wrong NIC multicast binding**: When Ubuntu has Wi-Fi, `docker0`, and a wired robot link (`enp3s0` / `eth0`) up at the same time, CycloneDDS frequently routes multicast discovery out the wrong interface with zero console error.
- **Undersized Linux UDP receive buffers**: Default `net.core.rmem_max` is ~212 KB, which overflows silently under concurrent 500 Hz `lowstate` + 3D LiDAR traffic.

## Direct Fix

Pin the exact wired Ethernet interface in `cyclonedds.xml`:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<CycloneDDS xmlns="https://cdds.io/config">
  <Domain id="any">
    <General>
      <Interfaces>
        <NetworkInterface name="enp3s0" priority="default" multicast="default" />
      </Interfaces>
      <AllowMulticast>default</AllowMulticast>
    </General>
    <Internal>
      <SocketReceiveBufferSize min="10MB" />
    </Internal>
  </Domain>
</CycloneDDS>
```

Export the config and raise kernel UDP buffers before launching your ROS 2 node:

```bash
export RMW_IMPLEMENTATION=rmw_cyclonedds_cpp
export CYCLONEDDS_URI=file:///path/to/cyclonedds.xml
sudo sysctl -w net.core.rmem_max=2147483647
sudo sysctl -w net.core.rmem_default=67108864
ros2 topic hz /lowstate
```

Run our offline preflight checker to catch bad XML or NIC routes before powering motors: [unitree-sim2real-preflight-bench](https://github.com/guma-robots/unitree-sim2real-preflight-bench).

---
Back to [`guma-unitree-devkit`](../../README.md) | [Quote 1-Unit Demo to 100+ Fleet](https://goomrobot.com/en/wholesale-quote.html?utm_source=github&utm_medium=docs_troubleshooting&utm_campaign=devkit_r84_troubleshooting) | [Used Unitree 48-Pt Inspection (`robsbao.com`)](https://robsbao.com/en/guides/48-point-video-inspection.html?utm_source=github&utm_medium=docs_troubleshooting&utm_campaign=devkit_r84_troubleshooting)
