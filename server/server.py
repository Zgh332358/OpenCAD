"""
OpenCAD Studio MCP Server
开源 2D DXF (ezdxf) + 3D STEP/STL (build123d) 参数化 CAD 执行与质检引擎
"""

from __future__ import annotations

import json
import math
import os
import traceback
from pathlib import Path
from typing import Any

try:
    from mcp.server.mcpserver import MCPServer as _MCPServer
except ImportError:
    from mcp.server.fastmcp import FastMCP as _MCPServer

mcp = _MCPServer("open_cad_studio")


def _check_import(module_name: str) -> dict[str, Any]:
    try:
        mod = __import__(module_name)
        return {"installed": True, "version": getattr(mod, "__version__", "unknown")}
    except Exception as exc:
        return {"installed": False, "error": str(exc)}


@mcp.tool()
def cad_status() -> str:
    """检查 OpenCAD Studio 本地 Python 依赖状态（ezdxf / build123d / matplotlib）。"""
    status = {
        "server": "open_cad_studio",
        "dependencies": {
            "ezdxf": _check_import("ezdxf"),
            "build123d": _check_import("build123d"),
            "matplotlib": _check_import("matplotlib"),
        },
    }
    return json.dumps(status, ensure_ascii=False, indent=2)


def _add_rounded_rect_lwpolyline(msp, x0: float, y0: float, w: float, h: float, r: float, layer: str) -> None:
    """生成严格闭合的带圆角 LWPOLYLINE（激光切割 CAM 友好）。"""
    r = max(0.0, min(r, w / 2.0, h / 2.0))
    if r == 0.0:
        pts = [(x0, y0, 0), (x0 + w, y0, 0), (x0 + w, y0 + h, 0), (x0, y0 + h, 0)]
        msp.add_lwpolyline(pts, format="xyb", close=True, dxfattribs={"layer": layer})
        return
    bulge = math.tan(math.pi / 8.0)  # 90 度圆弧 bulge = tan(22.5°)
    pts = [
        (x0 + r, y0, 0.0),
        (x0 + w - r, y0, bulge),
        (x0 + w, y0 + r, 0.0),
        (x0 + w, y0 + h - r, bulge),
        (x0 + w - r, y0 + h, 0.0),
        (x0 + r, y0 + h, bulge),
        (x0, y0 + h - r, 0.0),
        (x0, y0 + r, bulge),
    ]
    msp.add_lwpolyline(pts, format="xyb", close=True, dxfattribs={"layer": layer})


