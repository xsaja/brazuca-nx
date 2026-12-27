#!/usr/bin/env python3
"""wc14-nx (2026-12-26): what tools/match_natives.py puts in place of a body inlined in the copies (INNER) leaves only its result: every
other register the body wrote keeps what it had before the call. The game's own convention says nobody reads those after a call; this
looks at each place: from the call on, along every way through the copy, is one of them read before it is written?
Run: py -3 tools/inner_check.py  (no reads: exit 0)
"""
import glob, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import match_natives as mn

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = {'825AFB18': {'f1'}, '83903B08': {'r3'}, '83916C60': {'r3'}, '8246BA20': {'r3'}}
def writes(line, reg):
    return re.search(r'\b%s(?:\.\w+(?:\[\w+\])?)?\s*=[^=]' % reg, line) or re.search(r'(?:store\w*|REX_FNEG|REX_FABS|REX_\w*STORE_V)\((?:\([^()]*\))?&?%s\b' % reg, line)


def reads(line, reg):
    n = len(re.findall(r'\b%s\b' % reg, line))
    return n > (1 if writes(line, reg) else 0)


KEPT = re.compile(r'l_(r1|r1[3-9]|r2\d|r3[01]|f1[4-9]|f2\d|f3[01]|v6[4-9]|v[7-9]\d|v1[0-2]\d)$')  # a function gives these back as they were
CALL = re.compile(r'\b(f_\w+)\(ctx, base, s([^;]*)\);')


class Copy:
    """One copy's functions; first(name, reg): is reg read before it is written, from the function's beginning on?"""

    def __init__(self, text):
        self.lines, self.body, self.memo, at = text.split('\n'), {}, {}, None
        for i, line in enumerate(self.lines):
            m = re.search(r'\bvoid (f_\w+)\(', line)
            if m and line.rstrip().endswith('{') and not line.startswith('\t'):
                at = (m.group(1), i)
            elif line.startswith('}') and at:
                if at[0] not in self.body:  # the first is the native's, the other the original as it was
                    self.body[at[0]] = (at[1], i, re.findall(r'PPC\w*& (l_\w+)', self.lines[at[1]]))
                at = None
        self.inner = {n for n, (a, b, _) in self.body.items() if any('WC14_INNER(' in x for x in self.lines[a:b])}
        self.labels = {n: {m.group(1): i for i in range(a, b) if (m := re.match(r'\s*(loc_\w+):', self.lines[i]))} for n, (a, b, _) in self.body.items()}

    def wrote(self, name, reg, ring=()):
        """Did the body write it, itself or in what it calls?"""
        if name not in self.body or (name, reg) in ring:
            return name not in self.body
        a, b, _ = self.body[name]
        for x in self.lines[a + 1:b]:
            m = CALL.search(x)
            if m:
                given = [y.strip() for y in m.group(2).split(',')[1:]]
                params = self.body[m.group(1)][2] if m.group(1) in self.body else given
                if any(g == reg and self.wrote(m.group(1), p, (*ring, (name, reg))) for p, g in zip(params, given)):
                    return True
            elif 'WC14_INNER(' not in x and (writes(x, reg) or re.search(r'REX_LOOP_OUT\w*\(.*\b%s\b' % reg, x)):
                return True
        return False

    def first(self, name, reg):
        if name not in self.body:
            return 'outside'
        if name in self.inner:  # what the new line reads
            return '' if reg not in re.search(r'WC14_INNER\((.*)', '\n'.join(self.lines[slice(*self.body[name][:2])])).group(1).replace('l_r1.', '') else 'given'
        key = (name, reg)
        if key not in self.memo:
            self.memo[key] = ''  # calls in a ring: the outer one sees it
            self.memo[key] = self.scan(name, self.body[name][0] + 1, reg)
        return self.memo[key]

    def scan(self, name, start, reg):
        a, b, _ = self.body[name]
        todo, been = [(start, reg)], set()
        while todo:
            j, reg = todo.pop()
            while j < b and (j, reg) not in been:
                been.add((j, reg))
                x = re.sub(r'\bctx\.\w+ = l_\w+;|//.*', '', self.lines[j])  # handed to a function outside the copy, or back: the same convention
                if reg not in x and 'goto' not in x and 'return' not in x:
                    j += 1
                    continue
                m = CALL.search(x)
                if m and re.search(r'\b%s\b' % reg, x):
                    given = [y.strip() for y in m.group(2).split(',')[1:]]
                    params = self.body[m.group(1)][2] if m.group(1) in self.body else []
                    if len(params) > len(given):
                        return '%d: arguments?' % (j + 1)
                    for p, g in zip(params or given, given):
                        if g == reg and (why := self.first(m.group(1), p)):
                            return '%d: in %s: %s' % (j + 1, m.group(1), why)
                    if reg in ('l_r3', 'l_f1') and any(g == reg and self.wrote(m.group(1), p) for p, g in zip(params, given)):
                        break  # that call's own result
                    j += 1
                    continue
                m = re.match(r'\s*const auto (s_\w+) = %s;' % reg, x)
                if m:  # put aside for a call and put back after it
                    k = next((k for k in range(j, b) if re.match(r'\s*%s = %s;' % (reg, m.group(1)), self.lines[k])), None)
                    if k is None:
                        return '%d: %s' % (j + 1, x.strip()[:120])
                    j = k + 1
                    continue
                m = re.search(r'REX_LOOP_(?:IN|LOCAL)\((?:\w+, )?(\w+), %s\)|REX_LOOP_OUT\(%s, (\w+)\)' % (reg, reg), x)
                if m:  # a loop's own copy of it, or back from it
                    todo.append((j + 1, m.group(1) or m.group(2)))
                    j += 1
                    continue
                if re.search(r'REX_LOOP_(?:IN|LOCAL)\((?:\w+, )?%s, |REX_LOOP_OUT\(\w+, %s\)' % (reg, reg), x):
                    break
                if reads(x, reg):
                    return '%d: %s' % (j + 1, x.strip()[:120])
                if writes(x, reg):
                    break
                g = re.search(r'goto (loc_\w+)', x)
                if g:
                    todo.append((self.labels[name][g.group(1)], reg))
                    if not x.strip().startswith('if'):
                        break
                if re.match(r'\s*(\{.*)?return;', x):
                    break
                j += 1
        return ''


def main():
    seen = found = sites = 0
    for path in sorted(glob.glob(ROOT + '/app/generated/hot/n_*.h')):
        text = open(path, encoding='utf8').read()
        if 'WC14_INNER(' not in text:
            continue
        seen += 1
        c = Copy(text)
        for name, (a, b, _) in c.body.items():
            for i in range(a + 1, b):
                m = CALL.search(c.lines[i])
                if not m or m.group(1) not in c.inner:
                    continue
                sites += 1
                key = m.group(1)[6:14]
                x, y, params = c.body[m.group(1)]
                for p, g in zip(params, [z.strip() for z in m.group(2).split(',')[1:]]):
                    if p[2:] in OUT[key] or KEPT.match(p) or g.startswith('t_') or not c.wrote(m.group(1), p):
                        continue
                    why = c.scan(name, i + 1, g)
                    if why:
                        found += 1
                        print('%s:%d %s after %s read at %s' % (os.path.basename(path), i + 1, g, key, why))
    print('inner_check: %d copies, %d calls, %d reads of what is no longer written' % (seen, sites, found))
    return found != 0


if __name__ == '__main__':
    sys.exit(main())
