import asyncio
import hashlib
import hmac
import json
import os
import random
import re
import socket
import time
import uuid
from contextlib import asynccontextmanager
from typing import Any, Dict, List, Optional

import aiohttp
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import HTMLResponse, JSONResponse

import bot as core

GUEST_GEN_API_BASE = os.getenv(
    "GUEST_GEN_API_BASE",
    "https://s9x-ff-guist-genaretor-v5-api.vercel.app",
).rstrip("/")

DEFAULT_COUNT = 4
SUPPORTED_REGIONS = [
    "BD", "IND", "PK", "SG", "ID", "ME", "TH", "EU", "US", "SAC", "LK", "VN", "BR", "NA", "CIS"
]

STATE: Dict[str, Any] = {
    "enabled": os.getenv("UP_MODE", "true").lower() in ("1", "true", "yes", "on"),
    "session": None,
    "connector": None,
    "pool": None,
    "active_jobs": {},
    "total_generated": 0,
    "total_sent": 0,
    "last_error": None,
}


async def ensure_http_client() -> tuple[aiohttp.ClientSession, core.BdTurboProxyPool]:
    pool = STATE["pool"] or core.BdTurboProxyPool()
    connector = STATE["connector"] or aiohttp.TCPConnector(
        family=socket.AF_INET,
        ssl=core._ssl_ctx(),
        limit=240,
        ttl_dns_cache=300,
    )
    session = STATE["session"] or aiohttp.ClientSession(
        connector=connector,
        timeout=aiohttp.ClientTimeout(total=6.0, connect=2.5),
    )
    STATE["pool"] = pool
    STATE["connector"] = connector
    STATE["session"] = session
    return session, pool


def _extract_accounts_from_payload(payload: Any, fallback_prefix: str, region: str) -> List[Dict[str, Any]]:
    if isinstance(payload, str):
        try:
            payload = json.loads(payload)
        except Exception:
            lines = [ln.strip() for ln in payload.splitlines() if ln.strip()]
            out: List[Dict[str, Any]] = []
            for idx, ln in enumerate(lines):
                parts = [p.strip() for p in re.split(r"[:|,\s]+", ln) if p.strip()]
                if len(parts) >= 2 and parts[0].isdigit():
                    out.append({
                        "uid": parts[0],
                        "password": parts[1],
                        "account_name": f"{fallback_prefix}_{idx + 1}",
                        "region": region,
                    })
            return out

    items: List[Any] = []
    if isinstance(payload, list):
        items = payload
    elif isinstance(payload, dict):
        for key in ("accounts", "data", "guests", "result", "items", "guest_accounts"):
            val = payload.get(key)
            if isinstance(val, list):
                items = val
                break
            if isinstance(val, dict):
                for sub_key in ("accounts", "guests", "items"):
                    if isinstance(val.get(sub_key), list):
                        items = val[sub_key]
                        break
                if not items and ("uid" in val or "guest_uid" in val or "id" in val):
                    items = [val]
                break
        if not items and ("uid" in payload or "guest_uid" in payload):
            items = [payload]

    out = []
    for idx, row in enumerate(items):
        if isinstance(row, str):
            parts = [p.strip() for p in re.split(r"[:|,\s]+", row) if p.strip()]
            if len(parts) >= 2 and parts[0].isdigit():
                out.append({
                    "uid": parts[0],
                    "password": parts[1],
                    "account_name": f"{fallback_prefix}_{idx + 1}",
                    "region": region,
                })
        elif isinstance(row, dict):
            uid = str(row.get("uid") or row.get("guest_uid") or row.get("id") or "").strip()
            pwd = str(row.get("password") or row.get("pass") or row.get("pwd") or "").strip()
            name = str(
                row.get("name")
                or row.get("account_name")
                or row.get("prefix")
                or f"{fallback_prefix}_{idx + 1}"
            ).strip()
            if uid.isdigit() and len(uid) >= 5:
                out.append({
                    "uid": uid,
                    "password": pwd,
                    "account_name": name,
                    "region": str(row.get("region") or region).upper(),
                })
    return out


