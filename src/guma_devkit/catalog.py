"""Authoritative catalog of all 10 flagship code repositories under github.com/guma-robots."""

from __future__ import annotations

from pathlib import Path
from types import MappingProxyType
from typing import Any, Dict, List, Mapping, Optional, Tuple

from guma_devkit.safety import is_safe_local_subdir, validate_local_directory

ORG_URL = "https://github.com/guma-robots"

ECOSYSTEM_REPOS: Tuple[Mapping[str, Any], ...] = (
    MappingProxyType({
        "name": "guma-unitree-devkit",
        "version": "1.4.0",
        "command": "guma",
        "bundled_command": "guma",
        "companion_command": None,
        "subcommands": ("catalog", "doctor", "map", "teleop", "retarget", "bench", "can", "brain-v1", "mission", "sim2real"),
        "license": "Apache-2.0",
        "category": "unified-cli",
        "robots": ("g1", "g1-edu", "g1-plus", "h2", "h2-x", "r1", "go2-edu", "go2-w", "as2-edu", "as2-w", "b2", "b2-ex"),
        "url": "https://github.com/guma-robots/guma-unitree-devkit",
        "summary": "Unified pure-stdlib CLI connecting catalog, doctor, single-plane 9-layer semantic map validation & 2D point-path A* routing (L5/L7), synthetic 127.0.0.1 UDP loopback teleop watchdog demo, motion QA, box-carrying FSM, CAN 2.0, brain-v1, quadruped mission, and Sim2Real checks.",
    }),
    MappingProxyType({
        "name": "unitree-sim2real-preflight-bench",
        "version": "2.1.0",
        "command": "guma sim2real",
        "bundled_command": "guma sim2real",
        "companion_command": "unitree-sim2real",
        "subcommands": ("sim2real",),
        "license": "Apache-2.0",
        "category": "sim2real-preflight",
        "robots": ("g1", "g1-edu", "g1-plus", "h2", "h2-x", "r1", "r1-7a", "go2-edu", "b2", "b2-ex"),
        "url": "https://github.com/guma-robots/unitree-sim2real-preflight-bench",
        "summary": "Standalone companion repo for CycloneDDS Doctor, Isaac Lab 3.0, MuJoCo, and unitree_sdk2 alignment (including G1, H2-X, and R1 / R1-7a); bundled `guma sim2real` runs offline joint bijection, 0.90x PD/torque, Hz decimation, quaternion remap, and gantry checklist validation.",
    }),
    MappingProxyType({
        "name": "unitree-quadruped-inspection-mission",
        "version": "2.1.0",
        "command": "guma mission",
        "bundled_command": "guma mission",
        "companion_command": "unitree-inspection-mission",
        "subcommands": ("mission",),
        "license": "Apache-2.0",
        "category": "industrial-inspection",
        "robots": ("b2", "b2-ex", "as2-w", "go2-w"),
        "url": "https://github.com/guma-robots/unitree-quadruped-inspection-mission",
        "summary": "Standalone companion repo (`unitree-inspection-mission` CLI) for industrial quadruped inspection missions; bundled `guma mission` validates B2/B2-Ex/As2-W/Go2-W waypoint closure, 2D hazard geofences, and E-stop checks.",
    }),
    MappingProxyType({
        "name": "unitree-app-bridge-sdk",
        "version": "1.0.0",
        "command": "unitree-app-bridge",
        "bundled_command": None,
        "companion_command": "unitree-app-bridge",
        "subcommands": (),
        "license": "Apache-2.0",
        "category": "control-bridge",
        "robots": ("g1", "g1-edu", "g1-plus", "h2", "h2-x", "go2-edu", "b2"),
        "url": "https://github.com/guma-robots/unitree-app-bridge-sdk",
        "summary": "Standalone companion repo (`unitree-app-bridge` CLI): clean-room offline app-to-robot control bridge protocol, telemetry trust-invalidation gate, and unconditional damping stop guard.",
    }),
    MappingProxyType({
        "name": "guma-motion-studio",
        "version": "1.1.0",
        "command": "guma teleop",
        "bundled_command": "guma teleop",
        "companion_command": "guma-motion-studio",
        "subcommands": ("teleop",),
        "license": "Apache-2.0",
        "category": "teleoperation",
        "robots": ("g1", "g1-edu", "h2-x"),
        "url": "https://github.com/guma-robots/guma-motion-studio",
        "summary": "Companion flagship repo (`guma-motion-studio`) for 50 Hz whole-body motion orchestration, seam continuity auditing, and low-latency control loops. Bundled `guma teleop` provides snapshot validation and a synthetic 127.0.0.1 UDP loopback watchdog demo.",
    }),
    MappingProxyType({
        "name": "unitree-layered-semantic-map",
        "version": "1.1.0",
        "command": "guma map",
        "bundled_command": "guma map",
        "companion_command": "unitree-semantic-map",
        "subcommands": ("map",),
        "license": "Apache-2.0",
        "category": "mapping-navigation",
        "robots": ("g1", "g1-edu", "go2-edu", "as2-edu", "b2"),
        "url": "https://github.com/guma-robots/unitree-layered-semantic-map",
        "summary": "Standalone companion repo (`unitree-semantic-map` CLI): 9-layer semantic map schema, multi-floor v1.1.0 routing, and offline HTML5 viewer. Bundled `guma map` validates single-plane L1-L9 maps and plans 2D point-path A* routes avoiding L7 keep-out polygons.",
    }),
    MappingProxyType({
        "name": "humanoid-motion-retarget-cluster",
        "version": "1.0.0",
        "command": "guma retarget",
        "bundled_command": "guma retarget",
        "companion_command": "motion-cluster-cli",
        "subcommands": ("retarget",),
        "license": "Apache-2.0",
        "category": "motion-qa",
        "robots": ("g1", "g1-edu", "h2", "h2-x", "r1"),
        "url": "https://github.com/guma-robots/humanoid-motion-retarget-cluster",
        "summary": "Standalone companion repo (`motion-cluster-cli` CLI) for motion clustering and Canvas plots; bundled `guma retarget` runs descriptor-level 0.90x kinematic QA checks.",
    }),
    MappingProxyType({
        "name": "unitree-embodied-brain-v1",
        "version": "1.0.0",
        "command": "guma brain-v1",
        "bundled_command": "guma brain-v1",
        "companion_command": "unitree-brain-v1",
        "subcommands": ("brain-v1",),
        "license": "AGPL-3.0",
        "category": "skill-orchestration",
        "robots": ("g1", "g1-edu", "h2", "h2-x"),
        "url": "https://github.com/guma-robots/unitree-embodied-brain-v1",
        "summary": "Standalone companion repo (`unitree-brain-v1` CLI) for single-robot skill registry & tool export; bundled `guma brain-v1` audits skill execution plans with read-only and E-stop guards.",
    }),
    MappingProxyType({
        "name": "unitree-box-carrying-bench",
        "version": "1.0.0",
        "command": "guma bench",
        "bundled_command": "guma bench",
        "companion_command": "box-carry-bench",
        "subcommands": ("bench",),
        "license": "Apache-2.0",
        "category": "loco-manipulation",
        "robots": ("g1", "g1-edu", "h2-x"),
        "url": "https://github.com/guma-robots/unitree-box-carrying-bench",
        "summary": "Standalone companion repo (`box-carry-bench` CLI) for 7-state humanoid box-carrying FSM benchmarks; bundled `guma bench` evaluates replay traces and G1/H2-X reach/payload QA limits.",
    }),
    MappingProxyType({
        "name": "dexhand-can-protocol-tools",
        "version": "1.0.0",
        "command": "guma can",
        "bundled_command": "guma can",
        "companion_command": "dexhand-can-cli",
        "subcommands": ("can",),
        "license": "MIT",
        "category": "diagnostics",
        "robots": ("g1-edu", "h2-x"),
        "url": "https://github.com/guma-robots/dexhand-can-protocol-tools",
        "summary": "Standalone companion repo (`dexhand-can-cli` CLI) for CAN 2.0 frame codecs; bundled `guma can` diagnoses offline SocketCAN candump logs with SMBus CRC-8 (0x07) and heartbeat gap checks.",
    }),
)


