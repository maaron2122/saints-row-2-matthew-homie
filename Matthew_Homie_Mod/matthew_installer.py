#!/usr/bin/env python3
"""Matthew homie mod for Saints Row 2 (Steam, PC / Steam Deck) - installer.

    python3 matthew_installer.py install      add Matthew to the game
    python3 matthew_installer.py uninstall    put the game back exactly as it was

Put the Matthew_Homie_Mod folder inside the Saints Row 2 game folder, or pass the
game folder with --game "/path/to/Saints Row 2".

What it changes (every original is kept as  <name>.before-matthew-mod ):
  patch.vpp_pc   adds/replaces Matthew's files (everything else in it is kept)
  audio.vpp_pc   Matthew's 89 voice cues appended to the story voice list
  music4.vpp_pc  Matthew's 89 recorded clips appended to the story voice bank
  voice_pc       Matthew's voice persona
Needs about 1.3 GB of free space (the originals are kept as backups).
"""
import hashlib, json, os, struct, sys

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, 'data')
BK = '.before-matthew-mod'
MARK = 'matthew_mod_installed.txt'
FILES = ['patch.vpp_pc', 'audio.vpp_pc', 'music4.vpp_pc', 'voice_pc']
CHUNK = 4 << 20


def align(x, a):
    return (x + a - 1) // a * a


def sha(b):
    return hashlib.sha256(b).hexdigest().upper()


class Vpp:
    """SR2 packfile (version 4, uncompressed)."""
    def __init__(self, path):
        self.path = path
        with open(path, 'rb') as f:
            head = f.read(2048)
            magic, ver = struct.unpack_from('<II', head, 0)
            if magic != 0x51890ACE or ver != 4:
                raise SystemExit('%s does not look like a Saints Row 2 packfile.' % path)
            (self.flags, _, self.nfiles, _, dirsize, namesize, extsize,
             _, _) = struct.unpack_from('<9I', head, 0x14C)
            if self.flags & 1:
                raise SystemExit('%s is compressed; this installer only handles the normal game files.' % path)
            name_off = align(2048 + dirsize, 2048)
            ext_off = align(name_off + namesize, 2048)
            self.data_off = align(ext_off + extsize, 2048)
            f.seek(0)
            self.prefix = bytearray(f.read(self.data_off))
        self.size = os.path.getsize(path)
        self.entries = []
        for i in range(self.nfiles):
            e = 2048 + 28 * i
            no, eo, u1, start, size, csize, u2 = struct.unpack_from('<7I', self.prefix, e)
            n = self.prefix[name_off + no:self.prefix.index(b'\0', name_off + no)].decode('latin1')
            x = self.prefix[ext_off + eo:self.prefix.index(b'\0', ext_off + eo)].decode('latin1')
            self.entries.append(dict(name=n + '.' + x, start=start, size=size, ent=e))

    def find(self, name):
        for i, e in enumerate(self.entries):
            if e['name'].lower() == name.lower():
                return i, e
        raise SystemExit('%s is not inside %s.' % (name, os.path.basename(self.path)))

    def read(self, e, n=None):
        with open(self.path, 'rb') as f:
            f.seek(self.data_off + e['start'])
            return f.read(e['size'] if n is None else n)


def copy_range(src, dst, off, length, h=None):
    src.seek(off)
    while length > 0:
        b = src.read(min(CHUNK, length))
        if not b:
            raise SystemExit('Unexpected end of file while copying.')
        dst.write(b)
        if h: h.update(b)
        length -= len(b)


def replace_one(v, idx, new_size, writer, dst, expect_sha):
    """Write packfile v to dst with file #idx replaced; writer(src, dst, abs_start, hash) writes new content."""
    e = v.entries[idx]
    pre = bytearray(v.prefix)
    delta = max(0, align(new_size - e['size'], 2048))
    struct.pack_into('<I', pre, e['ent'] + 16, new_size)
    if struct.unpack_from('<I', pre, e['ent'] + 20)[0] != 0xFFFFFFFF:
        struct.pack_into('<I', pre, e['ent'] + 20, new_size)
    for j, o in enumerate(v.entries):
        if j != idx and o['start'] > e['start']:
            struct.pack_into('<I', pre, o['ent'] + 12, o['start'] + delta)
    for off in (0x158, 0x168, 0x16C):
        val = struct.unpack_from('<I', pre, off)[0]
        if off == 0x158 or val != 0xFFFFFFFF:
            struct.pack_into('<I', pre, off, val + delta)
    t_abs = v.data_off + e['start']
    h = hashlib.sha256()
    with open(v.path, 'rb') as src, open(dst, 'wb') as out:
        out.write(pre)
        copy_range(src, out, v.data_off, t_abs - v.data_off)
        before = out.tell()
        writer(src, out, t_abs, h)
        if out.tell() - before != new_size:
            raise SystemExit('Internal size mismatch.')
        out.write(b'\0' * (e['size'] + delta - new_size))
        copy_range(src, out, t_abs + e['size'], v.size - t_abs - e['size'])
    if h.hexdigest().upper() != expect_sha:
        os.remove(dst)
        raise SystemExit('The rebuilt %s did not check out. Nothing was changed.' % os.path.basename(dst))