async def _fetch_one_vercel(
    session: aiohttp.ClientSession,
    url: str,
    params: Optional[Dict[str, Any]],
    prefix: str,
    region_u: str,
) -> tuple[List[Dict[str, Any]], str]:
    timeout = aiohttp.ClientTimeout(total=4.5, connect=2.0)
    for method in ("GET", "POST"):
        try:
            async with session.request(
                method,
                url,
                params=params or None,
                json=params if method == "POST" else None,
                timeout=timeout,
            ) as resp:
                text = await resp.text()
                if resp.status != 200:
                    continue
                try:
                    data = json.loads(text)
                except Exception:
                    data = text
                parsed = _extract_accounts_from_payload(data, prefix, region_u)
                if parsed:
                    return parsed, f"{method} OK ({len(parsed)})"
        except Exception:
            continue
    return [], "no response"


async def fetch_external_guest_accounts(
    session: aiohttp.ClientSession,
    region: str,
    count: int,
    prefix: str,
    shorthand_query: Optional[str] = None,
) -> tuple[List[Dict[str, Any]], str]:
    region_u = (region or "BD").upper()
    if region_u not in SUPPORTED_REGIONS:
        region_u = "BD"

    url = f"{GUEST_GEN_API_BASE}/gen"
    params: Optional[Dict[str, Any]] = {"region": region_u, "count": count, "prefix": prefix}
    if shorthand_query:
        url = f"{GUEST_GEN_API_BASE}/gen?{shorthand_query}"
        params = None

    # একসাথে count সংখ্যক কল (API যদি প্রতি কলে ১টা দেয় তবুও দ্রুত ৪টা পাবে)
    tasks = [
        asyncio.create_task(_fetch_one_vercel(session, url, params, f"{prefix}_{i + 1}", region_u))
        for i in range(max(1, min(count, 4)))
    ]
    results = await asyncio.gather(*tasks, return_exceptions=True)

    merged: List[Dict[str, Any]] = []
    seen: set[str] = set()
    notes: List[str] = []
    for res in results:
        if isinstance(res, tuple):
            rows, note = res
            notes.append(note)
            for r in rows:
                if r["uid"] not in seen:
                    seen.add(r["uid"])
                    merged.append(r)
                    if len(merged) >= count:
                        return merged[:count], notes[0] if notes else "OK"

    return merged[:count], notes[0] if notes else "empty"


async def direct_garena_guest_fast(
    session: aiohttp.ClientSession,
    label_name: str,
    region: str = "BD",
) -> Optional[Dict[str, Any]]:
    dev_uuid = str(uuid.uuid4())
    password = hashlib.sha256(f"{label_name}:{dev_uuid}:{time.time()}:{random.random()}".encode()).hexdigest()[:16]
    payload = {
        "client_id": 100067,
        "client_secret": core.GEN_HKEY,
        "client_type": 2,
        "device_id": f"02-{dev_uuid}",
        "password": password,
        "response_type": "token",
    }
    raw = json.dumps(payload, separators=(",", ":"))
    sig = hmac.new(core.GEN_AKEY, raw.encode("utf-8"), hashlib.sha256).hexdigest()
    headers = {
        "User-Agent": f"GarenaMSDK/4.0.44(samsung SM-A155F;Android 13;{core.LANG};{region};)",
        "Authorization": f"Signature {sig}",
        "Accept": "application/json",
        "Content-Type": "application/json; charset=utf-8",
        "Host": "100067.connect.garena.com",
    }
    status, buf = await core._http(
        session,
        "POST",
        "https://100067.connect.garena.com/api/v2/oauth/guest:register",
        headers=headers,
        data=raw.encode("utf-8"),
        proxy=None,
        timeout_sec=3.5,
    )
    if status == 200 and buf:
        try:
            data = json.loads(buf.decode("utf-8", errors="ignore"))
            td = data.get("data") if isinstance(data, dict) and isinstance(data.get("data"), dict) else data
            uid = str((td or {}).get("uid") or (td or {}).get("guest_uid") or "").strip()
            pwd = str((td or {}).get("password") or password).strip()
            if uid.isdigit() and len(uid) >= 5:
                return {"uid": uid, "password": pwd, "account_name": label_name, "region": region}
        except Exception:
            pass
    return None


