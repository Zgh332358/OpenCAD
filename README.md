# OpenCAD

[![Version](https://img.shields.io/badge/version-v0.3.0-2563EB?style=flat-square)](https://github.com/Zgh332358/OpenCAD)
[![License: MIT](https://img.shields.io/badge/license-MIT-16A34A?style=flat-square)](./LICENSE)
[![Python](https://img.shields.io/badge/python-3.10%2B-3776AB?style=flat-square)](https://www.python.org/)
[![Platform](https://img.shields.io/badge/platform-Windows%20%7C%20macOS%20%7C%20Linux-0F172A?style=flat-square)](#快速开始-quick-start)
[![Protocol](https://img.shields.io/badge/protocol-MCP-7C3AED?style=flat-square)](https://modelcontextprotocol.io/)

> **Open-source, AI-first CAD MCP plugin (2D DXF + 3D STEP/STL/3MF)** built on `ezdxf` & `build123d` (OpenCascade). Designed for **StepCode (Step-5)**, Claude Code, Cursor, and any MCP-compatible coding agent.  
> 开源、零商业授权费的跨平台 AI CAD MCP 插件：将 **真实几何内核**、**国标绘图积木**、**2D/3D 双栈硬质检** 与 **离线交互视口** 封装为标准化工具，让大模型稳定交付可直接制造的工程文件。

---

## 实测效果 (Showcase)

| 3D 参数化建模（六筋阶梯法兰减速机端盖 · 140×140×72 mm） | 3D STEP → OpenCascade HLR 自动投影国标 A3 三视图 |
| :---: | :---: |
| ![六筋阶梯法兰减速机端盖 3D 四视角](./assets/demo_gearbox_3d_4view.png) | ![六筋阶梯法兰减速机端盖 A3 国标三视图](./assets/demo_gearbox_3view_a3.png) |

---

## 为什么做 OpenCAD？（核心架构）

让大模型直接裸写 CAD 脚本很容易踩坑：老版本 DXF 中文乱码、散线假标注、文字对齐漂移、`CUT` 切割层混入文字、3D 装配体穿模重叠、或者用另画的 SVG “买家秀”替代真实图纸自检。

**OpenCAD** 通过 **5 层确定性护栏架构**，把大模型的概率输出收束为可靠的工业工程交付：

```mermaid
flowchart TD
    L1["1. 协议适配层 (Manifests)\nstep.plugin.json · .claude-plugin/ · .mcp.json"]
    L2["2. 全局工程红线层 (Rules)\nrules/AGENTS.md — 严禁裸拼DXF/严禁SVG伪自检/强制先检后交"]
    L3["3. 场景作业流层 (Skills)\n2D制图 · 3D参数化建模 · 旧图洗图与报价算量"]
    L4["4. 领域知识查表层 (Docs)\nGB/T 2D规范 · 3D DFM · FDM公差与柔性弹簧 · ISO紧固件表"]
    L5["5. 确定性内核与质检层 (MCP Server · 15 Tools)\nezdxf + build123d (OpenCascade) + HLR投影 + 双栈Diff + 离线视口"]

    L1 --> L2 --> L3 --> L4 --> L5
    L5 -. "源码质检 + 真实渲染闭环纠错" .-> L3
```

---

## 2D + 3D 双栈硬核质检门禁 (QA Gates)

| 2D DXF 生产门禁 (`cad_inspect_dxf`) | 3D STEP / FDM 制造门禁 (`cad_inspect_3d`) |
| :--- | :--- |
| ✅ 强制 `R2010 (AC1024)` UTF-8 防中文乱码 | ✅ 拓扑有效性（`is_valid`）与闭合水密实体数校验 |
| ✅ 强制 `$INSUNITS = 4` (mm) 与 `$MEASUREMENT = 1` | ✅ **真·布尔交集体积穿模检测**（精准区分“合法贴合 `vol=0`”与“穿模重叠 `vol>1mm³`”） |
| ✅ 拦截 `CUT`/`VISIBLE` 层混入任何文字或标注 | ✅ 自动统计 **>45° 悬垂面面积占比** 与底面着床面积 |
| ✅ 拦截 `.shx` 字体漂移、漏写 `align_point` 与散线假标注 | ✅ 打印床越界检查（默认 Bambu Lab 245 mm 安全区） |
| ✅ 自动校验孔间净壁厚与孔边距（默认 ≥ 2.0 mm） | ✅ 预估 PETG 耗材克重 & 支持原生态 `.3mf` 导出 |
| ✅ 改图前后 `cad_diff_dxf` 精准追踪圆孔位移 | ✅ 改图前后 `cad_diff_step` 追踪体积 ΔV、外包与质心偏移 |

---

## 内置 15 个 MCP 工具一览

| 分类 | 工具名 | 核心能力 |
| :--- | :--- | :--- |
| **环境与格式** | `cad_status` | 检查 `ezdxf` / `build123d` / `matplotlib` 依赖状态 |
| | `cad_convert_dwg` | 桥接免费 ODA File Converter 实现 `.dwg ↔ .dxf` 无损互转 |
| **2D 制图与洗图** | `cad_generate_2d_panel` | 参数化生成标准 2D 激光切割面板（闭合 `LWPOLYLINE` + 原生标注） |
| | `cad_run_ezdxf_script` | 运行自定义 2D 脚本（自动注入 `cad_helpers` 全部国标积木函数） |
| | `cad_clean_dxf` | 一键旧图洗图：升 R2010、补毫米单位、分离文字层、修对齐点、去重复线 |
| | `cad_bom_stats` | 激光切割报价算量：按直径统计圆孔 BOM、总切割路径（mm/m）与穿孔数 |
| **2D 质检与视口** | `cad_inspect_dxf` | 源码级强质检（版本/单位/混层/对齐点/假标注/字体/孔位干涉与最小壁厚） |
| | `cad_diff_dxf` | 2D 改图 Diff（外包尺寸、图层增减、圆孔新增/删除/移动明细） |
| | `cad_render_dxf_preview` | 白底黑线高清 PNG 渲染（供大模型真实 DXF 视觉自检） |
| | `cad_export_html_viewer` | 导出单文件离线交互 HTML 视口（滚轮缩放/拖拽/图层开关/实时毫米坐标） |
| **3D 建模与投影** | `cad_run_build123d_script` | 执行参数化 `build123d` 脚本，导出 `.step` / `.stl` / `.3mf` 并返回实体属性 |
| | `cad_inspect_3d` | 深度 3D 门禁：真布尔穿模检测、45° 悬垂面积、打印床越界与耗材估算 |
| | `cad_diff_step` | 3D 改图 Diff（体积 ΔV、三轴外包差值、质心偏移 ΔCoM、实体与面数变化） |
| | `cad_render_step_preview` | 输出 3D 四宫格多视角工程预览图（等轴测 + 主/俯/右视） |
| | `cad_project_step_to_3view_dxf` | OpenCascade HLR 自动消隐投影，将 3D `.step` 一键转为国标第一角 A3 三视图 `.dxf` |

---

## 快速开始 (Quick Start)

### 1. 克隆仓库（需 Python 3.10+，推荐 Python 3.12）
```bash
git clone https://github.com/Zgh332358/OpenCAD.git
cd OpenCAD
```

### 2. 一键初始化本地虚拟环境与依赖
* **Windows (PowerShell)**：
  ```powershell
  powershell -ExecutionPolicy Bypass -File ".\scripts\setup_windows.ps1"
  ```
* **macOS / Linux (Bash / Zsh)**：
  ```bash
  bash ./scripts/setup_unix.sh
  ```

### 3. 运行 V3.0 回归测试验证环境
* **Windows**：`.\.venv\Scripts\python.exe .\scripts\test_v3.py`
* **macOS / Linux**：`./.venv/bin/python ./scripts/test_v3.py`

### 4. 接入 StepCode / Claude Code / Cursor
初始化脚本会自动在项目根目录生成带本机绝对路径的 `stepcode_mcp_snippet.json`：
* **StepCode（搭配 Step-5 效果最佳）**：将仓库复制到 `%USERPROFILE%\.stepcode\plugins\open-cad-studio\`（macOS/Linux 为 `~/.stepcode/plugins/open-cad-studio/`）并更新 `step.plugin.json` 里的 Python 与 `server.py` 路径，重启 StepCode 即可在连接器中看到已连接；
* **Claude Code / Cursor / 其他 MCP 客户端**：直接将 `stepcode_mcp_snippet.json` 中的 `mcpServers` 片段合并进客户端 MCP 配置文件即可。

---

## 开箱即用示例 Prompt (Try It Out)

1. **2D 激光切割面板 + 自动算量**：
   > “用 OpenCAD 生成一份 200×120mm 的激光切割面板 DXF，四角 R8 圆角、4 个 Ø5 孔距边 12mm、居中 80×50mm 屏幕方孔、下方 3 个 Ø16 按钮孔。跑完 `cad_inspect_dxf` 确认 0 警告，再用 `cad_bom_stats` 算出总切割长度，并导出离线 HTML 视口。”
2. **3D 参数化建模 + 自动投影 2D 三视图**：
   > “用 OpenCAD 建一个 140×140×72mm 的六筋阶梯法兰减速机端盖（6 片散热筋与 6 个 M8 沉头孔交错 30°、阶梯轴承孔 + 矩形键槽），导出 `.step` / `.3mf`，调用 `cad_inspect_3d` 验证无穿模与打印床适配，再用 `cad_project_step_to_3view_dxf` 自动投影出 A3 国标三视图。”
3. **存量旧图一键洗图**：
   > “对我的旧图纸 `old_part.dxf` 执行 `cad_clean_dxf` 升级 R2010、分离误入 CUT 层的文字并去重线，然后用 `cad_inspect_dxf` 复检并汇报清洗前后对比。”

---

## 项目结构

```text
OpenCAD/
├── LICENSE                         # MIT 开源协议
├── step.plugin.json                # StepCode 原生插件清单 (v0.3.0)
├── .claude-plugin/                 # Claude Code / Marketplace 兼容清单
├── assets/                         # 插件图标与 README 实测效果图
├── rules/AGENTS.md                 # 全局工程红线规则
├── skills/                         # 2D 制图、3D 建模、旧图洗图技能 (SKILL.md)
├── standalone-skill/               # 一键导入版自包含技能包
├── docs/                           # GB/T 制图规范、3D DFM、FDM 公差与柔性弹簧、ISO 紧固件、QA Diff 清单
├── server/
│   ├── server.py                   # MCP 核心服务（15 个工具）
│   ├── cad_helpers.py              # 国标工程绘图基元库（A3 图框 / 径向平台引线 / 闭合槽）
│   └── requirements.txt            # Python 依赖清单
└── scripts/
    ├── setup_windows.ps1           # Windows 一键初始化脚本
    ├── setup_unix.sh               # macOS / Linux 一键初始化脚本
    ├── test_v2.py                  # V2.0 (2D / HLR / Diff / HTML) 回归测试
    └── test_v3.py                  # V3.0 (3D 穿模 / 45°悬垂 / 3MF / STEP Diff) 回归测试
```

---

## License

MIT License — see [LICENSE](./LICENSE) for details. 欢迎提交 Issue 与 Pull Request！
