#!/usr/bin/env python3
"""Unitree G1 29-DOF MuJoCo PD + 0.90x torque clamping & damping E-stop template.

Runs in pure-stdlib `--dry-run` mode with zero external dependencies, or connects to an
official `unitree_mujoco` G1 MJCF XML when `--scene-xml <path>` is provided and optional
`mujoco` is installed (`pip install mujoco`).
"""

from __future__ import annotations

import argparse
import json
import math
import os
import stat
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

G1_29DOF_JOINTS: Tuple[str, ...] = (
    "left_hip_pitch_joint", "left_hip_roll_joint", "left_hip_yaw_joint",
    "left_knee_joint", "left_ankle_pitch_joint", "left_ankle_roll_joint",
    "right_hip_pitch_joint", "right_hip_roll_joint", "right_hip_yaw_joint",
    "right_knee_joint", "right_ankle_pitch_joint", "right_ankle_roll_joint",
    "waist_yaw_joint", "waist_roll_joint", "waist_pitch_joint",
    "left_shoulder_pitch_joint", "left_shoulder_roll_joint", "left_shoulder_yaw_joint",
    "left_elbow_joint", "left_wrist_roll_joint", "left_wrist_pitch_joint", "left_wrist_yaw_joint",
    "right_shoulder_pitch_joint", "right_shoulder_roll_joint", "right_shoulder_yaw_joint",
    "right_elbow_joint", "right_wrist_roll_joint", "right_wrist_pitch_joint", "right_wrist_yaw_joint",
)

# Conservative synthetic per-joint torque envelopes (Nm) — verify against official Unitree G1 EDU datasheet
SYNTHETIC_TORQUE_LIMITS_NM: Tuple[float, ...] = (
    88.0, 88.0, 88.0, 139.0, 50.0, 50.0,
    88.0, 88.0, 88.0, 139.0, 50.0, 50.0,
    88.0, 50.0, 50.0,
    25.0, 25.0, 25.0, 25.0, 25.0, 5.0, 5.0,
    25.0, 25.0, 25.0, 25.0, 25.0, 5.0, 5.0,
)


def _validate_finite_range(val: float, name: str, lo: float, hi: float, *, allow_lo: bool = False) -> float:
    if isinstance(val, bool) or not isinstance(val, (int, float)) or not math.isfinite(float(val)):
        raise ValueError(f"Parameter '{name}' must be a finite number.")
    f = float(val)
    if (f < lo if allow_lo else f <= lo) or f > hi:
        raise ValueError(f"Parameter '{name}'={f} out of range [{lo}, {hi}].")
    return 0.0 if f == 0.0 else f


def compute_safe_pd_torques(
    q: List[float],
    dq: List[float],
    q_des: List[float],
    *,
    kp: float,
    kd: float,
    damping_kd: float,
    safety_scale: float,
    estop: bool,
) -> Tuple[List[float], int]:
    """Compute 29-DOF PD torques clamped strictly to +/- (safety_scale * limit) with unconditional damping E-stop."""
    kp_v = _validate_finite_range(kp, "kp", 0.0, 300.0, allow_lo=True)
    kd_v = _validate_finite_range(kd, "kd", 1e-6, 50.0, allow_lo=True)
    d_kd_v = _validate_finite_range(damping_kd, "damping_kd", 1e-6, 50.0, allow_lo=True)
    scale_v = _validate_finite_range(safety_scale, "safety_scale", 0.01, 1.0, allow_lo=True)
    if not isinstance(estop, bool):
        raise ValueError("Parameter 'estop' must be a strict boolean.")
    if len(q) != 29 or len(dq) != 29 or len(q_des) != 29:
        raise ValueError("Expected 29-DOF joint vectors.")
    torques: List[float] = []
    clamped_count = 0
    for idx in range(29):
        qi, dqi, qdi = q[idx], dq[idx], q_des[idx]
        if not (math.isfinite(qi) and math.isfinite(dqi) and math.isfinite(qdi)):
            raise ValueError(f"Non-finite joint state at index {idx}.")
        cap = SYNTHETIC_TORQUE_LIMITS_NM[idx] * scale_v
        raw_tau = (-d_kd_v * dqi) if estop else (kp_v * (qdi - qi) - kd_v * dqi)
        if not math.isfinite(raw_tau):
            raise ValueError(f"Non-finite torque computed at joint {idx}.")
        if raw_tau > cap:
            torques.append(cap)
            clamped_count += 1
        elif raw_tau < -cap:
            torques.append(-cap)
            clamped_count += 1
        else:
            torques.append(0.0 if raw_tau == 0.0 else raw_tau)
    return torques, clamped_count