async def _activate_one_fast(
    session: aiohttp.ClientSession,
    pool: core.BdTurboProxyPool,
    g: Dict[str, Any],
) -> Dict[str, Any]:
    if g.get("password"):
        try:
            acc = await asyncio.wait_for(
                core.activate_bd_account(session, pool, g["uid"], g["password"]),
                timeout=6.0,
            )
            if acc:
                acc["name"] = g["account_name"]
                acc["region"] = g["region"]
                return acc
        except Exception:
            pass
    g["account_id"] = g["uid"]
    g["name"] = g["account_name"]
    return g


async def generate_named_accounts(
    account_name: str,
    count: int = DEFAULT_COUNT,
    region: str = "BD",
    shorthand_query: Optional[str] = None,
    job_info: Optional[Dict[str, Any]] = None,
) -> tuple[List[Dict[str, Any]], str]:
    session, pool = await ensure_http_client()
    clean_prefix = "".join(ch for ch in (account_name or "S9X") if ch.isalnum() or ch in ("_", "-")).strip("_-") or "S9X"

    guests, ext_note = await fetch_external_guest_accounts(
        session=session,
        region=region,
        count=count,
        prefix=clean_prefix,
        shorthand_query=shorthand_query,
    )
    source_note = f"vercel({ext_note})"

    if len(guests) < count:
        need = count - len(guests)
        fb_tasks = [
            asyncio.create_task(direct_garena_guest_fast(session, f"{clean_prefix}_{len(guests) + i + 1}", region))
            for i in range(need)
        ]
        for r in await asyncio.gather(*fb_tasks):
            if r and all(x["uid"] != r["uid"] for x in guests):
                guests.append(r)
        if not guests:
            txt_rows = core.load_accounts_from_txt(core.ACCOUNT_FILE)
            for i, r in enumerate(txt_rows[:count]):
                guests.append({
                    "uid": r["uid"],
                    "password": r["password"],
                    "account_name": f"{clean_prefix}_{i + 1}",
                    "region": region.upper(),
                })
        source_note += f" + fast_fb({len(guests)})"

    if not guests:
        return [], source_note

    guests = guests[:count]
    if job_info is not None:
        job_info["accounts_generated"] = len(guests)
        job_info["generated_accounts"] = [
            {
                "slot": i + 1,
                "uid": g["uid"],
                "name": g["account_name"],
                "account_id": g["uid"],
                "has_token": False,
                "sent": 0,
            }
            for i, g in enumerate(guests)
        ]

    activated = await asyncio.gather(
        *(_activate_one_fast(session, pool, g) for g in guests)
    )
    login_ok = sum(1 for a in activated if a.get("jwt_token"))

    if job_info is not None:
        job_info["generated_accounts"] = [
            {
                "slot": i + 1,
                "uid": a["uid"],
                "name": a["name"],
                "account_id": a.get("account_id"),
                "has_token": bool(a.get("jwt_token")),
                "sent": 0,
            }
            for i, a in enumerate(activated)
        ]

    STATE["total_generated"] += len(activated)
    return list(activated), f"{source_note}, login_ok={login_ok}/{len(activated)}"


