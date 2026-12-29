import copy,json,math,sys,tempfile,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'scripts'))
from workshop_records import bend_result,calibrate,validate_review,load,export
class WorkshopRecords(unittest.TestCase):
 def coupon(self,id='S1'):
  k=.4;t=1;ri=1;ba=math.pi/2*(ri+k*t);flat=50-(2*(ri+t)-ba)
  return dict(sample_id=id,material='DEMO_ONLY',batch='DEMO',nominal_t_mm=1,machine_id='DEMO',punch_id='DEMO',die_id='DEMO',die_v_mm=6,target_inside_angle_deg=90,process='air_bend',evidence='test-only synthetic fixture',actual_t_mm=t,actual_ri_mm=ri,flat_length_mm=flat,outside_a_mm=30,outside_b_mm=20,inside_angle_deg=90,bend_count=1,dimension_basis='outside_virtual_sharp')
 def test_single_90_degree_virtual_sharp_coupon(self):
  r=bend_result(self.coupon());self.assertAlmostEqual(r['K_ANSI'],.4);self.assertAlmostEqual(r['bend_allowance_mm'],math.pi/2*1.4)
 def test_non_right_angle_is_converted_from_inside_angle(self):
  r=self.coupon();inside=120;alpha=math.radians(180-inside);r.update(inside_angle_deg=inside,flat_length_mm=50-(4*math.tan(alpha/2)-alpha*1.4));self.assertAlmostEqual(bend_result(r)['K_ANSI'],.4)
 def test_bad_basis_or_multibend_is_rejected(self):
  for update in [dict(dimension_basis='inside'),dict(bend_count=2),dict(actual_t_mm=0),dict(actual_t_mm=True),dict(inside_angle_deg=180),dict(flat_length_mm=float('nan')),dict(flat_length_mm=10)]:
   with self.subTest(update=update),self.assertRaises(ValueError):bend_result(self.coupon()|update)
 def test_independent_groups_and_no_automatic_approval(self):
  rs=[self.coupon(str(i))for i in range(3)];r=calibrate(rs);self.assertTrue(r[0]['minimum_sample_count_met']);self.assertFalse(r[0]['manufacturing_approved'])
  rs[2]['machine_id']='DIFFERENT';r=calibrate(rs);self.assertEqual(sorted(x['sample_count']for x in r),[1,2]);self.assertTrue(all(not x['minimum_sample_count_met']for x in r))
 def test_missing_evidence_or_duplicate_sample_rejected(self):
  for records in [[],[self.coupon(),self.coupon()],[self.coupon()|dict(evidence='')]]:
   with self.assertRaises(ValueError):calibrate(records)
 def test_review_cannot_pass_blank_or_unsupported_na(self):
  r=load('drawing-checklist-v1.json');r.update(project_id='TEST',release='TEST-v1');self.assertFalse(validate_review(r)['record_complete'])
  for row in r['items']:row.update(result='通过',evidence='test fixture only',reviewer='TEST',reviewed_at='2026-12-29')
  self.assertTrue(validate_review(r)['record_complete']);r['items'][0].update(result='不适用',na_reason='');self.assertFalse(validate_review(r)['record_complete']);r['items'][0]['na_reason']='synthetic N/A rationale';self.assertTrue(validate_review(r)['record_complete'])
 def test_catalog_preserves_sources_and_unknown_standoff_length(self):
  rows={r['id']:r for r in load('hardware-catalog-v1.json')['items']};self.assertEqual(rows['GUIDE-M4-NUT']['hole_mm'],5.4);self.assertEqual(rows['PEM-SP-M4-1']['hole_mm'],5.41);self.assertIsNone(rows['PENDING-M4-STANDOFF']['hole_mm']);self.assertIsNone(rows['PENDING-M4-STANDOFF']['length_mm']);self.assertTrue(all(not r['shop_qualified']for r in rows.values()));self.assertEqual(load('bend-trials-v1.json')['records'],[])
 def test_export_creates_readable_workbook_and_does_not_overwrite(self):
  from openpyxl import load_workbook
  with tempfile.TemporaryDirectory()as tmp:
   out=Path(tmp)/'records';r=export(out,'TEST-v1');self.assertEqual(r['check_items'],32);self.assertEqual(r['hardware_entries'],13)
   wb=load_workbook(out/'TEST-v1_WORKSHOP_RECORDS.xlsx');self.assertEqual(len(wb.sheetnames),5);self.assertEqual(wb['出图检查']['E2'].value,'未检查');self.assertIn('RADIANS(180-J2)',wb['试折实测']['Q2'].value);self.assertTrue(wb.calculation.fullCalcOnLoad);wb.close()
   with self.assertRaises(ValueError):export(out,'TEST-v1')
if __name__=='__main__':unittest.main()
