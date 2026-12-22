"""NetVision reports. Run once for the last 24 hours, or use --daily."""
import argparse
import json
import sqlite3
import time
from contextlib import closing
from datetime import datetime, timedelta
from pathlib import Path
from statistics import mean

from reportlab.pdfgen import canvas
from reportlab.lib.colors import HexColor

ROOT = Path(__file__).resolve().parent
DB = ROOT / 'database' / 'netvision.db'
OUT = ROOT / 'reports'
PUBLIC = ('Google DNS', 'Cloudflare DNS', 'Google hostname')
WIFI = 'Wi-Fi gateway'
NAVY, TEAL, BLUE, MUTED = '#10233c', '#00796f', '#3464bc', '#485e74'
LIGHT, LINE = '#edf4f8', '#d4e1ea'


def samples(start, end):
    if not DB.is_file():
        raise ValueError('Start monitor_v3.py first. Missing database/netvision.db.')
    with closing(sqlite3.connect(DB.as_uri() + '?mode=ro', uri=True, timeout=5)) as db:
        rows = db.execute('SELECT recorded,adapters,checks FROM samples WHERE recorded>=? AND recorded<? ORDER BY recorded,id',
                          (start, end))
        return [(t, json.loads(a), json.loads(c)) for t, a, c in rows]


def ping(checks, name):
    return checks.get(name, {}).get('status')


def reached(checks):
    states = [ping(checks, n) for n in PUBLIC]
    if 'ONLINE' in states:
        return True
    if all(v in ('NO REPLY', 'DNS ERROR') for v in states):
        return False
    return None


def latency(c):
    value = c.get('latency', '-').split()[0]
    return float(value) if value.isdigit() else None


def incidents(rows):
    # A sample gap interrupts evidence. Do not infer downtime across it.
    events = []
    for name in ('Public targets', WIFI):
        first = prev = None
        count = 0
        for t, a, c in rows:
            if name == WIFI:
                bad = a.get('Wi-Fi', {}).get('state') == 'unavailable' or ping(c, WIFI) == 'NO REPLY'
                good = ping(c, WIFI) == 'ONLINE'
            else:
                bad, good = reached(c) is False, reached(c) is True
            gap = prev is not None and t - prev > 15
            if gap or not bad:
                if count >= 3:
                    events.append((first, name, count, t if good and not gap else None))
                count = 0
            if bad:
                if not count:
                    first = t
                count += 1
            prev = t
        if count >= 3:
            events.append((first, name, count, None))
    return sorted(events, reverse=True)


def fmt(t, pattern='%d %b %H:%M'):
    return datetime.fromtimestamp(t).strftime(pattern)


def pct(n, total):
    return f'{100*n/total:.1f}%' if total else 'N/A'


