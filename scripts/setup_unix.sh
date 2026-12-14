#!/usr/bin/env bash
# OpenCAD macOS / Linux 一键环境初始化脚本
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PLUGIN_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
VENV_DIR="${PLUGIN_ROOT}/.venv"
REQ_FILE="${PLUGIN_ROOT}/server/requirements.txt"

echo "=== OpenCAD macOS / Linux 环境初始化 ==="

# 1. 查找 Python 3.10+
PY_BIN=""
for cand in python3.12 python3.11 python3.10 python3; do
  if command -v "$cand" >/dev/null 2>&1; then
    if "$cand" -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)'; then
      PY_BIN="$cand"
      break
    fi
  fi
done

if [ -z "$PY_BIN" ]; then
  echo "[错误] 未检测到 Python 3.10+。请先安装："
  echo "  macOS:  brew install python@3.12"
  echo "  Ubuntu: sudo apt-get update && sudo apt-get install -y python3 python3-venv"
  exit 1
fi

echo "[OK] 检测到 $($PY_BIN --version) ($(command -v "$PY_BIN"))"

# 2. 创建独立虚拟环境
if [ ! -d "$VENV_DIR" ]; then
  echo "[*] 正在创建虚拟环境: ${VENV_DIR} ..."
  "$PY_BIN" -m venv "$VENV_DIR"
fi

VENV_PY="${VENV_DIR}/bin/python"
VENV_PIP="${VENV_DIR}/bin/pip"

# 3. 安装依赖
echo "[*] 正在安装 mcp / ezdxf / matplotlib / build123d（首次安装可能需要 2-5 分钟）..."
"$VENV_PY" -m pip install --upgrade pip
"$VENV_PIP" install -r "$REQ_FILE"

# 4. 冒烟验证
echo "[*] 正在校验依赖加载..."
"$VENV_PY" -c "import mcp, ezdxf, matplotlib, build123d; print('ALL OK:', ezdxf.__version__, build123d.__version__)"

# 5. 生成可直接粘贴到 StepCode / Claude Code / Cursor 的 MCP 配置片段
SNIPPET_PATH="${PLUGIN_ROOT}/stepcode_mcp_snippet.json"
cat > "$SNIPPET_PATH" <<EOF
{
  "mcpServers": {
    "open_cad_studio": {
      "command": "${VENV_PY}",
      "args": ["${PLUGIN_ROOT}/server/server.py"],
      "env": {
        "PYTHONUTF8": "1"
      }
    }
  }
}
EOF

echo ""
echo "=== 初始化完成！ ==="
echo "1. 已生成本机绝对路径 MCP 配置片段: ${SNIPPET_PATH}"
echo "2. StepCode / Claude Code / Cursor 均可直接导入该配置或本插件目录使用。"
