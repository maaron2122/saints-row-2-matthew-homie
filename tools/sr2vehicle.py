#!/usr/bin/env python3
"""sr2vehicle - export / re-import Saints Row 2 (PC) vehicle meshes (.car_pc + .g_car_pc).

  python sr2vehicle.py export  NAME.car_pc NAME.g_car_pc  out.obj
  python sr2vehicle.py import  NAME.car_pc NAME.g_car_pc  edited.obj  outdir/

Export writes one OBJ group per car part, in world space (parts placed with their
part transforms), vertex order preserved.  Import reads an OBJ edited WITHOUT
changing vertex counts or order (move vertices only), writes new positions back
into the g_car_pc, recomputes normals, refreshes each part's bounding sphere and
moves the shadow mesh along with the nearest render vertices.
Collision (Havok MOPP) is not touched: the car still collides like the original.
"""
import re, struct, sys, os, json
import numpy as np

SIG = b'\x0d\xd0\x4b\x42'
STRIDES = {12, 16, 20, 24, 28, 32, 36, 40, 44, 48}
A16 = lambda x: (x + 15) // 16 * 16
A64 = lambda x: (x + 63) // 64 * 64


# ---------------------------------------------------------------- parsing
def find_groups(c, start, end):
    """mesh groups inside one mesh block: header (u16 kind,u16 nvb=1,u32 nidx) + VB desc"""
    groups = []
    p = start + 0x40
    while p < end - 16:
        kind, nvb, nidx = struct.unpack_from('<HHI', c, p)
        if nvb == 1 and 0 < nidx < 200000 and kind < 16:
            for d in range(8, 41, 4):
                q = p + d
                if q + 8 > end: break
                pre = c[q - 4:q]
                b0, uv, stride, nv = struct.unpack_from('<BBHI', c, q)
                if stride in STRIDES and 0 < nv < 65536 and uv <= 8 and pre in (b'\0\0\0\0', b'\xff\xff\xff\xff'):
                    subs = []
                    s = p - 16
                    while s >= start + 0x40:
                        z0, st, z1, cnt, mat = struct.unpack_from('<IIIHH', c, s)
                        if z0 == 0 and z1 == 0 and 0 < cnt <= nidx and st + cnt <= nidx and mat < 64:
                            subs.insert(0, (st, cnt, mat)); s -= 16
                        else: break
                    groups.append(dict(header_off=p, nidx=nidx, stride=stride, nverts=nv,
                                       uvsets=uv, flag=b0, kind=kind, submeshes=subs))
                    p = q + 8
                    break
            else:
                p += 4
                continue
        else:
            p += 4
    return groups


