"""Offline fail-closed validators and diagnostics for all guma CLI subcommands.

All functions are pure Python stdlib, strictly read-only, never open sockets,
and never send live actuator or CAN frames. Numeric profile thresholds are
synthetic offline QA defaults; physical robot deployment remains PENDING until
verified against vendor SKU specs, unitree_mujoco, wired E-stop, and gantry.
"""

from __future__ import annotations

import decimal
import math
import os
import re
import sys
import xml.etree.ElementTree as ET
from fractions import Fraction
from pathlib import Path
from types import MappingProxyType
from typing import Any, Dict, List, Optional, Tuple

from guma_devkit.catalog import ECOSYSTEM_REPOS
from guma_devkit.safety import (
    MAX_COORD_ABS,
    InputValidationError,
    is_finite_number,
    is_safe_local_subdir,
    load_json_object,
    normalize_float,
    point_in_or_on_polygon_2d,
    read_text_bounded,
    require_strict_bool,
    safe_vector_norm,
    segments_intersect_2d,
    smbus_crc8,
    validate_limit,
    validate_local_directory,
    validate_simple_polygon_2d,
)

# ---------------------------------------------------------------------------
# 1. guma doctor — offline SDK2 / ROS 2 / CycloneDDS 0.10.2 host diagnostics
# ---------------------------------------------------------------------------

SUPPORTED_RMW_VALUES = {"rmw_cyclonedds_cpp"}
XML_FORBIDDEN_RE = re.compile(r"<!(?:DOCTYPE|ENTITY)\b", re.IGNORECASE)
ALLOWED_DDS_NAMESPACES = {"", "https://cdds.io/config"}


def _local_tag(tag: str) -> Tuple[str, str]:
    if tag.startswith("{") and "}" in tag:
        ns, local = tag[1:].split("}", 1)
        return ns, local
    return "", tag


def _parse_dds_duration_ms(raw: str) -> Optional[float]:
    m = re.match(r"^\s*(\d+(?:\.\d+)?)\s*(us|ms|s)\s*$", raw, re.IGNORECASE)
    if not m:
        return None
    try:
        val = float(m.group(1))
    except (OverflowError, ValueError):
        return None
    if not math.isfinite(val) or val <= 0.0:
        return None
    unit = m.group(2).lower()
    if unit == "us":
        return val / 1000.0
    if unit == "ms":
        return val
    return val * 1000.0


def run_doctor(
    dds_xml: Optional[Path] = None,
    workspace: Optional[Path] = None,
    env: Optional[Dict[str, str]] = None,
    root_dir: Optional[Path] = None,
) -> Dict[str, Any]:
    """Run strictly read-only offline diagnostics for Python, ROS 2 env, and CycloneDDS 0.10.2 XML."""
    e = dict(os.environ) if env is None else dict(env)
    checks: List[Dict[str, Any]] = []
    errors: List[str] = []
    warnings: List[str] = []

    py_ok = sys.version_info >= (3, 10)
    checks.append({
        "id": "python_version",
        "passed": py_ok,
        "detail": f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro} (requires >=3.10)",
    })
    if not py_ok:
        errors.append("Python >= 3.10 is required.")

    # Strict ASCII digit check avoids ValueError on non-ASCII Unicode digits
    ros_domain_raw = (e.get("ROS_DOMAIN_ID") or "").strip()
    if ros_domain_raw:
        if ros_domain_raw.isascii() and ros_domain_raw.isdigit() and len(ros_domain_raw) <= 3 and 0 <= int(ros_domain_raw) <= 101:
            checks.append({"id": "ros_domain_id", "passed": True, "detail": f"ROS_DOMAIN_ID={ros_domain_raw} (valid 0..101)"})
        else:
            checks.append({"id": "ros_domain_id", "passed": False, "detail": "Invalid ROS_DOMAIN_ID (must be ASCII integer 0..101)"})
            errors.append("Invalid ROS_DOMAIN_ID (must be ASCII integer 0..101).")
    else:
        checks.append({"id": "ros_domain_id", "passed": True, "detail": "ROS_DOMAIN_ID unset (defaults to 0)"})

    rmw = (e.get("RMW_IMPLEMENTATION") or "").strip()
    if not rmw:
        checks.append({
            "id": "rmw_implementation",
            "passed": True,
            "detail": "unset (recommend rmw_cyclonedds_cpp for Unitree SDK2/ROS 2)",
        })
    elif rmw in SUPPORTED_RMW_VALUES:
        checks.append({"id": "rmw_implementation", "passed": True, "detail": f"{rmw} (supported)"})
    else:
        checks.append({"id": "rmw_implementation", "passed": False, "detail": "Unsupported RMW_IMPLEMENTATION (expected rmw_cyclonedds_cpp)"})
        errors.append("Unsupported RMW_IMPLEMENTATION (expected 'rmw_cyclonedds_cpp').")

    # Inspect CycloneDDS XML (explicit --dds-xml or CYCLONEDDS_URI)
    xml_text: Optional[str] = None
    xml_source_label: Optional[str] = None
    uri = (e.get("CYCLONEDDS_URI") or "").strip()

    if dds_xml is not None:
        xml_source_label = dds_xml.name
        xml_text = read_text_bounded(dds_xml, root_dir=root_dir)
    elif uri:
        if uri.startswith("file://"):
            uri_path = Path(uri[len("file://"):])
            xml_source_label = uri_path.name or "CYCLONEDDS_URI"
            xml_text = read_text_bounded(uri_path, root_dir=root_dir)
        elif uri.lstrip().startswith("<"):
            xml_source_label = "CYCLONEDDS_URI(inline)"
            xml_text = uri
        else:
            checks.append({"id": "cyclonedds_xml", "passed": False, "detail": "Unsupported CYCLONEDDS_URI scheme (expected file:// or inline XML)"})
            errors.append("Unsupported CYCLONEDDS_URI format (expected file:// or inline <CycloneDDS> XML).")

    if xml_text is not None:
        dds_errs: List[str] = []
        if XML_FORBIDDEN_RE.search(xml_text):
            dds_errs.append("XML DOCTYPE/ENTITY declarations are forbidden.")
        else:
            try:
                root = ET.fromstring(xml_text)
            except ET.ParseError:
                dds_errs.append("Malformed XML syntax in CycloneDDS config.")
                root = None

            if root is not None:
                ns, local = _local_tag(root.tag)
                if local != "CycloneDDS":
                    dds_errs.append(f"Expected <CycloneDDS> root element, got <{local}>.")
                if ns not in ALLOWED_DDS_NAMESPACES:
                    dds_errs.append("Unsupported XML namespace on <CycloneDDS>.")

                # Enforce consistent namespace across all descendants
                for elem in root.iter():
                    ens, _ = _local_tag(elem.tag)
                    if ens != ns:
                        dds_errs.append("Mixed or unsupported XML namespace inside <CycloneDDS>.")
                        break

                if root.attrib:
                    dds_errs.append("Unexpected attributes on <CycloneDDS> root element.")
                if (root.text or "").strip():
                    dds_errs.append("Unexpected character data inside <CycloneDDS> container.")

                domains = []
                for child in root:
                    if (child.tail or "").strip():
                        dds_errs.append("Unexpected mixed text inside <CycloneDDS> container.")
                    _, clocal = _local_tag(child.tag)
                    if clocal == "Domain":
                        domains.append(child)
                    else:
                        dds_errs.append(f"Unsupported child element under <CycloneDDS>: <{clocal}>.")

                if not domains:
                    dds_errs.append("Missing <Domain> child under <CycloneDDS>.")
                else:
                    size_re = re.compile(r"^(\d{1,12})(?:\s*(?:B|KiB|MiB|kB|MB))?$")
                    allowed_ni_attrs = {"name", "address", "autodetermine", "priority", "multicast", "prefer_multicast", "presence_required"}

                    def _check_container_text(el: ET.Element, label: str) -> None:
                        if (el.text or "").strip():
                            dds_errs.append(f"{label} container must not contain character text.")
                        for ch in el:
                            if (ch.tail or "").strip():
                                dds_errs.append(f"{label} container must not contain mixed text.")

                    def _check_no_attrs(el: ET.Element, label: str) -> None:
                        if el.attrib:
                            dds_errs.append(f"{label} does not allow attributes ({sorted(el.attrib)}).")

                    for d_idx, dom in enumerate(domains):
                        extra_dom_attrs = set(dom.attrib.keys()) - {"id"}
                        if extra_dom_attrs:
                            dds_errs.append(f"Domain[{d_idx}] has unsupported attributes {sorted(extra_dom_attrs)}.")
                        if "id" in dom.attrib:
                            dom_id = dom.attrib["id"].strip().lower()
                            valid_did = dom_id == "any" or (dom_id.isascii() and dom_id.isdigit() and len(dom_id) <= 3 and 0 <= int(dom_id) <= 232)
                            if not valid_did:
                                dds_errs.append(f"Domain[{d_idx}] invalid id attribute (expected 'any' or 0..232).")
                        _check_container_text(dom, f"Domain[{d_idx}]")

                        allowed_dom_children = {"General", "Discovery"}
                        for child in dom:
                            _, clocal = _local_tag(child.tag)
                            if clocal not in allowed_dom_children:
                                dds_errs.append(
                                    f"Domain[{d_idx}] contains <{clocal}> outside the validated CycloneDDS 0.10.2 offline subset (General, Discovery)."
                                )

                        gens = [c for c in dom if _local_tag(c.tag)[1] == "General"]
                        if len(gens) > 1:
                            dds_errs.append(f"Domain[{d_idx}] contains multiple <General> elements.")
                        gen = gens[0] if gens else None
                        if gen is not None:
                            _check_no_attrs(gen, f"Domain[{d_idx}]/General")
                            _check_container_text(gen, f"Domain[{d_idx}]/General")
                            allowed_gen = {"Interfaces", "AllowMulticast", "MaxMessageSize", "FragmentSize", "Transport"}
                            gen_seen: Dict[str, int] = {}
                            for gc in gen:
                                _, glocal = _local_tag(gc.tag)
                                if glocal not in allowed_gen:
                                    dds_errs.append(f"Domain[{d_idx}]/General contains unsupported element <{glocal}>.")
                                    continue
                                gen_seen[glocal] = gen_seen.get(glocal, 0) + 1
                                if gen_seen[glocal] > 1:
                                    dds_errs.append(f"Domain[{d_idx}]/General contains duplicate <{glocal}> element.")
                                    continue
                                if glocal == "Interfaces":
                                    _check_no_attrs(gc, f"Domain[{d_idx}]/General/Interfaces")
                                    _check_container_text(gc, f"Domain[{d_idx}]/General/Interfaces")
                                    net_ifaces = []
                                    legacy_ifaces = []
                                    for ic in gc:
                                        _, ilocal = _local_tag(ic.tag)
                                        if ilocal == "NetworkInterface":
                                            extra_ni = set(ic.attrib.keys()) - allowed_ni_attrs
                                            if extra_ni:
                                                dds_errs.append(f"Domain[{d_idx}]/General/Interfaces/NetworkInterface has unsupported attributes {sorted(extra_ni)}.")
                                            if list(ic) or bool(ic.text):
                                                dds_errs.append(f"Domain[{d_idx}]/General/Interfaces/NetworkInterface must be an empty element.")
                                            net_ifaces.append(ic)
                                        elif ilocal == "NetworkInterfaceAddress":
                                            _check_no_attrs(ic, f"Domain[{d_idx}]/General/Interfaces/NetworkInterfaceAddress")
                                            if list(ic) or not (ic.text or "").strip():
                                                dds_errs.append(f"Domain[{d_idx}]/General/Interfaces/NetworkInterfaceAddress must be a non-empty leaf element.")
                                            legacy_ifaces.append(ic)
                                        else:
                                            dds_errs.append(f"Domain[{d_idx}]/General/Interfaces contains unsupported element <{ilocal}>.")
                                    if net_ifaces:
                                        import ipaddress as _ipaddr
                                        _ni_name_re = re.compile(r"^[A-Za-z0-9_.:@/-]{1,64}$")
                                        _ni_pri_re = re.compile(r"^[+-]?\d{1,10}$")
                                        _xs_bool = {"true", "false", "1", "0"}
                                        for ni in net_ifaces:
                                            a_name = ni.attrib.get("name")
                                            a_addr = ni.attrib.get("address")
                                            a_auto = ni.attrib.get("autodetermine")
                                            name_nonempty = bool(a_name is not None and a_name.strip())
                                            addr_nonempty = bool(a_addr is not None and a_addr.strip())
                                            if a_name is not None and (not name_nonempty or not _ni_name_re.fullmatch(a_name.strip())):
                                                dds_errs.append(f"Domain[{d_idx}]/General/Interfaces/NetworkInterface has invalid 'name' attribute.")
                                            if a_addr is not None:
                                                raw_addr = a_addr.strip()
                                                try:
                                                    if "/" in raw_addr:
                                                        _ipaddr.ip_network(raw_addr, strict=False)
                                                    else:
                                                        _ipaddr.ip_address(raw_addr)
                                                except ValueError:
                                                    dds_errs.append(f"Domain[{d_idx}]/General/Interfaces/NetworkInterface has invalid 'address' attribute.")
                                            # CycloneDDS 0.10.2 XSD: autodetermine, prefer_multicast, presence_required follow xs:boolean (strict lowercase true/false/1/0)
                                            for bool_attr in ("autodetermine", "prefer_multicast", "presence_required"):
                                                if bool_attr in ni.attrib:
                                                    if ni.attrib[bool_attr].strip() not in _xs_bool:
                                                        dds_errs.append(f"Domain[{d_idx}]/General/Interfaces/NetworkInterface '{bool_attr}' must be xs:boolean ('true', 'false', '1', or '0').")
                                            if "multicast" in ni.attrib:
                                                if ni.attrib["multicast"].strip() not in (_xs_bool | {"default"}):
                                                    dds_errs.append(f"Domain[{d_idx}]/General/Interfaces/NetworkInterface 'multicast' must be 'default', 'true', 'false', '1', or '0'.")
                                            if "priority" in ni.attrib:
                                                p_val = ni.attrib["priority"].strip()
                                                valid_pri = p_val == "default"
                                                if not valid_pri and _ni_pri_re.fullmatch(p_val):
                                                    p_int = int(p_val)
                                                    valid_pri = -2147483648 <= p_int <= 2147483647
                                                if not valid_pri:
                                                    dds_errs.append(f"Domain[{d_idx}]/General/Interfaces/NetworkInterface 'priority' must be 'default' or a signed 32-bit decimal integer.")
                                            auto_truthy = (a_auto is not None) and (a_auto.strip() in {"true", "1"})
                                            if auto_truthy and (name_nonempty or addr_nonempty):
                                                dds_errs.append(f"Domain[{d_idx}]/General/Interfaces/NetworkInterface cannot specify 'name' or 'address' when autodetermine='true'.")
                                            if not (name_nonempty or addr_nonempty or auto_truthy):
                                                dds_errs.append("<NetworkInterface> must specify 'name', 'address', or autodetermine='true'.")
                                    elif legacy_ifaces:
                                        warnings.append("Legacy <NetworkInterfaceAddress> detected; CycloneDDS 0.10.2 prefers <NetworkInterface name='...'/>.")
                                    else:
                                        warnings.append("<Interfaces> has no <NetworkInterface> entry; multi-NIC hosts may bind the wrong adapter.")
                                elif glocal == "AllowMulticast":
                                    _check_no_attrs(gc, f"Domain[{d_idx}]/General/AllowMulticast")
                                    val = (gc.text or "").strip().lower()
                                    if list(gc) or val not in {"default", "true", "false", "spdp", "asm", "ssm"}:
                                        dds_errs.append(f"Domain[{d_idx}]/General/AllowMulticast has invalid value.")
                                elif glocal == "Transport":
                                    _check_no_attrs(gc, f"Domain[{d_idx}]/General/Transport")
                                    val = (gc.text or "").strip().lower()
                                    if list(gc) or val not in {"default", "udp", "udp6", "tcp", "tcp6", "raweth"}:
                                        dds_errs.append(f"Domain[{d_idx}]/General/Transport has invalid value.")
                                elif glocal in {"MaxMessageSize", "FragmentSize"}:
                                    _check_no_attrs(gc, f"Domain[{d_idx}]/General/{glocal}")
                                    val = (gc.text or "").strip()
                                    m_sz = size_re.fullmatch(val)
                                    if list(gc) or not m_sz or int(m_sz.group(1)) <= 0:
                                        dds_errs.append(f"Domain[{d_idx}]/General/{glocal} must be a positive byte size (<=12 digits).")
                            if "Interfaces" not in gen_seen:
                                warnings.append("CycloneDDS config omits Domain/General/Interfaces; multi-NIC hosts may bind the wrong adapter.")
                        else:
                            warnings.append("CycloneDDS config omits Domain/General; multi-NIC hosts may bind the wrong adapter.")

                        discs = [c for c in dom if _local_tag(c.tag)[1] == "Discovery"]
                        if len(discs) > 1:
                            dds_errs.append(f"Domain[{d_idx}] contains multiple <Discovery> elements.")
                        disc = discs[0] if discs else None
                        if disc is not None:
                            _check_no_attrs(disc, f"Domain[{d_idx}]/Discovery")
                            _check_container_text(disc, f"Domain[{d_idx}]/Discovery")
                            allowed_disc = {"ParticipantIndex", "LeaseDuration", "Peers", "MaxAutoParticipantIndex", "EnableTopicDiscoveryEndpoints"}
                            disc_seen: Dict[str, int] = {}
                            for dc in disc:
                                _, dlocal = _local_tag(dc.tag)
                                if dlocal not in allowed_disc:
                                    dds_errs.append(f"Domain[{d_idx}]/Discovery contains unsupported element <{dlocal}>.")
                                    continue
                                disc_seen[dlocal] = disc_seen.get(dlocal, 0) + 1
                                if disc_seen[dlocal] > 1:
                                    dds_errs.append(f"Domain[{d_idx}]/Discovery contains duplicate <{dlocal}> element.")
                                    continue
                                if dlocal == "LeaseDuration":
                                    _check_no_attrs(dc, f"Domain[{d_idx}]/Discovery/LeaseDuration")
                                    lease_raw = (dc.text or "").strip()
                                    lease_ms = None if list(dc) else _parse_dds_duration_ms(lease_raw)
                                    if lease_ms is None:
                                        dds_errs.append(f"Domain[{d_idx}] malformed <LeaseDuration> (expected positive finite number with us/ms/s unit).")
                                    elif lease_ms > 5000.0:
                                        warnings.append("LeaseDuration exceeds 5000 ms; long leases can delay stale-session recovery.")
                                elif dlocal == "ParticipantIndex":
                                    _check_no_attrs(dc, f"Domain[{d_idx}]/Discovery/ParticipantIndex")
                                    val = (dc.text or "").strip().lower()
                                    valid_pi = val in {"auto", "none"} or (val.isascii() and val.isdigit() and len(val) <= 9)
                                    if list(dc) or not valid_pi:
                                        dds_errs.append(f"Domain[{d_idx}]/Discovery/ParticipantIndex must be 'auto', 'none', or a non-negative integer (<=9 digits).")
                                elif dlocal == "MaxAutoParticipantIndex":
                                    _check_no_attrs(dc, f"Domain[{d_idx}]/Discovery/MaxAutoParticipantIndex")
                                    val = (dc.text or "").strip()
                                    if list(dc) or not (val.isascii() and val.isdigit() and len(val) <= 9 and int(val) > 0):
                                        dds_errs.append(f"Domain[{d_idx}]/Discovery/MaxAutoParticipantIndex must be a positive integer (<=9 digits).")
                                elif dlocal == "EnableTopicDiscoveryEndpoints":
                                    _check_no_attrs(dc, f"Domain[{d_idx}]/Discovery/EnableTopicDiscoveryEndpoints")
                                    val = (dc.text or "").strip().lower()
                                    if list(dc) or val not in {"true", "false"}:
                                        dds_errs.append(f"Domain[{d_idx}]/Discovery/EnableTopicDiscoveryEndpoints must be 'true' or 'false'.")
                                elif dlocal == "Peers":
                                    _check_no_attrs(dc, f"Domain[{d_idx}]/Discovery/Peers")
                                    _check_container_text(dc, f"Domain[{d_idx}]/Discovery/Peers")
                                    for pc in dc:
                                        _, plocal = _local_tag(pc.tag)
                                        extra_peer_attrs = set(pc.attrib.keys()) - {"address"}
                                        if plocal != "Peer" or extra_peer_attrs or list(pc) or bool(pc.text) or not (pc.attrib.get("address") or "").strip():
                                            dds_errs.append(f"Domain[{d_idx}]/Discovery/Peers only allows empty <Peer address='...'/> elements.")

        if dds_errs:
            checks.append({"id": "cyclonedds_xml", "passed": False, "detail": f"CycloneDDS 0.10.2 subset validation failed ({xml_source_label})"})
            errors.extend(dds_errs)
        else:
            checks.append({"id": "cyclonedds_xml", "passed": True, "detail": f"Valid CycloneDDS 0.10.2 supported-subset XML ({xml_source_label})"})
    elif not uri:
        checks.append({"id": "cyclonedds_xml", "passed": True, "detail": "No --dds-xml or CYCLONEDDS_URI supplied (skipped)"})

    ws_summary = None
    if workspace is not None:
        ws = validate_local_directory(workspace)
        present = [r["name"] for r in ECOSYSTEM_REPOS if is_safe_local_subdir(ws, r["name"])]
        ws_summary = {"workspace_name": ws.name, "present_count": len(present), "present_repos": present}
        checks.append({
            "id": "workspace_repos",
            "passed": True,
            "detail": f"Detected {len(present)}/{len(ECOSYSTEM_REPOS)} GUMA Robots sibling repos in workspace",
        })

    return {
        "schema": "guma_devkit_doctor/1.0",
        "command": "doctor",
        "passed": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
        "checks": checks,
        "workspace_summary": ws_summary,
    }