@mcp.tool()
def cad_generate_2d_panel(
    output_dxf: str,
    width_mm: float = 200.0,
    height_mm: float = 120.0,
    corner_radius_mm: float = 8.0,
    mount_hole_dia_mm: float = 5.0,
    mount_hole_margin_mm: float = 12.0,
    cutouts_json: str = "[]",
    holes_json: str = "[]",
    note_text: str = "材质: 2mm 304不锈钢, 数量: 10件",
) -> str:
    """
    生成符合工业激光切割规范的 2D 面板 DXF（R2010 UTF-8 无乱码、闭合 LWPOLYLINE、原生 DIMENSION 标注、严格三层隔离）。
    - cutouts_json: 矩形开孔列表，例如 '[{"cx":100,"cy":70,"w":80,"h":50,"r":2}]'
    - holes_json: 圆孔列表，例如 '[{"cx":60,"cy":25,"d":16},{"cx":100,"cy":25,"d":16},{"cx":140,"cy":25,"d":16}]'
    """
    import ezdxf

    doc = ezdxf.new("R2010", setup=True)
    doc.header["$INSUNITS"] = 4  # mm
    doc.header["$MEASUREMENT"] = 1  # metric

    # 标准三层隔离
    doc.layers.add("CUT", color=1)   # 红色：仅切割轮廓
    doc.layers.add("DIM", color=3)   # 绿色：原生尺寸标注
    doc.layers.add("TEXT", color=7)  # 白色：说明文字

    msp = doc.modelspace()

    # 1. 外轮廓（闭合 LWPOLYLINE）
    _add_rounded_rect_lwpolyline(msp, 0.0, 0.0, width_mm, height_mm, corner_radius_mm, layer="CUT")

    # 2. 四角固定孔
    m = mount_hole_margin_mm
    r_m = mount_hole_dia_mm / 2.0
    corner_holes = [
        (m, m),
        (width_mm - m, m),
        (m, height_mm - m),
        (width_mm - m, height_mm - m),
    ]
    for cx, cy in corner_holes:
        msp.add_circle((cx, cy), radius=r_m, dxfattribs={"layer": "CUT"})

    # 3. 矩形开孔
    cutouts = json.loads(cutouts_json) if cutouts_json else []
    for c in cutouts:
        w_c, h_c, r_c = float(c["w"]), float(c["h"]), float(c.get("r", 0.0))
        x0 = float(c["cx"]) - w_c / 2.0
        y0 = float(c["cy"]) - h_c / 2.0
        _add_rounded_rect_lwpolyline(msp, x0, y0, w_c, h_c, r_c, layer="CUT")

    # 4. 额外圆孔
    holes = json.loads(holes_json) if holes_json else []
    for h in holes:
        msp.add_circle((float(h["cx"]), float(h["cy"])), radius=float(h["d"]) / 2.0, dxfattribs={"layer": "CUT"})

    # 5. 原生线性尺寸标注（显式 dimlfac=1.0 防 EZDXF 默认缩放100倍）
    dim_override = {
        "dimlfac": 1.0,
        "dimtxt": 3.5,
        "dimasz": 2.8,
        "dimclrd": 3,
        "dimclre": 3,
        "dimclrt": 3,
        "dimdec": 1,
    }
    dim_w = msp.add_linear_dim(
        base=(width_mm / 2.0, -18.0),
        p1=(0.0, 0.0),
        p2=(width_mm, 0.0),
        dimstyle="EZDXF",
        override=dim_override,
        dxfattribs={"layer": "DIM"},
    )
    dim_w.render()

    dim_h = msp.add_linear_dim(
        base=(-18.0, height_mm / 2.0),
        p1=(0.0, 0.0),
        p2=(0.0, height_mm),
        angle=90,
        dimstyle="EZDXF",
        override=dim_override,
        dxfattribs={"layer": "DIM"},
    )
    dim_h.render()

    # 6. 技术说明（TEXT 图层，UTF-8 无乱码，指定微软雅黑/黑体）
    if "CN_STYLE" not in doc.styles:
        doc.styles.add("CN_STYLE", font="msyh.ttc")
    if note_text:
        msp.add_text(
            note_text,
            height=4.0,
            dxfattribs={"layer": "TEXT", "style": "CN_STYLE", "color": 5, "insert": (width_mm, -34.0), "halign": 2, "align_point": (width_mm, -34.0)},
        )

    out_path = Path(output_dxf).resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    doc.saveas(str(out_path))

    return json.dumps(
        {
            "ok": True,
            "output_dxf": str(out_path),
            "dxf_version": doc.dxfversion,
            "summary": {
                "size_mm": [width_mm, height_mm],
                "corner_holes": len(corner_holes),
                "cutouts": len(cutouts),
                "extra_holes": len(holes),
            },
        },
        ensure_ascii=False,
        indent=2,
    )


@mcp.tool()
def cad_run_ezdxf_script(script: str, output_dxf: str) -> str:
    """
    执行自定义 Python ezdxf 脚本生成或批处理 2D DXF 图纸。
    脚本中可直接使用变量 `OUTPUT_DXF` 和 `ezdxf` 模块；如脚本未自行保存但定义了 `doc`，工具会自动保存至 `OUTPUT_DXF`。
    """
    import ezdxf

    out_path = Path(output_dxf).resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)

    ns: dict[str, Any] = {"ezdxf": ezdxf, "math": math, "OUTPUT_DXF": str(out_path)}
    try:
        exec(compile(script, "<ezdxf_script>", "exec"), ns, ns)
        if not out_path.exists() and "doc" in ns:
            ns["doc"].saveas(str(out_path))
        return json.dumps({"ok": out_path.exists(), "output_dxf": str(out_path)}, ensure_ascii=False, indent=2)
    except Exception:
        return json.dumps({"ok": False, "error": traceback.format_exc()}, ensure_ascii=False, indent=2)