class Car:
    def __init__(self, car_path, gcar_path):
        self.c = bytearray(open(car_path, 'rb').read())
        self.g = bytearray(open(gcar_path, 'rb').read())
        c = bytes(self.c)
        offs = [m.start() for m in re.finditer(re.escape(SIG), c)]
        self.blocks = []
        for i, o in enumerate(offs):
            end = offs[i + 1] if i + 1 < len(offs) else len(c)
            self.blocks.append(dict(offset=o, groups=find_groups(c, o, end)))
        # part names (string table pointed at by header word 13)
        nptr = struct.unpack_from('<I', c, 0x34)[0]
        names = [n.decode('latin1') for n in c[nptr:].split(b'\0')[:len(self.blocks)]]
        for b, n in zip(self.blocks, names): b['name'] = n
        self.blocks[0]['name'] = 'Body'
        self._chain_gpu()
        self._find_shadows()
        self._read_parts()

    def _vb_ok(self, o, s, n):
        if o + s * n > len(self.g): return False
        P = np.frombuffer(bytes(self.g[o:o + s * n]), np.uint8).reshape(n, s)[:, :12].copy().view('<f4')
        return np.isfinite(P).all() and np.abs(P).max() < 20 and np.abs(P).max() > 1e-4

    def _chain_gpu(self):
        """render buffers sit in g_car_pc in block order: VB 64-aligned, IB 16-aligned after it"""
        cur = 0
        for b in self.blocks:
            for grp in b['groups']:
                if grp['stride'] == 12: continue
                s, n, ni = grp['stride'], grp['nverts'], grp['nidx']
                for o in range(A64(cur), A64(cur) + 1024, 64):
                    if not self._vb_ok(o, s, n): continue
                    ib = A16(o + s * n)
                    a = np.frombuffer(bytes(self.g[ib:ib + 2 * ni]), '<u2')
                    if len(a) == ni and a.max() < n:
                        grp['vb_off'], grp['ib_off'] = o, ib
                        cur = ib + 2 * ni
                        break
                else:
                    raise RuntimeError('could not place buffers for part %s' % b['name'])

    def _find_shadows(self):
        """shadow meshes (stride 12) are stored inline in car_pc right after their header"""
        c = bytes(self.c)
        for b in self.blocks:
            for grp in b['groups']:
                if grp['stride'] != 12: continue
                n, ni = grp['nverts'], grp['nidx']
                h = grp['header_off']
                for o in range(h, h + 512, 4):
                    P = np.frombuffer(c[o:o + 12 * n], '<f4')
                    if len(P) < 3 * n or not np.isfinite(P).all() or np.abs(P).max() > 20: continue
                    ib = o + 12 * n
                    a = np.frombuffer(c[ib:ib + 2 * ni], '<u2')
                    if len(a) == ni and a.max() == n - 1:
                        grp['vb_off'], grp['ib_off'] = o, ib
                        break

    def _read_parts(self):
        """0x248-byte part records: rotation(3x3), position, mesh-block pointer; parent index 16 bytes before"""
        c = bytes(self.c)
        by_off = {b['offset']: i for i, b in enumerate(self.blocks)}
        self.recs = []
        p = 0x13c
        while p + 64 < self.blocks[0]['offset']:
            R = np.array(struct.unpack_from('<9f', c, p)).reshape(3, 3)
            if not (np.isfinite(R).all() and abs(np.linalg.det(R) - 1) < 1e-3): break
            pos = np.array(struct.unpack_from('<3f', c, p + 36))
            ptr = struct.unpack_from('<I', c, p + 48)[0]
            parent = struct.unpack_from('<i', c, p - 12)[0]
            self.recs.append(dict(R=R, pos=pos, block=by_off.get(ptr), parent=parent))
            p += 0x248
        self.rec_of = {r['block']: k for k, r in enumerate(self.recs) if r['block'] is not None}

    def world(self, k):
        r = self.recs[k]
        if r['parent'] >= 0:
            PR, PP = self.world(r['parent'])
            return r['R'] @ PR, PP + r['pos'] @ PR
        return r['R'], r['pos']

    def part_xform(self, i):
        if i in self.rec_of: return self.world(self.rec_of[i])
        return np.eye(3), np.zeros(3)

    def render_group(self, i):
        return [x for x in self.blocks[i]['groups'] if x['stride'] != 12][0]

    def verts(self, grp, buf=None):
        buf = self.g if buf is None else buf
        s, n = grp['stride'], grp['nverts']
        raw = np.frombuffer(bytes(buf[grp['vb_off']:grp['vb_off'] + s * n]), np.uint8).reshape(n, s)
        return raw[:, :12].copy().view('<f4').reshape(n, 3), raw

    def tris(self, grp, buf=None):
        buf = self.g if buf is None else buf
        idx = np.frombuffer(bytes(buf[grp['ib_off']:grp['ib_off'] + 2 * grp['nidx']]), '<u2')
        subs = grp['submeshes'] or [(0, grp['nidx'], 0)]
        out = []
        for st, cnt, mat in subs:
            if st + cnt > len(idx): continue
            s = idx[st:st + cnt]
            for k in range(len(s) - 2):
                a, b, cc = int(s[k]), int(s[k + 1]), int(s[k + 2])
                if a == b or b == cc or a == cc: continue
                out.append((a, b, cc, mat) if k % 2 == 0 else (b, a, cc, mat))
        return out


# ---------------------------------------------------------------- export
def export(car, out_obj):
    lines = ['# SR2 vehicle export - one group per part, world space. Move vertices only; keep counts/order.']
    base = 1
    meta = []
    for i, b in enumerate(car.blocks):
        grp = car.render_group(i)
        P, raw = car.verts(grp)
        R, t = car.part_xform(i)
        W = P @ R + t
        lines.append('o %03d_%s' % (i, b['name'].replace(' ', '_')))
        lines += ['v %.6f %.6f %.6f' % tuple(v) for v in W]
        if grp['stride'] >= 24:
            uv = raw[:, 20:24].copy().view('<i2').reshape(-1, 2) / 1024.0
            lines += ['vt %.6f %.6f' % (u, 1 - v) for u, v in uv]
            hasuv = True
        else:
            hasuv = False
        for a, bb, cc, m in car.tris(grp):
            if hasuv: lines.append('f %d/%d %d/%d %d/%d' % (a + base, a + base, bb + base, bb + base, cc + base, cc + base))
            else: lines.append('f %d %d %d' % (a + base, bb + base, cc + base))
        meta.append(dict(part=i, name=b['name'], verts=int(grp['nverts'])))
        base += grp['nverts']
    # obj with vt needs vt index == v index: we emitted vt only for some parts -> pad
    fixed, vt_count = [], 0
    for ln in lines:
        fixed.append(ln)
    open(out_obj, 'w').write('\n'.join(_pad_vt(lines)) + '\n')
    json.dump(meta, open(out_obj + '.parts.json', 'w'), indent=1)
    return meta