async def send_from_account(
    acc: Dict[str, Any],
    target_uid: int,
    batches: int,
    sent_counter: List[int],
    lock: asyncio.Lock,
) -> None:
    if not acc.get("jwt_token") or not acc.get("aes_ak"):
        return
    stop_flag = asyncio.Event()
    local_counter = [0]
    for _ in range(batches):
        reader, writer, init_kicked = await core.open_bd_online_socket(acc)
        if reader is not None and writer is not None and not init_kicked:
            try:
                await core.send_batch_on_socket(
                    acc,
                    reader,
                    writer,
                    target_uid,
                    batch_size=core.BATCH_PER_ACCOUNT,
                    interval_sec=0.10,
                    sent_counter=local_counter,
                    stop_flag=stop_flag,
                )
            finally:
                await core.close_writer_quiet(writer)
        await asyncio.sleep(0.05)

    acc["sent_count"] = local_counter[0]
    async with lock:
        sent_counter[0] += local_counter[0]


async def start_named_four_invite(
    target_uid: int,
    account_name: str,
    region: str = "BD",
    batches: int = 2,
) -> Dict[str, Any]:
    if not STATE["enabled"]:
        raise HTTPException(status_code=503, detail="API is currently OFF (UP_MODE=false)")

    job_id = f"{target_uid}_{int(time.time() * 1000)}"
    job_info: Dict[str, Any] = {
        "job_id": job_id,
        "target_uid": target_uid,
        "account_name": account_name,
        "region": region.upper(),
        "generator_api": GUEST_GEN_API_BASE,
        "accounts_requested": DEFAULT_COUNT,
        "accounts_generated": 0,
        "generated_accounts": [],
        "sent": 0,
        "debug": "",
        "status": "generating_accounts",
        "started_at": int(time.time()),
        "finished_at": None,
    }
    STATE["active_jobs"][job_id] = job_info

    async def _worker() -> None:
        try:
            accounts, debug_note = await generate_named_accounts(
                account_name=account_name,
                count=DEFAULT_COUNT,
                region=region,
                job_info=job_info,
            )
            job_info["debug"] = debug_note
            if not accounts:
                job_info["status"] = "failed"
                return

            login_ready = [a for a in accounts if a.get("jwt_token") and a.get("aes_ak")]
            if not login_ready:
                job_info["status"] = "generated_only"
                return

            job_info["status"] = "sending_invites"
            sent_counter = [0]
            lock = asyncio.Lock()

            async def _tracked(acc: Dict[str, Any]) -> None:
                await send_from_account(acc, target_uid, batches, sent_counter, lock)
                job_info["sent"] = sent_counter[0]
                job_info["generated_accounts"] = [
                    {
                        "slot": i + 1,
                        "uid": a["uid"],
                        "name": a["name"],
                        "account_id": a.get("account_id"),
                        "has_token": bool(a.get("jwt_token")),
                        "sent": a.get("sent_count", 0),
                    }
                    for i, a in enumerate(accounts)
                ]

            await asyncio.gather(*(_tracked(acc) for acc in login_ready))
            job_info["sent"] = sent_counter[0]
            STATE["total_sent"] += sent_counter[0]
            job_info["status"] = "completed"
        except Exception as exc:
            job_info["debug"] = str(exc)
            job_info["status"] = "error"
        finally:
            job_info["finished_at"] = int(time.time())

    asyncio.create_task(_worker())
    return job_info


