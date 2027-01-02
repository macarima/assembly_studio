# runs every example through the window and reports time, peak private memory (commit) and MD5
#   runtime\python.exe -X utf8 run_all_windows.py APPFOLDER OUT   (APPFOLDER: the unpacked AssemblyStudio folder)
import glob,hashlib,os,subprocess,sys,threading,time
import psutil
here=os.path.dirname(os.path.abspath(__file__)); app=os.path.join(os.path.abspath(sys.argv[1]),"app")
out=os.path.join(os.path.abspath(sys.argv[2]),'시험 결과 '+time.strftime('%H%M%S')); os.makedirs(out)
print('exe', sys.executable, 'out', out)
def run(name,script,args):
    p=subprocess.Popen([sys.executable,'-X','utf8',os.path.join(here,script),app,*args],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,encoding='utf-8',errors='replace')
    peak=[0,0,{}]
    def watch():
        r=psutil.Process(p.pid)
        while p.poll() is None:
            c=w=0
            try:
                for q in [r,*r.children(recursive=True)]:
                    try:
                        m=q.memory_info(); n=q.name(); c+=m.private; w+=m.rss
                        peak[2][n]=max(peak[2].get(n,0),m.private)
                    except psutil.Error: pass
            except psutil.Error: pass
            peak[0]=max(peak[0],c); peak[1]=max(peak[1],w); time.sleep(.05)
    t=threading.Thread(target=watch); t.start(); s=time.time(); o=p.stdout.read(); p.wait(); t.join()
    print(f'\n===== {name}: exit {p.returncode}, {time.time()-s:.0f} s, peak commit {peak[0]/2**30:.1f} GB, peak RAM {peak[1]/2**30:.1f} GB', {k:round(v/2**30,1) for k,v in peak[2].items() if v>2**29}); print(o,flush=True)
for tool in ('fastp','fastqc','genomescope','racon','nextdenovo','nextpolish','wtdbg2','flye','hifiasm','purge_dups','ragtag','ntjoin'):
    d=os.path.join(out,tool+' 결과'); os.makedirs(d); run(tool,'guiex.py',[d,out,tool])
d=os.path.join(out,'이어서'); os.makedirs(d); run('nextdenovo -> nextpolish','handoff.py',[d,out])
d=os.path.join(out,'전처리'); os.makedirs(d); run('fastp -> fastqc, genomescope','preprocess.py',[d,out])
d=os.path.join(out,'중복 제거'); os.makedirs(d); run('racon -> purge_dups','purge.py',[d,out])
d=os.path.join(out,'스캐폴딩'); os.makedirs(d); run('racon -> ragtag -> ntjoin','scaffold.py',[d,out])
print('===== files')
for pat in ('nd.asm.fasta','genome.nextpolish.fasta','asm.cns.fa','assembly.fasta','racon.fasta','purged.fasta','scaffolds.fasta'):
    for f in glob.glob(os.path.join(out,'**',pat),recursive=True): print(hashlib.md5(open(f,'rb').read()).hexdigest(), os.path.relpath(f,out))
