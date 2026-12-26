import asyncio
import base64
import hashlib
import hmac
import json
import os
import random
import re
import shutil
import socket
import ssl
import sys
import time
import uuid
import warnings
from collections import deque
from datetime import datetime, timezone
from typing import Any, Deque, Dict, List, Optional, Set, Tuple

import aiohttp
from Crypto.Cipher import AES
from Crypto.Util.Padding import pad, unpad

warnings.filterwarnings("ignore")

try:
    from aiohttp_socks import ProxyConnector
    _HAS_SOCKS = True
except Exception:
    ProxyConnector = None
    _HAS_SOCKS = False

if sys.platform == "win32":
    os.system("")
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

ANSI_RE = re.compile(r"\x1b\[[0-9;]*m")
JWT_RE = re.compile(rb"eyJ[A-Za-z0-9\-_]+\.[A-Za-z0-9\-_]+\.[A-Za-z0-9\-_]+")
IP_PORT_RE = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}:\d{2,5}\b")

C = {
    "reset": "\033[0m",
    "green": "\033[1;92m",
    "cyan": "\033[1;96m",
    "white": "\033[1;97m",
    "gray": "\033[90m",
}

STEALTH_NAME = "\u0396\u200b\u03a7 \u2726 \u0408\u200b\u0406\u200b\u041d\u200b\u0410\u200bD"

REQUEST_INTERVAL_SEC = 0.35
BATCH_PER_ACCOUNT = 5
ACTIVATION_WORKERS = 16
TARGET_LIVE_PROXIES = 65
PROXY_COOLDOWN_SEC = 0.15
SESSION_TTL_SEC = 5400

REGION = "BD"
LANG = "bn"
TZ_OFF = 21600
BD_LOGIN_BASE = "https://loginbp.ppmainecoonghj.com"
BD_CLIENT_SERVERS = [
    "https://clientbp.ppmainecoonghj.com",
    "https://clientbp.ggblueshark.com",
]
BD_FALLBACK_ONLINE = "202.81.106.63:39698"
BD_IPS = [
    "103.145.210.140",
    "103.191.178.178",
    "103.205.180.12",
    "103.108.144.50",
    "103.112.52.88",
]

GEN_UVER = "2018.4.12f1"
GEN_UA_UNITY = f"UnityPlayer/{GEN_UVER} (UnityWebRequest/1.0, libcurl/8.5.0-DEV)"
GEN_RELEASE_VER = "OB56"
GEN_APP_VER = "1.135.3"
GEN_APP_VER_CODE = "2019121489"
GEN_HKEY = "2ee44819e9b4598845141067b281621874d0d5d7af9d8f7e00c1e54715b7d1e3"
GEN_AKEY = GEN_HKEY.encode("utf-8")

OB56_AES_KEY = base64.b64decode("ND4hP0RNRio0VSs6VCQuNA==")
OB56_AES_IV = base64.b64decode("dHJ1MSplTiF0SUMuYn1qfg==")
OB56_F102 = base64.b64decode("SlIXF1haXwhIUw4XDlgRDRc6XQUIVFxzCRQHahUHUltDa1oBYg==")
OB56_F108 = base64.b64decode(
    "R0dSRQEBAQB0AgAAocAy2pc5/KnUJnWzauLYux62I2Pbnpqs9eMbabukKfGWryqNB/xhMkFxj3thQQn6Otc3907QfYECcZYGq+Sgi5U1tO3ryCDzKnG17GwTaRuV/ybcP8BMe1aWF0O6OYWAzIL+ZTAF9BegWBT02ackpLDIiVTBQcdl3n7kgzz3LbVstlsEFED7yFy5AetqjDkZiWReGCM9QOtIhBHXHNqa8Ce5dG0FqNTq+nN9ud1Kh27ujMtafXaumsPHhqLmAbwOvVBpajSzsODmunS0YIzXOzpROs2p7dwF0j2tdLSEDZnhx6u32IDBUZgGEkumOu2kKlZY5FtzEdWn0OHR4XyVu4PJ8jxtX/oy7yqhMUCEcn//lXBPUZTi95zQLF3VQHox+t5l9TJG1/HyZy662Oy9XO8vVTWPIDB7gGQvK2lLs0u1Gj7r9hX54NyBV/Fa3qT7EYfa6vERQcX0KZvf6/XagC/8qi0sHc2g7Loq8vuVoDqTpgGJUI8dVaPodZ/BLxWJpAvndvlBJQEno6TFDPs8UnIgEYHGFaR5/3OyafTQrUJ+yVef7HFM5Ggh2xKF86psSsCMGNIJ3R22ZcSX8kkm+2P/wpkja8EriwqO7HsC+hvSoNFjtSUgcGqWrtpbcVFErW9DdgrBuOZNVRPE6wp7648fxFrMkqj3zud/7j40EalPuBkhqzR6YShNIDGJlneg7+EaT6QKRuU/89nh4zPeIV7qqxbY8WiFxF8aEc8o1P49CPWNNKCjJrubxDdPxevz+N94FjCwTRBnkTl8JqN/iRrrFyK3LDwheJ8HU9Y9UIsnBdYqS1Zxrvro6QLAQd6gS9v3FSOoW7uzeY4WITMBfUdRZlzR9vOVndXUjXhzVBuMCt5XMelLgXf2sIk="
)
OB56_GLD_F108 = base64.b64decode(
    "R0dSRQEBAQB0AgAACvxSrSjJYjIPwJpQPAIP9BlZKx/1fJSGGGpB9FDYIenNhi2evkYRUcPiM4EU+nE/SJwDPJEUy2c3V5oOOYTZ5T0y7nPaOdH1XVEAqeQMifIPnZ1A/1JL7u7RooGzsPPP/Bzf4t9CfBdLDGgZEEmkVohs3/zsV8DBefhyrKzZePUF2PzzHjnp+wWdcsbkH2efqHjr6avTWNpwDmqe/N6rgJj/aaF8f6679eY0ms+0n67Gm/jzWAimS6HU6071woh8HxKe+B0Au0nfx2QL+ekzx3AtpNzqKtYGmIGQjxjd6hqQqx5tERvXxs7WGR1DTuvj4I6s2tziJGboo8h2BS+jdp1LZvrol/ELusBfj75BGb04ooc5iN6qYbQeuXg/KtdJCICsm9J2+/eW/B8xy/7JyAf+BeG6ADw+8ANreTggYJbJXEdYweTofXHkZ8l8ecZ/PJWOO2e0DaxN7oOnBYprH4HvhR7e0g2RrvWVqYERgq+e0oVjXusL88mzDgsfEOV/9EtW124+VF4/zo95kQXosp8v8bE4I8fTInL6rydVFGZAc3R8KhwMQ7ct2aN8YQ6aPKssmuf3HGDnQU0VTG2k+aYrcVcxzyTH6fSargA+Au3shReleAK2O4vywfywVLD92u7wA7/ZsEJOeyUv34VfEE4960tg/FsTqa9os6Yjh6A4NlBqwUyUOmLhF/JWul5J2r9/EDyzuMJ5rzVdxHGjMMe8pgt8yL7+nHQ6vLYMAMZC9NUZnVLWBZvmIDxHSxkob+sDx/ddGDKUbTfiiTv2mHdN1xLepD6rtOcOx2+jM+lVz8wEvWzpAC0EMRZAKJdu784dlAV4em3gHwRAXbeaZp2u1Q14xLwrfayJ+sxNroYre2pLl5Y0k8sbnDU="
)
OB56_BAK_F102 = base64.b64decode("QlAWEgBdXgBKVw9EXgcWDkpuDwIPXQ99XA98C1NdbQ8CYg==")
OB56_BAK_F108 = base64.b64decode(
    "R0dSRQEBAQB6AgAAz/iDOlvuWQblSRxjjm+hFKdE4+XhMerIIxCnaIR/uDWKgXSJwZRWJaE0RWjHVOrTb4jyUxO1dJ7sqqo6gfkda/Lvq1euxh9FkmGTPUasCDXxVpBoRdK/Cja8Lcv67NUvOYRR8CepYBA8VpKSlsJ5u0KKL7h31RpFOFPaba4Ipc9xd/+ZC3itz44T5Ow3up1lc/P8uzPyTEVc3wYv7D/5wvkg2+xAvSfxcD2/JYxqM1z8xqHaDqbY8TmMPDDLcWZP2lFbgepXS9Xp0X4PSJOh/Lya0Dl0dq4pxhgda9qu9ROd2mEg8juhVlTtu/m2Vq2Ikt6+jiyhS+YMWe+OAq+FIcP8e2ynK+aaASSZKmFJzjcgMQU6DekR0Laf2rXrMRHnvKQhTscMdw3OAlSWcw3g4GdOOpV0hyWWGTs5mqSseKd7qRSZu57d1Q1bt2t07ZuzT/3frRRcqoxifgmxuYRccaOLxLhVHXBqi8t5BqHbRqjii5MRDmSq/hnGX8oihxs0ehuxJ07zSqPcpaE1OAOZaZcAI1ZZaEcPAhYn+EBi6NaoalJ/1h6L8OX+anaga/M49DaasOvh8ZaNgUztdQTMx/5q+Gux6zouJD7e3DjXK0G0FMOYUA0xMhR7mRxYnNEJax09d3ws+ugHbwROGBLN/GRa9O6sqlfryGNq5TkMUrcgZ1TtVnS5TN8SSHj1ZoLPwQtMnCaVp0r7Y6R7EGrXZojPk2VU2dyjvPINo8X1KELcdEnDLEMju3SHU+tYOTA8SC47JUcatPdcUHNUpHjx8MbKtgHU5jZTxbx1bdXNaH1HsIJb2gtyj67zap22DNLo4t/gAalPxfd3MRfBPKfZfqNXjvOTPObbj1OUZlrr69TqNLfgCXRFGSVdoY4OjBHNPlQ="
)