def _render_terget_ui(job_id: str, uid: str, account_name: str, region: str) -> str:
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>S9X 4x Named Join Dispatch</title>
<style>
  :root {{ --bg:#f3f8ff; --card:#ffffff; --ink:#0f172a; --muted:#475569; --blue:#0284c7; --blue2:#2563eb; --line:#dbeafe; }}
  * {{ box-sizing:border-box; }}
  body {{ margin:0; font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif; background:var(--bg); color:var(--ink); }}
  .wrap {{ max-width:860px; margin:28px auto; padding:0 16px; }}
  .hero {{ background:linear-gradient(135deg,var(--blue),var(--blue2)); color:#fff; padding:24px; border-radius:18px; box-shadow:0 12px 30px rgba(37,99,235,.18); }}
  .row {{ display:flex; flex-wrap:wrap; align-items:center; justify-content:space-between; gap:12px; }}
  .pill {{ display:inline-flex; align-items:center; gap:8px; background:rgba(255,255,255,.18); padding:6px 12px; border-radius:999px; font-size:13px; font-weight:600; }}
  .spinner {{ width:14px; height:14px; border:2px solid rgba(255,255,255,.4); border-top-color:#fff; border-radius:50%; animation:spin .8s linear infinite; }}
  .done-dot {{ width:10px; height:10px; border-radius:50%; background:#4ade80; }}
  @keyframes spin {{ to {{ transform:rotate(360deg); }} }}
  .bar-wrap {{ width:100%; height:10px; background:rgba(255,255,255,.25); border-radius:999px; overflow:hidden; margin-top:16px; }}
  .bar {{ height:100%; width:18%; background:linear-gradient(90deg,#bae6fd,#ffffff); border-radius:999px; transition:width .35s ease; }}
  .grid {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(220px,1fr)); gap:12px; margin-top:16px; }}
  .card {{ background:var(--card); border:1px solid var(--line); border-radius:16px; padding:16px; }}
  .acc-card {{ position:relative; overflow:hidden; transition:transform .2s ease, border-color .2s ease; }}
  .acc-card.active {{ border-color:var(--blue2); transform:translateY(-2px); }}
  .acc-card.active::after {{ content:""; position:absolute; inset:0; background:linear-gradient(110deg,transparent 25%,rgba(56,189,248,.14) 50%,transparent 75%); animation:shimmer 1.2s infinite; }}
  @keyframes shimmer {{ from {{ transform:translateX(-100%); }} to {{ transform:translateX(100%); }} }}
  .label {{ font-size:12px; color:var(--muted); text-transform:uppercase; letter-spacing:.04em; }}
  .val {{ font-size:18px; font-weight:700; margin-top:4px; }}
  .mono {{ font-family:ui-monospace,SFMono-Regular,Menlo,monospace; font-size:13px; color:var(--muted); }}
  .badge {{ display:inline-block; font-size:12px; font-weight:600; padding:3px 9px; border-radius:999px; background:#eff6ff; color:#1d4ed8; }}
  .badge.ok {{ background:#dcfce7; color:#15803d; }}
</style>
</head>
<body>
<div class="wrap">
  <div class="hero">
    <div class="row">
      <div>
        <h2 style="margin:0;">S9X 4x Named Join Dispatch</h2>
        <div style="opacity:.92;font-size:14px;margin-top:4px;">Target UID: <b>{uid}</b> &middot; Prefix: <b>{account_name}</b> &middot; Region: <b>{region}</b></div>
      </div>
      <div class="pill" id="statusPill">
        <span class="spinner" id="spin"></span>
        <span id="statusText">Generating 4 Accounts...</span>
      </div>
    </div>
    <div class="bar-wrap"><div class="bar" id="bar"></div></div>
  </div>

  <div class="grid">
    <div class="card"><div class="label">Accounts Ready</div><div class="val" id="genCount">0 / 4</div></div>
    <div class="card"><div class="label">Requests Dispatched</div><div class="val" id="sentCount">0</div></div>
    <div class="card"><div class="label">Job ID</div><div class="mono" style="margin-top:6px;">{job_id}</div></div>
  </div>

  <div class="grid" id="slots"></div>

  <div class="card" style="margin-top:14px;">
    <div class="row">
      <span class="mono" id="debugText">Fetching from Vercel generator...</span>
      <a href="/job/{job_id}" class="mono" style="color:var(--blue2);text-decoration:none;">JSON Status</a>
    </div>
  </div>
</div>

<script>
const jobId = {json.dumps(job_id)};
const prefix = {json.dumps(account_name)};

function renderSlots(accounts, status) {{
  const el = document.getElementById("slots");
  let html = "";
  for (let i = 0; i < 4; i++) {{
    const a = accounts[i];
    const active = status === "sending_invites" && a && a.has_token;
    const done = status === "completed" && a && a.has_token;
    html += `
      <div class="card acc-card ${{active ? "active" : ""}}">
        <div class="row">
          <span class="badge ${{done ? "ok" : ""}}">Slot #${{i + 1}}</span>
          <span class="mono">${{a ? (a.has_token ? "READY" : "GEN") : "WAITING"}}</span>
        </div>
        <div class="val" style="margin-top:10px;">${{a ? a.name : prefix + "_" + (i + 1)}}</div>
        <div class="mono">UID: ${{a ? a.uid : "---"}}</div>
        <div class="mono">Sent: ${{a ? (a.sent || 0) : 0}}</div>
      </div>`;
  }}
  el.innerHTML = html;
}}

renderSlots([], "generating_accounts");

async function poll() {{
  try {{
    const res = await fetch("/job/" + encodeURIComponent(jobId), {{ cache: "no-store" }});
    if (!res.ok) return;
    const data = await res.json();
    const job = data.job || data;
    const accs = job.generated_accounts || [];
    const st = job.status || "running";

    document.getElementById("genCount").textContent = `${{job.accounts_generated || 0}} / 4`;
    document.getElementById("sentCount").textContent = String(job.sent || 0);
    document.getElementById("debugText").textContent = job.debug || st;
    renderSlots(accs, st);

    const bar = document.getElementById("bar");
    const statusText = document.getElementById("statusText");
    const spin = document.getElementById("spin");

    if (st === "generating_accounts") {{
      bar.style.width = `${{Math.max(25, (job.accounts_generated || 0) * 20)}}%`;
      statusText.textContent = "Generating 4 Guest Accounts...";
    }} else if (st === "sending_invites") {{
      bar.style.width = "80%";
      statusText.textContent = "Sending Join Requests...";
    }} else {{
      bar.style.width = "100%";
      statusText.textContent = st === "completed" ? "Completed" : st;
      spin.className = "done-dot";
      return;
    }}
  }} catch (e) {{}}
  setTimeout(poll, 650);
}}
poll();
</script>
</body>
</html>"""


@asynccontextmanager
async def lifespan(app: FastAPI):
    await ensure_http_client()
    yield
    session = STATE.get("session")
    if session and not session.closed:
        await session.close()


app = FastAPI(title="S9X FF Guest & Join API", version="1.0.0", lifespan=lifespan)


@app.get("/", response_class=HTMLResponse)
async def home(request: Request) -> str:
    base_url = str(request.base_url).rstrip("/")
    status_badge = "Online &amp; Running" if STATE["enabled"] else "OFF / Paused"
    dot_color = "#22c55e" if STATE["enabled"] else "#ef4444"
    regions_html = "".join(f'<span class="tag">{r}</span>' for r in SUPPORTED_REGIONS)

    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>S9X FF GUEST ACCOUNT GENERATOR</title>
<style>
  :root {{ --bg:#f4f8ff; --card:#ffffff; --ink:#0f172a; --muted:#475569; --line:#dbeafe; }}
  body {{ margin:0; font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif; background:var(--bg); color:var(--ink); }}
  .wrap {{ max-width:860px; margin:28px auto; padding:0 16px; }}
  .hero {{ background:linear-gradient(135deg,#0284c7,#2563eb); color:#fff; padding:24px; border-radius:16px; }}
  .card {{ background:var(--card); border:1px solid var(--line); border-radius:14px; padding:18px; margin-top:14px; }}
  .row {{ display:flex; flex-wrap:wrap; gap:10px; align-items:center; justify-content:space-between; }}
  .dot {{ width:10px; height:10px; border-radius:50%; background:{dot_color}; display:inline-block; margin-right:6px; }}
  pre {{ background:#f1f5f9; padding:8px 10px; border-radius:8px; overflow:auto; font-size:13px; }}
  .tag {{ display:inline-block; background:#eff6ff; color:#1d4ed8; border:1px solid #bfdbfe; padding:3px 8px; border-radius:999px; font-size:12px; margin:2px; font-weight:600; }}
  .muted {{ color:var(--muted); font-size:14px; }}
</style>
</head>
<body>
<div class="wrap">
  <div class="hero">
    <h1 style="margin:0 0 6px;">S9X FF GUEST ACCOUNT GENERATOR</h1>
    <div style="opacity:.92;">Free Fire Guest Account Generator &amp; 4x Named Join Request API</div>
    <div style="margin-top:12px;font-size:14px;"><span class="dot"></span><b>Status:</b> {status_badge} &nbsp;|&nbsp; <b>Version:</b> v1.0.0</div>
  </div>
  <div class="card">
    <div class="row"><b>Base URL</b><span class="muted">GET / POST</span></div>
    <pre>{base_url}</pre>
    <div class="muted">Upstream Generator: <code>{GUEST_GEN_API_BASE}</code></div>
  </div>
  <div class="card">
    <b>API Usage</b>
    <pre>{base_url}/gen?region=BD&amp;count=4&amp;prefix=S9X
{base_url}/terget?uid=19404050564&amp;account_name=S9X</pre>
  </div>
  <div class="card">
    <b>Supported Regions</b>
    <div style="margin-top:8px;">{regions_html}</div>
    <hr style="border:none;border-top:1px solid var(--line);margin:14px 0;">
    <div class="row muted">
      <span>Developer: <b>@SABBIR_XYZ10</b></span>
      <span>Channel: <b>t.me/Sabuu_x10</b></span>
    </div>
  </div>
</div>
</body>
</html>"""


@app.get("/gen")
@app.post("/gen")
async def gen_accounts(
    request: Request,
    region: str = Query("BD"),
    count: int = Query(4, ge=1, le=20),
    prefix: str = Query("S9X"),
) -> Dict[str, Any]:
    if not STATE["enabled"]:
        raise HTTPException(status_code=503, detail="API is currently OFF")

    raw_qs = str(request.url.query or "")
    shorthand = None
    if re.search(r"(BD|IND|PK|SG|ID|ME|TH|EU|US|SAC|LK|VN|BR|NA|CIS)=count\d+", raw_qs, re.I):
        shorthand = raw_qs

    accs, note = await generate_named_accounts(
        account_name=prefix,
        count=count,
        region=region,
        shorthand_query=shorthand,
    )
    return {
        "ok": True,
        "upstream": GUEST_GEN_API_BASE,
        "debug": note,
        "region": region.upper(),
        "prefix": prefix,
        "count": len(accs),
        "accounts": [{"uid": a["uid"], "password": a["password"], "name": a["name"]} for a in accs],
    }


@app.get("/terget")
@app.get("/target")
async def terget(
    uid: str = Query(..., min_length=5, max_length=20),
    account_name: str = Query("S9X", min_length=1, max_length=24),
    region: str = Query("BD"),
    batches: int = Query(2, ge=1, le=10),
    format: str = Query("html"),
):
    if not uid.isdigit():
        raise HTTPException(status_code=400, detail="uid must be numeric")
    job = await start_named_four_invite(
        target_uid=int(uid),
        account_name=account_name,
        region=region,
        batches=batches,
    )
    if format.lower() == "json":
        return JSONResponse({"ok": True, "job": job})
    return HTMLResponse(_render_terget_ui(job["job_id"], uid, account_name, region.upper()))


@app.get("/job/{job_id}")
async def get_job(job_id: str) -> Dict[str, Any]:
    job = STATE["active_jobs"].get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="job not found")
    return {"ok": True, "job": job}


@app.post("/toggle")
async def toggle_api(enabled: bool = Query(...)) -> Dict[str, Any]:
    STATE["enabled"] = enabled
    return {"ok": True, "enabled": STATE["enabled"]}


@app.get("/status")
async def status() -> Dict[str, Any]:
    pool: Optional[core.BdTurboProxyPool] = STATE.get("pool")
    return {
        "enabled": STATE["enabled"],
        "upstream_generator": GUEST_GEN_API_BASE,
        "live_proxies": pool.count() if pool else 0,
        "total_generated": STATE["total_generated"],
        "total_sent": STATE["total_sent"],
        "recent_jobs": list(STATE["active_jobs"].values())[-10:],
    }
