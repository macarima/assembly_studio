# run with the app's own Python: .../Resources/runtime/bin/python3 run_all_macos.py OUT [TOOL...]
# runs every example through the window, one at a time, and reports time, peak memory and MD5; stops a run above LIMIT GB
import glob, hashlib, os, signal, subprocess, sys, threading, time
here = os.path.dirname(os.path.abspath(__file__)); res = os.path.realpath(os.path.join(os.path.dirname(sys.executable), '..', '..'))
sys.path.insert(0, os.path.join(res, 'app'))
import psutil
from studio.runner import _footprint
LIMIT = float(os.environ.get('LIMIT', 6))
out = os.path.abspath(sys.argv[1]); os.makedirs(out); app = os.path.join(res, 'app')
print('python', sys.executable, 'RAM', psutil.virtual_memory().total / 2**30, 'cpus', psutil.cpu_count(), flush=True)
def run(name, script, args):
    p = subprocess.Popen([sys.executable, '-X', 'utf8', os.path.join(here, script), app, *args], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding='utf-8', errors='replace', env=dict(os.environ, PYTHONDONTWRITEBYTECODE='1'))
    peak = [0, {}]
    def watch():
        r = psutil.Process(p.pid)
        while p.poll() is None:
            t = 0
            try:
                for q in r.children(recursive=True):
                    try: m = _footprint(q.pid); n = q.name(); t += m; peak[1][n] = max(peak[1].get(n, 0), m)
                    except psutil.Error: pass
            except psutil.Error: pass
            peak[0] = max(peak[0], t)
            if t > LIMIT * 2**30: print('OVER LIMIT, stopped', flush=True); p.kill()  # the guard process then ends the engine
            time.sleep(.05)
    t = threading.Thread(target=watch); t.start(); s = time.time(); o = p.stdout.read(); p.wait(); t.join()
    print(f'\n===== {name}: exit {p.returncode}, {time.time()-s:.0f} s, engine peak {peak[0]/2**30:.2f} GB', {k: round(v / 2**30, 2) for k, v in peak[1].items() if v > 2**28}); print(o, flush=True)
for tool in sys.argv[2:] or ('fastp', 'fastqc', 'genomescope', 'racon', 'nextpolish', 'wtdbg2', 'flye', 'hifiasm', 'nextdenovo', 'purge_dups', 'ragtag', 'ntjoin', 'purge', 'scaffold', 'preprocess'):
    tool, *extra = tool.split(',')  # wtdbg2,threads=1
    d = os.path.join(out, ' '.join([tool, *extra, '결과']))
    if tool in ('handoff', 'preprocess', 'purge', 'scaffold'): os.makedirs(d); run(tool, tool + '.py', [d, out])
    else: os.makedirs(d); run(tool, 'guiex.py', [d, out, tool, *extra])
print('===== files')
for pat in ('nd.asm.fasta', 'genome.nextpolish.fasta', 'asm.cns.fa', 'assembly.fasta', 'racon.fasta', 'purged.fasta', 'scaffolds.fasta'):
    for f in glob.glob(os.path.join(out, '**', pat), recursive=True): print(hashlib.md5(open(f, 'rb').read()).hexdigest(), os.path.relpath(f, out))
print('leftover engine processes:', [q.info['cmdline'] for q in psutil.process_iter(['cmdline']) if q.info['cmdline'] and '/engines/' in ' '.join(q.info['cmdline'])])
