"""Sec. 7.1 statistics: Vigil against the best baseline at the 48 points from 50 to 300 KB (all positive?),
per-seed wins, and a bootstrap over the streams of the mean and median gain. usage: python3 stats_kb50.py [RESULTS_DIR]"""
import sys, random, statistics as st
RES = sys.argv[1] if len(sys.argv) > 1 else '../results2'; sys.argv = ['x', RES]; sys.path.insert(0, __import__('os').path.dirname(__import__('os').path.abspath(__file__)))
import report as R
t=R.scheme_table(R.load("acc_kb50.txt"))
MS=[51200*i for i in range(1,7)]
pts=[]
for s in R.ALL:
    for m in MS:
        b,_=R.best_baseline(t,s,m); v=t[(s,m,'vigil')]; pts.append((s,m,v,b))
diff=[v-b for s,m,v,b in pts]; gain=[v/b-1 for s,m,v,b in pts]
print("n",len(pts),"pos",sum(d>0 for d in diff),"mean gain",st.mean(gain))
# Wilcoxon signed rank exact p for all-positive: one-sided 2^-n
n=len(diff); print("sign/wilcoxon two-sided p (all positive):", 2*0.5**n if all(d>0 for d in diff) else None)
random.seed(1)
by={s:[g for (ss,m,v,b),g in zip(pts,gain) if ss==s] for s in R.ALL}
bs=[]
for _ in range(20000):
    ss=[random.choice(R.ALL) for _ in R.ALL]
    bs.append(st.mean([g for s in ss for g in by[s]]))
bs.sort(); print("bootstrap over streams 95%% CI of mean gain: %.3f %.3f"%(bs[500],bs[19500]))
# also median gain CI
bm=[]
for _ in range(20000):
    ss=[random.choice(R.ALL) for _ in R.ALL]
    bm.append(st.median([g for s in ss for g in by[s]]))
bm.sort(); print("median CI %.3f %.3f"%(bm[500],bm[19500]))
# per-seed: is Vigil above best baseline in every seed? need per-seed rows
rows=R.load("acc_kb50.txt"); per={}
for r in rows:
    per.setdefault((r['stream'],int(r['mem']),r['variant'],r['seed']),float(r['f1']))
cnt=0;tot=0
for s,m,v,b in pts:
    for sd in ('1','2','3'):
        vv=per.get((s,m,'vigil',sd)); 
        bb=max(per.get((s,m,x,sd),0) for x in set(k[2] for k in per if k[0]==s and k[1]==m and k[2]!='vigil' and not k[2].startswith('vigil')))
        tot+=1; cnt+= vv>bb
print("per-seed wins",cnt,tot)
