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
from fastapi.responses import HTMLResponse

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
        timeout=aiohttp.ClientTimeout(total=15, connect=4.0),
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
    params: Dict[str, Any] = {"region": region_u, "count": count, "prefix": prefix}
    if shorthand_query:
        url = f"{GUEST_GEN_API_BASE}/gen?{shorthand_query}"
        params = {}

    last_note = "no response"
    for method in ("GET", "POST"):
        try:
            async with session.request(
                method,
                url,
                params=params or None,
                json=params if method == "POST" else None,
            ) as resp:
                text = await resp.text()
                if resp.status != 200:
                    last_note = f"{method} HTTP {resp.status}: {text[:120]}"
                    continue
                try:
                    data = json.loads(text)
                except Exception:
                    data = text
                parsed = _extract_accounts_from_payload(data, prefix, region_u)
                if parsed:
                    return parsed[:count], f"{method} OK ({len(parsed)})"
                last_note = f"{method} 200 but unparsed: {text[:120]}"
        except Exception as exc:
            last_note = f"{method} err: {exc}"
    return [], last_note


async def direct_garena_guest_register(
    session: aiohttp.ClientSession,
    pool: core.BdTurboProxyPool,
    label_name: str,
    region: str = "BD",
) -> Optional[Dict[str, Any]]:
    for _ in range(3):
        proxy = await pool.acquire(session)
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
            proxy=proxy,
            timeout_sec=5.5,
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
        if proxy:
            await pool.mark_bad(proxy, hard=True)
    return None


async def generate_named_accounts(
    account_name: str,
    count: int = DEFAULT_COUNT,
    region: str = "BD",
    shorthand_query: Optional[str] = None,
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
        if pool.count() < 10:
            await pool.pre_generate(session, target_live=25)
        need = count - len(guests)
        fb_tasks = [
            asyncio.create_task(direct_garena_guest_register(session, pool, f"{clean_prefix}_{len(guests) + i + 1}", region))
            for i in range(need * 2)
        ]
        for r in await asyncio.gather(*fb_tasks):
            if r and all(x["uid"] != r["uid"] for x in guests):
                guests.append(r)
            if len(guests) >= count:
                break
        source_note += f" + garena_fallback({len(guests)})"

    if not guests:
        return [], source_note

    if pool.count() < 10:
        await pool.pre_generate(session, target_live=25)

    activated: List[Dict[str, Any]] = []
    login_ok = 0
    for g in guests[:count]:
        acc = None
        if g.get("password"):
            acc = await core.activate_bd_account(session, pool, g["uid"], g["password"])
        if acc:
            acc["name"] = g["account_name"]
            acc["region"] = g["region"]
            activated.append(acc)
            login_ok += 1
        else:
            g["account_id"] = g["uid"]
            g["name"] = g["account_name"]
            activated.append(g)

    STATE["total_generated"] += len(activated)
    return activated, f"{source_note}, login_ok={login_ok}/{len(activated)}"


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
        await asyncio.sleep(0.06)

    async with lock:
        sent_counter[0] += local_counter[0]


async def run_named_four_invite(
    target_uid: int,
    account_name: str,
    region: str = "BD",
    batches: int = 2,
    wait_mode: bool = False,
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
        "sent": 0,
        "debug": "",
        "status": "generating_accounts",
        "started_at": int(time.time()),
    }
    STATE["active_jobs"][job_id] = job_info

    async def _worker() -> None:
        try:
            accounts, debug_note = await generate_named_accounts(
                account_name=account_name,
                count=DEFAULT_COUNT,
                region=region,
            )
            job_info["debug"] = debug_note
            job_info["accounts_generated"] = len(accounts)
            job_info["generated_accounts"] = [
                {
                    "uid": a["uid"],
                    "name": a["name"],
                    "account_id": a.get("account_id"),
                    "has_token": bool(a.get("jwt_token")),
                }
                for a in accounts
            ]
            if not accounts:
                job_info["status"] = "failed: no accounts generated"
                return

            login_ready = [a for a in accounts if a.get("jwt_token") and a.get("aes_ak")]
            if not login_ready:
                job_info["status"] = "generated_only: MajorLogin/token failed (check /status debug)"
                return

            job_info["status"] = "sending_invites"
            sent_counter = [0]
            lock = asyncio.Lock()
            await asyncio.gather(
                *(send_from_account(acc, target_uid, batches, sent_counter, lock) for acc in login_ready)
            )
            job_info["sent"] = sent_counter[0]
            STATE["total_sent"] += sent_counter[0]
            job_info["status"] = "completed"
        except Exception as exc:
            job_info["status"] = f"error: {exc}"
        finally:
            job_info["finished_at"] = int(time.time())

    task = asyncio.create_task(_worker())
    if wait_mode:
        await task
        return {"ok": True, "job": job_info}
    return {"ok": True, "queued": True, "job": job_info}


@asynccontextmanager
async def lifespan(app: FastAPI):
    session, pool = await ensure_http_client()
    asyncio.create_task(pool.pre_generate(session, target_live=20))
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
{base_url}/terget?uid=19404050564&amp;account_name=S9X&amp;wait=true</pre>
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
    wait: bool = Query(False),
) -> Dict[str, Any]:
    if not uid.isdigit():
        raise HTTPException(status_code=400, detail="uid must be numeric")
    return await run_named_four_invite(
        target_uid=int(uid),
        account_name=account_name,
        region=region,
        batches=batches,
        wait_mode=wait,
    )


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