def make(start, end, filename):
    rows = samples(start, end)
    OUT.mkdir(exist_ok=True)
    path = OUT / filename
    tmp = path.with_suffix('.tmp')
    doc = canvas.Canvas(str(tmp), pagesize=(596, 842))
    doc.setTitle('NetVision | Network health')
    def box(x,y,w,h,color):
        doc.setFillColor(HexColor(color))
        doc.rect(x,842-y-h,w,h,fill=1,stroke=0)
    def text(x,y,s,size=10,color=NAVY,bold=False,right=False):
        doc.setFont('Helvetica-Bold' if bold else 'Helvetica',size)
        doc.setFillColor(HexColor(color))
        (doc.drawRightString if right else doc.drawString)(x,842-y,str(s))
    box(0,0,596,95,NAVY)
    text(30,24,'NETVISION    /    NETWORK OPERATIONS',10,'#76e4cd',True)
    text(30,56,'Network health report',24,'#ffffff',True)
    text(30,79,fmt(start,'%d %b %Y %H:%M:%S')+'   to   '+fmt(end,'%d %b %Y %H:%M:%S')+'   |   PC local time',10,'#deebfc')
    events = incidents(rows)
    results = [reached(c) for t,a,c in rows]
    valid = sum(v is not None for v in results)
    replied = results.count(True)
    gap_count = sum(t-u>15 for (u,_,_),(t,_,_) in zip(rows,rows[1:]))
    for i,(label,value) in enumerate([('PUBLIC REACHABILITY',pct(replied,valid)),('SAVED CYCLES',f'{len(rows):,}'),('INCIDENTS',str(len(events)))]):
        x=30+i*182
        box(x,110,172,55,LIGHT)
        text(x+10,127,label,9,MUTED,True)
        text(x+10,154,value,21,TEAL if i==0 else NAVY,True)
    text(30,182,f'At least one public reply in {replied:,} of {valid:,} usable cycles. Missing cycles are excluded.',10)
    span = (fmt(rows[0][0],'%d %b %H:%M:%S')+' to '+fmt(rows[-1][0],'%d %b %H:%M:%S')) if rows else 'No samples in this period'
    text(30,198,f'{span}   |   Internal gaps over 15 seconds: {gap_count}',9,MUTED)
    text(30,227,'Ping results',15,NAVY,True)
    box(30,237,536,21,NAVY)
    for x,s in [(38,'Target'),(259,'Replies'),(358,'Ping loss'),(455,'DNS errors'),(557,'Mean RTT')]:
        text(x,251,s,9,'#ffffff',True,x>38)
    for i,name in enumerate([WIFI,'Ethernet 5 gateway',*PUBLIC]):
        items=[c.get(name,{}) for t,a,c in rows]
        ok=[v for v in items if v.get('status')=='ONLINE']
        miss=sum(v.get('status')=='NO REPLY' for v in items)
        dns=sum(v.get('status')=='DNS ERROR' for v in items)
        vals=[latency(v) for v in ok if latency(v) is not None]
        y=273+21*i
        if i%2==0: box(30,y-14,536,21,LIGHT)
        text(38,y,name)
        for x,v in [(259,f'{len(ok)}/{len(ok)+miss}'),(358,pct(miss,len(ok)+miss)),(455,dns),(557,f'{mean(vals):.1f} ms' if vals else 'N/A')]:
            text(x,y,v,10,NAVY,False,True)
    text(30,383,'Loss counts unanswered pings only. Mean round-trip time excludes missing and sub-millisecond values.',9,MUTED)
    text(30,409,'Wi-Fi traffic',15,NAVY,True)
    text(565,409,'Average Mbps per interval',9,MUTED,False,True)
    # Plot equal time intervals over the observed span, leaving empty intervals blank.
    if rows:
        low,high=rows[0][0],rows[-1][0]
        step=max(5,(high-low+1)/60)
        buckets={}
        for t,a,c in rows:
            device=a.get('Wi-Fi',{})
            if 'down_mbps' in device and 'up_mbps' in device:
                buckets.setdefault(int((t-low)/step),[]).append((device['down_mbps'],device['up_mbps']))
    else:
        buckets={}
    if buckets:
        pairs={i:[mean(k) for k in zip(*values)] for i,values in buckets.items()}
        top=max(.01,max(max(k) for k in pairs.values()))
        width=486/max(2,int((high-low)/step)+1)
        for i in range(3):
            y=521-i*42
            box(76,y,490,.6,LINE)
            text(71,y+3,f'{top*i/2:.3g}',8,MUTED,False,True)
        for i,pair in pairs.items():
            for j,value in enumerate(pair):
                h=value/top*84
                box(77+width*(i+.4*j),521-h,width*.37,h,[TEAL,BLUE][j])
        text(76,536,fmt(low,'%H:%M:%S'),8,MUTED)
        text(566,536,fmt(high,'%H:%M:%S'),8,MUTED,False,True)
        text(205,552,'Download',10,TEAL,True)
        text(319,552,'Upload',10,BLUE,True)
    else:
        box(30,426,536,110,LIGHT)
        text(48,484,'No Wi-Fi traffic samples in this period.',11,MUTED)
    text(30,581,'Recent incidents',15,NAVY,True)
    text(565,581,'Latest 5  /  '+str(len(events))+' total',9,MUTED,False,True)
    text(30,600,'Three or more consecutive failed checks. A gap over 15 seconds ends the observation.',9,MUTED)
    for x,s in [(38,'First failure'),(182,'Check'),(365,'Failures'),(557,'Next reply')]:
        text(x,624,s,9,TEAL,True,x>300)
    if not events:
        text(38,648,'No qualifying incidents in the available samples.',10)
    for i,(first,name,count,back) in enumerate(events[:5]):
        y=647+21*i
        if i%2==0: box(30,y-14,536,21,LIGHT)
        text(38,y,fmt(first,'%d %b %H:%M:%S'))
        text(182,y,name)
        text(365,y,count,10,NAVY,False,True)
        text(557,y,fmt(back,'%d %b %H:%M:%S') if back else 'Unconfirmed',10,NAVY,False,True)
    box(30,753,536,1,LINE)
    text(30,773,'Reading the results',10,NAVY,True)
    text(30,790,'Public reachability estimates uptime only while monitoring. A silent gateway may be filtering pings.',9,MUTED)
    text(30,804,'Wi-Fi incidents include adapter disconnections. Public incidents require all three public checks to fail.',9,MUTED)
    text(30,818,'The Ethernet gateway is shown for reference. Planned disconnection tests are included.',9,MUTED)
    doc.showPage()
    doc.save()
    tmp.replace(path)
    print('Saved',path,flush=True)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--daily',action='store_true',help='Keep open for automatic reports after midnight.')
    args=parser.parse_args()
    last=None
    while True:
        now=datetime.now()
        today=now.replace(hour=0,minute=0,second=0,microsecond=0)
        try:
            if last is None:
                end=int(now.timestamp())+1
                make(end-86400,end,now.strftime('NetVision_%Y%m%d_%H%M%S.pdf'))
                last=today
                if args.daily:
                    print('Daily mode active. Keep this terminal open. Ctrl+C stops reports.',flush=True)
            while last < today and (now-today).total_seconds()>=60:
                tomorrow=last+timedelta(days=1)
                make(int(last.timestamp()),int(tomorrow.timestamp()),last.strftime('Daily_%Y-%m-%d.pdf'))
                last=tomorrow
        except (OSError, ValueError, sqlite3.Error) as error:
            print('Report error:',error,flush=True)
            if not args.daily:
                raise SystemExit(1)
        if not args.daily:
            break
        time.sleep(30)


if __name__=='__main__':
    try:
        main()
    except KeyboardInterrupt:
        print('Reports stopped.')