BANNERS = [
    902000126, 902000154, 902000003, 902027018, 902027027, 902039014,
    902040027, 902042011, 902048021, 902048018, 902000027, 902000078,
    902055006, 902055003,
]
BADGE_VALUE = 1048576

CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
ACCOUNT_FILE = os.path.join(CURRENT_DIR, "account.txt")
PROXY_INPUT_FILE = os.path.join(CURRENT_DIR, "proxy.txt")
LIVE_PROXY_FILE = os.path.join(CURRENT_DIR, "live_proxy.txt")
SESSION_CACHE_FILE = os.path.join(CURRENT_DIR, "zx_bd_sessions.json")


def clr(text: str, color: str) -> str:
    return f"{C.get(color, '')}{text}{C['reset']}"


def _box_w() -> int:
    try:
        cols = shutil.get_terminal_size((46, 24)).columns
    except Exception:
        cols = 46
    return max(34, min(cols - 2, 52))


def _vlen(text: str) -> int:
    return len(ANSI_RE.sub("", text))


def _fit(text: str, width: int) -> str:
    if _vlen(text) <= width:
        return text
    plain = ANSI_RE.sub("", text)
    return plain[: max(1, width - 1)] + "…"


def _btop(title: str, w: int) -> str:
    g, r = C["green"], C["reset"]
    lbl = f" {title} "
    rem = max(0, w - _vlen(lbl) - 2)
    return f"{g}╭──{r}{lbl}{g}{'─' * rem}╮{r}"


def _brow(content: str, w: int) -> str:
    g, r = C["green"], C["reset"]
    ct = _fit(content, w)
    return f"{g}│{r}{ct}{' ' * max(0, w - _vlen(ct))}{g}│{r}"


def _bbot(w: int) -> str:
    return f"{C['green']}╰{'─' * w}╯{C['reset']}"


def _clear() -> None:
    try:
        os.system("cls" if sys.platform == "win32" else "clear")
    except Exception:
        pass


def log_ok(msg: str) -> None:
    ts = time.strftime("%H:%M:%S")
    print(f"{C['gray']}[{ts}]{C['reset']} {C['green']}✓{C['reset']} {C['green']}{msg}{C['reset']}", flush=True)


def status_line(msg: str) -> None:
    sys.stdout.write(f"\r\033[K  {C['cyan']}›{C['reset']} {C['white']}{msg}{C['reset']}")
    sys.stdout.flush()


def render_banner(status: str = "BD TURBO", clear: bool = True) -> None:
    if clear:
        _clear()
    w = _box_w()
    print()
    print(_btop(clr("ZX JIHAD · BD TURBO REQ", "white"), w))
    if w >= 44:
        print(_brow(f"  {clr('███████╗██╗  ██╗', 'green')}  {clr('Z X   J I H A D', 'white')}", w))
        print(_brow(f"  {clr('╚══███╔╝╚██╗██╔╝', 'green')}  {clr('──────────────────', 'gray')}", w))
        print(_brow(f"  {clr('  ███╔╝  ╚███╔╝ ', 'green')}  {clr('SERVER :', 'gray')} {clr('BD ONLY', 'cyan')}", w))
        print(_brow(f"  {clr(' ███╔╝   ██╔██╗ ', 'green')}  {clr('STATUS :', 'gray')} {clr(status, 'green')}", w))
        print(_brow(f"  {clr('███████╗██╔╝ ██╗', 'green')}  {clr('SPEED  :', 'gray')} {clr('0.35s + PRE-TCP', 'white')}", w))
    else:
        print(_brow(f"  {clr('▀█ █▄█', 'green')} {clr('ZX JIHAD', 'white')} {clr('BD', 'cyan')}", w))
        print(_brow(f"  {clr('█▄ █ █', 'green')} {clr(status, 'green')}", w))
    print(_bbot(w))


def _ssl_ctx() -> ssl.SSLContext:
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    return ctx


def _is_socks(px: Optional[str]) -> bool:
    return bool(px and px.lower().startswith(("socks4://", "socks5://")))


def normalize_proxy(raw: str) -> Optional[str]:
    line = (raw or "").strip()
    if not line or line.startswith(("#", "//")):
        return None
    p = line.split()[0].strip().rstrip(",")
    low = p.lower()
    if low.startswith(("http://", "https://", "socks5://", "socks4://", "socks5h://", "socks4a://")):
        p = p.replace("socks5h://", "socks5://").replace("socks4a://", "socks4://")
        if _is_socks(p) and not _HAS_SOCKS:
            return None
        return p
    parts = p.split(":")
    if len(parts) == 4 and parts[1].isdigit():
        return f"http://{parts[2]}:{parts[3]}@{parts[0]}:{parts[1]}"
    if len(parts) == 2 and parts[1].isdigit():
        return f"http://{parts[0]}:{parts[1]}"
    return None


def _host_port(px: str) -> Tuple[str, int]:
    try:
        s = px.split("://", 1)[-1]
        if "@" in s:
            s = s.rsplit("@", 1)[1]
        h, p = s.rsplit(":", 1)
        return h.strip(), int(p.strip())
    except Exception:
        return "", 0


