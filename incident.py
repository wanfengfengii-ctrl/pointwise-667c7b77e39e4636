import argparse
import sys
import unittest
from pathlib import Path

from scenario import CUTS, crash_case, crash_child, online_case

MARKER = 'ARCHIVE_TRANSFER_MISMATCH'


def main(argv=None):
    parser = argparse.ArgumentParser(description='Reproduce a joint scan shift from a clean starting volume.')
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--case', choices=('move-refill', 'crash-cuts'))
    mode.add_argument('--demo', action='store_true')
    mode.add_argument('--verify', action='store_true')
    mode.add_argument('--child', nargs=2, metavar=('CUT', 'DIRECTORY'), help=argparse.SUPPRESS)
    options = parser.parse_args(argv)
    if options.child:
        cut, path = options.child
        if cut not in CUTS:
            parser.error('unknown cut')
        crash_child(cut, Path(path))
        return 2
    issues = []
    originals_ok = True
    try:
        if options.verify:
            directory = Path(__file__).resolve().parent / 'tests'
            suite = unittest.defaultTestLoader.discover(str(directory))
            originals_ok = unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful()
        if options.case == 'move-refill' or options.demo or options.verify:
            issues.extend(online_case())
        if options.case == 'crash-cuts' or options.verify:
            for cut in CUTS:
                issues.extend(crash_case(cut))
        if options.demo:
            issues.extend(crash_case('pack-short'))
    except Exception as exc:
        print(f'FIXTURE_ERROR {type(exc).__name__}: {exc}', file=sys.stderr)
        return 2
    for issue in issues:
        print(f'{MARKER} {issue}', flush=True)
    if options.demo:
        return 0
    return int(bool(issues) or not originals_ok)


if __name__ == '__main__':
    sys.exit(main())