@mcp.tool()
def cad_inspect_dxf(dxf_path: str, min_clearance_mm: float = 2.0) -> str:
    """
    2D DXF 工业质检工具：
    检查编码版本、$INSUNITS/$MEASUREMENT 单位声明、CUT 图层纯洁度、TEXT 对齐点完整性、
    原生 DIMENSION 标注使用情况、多段线闭合状态、孔位干涉与最小孔边距、外包尺寸。
    """
    import ezdxf
    from ezdxf import bbox

    p = Path(dxf_path).resolve()
    if not p.exists():
        return json.dumps({"ok": False, "error": f"File not found: {p}"}, ensure_ascii=False)

    doc = ezdxf.readfile(str(p))
    msp = doc.modelspace()

    warnings: list[str] = []
    layer_counts: dict[str, int] = {}
    cut_text_violations: list[str] = []
    open_cut_polylines = 0
    bad_text_alignments: list[str] = []
    dim_line_count = 0
    native_dim_count = 0
    cut_circles: list[tuple[float, float, float]] = []
    cut_entities = []

    if doc.dxfversion < "AC1021":
        warnings.append(f"DXF 版本为 {doc.dxfversion}（低于 R2007/AC1021），写入中文或特殊符号极易乱码。")

    insunits = doc.header.get("$INSUNITS", None)
    measurement = doc.header.get("$MEASUREMENT", None)
    if insunits != 4:
        warnings.append(f"缺失或错误的单位声明：$INSUNITS={insunits}（工业毫米图纸必须设为 4，否则导入 CAD 易发生 25.4 倍缩放错误）。")
    if measurement != 1:
        warnings.append(f"缺失或错误的公制声明：$MEASUREMENT={measurement}（公制图纸应设为 1）。")

    for e in msp:
        layer = e.dxf.layer
        etype = e.dxftype()
        layer_counts[layer] = layer_counts.get(layer, 0) + 1

        if layer.upper() in ("CUT", "VISIBLE") and etype in ("TEXT", "MTEXT", "DIMENSION", "LEADER"):
            cut_text_violations.append(f"{etype} on layer {layer}")

        if etype == "DIMENSION":
            native_dim_count += 1
        elif etype == "LINE" and layer.upper() == "DIM":
            dim_line_count += 1

        if etype == "TEXT":
            ha = int(e.dxf.get("halign", 0) or 0)
            va = int(e.dxf.get("valign", 0) or 0)
            ap = e.dxf.get("align_point", None)
            if (ha != 0 or va != 0) and ap is None:
                bad_text_alignments.append(f"'{e.dxf.text}' on {layer} (halign={ha}, valign={va}, align_point=None)")

        if layer.upper() == "CUT":
            cut_entities.append(e)
            if etype == "LWPOLYLINE" and not e.closed:
                open_cut_polylines += 1
            elif etype == "CIRCLE":
                cut_circles.append((float(e.dxf.center.x), float(e.dxf.center.y), float(e.dxf.radius)))

    if cut_text_violations:
        warnings.append(f"致命红线违规：切割层混入了 {len(cut_text_violations)} 个文字/标注实体：{cut_text_violations[:5]}")
    if open_cut_polylines > 0:
        warnings.append(f"发现 {open_cut_polylines} 条未闭合的 CUT 多段线，可能导致激光切割排版报错。")
    if bad_text_alignments:
        warnings.append(
            f"文字对齐规范违规：发现 {len(bad_text_alignments)} 个 TEXT 设置了 halign/valign 但缺失 align_point（组码 11/21），不同 CAD 打开会导致文字飘移：{bad_text_alignments[:5]}"
        )
    if dim_line_count >= 6 and native_dim_count == 0:
        warnings.append(
            f"假标注警告：DIM 图层存在 {dim_line_count} 条散线 LINE，但原生 DIMENSION 实体为 0（后期在 AutoCAD 中改尺寸无法关联更新，且极易压线）。"
        )

    shx_styles = [
        f"{st.dxf.name}({st.dxf.font}/{st.dxf.bigfont})"
        for st in doc.styles
        if ".shx" in str(st.dxf.get("font", "")).lower() or ".shx" in str(st.dxf.get("bigfont", "")).lower()
    ]
    if shx_styles:
        warnings.append(
            f"字体兼容警告：检测到 .shx 形字体样式 {shx_styles}，在 ShareCAD 等网页看图器中易出现中文方框或基线漂移骑线，建议改用 TrueType 字体（msyh.ttc / simhei.ttf）。"
        )

    # 孔位间干涉与最小壁厚检查
    min_hole_wall = None
    for i in range(len(cut_circles)):
        x1, y1, r1 = cut_circles[i]
        for j in range(i + 1, len(cut_circles)):
            x2, y2, r2 = cut_circles[j]
            wall = math.hypot(x2 - x1, y2 - y1) - (r1 + r2)
            if min_hole_wall is None or wall < min_hole_wall:
                min_hole_wall = wall
            if wall < min_clearance_mm:
                warnings.append(
                    f"孔位干涉/薄壁警告：圆孔({x1:.1f},{y1:.1f},R{r1:.1f}) 与 ({x2:.1f},{y2:.1f},R{r2:.1f}) 净间距仅 {wall:.2f}mm (< {min_clearance_mm}mm)"
                )

    # 孔到外轮廓边界最小边距检查
    min_edge_margin = None
    cut_extents = bbox.extents(cut_entities) if cut_entities else None
    if cut_extents and cut_extents.has_data:
        for cx, cy, r in cut_circles:
            margins = [
                (cx - r) - cut_extents.extmin.x,
                cut_extents.extmax.x - (cx + r),
                (cy - r) - cut_extents.extmin.y,
                cut_extents.extmax.y - (cy + r),
            ]
            m = min(margins)
            if min_edge_margin is None or m < min_edge_margin:
                min_edge_margin = m
            if m < min_clearance_mm:
                warnings.append(
                    f"孔边距过小警告：圆孔({cx:.1f},{cy:.1f},R{r:.1f}) 距外边界仅 {m:.2f}mm (< {min_clearance_mm}mm)"
                )

    extents = bbox.extents(msp)
    bbox_info = None
    if extents.has_data:
        bbox_info = {
            "min": [round(extents.extmin.x, 3), round(extents.extmin.y, 3)],
            "max": [round(extents.extmax.x, 3), round(extents.extmax.y, 3)],
            "size_mm": [round(extents.size.x, 3), round(extents.size.y, 3)],
        }

    return json.dumps(
        {
            "ok": True,
            "passed": len(warnings) == 0,
            "dxf_version": doc.dxfversion,
            "insunits": doc.header.get("$INSUNITS", None),
            "layer_entity_counts": layer_counts,
            "geometry_clearance_mm": {
                "checked_circles": len(cut_circles),
                "min_hole_to_hole_wall": round(min_hole_wall, 3) if min_hole_wall is not None else None,
                "min_hole_to_edge_margin": round(min_edge_margin, 3) if min_edge_margin is not None else None,
            },
            "bounding_box": bbox_info,
            "warnings": warnings,
        },
        ensure_ascii=False,
        indent=2,
    )


