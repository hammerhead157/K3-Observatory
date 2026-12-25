from pathlib import Path
import csv,json,hashlib,math
P=Path(__file__).resolve().parent
B=P/'baseline-0.1'
X=P/'crossmatch'
d=json.loads((P/'DATA.json').read_text(encoding='utf-8'))
x=json.loads((X/'crossmatch.json').read_text(encoding='utf-8'))
assert d['crossmatch']==x
catalog={e['name']:e for e in d['events']}
assert len(x['matches'])==5 and len({m['name'] for m in x['matches']})==5
assert all(m['name'] in catalog for m in x['matches'])
assert sum(m['published_group']=='Pass' for m in x['matches'])==1
assert sum(m['published_group']=='NoPass' for m in x['matches'])==4
assert len({m['source_id'] for m in x['matches']})==5
assert x['counts']['reference_valid_ids']==x['counts']['matched_bursts']+x['counts']['unmatched_valid_reference_ids']+x['counts']['ambiguous_catalog_ids']
assert x['counts']['caption_reference_rows']==37 and x['counts']['visible_transcribed_rows']==36
assert x['counts']['ambiguous_reference_ids']==len(x['ambiguous_reference_ids'])==1
assert all(isinstance(n,str) and len(n)==6 and n.isdigit() for n in x['ambiguous_reference_ids'])
for m in x['matches']:
    e=catalog[m['name']]
    assert m['event_id']==e['id'] and m['source_id']==e['source']
    assert m['catalog_ra_deg']==e['ra'] and m['catalog_dec_deg']==e['dec']
    assert m['catalog_dm_fitb_pc_cm3']==e['dm']
    assert m['catalog_quality_all_subbursts']==e['quality']
    assert m['host_z_uncertainty'] is None and 'unknown' in m['depth_status']
    assert ('evaluation' if e['eval'] else 'calibration')==m['v01_split']
    assert m['sky_separation_deg']>=0 and abs(m['catalog_dm_fitb_pc_cm3']-m['published_dm_obs_pc_cm3']-m['dm_catalog_minus_published_pc_cm3'])<1e-10
assert sum(catalog[m['name']]['flag']=='low' for m in x['matches'])==1
assert sum(not catalog[m['name']]['eligible'] for m in x['matches'])==1
assert x['controls']['actual_identity_negative_hits']==0
assert len(x['controls']['actual_redshift_pairs'])==1
assert 'not run' in x['controls']['statistical_inference']
s=x['controls']['synthetic']
assert s['matched_redshift_null_pc_cm3']==0 and s['planted_signal_pc_cm3']==s['recovered_matched_signal_pc_cm3']==40
assert x['input_sha256']['chime_catalog']==d['meta']['catalog_sha256']
assert hashlib.sha256((X/'crossmatch.json').read_bytes()).hexdigest()=='e01f8647c9087b9d668880f8ab9d613a27aa34dc659dc00c3bb154191479d017'
print('PASS: five unique locally supplied identities, catalog dossier fields, unchanged partition, published group aggregates, and controls.')

