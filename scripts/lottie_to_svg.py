#!/usr/bin/env python3
"""Compile a 16Personalities shape-layer Lottie JSON into a pure zero-JS SMIL animated SVG."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Callable


def _fmt(v: float) -> str:
    s = f"{v:.2f}".rstrip("0").rstrip(".")
    return "0" if s in ("", "-0") else s


def _clamp01(v: float) -> float:
    return 0.0 if v < 0.0 else (1.0 if v > 1.0 else v)


def _rgb_hex(rgba: list[float]) -> str:
    r = max(0, min(255, round(rgba[0] * 255)))
    g = max(0, min(255, round(rgba[1] * 255)))
    b = max(0, min(255, round(rgba[2] * 255)))
    return f"#{r:02x}{g:02x}{b:02x}"


def _bezier_to_d(shape: dict[str, Any]) -> str:
    verts = shape["v"]
    ins = shape["i"]
    outs = shape["o"]
    closed = bool(shape.get("c", False))
    n = len(verts)
    if n == 0:
        return ""

    parts = [f"M{_fmt(verts[0][0])},{_fmt(verts[0][1])}"]
    for k in range(n - 1):
        c1x = verts[k][0] + outs[k][0]
        c1y = verts[k][1] + outs[k][1]
        c2x = verts[k + 1][0] + ins[k + 1][0]
        c2y = verts[k + 1][1] + ins[k + 1][1]
        ex = verts[k + 1][0]
        ey = verts[k + 1][1]
        parts.append(f"C{_fmt(c1x)},{_fmt(c1y)} {_fmt(c2x)},{_fmt(c2y)} {_fmt(ex)},{_fmt(ey)}")
    if closed and n > 1:
        c1x = verts[-1][0] + outs[-1][0]
        c1y = verts[-1][1] + outs[-1][1]
        c2x = verts[0][0] + ins[0][0]
        c2y = verts[0][1] + ins[0][1]
        parts.append(f"C{_fmt(c1x)},{_fmt(c1y)} {_fmt(c2x)},{_fmt(c2y)} {_fmt(verts[0][0])},{_fmt(verts[0][1])}Z")
    return "".join(parts)


def _extract_scalar(v: Any, default: float) -> float:
    if isinstance(v, list):
        return float(v[0]) if v else default
    if v is None:
        return default
    return float(v)


def _build_smil_attrs(
    kfs: list[dict[str, Any]],
    val_fn: Callable[[Any], str],
    total_frames: float,
    dur_s: float,
) -> dict[str, str]:
    # Normalize Lottie keyframes into (t, formatted_val, spline_or_hold)
    raw_pts: list[tuple[float, str, tuple[float, float, float, float] | None, bool]] = []
    for idx, kf in enumerate(kfs):
        t = float(kf.get("t", 0.0))
        if "s" in kf:
            s_val = val_fn(kf["s"])
        elif idx > 0 and "e" in kfs[idx - 1]:
            s_val = val_fn(kfs[idx - 1]["e"])
        else:
            continue

        is_hold = bool(kf.get("h"))
        spline = None
        if not is_hold and "o" in kf and "i" in kf:
            ox = _clamp01(_extract_scalar(kf["o"].get("x"), 0.0))
            oy = _clamp01(_extract_scalar(kf["o"].get("y"), 0.0))
            ix = _clamp01(_extract_scalar(kf["i"].get("x"), 1.0))
            iy = _clamp01(_extract_scalar(kf["i"].get("y"), 1.0))
            spline = (ox, oy, ix, iy)
        raw_pts.append((t, s_val, spline, is_hold))

    if not raw_pts:
        return {}

    # If every segment is a hold keyframe, use crisp discrete SMIL animation
    if all(p[3] for p in raw_pts[:-1]) and any(p[3] for p in raw_pts):
        times = []
        vals = []
        if raw_pts[0][0] > 0:
            times.append(0.0)
            vals.append(raw_pts[0][1])
        for t, v, _, _ in raw_pts:
            nt = _clamp01(t / total_frames)
            if vals and vals[-1] == v:
                continue
            if times and nt <= times[-1]:
                nt = min(1.0, times[-1] + 0.0001)
            times.append(nt)
            vals.append(v)
        return {
            "dur": f"{_fmt(dur_s)}s",
            "repeatCount": "indefinite",
            "calcMode": "discrete",
            "values": ";".join(vals),
            "keyTimes": ";".join(f"{t:.5f}".rstrip("0").rstrip(".") or "0" for t in times),
        }

    # Build spline keyTimes (strictly starting at 0 and ending at 1)
    times: list[float] = []
    vals: list[str] = []
    splines: list[str] = []

    def push(nt: float, val: str, sp: str | None = None):
        if times:
            nt = max(nt, times[-1] + 0.0001)
            nt = min(1.0, nt)
            splines.append(sp or "0 0 1 1")
        times.append(nt)
        vals.append(val)

    first_t, first_v, _, _ = raw_pts[0]
    if first_t > 0:
        push(0.0, first_v)

    for idx, (t, v, sp, is_hold) in enumerate(raw_pts):
        nt = _clamp01(t / total_frames)
        if idx == 0:
            if not times:
                push(0.0, v)
            else:
                push(nt, v, "0 0 1 1")
        else:
            prev_t, prev_v, prev_sp, prev_hold = raw_pts[idx - 1]
            if prev_hold:
                push(max(times[-1] + 0.0001, nt - 0.0002), prev_v, "0 0 1 1")
                push(nt, v, "0 0 1 1")
            else:
                sp_str = (
                    f"{_fmt(prev_sp[0])} {_fmt(prev_sp[1])} {_fmt(prev_sp[2])} {_fmt(prev_sp[3])}"
                    if prev_sp
                    else "0 0 1 1"
                )
                push(nt, v, sp_str)

    if times[-1] < 1.0:
        push(1.0, vals[-1], "0 0 1 1")
    else:
        times[-1] = 1.0

    return {
        "dur": f"{_fmt(dur_s)}s",
        "repeatCount": "indefinite",
        "calcMode": "spline",
        "values": ";".join(vals),
        "keyTimes": ";".join(f"{t:.5f}".rstrip("0").rstrip(".") or "0" for t in times),
        "keySplines": ";".join(splines),
    }


def _attr_str(attrs: dict[str, str]) -> str:
    return " ".join(f'{k}="{v}"' for k, v in attrs.items())


def _wrap_transform(
    content: str,
    ks: dict[str, Any],
    total_frames: float,
    dur_s: float,
    layer_ip: float | None = None,
    layer_op: float | None = None,
) -> str:
    """Wrap content in nested <g> elements applying Lottie transform: T(p) * R(r) * S(s) * T(-a) and opacity."""
    out = content

    # 1. Innermost: Anchor -a (static)
    a_prop = ks.get("a", {})
    a_val = a_prop.get("k", [0, 0]) if isinstance(a_prop, dict) else [0, 0]
    ax, ay = float(a_val[0]), float(a_val[1])
    if abs(ax) > 1e-4 or abs(ay) > 1e-4:
        out = f'<g transform="translate({_fmt(-ax)},{_fmt(-ay)})">{out}</g>'

    # 2. Scale s (percent -> factor)
    s_prop = ks.get("s", {})
    if isinstance(s_prop, dict) and s_prop.get("a") == 1:
        smil = _build_smil_attrs(
            s_prop["k"],
            lambda v: f"{_fmt(v[0] / 100.0)} {_fmt(v[1] / 100.0)}",
            total_frames,
            dur_s,
        )
        init_s = smil["values"].split(";")[0]
        anim = f'<animateTransform attributeName="transform" type="scale" {_attr_str(smil)}/>'
        out = f'<g transform="scale({init_s})">{anim}{out}</g>'
    elif isinstance(s_prop, dict):
        sv = s_prop.get("k", [100, 100])
        sx, sy = float(sv[0]) / 100.0, float(sv[1]) / 100.0
        if abs(sx - 1.0) > 1e-4 or abs(sy - 1.0) > 1e-4:
            out = f'<g transform="scale({_fmt(sx)},{_fmt(sy)})">{out}</g>'

    # 3. Rotate r (degrees)
    r_prop = ks.get("r", {})
    if isinstance(r_prop, dict) and r_prop.get("a") == 1:
        smil = _build_smil_attrs(
            r_prop["k"],
            lambda v: _fmt(v[0] if isinstance(v, list) else float(v)),
            total_frames,
            dur_s,
        )
        init_r = smil["values"].split(";")[0]
        anim = f'<animateTransform attributeName="transform" type="rotate" {_attr_str(smil)}/>'
        out = f'<g transform="rotate({init_r})">{anim}{out}</g>'
    elif isinstance(r_prop, dict):
        rv = float(r_prop.get("k", 0.0))
        if abs(rv) > 1e-4:
            out = f'<g transform="rotate({_fmt(rv)})">{out}</g>'

    # 4. Translate p
    p_prop = ks.get("p", {})
    if isinstance(p_prop, dict) and p_prop.get("a") == 1:
        smil = _build_smil_attrs(
            p_prop["k"],
            lambda v: f"{_fmt(v[0])} {_fmt(v[1])}",
            total_frames,
            dur_s,
        )
        init_p = smil["values"].split(";")[0]
        anim = f'<animateTransform attributeName="transform" type="translate" {_attr_str(smil)}/>'
        out = f'<g transform="translate({init_p})">{anim}{out}</g>'
    elif isinstance(p_prop, dict):
        pv = p_prop.get("k", [0, 0])
        px, py = float(pv[0]), float(pv[1])
        if abs(px) > 1e-4 or abs(py) > 1e-4:
            out = f'<g transform="translate({_fmt(px)},{_fmt(py)})">{out}</g>'

    # 5. Opacity o
    o_prop = ks.get("o", {})
    if isinstance(o_prop, dict) and o_prop.get("a") == 1:
        smil = _build_smil_attrs(
            o_prop["k"],
            lambda v: _fmt((v[0] if isinstance(v, list) else float(v)) / 100.0),
            total_frames,
            dur_s,
        )
        init_o = smil["values"].split(";")[0]
        anim = f'<animate attributeName="opacity" {_attr_str(smil)}/>'
        out = f'<g opacity="{init_o}">{anim}{out}</g>'
    elif isinstance(o_prop, dict):
        ov = float(o_prop.get("k", 100.0)) / 100.0
        if ov < 0.999:
            out = f'<g opacity="{_fmt(ov)}">{out}</g>'

    # 6. Layer in-point / out-point visibility gating (e.g. blink eyelid frames)
    if layer_ip is not None and layer_op is not None:
        if layer_ip > 0 or layer_op < total_frames:
            t_in = _clamp01(layer_ip / total_frames)
            t_out = _clamp01(layer_op / total_frames)
            times = []
            vals = []
            if t_in > 0:
                times.append("0")
                vals.append("0")
            times.append(f"{t_in:.5f}".rstrip("0").rstrip(".") or "0")
            vals.append("1")
            if t_out < 1.0:
                times.append(f"{t_out:.5f}".rstrip("0").rstrip(".") or "0")
                vals.append("0")
            anim = (
                f'<animate attributeName="opacity" dur="{_fmt(dur_s)}s" repeatCount="indefinite" '
                f'calcMode="discrete" values="{";".join(vals)}" keyTimes="{";".join(times)}"/>'
            )
            out = f'<g opacity="{vals[0]}">{anim}{out}</g>'

    return out


def _render_shape_items(items: list[dict[str, Any]], total_frames: float, dur_s: float) -> str:
    if not items:
        return ""

    tr = next((it for it in items if it.get("ty") == "tr"), None)
    fl = next((it for it in items if it.get("ty") == "fl"), None)
    st = next((it for it in items if it.get("ty") == "st"), None)

    paint_attrs = []
    if fl:
        paint_attrs.append(f'fill="{_rgb_hex(fl["c"]["k"])}"')
        fop = float(fl.get("o", {}).get("k", 100)) / 100.0
        if fop < 0.999:
            paint_attrs.append(f'fill-opacity="{_fmt(fop)}"')
        if fl.get("r") == 2:
            paint_attrs.append('fill-rule="evenodd"')
    else:
        paint_attrs.append('fill="none"')

    if st:
        paint_attrs.append(f'stroke="{_rgb_hex(st["c"]["k"])}"')
        paint_attrs.append(f'stroke-width="{_fmt(float(st.get("w", {}).get("k", 1)))}"')
        sop = float(st.get("o", {}).get("k", 100)) / 100.0
        if sop < 0.999:
            paint_attrs.append(f'stroke-opacity="{_fmt(sop)}"')
        lc_map = {1: "butt", 2: "round", 3: "square"}
        lj_map = {1: "miter", 2: "round", 3: "bevel"}
        paint_attrs.append(f'stroke-linecap="{lc_map.get(st.get("lc", 1), "butt")}"')
        paint_attrs.append(f'stroke-linejoin="{lj_map.get(st.get("lj", 1), "miter")}"')

    paint_str = " ".join(paint_attrs)

    parts = []
    # Draw sub-items back-to-front (reverse Lottie order)
    for it in reversed(items):
        ty = it.get("ty")
        if ty == "gr":
            parts.append(_render_shape_items(it.get("it", []), total_frames, dur_s))
        elif ty == "sh":
            ks = it.get("ks", {})
            if ks.get("a") == 1:
                smil = _build_smil_attrs(
                    ks["k"],
                    lambda v: _bezier_to_d(v[0] if isinstance(v, list) else v),
                    total_frames,
                    dur_s,
                )
                init_d = smil["values"].split(";")[0]
                anim = f'<animate attributeName="d" {_attr_str(smil)}/>'
                parts.append(f'<path {paint_str} d="{init_d}">{anim}</path>')
            else:
                d_str = _bezier_to_d(ks["k"])
                parts.append(f'<path {paint_str} d="{d_str}"/>')

    body = "".join(parts)
    if tr:
        body = _wrap_transform(body, tr, total_frames, dur_s)
    return body


def compile_lottie_to_svg(lottie: dict[str, Any]) -> str:
    w = lottie["w"]
    h = lottie["h"]
    fr = float(lottie.get("fr", 25))
    ip = float(lottie.get("ip", 0))
    op = float(lottie.get("op", 90))
    total_frames = op - ip
    dur_s = total_frames / fr

    layers = lottie.get("layers", [])
    by_ind = {L["ind"]: L for L in layers if "ind" in L}

    rendered_layers = []
    # Paint layers back-to-front (reverse order of Lottie layers array)
    for layer in reversed(layers):
        if layer.get("hd"):
            continue
        if layer.get("ty") != 4:
            continue

        body = _render_shape_items(layer.get("shapes", []), total_frames, dur_s)
        # Apply this layer's own transform + ip/op visibility
        body = _wrap_transform(
            body,
            layer.get("ks", {}),
            total_frames,
            dur_s,
            layer_ip=float(layer.get("ip", 0)),
            layer_op=float(layer.get("op", total_frames)),
        )
        # Apply parent transforms up the ancestor chain (transforms only, not parent opacity)
        parent_id = layer.get("parent")
        seen = {layer.get("ind")}
        while parent_id is not None and parent_id in by_ind and parent_id not in seen:
            seen.add(parent_id)
            parent = by_ind[parent_id]
            p_ks = {k: v for k, v in parent.get("ks", {}).items() if k != "o"}
            body = _wrap_transform(body, p_ks, total_frames, dur_s)
            parent_id = parent.get("parent")

        rendered_layers.append(body)

    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">\n'
        + "\n".join(rendered_layers)
        + "\n</svg>\n"
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Compile Lottie JSON to pure SMIL animated SVG.")
    parser.add_argument("--input", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()

    lottie = json.loads(Path(args.input).read_text(encoding="utf-8"))
    svg = compile_lottie_to_svg(lottie)
    out = Path(args.output)
    out.write_text(svg, encoding="utf-8")
    print(f"Compiled {out} ({len(svg)} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
