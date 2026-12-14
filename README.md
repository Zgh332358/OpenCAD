# OpenCAD (v0.3.0)

> **Open-source AI CAD MCP Plugin (2D DXF + 3D STEP/STL/3MF)** — Built on `ezdxf` & `build123d` (OpenCascade), designed for **StepCode (Step-5)**, Claude Code, and MCP-compatible agents on **Windows / macOS / Linux**.  
> 开源、零商业授权费的跨平台 AI CAD MCP 插件：集 **2D 工程制图/洗图/算量**、**3D 参数化建模与 `.3mf` 导出**、**3D→2D 国标三视图自动投影**、**2D/3D 双栈硬质检与 Diff** 以及 **离线交互 HTML 视口** 于一体。

### 实测效果一览 (Showcase)

| 3D 参数化零件（Sony XM6 柔性弹簧夹耳机挂件） | 3D STEP → OpenCascade HLR 自动投影国标三视图 |
| :---: | :---: |
| ![XM6 弹簧夹耳机挂件四视角](./assets/demo_xm6_spring_hanger.png) | ![3D自动投影国标三视图](./assets/demo_3view_auto_projection.png) |

---

## 核心特性 (Key Features)

- **3D 参数化真内核建模 & `.3mf` 导出**：基于 `build123d` (OpenCascade) 导出可直接 CNC / 3D 打印的 `.step` / `.stl` / `.3mf`（Bambu Studio 原生推荐格式），并提供 4 视角工程渲染自检。
- **深度 3D 制造与装配门禁 (`cad_inspect_3d`)**：
  - **真·布尔交集体积穿模检测**：对多实体装配体两两求真实布尔交集体积，精准区分“合法贴合接触（`overlap = 0`）”与“穿模重叠（`overlap > 1 mm³`）”；
  - **FDM 3D 打印 DFM 体检**：自动检测 >45° 悬垂面面积占比、底面着床面积、打印床越界（默认 Bambu Lab 245 mm 安全区）及预估 PETG 耗材克重。
- **3D → 2D 国标三视图自动投影 (`cad_project_step_to_3view_dxf`)**：通过 OpenCascade HLR 消隐引擎，从 3D `.step` 直接投影生成严格“长对正、高平齐、宽相等”的第一角 A3 三视图 `.dxf`（自动分离可见粗实线与隐藏虚线）。
- **国标绘图积木库 (`cad_helpers.py`)**：内置 A3 图框与 TrueType 居中标题栏、GB/T 4458.4 径向指圆心+水平折线平台引线、原生 `DIMENSION` 标注、闭合圆角矩形与腰型槽。
- **2D + 3D 双栈质检与改图 Diff**：2D 拦截老版本编码乱码、`.shx` 字体漂移、`CUT` 层混入文字、缺失 `$INSUNITS=4`、孔位干涉与散线假标注；`cad_diff_dxf` & `cad_diff_step` 覆盖 2D/3D 改图前后差异核对。
- **单文件离线交互视口 (`cad_export_html_viewer`)**：一键导出零外网依赖的 HTML 交互看图器，支持滚轮缩放、拖拽平移、一键开关图层与实时毫米坐标。

---

## 内置 15 个 MCP 工具一览