# ---------------------------------------------------------------------------
# 2. guma map — Open 9-Layer Semantic Map (L1-L9) offline validator
# ---------------------------------------------------------------------------

REQUIRED_MAP_LAYERS = [f"L{i}" for i in range(1, 10)]
MAX_MAP_NODES = 2000
MAX_MAP_EDGES = 5000
MAX_MAP_FENCES = 200
MAX_SINGLE_POLYGON_VERTICES = 256
MAX_MAP_VERTICES_TOTAL = 4000
MAX_GEOM_OPS = 250_000
MAX_REPORTED_ERRORS = 100


def validate_semantic_map(path: Path, root_dir: Optional[Path] = None) -> Dict[str, Any]:
    """Validate an Open 9-Layer Semantic Map JSON using exact decimal->Fraction coordinates (zero float rounding)."""
    doc = load_json_object(path, root_dir=root_dir, parse_exact_decimals=True)
    return _validate_semantic_map_doc(doc, path.name)


def _validate_semantic_map_doc(doc: Dict[str, Any], file_name: str) -> Dict[str, Any]:
    """Validate an already-parsed Open 9-Layer Semantic Map JSON object (single-read, zero TOCTOU)."""
    max_coord_frac = Fraction(int(MAX_COORD_ABS))
    errors: List[str] = []
    warnings: List[str] = []

    def _add_err(msg: str) -> None:
        bounded_msg = msg if len(msg) <= 240 else (msg[:237] + "...")
        if len(errors) < MAX_REPORTED_ERRORS:
            errors.append(bounded_msg)
        elif len(errors) == MAX_REPORTED_ERRORS:
            errors.append(f"Diagnostic error limit ({MAX_REPORTED_ERRORS}) reached; remaining errors truncated.")

    if "schema" in doc and doc.get("schema") != "open_9layer_semantic_map/1.0":
        _add_err("Unsupported semantic map schema (expected 'open_9layer_semantic_map/1.0').")
    if "floors" in doc:
        _add_err("Multi-floor 'floors' maps are unsupported by the single-plane validator; use unitree-layered-semantic-map.")

    layers = doc.get("layers")
    if not isinstance(layers, dict):
        raise InputValidationError("MISSING_LAYERS", "Map JSON must contain a 'layers' object (L1..L9).")

    missing_layers = [lid for lid in REQUIRED_MAP_LAYERS if lid not in layers]
    if missing_layers:
        _add_err(f"Missing required semantic layers: {missing_layers}")

    for lid in REQUIRED_MAP_LAYERS:
        if lid in layers and not isinstance(layers[lid], dict):
            _add_err(f"Layer '{lid}' must be a JSON object.")

    # Strict L5 road-graph container checks (H1: never silently coerce malformed L5 to empty)
    l5 = layers.get("L5")
    nodes_raw: List[Any] = []
    edges_raw: List[Any] = []
    if isinstance(l5, dict):
        if "nodes" not in l5 or not isinstance(l5.get("nodes"), list):
            _add_err("Layer 'L5' must contain a 'nodes' list.")
        else:
            nodes_raw = l5["nodes"]
        if "edges" not in l5 or not isinstance(l5.get("edges"), list):
            _add_err("Layer 'L5' must contain an 'edges' list.")
        else:
            edges_raw = l5["edges"]

    if len(nodes_raw) > MAX_MAP_NODES:
        raise InputValidationError("BUDGET_EXCEEDED", f"L5 node count ({len(nodes_raw)}) exceeds cap ({MAX_MAP_NODES}).")
    if len(edges_raw) > MAX_MAP_EDGES:
        raise InputValidationError("BUDGET_EXCEEDED", f"L5 edge count ({len(edges_raw)}) exceeds cap ({MAX_MAP_EDGES}).")

    node_coords: Dict[str, Tuple[Fraction, Fraction]] = {}
    for idx, node in enumerate(nodes_raw):
        if not isinstance(node, dict):
            _add_err(f"L5.nodes[{idx}] must be an object.")
            continue
        nid = str(node.get("id") or "").strip() if isinstance(node.get("id"), str) else ""
        if not nid or len(nid) > 128:
            _add_err(f"L5.nodes[{idx}] 'id' must be a 1..128 character string.")
            continue
        if nid in node_coords:
            _add_err(f"Duplicate road-node ID in L5: '{nid}'")
            continue
        x, y = node.get("x"), node.get("y")
        if not (is_finite_number(x) and is_finite_number(y)):
            _add_err(f"L5 node '{nid}' has non-finite coordinates.")
            continue
        fx, fy = Fraction(x), Fraction(y)
        if abs(fx) > max_coord_frac or abs(fy) > max_coord_frac:
            _add_err(f"L5 node '{nid}' coordinates exceed +/-{int(MAX_COORD_ABS)} m bound.")
            continue
        node_coords[nid] = (fx, fy)

    valid_edges: List[Tuple[str, str]] = []
    for idx, edge in enumerate(edges_raw):
        if not isinstance(edge, dict):
            _add_err(f"L5.edges[{idx}] must be an object.")
            continue
        u = edge.get("from").strip() if isinstance(edge.get("from"), str) else ""
        v = edge.get("to").strip() if isinstance(edge.get("to"), str) else ""
        if u not in node_coords or v not in node_coords:
            _add_err(f"L5.edges[{idx}] references unknown node.")
            continue
        if u == v:
            _add_err(f"L5.edges[{idx}] is a zero-length self-loop on '{u}'.")
            continue
        if "directed" in edge and not isinstance(edge["directed"], bool):
            _add_err(f"L5.edges[{idx}] optional field 'directed' must be a strict JSON boolean.")
            continue
        valid_edges.append((u, v))

    # Strict L7 keep-out polygons container checks
    l7 = layers.get("L7")
    fences_raw: List[Any] = []
    if isinstance(l7, dict):
        if "keep_out_polygons" not in l7 or not isinstance(l7.get("keep_out_polygons"), list):
            _add_err("Layer 'L7' must contain a 'keep_out_polygons' list.")
        else:
            fences_raw = l7["keep_out_polygons"]

    if len(fences_raw) > MAX_MAP_FENCES:
        raise InputValidationError("BUDGET_EXCEEDED", f"L7 fence count ({len(fences_raw)}) exceeds cap ({MAX_MAP_FENCES}).")

    fence_violations: List[Dict[str, str]] = []
    total_vertices = 0
    geom_ops = 0

    for f_idx, fence in enumerate(fences_raw):
        if not isinstance(fence, dict):
            _add_err(f"L7.keep_out_polygons[{f_idx}] must be an object.")
            continue
        raw_fid = fence.get("id")
        if raw_fid is not None and (not isinstance(raw_fid, str) or not raw_fid.strip() or len(raw_fid.strip()) > 128):
            _add_err(f"L7.keep_out_polygons[{f_idx}] 'id' must be a 1..128 character string.")
            continue
        fid = raw_fid.strip() if isinstance(raw_fid, str) else f"fence_{f_idx}"
        pts_raw = fence.get("vertices")
        if not isinstance(pts_raw, list) or len(pts_raw) < 3:
            _add_err(f"L7 fence '{fid}' must have >= 3 vertices.")
            continue
        if len(pts_raw) > MAX_SINGLE_POLYGON_VERTICES:
            raise InputValidationError(
                "BUDGET_EXCEEDED",
                f"L7 fence '{fid}' has {len(pts_raw)} vertices, exceeding per-polygon cap ({MAX_SINGLE_POLYGON_VERTICES}).",
            )
        total_vertices += len(pts_raw)
        if total_vertices > MAX_MAP_VERTICES_TOTAL:
            raise InputValidationError("BUDGET_EXCEEDED", f"Total L7 vertices exceed cap ({MAX_MAP_VERTICES_TOTAL}).")

        poly: List[Tuple[Fraction, Fraction]] = []
        poly_ok = True
        for p_idx, pt in enumerate(pts_raw):
            if not isinstance(pt, (list, tuple)) or len(pt) != 2 or not (is_finite_number(pt[0]) and is_finite_number(pt[1])):
                _add_err(f"L7 fence '{fid}' vertex[{p_idx}] must be [x, y] finite coordinates.")
                poly_ok = False
                break
            px, py = Fraction(pt[0]), Fraction(pt[1])
            if abs(px) > max_coord_frac or abs(py) > max_coord_frac:
                _add_err(f"L7 fence '{fid}' vertex[{p_idx}] exceeds +/-{int(MAX_COORD_ABS)} m bound.")
                poly_ok = False
                break
            poly.append((px, py))
        if not poly_ok:
            continue

        # Charge exact O(n^2) ring self-intersection budget BEFORE running validation
        n_v = len(poly)
        geom_ops += (n_v * max(n_v - 3, 0)) // 2 + n_v
        if geom_ops > MAX_GEOM_OPS:
            raise InputValidationError("BUDGET_EXCEEDED", f"Map geometry check budget ({MAX_GEOM_OPS} ops) exceeded during ring validation.")

        ring_err = validate_simple_polygon_2d(poly)
        if ring_err:
            _add_err(f"L7 fence '{fid}' invalid ring: {ring_err}.")
            continue

        for u, v in valid_edges:
            a1, a2 = node_coords[u], node_coords[v]
            mid = ((a1[0] + a2[0]) / 2, (a1[1] + a2[1]) / 2)
            # Charge full cost of 3 point-in-polygon traversals (2*n each) + 1 boundary scan (n) = 7*n
            geom_ops += 7 * n_v
            if geom_ops > MAX_GEOM_OPS:
                raise InputValidationError("BUDGET_EXCEEDED", f"Map geometry check budget ({MAX_GEOM_OPS} ops) exceeded.")

            violated_reason: Optional[str] = None
            if point_in_or_on_polygon_2d(a1, poly) or point_in_or_on_polygon_2d(a2, poly) or point_in_or_on_polygon_2d(mid, poly):
                violated_reason = "contained_in_or_on_fence"
            else:
                for i in range(len(poly)):
                    b1 = poly[i]
                    b2 = poly[(i + 1) % len(poly)]
                    if segments_intersect_2d(a1, a2, b1, b2):
                        violated_reason = "intersects_fence_boundary"
                        break

            if violated_reason:
                if len(fence_violations) < MAX_REPORTED_ERRORS:
                    fence_violations.append({"edge": f"{u}->{v}", "fence": fid, "reason": violated_reason})
                _add_err(f"Road edge '{u}->{v}' violates keep-out fence '{fid}' ({violated_reason}).")

    if not node_coords:
        warnings.append("L5 road graph has 0 nodes.")

    return {
        "schema": "guma_devkit_map/1.0",
        "command": "map",
        "file": file_name,
        "passed": len(errors) == 0,
        "layers_present": sorted(k for k in layers.keys() if k in REQUIRED_MAP_LAYERS),
        "node_count": len(node_coords),
        "edge_count": len(valid_edges),
        "fence_count": len(fences_raw),
        "fence_crossings": fence_violations,
        "errors": errors,
        "warnings": warnings,
    }


