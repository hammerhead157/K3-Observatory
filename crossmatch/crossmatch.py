"""K3 v0.2 descriptive public catalog join; no new filament geometry.
Run: python crossmatch.py --catalog chimefrbcat2.csv
Outputs crossmatch.json. All computations standard library.
"""
import argparse,csv,hashlib,json,math,re,collections,statistics,random
from pathlib import Path
P=Path(__file__).resolve().parent
SOURCE="https://arxiv.org/html/2508.19861v2#S2.T1"
DOI="https://doi.org/10.3847/1538-4357/ae1a7c"
CATALOG="https://doi.org/10.11570/25.0066"
HASH="5108ada779d279a2547d9f9e73ae25bfdd40d8496d6ba7255ec29c6629057a48"
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):
    with p.open(encoding="utf-8-sig",newline="") as f:return list(csv.DictReader(f))
def num(s):
    try:
        v=float(s)
        return v if math.isfinite(v) else None
    except (ValueError,TypeError):return None
def canon(s):
    # YYMMDD suffix is mandatory. No fuzzy or calendar-date-only guesses.
    return "FRB20"+s if re.fullmatch(r"\d{6}[A-Z]",s) else None
def separation(ra,dec,rb,db):
    if None in (ra,dec,rb,db):return None
    a,b,c,d=map(math.radians,(ra,dec,rb,db))
    h=math.sin((b-d)/2)**2+math.cos(b)*math.cos(d)*math.sin((a-c)/2)**2
    return math.degrees(2*math.asin(math.sqrt(max(0,min(1,h)))))
def point_depth(host_z,host_err,filament_z,filament_halfwidth):
    if host_z is None or host_err is None or filament_z is None or filament_halfwidth is None:return "unknown"
    if host_z+host_err<filament_z-filament_halfwidth:return "behind host"
    if filament_z+filament_halfwidth<host_z-host_err:return "foreground depth only"
    return "overlapping depth ranges"
def diff(xs):
    a=[r[2] for r in xs if r[1]]
    b=[r[2] for r in xs if not r[1]]
    return statistics.mean(a)-statistics.mean(b) if a and b else None
def within(xs):
    # Equal-weight strata with both groups, fixed before evaluating fixture.
    bins=collections.defaultdict(list)
    for x in xs:bins[x[0]].append(x)
    ds=[diff(v) for v in bins.values()]
    ds=[v for v in ds if v is not None]
    return statistics.mean(ds) if ds else None
def tests():
    # Deliberate synthetic imbalance, not observed data or astronomical inference.
    base=[(0,True,100)] + [(0,False,100)]*3 + [(1,True,500)]*3 + [(1,False,500)]
    planted=[(z,g,d+(40 if g else 0)) for z,g,d in base]
    assert diff(base)==200 and within(base)==0
    assert within(planted)==40
    rng=random.Random(741)
    perm=[]
    for _ in range(1000):
        sample=[]
        for z in (0,1):
            sub=[x for x in planted if x[0]==z]; labels=[x[1] for x in sub];rng.shuffle(labels)
            sample.extend((z,g,row[2]) for g,row in zip(labels,sub))
        perm.append(within(sample))
    assert abs(statistics.mean(perm))<2
    assert point_depth(.3,.01,.1,.025)=="foreground depth only"
    assert point_depth(.1,.01,.3,.025)=="behind host"
    assert point_depth(.1,.03,.15,.025)=="overlapping depth ranges"
    assert point_depth(.1,None,.05,.025)=="unknown"
    assert abs(separation(359,0,1,0)-2)<1e-10
    # Fictional future-date identifier syntax fixture; not an observed FRB.
    assert canon("991231") is None and canon("991231Z")=="FRB20"+"991231Z"
    return {"label":"SYNTHETIC ONLY — not measured sky data","raw_redshift_imbalance_pc_cm3":diff(base),"matched_redshift_null_pc_cm3":within(base),"planted_signal_pc_cm3":40,"recovered_matched_signal_pc_cm3":within(planted),"within_stratum_label_shuffle_seed":741,"shuffle_draws":1000,"shuffle_mean_pc_cm3":statistics.mean(perm),"unit_assertions":9}