def _validate_local_xml(path: Path) -> Path:
    """Validate top-level scene XML path and ancestors (trusted local MJCF checkout required for nested includes/assets)."""
    raw = str(path)
    if raw.startswith("\\\\") or raw.startswith("//") or raw == "/dev" or raw.startswith("/dev/"):
        raise ValueError("UNC and device paths are rejected.")
    abs_p = Path(os.path.abspath(raw))
    cur = abs_p
    seen = set()
    while str(cur) not in seen:
        seen.add(str(cur))
        st = os.lstat(cur)
        if stat.S_ISLNK(st.st_mode):
            raise ValueError("Symbolic links are rejected.")
        reparse = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0)
        if reparse and (getattr(st, "st_file_attributes", 0) & reparse):
            raise ValueError("Reparse points/symlinks are rejected.")
        if cur.parent == cur:
            break
        cur = cur.parent
    if not stat.S_ISREG(os.lstat(abs_p).st_mode):
        raise ValueError("Scene XML must be a local regular file.")
    return abs_p.resolve(strict=True)


def run_dry_run(steps: int, kp: float, kd: float, damping_kd: float, safety_scale: float) -> Dict[str, Any]:
    q = [0.0] * 29
    dq = [0.0] * 29
    dt = 0.02  # 50 Hz policy step
    max_ratio = 0.0
    active_clamps = 0
    damping_clamps = 0
    damping_sign_checks = 0
    damping_law_ok = True
    final_mode = "ACTIVE"
    for step in range(steps):
        estop = step >= (steps - 5)
        final_mode = "DAMPING_ESTOP" if estop else "ACTIVE"
        if step == (steps - 5) and abs(dq[0]) < 1e-3:
            dq[0] = 0.5  # guarantee known nonzero velocity entering damping phase
        amp = 0.25 * math.sin(2.0 * math.pi * step / max(steps, 1))
        q_des = [amp if i in (0, 3, 6, 9) else 0.0 for i in range(29)]
        # Inject a gain-independent ACTIVE clamp stimulus on step 0 (guaranteed clamp for all kd in [1e-6, 50], kp in [0, 300])
        if step == 0:
            q_des[20] = 1.5
            cap20 = SYNTHETIC_TORQUE_LIMITS_NM[20] * safety_scale
            dq[20] = -max(10.0, (cap20 * 2.0) / kd)
        taus, clamps = compute_safe_pd_torques(
            q, dq, q_des, kp=kp, kd=kd, damping_kd=damping_kd, safety_scale=safety_scale, estop=estop
        )
        if estop:
            damping_clamps += clamps
        else:
            active_clamps += clamps
        for i in range(29):
            cap = SYNTHETIC_TORQUE_LIMITS_NM[i] * safety_scale
            max_ratio = max(max_ratio, abs(taus[i]) / cap if cap > 0 else 0.0)
            if estop and abs(dq[i]) > 1e-6:
                expected_tau = max(-cap, min(cap, -damping_kd * dq[i]))
                if taus[i] * dq[i] >= 0.0 or abs(taus[i] - expected_tau) > 1e-9:
                    damping_law_ok = False
                else:
                    damping_sign_checks += 1
            # Simple damped integration for dry-run verification
            dq[i] = dq[i] * 0.85 + (taus[i] / 50.0) * dt
            q[i] += dq[i] * dt
    total_clamps = active_clamps + damping_clamps
    return {
        "schema": "guma_recipe_mujoco_g1/1.0",
        "mode": "dry_run",
        "passed": (
            max_ratio <= 1.0 + 1e-12
            and active_clamps >= 1
            and damping_law_ok
            and damping_sign_checks >= 1
            and final_mode == "DAMPING_ESTOP"
        ),
        "dof": 29,
        "steps": steps,
        "safety_scale": safety_scale,
        "active_clamped_joint_steps": active_clamps,
        "damping_clamped_joint_steps": damping_clamps,
        "clamped_joint_steps": total_clamps,
        "damping_sign_checks": damping_sign_checks,
        "max_torque_to_scaled_cap_ratio": round(max_ratio, 6),
        "final_mode": final_mode,
        "scope_note": "Offline pure-stdlib 29-DOF PD + 0.90x ACTIVE torque clamp & damping E-stop verification.",
    }


