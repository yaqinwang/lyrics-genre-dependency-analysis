from pathlib import Path
import pandas as pd,numpy as np,json
import statsmodels.formula.api as smf
ROOT=Path(__file__).resolve().parents[3]
import sys
sys.path.insert(0,str(ROOT/'code'))
import frozen_dataset_v1_1
frozen_dataset_v1_1.verified_path()
O=Path(__file__).resolve().parent/'regenerated'
O.mkdir(exist_ok=True)
d=pd.read_csv(ROOT/'data/final_analysis_dataset_public.csv');s=pd.read_csv(ROOT/'data/revision_sensitivity_inputs.csv');d=d.merge(s[['song_id','MDD_eligible_avg_line_length']],on='song_id',validate='one_to_one');d.genre=pd.Categorical(d.genre,categories=['pop','rock','gospel','r&b','rap','country','reggae']);d['x']=d.avg_line_length-d.avg_line_length.mean();d['weight']=1/d.primary_artist.map(d.primary_artist.value_counts());out=[];coef=[]
for metric in ['MDD','MHD']:
 for cov in ['HC3','CR1']:
  fit=smf.wls(metric+' ~ C(genre) + x',d,weights=d.weight);r=fit.fit(cov_type='HC3',use_t=True) if cov=='HC3' else fit.fit(cov_type='cluster',cov_kwds=dict(groups=d.primary_artist,use_correction=True,df_correction=True),use_t=True)
  inds=[i for i,t in enumerate(r.params.index) if t.startswith('C(genre)')];t=r.f_test(np.eye(len(r.params))[inds]);v=r.t_test('C(genre)[T.rap] = 0');out.append(dict(test='balanced additive',metric=metric,cov=cov,F=float(t.fvalue),p=float(t.pvalue),df_num=float(t.df_num),df_denom=float(t.df_denom),RapPop=float(v.effect.item()),SE=float(v.sd.item()),p_RapPop=float(v.pvalue),p_RapPop_Bonf6=min(1,float(v.pvalue)*6)))
  for k in r.params.index:coef.append(dict(metric=metric,cov=cov,term=k,b=r.params[k],SE=r.bse[k]))
for scope in ['all','eligible']:
 v=d.copy()
 if scope=='eligible':v.x=v.MDD_eligible_avg_line_length-v.MDD_eligible_avg_line_length.mean()
 for cov in ['OLS','HC3','CR1']:
  fit=smf.ols('MHD ~ C(genre)*x',v);r=fit.fit() if cov=='OLS' else fit.fit(cov_type='HC3',use_t=True) if cov=='HC3' else fit.fit(cov_type='cluster',cov_kwds=dict(groups=v.primary_artist,use_correction=True,df_correction=True),use_t=True)
  inds=[i for i,k in enumerate(r.params.index) if ':' in k];t=r.f_test(np.eye(len(r.params))[inds]);out.append(dict(test='MHD interaction',scope=scope,cov=cov,F=float(t.fvalue),p=float(t.pvalue),df_num=float(t.df_num),df_denom=float(t.df_denom)))
fit=smf.ols('MDD ~ C(genre)*x',d);r=fit.fit();idx=d.index[d.song_id=='7.7.1'][0];out.append(dict(test='7.7.1 leverage',length=float(d.loc[idx,'avg_line_length']),leverage=float(r.get_influence().hat_matrix_diag[idx])))
v=d[d.song_id!='7.7.1'];r=smf.ols('MDD ~ C(genre)*x',v).fit(cov_type='HC3',use_t=True);t=r.t_test('x + C(genre)[T.reggae]:x = 0');ci=t.conf_int().ravel();inds=[i for i,k in enumerate(r.params.index) if ':' in k];joint=r.f_test(np.eye(len(r.params))[inds]);out.append(dict(test='omit7.7.1 diagnostic',slope=float(t.effect.item()),SE=float(t.sd.item()),low=ci[0],high=ci[1],interaction_p=float(joint.pvalue)))
pd.DataFrame(out).to_csv(O/'verified_models.csv',index=False);pd.DataFrame(coef).to_csv(O/'balanced_additive_coefficients.csv',index=False);print(json.dumps(out,indent=2))
