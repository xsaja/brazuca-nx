#!/usr/bin/env python3
"""wc14-nx (2026-12-06): the census of this game's Xenos shader containers (magic 0x102A11xx; docs/porting-a-360-game-
prompt.md, step 3): the executable image and every game file as stored, read through mmap, containers at any byte
(renut_shader_dump.find_shader_headers with aligned=False). Prints per file the containers found and how many distinct
(XXH3 of the whole container, the name Renut's renderer looks a shader up by: vs_/ps_<hash>.bin).

A BIG archive's compressed entries hide their containers from this scan: a file that should hold shaders and shows
none is read again through its archive's entries.

  python -I tools/wc14_shader_scan.py --image out/renut_image.bin --game <game folder> [--out out/renut_shader_dump]
--out writes each distinct container there as Renut's dump does.
"""
import argparse
import mmap
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from renut_shader_dump import find_shader_headers  # noqa: E402


def containers(data):
    for h in find_shader_headers(data, aligned=False):
        virt, phys = struct.unpack_from('>II', data, h + 4)
        blob = bytes(data[h:h + virt + phys])
        if len(blob) == virt + phys:
            yield h, ('vs' if struct.unpack_from('>I', blob, 0)[0] & 1 else 'ps'), blob


def main():
    import xxhash
    ap = argparse.ArgumentParser()
    ap.add_argument('--image', required=True)
    ap.add_argument('--game', required=True)
    ap.add_argument('--out')
    a = ap.parse_args()
    files = [a.image]
    for root, _, names in os.walk(a.game):
        files += [os.path.join(root, n) for n in sorted(names)]
    seen = {}
    for path in files:
        size = os.path.getsize(path)
        if size < 0x24:
            continue
        with open(path, 'rb') as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as m:
            found = new = 0
            for _, kind, blob in containers(m):
                found += 1
                name = '%s_%016x' % (kind, xxhash.xxh3_64_intdigest(blob))
                if name not in seen:
                    seen[name] = (path, blob)
                    new += 1
        if found:
            print('%6d containers, %5d new  %s' % (found, new, os.path.relpath(path, a.game) if path != a.image else path))
    vs = sum(1 for n in seen if n.startswith('vs'))
    print('# %d distinct: %d vertex, %d pixel' % (len(seen), vs, len(seen) - vs))
    if a.out:
        os.makedirs(a.out, exist_ok=True)
        for name, (_, blob) in seen.items():
            open(os.path.join(a.out, name + '.bin'), 'wb').write(blob)


if __name__ == '__main__':
    main()