@mcp.tool()
def cad_clean_dxf(input_dxf: str, output_dxf: str) -> str:
    """
    一键旧图洗图工具（绝不覆盖原图）：
    1. 升级 DXF 至 R2010 (AC1024) 解决老版本中文/符号编码问题；
    2. 将误留在 CUT/0 层的文字/标注自动迁移到 TEXT/DIM 图层；
    3. 自动剔除零长度退化线段与完全重合的重复 LINE（防激光切割重复烧边）。
    """
    import ezdxf

    src = Path(input_dxf).resolve()
    dst = Path(output_dxf).resolve()
    if not src.exists():
        return json.dumps({"ok": False, "error": f"File not found: {src}"}, ensure_ascii=False)
    if src == dst:
        return json.dumps({"ok": False, "error": "禁止覆盖原图，请指定新的 output_dxf 路径（如 *_cleaned.dxf）。"}, ensure_ascii=False)

    old_doc = ezdxf.readfile(str(src))
    orig_ver = old_doc.dxfversion
    if orig_ver < "AC1024":
        doc = ezdxf.new("R2010", setup=True)
        doc.header["$INSUNITS"] = old_doc.header.get("$INSUNITS", 4)
        doc.header["$MEASUREMENT"] = old_doc.header.get("$MEASUREMENT", 1)
        for layer in old_doc.layers:
            if layer.dxf.name not in doc.layers:
                doc.layers.add(layer.dxf.name, color=layer.dxf.color)
        from ezdxf.addons import Importer
        importer = Importer(old_doc, doc)
        importer.import_modelspace()
        importer.finalize()
    else:
        doc = old_doc

    for lname, lcolor in [("CUT", 1), ("DIM", 3), ("TEXT", 7)]:
        if lname not in doc.layers:
            doc.layers.add(lname, color=lcolor)

    msp = doc.modelspace()
    # 强制补齐公制毫米单位声明
    doc.header["$INSUNITS"] = 4
    doc.header["$MEASUREMENT"] = 1

    migrated_text = 0
    migrated_dim = 0
    fixed_text_align = 0
    removed_zero_lines = 0
    removed_dup_lines = 0
    seen_lines: set[tuple[str, tuple[float, float], tuple[float, float]]] = set()
    to_delete = []

    for e in list(msp):
        etype = e.dxftype()
        layer = e.dxf.layer
        if layer.upper() in ("CUT", "0"):
            if etype in ("TEXT", "MTEXT"):
                e.dxf.layer = "TEXT"
                migrated_text += 1
            elif etype in ("DIMENSION", "LEADER"):
                e.dxf.layer = "DIM"
                migrated_dim += 1

        if etype == "TEXT":
            ha = int(e.dxf.get("halign", 0) or 0)
            va = int(e.dxf.get("valign", 0) or 0)
            if (ha != 0 or va != 0) and e.dxf.get("align_point", None) is None:
                e.dxf.align_point = e.dxf.insert
                fixed_text_align += 1

        if etype == "LINE":
            p1 = (round(float(e.dxf.start.x), 4), round(float(e.dxf.start.y), 4))
            p2 = (round(float(e.dxf.end.x), 4), round(float(e.dxf.end.y), 4))
            if p1 == p2:
                to_delete.append(e)
                removed_zero_lines += 1
                continue
            key = (e.dxf.layer.upper(), min(p1, p2), max(p1, p2))
            if key in seen_lines:
                to_delete.append(e)
                removed_dup_lines += 1
            else:
                seen_lines.add(key)

    for e in to_delete:
        msp.delete_entity(e)

    dst.parent.mkdir(parents=True, exist_ok=True)
    doc.saveas(str(dst))

    return json.dumps(
        {
            "ok": True,
            "input_dxf": str(src),
            "output_dxf": str(dst),
            "version_upgrade": f"{orig_ver} -> {doc.dxfversion}",
            "cleanup_stats": {
                "migrated_text_to_TEXT": migrated_text,
                "migrated_dim_to_DIM": migrated_dim,
                "fixed_missing_text_align_point": fixed_text_align,
                "removed_zero_length_lines": removed_zero_lines,
                "removed_duplicate_lines": removed_dup_lines,
            },
        },
        ensure_ascii=False,
        indent=2,
    )


