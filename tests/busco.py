# busco.py APPDIR DATASETS OUTDIR [SHOTDIR] [NAME...]: BUSCO through the window, without a click (works on Linux with QT_QPA_PLATFORM=offscreen)
# DATASETS holds bacteria_odb12.2 and eukaryota_odb12.2 (BUSCO's download folder, or any folder with them); the genomes are BUSCO's own test data.
# NAME: only these jobs; "augustus=GENOME.fa" adds a genome for Augustus, which BUSCO's small test genome is too small for
import json,os,re,sys,time
sys.stdout.reconfigure(encoding='utf-8')
sys.path.insert(0,sys.argv[1]); data,out=map(os.path.abspath,sys.argv[2:4]); shots=sys.argv[4] if len(sys.argv)>4 else ''; names=sys.argv[5:]
from PySide6.QtCore import QStandardPaths; QStandardPaths.setTestModeEnabled(True)
from PySide6.QtWidgets import QApplication,QMessageBox
from studio import window as W
from studio.busco import jobs as J,report,store
HERE=os.path.dirname(os.path.abspath(__file__)); HANGUL=re.compile('[가-힣]'); bad=[]
def check(ok,what):
    print('ok    ' if ok else 'FAILED',what); sys.stdout.flush()
    if not ok: bad.append(what)
def error(*e): sys.__excepthook__(*e); check(False,f'error in the window: {e[1]}')
sys.excepthook=error
def genome(kind):
    return next(p for p in (os.path.join(W.ROOT,'examples','busco',kind+'.fna'),os.path.join(HERE,'..','ports','busco','test_data',kind,'genome.fna')) if os.path.exists(p))
for n in ('settings','jobs'):
    if os.path.exists(store.path(n)): os.unlink(store.path(n))
app=QApplication([]); W.use_language('en'); w=W.Window(); w.resize(1240,800); w.show()
QMessageBox.warning=staticmethod(lambda *a: check(False,'message: '+a[-1])); QMessageBox.question=staticmethod(lambda *a: QMessageBox.Yes)
b=w.busco; q=b.jobs; f=q
def shot(name):
    if shots: app.processEvents(); w.grab().save(os.path.join(shots,name+'.png'))
def language(code): w.language.setCurrentIndex(w.language.findData(code)); w.language.activated.emit(w.language.currentIndex()); app.processEvents()
b.data.use_own(data); w.select(b.a)
check({'bacteria_odb12.2','eukaryota_odb12.2'}<=set(b.data.local),'datasets found: '+' '.join(sorted(b.data.local)))
# (name, lineage, mode, predictor, genome, score of upstream BUSCO 6.1.0 on Linux)
PLAN=[('bacteria','bacteria_odb12.2','genome','default',genome('bacteria'),'C:20.7%[S:20.7%,D:0.0%],F:1.7%,M:77.6%,n:116'),
      ('eukaryota','eukaryota_odb12.2','genome','default',genome('eukaryota'),'C:7.2%[S:7.2%,D:0.0%],F:0.8%,M:92.0%,n:125,E:22.2%'),
      ('metaeuk','eukaryota_odb12.2','genome','metaeuk',genome('eukaryota'),''),
      ('automatic','auto-prok','genome','default',genome('bacteria'),'')]
if not J.PLACEMENT and 'archaea_odb12.2' not in b.data.local: PLAN.pop()  # without SEPP it needs both
for n in names:
    if n.startswith('augustus=') and J.AUGUSTUS: PLAN.append(('augustus','eukaryota_odb12.2','genome','augustus',os.path.abspath(n.split('=',1)[1]),''))
wanted=[n.split('=')[0] for n in names]
# the result of an assembly arrives in the form
flye=next(p for p in w.pages if p.a.section=='assembly'); btn=[x for x in flye.findChildren(W.QPushButton) if x.text()=='Assess with BUSCO']
check(len(btn)==1,'button below an assembly result'); flye.run_files,flye.run_values,flye.outdir=[],{},out; flye.result_path=genome('bacteria'); btn[0].click()
check(w.stack.currentWidget() is b and q.files.files()==[W.norm(genome('bacteria'))] and q.out.text()==os.path.join(out,'busco') and q.name.text()==flye.a.id,'hand-over fills in the form')
q.files.clear(); expected={}
for name,lineage,mode,predictor,path,score in PLAN:
    if wanted and name not in wanted: continue
    q.files.add([path]); q.mode.setCurrentIndex(q.mode.findData(mode)); q.lineage.setCurrentIndex(q.lineage.findData(lineage)); q.predictor.setCurrentIndex(q.predictor.findData(predictor))
    check(q.lineage.currentData()==lineage and q.predictor.currentData()==predictor,f'{name}: {q.lineage.currentText()} / {q.predictor.currentText()}')
    q.name.setText(name+' 시험'); q.out.setText(out); q.add_jobs(); expected[id(q.jobs[-1])]=name,score
shot('busco-queue'); t0=time.time(); q.start_queue(); half=False
while q.queue_on or q.runner.running():
    app.processEvents(); time.sleep(.05)
    if not half and time.time()-t0>3: half=True; language('ko'); shot('busco-running-ko'); check(w.busy()==[b] and '실행 중' in w.windowTitle(),'window knows about the run'); language('en')
for j in q.jobs:
    name,score=expected[id(j)]; check(j.state==J.DONE and (not score or j.summary==score),f'{name}: {j.state} {j.summary} {j.seconds:.0f} s, dataset '+str((J.load_result(j.folder) or {}).get('lineage_dataset',{}).get('name')))
    if j.state!=J.DONE: print('\n'.join(q.logs[id(j)][-25:]))
check(not [p for j in q.jobs for p in os.listdir(j.folder) if p=='augustus_config'],'no working files of Augustus left')
done=[(j.name,j.folder,j) for j in q.jobs if j.state==J.DONE]
def visible(page): return re.sub(r'<(style|script|title).*?</\1>|<[^>]+>','',page,flags=re.S).replace('시험','')
if done:
    page=report.build(done); check(not HANGUL.search(visible(page)),'English report'); open(os.path.join(out,'report-en.html'),'w',encoding='utf-8').write(page)
    q.table.selectRow(0); shot('busco-done-en'); language('ko'); shot('busco-done-ko'); page=report.build(done); check('완전한 BUSCO' in page,'Korean report'); open(os.path.join(out,'report-ko.html'),'w',encoding='utf-8').write(page)
    b.tabs.blockSignals(True); b.tabs.setCurrentIndex(1); shot('busco-datasets-ko'); language('en'); shot('busco-datasets-en'); b.tabs.setCurrentIndex(0)
    q.adv_btn.setChecked(True); q.lineage.setCurrentIndex(q.lineage.findData('eukaryota_odb12.2')); q.predictor.setCurrentIndex(max(0,q.predictor.findData('augustus'))); shot('busco-advanced-en')
    for code in ('en','ko'): language(code); area=q.form.parentWidget(); check(q.form.minimumSizeHint().width()<=area.width(),f'form fits in {code}: {q.form.minimumSizeHint().width()} of {area.width()}')
again=J.Job.from_dict(json.load(open(store.path('jobs'),encoding='utf-8'))[0]) if q.jobs else None; check(again is not None and again.state==q.jobs[0].state,'list of jobs is saved')
print('OK' if not bad else f'{len(bad)} FAILED'); sys.stdout.flush(); os._exit(bool(bad))