def merge_patch(path, dst, add):
    """Rebuild patch.vpp_pc with the files in `add` (name -> bytes) added or replaced; all others kept."""
    v = Vpp(path)
    with open(path, 'rb') as f:
        blobs = []
        for e in v.entries:
            f.seek(v.data_off + e['start'])
            blobs.append([e['name'], f.read(e['size'])])
    low = {b[0].lower(): b for b in blobs}
    for n, b in add.items():
        if n.lower() in low: low[n.lower()][1] = b
        else: blobs.append([n, b])
    names, exts, noff, eoff, dirs, data = bytearray(), bytearray(), {}, {}, bytearray(), bytearray()
    for x in sorted({n.rsplit('.', 1)[1] for n, _ in blobs}):
        eoff[x] = len(exts); exts += x.encode('latin1') + b'\0'
    for n, b in blobs:
        base, x = n.rsplit('.', 1)
        if base not in noff:
            noff[base] = len(names); names += base.encode('latin1') + b'\0'
        start = len(data); data += b; data += b'\0' * (align(len(data), 16) - len(data))
        dirs += struct.pack('<7I', noff[base], eoff[x], 0, start, len(b), 0xFFFFFFFF, 0)
    pad = lambda b: bytes(b) + b'\0' * (align(len(b), 2048) - len(b))
    body = pad(dirs) + pad(names) + pad(exts)
    hdr = bytearray(v.prefix[:2048])
    struct.pack_into('<9I', hdr, 0x14C, 2, 0, len(blobs), 2048 + len(body) + len(data), len(dirs),
                     len(names), len(exts), len(data), 0xFFFFFFFF)
    with open(dst, 'wb') as out:
        out.write(hdr); out.write(body); out.write(data)
    # read back and check every added file
    chk = Vpp(dst)
    for n, b in add.items():
        _, e = chk.find(n)
        if chk.read(e) != b:
            os.remove(dst); raise SystemExit('The rebuilt patch.vpp_pc did not check out. Nothing was changed.')


def game_running():
    if os.name == 'nt':
        return 'SR2_pc.exe' in os.popen('tasklist').read()
    try:
        for p in os.listdir('/proc'):
            if p.isdigit():
                try:
                    if open('/proc/%s/comm' % p).read().strip().lower().startswith('sr2_pc'):
                        return True
                except OSError:
                    pass
        return False
    except Exception:
        return False


def find_game(argv):
    if '--game' in argv:
        g = argv[argv.index('--game') + 1]
    else:
        g = os.path.dirname(HERE)
    if not os.path.exists(os.path.join(g, 'SR2_pc.exe')):
        raise SystemExit('Could not find Saints Row 2 at:\n  %s\nPut the Matthew_Homie_Mod folder inside the game folder '
                         '(Steam > Saints Row 2 > Manage > Browse local files), or use --game "<folder>".' % g)
    return g


