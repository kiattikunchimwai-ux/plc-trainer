"""แดชบอร์ดมือถือใน LAN: เปิดลิงก์/สแกน QR → เห็นไฟ/มอเตอร์/ค่า D และกดปุ่มบนผังได้.

HTTP ล้วน (มือถือดึงสถานะทุก 300 ms) · ต้องมี token ในลิงก์ (สุ่มทุกครั้งที่เปิดบริการ) — คนใน LAN ที่ไม่มีลิงก์เข้าไม่ได้
"""
from __future__ import annotations

import hmac
import html
import json
import secrets
import socket
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from .. import APP_TITLE
from ..i18n import tr
from ..ui import theme

MAX_BODY = 2048


def lan_ip() -> str:
    """IP ของเครื่องใน LAN (ไม่ส่งข้อมูลออกไปไหน) — หาไม่เจอใช้ 127.0.0.1."""
    try:
        ips = socket.gethostbyname_ex(socket.gethostname())[2]
    except OSError:
        ips = []
    good = [ip for ip in ips if not ip.startswith("127.")]
    pref = [ip for ip in good if ip.startswith(("192.168.", "10.", "172."))]
    return (pref or good or ["127.0.0.1"])[0]


def page(title: str) -> str:
    t = {k: html.escape(v) for k, v in dict(
        inputs=tr("อินพุต (กดได้)"), outputs=tr("เอาต์พุต"), words=tr("ค่าตัวเลข"),
        offline=tr("ขาดการเชื่อมต่อ…"), hold=tr("กดค้าง"), toggle=tr("สลับ"), send=tr("ส่ง")).items()}
    c = theme
    return f"""<!doctype html><html><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>{html.escape(APP_TITLE)} · {html.escape(title)}</title>
<style>
:root{{--bg:{c.BG_APP};--panel:{c.BG_PANEL};--line:{c.BORDER};--text:{c.TEXT};--dim:{c.TEXT_DIM};--acc:{c.ACCENT};--on:#5EE36A;--off:#3a4556}}
body{{margin:0;background:var(--bg);color:var(--text);font-family:system-ui,"Leelawadee UI",sans-serif}}
header{{padding:12px 16px;border-bottom:1px solid var(--line);display:flex;justify-content:space-between;align-items:center}}
h1{{font-size:18px;margin:0}} h2{{font-size:13px;color:var(--dim);margin:16px 16px 6px;text-transform:uppercase}}
#st{{font-size:12px;color:var(--dim)}} #st.bad{{color:#FF7A59}}
.grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:8px;padding:0 16px}}
.card{{background:var(--panel);border:1px solid var(--line);border-radius:10px;padding:10px;user-select:none;-webkit-user-select:none}}
.card .a{{font:12px Consolas,monospace;color:var(--dim)}} .card .l{{font-size:14px;margin:2px 0 6px;min-height:18px}}
.lamp{{width:22px;height:22px;border-radius:50%;background:var(--off);float:right}} .lamp.on{{background:var(--on);box-shadow:0 0 12px var(--on)}}
button{{width:100%;padding:12px;border-radius:8px;border:1px solid var(--line);background:#1b2433;color:var(--text);font-size:15px;touch-action:none}}
button.on{{background:var(--acc);border-color:var(--acc)}}
input{{width:60%;padding:8px;border-radius:6px;border:1px solid var(--line);background:#0f1520;color:var(--text)}}
.v{{font:20px Consolas,monospace}}
</style></head><body>
<header><h1>{html.escape(APP_TITLE)} · <span id="tt">{html.escape(title)}</span></h1><span id="st">…</span></header>
<h2>{t['inputs']}</h2><div class="grid" id="in"></div>
<h2>{t['outputs']}</h2><div class="grid" id="out"></div>
<h2>{t['words']}</h2><div class="grid" id="w"></div>
<script>
const Q=location.search, T={json.dumps(t)};
let built=false;
function api(p,b){{return fetch(p+Q,b?{{method:'POST',body:JSON.stringify(b)}}:{{}}).then(r=>r.json())}}
function set(a,v){{api('/api/set',{{a:a,v:v}})}}
function esc(s){{const d=document.createElement('div');d.textContent=s;return d.innerHTML}}
function build(rows){{
 for(const r of rows){{
  const c=document.createElement('div');c.className='card';c.id='c_'+r.a;
  c.innerHTML='<div class="a">'+esc(r.a)+'</div><div class="l">'+esc(r.label||'')+'</div>';
  if(r.io==='in'&&r.ctl){{
   const b=document.createElement('button');b.textContent=r.mom?T.hold:T.toggle;
   if(r.mom){{b.onpointerdown=e=>{{e.preventDefault();set(r.a,1)}};b.onpointerup=b.onpointerleave=b.onpointercancel=()=>set(r.a,0)}}
   else b.onclick=()=>set(r.a,b.classList.contains('on')?0:1);
   c.appendChild(b);document.getElementById('in').appendChild(c)}}
  else if(r.io==='out'||r.io==='in'){{c.insertAdjacentHTML('afterbegin','<div class="lamp"></div>');
   document.getElementById(r.io==='in'?'in':'out').appendChild(c)}}
  else{{c.insertAdjacentHTML('beforeend','<div class="v">0</div>');
   if(r.io==='wordin'&&r.ctl){{const i=document.createElement('input');i.type='number';const b=document.createElement('button');
    b.textContent=T.send;b.style.width='35%';b.onclick=()=>set(r.a,parseInt(i.value||'0'));c.append(i,b)}}
   document.getElementById('w').appendChild(c)}}
 }}built=true}}
function tick(){{api('/api/state').then(s=>{{
  if(!built)build(s.rows);document.getElementById('tt').textContent=s.title;
  for(const r of s.rows){{const c=document.getElementById('c_'+r.a);if(!c)continue;
   const l=c.querySelector('.lamp');if(l)l.classList.toggle('on',!!r.v);
   const b=c.querySelector('button');if(b&&r.io==='in')b.classList.toggle('on',!!r.v);
   const v=c.querySelector('.v');if(v)v.textContent=r.v}}
  const st=document.getElementById('st');st.textContent=s.online?'● ONLINE':'○ OFFLINE';st.className=s.online?'':'bad';
 }}).catch(()=>{{const st=document.getElementById('st');st.textContent=T.offline;st.className='bad'}})}}
tick();setInterval(tick,300);
</script></body></html>"""