async def _http(
    session: aiohttp.ClientSession,
    method: str,
    url: str,
    headers: Optional[Dict[str, str]] = None,
    data: Optional[Any] = None,
    proxy: Optional[str] = None,
    timeout_sec: float = 6.0,
) -> Tuple[int, bytes]:
    tm = aiohttp.ClientTimeout(total=timeout_sec, connect=min(2.5, timeout_sec))
    try:
        if _is_socks(proxy):
            if not _HAS_SOCKS or ProxyConnector is None:
                return 0, b""
            conn = ProxyConnector.from_url(proxy, ssl=_ssl_ctx(), rdns=True)
            async with aiohttp.ClientSession(connector=conn, timeout=tm) as s:
                async with s.request(method, url, headers=headers, data=data) as r:
                    return r.status, await r.read()
        async with session.request(method, url, headers=headers, data=data, proxy=proxy, timeout=tm) as r:
            return r.status, await r.read()
    except Exception:
        return 0, b""


class BdTurboProxyPool:
    def __init__(self) -> None:
        self.live: Deque[str] = deque()
        self.live_set: Set[str] = set()
        self.bad_set: Set[str] = set()
        self.last_used: Dict[str, float] = {}
        self.fail_counts: Dict[str, int] = {}
        self.lock = asyncio.Lock()
        self.refill_lock = asyncio.Lock()
        self.last_refill = 0.0

    def _read_file_proxies(self, path: str) -> List[str]:
        out: List[str] = []
        if not os.path.isfile(path):
            return out
        try:
            with open(path, "r", encoding="utf-8", errors="ignore") as f:
                for line in f:
                    n = normalize_proxy(line)
                    if n and n not in self.bad_set and n not in out:
                        out.append(n)
        except Exception:
            pass
        return out

    def _save_live(self) -> None:
        try:
            items = list(self.live)
            if items:
                with open(LIVE_PROXY_FILE, "w", encoding="utf-8") as f:
                    f.write("\n".join(items[:150]) + "\n")
        except Exception:
            pass

    async def _scrape_all(self, session: aiohttp.ClientSession) -> List[str]:
        local_user = self._read_file_proxies(PROXY_INPUT_FILE)
        local_cached = self._read_file_proxies(LIVE_PROXY_FILE)

        srcs: List[Tuple[str, str]] = [
            ("http", "https://api.proxyscrape.com/v2/?request=displayproxies&protocol=http&timeout=2500&country=all&ssl=yes"),
            ("http", "https://api.proxyscrape.com/v2/?request=displayproxies&protocol=http&timeout=3000&country=BD,SG,ID,MY,TH,VN&ssl=yes"),
            ("http", "https://raw.githubusercontent.com/TheSpeedX/PROXY-List/master/http.txt"),
            ("http", "https://raw.githubusercontent.com/monosans/proxy-list/main/proxies/http.txt"),
            ("http", "https://raw.githubusercontent.com/proxifly/free-proxy-list/main/proxies/protocols/http/data.txt"),
            ("http", "https://raw.githubusercontent.com/vakhov/fresh-proxy-list/master/http.txt"),
            ("http", "https://raw.githubusercontent.com/clarketm/proxy-list/master/proxy-list-raw.txt"),
            ("http", "https://raw.githubusercontent.com/jetkai/proxy-list/main/online-proxies/txt/proxies-http.txt"),
            ("http", "https://raw.githubusercontent.com/roosterkid/openproxylist/main/HTTPS_RAW.txt"),
            ("http", "https://raw.githubusercontent.com/MuRongPIG/Proxy-Master/main/http.txt"),
        ]
        if _HAS_SOCKS:
            srcs.extend([
                ("socks5", "https://api.proxyscrape.com/v2/?request=displayproxies&protocol=socks5&timeout=2500&country=all"),
                ("socks5", "https://raw.githubusercontent.com/TheSpeedX/PROXY-List/master/socks5.txt"),
                ("socks5", "https://raw.githubusercontent.com/monosans/proxy-list/main/proxies/socks5.txt"),
                ("socks5", "https://raw.githubusercontent.com/vakhov/fresh-proxy-list/master/socks5.txt"),
                ("socks5", "https://raw.githubusercontent.com/hookzof/socks5_list/master/proxy.txt"),
                ("socks5", "https://raw.githubusercontent.com/MuRongPIG/Proxy-Master/main/socks5.txt"),
            ])

        async def _pull(proto: str, url: str) -> List[str]:
            st, buf = await _http(session, "GET", url, headers={"User-Agent": "ZX-BD/4.0"}, timeout_sec=2.6)
            if st != 200 or not buf:
                return []
            pfx = "socks5://" if proto == "socks5" else "http://"
            found = IP_PORT_RE.findall(buf.decode("utf-8", errors="ignore"))
            random.shuffle(found)
            return [f"{pfx}{m}" for m in found[:220]]

        scraped: List[str] = []
        try:
            results = await asyncio.wait_for(
                asyncio.gather(*(_pull(p, u) for p, u in srcs), return_exceptions=True),
                timeout=3.2,
            )
            for res in results:
                if isinstance(res, list):
                    scraped.extend(res)
        except asyncio.TimeoutError:
            pass

        random.shuffle(scraped)
        merged: List[str] = []
        seen: Set[str] = set()
        for px in local_user + local_cached + scraped:
            if px not in seen and px not in self.bad_set and px not in self.live_set:
                seen.add(px)
                merged.append(px)
        return merged

    async def _tcp_check(self, px: str, sem: asyncio.Semaphore) -> Optional[Tuple[float, str]]:
        h, p = _host_port(px)
        if not h or p <= 0:
            return None
        async with sem:
            t0 = time.monotonic()
            w = None
            try:
                _, w = await asyncio.wait_for(asyncio.open_connection(h, p), timeout=0.65)
                return (time.monotonic() - t0, px)
            except Exception:
                return None
            finally:
                if w is not None:
                    try:
                        w.close()
                    except Exception:
                        pass

    async def _garena_probe(self, session: aiohttp.ClientSession, sem: asyncio.Semaphore, px: str) -> Optional[Tuple[float, str]]:
        async with sem:
            t0 = time.monotonic()
            st, buf = await _http(
                session,
                "POST",
                "https://100067.connect.garena.com/api/v2/oauth/guest:register",
                headers={
                    "User-Agent": "GarenaMSDK/4.0.44",
                    "Accept": "application/json",
                    "Content-Type": "application/json; charset=utf-8",
                    "Host": "100067.connect.garena.com",
                },
                data=b"{}",
                proxy=px,
                timeout_sec=2.1,
            )
            if st in (0, 403, 407, 429, 502, 503, 504):
                return None
            txt = buf.decode("utf-8", errors="ignore").strip()
            if txt and not txt.startswith("<") and (txt.startswith("{") or st in (400, 401)):
                return (time.monotonic() - t0, px)
            return None

    async def pre_generate(self, session: aiohttp.ClientSession, target_live: int = TARGET_LIVE_PROXIES, on_progress=None) -> int:
        async with self.refill_lock:
            if len(self.live) >= target_live:
                return len(self.live)
            now = time.monotonic()
            if now - self.last_refill < 2.0 and len(self.live) >= 12:
                return len(self.live)
            self.last_refill = now

            candidates = await self._scrape_all(session)
            if not candidates:
                return len(self.live)

            sample = candidates[:750]
            t0 = time.monotonic()
            tcp_sem = asyncio.Semaphore(280)
            tcp_tasks = [asyncio.create_task(self._tcp_check(px, tcp_sem)) for px in sample]
            tcp_alive: List[Tuple[float, str]] = []
            try:
                for fut in asyncio.as_completed(tcp_tasks):
                    if time.monotonic() - t0 >= 1.6:
                        break
                    try:
                        r = await asyncio.wait_for(fut, timeout=0.70)
                    except Exception:
                        r = None
                    if r is not None:
                        tcp_alive.append(r)
                        if len(tcp_alive) >= 180:
                            break
            finally:
                for t in tcp_tasks:
                    if not t.done():
                        t.cancel()
                await asyncio.gather(*tcp_tasks, return_exceptions=True)

            if not tcp_alive:
                return len(self.live)

            tcp_alive.sort(key=lambda x: x[0])
            probe_sem = asyncio.Semaphore(80)
            probe_tasks = [asyncio.create_task(self._garena_probe(session, probe_sem, px)) for _, px in tcp_alive[:180]]
            verified: List[Tuple[float, str]] = []
            try:
                for fut in asyncio.as_completed(probe_tasks):
                    if time.monotonic() - t0 >= 4.8:
                        break
                    try:
                        r = await asyncio.wait_for(fut, timeout=2.2)
                    except Exception:
                        r = None
                    if r is not None:
                        verified.append(r)
                        if on_progress is not None:
                            on_progress(len(self.live) + len(verified))
                        if len(verified) >= target_live:
                            break
            finally:
                for t in probe_tasks:
                    if not t.done():
                        t.cancel()
                await asyncio.gather(*probe_tasks, return_exceptions=True)

            verified.sort(key=lambda x: x[0])
            async with self.lock:
                for _, px in verified:
                    if px not in self.live_set and px not in self.bad_set:
                        self.live.append(px)
                        self.live_set.add(px)
                self._save_live()
                return len(self.live)

    async def acquire(self, session: aiohttp.ClientSession) -> Optional[str]:
        for _ in range(2):
            chosen: Optional[str] = None
            wait_s = 0.0
            async with self.lock:
                if self.live:
                    now = time.monotonic()
                    px = self.live.popleft()
                    self.live.append(px)
                    gap = now - self.last_used.get(px, 0.0)
                    if gap < PROXY_COOLDOWN_SEC:
                        wait_s = PROXY_COOLDOWN_SEC - gap
                    self.last_used[px] = now + wait_s
                    chosen = px
            if chosen:
                if wait_s > 0:
                    await asyncio.sleep(wait_s)
                return chosen
            await self.pre_generate(session, target_live=40)
        return None

    async def mark_good(self, px: Optional[str]) -> None:
        if not px:
            return
        async with self.lock:
            self.fail_counts[px] = 0

    async def mark_bad(self, px: Optional[str], hard: bool = False) -> None:
        if not px:
            return
        async with self.lock:
            cnt = self.fail_counts.get(px, 0) + (2 if hard else 1)
            self.fail_counts[px] = cnt
            if cnt >= 2:
                self.bad_set.add(px)
                if px in self.live_set:
                    self.live_set.discard(px)
                    try:
                        self.live.remove(px)
                    except ValueError:
                        pass

    def count(self) -> int:
        return len(self.live)


