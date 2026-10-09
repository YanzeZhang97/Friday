# List parameter-name hints inside torch zip checkpoints without importing torch (read-only).
import sys, zipfile, re
for p in sys.argv[1:]:
    try:
        z = zipfile.ZipFile(p)
    except Exception as e:
        print(p, "not a zip:", e); continue
    pk = [n for n in z.namelist() if n.endswith("data.pkl")]
    raw = z.read(pk[0]) if pk else b""
    names = sorted(set(m.decode() for m in re.findall(rb"[A-Za-z_]+(?:\.[A-Za-z0-9_]+){1,6}", raw) if b"." in m))
    keys = [n for n in names if any(k in n.lower() for k in ("critic", "actor", "q1", "q2", "value", "qf", "pi."))]
    tops = sorted(set(n.split(".")[0] for n in names))[:30]
    print(p.split("mshab/")[-1], "| top-level:", tops[:15], "| critic-like keys:", keys[:8])
