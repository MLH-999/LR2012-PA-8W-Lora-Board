import json
from pathlib import Path
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle

ROOT = Path(__file__).resolve().parent
files = ['case4_r4_key_layout.json', 'case4_r5_stage1_rf_layout.json', 'case4_r6_stage2_rf_layout.json', 'case4_r7_rf_spacing_refine.json', 'case4_r8_power_control_layout.json', 'case4_r9_final_spacing.json', 'case4_r10_micro_spacing.json', 'case4_r12_0402_clearance.json', 'case4_r13_c2_l3_spacing.json', 'case4_r14_l3_l5_spacing.json', 'case4_r15_c40_spacing.json', 'case4_r16_group_clearance.json']
components_by_ref = {}
for name in files:
    data = json.loads((ROOT / name).read_text(encoding='utf-8'))
    for c in data['readback']:
        ref = c.get('ref') or c.get('designator')
        b = c.get('bbox') or c.get('bboxMm')
        components_by_ref[ref] = b
components = list(components_by_ref.items())

fig, ax = plt.subplots(figsize=(14, 10.67), dpi=150)
ax.add_patch(Rectangle((0, 0), 42, 32, fill=False, linewidth=2, edgecolor='black'))
for ref, b in components:
    x0, y0, x1, y1 = [v * 0.0254 for v in (b['minX'], b['minY'], b['maxX'], b['maxY'])]
    ax.add_patch(Rectangle((x0, y0), x1-x0, y1-y0, facecolor='#72b7ff', edgecolor='#174a7c', alpha=0.45, linewidth=0.8))
    ax.text((x0+x1)/2, (y0+y1)/2, ref, ha='center', va='center', fontsize=6)
for x in range(6, 37, 2):
    ax.add_patch(plt.Circle((x, 0), 0.5, color='orange', alpha=0.7))
for x in (6, 8, 34, 36):
    ax.add_patch(plt.Circle((x, 32), 0.5, color='orange', alpha=0.7))
ax.set_xlim(-1, 43)
ax.set_ylim(-1, 33)
ax.set_aspect('equal')
ax.set_xlabel('mm')
ax.set_ylabel('mm')
ax.set_title('Case4 current component bounding boxes (validation drawing, not EDA screenshot)')
ax.grid(True, linewidth=0.2, alpha=0.4)
fig.tight_layout()
out = ROOT / 'case4_layout_current.png'
fig.savefig(out)
print(out)

overlaps = []
for i, (a, ba) in enumerate(components):
    for b, bb in components[i+1:]:
        ix = min(ba['maxX'], bb['maxX']) - max(ba['minX'], bb['minX'])
        iy = min(ba['maxY'], bb['maxY']) - max(ba['minY'], bb['minY'])
        if ix > 0 and iy > 0:
            overlaps.append({'a': a, 'b': b, 'xOverlapMm': ix*0.0254, 'yOverlapMm': iy*0.0254})
(ROOT / 'case4_layout_overlaps.json').write_text(json.dumps(overlaps, ensure_ascii=False, indent=2), encoding='utf-8')
print(json.dumps(overlaps, ensure_ascii=False, indent=2))
