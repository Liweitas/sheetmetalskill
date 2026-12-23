#!/usr/bin/env python3
"""MCP/API 确认稿入口。几何按尺寸选U围+L或U+端板，PDF只走同一金样引擎。

通用入口 build_general_package 的 11 页灰图不从这里出。
usage: golden_entry.py BRIEF.json --output OUT [--naming NAMING.json]
"""
import csv, hashlib, json, math, os, shutil, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path: sys.path.insert(0,str(HERE))
SK = HERE.parent
PIPE = SK / "pipelines" / "u_endplates"
GOLD = SK / "assets" / "bend-pdf-golden-001-visual" / "engine_u_endplates.py"
FONT = os.environ.get("SM_CJK_FONT", "/usr/share/fonts/truetype/wqy/wqy-microhei.ttc")
FC = os.environ.get("SM_FC") or os.environ.get("FREECAD_PYTHON") or sys.executable


def fail(msg):
    print(json.dumps({"ok": False, "error": msg, "production_release": False},
                     ensure_ascii=False), file=sys.stderr)
    raise SystemExit(2)


def pipe_brief(brief, code):
    """通用 brief -> 共用几何 worker brief。缺外形或孔位就拒绝，不补坐标。"""
    original = brief.get('customer_requirement_text')
    updates = brief.get('customer_requirement_updates', [])
    def valid_text(value):
        return (isinstance(value, str) and bool(value.strip()) and
                all(ord(ch) >= 32 or ch in '\n\r\t' for ch in value))
    if not valid_text(original):
        fail('customer_requirement_text must contain the customer original words')
    if not isinstance(updates, list) or not all(valid_text(text) for text in updates):
        fail('customer_requirement_updates must be a list of nonempty customer messages')
    dims = brief.get("dimensions") or {}
    try:
        L, W, H = (float(dims["length"]), float(dims["width"]), float(dims["height"]))
        t = float(brief["thickness"])
    except (KeyError, TypeError, ValueError):
        fail("brief needs dimensions.length/width/height and thickness")
    if not all(math.isfinite(v) and v > 0 for v in (L, W, H, t)):
        fail("dimensions and thickness must be finite positive numbers")
    if str(brief.get('material', '201')) != '201':
        fail('this adapter supports 201 stainless only')
    basis = brief.get('dim_basis', 'body_outer')
    if basis != 'body_outer':
        fail('长宽永远为不含盖子的箱体外尺寸；dim_basis必须为body_outer，历史含盖稿需重建')
    ri, g = float(brief.get('Ri', .8)), 0.5
    try:
        supplied_g = float(brief.get('g', g))
    except (TypeError, ValueError):
        fail('盖体单边余量固定0.5mm；g不可覆盖')
    if supplied_g != g:
        fail('盖体单边余量固定0.5mm；g不可覆盖，盖外尺寸按实际板厚加两侧板厚和余量计算')
    if not all(math.isfinite(v) and v >= 0 for v in (ri, g)) or ri == 0:
        fail('Ri must be positive and g nonnegative')
    structure = brief.get('structure') or ('u_endplates' if max(L, W) >= H else 'u_l_t7u')
    if structure not in ('u_endplates', 'u_l_t7u'):
        fail('unsupported structure')
    offset = g + t
    finished = [L, W, H] if basis == 'finished_outer' else [L + 2*offset, W + 2*offset, H]
    if basis == 'finished_outer':
        L, W = L - 2*offset, W - 2*offset
    if min(L, W, H) <= 2*(ri+t):
        fail('box is too small for the selected thickness/radius')
    bd = 4.24 if t == 2 else 1.7*t
    k = float(brief.get('K', ((2*(ri+t)-bd)/(math.pi/2)-ri)/t))
    if not math.isfinite(k) or not 0 <= k <= 1:
        fail('K must be between 0 and 1')
    from plan_lid_fixings import plan_side_fixings
    try:
        auto_fixings=plan_side_fixings(L,W,overhang=offset,edge_inset=brief.get('fixing_edge_inset',12.0),max_pitch=brief.get('fixing_max_pitch',150.0))
    except ValueError as ex:
        fail(str(ex))
    fixings = {}
    for key, limit, default in (("long_x", L, auto_fixings["long_x"]),
                                ("short_y", W, auto_fixings["short_y"])):
        values = brief.get(key, default)
        if (not isinstance(values, list) or
                any(type(v) not in (int, float) or not math.isfinite(v) or not 0 < v < limit for v in values) or
                len(set(values)) != len(values)):
            fail(key + " must contain unique coordinates inside the body")
        if any(b-a>auto_fixings["max_pitch_rule_mm"]+1e-9 for a,b in zip(sorted(values),sorted(values)[1:])):
            fail(key+" screw spacing exceeds selected maximum; replan side connections")
        fixings[key] = values
    quantity = brief.get("quantity", 1)
    if type(quantity) is not int or quantity < 1:
        fail("quantity must be a positive integer")
    handles = brief.get("handles") or {}
    if handles:
        if (not isinstance(handles, dict) or
                set(handles) - {"profile", "cx", "cy", "cys", "rotations"} or
                handles.get("profile") != "handle-85-62-30-v1"):
            fail("handles needs the supported handle-85-62-30-v1 lid profile")
        handles = dict(handles)
        centers = handles.get("cx")
        if basis == 'finished_outer' and isinstance(centers, list):
            centers = [x-offset for x in centers]
            handles['cx'] = centers
            if handles.get('cy') is not None:
                handles['cy'] -= offset
        cy = W / 2 if handles.get("cy") is None else handles["cy"]
        if (not isinstance(centers, list) or not centers or
                any(type(x) not in (int, float) or not math.isfinite(x) or
                    not 18.3 < x < L - 18.3 for x in centers) or
                len(set(centers)) != len(centers) or
                type(cy) not in (int, float) or not math.isfinite(cy) or
                not 45.8 < cy < W - 45.8):
            fail("handle mounting holes must fit inside the lid")
    if handles.get('cys') is not None:
        cys=handles['cys']
        if (brief.get('review_adapter')!='mixed_end_ports_review' or
                not isinstance(cys,list) or len(cys)!=len(handles['cx']) or
                any(type(y) not in (int,float) or not math.isfinite(y) or not 45.8<y<W-45.8 for y in cys)):
            fail('independent handle Y centers require mixed_end_ports_review and one valid cys value per handle')
        if basis=='finished_outer': handles['cys']=[y-offset for y in cys]
    if handles.get('rotations') is not None:
        rotations=handles['rotations']
        if not isinstance(rotations,list) or len(rotations)!=len(handles['cx']) or any(type(r) not in (int,float) or r not in (0,90,180,270) for r in rotations):
            fail('handle rotations must be 0/90/180/270, one per center')
    panels = [h for h in brief.get('holes', []) if h.get('part_id') != 'LID']
    rects = brief.get('rect_cutouts') or []
    if (panels or rects) and basis != 'body_outer':
        fail('panel features require explicit body_outer coordinates')
    panel_ids = set()
    def panel_bounds(h, point, halfsize):
        part, axis = h.get('part_id'), h.get('axis')
        if structure == 'u_l_t7u' and part == 'U' and axis in ([1, 0, 0], [-1, 0, 0]):
            normal, face, tangents, limits = 0, (0, L), (1, 2), (W, H-t-(brief.get('q') or .2))
        elif part == 'U' and axis in ([0, 1, 0], [0, -1, 0]):
            normal, face, tangents, limits = 1, (0,), (0, 2), (L, H-t-(brief.get('q') or .2))
        elif part in ('END_L', 'END_R') and axis in ([1, 0, 0], [-1, 0, 0]):
            normal, face, tangents, limits = 0, ((0,) if part == 'END_L' else (L,)), (1, 2), (W, H-t-(brief.get('q') or .2))
        else:
            fail('unsupported panel part/axis')
        if (not isinstance(point, list) or len(point) != 3 or
                any(type(v) not in (int, float) or not math.isfinite(v) for v in point) or
                not any(abs(point[normal]-v) < 1e-6 for v in face)):
            fail('panel feature must lie on its declared outer face')
        if any(min(point[i], limit-point[i])-radius < ri+t
               for i, limit, radius in zip(tangents, limits, halfsize)):
            fail('panel feature crosses an edge/bend zone')
        if not h.get('id') or h['id'] in panel_ids:
            fail('panel feature IDs must be present and unique')
        panel_ids.add(h['id'])
    for h in panels:
        d = h.get('diameter')
        if type(d) not in (int, float) or not math.isfinite(d) or d <= 0:
            fail('panel diameter must be finite and positive')
        panel_bounds(h, h.get('point'), [d/2, d/2])
    lid_rectangles = brief.get('lid_rectangles') or []
    rectangle_ids = set()
    for opening in lid_rectangles:
        size, center = opening.get('size'), opening.get('center')
        radius = opening.get('corner_radius', 0)
        if (not isinstance(size, list) or len(size) != 2 or
                any(type(v) not in (int, float) or not math.isfinite(v) or v <= 0 for v in size) or
                not isinstance(center, list) or len(center) != 2 or
                any(type(v) not in (int, float) or not math.isfinite(v) for v in center) or
                type(radius) not in (int, float) or not math.isfinite(radius) or
                not 0 <= radius < min(size)/2):
            fail('lid_rectangles need center:[x,y], size:[width,height], and valid corner_radius')
        if not isinstance(opening.get('id'), str) or not opening['id'] or opening['id'] in rectangle_ids:
            fail('lid rectangle IDs must be present and unique')
        rectangle_ids.add(opening['id'])
        cx, cy = center
        hx, hy = size[0]/2, size[1]/2
        if min(cx+offset-hx, L+offset-cx-hx,
               cy+offset-hy, W+offset-cy-hy) < ri+t:
            fail('lid rectangular opening crosses the lid bend zone')
    centers=brief.get('panel_handle_centers') or {}
    if (not isinstance(centers,dict) or any(part not in ('END_L','END_R') or
            not isinstance(center,list) or len(center)!=2 or
            any(type(v) not in (int,float) or not math.isfinite(v) for v in center)
            for part,center in centers.items())):
        fail('panel_handle_centers must map END_L/END_R to finite [globalY,Z] centers')
    declared_parts={h['part_id'] for h in panels if h.get('purpose') == 'handle'}
    if set(centers)-declared_parts: fail('declared panel handle center has no handle hole group')
    for part in declared_parts:
        group=[h for h in panels if h['part_id']==part and h.get('purpose')=='handle']
        pts=sorted((h['point'][2],h['point'][1]) for h in group)
        cy,cz=centers.get(part,[W/2,(H-t-brief.get('q',.2))/2])
        if (part not in ('END_L','END_R') or len(pts)!=4 or
                any(abs(h['diameter']-6.6)>1e-6 for h in group) or
                abs(pts[0][0]-pts[1][0])>1e-6 or abs(pts[2][0]-pts[3][0])>1e-6 or
                any(abs(p-w)>1e-6 for p,w in zip(sorted((pts[1][1]-pts[0][1],pts[3][1]-pts[2][1])),(62,85))) or
                abs(pts[2][0]-pts[0][0]-30)>1e-6 or
                any(abs((a+b)/2-cy)>1e-6 for a,b in ((pts[0][1],pts[1][1]),(pts[2][1],pts[3][1]))) or
                abs(sum(p[0] for p in pts)/4-cz)>1e-6):
            fail('panel handle must match its declared center and 85/62/30,4x6.6 pattern')
        if brief.get('panel_handle_wide_down') and abs(pts[1][1]-pts[0][1]-85)>1e-6:
            fail('declared wide-down handle has the narrow row below')
    for h in rects:
        if h.get('part_id') not in ('U','END_L','END_R'):
            fail('rectangular openings require a supported U or external endplate face')
        size, radius = h.get('size_xy'), h.get('corner_radius', 0)
        if (not isinstance(size, list) or len(size) != 2 or
                any(type(v) not in (int, float) or not math.isfinite(v) or v <= 0 for v in size) or
                type(radius) not in (int, float) or not math.isfinite(radius) or
                not 0 <= radius < min(size)/2):
            fail('invalid rectangular panel opening')
        panel_bounds(h, h.get('center'), [v/2 for v in size])
    holes = []
    for h in brief.get("holes") or []:
        if h.get("part_id") != "LID":
            continue
        pt = h.get("point") or []
        if h.get("diameter") is None or len(pt) < 2:
            fail("each lid hole needs diameter and point")
        item = {"d": float(h["diameter"]), "x": float(pt[0]), "y": float(pt[1])}
        if basis == 'finished_outer':
            item['x'] -= offset
            item['y'] -= offset
        if not all(math.isfinite(v) for v in item.values()) or item['d'] <= 0:
            fail('hole diameter and coordinates must be finite; diameter must be positive')
        if h.get('axis', [0, 0, 1]) not in ([0, 0, 1], [0, 0, -1]):
            fail('LID hole axis must be vertical')
        if len(pt) > 2 and abs(float(pt[2])-H) > .001:
            fail('LID hole Z must equal the closed height')
        if h.get("d_bolt") and h.get("pitch"):
            item["d_bolt"] = float(h["d_bolt"])
            item["pitch"] = float(h["pitch"])
        circles = [(item['x'], item['y'], item['d'])]
        if item.get('d_bolt'):
            if not all(math.isfinite(item[key]) and item[key] > 0 for key in ('d_bolt', 'pitch')):
                fail('bolt diameter and pitch must be finite positive numbers')
            circles += [(item['x']+sx*item['pitch']/2, item['y']+sy*item['pitch']/2, item['d_bolt'])
                        for sx in (-1, 1) for sy in (-1, 1)]
        if any(min(x+offset, y+offset, L+offset-x, W+offset-y) < d/2+ri+t
               for x, y, d in circles):
            fail('functional hole crosses the lid bend zone')
        holes.append(item)
    if not holes and not panels and not rects and not lid_rectangles and not handles:
        fail("brief needs at least one functional hole")
    if structure == 'u_l_t7u' and any(h['part_id'] != 'U' or h.get('axis') not in ([1, 0, 0], [-1, 0, 0]) for h in panels + rects):
        fail('U+L panel features currently support the two X-normal U walls only')
    return {
        "customer_requirement_text": original,
        "customer_requirement_updates": updates,
        "order_id": str(brief.get('order_id', '')),
        "customer_image": brief.get('customer_image'),
        "customer_image_note": brief.get('customer_image_note'),
        "ordinary_local_dimensions_review": bool(brief.get('ordinary_local_dimensions_review', False)),
        "ordinary_side_fixings_review": bool(brief.get('ordinary_side_fixings_review', False)),
        "local_review_notes": list(brief.get('local_review_notes') or []),
        "show_review_overall_dimensions": bool(brief.get('show_review_overall_dimensions', False)),
        "detailed_lid_review": bool(brief.get('detailed_lid_review', False)),
        "lid_two_circle_review": bool(brief.get('lid_two_circle_review', False)),
        "compact_wrap_review": bool(brief.get('compact_wrap_review', False)),
        "structure": structure,
        "release": code,
        "material_cn": "201不锈钢",
        "dim_basis": "body_outer",
        "dimension_source": basis,
        "finished_outer_mm": finished,
        "height_basis": "total_incl_lid",
        "L": L, "W": W, "H": H, "t": t,
        "Ri": ri,
        "K": k,
        "kr_source": 'user' if 'K' in brief else ('t2_machine_BD4.24' if t == 2 else 'candidate_BD1.7t'),
        "g": g,
        "q": brief.get("q"),
        "skirt": float(brief.get("skirt", 15)),
        "corner_gap": float(brief.get("corner_gap", 0.2)),
        "corner_gap_source": "candidate",
        **fixings,
        "fixing_plan": {**auto_fixings, **fixings, "connection_count":2*sum(len(v) for v in fixings.values())},
        "quantity": quantity,
        "confirm": brief.get("confirm") or {},
        "handles": handles,
        "lid_ports": holes,
        "panel_holes": panels,
        "panel_handle_centers": centers,
        "mixed_end_ports_review": brief.get("review_adapter")=="mixed_end_ports_review",
        "rect_cutouts": rects,
        "lid_rectangles": lid_rectangles,
        "production_release": False,
    }


