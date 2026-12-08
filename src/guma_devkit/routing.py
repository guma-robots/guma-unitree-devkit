"""2D point-path A* routing over single-plane Open 9-Layer Semantic Maps (L5 + L7).

Collision checks (point-in-polygon and segment intersection against L7 keep-out polygons)
use exact rational arithmetic (Decimal -> Fraction) and are re-verified on the exact
serialized JSON float64 waypoint coordinates before returning a route. Euclidean path
lengths and A* heuristics use IEEE-754 float64 (math.hypot) for ranking.
"""

from __future__ import annotations

import decimal
import heapq
import math
from fractions import Fraction
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple, Union

from guma_devkit.safety import (
    MAX_COORD_ABS,
    MAX_DECIMAL_EXPONENT,
    MAX_DECIMAL_TEXT_LEN,
    InputValidationError,
    is_finite_number,
    load_json_object,
    normalize_float,
    point_in_or_on_polygon_2d,
    segments_intersect_2d,
)
from guma_devkit.validators import _validate_semantic_map_doc

MAX_GRID_CELLS = 25_000
MAX_ASTAR_EXPANSIONS = 10_000
MAX_ROUTE_GEOM_OPS = 250_000
MIN_RESOLUTION_FRAC = Fraction(1, 20)  # 0.05 m
MAX_RESOLUTION_FRAC = Fraction(10, 1)  # 10.0 m
MAX_COORD_FRAC = Fraction(int(MAX_COORD_ABS), 1)

FracPoint = Tuple[Fraction, Fraction]
FenceSpec = Tuple[str, Tuple[FracPoint, ...], Fraction, Fraction, Fraction, Fraction]


def _parse_exact_fraction(raw: Union[str, int, float, decimal.Decimal, Fraction], field_name: str) -> Fraction:
    """Parse a finite decimal/rational value strictly without silent float drift or bool coercion."""
    if isinstance(raw, bool):
        raise InputValidationError("INVALID_LIMIT", f"Field '{field_name}' must be a finite non-Boolean number.")
    if isinstance(raw, Fraction):
        return raw
    if isinstance(raw, str):
        text = raw.strip()
        if not text or len(text) > MAX_DECIMAL_TEXT_LEN:
            raise InputValidationError("INVALID_LIMIT", f"Field '{field_name}' must be a 1..64 char numeric literal.")
        try:
            d = decimal.Decimal(text)
        except decimal.InvalidOperation as exc:
            raise InputValidationError("INVALID_LIMIT", f"Field '{field_name}' is not a valid decimal literal.") from exc
        if not d.is_finite() or abs(d.adjusted()) > MAX_DECIMAL_EXPONENT:
            raise InputValidationError("INVALID_LIMIT", f"Field '{field_name}' is outside finite safety bounds.")
        return Fraction(d)
    if not is_finite_number(raw):
        raise InputValidationError("INVALID_LIMIT", f"Field '{field_name}' must be a finite non-Boolean number.")
    if isinstance(raw, float):
        return Fraction(decimal.Decimal(repr(raw)))
    return Fraction(raw)


def _parse_resolution(raw: Union[str, int, float, decimal.Decimal, Fraction]) -> Fraction:
    res = _parse_exact_fraction(raw, "resolution")
    if res < MIN_RESOLUTION_FRAC or res > MAX_RESOLUTION_FRAC:
        raise InputValidationError(
            "INVALID_LIMIT",
            "Threshold 'resolution' must be within [0.05, 10.0] meters.",
        )
    return res


def _parse_xy_text(xy_text: str, field_name: str) -> FracPoint:
    parts = xy_text.split(",")
    if len(parts) != 2:
        raise InputValidationError("INVALID_ROUTE_ENDPOINT", f"Endpoint '{field_name}' must be 'x,y' or a valid L5 node ID.")
    fx = _parse_exact_fraction(parts[0], f"{field_name}.x")
    fy = _parse_exact_fraction(parts[1], f"{field_name}.y")
    if abs(fx) > MAX_COORD_FRAC or abs(fy) > MAX_COORD_FRAC:
        raise InputValidationError(
            "INVALID_ROUTE_ENDPOINT",
            f"Endpoint '{field_name}' exceeds +/-{int(MAX_COORD_ABS)} m coordinate bound.",
        )
    return (fx, fy)