| 分类 | 工具名 | 核心能力 |
| :--- | :--- | :--- |
| **环境与转换** | `cad_status` | 检查 `ezdxf` / `build123d` / `matplotlib` 依赖状态 |
| | `cad_convert_dwg` | 桥接免费 ODA File Converter 实现 `.dwg ↔ .dxf` 互转 |
| **2D 制图与洗图** | `cad_generate_2d_panel` | 参数化生成标准 2D 激光切割面板（R2010 UTF-8、闭合 `LWPOLYLINE`、原生标注） |
| | `cad_run_ezdxf_script` | 运行自定义 2D 脚本（自动注入 `cad_helpers` 全部国标积木函数） |
| | `cad_clean_dxf` | 一键旧图洗图：升级 R2010、补齐毫米单位、分离文字层、修复对齐点、去重复线 |
| | `cad_bom_stats` | 激光切割报价算量：按直径统计圆孔 BOM、总切割路径长度（mm/m）与穿孔数 |
| **2D 质检与视口** | `cad_inspect_dxf` | 源码级强质检（编码/单位/混层/对齐点/假标注/字体/孔位干涉与最小壁厚） |
| | `cad_diff_dxf` | 2D 改图前后 Diff（外包尺寸、图层增减、圆孔新增/删除/移动明细） |
| | `cad_render_dxf_preview` | 白底黑线高清 PNG 渲染（用于大模型真实 DXF 视觉自检） |
| | `cad_export_html_viewer` | 导出单文件离线交互 HTML 视口（滚轮缩放/拖拽/图层开关/实时坐标） |
| **3D 建模、质检与投影** | `cad_run_build123d_script` | 执行参数化 `build123d` 脚本，导出 `.step` / `.stl` / `.3mf` 并校验体积与实体数 |
| | `cad_inspect_3d` | **深度 3D 门禁**：真布尔交集体积穿模检测、45° 悬垂面积、打印床越界与耗材估算 |
| | `cad_diff_step` | 3D 改图前后 Diff（体积 ΔV、三轴外包差值、质心偏移 ΔCoM、实体与面数变化） |
| | `cad_render_step_preview` | 输出 3D 四宫格多视角工程预览图（等轴测 + 主/俯/右视） |
| | `cad_project_step_to_3view_dxf` | OpenCascade HLR 自动消隐投影，将 3D `.step` 一键转为国标第一角 A3 三视图 `.dxf` |

---

## 项目结构

```text
OpenCAD/
├── step.plugin.json                # StepCode 原生插件清单 (v0.3.0)
├── .claude-plugin/                 # Claude Code / Marketplace 兼容清单
├── rules/AGENTS.md                 # 全局工程红线规则
├── skills/                         # 2D 制图、3D 建模、旧图洗图技能 (SKILL.md)
├── standalone-skill/               # 一键导入版自包含技能包
├── docs/                           # GB/T 制图规范、3D DFM、FDM 公差与柔性弹簧、ISO 紧固件、QA Diff 清单
├── server/
│   ├── server.py                   # MCP 核心服务（15 个工具）
│   ├── cad_helpers.py              # 国标工程绘图基元库
│   └── requirements.txt            # Python 依赖清单
└── scripts/
    ├── setup_windows.ps1           # Windows 一键环境初始化脚本
    ├── test_v2.py                  # V2.0 (2D/HLR/Diff/HTML) 回归测试
    └── test_v3.py                  # V3.0 (3D 穿模/悬垂/3MF/STEP Diff) 回归测试
```

---

## 快速开始 (Quick Start — Windows / macOS / Linux)

1. **克隆仓库并确保已安装 Python 3.10+（推荐 Python 3.12）**：
   ```bash
   git clone https://github.com/Zgh332358/OpenCAD.git
   cd OpenCAD
   ```
2. **一键初始化虚拟环境并安装依赖**（`mcp` / `ezdxf` / `matplotlib` / `build123d`）：
   - **Windows (PowerShell)**：
     ```powershell
     powershell -ExecutionPolicy Bypass -File ".\scripts\setup_windows.ps1"
     ```
   - **macOS / Linux (Bash/Zsh)**：
     ```bash
     bash ./scripts/setup_unix.sh
     ```
3. **运行全链路回归测试验证环境**：
   - Windows：`.\.venv\Scripts\python.exe .\scripts\test_v3.py`
   - macOS / Linux：`./.venv/bin/python ./scripts/test_v3.py`
4. **接入 StepCode / Claude Code / Cursor**：
   - 初始化脚本会自动在根目录生成带本机绝对路径的 `stepcode_mcp_snippet.json`；直接粘贴进客户端 MCP 配置，或将本目录作为插件导入（搭配 **StepCode + Step-5** 效果最佳）。

## License

MIT
