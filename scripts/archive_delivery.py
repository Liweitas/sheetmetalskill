#!/usr/bin/env python3
"""Place a verified drawing stage under the fixed local archive; preserve bytes.

This is a filesystem/ZIP integrity step, never a manufacturing acceptance gate.
The CLI deliberately has no configurable root. Tests may inject an isolated root
through the Python API without writing customer folders.
"""
import argparse
import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import tempfile
import zipfile

ARCHIVE_ROOT = Path('/Users/liweitas001/Desktop/aiqing/work/drawing/客户图纸')


def component(value, field):
    if (not isinstance(value, str) or not value or value != value.strip()
            or value in ('.', '..', 'SUPERSEDED', 'CURRENT.json')
            or value.startswith('.') or any(c in value for c in '/\\\x00')
            or any(ord(c) < 32 for c in value)):
        raise ValueError(f'{field}: expected one nonempty safe path component')
    return value


def plan(date, version, order_number=None, project_name=None, *, root=ARCHIVE_ROOT):
    if not re.fullmatch(r'\d{8}', date):
        raise ValueError('date must be YYYYMMDD')
    datetime.datetime.strptime(date, '%Y%m%d')
    component(version, 'version')
    if not re.search(r'(?:-|_)v[1-9]\d*$', version):
        raise ValueError('version must end in -vN or _vN, N>=1')
    if (order_number is None) == (project_name is None):
        raise ValueError('provide exactly one of order_number and project_name')
    identity = component(order_number if order_number is not None else project_name, 'identity')
    if identity in ('无订单', '_资料'):
        raise ValueError('identity is a reserved archive namespace')
    fixed_root = Path(root).resolve()
    parent = fixed_root / date
    kind = 'order' if order_number is not None else 'project'
    if fixed_root.exists():
        for day in fixed_root.iterdir():
            if not re.fullmatch(r'\d{8}', day.name) or day.name == date or not day.is_dir():
                continue
            registered = day / identity if kind == 'order' else day / '无订单' / identity
            if (registered / 'CURRENT.json').exists():
                raise ValueError(f'identity already registered on {day.name}; keep that date: {registered}')
    if kind == 'project':
        parent /= '无订单'
    parent /= identity
    # A linked identity/date directory must not redirect delivery outside the root.
    if not parent.resolve().is_relative_to(Path(root).resolve()):
        raise ValueError('archive parent resolves outside fixed root')
    zip_name = version + '_CONFIRM_DRAFT.zip'
    return dict(kind=kind, identity=identity, date=date, version=version,
                parent=str(parent), directory=str(parent / version),
                zip=str(parent / zip_name), sha256=str(parent / (zip_name + '.sha256')),
                zip_prefix=f'{identity}/{version}/')


