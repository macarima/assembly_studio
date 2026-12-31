# folders.py APPDIR: output folders when one tool follows another, without running an engine (works on Linux with QT_QPA_PLATFORM=offscreen)
# No run may move or overwrite the files it reads, or the results of another tool
import json,os,sys,tempfile
sys.path.insert(0,sys.argv[1])
from PySide6.QtCore import QStandardPaths; QStandardPaths.setTestModeEnabled(True)
from PySide6.QtWidgets import QApplication,QMessageBox,QPushButton
from studio import window as W
bad=[]; asked=[]; answer=''; started=[]; J=os.path.join
def check(ok,what):
    print('ok    ' if ok else 'FAILED',what)
    if not ok: bad.append(what)
class Box(QMessageBox):
    def exec(self):
        asked.append((self.text(),[b.text() for b in self.buttons()])); self.hit=next((b for b in self.buttons() if b.text()==answer),None)
    def clickedButton(self): return self.hit
W.QMessageBox=Box; W.AssemblerPage.warn=lambda s,t: asked.append((t,[]))
def write(path,text='>a\nACGT\n'):
    os.makedirs(os.path.dirname(path),exist_ok=True)
    with open(path,'w') as f: f.write(text)
    return path
app=QApplication([]); W.use_language('en'); w=W.Window(); page={p.a.id:p for p in w.pages}
FQ='@a\nACGT\n+\nIIII\n'
for p in w.pages:  # keep what start() would run, together with the "start over" that the tool was given
    p.runner.start=lambda argv,out,p=p: started.append((p.a.id,out,p.restart))
    p.set_running=lambda on: None
    def prepare(files,values,out,restart,p=p): p.restart=restart; return ['x']
    p.a.prepare=prepare
def start(p,say=''):
    global answer
    answer=say; asked.clear(); started.clear(); p.start(); return started[0] if started else None
def finish(id,out,result):
    """the page as it is after a run of `id` in `out`"""
    p=page[id]; p.files.clear(); p.files.add([reads]); p.out_edit.setText(out)
    for f in p.a.fields():
        if f.kind=='file' and not f.optional: p.set_values({f.key:draft})
    r=start(p); check(r==(id,out,False) and not asked,f'{id}: first run starts without a question {asked}')
    p.show_result((result,[(('x','x'),'1')])); return p
def follow(p,name):
    next(b for b in p.result_box.findChildren(QPushButton) if b.text()==f'Continue in {name}').click(); return w.stack.currentWidget()
top=tempfile.mkdtemp(); reads=write(J(top,'reads','r_1.fastq'),FQ); draft=write(J(top,'draft.fa'))
RESULT={'nextdenovo':J('01_rundir','03.ctg_graph','nd.asm.fasta'),'flye':'assembly.fasta','wtdbg2':J('wtdbg2_out','asm.cns.fa'),
        'racon':J('racon_out','racon.fasta'),'purge_dups':J('purge_dups_out','purged.fasta'),'nextpolish':J('01_rundir','genome.nextpolish.fasta')}
names={p.a.id:p.a.name for p in w.pages}
for a in RESULT:
    for b in ('nextpolish','racon','purge_dups'):
        if a==b: continue
        out=J(top,f'{a}-{b}'); p=finish(a,out,write(J(out,RESULT[a])))
        q=follow(p,names[b]); check(q.a.id==b and q.out_edit.text()==J(out,b),f'{a} -> {b}: folder of its own is filled in')
        q.set_values({'rounds':'2'}); check(start(q)==(b,J(out,b),False) and not asked,f'{a} -> {b}: starts without a question {asked}')
        # the user picks the folder of the first run by hand
        q.out_edit.setText(out); r=start(q,'Cancel')
        check(r is None and len(asked)==1 and not any('Start over' in x for x in asked[0][1]),f'{a} -> {b}, same folder: no "Start over" {asked}')
        check(json.load(open(J(out,'studio.json')))['assembler']==a and q.out_edit.text()==out,f'{a} -> {b}, same folder: Cancel changes nothing')
        check(start(q,'Start in the new folder')==(b,J(out,b+'-2'),False) and q.out_edit.text()==J(out,b+'-2'),f'{a} -> {b}, same folder: new folder')
# a result polished again in its own folder, with and without studio.json
for id in ('nextpolish','racon','purge_dups'):
    out=J(top,'again-'+id); res=write(J(out,RESULT[id])); q=finish(id,out,res); q.set_values({'genome':res}); r=start(q,'Cancel')
    check(r is None and not any('Start over' in x for x in asked[0][1]),f'{id} on its own result: no "Start over" {asked}')
    os.unlink(J(out,'studio.json')); check(start(q,'Start in the new folder')==(id,J(out,id),False),f'{id} on its own result without studio.json: new folder')
# fastp hands its clean reads on
out=J(top,'fastp'); d=J(out,'fastp_out'); clean=[write(J(d,f'r_{i}.clean.fastq'),FQ) for i in (1,2)]; write(J(d,'result.json'),json.dumps({'files':[os.path.basename(f) for f in clean]}))
p=finish('fastp',out,write(J(d,'report.html')))
for b in ('fastqc','genomescope','nextpolish'):
    q=follow(p,names[b]); got=q.files.files() if b!='nextpolish' else q.values()['short_reads']
    if b=='nextpolish': q.set_values({'genome':draft})
    check(got==clean and start(q)==(b,J(out,b),False) and not asked,f'fastp -> {b} {asked}')
# one tool in its own folder: as before
out=J(top,'own'); p=finish('flye',out,write(J(out,'assembly.fasta')))
check(start(p,'Resume')==('flye',out,False),'same settings: resume'); check(start(p,'Start over')==('flye',out,True),'same settings: start over')
p.set_values({'iterations':'3'}); r=start(p,'Start over'); check(r==('flye',out,True) and 'Resume' not in asked[0][1],'other settings: start over')
p.files.clear(); p.files.add([write(J(out,'mine.fastq'),FQ)]); check(start(p,'Start over')==('flye',out,True),'reads kept next to the results are not in the way')
print('FAILED' if bad else 'passed',len(bad)); sys.exit(bool(bad))
