"""NetVision interactive map. Keep dashboard.py and monitor_v3.py beside this file."""
import argparse
from contextlib import closing
from ipaddress import IPv4Address, IPv4Network
import webbrowser
import dashboard as ui

STYLE = """
.map{background:radial-gradient(ellipse at 15% 50%,#142e43,transparent 65%),#101b2a}
#nodes{display:grid;gap:24px;grid-template-columns:1fr 1.25fr 1.25fr;align-items:center;padding:20px 0}
.branch{position:relative;display:grid;gap:9px}
.branch:before,.branch:after{content:"";position:absolute;left:-13px;width:13px;top:50%;height:1px;background:#50708a}
.branch:after{left:auto;right:-12px;width:12px}
.branch:first-child:before,.branch:last-child:after{display:none}
.device{position:relative;width:100%;padding:12px;background:#0a1422;border:1px solid #32465d;border-radius:10px;color:#edf5ff;text-align:left;cursor:pointer;font:inherit;overflow-wrap:anywhere}
.device:hover,.device[aria-pressed=true]{background:#153247;border-color:#54e2b7}
.device:focus-visible{outline:2px solid white}
.device small{display:block;margin-top:5px;font-size:12px}
.device i{display:inline-block;border-radius:50%;width:8px;height:8px;margin-right:8px;background:currentColor}
.device:before,.device:after{content:"";position:absolute;left:-14px;top:-6px;bottom:-6px;width:12px;border-left:1px solid #50708a}
.device:after{top:50%;height:1px;background:#50708a}
.device:first-child:before{top:50%}.device:last-child:before{bottom:50%}
.branch:first-child .device:before,.branch:first-child .device:after{display:none}
#details{padding:12px 14px;line-height:1.7;border-radius:9px;background:#0a1422;color:#bfd4ed;overflow-wrap:anywhere}
.red{color:#ff8994}.gray{color:#a2b2c8}
@media(max-width:700px){#nodes{grid-template-columns:1fr;gap:14px}.branch:before,.branch:after,.device:before,.device:after{display:none}.branch{padding-left:10px;border-left:1px solid #50708a}}
"""
PANEL = """
<section class="map">
<div class="row"><h2>Network topology</h2><small>Select a node for details</small></div>
<p class="sub">Logical view of this laptop, its gateways and ping targets. Lines group checks and do not trace packet routes.</p>
<div id="nodes"></div><div id="details">Waiting for a saved sample.</div>
</section>
"""
SCRIPT = """
let selectedNode='Wi-Fi gateway';
function renderMap(d){
 const stale=Math.abs(Date.now()/1000-d.t)>=20;
 const groups=[[],[],[]];
 const all=el('nodes'),focus=all.contains(document.activeElement)?document.activeElement.dataset.key:null;
 const nics=Object.entries(d.a);
 groups[0].push(['This laptop','Collector',clock(d.t),'blue',nics.map(([name,a])=>name+' · '+(a.ip||a.state)).join(' | ')]);
 for(const [nic,a] of nics){
   const name=nic+' gateway';
   if(!d.c[name])groups[1].push([name,'No sample','—','gray',a.state==='unavailable'?'Adapter unavailable':'Gateway has no measurement in this cycle.']);
 }
 for(const [name,c] of Object.entries(d.c)){
   const gateway=nics.some(([nic])=>name===nic+' gateway');
   const color=c.status==='ONLINE'?'mint':c.status==='NO REPLY'?'red':'amber';
   groups[gateway?1:2].push([name,c.status,c.latency,color,
     c.host+' · '+c.status+' · Latency '+c.latency+' · Session loss '+c.loss+
     (c.status==='NO REPLY'?' · A missing ping reply alone cannot confirm an outage.':'')]);
 }
 if(!groups.flat().some(n=>n[0]===selectedNode))selectedNode='This laptop';
 all.replaceChildren();
 for(const group of groups){
   const branch=document.createElement('div');branch.className='branch';all.append(branch);
   for(const [name,status,value,color,details] of group){
     const button=document.createElement('button');button.className='device';button.dataset.key=name;
     const dot=document.createElement('i');dot.className=stale?'gray':color;
     const label=document.createElement('small');label.textContent=(stale?'Saved · ':'')+status+' · '+value;
     button.append(dot,name,label);branch.append(button);
     button.setAttribute('aria-pressed',String(name===selectedNode));
     if(name===selectedNode)put('details',name+' | '+details);
     button.onclick=()=>{
       selectedNode=name;
       if(d.c[name])el('target').value=name;
       draw();
     };
     if(focus===name)button.focus({preventScroll:true});
   }
 }
}
"""

def page():
    return (ui.PAGE.replace("</style>", STYLE + "</style>")
            .replace('<div class="grid">', PANEL + '<div class="grid">', 1)
            .replace("function draw(){", SCRIPT + "\nfunction draw(){")
            .replace("const target=el(", "renderMap(d);const target=el(", 1)
            .replace("if(!last){", "if(!last){el('nodes').replaceChildren();put('details','Waiting for data.');", 1))


def extra_monitor(devices):
    """Optional replacement for the normal monitor command, with explicit local targets."""
    import monitor_v3 as monitor
    if len(devices) > 5:
        raise SystemExit("Choose up to five authorized devices.")
    networks = [IPv4Network(n) for n in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")]
    for label, address in devices:
        ip = IPv4Address(address)
        if not any(ip in n for n in networks) or not label.strip() or not label.isprintable():
            raise SystemExit("Provide a device name and its private IPv4 address.")
        monitor.PUBLIC["Device - " + label] = str(ip)
    with closing(monitor.open_database()) as db:
        monitor.main(db)


def main():
    parser = argparse.ArgumentParser(description="Open NetVision topology, or run the monitor with your own devices.")
    parser.add_argument("--device", nargs=2, action="append", metavar=("NAME", "IP"),
                        help="Monitor mode only. Use instead of monitor_v3.py for authorized private devices.")
    args = parser.parse_args()
    if args.device:
        extra_monitor(args.device)
        return
    ui.PAGE = page()
    url = "http://127.0.0.1:8766/"
    with ui.ThreadingHTTPServer(("127.0.0.1", 8766), ui.Handler) as server:
        print("NetVision topology", url, "| Ctrl+C to stop")
        webbrowser.open(url)
        server.serve_forever()


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("Stopped.")
    except (ValueError, OSError) as exc:
        raise SystemExit(str(exc))