def load_accounts_from_txt(filepath: str = ACCOUNT_FILE) -> List[Dict[str, str]]:
    candidates = [filepath]
    if filepath == ACCOUNT_FILE:
        for alt in ("accounts.txt", "account.json", "accounts.json"):
            p = os.path.join(CURRENT_DIR, alt)
            if p not in candidates:
                candidates.append(p)

    target = next((p for p in candidates if os.path.isfile(p) and os.path.getsize(p) > 0), "")
    if not target:
        return []

    raw = open(target, "r", encoding="utf-8", errors="ignore").read().strip()
    if not raw:
        return []

    out: List[Dict[str, str]] = []
    seen: Set[str] = set()

    def _add(u: str, p: str) -> None:
        u_c = str(u or "").strip()
        p_c = str(p or "").strip()
        if u_c.isdigit() and len(u_c) >= 5 and len(p_c) >= 4 and u_c not in seen:
            seen.add(u_c)
            out.append({"uid": u_c, "password": p_c})

    if raw.startswith(("[", "{")):
        try:
            data = json.loads(raw)
            items = data if isinstance(data, list) else (data.get("accounts") if isinstance(data.get("accounts"), list) else [data])
            for row in items:
                if isinstance(row, dict):
                    _add(row.get("uid") or row.get("guest_uid") or "", row.get("password") or row.get("pass") or "")
            if out:
                return out
        except Exception:
            pass

    for line in raw.splitlines():
        s = line.strip()
        if not s or s.startswith(("#", "//")):
            continue
        if s.startswith("{") and s.endswith("}"):
            try:
                row = json.loads(s)
                if isinstance(row, dict):
                    _add(row.get("uid") or row.get("guest_uid") or "", row.get("password") or row.get("pass") or "")
                    continue
            except Exception:
                pass
        parts = [x.strip() for x in re.split(r"[:|,\s]+", s) if x.strip()]
        if len(parts) >= 2:
            _add(parts[0], parts[1])
    return out


def load_session_cache(cache_path: str = SESSION_CACHE_FILE) -> Dict[str, Dict[str, Any]]:
    if not os.path.isfile(cache_path):
        return {}
    try:
        raw = json.load(open(cache_path, "r", encoding="utf-8"))
        if not isinstance(raw, dict):
            return {}
        now = time.time()
        valid: Dict[str, Dict[str, Any]] = {}
        for uid, rec in raw.items():
            if not isinstance(rec, dict):
                continue
            if now - float(rec.get("saved_at", 0)) > SESSION_TTL_SEC:
                continue
            if rec.get("jwt_token") and rec.get("account_id") and rec.get("aes_ak_hex") and rec.get("iv_i_hex"):
                valid[str(uid)] = {
                    "uid": str(uid),
                    "password": str(rec.get("password") or ""),
                    "account_id": str(rec["account_id"]),
                    "name": str(rec.get("name") or f"ZX{str(rec['account_id'])[-4:]}"),
                    "functional_addrs": str(rec.get("functional_addrs") or BD_FALLBACK_ONLINE),
                    "server_time": int(rec.get("server_time") or int(now)),
                    "aes_ak": bytes.fromhex(rec["aes_ak_hex"]),
                    "iv_i": bytes.fromhex(rec["iv_i_hex"]),
                    "jwt_token": str(rec["jwt_token"]),
                    "saved_at": float(rec.get("saved_at", now)),
                }
        return valid
    except Exception:
        return {}


def save_session_cache(accounts: List[Dict[str, Any]], cache_path: str = SESSION_CACHE_FILE) -> None:
    try:
        blob: Dict[str, Dict[str, Any]] = {}
        now = time.time()
        for acc in accounts:
            uid = str(acc.get("uid") or "")
            if not uid or not acc.get("jwt_token"):
                continue
            ak = acc["aes_ak"].hex() if isinstance(acc["aes_ak"], (bytes, bytearray)) else str(acc["aes_ak"])
            iv = acc["iv_i"].hex() if isinstance(acc["iv_i"], (bytes, bytearray)) else str(acc["iv_i"])
            blob[uid] = {
                "uid": uid,
                "password": str(acc.get("password") or ""),
                "account_id": str(acc["account_id"]),
                "name": str(acc.get("name") or ""),
                "functional_addrs": str(acc.get("functional_addrs") or BD_FALLBACK_ONLINE),
                "server_time": int(acc.get("server_time") or int(now)),
                "aes_ak_hex": ak,
                "iv_i_hex": iv,
                "jwt_token": str(acc["jwt_token"]),
                "saved_at": float(acc.get("saved_at", now)),
            }
        tmp = cache_path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(blob, f, separators=(",", ":"))
        os.replace(tmp, cache_path)
    except Exception:
        pass


