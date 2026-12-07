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
        "command": "guma",
        "subcommands": ("catalog", "doctor", "map", "teleop", "retarget", "bench", "can", "brain-v1", "mission", "sim2real"),
        "license": "Apache-2.0",
        "category": "unified-cli",
        "robots": ("g1", "g1-edu", "g1-plus", "h2", "h2-x", "r1", "go2-edu", "go2-w", "as2-edu", "as2-w", "b2", "b2-ex"),
        "url": "https://github.com/guma-robots/guma-unitree-devkit",
        "summary": "Unified pure-stdlib CLI connecting catalog, doctor, semantic map, 6-DoF teleop, motion QA, box-carrying FSM, CAN 2.0, brain-v1, quadruped mission, and Sim2Real pre-flight validators.",
    }),
    MappingProxyType({
        "name": "unitree-sim2real-preflight-bench",
        "command": "guma sim2real",
        "subcommands": ("sim2real",),
        "license": "Apache-2.0",
        "category": "sim2real-preflight",
        "robots": ("g1", "g1-edu", "g1-plus", "h2", "h2-x", "go2-edu", "b2", "b2-ex"),
        "url": "https://github.com/guma-robots/unitree-sim2real-preflight-bench",
        "summary": "Offline Sim2Real pre-flight validator for Isaac Lab 3.0, MuJoCo, and unitree_sdk2 configs (joint bijection, 0.90x PD gains/torque, integer Hz decimation, quaternion remap, gantry checklist).",
    }),
    MappingProxyType({
        "name": "unitree-quadruped-inspection-mission",
        "command": "guma mission",
        "subcommands": ("mission",),
        "license": "Apache-2.0",
        "category": "industrial-inspection",
        "robots": ("b2", "b2-ex", "as2-w", "go2-w"),
        "url": "https://github.com/guma-robots/unitree-quadruped-inspection-mission",
        "summary": "Industrial quadruped inspection waypoint planner, 2D/3D hazard geofence, thermal/gauge/gas report schema validator, and offline replay CLI for B2 / B2-Ex / As2-W / Go2-W.",
    }),
    MappingProxyType({
        "name": "unitree-app-bridge-sdk",
        "command": "unitree-app-bridge",
        "subcommands": (),
        "license": "Apache-2.0",
        "category": "control-bridge",
        "robots": ("g1", "g1-edu", "g1-plus", "h2", "h2-x", "go2-edu", "b2"),
        "url": "https://github.com/guma-robots/unitree-app-bridge-sdk",
        "summary": "Clean-room offline app-to-robot control bridge protocol, telemetry trust-invalidation gate, and unconditional emergency/damping stop guard.",
    }),
    MappingProxyType({
        "name": "unitree-sonic-quest3-teleop",
        "command": "guma teleop",
        "subcommands": ("teleop",),
        "license": "MIT",
        "category": "teleoperation",
        "robots": ("g1", "g1-edu", "h2-x"),
        "url": "https://github.com/guma-robots/unitree-sonic-quest3-teleop",
        "summary": "Serialized 6-DoF VR teleop frame bridge, strict Boolean dead-man/E-stop latching, finite velocity guard, and declarative 0.90x pre-flight validator.",
    }),
    MappingProxyType({
        "name": "unitree-layered-semantic-map",
        "command": "guma map",
        "subcommands": ("map",),
        "license": "Apache-2.0",
        "category": "mapping-navigation",
        "robots": ("g1", "g1-edu", "go2-edu", "as2-edu", "b2"),
        "url": "https://github.com/guma-robots/unitree-layered-semantic-map",
        "summary": "Open 9-layer semantic map JSON Schema (L1-L9), finite geometry validator, road-graph integrity checker, geofence audit, and offline HTML5 viewer.",
    }),
    MappingProxyType({
        "name": "humanoid-motion-retarget-cluster",
        "command": "guma retarget",
        "subcommands": ("retarget",),
        "license": "Apache-2.0",
        "category": "motion-qa",
        "robots": ("g1", "g1-edu", "h2", "h2-x", "r1"),
        "url": "https://github.com/guma-robots/humanoid-motion-retarget-cluster",
        "summary": "Descriptor-level 0.90x kinematic QA gate (--strict CI), pure-Python motion clustering, and static HTML5 Canvas cluster plot.",
    }),
    MappingProxyType({
        "name": "unitree-embodied-brain-v1",
        "command": "guma brain-v1",
        "subcommands": ("brain-v1",),
        "license": "AGPL-3.0",
        "category": "skill-orchestration",
        "robots": ("g1", "g1-edu", "h2", "h2-x"),
        "url": "https://github.com/guma-robots/unitree-embodied-brain-v1",
        "summary": "Historical v1.0 single-robot skill registry, JSON Schema tool exporter, read-only & unconditional E-stop safety executor, and offline supervisor skeleton.",
    }),
    MappingProxyType({
        "name": "unitree-box-carrying-bench",
        "command": "guma bench",
        "subcommands": ("bench",),
        "license": "Apache-2.0",
        "category": "loco-manipulation",
        "robots": ("g1", "g1-edu", "h2-x"),
        "url": "https://github.com/guma-robots/unitree-box-carrying-bench",
        "summary": "Deterministic 7-state humanoid box-carrying FSM scaffold (approach..place + unconditional safe_abort), G1/H2-X reach/payload QA guard, and offline replay evaluator.",
    }),
    MappingProxyType({
        "name": "dexhand-can-protocol-tools",
        "command": "guma can",
        "subcommands": ("can",),
        "license": "MIT",
        "category": "diagnostics",
        "robots": ("g1-edu", "h2-x"),
        "url": "https://github.com/guma-robots/dexhand-can-protocol-tools",
        "summary": "Pure-Python 11-bit/29-bit CAN 2.0 frame codec, SMBus CRC-8 (0x07) integrity checker, and offline SocketCAN candump diagnostic CLI for complete G1/H2 EDU labs.",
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
            "command": item["command"],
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