def digest(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda: f.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def inventory(stage):
    stage = Path(stage)
    items = {}
    for p in sorted(stage.rglob('*')):
        if p.is_symlink():
            raise ValueError(f'stage contains symlink: {p.relative_to(stage)}')
        if p.is_file():
            items[str(p.relative_to(stage))] = digest(p)
    if not items:
        raise ValueError('stage is empty')
    return items


def archive(stage, date, version, order_number=None, project_name=None, *, root=ARCHIVE_ROOT):
    paths = plan(date, version, order_number, project_name, root=root)
    stage = Path(stage).resolve(strict=True)
    if not stage.is_dir():
        raise ValueError('stage must be a complete version directory')
    parent = Path(paths['parent'])
    if parent.resolve().is_relative_to(stage) or stage.is_relative_to(parent.resolve()):
        raise ValueError('stage and destination identity directory must be separate')
    before = inventory(stage)
    parent.mkdir(parents=True, exist_ok=True)
    lock = parent / '.archive.lock'
    try:
        fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError:
        raise ValueError('another archive operation holds .archive.lock') from None
    os.close(fd)
    moved = []
    installed = []
    temp = None
    try:
        current_path = parent / 'CURRENT.json'
        previous = json.loads(current_path.read_text()) if current_path.exists() else None
        for target in ('directory', 'zip', 'sha256'):
            if Path(paths[target]).exists():
                raise ValueError(f'refusing to overwrite existing {target}: {paths[target]}')
        if previous:
            if any(previous.get(k) != paths[k] for k in ('kind', 'identity', 'date')):
                raise ValueError('CURRENT.json identity differs from requested identity')
            old_version = component(previous.get('version'), 'previous version')
            old_match = re.fullmatch(r'(.+?)(?:-|_)v([1-9]\d*)', old_version)
            if old_match is None:
                raise ValueError('CURRENT.json contains invalid previous version')
            old_prefix, old_n = old_match.groups()
            new_prefix, new_n = re.fullmatch(r'(.+?)(?:-|_)v(\d+)', version).groups()
            if old_prefix != new_prefix or int(new_n) <= int(old_n):
                raise ValueError('same project must keep version prefix and increase vN')
        temp = Path(tempfile.mkdtemp(prefix='.archive-', dir=parent))
        staged = temp / version
        shutil.copytree(stage, staged)
        if inventory(staged) != before:
            raise ValueError('stage copy changed bytes')
        zip_path = temp / Path(paths['zip']).name
        with zipfile.ZipFile(zip_path, 'x', zipfile.ZIP_DEFLATED) as z:
            for rel in before:
                z.write(staged / rel, paths['zip_prefix'] + rel)
        with zipfile.ZipFile(zip_path) as z:
            expected = {paths['zip_prefix'] + rel for rel in before}
            if set(z.namelist()) != expected or len(z.namelist()) != len(expected) or z.testzip():
                raise ValueError('ZIP membership or CRC verification failed')
            for rel, sha in before.items():
                if hashlib.sha256(z.read(paths['zip_prefix'] + rel)).hexdigest() != sha:
                    raise ValueError(f'ZIP byte verification failed: {rel}')
        if inventory(stage) != before:
            raise ValueError('source stage changed during archive')
        zip_hash = digest(zip_path)
        sidecar = temp / Path(paths['sha256']).name
        sidecar.write_text(f'{zip_hash}  {zip_path.name}\n')
        result = dict(paths, zip_sha256=zip_hash, file_count=len(before),
                      archive_integrity_verified=True, manufacturing_acceptance='not assessed')
        new_current = temp / 'CURRENT.json'
        new_current.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n')
        if previous:
            old = plan(date, previous['version'], order_number, project_name, root=root)
            superseded = parent / 'SUPERSEDED'
            if superseded.is_symlink():
                raise ValueError('SUPERSEDED must not be a symlink')
            old_files = [Path(old[k]) for k in ('directory', 'zip', 'sha256')]
            if not all(p.exists() for p in old_files):
                raise ValueError('registered previous version is incomplete; preserve it for inspection')
            if any((superseded / p.name).exists() for p in old_files):
                raise ValueError('superseded version already exists; refusing to overwrite')
            superseded.mkdir(exist_ok=True)
            for p in old_files:
                dest = superseded / p.name
                p.rename(dest)
                moved.append((dest, p))
        for original, target in ((staged, Path(paths['directory'])),
                                 (zip_path, Path(paths['zip'])),
                                 (sidecar, Path(paths['sha256']))):
            original.rename(target)
            installed.append(target)
        # Commit the current pointer last. On prior failure roll back all moved paths.
        os.replace(new_current, current_path)
        return result
    except Exception:
        for target in reversed(installed):
            if target.is_dir():
                shutil.rmtree(target)
            elif target.exists():
                target.unlink()
        for archived, original in reversed(moved):
            archived.rename(original)
        raise
    finally:
        if temp is not None:
            shutil.rmtree(temp, ignore_errors=True)
        lock.unlink()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['plan', 'archive'])
    parser.add_argument('stage', nargs='?')
    parser.add_argument('--date', required=True)
    parser.add_argument('--version', required=True)
    identity = parser.add_mutually_exclusive_group(required=True)
    identity.add_argument('--order-number')
    identity.add_argument('--project-name')
    args = parser.parse_args()
    if args.action == 'archive' and args.stage is None:
        parser.error('archive requires STAGE')
    if args.action == 'plan' and args.stage is not None:
        parser.error('plan does not accept STAGE')
    options = dict(date=args.date, version=args.version,
                   order_number=args.order_number, project_name=args.project_name)
    try:
        result = archive(args.stage, **options) if args.action == 'archive' else plan(**options)
    except (ValueError, OSError, json.JSONDecodeError) as e:
        print(json.dumps({'ok': False, 'error': str(e)}, ensure_ascii=False))
        return 2
    print(json.dumps({'ok': True, **result}, ensure_ascii=False, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
