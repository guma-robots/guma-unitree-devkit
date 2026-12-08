"""Runnable host-local 127.0.0.1 UDP loopback teleop demo and DAMPING_ESTOP watchdog."""

from __future__ import annotations

import decimal
import json
import math
import socket
import threading
import time
from fractions import Fraction
from typing import Any, Dict, List, Optional, Sequence, Tuple

from guma_devkit.safety import (
    MAX_DECIMAL_TEXT_LEN,
    MAX_JSON_DEPTH,
    InputValidationError,
    is_finite_number,
    normalize_float,
    require_strict_bool,
    validate_limit,
)

LOOPBACK_HOST = "127.0.0.1"
UDP_FRAME_SCHEMA = "guma_teleop_udp_frame/1.0"
MAX_UDP_DATAGRAM_BYTES = 8192
MAX_IPV4_UDP_BUFFER = 65535
MAX_SEQ_INT = (1 << 53) - 1
MIN_WIRE_MAGNITUDE = 1e-300
MAX_WIRE_MAGNITUDE = 1e300
DEFAULT_WORKSPACE_LIMIT_M = 2.0
RATE_BURST_TOKENS = 2.0


def is_finite_wire_number(value: Any) -> bool:
    """Unified finite wire-domain check: {0} U [1e-300, 1e300)."""
    if not is_finite_number(value):
        return False
    try:
        fval = float(value)
    except (OverflowError, ValueError, TypeError):
        return False
    if not math.isfinite(fval):
        return False
    mag = abs(fval)
    return mag == 0.0 or (MIN_WIRE_MAGNITUDE <= mag < MAX_WIRE_MAGNITUDE)


def fraction_to_inward_float(
    value: Fraction,
    *,
    lower_bound: Optional[Fraction] = None,
    upper_bound: Optional[Fraction] = None,
) -> float:
    """Convert an exact Fraction to a finite wire-domain float strictly within [lower_bound, upper_bound]."""
    if lower_bound is not None and upper_bound is not None and lower_bound > upper_bound:
        raise InputValidationError("INVALID_LIMIT", "Inward float bounds are inverted.")
    if value == 0:
        if lower_bound is not None and Fraction(0) < lower_bound:
            raise InputValidationError("INVALID_LIMIT", "Zero falls below lower bound.")
        if upper_bound is not None and Fraction(0) > upper_bound:
            raise InputValidationError("INVALID_LIMIT", "Zero exceeds upper bound.")
        return 0.0

    abs_val = abs(value)
    min_wire_frac = Fraction(decimal.Decimal("1e-300"))
    max_wire_frac = Fraction(decimal.Decimal("1e300"))
    if abs_val >= max_wire_frac:
        raise InputValidationError("NUMERIC_OVERFLOW", "Rational value exceeds finite wire-domain magnitude bound.")

    if abs_val < min_wire_frac:
        candidates: List[float] = []
        for cand in (0.0, MIN_WIRE_MAGNITUDE, -MIN_WIRE_MAGNITUDE):
            cf = Fraction.from_float(cand)
            if lower_bound is not None and cf < lower_bound:
                continue
            if upper_bound is not None and cf > upper_bound:
                continue
            candidates.append(cand)
        if not candidates:
            raise InputValidationError("INVALID_LIMIT", "No feasible wire-domain float within specified bounds.")
        best = min(candidates, key=lambda c: (abs(Fraction.from_float(c) - value), abs(c)))
        return normalize_float(best)

    fval = normalize_float(float(value))
    if not math.isfinite(fval):
        raise InputValidationError("NUMERIC_OVERFLOW", "Converted float is non-finite.")

    if upper_bound is not None and Fraction.from_float(fval) > upper_bound:
        fval = math.nextafter(fval, -math.inf)
    if lower_bound is not None and Fraction.from_float(fval) < lower_bound:
        fval = math.nextafter(fval, math.inf)

    fval = normalize_float(fval)
    if 0.0 < abs(fval) < MIN_WIRE_MAGNITUDE:
        if (lower_bound is None or Fraction(0) >= lower_bound) and (upper_bound is None or Fraction(0) <= upper_bound):
            fval = 0.0
        else:
            raise InputValidationError("NUMERIC_OVERFLOW", "Inward-rounded float fell below wire-domain minimum with 0 excluded.")
    if not is_finite_wire_number(fval):
        raise InputValidationError("NUMERIC_OVERFLOW", "Inward-rounded float fell outside wire-domain bounds.")
    f_exact = Fraction.from_float(fval)
    if lower_bound is not None and f_exact < lower_bound:
        raise InputValidationError("INVALID_LIMIT", "Unable to represent lower bound inward in float64.")
    if upper_bound is not None and f_exact > upper_bound:
        raise InputValidationError("INVALID_LIMIT", "Unable to represent upper bound inward in float64.")
    return fval


def _safe_quat_norm(quat: Sequence[float]) -> float:
    scale = max(abs(v) for v in quat)
    if scale == 0.0:
        return 0.0
    scaled = [v / scale for v in quat]
    norm = scale * math.hypot(*scaled)
    if not math.isfinite(norm):
        raise InputValidationError("NUMERIC_OVERFLOW", "Non-finite quaternion norm.")
    return normalize_float(norm)


def _exact_float_sq_norm(vals: Sequence[float]) -> Fraction:
    """Exact squared Euclidean norm of IEEE-754 binary64 values via Fraction.from_float."""
    total = Fraction(0)
    for v in vals:
        fv = Fraction.from_float(v)
        total += fv * fv
    return total


def _clamp_vec3_inward(vec: Sequence[Fraction], max_norm: Fraction) -> Tuple[List[float], bool]:
    """Clamp a 3-vector inward so its exact serialized float64 Euclidean norm stays strictly <= max_norm."""
    sq_sum = vec[0] * vec[0] + vec[1] * vec[1] + vec[2] * vec[2]
    max_sq = max_norm * max_norm

    if sq_sum == 0:
        return [0.0, 0.0, 0.0], False

    if sq_sum <= max_sq:
        out = [fraction_to_inward_float(c, lower_bound=-max_norm, upper_bound=max_norm) for c in vec]
        if all(is_finite_wire_number(v) for v in out) and _exact_float_sq_norm(out) <= max_sq:
            return out, False

    # Normalize direction by max exact component BEFORE multiplying by cap to prevent cap/mag underflow
    max_comp = max(abs(vec[0]), abs(vec[1]), abs(vec[2]))
    if max_comp == 0:
        return [0.0, 0.0, 0.0], False
    unit_pre = [normalize_float(float(c / max_comp)) for c in vec]
    unit_norm = math.hypot(*unit_pre)
    if not math.isfinite(unit_norm) or unit_norm == 0.0:
        raise InputValidationError("NUMERIC_OVERFLOW", "Non-finite normalized velocity direction.")
    cap_f = fraction_to_inward_float(max_norm, lower_bound=Fraction(0), upper_bound=max_norm)
    out = []
    for u in unit_pre:
        raw_v = normalize_float((u / unit_norm) * cap_f)
        if 0.0 < abs(raw_v) < MIN_WIRE_MAGNITUDE:
            raw_v = 0.0
        out.append(raw_v)

    for _ in range(32):
        if all(is_finite_wire_number(v) for v in out) and _exact_float_sq_norm(out) <= max_sq:
            return out, True
        next_out: List[float] = []
        for v in out:
            if v == 0.0:
                next_out.append(0.0)
            else:
                stepped = normalize_float(math.nextafter(v, 0.0))
                if 0.0 < abs(stepped) < MIN_WIRE_MAGNITUDE:
                    stepped = 0.0
                next_out.append(stepped)
        out = next_out

    if not all(is_finite_wire_number(v) for v in out) or _exact_float_sq_norm(out) > max_sq:
        raise InputValidationError("CLAMP_ERROR", "Unable to represent clamped 3-vector strictly inside exact safety norm.")
    return out, True