def _resolve_endpoint(
    raw: Optional[str],
    field_name: str,
    *,
    mode: str,
    node_coords: Dict[str, FracPoint],
) -> Tuple[str, Union[str, FracPoint]]:
    """Resolve an endpoint into ('default', ''), ('node', node_id), or ('xy', (fx, fy)) unambiguously.

    Explicit prefixes `node:<id>` and `xy:<x>,<y>` override heuristics.
    Blank strings are rejected rather than silently defaulted.
    """
    if raw is None:
        return ("default", "")
    if not isinstance(raw, str) or not raw.strip():
        raise InputValidationError("INVALID_ROUTE_ENDPOINT", f"Endpoint '{field_name}' cannot be empty or whitespace.")
    spec = raw.strip()
    if spec.startswith("node:"):
        nid = spec[5:].strip()
        if not nid:
            raise InputValidationError("INVALID_ROUTE_ENDPOINT", f"Endpoint '{field_name}' has empty 'node:' identifier.")
        return ("node", nid)
    if spec.startswith("xy:"):
        return ("xy", _parse_xy_text(spec[3:], field_name))

    # Exact match to an existing L5 node ID always wins (even if the ID contains a comma)
    if spec in node_coords:
        return ("node", spec)
    if mode == "graph":
        if "," in spec:
            raise InputValidationError(
                "INVALID_ROUTE_ENDPOINT",
                "Graph routing mode requires L5 node IDs (or prefix 'node:<id>') rather than 'x,y' coordinates.",
            )
        return ("node", spec)
    if "," in spec:
        return ("xy", _parse_xy_text(spec, field_name))
    return ("node", spec)


def _frac_dist_float(a: FracPoint, b: FracPoint) -> float:
    dx = float(b[0] - a[0])
    dy = float(b[1] - a[1])
    dist = math.hypot(dx, dy)
    if not math.isfinite(dist):
        raise InputValidationError("NUMERIC_OVERFLOW", "Non-finite Euclidean distance during routing.")
    return normalize_float(dist)


def _build_fences(layers: Dict[str, Any]) -> Tuple[List[FenceSpec], List[FenceSpec]]:
    """Build exact-decimal L7 fences AND IEEE-754 binary64 L7 fences so certified routes are clear under both readers."""
    fences_exact: List[FenceSpec] = []
    fences_bin64: List[FenceSpec] = []
    l7 = layers.get("L7")
    if not isinstance(l7, dict):
        return fences_exact, fences_bin64
    raw_list = l7.get("keep_out_polygons")
    if not isinstance(raw_list, list):
        return fences_exact, fences_bin64
    for idx, fence in enumerate(raw_list):
        if not isinstance(fence, dict):
            continue
        fid = fence.get("id").strip() if isinstance(fence.get("id"), str) and fence.get("id").strip() else f"fence_{idx}"
        pts_raw = fence.get("vertices")
        if not isinstance(pts_raw, list) or len(pts_raw) < 3:
            continue
        poly_exact = tuple((Fraction(pt[0]), Fraction(pt[1])) for pt in pts_raw)
        xs = [p[0] for p in poly_exact]
        ys = [p[1] for p in poly_exact]
        fences_exact.append((fid, poly_exact, min(xs), max(xs), min(ys), max(ys)))

        poly_b64 = tuple(
            (Fraction.from_float(normalize_float(float(pt[0]))), Fraction.from_float(normalize_float(float(pt[1]))))
            for pt in pts_raw
        )
        bxs = [p[0] for p in poly_b64]
        bys = [p[1] for p in poly_b64]
        fences_bin64.append((fid, poly_b64, min(bxs), max(bxs), min(bys), max(bys)))
    return fences_exact, fences_bin64


def _charge_budget(budget: List[int], ops: int) -> None:
    budget[0] += ops
    if budget[0] > MAX_ROUTE_GEOM_OPS:
        raise InputValidationError("ROUTE_BUDGET_EXCEEDED", f"Routing geometry budget ({MAX_ROUTE_GEOM_OPS} ops) exceeded.")


def _point_blocked(pt: FracPoint, fences: Sequence[FenceSpec], budget: List[int]) -> bool:
    px, py = pt
    for _, poly, min_x, max_x, min_y, max_y in fences:
        # Charge broad-phase AABB work before rejecting
        _charge_budget(budget, 1)
        if px < min_x or px > max_x or py < min_y or py > max_y:
            continue
        _charge_budget(budget, 2 * len(poly))
        if point_in_or_on_polygon_2d(pt, poly):
            return True
    return False


