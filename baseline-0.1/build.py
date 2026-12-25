from pathlib import Path
import csv, json, math, hashlib, collections, statistics
P=Path(__file__).resolve().parent
plan=json.loads((P/'PLAN.json').read_text(encoding='utf-8-sig'))
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
assert sha(P/'chimefrbcat2.csv')==plan['sha256']
with (P/'chimefrbcat2.csv').open(encoding='utf-8-sig',newline='') as f: rows=list(csv.DictReader(f))
assert len(rows)==plan['expectedRows']
groups=collections.defaultdict(list)
for r in rows:
    assert r['event_id'] and r['tns_name']
    groups[r['event_id']].append(r)
assert len(groups)==plan['expectedEvents']
repeaters={r['repeater_name'] for r in rows if r['repeater_name']}
assert len(repeaters)==plan['expectedRepeaters']
def numeric(x):
    try:
        v=float(x)
        return v if math.isfinite(v) else None
    except (ValueError,TypeError): return None
def quantile(x,p):
    y=sorted(x); t=p*(len(y)-1); i=int(t); return y[i]+(y[min(i+1,len(y)-1)]-y[i])*(t-i)
events=[]
for eid,rs in sorted(groups.items()):
    r=min(rs,key=lambda x:int(x['sub_num']))
    assert len({x['tns_name'] for x in rs})==1
    assert len({x['repeater_name'] for x in rs})==1
    assert len({x['sub_num'] for x in rs})==len(rs)
    source=r['repeater_name'] or r['tns_name']
    key=hashlib.sha256(('K3-v01|'+source).encode()).hexdigest()
    ra,dec,dm=map(numeric,(r['ra'],r['dec'],r['dm_fitb']))
    sky=ra is not None and dec is not None and 0<=ra<360 and -90<=dec<=90
    quality=all(x['excluded_flag']=='0' and x['sidelobe_flag']=='0' for x in rs)
    eligible=sky and quality and dm is not None and dm>0
    events.append(dict(id=eid,name=r['tns_name'],source=source,repeat=bool(r['repeater_name']),ra=ra,dec=dec,dm=dm,sky=sky,quality=quality,eligible=eligible,eval=int(key,16)%5==0,subbursts=len(rs),exposure=numeric(r['exp_up'])))
train=[x for x in events if x['eligible'] and not x['eval']]
test=[x for x in events if x['eligible'] and x['eval']]
assert not {x['source'] for x in train}&{x['source'] for x in test}
lo,hi=quantile([x['dm'] for x in train],.01),quantile([x['dm'] for x in train],.99)
# Mask event and source names during application of frozen numeric thresholds.
masked=[(hashlib.sha256(('K3-mask|'+x['id']).encode()).hexdigest(),x['dm']) for x in test]
assert len({i for i,d in masked})==len(masked)
frozen={'plan_sha256':sha(P/'PLAN.json'),'calibration_events':len(train),'low_dm':lo,'high_dm':hi,'evaluation_count':len(test),'measurement':'representative fitburst DM, pc cm^-3'}
(P/'FREEZE.json').write_text(json.dumps(frozen,indent=2),encoding='utf-8')
def flag(v):
    return 'low' if v<lo else 'high' if v>hi else 'within'
preds=[{'masked_id':i,'dm':d,'flag':flag(d)} for i,d in masked]
(P/'MASKED-SCORES.json').write_text(json.dumps(preds,indent=2),encoding='utf-8')
lookup={q['masked_id']:q['flag'] for q in preds}
for x in events:
    x['flag']=lookup.get(hashlib.sha256(('K3-mask|'+x['id']).encode()).hexdigest(),'not evaluated')
counts=collections.Counter(p['flag'] for p in preds)
assert sum(counts.values())==len(test)
assert counts['low']+counts['high']==sum(x['flag'] in ('low','high') for x in events)
assert len(events)==4539 and sum(x['subbursts'] for x in events)==5045
assert quantile([0,10],.5)==5 and numeric('NaN') is None and numeric('') is None
assert flag(lo)=='within' and flag(hi)=='within'
assert not any(x['flag'] in ('low','high','within') and (not x['eligible'] or not x['eval']) for x in events)
result={'catalog':'CHIME/FRB Catalog 2 v20251231','catalog_rows':len(rows),'unique_events':len(events),'repeating_sources':len(repeaters),'valid_sky':sum(x['sky'] for x in events),'quality_and_dm_eligible':len(train)+len(test),'calibration_events':len(train),'evaluation_events':len(test),'calibration_sources':len({x['source'] for x in train}),'evaluation_sources':len({x['source'] for x in test}),'source_overlap':0,'flag_counts':dict(counts),'low_dm':lo,'high_dm':hi,'input_sha256':plan['sha256'],'frozen_scores_sha256':sha(P/'MASKED-SCORES.json'),'limitations':'Exploratory identity-masked screening only. No alien class labels, no ET detection, no calibrated population-level probability, no exposure/redshift model, no independent astronomical validation. Tail DM is often ordinary propagation. This checks process and catalog accounting, not technology.'}
(P/'RESULT.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
# Smaller embedded map: actual coordinates only; do not use missing positions.
mapdata=[{k:x[k] for k in ('name','source','ra','dec','dm','repeat','flag','quality')} for x in events if x['sky']]
html=(P/'template.html').read_text(encoding='utf-8').replace('%%DATA%%',json.dumps({'result':result,'events':mapdata},separators=(',',':'),ensure_ascii=True).replace('<','\\u003c'))
(P/'K3-Workbench.html').write_text(html,encoding='utf-8')
print(json.dumps(result,indent=2))