def query_catalog(
    robot: Optional[str] = None,
    license_filter: Optional[str] = None,
    workspace: Optional[Path] = None,
) -> Dict[str, Any]:
    """Filter the 10-repo open-source ecosystem catalog and optionally detect local sibling checkouts."""
    robot_norm = (robot or "").strip().lower()
    lic_norm = (license_filter or "").strip().lower()
    ws = validate_local_directory(workspace) if workspace is not None else None

    matched: List[Dict[str, Any]] = []
    for item in ECOSYSTEM_REPOS:
        if robot_norm and not any(robot_norm == r or robot_norm in r for r in item["robots"]):
            continue
        if lic_norm and item["license"].lower() != lic_norm:
            continue
        row: Dict[str, Any] = {
            "name": item["name"],
            "version": item["version"],
            "command": item["command"],
            "bundled_command": item["bundled_command"],
            "companion_command": item["companion_command"],
            "subcommands": list(item["subcommands"]),
            "license": item["license"],
            "category": item["category"],
            "robots": list(item["robots"]),
            "url": item["url"],
            "summary": item["summary"],
        }
        if ws is not None:
            row["local_present"] = is_safe_local_subdir(ws, item["name"])
        matched.append(row)

    return {
        "schema": "guma_devkit_catalog/1.0",
        "organization": ORG_URL,
        "filters": {"robot": robot_norm or None, "license": lic_norm or None},
        "workspace_checked": ws.name if ws is not None else None,
        "count": len(matched),
        "repositories": matched,
    }