def _clamp_position_inward(pos: Sequence[Fraction], max_abs: Fraction) -> Tuple[List[float], bool]:
    clamped = False
    out: List[float] = []
    for c in pos:
        if c > max_abs:
            out.append(fraction_to_inward_float(max_abs, lower_bound=-max_abs, upper_bound=max_abs))
            clamped = True
        elif c < -max_abs:
            out.append(fraction_to_inward_float(-max_abs, lower_bound=-max_abs, upper_bound=max_abs))
            clamped = True
        else:
            out.append(fraction_to_inward_float(c, lower_bound=-max_abs, upper_bound=max_abs))
    return out, clamped


def _parse_udp_json_object(raw: bytes) -> Dict[str, Any]:
    if len(raw) > MAX_UDP_DATAGRAM_BYTES:
        raise InputValidationError("DATAGRAM_TOO_LARGE", f"UDP datagram exceeds {MAX_UDP_DATAGRAM_BYTES} byte cap.")
    if b"\x00" in raw:
        raise InputValidationError("BINARY_INPUT_REJECTED", "Binary NUL byte rejected in UDP JSON payload.")
    try:
        text = raw.decode("utf-8", errors="strict")
    except UnicodeDecodeError as exc:
        raise InputValidationError("INVALID_UTF8", "UDP payload is not valid UTF-8.") from exc

    def _no_const(tok: str) -> Any:
        raise InputValidationError("NONSTANDARD_JSON_CONSTANT", f"Nonstandard JSON constant rejected: {tok}")

    def _no_dups(pairs: List[Tuple[str, Any]]) -> Dict[str, Any]:
        out: Dict[str, Any] = {}
        for k, v in pairs:
            try:
                k.encode("utf-8", errors="strict")
            except UnicodeEncodeError as exc:
                raise InputValidationError("INVALID_UNICODE_SURROGATE", "JSON key contains lone UTF-16 surrogate.") from exc
            if k in out:
                raise InputValidationError("DUPLICATE_JSON_KEY", f"Duplicate JSON key rejected: '{k}'")
            out[k] = v
        return out

    def _bounded_int(tok: str) -> int:
        if len(tok) > MAX_DECIMAL_TEXT_LEN:
            raise InputValidationError("NON_FINITE_NUMBER", "JSON integer literal exceeds 64-character cap.")
        return int(tok)

    def _exact_dec(tok: str) -> decimal.Decimal:
        if len(tok) > MAX_DECIMAL_TEXT_LEN:
            raise InputValidationError("NON_FINITE_NUMBER", "JSON numeric literal exceeds 64-character cap.")
        try:
            d = decimal.Decimal(tok)
        except (decimal.InvalidOperation, ValueError) as exc:
            raise InputValidationError("NON_FINITE_NUMBER", "Invalid decimal literal in UDP JSON frame.") from exc
        if not d.is_finite() or abs(d.adjusted()) > 300:
            raise InputValidationError("NON_FINITE_NUMBER", "JSON decimal literal out of finite safety bounds.")
        return d

    try:
        obj = json.loads(
            text,
            parse_constant=_no_const,
            object_pairs_hook=_no_dups,
            parse_int=_bounded_int,
            parse_float=_exact_dec,
        )
    except InputValidationError:
        raise
    except (json.JSONDecodeError, RecursionError, ValueError, decimal.InvalidOperation) as exc:
        raise InputValidationError("INVALID_JSON", "Malformed JSON UDP teleop frame.") from exc

    if not isinstance(obj, dict):
        raise InputValidationError("JSON_ROOT_NOT_OBJECT", "UDP teleop frame must be a JSON object.")

    def _walk(node: Any, depth: int) -> None:
        if depth > MAX_JSON_DEPTH:
            raise InputValidationError("JSON_DEPTH_EXCEEDED", "JSON nesting depth exceeded.")
        if isinstance(node, dict):
            for v in node.values():
                _walk(v, depth + 1)
        elif isinstance(node, list):
            for v in node:
                _walk(v, depth + 1)
        elif isinstance(node, str):
            try:
                node.encode("utf-8", errors="strict")
            except UnicodeEncodeError as exc:
                raise InputValidationError("INVALID_UNICODE_SURROGATE", "JSON string contains lone UTF-16 surrogate.") from exc
        elif isinstance(node, (int, float, decimal.Decimal)) and not isinstance(node, bool):
            if not is_finite_wire_number(node):
                raise InputValidationError("NON_FINITE_NUMBER", "UDP frame numeric value outside finite wire domain.")

    _walk(obj, 0)
    return obj


