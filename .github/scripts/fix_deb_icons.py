#!/usr/bin/env python3
"""Rewrite legacy domains inside every deb's control file, then rebuild Packages indices and Release."""
import os, re, hashlib, shutil, subprocess, sys, gzip, bz2, lzma, time

REPL = [
    ("https://nuozena.github.io/zena-repo/", "https://nuozn.github.io/"),
    ("https://nuozena.github.io/", "https://nuozn.github.io/"),
    ("https://nuozen.github.io/", "https://nuozn.github.io/"),
]

def file_hash(path, algo):
    h = hashlib.new(algo)
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()

def main():
    tmp = "tmp_debwork"
    shutil.rmtree(tmp, ignore_errors=True)
    os.makedirs(tmp, exist_ok=True)

    # ---- 1) rebuild every deb whose control still references a legacy domain
    rebuilt, skipped, total = 0, 0, 0
    for fn in sorted(os.listdir("debs")):
        if not fn.endswith(".deb"):
            continue
        total += 1
        p = os.path.join("debs", fn)
        d = os.path.join(tmp, fn[:-4])
        try:
            subprocess.run(["dpkg-deb", "-R", p, d], check=True,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            ctrl = os.path.join(d, "DEBIAN", "control")
            data = open(ctrl, "rb").read()
            new = data
            for a, b in REPL:
                new = new.replace(a.encode(), b.encode())
            if new != data:
                open(ctrl, "wb").write(new)
                subprocess.run(["dpkg-deb", "-b", "-Zxz", d, p + ".new"], check=True,
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                os.replace(p + ".new", p)
                rebuilt += 1
            else:
                skipped += 1
        except Exception as e:
            print("WARN", fn, e, file=sys.stderr)
        finally:
            shutil.rmtree(d, ignore_errors=True)
    print(f"debs total={total} rebuilt={rebuilt} clean={skipped}")
    shutil.rmtree(tmp, ignore_errors=True)

    # ---- 2) update Packages: Size / MD5sum / SHA1 / SHA256 for every entry
    with open("Packages", encoding="utf-8", errors="surrogateescape") as fh:
        blocks = [b for b in fh.read().split("\n\n") if b.strip()]
    out = []
    for b in blocks:
        m = re.search(r"^Filename: (.+)$", b, re.M)
        if m and os.path.isfile(m.group(1)):
            path = m.group(1)
            size = os.path.getsize(path)
            md5 = file_hash(path, "md5")
            s1 = file_hash(path, "sha1")
            s256 = file_hash(path, "sha256")
            b = re.sub(r"^Size: \d+$", f"Size: {size}", b, flags=re.M)
            b = re.sub(r"^MD5sum: [0-9a-fA-F]+$", f"MD5sum: {md5}", b, flags=re.M)
            b = re.sub(r"^SHA1: [0-9a-fA-F]+$", f"SHA1: {s1}", b, flags=re.M)
            b = re.sub(r"^SHA256: [0-9a-fA-F]+$", f"SHA256: {s256}", b, flags=re.M)
        out.append(b)
    text = "\n\n".join(out) + "\n"
    with open("Packages", "w", encoding="utf-8", errors="surrogateescape") as fh:
        fh.write(text)
    with open("Packages.gz", "wb") as fh:
        fh.write(gzip.compress(text.encode("utf-8", "surrogateescape"), 9))
    with open("Packages.bz2", "wb") as fh:
        fh.write(bz2.compress(text.encode("utf-8", "surrogateescape"), 9))
    with open("Packages.xz", "wb") as fh:
        fh.write(lzma.compress(text.encode("utf-8", "surrogateescape"), preset=9))

    # ---- 3) rebuild Release checksums (header reused, colon-safe)
    with open("Release", encoding="utf-8", errors="surrogateescape") as fh:
        old = fh.read()
    head = old.split("MD5Sum:")[0].rstrip("\n")
    # refresh Date
    head = re.sub(r"^Date: .*$", "Date: " + time.strftime("%a, %d %b %Y %H:%M:%S GMT", time.gmtime()), head, flags=re.M)
    files = ["Packages", "Packages.bz2", "Packages.gz", "Packages.xz"]
    def seg(name, algo, width):
        lines = [name]
        for f in files:
            lines.append(" %s %*d %s" % (file_hash(f, algo), width, os.path.getsize(f), f))
        return "\n".join(lines) + "\n"
    rel = head + "\n"
    rel += seg("MD5Sum:", "md5", 16)
    rel += seg("SHA1:", "sha1", 16)
    rel += seg("SHA256:", "sha256", 16)
    rel += seg("SHA512:", "sha512", 16)
    with open("Release", "w", encoding="utf-8", errors="surrogateescape") as fh:
        fh.write(rel)
    print("Packages and Release rebuilt")

if __name__ == "__main__":
    main()