# ---------------------------------------------------------------------------
# 3. guma teleop — Single-Frame 6-DoF Teleop Snapshot Pre-Flight Validator
# ---------------------------------------------------------------------------

def validate_teleop_frame(
    path: Path,
    max_linear_mps: float = 1.5,
    max_angular_rps: float = 2.0,
    safety_scale: float = 0.90,
    root_dir: Optional[Path] = None,
) -> Dict[str, Any]:
    """Validate one serialized 6-DoF teleop snapshot with strict threshold & E-stop guards."""
    lim_lin = validate_limit(max_linear_mps, "max_linear_mps", min_value=0.0, max_value=10.0, allow_min_equal=False)
    lim_ang = validate_limit(max_angular_rps, "max_angular_rps", min_value=0.0, max_value=20.0, allow_min_equal=False)
    scale = validate_limit(safety_scale, "safety_scale", min_value=0.0, max_value=1.0, allow_min_equal=False)

    doc = load_json_object(path, root_dir=root_dir)
    errors: List[str] = []

    ts = doc.get("timestamp_s")
    if not is_finite_number(ts) or float(ts) < 0.0:
        errors.append("Field 'timestamp_s' must be a finite non-negative number.")

    try:
        dead_man = require_strict_bool(doc.get("dead_man"), "dead_man")
    except InputValidationError as exc:
        errors.append(exc.message)
        dead_man = False

    try:
        estop = require_strict_bool(doc.get("estop"), "estop")
    except InputValidationError as exc:
        errors.append(exc.message)
        estop = True  # Fail-closed to latched E-stop

    pose = doc.get("pose_6dof")
    quat_norm: Optional[float] = None
    if not isinstance(pose, dict):
        errors.append("Missing 'pose_6dof' object.")
    else:
        pos = pose.get("position")
        quat = pose.get("quaternion_xyzw")
        if not isinstance(pos, list) or len(pos) != 3 or not all(is_finite_number(v) for v in pos):
            errors.append("'pose_6dof.position' must be 3 finite numbers [x, y, z].")
        if not isinstance(quat, list) or len(quat) != 4 or not all(is_finite_number(v) for v in quat):
            errors.append("'pose_6dof.quaternion_xyzw' must be 4 finite numbers [x, y, z, w].")
        else:
            try:
                quat_norm = safe_vector_norm([float(v) for v in quat], "pose_6dof.quaternion_xyzw")
                if abs(quat_norm - 1.0) > 1e-3:
                    errors.append(f"Quaternion is not unit-normalized (norm={quat_norm:.6f}).")
            except InputValidationError as exc:
                errors.append(exc.message)

    vel = doc.get("velocity")
    eff_lin_cap = normalize_float(lim_lin * scale)
    eff_ang_cap = normalize_float(lim_ang * scale)
    lin_mag: Optional[float] = None
    ang_mag: Optional[float] = None
    if not isinstance(vel, dict):
        errors.append("Missing 'velocity' object.")
    else:
        lv = vel.get("linear_mps")
        av = vel.get("angular_rps")
        if not isinstance(lv, list) or len(lv) != 3 or not all(is_finite_number(v) for v in lv):
            errors.append("'velocity.linear_mps' must be 3 finite numbers.")
        else:
            try:
                lin_mag = safe_vector_norm([float(v) for v in lv], "velocity.linear_mps")
                if lin_mag > eff_lin_cap + 1e-9:
                    errors.append(f"Linear velocity {lin_mag:.3f} m/s exceeds scaled cap {eff_lin_cap:.3f} m/s.")
            except InputValidationError as exc:
                errors.append(exc.message)
        if not isinstance(av, list) or len(av) != 3 or not all(is_finite_number(v) for v in av):
            errors.append("'velocity.angular_rps' must be 3 finite numbers.")
        else:
            try:
                ang_mag = safe_vector_norm([float(v) for v in av], "velocity.angular_rps")
                if ang_mag > eff_ang_cap + 1e-9:
                    errors.append(f"Angular velocity {ang_mag:.3f} rad/s exceeds scaled cap {eff_ang_cap:.3f} rad/s.")
            except InputValidationError as exc:
                errors.append(exc.message)

    snapshot_motion_permitted = (not estop) and dead_man and (len(errors) == 0)
    return {
        "schema": "guma_devkit_teleop/1.0",
        "command": "teleop",
        "scope_note": "Single-frame offline snapshot check; live signal freshness and hardware E-stop latching require runtime enforcement.",
        "file": path.name,
        "passed": len(errors) == 0,
        "estop_latched": estop,
        "dead_man_active": dead_man,
        "motion_permitted": snapshot_motion_permitted,
        "effective_command_state": "ACTIVE_WITHIN_SCALED_ENVELOPE" if snapshot_motion_permitted else "ZERO_VELOCITY_HOLD",
        "quaternion_norm": round(quat_norm, 6) if quat_norm is not None else None,
        "linear_speed_mps": round(lin_mag, 4) if lin_mag is not None else None,
        "angular_speed_rps": round(ang_mag, 4) if ang_mag is not None else None,
        "caps_scaled": {"linear_mps": round(eff_lin_cap, 4), "angular_rps": round(eff_ang_cap, 4), "safety_scale": scale},
        "errors": errors,
    }


