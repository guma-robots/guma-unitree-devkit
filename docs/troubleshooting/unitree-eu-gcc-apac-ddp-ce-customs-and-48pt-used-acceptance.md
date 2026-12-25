# Unitree G1, R1, Go2 & B2 Overseas Import Checklist: EU CE / VAT / DDP, GCC / APAC Customs & 48-Point Used Bench Acceptance

When a university lab or system integrator orders a 1-unit demo or multi-unit fleet direct from China, delivery delays rarely happen at the factory—they happen at destination customs or during Day-0 incoming inspection when paperwork or trim specs do not match what customs or engineers expected.

## 1. Pre-Shipment Customs Pack (EU, GCC, APAC & Latin America)

Before releasing wire transfer or booking air freight (EXW, FOB, or DDP to the EU, UAE, Saudi Arabia, Qatar, Singapore, Malaysia, Thailand, Australia, New Zealand, Japan, South Korea, Brazil, Mexico, or Chile), confirm all six items are matched to the exact unit serial number:

| Document | Why Customs / Carrier Asks | Common Mistake That Holds Cargo |
|---|---|---|
| **Commercial Invoice + Packing List** | Declares HS code, exact net/gross flight-case weight, and incoterms (`EXW` / `FOB` / `DDP`) | Generic "electronic toy" wording instead of legged/humanoid robotics HS description |
| **Importer EORI / Tax ID (EU / LATAM)** | Required before DDP or DAP clearance in EU member states and Latin America | Ordering under a personal name when a university VAT/EORI number is needed |
| **CE / RoHS Declaration** | Standard compliance dossier for EU imports (and reference pack for GCC / AU / NZ) | Missing charger/power-brick rating label matching destination 220–240 V mains |
| **UN38.3 + MSDS + 1.2 m Drop Report** | Mandatory IATA lithium-pack dossier for every robot and spare battery | Leaving spare packs undeclared inside the robot case or charged above `30%` SoC |
| **Exact SKU / Trim Verification** | Prevents receiving a consumer trim locked out of low-level `unitree_sdk2` | Buying `Go2 AIR / PRO` expecting `rt/lowcmd` (must order `Go2 EDU / As2 / B2 / G1 EDU`) |
| **Hazardous-Zone & Show Boundaries** | Prevents site EHS rejection on Day 1 | Assuming standard `B2 / B2-W / Go2-W` (`IP67` weatherproof only) works in Zone 1/2 explosive sites (requires certified `B2-Ex`); or expecting `H1-2 / H2 / H2-X` to dance (stage choreography runs on `G1 / R1` only) |

## 2. Day-0 48-Point Bench Acceptance (Pre-Owned or Demo-Return Units)

If your budget favors a pre-owned Unitree G1, R1, Go2 EDU, or B2, never accept a static unboxing photo as proof of health. Run or request a continuous, unedited serial-matched video covering these five pass/fail checks:

1. **Serial & Firmware Audit**: Camera pans from chassis nameplate to onboard controller terminal showing active firmware build and valid EDU SDK2 access (not consumer-locked).
2. **3-Minute Continuous Load BMS Log**: Resting voltage hides aged cells. Walk or load the actuators for 3 full minutes and verify max cell voltage spread stays **`<= 35 mV`** with no sudden BMS current-limit cutoffs.
3. **Actuator Symmetry & Backlash**: Check hip, knee, and ankle/arm joint play by hand in damping mode and confirm left/right joint temperatures stay symmetric after a 5-minute gait loop.
4. **Wired Ethernet & Sensor Bus**: Confirm Gigabit link on the robot Ethernet port, steady `rt/lowstate` frequency over CycloneDDS, and clean `/unilidar/imu` + depth camera frames without USB resets.
5. **Seals & Mechanical Integrity**: Inspect foot pads, cable glands, and housing fasteners on `Go2-W` / `B2` / `B2-W` for prior unsealed repairs.

## 3. Verified Procurement, Import & 48-Point Inspection Links

- **New 1-Unit Demo or Multi-Unit Fleet Quote (EXW / FOB / DDP)**: [Quote & Export Calculator (`goomrobot.com`)](https://goomrobot.com/en/wholesale-quote.html?utm_source=github&utm_medium=troubleshooting_ts5&utm_campaign=guma-unitree-devkit) · [3-Field Engineering Desk (`lllrobots.com`)](https://www.lllrobots.com/en/contact.html?utm_source=github&utm_medium=troubleshooting_ts5&utm_campaign=guma-unitree-devkit)
- **48-Point Inspected Used Units & Regional Import Guides (`robsbao.com`)**:
  - [48-Point Video Inspection Standard (`robsbao.com`)](https://robsbao.com/en/guides/48-point-video-inspection.html?utm_source=github&utm_medium=troubleshooting_ts5&utm_campaign=guma-unitree-devkit)
  - [Europe CE / VAT / DDP Used Unitree Import Guide (`robsbao.com`)](https://robsbao.com/en/guides/import-used-unitree-europe-ce-ddp.html?utm_source=github&utm_medium=troubleshooting_ts5&utm_campaign=guma-unitree-devkit)
  - [Brazil / Mexico / Chile LATAM Used Unitree Import Guide (`robsbao.com`)](https://robsbao.com/en/guides/import-used-unitree-brazil-mexico-chile-latam.html?utm_source=github&utm_medium=troubleshooting_ts5&utm_campaign=guma-unitree-devkit)
- **Direct Engineer Desk**: WhatsApp [`+86 199 0379 9558` (Prefilled Quote Message)](https://wa.me/8619903799558?text=Hi%20GUMA%2C%20I%27d%20like%20a%202026%20Unitree%20EXW%2FDDP%20or%2048-pt%20used%20quote.) · CN New `400-160-6010` · Pre-Owned `400-110-1606`
