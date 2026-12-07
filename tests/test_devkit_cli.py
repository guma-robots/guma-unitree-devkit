"""Comprehensive offline unit tests for guma-unitree-devkit (60 tests, zero external deps)."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = REPO_ROOT / "src"
EXAMPLES_DIR = REPO_ROOT / "examples"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from guma_devkit.catalog import ECOSYSTEM_REPOS, query_catalog
from guma_devkit.safety import (
    InputValidationError,
    is_finite_number,
    is_safe_local_subdir,
    load_json_object,
    read_text_bounded,
    smbus_crc8,
    validate_limit,
)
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


def _make_valid_can_line(ts: float, iface: str, can_id: int, seq: int, temp_c: int = 38, curr_deci: int = 20) -> str:
    body = bytes([seq & 0xFF, 0, temp_c & 0xFF, curr_deci & 0xFF, 0x01, 0x10, 0x00])
    crc = smbus_crc8(body)
    return f"({ts:.6f}) {iface} {can_id:03X}#{(body + bytes([crc])).hex().upper()}"


class TestSafetyAndHardenedIO(unittest.TestCase):
    def test_finite_number_rejects_bool_nan_inf_huge_int(self) -> None:
        self.assertTrue(is_finite_number(0))
        self.assertTrue(is_finite_number(-0.0))
        self.assertFalse(is_finite_number(True))
        self.assertFalse(is_finite_number(float("nan")))
        self.assertFalse(is_finite_number(float("inf")))
        self.assertFalse(is_finite_number(10 ** 400))

    def test_validate_limit_rejects_nan_inf_negative_and_bool(self) -> None:
        self.assertEqual(validate_limit(1.5, "x", min_value=0.0, max_value=10.0), 1.5)
        for bad in (float("nan"), float("inf"), float("-inf"), -1.0, 0.0, -0.0, True, 11.0):
            with self.assertRaises(InputValidationError):
                validate_limit(bad, "x", min_value=0.0, max_value=10.0)

    def test_smbus_crc8_known_vector(self) -> None:
        self.assertEqual(smbus_crc8(b"123456789"), 0xF4)

    def test_json_rejects_duplicate_keys_and_nan_constant(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            p_dup = Path(td) / "dup.json"
            p_dup.write_text('{"a": 1, "a": 2}', encoding="utf-8")
            with self.assertRaises(InputValidationError) as ctx1:
                load_json_object(p_dup)
            self.assertEqual(ctx1.exception.code, "DUPLICATE_JSON_KEY")

            p_nan = Path(td) / "nan.json"
            p_nan.write_text('{"a": NaN}', encoding="utf-8")
            with self.assertRaises(InputValidationError) as ctx2:
                load_json_object(p_nan)
            self.assertEqual(ctx2.exception.code, "NONSTANDARD_JSON_CONSTANT")

    def test_bounded_read_rejects_oversize_and_unc_and_root_escape(self) -> None:
        with self.assertRaises(InputValidationError) as ctx_unc:
            read_text_bounded(Path("\\\\server\\share\\file.json"))
        self.assertEqual(ctx_unc.exception.code, "UNSAFE_PATH_REJECTED")

        with tempfile.TemporaryDirectory() as td:
            p_big = Path(td) / "big.txt"
            p_big.write_text("x" * 128, encoding="utf-8")
            with self.assertRaises(InputValidationError) as ctx_big:
                read_text_bounded(p_big, max_bytes=64)
            self.assertEqual(ctx_big.exception.code, "FILE_TOO_LARGE")

            sub = Path(td) / "sub"
            sub.mkdir()
            with self.assertRaises(InputValidationError) as ctx_root:
                read_text_bounded(p_big, root_dir=sub)
            self.assertEqual(ctx_root.exception.code, "PATH_OUTSIDE_ROOT")

    def test_binary_file_rejected_fail_closed(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "bin.json"
            p.write_bytes(b"{\x00}")
            with self.assertRaises(InputValidationError) as ctx:
                validate_semantic_map(p)
            self.assertEqual(ctx.exception.code, "BINARY_INPUT_REJECTED")

    def test_m2_rejects_escaped_lone_surrogates_in_json(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "surrogate.json"
            p.write_text('{"bad": "\\ud800"}', encoding="utf-8")
            with self.assertRaises(InputValidationError) as ctx:
                load_json_object(p)
            self.assertEqual(ctx.exception.code, "INVALID_UNICODE_SURROGATE")

    def test_m2_duplicate_surrogate_key_raises_surrogate_error_first(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "dup_surrogate.json"
            p.write_text('{"\\ud800": 1, "\\ud800": 2}', encoding="utf-8")
            with self.assertRaises(InputValidationError) as ctx:
                load_json_object(p)
            self.assertEqual(ctx.exception.code, "INVALID_UNICODE_SURROGATE")


class TestCatalogAndDoctor(unittest.TestCase):
    def test_catalog_lists_and_filters(self) -> None:
        all_res = query_catalog()
        self.assertEqual(all_res["count"], len(ECOSYSTEM_REPOS))
        b2_res = query_catalog(robot="b2", license_filter="Apache-2.0")
        names = {r["name"] for r in b2_res["repositories"]}
        self.assertIn("unitree-layered-semantic-map", names)
        self.assertNotIn("dexhand-can-protocol-tools", names)

    def test_doctor_passes_with_cyclonedds_0102_sample(self) -> None:
        res = run_doctor(
            dds_xml=EXAMPLES_DIR / "sample_cyclonedds.xml",
            env={"ROS_DOMAIN_ID": "12", "RMW_IMPLEMENTATION": "rmw_cyclonedds_cpp"},
        )
        self.assertTrue(res["passed"])
        self.assertEqual(res["errors"], [])

    def test_doctor_rejects_invalid_domain_id_and_rmw(self) -> None:
        res1 = run_doctor(env={"ROS_DOMAIN_ID": "999"})
        self.assertFalse(res1["passed"])
        res2 = run_doctor(env={"RMW_IMPLEMENTATION": "rmw_unknown_cpp"})
        self.assertFalse(res2["passed"])

    def test_doctor_rejects_xml_doctype_and_bad_lease(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            p_dtd = Path(td) / "dtd.xml"
            p_dtd.write_text('<!DOCTYPE foo [<!ENTITY x "y">]><CycloneDDS/>', encoding="utf-8")
            res1 = run_doctor(dds_xml=p_dtd, env={})
            self.assertFalse(res1["passed"])

            p_lease = Path(td) / "bad_lease.xml"
            p_lease.write_text(
                '<CycloneDDS><Domain><Discovery><LeaseDuration>abc</LeaseDuration></Discovery></Domain></CycloneDDS>',
                encoding="utf-8",
            )
            res2 = run_doctor(dds_xml=p_lease, env={})
            self.assertFalse(res2["passed"])

    def test_doctor_rejects_unsupported_uri_scheme(self) -> None:
        res = run_doctor(env={"CYCLONEDDS_URI": "http://example.invalid/dds.xml"})
        self.assertFalse(res["passed"])

    def test_m4_doctor_validates_all_domains_and_rejects_unknown_tags(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "multi_domain_bad.xml"
            p.write_text(
                '<CycloneDDS><Domain id="0"><Discovery><LeaseDuration>1000ms</LeaseDuration></Discovery></Domain>'
                '<Domain id="1"><UnknownChildTag/></Domain></CycloneDDS>',
                encoding="utf-8",
            )
            res = run_doctor(dds_xml=p, env={})
            self.assertFalse(res["passed"])

    def test_m4_doctor_rejects_duplicate_lease_and_unvalidated_section(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            p1 = Path(td) / "dup_lease.xml"
            p1.write_text(
                '<CycloneDDS><Domain><Discovery><LeaseDuration>1000ms</LeaseDuration><LeaseDuration>bad</LeaseDuration></Discovery></Domain></CycloneDDS>',
                encoding="utf-8",
            )
            self.assertFalse(run_doctor(dds_xml=p1, env={})["passed"])

            p2 = Path(td) / "internal_section.xml"
            p2.write_text(
                '<CycloneDDS><Domain><Internal><Unvalidated/></Internal></Domain></CycloneDDS>',
                encoding="utf-8",
            )
            self.assertFalse(run_doctor(dds_xml=p2, env={})["passed"])

    def test_m4_doctor_rejects_unexpected_attrs_text_and_oversized_int(self) -> None:
        bad_xmls = [
            '<CycloneDDS><Domain><General><Transport bad="1">udp</Transport></General></Domain></CycloneDDS>',
            '<CycloneDDS><Domain><General><Interfaces><NetworkInterface name="eth0">junk</NetworkInterface></Interfaces></General></Domain></CycloneDDS>',
            '<CycloneDDS><Domain><General><Interfaces><NetworkInterface name="eth0">   </NetworkInterface></Interfaces></General></Domain></CycloneDDS>',
            '<CycloneDDS><Domain><Discovery><Peers><Peer address="eth0" extra="1"/></Peers></Discovery></Domain></CycloneDDS>',
            '<CycloneDDS><Domain><Discovery><Peers><Peer address="eth0"> </Peer></Peers></Discovery></Domain></CycloneDDS>',
            '<CycloneDDS><Domain><General>mixed text<Transport>udp</Transport></General></Domain></CycloneDDS>',
            f'<CycloneDDS><Domain><General><MaxMessageSize>{"9" * 5000}B</MaxMessageSize></General></Domain></CycloneDDS>',
        ]
        with tempfile.TemporaryDirectory() as td:
            for idx, body in enumerate(bad_xmls):
                p = Path(td) / f"bad_{idx}.xml"
                p.write_text(body, encoding="utf-8")
                res = run_doctor(dds_xml=p, env={})
                self.assertFalse(res["passed"], f"Expected XML case {idx} to fail")

    def test_m4_doctor_accepts_valid_full_subset_xml(self) -> None:
        xml_ok = (
            '<CycloneDDS xmlns="https://cdds.io/config"><Domain id="any">'
            '<General><Interfaces><NetworkInterface name="eth0"/></Interfaces>'
            '<AllowMulticast>default</AllowMulticast><MaxMessageSize>65500B</MaxMessageSize>'
            '<Transport>udp</Transport></General>'
            '<Discovery><ParticipantIndex>auto</ParticipantIndex><LeaseDuration>1000ms</LeaseDuration>'
            '<Peers><Peer address="eth0"/></Peers></Discovery>'
            '</Domain></CycloneDDS>'
        )
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "ok_full.xml"
            p.write_text(xml_ok, encoding="utf-8")
            self.assertTrue(run_doctor(dds_xml=p, env={})["passed"])

    def test_m7_workspace_rejects_unc_path(self) -> None:
        unc = Path("\\\\server\\share\\workspace")
        with self.assertRaises(InputValidationError) as c1:
            query_catalog(workspace=unc)
        self.assertEqual(c1.exception.code, "UNSAFE_PATH_REJECTED")
        with self.assertRaises(InputValidationError) as c2:
            run_doctor(workspace=unc, env={})
        self.assertEqual(c2.exception.code, "UNSAFE_PATH_REJECTED")

    def test_m7_is_safe_local_subdir_uses_lstat_only(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            real_sub = root / "guma-unitree-devkit"
            real_sub.mkdir()
            reg_file = root / "not_a_dir"
            reg_file.write_text("x", encoding="utf-8")
            self.assertTrue(is_safe_local_subdir(root, "guma-unitree-devkit"))
            self.assertFalse(is_safe_local_subdir(root, "not_a_dir"))
            self.assertFalse(is_safe_local_subdir(root, "missing"))
            self.assertFalse(is_safe_local_subdir(root, "../escape"))


class TestSemanticMapH1AndM3(unittest.TestCase):
    def test_sample_semantic_map_passes(self) -> None:
        res = validate_semantic_map(EXAMPLES_DIR / "sample_semantic_map.json")
        self.assertTrue(res["passed"])
        self.assertEqual(len(res["layers_present"]), 9)
        self.assertEqual(res["fence_crossings"], [])

    def test_h1_rejects_road_wholly_inside_keepout_polygon(self) -> None:
        doc = json.loads((EXAMPLES_DIR / "sample_semantic_map.json").read_text(encoding="utf-8"))
        # Huge fence enclosing ALL road nodes without intersecting any edge boundary
        doc["layers"]["L7"]["keep_out_polygons"] = [
            {"id": "enclosing_zone", "vertices": [[-10.0, -10.0], [20.0, -10.0], [20.0, 20.0], [-10.0, 20.0]]}
        ]
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "inside.json"
            p.write_text(json.dumps(doc), encoding="utf-8")
            res = validate_semantic_map(p)
            self.assertFalse(res["passed"])
            self.assertTrue(any(v["reason"] == "contained_in_or_on_fence" for v in res["fence_crossings"]))

    def test_h1_rejects_edge_crossing_concave_polygon(self) -> None:
        doc = json.loads((EXAMPLES_DIR / "sample_semantic_map.json").read_text(encoding="utf-8"))
        # Concave C-shaped fence whose inner arm intersects edge (0,0)->(3,0)
        doc["layers"]["L7"]["keep_out_polygons"] = [
            {"id": "concave_c", "vertices": [[1.0, -2.0], [2.5, -2.0], [2.5, 2.0], [1.0, 2.0], [1.0, 1.0], [1.8, 1.0], [1.8, -1.0], [1.0, -1.0]]}
        ]
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "concave.json"
            p.write_text(json.dumps(doc), encoding="utf-8")
            res = validate_semantic_map(p)
            self.assertFalse(res["passed"])

    def test_h1_rejects_self_intersecting_bowtie_and_extreme_coords(self) -> None:
        doc = json.loads((EXAMPLES_DIR / "sample_semantic_map.json").read_text(encoding="utf-8"))
        doc["layers"]["L7"]["keep_out_polygons"] = [
            {"id": "bowtie", "vertices": [[0.0, 5.0], [2.0, 7.0], [2.0, 5.0], [0.0, 7.0]]}
        ]
        doc["layers"]["L5"]["nodes"][0]["x"] = 1e10
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "bad_ring.json"
            p.write_text(json.dumps(doc), encoding="utf-8")
            res = validate_semantic_map(p)
            self.assertFalse(res["passed"])
            self.assertGreaterEqual(len(res["errors"]), 2)

    def test_h1_rejects_malformed_l5_l7_containers(self) -> None:
        doc = json.loads((EXAMPLES_DIR / "sample_semantic_map.json").read_text(encoding="utf-8"))
        doc["layers"]["L5"] = "corrupted"
        doc["layers"]["L7"] = {"keep_out_polygons": "not_a_list"}
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "bad_containers.json"
            p.write_text(json.dumps(doc), encoding="utf-8")
            res = validate_semantic_map(p)
            self.assertFalse(res["passed"])

    def test_h1_exact_rational_catches_grazing_crossing_outside_endpoints_and_midpoint(self) -> None:
        doc = json.loads((EXAMPLES_DIR / "sample_semantic_map.json").read_text(encoding="utf-8"))
        doc["layers"]["L5"] = {
            "nodes": [{"id": "a", "x": 0.0, "y": 0.0}, {"id": "b", "x": 10.0, "y": 0.0}],
            "edges": [{"from": "a", "to": "b"}],
        }
        # Both endpoints (0,0), (10,0) and midpoint (5,0) are outside, but fence grazes y=0 by 1e-10 around x=1
        doc["layers"]["L7"]["keep_out_polygons"] = [
            {
                "id": "grazing_fence",
                "vertices": [
                    [0.9999999999, -1e-10],
                    [1.0000000001, -1e-10],
                    [1.0000000001, 1.0],
                    [0.9999999999, 1.0],
                ],
            }
        ]
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "grazing.json"
            p.write_text(json.dumps(doc), encoding="utf-8")
            res = validate_semantic_map(p)
            self.assertFalse(res["passed"])
            self.assertTrue(any(v["reason"] == "intersects_fence_boundary" for v in res["fence_crossings"]))

    def test_h1_exact_decimal_no_binary_float_rounding(self) -> None:
        # 25-digit decimal coordinates that IEEE-754 float64 would collapse to identical 1.0, hiding a grazing crossing
        raw_map = (
            '{"schema":"open_9layer_semantic_map/1.0","layers":{'
            '"L1":{},"L2":{},"L3":{},"L4":{},'
            '"L5":{"nodes":[{"id":"a","x":0,"y":1},{"id":"b","x":10,"y":1}],"edges":[{"from":"a","to":"b"}]},'
            '"L6":{},'
            '"L7":{"keep_out_polygons":[{"id":"ultra_grazing","vertices":['
            '[1, 0.9999999999999999999999999],'
            '[2, 0.9999999999999999999999999],'
            '[2, 2],'
            '[1, 2]'
            ']}]},'
            '"L8":{},"L9":{}}}'
        )
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "exact_dec.json"
            p.write_text(raw_map, encoding="utf-8")
            res = validate_semantic_map(p)
            self.assertFalse(res["passed"])
            self.assertTrue(any(v["reason"] == "intersects_fence_boundary" for v in res["fence_crossings"]))

    def test_m3_rejects_single_polygon_exceeding_256_vertices(self) -> None:
        import math
        doc = json.loads((EXAMPLES_DIR / "sample_semantic_map.json").read_text(encoding="utf-8"))
        ring = [[round(10.0 + math.cos(2.0 * math.pi * i / 257.0), 6), round(10.0 + math.sin(2.0 * math.pi * i / 257.0), 6)] for i in range(257)]
        doc["layers"]["L7"]["keep_out_polygons"] = [{"id": "poly257", "vertices": ring}]
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "poly257.json"
            p.write_text(json.dumps(doc), encoding="utf-8")
            with self.assertRaises(InputValidationError) as ctx:
                validate_semantic_map(p)
            self.assertEqual(ctx.exception.code, "BUDGET_EXCEEDED")


class TestTeleopH2AndM2(unittest.TestCase):
    def test_sample_teleop_passes(self) -> None:
        res = validate_teleop_frame(EXAMPLES_DIR / "sample_teleop_frame.json")
        self.assertTrue(res["passed"])
        self.assertTrue(res["motion_permitted"])

    def test_h2_rejects_nan_inf_negative_limits_in_api(self) -> None:
        for kw in (
            {"max_linear_mps": float("nan")},
            {"max_angular_rps": float("inf")},
            {"max_linear_mps": -1.0},
            {"safety_scale": 1.5},
            {"safety_scale": 0.0},
        ):
            with self.assertRaises(InputValidationError):
                validate_teleop_frame(EXAMPLES_DIR / "sample_teleop_frame.json", **kw)

    def test_m2_handles_huge_finite_velocity_without_overflow_crash(self) -> None:
        doc = json.loads((EXAMPLES_DIR / "sample_teleop_frame.json").read_text(encoding="utf-8"))
        doc["velocity"]["linear_mps"] = [1e308, 1e308, 0.0]
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "huge_v.json"
            p.write_text(json.dumps(doc), encoding="utf-8")
            res = validate_teleop_frame(p)
            self.assertFalse(res["passed"])

    def test_estop_or_released_deadman_holds_zero_velocity(self) -> None:
        doc = json.loads((EXAMPLES_DIR / "sample_teleop_frame.json").read_text(encoding="utf-8"))
        doc["dead_man"] = False
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "hold.json"
            p.write_text(json.dumps(doc), encoding="utf-8")
            res = validate_teleop_frame(p)
            self.assertTrue(res["passed"])
            self.assertFalse(res["motion_permitted"])


class TestRetargetAndBenchM6(unittest.TestCase):
    def test_sample_motion_descriptor_passes_and_rejects_bad_scale(self) -> None:
        res = audit_motion_descriptor(EXAMPLES_DIR / "sample_motion_descriptor.json")
        self.assertTrue(res["passed"])
        with self.assertRaises(InputValidationError):
            audit_motion_descriptor(EXAMPLES_DIR / "sample_motion_descriptor.json", safety_scale=float("nan"))

    def test_sample_box_episode_and_safe_abort_pass(self) -> None:
        res = evaluate_box_episode(EXAMPLES_DIR / "sample_box_episode.json")
        self.assertTrue(res["passed"])
        self.assertEqual(res["outcome"], "COMPLETED_PLACE")

        doc = json.loads((EXAMPLES_DIR / "sample_box_episode.json").read_text(encoding="utf-8"))
        doc["state_sequence"] = ["approach", "align", "align", "safe_abort"]
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "abort.json"
            p.write_text(json.dumps(doc), encoding="utf-8")
            res_ab = evaluate_box_episode(p)
            self.assertTrue(res_ab["passed"])
            self.assertEqual(res_ab["outcome"], "SAFE_ABORT")

    def test_m6_incomplete_prefix_rejected_by_default_allowed_with_flag(self) -> None:
        doc = json.loads((EXAMPLES_DIR / "sample_box_episode.json").read_text(encoding="utf-8"))
        doc["state_sequence"] = ["approach", "align", "grasp"]
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "prefix.json"
            p.write_text(json.dumps(doc), encoding="utf-8")
            res_strict = evaluate_box_episode(p, allow_partial=False)
            self.assertFalse(res_strict["passed"])
            res_part = evaluate_box_episode(p, allow_partial=True)
            self.assertTrue(res_part["passed"])
            self.assertEqual(res_part["outcome"], "PARTIAL_PREFIX_OK")


class TestCanDiagnosticsH3(unittest.TestCase):
    def test_sample_candump_passes(self) -> None:
        res = diagnose_candump(EXAMPLES_DIR / "sample_candump.log")
        self.assertTrue(res["passed"])
        self.assertEqual(res["telemetry_frames"], 3)
        self.assertEqual(res["telemetry_streams"], 1)

    def test_h3_unrelated_traffic_cannot_mask_telemetry_heartbeat_gap(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "masked_gap.log"
            # Stream 0x201 has a 250ms gap (>100ms), while unrelated 0x100 traffic fires every 20ms
            lines = [
                _make_valid_can_line(1000.000, "can0", 0x201, 1),
                "(1000.050000) can0 100#01020304",
                "(1000.100000) can0 100#01020304",
                "(1000.150000) can0 100#01020304",
                "(1000.200000) can0 100#01020304",
                _make_valid_can_line(1000.250, "can0", 0x201, 2),
            ]
            p.write_text("\n".join(lines) + "\n", encoding="utf-8")
            res = diagnose_candump(p, max_gap_ms=100.0)
            self.assertFalse(res["passed"])
            self.assertEqual(res["heartbeat_gaps"], 1)

    def test_h3_single_telemetry_frame_rejected_insufficient_samples(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "one_frame.log"
            p.write_text(_make_valid_can_line(1000.0, "can0", 0x201, 1) + "\n", encoding="utf-8")
            res = diagnose_candump(p)
            self.assertFalse(res["passed"])
            self.assertTrue(any("INSUFFICIENT_TELEMETRY_SAMPLES" in e for e in res["errors"]))

    def test_h3_rejects_bad_id_width_wrong_len_fd_rtr_and_huge_ts(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "syntax_mix.log"
            p.write_text(
                "\n".join(
                    [
                        _make_valid_can_line(1000.000, "can0", 0x201, 1),
                        _make_valid_can_line(1000.020, "can0", 0x201, 2),
                        "(1000.030000) can0 0201#0102030405060708",  # 4-hex invalid width
                        "(1000.040000) can0 201#0102",  # wrong length on telemetry ID
                        "(1000.050000) can0 201##10102030405060708",  # CAN-FD on telemetry ID
                        "(1000.060000) can0 201#R8",  # RTR on telemetry ID
                        f"({'9' * 400}.0) can0 100#01",  # oversized timestamp
                    ]
                ) + "\n",
                encoding="utf-8",
            )
            res = diagnose_candump(p)
            self.assertFalse(res["passed"])
            self.assertGreaterEqual(len(res["errors"]), 5)

    def test_h2_can_rejects_nan_thresholds(self) -> None:
        with self.assertRaises(InputValidationError):
            diagnose_candump(EXAMPLES_DIR / "sample_candump.log", max_temp_c=float("nan"))
        with self.assertRaises(InputValidationError):
            diagnose_candump(EXAMPLES_DIR / "sample_candump.log", max_gap_ms=-5.0)

    def test_h3_rejects_malformed_fd_rtr_outside_telemetry_range_and_low_min_samples(self) -> None:
        with self.assertRaises(InputValidationError) as ctx:
            diagnose_candump(EXAMPLES_DIR / "sample_candump.log", min_stream_samples=1)
        self.assertEqual(ctx.exception.code, "INVALID_LIMIT")

        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "bad_fd_rtr.log"
            p.write_text(
                "\n".join(
                    [
                        _make_valid_can_line(1000.000, "can0", 0x201, 1),
                        _make_valid_can_line(1000.020, "can0", 0x201, 2),
                        "(1000.030000) can0 100##Z",
                        "(1000.040000) can0 100#R99",
                    ]
                ) + "\n",
                encoding="utf-8",
            )
            res = diagnose_candump(p)
            self.assertFalse(res["passed"])
            self.assertGreaterEqual(len(res["errors"]), 2)

    def test_h3_rejects_canfd_reserved_flag_bit_and_invalid_dlc(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "bad_fd_flags_dlc.log"
            p.write_text(
                "\n".join(
                    [
                        _make_valid_can_line(1000.000, "can0", 0x201, 1),
                        _make_valid_can_line(1000.020, "can0", 0x201, 2),
                        "(1000.030000) can0 100##801",  # flag nibble 8 sets reserved bit 3
                        "(1000.040000) can0 100##1010203040506070809",  # 9-byte DLC is invalid in ISO 11898-1
                    ]
                ) + "\n",
                encoding="utf-8",
            )
            res = diagnose_candump(p)
            self.assertFalse(res["passed"])
            self.assertGreaterEqual(len(res["errors"]), 2)


class TestBrainV1AuditorM5(unittest.TestCase):
    def test_sample_readonly_plan_passes(self) -> None:
        res = audit_skill_plan(EXAMPLES_DIR / "sample_brain_plan.json", read_only=True)
        self.assertTrue(res["passed"])
        self.assertTrue(res["plan_authorized"])

    def test_m5_rejects_non_bool_read_only_and_unknown_params(self) -> None:
        with self.assertRaises(InputValidationError):
            audit_skill_plan(EXAMPLES_DIR / "sample_brain_plan.json", read_only=0)  # type: ignore[arg-type]

        doc = json.loads((EXAMPLES_DIR / "sample_brain_plan.json").read_text(encoding="utf-8"))
        doc["steps"].append({"skill": "inspect_battery", "params": {"unexpected": 1}})
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "extra.json"
            p.write_text(json.dumps(doc), encoding="utf-8")
            res = audit_skill_plan(p, read_only=True)
            self.assertFalse(res["passed"])

    def test_m5_suppresses_motion_authorization_when_any_step_fails(self) -> None:
        doc = {
            "plan_id": "mixed_plan",
            "heartbeat_age_ms": 20,
            "estop": False,
            "steps": [
                {"skill": "navigate_waypoint", "params": {"x": 1.0, "y": 0.0, "speed_mps": 0.5}},
                {"skill": "unknown_skill", "params": {}},
                {"skill": "safe_stop", "params": {}},
            ],
        }
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "mixed.json"
            p.write_text(json.dumps(doc), encoding="utf-8")
            res = audit_skill_plan(p, read_only=False)
            self.assertFalse(res["passed"])
            self.assertFalse(res["plan_authorized"])
            self.assertFalse(res["verdicts"][0]["authorized"])
            self.assertTrue(res["verdicts"][2]["authorized"])  # safe_stop stays allowed


class TestCLISubprocessExitCodes(unittest.TestCase):
    def _run_cli(self, *cli_args: str) -> subprocess.CompletedProcess[str]:
        env = dict(os.environ)
        env["PYTHONPATH"] = str(SRC_DIR)
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        return subprocess.run(
            [sys.executable, "-B", "-m", "guma_devkit", *cli_args],
            capture_output=True,
            text=True,
            env=env,
            timeout=20,
        )

    def test_exit_0_across_all_10_subcommands(self) -> None:
        cmds = [
            ["catalog", "--format", "json"],
            ["doctor", "--dds-xml", str(EXAMPLES_DIR / "sample_cyclonedds.xml"), "--strict"],
            ["map", str(EXAMPLES_DIR / "sample_semantic_map.json"), "--strict"],
            ["teleop", str(EXAMPLES_DIR / "sample_teleop_frame.json"), "--strict"],
            ["retarget", str(EXAMPLES_DIR / "sample_motion_descriptor.json"), "--strict"],
            ["bench", str(EXAMPLES_DIR / "sample_box_episode.json"), "--strict"],
            ["can", str(EXAMPLES_DIR / "sample_candump.log"), "--strict"],
            ["brain-v1", str(EXAMPLES_DIR / "sample_brain_plan.json"), "--strict"],
            ["mission", str(EXAMPLES_DIR / "sample_quadruped_mission.json"), "--strict"],
            ["sim2real", str(EXAMPLES_DIR / "sample_sim2real_bundle.json"), "--strict"],
        ]
        for c in cmds:
            proc = self._run_cli(*c)
            self.assertEqual(proc.returncode, 0, f"CLI failed for {c}: {proc.stdout} {proc.stderr}")
            self.assertIsInstance(json.loads(proc.stdout), dict)

    def test_exit_1_semantic_failure_under_strict_and_0_in_report_mode(self) -> None:
        doc = json.loads((EXAMPLES_DIR / "sample_box_episode.json").read_text(encoding="utf-8"))
        doc["state_sequence"] = ["approach", "align"]  # incomplete prefix
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "inc.json"
            p.write_text(json.dumps(doc), encoding="utf-8")
            p_strict = self._run_cli("bench", str(p), "--strict")
            self.assertEqual(p_strict.returncode, 1)
            self.assertFalse(json.loads(p_strict.stdout)["passed"])

            p_report = self._run_cli("bench", str(p))
            self.assertEqual(p_report.returncode, 0)
            self.assertFalse(json.loads(p_report.stdout)["passed"])

    def test_exit_2_on_missing_file_and_nan_cli_threshold(self) -> None:
        p1 = self._run_cli("map", str(EXAMPLES_DIR / "does_not_exist.json"), "--strict")
        self.assertEqual(p1.returncode, 2)
        self.assertEqual(json.loads(p1.stdout)["error_code"], "FILE_NOT_FOUND")

        p2 = self._run_cli("teleop", str(EXAMPLES_DIR / "sample_teleop_frame.json"), "--max-linear", "nan", "--strict")
        self.assertEqual(p2.returncode, 2)
        self.assertEqual(json.loads(p2.stdout)["error_code"], "INVALID_LIMIT")

        p3 = self._run_cli("can", str(EXAMPLES_DIR / "sample_candump.log"), "--max-gap-ms", "-1", "--strict")
        self.assertEqual(p3.returncode, 2)
        self.assertEqual(json.loads(p3.stdout)["error_code"], "INVALID_LIMIT")



class TestQuadrupedMissionV110(unittest.TestCase):
    def test_catalog_includes_all_10_repos_and_mission_filter(self) -> None:
        all_res = query_catalog()
        self.assertEqual(all_res["count"], 10)
        self.assertIn("unitree-sim2real-preflight-bench", {r["name"] for r in all_res["repositories"]})
        all_names = {r["name"] for r in all_res["repositories"]}
        self.assertIn("unitree-quadruped-inspection-mission", all_names)
        self.assertIn("unitree-app-bridge-sdk", all_names)
        ex_res = query_catalog(robot="b2-ex")
        ex_names = {r["name"] for r in ex_res["repositories"]}
        self.assertIn("unitree-quadruped-inspection-mission", ex_names)
        self.assertIn("guma-unitree-devkit", ex_names)

    def test_sample_quadruped_mission_passes(self) -> None:
        res = validate_quadruped_mission(EXAMPLES_DIR / "sample_quadruped_mission.json")
        self.assertTrue(res["passed"])
        self.assertTrue(res["closed_loop_ok"])
        self.assertEqual(res["hazard_violations"], [])
        self.assertEqual(res["waypoint_count"], 5)

    def test_mission_rejects_non_ex_in_zone1_and_non_heavy_in_fire(self) -> None:
        base = json.loads((EXAMPLES_DIR / "sample_quadruped_mission.json").read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as td:
            d1 = dict(base, robot_profile="b2", environment_class="oilfield_zone1")
            p1 = Path(td) / "b2_zone1.json"
            p1.write_text(json.dumps(d1), encoding="utf-8")
            self.assertFalse(validate_quadruped_mission(p1)["passed"])

            d2 = dict(base, robot_profile="as2_w", environment_class="fire_emergency")
            p2 = Path(td) / "as2w_fire.json"
            p2.write_text(json.dumps(d2), encoding="utf-8")
            self.assertFalse(validate_quadruped_mission(p2)["passed"])

    def test_mission_rejects_open_loop_by_default_allows_with_flag(self) -> None:
        doc = json.loads((EXAMPLES_DIR / "sample_quadruped_mission.json").read_text(encoding="utf-8"))
        doc["waypoints"] = [
            {"id": "dock_01", "x": 0.0, "y": 0.0},
            {"id": "valve_n", "x": 12.0, "y": 0.0},
            {"id": "manifold_e", "x": 12.0, "y": 8.0},
        ]
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "open_loop.json"
            p.write_text(json.dumps(doc), encoding="utf-8")
            self.assertFalse(validate_quadruped_mission(p, require_closed_loop=True)["passed"])
            res_open = validate_quadruped_mission(p, require_closed_loop=False)
            self.assertTrue(res_open["passed"])
            self.assertFalse(res_open["closed_loop_ok"])

    def test_mission_exact_rational_distinguishes_clearance_vs_crossing_and_estop(self) -> None:
        # 1 + 1e-25 is strictly clear of y=1 in exact rational math, whereas binary float64 rounds it onto y=1 (false contact)
        raw_clear = (
            '{"robot_profile":"b2_ex","environment_class":"oilfield_zone1",'
            '"payload_kg":10,"planned_speed_mps":0.8,"max_slope_deg":10,"battery_reserve_pct":30,"estop_tested":true,'
            '"waypoints":[{"id":"dock","x":0,"y":1},{"id":"p1","x":10,"y":1},{"id":"p2","x":10,"y":5},{"id":"p3","x":0,"y":5},{"id":"dock","x":0,"y":1}],'
            '"hazard_polygons":[{"id":"strictly_clear","vertices":[[2,1.0000000000000000000000001],[3,1.0000000000000000000000001],[3,2],[2,2]]}]}'
        )
        raw_cross = (
            '{"robot_profile":"b2_ex","environment_class":"oilfield_zone1",'
            '"payload_kg":10,"planned_speed_mps":0.8,"max_slope_deg":10,"battery_reserve_pct":30,"estop_tested":false,'
            '"waypoints":[{"id":"dock","x":0,"y":1},{"id":"p1","x":10,"y":1},{"id":"p2","x":10,"y":5},{"id":"p3","x":0,"y":5},{"id":"dock","x":0,"y":1}],'
            '"hazard_polygons":[{"id":"grazing","vertices":[[2,0.9999999999999999999999999],[3,0.9999999999999999999999999],[3,2],[2,2]]}]}'
        )
        with tempfile.TemporaryDirectory() as td:
            p_clear = Path(td) / "exact_clear.json"
            p_clear.write_text(raw_clear, encoding="utf-8")
            res_clear = validate_quadruped_mission(p_clear)
            self.assertTrue(res_clear["passed"])
            self.assertEqual(res_clear["hazard_violations"], [])

            p_cross = Path(td) / "haz_estop.json"
            p_cross.write_text(raw_cross, encoding="utf-8")
            res = validate_quadruped_mission(p_cross)
            self.assertFalse(res["passed"])
            self.assertGreaterEqual(len(res["hazard_violations"]), 1)
            self.assertTrue(any("estop_tested" in e for e in res["errors"]))

    def test_mission_rejects_ambiguous_return_id_and_overlong_ids(self) -> None:
        doc = json.loads((EXAMPLES_DIR / "sample_quadruped_mission.json").read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as td:
            # Final waypoint reuses dock_01 ID at a far location -> rejected even with require_closed_loop=False
            d1 = dict(doc)
            d1["waypoints"] = [
                {"id": "dock_01", "x": 0.0, "y": 0.0},
                {"id": "valve_n", "x": 12.0, "y": 0.0},
                {"id": "dock_01", "x": 12.0, "y": 8.0},
            ]
            p1 = Path(td) / "dup_open.json"
            p1.write_text(json.dumps(d1), encoding="utf-8")
            self.assertFalse(validate_quadruped_mission(p1, require_closed_loop=False)["passed"])

            # Overlong >128-char hazard ID rejected cleanly without echoing full string into diagnostics
            d2 = dict(doc)
            d2["hazard_polygons"] = [
                {"id": "H" * 300, "vertices": [[3.0, 2.5], [8.0, 2.5], [8.0, 6.0], [3.0, 6.0]]}
            ]
            p2 = Path(td) / "long_id.json"
            p2.write_text(json.dumps(d2), encoding="utf-8")
            r2 = validate_quadruped_mission(p2)
            self.assertFalse(r2["passed"])
            self.assertTrue(all(len(e) < 256 for e in r2["errors"]))

    def test_mission_rejects_malformed_hazard_container_and_over_cap_waypoints(self) -> None:
        doc = json.loads((EXAMPLES_DIR / "sample_quadruped_mission.json").read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as td:
            d1 = dict(doc, hazard_polygons="not_a_list")
            p1 = Path(td) / "bad_hz.json"
            p1.write_text(json.dumps(d1), encoding="utf-8")
            self.assertFalse(validate_quadruped_mission(p1)["passed"])

            d2 = dict(doc, waypoints=[{"id": f"w{i}", "x": float(i), "y": 0.0} for i in range(501)])
            p2 = Path(td) / "too_many_wps.json"
            p2.write_text(json.dumps(d2), encoding="utf-8")
            with self.assertRaises(InputValidationError) as ctx:
                validate_quadruped_mission(p2)
            self.assertEqual(ctx.exception.code, "BUDGET_EXCEEDED")



class TestSim2RealPreflightV120(unittest.TestCase):
    def test_sample_sim2real_bundle_passes(self) -> None:
        res = validate_sim2real_preflight(EXAMPLES_DIR / "sample_sim2real_bundle.json")
        self.assertTrue(res["passed"])
        self.assertTrue(res["canonical_sdk2_order_match"])
        self.assertEqual(res["reordered_joint_count"], 2)
        self.assertEqual(res["decimation"], 10)
        self.assertEqual(res["safety_scale_exact"], "9/10")
        self.assertTrue(res["physical_checklist_passed"])

    def test_sim2real_all_4_profiles_pass_including_quadruped_no_gantry(self) -> None:
        from guma_devkit.validators import SIM2REAL_PREFLIGHT_PROFILES

        cases = [
            ("h2_x_31dof", 31, [180.0] * 31, [5.0] * 31, [120.0] * 31, 6.0, 102, True),
            ("go2_12dof", 12, [30.0] * 12, [1.0] * 12, [30.0] * 12, 2.0, 45, False),
            ("b2_12dof", 12, [160.0] * 12, [5.0] * 12, [150.0] * 12, 4.0, 45, False),
        ]
        with tempfile.TemporaryDirectory() as td:
            for prof, dof, kp, kd, trq, ekd, obs_dim, gantry in cases:
                joints = list(SIM2REAL_PREFLIGHT_PROFILES[prof]["joints"])
                doc = {
                    "bundle_id": f"synthetic_{prof}",
                    "robot_profile": prof,
                    "dof": dof,
                    "sim_joint_order": joints,
                    "sdk2_joint_order": joints,
                    "policy_hz": 50,
                    "low_level_hz": 500,
                    "kp": kp,
                    "kd": kd,
                    "torque_limits_nm": trq,
                    "damping_estop_kd": ekd,
                    "expected_obs_dim": obs_dim,
                    "expected_action_dim": dof,
                    "sim_quat_order": "wxyz",
                    "sdk2_quat_order": "wxyz",
                    "quat_remap_enabled": False,
                    "physical_checklist": {
                        "mujoco_dry_run_passed": True,
                        "wired_estop_verified": True,
                        "overhead_gantry_ready": gantry,
                    },
                }
                p = Path(td) / f"{prof}.json"
                p.write_text(json.dumps(doc), encoding="utf-8")
                self.assertTrue(validate_sim2real_preflight(p)["passed"], f"Failed for {prof}")

    def test_sim2real_rejects_bad_bijection_decimation_and_undamped_kp(self) -> None:
        doc = json.loads((EXAMPLES_DIR / "sample_sim2real_bundle.json").read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as td:
            d0 = dict(doc, sim_to_sdk2_map=list(range(29)))  # disagrees with swapped hip joints
            p0 = Path(td) / "bad_perm.json"
            p0.write_text(json.dumps(d0), encoding="utf-8")
            self.assertFalse(validate_sim2real_preflight(p0)["passed"])

            d1 = dict(doc, policy_hz=60, low_level_hz=500)
            p1 = Path(td) / "bad_dec.json"
            p1.write_text(json.dumps(d1), encoding="utf-8")
            self.assertFalse(validate_sim2real_preflight(p1)["passed"])

            d2 = dict(doc, kd=[0.0] + doc["kd"][1:])
            p2 = Path(td) / "undamped.json"
            p2.write_text(json.dumps(d2), encoding="utf-8")
            r2 = validate_sim2real_preflight(p2)
            self.assertFalse(r2["passed"])
            self.assertTrue(any("undamped" in e for e in r2["errors"]))

    def test_sim2real_exact_rational_torque_cap_and_bad_scale(self) -> None:
        doc = json.loads((EXAMPLES_DIR / "sample_sim2real_bundle.json").read_text(encoding="utf-8"))
        raw_ok = json.dumps(doc).replace("88.0", "108.0", 1)
        raw_bad = json.dumps(doc).replace("88.0", "108.0000000000000000000000001", 1)
        with tempfile.TemporaryDirectory() as td:
            p_ok = Path(td) / "ok_108.json"
            p_ok.write_text(raw_ok, encoding="utf-8")
            self.assertTrue(validate_sim2real_preflight(p_ok, safety_scale="0.90")["passed"])
            p_bad = Path(td) / "bad_108.json"
            p_bad.write_text(raw_bad, encoding="utf-8")
            self.assertFalse(validate_sim2real_preflight(p_bad, safety_scale="0.90")["passed"])
            with self.assertRaises(InputValidationError) as ctx:
                validate_sim2real_preflight(p_ok, safety_scale="nan")
            self.assertEqual(ctx.exception.code, "INVALID_LIMIT")

    def test_sim2real_rejects_quat_mismatch_double_swap_and_humanoid_no_gantry(self) -> None:
        doc = json.loads((EXAMPLES_DIR / "sample_sim2real_bundle.json").read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as td:
            d1 = dict(doc, sim_quat_order="xyzw", quat_remap_enabled=False)
            p1 = Path(td) / "q_mis.json"
            p1.write_text(json.dumps(d1), encoding="utf-8")
            self.assertFalse(validate_sim2real_preflight(p1)["passed"])

            d2 = dict(doc, sim_quat_order="wxyz", quat_remap_enabled=True)
            p2 = Path(td) / "q_dbl.json"
            p2.write_text(json.dumps(d2), encoding="utf-8")
            self.assertFalse(validate_sim2real_preflight(p2)["passed"])

            d3 = json.loads(json.dumps(doc))
            d3["physical_checklist"]["overhead_gantry_ready"] = False
            p3 = Path(td) / "no_gantry.json"
            p3.write_text(json.dumps(d3), encoding="utf-8")
            self.assertFalse(validate_sim2real_preflight(p3)["passed"])

    def test_sim2real_rejects_overlong_id_and_oversized_joint_list(self) -> None:
        doc = json.loads((EXAMPLES_DIR / "sample_sim2real_bundle.json").read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as td:
            d1 = dict(doc, bundle_id=" " * 140)
            p1 = Path(td) / "long_id.json"
            p1.write_text(json.dumps(d1), encoding="utf-8")
            r1 = validate_sim2real_preflight(p1)
            self.assertFalse(r1["passed"])
            self.assertTrue(any("128-character" in e for e in r1["errors"]))

            d2 = dict(doc, robot_profile="unknown_profile", kp=[10.0] * 65)
            p2 = Path(td) / "many_kp.json"
            p2.write_text(json.dumps(d2), encoding="utf-8")
            with self.assertRaises(InputValidationError) as ctx:
                validate_sim2real_preflight(p2)
            self.assertEqual(ctx.exception.code, "BUDGET_EXCEEDED")


if __name__ == "__main__":
    unittest.main()
