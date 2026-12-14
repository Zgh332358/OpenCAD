import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "server"))

import build123d as b3d  # noqa: E402
import server  # noqa: E402

out_dir = ROOT / "smoke_outputs"
out_dir.mkdir(exist_ok=True)

print("=== 1. Touching vs Overlapping assembly test (anti-BRepExtrema blindspot) ===")
touch_step = out_dir / "v3_touching.step"
overlap_step = out_dir / "v3_overlapping.step"
b1 = b3d.Box(20, 20, 20)
b_touch = b3d.Pos(20, 0, 0) * b3d.Box(20, 20, 20)
b_over = b3d.Pos(15, 0, 0) * b3d.Box(20, 20, 20)  # overlaps 5x20x20 = 2000 mm3
b3d.export_step(b3d.Compound(children=[b1, b_touch]), str(touch_step))
b3d.export_step(b3d.Compound(children=[b1, b_over]), str(overlap_step))

r_touch = json.loads(server.cad_inspect_3d(str(touch_step)))
r_over = json.loads(server.cad_inspect_3d(str(overlap_step)))
print("Touching result -> passed:", r_touch["passed"], "overlaps:", r_touch["assembly_interference"])
print("Overlap result  -> passed:", r_over["passed"], "overlaps:", r_over["assembly_interference"])
assert r_touch["passed"] is True and r_touch["assembly_interference"]["overlap_count"] == 0
assert r_over["passed"] is False and r_over["assembly_interference"]["overlap_count"] == 1
assert abs(r_over["assembly_interference"]["overlaps"][0]["overlap_volume_mm3"] - 2000.0) < 1.0

print("\n=== 2. Real XM6 hanger assembly cad_inspect_3d ===")
xm6_asm = Path(r"d:\调研\xm6_hanger\xm6_hanger_assembly.step")
if xm6_asm.exists():
    print(server.cad_inspect_3d(str(xm6_asm)))
else:
    print("XM6 assembly not found, skipped.")

print("\n=== 3. 3MF export + cad_diff_step (4mm vs 6mm bracket) ===")
s_v1 = """
from build123d import *
with BuildPart() as p:
    Box(60, 40, 4)
result = p.part
"""
s_v2 = """
from build123d import *
with BuildPart() as p:
    Box(60, 40, 6)
result = p.part
"""
f1 = str(out_dir / "v3_plate_4mm.step")
f2 = str(out_dir / "v3_plate_6mm.step")
mf2 = str(out_dir / "v3_plate_6mm.3mf")
print("Export v1:", server.cad_run_build123d_script(s_v1, f1))
print("Export v2 (+3MF):", server.cad_run_build123d_script(s_v2, f2, output_3mf=mf2))
assert Path(mf2).exists()
print("cad_diff_step:", server.cad_diff_step(f1, f2))
print("\nALL V3.0 ASSERTIONS PASSED!")
