"""Exploratory follow-up to the visit analysis. Behaviour only. Output aggregate data only."""
from pathlib import Path
import sys,os,json,hashlib,warnings
import numpy as np
import pandas as pd
from scipy.optimize import minimize
import scipy
base=Path(__file__).resolve().parent
code=Path(sys.argv[1]).resolve()
cached=Path(sys.argv[2]).resolve()
dest=Path(sys.argv[3])
sys.path.insert(0,str(code))
from bci_learning.visits.comparisons import calc
def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
assert digest(code/'bci_learning/visits/comparisons.py')=='eb53e676a97a4963c87a91d7290473c5d70265618c5667f9d061b8713944378f'
assert digest(cached)=='1ff3d29b0c795533e0d578c2e6deb5fb6de4d94b25903223678decc74e41e572'
cols=['participant','session','k','n','success','success_first','success_last']
v=pd.DataFrame(json.loads(cached.read_bytes())['visits'],columns=cols).sort_values(cols[:2])
assert len(v)==577 and not v.duplicated(cols[:2]).any() and not v.isna().any().any()
assert v.n.sum()==86549 and v.k.sum()==44314 and (v.n>0).all()
np.testing.assert_allclose(v.k/v.n,v.success,rtol=0,atol=1e-14)
assert v[['success','success_first','success_last']].apply(lambda s:s.between(0,1).all()).all()
people=[d for _,d in v.groupby('participant')]
assert len(people)==62 and all(list(g.session)==list(range(1,len(g)+1)) for g in people)
tr=[d for d in people if len(d)>=3]
assert len(tr)==61 and sum(len(d)-2 for d in tr)==453
def delta(i,j,groups):
    return np.array([g.success.iloc[j]-g.success.iloc[i] for g in groups])
gains={
    'first_to_last':delta(0,-1,people),'first_to_second':delta(0,1,people),
    'second_to_last_all_including_structural_zero':delta(1,-1,people),
    'second_to_last_followed':delta(1,-1,tr),'first_to_last_followed':delta(0,-1,tr),
    'first_to_second_followed':delta(0,1,tr)}
np.testing.assert_allclose(gains['first_to_second']+gains['second_to_last_all_including_structural_zero'],gains['first_to_last'],atol=1e-14)
out={'type':'exploratory analysis of visit-level behaviour only','software':[sys.version.split()[0],np.__version__,pd.__version__,scipy.__version__],
     'input_digest':digest(cached),'total':len(v),'visits_by_person':{int(k):int(g) for k,g in v.groupby('participant').size().value_counts().items()},
     'gains':{k:calc(y) for k,y in gains.items()},'early_fraction_of_group_mean_gain':gains['first_to_second'].mean()/gains['first_to_last'].mean()}
def slope(y):
    x=np.arange(len(y));x=x-x.mean()
    return (x@y)/(x@x)
def series(g,trim):
    o=g.success_first.to_numpy()[trim:]
    c=g.success_last.to_numpy()[trim:]
    a,b=o[1:],c[:-1]
    return dict(next_open=a,prior_close=b,gap=a-b,open_all=o,close_all=c,step=np.diff(o))
for name,groups,trim in [('all',people,0),('training',tr,1)]:
    series_list=[series(g,trim) for g in groups]
    stats={z:calc([s[k].mean() for s in series_list]) for z,k in [('opening','step'),('close','gap')]}
    pairs=[s for s in series_list if len(s['gap'])>1]
    for k in ('gap','next_open','prior_close','open_all','close_all'):
        stats[k+'_slope']=calc([slope(s[k]) for s in pairs])
    for s in pairs:assert abs(slope(s['gap'])-slope(s['next_open'])+slope(s['prior_close']))<1e-12
    out[name]=stats
published=pd.read_csv(code/'data/figures/return.csv').set_index('endpoint')
for k in ['opening','close','slope']:
    for name,pre in [('training','train'),('all','all')]:
        col=k if k!='slope' else 'gap_slope'
        rec=out[name][col]
        for z in ['n','mean','lo','hi','positive','negative','p']:
            assert abs(rec[z]-published.loc[pre+'_'+k,z])<1e-9,(k,z)
assert abs(out['gains']['first_to_last']['mean']-11.623655913978496)<1e-9
out['training_slope_pairs']=sum(len(s['gap']) for s in pairs)
out['training_slope_people']=len(pairs)
out['all_training_visits_for_trends']=sum(len(s['open_all']) for s in pairs)
assert len(pairs)==61
def reml(k):
    # Fixed and correlated participant-specific intercept and linear visit slope.
    # Relative variance LL' + independent residual variance. Profile residual variance by REML.
    rows=[]
    for s in pairs:
        y=s[k]*100
        x=np.arange(len(y),dtype=float)+2-5
        X=np.column_stack([np.ones_like(x),x])
        rows.append((X,y))
    n=sum(len(y) for _,y in rows)
    def profile(p,details=False):
        L=np.array([[p[0],0.],[p[1],p[2]]])
        D=L@L.T
        logdet=0.
        G=np.zeros((3,3))
        for X,y in rows:
            V=X@D@X.T+np.eye(len(y))
            Z=np.column_stack([X,y])
            logdet+=np.linalg.slogdet(V)[1]
            G+=Z.T@np.linalg.solve(V,Z)
        inv=np.linalg.inv(G[:2,:2])
        beta=inv@G[:2,2]
        scale=(G[2,2]-beta@G[:2,2])/(n-2)
        ll=logdet+np.linalg.slogdet(G[:2,:2])[1]+(n-2)*np.log(scale)
        if not details:return ll
        se=np.sqrt((inv*scale)[1,1])
        return dict(nobs=n,people=len(rows),slope=beta[1],se=se,lo=beta[1]-1.95996398454*se,hi=beta[1]+1.95996398454*se,random_covariance=(D*scale).tolist(),residual_variance=scale,boundary=bool(np.linalg.eigvalsh(D)[0]<1e-6))
    opts=[minimize(profile,x,method='L-BFGS-B',bounds=[(0,None),(None,None),(0,None)],options={'ftol':1e-13,'gtol':1e-7}) for x in ([0.5,0.,0.1],[1.,-0.1,0.2],[0.1,0.,0.])]
    best=min(opts,key=lambda x:x.fun)
    assert sum(abs(r.fun-best.fun)<1e-5 for r in opts)>=2
    result=profile(best.x,True)
    result['converged_starts']=sum(r.success and abs(r.fun-best.fun)<1e-5 for r in opts)
    if not result['converged_starts']:raise ValueError('optimizer failed')
    return result
out['mixed']={k:reml(k) for k in ['next_open','prior_close','gap','open_all','close_all']}
out['uncertainty']='calc: participant-level percentile bootstrap, 2,000 draws, seed 20261209. Mixed: REML, nominal normal limits from GLS covariance given fitted variance components. Additional analyses exploratory, unadjusted.'
dest.write_text(json.dumps(out,indent=2,allow_nan=False,default=lambda y:y.item())+'\n')
print('Matched all six published contrasts and original first-to-last estimate.')
for item in ['gains','training','mixed']:
    print(item)
    for k,r in out[item].items():
        print(k,r.get('n',r.get('nobs')),*[round(r[z],4) for z in (('mean' if 'mean' in r else 'slope'),'lo','hi')],r.get('boundary',''))

