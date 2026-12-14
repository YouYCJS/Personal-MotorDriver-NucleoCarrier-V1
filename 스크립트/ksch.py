# KiCad 10 schematic writer helpers (통합보드 V1, 2026-11-30)
import re, uuid, math, os
from sx import find_block
STD = r'C:\Program Files\KiCad\10.0\share\kicad\symbols'
U = lambda: str(uuid.uuid4())
G = 1.27


def snap(v):
    return round(round(v / G) * G, 4)


def fx(v):
    return ('%.4f' % v).rstrip('0').rstrip('.')


class Lib:
    def __init__(self, projlibs):
        self.proj = projlibs  # {nick: path}
        self.cache = {}
        self.files = {}

    def _file(self, nick):
        if nick not in self.files:
            p = self.proj.get(nick) or os.path.join(STD, nick + '.kicad_sym')
            self.files[nick] = open(p, encoding='utf-8').read()
        return self.files[nick]

    def raw(self, nick, name):
        t = self._file(nick)
        m = re.search(r'\n\s*\(symbol "%s"\s' % re.escape(name), t)
        if not m:
            raise KeyError(nick + ':' + name)
        i = t.index('(', m.start())
        return t[i:find_block(t, i)]

    def get(self, lib_id):
        if lib_id in self.cache:
            return self.cache[lib_id]
        nick, name = lib_id.split(':')
        blk = self.raw(nick, name)
        m = re.search(r'\(extends "([^"]+)"\)', blk)
        if m:
            pn = m.group(1)
            body = self.raw(nick, pn)
            for mm in re.finditer(r'\(property "([^"]+)"', blk):
                k = mm.group(1)
                ci = mm.start()
                pi = body.find('(property "%s"' % k)
                if pi >= 0:
                    body = body[:pi] + blk[ci:find_block(blk, ci)] + body[find_block(body, pi):]
            body = body.replace('(symbol "%s_' % pn, '(symbol "%s_' % name)
            body = body.replace('(symbol "%s"' % pn, '(symbol "%s"' % name, 1)
            blk = body
        full = blk.replace('(symbol "%s"' % name, '(symbol "%s"' % lib_id, 1)
        pins = {}
        for pm in re.finditer(r'\(pin \S+ \S+\s*\(at ([-\d.]+) ([-\d.]+) ([-\d.]+)\)\s*\(length [-\d.]+\)(.*?)\(number "([^"]*)"', blk, re.S):
            x, y, r, mid, num = float(pm.group(1)), float(pm.group(2)), float(pm.group(3)), pm.group(4), pm.group(5)
            nm = re.search(r'\(name "([^"]*)"', mid)
            pins.setdefault(num, (x, y, r, nm.group(1) if nm else ''))
        self.cache[lib_id] = (full, pins)
        return self.cache[lib_id]


def xform(px, py, sx, sy, rot, mirror=None):
    if mirror == 'y':
        px = -px
    if mirror == 'x':
        py = -py
    a = math.radians(rot)
    xr = px * math.cos(a) - py * math.sin(a)
    yr = px * math.sin(a) + py * math.cos(a)
    return (snap(sx + xr), snap(sy - yr))


