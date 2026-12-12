# OpenCAD Studio Windows 一键环境初始化脚本
$ErrorActionPreference = "Stop"

$pluginRoot = Split-Path -Parent $PSScriptRoot
$venvDir = Join-Path $pluginRoot ".venv"
$reqFile = Join-Path $pluginRoot "server\requirements.txt"

Write-Host "=== OpenCAD Studio 环境初始化 ===" -ForegroundColor Cyan

# 1. 检查 Python 3.10+
$pyCmd = Get-Command python -ErrorAction SilentlyContinue
if (-not $pyCmd) {
    Write-Host "[错误] 未检测到 Python。请先运行以下命令安装 Python 3.12：" -ForegroundColor Red
    Write-Host "    winget install -e --id Python.Python.3.12" -ForegroundColor Yellow
    Write-Host "安装完成后请重新打开终端再执行本脚本。" -ForegroundColor Yellow
    exit 1
}

$pyVer = & python --version
Write-Host "[OK] 检测到 $pyVer" -ForegroundColor Green

# 2. 创建独立虚拟环境
if (-not (Test-Path $venvDir)) {
    Write-Host "[*] 正在创建虚拟环境: $venvDir ..."
    & python -m venv $venvDir
}

$venvPy = Join-Path $venvDir "Scripts\python.exe"
$venvPip = Join-Path $venvDir "Scripts\pip.exe"

# 3. 安装依赖
Write-Host "[*] 正在安装 mcp / ezdxf / matplotlib / build123d（首次安装 build123d 可能需要 2-5 分钟）..."
& $venvPy -m pip install --upgrade pip
& $venvPip install -r $reqFile

# 4. 冒烟测试
Write-Host "[*] 正在校验依赖加载..."
& $venvPy -c "import mcp, ezdxf, matplotlib, build123d; print('ALL OK:', ezdxf.__version__, build123d.__version__)"

# 5. 生成可直接粘贴到 StepCode / Cursor MCP 设置的绝对路径片段
$absPy = (Resolve-Path $venvPy).Path -replace '\\', '/'
$absSrv = (Resolve-Path (Join-Path $pluginRoot "server\server.py")).Path -replace '\\', '/'
$snippetPath = Join-Path $pluginRoot "stepcode_mcp_snippet.json"
$snippet = @"
{
  "mcpServers": {
    "open_cad_studio": {
      "command": "$absPy",
      "args": ["$absSrv"],
      "env": {
        "PYTHONUTF8": "1"
      }
    }
  }
}
"@
[System.IO.File]::WriteAllText($snippetPath, $snippet, (New-Object System.Text.UTF8Encoding($false)))

Write-Host ""
Write-Host "=== 初始化完成！ ===" -ForegroundColor Green
Write-Host "1. StepCode 插件模式：直接将本目录作为本地插件导入（已包含 .claude-plugin/plugin.json、step.plugin.json 与 .mcp.json）。" -ForegroundColor Cyan
Write-Host "2. StepCode 手动 MCP 接入：将 $snippetPath 中的 mcpServers 配置粘贴到 StepCode 的 MCP 设置中即可。" -ForegroundColor Cyan
