"""Validate locally supplied SPT archives or directories without exporting game assets."""
import argparse
import json
from pathlib import Path
import zipfile

from arika.formats import scripts


def inputs(path):
    if path.is_dir():
        for item in sorted(path.rglob('*')):
            if item.is_file() and item.suffix.lower() == '.spt':
                yield str(item), item.read_bytes()
    elif zipfile.is_zipfile(path):
        with zipfile.ZipFile(path) as archive:
            for item in archive.infolist():
                if not item.is_dir() and item.filename.lower().endswith('.spt'):
                    yield item.filename, archive.read(item)
    else:
        yield str(path), path.read_bytes()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('builds', nargs='+', help='BUILD=local archive or directory')
    args = parser.parse_args()
    report = {}
    for spec in args.builds:
        build, sep, location = spec.partition('=')
        if not sep or not build or build in report:
            parser.error('expected unique BUILD=path arguments')
        row = report[build] = {'scripts': 0, 'passed': 0, 'failures': []}
        for name, original in inputs(Path(location)):
            row['scripts'] += 1
            try:
                for readable, entries, branches in (
                        (False, False, False), (True, False, False),
                        (True, True, False), (True, True, True)):
                    source = scripts.export_source(original, readable=readable,
                                                   symbolic_entries=entries,
                                                   symbolic_branches=branches)
                    if scripts.compile_source(source, allow_forward_references=branches) != original:
                        raise ValueError('compiled bytes differ')
                    if scripts.compile_source_edit(original, source,
                                                   allow_forward_references=branches) != original:
                        raise ValueError('guarded import bytes differ')
                row['passed'] += 1
            except Exception as error:
                row['failures'].append({'path': name, 'error': str(error)})
        if not row['scripts']:
            row['failures'].append({'error': 'no SPT files found'})
    print(json.dumps(report, indent=2))
    return int(any(row['failures'] for row in report.values()))


if __name__ == '__main__':
    raise SystemExit(main())
