#!/usr/bin/env python3
"""From PES18-NX (github.com/JohnJames29/PES18-NX, tools/pgo_keep_lines.py, GPL-3.0; copied 2026-12-26 for wc14-nx).

PES18-NX (2026-12-23): keeps the PGO profile fitting files edited since it was trained.

GCC finds a function in the profile by its name and LINE: lines added above it make it a function never seen in training
(built for size; the render thread went from 3.5 to 11 ms a frame). After every change that moved the lines this writes a
'#line N' with the number the next line had in the profile's commit. Run it again after an edit (it takes its own old
markers out first), then tools/pgo_profile_check.py.

    python tools/pgo_keep_lines.py COMMIT FILE...
"""
import re
import subprocess
import sys

MARK = re.compile(rb'^#line \d+  // pgo_keep_lines\r?\n', re.M)


def main():
    base = sys.argv[1]
    for path in sys.argv[2:]:
        text = MARK.sub(b'', open(path, 'rb').read())
        open(path, 'wb').write(text)
        eol = b'\r\n' if b'\r\n' in text else b'\n'
        diff = subprocess.run(['git', 'diff', '-U0', '--ignore-cr-at-eol', base, '--', path], capture_output=True, check=True).stdout.decode('utf-8', 'replace')
        lines = text.splitlines(keepends=True)
        marks, shift = [], 0
        for a, k, b, n in re.findall(r'^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@', diff, re.M):
            a, k, b, n = int(a), int(k or 1), int(b), int(n or 1)
            if k == n:
                continue
            marks.append((b + n - 1 if n else b, a + k if k else a + 1))  # after this line of ours; the next one's old number
        for after, number in reversed(marks):
            lines.insert(after, b'#line %d  // pgo_keep_lines' % number + eol)
        open(path, 'wb').write(b''.join(lines))
        print('%s: %d markers' % (path, len(marks)))


if __name__ == '__main__':
    main() if len(sys.argv) > 2 else sys.exit(__doc__)
