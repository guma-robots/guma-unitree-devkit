"""Unified `guma` CLI entrypoint for the GUMA Robots Unitree open-source suite."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Dict, List, NoReturn, Optional

from guma_devkit import __version__
from guma_devkit.catalog import query_catalog
from guma_devkit.routing import plan_semantic_map_route
from guma_devkit.safety import InputValidationError
from guma_devkit.teleop_loopback import run_teleop_loopback_demo
from guma_devkit.validators import (
    audit_motion_descriptor,
    audit_skill_plan,
    diagnose_candump,
    evaluate_box_episode,
    run_doctor,
    validate_quadruped_mission,
    validate_semantic_map,
    validate_sim2real_preflight,
    validate_teleop_frame,
)


class StructuredArgumentParser(argparse.ArgumentParser):
    """Emit structured JSON on CLI argument errors and exit with code 2."""

    def error(self, message: str) -> NoReturn:
        payload = {
            "schema": "guma_devkit_error/1.0",
            "command": None,
            "passed": False,
            "error_code": "INVALID_CLI_ARGUMENT",
            "message": message,
        }
        print(json.dumps(payload, indent=2, ensure_ascii=True, allow_nan=False))
        raise SystemExit(2)


def _format_catalog_table(payload: Dict[str, Any]) -> str:
    lines = [
        f"GUMA Robots Open-Source Suite ({payload['organization']}) — {payload['count']} repositories",
        "",
        f"{'Repository':<34} {'Ver':<7} {'Command':<18} {'License':<11} Summary",
        "-" * 110,
    ]
    for r in payload["repositories"]:
        lines.append(
            f"{r['name']:<34} {r.get('version', '1.0.0'):<7} {r['command']:<18} {r['license']:<11} {r['summary']}"
        )
    return "\n".join(lines)


def _emit(payload: Dict[str, Any], as_json: bool, table_text: Optional[str] = None) -> None:
    if as_json or table_text is None:
        print(json.dumps(payload, indent=2, ensure_ascii=True, allow_nan=False))
    else:
        print(table_text)


def build_parser() -> argparse.ArgumentParser:
    parser = StructuredArgumentParser(
        prog="guma",
        description="GUMA Robots unified pure-stdlib CLI for Unitree workflows, 2D A* routing, synthetic loopback teleop & diagnostics.",
    )
    parser.add_argument("--version", action="version", version=f"guma-unitree-devkit {__version__}")

    sub = parser.add_subparsers(dest="subcommand", required=True)

    # 1. catalog
    p_cat = sub.add_parser("catalog", help="List and filter the github.com/guma-robots open-source suite.")
    p_cat.add_argument("--robot", default=None, help="Filter by Unitree robot slug (e.g. g1, h2, go2, as2, b2).")
    p_cat.add_argument("--license", dest="license_filter", default=None, help="Filter by SPDX license (MIT, Apache-2.0, AGPL-3.0).")
    p_cat.add_argument("--workspace", type=Path, default=None, help="Optional directory to detect locally cloned sibling repos.")
    p_cat.add_argument("--format", choices=["table", "json"], default="table", help="Output format (default: table).")

    # 2. doctor
    p_doc = sub.add_parser("doctor", help="Run read-only offline Python / ROS 2 / CycloneDDS 0.10.2 host diagnostics.")
    p_doc.add_argument("--dds-xml", type=Path, default=None, help="Path to a CycloneDDS 0.10.2 XML configuration to validate.")
    p_doc.add_argument("--workspace", type=Path, default=None, help="Optional directory to check for sibling GUMA repos.")
    p_doc.add_argument("--strict", action="store_true", help="Exit 1 if any diagnostic check fails.")
    p_doc.add_argument("--json", action="store_true", dest="as_json", help="Emit JSON output (default).")

    # 3. map
    p_map = sub.add_parser("map", help="Validate a single-plane Open 9-Layer Semantic Map and optionally plan 2D point-path A* routes avoiding L7 keep-out zones.")
    p_map.add_argument("file", type=Path, help="Path to semantic map JSON file.")
    p_map.add_argument("--route", action="store_true", help="Plan a 2D point-path A* route over L5 road-graph or bounded 2D grid avoiding L7 keep-out polygons.")
    p_map.add_argument("--start", type=str, default=None, help="Route start: L5 node ID, 'node:<id>', or 'xy:<x>,<y>' / 'x,y' (use --start=-1,0 for negative x; requires --route).")
    p_map.add_argument("--goal", type=str, default=None, help="Route goal: L5 node ID, 'node:<id>', or 'xy:<x>,<y>' / 'x,y' (use --goal=-1,0 for negative x; requires --route).")
    p_map.add_argument("--mode", choices=["auto", "graph", "grid"], default=None, help="Routing mode: auto, graph, or grid (requires --route).")
    p_map.add_argument("--resolution", type=str, default=None, help="2D grid resolution in [0.05, 10.0] meters (default: 0.5; requires --route).")
    p_map.add_argument("--strict", action="store_true", help="Exit 1 if validation or routing fails.")
    p_map.add_argument("--json", action="store_true", dest="as_json", help="Emit JSON output.")

    # 4. teleop
    p_tel = sub.add_parser("teleop", help="Validate a serialized 6-DoF teleop snapshot OR run a synthetic 127.0.0.1 UDP loopback watchdog demo.")
    p_tel.add_argument("file", nargs="?", type=Path, default=None, help="Path to serialized teleop frame JSON file (omit when using --loopback).")
    p_tel.add_argument("--loopback", action="store_true", help="Run a synthetic host-local 127.0.0.1 UDP loopback + DAMPING_ESTOP watchdog demo.")
    p_tel.add_argument("--hz", type=float, default=None, help="Loopback stream rate in [5, 120] Hz (default: 50; requires --loopback).")
    p_tel.add_argument("--frames", type=int, default=None, help="Loopback frame count in [2, 200] (default: 10; requires --loopback).")
    p_tel.add_argument("--watchdog-ms", type=float, default=None, help="Loopback watchdog timeout in [20, 4999] ms (default: 60; must be < --dropout-ms; requires --loopback).")
    p_tel.add_argument("--dropout-ms", type=float, default=None, help="Injected stream dropout in (20, 5000] ms (default: 140; must be > --watchdog-ms; requires --loopback).")
    p_tel.add_argument("--max-clock-skew-ms", type=float, default=None, help="Loopback max clock skew in [10, 5000] ms (default: 100; requires --loopback).")
    p_tel.add_argument("--max-rate-hz", type=float, default=None, help="Loopback token-bucket packet rate ceiling in [5, 500] Hz (default: 120; requires --loopback).")
    p_tel.add_argument("--max-linear", type=float, default=1.5, help="Unscaled linear velocity cap in m/s in (0, 10] (default: 1.5).")
    p_tel.add_argument("--max-angular", type=float, default=2.0, help="Unscaled angular velocity cap in rad/s in (0, 20] (default: 2.0).")
    p_tel.add_argument("--safety-scale", type=float, default=0.90, help="Envelope safety scale in (0, 1.0] (default: 0.90).")
    p_tel.add_argument("--strict", action="store_true", help="Exit 1 if validation or loopback verification fails.")
    p_tel.add_argument("--json", action="store_true", dest="as_json", help="Emit JSON output.")

    # 5. retarget
    p_ret = sub.add_parser("retarget", help="Audit a humanoid motion descriptor against synthetic QA default limits.")
    p_ret.add_argument("file", type=Path, help="Path to motion descriptor JSON file.")
    p_ret.add_argument("--safety-scale", type=float, default=0.90, help="Envelope safety scale in (0, 1.0] (default: 0.90).")
    p_ret.add_argument("--strict", action="store_true", help="Exit 1 if audit fails.")
    p_ret.add_argument("--json", action="store_true", dest="as_json", help="Emit JSON output.")

    # 6. bench
    p_ben = sub.add_parser("bench", help="Evaluate a 7-state humanoid box-carrying FSM & synthetic QA replay trace.")
    p_ben.add_argument("file", type=Path, help="Path to box-carrying replay episode JSON file.")
    p_ben.add_argument("--allow-partial", action="store_true", help="Allow incomplete legal prefixes (default requires 'place' or 'safe_abort').")
    p_ben.add_argument("--strict", action="store_true", help="Exit 1 if evaluation fails.")
    p_ben.add_argument("--json", action="store_true", dest="as_json", help="Emit JSON output.")

    # 7. can
    p_can = sub.add_parser("can", help="Diagnose an offline SocketCAN candump capture (per-stream heartbeat, CRC-8, thermal).")
    p_can.add_argument("file", type=Path, help="Path to SocketCAN candump log file.")
    p_can.add_argument("--max-temp-c", type=float, default=75.0, help="Max allowed actuator temperature in C in [-40, 200] (default: 75.0).")
    p_can.add_argument("--max-current-a", type=float, default=8.0, help="Max allowed phase current in A in (0, 200] (default: 8.0).")
    p_can.add_argument("--max-gap-ms", type=float, default=100.0, help="Max allowed per-stream heartbeat gap in ms in (0, 60000] (default: 100.0).")
    p_can.add_argument("--strict", action="store_true", help="Exit 1 if diagnostics fail.")
    p_can.add_argument("--json", action="store_true", dest="as_json", help="Emit JSON output.")

    # 8. brain-v1
    p_br = sub.add_parser("brain-v1", help="Audit a v1.0 single-robot skill execution plan (E-stop & read-only guard).")
    p_br.add_argument("file", type=Path, help="Path to skill plan JSON file.")
    p_br.add_argument("--allow-motion", action="store_true", help="Allow motion skills when E-stop is clear and plan is valid (default: read-only).")
    p_br.add_argument("--strict", action="store_true", help="Exit 1 if audit fails.")
    p_br.add_argument("--json", action="store_true", dest="as_json", help="Emit JSON output.")

    # 9. mission
    p_mis = sub.add_parser("mission", help="Validate an industrial quadruped inspection mission (B2/B2-Ex/As2-W/Go2-W).")
    p_mis.add_argument("file", type=Path, help="Path to quadruped inspection mission JSON file.")
    p_mis.add_argument("--allow-open-loop", action="store_true", help="Allow one-way open-loop missions (default requires dock-to-dock closure <= 0.05 m).")
    p_mis.add_argument("--strict", action="store_true", help="Exit 1 if validation fails.")
    p_mis.add_argument("--json", action="store_true", dest="as_json", help="Emit JSON output.")

    # 10. sim2real
    p_s2r = sub.add_parser("sim2real", help="Validate a Sim2Real pre-flight config (DoF, PD gains, Hz decimation, quat, checklist).")
    p_s2r.add_argument("file", type=Path, help="Path to Sim2Real pre-flight JSON file.")
    p_s2r.add_argument("--safety-scale", type=str, default="0.90", help="Exact decimal safety scale in (0, 1.0] (default: 0.90).")
    p_s2r.add_argument("--strict", action="store_true", help="Exit 1 if validation fails.")
    p_s2r.add_argument("--json", action="store_true", dest="as_json", help="Emit JSON output.")

    return parser


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        cmd = args.subcommand
        if cmd == "catalog":
            res = query_catalog(robot=args.robot, license_filter=args.license_filter, workspace=args.workspace)
            _emit(res, as_json=(args.format == "json"), table_text=_format_catalog_table(res))
            return 0

        if cmd == "doctor":
            res = run_doctor(dds_xml=args.dds_xml, workspace=args.workspace)
        elif cmd == "map":
            if args.route:
                res = plan_semantic_map_route(
                    args.file,
                    start=args.start,
                    goal=args.goal,
                    mode=args.mode or "auto",
                    resolution=args.resolution if args.resolution is not None else "0.5",
                )
            else:
                if any(v is not None for v in (args.start, args.goal, args.mode, args.resolution)):
                    raise InputValidationError(
                        "INVALID_CLI_ARGUMENT",
                        "Routing flags (--start, --goal, --mode, --resolution) require --route.",
                    )
                res = validate_semantic_map(args.file)
        elif cmd == "teleop":
            loopback_opts = (
                args.hz,
                args.frames,
                args.watchdog_ms,
                args.dropout_ms,
                args.max_clock_skew_ms,
                args.max_rate_hz,
            )
            if args.loopback and args.file is not None:
                raise InputValidationError(
                    "INVALID_CLI_ARGUMENT",
                    "Specify either a snapshot file OR --loopback, not both.",
                )
            if not args.loopback and args.file is None:
                raise InputValidationError(
                    "INVALID_CLI_ARGUMENT",
                    "Provide a serialized teleop snapshot file or pass --loopback.",
                )
            if args.loopback:
                res = run_teleop_loopback_demo(
                    hz=50.0 if args.hz is None else args.hz,
                    frames=10 if args.frames is None else args.frames,
                    watchdog_ms=60.0 if args.watchdog_ms is None else args.watchdog_ms,
                    dropout_ms=140.0 if args.dropout_ms is None else args.dropout_ms,
                    max_linear_mps=args.max_linear,
                    max_angular_rps=args.max_angular,
                    safety_scale=args.safety_scale,
                    max_clock_skew_ms=100.0 if args.max_clock_skew_ms is None else args.max_clock_skew_ms,
                    max_rate_hz=120.0 if args.max_rate_hz is None else args.max_rate_hz,
                )
            else:
                if any(v is not None for v in loopback_opts):
                    raise InputValidationError(
                        "INVALID_CLI_ARGUMENT",
                        "Loopback flags (--hz, --frames, --watchdog-ms, --dropout-ms, --max-clock-skew-ms, --max-rate-hz) require --loopback.",
                    )
                res = validate_teleop_frame(
                    args.file,
                    max_linear_mps=args.max_linear,
                    max_angular_rps=args.max_angular,
                    safety_scale=args.safety_scale,
                )
        elif cmd == "retarget":
            res = audit_motion_descriptor(args.file, safety_scale=args.safety_scale)
        elif cmd == "bench":
            res = evaluate_box_episode(args.file, allow_partial=args.allow_partial)
        elif cmd == "can":
            res = diagnose_candump(
                args.file,
                max_temp_c=args.max_temp_c,
                max_current_a=args.max_current_a,
                max_gap_ms=args.max_gap_ms,
            )
        elif cmd == "brain-v1":
            res = audit_skill_plan(args.file, read_only=(not args.allow_motion))
        elif cmd == "mission":
            res = validate_quadruped_mission(args.file, require_closed_loop=(not args.allow_open_loop))
        elif cmd == "sim2real":
            res = validate_sim2real_preflight(args.file, safety_scale=args.safety_scale)
        else:
            raise InputValidationError("UNKNOWN_SUBCOMMAND", f"Unknown subcommand: {cmd}")

        _emit(res, as_json=True)
        if getattr(args, "strict", False) and not res.get("passed", False):
            return 1
        return 0

    except InputValidationError as exc:
        err_payload = {
            "schema": "guma_devkit_error/1.0",
            "command": getattr(args, "subcommand", None),
            "passed": False,
            "error_code": exc.code,
            "message": exc.message,
        }
        print(json.dumps(err_payload, indent=2, ensure_ascii=True, allow_nan=False))
        return 2
    except OSError as exc:
        err_payload = {
            "schema": "guma_devkit_error/1.0",
            "command": getattr(args, "subcommand", None),
            "passed": False,
            "error_code": "RUNTIME_IO_ERROR",
            "message": f"Local I/O or socket error: {exc.__class__.__name__}",
        }
        print(json.dumps(err_payload, indent=2, ensure_ascii=True, allow_nan=False))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
