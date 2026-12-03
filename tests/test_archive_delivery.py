import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import archive_delivery as AD


class FixedArchive(unittest.TestCase):
    def stage(self, root, text='content'):
        stage = root / 'stage'
        (stage / 'PDF').mkdir(parents=True)
        (stage / 'PDF/图纸.pdf').write_bytes(text.encode())
        (stage / 'DXF/NEST').mkdir(parents=True)
        (stage / 'DXF/NEST/套料.dxf').write_bytes(b'CAD bytes unchanged\r\n')
        return stage

    def test_real_order_roundtrip_preserves_all_stage_bytes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            stage = self.stage(root)
            before = AD.inventory(stage)
            p = AD.archive(stage, '20261203', 'S-201-1-20261203-001-v1',
                           order_number='3316998865128012695', root=root / '客户图纸')
            self.assertEqual(before, AD.inventory(stage))
            self.assertEqual(before, AD.inventory(p['directory']))
            with zipfile.ZipFile(p['zip']) as z:
                self.assertEqual(set(z.namelist()), {p['zip_prefix'] + rel for rel in before})
                self.assertEqual(z.read(p['zip_prefix'] + 'DXF/NEST/套料.dxf'),
                                 (stage / 'DXF/NEST/套料.dxf').read_bytes())

    def test_no_order_is_project_namespace_not_invented_order(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            p = AD.archive(self.stage(root), '20261203', '挂架_冷板1.2_v5',
                           project_name='挂架', root=root / '客户图纸')
            self.assertEqual(Path(p['parent']), (root / '客户图纸/20261203/无订单/挂架').resolve())
            self.assertEqual(p['kind'], 'project')
            self.assertEqual(p['zip_prefix'], '挂架/挂架_冷板1.2_v5/')

    def test_revision_preserves_old_package_and_unregistered_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            stage = self.stage(root)
            opts = dict(date='20261203', project_name='挂架', root=root / '客户图纸')
            p1 = AD.archive(stage, version='挂架_v1', **opts)
            old_zip = Path(p1['zip']).read_bytes()
            unrelated = Path(p1['parent']) / '客户补充.txt'
            unrelated.write_text('keep')
            (stage / 'PDF/图纸.pdf').write_bytes(b'new drawing')
            p2 = AD.archive(stage, version='挂架_v2', **opts)
            self.assertEqual((Path(p1['parent']) / 'SUPERSEDED' / Path(p1['zip']).name).read_bytes(), old_zip)
            self.assertFalse(Path(p1['directory']).exists())
            self.assertTrue(Path(p2['directory']).exists())
            self.assertEqual(unrelated.read_text(), 'keep')
            self.assertEqual(json.loads((Path(p2['parent']) / 'CURRENT.json').read_text())['version'], '挂架_v2')
            with self.assertRaises(ValueError):
                AD.archive(stage, version='挂架_v1', **opts)

    def test_failed_publication_rolls_back_old_paths(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            stage = self.stage(root)
            opts = dict(date='20261203', project_name='挂架', root=root / '客户图纸')
            p1 = AD.archive(stage, version='挂架_v1', **opts)
            pointer = (Path(p1['parent']) / 'CURRENT.json').read_bytes()
            with patch.object(AD.os, 'replace', side_effect=OSError('simulated current-pointer failure')):
                with self.assertRaises(OSError):
                    AD.archive(stage, version='挂架_v2', **opts)
            self.assertEqual((Path(p1['parent']) / 'CURRENT.json').read_bytes(), pointer)
            self.assertTrue(Path(p1['zip']).is_file())
            self.assertTrue(Path(p1['directory']).is_dir())
            self.assertFalse((Path(p1['parent']) / '挂架_v2').exists())
            self.assertFalse((Path(p1['parent']) / '.archive.lock').exists())

    def test_registered_identity_cannot_drift_to_another_date(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            stage = self.stage(root)
            opts = dict(project_name='挂架', root=root / '客户图纸')
            p = AD.archive(stage, '20261203', '挂架_v1', **opts)
            with self.assertRaisesRegex(ValueError, 'already registered on 20261203'):
                AD.archive(stage, '20261204', '挂架_v2', **opts)
            self.assertTrue(Path(p['zip']).exists())
            self.assertFalse((root / '客户图纸/20261204').exists())

    def test_existing_unregistered_version_is_not_overwritten(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            stage = self.stage(root)
            opts = dict(project_name='挂架', root=root / '客户图纸')
            p = AD.plan('20261203', '挂架_v1', **opts)
            dest = Path(p['directory'])
            dest.mkdir(parents=True)
            (dest / '客户原文件.step').write_bytes(b'preserve')
            with self.assertRaisesRegex(ValueError, 'refusing to overwrite'):
                AD.archive(stage, '20261203', '挂架_v1', **opts)
            self.assertEqual((dest / '客户原文件.step').read_bytes(), b'preserve')

    def test_path_escape_or_symlink_does_not_publish(self):
        for identity in ['../other', 'a/b', '', '..', 'CURRENT.json', '无订单']:
            with self.assertRaises(ValueError):
                AD.plan('20261203', '挂架_v1', project_name=identity)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            stage = self.stage(root)
            (stage / 'secret-link').symlink_to(root / 'outside')
            with self.assertRaises(ValueError):
                AD.archive(stage, '20261203', '挂架_v1', project_name='挂架', root=root / '客户图纸')
            self.assertFalse((root / '客户图纸').exists())


if __name__ == '__main__':
    unittest.main()
