import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "server"))

import server  # noqa: E402

out_dir = ROOT / "smoke_outputs"
out_dir.mkdir(exist_ok=True)

print("=== 1. cad_status ===")
print(server.cad_status())

print("\n=== 2. cad_generate_2d_panel ===")
dxf_file = str(out_dir / "smoke_panel.dxf")
png_file = str(out_dir / "smoke_panel.png")
cutouts = json.dumps([{"cx": 100, "cy": 70, "w": 80, "h": 50, "r": 2}])
holes = json.dumps([{"cx": 60, "cy": 25, "d": 16}, {"cx": 100, "cy": 25, "d": 16}, {"cx": 140, "cy": 25, "d": 16}])
print(
    server.cad_generate_2d_panel(
        output_dxf=dxf_file,
        width_mm=200,
        height_mm=120,
        corner_radius_mm=8,
        mount_hole_dia_mm=5,
        mount_hole_margin_mm=12,
        cutouts_json=cutouts,
        holes_json=holes,
    )
)

print("\n=== 3. cad_inspect_dxf (with clearance & interference check) ===")
print(server.cad_inspect_dxf(dxf_file))

print("\n=== 4. cad_bom_stats (hole BOM & laser cut length) ===")
print(server.cad_bom_stats(dxf_file, cut_layer="CUT"))

print("\n=== 5. cad_render_dxf_preview ===")
print(server.cad_render_dxf_preview(dxf_file, png_file))

print("\n=== 6. cad_clean_dxf (real old AC1015 file cleanup test) ===")
old_dxf = Path(r"c:\Users\admin\Documents\StepCode\tasks\e394f80b-0d94-4d36-8dca-0f81e129f3d3\equipment_front_panel.dxf")
if old_dxf.exists():
    cleaned_dxf = str(out_dir / "equipment_front_panel_cleaned.dxf")
    print(server.cad_clean_dxf(str(old_dxf), cleaned_dxf))
    print(server.cad_inspect_dxf(cleaned_dxf))
else:
    print("Skipped real old file test (file not found).")

print("\n=== 7. cad_run_build123d_script + cad_render_step_preview ===")
script_3d = """
from build123d import *
L, W, T, H, HOLE_D = 60.0, 40.0, 4.0, 50.0, 12.0
with BuildPart() as part:
    with BuildSketch(Plane.XY):
        Rectangle(L, W)
    extrude(amount=T)
    with BuildSketch(Plane.YZ.offset(-L/2)):
        with Locations((0, H/2)):
            Rectangle(W, H)
    extrude(amount=T)
    with BuildSketch(Plane.YZ.offset(-L/2)):
        with Locations((0, 30.0)):
            Circle(HOLE_D/2)
    extrude(amount=T+2, both=True, mode=Mode.SUBTRACT)
result = part.part
"""
step_file = str(out_dir / "smoke_bracket.step")
stl_file = str(out_dir / "smoke_bracket.stl")
step_png = str(out_dir / "smoke_bracket_4view.png")
print(server.cad_run_build123d_script(script_3d, step_file, stl_file))
print(server.cad_render_step_preview(step_file, step_png))