def _verify_g1_direct_torque_mapping(
    mujoco: Any, model: Any, safety_scale: float
) -> Tuple[List[int], List[int], List[int]]:
    """Verify actuation is enabled and all 29 G1 hinge joints map 1:1 to direct undelayed unit-torque actuators."""
    opt = getattr(model, "opt", None)
    dsbl_enum = getattr(mujoco, "mjtDisableBit", None)
    if opt is not None and dsbl_enum is not None:
        act_bit = int(getattr(dsbl_enum, "mjDSBL_ACTUATION", 0))
        if act_bit and (int(getattr(opt, "disableflags", 0)) & act_bit):
            raise ValueError("MuJoCo actuation is disabled (mjDSBL_ACTUATION).")

    jnt_obj = mujoco.mjtObj.mjOBJ_JOINT
    trn_joint = mujoco.mjtTrn.mjTRN_JOINT
    gain_fixed = mujoco.mjtGain.mjGAIN_FIXED
    bias_none = mujoco.mjtBias.mjBIAS_NONE
    dyn_none = mujoco.mjtDyn.mjDYN_NONE
    jnt_hinge = mujoco.mjtJoint.mjJNT_HINGE

    qpos_adrs: List[int] = []
    dof_adrs: List[int] = []
    jnt_id_to_canon: Dict[int, int] = {}

    for canon_idx, jname in enumerate(G1_29DOF_JOINTS):
        jid = int(mujoco.mj_name2id(model, jnt_obj, jname))
        if jid < 0:
            raise ValueError(f"Missing required G1 joint in MJCF model: '{jname}'.")
        if int(model.jnt_type[jid]) != int(jnt_hinge):
            raise ValueError(f"Joint '{jname}' must be a 1-DoF hinge joint.")
        qpos_adrs.append(int(model.jnt_qposadr[jid]))
        dof_adrs.append(int(model.jnt_dofadr[jid]))
        jnt_id_to_canon[jid] = canon_idx

    nhistory_arr = getattr(model, "actuator_nhistory", None)
    delay_arr = getattr(model, "actuator_delay", None)
    ctrllim_arr = getattr(model, "actuator_ctrllimited", None)
    ctrlrng_arr = getattr(model, "actuator_ctrlrange", None)
    forcelim_arr = getattr(model, "actuator_forcelimited", None)
    forcerng_arr = getattr(model, "actuator_forcerange", None)
    actlim_arr = getattr(model, "actuator_actlimited", None)
    act_group_arr = getattr(model, "actuator_group", None)
    # MuJoCo compiles XML `actuatorgroupdisable` into runtime `model.opt.disableactuator` bitmask
    group_disable_mask = int(getattr(opt, "disableactuator", 0)) if opt is not None else 0
    jnt_actfrclim_arr = getattr(model, "jnt_actfrclimited", None)
    jnt_actfrcrng_arr = getattr(model, "jnt_actfrcrange", None)

    canon_to_act: Dict[int, int] = {}
    for act_id in range(int(model.nu)):
        if int(model.actuator_trntype[act_id]) != int(trn_joint):
            continue
        target_jid = int(model.actuator_trnid[act_id][0])
        if target_jid not in jnt_id_to_canon:
            continue
        canon_idx = jnt_id_to_canon[target_jid]
        jname = G1_29DOF_JOINTS[canon_idx]
        if canon_idx in canon_to_act:
            raise ValueError(f"Duplicate actuator mapped to G1 joint '{jname}'.")
        if act_group_arr is not None:
            grp = int(act_group_arr[act_id])
            if 0 <= grp < 31 and (group_disable_mask & (1 << grp)):
                raise ValueError(f"Actuator {act_id} on '{jname}' belongs to disabled actuator group {grp}.")
        if int(model.actuator_dyntype[act_id]) != int(dyn_none):
            raise ValueError(f"Actuator {act_id} on '{jname}' must have direct dynamics (mjDYN_NONE).")
        if int(model.actuator_gaintype[act_id]) != int(gain_fixed):
            raise ValueError(f"Actuator {act_id} on '{jname}' must have fixed gain (mjGAIN_FIXED).")
        if int(model.actuator_biastype[act_id]) != int(bias_none):
            raise ValueError(f"Actuator {act_id} on '{jname}' must have direct torque bias (mjBIAS_NONE).")
        if actlim_arr is not None and int(actlim_arr[act_id]) != 0:
            raise ValueError(f"Actuator {act_id} on '{jname}' must not enable internal activation limits.")
        if nhistory_arr is not None and int(nhistory_arr[act_id]) > 0:
            raise ValueError(f"Actuator {act_id} on '{jname}' has control delay history (nhistory>0).")
        if delay_arr is not None and float(delay_arr[act_id]) > 0.0:
            raise ValueError(f"Actuator {act_id} on '{jname}' has non-zero actuation delay.")

        gain0 = float(model.actuator_gainprm[act_id][0])
        gear0 = float(model.actuator_gear[act_id][0])
        if not (math.isfinite(gain0) and math.isfinite(gear0)) or abs(gain0 - 1.0) > 1e-9 or abs(gear0 - 1.0) > 1e-9:
            raise ValueError(
                f"Actuator {act_id} on '{jname}' must have unit torque transmission (gain=1, gear=1)."
            )

        scaled_cap = SYNTHETIC_TORQUE_LIMITS_NM[canon_idx] * safety_scale
        if ctrllim_arr is not None and ctrlrng_arr is not None and int(ctrllim_arr[act_id]) != 0:
            lo, hi = float(ctrlrng_arr[act_id][0]), float(ctrlrng_arr[act_id][1])
            if not (math.isfinite(lo) and math.isfinite(hi)) or lo > -scaled_cap + 1e-9 or hi < scaled_cap - 1e-9:
                raise ValueError(
                    f"Actuator {act_id} on '{jname}' ctrlrange [{lo}, {hi}] does not cover symmetric [-{scaled_cap:.2f}, +{scaled_cap:.2f}] Nm."
                )
        if forcelim_arr is not None and forcerng_arr is not None and int(forcelim_arr[act_id]) != 0:
            lo, hi = float(forcerng_arr[act_id][0]), float(forcerng_arr[act_id][1])
            if not (math.isfinite(lo) and math.isfinite(hi)) or lo > -scaled_cap + 1e-9 or hi < scaled_cap - 1e-9:
                raise ValueError(
                    f"Actuator {act_id} on '{jname}' forcerange [{lo}, {hi}] does not cover symmetric [-{scaled_cap:.2f}, +{scaled_cap:.2f}] Nm."
                )
        if jnt_actfrclim_arr is not None and jnt_actfrcrng_arr is not None and int(jnt_actfrclim_arr[target_jid]) != 0:
            lo, hi = float(jnt_actfrcrng_arr[target_jid][0]), float(jnt_actfrcrng_arr[target_jid][1])
            if not (math.isfinite(lo) and math.isfinite(hi)) or lo > -scaled_cap + 1e-9 or hi < scaled_cap - 1e-9:
                raise ValueError(
                    f"Joint '{jname}' actuatorfrcrange [{lo}, {hi}] does not cover symmetric [-{scaled_cap:.2f}, +{scaled_cap:.2f}] Nm."
                )
        canon_to_act[canon_idx] = act_id

    if len(canon_to_act) != 29:
        missing = [G1_29DOF_JOINTS[i] for i in range(29) if i not in canon_to_act]
        raise ValueError(f"Missing direct torque actuators for G1 joints: {missing[:5]}")

    act_ids = [canon_to_act[i] for i in range(29)]
    return qpos_adrs, dof_adrs, act_ids