def _segment_blocked(a1: FracPoint, a2: FracPoint, fences: Sequence[FenceSpec], budget: List[int]) -> bool:
    s_min_x = a1[0] if a1[0] <= a2[0] else a2[0]
    s_max_x = a2[0] if a1[0] <= a2[0] else a1[0]
    s_min_y = a1[1] if a1[1] <= a2[1] else a2[1]
    s_max_y = a2[1] if a1[1] <= a2[1] else a1[1]
    mid = ((a1[0] + a2[0]) / 2, (a1[1] + a2[1]) / 2)

    for _, poly, min_x, max_x, min_y, max_y in fences:
        # Charge broad-phase AABB work before rejecting
        _charge_budget(budget, 1)
        if s_max_x < min_x or s_min_x > max_x or s_max_y < min_y or s_min_y > max_y:
            continue
        n = len(poly)
        _charge_budget(budget, 7 * n)
        if (
            point_in_or_on_polygon_2d(a1, poly)
            or point_in_or_on_polygon_2d(a2, poly)
            or point_in_or_on_polygon_2d(mid, poly)
        ):
            return True
        for i in range(n):
            if segments_intersect_2d(a1, a2, poly[i], poly[(i + 1) % n]):
                return True
    return False


def _verify_path_collision_free(points: Sequence[FracPoint], fences: Sequence[FenceSpec], budget: List[int]) -> bool:
    if not points:
        return False
    for pt in points:
        if abs(pt[0]) > MAX_COORD_FRAC or abs(pt[1]) > MAX_COORD_FRAC:
            return False
    if _point_blocked(points[0], fences, budget):
        return False
    for idx in range(len(points) - 1):
        if _segment_blocked(points[idx], points[idx + 1], fences, budget):
            return False
    return True


def _serialized_representations(pt: FracPoint) -> Optional[Tuple[FracPoint, FracPoint]]:
    if abs(pt[0]) > MAX_COORD_FRAC or abs(pt[1]) > MAX_COORD_FRAC:
        return None
    fx = normalize_float(float(pt[0]))
    fy = normalize_float(float(pt[1]))
    b_pt = (Fraction.from_float(fx), Fraction.from_float(fy))
    d_pt = (Fraction(decimal.Decimal(repr(fx))), Fraction(decimal.Decimal(repr(fy))))
    if (
        abs(b_pt[0]) > MAX_COORD_FRAC
        or abs(b_pt[1]) > MAX_COORD_FRAC
        or abs(d_pt[0]) > MAX_COORD_FRAC
        or abs(d_pt[1]) > MAX_COORD_FRAC
    ):
        return None
    return b_pt, d_pt


def _point_serializable_clear(
    pt: FracPoint,
    fences_exact: Sequence[FenceSpec],
    fences_bin64: Sequence[FenceSpec],
    budget: List[int],
) -> bool:
    reps = _serialized_representations(pt)
    if reps is None:
        return False
    b_pt, d_pt = reps
    if _point_blocked(pt, fences_exact, budget):
        return False
    if b_pt != pt and _point_blocked(b_pt, fences_exact, budget):
        return False
    if d_pt != pt and d_pt != b_pt and _point_blocked(d_pt, fences_exact, budget):
        return False
    if _point_blocked(b_pt, fences_bin64, budget):
        return False
    return True


def _segment_serializable_clear(
    a1: FracPoint,
    a2: FracPoint,
    fences_exact: Sequence[FenceSpec],
    fences_bin64: Sequence[FenceSpec],
    budget: List[int],
) -> bool:
    r1 = _serialized_representations(a1)
    r2 = _serialized_representations(a2)
    if r1 is None or r2 is None:
        return False
    b1, d1 = r1
    b2, d2 = r2
    if _segment_blocked(a1, a2, fences_exact, budget):
        return False
    if (b1 != a1 or b2 != a2) and _segment_blocked(b1, b2, fences_exact, budget):
        return False
    if (d1 != a1 or d2 != a2) and (d1 != b1 or d2 != b2) and _segment_blocked(d1, d2, fences_exact, budget):
        return False
    if _segment_blocked(b1, b2, fences_bin64, budget):
        return False
    return True


