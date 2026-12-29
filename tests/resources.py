# resources.py APPDIR: suggested settings and the memory guard, without running an engine (works on Linux with QT_QPA_PLATFORM=offscreen)
import os,sys
sys.path.insert(0,sys.argv[1])
from types import SimpleNamespace as N
import psutil
from studio import window as W
from studio.assemblers import ASSEMBLERS,nextdenovo,nextpolish
bad=[]
def check(ok,what):
    print('ok    ' if ok else 'FAILED',what)
    if not ok: bad.append(what)
G=2**30; real=W.machine
for win,mac in ((True,False),(False,True),(False,False)):
    W.WIN,W.MAC=win,mac
    for cpus,ram in ((4,8),(8,15.8),(16,31.7),(20,31.7),(32,63.7),(64,480)):
        W.machine=lambda: (cpus,ram)
        c,r=W.resources()
        check(c==(cpus*9//10 if win else cpus) and r==(max(4,ram-4) if win or mac else ram),f'win={win} mac={mac} {cpus} threads {ram} GB: {c} threads, {r:.1f} GB')
        for bases in (1e8,4e9,1e10,6e10,2e11):
            nextdenovo.estimate_bases=nextpolish.estimate_bases=lambda files: bases
            for a in ASSEMBLERS:
                s=a.suggest([],c,r); need=a.demand({f.key:f.default for f in a.fields()}|s)
                if need[0]>c or need[1]>r: check(False,f'{a.id} {bases:.0e} bases on {cpus}/{ram}: {s} needs {need}')
            if bases>=5e9:
                jobs=int(nextdenovo.NextDenovo().suggest([],c,r)['parallel_jobs'])
                if jobs>max(1,r//32): check(False,f'NextDenovo {jobs} jobs with {r} GB')
W.machine=real
def guard(win,total,available,used):
    W.WIN=win; psutil.virtual_memory=lambda: N(total=total*G,available=available*G)
    return W.out_of_memory(used*G)
check(guard(True,64,3,55),'Windows: almost nothing free, large run: stop')
check(not guard(True,64,30,70),'Windows: much promised, little touched: go on')
check(not guard(True,64,3,10),'Windows: other programs use the memory: go on')
check(guard(False,16,1,14) and not guard(False,16,1,13),'Mac: stop above 85%')
print('FAILED' if bad else 'all passed'); sys.exit(bool(bad))
