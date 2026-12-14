# OpenCAD Studio 全局工程红线规则

当你使用 `open_cad_studio` 插件执行任何 2D 工程制图或 3D 参数化建模任务时，必须无条件遵守以下工程规范：

1. **禁止盲写裸 DXF 文本**：
   - 必须通过 MCP 工具（`cad_generate_2d_panel`、`cad_run_ezdxf_script`、`cad_inspect_dxf`）基于 `ezdxf` 生成和校验 `.dxf`，严禁靠纯文本拼接 DXF 文件。
2. **2D DXF 强制生产红线**：
   - 版本必须为 **R2010 (`AC1024`) 或以上**（原生 UTF-8，杜绝中文乱码）；直径符号统一使用 `%%c`。
   - 必须严格分离图层：`CUT`（红色，仅切割轮廓，严禁混入任何文字或标注）、`DIM`（绿色，尺寸标注）、`HIDDEN`（青色 DASHED 虚线）、`CENTER`（红色 CENTER 点画线）、`TEXT`（白色，技术说明/标题栏）。
   - 外轮廓与切割方孔优先使用闭合多段线（`LWPOLYLINE`），保证激光切割 CAM 软件无缝识别。
3. **3D 参数化强制规范**：
   - 必须通过 `cad_run_build123d_script` 调用真实几何内核（`build123d` / OpenCascade）生成 `.step` 与 `.stl`，严禁编造体积、外包尺寸或伪造网格。
   - 所有关键结构尺寸必须在脚本顶部定义为命名参数变量（如 `PLATE_W`, `HOLE_D`, `WALL_T`），确保客户修改尺寸时可一键重算、零错位。
4. **先质检、再交付（Closed-Loop QA — 严禁“买家秀”式伪自检）**：
   - **严禁手写 SVG / HTML / 独立 matplotlib 脚本另画一套“平行预览图”来充当自检结果！** 所有 2D 预览图**必须且只能**通过 `cad_render_dxf_preview(dxf_path)` 直接解析并渲染真实 `.dxf` 文件生成，确保自检看到的和用户用 ShareCAD/AutoCAD 打开的是同一份真图。
   - 每次生成 2D `.dxf` 后，必须调用 `cad_inspect_dxf` 确认 `passed == True`（含 `$INSUNITS=4`、`$MEASUREMENT=1`、无文字对齐点缺失、无假标注、无孔位干涉），再调用 `cad_render_dxf_preview` 视觉核对无文字压线/骑线后才可交付。
   - 每次生成 3D `.step` 后，必须调用 `cad_inspect_3d` 校验拓扑水密性、多实体真布尔穿模干涉（`overlap_count == 0`）、打印床适配与 45° 悬垂面积，并调用 `cad_render_step_preview` 输出四视角图目视自检；修改 3D 参数后须调用 `cad_diff_step` 输出体积与尺寸变更报告。
5. **工程参考手册按需查阅**：
   - 2D 制图、图层、三视图投影规则 → 查阅 `docs/2D_DRAFTING_STANDARDS.md`
   - 3D 制造工艺（FDM/钣金/CNC）DFM 与 `build123d` 避坑 → 查阅 `docs/3D_PARAMETRIC_DFM_GUIDE.md`
   - FDM 公差配合、柔性弹簧与尺寸溯源 → 查阅 `docs/FDM_FLEXURE_AND_TOLERANCE.md`
   - 螺栓过孔、沉头孔、螺母槽取值 → 查阅 `docs/COTS_FASTENERS_REFERENCE.md`
   - 交付自检与改图 Diff 验收 → 查阅 `docs/QA_AND_DIFF_CHECKLIST.md`