def _serialize_and_verify_waypoints(
    raw_pts: Sequence[FracPoint],
    wp_ids: Sequence[str],
    fences_exact: Sequence[FenceSpec],
    fences_bin64: Sequence[FenceSpec],
    budget: List[int],
) -> Tuple[Optional[List[Dict[str, Any]]], Optional[float], Optional[str]]:
    """Verify exact points AND serialized binary64/decimal waypoints against both exact and binary64 fences."""
    if not _verify_path_collision_free(raw_pts, fences_exact, budget):
        return None, None, "ROUTE_COLLISION_VERIFICATION_FAILED"

    waypoints: List[Dict[str, Any]] = []
    binary64_pts: List[FracPoint] = []
    decimal_pts: List[FracPoint] = []
    for wid, pt in zip(wp_ids, raw_pts):
        if abs(pt[0]) > MAX_COORD_FRAC or abs(pt[1]) > MAX_COORD_FRAC:
            return None, None, "WAYPOINT_OUT_OF_BOUNDS"
        fx = normalize_float(float(pt[0]))
        fy = normalize_float(float(pt[1]))
        b_pt = (Fraction.from_float(fx), Fraction.from_float(fy))
        d_pt = (Fraction(decimal.Decimal(repr(fx))), Fraction(decimal.Decimal(repr(fy))))
        if (
            abs(b_pt[0]) > MAX_COORD_FRAC
            or abs(b_pt[1]) > MAX_COORD_FRAC
            or abs(d_pt[0]) > MAX_COORD_FRAC
            or abs(d_pt[1]) > MAX_COORD_FRAC
        ):
            return None, None, "WAYPOINT_OUT_OF_BOUNDS"
        binary64_pts.append(b_pt)
        decimal_pts.append(d_pt)
        waypoints.append({"id": wid, "x": fx, "y": fy})

    # Re-verify serialized waypoints against BOTH exact-decimal fences AND binary64-parsed fences
    if not _verify_path_collision_free(binary64_pts, fences_exact, budget):
        return None, None, "SERIALIZED_WAYPOINT_COLLISION"
    if not _verify_path_collision_free(decimal_pts, fences_exact, budget):
        return None, None, "SERIALIZED_WAYPOINT_COLLISION"
    if not _verify_path_collision_free(binary64_pts, fences_bin64, budget):
        return None, None, "SERIALIZED_WAYPOINT_COLLISION"

    total_dist = sum(
        _frac_dist_float(binary64_pts[i], binary64_pts[i + 1])
        for i in range(len(binary64_pts) - 1)
    )
    return waypoints, round(normalize_float(total_dist), 6), None


def _route_graph_astar(
    node_coords: Dict[str, FracPoint],
    edges: Sequence[Tuple[str, str, bool]],
    fences_exact: Sequence[FenceSpec],
    fences_bin64: Sequence[FenceSpec],
    start_id: str,
    goal_id: str,
    budget: List[int],
) -> Dict[str, Any]:
    if start_id not in node_coords:
        return {
            "found": False,
            "mode": "graph",
            "reason": "UNKNOWN_START_NODE",
            "start": start_id,
            "goal": goal_id,
            "node_ids": [],
            "waypoints": [],
            "distance_m": None,
            "expansions": 0,
            "verified_collision_free": False,
        }
    if goal_id not in node_coords:
        return {
            "found": False,
            "mode": "graph",
            "reason": "UNKNOWN_GOAL_NODE",
            "start": start_id,
            "goal": goal_id,
            "node_ids": [],
            "waypoints": [],
            "distance_m": None,
            "expansions": 0,
            "verified_collision_free": False,
        }

    start_pt = node_coords[start_id]
    goal_pt = node_coords[goal_id]
    if _point_blocked(start_pt, fences_exact, budget) or _point_blocked(goal_pt, fences_exact, budget):
        return {
            "found": False,
            "mode": "graph",
            "reason": "START_OR_GOAL_IN_KEEP_OUT",
            "start": start_id,
            "goal": goal_id,
            "node_ids": [],
            "waypoints": [],
            "distance_m": None,
            "expansions": 0,
            "verified_collision_free": False,
        }
    if not _point_serializable_clear(start_pt, fences_exact, fences_bin64, budget) or not _point_serializable_clear(
        goal_pt, fences_exact, fences_bin64, budget
    ):
        return {
            "found": False,
            "mode": "graph",
            "reason": "SERIALIZED_WAYPOINT_COLLISION",
            "start": start_id,
            "goal": goal_id,
            "node_ids": [],
            "waypoints": [],
            "distance_m": None,
            "expansions": 0,
            "verified_collision_free": False,
        }

    adj: Dict[str, List[Tuple[str, float]]] = {nid: [] for nid in node_coords}
    skipped_unserializable_edge = False
    for u, v, directed in edges:
        if u not in node_coords or v not in node_coords:
            continue
        if _segment_blocked(node_coords[u], node_coords[v], fences_exact, budget):
            continue
        if not _segment_serializable_clear(node_coords[u], node_coords[v], fences_exact, fences_bin64, budget):
            skipped_unserializable_edge = True
            continue
        w = _frac_dist_float(node_coords[u], node_coords[v])
        adj[u].append((v, w))
        if not directed:
            adj[v].append((u, w))
    for nid in adj:
        adj[nid].sort(key=lambda item: item[0])

    open_heap: List[Tuple[float, float, str]] = [(_frac_dist_float(start_pt, goal_pt), 0.0, start_id)]
    g_score: Dict[str, float] = {start_id: 0.0}
    came_from: Dict[str, str] = {}
    closed: set[str] = set()
    expansions = 0

    while open_heap:
        _, cur_g, cur = heapq.heappop(open_heap)
        if cur in closed:
            continue
        closed.add(cur)
        expansions += 1
        if expansions > MAX_ASTAR_EXPANSIONS:
            raise InputValidationError(
                "ROUTE_BUDGET_EXCEEDED",
                f"Graph A* exceeded expansion cap ({MAX_ASTAR_EXPANSIONS}).",
            )
        if cur == goal_id:
            path_ids: List[str] = [cur]
            while cur in came_from:
                cur = came_from[cur]
                path_ids.append(cur)
            path_ids.reverse()
            pts = [node_coords[nid] for nid in path_ids]
            waypoints, dist_m, verify_err = _serialize_and_verify_waypoints(
                pts, path_ids, fences_exact, fences_bin64, budget
            )
            if verify_err is not None or waypoints is None:
                return {
                    "found": False,
                    "mode": "graph",
                    "reason": verify_err or "ROUTE_COLLISION_VERIFICATION_FAILED",
                    "start": start_id,
                    "goal": goal_id,
                    "node_ids": [],
                    "waypoints": [],
                    "distance_m": None,
                    "expansions": expansions,
                    "verified_collision_free": False,
                }
            return {
                "found": True,
                "mode": "graph",
                "reason": "OK",
                "start": start_id,
                "goal": goal_id,
                "node_ids": path_ids,
                "waypoints": waypoints,
                "distance_m": dist_m,
                "expansions": expansions,
                "verified_collision_free": True,
            }

        for nxt, weight in adj[cur]:
            if nxt in closed:
                continue
            tentative_g = cur_g + weight
            if tentative_g < g_score.get(nxt, float("inf")):
                g_score[nxt] = tentative_g
                came_from[nxt] = cur
                f_score = tentative_g + _frac_dist_float(node_coords[nxt], goal_pt)
                heapq.heappush(open_heap, (f_score, tentative_g, nxt))

    return {
        "found": False,
        "mode": "graph",
        "reason": "SERIALIZED_WAYPOINT_COLLISION" if skipped_unserializable_edge else "NO_ROUTE_FOUND",
        "start": start_id,
        "goal": goal_id,
        "node_ids": [],
        "waypoints": [],
        "distance_m": None,
        "expansions": expansions,
        "verified_collision_free": False,
    }