class LoopbackWatchdog:
    """Thread-safe runtime teleop watchdog with unconditional DAMPING_ESTOP latching."""

    def __init__(
        self,
        *,
        watchdog_ms: float = 60.0,
        max_clock_skew_ms: float = 100.0,
        max_rate_hz: float = 120.0,
        max_linear_mps: float = 1.5,
        max_angular_rps: float = 2.0,
        safety_scale: float = 0.90,
        workspace_limit_m: float = DEFAULT_WORKSPACE_LIMIT_M,
    ) -> None:
        self.watchdog_ms = validate_limit(watchdog_ms, "watchdog_ms", min_value=10.0, max_value=5000.0, allow_min_equal=True)
        self.max_clock_skew_ms = validate_limit(max_clock_skew_ms, "max_clock_skew_ms", min_value=10.0, max_value=5000.0, allow_min_equal=True)
        self.max_rate_hz = validate_limit(max_rate_hz, "max_rate_hz", min_value=5.0, max_value=500.0, allow_min_equal=True)
        self.max_linear_mps = validate_limit(max_linear_mps, "max_linear_mps", min_value=0.0, max_value=10.0, allow_min_equal=False)
        self.max_angular_rps = validate_limit(max_angular_rps, "max_angular_rps", min_value=0.0, max_value=20.0, allow_min_equal=False)
        self.safety_scale = validate_limit(safety_scale, "safety_scale", min_value=0.0, max_value=1.0, allow_min_equal=False)
        self.workspace_limit_m = validate_limit(workspace_limit_m, "workspace_limit_m", min_value=0.1, max_value=10.0, allow_min_equal=True)

        scale_frac = Fraction(decimal.Decimal(repr(self.safety_scale)))
        self._eff_lin_frac = Fraction(decimal.Decimal(repr(self.max_linear_mps))) * scale_frac
        self._eff_ang_frac = Fraction(decimal.Decimal(repr(self.max_angular_rps))) * scale_frac
        self._eff_pos_frac = Fraction(decimal.Decimal(repr(self.workspace_limit_m))) * scale_frac

        self._lock = threading.RLock()
        self._in_ingest = False
        self._state_epoch = 0
        self._origin_perf_ns = time.perf_counter_ns()

        self.state: str = "STANDBY"
        self.latch_reason: Optional[str] = None
        self.frames_received: int = 0
        self.frames_forwarded: int = 0
        self.clamped_frames: int = 0
        self.last_seq: int = 0
        self.last_forwarded_seq: int = 0
        self._max_observed_seq: int = 0
        self._max_observed_ts_ms: float = -1.0
        self._last_active_rx_ms: Optional[float] = None
        self._last_active_commit_ns: Optional[int] = None
        self._latch_perf_ns: Optional[int] = None
        self._max_seen_clock_ms: float = 0.0
        self._rearm_requires_deadman_release: bool = False
        self._rearm_min_ts_ms: float = -1.0
        self._rearm_released_seq: int = 0

        # Monotonic token-bucket flood gate across STANDBY and ACTIVE
        self._rate_tokens: float = RATE_BURST_TOKENS
        self._rate_last_ms: Optional[float] = None

        # O(1) online inter-arrival jitter tracking
        self._jitter_count: int = 0
        self._jitter_mean_ms: float = 0.0
        self._jitter_max_ms: float = 0.0

    def clock_ms(self) -> float:
        return (time.perf_counter_ns() - self._origin_perf_ns) / 1_000_000.0

    def active_deadline_remaining_ms(self, now_ms: Optional[float] = None) -> Optional[float]:
        """Return remaining ms until active watchdog timeout, or None if not ACTIVE."""
        with self._lock:
            if self.state != "ACTIVE" or self._last_active_rx_ms is None:
                return None
            t_ms = self.clock_ms() if now_ms is None else float(now_ms)
            return (self._last_active_rx_ms + self.watchdog_ms) - t_ms

    def _damping_cmd(self, reason: str, seq: Optional[int] = None) -> Dict[str, Any]:
        return {
            "state": self.state,
            "forwarded": False,
            "clamped": False,
            "seq": seq,
            "reason": reason,
            "linear_mps": [0.0, 0.0, 0.0],
            "angular_rps": [0.0, 0.0, 0.0],
        }

    def latch_estop(self, reason: str, now_ms: Optional[float] = None) -> Dict[str, Any]:
        with self._lock:
            if self.state != "DAMPING_ESTOP":
                self._latch_perf_ns = time.perf_counter_ns()
            self.state = "DAMPING_ESTOP"
            if self.latch_reason is None:
                self.latch_reason = reason
            self._state_epoch += 1
            if now_ms is not None and is_finite_wire_number(now_ms) and float(now_ms) > self._max_seen_clock_ms:
                self._max_seen_clock_ms = float(now_ms)
            return self._damping_cmd(self.latch_reason)

    def check_timeout(self, now_ms: Optional[float] = None) -> bool:
        with self._lock:
            if self.state == "DAMPING_ESTOP":
                return True
            t_ms = self.clock_ms() if now_ms is None else validate_limit(now_ms, "now_ms", min_value=0.0, max_value=1e12, allow_min_equal=True)
            if self._last_active_rx_ms is not None and self.state == "ACTIVE":
                if (t_ms - self._last_active_rx_ms) > self.watchdog_ms:
                    self.latch_estop("WATCHDOG_TIMEOUT", now_ms=t_ms)
                    return True
            return False

    def clear_estop(self, now_ms: Optional[float] = None) -> bool:
        """Clear a latched DAMPING_ESTOP into STANDBY, requiring explicit deadman release before re-arming."""
        with self._lock:
            if self._in_ingest:
                raise InputValidationError("REENTRANT_CALL", "Cannot clear E-stop reentrantly during frame ingest.")
            if self.state != "DAMPING_ESTOP":
                raise InputValidationError("NOT_LATCHED", "clear_estop() requires watchdog state == 'DAMPING_ESTOP'.")
            t_ms = self.clock_ms() if now_ms is None else validate_limit(now_ms, "now_ms", min_value=0.0, max_value=1e12, allow_min_equal=True)
            if t_ms < self._max_seen_clock_ms:
                raise InputValidationError("CLOCK_REGRESSION", "clear_estop clock cannot regress behind last observed clock.")
            min_headroom = 2 if now_ms is not None else 3
            if self._max_observed_seq > MAX_SEQ_INT - min_headroom:
                raise InputValidationError("SEQ_EXHAUSTED", "Insufficient sequence headroom remaining to clear E-stop.")
            self._max_seen_clock_ms = max(self._max_seen_clock_ms, t_ms)
            self.state = "STANDBY"
            self.latch_reason = None
            self._last_active_rx_ms = None
            self._latch_perf_ns = None
            self._rearm_requires_deadman_release = True
            self._rearm_min_ts_ms = max(self._max_observed_ts_ms, t_ms + self.max_clock_skew_ms)
            self._rearm_released_seq = self._max_observed_seq
            self._rate_tokens = RATE_BURST_TOKENS
            self._rate_last_ms = t_ms
            self._state_epoch += 1
            return True

    def _consume_rate_token(self, t_ms: float) -> bool:
        if self._rate_last_ms is None:
            self._rate_last_ms = t_ms
            self._rate_tokens = RATE_BURST_TOKENS - 1.0
            return True
        dt_ms = max(0.0, t_ms - self._rate_last_ms)
        self._rate_last_ms = t_ms
        refill = dt_ms * (self.max_rate_hz / 1000.0)
        self._rate_tokens = min(RATE_BURST_TOKENS, self._rate_tokens + refill)
        if self._rate_tokens + 1e-12 < 1.0:
            return False
        self._rate_tokens = max(0.0, self._rate_tokens - 1.0)
        return True

    def ingest_frame(
        self,
        frame: Dict[str, Any],
        *,
        now_ms: Optional[float] = None,
        commit_now_ms: Optional[float] = None,
        live_commit_clock: bool = False,
    ) -> Dict[str, Any]:
        with self._lock:
            if self._in_ingest:
                return self.latch_estop("REENTRANT_INGEST")
            self._in_ingest = True
            entry_epoch = self._state_epoch
            try:
                t_ms = self.clock_ms() if now_ms is None else validate_limit(now_ms, "now_ms", min_value=0.0, max_value=1e12, allow_min_equal=True)
                self.frames_received += 1

                if self.state == "DAMPING_ESTOP":
                    return self._damping_cmd(self.latch_reason or "LATCHED_ESTOP")

                if t_ms < self._max_seen_clock_ms:
                    return self.latch_estop("CLOCK_REGRESSION")

                if self._last_active_rx_ms is not None and self.state == "ACTIVE":
                    if (t_ms - self._last_active_rx_ms) > self.watchdog_ms:
                        return self.latch_estop("WATCHDOG_TIMEOUT", now_ms=t_ms)

                if not isinstance(frame, dict):
                    return self.latch_estop("INVALID_FRAME_TYPE", now_ms=t_ms)
                if frame.get("schema") != UDP_FRAME_SCHEMA:
                    return self.latch_estop("INVALID_FRAME_SCHEMA", now_ms=t_ms)

                seq = frame.get("seq")
                if isinstance(seq, bool) or not isinstance(seq, int) or seq <= 0 or seq > MAX_SEQ_INT:
                    return self.latch_estop("INVALID_SEQUENCE", now_ms=t_ms)
                if seq <= self._max_observed_seq:
                    return self.latch_estop("REPLAY_OR_OUT_OF_ORDER_SEQ", now_ms=t_ms)

                ts_raw = frame.get("timestamp_ms")
                if not is_finite_wire_number(ts_raw) or float(ts_raw) < 0.0:
                    return self.latch_estop("INVALID_TIMESTAMP", now_ms=t_ms)
                ts_ms = normalize_float(float(ts_raw))
                if ts_ms < self._max_observed_ts_ms:
                    return self.latch_estop("TIMESTAMP_REGRESSION", now_ms=t_ms)
                if abs(ts_ms - t_ms) > self.max_clock_skew_ms:
                    return self.latch_estop("CLOCK_SKEW_EXCEEDED", now_ms=t_ms)

                if "deadman_pressed" not in frame or "estop_requested" not in frame:
                    return self.latch_estop("MISSING_SAFETY_FLAGS", now_ms=t_ms)
                try:
                    deadman = require_strict_bool(frame["deadman_pressed"], "deadman_pressed")
                    estop_req = require_strict_bool(frame["estop_requested"], "estop_requested")
                except InputValidationError:
                    return self.latch_estop("INVALID_SAFETY_FLAGS", now_ms=t_ms)

                # Unconditional E-stop path (never blocked by flood gate or kinematic validation).
                # Preserves validated replay watermarks so clear_estop() enforces sequence headroom & skew guards.
                # Once latched in DAMPING_ESTOP, subsequent frames are ignored with zero output until clear_estop().
                if estop_req:
                    self._max_observed_seq = seq
                    self._max_observed_ts_ms = ts_ms
                    self._max_seen_clock_ms = max(self._max_seen_clock_ms, t_ms)
                    self.last_seq = seq
                    return self.latch_estop("ESTOP_REQUESTED", now_ms=t_ms)

                pose = frame.get("pose_6dof")
                vel = frame.get("velocity")
                if not isinstance(pose, dict) or not isinstance(vel, dict):
                    return self.latch_estop("MISSING_KINEMATICS", now_ms=t_ms)

                pos_raw = pose.get("position")
                quat_raw = pose.get("quaternion_xyzw")
                lin_raw = vel.get("linear_mps")
                ang_raw = vel.get("angular_rps")
                if (
                    not isinstance(pos_raw, list)
                    or len(pos_raw) != 3
                    or not all(is_finite_wire_number(v) for v in pos_raw)
                    or not isinstance(quat_raw, list)
                    or len(quat_raw) != 4
                    or not all(is_finite_wire_number(v) for v in quat_raw)
                    or not isinstance(lin_raw, list)
                    or len(lin_raw) != 3
                    or not all(is_finite_wire_number(v) for v in lin_raw)
                    or not isinstance(ang_raw, list)
                    or len(ang_raw) != 3
                    or not all(is_finite_wire_number(v) for v in ang_raw)
                ):
                    return self.latch_estop("INVALID_KINEMATICS", now_ms=t_ms)

                try:
                    qnorm = _safe_quat_norm([float(v) for v in quat_raw])
                except InputValidationError:
                    return self.latch_estop("INVALID_QUATERNION", now_ms=t_ms)
                if abs(qnorm - 1.0) > 1e-3:
                    return self.latch_estop("NON_UNIT_QUATERNION", now_ms=t_ms)

                try:
                    pos_fracs = [Fraction(v) if isinstance(v, (int, decimal.Decimal)) else Fraction(decimal.Decimal(repr(v))) for v in pos_raw]
                    lin_fracs = [Fraction(v) if isinstance(v, (int, decimal.Decimal)) else Fraction(decimal.Decimal(repr(v))) for v in lin_raw]
                    ang_fracs = [Fraction(v) if isinstance(v, (int, decimal.Decimal)) else Fraction(decimal.Decimal(repr(v))) for v in ang_raw]
                    pos_clamped, pos_was_clamped = _clamp_position_inward(pos_fracs, self._eff_pos_frac)
                    lin_clamped, lin_was_clamped = _clamp_vec3_inward(lin_fracs, self._eff_lin_frac)
                    ang_clamped, ang_was_clamped = _clamp_vec3_inward(ang_fracs, self._eff_ang_frac)
                except InputValidationError:
                    return self.latch_estop("CLAMP_ERROR", now_ms=t_ms)

                # Re-check state epoch immediately after computation in case a reentrant stop occurred
                if self._state_epoch != entry_epoch or self.state == "DAMPING_ESTOP":
                    return self._damping_cmd(self.latch_reason or "LATCHED_ESTOP")

                # Fresh commit-clock check in live UDP mode (live_commit_clock=True) AND default/override modes
                if commit_now_ms is not None:
                    c_ms = validate_limit(commit_now_ms, "commit_now_ms", min_value=0.0, max_value=1e12, allow_min_equal=True)
                elif live_commit_clock or now_ms is None:
                    c_ms = self.clock_ms()
                else:
                    c_ms = t_ms

                if c_ms < t_ms:
                    return self.latch_estop("COMMIT_CLOCK_REGRESSION", now_ms=t_ms)
                if self._last_active_rx_ms is not None and self.state == "ACTIVE":
                    if (c_ms - self._last_active_rx_ms) > self.watchdog_ms:
                        return self.latch_estop("WATCHDOG_TIMEOUT_ON_COMMIT", now_ms=c_ms)
                if abs(ts_ms - c_ms) > self.max_clock_skew_ms:
                    return self.latch_estop("COMMIT_SKEW_EXCEEDED", now_ms=c_ms)

                # Advance observed replay watermarks for every valid observed frame
                self._max_observed_seq = seq
                self._max_observed_ts_ms = ts_ms
                self._max_seen_clock_ms = max(self._max_seen_clock_ms, c_ms)

                # Unconditional deadman-release path (never blocked by flood gate; advances rate clock without resetting burst)
                if not deadman:
                    if self._state_epoch != entry_epoch or self.state == "DAMPING_ESTOP":
                        return self._damping_cmd(self.latch_reason or "LATCHED_ESTOP")
                    if self._rearm_requires_deadman_release and ts_ms >= self._rearm_min_ts_ms:
                        self._rearm_requires_deadman_release = False
                        self._rearm_released_seq = seq
                    self.last_seq = seq
                    self.state = "STANDBY"
                    self._last_active_rx_ms = None
                    if self._rate_last_ms is None:
                        self._rate_last_ms = c_ms
                    return self._damping_cmd("DEADMAN_RELEASED", seq=seq)

                # Enforce monotonic token-bucket flood ceiling across STANDBY and ACTIVE for motion frames
                if not self._consume_rate_token(c_ms):
                    return self.latch_estop("FLOOD_RATE_EXCEEDED", now_ms=c_ms)

                if self._rearm_requires_deadman_release or seq <= self._rearm_released_seq:
                    return self._damping_cmd("REARM_DEADMAN_RELEASE_REQUIRED", seq=seq)

                # Final epoch/latch check immediately before ACTIVE state commit
                if self._state_epoch != entry_epoch or self.state == "DAMPING_ESTOP":
                    return self._damping_cmd(self.latch_reason or "LATCHED_ESTOP")

                if self._last_active_rx_ms is not None:
                    dt_ms = c_ms - self._last_active_rx_ms
                    self._jitter_count += 1
                    self._jitter_mean_ms += (dt_ms - self._jitter_mean_ms) / self._jitter_count
                    if dt_ms > self._jitter_max_ms:
                        self._jitter_max_ms = dt_ms

                was_clamped = pos_was_clamped or lin_was_clamped or ang_was_clamped
                if was_clamped:
                    self.clamped_frames += 1

                self.state = "ACTIVE"
                self.last_seq = seq
                self.last_forwarded_seq = seq
                self.frames_forwarded += 1
                self._last_active_rx_ms = c_ms
                commit_ns = time.perf_counter_ns()
                self._last_active_commit_ns = commit_ns

                return {
                    "state": self.state,
                    "forwarded": True,
                    "clamped": was_clamped,
                    "seq": seq,
                    "reason": "OK",
                    "valid_until_perf_ns": commit_ns + int(self.watchdog_ms * 1_000_000),
                    "position": pos_clamped,
                    "linear_mps": lin_clamped,
                    "angular_rps": ang_clamped,
                }
            finally:
                self._in_ingest = False

    def snapshot_stats(self) -> Dict[str, Any]:
        with self._lock:
            return {
                "state": self.state,
                "latch_reason": self.latch_reason,
                "frames_received": self.frames_received,
                "frames_forwarded": self.frames_forwarded,
                "clamped_frames": self.clamped_frames,
                "last_seq": self.last_seq,
                "last_forwarded_seq": self.last_forwarded_seq,
                "last_active_commit_ns": self._last_active_commit_ns,
                "latch_perf_ns": self._latch_perf_ns,
                "inter_arrival_samples": self._jitter_count,
                "inter_arrival_mean_ms": round(normalize_float(self._jitter_mean_ms), 3),
                "inter_arrival_max_ms": round(normalize_float(self._jitter_max_ms), 3),
            }