def _check_post_step_health(
    data: Any,
    dof_adrs: List[int],
    act_ids: List[int],
    taus: List[float],
    dq_pre: List[float],
    *,
    safety_scale: float,
    estop: bool,
) -> Optional[str]:
    # Check EVERY qpos and qvel entry (including floating base, not just mapped hinge joints)
    for idx in range(len(data.qpos)):
        if not math.isfinite(float(data.qpos[idx])):
            return f"Non-finite post-step qpos[{idx}]."
    for idx in range(len(data.qvel)):
        if not math.isfinite(float(data.qvel[idx])):
            return f"Non-finite post-step qvel[{idx}]."

    act_force = getattr(data, "actuator_force", None)
    if act_force is not None:
        for i in range(29):
            f_val = float(act_force[act_ids[i]])
            cap = SYNTHETIC_TORQUE_LIMITS_NM[i] * safety_scale
            if not math.isfinite(f_val) or abs(f_val) > cap + 1e-6:
                return f"Applied actuator_force={f_val} on '{G1_29DOF_JOINTS[i]}' exceeded scaled cap {cap:.3f} Nm."
            if abs(f_val - taus[i]) > 1e-6:
                return f"Applied actuator_force={f_val} on '{G1_29DOF_JOINTS[i]}' diverged from commanded {taus[i]:.3f} Nm."
            if estop and abs(dq_pre[i]) > 1e-6 and (f_val * dq_pre[i]) >= 0.0:
                return f"Applied actuator_force on '{G1_29DOF_JOINTS[i]}' failed to oppose velocity during DAMPING_ESTOP."

    qfrc_act = getattr(data, "qfrc_actuator", None)
    if qfrc_act is not None:
        for i in range(29):
            qf_val = float(qfrc_act[dof_adrs[i]])
            cap = SYNTHETIC_TORQUE_LIMITS_NM[i] * safety_scale
            if not math.isfinite(qf_val) or abs(qf_val) > cap + 1e-6:
                return f"Effective qfrc_actuator={qf_val} on '{G1_29DOF_JOINTS[i]}' exceeded scaled cap {cap:.3f} Nm."
            if abs(qf_val - taus[i]) > 1e-6:
                return f"Effective qfrc_actuator={qf_val} on '{G1_29DOF_JOINTS[i]}' diverged from commanded {taus[i]:.3f} Nm."
            if estop and abs(dq_pre[i]) > 1e-6 and (qf_val * dq_pre[i]) >= 0.0:
                return f"Effective joint damping torque on '{G1_29DOF_JOINTS[i]}' failed to oppose velocity during DAMPING_ESTOP."

    warnings_arr = getattr(data, "warning", None)
    if warnings_arr is not None:
        for w_idx, w in enumerate(warnings_arr):
            num = int(getattr(w, "number", 0))
            if num > 0:
                return f"MuJoCo simulator warning index {w_idx} triggered (count={num})."
    return None


