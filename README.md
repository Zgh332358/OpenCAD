# OpenCAD Studio（开源 AI CAD 插件骨架）

一套 **100% 开源、零商业软件授权费** 的 Antigravity / MCP 插件骨架，覆盖 **2D 工程制图（DXF）** 与 **3D 参数化建模（STEP / STL）** 全流程。

## 目录结构

```text
open-cad-plugin/
├── plugin.json                     # 插件清单（名称、图标、示例 Prompt）
├── mcp_config.json                 # MCP Server 挂载配置
├── assets/logo.svg                 # 插件图标
├── rules/AGENTS.md                 # 全局工程红线（防乱码、分层隔离、先质检再交付）
├── skills/
│   ├── cad-2d-dxf/SKILL.md         # 2D 激光切割、三视图与洗图规范技能
│   └── cad-3d-parametric/SKILL.md  # 3D Build123d 参数化建模技能
├── server/
│   ├── server.py                   # FastMCP 核心服务（6 个 CAD 工具）
│   └── requirements.txt            # Python 依赖清单
└── scripts/
    └── setup_windows.ps1           # Windows 一键初始化脚本
```

## 内置 MCP 工具一览

| 工具名 | 功能 | 解决的痛点 |
| :--- | :--- | :--- |
| `cad_status` | 检查 `ezdxf / build123d / matplotlib` 环境状态 | 一键排障 |
| `cad_generate_2d_panel` | 参数化生成标准 2D 激光切割面板 DXF | 彻底解决中文/Ø乱码、未闭合断口、假标注、图层混层 |
| `cad_run_ezdxf_script` | 运行自定义 2D DXF 脚本（三视图、旧图批处理/洗图） | 支持灵活扩展复杂 2D 工程图 |
| `cad_inspect_dxf` | DXF 源码级自动质检 | 自动揪出 `CUT` 层混入文字、老版本编码与未闭合线 |
| `cad_render_dxf_preview` | 将 DXF 渲染为高清白底 PNG | 让大模型实现“画完→看图→纠错”闭环 |
| `cad_run_build123d_script` | 运行 3D 参数化建模脚本并导出 `.step` / `.stl` | 输出真实几何内核体积与外包尺寸，拒绝伪造 |

## 快速启动步骤（Windows）

1. **安装 Python 3.12**（若本机尚未安装）：
   ```powershell
   winget install -e --id Python.Python.3.12
   ```
2. **安装完成并重开终端后，运行一键初始化脚本**：
   ```powershell
   powershell -ExecutionPolicy Bypass -File "d:\调研\open-cad-plugin\scripts\setup_windows.ps1"
   ```
3. **装载到 Antigravity（或任何支持 MCP 的客户端）**：
   - 将整个 `open-cad-plugin` 文件夹复制到 `%USERPROFILE%\.gemini\config\plugins\open-cad-studio\`；
   - 在 Antigravity 的 Customizations / Plugins 页面启用 **OpenCAD Studio** 即可使用。
   - 如需接入 Cursor / Claude Desktop，直接把 `mcp_config.json` 中的 `open_cad_studio` 节点合并到对应客户端的 MCP 配置即可（将 `${PLUGIN_DIR}` 替换为实际绝对路径）。

## 后续可继续扩展的方向（V2 / V3）
- **交互式侧边栏视口（MCP App）**：增加内置 Three.js / Canvas 离线预览网页，免去手动拖去 ShareCAD。
- **行业模板库**：在 `server.py` 中新增全屋定制拆单、MEP 管线避障、钣金折弯展开等专用业务工具。
- **商业 CAD 桥接**：通过 Windows `pywin32` COM 接口可选接入本机 AutoCAD / SolidWorks。