def install(g):
    if os.path.exists(os.path.join(g, MARK)):
        raise SystemExit('Matthew is already installed. Run the uninstaller first if you want to reinstall.')
    for n in FILES:
        if os.path.exists(os.path.join(g, n + BK)):
            raise SystemExit('%s already exists from an earlier attempt. Run the uninstaller first.' % (n + BK))
    man = json.load(open(os.path.join(DATA, 'manifest.json')))
    # ---- check everything before touching anything ----
    blob = open(os.path.join(DATA, 'Matthew_voice_bank.mtv2'), 'rb').read()
    if blob[:4] != b'MTV2': raise SystemExit('data/Matthew_voice_bank.mtv2 is damaged.')
    osz, nsz = struct.unpack_from('<qq', blob, 4)
    owo, nwo, tl = struct.unpack_from('<III', blob, 20)
    sha_orig_hdr, sha_new = blob[32:64].hex().upper(), blob[64:96].hex().upper()
    music = Vpp(os.path.join(g, 'music4.vpp_pc'))
    mi, me = music.find('SR2_VOC_SP.xwb')
    if me['size'] != osz or sha(music.read(me, owo)) != sha_orig_hdr:
        raise SystemExit('music4.vpp_pc is not the original game file (already modded?). Nothing was changed.')
    audio = Vpp(os.path.join(g, 'audio.vpp_pc'))
    ai, ae = audio.find('SR2_VOC_SP.xsb')
    if sha(audio.read(ae)) != man['xsb_orig_sha']:
        raise SystemExit('audio.vpp_pc is not the original game file (already modded?). Nothing was changed.')
    new_xsb = open(os.path.join(DATA, 'SR2_VOC_SP.xsb'), 'rb').read()
    new_voice = open(os.path.join(DATA, 'voice_pc'), 'rb').read()
    if sha(new_xsb) != man['xsb_new_sha'] or sha(new_voice) != man['voice_pc_new_sha']:
        raise SystemExit('The mod\'s data folder is damaged. Download it again.')
    if sha(open(os.path.join(g, 'voice_pc'), 'rb').read()) != man['voice_pc_orig_sha']:
        raise SystemExit('voice_pc is not the original game file (already modded?). Nothing was changed.')
    add = {n: open(os.path.join(DATA, 'patch_files', n), 'rb').read() for n in man['patch_files']}
    free = shutil_free(g)
    need = music.size + audio.size + 200 * 2**20
    if free is not None and free < need:
        raise SystemExit('Not enough free space: need about %.1f GB free.' % (need / 2**30))

    # ---- build new files next to the originals ----
    print('Building music4.vpp_pc (about 800 MB, takes a minute)...')
    def w_music(src, out, t_abs, h):
        for b in (blob[96:96 + nwo],):
            out.write(b); h.update(b)
        copy_range(src, out, t_abs + owo, osz - owo, h)
        b = blob[96 + nwo:96 + nwo + tl]; out.write(b); h.update(b)
    replace_one(music, mi, nsz, w_music, os.path.join(g, 'music4.vpp_pc.new'), sha_new)
    print('Building audio.vpp_pc (about 400 MB)...')
    def w_audio(src, out, t_abs, h):
        out.write(new_xsb); h.update(new_xsb)
    replace_one(audio, ai, len(new_xsb), w_audio, os.path.join(g, 'audio.vpp_pc.new'), man['xsb_new_sha'])
    print('Building patch.vpp_pc...')
    merge_patch(os.path.join(g, 'patch.vpp_pc'), os.path.join(g, 'patch.vpp_pc.new'), add)
    open(os.path.join(g, 'voice_pc.new'), 'wb').write(new_voice)

    # ---- swap in: originals become backups ----
    for n in FILES:
        os.rename(os.path.join(g, n), os.path.join(g, n + BK))
        os.rename(os.path.join(g, n + '.new'), os.path.join(g, n))
    open(os.path.join(g, MARK), 'w').write('Matthew homie mod %s installed. Run the uninstaller to remove it.\n' % man['version'])
    print('\nDone! Matthew is installed. He unlocks together with Troy (finish Troy\'s Fight Club).')


def uninstall(g):
    found = False
    for n in FILES:
        b = os.path.join(g, n + BK)
        if os.path.exists(b):
            found = True
            if os.path.exists(os.path.join(g, n)):
                os.remove(os.path.join(g, n))
            os.rename(b, os.path.join(g, n))
        t = os.path.join(g, n + '.new')
        if os.path.exists(t): os.remove(t)
    if os.path.exists(os.path.join(g, MARK)): os.remove(os.path.join(g, MARK))
    print('Done! The game is back to how it was before Matthew.' if found else 'Matthew was not installed; nothing to undo.')


def shutil_free(g):
    try:
        import shutil
        return shutil.disk_usage(g).free
    except Exception:
        return None


if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else 'install'
    try:
        g = find_game(sys.argv)
        if game_running():
            raise SystemExit('Saints Row 2 is running. Close the game first.')
        (uninstall if cmd == 'uninstall' else install)(g)
    except SystemExit as e:
        if e.code not in (None, 0):
            print('ERROR: %s' % e.code)
        for n in FILES:
            t = os.path.join(g, n + '.new') if 'g' in dir() else None
            if t and os.path.exists(t) and os.path.exists(os.path.join(g, n)):
                os.remove(t)
    if sys.stdin and sys.stdin.isatty():
        input('\nPress Enter to close')