def _aes_enc(data: bytes, key: bytes = OB56_AES_KEY, iv: bytes = OB56_AES_IV) -> bytes:
    return AES.new(key, AES.MODE_CBC, iv).encrypt(pad(data, AES.block_size))


def _varint(n: int) -> bytes:
    n = int(n) & 0xFFFFFFFFFFFFFFFF
    out = bytearray()
    while True:
        b = n & 0x7F
        n >>= 7
        out.append(b | 0x80 if n else b)
        if not n:
            break
    return bytes(out)


def _proto(fields: Dict[int, Any]) -> bytes:
    out = bytearray()
    for k in sorted(int(x) for x in fields):
        v = fields[k]
        if v is None:
            continue
        if isinstance(v, bool):
            out.extend(_varint((k << 3) | 0) + _varint(1 if v else 0))
        elif isinstance(v, int):
            out.extend(_varint((k << 3) | 0) + _varint(v))
        elif isinstance(v, (str, bytes, bytearray)):
            b = v.encode("utf-8") if isinstance(v, str) else bytes(v)
            out.extend(_varint((k << 3) | 2) + _varint(len(b)) + b)
        elif isinstance(v, dict):
            nb = _proto(v)
            out.extend(_varint((k << 3) | 2) + _varint(len(nb)) + nb)
    return bytes(out)


def _read_vi(buf: bytes, pos: int) -> Tuple[Optional[int], int]:
    val = shift = 0
    n = len(buf)
    while pos < n:
        b = buf[pos]
        pos += 1
        val |= (b & 0x7F) << shift
        if not (b & 0x80):
            return val, pos
        shift += 7
        if shift > 63:
            return None, pos
    return None, pos


def _parse_pb_loose(buf: bytes) -> Tuple[Dict[int, Any], Dict[int, bytes]]:
    out: Dict[int, Any] = {}
    raw_map: Dict[int, bytes] = {}
    pos = 0
    n = len(buf)
    while pos < n:
        key, pos = _read_vi(buf, pos)
        if not key:
            break
        fn, wt = key >> 3, key & 7
        if fn == 0:
            break
        if wt == 0:
            v, pos = _read_vi(buf, pos)
            if v is None:
                break
            out[fn] = v
        elif wt == 2:
            ln, pos = _read_vi(buf, pos)
            if ln is None or ln < 0 or pos + ln > n:
                break
            raw = buf[pos : pos + ln]
            pos += ln
            raw_map[fn] = raw
            try:
                s = raw.decode("utf-8")
                out[fn] = s if "\ufffd" not in s else raw.hex()
            except Exception:
                out[fn] = raw.hex()
        elif wt == 5:
            pos += 4
        elif wt == 1:
            pos += 8
        else:
            break
    return out, raw_map


def _parse_resp(raw: bytes) -> Tuple[Dict[int, Any], Dict[int, bytes]]:
    if not raw:
        return {}, {}
    cands = [raw]
    if len(raw) % 16 == 0 and len(raw) >= 16:
        try:
            dec = unpad(AES.new(OB56_AES_KEY, AES.MODE_CBC, OB56_AES_IV).decrypt(raw), AES.block_size)
            if dec:
                cands.insert(0, dec)
        except Exception:
            pass
    best_t, best_r = {}, {}
    for buf in cands:
        for off in (0, 64, 48, 32, 80, 16, 8):
            if off >= len(buf):
                continue
            t, r = _parse_pb_loose(buf[off:])
            if (8 in t or 1 in t or 4 in t) and len(t) >= len(best_t):
                best_t, best_r = t, r
                if 8 in t and 22 in r and 23 in r:
                    return best_t, best_r
    return best_t, best_r


def _jwt_info(tok: str) -> Dict[str, Any]:
    try:
        p = tok.split(".")[1]
        return json.loads(base64.urlsafe_b64decode(p + "=" * (-len(p) % 4)).decode("utf-8"))
    except Exception:
        return {}


def _find_jwt(raw: bytes) -> str:
    m = JWT_RE.search(raw or b"")
    if m:
        return m.group(0).decode("utf-8", errors="ignore")
    if raw and len(raw) % 16 == 0:
        try:
            dec = unpad(AES.new(OB56_AES_KEY, AES.MODE_CBC, OB56_AES_IV).decrypt(raw), AES.block_size)
            m2 = JWT_RE.search(dec)
            if m2:
                return m2.group(0).decode("utf-8", errors="ignore")
        except Exception:
            pass
    return ""


def _bd_login_fields(
    dev_uuid: str,
    ip: str,
    sync_str: str,
    open_id: str,
    access_token: str,
    use_bak: bool = False,
    for_gld: bool = False,
) -> Dict[int, Any]:
    lib_p = "/data/app/com.dts.freefireth-luEmAzOfnaLrcevaINXDzw==/lib/arm64"
    apk_p = "2005116b63d621a3d42d55a46afff998|/data/app/com.dts.freefireth-luEmAzOfnaLrcevaINXDzw==/base.apk"
    hf_106 = "https://dl-bs.ggpolarbear.com/live/ABHotUpdates/|https://core-bs.ggpolarbear.com/live/ABHotUpdates/|6a424c8e961f5b2ca2bb70259b5a2685"

    if use_bak:
        f: Dict[int, Any] = {
            3: sync_str, 4: "free fire", 5: 1, 7: GEN_APP_VER,
            8: "Android OS 13 / API-33 (TP1A.220624.014)", 9: "Handheld",
            10: "WIFI", 11: "WIFI", 12: 1610, 13: 720, 14: "272",
            15: "ARM64 FP ASIMD AES | 5606 | 8", 16: 7659, 17: "Adreno (TM) 610",
            18: "OpenGL ES 3.2 V@0615.98 (GIT@0c393b63cf, I94e2bd5684, 1746191168) (Date:05/02/25)",
            19: f"Google|{dev_uuid}", 20: ip, 21: "en", 22: open_id, 23: "4",
            24: "Handheld", 25: "samsung SM-A155F", 26: REGION, 29: access_token,
            30: 1, 41: "WIFI", 42: "WIFI", 57: "7428b253defc164018c604a1ebbfebdf",
            60: 105308, 61: 71075, 62: 2425, 64: 71203, 65: 105308, 66: 71203, 67: 105308,
            73: 2, 74: lib_p, 76: 1, 77: apk_p, 78: 3, 79: 2, 81: "64",
            83: GEN_APP_VER_CODE, 85: 3, 86: "OpenGLES2", 87: 4095, 88: 4,
            92: 10123, 93: "android",
            94: "KqsHT60SZJ2vbUIUIKXlL1vAhOPCowY+c96F3FQ1xVV6FLAULrqvG8rcurMU2tygUYH9ae+rcUYyH9rNoJ/pdHo7KP0=",
            95: 21111207, 96: '{"cur_rate":null,"support_etc2":false}', 97: 1,
            99: "0" if for_gld else "4", 100: "4", 102: OB56_BAK_F102, 104: 49863,
            105: 1, 106: hf_106, 107: "1.108e74e66cea27d2", 108: OB56_BAK_F108,
        }
    else:
        f = {
            3: sync_str, 4: "free fire", 5: 1, 7: GEN_APP_VER,
            8: "Android OS 9 / API-28 (TP1A.220624.014/S908EXXS2BWA2)", 9: "Handheld",
            10: "AT&T", 11: "WIFI", 12: 1280, 13: 720, 14: "240",
            15: "ARMv7 VFPv3 NEON | 2000 | 2", 16: 2998, 17: "Adreno (TM) 540",
            18: "OpenGL ES 3.2 (4.5.0 NVIDIA 560.94)", 19: f"Google|{dev_uuid}",
            20: ip, 21: "en", 22: open_id, 23: "4", 24: "Handheld",
            25: "samsung SM-S908E", 26: REGION, 29: access_token, 30: 1,
            41: "AT&T", 42: "WIFI", 57: "7428b253defc164018c604a1ebbfebdf",
            60: 128886, 61: 113791, 62: 7998, 63: 5785, 64: 120361, 65: 128886, 66: 120361, 67: 128886,
            73: 1, 74: lib_p, 76: 1, 77: apk_p, 78: 3, 79: 2, 81: "64",
            83: GEN_APP_VER_CODE, 85: 3, 86: "OpenGLES2", 87: 4095, 88: 4,
            92: 9622, 93: "android",
            94: "KqsHT1hO1xhyQE4gOz5eq2jezkBXoumfV0v2eLvK19diMOQRnISUlcWJWKey66B09v/TlkvzDswFhx5cm+ApsbUHZxg=",
            95: 61111207, 96: '{"cur_rate":null,"support_etc2":false}', 97: 1, 98: 1,
            99: "0" if for_gld else "4", 100: "4", 102: OB56_F102, 104: 66549,
            105: 1, 106: hf_106, 107: "1.d730388340c30660",
            108: OB56_GLD_F108 if for_gld else OB56_F108,
        }
    if for_gld:
        f[90] = "Dhaka"
        f[91] = "C"
        f[103] = 1
    return f