def main():
    parser=argparse.ArgumentParser();parser.add_argument("--catalog",type=Path,default=P/"chimefrbcat2.csv");args=parser.parse_args()
    p=args.catalog; assert sha(p)==HASH,"Original CHIME CSV mismatch"
    fixture=P/"mo-table1-transcribed.csv"; table=read(fixture); rows=read(p)
    masked_path=p.parent/"MASKED-SCORES.json"
    assert sha(masked_path)=="11aa5e11c3ab16d6d567a057fc7acd9cd8bf55417a126c135979b287ec278cd4","Frozen v0.1 masked scores changed"
    frozen_scores={r["masked_id"]:r["flag"] for r in json.loads(masked_path.read_text(encoding="utf-8-sig"))}
    assert len(frozen_scores)==740
    assert len(table)==36 and len({r["published_id"] for r in table})==36
    assert sum(r["reported_group"]=="Pass" for r in table)==7 and sum(int(r["reported_crossings"] or 0) for r in table)==12
    assert len(rows)==5045
    # Key every Catalog 2 burst by exact TNS name. If not a unique event ID, refuse.
    grouped=collections.defaultdict(list)
    for r in rows:grouped[r['tns_name']].append(r)
    assert len(grouped)==4539
    eligible={canon(r["published_id"]):r for r in table if canon(r["published_id"])}
    assert len(eligible)==35
    ambiguous_ids=[r["published_id"] for r in table if not canon(r["published_id"])]
    assert len(ambiguous_ids)==1
    matches=[];rejected=[];not_found=[]
    for name,r in eligible.items():
        rr=grouped.get(name)
        if not rr:not_found.append(name);continue
        ids={q["event_id"] for q in rr}
        if len(ids)!=1:rejected.append(name);continue
        q=min(rr,key=lambda x:int(x["sub_num"]))
        z=float(r["host_z"]); obs=float(r["dm_obs_pc_cm3"]);dm=num(q["dm_fitb"])
        ra,dec,raerr,decerr=map(num,(q["ra"],q["dec"],q["ra_err"],q["dec_err"]))
        pra,pdec=map(float,(r["ra_deg"],r["dec_deg"]))
        sep=separation(ra,dec,pra,pdec)
        zs=[float(x) for x in r["reported_filament_z_centers"].split(";") if x]
        # Published filament bin centers +/- .025, source z uncertainty absent.
        # Therefore neither foreground certainty nor physical intersection rechecked.
        source=q["repeater_name"] or q["tns_name"]
        split="evaluation" if int(hashlib.sha256(("K3-v01|"+source).encode()).hexdigest(),16)%5==0 else "calibration"
        ra_delta=None if ra is None else (ra-pra+180)%360-180
        dec_delta=None if dec is None else dec-pdec
        # Axis-coordinate residuals are not a joint confidence or identification test.
        ra_over=None if ra_delta is None or raerr is None else abs(ra_delta)>raerr
        dec_over=None if dec_delta is None or decerr is None else abs(dec_delta)>decerr
        frozen_flag=frozen_scores.get(hashlib.sha256(("K3-mask|"+q["event_id"]).encode()).hexdigest(),"not evaluated")
        matches.append({"name":name,"source_url":SOURCE,"journal_doi":DOI,"catalog_doi":CATALOG,
          "host_z":z,"host_z_uncertainty":None,"status":"published "+r["reported_group"],"published_group":r["reported_group"],
          "event_id":q["event_id"],"source_id":source,"v01_split":split,"v01_frozen_dm_flag":frozen_flag,"catalog_subbursts":len(rr),
          "catalog_quality_all_subbursts":all(x["excluded_flag"]=="0" and x["sidelobe_flag"]=="0" for x in rr),
          "catalog_ra_deg":ra,"catalog_dec_deg":dec,"catalog_ra_err_deg":raerr,"catalog_dec_err_deg":decerr,
          "published_ra_deg":pra,"published_dec_deg":pdec,"sky_separation_deg":sep,"ra_coordinate_residual_deg":ra_delta,"dec_coordinate_residual_deg":dec_delta,"ra_residual_exceeds_catalog_axis_error":ra_over,"dec_residual_exceeds_catalog_axis_error":dec_over,"axis_flag_scope":"Raw coordinate-axis residual only, not a joint confidence test; no independent localized error covariance or host uncertainty.",
          "catalog_dm_fitb_pc_cm3":dm,"catalog_dm_fitb_error_pc_cm3":num(q["dm_fitb_err"]),
          "published_dm_obs_pc_cm3":obs,"dm_catalog_minus_published_pc_cm3":None if dm is None else dm-obs,
          "reported_crossings":int(r["reported_crossings"]) if r["reported_crossings"] else None,
          "reported_filament_z_bin_centers":zs,"depth_status":"unknown (host uncertainty and independent filament geometry unavailable)",
          "details":f"Exact TNS name; paper group {r['reported_group']}, z={z}; reported total DM {obs} pc cm^-3. Published classification only; no independent geometric match."})
    # Identity negative controls: impossible synthetic TNS names; do not confuse with sky null.
    assert not any(f"FRB190001{d:02}Z" in grouped for d in range(1,32))
    # Deterministic sky-pair permutation of the actual five known reference positions;
    # same footprint and count, descriptive identity sanity check only.
    assert len(matches)>=2
    rotated=matches[1:]+matches[:1]
    offset=[separation(x["catalog_ra_deg"],x["catalog_dec_deg"],y["published_ra_deg"],y["published_dec_deg"]) for x,y in zip(matches,rotated)]
    actual=[x["sky_separation_deg"] for x in matches if x["sky_separation_deg"] is not None]
    shuffled=[x for x in offset if x is not None]
    # Actual nearest-host-z reference for each Pass, separately record available candidates.
    # A fixed caliper of 0.05, cannot support inference given only 1 Pass and no
    # controlled Milky Way/host contribution, selection or common footprint.
    caliper=.05
    pairs=[]
    for m in matches:
        if m["published_group"]!="Pass":continue
        alternatives=[n for n in matches if n["published_group"]=="NoPass" and n["host_z"]>0 and m["host_z"]>0 and abs(n["host_z"]-m["host_z"])<=caliper]
        if alternatives:
            n=min(alternatives,key=lambda q:(abs(q["host_z"]-m["host_z"]),q["name"]))
            pairs.append({"pass":m["name"],"nopass":n["name"],"absolute_redshift_gap":abs(n["host_z"]-m["host_z"]),"observed_total_dm_difference_pc_cm3":m["published_dm_obs_pc_cm3"]-n["published_dm_obs_pc_cm3"]})
    synthetic=tests()
    assert len(matches)+len(rejected)+len(not_found)==35
    counts={"caption_reference_rows":37,"visible_transcribed_rows":36,"reference_valid_ids":35,"ambiguous_reference_ids":1,"matched_bursts":len(matches),"matched_sources":len({x["source_id"] for x in matches}),"matched_pass":sum(x["published_group"]=="Pass" for x in matches),"matched_nopass":sum(x["published_group"]=="NoPass" for x in matches),"unmatched_valid_reference_ids":len(not_found),"ambiguous_catalog_ids":len(rejected),"actual_redshift_pairs":len(pairs)}
    result={"title":"Mo et al. Table 1 × CHIME/FRB Catalog 2 — exact identifier cross-match",
      "summary":f"{len(matches)} matching named bursts ({counts['matched_pass']} published Pass, {counts['matched_nopass']} published NoPass); descriptive only.",
      "source_url":SOURCE,"journal_doi":DOI,"catalog_doi":CATALOG,"citation":"Mo, Zhu, Yang, Zheng & Feng (2025), ApJ 995:183, Table 1; arXiv 2508.19861v2. CHIME/FRB Collaboration, Catalog 2 v20251231.",
      "method":"Manually transcribed 36 visible factual rows from arXiv v2 Table 1; publisher article corroborates table and some individual entries. Caption says 37, so one missing or unrendered row is not invented. Expand only complete six-digit date plus letter to exact TNS names; reject ambiguous names, require unique CHIME event ID, choose smallest sub_num. Record position separation and total DM consistency as cross-catalog diagnostics (not a new association or localization confidence test). Preserve original CHIME split and quality flags; no tuning. Matched control is exploratory nearest positive host redshift within 0.05, with no inference. Synthetic checks explicitly separate.",
      "limitations":f"No independent filament spine, host-redshift uncertainties, survey selection footprint, exposure correction, correlated source model, or host/Milky Way DM subtraction. Published labels only. NoPass means no crossing in paper's selected catalog, not absent cosmic web. Counts differ from caption; FRB {ambiguous_ids[0]} suffix missing. Exact identity does not guarantee consistency at reported localization precision. No significance, causal effect or technology claim. Complete full reference table and independent geometry before analysis.",
      "counts":counts,"controls":{"actual_redshift_match_caliper":caliper,"actual_redshift_pairs":pairs,"statistical_inference":"not run; one published Pass in overlap and insufficient confounder controls","actual_identity_negative_impossible_names":31,"actual_identity_negative_hits":0,"actual_sky_separation_deg":actual,"rotated_position_null_deg":shuffled,"actual_sky_separation_median_deg":statistics.median(actual) if actual else None,"rotated_position_null_median_deg":statistics.median(shuffled) if shuffled else None,"sky_null_scope":"fixed cyclic rotation among matched catalog rows, descriptive only; no all-sky null or statistical p-value","synthetic":synthetic},
      "matches":matches,"unmatched_valid_ids":not_found,"ambiguous_reference_ids":ambiguous_ids,"ambiguous_catalog_ids":rejected,
      "input_sha256":{"chime_catalog":sha(p),"transcribed_reference":sha(fixture),"v01_masked_scores":sha(masked_path)}}
    (P/"crossmatch.json").write_text(json.dumps(result,indent=2,allow_nan=False),encoding="utf-8")
    print(json.dumps({"counts":counts,"controls":result["controls"],"matches":[{k:m[k] for k in ("name","sky_separation_deg","dm_catalog_minus_published_pc_cm3","v01_split","catalog_quality_all_subbursts")} for m in matches]},indent=2))
if __name__=="__main__":main()


