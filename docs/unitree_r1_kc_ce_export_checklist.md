# Unitree R1 Hardware SKU & UN38.3 / KC / CE Export Pre-Flight Checklist

Practical engineering checklist for labs, integrators, and fleet buyers ordering or shipping **Unitree R1 AIR / Basic / EDU / R1-A5 / R1-A7** units across South Korea, the EU, Singapore, and the Middle East.

## 1. R1 Trim & `unitree_sdk2py` Hardware Check

Confirm the exact SKU on the purchase order before shipping, because consumer trims do not expose low-level `rt/lowcmd` joint control.

| Trim / Variant | Mechanical Envelope | Control / SDK2 Boundary | Pre-Shipment Hardware Gate |
|---|---|---|---|
| **R1 AIR / R1 Basic** | Entry humanoid (`24-26 DoF` base) | High-level locomotion presets only; no full low-level `rt/lowcmd` SDK2 write access | Verify firmware boot, IMU zero, and wired RJ45 link on `192.168.123.x/24` |
| **R1 EDU** | Research humanoid (`26+ DoF` configurable) | Supports `unitree_sdk2py` + Eclipse CycloneDDS `0.10.2` low-level development | Pin wired NIC XML (`500ms` lease), run `diagnose` read-only state probe before crating |
| **R1-A5 / R1-A7** | Upper-body 5-DoF / 7-DoF bimanual arm variants | Requires explicit URDF / arm-SDK hash verification and camera-to-wrist calibration check | Record left/right arm encoder zeroing, gripper open/close cycle, and e-stop cut test |

## 2. UN38.3 Air-Freight & Battery Safety Gate

Lithium-ion robot packs require documented air-transport compliance before carrier pickup.

| Check Item | Target Requirement | Rejection Trigger |
|---|---|---|
| **UN38.3 Test Summary** | Valid UN38.3 report matching the exact battery pack part number | Generic report with mismatched Wh rating or cell code |
| **Shipping State of Charge (SOC)** | Pack discharged to `<= 30% SOC` prior to air handover (IATA DGR) | Units packed above `30% SOC` or showing cell voltage delta `> 30 mV` |
| **MSDS & Outer Crate Labels** | Current-year MSDS, Class 9 UN3480 / UN3481 labels, shock/tilt seals | Missing UN label or unpadded battery latch inside flight case |
| **BMS SOH Baseline (Used Units)** | BMS State of Health `>= 88%` with logged charge cycle count | Swollen pack, locked BMS fault code, or unverified cycle history |

## 3. South Korea KC & EU CE / RoHS Customs Alignment

Customs holds typically come from charger certification gaps or incomplete HS-code technical sheets rather than the robot frame itself.

| Destination | Mandatory Pre-Clearance Document Pack | Engineering Notes |
|---|---|---|
| **South Korea (KC)** | Power-adapter KC mark / EMC-RF test scope + Korean importer authorization + UN38.3 | Clarify per-batch demo vs commercial resale KC scope before booking `100`-unit batches |
| **EU / UK (CE & UKCA)** | CE Machinery / EMC / RED DoC + RoHS material sheet + `AC 230V` cord set | Verify emergency-stop loop documentation and rated charger input voltage |
| **Singapore / UAE (DDP)** | Commercial invoice with exact SKU weight/dimensions + battery declaration + E-stop log | Confirm local importer EOR coverage when quoting Delivered Duty Paid (DDP) |

## 4. Pre-Shipment Software & Bench Verification Commands

Run these read-only checks on the factory test floor or receiving bench before signing acceptance:

```bash
# 1. Inspect SDK2 / CycloneDDS host binding and 500ms lease template
python3 -m guma_unitree_devkit.cli catalog

# 2. If evaluating a pre-owned R1 / G1 / Go2 unit, run the 48-point audit checklist
# https://github.com/guma-robots/unitree-used-inspection-cli
```

## 5. Official Engineering & Inspection Desks

- **New R1 / R1-A Fleet Quotes (EXW / FOB / DDP · Shanghai GUMA Robotics Co., Ltd. · 400-160-6010)**: [Unitree R1 Series Specs](https://www.lllrobots.com/products/r1-7a.html?utm_source=github&utm_medium=r1_export_checklist&utm_campaign=guma-unitree-devkit) · [Korea R1 Bulk Desk (`한국어`)](https://www.lllrobots.com/ko/products.html?utm_source=github&utm_medium=r1_export_checklist&utm_campaign=guma-unitree-devkit) · [Contact (`hi@lllrobots.com`)](mailto:hi@lllrobots.com?subject=Unitree+R1+Export+Checklist+Inquiry)
- **48-Point Used Inspection & Valuation (JiFuBao / Guangzhou Xiawa Technology Co., Ltd. · 400-110-1606)**: [48-Point Video Inspection Guide](https://robotandpet.com/en/guides/48-point-video-inspection.html?utm_source=github&utm_medium=r1_export_checklist&utm_campaign=guma-unitree-devkit) · WhatsApp [`+86 199 0379 9558`](https://wa.me/8619903799558?text=Hi%20I%20read%20unitree_r1_kc_ce_export_checklist%20and%20need%20R1%20export%20or%2048pt%20inspection%20support) · [`hello@info.robotandpet.com`](mailto:hello@info.robotandpet.com?subject=Unitree+R1+48pt+Used+Quote)
