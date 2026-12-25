# Unitree 4D LiDAR L2 SLAM Drift, Extrinsics Flip & UN38.3 Battery Shipping / Rental Notes (G1, Go2, As2, B2)

When a Unitree Go2 EDU, As2, B2, or G1 EDU map starts twisting on flat corridors—or a lab shipment stalls at air-freight customs—the root cause is usually one of four concrete setup or compliance misses rather than a dead sensor.

## 1. `point_lio_unilidar` or Fast-LIO Map Twisting Within 20 Meters

**Symptom**: The point cloud looks clean while the robot stands still, then the corridor bends 15–30 degrees during the first turn and relocalization never converges.

**What actually breaks**:
1. **LiDAR-to-IMU extrinsic frame mismatch**: The Unitree 4D LiDAR L2 uses a hemispherical scan pattern mounted at an incline on Go2, B2, and G1 chest/head brackets. Copying a Go2 L1 config onto an L2—or ignoring the physical pitch angle of a third-party payload mount—rotates gravity into the wrong axis.
2. **Host clock drift between Orin and LiDAR UDP packets**: If your onboard Jetson Orin or external laptop runs without `chrony` sync and the clock delta exceeds `20 ms`, IMU pre-integration lags behind scan deskewing.
3. **UDP packet loss on shared Ethernet**: Running `unilidar_sdk2` alongside `unitree_sdk2` and RGB-D streams over a 100 Mbps dongle drops LiDAR scan lines silently.

**Quick bench fix**:
```bash
# Confirm gigabit link and zero ring-buffer drops on the robot NIC
ethtool eth0 | grep -E "Speed|Link detected"
sudo sysctl -w net.core.rmem_max=26214400 net.core.rmem_default=26214400

# Verify IMU gravity vector while robot is parked on level ground (~9.81 m/s^2 on Z)
ros2 topic echo /unilidar/imu --once
```
- Before walking the robot, verify the parked `/unilidar/imu` linear acceleration points along the expected Z axis (`~9.81 m/s^2`, or `-9.81` depending on your `point_lio` convention) and matches the bracket pitch in your YAML `extrinsic_R` matrix.
- Keep LiDAR UDP on wired Gigabit Ethernet (`192.168.123.x` subnet) instead of Wi-Fi AP mode.
- You can inspect multi-layer SLAM maps and Nav2 waypoint exports in the browser (no login) inside [**Robots Studio 3D Sandbox**](https://www.lllrobots.com/studio-demo/?utm_source=github&utm_medium=troubleshooting_ts4&utm_campaign=guma-unitree-devkit).

## 2. Buying or Renting for SLAM vs. Outdoor Inspection: Trim Boundaries

Before signing a PO or short-term rental contract, verify the exact SKU against what your team actually needs to run:

| Model / Trim | Low-Level `unitree_sdk2` | Environment / Show Boundary | Typical Use |
|---|---|---|---|
| **Go2 AIR / PRO** | Locked out (`rt/lowcmd` unavailable) | Indoor / dry pavement demo | Teleop demo only; do not buy for custom RL or C++ low-level dev |
| **Go2 EDU / As2 / G1 EDU** | Open (`unitree_sdk2` + ROS 2) | Lab / indoor / light outdoor (`As2` `IP54`) | Custom RL, SLAM, Nav2, and manipulation benches |
| **B2 / B2-W / Go2-W** | Open (`EDU` / industrial config) | `IP67` weatherproof only (`!= B2-Ex`) | Rain, dust, and utility patrol; Zone 1/2 explosive atmospheres require certified **`B2-Ex`** |
| **G1 / R1 vs. H1-2 / H2 / H2-X** | Open on EDU tiers | Stage choreography runs on **G1 / R1** only | **`H1-2 / H2 / H2-X`** are research & static display only (no stage dance) |

## 3. UN38.3 Lithium Battery Air Freight & Pre-Owned Pack Verification

Airlines reject Unitree robot shipments most often because battery paperwork or pack state fails IATA checks:

1. **Paperwork required before booking air freight**: Match the exact battery model serial family to a valid **UN38.3 test summary**, **MSDS**, and **1.2 m drop-test report**. Never ship loose spare packs undeclared inside a flight case.
2. **State of Charge (SoC) cap**: Discharge packs to **`<= 30%` SoC** before air-freight handover (for EXW, FOB, or DDP shipments from China to the EU, UAE, Saudi Arabia, Singapore, Malaysia, Thailand, Australia, New Zealand, Japan, South Korea, and Latin America).
3. **Used or rental-return pack health**: A resting voltage readout hides worn cells. During a pre-shipment bench check, log a **3-minute continuous load run** and require max cell voltage delta **`<= 35 mV`** plus cycle count matching the serial sticker.

## 4. Next Step: 1-Unit New Export vs. 48-Pt Checked Used

- **New 1-Unit Demo or Multi-Unit Fleet Export (EXW / FOB / DDP with UN38.3 docs)**: [Quote & Export Calculator (`goomrobot.com`)](https://goomrobot.com/en/wholesale-quote.html?utm_source=github&utm_medium=troubleshooting_ts4&utm_campaign=guma-unitree-devkit) · [3-Field Direct Desk (`lllrobots.com`)](https://www.lllrobots.com/en/contact.html?utm_source=github&utm_medium=troubleshooting_ts4&utm_campaign=guma-unitree-devkit)
- **48-Pt Checked Pre-Owned Units (3-Min Load BMS Log & Serial Video)**: [48-Point Video Inspection (`robsbao.com`)](https://robsbao.com/en/guides/48-point-video-inspection.html?utm_source=github&utm_medium=troubleshooting_ts4&utm_campaign=guma-unitree-devkit) · [EU CE / VAT / DDP Import Guide (`robsbao.com`)](https://robsbao.com/en/guides/eu-ce-vat-ddp-robot-import.html?utm_source=github&utm_medium=troubleshooting_ts4&utm_campaign=guma-unitree-devkit)
- **Direct Engineering Line**: WhatsApp [`+86 199 0379 9558`](https://wa.me/8619903799558?text=Hi%20GUMA%2C%20I%27d%20like%20a%202026%20Unitree%20EXW%2FDDP%20or%2048-pt%20used%20quote.) · CN New `400-160-6010` · Pre-Owned `400-110-1606`
