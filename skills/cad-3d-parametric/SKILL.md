---
name: cad-3d-parametric
description: 3D 参数化机械零件建模（Build123d / OpenCascade），导出可直接用于 3D 打印或 CNC 加工的 .step 与 .stl 文件，并执行外包尺寸与体积质检。
---

# 3D 参数化 CAD 建模工作流

## 1. 标准作业流程
1. **参数化先行**：在 Python 脚本顶部集中声明所有结构尺寸变量（如 `BASE_L`, `BASE_W`, `WALL_T`, `HOLE_D`, `FILLET_R`），禁止在建模代码中硬编码魔术数字。
2. **调用真实几何内核**：使用 `cad_run_build123d_script` 执行 `build123d` 代码，将最终实体赋值给变量 `result`（`BuildPart` 或 `Solid`/`Compound`），工具会自动导出 `.step` 与 `.stl` 并返回真实几何属性。
3. **几何自检与防制造缺陷**：
   - 检查返回的 `bounding_box_mm`（长×宽×高）是否与需求一致；
   - 检查 `volume_cm3` 是否大于 0 且实体有效（`is_valid == True`）；
   - 检查圆角半径、壁厚（FDM 建议 ≥ 2mm，金属件按工艺要求）及孔位边距，确认无悬空或误切穿。

## 2. 推荐脚本模板
```python
from build123d import *

# 1. 参数定义 (mm)
L, W, T = 60.0, 40.0, 4.0
WALL_H = 50.0
HOLE_D = 12.0
FILLET_R = 4.0

# 2. 参数化实体构建
with BuildPart() as part:
    with BuildSketch(Plane.XY):
        Rectangle(L, W)
    extrude(amount=T)
    with BuildSketch(Plane.YZ.offset(-L / 2)):
        with Locations((0, WALL_H / 2)):
            Rectangle(W, WALL_H)
    extrude(amount=T)
    # 立板主孔
    with BuildSketch(Plane.YZ.offset(-L / 2)):
        with Locations((0, 30.0)):
            Circle(HOLE_D / 2)
    extrude(amount=T, mode=Mode.SUBTRACT)

result = part.part
```
