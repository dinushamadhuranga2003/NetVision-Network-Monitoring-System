"""NetVision 4. Run alongside monitor_v3.py. Uses only Python's standard library."""
import json
import sqlite3
import webbrowser
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

DB = Path(__file__).resolve().parent / "database" / "netvision.db"


def samples():
    if not DB.is_file():
        return []
    with closing(sqlite3.connect(DB.as_uri() + "?mode=ro", uri=True, timeout=2)) as db:
        rows = db.execute("SELECT recorded, adapters, checks FROM samples ORDER BY id DESC LIMIT 721").fetchall()
    return [dict(t=t, a=json.loads(a), c=json.loads(c)) for t, a, c in reversed(rows)]


PAGE = r"""<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>NetVision | Network overview</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#080f19;color:#eef4ff;font:15px system-ui,sans-serif;font-variant-numeric:tabular-nums}
main{max-width:1170px;margin:auto;padding:24px 4%}header,.row,.tools{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap}
header{padding-bottom:20px;border-bottom:1px solid #263446}b.logo{font-size:21px;letter-spacing:-.6px}b.logo span,.mint{color:#54e2b7}
small,footer,.sub,th{color:#a2b2c8;font-size:13px}h1{font-size:clamp(24px,4vw,32px);letter-spacing:-1px;margin:0}h2{font-size:16px;margin:0}
.tools{margin:25px 0 18px}select{background:#142236;color:inherit;padding:9px;border:1px solid #35455d;border-radius:7px;font:inherit}
.grid,.cards{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:14px}.cards{grid-template-columns:repeat(4,minmax(0,1fr))}
section{background:#101b2a;border:1px solid #223149;border-radius:14px;padding:18px;min-width:0;margin-bottom:14px}
strong{display:block;font-size:30px;letter-spacing:-1px;margin:7px 0}strong small{letter-spacing:0;font-weight:500}
.blue{color:#83afff}.amber{color:#ffc270}.tag{font:600 12px system-ui;background:#1b2c40;border-radius:12px;padding:5px 10px;white-space:nowrap}
canvas{width:100%;height:205px;display:block;margin-top:10px}.scroll{overflow:auto}table{border-collapse:collapse;width:100%;text-align:left;white-space:nowrap;margin-top:12px}
td,th{padding:12px 10px;border-top:1px solid #223149}th{font-weight:500}td:first-child,th:first-child{padding-left:0}
footer{line-height:1.7}#notice{padding:12px 0;color:#ffc270}#notice:empty{display:none}
@media(max-width:820px){.cards{grid-template-columns:1fr 1fr}.grid{display:block}section{padding:12px}.cards{gap:8px}strong{font-size:24px}}
</style>
<main>
<header><b class="logo"><span>∿</span> NetVision</b><div class="row"><small id="stamp"></small><span class="tag" id="state" role="status">Connecting</span></div></header>
<div id="notice" role="alert"></div>
<div class="tools"><h1>Network overview</h1><div class="row">
<select id="nic" aria-label="Traffic adapter"><option>Wi-Fi</option><option>Ethernet 5</option></select>
<select id="period" aria-label="Graph time range"><option value="300">Last 5 minutes</option><option value="900">Last 15 minutes</option><option value="3600">Last hour</option></select></div></div>
<div class="cards">
<section><small>Download</small><strong class="mint" id="down">—</strong><small id="rx"></small></section>
<section><small>Upload</small><strong class="blue" id="up">—</strong><small id="tx"></small></section>
<section><small>Gateway latency</small><strong id="lat">—</strong><small id="gw"></small></section>
<section><small>Targets replying</small><strong id="online">—</strong><small>Latest cycle · all routes</small></section>
</div>
<div class="grid"><section><div class="row"><h2>Traffic · Mbps</h2><small><span class="mint">● Down</span>　<span class="blue">● Up</span></small></div>
<canvas id="traffic" aria-label="Download and upload history"></canvas></section>
<section><div class="row"><h2>Ping latency · ms</h2><select id="target" aria-label="Ping target"></select></div>
<canvas id="ping" aria-label="Ping latency history"></canvas></section></div>
<section><div class="row"><h2>Latest ping results</h2><small id="count"></small></div>
<div class="scroll"><table><thead><tr><th>Target</th><th>Address</th><th>Last result</th><th>Latency</th><th>Session loss</th></tr></thead><tbody id="rows"></tbody></table></div></section>
<footer>Adapter selection applies to traffic and gateway cards. Windows chooses the route for public targets.<br>
Charts end at the last saved cycle. Gaps indicate missing readings. Session counters reset when the monitor restarts.</footer>
</main>
<script>
const el=id=>document.getElementById(id), put=(id,v)=>el(id).textContent=v;
let data=[];
const clock=t=>new Date(t*1000).toLocaleTimeString('en-GB',{hour12:false});
function graph(id,series,start,end){
 const canvas=el(id), w=canvas.clientWidth,h=canvas.clientHeight,r=devicePixelRatio||1;
 canvas.width=w*r;canvas.height=h*r;
 const ctx=canvas.getContext('2d');ctx.scale(r,r);
 const points=series.map(([color,f])=>[color,data.filter(d=>d.t>=start).map(d=>[d.t,f(d)])]);
 const vals=points.flatMap(p=>p[1].map(q=>q[1])).filter(Number.isFinite);
 const max=Math.max(0.01,...vals)*1.15,L=54,R=w-10,B=h-26;
 ctx.font="11px system-ui";ctx.fillStyle="#9fb2ca";
 for(let i=0;i<=4;i++){
   let y=B-(B-12)*i/4;ctx.fillStyle="#26364c";ctx.fillRect(L,y,R-L,1);
   ctx.fillStyle="#a2b2c8";ctx.fillText(Number((max*i/4).toPrecision(3)).toString(),0,y+4);
 }
 ctx.fillText(clock(start),L,h-4);ctx.fillText(clock(end),R-47,h-4);
 if(!vals.length)ctx.fillText("No readings in this range",L+10,90);
 for(const [color,list] of points){
   ctx.strokeStyle=ctx.fillStyle=color;ctx.lineWidth=2;let prev;
   for(const [t,v] of list){
     if(!Number.isFinite(v)){prev=null;continue}
     const x=L+(R-L)*(t-start)/(end-start),y=B-(B-12)*v/max;
     if(prev&&t-prev.t<=12){ctx.beginPath();ctx.moveTo(prev.x,prev.y);ctx.lineTo(x,y);ctx.stroke()}
     ctx.beginPath();ctx.arc(x,y,list.length>100?1:2.6,0,7);ctx.fill();prev={t,x,y};
   }
 }
}
function draw(){
 if(!data.length)return;
 const d=data.at(-1),nic=el("nic").value,a=d.a[nic]||{},checks=Object.entries(d.c);
 const target=el("target"),old=target.value;
 const names=[...new Set(data.flatMap(s=>Object.keys(s.c)))];
 if(JSON.stringify([...target.options].map(o=>o.value))!==JSON.stringify(names)){
   target.replaceChildren(...names.map(n=>new Option(n,n)));
   target.value=names.includes(old)?old:names.includes('Google DNS')?'Google DNS':names[0];
 }
 for(const [id,key] of [['down','down_mbps'],['up','up_mbps']]){
   const v=a[key];put(id,Number.isFinite(v)?v.toFixed(2)+' Mbps':'—');
 }
 for(const [id,key] of [['rx','received_bytes'],['tx','sent_bytes']]){
   put(id,Number.isFinite(a[key])?(a[key]/1e6).toFixed(2)+' MB this session':a.state||'Unavailable');
 }
 const g=d.c[nic+' gateway'];put('lat',g?.latency==='-'?'—':g?.latency||'—');put('gw',g?g.host+' · '+g.status:'No gateway sample');
 put('online',checks.filter(([n,c])=>c.status==='ONLINE').length+' / '+checks.length);
 const start=d.t-Number(el('period').value);
 put('count',data.filter(s=>s.t>=start).length+' saved cycles in range');
 graph('traffic',[['#54e2b7',s=>s.a[nic]?.down_mbps],['#83afff',s=>s.a[nic]?.up_mbps]],start,d.t);
 graph('ping',[['#83afff',s=>{const v=s.c[target.value]?.latency;return v==='<1 ms'?0.5:parseFloat(v)}]],start,d.t);
 el('rows').replaceChildren();
 for(const [name,c] of checks){
  const tr=el('rows').insertRow();
  [name,c.host,c.status,c.latency,c.loss].forEach((v,i)=>{
    const td=tr.insertCell();td.textContent=v;
    if(i===2)td.className=v==='ONLINE'?'mint':'amber';
  });
 }
}
async function refresh(){
 try{
  const res=await fetch('/samples',{cache:'no-store'});if(!res.ok)throw Error();
  data=await res.json();
  const last=data.at(-1),live=last&&Math.abs(Date.now()/1000-last.t)<20;
  el('state').className='tag '+(live?'mint':'amber');
  put('state',live?'● Live':last?'Saved history':'Waiting');
  put('stamp',last?'Last sample '+new Date(last.t*1000).toLocaleString():'');
  put('notice',live?'':last?'No recent sample. Showing the last saved readings. Start monitor_v3.py for live data.':'Run monitor_v3.py in a second terminal to collect readings.');
  if(!last){for(const id of ['down','up','lat','online','rx','tx','gw','count'])put(id,'—');el('rows').replaceChildren();for(const id of ['traffic','ping'])el(id).width=1}
  draw();
 }catch{put('state','Unavailable');el('state').className='tag amber';put('notice','Cannot refresh. Check the dashboard terminal. Any visible readings are historical.')}
 setTimeout(refresh,5000);
}
for(const id of ['target','nic','period'])el(id).onchange=draw;
window.onresize=draw;refresh();
</script></html>"""


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/":
            body, kind = PAGE.encode(), "text/html; charset=utf-8"
        elif self.path == "/samples":
            try:
                body, kind = json.dumps(samples()).encode(), "application/json"
            except (sqlite3.Error, ValueError, OSError) as exc:
                print("Database error:", exc)
                self.send_error(503)
                return
        else:
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Frame-Options", "DENY")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    with ThreadingHTTPServer(("127.0.0.1", 8765), Handler) as server:
        url = "http://127.0.0.1:8765/"
        print("NetVision dashboard:", url, "| Press Ctrl+C to stop.")
        webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print("Dashboard stopped.")
