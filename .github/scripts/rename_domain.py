#!/usr/bin/env python3
"""Rewrite source domain in-place and rebuild indices.

Usage (env overridable):
  OLD_DOMAIN=nuozen.github.io NEW_DOMAIN=nuozn.github.io python3 rename_domain.py
"""
import os, gzip, bz2, lzma, hashlib, email.utils

OLD = os.environ.get('OLD_DOMAIN', 'nuozen.github.io').encode()
NEW = os.environ.get('NEW_DOMAIN', 'nuozn.github.io').encode()

TEXT_EXT = {'.json', '.html', '.htm', '.md', '.txt', '.css', '.js', '.xml'}
SPECIAL = {'Packages', 'Release', 'index.html', 'sileo-featured.json'}

changed = 0
for root, dirs, files in os.walk('.'):
    dirs[:] = [d for d in dirs if d not in ('.git', '.github')]
    for fn in files:
        p = os.path.join(root, fn)
        ext = os.path.splitext(fn)[1].lower()
        if fn not in SPECIAL and ext not in TEXT_EXT:
            continue
        if os.path.getsize(p) > 40 * 1024 * 1024:
            continue
        try:
            b = open(p, 'rb').read()
        except Exception:
            continue
        if OLD in b:
            open(p, 'wb').write(b.replace(OLD, NEW))
            changed += 1
print('rewritten files:', changed)

# --- recompress Packages ---
if os.path.exists('Packages'):
    data = open('Packages', 'rb').read()
    open('Packages.gz', 'wb').write(gzip.compress(data, 9))
    open('Packages.bz2', 'wb').write(bz2.compress(data, 9))
    open('Packages.xz', 'wb').write(lzma.compress(data, preset=9))
    print('recompressed Packages:', len(data), 'bytes')

# --- rebuild Release checksums (handles colon-suffixed section headers) ---
def digest(alg, path):
    h = hashlib.new(alg)
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()

if os.path.exists('Release'):
    ALG = {'MD5Sum': 'md5', 'SHA1': 'sha1', 'SHA256': 'sha256', 'SHA512': 'sha512'}
    TARGETS = ['Packages', 'Packages.gz', 'Packages.bz2', 'Packages.xz']
    out, cur = [], None
    now = email.utils.formatdate(usegmt=True)
    for ln in open('Release', encoding='utf-8', errors='replace').read().split('\n'):
        s = ln.strip()
        if s == '':
            cur = None
            out.append(ln)
            continue
        key = s.rstrip(':')
        if key in ALG:
            cur = ALG[key]
            out.append(ln)
            continue
        if ln.startswith('Date:'):
            out.append('Date: ' + now)
            continue
        if cur and len(s.split()) == 3:
            parts = s.split()
            if parts[2] in TARGETS and os.path.exists(parts[2]):
                out.append(' %s %d %s' % (digest(cur, parts[2]), os.path.getsize(parts[2]), parts[2]))
                continue
        out.append(ln)
    open('Release', 'w', encoding='utf-8').write('\n'.join(out))
    print('Release rebuilt')
