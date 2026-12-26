#!/usr/bin/env python3
"""wc14-nx (2026-12-26): the calls of functions that became hooked or copied after tools/direct_calls.py ran.

tools/direct_calls.py is step 35 of tools/post_codegen.py: it leaves `sub_X(ctx, base);` where sub_X has a hook or a localized copy, and
makes every other call `__imp__sub_X(ctx, base);`, which no hook and no copy sees. A run that starts from a saved tree (out/post72 with
RENUT_POST_FROM=73) holds the calls as the lists stood that day, so the calls of a function added to app/src/cpu/hot/localized*.txt, or of a
new REX_HOOK_RAW, go past it without a word. This step, on the saved tree before #73, gives those calls their hooked form; no line moves.

    py tools/direct_calls_late.py --gen app/generated [--write] [--expect list.txt]
"""
import argparse
import collections
import glob
import os
import re
from concurrent.futures import ThreadPoolExecutor

import direct_calls

CALL = re.compile(r'(?<!\w)__imp__sub_([0-9A-F]{8})\(ctx, base\);')
LEFT = re.compile(r'(?<!\w)sub_([0-9A-F]{8})\(ctx, base\);')


def hooked_or_copied():
    """The functions with a localized copy or a hook of app/src. Not direct_calls.hooked(): that one takes every address a source names,
    and a function a native only calls would lose its direct calls."""
    names = set()
    for f in ('localized.txt', 'localized_bulk.txt', 'hand.txt'):
        text = open(os.path.join(direct_calls.APP, 'src', 'cpu', 'hot', f), encoding='utf-8').read()
        names |= {m.upper() for m in re.findall(r'^([0-9A-Fa-f]{8})\b', text, re.M)}
    for p in glob.glob(os.path.join(direct_calls.APP, 'src', '**', '*.cpp'), recursive=True):
        names |= set(re.findall(r'^\s*REX_HOOK\w*\(\s*sub_([0-9A-F]{8})', open(p, encoding='utf-8', errors='replace').read(), re.M))
    return names


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--gen', required=True)
    ap.add_argument('--write', action='store_true')
    ap.add_argument('--expect', help='a file of addresses: the ones redirected that it does not name are listed')
    a = ap.parse_args()
    if glob.glob(os.path.join(a.gen, 'hot', 'n_*.h')) and any(
            'musttail' in open(p, encoding='utf-8', errors='replace').read(400000)
            for p in glob.glob(os.path.join(a.gen, '*_recomp.0.cpp'))):
        raise SystemExit('direct_calls_late: a finished tree; this step is for the one saved before step 73')
    hooked = hooked_or_copied()
    done, weak = collections.Counter(), collections.Counter()

    def one(path):
        text = open(path, encoding='utf-8', newline='').read()
        hits = [m[1] for m in CALL.finditer(text) if m[1] in hooked]
        if hits and a.write:
            text2 = CALL.sub(lambda m: f'sub_{m[1]}(ctx, base);' if m[1] in hooked else m[0], text)
            open(path, 'w', encoding='utf-8', newline='').write(text2)
        return hits, [m[1] for m in LEFT.finditer(text) if m[1] not in hooked]

    with ThreadPoolExecutor(6) as ex:
        for hits, left in ex.map(one, sorted(glob.glob(os.path.join(a.gen, '*_recomp.*.cpp')))):
            done.update(hits)
            weak.update(left)
    print(f'direct_calls_late: {sum(done.values())} calls of {len(done)} functions {"now" if a.write else "would"} go through their hook or copy; '
          f'{sum(weak.values())} calls of {len(weak)} functions without one are not direct (left as they are)')
    if a.expect:
        named = set(re.findall(r'\b[0-9A-F]{8}\b', open(a.expect).read()))
        print('not named by the list:', dict((k, v) for k, v in done.items() if k not in named))


if __name__ == '__main__':
    main()