def run_mujoco_scene(
    scene_xml: Path, steps: int, kp: float, kd: float, damping_kd: float, safety_scale: float
) -> Dict[str, Any]:
    checked_xml = _validate_local_xml(scene_xml)
    try:
        import mujoco  # type: ignore[import-not-found]
    except ImportError as exc:
        raise RuntimeError("Optional package 'mujoco' is not installed. Run: pip install mujoco") from exc

    model = mujoco.MjModel.from_xml_path(str(checked_xml))
    data = mujoco.MjData(model)
    qpos_adrs, dof_adrs, act_ids = _verify_g1_direct_torque_mapping(mujoco, model, safety_scale)

    active_clamps = 0
    damping_clamps = 0
    damping_sign_checks = 0
    errors: List[str] = []
    final_mode = "ACTIVE"
    for step in range(steps):
        estop = step >= (steps - 5)
        final_mode = "DAMPING_ESTOP" if estop else "ACTIVE"
        q = [float(data.qpos[qpos_adrs[i]]) for i in range(29)]
        dq = [float(data.qvel[dof_adrs[i]]) for i in range(29)]
        amp = 0.25 * math.sin(2.0 * math.pi * step / max(steps, 1))
        q_des = [amp if i in (0, 3, 6, 9) else 0.0 for i in range(29)]
        if step == 0 and not estop and kp > 0.0:
            cap20 = SYNTHETIC_TORQUE_LIMITS_NM[20] * safety_scale
            q_des[20] = q[20] + max(1.5, (cap20 * 2.0) / kp)
        taus, clamps = compute_safe_pd_torques(
            q, dq, q_des, kp=kp, kd=kd, damping_kd=damping_kd, safety_scale=safety_scale, estop=estop
        )
        if estop:
            damping_clamps += clamps
        else:
            active_clamps += clamps
        for i in range(29):
            data.ctrl[act_ids[i]] = taus[i]
        mujoco.mj_step(model, data)
        health_err = _check_post_step_health(data, dof_adrs, act_ids, taus, dq, safety_scale=safety_scale, estop=estop)
        if health_err is not None:
            errors.append(f"Step {step}: {health_err}")
            break
        if estop:
            for i in range(29):
                if abs(dq[i]) > 1e-6:
                    damping_sign_checks += 1

    if active_clamps < 1:
        errors.append("ACTIVE torque clamp was not exercised during headless MuJoCo run (active_clamped_joint_steps=0).")
    if damping_sign_checks < 1:
        errors.append("DAMPING_ESTOP sign/law verification observed 0 non-zero joint velocity steps (stationary scene).")

    return {
        "schema": "guma_recipe_mujoco_g1/1.0",
        "mode": "mujoco_headless",
        "scene_xml": checked_xml.name,
        "passed": len(errors) == 0 and active_clamps >= 1 and damping_sign_checks >= 1 and final_mode == "DAMPING_ESTOP",
        "dof": 29,
        "steps": steps,
        "safety_scale": safety_scale,
        "active_clamped_joint_steps": active_clamps,
        "damping_clamped_joint_steps": damping_clamps,
        "clamped_joint_steps": active_clamps + damping_clamps,
        "damping_sign_checks": damping_sign_checks,
        "final_mode": final_mode,
        "errors": errors,
        "scope_note": "Top-level XML path checked locally; referenced MJCF includes/assets are loaded by MuJoCo from a trusted local scene checkout; requires observed ACTIVE torque clamping and non-zero DAMPING_ESTOP verification.",
    }


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Unitree G1 29-DOF MuJoCo PD + 0.90x torque clamping & damping E-stop template.")
    parser.add_argument("--scene-xml", type=Path, default=None, help="Optional path to official unitree_mujoco G1 scene XML.")
    parser.add_argument("--dry-run", action="store_true", help="Run pure-stdlib 29-DOF PD/clamp/damping verification without MuJoCo.")
    parser.add_argument("--steps", type=int, default=50, help="Simulation steps in [10, 5000] (default: 50).")
    parser.add_argument("--kp", type=float, default=60.0, help="Position stiffness gain in [0, 300] (default: 60.0).")
    parser.add_argument("--kd", type=float, default=2.0, help="Velocity damping gain in [1e-6, 50] (default: 2.0).")
    parser.add_argument("--damping-kd", type=float, default=5.0, help="E-stop damping gain in [1e-6, 50] (default: 5.0).")
    parser.add_argument("--safety-scale", type=float, default=0.90, help="Torque envelope scale in [0.01, 1.0] (default: 0.90).")
    args = parser.parse_args(argv)

    try:
        if args.steps < 10 or args.steps > 5000:
            raise ValueError("Parameter 'steps' must be within [10, 5000].")
        kp = _validate_finite_range(args.kp, "kp", 0.0, 300.0, allow_lo=True)
        kd = _validate_finite_range(args.kd, "kd", 1e-6, 50.0, allow_lo=True)
        d_kd = _validate_finite_range(args.damping_kd, "damping_kd", 1e-6, 50.0, allow_lo=True)
        scale = _validate_finite_range(args.safety_scale, "safety_scale", 0.01, 1.0, allow_lo=True)

        if args.scene_xml is not None and not args.dry_run:
            report = run_mujoco_scene(args.scene_xml, args.steps, kp, kd, d_kd, scale)
        else:
            report = run_dry_run(args.steps, kp, kd, d_kd, scale)
        print(json.dumps(report, indent=2, ensure_ascii=True, allow_nan=False))
        return 0 if report.get("passed") else 1
    except (ValueError, RuntimeError, OSError) as exc:
        err = {"schema": "guma_recipe_error/1.0", "passed": False, "message": str(exc)}
        print(json.dumps(err, indent=2, ensure_ascii=True, allow_nan=False))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
