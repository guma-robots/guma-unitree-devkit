"""Comprehensive unit tests for guma-unitree-devkit (pure Python 3.10+ stdlib)."""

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
if os.environ.get("GUMA_TEST_INSTALLED") != "1" and str(SRC_DIR) not in sys.path:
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
        if os.environ.get("GUMA_TEST_INSTALLED") == "1":
            env.pop("PYTHONPATH", None)
        else:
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


class TestRoutingAndLoopbackV130(unittest.TestCase):
    def _run_cli(self, *cli_args: str, cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
        env = dict(os.environ)
        if os.environ.get("GUMA_TEST_INSTALLED") == "1":
            env.pop("PYTHONPATH", None)
        else:
            env["PYTHONPATH"] = str(SRC_DIR)
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        return subprocess.run(
            [sys.executable, "-B", "-m", "guma_devkit", *cli_args],
            cwd=str(cwd) if cwd is not None else None,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            env=env,
            timeout=25,
        )

    def test_v130_version_catalog_and_empty_cwd_cli_contract(self) -> None:
        from guma_devkit import __version__

        self.assertEqual(__version__, "1.4.0")
        with tempfile.TemporaryDirectory() as td:
            empty_cwd = Path(td).resolve()
            proc = self._run_cli("--version", cwd=empty_cwd)
            self.assertEqual(proc.returncode, 0)
            self.assertIn("1.4.0", proc.stdout)

            p_cat = self._run_cli("catalog", "--format", "json", cwd=empty_cwd)
            self.assertEqual(p_cat.returncode, 0)
            cat = json.loads(p_cat.stdout)
            by_name = {r["name"]: r for r in cat["repositories"]}
            self.assertEqual(by_name["guma-unitree-devkit"]["version"], "1.4.0")
            self.assertEqual(by_name["unitree-sim2real-preflight-bench"]["version"], "2.1.0")
            self.assertEqual(by_name["unitree-quadruped-inspection-mission"]["version"], "2.1.0")
            self.assertEqual(by_name["guma-motion-studio"]["version"], "1.1.0")
            self.assertEqual(by_name["guma-motion-studio"]["companion_command"], "guma-motion-studio")
            self.assertEqual(by_name["unitree-layered-semantic-map"]["version"], "1.1.0")
            self.assertEqual(by_name["unitree-layered-semantic-map"]["companion_command"], "unitree-semantic-map")
            self.assertEqual(by_name["humanoid-motion-retarget-cluster"]["companion_command"], "motion-cluster-cli")
            self.assertEqual(by_name["unitree-box-carrying-bench"]["companion_command"], "box-carry-bench")
            self.assertEqual(by_name["dexhand-can-protocol-tools"]["companion_command"], "dexhand-can-cli")

            # Verify loopback demo runs cleanly from an empty directory without examples/
            p_loop = self._run_cli("teleop", "--loopback", "--frames", "4", "--watchdog-ms", "50", "--dropout-ms", "110", "--strict", cwd=empty_cwd)
            self.assertEqual(p_loop.returncode, 0, f"{p_loop.stdout}\n{p_loop.stderr}")
            self.assertEqual(json.loads(p_loop.stdout)["final_state"], "DAMPING_ESTOP")

    def test_v130_graph_astar_sample_semantic_map_and_near_tie_shortest_path(self) -> None:
        from guma_devkit.routing import plan_semantic_map_route

        res = plan_semantic_map_route(EXAMPLES_DIR / "sample_semantic_map.json")
        self.assertTrue(res["passed"])
        self.assertTrue(res["route_requested"])
        route = res["route"]
        self.assertTrue(route["found"])
        self.assertEqual(route["mode"], "graph")
        self.assertEqual(route["node_ids"], ["n_dock", "n_aisle", "n_bay"])
        self.assertTrue(route["verified_collision_free"])
        self.assertAlmostEqual(route["distance_m"], 3.0 + (3.0**2 + 2.0**2) ** 0.5, places=4)

        # Near-tie shortest path test: 'a' pops first with g(m)=8.0; 'b' relaxes m to 8.0 - 5e-13.
        # Restoring a 1e-12 relaxation threshold would wrongly keep s -> a -> m -> g!
        doc = json.loads((EXAMPLES_DIR / "sample_semantic_map.json").read_text(encoding="utf-8"))
        doc["layers"]["L5"] = {
            "nodes": [
                {"id": "s", "x": 0, "y": 0},
                {"id": "a", "x": 0, "y": 4},
                {"id": "b", "x": 5e-13, "y": 4},
                {"id": "m", "x": 4, "y": 4},
                {"id": "g", "x": 0, "y": 10},
            ],
            "edges": [
                {"from": "s", "to": "a"},
                {"from": "a", "to": "m"},
                {"from": "s", "to": "b"},
                {"from": "b", "to": "m"},
                {"from": "m", "to": "g"},
            ],
        }
        doc["layers"]["L7"]["keep_out_polygons"] = []
        with tempfile.TemporaryDirectory() as td:
            p = Path(td).resolve() / "tie.json"
            p.write_text(json.dumps(doc), encoding="utf-8")
            r_tie = plan_semantic_map_route(p, start="s", goal="g")
            self.assertTrue(r_tie["passed"])
            self.assertEqual(r_tie["route"]["node_ids"], ["s", "b", "m", "g"])

    def test_v130_serialized_waypoint_clearance_fails_closed_for_both_decimal_and_binary64(self) -> None:
        from fractions import Fraction
        from guma_devkit.routing import plan_semantic_map_route

        # Case 1: decimal rounding onto fence y=4.0
        res = plan_semantic_map_route(
            EXAMPLES_DIR / "sample_semantic_map.json",
            start="3.0,3.9999999999999999999999999",
            goal="3.0,3.0",
            mode="grid",
            resolution="0.5",
        )
        self.assertFalse(res["passed"])
        self.assertEqual(res["route"]["reason"], "SERIALIZED_WAYPOINT_COLLISION")

        # Case 2: IEEE-754 binary64 value of 0.3 is ~0.2999999999999999889 < 0.299999999999999995 (inside fence!)
        doc = json.loads((EXAMPLES_DIR / "sample_semantic_map.json").read_text(encoding="utf-8"))
        doc["layers"]["L5"] = {"nodes": [{"id": "s", "x": 0.3, "y": 0.5}, {"id": "g", "x": 0.3, "y": 1.5}], "edges": [{"from": "s", "to": "g"}]}
        doc["layers"]["L7"]["keep_out_polygons"] = [
            {"id": "bin64_edge", "vertices": [[0.0, 0.0], [0.299999999999999995, 0.0], [0.299999999999999995, 2.0], [0.0, 2.0]]}
        ]
        raw_bin64 = json.dumps(doc).replace("0.29999999999999999", "0.299999999999999995")
        # Write exact 18-digit decimal literal directly
        raw_bin64 = (
            '{"schema":"open_9layer_semantic_map/1.0","layers":{'
            '"L1":{},"L2":{},"L3":{},"L4":{},'
            '"L5":{"nodes":[{"id":"s","x":0.3,"y":0.5},{"id":"g","x":0.3,"y":1.5}],"edges":[{"from":"s","to":"g"}]},'
            '"L6":{},"L7":{"keep_out_polygons":[{"id":"bin64_edge","vertices":[[0,0],[0.299999999999999995,0],[0.299999999999999995,2],[0,2]]}]},'
            '"L8":{},"L9":{}}}'
        )
        with tempfile.TemporaryDirectory() as td:
            p = Path(td).resolve() / "bin64_fence.json"
            p.write_text(raw_bin64, encoding="utf-8")
            r_b64 = plan_semantic_map_route(p, start="s", goal="g")
            self.assertFalse(r_b64["passed"])
            self.assertEqual(r_b64["route"]["reason"], "SERIALIZED_WAYPOINT_COLLISION")

            # Safe detour is NOT discarded when direct edge fails binary64 serialization clearance
            raw_detour = (
                '{"schema":"open_9layer_semantic_map/1.0","layers":{'
                '"L1":{},"L2":{},"L3":{},"L4":{},'
                '"L5":{"nodes":[{"id":"s","x":0.5,"y":0.5},{"id":"mid","x":0.3,"y":1.0},{"id":"detour","x":2.0,"y":1.0},{"id":"g","x":0.5,"y":1.5}],'
                '"edges":[{"from":"s","to":"mid"},{"from":"mid","to":"g"},{"from":"s","to":"detour"},{"from":"detour","to":"g"}]},'
                '"L6":{},"L7":{"keep_out_polygons":[{"id":"bin64_edge","vertices":[[0,0],[0.299999999999999995,0],[0.299999999999999995,2],[0,2]]}]},'
                '"L8":{},"L9":{}}}'
            )
            p_det = Path(td).resolve() / "bin64_detour.json"
            p_det.write_text(raw_detour, encoding="utf-8")
            r_det = plan_semantic_map_route(p_det, start="s", goal="g")
            self.assertTrue(r_det["passed"], r_det)
            self.assertEqual(r_det["route"]["node_ids"], ["s", "detour", "g"])

            # Unsupported schema and multi-floor declarations fail closed
            doc_unsup = json.loads((EXAMPLES_DIR / "sample_semantic_map.json").read_text(encoding="utf-8"))
            doc_unsup["schema"] = "open_9layer_semantic_map/2.0"
            doc_unsup["floors"] = [{"id": "F1"}]
            p_unsup = Path(td).resolve() / "unsupported_schema.json"
            p_unsup.write_text(json.dumps(doc_unsup), encoding="utf-8")
            self.assertFalse(validate_semantic_map(p_unsup)["passed"])
            self.assertFalse(plan_semantic_map_route(p_unsup)["passed"])

        # Out-of-range Fraction(10**400) raises structured INVALID_LIMIT without OverflowError
        with self.assertRaises(InputValidationError) as ctx_frac:
            plan_semantic_map_route(EXAMPLES_DIR / "sample_semantic_map.json", resolution=Fraction(10**400))
        self.assertEqual(ctx_frac.exception.code, "INVALID_LIMIT")

    def test_v130_grid_astar_respects_max_coord_bound_and_detours_around_fence(self) -> None:
        from guma_devkit.routing import plan_semantic_map_route
        from guma_devkit.safety import MAX_COORD_ABS

        res = plan_semantic_map_route(
            EXAMPLES_DIR / "sample_semantic_map.json",
            start="3.0,3.0",
            goal="3.0,6.5",
            mode="grid",
            resolution="0.5",
        )
        self.assertTrue(res["passed"])
        route = res["route"]
        self.assertTrue(route["found"])
        self.assertTrue(route["verified_collision_free"])
        self.assertGreater(route["distance_m"], 3.5)

        # Near +MAX_COORD_ABS boundary: grid padding must NEVER emit waypoints > 1_000_000.0
        doc = json.loads((EXAMPLES_DIR / "sample_semantic_map.json").read_text(encoding="utf-8"))
        doc["layers"]["L5"] = {"nodes": [{"id": "n0", "x": 999999, "y": 0}, {"id": "n1", "x": 999999, "y": 4}], "edges": []}
        doc["layers"]["L7"]["keep_out_polygons"] = [
            {"id": "edge_wall", "vertices": [[999998.5, 1.5], [1000000.0, 1.5], [1000000.0, 2.5], [999998.5, 2.5]]}
        ]
        with tempfile.TemporaryDirectory() as td:
            p = Path(td).resolve() / "boundary.json"
            p.write_text(json.dumps(doc), encoding="utf-8")
            r_b = plan_semantic_map_route(p, start="999999.5,0.5", goal="999999.5,3.5", mode="grid", resolution="0.5")
            self.assertTrue(r_b["passed"], r_b)
            for wp in r_b["route"]["waypoints"]:
                self.assertLessEqual(abs(wp["x"]), MAX_COORD_ABS)
                self.assertLessEqual(abs(wp["y"]), MAX_COORD_ABS)

            # Off-grid goal with all 4 containing-cell corners blocked still connects via clear adjacent neighbor
            doc_og = json.loads((EXAMPLES_DIR / "sample_semantic_map.json").read_text(encoding="utf-8"))
            doc_og["layers"]["L5"] = {"nodes": [{"id": "n0", "x": 0.0, "y": 0.0}], "edges": []}
            # Goal at (2.25, 2.25) with res=0.5 has containing-cell corners (2.0,2.0),(2.5,2.0),(2.0,2.5),(2.5,2.5).
            # Place small keep-out squares covering all 4 corners while leaving a clear corridor from (2.0, 1.5)!
            doc_og["layers"]["L7"]["keep_out_polygons"] = [
                {"id": "c1", "vertices": [[1.95, 1.95], [2.05, 1.95], [2.05, 2.05], [1.95, 2.05]]},
                {"id": "c2", "vertices": [[2.45, 1.95], [2.55, 1.95], [2.55, 2.05], [2.45, 2.05]]},
                {"id": "c3", "vertices": [[1.95, 2.45], [2.05, 2.45], [2.05, 2.55], [1.95, 2.55]]},
                {"id": "c4", "vertices": [[2.45, 2.45], [2.55, 2.45], [2.55, 2.55], [2.45, 2.55]]},
                {"id": "mid_block", "vertices": [[0.8, 0.8], [1.3, 0.8], [1.3, 1.3], [0.8, 1.3]]},
            ]
            p_og = Path(td).resolve() / "offgrid_corners.json"
            p_og.write_text(json.dumps(doc_og), encoding="utf-8")
            r_og = plan_semantic_map_route(p_og, start="0.0,0.0", goal="2.25,2.25", mode="grid", resolution="0.5")
            self.assertTrue(r_og["passed"], r_og)
            self.assertTrue(r_og["route"]["verified_collision_free"])

    def test_v130_endpoint_disambiguation_directed_validation_and_json_int_cap(self) -> None:
        from guma_devkit.routing import plan_semantic_map_route

        # Blank endpoint rejected (never silently defaulted)
        with self.assertRaises(InputValidationError) as ctx_blank:
            plan_semantic_map_route(EXAMPLES_DIR / "sample_semantic_map.json", start="   ")
        self.assertEqual(ctx_blank.exception.code, "INVALID_ROUTE_ENDPOINT")

        # Node ID containing comma works when matched or prefixed with node:
        doc = json.loads((EXAMPLES_DIR / "sample_semantic_map.json").read_text(encoding="utf-8"))
        doc["layers"]["L5"]["nodes"][0]["id"] = "dock,0"
        doc["layers"]["L5"]["edges"][0]["from"] = "dock,0"
        doc["layers"]["L5"]["edges"][0]["directed"] = "yes"  # invalid bool caught by shared map validator!
        with tempfile.TemporaryDirectory() as td:
            p_bad = Path(td).resolve() / "bad_dir.json"
            p_bad.write_text(json.dumps(doc), encoding="utf-8")
            self.assertFalse(validate_semantic_map(p_bad)["passed"])
            r_bad = plan_semantic_map_route(p_bad, start="node:dock,0", goal="n_bay")
            self.assertFalse(r_bad["passed"])
            self.assertEqual(r_bad["route"]["reason"], "MAP_VALIDATION_FAILED")

            doc["layers"]["L5"]["edges"][0]["directed"] = True
            p_ok = Path(td).resolve() / "comma_id.json"
            p_ok.write_text(json.dumps(doc), encoding="utf-8")
            r_ok = plan_semantic_map_route(p_ok, start="node:dock,0", goal="n_bay")
            self.assertTrue(r_ok["passed"])
            self.assertEqual(r_ok["route"]["node_ids"][0], "dock,0")

            # Huge JSON integer (including 65-char signed literal) and 80-digit float rejected in BOTH modes
            p_huge = Path(td).resolve() / "huge_int.json"
            p_huge.write_text('{"x": -' + ("9" * 64) + "}", encoding="utf-8")
            with self.assertRaises(InputValidationError) as ctx_int:
                load_json_object(p_huge)
            self.assertEqual(ctx_int.exception.code, "NON_FINITE_NUMBER")

            p_long_dec = Path(td).resolve() / "long_dec.json"
            p_long_dec.write_text('{"x": 1.' + ("1" * 80) + "}", encoding="utf-8")
            with self.assertRaises(InputValidationError) as ctx_dec_default:
                load_json_object(p_long_dec, parse_exact_decimals=False)
            self.assertEqual(ctx_dec_default.exception.code, "NON_FINITE_NUMBER")
            with self.assertRaises(InputValidationError) as ctx_dec_exact:
                load_json_object(p_long_dec, parse_exact_decimals=True)
            self.assertEqual(ctx_dec_exact.exception.code, "NON_FINITE_NUMBER")

    def test_v130_inward_velocity_exact_norm_and_scalar_zero_bounds(self) -> None:
        from fractions import Fraction
        from guma_devkit.teleop_loopback import (
            _clamp_position_inward,
            _clamp_vec3_inward,
            fraction_to_inward_float,
        )

        # Scalar 0 outside positive lower_bound must raise
        with self.assertRaises(InputValidationError):
            fraction_to_inward_float(Fraction(0), lower_bound=Fraction(1, 10), upper_bound=Fraction(1, 1))

        # Independent Fraction.from_float oracle: [0.81, 1.08, 0] vs exact 1.35 and position 2.0 vs exact 1.8
        cap = Fraction(135, 100)
        vec = [Fraction(81, 100), Fraction(108, 100), Fraction(0)]
        out, _ = _clamp_vec3_inward(vec, cap)
        self.assertLessEqual(sum(Fraction.from_float(v) ** 2 for v in out), cap * cap)

        pos_cap = Fraction(9, 5)
        pos_out, pos_clamped = _clamp_position_inward([Fraction(2, 1), Fraction(0), Fraction(0)], pos_cap)
        self.assertTrue(pos_clamped)
        self.assertLessEqual(Fraction.from_float(pos_out[0]), pos_cap)

        # Extreme-ratio velocity clamping must normalize direction first (no cap/mag underflow to zero)
        tiny_cap = Fraction(1, 10**50)
        huge_vec = [Fraction(10**299, 1), Fraction(0), Fraction(0)]
        out_tiny, was_clamped = _clamp_vec3_inward(huge_vec, tiny_cap)
        self.assertTrue(was_clamped)
        self.assertGreater(out_tiny[0], 0.0)
        self.assertLessEqual(Fraction.from_float(out_tiny[0]), tiny_cap)

        # Wire-format minimum (1e-300) AND sub-minimum (1e-310) caps quantize safely without CLAMP_ERROR
        import decimal as _dec
        from guma_devkit.teleop_loopback import run_teleop_loopback_demo

        min_cap = Fraction(_dec.Decimal("1e-300"))
        self.assertEqual(fraction_to_inward_float(min_cap, lower_bound=Fraction(0), upper_bound=min_cap), 0.0)
        r_min = run_teleop_loopback_demo(hz=50.0, frames=4, watchdog_ms=50.0, dropout_ms=110.0, max_linear_mps=1e-300, safety_scale=1.0)
        self.assertTrue(r_min["passed"], r_min)
        r_sub = run_teleop_loopback_demo(hz=50.0, frames=4, watchdog_ms=50.0, dropout_ms=110.0, max_linear_mps=1e-310, safety_scale=1.0)
        self.assertTrue(r_sub["passed"], r_sub)

        # Decimal limits normalize cleanly for sender and JSON serialization
        r_dec = run_teleop_loopback_demo(
            hz=50.0,
            frames=4,
            watchdog_ms=50.0,
            dropout_ms=110.0,
            max_linear_mps=_dec.Decimal("1.5"),  # type: ignore[arg-type]
            safety_scale=_dec.Decimal("0.9"),  # type: ignore[arg-type]
        )
        self.assertTrue(r_dec["passed"], r_dec)
        self.assertIsInstance(json.dumps(r_dec, allow_nan=False), str)

    def test_v130_watchdog_flood_reentrant_stop_rearm_replay_and_clear_guard(self) -> None:
        from guma_devkit.teleop_loopback import LoopbackWatchdog, UDP_FRAME_SCHEMA

        def _mk(seq: int, ts_ms: float, deadman: bool = True, estop: bool = False, vx: float = 0.5) -> dict:
            return {
                "schema": UDP_FRAME_SCHEMA,
                "seq": seq,
                "timestamp_ms": ts_ms,
                "deadman_pressed": deadman,
                "estop_requested": estop,
                "pose_6dof": {"position": [0.2, 0.0, 0.8], "quaternion_xyzw": [0.0, 0.0, 0.0, 1.0]},
                "velocity": {"linear_mps": [vx, 0.0, 0.0], "angular_rps": [0.0, 0.0, 0.1]},
            }

        wd = LoopbackWatchdog(watchdog_ms=60.0, max_clock_skew_ms=100.0, max_rate_hz=50.0)
        r1 = wd.ingest_frame(_mk(1, 10.0), now_ms=10.0)
        self.assertTrue(r1["forwarded"])

        # clear_estop while ACTIVE must raise NOT_LATCHED
        with self.assertRaises(InputValidationError) as ctx_nl:
            wd.clear_estop(now_ms=15.0)
        self.assertEqual(ctx_nl.exception.code, "NOT_LATCHED")

        # Deterministic boundary: now_ms == last_rx + watchdog_ms does NOT timeout; > does
        self.assertFalse(wd.check_timeout(now_ms=70.0))
        self.assertTrue(wd.check_timeout(now_ms=70.001))
        self.assertEqual(wd.latch_reason, "WATCHDOG_TIMEOUT")

        # Blocked rearm press advances observed watermark so lower-seq release + replay cannot happen
        self.assertTrue(wd.clear_estop(now_ms=80.0))
        r_blk = wd.ingest_frame(_mk(5, 90.0, deadman=True), now_ms=90.0)
        self.assertEqual(r_blk["reason"], "REARM_DEADMAN_RELEASE_REQUIRED")
        r_low = wd.ingest_frame(_mk(4, 190.0, deadman=False), now_ms=190.0)
        self.assertEqual(r_low["state"], "DAMPING_ESTOP")
        self.assertEqual(wd.latch_reason, "REPLAY_OR_OUT_OF_ORDER_SEQ")

        # Validated E-stop frame at MAX_SEQ_INT advances observed watermark so clear_estop() enforces SEQ_EXHAUSTED
        from guma_devkit.teleop_loopback import MAX_SEQ_INT

        wd_es = LoopbackWatchdog(watchdog_ms=60.0)
        out_es = wd_es.ingest_frame(_mk(MAX_SEQ_INT, 10.0, estop=True), now_ms=10.0)
        self.assertEqual(out_es["state"], "DAMPING_ESTOP")
        self.assertEqual(wd_es.latch_reason, "ESTOP_REQUESTED")
        with self.assertRaises(InputValidationError) as ctx_seq:
            wd_es.clear_estop(now_ms=20.0)
        self.assertEqual(ctx_seq.exception.code, "SEQ_EXHAUSTED")

        # Sustained 80 Hz stream against 50 Hz ceiling latches FLOOD_RATE_EXCEEDED
        wd_f = LoopbackWatchdog(watchdog_ms=100.0, max_clock_skew_ms=100.0, max_rate_hz=50.0)
        latched_flood = False
        for idx in range(1, 10):
            t = idx * 12.5  # 80 Hz
            out = wd_f.ingest_frame(_mk(idx, t), now_ms=t)
            if out["state"] == "DAMPING_ESTOP" and wd_f.latch_reason == "FLOOD_RATE_EXCEEDED":
                latched_flood = True
                break
        self.assertTrue(latched_flood, "Expected 80 Hz stream to trip 50 Hz token-bucket flood ceiling.")

        # Reentrant latch_estop during ingest cannot be overwritten by outer ACTIVE commit
        from unittest import mock
        import guma_devkit.teleop_loopback as tl_mod

        wd_re = LoopbackWatchdog(watchdog_ms=60.0)
        orig_clamp = tl_mod._clamp_vec3_inward

        def _reentrant_clamp(vec, cap):
            wd_re.latch_estop("EXTERNAL_REENTRANT_STOP")
            return orig_clamp(vec, cap)

        with mock.patch.object(tl_mod, "_clamp_vec3_inward", side_effect=_reentrant_clamp):
            out_re = wd_re.ingest_frame(_mk(1, 10.0), now_ms=10.0)
        self.assertEqual(out_re["state"], "DAMPING_ESTOP")
        self.assertFalse(out_re["forwarded"])
        self.assertEqual(wd_re.state, "DAMPING_ESTOP")

    def test_v130_udp_receiver_live_commit_clock_windows_oversize_peer_filter_and_close(self) -> None:
        import socket
        import time as _time
        from unittest import mock
        import guma_devkit.teleop_loopback as tl_mod
        from guma_devkit.teleop_loopback import (
            LOOPBACK_HOST,
            LoopbackUdpReceiver,
            LoopbackUdpSender,
            LoopbackWatchdog,
            MAX_UDP_DATAGRAM_BYTES,
            UDP_FRAME_SCHEMA,
        )

        # Immutable sender target property cannot redirect sendto() off 127.0.0.1
        wd_s = LoopbackWatchdog(watchdog_ms=80.0)
        with LoopbackUdpReceiver(wd_s) as rx, LoopbackUdpSender(rx.port) as tx:
            with self.assertRaises(AttributeError):
                tx.target = ("203.0.113.10", 9999)  # type: ignore[misc]

        # Wrong-port oversized (>8 KiB) datagram MUST be filtered by peer WITHOUT latching!
        wd_p = LoopbackWatchdog(watchdog_ms=200.0)
        with LoopbackUdpReceiver(wd_p) as rx, LoopbackUdpSender(rx.port) as tx_good:
            tx_good.send_frame(
                {
                    "schema": UDP_FRAME_SCHEMA,
                    "seq": 1,
                    "timestamp_ms": round(wd_p.clock_ms(), 3),
                    "deadman_pressed": True,
                    "estop_requested": False,
                    "pose_6dof": {"position": [0.1, 0.0, 0.9], "quaternion_xyzw": [0.0, 0.0, 0.0, 1.0]},
                    "velocity": {"linear_mps": [0.2, 0.0, 0.0], "angular_rps": [0.0, 0.0, 0.1]},
                }
            )
            r0 = rx.poll_once(timeout_ms=40.0, expected_sender_port=tx_good.local_port)
            self.assertIsNotNone(r0)
            self.assertEqual(wd_p.state, "ACTIVE")

            spoof_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            try:
                spoof_sock.sendto(b"{" + b"x" * (MAX_UDP_DATAGRAM_BYTES + 256) + b"}", (LOOPBACK_HOST, rx.port))
                rx.poll_once(timeout_ms=25.0, expected_sender_port=tx_good.local_port)
                self.assertGreaterEqual(rx.rejected_packets, 1)
                self.assertEqual(wd_p.state, "ACTIVE")
            finally:
                spoof_sock.close()

        # Closing an ACTIVE receiver immediately transitions watchdog to DAMPING_ESTOP (RECEIVER_CLOSED)
        self.assertEqual(wd_p.state, "DAMPING_ESTOP")
        self.assertEqual(wd_p.latch_reason, "RECEIVER_CLOSED")

        # Live UDP ingest delayed between recvfrom and commit latches WATCHDOG_TIMEOUT_ON_COMMIT
        wd_delay = LoopbackWatchdog(watchdog_ms=30.0)
        with LoopbackUdpReceiver(wd_delay) as rx, LoopbackUdpSender(rx.port) as tx:
            tx.send_frame(
                {
                    "schema": UDP_FRAME_SCHEMA,
                    "seq": 1,
                    "timestamp_ms": round(wd_delay.clock_ms(), 3),
                    "deadman_pressed": True,
                    "estop_requested": False,
                    "pose_6dof": {"position": [0.1, 0.0, 0.9], "quaternion_xyzw": [0.0, 0.0, 0.0, 1.0]},
                    "velocity": {"linear_mps": [0.2, 0.0, 0.0], "angular_rps": [0.0, 0.0, 0.1]},
                }
            )
            self.assertTrue(rx.poll_once(timeout_ms=30.0, expected_sender_port=tx.local_port)["forwarded"])
            tx.send_frame(
                {
                    "schema": UDP_FRAME_SCHEMA,
                    "seq": 2,
                    "timestamp_ms": round(wd_delay.clock_ms(), 3),
                    "deadman_pressed": True,
                    "estop_requested": False,
                    "pose_6dof": {"position": [0.1, 0.0, 0.9], "quaternion_xyzw": [0.0, 0.0, 0.0, 1.0]},
                    "velocity": {"linear_mps": [0.2, 0.0, 0.0], "angular_rps": [0.0, 0.0, 0.1]},
                }
            )
            orig_parse = tl_mod._parse_udp_json_object

            def _slow_parse(raw: bytes) -> dict:
                _time.sleep(0.05)
                return orig_parse(raw)

            with mock.patch.object(tl_mod, "_parse_udp_json_object", side_effect=_slow_parse):
                res_slow = rx.poll_once(timeout_ms=100.0, expected_sender_port=tx.local_port)
            self.assertIsNotNone(res_slow)
            self.assertEqual(res_slow["state"], "DAMPING_ESTOP")
            self.assertEqual(wd_delay.latch_reason, "WATCHDOG_TIMEOUT_ON_COMMIT")

        # Receiver poll_once respects active watchdog deadline and returns damping cmd (not None)
        wd_cap = LoopbackWatchdog(watchdog_ms=25.0)
        with LoopbackUdpReceiver(wd_cap) as rx, LoopbackUdpSender(rx.port) as tx:
            tx.send_frame(
                {
                    "schema": UDP_FRAME_SCHEMA,
                    "seq": 1,
                    "timestamp_ms": round(wd_cap.clock_ms(), 3),
                    "deadman_pressed": True,
                    "estop_requested": False,
                    "pose_6dof": {"position": [0.1, 0.0, 0.9], "quaternion_xyzw": [0.0, 0.0, 0.0, 1.0]},
                    "velocity": {"linear_mps": [0.2, 0.0, 0.0], "angular_rps": [0.0, 0.0, 0.1]},
                }
            )
            rx.poll_once(timeout_ms=20.0, expected_sender_port=tx.local_port)
            t0 = _time.perf_counter()
            r_to = rx.poll_once(timeout_ms=200.0, expected_sender_port=tx.local_port)
            elapsed_ms = (_time.perf_counter() - t0) * 1000.0
            self.assertIsNotNone(r_to)
            self.assertEqual(r_to["state"], "DAMPING_ESTOP")
            self.assertEqual(wd_cap.latch_reason, "WATCHDOG_TIMEOUT")
            self.assertLess(elapsed_ms, 150.0)

    def test_v130_demo_rejects_wrong_latch_late_short_dropout_and_bad_commands(self) -> None:
        import time as _time
        from unittest import mock
        from guma_devkit.teleop_loopback import LoopbackUdpReceiver, run_teleop_loopback_demo

        orig_poll = LoopbackUdpReceiver.poll_once

        # 1. Demo MUST fail if a socket error latches instead of WATCHDOG_TIMEOUT
        def _inject_sock_err(self, **kwargs):
            if self.watchdog.frames_forwarded >= 4:
                return self.watchdog.latch_estop("SOCKET_RECV_ERROR")
            return orig_poll(self, **kwargs)

        with mock.patch.object(LoopbackUdpReceiver, "poll_once", _inject_sock_err):
            bad_demo = run_teleop_loopback_demo(hz=50.0, frames=4, watchdog_ms=50.0, dropout_ms=110.0)
        self.assertFalse(bad_demo["passed"])
        self.assertEqual(bad_demo["latch_reason"], "SOCKET_RECV_ERROR")

        # 2. Demo MUST reject dropout_ms <= watchdog_ms (cannot pass without verifying E-stop)
        with self.assertRaises(InputValidationError) as ctx_drop:
            run_teleop_loopback_demo(hz=50.0, frames=4, watchdog_ms=50.0, dropout_ms=0.0)
        self.assertEqual(ctx_drop.exception.code, "INVALID_LIMIT")

        # 3. Demo MUST fail if timeout latch OR terminal poll_once() return boundary is late (> watchdog_ms + 75 ms)
        delayed_pre = [False]

        def _inject_late_pre_poll(self, **kwargs):
            if self.watchdog.frames_forwarded >= 4 and not delayed_pre[0]:
                delayed_pre[0] = True
                _time.sleep(0.16)
            return orig_poll(self, **kwargs)

        with mock.patch.object(LoopbackUdpReceiver, "poll_once", _inject_late_pre_poll):
            late_demo = run_teleop_loopback_demo(hz=50.0, frames=4, watchdog_ms=50.0, dropout_ms=110.0)
        self.assertFalse(late_demo["passed"])
        self.assertTrue(any("upper latency bound" in e for e in late_demo["errors"]))

        def _inject_late_return_boundary(self, **kwargs):
            res = orig_poll(self, **kwargs)
            if res and res.get("state") == "DAMPING_ESTOP":
                _time.sleep(0.16)
            return res

        with mock.patch.object(LoopbackUdpReceiver, "poll_once", _inject_late_return_boundary):
            late_ret = run_teleop_loopback_demo(hz=50.0, frames=4, watchdog_ms=50.0, dropout_ms=110.0)
        self.assertFalse(late_ret["passed"])
        self.assertTrue(any("upper latency bound" in e for e in late_ret["errors"]))

        # 3b. Demo MUST fail if a forwarded ACTIVE command arrives past its watchdog validity deadline
        delayed_act = [False]

        def _inject_expired_active(self, **kwargs):
            res = orig_poll(self, **kwargs)
            if res and res.get("forwarded") and res.get("seq") == 4 and not delayed_act[0]:
                delayed_act[0] = True
                _time.sleep(0.08)
            return res

        with mock.patch.object(LoopbackUdpReceiver, "poll_once", _inject_expired_active):
            exp_act = run_teleop_loopback_demo(hz=50.0, frames=4, watchdog_ms=50.0, dropout_ms=110.0)
        self.assertFalse(exp_act["passed"])
        self.assertTrue(any("validity deadline" in e for e in exp_act["errors"]))

        # 3. Demo MUST fail if an active command exceeds cap OR a damping command carries nonzero velocity
        def _inject_overcap_cmd(self, **kwargs):
            res = orig_poll(self, **kwargs)
            if res and res.get("forwarded"):
                res = dict(res, linear_mps=[9.9, 0.0, 0.0])
            return res

        with mock.patch.object(LoopbackUdpReceiver, "poll_once", _inject_overcap_cmd):
            bad_act = run_teleop_loopback_demo(hz=50.0, frames=4, watchdog_ms=50.0, dropout_ms=110.0)
        self.assertFalse(bad_act["passed"])
        self.assertTrue(any("exceeded exact safety cap" in e for e in bad_act["errors"]))

        def _inject_nonzero_damp(self, **kwargs):
            res = orig_poll(self, **kwargs)
            if res and not res.get("forwarded") and res.get("state") == "DAMPING_ESTOP":
                res = dict(res, linear_mps=[0.1, 0.0, 0.0])
            return res

        with mock.patch.object(LoopbackUdpReceiver, "poll_once", _inject_nonzero_damp):
            bad_dmp = run_teleop_loopback_demo(hz=50.0, frames=4, watchdog_ms=50.0, dropout_ms=110.0)
        self.assertFalse(bad_dmp["passed"])
        self.assertTrue(any("non-zero velocity" in e for e in bad_dmp["errors"]))

        # 3c. Demo MUST fail if a forwarded ACTIVE command has zeroed OR unintended off-axis motion vectors
        def _inject_zeroed_active(self, **kwargs):
            res = orig_poll(self, **kwargs)
            if res and res.get("forwarded"):
                res = dict(res, linear_mps=[0.0, 0.0, 0.0], angular_rps=[0.0, 0.0, 0.0], position=[0.0, 0.0, 0.0])
            return res

        with mock.patch.object(LoopbackUdpReceiver, "poll_once", _inject_zeroed_active):
            bad_zero = run_teleop_loopback_demo(hz=50.0, frames=4, watchdog_ms=50.0, dropout_ms=110.0)
        self.assertFalse(bad_zero["passed"])
        self.assertTrue(any("diverged from expected" in e for e in bad_zero["errors"]))

        def _inject_off_axis_active(self, **kwargs):
            res = orig_poll(self, **kwargs)
            if res and res.get("forwarded") and res.get("seq") == 1:
                lin0 = list(res["linear_mps"])
                ang0 = list(res["angular_rps"])
                res = dict(res, linear_mps=[lin0[0], 0.7, 0.0], angular_rps=[0.6, 0.0, ang0[2]])
            return res

        with mock.patch.object(LoopbackUdpReceiver, "poll_once", _inject_off_axis_active):
            bad_offaxis = run_teleop_loopback_demo(hz=50.0, frames=4, watchdog_ms=50.0, dropout_ms=110.0)
        self.assertFalse(bad_offaxis["passed"])
        self.assertTrue(any("diverged from expected" in e for e in bad_offaxis["errors"]))

        # 3d. Independent oracle catches a broken position clamp helper AND zeroing at small safety_scale=1e-7
        import guma_devkit.teleop_loopback as _tl_mod

        with mock.patch.object(_tl_mod, "_clamp_position_inward", return_value=([0.0, 0.0, 0.0], True)):
            bad_pos_helper = run_teleop_loopback_demo(hz=50.0, frames=4, watchdog_ms=50.0, dropout_ms=110.0)
        self.assertFalse(bad_pos_helper["passed"])
        self.assertTrue(any("diverged from expected" in e for e in bad_pos_helper["errors"]))

        tiny_ok = run_teleop_loopback_demo(hz=50.0, frames=4, watchdog_ms=50.0, dropout_ms=110.0, safety_scale=1e-7)
        self.assertTrue(tiny_ok["passed"], tiny_ok)
        with mock.patch.object(LoopbackUdpReceiver, "poll_once", _inject_zeroed_active):
            tiny_zero = run_teleop_loopback_demo(hz=50.0, frames=4, watchdog_ms=50.0, dropout_ms=110.0, safety_scale=1e-7)
        self.assertFalse(tiny_zero["passed"])
        self.assertTrue(any("diverged from expected" in e for e in tiny_zero["errors"]))

        # 4. Demo MUST fail if poll_once() suppresses return values (even while internal watchdog processes traffic)
        def _suppress_returns(self, **kwargs):
            orig_poll(self, **kwargs)
            return None

        with mock.patch.object(LoopbackUdpReceiver, "poll_once", _suppress_returns):
            sup_demo = run_teleop_loopback_demo(hz=50.0, frames=4, watchdog_ms=50.0, dropout_ms=110.0)
        self.assertFalse(sup_demo["passed"])
        self.assertTrue(any("missed active sequences" in e for e in sup_demo["errors"]))
        self.assertTrue(any("observed zero-velocity DAMPING_ESTOP" in e for e in sup_demo["errors"]))

    def test_v130_cli_exclusivity_and_py310_packaging_contract(self) -> None:
        # CLI exclusivity checks (isolated from packaging metadata checks)
        p1 = self._run_cli("teleop", str(EXAMPLES_DIR / "sample_teleop_frame.json"), "--loopback")
        self.assertEqual(p1.returncode, 2)
        self.assertEqual(json.loads(p1.stdout)["error_code"], "INVALID_CLI_ARGUMENT")

        p2 = self._run_cli("teleop")
        self.assertEqual(p2.returncode, 2)
        self.assertEqual(json.loads(p2.stdout)["error_code"], "INVALID_CLI_ARGUMENT")

        p3 = self._run_cli("teleop", str(EXAMPLES_DIR / "sample_teleop_frame.json"), "--hz", "50")
        self.assertEqual(p3.returncode, 2)
        self.assertEqual(json.loads(p3.stdout)["error_code"], "INVALID_CLI_ARGUMENT")

        p4 = self._run_cli("map", str(EXAMPLES_DIR / "sample_semantic_map.json"), "--start", "n_dock")
        self.assertEqual(p4.returncode, 2)
        self.assertEqual(json.loads(p4.stdout)["error_code"], "INVALID_CLI_ARGUMENT")

        # Python 3.10+ stdlib-compatible pyproject.toml metadata check (no unconditional tomllib import)
        import re as _re

        pyproject_txt = (REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8")
        if sys.version_info >= (3, 11):
            import tomllib

            pyproject_data = tomllib.loads(pyproject_txt)
            self.assertEqual(pyproject_data["project"]["version"], "1.4.0")
            self.assertEqual(pyproject_data["project"]["dependencies"], [])
            self.assertEqual(pyproject_data["project"]["scripts"]["guma"], "guma_devkit.cli:main")
        else:
            self.assertIsNotNone(_re.search(r'(?m)^version\s*=\s*"1\.4\.0"\s*$', pyproject_txt))
            self.assertIsNotNone(_re.search(r'(?m)^dependencies\s*=\s*\[\]\s*$', pyproject_txt))
            self.assertIsNotNone(_re.search(r'(?m)^guma\s*=\s*"guma_devkit\.cli:main"\s*$', pyproject_txt))

        # Bind installed-console check via sysconfig installation scheme (never stray PATH)
        import sysconfig as _sysconfig
        import guma_devkit as _pkg

        pkg_path = Path(_pkg.__file__).resolve()
        if os.environ.get("GUMA_TEST_INSTALLED") == "1":
            self.assertNotIn(SRC_DIR.resolve(), pkg_path.parents, f"Installed test mode imported checkout {pkg_path}")
        is_installed_pkg = (
            os.environ.get("GUMA_TEST_INSTALLED") == "1"
            or SRC_DIR.resolve() not in pkg_path.parents
        )
        bin_name = "guma.exe" if os.name == "nt" else "guma"
        script_candidates = [
            Path(_sysconfig.get_path("scripts")) / bin_name,
            Path(sys.executable).parent / bin_name,
        ]
        guma_exe = next((p for p in script_candidates if p.exists()), None)
        if is_installed_pkg:
            self.assertIsNotNone(guma_exe, f"Installed package missing console script in {script_candidates}")
            assert guma_exe is not None
            with tempfile.TemporaryDirectory() as td:
                empty_dir = str(Path(td).resolve())
                clean_env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
                clean_env["PYTHONDONTWRITEBYTECODE"] = "1"
                p_ver = subprocess.run(
                    [str(guma_exe), "--version"],
                    cwd=empty_dir,
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    env=clean_env,
                    timeout=20,
                )
                self.assertEqual(p_ver.returncode, 0, f"{p_ver.stdout}\n{p_ver.stderr}")
                self.assertIn("1.4.0", p_ver.stdout)

                p_loop = subprocess.run(
                    [str(guma_exe), "teleop", "--loopback", "--frames", "4", "--watchdog-ms", "50", "--dropout-ms", "110", "--strict"],
                    cwd=empty_dir,
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    env=clean_env,
                    timeout=20,
                )
                self.assertEqual(p_loop.returncode, 0, f"{p_loop.stdout}\n{p_loop.stderr}")
                self.assertEqual(json.loads(p_loop.stdout)["final_state"], "DAMPING_ESTOP")

    def test_v130_lab_recipes_doctor_mujoco_dryrun_and_sdk2_simulate(self) -> None:
        recipes_dir = REPO_ROOT / "recipes"
        dds_xml = recipes_dir / "docker-unitree-ros2-cyclonedds" / "cyclonedds.xml"
        dockerfile = recipes_dir / "docker-unitree-ros2-cyclonedds" / "Dockerfile"
        compose = recipes_dir / "docker-unitree-ros2-cyclonedds" / "docker-compose.yml"
        mujoco_script = recipes_dir / "mujoco_g1_quickrun" / "g1_29dof_damping_guard.py"
        sdk2_script = recipes_dir / "sdk2_g1_state_monitor" / "g1_go2_state_monitor.py"

        for p in (dds_xml, dockerfile, compose, mujoco_script, sdk2_script):
            self.assertTrue(p.is_file(), f"Missing lab recipe file: {p}")

        # 1. Bundled CycloneDDS recipe XML passes `guma doctor --strict`, while XSD-invalid/conflicting NIC attributes fail
        doc_res = run_doctor(dds_xml=dds_xml, env={"ROS_DOMAIN_ID": "0", "RMW_IMPLEMENTATION": "rmw_cyclonedds_cpp"})
        self.assertTrue(doc_res["passed"], doc_res)
        with tempfile.TemporaryDirectory() as td_dds:
            td_p = Path(td_dds).resolve()
            # Invalid boolean/lexical & mutually exclusive name+autodetermine must fail
            for idx_b, ni_tag in enumerate(
                (
                    '<NetworkInterface autodetermine="maybe"/>',
                    '<NetworkInterface name="eth0" presence_required="TRUE"/>',
                    '<NetworkInterface name="eth0" autodetermine="true"/>',
                )
            ):
                bad_dds = td_p / f"bad_cyclonedds_{idx_b}.xml"
                bad_dds.write_text(
                    '<?xml version="1.0" encoding="UTF-8"?>'
                    '<CycloneDDS xmlns="https://cdds.io/config"><Domain id="any"><General><Interfaces>'
                    f"{ni_tag}</Interfaces></General></Domain></CycloneDDS>",
                    encoding="utf-8",
                )
                bad_doc_res = run_doctor(dds_xml=bad_dds, env={"ROS_DOMAIN_ID": "0", "RMW_IMPLEMENTATION": "rmw_cyclonedds_cpp"})
                self.assertFalse(bad_doc_res["passed"], f"Expected failure for {ni_tag}: {bad_doc_res}")
            # Valid CycloneDDS 0.10.2 xs:boolean "1" and signed priority="-1" must pass
            good_dds = td_p / "good_xsd_cyclonedds.xml"
            good_dds.write_text(
                '<?xml version="1.0" encoding="UTF-8"?>'
                '<CycloneDDS xmlns="https://cdds.io/config"><Domain id="any"><General><Interfaces>'
                '<NetworkInterface name="eth0" prefer_multicast="1" presence_required="0" priority="-1" multicast="default"/>'
                "</Interfaces></General></Domain></CycloneDDS>",
                encoding="utf-8",
            )
            good_doc_res = run_doctor(dds_xml=good_dds, env={"ROS_DOMAIN_ID": "0", "RMW_IMPLEMENTATION": "rmw_cyclonedds_cpp"})
            self.assertTrue(good_doc_res["passed"], good_doc_res)

        # 2. MuJoCo G1 29-DOF template passes pure-stdlib --dry-run (including --kp 0 and min --kd/--damping-kd) and rejects sub-physical/invalid gains
        for extra_args in ([], ["--kp", "0"], ["--kp", "0", "--kd", "0.000001", "--damping-kd", "0.000001"]):
            p_mj = subprocess.run(
                [sys.executable, "-IB", str(mujoco_script), "--dry-run", "--steps", "30", *extra_args],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=20,
            )
            self.assertEqual(p_mj.returncode, 0, f"{p_mj.stdout}\n{p_mj.stderr}")
            mj_doc = json.loads(p_mj.stdout)
            self.assertTrue(mj_doc["passed"])
            self.assertGreaterEqual(mj_doc["active_clamped_joint_steps"], 1)
            self.assertGreaterEqual(mj_doc["damping_sign_checks"], 1)
            self.assertEqual(mj_doc["dof"], 29)
            self.assertEqual(mj_doc["final_mode"], "DAMPING_ESTOP")

        for bad_args in (["--safety-scale", "nan"], ["--kp", "0", "--kd", "1e-200"], ["--damping-kd", "1e-200"]):
            p_mj_bad = subprocess.run(
                [sys.executable, "-IB", str(mujoco_script), "--dry-run", *bad_args],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=20,
            )
            self.assertEqual(p_mj_bad.returncode, 2)

        # 3. SDK2 G1/Go2 read-only monitor template passes pure-stdlib --simulate (exercising BOTH heartbeat & thermal alerts)
        p_sdk = subprocess.run(
            [sys.executable, "-IB", str(sdk2_script), "--simulate", "--robot", "g1"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=20,
        )
        self.assertEqual(p_sdk.returncode, 0, f"{p_sdk.stdout}\n{p_sdk.stderr}")
        sdk_doc = json.loads(p_sdk.stdout)
        self.assertTrue(sdk_doc["passed"])
        self.assertTrue(sdk_doc["read_only"])
        self.assertEqual(sdk_doc["alert_state"], "DAMPING_ESTOP_RECOMMENDED")
        self.assertEqual(sdk_doc["scenarios"]["heartbeat"]["alert_reason"], "HEARTBEAT_TIMEOUT")
        self.assertEqual(sdk_doc["scenarios"]["thermal"]["alert_reason"], "MOTOR_OVER_TEMPERATURE")

        # 4. Stubbed MuJoCo live-scene check verifies named 29-DOF mapping, unit gear, and final-step NaN failure
        import importlib.util as _ilu
        import types as _types
        from unittest import mock

        mj_spec = _ilu.spec_from_file_location("guma_recipe_mj", mujoco_script)
        assert mj_spec and mj_spec.loader
        mj_mod = _ilu.module_from_spec(mj_spec)
        mj_spec.loader.exec_module(mj_mod)

        # Direct caller passing negative damping_kd is rejected inside compute_safe_pd_torques
        with self.assertRaises(ValueError):
            mj_mod.compute_safe_pd_torques(
                [0.0] * 29, [0.5] * 29, [0.0] * 29, kp=0.0, kd=2.0, damping_kd=-5.0, safety_scale=0.9, estop=True
            )

        class _FakeWarning:
            number = 0

        class _FakeModel:
            def __init__(
                self,
                *,
                gear_val: float = 1.0,
                disableflags: int = 0,
                disableactuator: int = 0,
                nhistory: int = 0,
                ctrl_lo: float = -200.0,
                ctrl_hi: float = 200.0,
                jnt_actfrclimited: int = 0,
                jnt_actfrc_lo: float = -200.0,
            ) -> None:
                self.nu = 29
                self.nq = 36
                self.nv = 35
                self.opt = _types.SimpleNamespace(
                    disableflags=disableflags,
                    disableactuator=disableactuator,
                )
                self.jnt_type = [3] * 29
                self.jnt_qposadr = [7 + i for i in range(29)]
                self.jnt_dofadr = [6 + i for i in range(29)]
                self.jnt_actfrclimited = [jnt_actfrclimited] * 29
                self.jnt_actfrcrange = [[jnt_actfrc_lo, 200.0] for _ in range(29)]
                self.actuator_trntype = [0] * 29
                self.actuator_trnid = [[i, -1] for i in range(29)]
                self.actuator_group = [0] * 29
                self.actuator_dyntype = [0] * 29
                self.actuator_gaintype = [0] * 29
                self.actuator_biastype = [0] * 29
                self.actuator_gainprm = [[1.0] for _ in range(29)]
                self.actuator_gear = [[gear_val] for _ in range(29)]
                self.actuator_nhistory = [nhistory] * 29
                self.actuator_ctrllimited = [1] * 29
                self.actuator_ctrlrange = [[ctrl_lo, ctrl_hi] for _ in range(29)]
                self.actuator_forcelimited = [0] * 29
                self.actuator_forcerange = [[-200.0, 200.0] for _ in range(29)]
                self.actuator_actlimited = [0] * 29

        class _FakeData:
            def __init__(self) -> None:
                self.qpos = [0.0] * 36
                self.qvel = [0.0] * 35
                self.ctrl = [0.0] * 29
                self.actuator_force = [0.0] * 29
                self.qfrc_actuator = [0.0] * 35
                self.warning = [_FakeWarning()]

        def _make_fake_mj(
            *,
            gear_val: float = 1.0,
            disableflags: int = 0,
            disableactuator: int = 0,
            nhistory: int = 0,
            ctrl_lo: float = -200.0,
            jnt_actfrclimited: int = 0,
            jnt_actfrc_lo: float = -200.0,
            zero_qfrc: bool = False,
            stationary: bool = False,
            nan_idx: int | None = None,
        ) -> _types.ModuleType:
            mod = _types.ModuleType("mujoco")
            mod.mjtObj = _types.SimpleNamespace(mjOBJ_JOINT=3)
            mod.mjtTrn = _types.SimpleNamespace(mjTRN_JOINT=0)
            mod.mjtGain = _types.SimpleNamespace(mjGAIN_FIXED=0)
            mod.mjtBias = _types.SimpleNamespace(mjBIAS_NONE=0)
            mod.mjtDyn = _types.SimpleNamespace(mjDYN_NONE=0)
            mod.mjtJoint = _types.SimpleNamespace(mjJNT_HINGE=3)
            mod.mjtDisableBit = _types.SimpleNamespace(mjDSBL_ACTUATION=16)
            name_map = {n: i for i, n in enumerate(mj_mod.G1_29DOF_JOINTS)}
            mod.mj_name2id = lambda _m, _t, name: name_map.get(name, -1)
            mod.MjModel = _types.SimpleNamespace(
                from_xml_path=lambda _p: _FakeModel(
                    gear_val=gear_val,
                    disableflags=disableflags,
                    disableactuator=disableactuator,
                    nhistory=nhistory,
                    ctrl_lo=ctrl_lo,
                    jnt_actfrclimited=jnt_actfrclimited,
                    jnt_actfrc_lo=jnt_actfrc_lo,
                )
            )
            mod.MjData = lambda _m: _FakeData()
            step_cnt = [0]

            def _step(_m, d) -> None:
                step_cnt[0] += 1
                d.actuator_force = list(d.ctrl)
                d.qfrc_actuator = [0.0] * 6 + ([0.0] * 29 if zero_qfrc else list(d.ctrl))
                if not stationary and step_cnt[0] == 5:
                    d.qvel[6] = 0.5  # nonzero velocity entering damping phase
                if nan_idx is not None and step_cnt[0] == 10:
                    d.qvel[nan_idx] = float("nan")

            mod.mj_step = _step
            return mod

        with tempfile.TemporaryDirectory() as td:
            fake_xml = Path(td).resolve() / "scene.xml"
            fake_xml.write_text("<mujoco/>", encoding="utf-8")
            for bad_kw in (
                {"gear_val": 2.0},
                {"disableflags": 16},
                {"disableactuator": 1},
                {"nhistory": 2},
                {"ctrl_lo": 0.0},
                {"jnt_actfrclimited": 1, "jnt_actfrc_lo": 0.0},
            ):
                with mock.patch.dict(sys.modules, {"mujoco": _make_fake_mj(**bad_kw)}):
                    with self.assertRaises(ValueError):
                        mj_mod.run_mujoco_scene(fake_xml, 10, 60.0, 2.0, 5.0, 0.9)
            # Zeroed qfrc_actuator during damping must fail
            with mock.patch.dict(sys.modules, {"mujoco": _make_fake_mj(zero_qfrc=True)}):
                r_zq = mj_mod.run_mujoco_scene(fake_xml, 10, 60.0, 2.0, 5.0, 0.9)
                self.assertFalse(r_zq["passed"])
            # Stationary simulator (0 nonzero damping velocity) OR kp=0 (0 ACTIVE clamps) must fail!
            with mock.patch.dict(sys.modules, {"mujoco": _make_fake_mj(stationary=True)}):
                r_stat = mj_mod.run_mujoco_scene(fake_xml, 10, 60.0, 2.0, 5.0, 0.9)
                self.assertFalse(r_stat["passed"])
                r_noc = mj_mod.run_mujoco_scene(fake_xml, 10, 0.0, 2.0, 5.0, 0.9)
                self.assertFalse(r_noc["passed"])
            # Final-step NaN in floating base (qvel[0]) AND hinge (qvel[6]) must both fail!
            for bad_qvel_idx in (0, 6):
                with mock.patch.dict(sys.modules, {"mujoco": _make_fake_mj(nan_idx=bad_qvel_idx)}):
                    r_nan = mj_mod.run_mujoco_scene(fake_xml, 10, 60.0, 2.0, 5.0, 0.9)
                    self.assertFalse(r_nan["passed"])
            with mock.patch.dict(sys.modules, {"mujoco": _make_fake_mj()}):
                r_ok = mj_mod.run_mujoco_scene(fake_xml, 10, 60.0, 2.0, 5.0, 0.9)
                self.assertTrue(r_ok["passed"], r_ok)
                self.assertGreaterEqual(r_ok["active_clamped_joint_steps"], 1)
                self.assertGreaterEqual(r_ok["damping_sign_checks"], 1)

        # 5. Stubbed SDK2 live monitor verifies exact deadline ordering, uint32 rollover, CRC/source_ts, init error JSON, and stdout isolation
        import io as _io

        sdk_spec = _ilu.spec_from_file_location("guma_recipe_sdk2", sdk2_script)
        assert sdk_spec and sdk_spec.loader
        sdk_mod = _ilu.module_from_spec(sdk_spec)
        sdk_spec.loader.exec_module(sdk_mod)

        # uint32 rollover ordering & unified earliest-deadline check (including exact watchdog equality)
        self.assertTrue(sdk_mod._is_uint32_tick_advancing(0xFFFFFFFF, 0))
        self.assertFalse(sdk_mod._is_uint32_tick_advancing(10, 10))
        self.assertEqual(sdk_mod._check_deadlines(100, 120, 100), "HEARTBEAT_TIMEOUT")
        self.assertEqual(sdk_mod._check_deadlines(150, 120, 100), "HEARTBEAT_TIMEOUT")
        self.assertEqual(sdk_mod._check_deadlines(150, 100, 120), "RUN_COMPLETE")
        self.assertEqual(sdk_mod._check_deadlines(100, 100, 100), "RUN_COMPLETE")

        # Corrupted CRC or missing required fields rejected without mutating publisher pin
        bad_crc_msg = _types.SimpleNamespace(
            sample_info=_types.SimpleNamespace(valid_data=True, publication_handle=99, source_timestamp=1_000_000_000),
            motor_state=[_types.SimpleNamespace(temperature=40.0)],
            crc=1234,
            tick=1,
        )
        st_crc, _, pin_out, _, _ = sdk_mod._extract_valid_telemetry(
            bad_crc_msg,
            robot="g1",
            pinned_pub_handle=None,
            last_tick=None,
            last_source_ts_ns=None,
            max_source_age_ns=500_000_000,
            wall_now_ns=1_000_000_000,
            crc_verifier=lambda _m: 9999,
        )
        self.assertEqual(st_crc, "REJECTED")
        self.assertIsNone(pin_out)

        # Simulation shares live _check_deadlines & _evaluate_thermal_alert helpers (breaking them fails --simulate)
        with mock.patch.object(sdk_mod, "_check_deadlines", return_value=None):
            self.assertFalse(sdk_mod.run_simulated_monitor("go2", 100.0, 75.0, 10)["passed"])
        with mock.patch.object(sdk_mod, "_evaluate_thermal_alert", return_value=None):
            self.assertFalse(sdk_mod.run_simulated_monitor("go2", 100.0, 75.0, 10)["passed"])

        # Go2 uint8 temperature>=128 across ALL 8 signed 'b' bytes (including CycloneDDS 0.10.2 `bytes` BMS arrays) passes CRC and preserves 130.0 C
        import struct as _struct

        def _signed_b_full_go2_crc(m) -> int:
            packed = _struct.pack(
                "8b",
                m.motor_state[0].temperature,
                m.imu_state.temperature,
                m.bms_state.bq_ntc[0],
                m.bms_state.bq_ntc[1],
                m.bms_state.mcu_ntc[0],
                m.bms_state.mcu_ntc[1],
                m.temperature_ntc1,
                m.temperature_ntc2,
            )
            return sum(packed)

        go2_hot_msg = _types.SimpleNamespace(
            sample_info=_types.SimpleNamespace(valid_data=True, publication_handle=77, source_timestamp=1_000_000_000),
            imu_state=_types.SimpleNamespace(temperature=130),
            motor_state=[_types.SimpleNamespace(temperature=130)],
            bms_state=_types.SimpleNamespace(bq_ntc=bytes([130, 131]), mcu_ntc=bytes([132, 133])),
            temperature_ntc1=134,
            temperature_ntc2=135,
            crc=sum(_struct.pack("8b", -126, -126, -126, -125, -124, -123, -122, -121)),
            tick=1,
        )
        st_hot, hot_temp, _, _, _ = sdk_mod._extract_valid_telemetry(
            go2_hot_msg,
            robot="go2",
            pinned_pub_handle=None,
            last_tick=None,
            last_source_ts_ns=None,
            max_source_age_ns=500_000_000,
            wall_now_ns=1_000_000_000,
            crc_verifier=_signed_b_full_go2_crc,
        )
        self.assertEqual(st_hot, "OK")
        self.assertEqual(hot_temp, 130.0)

        # Second valid writer on the same DDS domain triggers MULTIPLE_WRITERS immediately
        go2_writer2 = _types.SimpleNamespace(
            sample_info=_types.SimpleNamespace(valid_data=True, publication_handle=88, source_timestamp=1_050_000_000),
            imu_state=_types.SimpleNamespace(temperature=40),
            motor_state=[_types.SimpleNamespace(temperature=42)],
            bms_state=_types.SimpleNamespace(bq_ntc=bytes([30, 31]), mcu_ntc=bytes([32, 33])),
            temperature_ntc1=34,
            temperature_ntc2=35,
            crc=sum(_struct.pack("8b", 42, 40, 30, 31, 32, 33, 34, 35)),
            tick=1,
        )
        st_mw, _, _, _, _ = sdk_mod._extract_valid_telemetry(
            go2_writer2,
            robot="go2",
            pinned_pub_handle=77,
            last_tick=1,
            last_source_ts_ns=1_000_000_000,
            max_source_age_ns=500_000_000,
            wall_now_ns=1_050_000_000,
            crc_verifier=_signed_b_full_go2_crc,
        )
        self.assertEqual(st_mw, "MULTIPLE_WRITERS")

        # Plain Exception from ChannelFactoryInitialize produces clean JSON exit 2 on stdout
        def _boom_init(_d, _i):
            raise Exception("dds init failure")

        fake_crc_mod = _types.ModuleType("unitree_sdk2py.utils.crc")

        class _FakeCRC:
            def Crc(self, _m) -> int:
                return 0

        fake_crc_mod.CRC = _FakeCRC
        fake_ch_err = _types.ModuleType("unitree_sdk2py.core.channel")
        fake_ch_err.ChannelFactoryInitialize = _boom_init
        fake_ch_err.ChannelSubscriber = object
        fake_dds = _types.ModuleType("unitree_sdk2py.idl.unitree_hg.msg.dds_")
        fake_dds.LowState_ = object
        err_stdout = _io.StringIO()
        with mock.patch.dict(
            sys.modules,
            {
                "unitree_sdk2py": _types.ModuleType("unitree_sdk2py"),
                "unitree_sdk2py.core": _types.ModuleType("unitree_sdk2py.core"),
                "unitree_sdk2py.core.channel": fake_ch_err,
                "unitree_sdk2py.utils": _types.ModuleType("unitree_sdk2py.utils"),
                "unitree_sdk2py.utils.crc": fake_crc_mod,
                "unitree_sdk2py.idl": _types.ModuleType("unitree_sdk2py.idl"),
                "unitree_sdk2py.idl.unitree_hg": _types.ModuleType("unitree_sdk2py.idl.unitree_hg"),
                "unitree_sdk2py.idl.unitree_hg.msg": _types.ModuleType("unitree_sdk2py.idl.unitree_hg.msg"),
                "unitree_sdk2py.idl.unitree_hg.msg.dds_": fake_dds,
            },
        ), mock.patch.object(sys, "stdout", err_stdout):
            rc_err = sdk_mod.main(["--robot", "g1", "--iface", "eth0"])
        self.assertEqual(rc_err, 2)
        self.assertFalse(json.loads(err_stdout.getvalue())["passed"])

        seen_timeouts: list[float] = []
        seen_domains: list[int] = []
        fake_clock = [0]

        def _attach_sdk2_nested_reader(sub_obj: object, matched_count: int) -> None:
            # Mirrors official unitree_sdk2py/core/channel.py nesting:
            # ChannelSubscriber._ChannelSubscriber__channel -> Channel._Channel__reader -> __Reader._Reader__reader (DataReader)
            import ctypes as _ct

            def _fake_dds_get_status(entity_ref: object, status_ptr: object) -> int:
                assert getattr(entity_ref, "value", entity_ref) == 42
                _ct.cast(status_ptr, _ct.POINTER(sdk_mod._SubscriptionMatchedStatus)).contents.current_count = matched_count
                return 0

            fake_dll = _types.SimpleNamespace(dds_get_subscription_matched_status=_fake_dds_get_status)
            fake_dr = _types.SimpleNamespace(_ref=42, _dll=fake_dll)
            fake_rw = _types.SimpleNamespace(_Reader__reader=fake_dr)
            fake_ch = _types.SimpleNamespace(_Channel__reader=fake_rw)
            setattr(sub_obj, "_ChannelSubscriber__channel", fake_ch)

        class _FakeSubInvalidAndNoisy:
            def __init__(self, _topic: str, _cls: object) -> None:
                _attach_sdk2_nested_reader(self, 1)

            def Init(self) -> None:
                pass

            def Read(self, timeout: float | None = None) -> object | None:
                assert timeout is not None and 0.0 < timeout <= 0.05
                seen_timeouts.append(timeout)
                print("sdk diagnostic noise on stdout")
                fake_clock[0] += int(timeout * 1_000_000_000)
                return _types.SimpleNamespace(
                    sample_info=_types.SimpleNamespace(valid_data=False, publication_handle=7),
                    motor_state=[],
                )

        fake_channel = _types.ModuleType("unitree_sdk2py.core.channel")
        fake_channel.ChannelFactoryInitialize = lambda d, _i: seen_domains.append(d)
        fake_channel.ChannelSubscriber = _FakeSubInvalidAndNoisy
        captured_stdout = _io.StringIO()
        captured_stderr = _io.StringIO()
        with mock.patch.dict(
            sys.modules,
            {
                "unitree_sdk2py": _types.ModuleType("unitree_sdk2py"),
                "unitree_sdk2py.core": _types.ModuleType("unitree_sdk2py.core"),
                "unitree_sdk2py.core.channel": fake_channel,
                "unitree_sdk2py.utils": _types.ModuleType("unitree_sdk2py.utils"),
                "unitree_sdk2py.utils.crc": fake_crc_mod,
                "unitree_sdk2py.idl": _types.ModuleType("unitree_sdk2py.idl"),
                "unitree_sdk2py.idl.unitree_hg": _types.ModuleType("unitree_sdk2py.idl.unitree_hg"),
                "unitree_sdk2py.idl.unitree_hg.msg": _types.ModuleType("unitree_sdk2py.idl.unitree_hg.msg"),
                "unitree_sdk2py.idl.unitree_hg.msg.dds_": fake_dds,
            },
        ), mock.patch.dict(os.environ, {"ROS_DOMAIN_ID": "27"}), mock.patch.object(
            sdk_mod.time, "perf_counter_ns", side_effect=lambda: fake_clock[0]
        ), mock.patch.object(
            sys, "stdout", captured_stdout
        ), mock.patch.object(
            sys, "stderr", captured_stderr
        ):
            r_live = sdk_mod.run_live_sdk2_monitor("g1", "eth0", 23.0, 75.0, 1.0)
        self.assertFalse(r_live["passed"])
        self.assertEqual(r_live["domain_id"], 27)
        self.assertEqual(seen_domains, [27])
        self.assertEqual(r_live["frames_observed"], 0)
        self.assertEqual(r_live["alert_reason"], "HEARTBEAT_TIMEOUT")
        self.assertLessEqual(max(seen_timeouts), 0.023 + 1e-9)
        self.assertEqual(captured_stdout.getvalue(), "")
        self.assertIn("sdk diagnostic noise", captured_stderr.getvalue())

        # Live monitor fails closed with MULTIPLE_WRITERS_DETECTED when two valid writers share rt/lowstate
        mw_clock = [0]
        mw_wall = [2_000_000_000]
        mw_step = [0]

        class _FakeSubTwoWriters:
            def __init__(self, _topic: str, _cls: object) -> None:
                _attach_sdk2_nested_reader(self, 1)

            def Init(self) -> None:
                pass

            def Read(self, timeout: float | None = None) -> object | None:
                mw_step[0] += 1
                mw_clock[0] += 5_000_000
                mw_wall[0] += 5_000_000
                pub = 11 if mw_step[0] == 1 else 22
                return _types.SimpleNamespace(
                    sample_info=_types.SimpleNamespace(valid_data=True, publication_handle=pub, source_timestamp=mw_wall[0]),
                    motor_state=[_types.SimpleNamespace(temperature=42.0)],
                    crc=0,
                    tick=mw_step[0],
                )

        fake_ch_mw = _types.ModuleType("unitree_sdk2py.core.channel")
        fake_ch_mw.ChannelFactoryInitialize = lambda _d, _i: None
        fake_ch_mw.ChannelSubscriber = _FakeSubTwoWriters
        with mock.patch.dict(
            sys.modules,
            {
                "unitree_sdk2py": _types.ModuleType("unitree_sdk2py"),
                "unitree_sdk2py.core": _types.ModuleType("unitree_sdk2py.core"),
                "unitree_sdk2py.core.channel": fake_ch_mw,
                "unitree_sdk2py.utils": _types.ModuleType("unitree_sdk2py.utils"),
                "unitree_sdk2py.utils.crc": fake_crc_mod,
                "unitree_sdk2py.idl": _types.ModuleType("unitree_sdk2py.idl"),
                "unitree_sdk2py.idl.unitree_hg": _types.ModuleType("unitree_sdk2py.idl.unitree_hg"),
                "unitree_sdk2py.idl.unitree_hg.msg": _types.ModuleType("unitree_sdk2py.idl.unitree_hg.msg"),
                "unitree_sdk2py.idl.unitree_hg.msg.dds_": fake_dds,
            },
        ), mock.patch.object(sdk_mod.time, "perf_counter_ns", side_effect=lambda: mw_clock[0]), mock.patch.object(
            sdk_mod.time, "time_ns", side_effect=lambda: mw_wall[0]
        ):
            r_mw = sdk_mod.run_live_sdk2_monitor("g1", "eth0", 100.0, 75.0, 1.0)
        self.assertFalse(r_mw["passed"])
        self.assertEqual(r_mw["alert_state"], "DAMPING_ESTOP_RECOMMENDED")
        self.assertEqual(r_mw["alert_reason"], "MULTIPLE_WRITERS_DETECTED")

        # Official SDK2 nested DataReader C API detects 2 matched publications even if second writer is silent
        class _FakeSubTwoMatchedOneSilent:
            def __init__(self, _topic: str, _cls: object) -> None:
                _attach_sdk2_nested_reader(self, 2)

            def Init(self) -> None:
                pass

            def Read(self, timeout: float | None = None) -> object | None:
                mw_clock[0] += 5_000_000
                mw_wall[0] += 5_000_000
                return _types.SimpleNamespace(
                    sample_info=_types.SimpleNamespace(valid_data=True, publication_handle=11, source_timestamp=mw_wall[0]),
                    motor_state=[_types.SimpleNamespace(temperature=42.0)],
                    crc=0,
                    tick=99,
                )

        fake_ch_matched = _types.ModuleType("unitree_sdk2py.core.channel")
        fake_ch_matched.ChannelFactoryInitialize = lambda _d, _i: None
        fake_ch_matched.ChannelSubscriber = _FakeSubTwoMatchedOneSilent
        with mock.patch.dict(
            sys.modules,
            {
                "unitree_sdk2py": _types.ModuleType("unitree_sdk2py"),
                "unitree_sdk2py.core": _types.ModuleType("unitree_sdk2py.core"),
                "unitree_sdk2py.core.channel": fake_ch_matched,
                "unitree_sdk2py.utils": _types.ModuleType("unitree_sdk2py.utils"),
                "unitree_sdk2py.utils.crc": fake_crc_mod,
                "unitree_sdk2py.idl": _types.ModuleType("unitree_sdk2py.idl"),
                "unitree_sdk2py.idl.unitree_hg": _types.ModuleType("unitree_sdk2py.idl.unitree_hg"),
                "unitree_sdk2py.idl.unitree_hg.msg": _types.ModuleType("unitree_sdk2py.idl.unitree_hg.msg"),
                "unitree_sdk2py.idl.unitree_hg.msg.dds_": fake_dds,
            },
        ), mock.patch.object(sdk_mod.time, "perf_counter_ns", side_effect=lambda: mw_clock[0]), mock.patch.object(
            sdk_mod.time, "time_ns", side_effect=lambda: mw_wall[0]
        ):
            r_matched = sdk_mod.run_live_sdk2_monitor("g1", "eth0", 100.0, 75.0, 1.0)
        self.assertFalse(r_matched["passed"])
        self.assertEqual(r_matched["alert_state"], "DAMPING_ESTOP_RECOMMENDED")
        self.assertEqual(r_matched["alert_reason"], "MULTIPLE_WRITERS_DETECTED")

        # Unavailable matched-publication inspection MUST fail closed (never silently downgrade single-writer guard)
        class _FakeSubNoReader:
            def __init__(self, _topic: str, _cls: object) -> None:
                pass

            def Init(self) -> None:
                pass

            def Read(self, timeout: float | None = None) -> object | None:
                return None

        fake_ch_unavail = _types.ModuleType("unitree_sdk2py.core.channel")
        fake_ch_unavail.ChannelFactoryInitialize = lambda _d, _i: None
        fake_ch_unavail.ChannelSubscriber = _FakeSubNoReader
        with mock.patch.dict(
            sys.modules,
            {
                "unitree_sdk2py": _types.ModuleType("unitree_sdk2py"),
                "unitree_sdk2py.core": _types.ModuleType("unitree_sdk2py.core"),
                "unitree_sdk2py.core.channel": fake_ch_unavail,
                "unitree_sdk2py.utils": _types.ModuleType("unitree_sdk2py.utils"),
                "unitree_sdk2py.utils.crc": fake_crc_mod,
                "unitree_sdk2py.idl": _types.ModuleType("unitree_sdk2py.idl"),
                "unitree_sdk2py.idl.unitree_hg": _types.ModuleType("unitree_sdk2py.idl.unitree_hg"),
                "unitree_sdk2py.idl.unitree_hg.msg": _types.ModuleType("unitree_sdk2py.idl.unitree_hg.msg"),
                "unitree_sdk2py.idl.unitree_hg.msg.dds_": fake_dds,
            },
        ):
            r_unavail = sdk_mod.run_live_sdk2_monitor("g1", "eth0", 100.0, 75.0, 1.0)
        self.assertFalse(r_unavail["passed"])
        self.assertEqual(r_unavail["alert_state"], "DAMPING_ESTOP_RECOMMENDED")
        self.assertEqual(r_unavail["alert_reason"], "MATCHED_PUBLICATIONS_UNAVAILABLE")


if __name__ == "__main__":
    unittest.main()