@mcp.tool()
def cad_bom_stats(dxf_path: str, cut_layer: str = "CUT") -> str:
    """
    2D 工程算量与激光切割报价统计工具：
    自动统计指定切割层的所有圆孔（按直径分组计数）、总切割路径长度（mm / m）与预估穿孔次数。
    """
    import ezdxf

    p = Path(dxf_path).resolve()
    if not p.exists():
        return json.dumps({"ok": False, "error": f"File not found: {p}"}, ensure_ascii=False)

    doc = ezdxf.readfile(str(p))
    msp = doc.modelspace()

    hole_groups: dict[str, int] = {}
    total_cut_mm = 0.0
    pierce_count = 0
    entity_breakdown: dict[str, int] = {}

    def _lwpoly_len(pl) -> float:
        pts = list(pl.get_points("xyb"))
        if len(pts) < 2:
            return 0.0
        n = len(pts)
        segs = n if pl.closed else n - 1
        length = 0.0
        for i in range(segs):
            x1, y1, bulge = pts[i]
            x2, y2, _ = pts[(i + 1) % n]
            chord = math.hypot(x2 - x1, y2 - y1)
            if abs(bulge) < 1e-9 or chord < 1e-9:
                length += chord
            else:
                theta = 4.0 * math.atan(abs(bulge))
                radius = chord / (2.0 * math.sin(theta / 2.0))
                length += radius * theta
        return length

    for e in msp:
        if e.dxf.layer.upper() != cut_layer.upper():
            continue
        etype = e.dxftype()
        entity_breakdown[etype] = entity_breakdown.get(etype, 0) + 1

        if etype == "CIRCLE":
            r = float(e.dxf.radius)
            dia_key = f"Ø{round(2.0 * r, 2)}mm"
            hole_groups[dia_key] = hole_groups.get(dia_key, 0) + 1
            total_cut_mm += 2.0 * math.pi * r
            pierce_count += 1
        elif etype == "LINE":
            total_cut_mm += math.hypot(
                float(e.dxf.end.x) - float(e.dxf.start.x),
                float(e.dxf.end.y) - float(e.dxf.start.y),
            )
            pierce_count += 1
        elif etype == "ARC":
            r = float(e.dxf.radius)
            span = (float(e.dxf.end_angle) - float(e.dxf.start_angle)) % 360.0
            if span == 0.0:
                span = 360.0
            total_cut_mm += r * math.radians(span)
        elif etype == "LWPOLYLINE":
            total_cut_mm += _lwpoly_len(e)
            pierce_count += 1

    return json.dumps(
        {
            "ok": True,
            "dxf_path": str(p),
            "target_layer": cut_layer,
            "hole_bom": hole_groups,
            "entity_breakdown": entity_breakdown,
            "total_cut_length_mm": round(total_cut_mm, 2),
            "total_cut_length_m": round(total_cut_mm / 1000.0, 4),
            "estimated_pierce_count": pierce_count,
        },
        ensure_ascii=False,
        indent=2,
    )


