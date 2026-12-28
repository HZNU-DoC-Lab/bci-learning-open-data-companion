"""Independent implementation of the R21 follow-up. Read visit summaries only."""
import numpy as np, pandas as pd, scipy, json, warnings, hashlib
import statsmodels.api as sm
from pathlib import Path
import sys
cache,reference,out=map(Path,sys.argv[1:4])
summary=json.loads(reference.read_bytes())
assert hashlib.sha256(cache.read_bytes()).hexdigest()==summary['input_digest']
v=pd.DataFrame(json.loads(cache.read_bytes())['visits'],columns=['participant','session','n','k','success_first','success_last']).sort_values(['participant','session'])
v['pct']=v.k/v.n*100
g=v.pivot(index='participant',columns='session',values='pct')
v['visits']=v.groupby('participant').session.transform('max')
last=g.ffill(axis=1).iloc[:,-1]
followed=g[3].notna()
assert followed.sum()==61
rng=np.random.default_rng(20261209)
delta=(last-g[2])[followed].values
np.testing.assert_allclose([delta.mean(),*np.percentile(rng.choice(delta,(2000,61),replace=True).mean(1),[2.5,97.5])],[summary['gains']['second_to_last_followed'][k] for k in ['mean','lo','hi']],atol=1e-10,rtol=0)
train=v[(v.session>1)&(v.visits>2)].copy()
train['open_all']=train.success_first*100
train['close_all']=train.success_last*100
train['next_open']=train.groupby('participant').open_all.shift(-1)
train['prior_close']=train.close_all
train['gap']=train.next_open-train.prior_close
train['time']=train.session-5
paired=train.dropna(subset=['gap'])
checks={'implementation':sm.__version__,'training_visits':len(train),'pairs':len(paired),'mixed':{},'influence':{}}
for name in ['next_open','prior_close','gap','open_all','close_all','gap_intercept_only']:
    df=train if name.endswith('_all') else paired
    ri=name=='gap_intercept_only'
    key='gap' if ri else name
    x=sm.add_constant(df.time,has_constant='add')
    model=sm.MixedLM(df[key],x,df.participant,exog_re=None if ri else x)
    with warnings.catch_warnings(record=True) as ws:
        fit=model.fit(reml=True,method='powell',maxiter=1000,xtol=1e-9,ftol=1e-12,disp=False)
    checks['mixed'][name]=dict(converged=bool(fit.converged),slope=fit.fe_params.time,se=fit.bse_fe.time,
            conf=fit.conf_int().loc['time'].tolist(),cov_eigenvalues=np.linalg.eigvalsh(fit.cov_re).tolist(),warnings=[str(y.message) for y in ws])
    if not ri:
        slopes=np.array([np.polyfit(u.time,u[key],1)[0] for _,u in df.groupby('participant')])
        assert np.isclose(slopes.mean(),summary['training'][key+'_slope']['mean'])
        omit=(slopes.sum()-slopes)/(len(slopes)-1)
        checks['influence'][name]={'equal_people':float(slopes.mean()),'leave_one_out_range':[float(omit.min()),float(omit.max())]}
        checks['mixed'][name]['absolute_slope_error']=abs(fit.fe_params.time-summary['mixed'][key]['slope'])
    print(name,fit.converged,round(fit.fe_params.time,7),np.round(fit.conf_int().loc['time'].values,5),len(ws),checks['mixed'][name].get('absolute_slope_error',''))
out.write_text(json.dumps(checks,indent=2,allow_nan=False)+'\n')