# ---------------------------------------------------------------------------
# 4. guma retarget — Humanoid Motion Descriptor Synthetic QA Default Gate
# ---------------------------------------------------------------------------

# Synthetic offline QA defaults (not vendor-certified hardware ratings; confirm against model SKU sheets)
SYNTHETIC_RETARGET_QA_DEFAULTS: Dict[str, Dict[str, float]] = {
    "g1_edu": {"dof": 29, "default_joint_vel_rps": 12.0, "default_joint_torque_nm": 120.0},
    "h2_x": {"dof": 31, "default_joint_vel_rps": 10.0, "default_joint_torque_nm": 180.0},
}


def audit_motion_descriptor(
    path: Path,
    safety_scale: float = 0.90,
    root_dir: Optional[Path] = None,
) -> Dict[str, Any]:
    """Audit a humanoid motion descriptor against synthetic QA default velocity & torque envelopes."""
    scale = validate_limit(safety_scale, "safety_scale", min_value=0.0, max_value=1.0, allow_min_equal=False)
    doc = load_json_object(path, root_dir=root_dir)
    errors: List[str] = []

    robot = doc.get("robot_profile").strip().lower() if isinstance(doc.get("robot_profile"), str) else ""
    if robot not in SYNTHETIC_RETARGET_QA_DEFAULTS:
        errors.append(f"Unsupported robot_profile; expected one of {sorted(SYNTHETIC_RETARGET_QA_DEFAULTS)}.")
        limits = SYNTHETIC_RETARGET_QA_DEFAULTS["g1_edu"]
    else:
        limits = SYNTHETIC_RETARGET_QA_DEFAULTS[robot]

    fps = doc.get("fps")
    if not is_finite_number(fps) or not (20.0 <= float(fps) <= 240.0):
        errors.append("Field 'fps' must be a finite number within [20, 240].")

    dof = doc.get("dof")
    if isinstance(dof, bool) or not isinstance(dof, int) or dof != int(limits["dof"]):
        errors.append(f"Field 'dof' must equal {int(limits['dof'])} for profile '{robot or 'unknown'}'.")

    vel_cap = normalize_float(limits["default_joint_vel_rps"] * scale)
    trq_cap = normalize_float(limits["default_joint_torque_nm"] * scale)

    peak_vel = doc.get("peak_joint_vel_rps")
    if not is_finite_number(peak_vel) or float(peak_vel) < 0.0:
        errors.append("Field 'peak_joint_vel_rps' must be a finite non-negative number.")
    elif float(peak_vel) > vel_cap + 1e-9:
        errors.append(f"peak_joint_vel_rps={float(peak_vel):.3f} exceeds scaled QA default cap {vel_cap:.3f}.")

    peak_trq = doc.get("peak_joint_torque_nm")
    if not is_finite_number(peak_trq) or float(peak_trq) < 0.0:
        errors.append("Field 'peak_joint_torque_nm' must be a finite non-negative number.")
    elif float(peak_trq) > trq_cap + 1e-9:
        errors.append(f"peak_joint_torque_nm={float(peak_trq):.3f} exceeds scaled QA default cap {trq_cap:.3f}.")

    max_tilt = doc.get("max_torso_tilt_deg")
    if not is_finite_number(max_tilt) or float(max_tilt) < 0.0:
        errors.append("Field 'max_torso_tilt_deg' must be a finite non-negative number.")
    elif float(max_tilt) > 45.0:
        errors.append(f"max_torso_tilt_deg={float(max_tilt):.2f} exceeds 45.0 deg synthetic QA envelope.")

    return {
        "schema": "guma_devkit_retarget/1.0",
        "command": "retarget",
        "threshold_basis": "synthetic_qa_defaults (verify against model-specific SKU specs and unitree_mujoco before hardware execution)",
        "file": path.name,
        "robot_profile": robot or None,
        "passed": len(errors) == 0,
        "safety_scale": scale,
        "qa_defaults_scaled": {"max_joint_vel_rps": round(vel_cap, 3), "max_joint_torque_nm": round(trq_cap, 3)},
        "errors": errors,
    }


# ---------------------------------------------------------------------------
# 5. guma bench — 7-State Box-Carrying FSM & Synthetic QA Reach/Payload Gate
# ---------------------------------------------------------------------------

LEGAL_BOX_TRANSITIONS: Dict[str, set[str]] = {
    "approach": {"align", "safe_abort"},
    "align": {"grasp", "safe_abort"},
    "grasp": {"lift", "safe_abort"},
    "lift": {"carry", "safe_abort"},
    "carry": {"place", "safe_abort"},
    "place": {"approach", "safe_abort"},
    "safe_abort": {"approach"},
}

TERMINAL_BOX_STATES = {"place", "safe_abort"}

# Synthetic offline QA defaults for replay benchmarking (verify physical limits on real hardware)
SYNTHETIC_BOX_QA_DEFAULTS: Dict[str, Dict[str, float]] = {
    "g1_edu": {"max_payload_kg": 3.0, "max_reach_m": 0.65, "max_torque_ratio": 0.90},
    "h2_x": {"max_payload_kg": 5.0, "max_reach_m": 0.80, "max_torque_ratio": 0.90},
}


def evaluate_box_episode(
    path: Path,
    allow_partial: bool = False,
    root_dir: Optional[Path] = None,
) -> Dict[str, Any]:
    """Evaluate a 7-state humanoid box-carrying simulation replay trace (requires terminal state unless allow_partial=True)."""
    allow_part = require_strict_bool(allow_partial, "allow_partial")
    doc = load_json_object(path, root_dir=root_dir)
    errors: List[str] = []

    robot = doc.get("robot_profile").strip().lower() if isinstance(doc.get("robot_profile"), str) else ""
    if robot not in SYNTHETIC_BOX_QA_DEFAULTS:
        errors.append(f"Unsupported robot_profile; expected one of {sorted(SYNTHETIC_BOX_QA_DEFAULTS)}.")
        spec = SYNTHETIC_BOX_QA_DEFAULTS["g1_edu"]
    else:
        spec = SYNTHETIC_BOX_QA_DEFAULTS[robot]

    mass = doc.get("box_mass_kg")
    if not is_finite_number(mass) or float(mass) <= 0.0:
        errors.append("Field 'box_mass_kg' must be a finite positive number.")
    elif float(mass) > spec["max_payload_kg"] + 1e-9:
        errors.append(f"box_mass_kg={float(mass):.2f} exceeds synthetic QA default {spec['max_payload_kg']:.2f} kg for {robot}.")

    reach = doc.get("target_reach_m")
    if not is_finite_number(reach) or float(reach) <= 0.0:
        errors.append("Field 'target_reach_m' must be a finite positive number.")
    elif float(reach) > spec["max_reach_m"] + 1e-9:
        errors.append(f"target_reach_m={float(reach):.3f} exceeds synthetic QA reach default {spec['max_reach_m']:.2f} m for {robot}.")

    trq_ratio = doc.get("peak_torque_ratio")
    if not is_finite_number(trq_ratio) or float(trq_ratio) < 0.0:
        errors.append("Field 'peak_torque_ratio' must be a finite non-negative number.")
    elif float(trq_ratio) > spec["max_torque_ratio"] + 1e-9:
        errors.append(f"peak_torque_ratio={float(trq_ratio):.3f} exceeds 0.90x torque margin.")

    states = doc.get("state_sequence")
    if not isinstance(states, list) or not states or not all(isinstance(s, str) for s in states):
        errors.append("Field 'state_sequence' must be a non-empty list of state names.")
        states = []
    else:
        if states[0] != "approach":
            errors.append(f"Episode must start in 'approach', got {states[0]!r}.")
        for idx, st in enumerate(states):
            if st not in LEGAL_BOX_TRANSITIONS:
                errors.append(f"Unknown FSM state at index {idx}: {st!r}.")
        for idx in range(len(states) - 1):
            cur, nxt = states[idx], states[idx + 1]
            # Consecutive repeat of the same state is treated as holding in-state across ticks
            if cur in LEGAL_BOX_TRANSITIONS and nxt != cur and nxt not in LEGAL_BOX_TRANSITIONS[cur]:
                errors.append(f"Illegal FSM transition at step {idx}: '{cur}' -> '{nxt}'.")
        if not allow_part and states[-1] not in TERMINAL_BOX_STATES:
            errors.append(
                f"Incomplete replay: terminal state '{states[-1]}' is not in {sorted(TERMINAL_BOX_STATES)} (pass --allow-partial for prefix checks)."
            )

    terminal = states[-1] if states else None
    if errors:
        outcome = "FAILED"
    elif terminal == "place":
        outcome = "COMPLETED_PLACE"
    elif terminal == "safe_abort":
        outcome = "SAFE_ABORT"
    else:
        outcome = "PARTIAL_PREFIX_OK"

    return {
        "schema": "guma_devkit_bench/1.0",
        "command": "bench",
        "threshold_basis": "synthetic_qa_defaults (simulation replay gate only)",
        "file": path.name,
        "robot_profile": robot or None,
        "allow_partial": allow_part,
        "passed": len(errors) == 0,
        "outcome": outcome,
        "steps": len(states),
        "terminal_state": terminal,
        "completed_place": outcome == "COMPLETED_PLACE",
        "errors": errors,
    }


# ---------------------------------------------------------------------------
# 6. guma can — Offline SocketCAN candump & SMBus CRC-8 Diagnostic Engine
# ---------------------------------------------------------------------------

# Strict can-utils candump format:
#   Classic CAN 2.0: (ts) iface ID#DATA  (ID = exactly 3 hex for 11-bit standard OR 8 hex for 29-bit extended)
#   CAN-FD:          (ts) iface ID##FLAGS_DATA
#   RTR:             (ts) iface ID#R[len]
CANDUMP_LINE_RE = re.compile(
    r"^\s*\((?P<ts>\d+(?:\.\d+)?)\)\s+(?P<iface>[A-Za-z0-9_.-]+)\s+(?P<can_id>[0-9A-Fa-f]+)(?P<sep>##|#)(?P<body_part>[A-Za-z0-9]*)\s*$"
)
MAX_CANDUMP_TS = decimal.Decimal("1000000000000")  # ~year 33658; rejects oversized timestamps


