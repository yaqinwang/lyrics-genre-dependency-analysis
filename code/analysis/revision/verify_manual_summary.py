"""Recalculate nominal kappa from public aggregate human contingency counts."""
from pathlib import Path
import csv
p=Path(__file__).resolve().parent/'results/human_agreement_summary.csv'
for r in csv.DictReader(p.open()):
 c=[[int(r[x+' / '+y]) for y in ['Yes','No','Uncertain']] for x in ['Yes','No','Uncertain']]
 n=sum(map(sum,c));po=sum(c[i][i] for i in range(3))/n
 pe=sum(sum(c[i])*sum(c[j][i] for j in range(3)) for i in range(3))/n**2
 k=(po-pe)/(1-pe) if pe<1 else None
 assert n==140 and (k is None or abs(k-float(r['kappa']))<1e-12)
 print(r['dimension'],n,k)