@mcp.tool()
def cad_render_dxf_preview(dxf_path: str, output_png: str, dpi: int = 200) -> str:
    """将 DXF 图纸渲染为高清白底 PNG 预览图，供大模型和用户目视检验。"""
    import ezdxf
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False
    from ezdxf.addons.drawing import Frontend, RenderContext
    from ezdxf.addons.drawing.config import BackgroundPolicy, Configuration
    from ezdxf.addons.drawing.matplotlib import MatplotlibBackend

    in_path = Path(dxf_path).resolve()
    out_path = Path(output_png).resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)

    doc = ezdxf.readfile(str(in_path))
    msp = doc.modelspace()

    fig = plt.figure(figsize=(10, 7), dpi=dpi)
    ax = fig.add_axes([0.04, 0.04, 0.92, 0.92])
    ctx = RenderContext(doc)
    out = MatplotlibBackend(ax)
    cfg = Configuration(background_policy=BackgroundPolicy.WHITE)
    Frontend(ctx, out, config=cfg).draw_layout(msp, finalize=True)
    ax.set_facecolor("white")
    fig.patch.set_facecolor("white")
    fig.savefig(str(out_path), dpi=dpi, bbox_inches="tight", facecolor="white")
    plt.close(fig)

    return json.dumps({"ok": True, "output_png": str(out_path)}, ensure_ascii=False, indent=2)


@mcp.tool()
def cad_run_build123d_script(script: str, output_step: str, output_stl: str = "") -> str:
    """
    执行参数化 Build123d 脚本，导出工业标准 .step（及可选 .stl），并返回真实外包尺寸与体积。
    脚本必须将最终实体赋值给变量 `result`（BuildPart / Solid / Compound）。
    """
    import build123d as b3d

    step_path = Path(output_step).resolve()
    step_path.parent.mkdir(parents=True, exist_ok=True)

    ns: dict[str, Any] = {"b3d": b3d, "math": math}
    try:
        exec(compile(script, "<build123d_script>", "exec"), ns, ns)
        if "result" not in ns:
            return json.dumps({"ok": False, "error": "脚本未定义最终变量 `result`。"}, ensure_ascii=False)

        shape = ns["result"]
        if hasattr(shape, "part"):
            shape = shape.part

        b3d.export_step(shape, str(step_path))
        stl_saved = None
        if output_stl:
            stl_path = Path(output_stl).resolve()
            stl_path.parent.mkdir(parents=True, exist_ok=True)
            b3d.export_stl(shape, str(stl_path))
            stl_saved = str(stl_path)

        bb = shape.bounding_box()
        vol_cm3 = round(float(shape.volume) / 1000.0, 4) if hasattr(shape, "volume") else None
        raw_valid = getattr(shape, "is_valid", True)
        is_valid = bool(raw_valid() if callable(raw_valid) else raw_valid)

        return json.dumps(
            {
                "ok": True,
                "output_step": str(step_path),
                "output_stl": stl_saved,
                "is_valid": is_valid,
                "volume_cm3": vol_cm3,
                "bounding_box_mm": {
                    "size_xyz": [round(bb.size.X, 3), round(bb.size.Y, 3), round(bb.size.Z, 3)],
                    "min_xyz": [round(bb.min.X, 3), round(bb.min.Y, 3), round(bb.min.Z, 3)],
                    "max_xyz": [round(bb.max.X, 3), round(bb.max.Y, 3), round(bb.max.Z, 3)],
                },
            },
            ensure_ascii=False,
            indent=2,
        )
    except Exception:
        return json.dumps({"ok": False, "error": traceback.format_exc()}, ensure_ascii=False, indent=2)


