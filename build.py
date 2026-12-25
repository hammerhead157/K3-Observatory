"""K3 0.2: preserve 0.1 frozen split and measurements, expand dossier data.
No fitting on evaluation data; no extraterrestrial classification."""
from pathlib import Path
import csv,json,math,hashlib,collections,statistics,urllib.parse
P=Path(__file__).resolve().parent
B=P/'baseline-0.1'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def load(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def dump(p,x):p.write_text(json.dumps(x,indent=2,ensure_ascii=False,allow_nan=False),encoding='utf-8')
def num(x):
    try:
        v=float(x)
        return v if math.isfinite(v) else None
    except(TypeError,ValueError):return None
def qtl(x,p):
    a=sorted(x);t=p*(len(a)-1);i=int(t);return a[i]+(a[min(i+1,len(a)-1)]-a[i])*(t-i)
checks=0
def check(cond,msg):
    global checks
    if not cond:raise AssertionError(msg)
    checks+=1
# Verify pinned science inputs. The public staging tree deliberately excludes the original full release archive.
for line in (B/'BASELINE-INPUTS.sha256').read_text(encoding='utf-8-sig').splitlines():
    h,n=line.split('  ',1);check(sha(B/n)==h,'baseline '+n)
plan=load(B/'PLAN.json');frozen=load(B/'FREEZE.json');result=load(B/'RESULT.json');old=load(B/'MASKED-SCORES.json')
check(sha(B/'chimefrbcat2.csv')==plan['sha256'],'catalog hash')
check(sha(B/'PLAN.json')==frozen['plan_sha256'],'plan hash')
check(sha(B/'MASKED-SCORES.json')==result['frozen_scores_sha256'],'frozen masks hash')
with(B/'chimefrbcat2.csv').open(encoding='utf-8-sig',newline='')as f:rows=list(csv.DictReader(f))
check(len(rows)==5045,'rows')
groups=collections.defaultdict(list)
for r in rows:groups[r['event_id']].append(r)
check(len(groups)==4539,'events')
check(len({r['repeater_name'] for r in rows if r['repeater_name']})==83,'repeaters')
numeric_fields={'ra':'ra','dec':'dec','ra_err':'ra_err','dec_err':'dec_err','dm':'dm_fitb','dm_err':'dm_fitb_err','fluence':'fluence','fluence_err':'fluence_err','flux':'flux','flux_err':'flux_err','width':'width_fitb','width_err':'width_fitb_err','scat_time':'scat_time','scat_time_err':'scat_time_err','exp_up':'exp_up','exp_up_err':'exp_up_err','exp_low':'exp_low','exp_low_err':'exp_low_err','mjd_inf':'mjd_inf','mjd_inf_err':'mjd_inf_err','snr_fitb':'snr_fitb','gl':'gl','gb':'gb','peak_freq':'peak_freq','low_freq':'low_freq','high_freq':'high_freq','dm_exc_ne2001':'dm_exc_ne2001','dm_exc_ymw16':'dm_exc_ymw16','up_ft_68':'up_ft_68','up_ft_95':'up_ft_95','low_ft_68':'low_ft_68','low_ft_95':'low_ft_95','sp_idx':'sp_idx','sp_idx_err':'sp_idx_err','sp_run':'sp_run','sp_run_err':'sp_run_err','flag_frac':'flag_frac','chi_sq':'chi_sq','dof':'dof'}
score={r['masked_id']:r for r in old}
check(len(score)==len(old)==740,'unique old mask IDs')
events=[];cal=[];evaluation=[]
for eid,rs in sorted(groups.items()):
    r=min(rs,key=lambda x:int(x['sub_num']))
    # Same representative rule as 0.1.
    check(len({x['tns_name'] for x in rs})==1 and len({x['repeater_name'] for x in rs})==1 and len({x['sub_num'] for x in rs})==len(rs),'event group '+eid)
    source=r['repeater_name'] or r['tns_name']
    ev={k:num(r[field]) for k,field in numeric_fields.items()}
    ra,dec,dm=ev['ra'],ev['dec'],ev['dm']
    sky=ra is not None and dec is not None and 0<=ra<360 and -90<=dec<=90
    quality=all(x['excluded_flag']=='0' and x['sidelobe_flag']=='0' for x in rs)
    eligible=sky and quality and dm is not None and dm>0
    test=int(hashlib.sha256(('K3-v01|'+source).encode()).hexdigest(),16)%5==0
    mid=hashlib.sha256(('K3-mask|'+eid).encode()).hexdigest()
    flag='not evaluated'
    if eligible and test:
        check(mid in score and dm==score[mid]['dm'],'evaluation identity/DM '+eid)
        flag=score[mid]['flag']
        evaluation.append((source,mid,dm,flag))
    elif eligible:cal.append((source,dm))
    else:check(mid not in score,'excluded event in frozen evaluation '+eid)
    ev.update(id=eid,name=r['tns_name'],source=source,repeat=bool(r['repeater_name']),sky=sky,quality=quality,eligible=eligible,eval=test,flag=flag,subbursts=len(rs),representative_sub_num=int(r['sub_num']),quality_flags={'excluded':any(x['excluded_flag']!='0' for x in rs),'sidelobe':any(x['sidelobe_flag']!='0' for x in rs)},notes={'localization':r['ra_dec_notes'],'exposure':r['exp_notes'],'fluence':r['fluence_notes'],'fitburst':r['notes_fitb']},source_url='https://chime-frb.ca/catalogs/catalog2?q='+urllib.parse.quote(r['tns_name']))
    ev['localization_available']=sky and ev['ra_err'] is not None and ev['dec_err'] is not None and ev['ra_err']>=0 and ev['dec_err']>=0
    ev['exposure_available']=ev['exp_up'] is not None and ev['exp_low'] is not None
    events.append(ev)
check(len(cal)==result['calibration_events']==3329 and len(evaluation)==result['evaluation_events']==740,'split sizes')
check(not {s for s,d in cal}&{s for s,m,d,f in evaluation},'source disjoint')
check(set(m for s,m,d,f in evaluation)==set(score),'exact evaluation mask coverage')
lo,hi=qtl([d for s,d in cal],.01),qtl([d for s,d in cal],.99)
check((lo,hi)==(frozen['low_dm'],frozen['high_dm']),'exact calibration thresholds')
check(all(('low' if d<lo else 'high' if d>hi else 'within')==f for s,m,d,f in evaluation),'exact old predictions')
check(dict(collections.Counter(f for s,m,d,f in evaluation))==result['flag_counts'],'unchanged 13 flags')
check(sum(e['sky'] for e in events)==4509,'sky positions')
check(sum(e['subbursts'] for e in events)==5045,'rows preserved')
check(num('NaN') is None and num('') is None and num('inf') is None and num('0')==0,'missing-value semantics')
check(all((e['ra_err'] is None or isinstance(e['ra_err'],float)) for e in events),'numeric uncertainty')
available=[e for e in events if e['exposure_available']]
# Summary only. Per-source transits may be duplicated for repeat bursts, never sum as total sky exposure.
exposure={'events_both_transits_available':len(available),'events_any_transit_missing':len(events)-len(available),'upper_hours_min':min(e['exp_up'] for e in available),'upper_hours_median_event_weighted':statistics.median(e['exp_up'] for e in available),'upper_hours_max':max(e['exp_up'] for e in available),'lower_hours_min':min(e['exp_low'] for e in available),'lower_hours_max':max(e['exp_low'] for e in available),'scope':'Per-event representative reported source exposure; repeat bursts duplicate source exposures. No all-sky sensitivity or event-rate correction. Approximate observed detection footprint is declination >= -11 deg, not coverage completeness.'}
loc={'mapped':sum(e['sky'] for e in events),'with_both_coordinate_errors':sum(e['localization_available'] for e in events),'unmapped':sum(not e['sky'] for e in events),'confidence':'RA/Dec coordinate uncertainties in degrees; display axis bars only, not covariance, confidence ellipse, or host-distance error.'}
metadata={'version':'0.2','source_catalog':'CHIME/FRB Catalog 2 release 20251231','source_url':'https://chime-frb.ca/catalogs/catalog2','glossary_url':'https://chime-frb.ca/catalogs/catalog2#glossary','doi':'https://doi.org/10.11570/25.0066','paper':'https://arxiv.org/abs/2601.09399','baseline_manifest_sha256':sha(B/'BASELINE-INPUTS.sha256'),'catalog_sha256':sha(B/'chimefrbcat2.csv'),'stored_events':len(events),'missing_value_rule':'Missing/NaN/Inf -> null. Numeric zero stays zero. Preserve signed fit values as reported; physical meaning requires quality notes. Flux and fluence are lower limits. Scattering error absent: no claimed confidence bound.','representative_rule':'Smallest integer sub_num per event, exactly same as v0.1; original catalog preserves all 5,045 sub-burst rows.','location':loc,'exposure':exposure,'frozen_screening':'No new training or flag selection. Existing threshold and evaluation flag hash held unchanged; exploratory tail flags, not discovery.','checks':checks}
dump(P/'catalog-audit.json',metadata)
data={'result':result,'events':events,'meta':metadata,'crossmatch':None}
if(P/'crossmatch'/'crossmatch.json').is_file():data['crossmatch']=load(P/'crossmatch'/'crossmatch.json')
dump(P/'DATA.json',data)
if(P/'template.html').is_file():
    template=(P/'template.html').read_text(encoding='utf-8-sig')
    check(template.count('%%DATA%%')==1,'single HTML embed placeholder')
    embedded=json.dumps(data,separators=(',',':'),ensure_ascii=True,allow_nan=False).replace('<','\\u003c')
    (P/'K3-Observatory-0.2.html').write_text(template.replace('%%DATA%%',embedded),encoding='utf-8')
print(json.dumps({'checks':checks,'loc':loc,'exposure':exposure,'result':result,'crossmatch_embedded':data['crossmatch'] is not None},indent=2))

