"""Recreate an aggregate review table from the two recorded analyses."""
import csv,json,sys
from pathlib import Path
root=Path(sys.argv[1])
s=json.loads((root/'summary.json').read_text(encoding='utf-8'))
c=json.loads((root/'crosscheck.json').read_text(encoding='utf-8'))
assert s['training_slope_people']==61
assert s['training_slope_pairs']==c['pairs']==453
assert s['all_training_visits_for_trends']==c['training_visits']==514
assert abs(s['training']['next_open_slope']['mean']-s['training']['prior_close_slope']['mean']-s['training']['gap_slope']['mean'])<1e-12
assert abs(s['gains']['first_to_last']['mean']-s['gains']['first_to_second']['mean']-s['gains']['second_to_last_all_including_structural_zero']['mean'])<1e-12
rows=[]
for scope in ('gains','all','training'):
    for k,v in s[scope].items():
        slope=k.endswith('_slope')
        if scope=='gains':
            unit='person contrast'
            n=v['n']
        elif 'all_slope' in k:
            unit='visits'
            n=514 if scope=='training' else 575
        else:
            unit='transitions'
            n=453 if scope=='training' else (514 if slope else 515)
        label={'close':'return_open_minus_prior_close','opening':'return_open_minus_prior_open'}.get(k,k)
        rows.append([scope,label,'participant mean',v['n'],unit,n,'pp/visit' if slope else 'pp',v['mean'],v['lo'],v['hi'],'participant percentile bootstrap 2000',v['positive'],v['negative'],v['n']-v['positive']-v['negative']])
for k,v in c['mixed'].items():
    assert v['converged'] and v.get('absolute_slope_error',0)<1e-6
    allruns=k.endswith('_all')
    rows.append(['training',k,'random intercept' if k.endswith('only') else 'random intercept and slope',61,'visits' if allruns else 'transitions',c['training_visits'] if allruns else c['pairs'],'pp/visit',v['slope'],*v['conf'],'REML Wald statsmodels','','',''])
with (root/'Visit-results.csv').open('w',newline='',encoding='utf-8-sig') as dst:
    w=csv.writer(dst)
    w.writerow(['period','contrast','method','people','observation_unit','observations','scale','estimate','lo95','hi95','interval_method','people_positive','people_negative','people_tied'])
    w.writerows(rows)
print(len(rows),'aggregate estimates checked')