def _route_grid_astar(
    start_pt: FracPoint,
    goal_pt: FracPoint,
    all_reference_pts: Sequence[FracPoint],
    fences_exact: Sequence[FenceSpec],
    fences_bin64: Sequence[FenceSpec],
    resolution: Fraction,
    budget: List[int],
) -> Dict[str, Any]:
    start_label = f"{normalize_float(float(start_pt[0]))},{normalize_float(float(start_pt[1]))}"
    goal_label = f"{normalize_float(float(goal_pt[0]))},{normalize_float(float(goal_pt[1]))}"
    res_out = round(normalize_float(float(resolution)), 6)

    if _point_blocked(start_pt, fences_exact, budget) or _point_blocked(goal_pt, fences_exact, budget):
        return {
            "found": False,
            "mode": "grid",
            "reason": "START_OR_GOAL_IN_KEEP_OUT",
            "resolution_m": res_out,
            "start": start_label,
            "goal": goal_label,
            "node_ids": [],
            "waypoints": [],
            "distance_m": None,
            "expansions": 0,
            "grid_cells": 0,
            "verified_collision_free": False,
        }
    if not _point_serializable_clear(start_pt, fences_exact, fences_bin64, budget) or not _point_serializable_clear(
        goal_pt, fences_exact, fences_bin64, budget
    ):
        return {
            "found": False,
            "mode": "grid",
            "reason": "SERIALIZED_WAYPOINT_COLLISION",
            "resolution_m": res_out,
            "start": start_label,
            "goal": goal_label,
            "node_ids": [],
            "waypoints": [],
            "distance_m": None,
            "expansions": 0,
            "grid_cells": 0,
            "verified_collision_free": False,
        }

    if start_pt == goal_pt:
        waypoints, dist_m, verify_err = _serialize_and_verify_waypoints(
            [start_pt], ["start"], fences_exact, fences_bin64, budget
        )
        if verify_err is not None or waypoints is None:
            return {
                "found": False,
                "mode": "grid",
                "reason": verify_err or "SERIALIZED_WAYPOINT_COLLISION",
                "resolution_m": res_out,
                "start": start_label,
                "goal": goal_label,
                "node_ids": [],
                "waypoints": [],
                "distance_m": None,
                "expansions": 1,
                "grid_cells": 1,
                "verified_collision_free": False,
            }
        return {
            "found": True,
            "mode": "grid",
            "reason": "OK",
            "resolution_m": res_out,
            "start": start_label,
            "goal": goal_label,
            "node_ids": [],
            "waypoints": waypoints,
            "distance_m": dist_m,
            "expansions": 1,
            "grid_cells": 1,
            "verified_collision_free": True,
        }

    # Fast exact direct-line check only when BOTH exact AND binary64/decimal representations are unobstructed;
    # otherwise fall through to grid A* so a serializable detour can still be found.
    if _segment_serializable_clear(start_pt, goal_pt, fences_exact, fences_bin64, budget):
        waypoints, dist_m, verify_err = _serialize_and_verify_waypoints(
            [start_pt, goal_pt], ["start", "goal"], fences_exact, fences_bin64, budget
        )
        if verify_err is None and waypoints is not None:
            return {
                "found": True,
                "mode": "grid",
                "reason": "OK",
                "resolution_m": res_out,
                "start": start_label,
                "goal": goal_label,
                "node_ids": [],
                "waypoints": waypoints,
                "distance_m": dist_m,
                "expansions": 1,
                "grid_cells": 2,
                "verified_collision_free": True,
            }

    # Anchor grid lattice at start_pt and clamp search box strictly inside [-MAX_COORD_ABS, +MAX_COORD_ABS]
    ref_xs = [start_pt[0], goal_pt[0]] + [p[0] for p in all_reference_pts]
    ref_ys = [start_pt[1], goal_pt[1]] + [p[1] for p in all_reference_pts]
    for _, poly, _, _, _, _ in fences_exact:
        for px, py in poly:
            ref_xs.append(px)
            ref_ys.append(py)

    pad = max(resolution * 2, Fraction(1, 1))
    min_x = max(min(ref_xs) - pad, -MAX_COORD_FRAC)
    max_x = min(max(ref_xs) + pad, MAX_COORD_FRAC)
    min_y = max(min(ref_ys) - pad, -MAX_COORD_FRAC)
    max_y = min(max(ref_ys) + pad, MAX_COORD_FRAC)

    # Ceil lower index and floor upper index so every cell lies strictly within [-MAX_COORD_ABS, +MAX_COORD_ABS]
    ix_min = math.ceil((min_x - start_pt[0]) / resolution)
    ix_max = math.floor((max_x - start_pt[0]) / resolution)
    iy_min = math.ceil((min_y - start_pt[1]) / resolution)
    iy_max = math.floor((max_y - start_pt[1]) / resolution)

    nx = max(1, ix_max - ix_min + 1)
    ny = max(1, iy_max - iy_min + 1)
    total_cells = nx * ny
    if total_cells > MAX_GRID_CELLS:
        raise InputValidationError(
            "ROUTE_BUDGET_EXCEEDED",
            f"Grid cell count ({total_cells}) exceeds cap ({MAX_GRID_CELLS}); increase --resolution.",
        )

    def _cell_pt(ix: int, iy: int) -> FracPoint:
        return (start_pt[0] + resolution * ix, start_pt[1] + resolution * iy)

    gx_rel = (goal_pt[0] - start_pt[0]) / resolution
    gy_rel = (goal_pt[1] - start_pt[1]) / resolution
    gx_floor = math.floor(gx_rel)
    gy_floor = math.floor(gy_rel)
    goal_connectors: set[Tuple[int, int]] = set()
    # Bounded 4x4 neighborhood around off-grid goal so an obstructed cell corner does not block a clear neighbor approach
    for cx in range(gx_floor - 1, gx_floor + 3):
        for cy in range(gy_floor - 1, gy_floor + 3):
            if ix_min <= cx <= ix_max and iy_min <= cy <= iy_max:
                goal_connectors.add((cx, cy))

    GOAL_KEY = (1, 0, 0)
    START_KEY = (0, 0, 0)
    res_float = normalize_float(float(resolution))
    diag_float = normalize_float(math.hypot(res_float, res_float))
    neighbors_8 = (
        (-1, -1, diag_float),
        (-1, 0, res_float),
        (-1, 1, diag_float),
        (0, -1, res_float),
        (0, 1, res_float),
        (1, -1, diag_float),
        (1, 0, res_float),
        (1, 1, diag_float),
    )

    cell_free_cache: Dict[Tuple[int, int], bool] = {(0, 0): True}

    def _is_cell_free(ix: int, iy: int) -> bool:
        key = (ix, iy)
        cached = cell_free_cache.get(key)
        if cached is not None:
            return cached
        pt = _cell_pt(ix, iy)
        free = (
            abs(pt[0]) <= MAX_COORD_FRAC
            and abs(pt[1]) <= MAX_COORD_FRAC
            and _point_serializable_clear(pt, fences_exact, fences_bin64, budget)
        )
        cell_free_cache[key] = free
        return free

    open_heap: List[Tuple[float, float, Tuple[int, int, int]]] = [
        (_frac_dist_float(start_pt, goal_pt), 0.0, START_KEY)
    ]
    g_score: Dict[Tuple[int, int, int], float] = {START_KEY: 0.0}
    came_from: Dict[Tuple[int, int, int], Tuple[int, int, int]] = {}
    closed: set[Tuple[int, int, int]] = set()
    expansions = 0

    while open_heap:
        _, cur_g, cur = heapq.heappop(open_heap)
        if cur in closed:
            continue
        closed.add(cur)
        expansions += 1
        if expansions > MAX_ASTAR_EXPANSIONS:
            raise InputValidationError(
                "ROUTE_BUDGET_EXCEEDED",
                f"Grid A* exceeded expansion cap ({MAX_ASTAR_EXPANSIONS}).",
            )
        if cur == GOAL_KEY:
            chain: List[Tuple[int, int, int]] = [cur]
            while cur in came_from:
                cur = came_from[cur]
                chain.append(cur)
            chain.reverse()
            raw_pts: List[FracPoint] = []
            for item in chain:
                pt = goal_pt if item == GOAL_KEY else _cell_pt(item[1], item[2])
                if not raw_pts or raw_pts[-1] != pt:
                    raw_pts.append(pt)
            wp_ids = [
                "start" if idx == 0 else ("goal" if idx == len(raw_pts) - 1 else f"wp_{idx}")
                for idx in range(len(raw_pts))
            ]
            waypoints, dist_m, verify_err = _serialize_and_verify_waypoints(
                raw_pts, wp_ids, fences_exact, fences_bin64, budget
            )
            if verify_err is not None or waypoints is None:
                return {
                    "found": False,
                    "mode": "grid",
                    "reason": verify_err or "SERIALIZED_WAYPOINT_COLLISION",
                    "resolution_m": res_out,
                    "start": start_label,
                    "goal": goal_label,
                    "node_ids": [],
                    "waypoints": [],
                    "distance_m": None,
                    "expansions": expansions,
                    "grid_cells": total_cells,
                    "verified_collision_free": False,
                }
            return {
                "found": True,
                "mode": "grid",
                "reason": "OK",
                "resolution_m": res_out,
                "start": start_label,
                "goal": goal_label,
                "node_ids": [],
                "waypoints": waypoints,
                "distance_m": dist_m,
                "expansions": expansions,
                "grid_cells": total_cells,
                "verified_collision_free": True,
            }

        _, ix, iy = cur
        cur_pt = _cell_pt(ix, iy)

        if (ix, iy) in goal_connectors:
            if cur_pt == goal_pt or _segment_serializable_clear(cur_pt, goal_pt, fences_exact, fences_bin64, budget):
                step_d = _frac_dist_float(cur_pt, goal_pt)
                tentative_g = cur_g + step_d
                if tentative_g < g_score.get(GOAL_KEY, float("inf")):
                    g_score[GOAL_KEY] = tentative_g
                    came_from[GOAL_KEY] = cur
                    heapq.heappush(open_heap, (tentative_g, tentative_g, GOAL_KEY))

        for dx, dy, step_cost in neighbors_8:
            nx_i = ix + dx
            ny_i = iy + dy
            if nx_i < ix_min or nx_i > ix_max or ny_i < iy_min or ny_i > iy_max:
                continue
            nxt_key = (0, nx_i, ny_i)
            if nxt_key in closed:
                continue
            if not _is_cell_free(nx_i, ny_i):
                continue
            nxt_pt = _cell_pt(nx_i, ny_i)
            if not _segment_serializable_clear(cur_pt, nxt_pt, fences_exact, fences_bin64, budget):
                continue
            tentative_g = cur_g + step_cost
            if tentative_g < g_score.get(nxt_key, float("inf")):
                g_score[nxt_key] = tentative_g
                came_from[nxt_key] = cur
                f_score = tentative_g + _frac_dist_float(nxt_pt, goal_pt)
                heapq.heappush(open_heap, (f_score, tentative_g, nxt_key))

    return {
        "found": False,
        "mode": "grid",
        "reason": "NO_ROUTE_FOUND",
        "resolution_m": res_out,
        "start": start_label,
        "goal": goal_label,
        "node_ids": [],
        "waypoints": [],
        "distance_m": None,
        "expansions": expansions,
        "grid_cells": total_cells,
        "verified_collision_free": False,
    }