def _pad_vt(lines):
    """make vt indices line up with v indices for parts without UVs"""
    out, nv, nvt = [], 0, 0
    for ln in lines:
        if ln.startswith('o '):
            if nvt < nv: out += ['vt 0 0'] * (nv - nvt); nvt = nv
        if ln.startswith('v '): nv += 1
        if ln.startswith('vt '): nvt += 1
        if ln.startswith('f ') and '/' not in ln:
            ln = 'f ' + ' '.join('%s/%s' % (x, x) for x in ln.split()[1:])
        out.append(ln)
    return out


# ---------------------------------------------------------------- import
def read_obj(path):
    parts, cur = [], None
    for ln in open(path):
        if ln.startswith('o ') or ln.startswith('g '):
            cur = dict(name=ln[2:].strip(), v=[]); parts.append(cur)
        elif ln.startswith('v '):
            if cur is None: cur = dict(name='?', v=[]); parts.append(cur)
            cur['v'].append([float(x) for x in ln.split()[1:4]])
    return [p for p in parts if p['v']]


def _normals(P, T):
    N = np.zeros_like(P)
    for a, b, c, m in T:
        N[[a, b, c]] += np.cross(P[b] - P[a], P[c] - P[a])
    L = np.linalg.norm(N, axis=1, keepdims=True)
    return np.where(L > 1e-12, N / np.maximum(L, 1e-12), 0)


def import_obj(car, obj_path, outdir):
    parts = read_obj(obj_path)
    if len(parts) != len(car.blocks):
        raise SystemExit('OBJ has %d parts, vehicle has %d - parts must not be added/removed' % (len(parts), len(car.blocks)))
    g, c = car.g, car.c
    changed = []
    for i, (b, op) in enumerate(zip(car.blocks, parts)):
        grp = car.render_group(i)
        W = np.array(op['v'], dtype=np.float64)
        if len(W) != grp['nverts']:
            raise SystemExit('part %s: %d verts in OBJ, %d expected' % (b['name'], len(W), grp['nverts']))
        R, t = car.part_xform(i)
        Pnew = (W - t) @ np.linalg.inv(R)
        Pold, raw = car.verts(grp)
        if np.abs(Pnew - Pold).max() < 1e-5: continue
        changed.append(b['name'])
        raw = raw.copy()
        raw[:, :12] = Pnew.astype('<f4').view(np.uint8).reshape(-1, 12)
        T = car.tris(grp)
        Nold = raw[:, 12:15] / 127.5 - 1
        Nnew = _normals(Pnew, T)
        # keep original normal orientation convention (flip if computed faces opposite)
        sgn = np.sign(np.nansum(Nold * _normals(Pold, T)))
        Nnew = Nnew * (sgn if sgn != 0 else 1)
        moved = np.linalg.norm(Pnew - Pold, axis=1) > 1e-5
        raw[moved, 12:15] = np.clip(np.round(Nnew[moved] * 127.5 + 127.5), 0, 255).astype(np.uint8)
        o = grp['vb_off']
        g[o:o + raw.size] = raw.tobytes()
        # bounding sphere at block+0x14 (centre xyz, radius)
        ctr = (Pnew.min(0) + Pnew.max(0)) / 2
        rad = float(np.linalg.norm(Pnew - ctr, axis=1).max())
        struct.pack_into('<4f', c, b['offset'] + 0x14, *ctr, rad)
        # shadow mesh follows nearest render vertex
        for sg in b['groups']:
            if sg['stride'] != 12 or 'vb_off' not in sg: continue
            S = np.frombuffer(bytes(c[sg['vb_off']:sg['vb_off'] + 12 * sg['nverts']]), '<f4').reshape(-1, 3).astype(np.float64)
            d = ((S[:, None, :] - Pold[None, :, :]) ** 2).sum(-1).argmin(1)
            S2 = S + (Pnew - Pold)[d]
            c[sg['vb_off']:sg['vb_off'] + S2.size * 4] = S2.astype('<f4').tobytes()
    os.makedirs(outdir, exist_ok=True)
    return changed


if __name__ == '__main__':
    cmd = sys.argv[1]
    car = Car(sys.argv[2], sys.argv[3])
    if cmd == 'export':
        m = export(car, sys.argv[4]); print('exported %d parts' % len(m))
    elif cmd == 'import':
        out = sys.argv[5]
        ch = import_obj(car, sys.argv[4], out)
        open(os.path.join(out, os.path.basename(sys.argv[2])), 'wb').write(car.c)
        open(os.path.join(out, os.path.basename(sys.argv[3])), 'wb').write(car.g)
        print('changed parts:', ', '.join(ch) or 'none')
    elif cmd == 'info':
        for i, b in enumerate(car.blocks):
            grp = car.render_group(i)
            print(i, b['name'], grp['nverts'], 'verts', len(grp['submeshes']), 'submeshes', 'rec', car.rec_of.get(i))