def diagnose_candump(
    path: Path,
    max_temp_c: float = 75.0,
    max_current_a: float = 8.0,
    max_gap_ms: float = 100.0,
    min_stream_samples: int = 2,
    root_dir: Optional[Path] = None,
) -> Dict[str, Any]:
    """Parse an offline SocketCAN candump capture with per-stream heartbeat & strict frame-type checks."""
    lim_temp = validate_limit(max_temp_c, "max_temp_c", min_value=-40.0, max_value=200.0, allow_min_equal=True)
    lim_curr = validate_limit(max_current_a, "max_current_a", min_value=0.0, max_value=200.0, allow_min_equal=False)
    lim_gap = validate_limit(max_gap_ms, "max_gap_ms", min_value=0.0, max_value=60_000.0, allow_min_equal=False)
    if isinstance(min_stream_samples, bool) or not isinstance(min_stream_samples, int) or min_stream_samples < 2:
        raise InputValidationError("INVALID_LIMIT", "min_stream_samples must be an integer >= 2 to verify heartbeat cadence.")

    text = read_text_bounded(path, root_dir=root_dir)
    errors: List[str] = []
    frames_parsed = 0
    telemetry_frames = 0
    non_telemetry_frames = 0
    fd_or_rtr_frames = 0
    crc_failures = 0
    heartbeat_gaps = 0
    temp_faults = 0
    current_faults = 0

    # Track per-stream timestamps keyed by (iface, is_extended, can_id)
    stream_last_ts: Dict[Tuple[str, bool, int], decimal.Decimal] = {}
    stream_counts: Dict[Tuple[str, bool, int], int] = {}
    max_observed_gap_ms = 0.0
    prev_global_ts: Optional[decimal.Decimal] = None

    for lineno, raw_line in enumerate(text.splitlines(), 1):
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        m = CANDUMP_LINE_RE.match(line)
        if not m:
            errors.append(f"Line {lineno}: unparseable candump frame.")
            continue

        ts_str = m.group("ts")
        try:
            ts_dec = decimal.Decimal(ts_str)
        except decimal.InvalidOperation:
            errors.append(f"Line {lineno}: invalid decimal timestamp.")
            continue
        if not ts_dec.is_finite() or ts_dec < 0 or ts_dec > MAX_CANDUMP_TS:
            errors.append(f"Line {lineno}: timestamp out of valid finite range.")
            continue

        iface = m.group("iface")
        can_id_hex = m.group("can_id")
        sep = m.group("sep")
        body_part = m.group("body_part")

        # Strict can-utils ID width: 3 hex digits (11-bit standard) OR 8 hex digits (29-bit extended)
        if len(can_id_hex) == 3:
            is_extended = False
            can_id = int(can_id_hex, 16)
            if can_id > 0x7FF:
                errors.append(f"Line {lineno}: 11-bit standard CAN ID exceeds 0x7FF.")
                continue
        elif len(can_id_hex) == 8:
            is_extended = True
            can_id = int(can_id_hex, 16)
            if can_id > 0x1FFFFFFF:
                errors.append(f"Line {lineno}: 29-bit extended CAN ID exceeds 0x1FFFFFFF.")
                continue
        else:
            errors.append(f"Line {lineno}: invalid CAN ID hex width ({len(can_id_hex)}; expected 3 for 11-bit or 8 for 29-bit).")
            continue

        if prev_global_ts is not None and ts_dec < prev_global_ts:
            errors.append(f"Line {lineno}: non-monotonic capture timestamp.")
        prev_global_ts = ts_dec

        # Strictly validate CAN-FD (##<flags 0..7><ISO 11898-1 valid DLC bytes>) and RTR (#R[0-8]) syntax
        valid_fd_dlcs = {0, 1, 2, 3, 4, 5, 6, 7, 8, 12, 16, 20, 24, 32, 48, 64}
        if sep == "##":
            payload_hex_len = len(body_part) - 1
            if (
                len(body_part) < 1
                or not re.fullmatch(r"[0-7][0-9A-Fa-f]*", body_part)
                or payload_hex_len % 2 != 0
                or (payload_hex_len // 2) not in valid_fd_dlcs
            ):
                errors.append(f"Line {lineno}: malformed CAN-FD frame body (invalid flag nibble or ISO 11898-1 DLC).")
                continue
            fd_or_rtr_frames += 1
            frames_parsed += 1
            if not is_extended and (0x200 <= can_id <= 0x2FF):
                errors.append(f"Line {lineno}: unexpected CAN-FD frame on classic telemetry ID 0x{can_id:03X}.")
            continue
        if body_part.upper().startswith("R"):
            if not re.fullmatch(r"[Rr][0-8]?", body_part):
                errors.append(f"Line {lineno}: malformed RTR frame body (expected R or R0..R8).")
                continue
            fd_or_rtr_frames += 1
            frames_parsed += 1
            if not is_extended and (0x200 <= can_id <= 0x2FF):
                errors.append(f"Line {lineno}: unexpected RTR frame on telemetry ID 0x{can_id:03X}.")
            continue

        if not re.fullmatch(r"[0-9A-Fa-f]*", body_part) or len(body_part) % 2 != 0 or len(body_part) > 16:
            errors.append(f"Line {lineno}: invalid classic CAN payload (DLC must be 0..8 hex bytes).")
            continue

        payload = bytes.fromhex(body_part)
        frames_parsed += 1

        # Configured telemetry stream range: standard 11-bit IDs 0x200..0x2FF
        is_telemetry_id = (not is_extended) and (0x200 <= can_id <= 0x2FF)
        if not is_telemetry_id:
            non_telemetry_frames += 1
            continue

        if len(payload) != 8:
            errors.append(f"Line {lineno}: telemetry ID 0x{can_id:03X} has wrong payload length {len(payload)} (expected 8 bytes).")
            continue

        stream_key = (iface, is_extended, can_id)
        if stream_key in stream_last_ts:
            gap_ms = float((ts_dec - stream_last_ts[stream_key]) * decimal.Decimal("1000"))
            max_observed_gap_ms = max(max_observed_gap_ms, gap_ms)
            if gap_ms > lim_gap + 1e-9:
                heartbeat_gaps += 1
                errors.append(f"Line {lineno}: stream ({iface}, 0x{can_id:03X}) heartbeat gap {gap_ms:.1f} ms exceeds {lim_gap:.1f} ms.")
        stream_last_ts[stream_key] = ts_dec
        stream_counts[stream_key] = stream_counts.get(stream_key, 0) + 1
        telemetry_frames += 1

        expected_crc = smbus_crc8(payload[:7])
        if payload[7] != expected_crc:
            crc_failures += 1
            errors.append(f"Line {lineno}: CRC-8 mismatch on 0x{can_id:03X} (got 0x{payload[7]:02X}, expected 0x{expected_crc:02X}).")
        temp_c = float(payload[2])
        curr_a = float(payload[3]) / 10.0
        if temp_c > lim_temp + 1e-9:
            temp_faults += 1
            errors.append(f"Line {lineno}: over-temperature {temp_c:.1f} C > {lim_temp:.1f} C.")
        if curr_a > lim_curr + 1e-9:
            current_faults += 1
            errors.append(f"Line {lineno}: over-current {curr_a:.1f} A > {lim_curr:.1f} A.")

    if telemetry_frames == 0:
        errors.append("NO_TELEMETRY_FRAMES: capture contains zero valid 8-byte standard telemetry frames (0x200..0x2FF).")
    else:
        for (iface, _ext, cid), cnt in sorted(stream_counts.items()):
            if cnt < min_stream_samples:
                errors.append(
                    f"INSUFFICIENT_TELEMETRY_SAMPLES: stream ({iface}, 0x{cid:03X}) has {cnt} frame(s); need >= {min_stream_samples} to establish heartbeat cadence."
                )

    return {
        "schema": "guma_devkit_can/1.0",
        "command": "can",
        "file": path.name,
        "passed": len(errors) == 0,
        "frames_parsed": frames_parsed,
        "telemetry_frames": telemetry_frames,
        "telemetry_streams": len(stream_counts),
        "non_telemetry_frames": non_telemetry_frames,
        "fd_or_rtr_frames": fd_or_rtr_frames,
        "crc_failures": crc_failures,
        "heartbeat_gaps": heartbeat_gaps,
        "temp_faults": temp_faults,
        "current_faults": current_faults,
        "max_observed_gap_ms": round(max_observed_gap_ms, 2),
        "errors": errors,
    }


# ---------------------------------------------------------------------------
# 7. guma brain-v1 — Single-Robot Skill Plan Safety Auditor
# ---------------------------------------------------------------------------

SKILL_CAPABILITY_TABLE: Dict[str, Dict[str, Any]] = {
    "inspect_battery": {"kind": "read_only", "params": {}},
    "read_pose": {"kind": "read_only", "params": {}},
    "query_map_zone": {"kind": "read_only", "params": {"zone_id": "str"}},
    "navigate_waypoint": {"kind": "motion", "params": {"x": "float", "y": "float", "speed_mps": "float"}},
    "wave_greeting": {"kind": "motion", "params": {"duration_s": "float"}},
    "safe_stop": {"kind": "safety", "params": {}},
}


def audit_skill_plan(
    path: Path,
    read_only: bool = True,
    root_dir: Optional[Path] = None,
) -> Dict[str, Any]:
    """Audit a v1.0 single-robot skill plan with strict schema & plan-level motion suppression."""
    ro_flag = require_strict_bool(read_only, "read_only")
    doc = load_json_object(path, root_dir=root_dir)
    errors: List[str] = []
    verdicts: List[Dict[str, Any]] = []

    hb = doc.get("heartbeat_age_ms")
    hb_ok = is_finite_number(hb) and 0.0 <= float(hb) <= 500.0
    if not hb_ok:
        errors.append("Invalid or stale heartbeat_age_ms (must be finite within 0..500 ms); E-stop latched.")

    try:
        estop = require_strict_bool(doc.get("estop"), "estop")
    except InputValidationError as exc:
        errors.append(exc.message)
        estop = True

    latched_estop = estop or (not hb_ok)

    steps = doc.get("steps")
    if not isinstance(steps, list) or not steps:
        errors.append("Field 'steps' must be a non-empty list of skill invocations.")
        steps = []

    for idx, step in enumerate(steps):
        if not isinstance(step, dict):
            errors.append(f"steps[{idx}] must be an object.")
            verdicts.append({"index": idx, "skill": None, "step_valid": False, "authorized": False, "reason": "STEP_NOT_OBJECT"})
            continue
        skill = step.get("skill").strip() if isinstance(step.get("skill"), str) else ""
        if skill not in SKILL_CAPABILITY_TABLE:
            errors.append(f"steps[{idx}]: unknown skill.")
            verdicts.append({"index": idx, "skill": skill or None, "step_valid": False, "authorized": False, "reason": "UNKNOWN_SKILL"})
            continue

        raw_params = step.get("params")
        if not isinstance(raw_params, dict):
            errors.append(f"steps[{idx}] ({skill}): 'params' must be a JSON object.")
            verdicts.append({"index": idx, "skill": skill, "step_valid": False, "authorized": False, "reason": "INVALID_PARAMS_TYPE"})
            continue

        meta = SKILL_CAPABILITY_TABLE[skill]
        kind = meta["kind"]
        expected_keys = set(meta["params"].keys())
        extra_keys = sorted(set(raw_params.keys()) - expected_keys)
        if extra_keys:
            errors.append(f"steps[{idx}] ({skill}): unexpected parameter keys {extra_keys}.")
            verdicts.append({"index": idx, "skill": skill, "step_valid": False, "authorized": False, "reason": "UNKNOWN_PARAM_KEY"})
            continue

        param_err: Optional[str] = None
        for pname, ptype in meta["params"].items():
            if pname not in raw_params:
                param_err = f"Missing required parameter '{pname}'"
                break
            val = raw_params[pname]
            if ptype == "float":
                if not is_finite_number(val):
                    param_err = f"Parameter '{pname}' must be a finite number"
                    break
                if pname == "speed_mps" and not (0.0 < float(val) <= 1.2):
                    param_err = "Parameter 'speed_mps' must be within (0, 1.2]"
                    break
                if pname == "duration_s" and not (0.0 < float(val) <= 15.0):
                    param_err = "Parameter 'duration_s' must be within (0, 15.0]"
                    break
            elif ptype == "str":
                if not isinstance(val, str) or not val.strip():
                    param_err = f"Parameter '{pname}' must be a non-empty string"
                    break

        if param_err:
            errors.append(f"steps[{idx}] ({skill}): {param_err}.")
            verdicts.append({"index": idx, "skill": skill, "step_valid": False, "authorized": False, "reason": param_err})
            continue

        if latched_estop and kind != "safety":
            errors.append(f"steps[{idx}] ({skill}): blocked because E-stop is latched.")
            verdicts.append({"index": idx, "skill": skill, "step_valid": True, "authorized": False, "kind": kind, "reason": "ESTOP_LATCHED"})
            continue

        if ro_flag and kind == "motion":
            errors.append(f"steps[{idx}] ({skill}): motion skill blocked in read_only mode.")
            verdicts.append({"index": idx, "skill": skill, "step_valid": True, "authorized": False, "kind": kind, "reason": "READ_ONLY_BLOCKED"})
            continue

        verdicts.append({"index": idx, "skill": skill, "step_valid": True, "authorized": True, "kind": kind})

    # Plan-level fail-closed authorization (M5): if ANY check fails, suppress authorization on all motion steps
    plan_authorized = len(errors) == 0
    if not plan_authorized:
        for v in verdicts:
            if v.get("kind") == "motion" and v.get("authorized"):
                v["authorized"] = False
                v["reason"] = "PLAN_LEVEL_FAILURE_SUPPRESSED_MOTION"

    return {
        "schema": "guma_devkit_brain_v1/1.0",
        "command": "brain-v1",
        "file": path.name,
        "read_only": ro_flag,
        "estop_latched": latched_estop,
        "passed": plan_authorized,
        "plan_authorized": plan_authorized,
        "steps_audited": len(verdicts),
        "verdicts": verdicts,
        "errors": errors,
    }


# ---------------------------------------------------------------------------
# 8. guma mission — Industrial Quadruped Inspection Mission Pre-Flight Validator
# ---------------------------------------------------------------------------

# Synthetic OEM-conservative offline QA planning profiles (verify hazardous-zone Ex
# certifications, site permits, and physical robot specs before field deployment).
QUADRUPED_MISSION_PROFILES = MappingProxyType({
    "b2": MappingProxyType({
        "max_speed_mps": Fraction("1.5"),
        "max_slope_deg": Fraction("35"),
        "max_payload_kg": Fraction("40"),
        "min_battery_reserve_pct": Fraction("20"),
        "ex_zone1": False,
        "fire_heavy": True,
    }),
    "b2_ex": MappingProxyType({
        "max_speed_mps": Fraction("1.0"),
        "max_slope_deg": Fraction("30"),
        "max_payload_kg": Fraction("25"),
        "min_battery_reserve_pct": Fraction("25"),
        "ex_zone1": True,
        "fire_heavy": True,
    }),
    "as2_w": MappingProxyType({
        "max_speed_mps": Fraction("1.5"),
        "max_slope_deg": Fraction("30"),
        "max_payload_kg": Fraction("15"),
        "min_battery_reserve_pct": Fraction("20"),
        "ex_zone1": False,
        "fire_heavy": False,
    }),
    "go2_w": MappingProxyType({
        "max_speed_mps": Fraction("1.2"),
        "max_slope_deg": Fraction("25"),
        "max_payload_kg": Fraction("3"),
        "min_battery_reserve_pct": Fraction("20"),
        "ex_zone1": False,
        "fire_heavy": False,
    }),
})

VALID_MISSION_ENVIRONMENTS = frozenset({"general", "substation", "oilfield_zone1", "fire_emergency"})
MAX_MISSION_WAYPOINTS = 500
MAX_MISSION_ID_LEN = 128
LOOP_CLOSURE_MAX_M_SQ = Fraction(1, 400)  # Exact (0.05 m)^2 = 0.0025 m^2 rational bound


def validate_quadruped_mission(
    path: Path,
    require_closed_loop: bool = True,
    root_dir: Optional[Path] = None,
) -> Dict[str, Any]:
    """Validate an industrial quadruped inspection mission using exact Decimal->Fraction geometry."""
    closed_req = require_strict_bool(require_closed_loop, "require_closed_loop")
    doc = load_json_object(path, root_dir=root_dir, parse_exact_decimals=True)
    max_coord_frac = Fraction(int(MAX_COORD_ABS))
    errors: List[str] = []
    errors_truncated = False

    def _add_err(msg: str) -> None:
        nonlocal errors_truncated
        if len(errors) < MAX_REPORTED_ERRORS:
            errors.append(msg)
        elif not errors_truncated:
            errors[-1] = f"Diagnostic error limit ({MAX_REPORTED_ERRORS}) reached; remaining errors truncated."
            errors_truncated = True

    robot = doc.get("robot_profile").strip().lower() if isinstance(doc.get("robot_profile"), str) else ""
    profile = QUADRUPED_MISSION_PROFILES.get(robot)
    if profile is None:
        _add_err(f"Unsupported robot_profile; expected one of {sorted(QUADRUPED_MISSION_PROFILES)}.")

    env_cls = doc.get("environment_class").strip().lower() if isinstance(doc.get("environment_class"), str) else ""
    if env_cls not in VALID_MISSION_ENVIRONMENTS:
        _add_err(f"Unsupported environment_class; expected one of {sorted(VALID_MISSION_ENVIRONMENTS)}.")

    if profile is not None and env_cls in VALID_MISSION_ENVIRONMENTS:
        if env_cls == "oilfield_zone1" and not profile["ex_zone1"]:
            _add_err(f"Environment 'oilfield_zone1' requires an Ex-certified profile (b2_ex); got '{robot}'.")
        if env_cls == "fire_emergency" and not profile["fire_heavy"]:
            _add_err(f"Environment 'fire_emergency' requires heavy-duty B2/B2-Ex profile; got '{robot}'.")

    payload = doc.get("payload_kg")
    if not is_finite_number(payload) or Fraction(payload) < 0:
        _add_err("Field 'payload_kg' must be a finite non-negative number.")
    elif profile is not None and Fraction(payload) > profile["max_payload_kg"]:
        _add_err(f"payload_kg={float(payload):.2f} exceeds conservative limit {float(profile['max_payload_kg']):.2f} kg for '{robot}'.")

    speed = doc.get("planned_speed_mps")
    if not is_finite_number(speed) or Fraction(speed) <= 0:
        _add_err("Field 'planned_speed_mps' must be a finite positive number.")
    elif profile is not None and Fraction(speed) > profile["max_speed_mps"]:
        _add_err(f"planned_speed_mps={float(speed):.2f} exceeds conservative limit {float(profile['max_speed_mps']):.2f} m/s for '{robot}'.")

    slope = doc.get("max_slope_deg")
    if not is_finite_number(slope) or Fraction(slope) < 0 or Fraction(slope) > Fraction(90):
        _add_err("Field 'max_slope_deg' must be a finite number in [0, 90].")
    elif profile is not None and Fraction(slope) > profile["max_slope_deg"]:
        _add_err(f"max_slope_deg={float(slope):.1f} exceeds conservative limit {float(profile['max_slope_deg']):.1f} deg for '{robot}'.")

    reserve = doc.get("battery_reserve_pct")
    if not is_finite_number(reserve) or not (Fraction(0) <= Fraction(reserve) <= Fraction(100)):
        _add_err("Field 'battery_reserve_pct' must be a finite percentage in [0, 100].")
    elif profile is not None and Fraction(reserve) < profile["min_battery_reserve_pct"]:
        _add_err(
            f"battery_reserve_pct={float(reserve):.1f}% is below minimum reserve {float(profile['min_battery_reserve_pct']):.1f}% for '{robot}'."
        )

    try:
        estop_tested = require_strict_bool(doc.get("estop_tested"), "estop_tested")
        if not estop_tested:
            _add_err("Pre-flight requirement 'estop_tested' must be true before mission execution.")
    except InputValidationError as exc:
        _add_err(exc.message)
        estop_tested = False

    wps_raw = doc.get("waypoints")
    if not isinstance(wps_raw, list):
        _add_err("Field 'waypoints' must be a list of waypoint objects.")
        wps_raw = []
    if len(wps_raw) > MAX_MISSION_WAYPOINTS:
        raise InputValidationError(
            "BUDGET_EXCEEDED",
            f"Mission waypoint count ({len(wps_raw)}) exceeds cap ({MAX_MISSION_WAYPOINTS}).",
        )
    min_wps = 3 if closed_req else 2
    if len(wps_raw) < min_wps:
        _add_err(f"Mission requires at least {min_wps} waypoints (got {len(wps_raw)}).")

    wp_by_idx: Dict[int, Tuple[str, Tuple[Fraction, Fraction]]] = {}
    seen_ids: Dict[str, int] = {}
    first_wp_id: Optional[str] = None
    for idx, wp in enumerate(wps_raw):
        if not isinstance(wp, dict):
            _add_err(f"waypoints[{idx}] must be a JSON object.")
            continue
        raw_wid_val = wp.get("id")
        if not isinstance(raw_wid_val, str):
            _add_err(f"waypoints[{idx}] missing string 'id'.")
            continue
        if len(raw_wid_val) > MAX_MISSION_ID_LEN:
            _add_err(f"waypoints[{idx}] 'id' exceeds {MAX_MISSION_ID_LEN}-character limit.")
            continue
        wid = raw_wid_val.strip()
        if not wid:
            _add_err(f"waypoints[{idx}] 'id' must not be blank.")
            continue

        wx, wy = wp.get("x"), wp.get("y")
        if not (is_finite_number(wx) and is_finite_number(wy)):
            _add_err(f"Waypoint '{wid}' has non-finite coordinates.")
            continue
        fx, fy = Fraction(wx), Fraction(wy)
        if abs(fx) > max_coord_frac or abs(fy) > max_coord_frac:
            _add_err(f"Waypoint '{wid}' coordinates exceed +/-{int(MAX_COORD_ABS)} m bound.")
            continue

        if idx == 0:
            first_wp_id = wid
        is_closed_return_id = False
        if (idx == len(wps_raw) - 1) and len(wps_raw) >= 3 and (wid == first_wp_id) and (0 in wp_by_idx):
            p0 = wp_by_idx[0][1]
            dx_r, dy_r = fx - p0[0], fy - p0[1]
            is_closed_return_id = (dx_r * dx_r + dy_r * dy_r) <= LOOP_CLOSURE_MAX_M_SQ
        if wid in seen_ids and not is_closed_return_id:
            _add_err(f"Duplicate waypoint id '{wid}' at index {idx}.")
            continue
        seen_ids[wid] = idx
        wp_by_idx[idx] = (wid, (fx, fy))

    # Reject zero-length consecutive legs
    valid_legs: List[Tuple[str, str, Tuple[Fraction, Fraction], Tuple[Fraction, Fraction]]] = []
    for idx in range(len(wps_raw) - 1):
        if idx in wp_by_idx and (idx + 1) in wp_by_idx:
            id1, p1 = wp_by_idx[idx]
            id2, p2 = wp_by_idx[idx + 1]
            if p1 == p2:
                _add_err(f"Zero-length leg between waypoints[{idx}] ('{id1}') and waypoints[{idx + 1}] ('{id2}').")
                continue
            valid_legs.append((id1, id2, p1, p2))

    # Exact rational closed dock-to-dock loop verification
    closed_loop_ok = False
    loop_closure_error_m: Optional[float] = None
    if len(wps_raw) >= 3 and len(wp_by_idx) == len(wps_raw):
        _, p_start = wp_by_idx[0]
        _, p_end = wp_by_idx[len(wps_raw) - 1]
        dx = p_end[0] - p_start[0]
        dy = p_end[1] - p_start[1]
        dist_sq = dx * dx + dy * dy
        closed_loop_ok = dist_sq <= LOOP_CLOSURE_MAX_M_SQ
        loop_closure_error_m = round(safe_vector_norm([float(dx), float(dy)], "loop_closure"), 4)
        if closed_req and not closed_loop_ok:
            _add_err(
                f"Mission loop is not closed within 0.05 m (dock return offset={loop_closure_error_m:.4f} m; pass --allow-open-loop for one-way checks)."
            )
    elif closed_req and len(wps_raw) >= 3:
        _add_err("Cannot verify dock-to-dock loop closure because one or more waypoints are invalid.")

    # Optional hazard keep-out polygons (strict container check + exact Fraction math + budget accounting)
    hazards_raw: List[Any] = []
    if "hazard_polygons" in doc:
        if not isinstance(doc["hazard_polygons"], list):
            _add_err("Field 'hazard_polygons' must be a list of polygon objects.")
        else:
            hazards_raw = doc["hazard_polygons"]

    if len(hazards_raw) > MAX_MAP_FENCES:
        raise InputValidationError("BUDGET_EXCEEDED", f"Hazard polygon count ({len(hazards_raw)}) exceeds cap ({MAX_MAP_FENCES}).")

    hazard_violations: List[Dict[str, str]] = []
    parsed_polys: List[Tuple[str, List[Tuple[Fraction, Fraction]]]] = []
    total_vertices = 0

    for h_idx, hz in enumerate(hazards_raw):
        if not isinstance(hz, dict):
            _add_err(f"hazard_polygons[{h_idx}] must be an object.")
            continue
        if "id" not in hz:
            hid = f"hazard_{h_idx}"
        else:
            raw_hid_val = hz["id"]
            if not isinstance(raw_hid_val, str):
                _add_err(f"hazard_polygons[{h_idx}] 'id' must be a non-empty string when present.")
                hid = f"hazard_{h_idx}"
            elif len(raw_hid_val) > MAX_MISSION_ID_LEN:
                _add_err(f"hazard_polygons[{h_idx}] 'id' exceeds {MAX_MISSION_ID_LEN}-character limit.")
                hid = f"hazard_{h_idx}"
            elif not raw_hid_val.strip():
                _add_err(f"hazard_polygons[{h_idx}] 'id' must not be blank when present.")
                hid = f"hazard_{h_idx}"
            else:
                hid = raw_hid_val.strip()

        pts_raw = hz.get("vertices")
        if not isinstance(pts_raw, list) or len(pts_raw) < 3:
            _add_err(f"Hazard polygon '{hid}' must have >= 3 vertices.")
            continue
        if len(pts_raw) > MAX_SINGLE_POLYGON_VERTICES:
            raise InputValidationError(
                "BUDGET_EXCEEDED",
                f"Hazard polygon '{hid}' has {len(pts_raw)} vertices, exceeding per-polygon cap ({MAX_SINGLE_POLYGON_VERTICES}).",
            )
        total_vertices += len(pts_raw)
        if total_vertices > MAX_MAP_VERTICES_TOTAL:
            raise InputValidationError("BUDGET_EXCEEDED", f"Total hazard vertices exceed cap ({MAX_MAP_VERTICES_TOTAL}).")

        poly: List[Tuple[Fraction, Fraction]] = []
        poly_ok = True
        for p_idx, pt in enumerate(pts_raw):
            if not isinstance(pt, (list, tuple)) or len(pt) != 2 or not (is_finite_number(pt[0]) and is_finite_number(pt[1])):
                _add_err(f"Hazard polygon '{hid}' vertex[{p_idx}] must be [x, y] finite coordinates.")
                poly_ok = False
                break
            px, py = Fraction(pt[0]), Fraction(pt[1])
            if abs(px) > max_coord_frac or abs(py) > max_coord_frac:
                _add_err(f"Hazard polygon '{hid}' vertex[{p_idx}] exceeds +/-{int(MAX_COORD_ABS)} m bound.")
                poly_ok = False
                break
            poly.append((px, py))
        if poly_ok:
            parsed_polys.append((hid, poly))

    # Compute and enforce total worst-case geometry budget BEFORE executing any ring or crossing math
    n_wps = len(wp_by_idx)
    n_legs = len(valid_legs)
    total_worst_ops = 0
    for _, poly in parsed_polys:
        n_v = len(poly)
        total_worst_ops += ((n_v * max(n_v - 3, 0)) // 2 + n_v) + (2 * n_v * n_wps) + (3 * n_v * n_legs)
    if total_worst_ops > MAX_GEOM_OPS:
        raise InputValidationError(
            "BUDGET_EXCEEDED",
            f"Worst-case mission geometry cost ({total_worst_ops} ops) exceeds cap ({MAX_GEOM_OPS}).",
        )

    for hid, poly in parsed_polys:
        n_v = len(poly)
        ring_err = validate_simple_polygon_2d(poly)
        if ring_err:
            _add_err(f"Hazard polygon '{hid}' invalid ring: {ring_err}.")
            continue

        # Check every individual valid waypoint so isolated points cannot bypass hazard zones
        for w_idx in sorted(wp_by_idx):
            wid, wpt = wp_by_idx[w_idx]
            if point_in_or_on_polygon_2d(wpt, poly):
                if len(hazard_violations) < MAX_REPORTED_ERRORS:
                    hazard_violations.append({"leg": wid, "hazard": hid, "reason": "waypoint_in_or_on_hazard"})
                _add_err(f"Waypoint '{wid}' lies inside or on hazard polygon '{hid}'.")

        # Check every valid waypoint-to-waypoint leg
        for id1, id2, a1, a2 in valid_legs:
            mid = ((a1[0] + a2[0]) / 2, (a1[1] + a2[1]) / 2)
            violated_reason: Optional[str] = None
            if point_in_or_on_polygon_2d(mid, poly):
                violated_reason = "leg_midpoint_in_or_on_hazard"
            else:
                for i in range(n_v):
                    if segments_intersect_2d(a1, a2, poly[i], poly[(i + 1) % n_v]):
                        violated_reason = "leg_intersects_hazard_boundary"
                        break
            if violated_reason:
                if len(hazard_violations) < MAX_REPORTED_ERRORS:
                    hazard_violations.append({"leg": f"{id1}->{id2}", "hazard": hid, "reason": violated_reason})
                _add_err(f"Mission leg '{id1}->{id2}' violates hazard polygon '{hid}' ({violated_reason}).")

    return {
        "schema": "guma_devkit_mission/1.0",
        "command": "mission",
        "threshold_basis": "synthetic_qa_defaults (verify hazardous-zone Ex certifications, site permits, and physical robot specs before deployment)",
        "file": path.name,
        "robot_profile": robot or None,
        "environment_class": env_cls or None,
        "require_closed_loop": closed_req,
        "closed_loop_ok": closed_loop_ok,
        "loop_closure_error_m": loop_closure_error_m,
        "estop_tested": estop_tested,
        "waypoint_count": len(wp_by_idx),
        "hazard_polygon_count": len(hazards_raw),
        "hazard_violations": hazard_violations,
        "passed": len(errors) == 0,
        "errors": errors,
    }


# ---------------------------------------------------------------------------
# 9. guma sim2real — Offline Sim2Real Pre-Flight Validator (G1 / H2-X / Go2 / B2)
# ---------------------------------------------------------------------------

_S2R_G1_29DOF_JOINTS = (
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
_S2R_H2X_31DOF_JOINTS = _S2R_G1_29DOF_JOINTS + ("head_yaw_joint", "head_pitch_joint")
_S2R_QUAD_12DOF_JOINTS = (
    "FR_hip_joint", "FR_thigh_joint", "FR_calf_joint",
    "FL_hip_joint", "FL_thigh_joint", "FL_calf_joint",
    "RR_hip_joint", "RR_thigh_joint", "RR_calf_joint",
    "RL_hip_joint", "RL_thigh_joint", "RL_calf_joint",
)

SIM2REAL_PREFLIGHT_PROFILES = MappingProxyType({
    "g1_29dof": MappingProxyType({
        "dof": 29,
        "joints": _S2R_G1_29DOF_JOINTS,
        "gantry_required": True,
        "max_kp": Fraction("300"),
        "max_kd": Fraction("15"),
        "min_damping_estop_kd": Fraction("2"),
        "max_torque_nm": Fraction("120"),
        "min_policy_hz": 20,
        "max_policy_hz": 200,
        "supported_low_level_hz": (200, 500, 1000),
        "sdk2_quat_order": "wxyz",
    }),
    "h2_x_31dof": MappingProxyType({
        "dof": 31,
        "joints": _S2R_H2X_31DOF_JOINTS,
        "gantry_required": True,
        "max_kp": Fraction("400"),
        "max_kd": Fraction("20"),
        "min_damping_estop_kd": Fraction("3"),
        "max_torque_nm": Fraction("180"),
        "min_policy_hz": 20,
        "max_policy_hz": 200,
        "supported_low_level_hz": (200, 500, 1000),
        "sdk2_quat_order": "wxyz",
    }),
    "go2_12dof": MappingProxyType({
        "dof": 12,
        "joints": _S2R_QUAD_12DOF_JOINTS,
        "gantry_required": False,
        "max_kp": Fraction("80"),
        "max_kd": Fraction("5"),
        "min_damping_estop_kd": Fraction("1"),
        "max_torque_nm": Fraction("45"),
        "min_policy_hz": 25,
        "max_policy_hz": 200,
        "supported_low_level_hz": (200, 500),
        "sdk2_quat_order": "wxyz",
    }),
    "b2_12dof": MappingProxyType({
        "dof": 12,
        "joints": _S2R_QUAD_12DOF_JOINTS,
        "gantry_required": False,
        "max_kp": Fraction("300"),
        "max_kd": Fraction("15"),
        "min_damping_estop_kd": Fraction("2"),
        "max_torque_nm": Fraction("200"),
        "min_policy_hz": 25,
        "max_policy_hz": 200,
        "supported_low_level_hz": (200, 500),
        "sdk2_quat_order": "wxyz",
    }),
})

VALID_SIM2REAL_QUAT_ORDERS = frozenset({"wxyz", "xyzw"})
MAX_SIM2REAL_JOINTS = 64


def _parse_exact_safety_scale(value: Any) -> Fraction:
    """Parse exact rational safety_scale strictly within (0, 1.0] (zero IEEE-754 float drift)."""
    if isinstance(value, bool):
        raise InputValidationError("INVALID_LIMIT", "Threshold 'safety_scale' must be a finite non-Boolean number.")
    if isinstance(value, str):
        s = value.strip()
        if not s or len(s) > 64:
            raise InputValidationError("INVALID_LIMIT", "Threshold 'safety_scale' must be a valid decimal in (0, 1.0].")
        try:
            d = decimal.Decimal(s)
        except decimal.InvalidOperation as exc:
            raise InputValidationError("INVALID_LIMIT", "Threshold 'safety_scale' must be a finite number in (0, 1.0].") from exc
        if not d.is_finite() or abs(d.adjusted()) > 300:
            raise InputValidationError("INVALID_LIMIT", "Threshold 'safety_scale' must be a finite number in (0, 1.0].")
        frac = Fraction(d)
    elif isinstance(value, Fraction):
        frac = value
    elif isinstance(value, decimal.Decimal):
        if not value.is_finite() or abs(value.adjusted()) > 300:
            raise InputValidationError("INVALID_LIMIT", "Threshold 'safety_scale' must be a finite number in (0, 1.0].")
        frac = Fraction(value)
    elif isinstance(value, int):
        if abs(value) > 10 ** 300:
            raise InputValidationError("INVALID_LIMIT", "Threshold 'safety_scale' must be within (0, 1.0].")
        frac = Fraction(value)
    elif isinstance(value, float):
        if not math.isfinite(value):
            raise InputValidationError("INVALID_LIMIT", "Threshold 'safety_scale' must be a finite non-Boolean number.")
        frac = Fraction(decimal.Decimal(str(value)))
    else:
        raise InputValidationError("INVALID_LIMIT", "Threshold 'safety_scale' must be a finite non-Boolean number.")
    if frac <= 0 or frac > 1:
        raise InputValidationError("INVALID_LIMIT", "Threshold 'safety_scale' must be within (0, 1.0].")
    return frac


def validate_sim2real_preflight(
    path: Path,
    safety_scale: Any = "0.90",
    root_dir: Optional[Path] = None,
) -> Dict[str, Any]:
    """Validate an offline Unitree Sim2Real pre-flight bundle (DoF, PD gains, decimation, quat, physical checklist)."""
    scale = _parse_exact_safety_scale(safety_scale)
    doc = load_json_object(path, root_dir=root_dir, parse_exact_decimals=True)
    errors: List[str] = []
    errors_truncated = False

    def _add_err(msg: str) -> None:
        nonlocal errors_truncated
        if len(errors) < MAX_REPORTED_ERRORS:
            errors.append(msg)
        elif not errors_truncated:
            errors[-1] = f"Diagnostic error limit ({MAX_REPORTED_ERRORS}) reached; remaining errors truncated."
            errors_truncated = True

    def _req_id(raw: Any, label: str) -> Optional[str]:
        if not isinstance(raw, str):
            _add_err(f"{label} must be a non-empty string.")
            return None
        if len(raw) > MAX_MISSION_ID_LEN:
            _add_err(f"{label} exceeds {MAX_MISSION_ID_LEN}-character limit.")
            return None
        v = raw.strip()
        if not v:
            _add_err(f"{label} must not be blank.")
            return None
        return v

    def _req_joint_name(raw: Any, label: str) -> Optional[str]:
        if not isinstance(raw, str):
            _add_err(f"{label} must be a non-empty string.")
            return None
        if len(raw) > MAX_MISSION_ID_LEN:
            _add_err(f"{label} exceeds {MAX_MISSION_ID_LEN}-character limit.")
            return None
        if not raw or raw != raw.strip():
            _add_err(f"{label} must be an exact joint name without leading/trailing whitespace.")
            return None
        return raw
    # Enforce upfront joint/gain array length caps BEFORE profile resolution
    for fname in ("sim_joint_order", "sdk2_joint_order", "sim_to_sdk2_map", "kp", "kd", "torque_limits_nm"):
        arr = doc.get(fname)
        if isinstance(arr, list) and len(arr) > MAX_SIM2REAL_JOINTS:
            raise InputValidationError("BUDGET_EXCEEDED", f"Field '{fname}' exceeds {MAX_SIM2REAL_JOINTS}-joint cap.")

    bundle_id = _req_id(doc.get("bundle_id"), "Field 'bundle_id'")
    prof_raw = _req_id(doc.get("robot_profile"), "Field 'robot_profile'")
    prof_key = prof_raw.lower() if prof_raw else None
    spec = SIM2REAL_PREFLIGHT_PROFILES.get(prof_key) if prof_key else None
    if prof_key is not None and spec is None:
        _add_err(f"Unsupported robot_profile; expected one of {sorted(SIM2REAL_PREFLIGHT_PROFILES)}.")

    # Control loop frequency & exact integer decimation
    policy_hz = doc.get("policy_hz")
    low_hz = doc.get("low_level_hz")
    pol_ok = (not isinstance(policy_hz, bool)) and isinstance(policy_hz, int) and policy_hz > 0
    low_ok = (not isinstance(low_hz, bool)) and isinstance(low_hz, int) and low_hz > 0
    if not pol_ok:
        _add_err("Field 'policy_hz' must be a positive integer (Hz).")
    if not low_ok:
        _add_err("Field 'low_level_hz' must be a positive integer (Hz).")

    decimation: Optional[int] = None
    canonical_order_match = False
    reordered_joint_count: Optional[int] = None
    if spec is not None:
        dof = int(spec["dof"])
        canonical_joints = list(spec["joints"])
        doc_dof = doc.get("dof")
        if isinstance(doc_dof, bool) or not isinstance(doc_dof, int) or doc_dof != dof:
            _add_err(f"Field 'dof' must equal {dof} for profile '{prof_key}'.")

        # Validate exact joint-order bijection (sim_joint_order <-> canonical sdk2_joint_order)
        sim_j_raw = doc.get("sim_joint_order")
        sdk2_j_raw = doc.get("sdk2_joint_order")
        sim_names: List[str] = []
        sdk2_names: List[str] = []
        if not isinstance(sim_j_raw, list) or len(sim_j_raw) != dof:
            _add_err(f"Field 'sim_joint_order' must be a list of {dof} joint names.")
        else:
            sim_seen: set[str] = set()
            for idx, j in enumerate(sim_j_raw):
                nm = _req_joint_name(j, f"sim_joint_order[{idx}]")
                if nm is None:
                    continue
                if nm in sim_seen:
                    _add_err(f"Duplicate joint in sim_joint_order[{idx}]: '{nm}'.")
                    continue
                sim_seen.add(nm)
                sim_names.append(nm)

        if not isinstance(sdk2_j_raw, list) or len(sdk2_j_raw) != dof:
            _add_err(f"Field 'sdk2_joint_order' must be a list of {dof} joint names.")
        else:
            sdk2_seen: set[str] = set()
            for idx, j in enumerate(sdk2_j_raw):
                nm = _req_joint_name(j, f"sdk2_joint_order[{idx}]")
                if nm is None:
                    continue
                if nm in sdk2_seen:
                    _add_err(f"Duplicate joint in sdk2_joint_order[{idx}]: '{nm}'.")
                    continue
                sdk2_seen.add(nm)
                sdk2_names.append(nm)

        derived_map: Optional[List[int]] = None
        if len(sdk2_names) == dof:
            if sdk2_names != canonical_joints:
                _add_err("sdk2_joint_order does not match canonical unitree_sdk2 joint sequence for profile.")
            else:
                canonical_order_match = True
        if len(sim_names) == dof and len(sdk2_names) == dof:
            missing_j = sorted(set(canonical_joints) - set(sim_names))
            extra_j = sorted(set(sim_names) - set(canonical_joints))
            if missing_j:
                _add_err(f"sim_joint_order missing {len(missing_j)} profile joint(s) (first: '{missing_j[0]}').")
            if extra_j:
                _add_err(f"sim_joint_order contains {len(extra_j)} unknown joint(s) (first: '{extra_j[0]}').")
            if not missing_j and not extra_j and canonical_order_match:
                sdk2_idx_map = {nm: i for i, nm in enumerate(sdk2_names)}
                derived_map = [sdk2_idx_map[nm] for nm in sim_names]
                reordered_joint_count = sum(1 for i, dst in enumerate(derived_map) if i != dst)

        if "sim_to_sdk2_map" in doc:
            raw_map = doc["sim_to_sdk2_map"]
            if not isinstance(raw_map, list) or len(raw_map) != dof:
                _add_err(f"Field 'sim_to_sdk2_map' must be a list of {dof} integer indices.")
            else:
                parsed_map: List[int] = []
                map_ok = True
                for idx, val in enumerate(raw_map):
                    if isinstance(val, bool) or not isinstance(val, int) or not (0 <= val < dof):
                        _add_err(f"sim_to_sdk2_map[{idx}] must be an integer in [0, {dof - 1}].")
                        map_ok = False
                        break
                    parsed_map.append(val)
                if map_ok:
                    if len(set(parsed_map)) != dof:
                        _add_err("sim_to_sdk2_map is not a 1-to-1 permutation (duplicate indices).")
                    elif derived_map is not None and parsed_map != derived_map:
                        _add_err("Explicit sim_to_sdk2_map disagrees with sim_joint_order -> sdk2_joint_order bijection.")

        if pol_ok and not (spec["min_policy_hz"] <= policy_hz <= spec["max_policy_hz"]):
            _add_err(f"policy_hz={policy_hz} outside supported range [{spec['min_policy_hz']}, {spec['max_policy_hz']}] Hz.")
        if low_ok and low_hz not in spec["supported_low_level_hz"]:
            _add_err(f"low_level_hz={low_hz} not in supported set {list(spec['supported_low_level_hz'])} Hz.")
        if pol_ok and low_ok:
            if low_hz < policy_hz or (low_hz % policy_hz) != 0:
                _add_err(
                    f"Non-integer control decimation: low_level_hz ({low_hz}) must be an exact multiple of policy_hz ({policy_hz})."
                )
            else:
                decimation = low_hz // policy_hz

        kp_cap = spec["max_kp"] * scale
        kd_cap = spec["max_kd"] * scale
        trq_cap = spec["max_torque_nm"] * scale

        kp_raw = doc.get("kp")
        kd_raw = doc.get("kd")
        trq_raw = doc.get("torque_limits_nm")

        kp_vals: Optional[List[Fraction]] = None
        if not isinstance(kp_raw, list) or len(kp_raw) != dof:
            _add_err(f"Field 'kp' must be a list of {dof} finite numbers.")
        else:
            kp_vals = []
            for idx, v in enumerate(kp_raw):
                if not is_finite_number(v) or Fraction(v) < 0:
                    _add_err(f"kp[{idx}] must be a finite non-negative number.")
                    kp_vals = None
                    break
                fv = Fraction(v)
                if fv > kp_cap:
                    _add_err(f"kp[{idx}] ({v}) exceeds exact scaled cap ({kp_cap}).")
                kp_vals.append(fv)

        kd_vals: Optional[List[Fraction]] = None
        if not isinstance(kd_raw, list) or len(kd_raw) != dof:
            _add_err(f"Field 'kd' must be a list of {dof} finite numbers.")
        else:
            kd_vals = []
            for idx, v in enumerate(kd_raw):
                if not is_finite_number(v) or Fraction(v) < 0:
                    _add_err(f"kd[{idx}] must be a finite non-negative number.")
                    kd_vals = None
                    break
                fv = Fraction(v)
                if fv > kd_cap:
                    _add_err(f"kd[{idx}] ({v}) exceeds exact scaled cap ({kd_cap}).")
                kd_vals.append(fv)

        if kp_vals is not None and kd_vals is not None:
            for idx in range(dof):
                if kp_vals[idx] > 0 and kd_vals[idx] == 0:
                    _add_err(f"Joint {idx} has kp > 0 with zero damping kd == 0 (undamped oscillation risk).")

        if not isinstance(trq_raw, list) or len(trq_raw) != dof:
            _add_err(f"Field 'torque_limits_nm' must be a list of {dof} finite numbers.")
        else:
            for idx, v in enumerate(trq_raw):
                if not is_finite_number(v) or Fraction(v) <= 0:
                    _add_err(f"torque_limits_nm[{idx}] must be a finite positive number.")
                elif Fraction(v) > trq_cap:
                    _add_err(f"torque_limits_nm[{idx}] ({v}) exceeds exact scaled cap ({trq_cap}) Nm.")

        estop_kd = doc.get("damping_estop_kd")
        if not is_finite_number(estop_kd):
            _add_err("Field 'damping_estop_kd' must be a finite number.")
        else:
            ekd = Fraction(estop_kd)
            if ekd < spec["min_damping_estop_kd"] or ekd > kd_cap:
                _add_err(
                    f"damping_estop_kd ({estop_kd}) must be within [{spec['min_damping_estop_kd']}, {kd_cap}]."
                )

        exp_obs = doc.get("expected_obs_dim")
        if isinstance(exp_obs, bool) or not isinstance(exp_obs, int) or not (1 <= exp_obs <= 1_000_000):
            _add_err("Field 'expected_obs_dim' must be a positive integer.")

        exp_act = doc.get("expected_action_dim")
        if isinstance(exp_act, bool) or not isinstance(exp_act, int) or exp_act != dof:
            _add_err(f"Field 'expected_action_dim' must equal profile DoF ({dof}).")

        sim_q = _req_id(doc.get("sim_quat_order"), "Field 'sim_quat_order'")
        sdk2_q = _req_id(doc.get("sdk2_quat_order"), "Field 'sdk2_quat_order'")
        sim_q_l = sim_q.lower() if sim_q else None
        sdk2_q_l = sdk2_q.lower() if sdk2_q else None
        if sim_q_l is not None and sim_q_l not in VALID_SIM2REAL_QUAT_ORDERS:
            _add_err(f"Unsupported sim_quat_order; expected one of {sorted(VALID_SIM2REAL_QUAT_ORDERS)}.")
        if sdk2_q_l is not None and sdk2_q_l not in VALID_SIM2REAL_QUAT_ORDERS:
            _add_err(f"Unsupported sdk2_quat_order; expected one of {sorted(VALID_SIM2REAL_QUAT_ORDERS)}.")
        elif sdk2_q_l is not None and sdk2_q_l != spec["sdk2_quat_order"]:
            _add_err(f"sdk2_quat_order='{sdk2_q_l}' disagrees with unitree_sdk2 convention '{spec['sdk2_quat_order']}'.")

        try:
            q_remap = require_strict_bool(doc.get("quat_remap_enabled"), "quat_remap_enabled")
        except InputValidationError as exc:
            _add_err(exc.message)
            q_remap = False

        if sim_q_l in VALID_SIM2REAL_QUAT_ORDERS and sdk2_q_l in VALID_SIM2REAL_QUAT_ORDERS:
            if sim_q_l != sdk2_q_l and not q_remap:
                _add_err(f"Quaternion mismatch (sim={sim_q_l}, sdk2={sdk2_q_l}) with quat_remap_enabled=false.")
            if sim_q_l == sdk2_q_l and q_remap:
                _add_err(f"quat_remap_enabled=true when sim and sdk2 both use '{sim_q_l}' (double-swap hazard).")

    # Mandatory physical safety checklist
    checklist = doc.get("physical_checklist")
    checklist_ok = False
    if not isinstance(checklist, dict):
        _add_err("Field 'physical_checklist' must be a JSON object.")
    else:
        mujoco_ok = False
        estop_ok = False
        gantry_ok = False
        try:
            mujoco_ok = require_strict_bool(checklist.get("mujoco_dry_run_passed"), "physical_checklist.mujoco_dry_run_passed")
            if not mujoco_ok:
                _add_err("physical_checklist.mujoco_dry_run_passed must be true before physical deployment.")
        except InputValidationError as exc:
            _add_err(exc.message)
        try:
            estop_ok = require_strict_bool(checklist.get("wired_estop_verified"), "physical_checklist.wired_estop_verified")
            if not estop_ok:
                _add_err("physical_checklist.wired_estop_verified must be true before physical deployment.")
        except InputValidationError as exc:
            _add_err(exc.message)
        try:
            gantry_ok = require_strict_bool(checklist.get("overhead_gantry_ready"), "physical_checklist.overhead_gantry_ready")
            if spec is not None and spec["gantry_required"] and not gantry_ok:
                _add_err("Bipedal humanoid profile requires physical_checklist.overhead_gantry_ready=true.")
        except InputValidationError as exc:
            _add_err(exc.message)
        checklist_ok = mujoco_ok and estop_ok and (gantry_ok or (spec is not None and not spec["gantry_required"]))

    return {
        "schema": "guma_devkit_sim2real/1.0",
        "command": "sim2real",
        "threshold_basis": "synthetic_qa_defaults (confirm against official Unitree SKU specs and unitree_mujoco before physical deployment)",
        "file": path.name,
        "bundle_id": bundle_id,
        "robot_profile": prof_key,
        "canonical_sdk2_order_match": canonical_order_match,
        "reordered_joint_count": reordered_joint_count,
        "policy_hz": policy_hz if pol_ok else None,
        "low_level_hz": low_hz if low_ok else None,
        "decimation": decimation,
        "safety_scale_exact": str(scale),
        "physical_checklist_passed": checklist_ok,
        "passed": len(errors) == 0,
        "errors": errors,
    }