def plan_semantic_map_route(
    path: Path,
    *,
    start: Optional[str] = None,
    goal: Optional[str] = None,
    mode: str = "auto",
    resolution: Union[str, int, float, decimal.Decimal, Fraction] = "0.5",
    root_dir: Optional[Path] = None,
) -> Dict[str, Any]:
    """Validate a single-plane Open 9-Layer Semantic Map once and compute a 2D point-path A* route."""
    if mode not in ("auto", "graph", "grid"):
        raise InputValidationError("INVALID_CLI_ARGUMENT", f"Unsupported route mode: '{mode}' (expected auto|graph|grid).")
    res_frac = _parse_resolution(resolution)
    doc = load_json_object(path, root_dir=root_dir, parse_exact_decimals=True)
    report = _validate_semantic_map_doc(doc, path.name)

    if not report["passed"]:
        return {
            **report,
            "route_requested": True,
            "route": {
                "found": False,
                "mode": None,
                "reason": "MAP_VALIDATION_FAILED",
                "node_ids": [],
                "waypoints": [],
                "distance_m": None,
                "expansions": 0,
                "verified_collision_free": False,
            },
        }

    layers = doc["layers"]
    l5 = layers["L5"]
    node_coords: Dict[str, FracPoint] = {}
    node_order: List[str] = []
    for node in l5["nodes"]:
        nid = node["id"].strip()
        node_coords[nid] = (Fraction(node["x"]), Fraction(node["y"]))
        node_order.append(nid)

    edges: List[Tuple[str, str, bool]] = []
    for edge in l5["edges"]:
        u = edge["from"].strip()
        v = edge["to"].strip()
        directed = bool(edge.get("directed", False))
        edges.append((u, v, directed))

    fences_exact, fences_bin64 = _build_fences(layers)
    budget = [0]

    s_kind, s_val = _resolve_endpoint(start, "start", mode=mode, node_coords=node_coords)
    g_kind, g_val = _resolve_endpoint(goal, "goal", mode=mode, node_coords=node_coords)

    def _default_start_id() -> Optional[str]:
        l6 = layers.get("L6")
        if isinstance(l6, dict) and isinstance(l6.get("stations"), list):
            for st in l6["stations"]:
                if isinstance(st, str) and st.strip() in node_coords:
                    return st.strip()
        return node_order[0] if node_order else None

    def _default_goal_id(chosen_start: Optional[str]) -> Optional[str]:
        l8 = layers.get("L8")
        if isinstance(l8, dict) and isinstance(l8.get("anchors"), list):
            for anc in l8["anchors"]:
                if isinstance(anc, str) and anc.strip() in node_coords:
                    return anc.strip()
        for nid in reversed(node_order):
            if nid != chosen_start:
                return nid
        return node_order[-1] if node_order else None

    if mode == "graph" and (s_kind == "xy" or g_kind == "xy"):
        raise InputValidationError(
            "INVALID_ROUTE_ENDPOINT",
            "Graph routing mode requires L5 node IDs rather than 'x,y' coordinates.",
        )

    use_grid = mode == "grid" or s_kind == "xy" or g_kind == "xy"

    if use_grid:
        if s_kind == "xy":
            assert isinstance(s_val, tuple)
            start_pt = s_val
            chosen_sid: Optional[str] = None
        else:
            sid = _default_start_id() if s_kind == "default" else str(s_val)
            if sid is None or sid not in node_coords:
                raise InputValidationError("INVALID_ROUTE_ENDPOINT", f"Unknown start node ID: '{sid or ''}'.")
            start_pt = node_coords[sid]
            chosen_sid = sid

        if g_kind == "xy":
            assert isinstance(g_val, tuple)
            goal_pt = g_val
        else:
            gid = _default_goal_id(chosen_sid or _default_start_id()) if g_kind == "default" else str(g_val)
            if gid is None or gid not in node_coords:
                raise InputValidationError("INVALID_ROUTE_ENDPOINT", f"Unknown goal node ID: '{gid or ''}'.")
            goal_pt = node_coords[gid]

        route = _route_grid_astar(
            start_pt,
            goal_pt,
            list(node_coords.values()),
            fences_exact,
            fences_bin64,
            res_frac,
            budget,
        )
    else:
        sid = _default_start_id() if s_kind == "default" else str(s_val)
        gid = _default_goal_id(sid) if g_kind == "default" else str(g_val)
        if sid is None or gid is None:
            route = {
                "found": False,
                "mode": "graph",
                "reason": "NO_L5_NODES",
                "start": sid,
                "goal": gid,
                "node_ids": [],
                "waypoints": [],
                "distance_m": None,
                "expansions": 0,
                "verified_collision_free": False,
            }
        else:
            route = _route_graph_astar(node_coords, edges, fences_exact, fences_bin64, sid, gid, budget)

    errors = list(report["errors"])
    passed = bool(report["passed"]) and bool(route["found"])
    if not route["found"]:
        errors.append(f"Route planning failed ({route['reason']}).")

    return {
        **report,
        "passed": passed,
        "errors": errors,
        "route_requested": True,
        "route": route,
    }
