"""Read-only: pull all leads from Supabase (same login the agent uses) into leads-snapshot.json."""
import json, httpx, pathlib
here = pathlib.Path(__file__).parent
E = {}
for l in (here.parent.parent / "tools/agent/agent.env").read_text(encoding="utf-8").splitlines():
    if "=" in l and not l.startswith("#"):
        k, v = l.split("=", 1); E[k.strip()] = v.strip().strip('"')
u = E["SUPABASE_URL"].rstrip("/")
r = httpx.post(f"{u}/auth/v1/token?grant_type=password", json={"email": E["AGENT_EMAIL"], "password": E["AGENT_PASSWORD"]}, headers={"apikey": E["SUPABASE_KEY"]}, timeout=30).json()
H = {"apikey": E["SUPABASE_KEY"], "Authorization": "Bearer " + r["access_token"]}
rows, off = [], 0
while True:
    b = httpx.get(f"{u}/rest/v1/leads", params={"select": "id,name,kind,city,category,email,website,instagram,facebook,phone,address,source,status,notes,rating", "limit": 1000, "offset": off}, headers=H, timeout=60).json()
    if isinstance(b, dict): print(b); break
    rows += b
    if len(b) < 1000: break
    off += 1000
(here / "leads-snapshot.json").write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
print(len(rows))
