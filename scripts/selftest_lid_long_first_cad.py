#!/usr/bin/env python3
"""Actual synthetic STEP/native-unfold checks for both rectangular lid long axes.
Run in the configured FreeCAD Python, with --sheetmetal-path. Never reads user CAD.
"""
import argparse,ast,itertools,json,math,sys
from pathlib import Path

def main():
 p=argparse.ArgumentParser();p.add_argument('--output',required=True);p.add_argument('--sheetmetal-path',required=True);p.add_argument('--builder',choices=['core','golden_pipeline'],default='core');a=p.parse_args();out=Path(a.output);out.mkdir(parents=True,exist_ok=False);sys.path.insert(0,a.sheetmetal_path)
 import FreeCAD as F,Part,SheetMetalNewUnfolder as NU
 from measured_unfold import get_unfold
 from formed_isometric import track_bends,records
 from cad_dxf import write_dxf
 from corner03 import profile,check_dxf
 from lid_fold_order import plan
 if a.builder=='golden_pipeline':
  builder=Path(__file__).resolve().parents[1]/'pipelines/u_endplates/build.py';tree=ast.parse(builder.read_text());funcs=[n for n in tree.body if isinstance(n,ast.FunctionDef)and n.name in ['_reflect','lid03']]
 else:
  builder=Path(__file__).with_name('cad_build.py');tree=ast.parse(builder.read_text());mainfn=next(n for n in tree.body if isinstance(n,ast.FunctionDef)and n.name=='main');funcs=[n for n in mainfn.body if isinstance(n,ast.FunctionDef)and n.name in ['box','reflect','lid03']]
 results=[]
 for label,L,W,t in [('long_x',240.,160.,1.),('long_y',160.,240.,1.2)]:
  ri=.5;ro=ri+t;g=.5;H=80.;skirt=15.;cg=.2;env=dict(F=F,Part=Part,V=F.Vector,math=math,itertools=itertools,L=L,W=W,t=t,ri=ri,ro=ro,g=g,H=H,skirt=skirt,cg=cg);env.update(CORNER_GAP=cg,_it=itertools);exec(compile(ast.Module(body=funcs,type_ignores=[]),str(builder),'exec'),env);built=env['lid03']();lid=built[0]if a.builder=='golden_pipeline'else built;lid.check(True);path=out/(label+'_formed.step');lid.exportStep(str(path));lid=Part.read(str(path));lid.check(True);assert lid.isValid()and len(lid.Solids)==1
  d=F.newDocument('LongFirst');obj=d.addObject('Part::Feature','Lid');obj.Shape=lid;root=max([(i,f)for i,f in enumerate(lid.Faces,1)if isinstance(f.Surface,Part.Plane)and f.normalAt(0,0).z>.999],key=lambda r:r[1].Area)[0]
  with track_bends(NU):(_,flat,lines,normal,bends),measure=get_unfold(NU.BendAllowanceCalculator.from_single_value(.4,'ansi'),obj,'Face'+str(root),t)
  rot=F.Placement(F.Vector(),F.Rotation(normal,F.Vector(0,0,1))).toMatrix();flat=flat.transformed(rot);lines=lines.transformed(rot);b=flat.BoundBox;delta=F.Vector(-b.XMin,-b.YMin,-b.ZMax);flat.translate(delta);lines.translate(delta);matrix=F.Placement(delta,F.Rotation()).toMatrix().multiply(rot);br=records(bends,matrix,root,normal,[[list(v)[:2]for v in e.discretize(Number=2)]for e in lines.Edges]);ops=plan(br,outline_spans_xy=[flat.BoundBox.XLength,flat.BoundBox.YLength]);assert [r['fold_group']for r in ops]==['long','long','short','short']
  expected_axis=0 if L>W else 1
  for op in ops[:2]:
   aa,bb=op['flat_line_mm'];assert (0 if abs(bb[0]-aa[0])>abs(bb[1]-aa[1])else 1)==expected_axis
  skin=max([f for f in flat.Faces if isinstance(f.Surface,Part.Plane)and f.normalAt(0,0).z>.999],key=lambda f:f.Area);cut=out/(label+'_CUT.dxf');write_dxf(cut,skin);ba=math.pi/2*(ri+.4*t);s=dict(profile(t,ri,skirt,cg,ba,long_axis='x'if L>W else'y'),flat_size=[flat.BoundBox.XLength,flat.BoundBox.YLength]);assert check_dxf(cut,s)['actual_sloped_edges']==8;legacy=dict(profile(t,ri,skirt,cg,ba,fold_order='short_first_legacy',long_axis='x'if L>W else'y'),flat_size=s['flat_size'])
  try:check_dxf(cut,legacy)
  except ValueError:rejected=True
  else:raise AssertionError('opposite opening was accepted')
  results.append({'case':label,'L_W_t':[L,W,t],'STEP_strict':True,'actual_native_unfold':True,'eight_correctly_oriented_slopes':True,'opposite_opening_rejected':rejected,'operations':ops,'thickness_measurement':measure});F.closeDocument(d.Name)
 result={'synthetic_actual_CAD_tests_only':True,'builder':a.builder,'builder_source':str(builder),'cases':results,'production_release':False};(out/'CAD_TEST_RESULT.json').write_text(json.dumps(result,ensure_ascii=False,indent=2));print(json.dumps({'cases':len(results),'all_pass':True}))
if __name__=='__main__':main()
