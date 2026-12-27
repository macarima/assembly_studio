# 앱에 든 파이썬으로 실행합니다: .../Resources/runtime/bin/python3 evaluate.py OUT DATA
# Part 1: machine, every engine program and library loads, app opens, four examples (results compared with Linux).
# Part 2: E. coli reads, if DATA has them: time, peak memory and the assemblies. A second start skips what is done.
import ctypes, glob, gzip, hashlib, os, platform, shutil, signal, subprocess, sys, time, traceback
here = os.path.dirname(os.path.abspath(__file__)); res = os.path.realpath(os.path.join(os.path.dirname(sys.executable), '..', '..')); app = os.path.join(res, 'app')
sys.path.insert(0, app)
import psutil
out, data = map(os.path.abspath, sys.argv[1:3]); G = 2**30; MAC = sys.platform == 'darwin'; T0 = time.time()
RAM = psutil.virtual_memory().total / G; LIMIT = RAM * .75
send = os.path.join(out, 'send'); work = os.path.join(out, 'work')
for d in ('windows', 'fasta', 'logs', 'crash'): os.makedirs(os.path.join(send, d), exist_ok=True)
os.makedirs(work, exist_ok=True)
rep = open(os.path.join(send, 'report.txt'), 'a', encoding='utf-8'); bad = []
def say(*a):
    for f in (sys.stdout, rep): print(*a, file=f, flush=True)
def check(name, ok, note=''):
    say(f'[{"통과" if ok else "실패"}] {name}', note)
    if not ok: bad.append(name)
def footprint(pid):
    if not MAC: return psutil.Process(pid).memory_info().rss
    from studio.runner import _footprint
    return _footprint(pid)
def free(): m, s = psutil.virtual_memory(), psutil.swap_memory(); return f'남은 메모리 {m.available/G:.1f}/{m.total/G:.0f} GB, 스왑 {s.used/G:.1f} GB'

def cmd(*a):
    try: return subprocess.run(a, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors='replace', timeout=60).stdout.strip()
    except (OSError, subprocess.TimeoutExpired) as e: return f'({e})'

def run(argv, log, limit):
    """-> exit code, seconds, peak bytes, note"""
    with open(log, 'w', encoding='utf-8') as f:
        p = subprocess.Popen([sys.executable, '-X', 'utf8', *argv], stdout=f, stderr=subprocess.STDOUT, env=dict(os.environ, PYTHONDONTWRITEBYTECODE='1'))
    peak, who, note, t0, r = 0, {}, '', time.time(), psutil.Process(p.pid)
    while p.poll() is None:
        t = 0
        try:
            for q in r.children(recursive=True):
                try: m = footprint(q.pid); n = q.name(); t += m; who[n] = max(who.get(n, 0), m)
                except psutil.Error: pass
        except psutil.Error: pass
        peak = max(peak, t)
        if not note and t > LIMIT * G: note = '메모리 한도 초과로 중지'; p.kill()  # the guard process then ends the engine
        if not note and time.time() - t0 > limit: note = '시간 초과로 중지'; p.kill()
        time.sleep(.2)
    return p.returncode, time.time() - t0, peak, note + ' ' + str({k: round(v / G, 2) for k, v in who.items() if v > G / 2})

def machine():
    say(platform.platform(), platform.machine(), 'python', platform.python_version(), 'cpus', psutil.cpu_count(False), psutil.cpu_count(), free(), f'디스크 여유 {shutil.disk_usage(out).free/G:.0f} GB')
    if MAC:
        for k in ('machdep.cpu.brand_string', 'hw.model', 'hw.memsize', 'machdep.cpu.features', 'machdep.cpu.leaf7_features', 'sysctl.proc_translated', 'vm.swapusage'): say(k, cmd('sysctl', '-n', k))
        say(cmd('sw_vers')); say(cmd('df', '-h', out)); say(cmd('pmset', '-g', 'therm'))
        say('\n'.join(l.strip() for l in cmd('system_profiler', 'SPDisplaysDataType').splitlines() if any(k in l for k in ('Chipset', 'Metal', 'Resolution'))))
        x = cmd('codesign', '--verify', '--deep', os.path.dirname(os.path.dirname(res))); check('앱 서명', not x, x[:500])