@mcp.tool()
def cad_render_step_preview(step_or_stl_path: str, output_png: str, dpi: int = 160) -> str:
    """
    将 3D .step 或 .stl 渲染为 4 宫格高清多视角工程预览图（等轴测 + 主视 + 俯视 + 侧视），供大模型和用户目视检验 3D 几何。
    """
    import build123d as b3d
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False
    from mpl_toolkits.mplot3d.art3d import Poly3DCollection

    in_path = Path(step_or_stl_path).resolve()
    out_path = Path(output_png).resolve()
    if not in_path.exists():
        return json.dumps({"ok": False, "error": f"File not found: {in_path}"}, ensure_ascii=False)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    ext = in_path.suffix.lower()
    if ext in (".step", ".stp"):
        shape = b3d.import_step(str(in_path))
    elif ext == ".stl":
        shape = b3d.import_stl(str(in_path))
    else:
        return json.dumps({"ok": False, "error": f"Unsupported 3D format: {ext}"}, ensure_ascii=False)

    verts, tris = shape.tessellate(tolerance=0.25)
    pts = [(float(v.X), float(v.Y), float(v.Z)) for v in verts]
    faces = [[pts[i], pts[j], pts[k]] for (i, j, k) in tris]

    bb = shape.bounding_box()
    cx = (bb.min.X + bb.max.X) / 2.0
    cy = (bb.min.Y + bb.max.Y) / 2.0
    cz = (bb.min.Z + bb.max.Z) / 2.0
    span = max(bb.size.X, bb.size.Y, bb.size.Z, 1.0) * 0.62

    views = [
        ("Isometric (等轴测)", 25, -45),
        ("Front (主视 -Y)", 0, -90),
        ("Top (俯视 +Z)", 90, -90),
        ("Right (右视 +X)", 0, 0),
    ]

    fig = plt.figure(figsize=(11, 9), dpi=dpi)
    fig.suptitle(
        f"3D Preview: {in_path.name}  |  Size: {bb.size.X:.1f} x {bb.size.Y:.1f} x {bb.size.Z:.1f} mm",
        fontsize=12,
        fontweight="bold",
    )

    for idx, (title, elev, azim) in enumerate(views, start=1):
        ax = fig.add_subplot(2, 2, idx, projection="3d")
        poly = Poly3DCollection(faces, facecolor="#60A5FA", edgecolor="#1E3A8A", linewidths=0.2, alpha=0.92)
        ax.add_collection3d(poly)
        ax.set_xlim(cx - span, cx + span)
        ax.set_ylim(cy - span, cy + span)
        ax.set_zlim(cz - span, cz + span)
        ax.set_box_aspect((1, 1, 1))
        ax.view_init(elev=elev, azim=azim)
        ax.set_title(title, fontsize=10)
        ax.set_xlabel("X", fontsize=8)
        ax.set_ylabel("Y", fontsize=8)
        ax.set_zlabel("Z", fontsize=8)
        ax.tick_params(labelsize=7)

    plt.tight_layout(rect=[0, 0, 1, 0.95])
    fig.savefig(str(out_path), dpi=dpi, facecolor="white")
    plt.close(fig)

    return json.dumps(
        {
            "ok": True,
            "output_png": str(out_path),
            "triangles": len(faces),
            "bounding_box_mm": [round(bb.size.X, 2), round(bb.size.Y, 2), round(bb.size.Z, 2)],
        },
        ensure_ascii=False,
        indent=2,
    )


if __name__ == "__main__":
    mcp.run()
