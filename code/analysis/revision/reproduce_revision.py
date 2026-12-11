"""Portable reproduction of revision regression specifications. Writes regenerated/ only.
Run from repository root: python -B code/analysis/revision/reproduce_revision.py
Original saved outputs are never overwritten. Derived inputs do not reconstruct lyric text.
"""
from pathlib import Path
import pandas as pd,numpy as np,patsy
import statsmodels.formula.api as smf
R=Path(__file__).resolve().parents[3];O=Path(__file__).resolve().parent/'regenerated'
G=['pop','rock','gospel','r&b','rap','country','reggae']
def main():
 O.mkdir(exist_ok=True)
 d=pd.read_csv(R/'data/final_analysis_dataset_public.csv');s=pd.read_csv(R/'data/revision_sensitivity_inputs.csv')
 d=d.merge(s,on='song_id',validate='one_to_one');assert len(d)==561
 d['genre']=pd.Categorical(d.genre,categories=G,ordered=True)
 models=[];effects=[]
 for family in ['aggregation','artist_year']:
  for spec in ['A','B','C','D']:
   for metric in ['MDD','MHD']:
    v=d.copy();v['y']=v[metric+'_weighted'] if family=='aggregation' and spec in ['B','D'] else v[metric]
    length=v[metric+'_eligible_avg_line_length'] if family=='aggregation' and spec in ['C','D'] else v.avg_line_length
    center=length.mean();v['length_c']=length-center;v['year_c']=v.ceremony_year-v.ceremony_year.mean()
    formula='y ~ C(genre) '+('*' if metric=='MDD' else '+')+' length_c'
    if family=='artist_year' and spec in ['C','D']:formula+=' + year_c'
    fit=smf.wls(formula,v,weights=v.artist_weight) if family=='artist_year' and spec in ['B','D'] else smf.ols(formula,v)
    for cov in ['HC3','CR1']:
     r=fit.fit(cov_type='HC3',use_t=True) if cov=='HC3' else fit.fit(cov_type='cluster',cov_kwds={'groups':v.primary_artist,'use_correction':True,'df_correction':True},use_t=True)
     meta={'family':family,'specification':spec,'measure':metric,'covariance':cov}
     inds=[i for i,t in enumerate(r.params.index) if ':' in t];joint=r.f_test(np.eye(len(r.params))[inds]) if inds else None
     models.append(dict(**meta,R_squared=r.rsquared,interaction_p=float(joint.pvalue) if joint else None))
     def design(g,x):return np.asarray(patsy.build_design_matrices([r.model.data.design_info],pd.DataFrame({'genre':[g],'length_c':[x-center],'year_c':[0]}))[0])[0]
     def effect(c,kind,g1,g2='',x=None,family_n=1):
      t=r.t_test(c);ci=np.asarray(t.conf_int()).ravel();p=float(np.asarray(t.pvalue).item());effects.append(dict(**meta,kind=kind,group1=g1,group2=g2,line_length=x,estimate=float(np.asarray(t.effect).item()),SE=float(np.asarray(t.sd).item()),ci95_lower=ci[0],ci95_upper=ci[1],p=p,p_bonferroni=min(1,p*family_n)))
     for g in G:
      effect(design(g,center+1)-design(g,center),'slope',g)
      for x in [8,9]:effect(design(g,x),'prediction',g,x=x)
     for i,g in enumerate(G):
      for h in G[i+1:]:
       if metric=='MDD':effect(design(g,center+1)-design(g,center)-design(h,center+1)+design(h,center),'slope_difference',g,h,family_n=21)
       for x in [8,9]:effect(design(g,x)-design(h,x),'conditional_pair',g,h,x,21)
 pd.DataFrame(models).to_csv(O/'models.csv',index=False);pd.DataFrame(effects).to_csv(O/'effects.csv',index=False)
 print('Saved reproduction outputs in',O.relative_to(R))
if __name__=='__main__':main()
