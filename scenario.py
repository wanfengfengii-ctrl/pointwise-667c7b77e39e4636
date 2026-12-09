import hashlib
import json
import os
import signal
import struct
import subprocess
import sys
import tempfile
import threading
from contextlib import contextmanager
from pathlib import Path

from jointscan import Hooks, Store

MIB = 1 << 20
BEFORE = {
    'pending': {10: (2, 6), 12: (5, 9), **{n: (-n, n) for n in range(13, 19)}},
    'formal': {10: (8, 9), 11: (7, 7), 19: (-19, 19), 20: (-20, 20)},
}
REFILL = (30, 31)
CUTS = ('move-short', 'move-synced', 'pack-short')


def make_raw(pair):
    return struct.pack('<hh', *pair) * (MIB // 4)


def seed(store):
    for group, points in BEFORE.items():
        for point, pair in points.items():
            store.put(group, point, make_raw(pair))


def expected(moved=False, refilled=False, continued=False):
    views = {group: dict(points) for group, points in BEFORE.items()}
    if moved:
        views['formal'].update(views['pending'])
        views['pending'].clear()
    if refilled:
        views['pending'][10] = REFILL
    if continued:
        views['formal'][20] = (-32, 45)
    return views


def read_both(store):
    views = {}
    for group in ('pending', 'formal'):
        with store.snapshot(group) as cursor:
            views[group] = tuple(cursor)
    return views


def describe(rows):
    point10 = next((row for row in rows if row.point == 10), None)
    item = None
    if point10 is not None:
        item = {'first': struct.unpack_from('<hh', point10.raw), 'peak': point10.peak,
                'sha256': hashlib.sha256(point10.raw).hexdigest()}
    return {'points': [row.point for row in rows], 'point10': item}


def print_views(stage, views, **meta):
    data = {group: describe(rows) for group, rows in views.items()}
    print(stage, json.dumps(dict(data, **meta), sort_keys=True), flush=True)


def compare(stage, observed, wanted, issues):
    for group, rows in observed.items():
        points = wanted[group]
        if [row.point for row in rows] != sorted(points):
            issues.append(f'{stage}.{group} points={list(r.point for r in rows)} expected={sorted(points)}')
        for row in rows:
            pair = points.get(row.point)
            if pair is not None and (row.raw != make_raw(pair) or row.peak != max(pair) - min(pair)):
                prefix = row.raw[:4].hex()
                issues.append(f'{stage}.{group}.{row.point} bytes={prefix} peak={row.peak} expected_pair={pair}')


def measure(stage, high, final, issues):
    if high > 16 * MIB:
        issues.append(f'{stage} peak={high} exceeds {16 * MIB}')
    if final is not None and final > 12 * MIB:
        issues.append(f'{stage} retained={final} exceeds {12 * MIB}')


class PausedPack:
    def __init__(self):
        self.entered = threading.Event()
        self.release = threading.Event()
        self.errors = []
        self.payload = None

    def observe(self, event, detail):
        if event == 'pack-data' and not self.entered.is_set():
            self.payload = detail['payload']
            self.entered.set()
            if not self.release.wait(30):
                raise TimeoutError('pack-data barrier did not release')

    def worker(self, store):
        try:
            store.compact()
        except Exception as exc:
            self.errors.append(exc)

    @contextmanager
    def active(self, store):
        thread = threading.Thread(target=self.worker, args=(store,), daemon=True)
        thread.start()
        try:
            if not self.entered.wait(20):
                if self.errors:
                    raise self.errors[0]
                raise TimeoutError('pack-data barrier not reached')
            yield
        finally:
            self.release.set()
            thread.join(30)
        if thread.is_alive():
            raise TimeoutError('compaction thread did not finish')
        if self.errors:
            raise self.errors[0]


def online_case():
    issues = []
    with tempfile.TemporaryDirectory(prefix='joint-online-') as root:
        pause = PausedPack()
        with Store(root, hooks=Hooks(pause.observe)) as store:
            seed(store)
            with store.snapshot('formal') as pre_formal, store.snapshot('pending') as pre_pending:
                first = next(pre_formal)
                with pause.active(store):
                    moved = store.move(10, 21)
                    put = store.put('pending', 10, make_raw(REFILL))
                    live = read_both(store)
                    print_views('PAUSE', live, move=moved, put=put, paused_bytes=pause.payload,
                                peak_bytes=store.payload_peak())
                    compare('pause', live, expected(True, True), issues)
                early = read_both(store)
                compare('first-pack', early, expected(True, True), issues)
                old = {'formal': (first,) + tuple(pre_formal), 'pending': tuple(pre_pending)}
                compare('old-readers', old, expected(), issues)
            store.compact()
            packed = read_both(store)
            high, retained = store.payload_peak(), store.payload_bytes()
            print_views('PACK', packed, peak_bytes=high, retained_bytes=retained)
            compare('pack', packed, expected(True, True), issues)
            measure('pack', high, retained, issues)
    return issues


def crash_child(which, root):
    pause = PausedPack()
    confirms = {}

    def observe(event, detail):
        pause.observe(event, detail)
        if event == which:
            data = dict(detail, event=event, peak_bytes=store.payload_peak(), **confirms)
            print(json.dumps(data, sort_keys=True), flush=True)
            os.kill(os.getpid(), signal.SIGKILL)

    short = frozenset((which[:-6],)) if which.endswith('-short') else frozenset()
    with Store(root, hooks=Hooks(observe, short)) as store:
        seed(store)
        if which == 'pack-short':
            with pause.active(store):
                confirms['move'] = store.move(10, 21)
                confirms['put'] = store.put('pending', 10, make_raw(REFILL))
        else:
            store.move(10, 21)
    raise RuntimeError('child returned from armed fault')


def crash_case(which):
    issues = []
    with tempfile.TemporaryDirectory(prefix='joint-cut-') as root:
        entry = Path(__file__).with_name('incident.py')
        result = subprocess.run([sys.executable, '-B', str(entry), '--child', which, root],
                                capture_output=True, text=True, timeout=90)
        if result.returncode != -signal.SIGKILL:
            raise RuntimeError(f'child exit {result.returncode} at {which}: {result.stderr.strip()}')
        try:
            cut = json.loads(result.stdout)
        except ValueError as exc:
            raise RuntimeError(f'child did not report the cut at {which}') from exc
        if cut['event'] != which:
            raise RuntimeError('child reached the wrong cut')
        print('CUT', json.dumps(dict(cut, exit=result.returncode), sort_keys=True), flush=True)
        if which.endswith('-short') and not 0 < cut['written'] < cut['total']:
            raise RuntimeError('child did not write a strict prefix')
        if which.endswith('-synced') and cut['written'] != cut['total']:
            raise RuntimeError('child did not write a complete frame')
        moved = which != 'move-short'
        filled = which == 'pack-short'
        with Store(root) as store:
            cold = read_both(store)
            print_views('REOPEN', cold, cut=which, payload_bytes=store.payload_bytes())
            compare(which + '.reopen', cold, expected(moved, filled), issues)
            good_seq = store.put('formal', 20, make_raw((-32, 45)))
            if good_seq <= cut.get('put', 12):
                issues.append(f'{which} continuation returned old confirmation {good_seq}')
            store.compact()
            compare(which + '.continued', read_both(store), expected(moved, filled, True), issues)
            high = max(cut['peak_bytes'], store.payload_peak())
            retained = store.payload_bytes() if moved else None
            print('RESUME', json.dumps({'cut': which, 'put': good_seq, 'peak_bytes': high,
                                       'retained_bytes': store.payload_bytes()}, sort_keys=True), flush=True)
            measure(which, high, retained, issues)
    return issues