def loads():
    lines, fail = [], []
    for f in sorted(glob.glob(res + '/engines/*/bin/*')):
        try: r = subprocess.run([f], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=30); code, text = r.returncode, r.stdout.decode(errors='replace')
        except (OSError, subprocess.TimeoutExpired) as e: code, text = -999, str(e)
        lines.append(f'{os.path.relpath(f, res)} exit {code}')
        if code < 0: fail.append(os.path.basename(f)); lines.append(text[-1500:])
    for f in sorted(glob.glob(res + '/engines/*/lib/*.so')):  # in a new process: a bad library must not end this one
        r = subprocess.run([sys.executable, '-c', 'import ctypes,sys; ctypes.CDLL(sys.argv[1])', f], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        lines.append(f'{os.path.relpath(f, res)} exit {r.returncode}')
        if r.returncode: fail.append(os.path.basename(f)); lines.append(r.stdout[-1500:])
    open(send + '/logs/loads.txt', 'w', encoding='utf-8').write('\n'.join(lines))
    check(f'프로그램과 라이브러리 {len([l for l in lines if " exit " in l])}개 불러오기', not fail, ' '.join(fail))

def opens():
    if not MAC: return
    bundle = os.path.dirname(os.path.dirname(res)); exe = bundle + '/Contents/MacOS/AssemblyStudio'
    def mine(): return [p for p in psutil.process_iter(['exe']) if p.info['exe'] == exe]
    had = {p.pid for p in mine()}; note = cmd('open', '-n', bundle); time.sleep(12); new = [p for p in mine() if p.pid not in had]
    check('더블클릭한 것처럼 앱 열기', len(new) == 1 and new[0].is_running(), note)
    for p in new: p.terminate()

# fixed settings give the same file on every computer
EX = (('nextpolish', 'threads=1', 'genome.nextpolish.fasta', '03dc9f0eb1d4b8dee59c2ffa966bd614'), ('wtdbg2', 'threads=1', 'asm.cns.fa', '10440a82f55098b1daeb2ae77c04608d'),
      ('flye', 'threads=1', 'assembly.fasta', '9acb8a460e8ee5777a35ebd1c24fdb7e'), ('nextdenovo', 'threads=2', 'nd.asm.fasta', 'e1a0a4a0fd017eca53c51c872efa8134'))
def fresh(d):
    if os.path.exists(d): os.rename(d, f'{d}-old-{int(time.time())}')
    os.makedirs(d); return d
def tail(f, n): return open(f, encoding='utf-8', errors='replace').read()[-n:]
def examples():
    for tool, opt, name, md5 in EX:
        done = f'{work}/ex-{tool}.done'
        if os.path.exists(done): say(f'[완료됨] 예제 {tool}'); continue
        d = fresh(f'{work}/예제 {tool}'); log = f'{send}/logs/ex-{tool}.txt'
        say(f'예제 {tool} 실행 중...')
        code, sec, peak, note = run([here + '/guiex.py', app, d, send + '/windows', tool, opt], log, 900)
        f = glob.glob(f'{d}/**/{name}', recursive=True); got = hashlib.md5(open(f[0], 'rb').read()).hexdigest() if f else '결과 없음'
        check(f'예제 {tool}', got == md5, f'{sec:.0f}초, 최대 {peak/G:.2f} GB, exit {code} {note} ' + ('리눅스와 같은 결과' if got == md5 else f'{got} (기준 {md5})'))
        if got == md5: open(done, 'w').close()
        elif not f: say(tail(log, 2500))
        else: shutil.copy(f[0], f'{send}/fasta/ex-{tool}.fa')

KIND = {'rs': 'clr-rs', 'ont': 'ont', 'hifi': 'hifi'}; RESULT = {t: n for t, _, n, _ in EX}
RUNS = 'wtdbg2-hifi wtdbg2-ont wtdbg2-rs nextdenovo-hifi nextdenovo-ont nextdenovo-rs nextpolish-rs flye-hifi flye-ont'.split()
def ecoli():
    def find(run): return glob.glob(f'{work}/ecoli/{run}/**/{RESULT[run.split("-")[0]]}', recursive=True)
    sums = dict(reversed(l.split()) for l in open(here + '/md5.txt') if l.strip())
    if not glob.glob(data + '/ecoli_*.gz'): return say('\n대장균 데이터가 없어서 2부는 건너뜁니다.')
    say('\n대장균 파일 확인 중...')
    for n, s in sums.items():
        p = os.path.join(data, n)
        if not os.path.exists(p): return check('대장균 파일', False, n + ' 없음')
        with open(p, 'rb') as f: h = hashlib.file_digest(f, 'md5').hexdigest()
        if h != s: return check('대장균 파일', False, n + ' 파일이 원본과 다릅니다')
    if shutil.disk_usage(out).free < 15 * G: return check('디스크 공간', False, '15 GB 이상 비워 주세요')
    runs = os.environ['RUNS'].split() if 'RUNS' in os.environ else RUNS + (['flye-rs'] if RAM >= 20 else [])
    for i, r in enumerate(runs, 1):
        tool, reads = r.split('-'); done = f'{work}/ecoli-{r}.done'
        if os.path.exists(done): say(f'[완료됨] {r}'); continue
        args = [f'files={data}/ecoli_{reads}.fasta.gz', f'read_type={KIND[reads]}']
        if tool == 'nextpolish':
            g = find('nextdenovo-' + reads)
            if not g: check(r, False, 'NextDenovo 결과가 없어 건너뜀'); continue
            args += ['genome=' + g[0], f'short_reads={data}/ecoli_il_1.fastq.gz,{data}/ecoli_il_2.fastq.gz']
        else: args.append('genome_size=4.7m')
        d = fresh(f'{work}/ecoli/{r}'); before = free(); say(f'대장균 {i}/{len(runs)} {r} 실행 중... ({time.strftime("%H:%M")})')
        code, sec, peak, note = run([here + '/one.py', app, d, tool, '14400', *args], f'{send}/logs/{r}.txt', 15000)
        f = find(r) if code == 0 else []
        if f:
            with open(f[0], 'rb') as a, gzip.open(f'{send}/fasta/{r}.fa.gz', 'wb') as b: shutil.copyfileobj(a, b)
            open(done, 'w').close()
        if os.path.exists(d + '/window.png'): shutil.copy(d + '/window.png', f'{send}/windows/{r}.png')
        check(r, bool(f), f'{sec:.0f}초, 최대 {peak/G:.2f} GB, exit {code} {note} | 전: {before} | 후: {free()}')
        if not f: say(tail(f'{send}/logs/{r}.txt', 3000))

def crashes():
    names = {os.path.basename(f) for f in glob.glob(res + '/engines/*/bin/*')} | {'python3', 'python3.13', 'AssemblyStudio'}; n = 0
    for f in glob.glob(os.path.expanduser('~/Library/Logs/DiagnosticReports/*')):  # only our programs
        b = os.path.basename(f)
        if os.path.getmtime(f) >= T0 and any(b.startswith((x + '-', x + '_')) for x in names): shutil.copy(f, send + '/crash/'); n += 1
    if MAC: check('비정상 종료 기록 없음', n == 0, f'{n}개' if n else '')

say('\n==== START', time.strftime('%F %T'), f'한도 {LIMIT:.0f} GB')
for part in (machine, loads, opens, examples, ecoli, crashes):
    try: part()
    except Exception: check(part.__name__, False, traceback.format_exc())
left = [q.info['name'] for q in psutil.process_iter(['name', 'cmdline']) if q.info['cmdline'] and res + '/engines/' in ' '.join(q.info['cmdline'])]
check('남은 엔진 프로세스 없음', not left, ' '.join(left))
say('==== END', time.strftime('%F %T'), f'{(time.time()-T0)/60:.0f}분', free(), '| 실패:', ', '.join(bad) or '없음')
