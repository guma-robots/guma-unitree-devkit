"""Authoritative catalog of the github.com/guma-robots open-source engineering suite."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional

from guma_devkit.safety import is_safe_local_subdir, validate_local_directory

ORG_URL = "https://github.com/guma-robots"

ECOSYSTEM_REPOS: List[Dict[str, Any]] = [
    {
        "name": "guma-unitree-devkit",
        "command": "guma",
        "subcommands": ["catalog", "doctor", "map", "teleop", "retarget", "bench", "can", "brain-v1"],
        "license": "Apache-2.0",
        "category": "unified-cli",
        "robots": ["g1", "g1-edu", "g1-plus", "h2", "h2-x", "r1", "go2-edu", "as2-edu", "b2"],
        "url": "https://github.com/guma-robots/guma-unitree-devkit",
        "summary": "Unified pure-stdlib CLI connecting catalog, host doctor, semantic map, 6-DoF teleop, motion QA, box-carrying FSM, CAN 2.0, and brain-v1 offline validators.",
    },
    {
        "name": "unitree-sonic-quest3-teleop",
        "command": "guma teleop",
        "subcommands": ["teleop"],
        "license": "MIT",
        "category": "teleoperation",
        "robots": ["g1", "g1-edu", "h2-x"],
        "url": "https://github.com/guma-robots/unitree-sonic-quest3-teleop",
        "summary": "Serialized 6-DoF VR teleop frame bridge, strict Boolean dead-man/E-stop latching, finite velocity guard, and declarative 0.90x pre-flight validator.",
    },
    {
        "name": "unitree-layered-semantic-map",
        "command": "guma map",
        "subcommands": ["map"],
        "license": "Apache-2.0",
        "category": "mapping-navigation",
        "robots": ["g1", "g1-edu", "go2-edu", "as2-edu", "b2"],
        "url": "https://github.com/guma-robots/unitree-layered-semantic-map",
        "summary": "Open 9-layer semantic map JSON Schema (L1-L9), finite geometry validator, road-graph integrity checker, geofence audit, and offline HTML5 viewer.",
    },
    {
        "name": "humanoid-motion-retarget-cluster",
        "command": "guma retarget",
        "subcommands": ["retarget"],
        "license": "Apache-2.0",
        "category": "motion-qa",
        "robots": ["g1", "g1-edu", "h2", "h2-x", "r1"],
        "url": "https://github.com/guma-robots/humanoid-motion-retarget-cluster",
        "summary": "Descriptor-level 0.90x kinematic QA gate (--strict CI), pure-Python motion clustering, and static HTML5 Canvas cluster plot.",
    },
    {
        "name": "unitree-embodied-brain-v1",
        "command": "guma brain-v1",
        "subcommands": ["brain-v1"],
        "license": "AGPL-3.0",
        "category": "skill-orchestration",
        "robots": ["g1", "g1-edu", "h2", "h2-x"],
        "url": "https://github.com/guma-robots/unitree-embodied-brain-v1",
        "summary": "Historical v1.0 single-robot skill registry, JSON Schema tool exporter, read-only & unconditional E-stop safety executor, and offline supervisor skeleton.",
    },
    {
        "name": "unitree-box-carrying-bench",
        "command": "guma bench",
        "subcommands": ["bench"],
        "license": "Apache-2.0",
        "category": "loco-manipulation",
        "robots": ["g1", "g1-edu", "h2-x"],
        "url": "https://github.com/guma-robots/unitree-box-carrying-bench",
        "summary": "Deterministic 7-state humanoid box-carrying FSM scaffold (approach..place + unconditional safe_abort), G1/H2-X reach/payload QA guard, and offline replay evaluator.",
    },
    {
        "name": "dexhand-can-protocol-tools",
        "command": "guma can",
        "subcommands": ["can"],
        "license": "MIT",
        "category": "diagnostics",
        "robots": ["g1-edu", "h2-x"],
        "url": "https://github.com/guma-robots/dexhand-can-protocol-tools",
        "summary": "Pure-Python 11-bit/29-bit CAN 2.0 frame codec, SMBus CRC-8 (0x07) integrity checker, and offline SocketCAN candump diagnostic CLI for complete G1/H2 EDU labs.",
    },
]


def query_catalog(
    robot: Optional[str] = None,
    license_filter: Optional[str] = None,
    workspace: Optional[Path] = None,
) -> Dict[str, Any]:
    """Filter the open-source ecosystem catalog and optionally detect local sibling checkouts."""
    robot_norm = (robot or "").strip().lower()
    lic_norm = (license_filter or "").strip().lower()
    ws = validate_local_directory(workspace) if workspace is not None else None

    matched: List[Dict[str, Any]] = []
    for item in ECOSYSTEM_REPOS:
        if robot_norm and not any(robot_norm == r or robot_norm in r for r in item["robots"]):
            continue
        if lic_norm and item["license"].lower() != lic_norm:
            continue
        row = dict(item)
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