def _require_loopback_host(host: str) -> str:
    if host != LOOPBACK_HOST:
        raise InputValidationError(
            "LOOPBACK_ONLY_REQUIRED",
            f"UDP teleop loopback strictly requires host '{LOOPBACK_HOST}' (got '{host}').",
        )
    return host


class LoopbackUdpReceiver:
    """Host-local 127.0.0.1 UDP receiver coupled directly to a LoopbackWatchdog."""

    def __init__(self, watchdog: LoopbackWatchdog, host: str = LOOPBACK_HOST, port: int = 0) -> None:
        _require_loopback_host(host)
        if isinstance(port, bool) or not isinstance(port, int) or port < 0 or port > 65535:
            raise InputValidationError("INVALID_PORT", "UDP port must be an integer in [0, 65535].")
        self.watchdog = watchdog
        self.rejected_packets = 0
        self._poll_lock = threading.Lock()
        self._closed = False
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            sock.bind((LOOPBACK_HOST, port))
            self._sock = sock
            self.port = int(sock.getsockname()[1])
        except BaseException:
            sock.close()
            raise

    def close(self) -> None:
        with self._poll_lock:
            if not self._closed:
                self._closed = True
                try:
                    self._sock.close()
                finally:
                    if self.watchdog.state == "ACTIVE":
                        self.watchdog.latch_estop("RECEIVER_CLOSED")

    def __enter__(self) -> "LoopbackUdpReceiver":
        return self

    def __exit__(self, *_: Any) -> None:
        self.close()

    def poll_once(
        self,
        *,
        timeout_ms: float = 20.0,
        expected_sender_port: Optional[int] = None,
    ) -> Optional[Dict[str, Any]]:
        t_limit_ms = validate_limit(timeout_ms, "timeout_ms", min_value=1.0, max_value=5000.0, allow_min_equal=True)
        with self._poll_lock:
            if self._closed:
                return self.watchdog.latch_estop("RECEIVER_CLOSED")
            deadline_ns = time.perf_counter_ns() + int(t_limit_ms * 1_000_000)

            while True:
                if self.watchdog.check_timeout():
                    return self.watchdog._damping_cmd(self.watchdog.latch_reason or "WATCHDOG_TIMEOUT")

                remaining_ms = (deadline_ns - time.perf_counter_ns()) / 1_000_000.0
                if remaining_ms < 0.0:
                    if self.watchdog.check_timeout():
                        return self.watchdog._damping_cmd(self.watchdog.latch_reason or "WATCHDOG_TIMEOUT")
                    return None

                wd_rem = self.watchdog.active_deadline_remaining_ms()
                if wd_rem is not None:
                    if wd_rem < 0.0:
                        self.watchdog.check_timeout()
                        return self.watchdog._damping_cmd(self.watchdog.latch_reason or "WATCHDOG_TIMEOUT")
                    wait_ms = min(remaining_ms, wd_rem)
                else:
                    wait_ms = remaining_ms

                try:
                    self._sock.settimeout(max(wait_ms / 1000.0, 0.001))
                    # Receive full IPv4 UDP datagram before peer check so Winsock WSAEMSGSIZE never latches on spoofed traffic
                    data, addr = self._sock.recvfrom(MAX_IPV4_UDP_BUFFER)
                    recv_perf_ns = time.perf_counter_ns()
                except (socket.timeout, TimeoutError):
                    if self.watchdog.check_timeout():
                        return self.watchdog._damping_cmd(self.watchdog.latch_reason or "WATCHDOG_TIMEOUT")
                    if (deadline_ns - time.perf_counter_ns()) <= 0:
                        return None
                    continue
                except OSError:
                    return self.watchdog.latch_estop("SOCKET_RECV_ERROR")

                recv_ms = (recv_perf_ns - self.watchdog._origin_perf_ns) / 1_000_000.0
                peer_ip, peer_port = addr[0], int(addr[1])
                if peer_ip != LOOPBACK_HOST or (expected_sender_port is not None and peer_port != expected_sender_port):
                    self.rejected_packets += 1
                    if self.watchdog.check_timeout(now_ms=recv_ms):
                        return self.watchdog._damping_cmd(self.watchdog.latch_reason or "WATCHDOG_TIMEOUT")
                    continue

                if len(data) > MAX_UDP_DATAGRAM_BYTES:
                    return self.watchdog.latch_estop("DATAGRAM_TOO_LARGE", now_ms=recv_ms)

                try:
                    frame = _parse_udp_json_object(data)
                except InputValidationError as exc:
                    return self.watchdog.latch_estop(exc.code, now_ms=recv_ms)

                return self.watchdog.ingest_frame(frame, now_ms=recv_ms, live_commit_clock=True)