class _Handler(BaseHTTPRequestHandler):
    server_version = "Logiq"

    def log_message(self, *a):          # ไม่พิมพ์ลง console
        pass

    def _ok_token(self) -> bool:
        q = parse_qs(urlparse(self.path).query)
        return hmac.compare_digest((q.get("t") or [""])[0], self.server.token)

    def _send(self, code: int, body: bytes, ctype: str = "application/json"):
        self.send_response(code)
        self.send_header("Content-Type", ctype + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if not self._ok_token():
            return self._send(403, b'{"error":"token"}')
        path = urlparse(self.path).path
        hub = self.server.hub
        if path == "/":
            return self._send(200, page(hub.title).encode("utf-8"), "text/html")
        if path == "/api/state":
            rows = [{"a": r.address, "io": r.io, "label": r.label, "mom": r.momentary, "ctl": r.control,
                     "v": hub.get(r.address)}
                    for r in hub.rows]
            body = {"title": hub.title, "online": self.server.online(), "v": hub.version, "rows": rows}
            return self._send(200, json.dumps(body, ensure_ascii=False).encode("utf-8"))
        self._send(404, b'{"error":"not found"}')

    def do_POST(self):
        if not self._ok_token():
            return self._send(403, b'{"error":"token"}')
        if urlparse(self.path).path != "/api/set":
            return self._send(404, b'{"error":"not found"}')
        n = int(self.headers.get("Content-Length") or 0)
        if not 0 < n <= MAX_BODY:
            return self._send(400, b'{"error":"size"}')
        try:
            req = json.loads(self.rfile.read(n))
            ok = self.server.hub.command(str(req["a"]), int(req["v"]), "web")
        except (ValueError, KeyError, TypeError):
            return self._send(400, b'{"error":"bad request"}')
        self._send(200 if ok else 403, json.dumps({"ok": ok}).encode())


class WebDashboard:
    def __init__(self, hub, host: str = "0.0.0.0", port: int = 8765, online=lambda: True):
        self.hub, self.host, self.port = hub, host, port
        self.token = secrets.token_urlsafe(12)
        self._online = online
        self._srv: ThreadingHTTPServer | None = None

    def start(self) -> int:
        srv = ThreadingHTTPServer((self.host, self.port), _Handler)
        srv.daemon_threads = True
        srv.hub, srv.token, srv.online = self.hub, self.token, self._online
        self._srv = srv
        self.port = srv.server_address[1]
        threading.Thread(target=srv.serve_forever, daemon=True, name="iot-web").start()
        return self.port

    def stop(self) -> None:
        if self._srv is not None:
            self._srv.shutdown()
            self._srv.server_close()
            self._srv = None

    @property
    def running(self) -> bool:
        return self._srv is not None

    def url(self, ip: str | None = None) -> str:
        return f"http://{ip or lan_ip()}:{self.port}/?t={self.token}"
