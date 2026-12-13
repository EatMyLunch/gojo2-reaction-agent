import sys, json
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
OUT = r"runs\oKB09F"
cookies = json.load(open(OUT + r"\cookies.json", encoding="utf-8"))
def dom_key(d):
    d = d.lstrip(".").lower()
    if d.endswith("rinku.me"): return 0
    if d.endswith("patreaction.com"): return 1
    return 2
sel = [c for c in cookies if dom_key(c["domain"]) < 2]
sel.sort(key=lambda c: (dom_key(c["domain"]), c["name"]))
hdr = "; ".join(f'{c["name"]}={c["value"]}' for c in sel)
open(OUT + r"\cookie-header.txt", "w", encoding="utf-8").write(hdr + "\n")
print("header cookies:", [(c["domain"], c["name"]) for c in sel])
print("header len:", len(hdr))
url = open(OUT + r"\destination-url.txt", encoding="utf-8").read().strip()
print("url len:", len(url))