async def _grant_guest_token(
    session: aiohttp.ClientSession,
    uid: str,
    password: str,
    dev_uuid: str,
    ua: str,
    proxy: Optional[str],
) -> Tuple[str, str, int]:
    if len(password) <= 24:
        body = {
            "client_id": 100067,
            "client_secret": GEN_HKEY,
            "client_type": 2,
            "device_id": f"02-{dev_uuid}",
            "password": str(password),
            "response_type": "token",
            "uid": int(uid),
        }
        raw = json.dumps(body, separators=(",", ":"))
        sig = hmac.new(GEN_AKEY, raw.encode("utf-8"), hashlib.sha256).hexdigest()
        hdrs = {
            "User-Agent": ua,
            "Authorization": f"Signature {sig}",
            "Accept": "application/json",
            "Accept-Encoding": "gzip",
            "Content-Type": "application/json; charset=utf-8",
            "Host": "100067.connect.garena.com",
        }
        st2, buf2 = await _http(
            session,
            "POST",
            "https://100067.connect.garena.com/api/v2/oauth/guest/token:grant",
            headers=hdrs,
            data=raw.encode("utf-8"),
            proxy=proxy,
            timeout_sec=5.5,
        )
        if st2 == 200 and buf2:
            try:
                j2 = json.loads(buf2.decode("utf-8", errors="ignore"))
                td = j2.get("data") if isinstance(j2, dict) and isinstance(j2.get("data"), dict) else (j2 if isinstance(j2, dict) else {})
                oid = str(td.get("open_id") or "")
                tok = str(td.get("access_token") or "")
                if oid and tok:
                    return oid, tok, 200
            except Exception:
                pass
        if st2 in (0, 403, 407, 429, 502, 503, 504):
            return "", "", st2

    form_hdrs = {
        "Host": "100067.connect.garena.com",
        "User-Agent": "Dalvik/2.1.0 (Linux; U; Android 13; SM-A155F)",
        "Content-Type": "application/x-www-form-urlencoded",
        "Accept-Encoding": "gzip, deflate",
    }
    form_body = (
        f"uid={uid}&password={password}&response_type=token"
        f"&client_type=2&client_secret={GEN_HKEY}&client_id=100067"
    ).encode("utf-8")
    st1, buf1 = await _http(
        session,
        "POST",
        "https://100067.connect.garena.com/oauth/guest/token/grant",
        headers=form_hdrs,
        data=form_body,
        proxy=proxy,
        timeout_sec=5.5,
    )
    if st1 == 200 and buf1:
        try:
            j = json.loads(buf1.decode("utf-8", errors="ignore"))
            if isinstance(j, dict):
                oid = str(j.get("open_id") or "")
                tok = str(j.get("access_token") or "")
                if oid and tok:
                    return oid, tok, 200
        except Exception:
            pass
    return "", "", st1


