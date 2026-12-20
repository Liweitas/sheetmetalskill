import sys,unittest,copy,math,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT/'scripts'),str(ROOT/'tests')]
from lid_fold_order import plan
from corner03 import profile,check_dxf
import test_lid_defaults03 as fixtures
class LongFirstGeometry(unittest.TestCase):
 def test_wrong_opening_with_eight_slopes_is_rejected(self):
  args=(1,.5,15,.2,math.pi/2*.9);correct=dict(profile(*args),flat_size=[260,170]);legacy=dict(profile(*args,fold_order='short_first_legacy'),flat_size=[260,170])
  with tempfile.TemporaryDirectory()as tmp:
   p=Path(tmp)/'legacy.dxf';fixtures.Actual03Planar().make_dxf(p,legacy)
   self.assertEqual(check_dxf(p,legacy)['actual_sloped_edges'],8)
   with self.assertRaises(ValueError):check_dxf(p,correct)
 def test_tall_outline_uses_actual_long_axis(self):
  x=profile(1,.5,15,.2,1.4,long_axis='x');y=profile(1,.5,15,.2,1.4,long_axis='y')
  self.assertEqual(y['P1'],x['P3'][::-1]);self.assertEqual(y['P3'],x['P1'][::-1]);self.assertEqual(x['long_skirt_retreat'],1.2);self.assertEqual(x['short_skirt_retreat'],0)
 def test_native_ids_and_input_order_do_not_choose_operations(self):
  bends=[{'id':'B1','flat_line_mm':[[0,0],[0,80]]},{'id':'B2','flat_line_mm':[[0,0],[160,0]]},{'id':'B3','flat_line_mm':[[160,0],[160,80]]},{'id':'B4','flat_line_mm':[[0,80],[160,80]]}];old=copy.deepcopy(bends);r=plan(bends)
  self.assertEqual([b['native_id']for b in r],['B2','B4','B1','B3']);self.assertEqual([b['fold_group']for b in r],['long','long','short','short']);self.assertEqual(bends,old)
 def test_unsupported_partial_lid_is_blocked(self):
  with self.assertRaises(ValueError):plan([{'flat_line_mm':[[0,0],[20,0]]}])
 def test_near_square_retreat_does_not_reverse_nominal_long_pair(self):
  bends=[{'id':'native1','flat_line_mm':[[0,0],[0,239]]},{'id':'native2','flat_line_mm':[[0,0],[238,0]]},{'id':'native3','flat_line_mm':[[238,0],[238,239]]},{'id':'native4','flat_line_mm':[[0,239],[238,239]]}]
  r=plan(bends,outline_spans_xy=[260,259])
  self.assertEqual([x['native_id']for x in r[:2]],['native2','native4'])
if __name__=='__main__':unittest.main()
