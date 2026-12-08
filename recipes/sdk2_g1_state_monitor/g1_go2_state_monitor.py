#!/usr/bin/env python3
"""Read-only Unitree G1 / Go2 state monitor & heartbeat watchdog template (`unitree_sdk2_python`).

Strictly read-only: subscribes to `rt/lowstate` and raises a structured `DAMPING_ESTOP_RECOMMENDED`
alert on heartbeat timeout or actuator over-temperature. Never publishes `LowCmd_` motor write frames.
Use `--simulate` to test the watchdog logic offline with zero third-party dependencies.
"""

from __future__ import annotations

import argparse
import contextlib
import copy
import ctypes
import json
import math
import os
import re
import struct
import sys
import time
from typing import Any, Dict, List, Optional, Tuple

IFACE_RE = re.compile(r"^[A-Za-z0-9_.:-]{1,64}$")


def _validate_finite_range(val: float, name: str, lo: float, hi: float) -> float:
    if isinstance(val, bool) or not isinstance(val, (int, float)) or not math.isfinite(float(val)):
        raise ValueError(f"Parameter '{name}' must be a finite number.")
    f = float(val)
    if f < lo or f > hi:
        raise ValueError(f"Parameter '{name}'={f} out of range [{lo}, {hi}].")
    return f


def _evaluate_thermal_alert(sample_temp: float, max_temp_c: float) -> Optional[str]:
    """Shared thermal watchdog check used identically by live telemetry and --simulate."""
    if sample_temp > max_temp_c:
        return "MOTOR_OVER_TEMPERATURE"
    return None


class _SubscriptionMatchedStatus(ctypes.Structure):
    """Exact ABI match to CycloneDDS 0.10.x dds_subscription_matched_status_t."""

    _fields_ = [
        ("total_count", ctypes.c_uint32),
        ("total_count_change", ctypes.c_int32),
        ("current_count", ctypes.c_uint32),
        ("current_count_change", ctypes.c_int32),
        ("last_publication_handle", ctypes.c_int64),
    ]


def _resolve_dds_reader(sub: Any) -> Optional[Any]:
    """Unwrap official unitree_sdk2py ChannelSubscriber -> Channel -> __Reader -> CycloneDDS DataReader."""
    ch = getattr(sub, "_ChannelSubscriber__channel", None)
    if ch is not None:
        rw = getattr(ch, "_Channel__reader", None)
        if rw is not None:
            dr = getattr(rw, "_Reader__reader", None)
            if dr is not None:
                return dr
    for attr in ("_ChannelSubscriber__reader", "_reader", "reader"):
        cand = getattr(sub, attr, None)
        if cand is not None:
            return cand
    return None


def _count_matched_publications(sub: Any) -> Optional[int]:
    """Inspect CycloneDDS matched publication count across SDK2 + CycloneDDS 0.10.2 (C API) and >=0.10.5 (Python API)."""
    reader = _resolve_dds_reader(sub)
    candidates = [c for c in (reader, sub) if c is not None]
    for obj in candidates:
        getter = getattr(obj, "get_matched_publications", None)
        if callable(getter):
            try:
                pubs = getter()
                if pubs is not None:
                    return len(list(pubs))
            except Exception:
                pass
        status_getter = getattr(obj, "get_subscription_matched_status", None)
        if callable(status_getter):
            try:
                st = status_getter()
                cnt = getattr(st, "current_count", None)
                if isinstance(cnt, int) and not isinstance(cnt, bool):
                    return cnt
            except Exception:
                pass
    # Official CycloneDDS 0.10.2 path: query dds_get_subscription_matched_status(reader._ref, &status) via libddsc
    if reader is not None:
        ref = getattr(reader, "_ref", None)
        if isinstance(ref, int) and not isinstance(ref, bool) and ref > 0:
            dll = getattr(reader, "_dll", None)
            if dll is None:
                try:
                    from cyclonedds.internal import load_cyclonedds  # type: ignore[import-not-found]
                    dll = load_cyclonedds()
                except Exception:
                    dll = None
            fn = getattr(dll, "dds_get_subscription_matched_status", None) if dll is not None else None
            if fn is not None:
                try:
                    st = _SubscriptionMatchedStatus()
                    rc = int(fn(ctypes.c_int32(ref), ctypes.byref(st)))
                    if rc == 0:
                        return int(st.current_count)
                except Exception:
                    pass
    return None