async def activate_bd_account(
    session: aiohttp.ClientSession,
    pool: BdTurboProxyPool,
    uid: str,
    password: str,
) -> Optional[Dict[str, Any]]:
    dev_uuid = str(uuid.uuid4())
    ip = random.choice(BD_IPS)
    ua = f"GarenaMSDK/4.0.44(samsung SM-A155F;Android 13;{LANG};BD;app {GEN_APP_VER} {GEN_APP_VER_CODE};)"
    login_host = BD_LOGIN_BASE.replace("https://", "").split("/")[0]

    for _ in range(5):
        proxy = await pool.acquire(session)
        if proxy is None:
            await asyncio.sleep(0.25)
            continue

        open_id, access_token, st_tok = await _grant_guest_token(session, uid, password, dev_uuid, ua, proxy)
        if not open_id or not access_token:
            if st_tok in (0, 403, 407, 429, 502, 503, 504):
                await pool.mark_bad(proxy, hard=True)
                continue
            return None

        for use_bak in (False, True):
            def _hdr(ts_v: int, auth_v: str = "Bearer", host_v: str = login_host) -> Dict[str, str]:
                return {
                    "Accept": "*/*",
                    "Accept-Encoding": "deflate, gzip",
                    "Authorization": auth_v,
                    "Content-Type": "application/x-www-form-urlencoded",
                    "Host": host_v,
                    "ReleaseVersion": GEN_RELEASE_VER,
                    "User-Agent": GEN_UA_UNITY,
                    "X-GA": "v1 1",
                    "X-GA-SV": str(ts_v),
                    "X-Unity-Version": GEN_UVER,
                }

            ts_now = int(datetime.now(timezone.utc).timestamp())
            s_str = datetime.fromtimestamp(ts_now + TZ_OFF, timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
            ml_body = _aes_enc(_proto(_bd_login_fields(dev_uuid, ip, s_str, open_id, access_token, use_bak=use_bak, for_gld=False)))
            st_ml, ml_buf = await _http(session, "POST", f"{BD_LOGIN_BASE}/MajorLogin", headers=_hdr(ts_now), data=ml_body, proxy=proxy, timeout_sec=6.5)
            if st_ml in (0, 403, 407, 429, 502, 503, 504):
                await pool.mark_bad(proxy, hard=True)
                break
            if st_ml != 200 or not ml_buf:
                continue

            tree, rmap = _parse_resp(ml_buf)
            jwt_tok = tree.get(8) if isinstance(tree.get(8), str) else _find_jwt(ml_buf)
            if not jwt_tok:
                continue

            meta = _jwt_info(jwt_tok)
            aid = str(meta.get("account_id") or tree.get(1) or "").strip()
            if not aid.isdigit():
                continue

            raw_srv = tree.get(10) if isinstance(tree.get(10), str) else ""
            aes_k = rmap.get(22) if len(rmap.get(22, b"")) == 16 else OB56_AES_KEY
            aes_v = rmap.get(23) if len(rmap.get(23, b"")) == 16 else OB56_AES_IV
            srv_time = tree.get(21) if isinstance(tree.get(21), int) else int(time.time())

            c_urls = []
            if raw_srv.startswith("http"):
                c_urls.append(raw_srv.rstrip("/"))
            for u in BD_CLIENT_SERVERS:
                if u not in c_urls:
                    c_urls.append(u)

            func_addr = BD_FALLBACK_ONLINE
            nick = f"ZX{aid[-4:]}"
            g_ts = int(datetime.now(timezone.utc).timestamp())
            g_str = datetime.fromtimestamp(g_ts + TZ_OFF, timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
            g_body = _aes_enc(_proto(_bd_login_fields(dev_uuid, ip, g_str, open_id, access_token, use_bak=use_bak, for_gld=True)))

            for cu in c_urls:
                chost = cu.replace("https://", "").split("/")[0]
                st_g, g_buf = await _http(session, "POST", f"{cu}/GetLoginData", headers=_hdr(g_ts, f"Bearer {jwt_tok}", chost), data=g_body, proxy=proxy, timeout_sec=6.0)
                if st_g != 200 or not g_buf:
                    px2 = await pool.acquire(session)
                    if px2:
                        st_g, g_buf = await _http(session, "POST", f"{cu}/GetLoginData", headers=_hdr(g_ts, f"Bearer {jwt_tok}", chost), data=g_body, proxy=px2, timeout_sec=6.0)
                if st_g == 200 and g_buf:
                    gt, _ = _parse_resp(g_buf)
                    if isinstance(gt.get(4), str) and gt[4]:
                        nick = gt[4]
                    if isinstance(gt.get(14), str) and ":" in gt[14]:
                        func_addr = gt[14]
                    break

            await pool.mark_good(proxy)
            return {
                "uid": uid,
                "password": password,
                "account_id": aid,
                "name": nick,
                "functional_addrs": func_addr,
                "server_time": int(srv_time),
                "aes_ak": aes_k,
                "iv_i": aes_v,
                "jwt_token": jwt_tok,
                "saved_at": time.time(),
            }
    return None


def build_tcp_packet(proto_bytes: bytes, opcode_hex: str, key: bytes, iv: bytes) -> bytes:
    enc = AES.new(key, AES.MODE_CBC, iv).encrypt(pad(proto_bytes, 16))
    return bytes.fromhex(f"{opcode_hex}{len(enc):08x}") + enc


def build_bd_online_auth(account_id: str, token: str, server_time: int, key: bytes, iv: bytes) -> bytes:
    uid_hex = f"{int(account_id):016x}"
    ts_hex = f"{int(server_time):08x}"
    enc = AES.new(key, AES.MODE_CBC, iv).encrypt(pad(token.encode("utf-8"), 16))
    return bytes.fromhex(f"7319{uid_hex}{ts_hex}00000000{ts_hex}{len(enc):08x}") + enc


def build_bd_team_join_packet(
    account_id: int,
    target_uid: int,
    key: bytes,
    iv: bytes,
    opcode: str = "0519",
) -> bytes:
    fields = {
        1: 33,
        2: {
            1: int(target_uid),
            2: REGION,
            3: 1,
            4: 1,
            5: bytes([1, 7, 9, 10, 11, 18, 25, 26, 32]),
            6: STEALTH_NAME,
            7: 330,
            8: 1000,
            10: REGION,
            11: b"1ac4b80ecf0478a44203bf8fac6120f5",
            12: 1,
            13: int(target_uid),
            14: {
                1: 2203434355,
                2: 8,
                3: b"\x10\x15\x08\x0a\x0b\x13\x0c\x0f\x11\x04\x07\x02\x03\x0d\x0e\x12\x01\x05\x06",
            },
            16: 1,
            17: 1,
            18: 312,
            19: 46,
            23: bytes([16, 1, 24, 1]),
            24: int(random.choice(BANNERS)),
            26: {},
            27: {1: 11, 2: int(account_id), 3: 9999},
            28: {},
            31: {1: 1, 2: BADGE_VALUE},
            32: BADGE_VALUE,
            34: {
                1: int(target_uid),
                2: 8,
                3: b"\x0f\x06\x15\x08\x0a\x0b\x13\x0c\x11\x04\x0e\x14\x07\x02\x01\x05\x10\x03\x0d\x12",
            },
        },
        10: "en",
        13: {2: 1, 3: 1},
    }
    return build_tcp_packet(_proto(fields), opcode, key, iv)


async def open_bd_online_socket(acc: Dict[str, Any]) -> Tuple[Optional[asyncio.StreamReader], Optional[asyncio.StreamWriter], bool]:
    addr = str(acc.get("functional_addrs") or BD_FALLBACK_ONLINE)
    if ":" not in addr:
        addr = BD_FALLBACK_ONLINE
    ip, port_s = addr.split(":", 1)
    key: bytes = acc["aes_ak"]
    iv: bytes = acc["iv_i"]
    aid = int(acc["account_id"])

    auth_pkt = build_bd_online_auth(str(aid), acc["jwt_token"], int(acc["server_time"]), key, iv)
    ka_pkt = bytes.fromhex("0219")

    writer = None
    try:
        reader, writer = await asyncio.wait_for(
            asyncio.open_connection(ip, int(port_s), family=socket.AF_INET),
            timeout=6.0,
        )
        sock = writer.get_extra_info("socket")
        if sock:
            try:
                sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            except Exception:
                pass

        writer.write(auth_pkt)
        await writer.drain()
        await asyncio.sleep(0.10)
        writer.write(ka_pkt)
        await writer.drain()

        try:
            init_r = await asyncio.wait_for(reader.read(4096), timeout=0.35)
            if init_r and init_r.hex().startswith("0b00"):
                writer.close()
                return None, None, True
        except asyncio.TimeoutError:
            pass
        return reader, writer, False
    except Exception:
        if writer is not None:
            try:
                writer.close()
            except Exception:
                pass
        return None, None, False


async def close_writer_quiet(writer: Optional[asyncio.StreamWriter]) -> None:
    if writer is not None:
        try:
            writer.close()
            await writer.wait_closed()
        except Exception:
            pass


async def send_batch_on_socket(
    acc: Dict[str, Any],
    reader: asyncio.StreamReader,
    writer: asyncio.StreamWriter,
    target_uid: int,
    batch_size: int,
    interval_sec: float,
    sent_counter: List[int],
    stop_flag: asyncio.Event,
) -> Tuple[int, bool]:
    key: bytes = acc["aes_ak"]
    iv: bytes = acc["iv_i"]
    aid = int(acc["account_id"])
    ka_pkt = bytes.fromhex("0219")

    sent_here = 0
    kicked = False
    active_op = "0519"

    try:
        for i in range(batch_size):
            if stop_flag.is_set() or writer.is_closing():
                break
            t0 = time.monotonic()
            pkt = build_bd_team_join_packet(aid, target_uid, key, iv, opcode=active_op)
            writer.write(pkt)
            await writer.drain()

            try:
                resp = await asyncio.wait_for(reader.read(4096), timeout=0.16)
                if resp and resp.hex().startswith("0b00"):
                    kicked = True
                    break
            except asyncio.TimeoutError:
                if i == 0 and active_op == "0519":
                    fb = build_bd_team_join_packet(aid, target_uid, key, iv, opcode="0515")
                    writer.write(fb)
                    await writer.drain()
                    try:
                        resp2 = await asyncio.wait_for(reader.read(4096), timeout=0.14)
                        if resp2 and len(resp2) >= 5 and not resp2.hex().startswith("0b00"):
                            active_op = "0515"
                    except asyncio.TimeoutError:
                        pass

            sent_here += 1
            sent_counter[0] += 1
            log_ok(f"[#{sent_counter[0]:03d}] {acc['name']} ({aid}) -> {target_uid} ✓")

            if i + 1 < batch_size and not stop_flag.is_set():
                writer.write(ka_pkt)
                await writer.drain()
                wait_s = max(0.04, interval_sec - (time.monotonic() - t0))
                await asyncio.sleep(wait_s)
    except asyncio.CancelledError:
        raise
    except Exception:
        pass
    return sent_here, kicked


async def _prompt(label: str) -> str:
    return (await asyncio.to_thread(input, label)).strip()


async def run_bd_turbo_tool() -> None:
    render_banner("INITIALIZING", clear=True)
    raw_accounts = load_accounts_from_txt(ACCOUNT_FILE)

    w = _box_w()
    if not raw_accounts:
        print()
        print(_btop(clr("ADD account.txt", "white"), w))
        print(_brow(f"  {clr('Format: uid:password', 'green')}", w))
        print(_bbot(w))
        print()
        return

    cached_map = load_session_cache(SESSION_CACHE_FILE)
    ready_accounts: List[Dict[str, Any]] = []
    need_login: List[Dict[str, str]] = []

    for row in raw_accounts:
        c_acc = cached_map.get(row["uid"])
        if c_acc and (not c_acc.get("password") or c_acc["password"] == row["password"]):
            c_acc["password"] = row["password"]
            ready_accounts.append(c_acc)
        else:
            need_login.append(row)

    pool = BdTurboProxyPool()
    conn = aiohttp.TCPConnector(family=socket.AF_INET, ssl=_ssl_ctx(), limit=320, ttl_dns_cache=300)

    print()
    async with aiohttp.ClientSession(connector=conn, timeout=aiohttp.ClientTimeout(total=8, connect=3.0)) as session:
        if need_login:
            status_line("Scanning fast proxy pool: 0 live...")
            await pool.pre_generate(
                session,
                target_live=max(TARGET_LIVE_PROXIES, min(110, len(need_login) * 3)),
                on_progress=lambda n: status_line(f"Scanning fast proxy pool: {n} live..."),
            )
            if pool.count() == 0:
                await pool.pre_generate(session, target_live=30)

            total_n = len(raw_accounts)
            status_line(f"Activating BD Accounts ({pool.count()} proxies): {len(ready_accounts)}/{total_n}")

            sem = asyncio.Semaphore(ACTIVATION_WORKERS)
            act_lock = asyncio.Lock()

            async def _bg_refill() -> None:
                while True:
                    await asyncio.sleep(3.0)
                    if pool.count() < 25:
                        await pool.pre_generate(session, target_live=TARGET_LIVE_PROXIES)

            async def _act(row: Dict[str, str]) -> None:
                async with sem:
                    acc = await activate_bd_account(session, pool, row["uid"], row["password"])
                    if acc:
                        async with act_lock:
                            ready_accounts.append(acc)
                            status_line(f"Activating BD Accounts ({pool.count()} proxies): {len(ready_accounts)}/{total_n}")

            refiller = asyncio.create_task(_bg_refill())
            try:
                await asyncio.gather(*(_act(r) for r in need_login))
            finally:
                refiller.cancel()
                await asyncio.gather(refiller, return_exceptions=True)

            sys.stdout.write("\r\033[K")
            sys.stdout.flush()

            if ready_accounts:
                save_session_cache(ready_accounts, SESSION_CACHE_FILE)

        if not ready_accounts:
            render_banner("NO ACTIVE ACCOUNT", clear=True)
            print()
            return

        render_banner(f"{len(ready_accounts)} BD READY", clear=True)
        print()
        print(_btop(clr("BD TURBO · READY", "white"), w))
        print(_brow(f"  {clr('Accounts :', 'gray')} {clr(f'{len(ready_accounts)} Activated', 'green')}  {clr('Proxies :', 'gray')} {clr(str(pool.count()), 'cyan')}", w))
        print(_brow(f"  {clr('Mode     :', 'gray')} {clr('0.35s 1-by-1 + Instant Switch', 'white')}", w))
        print(_bbot(w))

        while True:
            uid_in = await _prompt(f"\n  {clr('❯', 'green')} {clr('Target UID (q=exit)', 'white')} {clr('»', 'green')} ")
            if uid_in.lower() in ("q", "quit", "exit"):
                break
            if not uid_in.isdigit() or len(uid_in) < 5:
                continue

            target_uid = int(uid_in)
            stop_flag = asyncio.Event()
            sent_counter = [0]
            acc_idx = 0

            render_banner(f"TARGET {target_uid}", clear=True)
            print()
            log_ok(f"Sending -> {target_uid} (BD Turbo | Ctrl+C to change UID)")

            pre_task: Optional[asyncio.Task] = None
            try:
                n_acc = len(ready_accounts)
                pre_task = asyncio.create_task(open_bd_online_socket(ready_accounts[0]))

                while not stop_flag.is_set():
                    cur_slot = acc_idx % n_acc
                    acc = ready_accounts[cur_slot]
                    nxt_slot = (acc_idx + 1) % n_acc

                    if pre_task is not None:
                        reader, writer, init_kicked = await pre_task
                        pre_task = None
                    else:
                        reader, writer, init_kicked = await open_bd_online_socket(acc)

                    if n_acc > 1 and not stop_flag.is_set():
                        pre_task = asyncio.create_task(open_bd_online_socket(ready_accounts[nxt_slot]))

                    kicked = init_kicked
                    if reader is not None and writer is not None and not init_kicked:
                        try:
                            _, kicked = await send_batch_on_socket(
                                acc,
                                reader,
                                writer,
                                target_uid,
                                batch_size=BATCH_PER_ACCOUNT,
                                interval_sec=REQUEST_INTERVAL_SEC,
                                sent_counter=sent_counter,
                                stop_flag=stop_flag,
                            )
                        finally:
                            await close_writer_quiet(writer)

                    if kicked and acc.get("uid") and acc.get("password"):
                        refreshed = await activate_bd_account(session, pool, acc["uid"], acc["password"])
                        if refreshed:
                            ready_accounts[cur_slot] = refreshed
                            save_session_cache(ready_accounts, SESSION_CACHE_FILE)

                    acc_idx += 1
                    if n_acc > 1 and not stop_flag.is_set():
                        nxt = ready_accounts[nxt_slot]
                        log_ok(f"Switch -> {nxt['name']} ({nxt['account_id']})")
                    await asyncio.sleep(REQUEST_INTERVAL_SEC)
            except (KeyboardInterrupt, asyncio.CancelledError):
                stop_flag.set()
                if pre_task is not None:
                    pre_task.cancel()
                    try:
                        _, pw, _ = await pre_task
                        await close_writer_quiet(pw)
                    except Exception:
                        pass
                print()
                log_ok(f"Stopped · Total Sent: {sent_counter[0]}")


if __name__ == "__main__":
    try:
        asyncio.run(run_bd_turbo_tool())
    except KeyboardInterrupt:
        print(f"\n{C['green']}● [ZX] Closed.{C['reset']}\n")