class Sheet:
    def __init__(self, lib, project, title, paper='"A3"', comment=''):
        self.lib = lib
        self.project = project
        self.title = title
        self.paper = paper
        self.comment = comment
        self.uuid = U()
        self.items = []
        self.syms = {}
        self.used = set()
        self.pwr_n = 0

    def sym(self, lib_id, ref, val, x, y, rot=0, fp='', mpn='', dnp=False, mirror=None, fields=None, lab=None, below=False):
        full, pins = self.lib.get(lib_id)
        self.used.add(lib_id)
        x, y = snap(x), snap(y)
        power = ref.startswith('#')
        sid = U()
        t = '\t(symbol (lib_id "%s") (at %s %s %d)%s (unit 1) (exclude_from_sim no) (in_bom %s) (on_board %s) (dnp %s) (uuid "%s")\n' % (
            lib_id, fx(x), fx(y), rot, (' (mirror %s)' % mirror) if mirror else '', 'no' if power else 'yes',
            'no' if power else 'yes', 'yes' if dnp else 'no', sid)

        fang = rot if rot in (90, 270) else 0  # field angle is relative to the symbol -> keep text horizontal

        def prop(n, v, px, py, hide=False, just='left'):
            if just == 'left' and rot in (180, 270):  # KiCad keeps text upright -> justification flips
                just = 'right'
            return '\t\t(property "%s" "%s" (at %s %s %d) (effects (font (size 1.27 1.27))%s%s))\n' % (
                n, v.replace('"', '\\"'), fx(px), fx(py), fang, (' (justify %s)' % just) if just else '', ' (hide yes)' if hide else '')
        P = {num: xform(p[0], p[1], x, y, rot, mirror) for num, p in pins.items()}
        if power:
            t += prop('Reference', ref, x, y, hide=True, just=None)
            dy = 3.81 if 'GND' in val else -3.81
            if rot == 180:
                dy = -dy
            t += prop('Value', val, x, y + dy, just=None)
        else:
            xs = [v[0] for v in P.values()]
            ys = [v[1] for v in P.values()]
            if lab:  # explicit (dx, dy) of reference relative to symbol, value 2.54 below
                rx, ry = x + lab[0], y + lab[1]
                t += prop('Reference', ref, rx, ry)
                t += prop('Value', val, rx, ry + 2.54)
            elif len(pins) == 2 and rot in (90, 270):  # horizontal 2-pin: ref above, value below, centred
                if below:
                    t += prop('Reference', ref, x, y + 2.54, just=None)
                    t += prop('Value', val, x, y + 5.08, just=None)
                else:
                    t += prop('Reference', ref, x, y - 2.54, just=None)
                    t += prop('Value', val, x, y + 2.54, just=None)
            elif len(pins) <= 3 and max(ys) - min(ys) > 0:
                t += prop('Reference', ref, x + 2.54, y - 1.27)
                t += prop('Value', val, x + 2.54, y + 1.27)
            else:
                rx, ry = min(xs), min(ys) - 7.62
                t += prop('Reference', ref, rx, ry)
                t += prop('Value', val, rx, ry + 2.54)
        t += prop('Footprint', fp, x, y, hide=True, just=None)
        t += prop('Datasheet', '', x, y, hide=True, just=None)
        if mpn:
            t += prop('MPN', mpn, x, y, hide=True, just=None)
        for k, v in (fields or {}).items():
            t += prop(k, v, x, y, hide=True, just=None)
        for num in pins:
            t += '\t\t(pin "%s" (uuid "%s"))\n' % (num, U())
        t += '\t\t@@INST:%s:%s@@\n\t)\n' % (sid, ref)
        self.items.append(t)
        N = {}
        for num, p in pins.items():
            N.setdefault(p[3], P[num])
        if not power:
            self.syms[ref] = (sid, P, N)
        return P

    def p(self, ref, pin):
        sid, P, N = self.syms[ref]
        return P[pin] if pin in P else N[pin]

    def pwr(self, kind, at, rot=0):
        self.pwr_n += 1
        self.sym('power:' + kind, '#PWR0%d' % self.pwr_n, kind, at[0], at[1], rot=rot)

    def wire(self, *pts):
        pts = [(snap(a), snap(b)) for a, b in pts]
        for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
            if (x1, y1) == (x2, y2):
                continue
            self.items.append('\t(wire (pts (xy %s %s) (xy %s %s)) (stroke (width 0) (type default)) (uuid "%s"))\n' % (
                fx(x1), fx(y1), fx(x2), fx(y2), U()))

    def L(self, a, b, first='h'):
        mid = (b[0], a[1]) if first == 'h' else (a[0], b[1])
        self.wire(a, mid, b)

    def junc(self, at):
        self.items.append('\t(junction (at %s %s) (diameter 0) (color 0 0 0 0) (uuid "%s"))\n' % (fx(snap(at[0])), fx(snap(at[1])), U()))

    def label(self, name, at, rot=0, kind='label', shape='bidirectional'):
        x, y = snap(at[0]), snap(at[1])
        if kind == 'label':
            just = {0: 'left bottom', 180: 'right bottom', 90: 'left bottom', 270: 'right bottom'}[rot]
            self.items.append('\t(label "%s" (at %s %s %d) (effects (font (size 1.27 1.27)) (justify %s)) (uuid "%s"))\n' % (
                name, fx(x), fx(y), rot, just, U()))
        else:
            j = {0: 'left', 180: 'right', 90: 'left', 270: 'right'}[rot]
            self.items.append('\t(%s "%s" (shape %s) (at %s %s %d) (effects (font (size 1.27 1.27)) (justify %s)) (uuid "%s"))\n' % (
                kind, name, shape, fx(x), fx(y), rot, j, U()))

    def hlabel(self, name, at, rot=0, shape='bidirectional'):
        self.label(name, at, rot, 'hierarchical_label', shape)

    def nc(self, at):
        self.items.append('\t(no_connect (at %s %s) (uuid "%s"))\n' % (fx(snap(at[0])), fx(snap(at[1])), U()))

    def text(self, t, at, size=1.27):
        self.items.append('\t(text "%s" (exclude_from_sim no) (at %s %s 0) (effects (font (size %s %s)) (justify left bottom)) (uuid "%s"))\n' % (
            t.replace('"', '\\"'), fx(at[0]), fx(at[1]), fx(size), fx(size), U()))

    def rect(self, a, b):
        self.items.append('\t(rectangle (start %s %s) (end %s %s) (stroke (width 0.15) (type dash)) (fill (type none)) (uuid "%s"))\n' % (
            fx(a[0]), fx(a[1]), fx(b[0]), fx(b[1]), U()))

    def render(self, paths, extra=''):
        """paths: list of (instance_path, remap(ref)->ref or None)"""
        libs = ''.join('\t\t' + self.lib.get(l)[0] + '\n' for l in sorted(self.used))
        body = ''.join(self.items)

        def inst(m):
            ref = m.group(2)
            out = '(instances (project "%s"' % self.project
            for path, remap in paths:
                r = remap(ref) if (remap and not ref.startswith('#')) else ref
                out += ' (path "%s" (reference "%s") (unit 1))' % (path, r)
            return out + '))'
        body = re.sub(r'@@INST:([^:]+):([^@]+)@@', inst, body)
        return ('(kicad_sch\n\t(version 20260306)\n\t(generator "eeschema")\n\t(generator_version "10.0")\n\t(uuid "%s")\n\t(paper %s)\n'
                '\t(title_block (title "%s") (date "2026-11-30") (rev "V1") (company "M-Waves") (comment 1 "%s"))\n'
                '\t(lib_symbols\n%s\t)\n%s%s)\n') % (self.uuid, self.paper, self.title, self.comment, libs, body, extra)