def run_simulated_monitor(robot: str, watchdog_ms: float, max_temp_c: float, frames: int) -> Dict[str, Any]:
    """Deterministic zero-dependency simulation exercising the shared live _check_deadlines & _evaluate_thermal_alert helpers."""
    watchdog_ns = int(watchdog_ms * 1_000_000)
    nominal_step_ns = min(20_000_000, max(1_000_000, watchdog_ns // 2))
    nom_temp = min(38.0, max_temp_c - 5.0)

    # Scenario 1: Heartbeat dropout at nominal temperature (evaluated via shared _check_deadlines)
    hb_now_ns = 0
    hb_last_ns = 0
    hb_deadline_ns = (frames * nominal_step_ns) + watchdog_ns + 500_000_000
    hb_max_gap = 0.0
    hb_reason: Optional[str] = None
    hb_state = "NOMINAL"
    for seq in range(1, frames + 1):
        step_ns = nominal_step_ns if seq < frames else (watchdog_ns + 30_000_000)
        hb_now_ns += step_ns
        hb_max_gap = max(hb_max_gap, (hb_now_ns - hb_last_ns) / 1_000_000.0)
        verdict = _check_deadlines(hb_now_ns, hb_deadline_ns, hb_last_ns + watchdog_ns)
        if verdict == "HEARTBEAT_TIMEOUT":
            hb_reason = "HEARTBEAT_TIMEOUT"
            hb_state = "DAMPING_ESTOP_RECOMMENDED"
            break
        if _evaluate_thermal_alert(nom_temp, max_temp_c) is not None:
            hb_reason = "UNEXPECTED_THERMAL_ALERT"
            break
        hb_last_ns = hb_now_ns

    # Scenario 2: Motor over-temperature at nominal cadence (evaluated via shared _check_deadlines + _evaluate_thermal_alert)
    th_now_ns = 0
    th_last_ns = 0
    th_deadline_ns = (frames * nominal_step_ns) + watchdog_ns + 500_000_000
    th_reason: Optional[str] = None
    th_state = "NOMINAL"
    th_max_temp = 0.0
    for seq in range(1, frames + 1):
        th_now_ns += nominal_step_ns
        if _check_deadlines(th_now_ns, th_deadline_ns, th_last_ns + watchdog_ns) is not None:
            th_reason = "UNEXPECTED_DEADLINE_ALERT"
            break
        temp_c = nom_temp if seq < frames else (max_temp_c + 5.0)
        th_max_temp = max(th_max_temp, temp_c)
        th_last_ns = th_now_ns
        t_alert = _evaluate_thermal_alert(temp_c, max_temp_c)
        if t_alert is not None:
            th_reason = t_alert
            th_state = "DAMPING_ESTOP_RECOMMENDED"
            break

    both_ok = (
        hb_state == "DAMPING_ESTOP_RECOMMENDED"
        and hb_reason == "HEARTBEAT_TIMEOUT"
        and th_state == "DAMPING_ESTOP_RECOMMENDED"
        and th_reason == "MOTOR_OVER_TEMPERATURE"
    )
    return {
        "schema": "guma_recipe_sdk2_monitor/1.0",
        "mode": "simulate",
        "robot": robot,
        "read_only": True,
        "passed": both_ok,
        "frames_observed": frames,
        "watchdog_ms": watchdog_ms,
        "max_gap_ms": round(hb_max_gap, 2),
        "max_temp_c_observed": round(th_max_temp, 2),
        "alert_state": "DAMPING_ESTOP_RECOMMENDED" if both_ok else "FAILED",
        "alert_reason": hb_reason if both_ok else (hb_reason or th_reason),
        "scenarios": {
            "heartbeat": {"alert_state": hb_state, "alert_reason": hb_reason, "max_gap_ms": round(hb_max_gap, 2)},
            "thermal": {"alert_state": th_state, "alert_reason": th_reason, "max_temp_c": round(th_max_temp, 2)},
        },
        "scope_note": "Read-only offline simulation exercising the shared live _check_deadlines and _evaluate_thermal_alert helpers for both heartbeat timeout and thermal over-temperature latching.",
    }


def _is_uint32_tick_advancing(prev_tick: int, curr_tick: int) -> bool:
    """Bounded uint32 modulo ordering: accepts strictly forward steps (1..2^31-1) across rollover."""
    if curr_tick < 0 or curr_tick > 0xFFFFFFFF:
        return False
    delta = (curr_tick - prev_tick) & 0xFFFFFFFF
    return 1 <= delta <= 0x7FFFFFFF


def _check_deadlines(now_ns: int, deadline_ns: int, wd_deadline_ns: int) -> Optional[str]:
    """Unified earliest-deadline decision used identically before and after every sub.Read().

    Equality rule:
    - If wd_deadline_ns < deadline_ns and now_ns >= wd_deadline_ns -> HEARTBEAT_TIMEOUT.
    - If deadline_ns <= wd_deadline_ns (including equality) and now_ns >= deadline_ns -> RUN_COMPLETE.
    - Otherwise returns None (strictly before both deadlines, so remaining read budget > 0).
    """
    if wd_deadline_ns < deadline_ns:
        if now_ns >= wd_deadline_ns:
            return "HEARTBEAT_TIMEOUT"
        if now_ns >= deadline_ns:
            return "RUN_COMPLETE"
        return None
    if now_ns >= deadline_ns:
        return "RUN_COMPLETE"
    if now_ns >= wd_deadline_ns:
        return "HEARTBEAT_TIMEOUT"
    return None


def _u8_to_i8(val: Any) -> Tuple[Any, bool]:
    if not isinstance(val, bool) and isinstance(val, int) and 128 <= val <= 255:
        return val - 256, True
    return val, False


def _compute_compat_lowstate_crc(robot: str, msg: Any, crc_verifier: Any) -> int:
    """Verify upstream LowState CRC safely across all Go2 uint8/int8 packing mismatches (motor, IMU, BMS NTC, ntc1/2)."""
    try:
        return int(crc_verifier(msg))
    except struct.error:
        if robot != "go2":
            raise
        # Upstream unitree_sdk2py crc.py __packFmtLowState packs signed 'b' for:
        # imu_state.temperature, motor_state[i].temperature, bms_state.bq_ntc, bms_state.mcu_ntc,
        # temperature_ntc1, and temperature_ntc2. Mapping 128..255 -> v - 256 on a shallow copy
        # preserves the exact wire byte (v & 0xFF) while leaving original uint8 values intact for thermal checks.
        compat_msg = copy.copy(msg)
        changed = False

        imu = getattr(msg, "imu_state", None)
        if imu is not None:
            new_t, ch = _u8_to_i8(getattr(imu, "temperature", None))
            if ch:
                c_imu = copy.copy(imu)
                c_imu.temperature = new_t
                compat_msg.imu_state = c_imu
                changed = True

        orig_motors = getattr(msg, "motor_state", None)
        if isinstance(orig_motors, (list, tuple)):
            compat_motors = []
            m_changed = False
            for m in orig_motors:
                new_t, ch = _u8_to_i8(getattr(m, "temperature", None))
                if ch:
                    cm = copy.copy(m)
                    cm.temperature = new_t
                    compat_motors.append(cm)
                    m_changed = True
                else:
                    compat_motors.append(m)
            if m_changed:
                compat_msg.motor_state = compat_motors
                changed = True

        bms = getattr(msg, "bms_state", None)
        if bms is not None:
            b_changed = False
            c_bms = copy.copy(bms)
            for attr in ("bq_ntc", "mcu_ntc"):
                arr = getattr(bms, attr, None)
                # CycloneDDS 0.10.2 deserializes uint8[2] arrays as `bytes`; support bytes/bytearray/memoryview/list/tuple
                if isinstance(arr, (bytes, bytearray, memoryview, list, tuple)):
                    mapped = []
                    a_changed = False
                    for item in arr:
                        nv, ch = _u8_to_i8(item)
                        mapped.append(nv)
                        if ch:
                            a_changed = True
                    if a_changed:
                        setattr(c_bms, attr, tuple(mapped) if isinstance(arr, tuple) else list(mapped))
                        b_changed = True
            if b_changed:
                compat_msg.bms_state = c_bms
                changed = True

        for attr in ("temperature_ntc1", "temperature_ntc2"):
            nv, ch = _u8_to_i8(getattr(msg, attr, None))
            if ch:
                setattr(compat_msg, attr, nv)
                changed = True

        if not changed:
            raise
        return int(crc_verifier(compat_msg))


def _extract_valid_telemetry(
    msg: Any,
    *,
    robot: str,
    pinned_pub_handle: Optional[Any],
    last_tick: Optional[int],
    last_source_ts_ns: Optional[int],
    max_source_age_ns: int,
    wall_now_ns: int,
    crc_verifier: Any,
) -> Tuple[str, Optional[float], Optional[Any], Optional[int], Optional[int]]:
    """Validate LowState_ sample; returns status ('OK' | 'MULTIPLE_WRITERS' | 'REJECTED') without mutating on failure."""
    if msg is None or isinstance(msg, type):
        return "REJECTED", None, pinned_pub_handle, last_tick, last_source_ts_ns

    sample_info = getattr(msg, "sample_info", None)
    if sample_info is None:
        return "REJECTED", None, pinned_pub_handle, last_tick, last_source_ts_ns
    if getattr(sample_info, "valid_data", False) is not True:
        return "REJECTED", None, pinned_pub_handle, last_tick, last_source_ts_ns

    pub_handle = getattr(sample_info, "publication_handle", None)
    if pub_handle is None:
        return "REJECTED", None, pinned_pub_handle, last_tick, last_source_ts_ns
    is_second_writer = pinned_pub_handle is not None and pub_handle != pinned_pub_handle
    candidate_pub = pub_handle if pinned_pub_handle is None else pinned_pub_handle

    src_ts = getattr(sample_info, "source_timestamp", None)
    if isinstance(src_ts, bool) or not isinstance(src_ts, int) or src_ts <= 0:
        return "REJECTED", None, pinned_pub_handle, last_tick, last_source_ts_ns
    if not is_second_writer and last_source_ts_ns is not None and src_ts <= last_source_ts_ns:
        return "REJECTED", None, pinned_pub_handle, last_tick, last_source_ts_ns
    if abs(wall_now_ns - src_ts) > max_source_age_ns:
        return "REJECTED", None, pinned_pub_handle, last_tick, last_source_ts_ns
    candidate_source_ts = src_ts

    # Require and verify upstream LowState CRC before accepting telemetry (or confirming a second valid writer)
    msg_crc = getattr(msg, "crc", None)
    if isinstance(msg_crc, bool) or not isinstance(msg_crc, int) or crc_verifier is None:
        return "REJECTED", None, pinned_pub_handle, last_tick, last_source_ts_ns
    try:
        computed_crc = _compute_compat_lowstate_crc(robot, msg, crc_verifier)
    except Exception:
        return "REJECTED", None, pinned_pub_handle, last_tick, last_source_ts_ns
    if computed_crc != msg_crc:
        return "REJECTED", None, pinned_pub_handle, last_tick, last_source_ts_ns

    # Require uint32 monotonic tick (with rollover support)
    tick = getattr(msg, "tick", None)
    if isinstance(tick, bool) or not isinstance(tick, int) or tick < 0 or tick > 0xFFFFFFFF:
        return "REJECTED", None, pinned_pub_handle, last_tick, last_source_ts_ns
    if not is_second_writer and last_tick is not None and not _is_uint32_tick_advancing(last_tick, tick):
        return "REJECTED", None, pinned_pub_handle, last_tick, last_source_ts_ns
    candidate_tick = tick

    motors = getattr(msg, "motor_state", None)
    if not isinstance(motors, (list, tuple)) or len(motors) == 0:
        return "REJECTED", None, pinned_pub_handle, last_tick, last_source_ts_ns

    temps: List[float] = []
    for motor in motors:
        t = getattr(motor, "temperature", None)
        if isinstance(t, (list, tuple)) and t:
            vals = [float(x) for x in t if not isinstance(x, bool) and isinstance(x, (int, float)) and math.isfinite(float(x))]
            if vals:
                temps.append(max(vals))
        elif not isinstance(t, bool) and isinstance(t, (int, float)) and math.isfinite(float(t)):
            temps.append(float(t))
    if not temps:
        return "REJECTED", None, pinned_pub_handle, last_tick, last_source_ts_ns

    # Fail closed if a second valid rt/lowstate writer appears on a shared DDS domain (single-writer precondition)
    if is_second_writer:
        return "MULTIPLE_WRITERS", max(temps), pinned_pub_handle, last_tick, last_source_ts_ns

    # Commit candidate_pub / candidate_tick / candidate_source_ts ONLY after every check passes
    return "OK", max(temps), candidate_pub, candidate_tick, candidate_source_ts


def _resolve_domain_id(cli_domain_id: Optional[int]) -> int:
    if cli_domain_id is not None:
        if isinstance(cli_domain_id, bool) or not isinstance(cli_domain_id, int) or cli_domain_id < 0 or cli_domain_id > 232:
            raise ValueError("Parameter 'domain_id' must be an integer in [0, 232].")
        return cli_domain_id
    env_val = os.environ.get("ROS_DOMAIN_ID")
    if env_val is None or not env_val.strip():
        return 0
    try:
        parsed = int(env_val.strip())
    except ValueError as exc:
        raise ValueError(f"Invalid ROS_DOMAIN_ID environment value: '{env_val}'.") from exc
    if parsed < 0 or parsed > 232:
        raise ValueError(f"ROS_DOMAIN_ID={parsed} out of valid range [0, 232].")
    return parsed


def run_live_sdk2_monitor(
    robot: str,
    iface: str,
    watchdog_ms: float,
    max_temp_c: float,
    duration_s: float,
    max_clock_skew_ms: float = 250.0,
    domain_id: Optional[int] = None,
) -> Dict[str, Any]:
    """Subscribe read-only to `rt/lowstate` via official `unitree_sdk2py` with strict deadline & integrity guards."""
    if not IFACE_RE.match(iface):
        raise ValueError(f"Invalid network interface name: '{iface}'.")
    resolved_domain = _resolve_domain_id(domain_id)

    # Catch ALL import/loader exceptions (including CycloneDDS native library loader errors)
    try:
        with contextlib.redirect_stdout(sys.stderr):
            from unitree_sdk2py.core.channel import ChannelFactoryInitialize, ChannelSubscriber  # type: ignore[import-not-found]
            from unitree_sdk2py.utils.crc import CRC  # type: ignore[import-not-found]
            if robot == "g1":
                from unitree_sdk2py.idl.unitree_hg.msg.dds_ import LowState_  # type: ignore[import-not-found]
            else:
                from unitree_sdk2py.idl.unitree_go.msg.dds_ import LowState_  # type: ignore[import-not-found]
            crc_verifier = CRC().Crc
    except Exception as exc:
        raise RuntimeError(
            f"Optional 'unitree_sdk2py' / CRC loader failed ({exc.__class__.__name__}): {exc}. "
            "Install official unitree_sdk2_python or run with --simulate."
        ) from exc

    # Redirect SDK stdout diagnostics to stderr and normalize all SDK initialization exceptions into RuntimeError
    try:
        with contextlib.redirect_stdout(sys.stderr):
            ChannelFactoryInitialize(resolved_domain, iface)
            sub = ChannelSubscriber("rt/lowstate", LowState_)
            sub.Init()
    except Exception as exc:
        raise RuntimeError(f"SDK2 channel initialization failed ({exc.__class__.__name__}): {exc}") from exc

    start_ns = time.perf_counter_ns()
    deadline_ns = start_ns + int(duration_s * 1_000_000_000)
    watchdog_ns = int(watchdog_ms * 1_000_000)
    max_source_age_ns = int((watchdog_ms + max_clock_skew_ms) * 1_000_000)
    last_activity_ns: int = start_ns
    frames_observed = 0
    rejected_samples = 0
    max_gap_ms = 0.0
    max_seen_temp_c = 0.0
    alert_reason: Optional[str] = None
    alert_state = "NOMINAL"
    pinned_pub: Optional[Any] = None
    last_tick: Optional[int] = None
    last_source_ts_ns: Optional[int] = None

    while True:
        matched_pubs = _count_matched_publications(sub)
        if matched_pubs is None:
            alert_reason = "MATCHED_PUBLICATIONS_UNAVAILABLE"
            alert_state = "DAMPING_ESTOP_RECOMMENDED"
            break
        if matched_pubs > 1:
            alert_reason = "MULTIPLE_WRITERS_DETECTED"
            alert_state = "DAMPING_ESTOP_RECOMMENDED"
            break

        now_ns = time.perf_counter_ns()
        wd_deadline_ns = last_activity_ns + watchdog_ns
        max_gap_ms = max(max_gap_ms, (now_ns - last_activity_ns) / 1_000_000.0)
        verdict = _check_deadlines(now_ns, deadline_ns, wd_deadline_ns)
        if verdict == "HEARTBEAT_TIMEOUT":
            alert_reason = "HEARTBEAT_TIMEOUT"
            alert_state = "DAMPING_ESTOP_RECOMMENDED"
            break
        if verdict == "RUN_COMPLETE":
            break

        next_deadline_ns = min(deadline_ns, wd_deadline_ns)
        rem_ns = next_deadline_ns - now_ns
        read_timeout_s = min(rem_ns / 1_000_000_000.0, 0.05)

        try:
            with contextlib.redirect_stdout(sys.stderr):
                msg = sub.Read(timeout=read_timeout_s)
        except Exception as exc:
            raise RuntimeError(f"SDK2 read failed ({exc.__class__.__name__}): {exc}") from exc

        after_ns = time.perf_counter_ns()
        max_gap_ms = max(max_gap_ms, (after_ns - last_activity_ns) / 1_000_000.0)
        matched_after = _count_matched_publications(sub)
        if matched_after is None:
            alert_reason = "MATCHED_PUBLICATIONS_UNAVAILABLE"
            alert_state = "DAMPING_ESTOP_RECOMMENDED"
            break
        if matched_after > 1:
            alert_reason = "MULTIPLE_WRITERS_DETECTED"
            alert_state = "DAMPING_ESTOP_RECOMMENDED"
            break
        verdict_after = _check_deadlines(after_ns, deadline_ns, wd_deadline_ns)
        if verdict_after == "HEARTBEAT_TIMEOUT":
            alert_reason = "HEARTBEAT_TIMEOUT"
            alert_state = "DAMPING_ESTOP_RECOMMENDED"
            break
        if verdict_after == "RUN_COMPLETE":
            break

        if msg is not None:
            status, sample_temp, next_pub, next_tick, next_src_ts = _extract_valid_telemetry(
                msg,
                robot=robot,
                pinned_pub_handle=pinned_pub,
                last_tick=last_tick,
                last_source_ts_ns=last_source_ts_ns,
                max_source_age_ns=max_source_age_ns,
                wall_now_ns=time.time_ns(),
                crc_verifier=crc_verifier,
            )
            if status == "MULTIPLE_WRITERS":
                alert_reason = "MULTIPLE_WRITERS_DETECTED"
                alert_state = "DAMPING_ESTOP_RECOMMENDED"
                break
            if status != "OK" or sample_temp is None:
                rejected_samples += 1
                continue
            pinned_pub = next_pub
            last_tick = next_tick
            last_source_ts_ns = next_src_ts
            frames_observed += 1
            last_activity_ns = after_ns
            max_seen_temp_c = max(max_seen_temp_c, sample_temp)
            t_alert = _evaluate_thermal_alert(sample_temp, max_temp_c)
            if t_alert is not None:
                alert_reason = t_alert
                alert_state = "DAMPING_ESTOP_RECOMMENDED"
                break

    return {
        "schema": "guma_recipe_sdk2_monitor/1.0",
        "mode": "live_readonly",
        "robot": robot,
        "iface": iface,
        "domain_id": resolved_domain,
        "read_only": True,
        "passed": frames_observed > 0 and alert_state == "NOMINAL",
        "frames_observed": frames_observed,
        "rejected_samples": rejected_samples,
        "watchdog_ms": watchdog_ms,
        "max_gap_ms": round(max_gap_ms, 2),
        "max_temp_c_observed": round(max_seen_temp_c, 2),
        "alert_state": alert_state,
        "alert_reason": alert_reason,
        "scope_note": "Read-only single-writer rt/lowstate monitor requiring valid_data, verified LowState CRC (handling all Go2 signed/unsigned byte fields), fresh source_timestamp, uint32 rollover tick, and failing closed (MULTIPLE_WRITERS_DETECTED) if a second valid writer appears on the DDS domain.",
    }


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Read-only Unitree G1 / Go2 state monitor & watchdog template.")
    parser.add_argument("--robot", choices=["g1", "go2"], default="g1", help="Target Unitree robot IDL (default: g1).")
    parser.add_argument("--iface", type=str, default="eth0", help="Robot-facing Ethernet NIC (default: eth0).")
    parser.add_argument("--watchdog-ms", type=float, default=100.0, help="Heartbeat timeout in [20, 5000] ms (default: 100).")
    parser.add_argument("--max-temp-c", type=float, default=75.0, help="Motor thermal alert threshold in [20, 120] C (default: 75).")
    parser.add_argument("--duration-s", type=float, default=5.0, help="Live monitor duration in [1, 300] s (default: 5).")
    parser.add_argument("--frames", type=int, default=10, help="Simulated frame count in [3, 200] (default: 10).")
    parser.add_argument("--domain-id", type=int, default=None, help="DDS domain ID in [0, 232] (default: ROS_DOMAIN_ID env or 0).")
    parser.add_argument("--max-clock-skew-ms", type=float, default=250.0, help="Max allowed DDS source_timestamp age skew in [10, 5000] ms (default: 250).")
    parser.add_argument("--simulate", action="store_true", help="Run zero-dependency offline watchdog simulation.")
    args = parser.parse_args(argv)

    try:
        wd_ms = _validate_finite_range(args.watchdog_ms, "watchdog_ms", 20.0, 5000.0)
        temp_c = _validate_finite_range(args.max_temp_c, "max_temp_c", 20.0, 120.0)
        dur_s = _validate_finite_range(args.duration_s, "duration_s", 1.0, 300.0)
        skew_ms = _validate_finite_range(args.max_clock_skew_ms, "max_clock_skew_ms", 10.0, 5000.0)
        if args.frames < 3 or args.frames > 200:
            raise ValueError("Parameter 'frames' must be within [3, 200].")

        if args.simulate:
            report = run_simulated_monitor(args.robot, wd_ms, temp_c, args.frames)
        else:
            report = run_live_sdk2_monitor(
                args.robot,
                args.iface,
                wd_ms,
                temp_c,
                dur_s,
                max_clock_skew_ms=skew_ms,
                domain_id=args.domain_id,
            )
        print(json.dumps(report, indent=2, ensure_ascii=True, allow_nan=False))
        return 0 if report.get("passed") else 1
    except (ValueError, RuntimeError, OSError) as exc:
        err = {"schema": "guma_recipe_error/1.0", "passed": False, "message": str(exc)}
        print(json.dumps(err, indent=2, ensure_ascii=True, allow_nan=False))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