class LoopbackUdpSender:
    """Host-local 127.0.0.1 UDP sender with private immutable loopback destination."""

    def __init__(self, target_port: int, host: str = LOOPBACK_HOST) -> None:
        _require_loopback_host(host)
        if isinstance(target_port, bool) or not isinstance(target_port, int) or target_port <= 0 or target_port > 65535:
            raise InputValidationError("INVALID_PORT", "Target UDP port must be an integer in [1, 65535].")
        self._target_port: int = int(target_port)
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            sock.settimeout(1.0)
            sock.bind((LOOPBACK_HOST, 0))
            self._sock = sock
            self.local_port = int(sock.getsockname()[1])
        except BaseException:
            sock.close()
            raise

    @property
    def target(self) -> Tuple[str, int]:
        return (LOOPBACK_HOST, self._target_port)

    def close(self) -> None:
        self._sock.close()

    def __enter__(self) -> "LoopbackUdpSender":
        return self

    def __exit__(self, *_: Any) -> None:
        self.close()

    def send_frame(self, frame: Dict[str, Any]) -> int:
        payload = json.dumps(frame, ensure_ascii=True, allow_nan=False).encode("utf-8")
        if len(payload) > MAX_UDP_DATAGRAM_BYTES:
            raise InputValidationError("DATAGRAM_TOO_LARGE", f"Serialized frame exceeds {MAX_UDP_DATAGRAM_BYTES} bytes.")
        return self._sock.sendto(payload, (LOOPBACK_HOST, self._target_port))