def main(argv):
    if len(argv) < 4 or argv[2] != "--output":
        fail("usage: golden_entry.py BRIEF.json --output OUT [--naming NAMING.json]")
    src = json.loads(Path(argv[1]).read_text())
    out = Path(argv[3]).resolve()
    naming = None
    if "--naming" in argv:
        naming = json.loads(Path(argv[argv.index("--naming") + 1]).read_text())
    code = (naming or {}).get("channel") and "-".join([
        naming["channel"], naming["material"], str(naming["thickness"]),
        naming["date"], str(naming["number"]), "v" + str(naming["factory_version"]),
    ])
    if not code:
        fail("naming file required; refusing to invent a drawing code")
    order_number = src.get('order_number')
    if not isinstance(order_number, str) or not order_number or not all(c.isascii() and (c.isalnum() or c in '._-') for c in order_number):
        fail('order_number must be the real customer order number; do not substitute date, sequence, price, or drawing code')
    if out.exists():
        fail("fresh output dir required")
    if src.get('lid_required') is False:
        from build_golden_body_only import execute as body_only_execute
        return body_only_execute(src,code,out,Path(argv[1]))
    job = pipe_brief(src, code)
    work_root = out.parent / "pipe"
    work_root.mkdir(parents=True)
    brief_path = work_root / "pipe.json"
    brief_path.write_text(json.dumps(job, ensure_ascii=False, indent=2))
    env = {**os.environ, "SM_JOB": str(brief_path), "SM_CJK_FONT": FONT}
    from execution_log import run_stage
    logs = work_root / 'logs'
    env['PYTHONPATH'] = str(PIPE)
    env['PYTHONUNBUFFERED'] = '1'
    def run(name, *cmd):
        return run_stage(logs, name, cmd, env=env)
    run('geometry', FC, '-B', PIPE / 'run.py', brief_path, work_root, '--geometry-only')
    run('cad_verify', FC, '-B', HERE / 'verify_golden_cad.py', work_root, brief_path)
    rep = json.loads((work_root / 'work/report.json').read_text())
    from conflict_checks import run as conflicts
    checks = conflicts({
        **rep['params'], 'K': job['K'], 'm4_count': len(rep['holes']),
        'deep_u': [{'part': 'U', 'wall_h': rep['params']['Hb'], 'inner_w': job['W']-2*job['t']}],
        'requested': {'handles': bool(job['handles']), 'roof_ports': bool(job['lid_ports'])},
        'features': {'handles': len(rep['handle_holes']), 'roof_ports': len(job['lid_ports'])},
    }, rep)
    (work_root / 'work/conflicts.json').write_text(json.dumps(checks, ensure_ascii=False, indent=2))
    if any(c['level'] == 'ERROR' for c in checks):
        fail('conflict check failed; see conflicts.json')
    stage = out / code
    shutil.copytree(work_root / 'stage' / code, stage)
    add = work_root / 'addendum-tools'
    add.mkdir()
    gold_dir = GOLD.parent
    for name in ('make_bend_pdf.py', 'pdf_common.py', 'bidir.py', 'views.py', 'engine_u_endplates.py'):
        (add / name).symlink_to(gold_dir / name)
    for line in (gold_dir / 'GOLDEN_SCRIPTS.sha256').read_text().splitlines():
        digest, name = line.split()
        if hashlib.sha256((gold_dir / name).read_bytes()).hexdigest() != digest:
            fail('golden manifest hash mismatch: '+name)
    run('golden_precheck', FC, '-B', HERE / 'check_bend_pdf_golden.py', work_root)
    # Use the installed TrueType CJK font; subset the actual sources and this order.
    from fontTools.ttLib import TTFont
    from fontTools.subset import Subsetter, Options
    font = TTFont(FONT, fontNumber=0)
    text = ''.join(p.read_text(errors='replace') for p in list(gold_dir.glob('*.py'))+[brief_path,work_root/'work/conflicts.json'])
    subset = Subsetter(options=Options())
    subset.populate(text=text+''.join(chr(c) for c in range(32, 127)))
    subset.subset(font)
    logs.mkdir(exist_ok=True)
    subset_path = logs / 'cjk-sub.ttf'
    font.save(subset_path)
    env['SM_CJK_FONT'] = str(subset_path)
    run('golden_pdf', FC, '-B', add / 'make_bend_pdf.py', work_root / 'work', stage)
    run('golden_postcheck', FC, '-B', HERE / 'check_bend_pdf_golden.py', work_root,
        '--strict-overlap', '--json-out', logs / 'golden_gate.json')
    pdfs = list(stage.glob('*_BEND_PDF_A3_CN.pdf'))
    if len(pdfs) != 1:
        fail('golden pdf missing')
    run('render', 'pdftoppm', '-png', '-r', '90', pdfs[0], work_root / 'page')
    pdf_dir = stage / 'PDF'
    pdf_dir.mkdir(exist_ok=True)
    pdf_final = pdf_dir / pdfs[0].name
    pdfs[0].replace(pdf_final)
    doc, evidence = stage / 'DOC', stage / 'EVIDENCE'
    doc.mkdir(); evidence.mkdir()
    rep = json.loads((work_root / 'work/report.json').read_text())
    from conflict_checks import m4_thin_sheet_warning_cn
    warning = m4_thin_sheet_warning_cn(job['t'], job['material_cn'])
    with (doc / f'{code}_BOM.csv').open('w') as stream:
        writer = csv.writer(stream)
        writer.writerow(['release', 'part', 'per_box', 'order_boxes', 'material', 'thickness_mm', 'flat_L_mm', 'flat_W_mm'])
        for name, part in rep['parts'].items():
            writer.writerow([code, name, 1, job['quantity'], job['material_cn'], job['t'], *part['flat_size']])
    with (doc / f'{code}_LID_HOLES.csv').open('w') as stream:
        writer = csv.writer(stream)
        writer.writerow(['release', 'formed_x_body_mm', 'formed_y_body_mm', 'diameter_mm'])
        check = json.loads((work_root / 'work/cad_verification.json').read_text())
        writer.writerows([code, *row] for row in check['roof_holes_from_STEP'])
    if job['panel_holes']:
        with (doc / f'{code}_PANEL_HOLES.csv').open('w') as stream:
            writer = csv.writer(stream)
            writer.writerow(['release', 'part', 'id', 'diameter_mm', 'formed_X', 'formed_Y', 'formed_Z'])
            writer.writerows([code, h['part_id'], h['id'], h['diameter'], *h['point']]
                             for h in check['panel_holes_from_STEP'])
    readme = (f'{code} 客户确认稿；production_release=false\n'
              f'合盖外尺寸 {job["finished_outer_mm"]} mm；{job["material_cn"]}；t={job["t"]}mm。\n'
              f'结构：{"U围＋L（L盖U，0缝0退让）＋03盖" if job["structure"] == "u_l_t7u" else "U＋两外封端板＋03盖"}；盖顶把手安装组{len(job["handles"].get("cx", []))}；端板把手孔{sum(h.get("purpose")=="handle" for h in job["panel_holes"])}个。\n'
              f'Ri={job["Ri"]}；K={job["K"]}；来源{job["kr_source"]}；工厂试折未标定。\n'
              '孔坐标详见源需求、解析参数、STEP回读报告及PDF孔表；接口小孔按本单明确孔径制作。\n'
              '盖-体：箱体Ø3.3攻M4、盖裙Ø4.5；'+warning+'。\n'
              'NEST仅一套；单件CUT与NEST择一加工，勿重复切割。\n'
              '图纸PDF仅由skill金样五文件生成；完整日志及各阶段资源记录见EVIDENCE。\n'
              '实物试折试装未进行，非生产放行。\n')
    (doc / f'{code}_README.txt').write_text(readme)
    change_log = src.get('change_log') or ['首版确认稿；几何和孔位按来源资料制作。']
    (doc / f'{code}_CHANGELOG.txt').write_text('\n'.join(change_log) + '\n', encoding='utf-8')
    (doc / f'{code}_CUSTOMER_REQUIREMENT.txt').write_text(job['customer_requirement_text'], encoding='utf-8')
    (doc / f'{code}_PARAMS.json').write_text(json.dumps(job, ensure_ascii=False, indent=2))
    for folder in (work_root / 'work', logs):
        for p in sorted(folder.iterdir()):
            if p.is_file() and p.suffix in ('.json', '.jsonl', '.log'):
                shutil.copy2(p, evidence / (code+'_'+p.name))
    for name, p in [('source_brief.json', Path(argv[1])), ('resolved_brief.json', brief_path)]:
        shutil.copy2(p, evidence / (code+'_'+name))
    sources = list(PIPE.glob('*.py'))+list(gold_dir.glob('*.py'))+[
        Path(__file__), HERE / 'execution_log.py', HERE / 'verify_golden_cad.py',
        HERE / 'check_bend_pdf_golden.py', HERE / 'native03_check.py', HERE / 'corner03.py',
        HERE / 'rect_cutout_tool.py', HERE / 'dxf_topology.py']
    (evidence / f'{code}_SCRIPT_SHA256.json').write_text(json.dumps(
        {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in sources}, indent=2))
    preview = stage / 'PREVIEW'; preview.mkdir(exist_ok=True)
    for p in work_root.glob('page-*.png'):
        shutil.copy2(p, preview / (code+'_'+p.name))
    run('package', FC, '-B', HERE / 'release_package.py', 'package', stage, code,
        '--order-number', order_number, '--zip', out / f'{code}_CONFIRM_DRAFT.zip', '--dxf-python', FC,
        '--pdf-max-pages', '6')
    print(json.dumps({"ok": True, "pdf": str(pdf_final), "drawing_code": code,
                      "pipeline": "bend-pdf-golden-001-visual",
                      "production_release": False}, ensure_ascii=False))


if __name__ == "__main__":
    main(sys.argv)
