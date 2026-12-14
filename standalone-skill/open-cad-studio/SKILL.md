---
name: open-cad-studio
description: 开源 AI CAD 工程制图与建模全能技能：覆盖 2D 工程制图/三视图（DXF R2010 UTF-8）、存量旧图洗图与激光切割算量、以及 3D 参数化建模（Build123d 导出 STEP/STL 与四视角自检）。当用户需要画 2D/3D CAD、修改图纸尺寸、洗图质检或工程算量时使用。
---

# OpenCAD Studio 综合工程工作流

## 一、全局工程红线（必须无条件遵守）
1. **禁止手拼裸 DXF 文本**：必须调用 `open_cad_studio` MCP 工具（`cad_generate_2d_panel`、`cad_run_ezdxf_script`、`cad_clean_dxf`、`cad_inspect_dxf`、`cad_bom_stats`、`cad_render_dxf_preview`）完成 2D 任务。
2. **2D 生产红线**：
   - 强制 DXF `R2010 (AC1024)` 以上（UTF-8 无乱码），直径符号统一写 `%%c`，必须写入 `$INSUNITS = 4`（mm）与 `$MEASUREMENT = 1`；
   - 中文字体强制使用 TrueType（`msyh.ttc` / `simhei.ttf`），严禁使用 `gbcbig.shx` / `isocp.shx` 防止 ShareCAD 字体漂移骑线；
   - 严格分离图层：`CUT`（红，严禁混入任何文字/标注）、`VISIBLE`（粗实线）、`HIDDEN`（青色 DASHED）、`CENTER`（红色 CENTER）、`DIM`（绿，优先原生 `DIMENSION` + `dimlfac=1.0`）、`TEXT/TITLE`（说明与标题栏）；
   - 文字垂直居中必须使用 `ezdxf` 的 `set_placement((x, y), align=TextEntityAlignment.MIDDLE_CENTER)`（即 `valign=2` 且自带 `align_point`），严禁误用 `valign=1` 导致标题栏文字骑线压框；
   - `R`/`Ø` 引线必须满足 GB/T 4458.4：**斜段延长线指向圆心 + 外侧带水平折线平台（Landing）+ 不穿越其他尺寸延伸线**；
   - 外轮廓与切割方孔优先使用闭合 `LWPOLYLINE`。
3. **3D 参数化红线**：
   - 必须通过 `cad_run_build123d_script` 调用真实几何内核导出 `.step` / `.stl`，顶部集中声明参数变量，严禁编造体积或尺寸。
4. **闭环质检（严禁手画 SVG 平行预览图）**：
   - **绝对禁止另写 SVG / HTML / matplotlib 脚本画平行预览图充当验收！** 所有 2D 预览图必须且只能由 `cad_render_dxf_preview(dxf_path)` 直接解析真实 `.dxf` 文件生成；
   - 2D 生成/洗图后：必须调用 `cad_inspect_dxf`（确认 `passed: true`、无单位缺失/对齐点缺失/假标注/孔位干涉）+ `cad_render_dxf_preview` 目视检查无压线骑线；
   - 3D 生成后：必须调用 `cad_inspect_3d` 校验水密拓扑、真布尔穿模干涉（`overlap_count == 0`）、打印床适配与 45° 悬垂面积，并调用 `cad_render_step_preview` 输出四宫格工程视图目视自检；修改 3D 参数后必须调用 `cad_diff_step` 输出体积/尺寸变化报告。

## 二、四大核心场景作业 SOP（OpenCAD V2.0 全部 13 个工具）
- **场景 1：复杂三视图（强烈推荐 3D→2D 降维管线）**：先用 `cad_run_build123d_script` 建好 3D `.step` → 直接调用 **`cad_project_step_to_3view_dxf`** 由 OpenCascade HLR 内核自动生成 100% 精准的国标第一角三视图（含全部可见实线与隐藏虚线 + A3 图框）→ 必要时用 `cad_run_ezdxf_script` 补充引线标注。
- **场景 2：2D 新图与钣金切割**：优先使用 `cad_generate_2d_panel` 或在 `cad_run_ezdxf_script` 中直接调用内置国标积木函数（`init_gb_doc`、`add_gb_a3_frame`、`add_gb_leader`、`add_gb_dim_h/v`、`add_rounded_rect`、`add_slot`、`add_center_cross`）→ `cad_inspect_dxf` → `cad_render_dxf_preview`（或 `cad_export_html_viewer` 输出离线交互视口）。
- **场景 3：旧图洗图、DWG 互转与报价算量**：若客户来图是 `.dwg` 先调 `cad_convert_dwg` 转 `.dxf` → `cad_inspect_dxf` 体检 → `cad_clean_dxf` 生成 `*_cleaned.dxf`（绝不覆盖原图）→ `cad_bom_stats` 输出孔位 BOM 与激光切割总长。
- **场景 4：改尺寸/变更需求（强制 Diff 护栏）**：改完后必须调用 **`cad_diff_dxf(before_dxf, after_dxf)`** 核对尺寸与孔位变更，并按 `docs/QA_AND_DIFF_CHECKLIST.md` 输出“已变更项 vs 确认未受影响项”报告。