def run_teleop_loopback_demo(
    *,
    hz: float = 50.0,
    frames: int = 10,
    watchdog_ms: float = 60.0,
    dropout_ms: float = 140.0,
    max_linear_mps: float = 1.5,
    max_angular_rps: float = 2.0,
    safety_scale: float = 0.90,
    max_clock_skew_ms: float = 100.0,
    max_rate_hz: float = 120.0,
) -> Dict[str, Any]:
    """Run a synthetic host-local 127.0.0.1 UDP loopback teleop demo with clamping and dropout E-stop verification."""
    hz_v = validate_limit(hz, "hz", min_value=5.0, max_value=120.0, allow_min_equal=True)
    if isinstance(frames, bool) or not isinstance(frames, int) or frames < 2 or frames > 200:
        raise InputValidationError("INVALID_LIMIT", "Threshold 'frames' must be an integer in [2, 200].")
    wd_ms = validate_limit(watchdog_ms, "watchdog_ms", min_value=20.0, max_value=4999.0, allow_min_equal=True)
    drop_ms = validate_limit(dropout_ms, "dropout_ms", min_value=20.0, max_value=5000.0, allow_min_equal=False)
    if drop_ms <= wd_ms:
        raise InputValidationError(
            "INVALID_LIMIT",
            f"Loopback E-stop self-test requires dropout_ms ({drop_ms:.1f} ms) > watchdog_ms ({wd_ms:.1f} ms).",
        )
    skew_ms = validate_limit(max_clock_skew_ms, "max_clock_skew_ms", min_value=10.0, max_value=5000.0, allow_min_equal=True)
    rate_hz = validate_limit(max_rate_hz, "max_rate_hz", min_value=5.0, max_value=500.0, allow_min_equal=True)
    if rate_hz < hz_v:
        raise InputValidationError("INVALID_LIMIT", f"Threshold 'max_rate_hz' ({rate_hz}) must be >= 'hz' ({hz_v}).")
    period_ms = 1000.0 / hz_v
    if period_ms >= wd_ms:
        raise InputValidationError(
            "INVALID_LIMIT",
            f"Inter-frame period ({period_ms:.1f} ms) must be strictly less than watchdog_ms ({wd_ms:.1f} ms).",
        )

    watchdog = LoopbackWatchdog(
        watchdog_ms=wd_ms,
        max_clock_skew_ms=skew_ms,
        max_rate_hz=rate_hz,
        max_linear_mps=max_linear_mps,
        max_angular_rps=max_angular_rps,
        safety_scale=safety_scale,
    )
    lin_cap_v = watchdog.max_linear_mps
    scale_v = watchdog.safety_scale

    stop_event = threading.Event()
    sender_errors: List[str] = []
    frames_sent = 0

    with LoopbackUdpReceiver(watchdog, host=LOOPBACK_HOST, port=0) as rx, LoopbackUdpSender(rx.port, host=LOOPBACK_HOST) as tx:
        expected_port = tx.local_port
        period_s = period_ms / 1000.0

        def _sender_worker() -> None:
            nonlocal frames_sent
            try:
                over_vx = normalize_float(lin_cap_v * 1.15)
                if over_vx < MIN_WIRE_MAGNITUDE:
                    over_vx = MIN_WIRE_MAGNITUDE
                nom_vx = normalize_float(min(0.45, lin_cap_v * scale_v * 0.5))
                if 0.0 < abs(nom_vx) < MIN_WIRE_MAGNITUDE:
                    nom_vx = 0.0
                for seq in range(1, frames + 1):
                    if stop_event.is_set():
                        break
                    vx = over_vx if seq == frames else nom_vx
                    frame = {
                        "schema": UDP_FRAME_SCHEMA,
                        "seq": seq,
                        "timestamp_ms": round(watchdog.clock_ms(), 3),
                        "deadman_pressed": True,
                        "estop_requested": False,
                        "pose_6dof": {
                            "position": [0.35, -0.10, 0.95],
                            "quaternion_xyzw": [0.0, 0.0, 0.0, 1.0],
                        },
                        "velocity": {
                            "linear_mps": [vx, 0.0, 0.0],
                            "angular_rps": [0.0, 0.0, 0.25],
                        },
                    }
                    tx.send_frame(frame)
                    frames_sent += 1
                    if seq < frames:
                        stop_event.wait(period_s)
            except Exception as exc:  # pragma: no cover
                sender_errors.append(f"{exc.__class__.__name__}: {exc}")

        cmd_errors: List[str] = []
        observed_active_seqs: List[int] = []
        observed_damping_cmd = False
        last_active_return_ns: Optional[int] = None
        damping_return_ns: Optional[int] = None

        def _within_scale_tol(actual: float, expected: float) -> bool:
            if expected == 0.0:
                return abs(actual) <= 1e-12
            return actual != 0.0 and abs(actual - expected) <= 1e-6 * abs(expected)

        def _audit_returned_cmd(
            cmd: Optional[Dict[str, Any]],
            returned_ns: int,
            *,
            expected_nom_vx: float,
            expected_clamped_vx: float,
            expected_pos: List[float],
            expected_wz: float,
        ) -> None:
            nonlocal observed_damping_cmd, last_active_return_ns, damping_return_ns
            if cmd is None:
                return
            lin = cmd.get("linear_mps")
            ang = cmd.get("angular_rps")
            if (
                not isinstance(lin, list)
                or len(lin) != 3
                or not all(is_finite_wire_number(v) for v in lin)
                or not isinstance(ang, list)
                or len(ang) != 3
                or not all(is_finite_wire_number(v) for v in ang)
            ):
                cmd_errors.append("Returned command contained malformed velocity vectors.")
                return
            if cmd.get("forwarded"):
                if cmd.get("state") != "ACTIVE":
                    cmd_errors.append(f"Forwarded command had unexpected state '{cmd.get('state')}'.")
                valid_until = cmd.get("valid_until_perf_ns")
                if isinstance(valid_until, bool) or not isinstance(valid_until, int):
                    cmd_errors.append("Forwarded ACTIVE command missing validity deadline.")
                elif returned_ns > valid_until:
                    cmd_errors.append("Forwarded ACTIVE command arrived after its watchdog validity deadline.")
                seq_val = cmd.get("seq")
                if isinstance(seq_val, int) and not isinstance(seq_val, bool):
                    observed_active_seqs.append(seq_val)
                    last_active_return_ns = returned_ns
                if _exact_float_sq_norm(lin) > watchdog._eff_lin_frac * watchdog._eff_lin_frac:
                    cmd_errors.append("Forwarded command linear velocity exceeded exact safety cap.")
                if _exact_float_sq_norm(ang) > watchdog._eff_ang_frac * watchdog._eff_ang_frac:
                    cmd_errors.append("Forwarded command angular velocity exceeded exact safety cap.")
                pos = cmd.get("position")
                if (
                    not isinstance(pos, list)
                    or len(pos) != 3
                    or not all(is_finite_wire_number(v) and abs(Fraction.from_float(float(v))) <= watchdog._eff_pos_frac for v in pos)
                ):
                    cmd_errors.append("Forwarded command position exceeded exact safety workspace bound.")
                else:
                    if any(not _within_scale_tol(float(pos[i]), expected_pos[i]) for i in range(3)):
                        cmd_errors.append(f"Forwarded command position {pos} diverged from expected {expected_pos}.")
                expected_ang = [0.0, 0.0, expected_wz]
                if any(not _within_scale_tol(float(ang[i]), expected_ang[i]) for i in range(3)):
                    cmd_errors.append(f"Forwarded command angular_rps {ang} diverged from expected {expected_ang}.")
                if seq_val == frames:
                    if cmd.get("clamped") is not True:
                        cmd_errors.append("Deliberate over-limit final frame was not flagged clamped=True at receiver boundary.")
                    expected_lin = [expected_clamped_vx, 0.0, 0.0]
                    if any(not _within_scale_tol(float(lin[i]), expected_lin[i]) for i in range(3)):
                        cmd_errors.append(
                            f"Clamped final linear_mps {lin} diverged from expected {expected_lin}."
                        )
                elif isinstance(seq_val, int):
                    expected_lin = [expected_nom_vx, 0.0, 0.0]
                    if any(not _within_scale_tol(float(lin[i]), expected_lin[i]) for i in range(3)):
                        cmd_errors.append(f"Nominal linear_mps {lin} diverged from expected {expected_lin}.")
            else:
                if cmd.get("state") == "DAMPING_ESTOP" and not observed_damping_cmd:
                    observed_damping_cmd = True
                    damping_return_ns = returned_ns
                if any(v != 0.0 for v in lin) or any(v != 0.0 for v in ang):
                    cmd_errors.append("Non-forwarded/damping command carried non-zero velocity.")

        # Independent oracle expectations computed directly from exact Decimal Fractions (never reusing receiver clamp helpers)
        scale_oracle = Fraction(decimal.Decimal(repr(scale_v)))
        eff_lin_oracle = Fraction(decimal.Decimal(repr(lin_cap_v))) * scale_oracle
        eff_ang_oracle = Fraction(decimal.Decimal(repr(watchdog.max_angular_rps))) * scale_oracle
        eff_pos_oracle = Fraction(decimal.Decimal(repr(DEFAULT_WORKSPACE_LIMIT_M))) * scale_oracle
        exp_nom_vx = normalize_float(min(0.45, lin_cap_v * scale_v * 0.5))
        if 0.0 < abs(exp_nom_vx) < MIN_WIRE_MAGNITUDE:
            exp_nom_vx = 0.0
        exp_clamped_vx = float(eff_lin_oracle)
        if Fraction.from_float(exp_clamped_vx) > eff_lin_oracle:
            exp_clamped_vx = math.nextafter(exp_clamped_vx, 0.0)
        if abs(exp_clamped_vx) < MIN_WIRE_MAGNITUDE:
            exp_clamped_vx = 0.0
        exp_pos = [
            float(max(-eff_pos_oracle, min(eff_pos_oracle, c)))
            for c in (Fraction(35, 100), Fraction(-10, 100), Fraction(95, 100))
        ]
        exp_wz = float(min(Fraction(25, 100), eff_ang_oracle))

        th = threading.Thread(target=_sender_worker, name="guma-teleop-loopback-sender", daemon=True)
        th.start()
        try:
            stream_deadline = time.perf_counter() + max(2.0, (frames * period_s) + 1.5)
            while watchdog.frames_forwarded < frames and watchdog.state != "DAMPING_ESTOP" and time.perf_counter() < stream_deadline:
                polled = rx.poll_once(timeout_ms=min(20.0, wd_ms * 0.4), expected_sender_port=expected_port)
                _audit_returned_cmd(
                    polled,
                    time.perf_counter_ns(),
                    expected_nom_vx=exp_nom_vx,
                    expected_clamped_vx=exp_clamped_vx,
                    expected_pos=exp_pos,
                    expected_wz=exp_wz,
                )
        finally:
            stop_event.set()
            th.join(timeout=2.0)
        join_clean = not th.is_alive()

        if watchdog.state != "DAMPING_ESTOP":
            drop_deadline = time.perf_counter() + (drop_ms / 1000.0)
            while time.perf_counter() < drop_deadline:
                remaining_ms = (drop_deadline - time.perf_counter()) * 1000.0
                if remaining_ms <= 0.0:
                    break
                polled = rx.poll_once(timeout_ms=max(1.0, min(15.0, remaining_ms)), expected_sender_port=expected_port)
                _audit_returned_cmd(
                    polled,
                    time.perf_counter_ns(),
                    expected_nom_vx=exp_nom_vx,
                    expected_clamped_vx=exp_clamped_vx,
                    expected_pos=exp_pos,
                    expected_wz=exp_wz,
                )
                if watchdog.state == "DAMPING_ESTOP":
                    break
            if not observed_damping_cmd:
                polled = rx.poll_once(timeout_ms=5.0, expected_sender_port=expected_port)
                _audit_returned_cmd(
                    polled,
                    time.perf_counter_ns(),
                    expected_nom_vx=exp_nom_vx,
                    expected_clamped_vx=exp_clamped_vx,
                    expected_pos=exp_pos,
                    expected_wz=exp_wz,
                )

        # Snapshot stats BEFORE rx.__exit__() transitions any remaining ACTIVE state to RECEIVER_CLOSED
        stats = watchdog.snapshot_stats()
        rejected_packets = rx.rejected_packets
        bind_port = rx.port

    last_commit_ns = stats.get("last_active_commit_ns")
    latch_ns = stats.get("latch_perf_ns")
    internal_dropout_ms = (
        (latch_ns - last_commit_ns) / 1_000_000.0
        if last_commit_ns is not None and latch_ns is not None and latch_ns >= last_commit_ns
        else 0.0
    )
    boundary_dropout_ms = (
        (damping_return_ns - last_active_return_ns) / 1_000_000.0
        if last_active_return_ns is not None and damping_return_ns is not None and damping_return_ns >= last_active_return_ns
        else 0.0
    )
    measured_dropout_ms = max(internal_dropout_ms, boundary_dropout_ms)

    errors: List[str] = list(sender_errors) + cmd_errors
    if not join_clean:
        errors.append("Sender thread did not join cleanly within timeout.")
    if frames_sent != frames:
        errors.append(f"Expected {frames} sent frames, sent {frames_sent}.")
    if stats["frames_forwarded"] != frames:
        errors.append(f"Expected {frames} forwarded frames, forwarded {stats['frames_forwarded']}.")
    if observed_active_seqs != list(range(1, frames + 1)):
        errors.append(f"Receiver return boundary missed active sequences: observed {observed_active_seqs}.")
    if stats["last_forwarded_seq"] != frames:
        errors.append(f"Expected last_forwarded_seq={frames}, got {stats['last_forwarded_seq']}.")
    if stats["clamped_frames"] < 1:
        errors.append("Expected at least 1 frame clamped by the 0.90x safety envelope.")

    max_allowed_dropout_ms = wd_ms + 75.0
    if stats["state"] != "DAMPING_ESTOP":
        errors.append(f"Expected DAMPING_ESTOP after {drop_ms:.1f} ms dropout (> {wd_ms:.1f} ms), got {stats['state']}.")
    if stats["latch_reason"] != "WATCHDOG_TIMEOUT":
        errors.append(f"Expected latch_reason='WATCHDOG_TIMEOUT', got '{stats['latch_reason']}'.")
    if not observed_damping_cmd:
        errors.append("Expected an observed zero-velocity DAMPING_ESTOP command from poll_once().")
    if internal_dropout_ms <= wd_ms:
        errors.append(f"Internal latch interval ({internal_dropout_ms:.2f} ms) did not exceed watchdog_ms ({wd_ms:.1f} ms).")
    if measured_dropout_ms > max_allowed_dropout_ms:
        errors.append(
            f"Measured dropout ({measured_dropout_ms:.2f} ms) exceeded upper latency bound ({max_allowed_dropout_ms:.1f} ms)."
        )

    return {
        "schema": "guma_devkit_teleop_loopback/1.0",
        "command": "teleop",
        "mode": "udp_loopback",
        "bind_host": LOOPBACK_HOST,
        "bind_port": bind_port,
        "scope_note": "Host-local 127.0.0.1 synthetic UDP loopback self-test; zero LAN/WAN exposure and zero physical actuator writes.",
        "passed": len(errors) == 0,
        "hz": hz_v,
        "watchdog_ms": wd_ms,
        "dropout_ms": drop_ms,
        "measured_dropout_ms": round(normalize_float(measured_dropout_ms), 2),
        "max_allowed_dropout_ms": round(normalize_float(max_allowed_dropout_ms), 2),
        "safety_scale": scale_v,
        "effective_linear_cap_mps": round(normalize_float(float(watchdog._eff_lin_frac)), 4),
        "effective_angular_cap_rps": round(normalize_float(float(watchdog._eff_ang_frac)), 4),
        "frames_sent": frames_sent,
        "frames_received": stats["frames_received"],
        "frames_forwarded": stats["frames_forwarded"],
        "clamped_frames": stats["clamped_frames"],
        "last_forwarded_seq": stats["last_forwarded_seq"],
        "rejected_packets": rejected_packets,
        "inter_arrival_mean_ms": stats["inter_arrival_mean_ms"],
        "inter_arrival_max_ms": stats["inter_arrival_max_ms"],
        "final_state": stats["state"],
        "latch_reason": stats["latch_reason"],
        "errors": errors,
    }
