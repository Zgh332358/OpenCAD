import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "server"))

import server  # noqa: E402

out_dir = ROOT / "smoke_outputs"
out_dir.mkdir(exist_ok=True)

print("=== 1. Test cad_helpers inside cad_run_ezdxf_script ===")
helper_dxf = str(out_dir / "v2_helper_demo.dxf")
helper_script = """
doc = init_gb_doc()
msp = doc.modelspace()
add_gb_a3_frame(doc, title="基元库测试法兰", material="304不锈钢", scale="1:1", drawing_no="OC-V2-01")
add_rounded_rect(msp, 80, 100, 140, 100, r=10, layer="VISIBLE")
add_slot(msp, 150, 150, width=16, center_dist=36, layer="VISIBLE")
msp.add_circle((105, 175), radius=8, dxfattribs={"layer": "VISIBLE"})
add_center_cross(msp, 105, 175, radius=8)
add_gb_leader(msp, (105, 175), radius=8, angle_deg=135, text="%%c16 THRU")
add_gb_dim_h(msp, (80, 100), (220, 100), dim_y=84)
add_gb_dim_v(msp, (80, 100), (80, 200), dim_x=64)
"""
print(server.cad_run_ezdxf_script(helper_script, helper_dxf))
print("Inspect helper DXF:", server.cad_inspect_dxf(helper_dxf))

print("\n=== 2. Test cad_project_step_to_3view_dxf (3D -> Auto HLR 2D 3-View) ===")
step_file = str(out_dir / "smoke_bracket.step")
auto3v_dxf = str(out_dir / "smoke_bracket_auto3view.dxf")
auto3v_png = str(out_dir / "smoke_bracket_auto3view.png")
auto3v_html = str(out_dir / "smoke_bracket_auto3view.html")
print(server.cad_project_step_to_3view_dxf(step_file, auto3v_dxf, title="L型传感器支架 (3D自动投影)", material="6061铝合金"))
print("Inspect auto3v DXF:", server.cad_inspect_dxf(auto3v_dxf))
print("Render auto3v PNG:", server.cad_render_dxf_preview(auto3v_dxf, auto3v_png))

print("\n=== 3. Test cad_export_html_viewer ===")
print(server.cad_export_html_viewer(auto3v_dxf, auto3v_html))

print("\n=== 4. Test cad_diff_dxf (200mm vs 260mm panel) ===")
p200 = str(out_dir / "smoke_panel.dxf")
p260 = str(out_dir / "smoke_panel_260.dxf")
server.cad_generate_2d_panel(
    output_dxf=p260, width_mm=260, height_mm=120, corner_radius_mm=8,
    mount_hole_dia_mm=5, mount_hole_margin_mm=12,
    cutouts_json=json.dumps([{"cx": 130, "cy": 70, "w": 80, "h": 50, "r": 2}]),
    holes_json=json.dumps([{"cx": 90, "cy": 25, "d": 16}, {"cx": 130, "cy": 25, "d": 16}, {"cx": 170, "cy": 25, "d": 16}]),
)
print(server.cad_diff_dxf(p200, p260))

print("\n=== 5. Test cad_convert_dwg (graceful check) ===")
print(server.cad_convert_dwg(p200, str(out_dir / "smoke_panel.dwg")))
