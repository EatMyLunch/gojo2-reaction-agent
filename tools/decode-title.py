import sys, json, base64, urllib.parse
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
url = open(r"runs\oKB09F\destination-url.txt", encoding="utf-8").read().strip()
frag = url.split("#",1)[1]
q = urllib.parse.parse_qs(frag)
print("keys:", list(q))
for k in ("title","data"):
    v = q.get(k,[""])[0]
    pad = v + "=" * (-len(v) % 4)
    try:
        print(k, "->", base64.urlsafe_b64decode(pad).decode("utf-8","replace")[:120])
    except Exception as e:
        print(k, "err", e)
print("video token len", len(q.get("video",[""])[0]))
