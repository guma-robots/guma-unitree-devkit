"""Fail-closed numeric, bounded local I/O, hardened JSON, geometry, and CRC-8 helpers."""

from __future__ import annotations

import ctypes
import decimal
import errno
import json
import math
import os
import stat
from fractions import Fraction
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple, Union

MAX_INPUT_BYTES = 2 * 1024 * 1024  # 2 MiB hard cap per input file
MAX_JSON_DEPTH = 32
MAX_COORD_ABS = 1_000_000.0  # 1,000 km bound prevents extreme coordinate values
MAX_DECIMAL_TEXT_LEN = 64
MAX_DECIMAL_EXPONENT = 300

ExactCoord = Union[int, float, decimal.Decimal, Fraction]


class InputValidationError(ValueError):
    """Raised when an input file, threshold, or payload violates structural or safety constraints."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


def is_finite_number(value: Any) -> bool:
    """Return True strictly for finite int/float/Decimal values; reject bool, NaN, Inf, and OverflowError."""
    if isinstance(value, bool):
        return False
    if isinstance(value, decimal.Decimal):
        return value.is_finite() and abs(value.adjusted()) <= MAX_DECIMAL_EXPONENT
    if not isinstance(value, (int, float)):
        return False
    try:
        return math.isfinite(float(value))
    except (OverflowError, ValueError, TypeError):
        return False


def normalize_float(value: float) -> float:
    """Collapse signed negative zero (-0.0) to +0.0 after verifying finiteness."""
    if not math.isfinite(value):
        raise InputValidationError("NON_FINITE_NUMBER", "Numeric result is not finite.")
    return 0.0 if value == 0.0 else value


def validate_limit(
    value: Any,
    name: str,
    *,
    min_value: float,
    max_value: float,
    allow_min_equal: bool = False,
) -> float:
    """Validate a finite non-Boolean numeric threshold within [min_value, max_value] or (min_value, max_value]."""
    if not is_finite_number(value):
        raise InputValidationError(
            "INVALID_LIMIT",
            f"Threshold '{name}' must be a finite non-Boolean number.",
        )
    fval = normalize_float(float(value))
    if allow_min_equal:
        if fval < min_value or fval > max_value:
            raise InputValidationError(
                "INVALID_LIMIT",
                f"Threshold '{name}'={fval} must be within [{min_value}, {max_value}].",
            )
    else:
        if fval <= min_value or fval > max_value:
            raise InputValidationError(
                "INVALID_LIMIT",
                f"Threshold '{name}'={fval} must be within ({min_value}, {max_value}].",
            )
    return fval


def require_strict_bool(value: Any, field_name: str) -> bool:
    """Require an exact Python bool (reject 0/1 ints or truthy strings)."""
    if not isinstance(value, bool):
        raise InputValidationError(
            "INVALID_BOOL",
            f"Field '{field_name}' must be a strict JSON boolean (true/false).",
        )
    return value


def safe_vector_norm(values: Sequence[float], field_name: str) -> float:
    """Overflow-safe Euclidean norm using math.hypot with explicit finite verification."""
    try:
        norm = math.hypot(*[float(v) for v in values])
    except (OverflowError, ValueError, TypeError) as exc:
        raise InputValidationError("NUMERIC_OVERFLOW", f"Overflow computing norm for '{field_name}'.") from exc
    if not math.isfinite(norm):
        raise InputValidationError("NUMERIC_OVERFLOW", f"Non-finite norm computed for '{field_name}'.")
    return normalize_float(norm)


WINDOWS_RESERVED_DEVICES = {
    "CON", "PRN", "AUX", "NUL",
    *(f"COM{i}" for i in range(1, 10)),
    *(f"LPT{i}" for i in range(1, 10)),
}


def _reject_unsafe_path_syntax(path: Path) -> None:
    raw = str(path)
    # Reject Windows UNC network shares, extended/device paths, reserved DOS device names, and POSIX /dev paths
    if (
        raw.startswith("\\\\")
        or raw.startswith("//")
        or raw == "/dev"
        or raw.startswith("/dev/")
        or (len(path.parts) >= 2 and path.parts[0] == "/" and path.parts[1] == "dev")
    ):
        raise InputValidationError(
            "UNSAFE_PATH_REJECTED",
            "Network (UNC) and device paths are rejected under the local-only policy.",
        )
    if os.name == "nt":
        for part in path.parts:
            stem = part.split(".", 1)[0].rstrip(" ").upper()
            if stem in WINDOWS_RESERVED_DEVICES:
                raise InputValidationError(
                    "UNSAFE_PATH_REJECTED",
                    "Windows reserved device names are rejected under the local-only policy.",
                )


def _reject_symlink_chain(path: Path) -> None:
    """Walk path components from leaf upward and reject any symbolic link or Windows reparse point."""
    cur = path
    seen = set()
    while True:
        key = str(cur)
        if key in seen:
            break
        seen.add(key)
        try:
            st = os.lstat(cur)
        except FileNotFoundError:
            break
        except OSError as exc:
            raise InputValidationError("FILE_READ_ERROR", f"Unable to inspect path: {path.name}") from exc
        if stat.S_ISLNK(st.st_mode):
            raise InputValidationError("SYMLINK_REJECTED", f"Symbolic links are rejected: {path.name}")
        reparse_attr = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0)
        if reparse_attr and (getattr(st, "st_file_attributes", 0) & reparse_attr):
            raise InputValidationError("SYMLINK_REJECTED", f"Reparse points/symlinks are rejected: {path.name}")
        parent = cur.parent
        if parent == cur:
            break
        cur = parent


def _open_dir_no_symlinks_posix(abs_dir: Path) -> int:
    """POSIX kernel-enforced step-by-step openat directory walk from '/' with O_DIRECTORY | O_NOFOLLOW | O_NONBLOCK (zero lstat/resolve)."""
    if not (
        hasattr(os, "O_DIRECTORY")
        and hasattr(os, "O_NOFOLLOW")
        and hasattr(os, "O_NONBLOCK")
        and (os.open in getattr(os, "supports_dir_fd", ()))
    ):
        raise InputValidationError(
            "UNSUPPORTED_CONTAINMENT",
            "POSIX safe directory checks require O_NOFOLLOW, O_DIRECTORY, O_NONBLOCK, and dir_fd support.",
        )
    anchor = abs_dir.anchor or "/"
    parts = abs_dir.parts[1:]
    if any(p in ("", ".", "..") for p in parts) or (anchor == "/" and len(parts) >= 1 and parts[0] == "dev"):
        raise InputValidationError("UNSAFE_PATH_REJECTED", f"Invalid or device POSIX path: {abs_dir.name}")
    dir_flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_NONBLOCK
    cur_fd = os.open(anchor, dir_flags)
    try:
        for part in parts:
            next_fd = os.open(part, dir_flags, dir_fd=cur_fd)
            os.close(cur_fd)
            cur_fd = next_fd
        return cur_fd
    except BaseException:
        try:
            os.close(cur_fd)
        except OSError:
            pass
        raise


def validate_local_directory(path: Path) -> Path:
    """Validate that a caller-supplied directory is strictly local (no UNC/device/symlink)."""
    _reject_unsafe_path_syntax(path)
    abs_path = Path(os.path.abspath(str(path)))
    _reject_unsafe_path_syntax(abs_path)
    if os.name == "nt":
        _reject_symlink_chain(abs_path)
        try:
            st = os.lstat(abs_path)
        except FileNotFoundError as exc:
            raise InputValidationError("DIR_NOT_FOUND", f"Directory not found: {path.name}") from exc
        except OSError as exc:
            raise InputValidationError("FILE_READ_ERROR", f"Unable to inspect directory: {path.name}") from exc
        if not stat.S_ISDIR(st.st_mode):
            raise InputValidationError("NOT_A_DIRECTORY", f"Path is not a regular local directory: {path.name}")
        return abs_path.resolve(strict=True)

    # POSIX: zero full-path lstat/resolve; validate strictly via kernel openat(..., O_DIRECTORY | O_NOFOLLOW)
    dir_fd: Optional[int] = None
    try:
        dir_fd = _open_dir_no_symlinks_posix(abs_path)
        st = os.fstat(dir_fd)
        if not stat.S_ISDIR(st.st_mode):
            raise InputValidationError("NOT_A_DIRECTORY", f"Path is not a regular local directory: {path.name}")
        return abs_path
    except InputValidationError:
        raise
    except FileNotFoundError as exc:
        raise InputValidationError("DIR_NOT_FOUND", f"Directory not found: {path.name}") from exc
    except NotADirectoryError as exc:
        raise InputValidationError("NOT_A_DIRECTORY", f"Path is not a regular local directory: {path.name}") from exc
    except OSError as exc:
        if exc.errno == errno.ELOOP:
            raise InputValidationError("SYMLINK_REJECTED", f"Symbolic links are rejected: {path.name}") from exc
        if exc.errno == errno.ENOTDIR:
            raise InputValidationError("NOT_A_DIRECTORY", f"Path is not a regular local directory: {path.name}") from exc
        raise InputValidationError("FILE_READ_ERROR", f"Unable to inspect directory: {path.name}") from exc
    finally:
        if dir_fd is not None:
            try:
                os.close(dir_fd)
            except OSError:
                pass


def is_safe_local_subdir(parent: Path, name: str) -> bool:
    """Check via lstat ONLY whether parent/name is a real local subdirectory (never follows symlinks/junctions)."""
    if not name or "/" in name or "\\" in name or name in (".", ".."):
        return False
    candidate = parent / name
    try:
        st = os.lstat(candidate)
    except OSError:
        return False
    if stat.S_ISLNK(st.st_mode):
        return False
    reparse_attr = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0)
    if reparse_attr and (getattr(st, "st_file_attributes", 0) & reparse_attr):
        return False
    return stat.S_ISDIR(st.st_mode)


def _windows_final_path_by_handle(fd: int) -> Path:
    """Resolve the kernel final DOS path directly from an open Windows file descriptor (handle-bound, no pathname TOCTOU)."""
    import msvcrt  # Windows stdlib only

    handle = msvcrt.get_osfhandle(fd)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    get_final = kernel32.GetFinalPathNameByHandleW
    get_final.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_uint32, ctypes.c_uint32]
    get_final.restype = ctypes.c_uint32

    buf_len = get_final(ctypes.c_void_p(handle), None, 0, 0)
    if buf_len == 0:
        raise InputValidationError("FILE_READ_ERROR", "Unable to resolve final path for opened file handle.")
    buf = ctypes.create_unicode_buffer(buf_len + 1)
    written = get_final(ctypes.c_void_p(handle), buf, buf_len + 1, 0)
    if written == 0 or written > buf_len:
        raise InputValidationError("FILE_READ_ERROR", "Failed to query final path for opened file handle.")
    final_raw = buf.value
    upper_raw = final_raw.upper()
    if upper_raw.startswith("\\\\?\\UNC\\") or upper_raw.startswith("\\\\.\\"):
        raise InputValidationError(
            "UNSAFE_PATH_REJECTED",
            "Opened file handle resolved to a network (UNC) or device path.",
        )
    if final_raw.startswith("\\\\?\\"):
        final_raw = final_raw[4:]
    return Path(final_raw)


def _open_path_no_symlinks_posix(abs_target: Path, open_flags: int) -> int:
    """POSIX kernel-enforced step-by-step openat traversal from '/' to leaf with O_NOFOLLOW on every component (zero resolve())."""
    if not (
        hasattr(os, "O_DIRECTORY")
        and hasattr(os, "O_NOFOLLOW")
        and hasattr(os, "O_NONBLOCK")
        and (os.open in getattr(os, "supports_dir_fd", ()))
    ):
        raise InputValidationError(
            "UNSUPPORTED_CONTAINMENT",
            "POSIX safe file opens require O_NOFOLLOW, O_DIRECTORY, O_NONBLOCK, and dir_fd support.",
        )
    anchor = abs_target.anchor or "/"
    parts = abs_target.parts[1:]
    if not parts or any(p in ("", ".", "..") for p in parts) or (anchor == "/" and parts[0] == "dev"):
        raise InputValidationError("UNSAFE_PATH_REJECTED", f"Invalid or device POSIX path: {abs_target.name}")
    dir_flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_NONBLOCK
    cur_fd = os.open(anchor, dir_flags)
    try:
        for part in parts[:-1]:
            next_fd = os.open(part, dir_flags, dir_fd=cur_fd)
            os.close(cur_fd)
            cur_fd = next_fd
        return os.open(parts[-1], open_flags, dir_fd=cur_fd)
    finally:
        try:
            os.close(cur_fd)
        except OSError:
            pass


def read_text_bounded(
    path: Path,
    max_bytes: int = MAX_INPUT_BYTES,
    root_dir: Optional[Path] = None,
) -> str:
    """Open one approved local regular file non-blockingly, enforce handle-bound/openat containment, read <= max_bytes+1."""
    _reject_unsafe_path_syntax(path)
    abs_target = Path(os.path.abspath(str(path)))
    _reject_unsafe_path_syntax(abs_target)

    resolved_root: Optional[Path] = None
    if os.name == "nt":
        _reject_symlink_chain(abs_target)
        if root_dir is not None:
            resolved_root = validate_local_directory(root_dir)
            try:
                resolved_target = abs_target.resolve(strict=True)
                rel_path = resolved_target.relative_to(resolved_root)
            except Exception as exc:
                raise InputValidationError(
                    "PATH_OUTSIDE_ROOT",
                    f"Input path escapes allowed workspace root: {path.name}",
                ) from exc
            if not rel_path.parts or any(p in ("", ".", "..") for p in rel_path.parts):
                raise InputValidationError("PATH_OUTSIDE_ROOT", f"Invalid relative target under root: {path.name}")
        open_flags = os.O_RDONLY | getattr(os, "O_BINARY", 0)
    else:
        # Strict POSIX: zero full-path lstat or resolve before open; kernel openat(..., O_NOFOLLOW) enforces every component
        if not (
            hasattr(os, "O_NOFOLLOW")
            and hasattr(os, "O_DIRECTORY")
            and hasattr(os, "O_NONBLOCK")
            and (os.open in getattr(os, "supports_dir_fd", ()))
        ):
            raise InputValidationError(
                "UNSUPPORTED_CONTAINMENT",
                "POSIX safe file opens require O_NOFOLLOW, O_DIRECTORY, O_NONBLOCK, and dir_fd support.",
            )
        if root_dir is not None:
            resolved_root = validate_local_directory(root_dir)
            try:
                rel_path = abs_target.relative_to(resolved_root)
            except ValueError as exc:
                raise InputValidationError(
                    "PATH_OUTSIDE_ROOT",
                    f"Input path escapes allowed workspace root: {path.name}",
                ) from exc
            if not rel_path.parts or any(p in ("", ".", "..") for p in rel_path.parts):
                raise InputValidationError("PATH_OUTSIDE_ROOT", f"Invalid relative target under root: {path.name}")
        open_flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK

    fd: Optional[int] = None
    try:
        if os.name == "nt":
            fd = os.open(str(abs_target), open_flags)
        else:
            fd = _open_path_no_symlinks_posix(abs_target, open_flags)

        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode):
            raise InputValidationError("NOT_A_FILE", f"Input path is not a regular file: {path.name}")

        if os.name == "nt":
            # Handle-bound verification on Windows: inspect the kernel path of the already-opened handle itself
            final_handle_path = _windows_final_path_by_handle(fd)
            if resolved_root is not None:
                try:
                    final_handle_path.relative_to(resolved_root)
                except ValueError as exc:
                    raise InputValidationError(
                        "PATH_OUTSIDE_ROOT",
                        f"Opened file handle escapes allowed workspace root: {path.name}",
                    ) from exc

        chunks: List[bytes] = []
        total = 0
        limit_plus_one = max_bytes + 1
        while total < limit_plus_one:
            chunk = os.read(fd, min(65536, limit_plus_one - total))
            if not chunk:
                break
            chunks.append(chunk)
            total += len(chunk)
        if total > max_bytes:
            raise InputValidationError(
                "FILE_TOO_LARGE",
                f"Input file exceeds {max_bytes} byte safety limit.",
            )
        raw = b"".join(chunks)
    except InputValidationError:
        raise
    except FileNotFoundError as exc:
        raise InputValidationError("FILE_NOT_FOUND", f"Input file not found: {path.name}") from exc
    except OSError as exc:
        if exc.errno == errno.ELOOP:
            raise InputValidationError("SYMLINK_REJECTED", f"Symbolic links are rejected: {path.name}") from exc
        raise InputValidationError("FILE_READ_ERROR", f"Failed to read input file ({exc.__class__.__name__}): {path.name}") from exc
    finally:
        if fd is not None:
            try:
                os.close(fd)
            except OSError:
                pass

    if b"\x00" in raw:
        raise InputValidationError("BINARY_INPUT_REJECTED", "Binary NUL byte detected in text input.")
    try:
        return raw.decode("utf-8", errors="strict")
    except UnicodeDecodeError as exc:
        raise InputValidationError("INVALID_UTF8", f"Input file is not valid UTF-8: {path.name}") from exc


def _reject_json_constant(token: str) -> Any:
    raise InputValidationError("NONSTANDARD_JSON_CONSTANT", f"Nonstandard JSON constant rejected: {token}")


def _parse_bounded_int(token: str) -> int:
    if len(token) > MAX_DECIMAL_TEXT_LEN:
        raise InputValidationError("NON_FINITE_NUMBER", "JSON integer literal exceeds 64-character safety cap.")
    return int(token)


def _parse_bounded_float(token: str) -> float:
    if len(token) > MAX_DECIMAL_TEXT_LEN:
        raise InputValidationError("NON_FINITE_NUMBER", "JSON numeric literal exceeds 64-character precision cap.")
    try:
        val = float(token)
    except ValueError as exc:
        raise InputValidationError("NON_FINITE_NUMBER", "Invalid floating-point literal in JSON.") from exc
    if not math.isfinite(val):
        raise InputValidationError("NON_FINITE_NUMBER", "JSON floating-point literal is not finite.")
    return val


def _parse_exact_decimal(token: str) -> decimal.Decimal:
    if len(token) > MAX_DECIMAL_TEXT_LEN:
        raise InputValidationError("NON_FINITE_NUMBER", "JSON numeric literal exceeds 64-character precision cap.")
    try:
        d = decimal.Decimal(token)
    except decimal.InvalidOperation as exc:
        raise InputValidationError("NON_FINITE_NUMBER", "Invalid decimal literal in JSON.") from exc
    if not d.is_finite() or abs(d.adjusted()) > MAX_DECIMAL_EXPONENT:
        raise InputValidationError("NON_FINITE_NUMBER", "JSON decimal literal out of finite safety bounds.")
    return d


def _no_duplicate_keys_hook(pairs: List[Tuple[str, Any]]) -> Dict[str, Any]:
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


def _check_json_depth_and_numbers(obj: Any, depth: int = 0) -> None:
    if depth > MAX_JSON_DEPTH:
        raise InputValidationError("JSON_DEPTH_EXCEEDED", f"JSON nesting exceeds {MAX_JSON_DEPTH} levels.")
    if isinstance(obj, dict):
        for k, v in obj.items():
            if isinstance(k, str):
                try:
                    k.encode("utf-8", errors="strict")
                except UnicodeEncodeError as exc:
                    raise InputValidationError("INVALID_UNICODE_SURROGATE", "JSON key contains lone UTF-16 surrogate.") from exc
            _check_json_depth_and_numbers(v, depth + 1)
    elif isinstance(obj, list):
        for v in obj:
            _check_json_depth_and_numbers(v, depth + 1)
    elif isinstance(obj, str):
        try:
            obj.encode("utf-8", errors="strict")
        except UnicodeEncodeError as exc:
            raise InputValidationError("INVALID_UNICODE_SURROGATE", "JSON string contains lone UTF-16 surrogate.") from exc
    elif isinstance(obj, (int, float, decimal.Decimal)) and not isinstance(obj, bool):
        if not is_finite_number(obj):
            raise InputValidationError("NON_FINITE_NUMBER", "JSON contains non-finite or overflowing numeric literal.")


def load_json_object(
    path: Path,
    max_bytes: int = MAX_INPUT_BYTES,
    root_dir: Optional[Path] = None,
    parse_exact_decimals: bool = False,
) -> Dict[str, Any]:
    """Load a UTF-8 JSON object rejecting duplicate keys, NaN/Inf, lone surrogates, oversized ints, and deep nesting."""
    text = read_text_bounded(path, max_bytes=max_bytes, root_dir=root_dir)
    try:
        kwargs: Dict[str, Any] = {
            "parse_constant": _reject_json_constant,
            "object_pairs_hook": _no_duplicate_keys_hook,
            "parse_int": _parse_bounded_int,
            "parse_float": _parse_exact_decimal if parse_exact_decimals else _parse_bounded_float,
        }
        data = json.loads(text, **kwargs)
    except InputValidationError:
        raise
    except (json.JSONDecodeError, RecursionError, ValueError) as exc:
        raise InputValidationError("INVALID_JSON", f"Malformed or unsafe JSON in {path.name}.") from exc
    if not isinstance(data, dict):
        raise InputValidationError("JSON_ROOT_NOT_OBJECT", "JSON root must be an object.")
    _check_json_depth_and_numbers(data, 0)
    return data


def smbus_crc8(payload: bytes, poly: int = 0x07, init: int = 0x00) -> int:
    """Compute standard SMBus CRC-8 (polynomial 0x07, init 0x00)."""
    crc = init & 0xFF
    for byte in payload:
        crc ^= byte
        for _ in range(8):
            if crc & 0x80:
                crc = ((crc << 1) ^ poly) & 0xFF
            else:
                crc = (crc << 1) & 0xFF
    return crc


def _to_frac_pt(p: Tuple[ExactCoord, ExactCoord]) -> Tuple[Fraction, Fraction]:
    return (Fraction(p[0]), Fraction(p[1]))


def segments_intersect_2d(
    a1: Tuple[ExactCoord, ExactCoord],
    a2: Tuple[ExactCoord, ExactCoord],
    b1: Tuple[ExactCoord, ExactCoord],
    b2: Tuple[ExactCoord, ExactCoord],
) -> bool:
    """Exact rational (Fraction) 2D closed segment intersection — zero float-tolerance blind spots."""
    p1, p2 = _to_frac_pt(a1), _to_frac_pt(a2)
    q1, q2 = _to_frac_pt(b1), _to_frac_pt(b2)

    def _orient(p: Tuple[Fraction, Fraction], q: Tuple[Fraction, Fraction], r: Tuple[Fraction, Fraction]) -> Fraction:
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])

    def _on_segment(p: Tuple[Fraction, Fraction], q: Tuple[Fraction, Fraction], r: Tuple[Fraction, Fraction]) -> bool:
        return (
            min(p[0], r[0]) <= q[0] <= max(p[0], r[0])
            and min(p[1], r[1]) <= q[1] <= max(p[1], r[1])
        )

    o1 = _orient(p1, p2, q1)
    o2 = _orient(p1, p2, q2)
    o3 = _orient(q1, q2, p1)
    o4 = _orient(q1, q2, p2)

    if ((o1 > 0 and o2 < 0) or (o1 < 0 and o2 > 0)) and ((o3 > 0 and o4 < 0) or (o3 < 0 and o4 > 0)):
        return True
    if o1 == 0 and _on_segment(p1, q1, p2):
        return True
    if o2 == 0 and _on_segment(p1, q2, p2):
        return True
    if o3 == 0 and _on_segment(q1, p1, q2):
        return True
    if o4 == 0 and _on_segment(q1, p2, q2):
        return True
    return False


def point_in_or_on_polygon_2d(point: Tuple[ExactCoord, ExactCoord], polygon: Sequence[Tuple[ExactCoord, ExactCoord]]) -> bool:
    """Exact rational (Fraction) 2D point-in-or-on simple polygon test (convex or concave)."""
    px, py = _to_frac_pt(point)
    fpoly = [_to_frac_pt(pt) for pt in polygon]
    n = len(fpoly)
    if n < 3:
        return False

    for i in range(n):
        x1, y1 = fpoly[i]
        x2, y2 = fpoly[(i + 1) % n]
        cross = (x2 - x1) * (py - y1) - (y2 - y1) * (px - x1)
        if cross == 0:
            if min(x1, x2) <= px <= max(x1, x2) and min(y1, y2) <= py <= max(y1, y2):
                return True

    inside = False
    for i in range(n):
        x1, y1 = fpoly[i]
        x2, y2 = fpoly[(i + 1) % n]
        if (y1 > py) != (y2 > py):
            x_intersect = x1 + (py - y1) * (x2 - x1) / (y2 - y1)
            if px < x_intersect:
                inside = not inside
    return inside


def validate_simple_polygon_2d(polygon: Sequence[Tuple[ExactCoord, ExactCoord]]) -> Optional[str]:
    """Exact rational check: reject degenerate zero-area, duplicate-vertex, or self-intersecting rings."""
    fpoly = [_to_frac_pt(pt) for pt in polygon]
    n = len(fpoly)
    if n < 3:
        return "polygon requires at least 3 vertices"

    for i in range(n):
        if fpoly[i] == fpoly[(i + 1) % n]:
            return f"consecutive duplicate vertex at index {i}"

    area2 = Fraction(0)
    for i in range(n):
        x1, y1 = fpoly[i]
        x2, y2 = fpoly[(i + 1) % n]
        area2 += x1 * y2 - x2 * y1
    if area2 == 0:
        return "degenerate zero-area polygon"

    for i in range(n):
        a1, a2 = polygon[i], polygon[(i + 1) % n]
        for j in range(i + 2, n):
            if i == 0 and j == n - 1:
                continue
            b1, b2 = polygon[j], polygon[(j + 1) % n]
            if segments_intersect_2d(a1, a2, b1, b2):
                return f"self-intersecting polygon edges ({i} and {j})"
    return None
