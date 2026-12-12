---
name: cad-2d-dxf
description: 2D 工程制图（DXF R2010 UTF-8）、激光切割面板、机械三视图（国标第一角画法）、旧图洗图与图层规范质检。当用户需要生成、修改、检查或预览 2D CAD 图纸（.dxf）时使用。
---

# 2D 工程制图与 DXF 规范工作流

## 1. 标准作业流程
1. **明确参数与红线**：提取外轮廓尺寸、圆角、孔位坐标/孔径、公差与材质说明，全部定义为顶部参数变量。
2. **生成规范 DXF**：
   - 标准面板/钣金件：优先调用 `cad_generate_2d_panel`（内置防乱码、闭合 `LWPOLYLINE`、原生 `DIMENSION` 标注与孔位干涉预检）。
   - 自定义 2D 图纸或三视图：调用 `cad_run_ezdxf_script`，严格使用 `ezdxf.new("R2010")` 并设置 `$INSUNITS = 4`（mm）。
3. **自动质检（必做）**：调用 `cad_inspect_dxf` 核对并确保 `passed == True`：
   - DXF 版本 ≥ `AC1024`（R2010），且已写入 `$INSUNITS = 4`、`$MEASUREMENT = 1`；
   - `CUT` / `VISIBLE` 图层零文字/标注混入，无孔位干涉；
   - 所有 `TEXT` 无漏写 `align_point` 违规，标注使用原生 `DIMENSION`（避免散线假标注）。
4. **真图视觉自检（必做 — 严禁手画 SVG 伪预览）**：
   - **严禁单独编写 SVG / HTML / matplotlib 绘图脚本充当预览图**；必须调用 `cad_render_dxf_preview(dxf_path)` 直接解析并渲染真实 `.dxf` 文件为 PNG，再目视核对标题栏不骑线、文字不压线、三视图严格“长对正、高平齐、宽相等”。

## 2. 工业制图防坑清单
- **杜绝乱码与网页字体漂移**：严禁使用 `R2000 (AC1015)`；严禁使用 `isocp.shx` / `gbcbig.shx`（ShareCAD 无 `.shx` 字库会导致基线漂移骑线），中文字体统一使用 TrueType（`msyh.ttc` / `simhei.ttf`）；直径符号统一用 `%%c` 替代 `Ø`。
- **杜绝标题栏文字飘移骑线**：DXF 中 `valign=1` 是底对齐、`valign=2` 才是垂直居中！在 `ezdxf` 中统一使用 `set_placement((x, y), align=TextEntityAlignment.MIDDLE_CENTER)`。
- **引线标注国标规范（GB/T 4458.4）**：`R`/`Ø` 引线斜段延长线**必须指向圆心**，且引出后**必须带水平折线平台（Landing）**，严禁光秃秃一根斜线停在字旁，也不要让引线横穿其他尺寸的延伸线。
- **三视图投影（GB/T 第一角画法）**：主视图在左上，俯视图在主视图正下方（后侧朝上），左视图在主视图正右侧（后侧朝左）。
- **尺寸标注规范**：使用原生 `add_linear_dim(..., override={"dimlfac": 1.0}).render()`，小尺寸在内、大尺寸在外，禁止标注文字压在实体边线或延伸线上。
