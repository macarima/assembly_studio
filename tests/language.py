# language.py APPDIR [SHOTDIR]: both languages of the window, without running an engine (works on Linux with QT_QPA_PLATFORM=offscreen)
# Switches the language with results on the screen and looks for texts left in the other one
import json,os,re,sys,tempfile
sys.path.insert(0,sys.argv[1]); shots=sys.argv[2] if len(sys.argv)>2 else ''
from PySide6.QtCore import QStandardPaths; QStandardPaths.setTestModeEnabled(True)
from PySide6.QtWidgets import QAbstractButton,QApplication,QComboBox,QGroupBox,QLabel,QLineEdit,QMessageBox,QTabWidget
from studio import lang,window as W
from studio.assemblers.base import InputError
HANGUL=re.compile('[가-힣]'); bad=[]
def check(ok,what):
    if not ok: bad.append(what); print('FAILED:',what)
def texts(w):
    out=[w.windowTitle()]
    for x in w.findChildren(QLabel)+w.findChildren(QAbstractButton): out+=[x.text(),x.toolTip()]
    for x in w.findChildren(QGroupBox): out.append(x.title())
    for x in w.findChildren(QLineEdit): out+=[x.placeholderText(),x.toolTip()]
    for x in w.findChildren(QComboBox):
        out+=[x.placeholderText(),x.toolTip()]
        if x is not w.language: out+=[x.itemText(i) for i in range(x.count())]
    for x in w.findChildren(QTabWidget): out+=[x.tabText(i) for i in range(x.count())]
    for x in w.findChildren(W.QListWidget): out+=[x.item(i).text() for i in range(x.count())]+[x.item(i).toolTip() for i in range(x.count())]
    return [t for t in out if t and t!='언어 / Language']
def pick(w,code):
    w.language.setCurrentIndex(w.language.findData(code)); w.language.activated.emit(w.language.currentIndex()); app.processEvents()
def shot(w,name):
    if shots: app.processEvents(); w.grab().save(os.path.join(shots,name+'.png'))
app=QApplication([])
if os.path.exists(W.profile('settings.json')): os.unlink(W.profile('settings.json'))
print('system language',W.system_language(),'->',W.first_language())
W.use_language('ko'); w=W.Window(); w.resize(1240,800); w.show()
tmp=tempfile.mkdtemp(); reads=os.path.join(tmp,'reads.fa')
with open(reads,'w') as f: f.write('>a\nACGT\n')
stats=[(('컨티그 수','Contigs'),'1'),(('N50','N50'),'4 bp')]
for p in w.pages:
    p.files.add([reads,os.path.join(tmp,'gone.fa')]); p.t0=p.peak=1; p.runner.proc=None; p.tick(); p.on_line('x')
    p.run_files,p.run_values,p.outdir=[reads],p.values(),tmp; p.show_result((reads,stats))
before=[p.values() for p in w.pages]; ko=texts(w); pick(w,'en'); en=texts(w); left=[t for t in en if HANGUL.search(t)]
check(len(ko)==len(en) and len(ko)>200,f'number of texts {len(ko)} {len(en)}'); check(not left,f'Korean left in the English window: {left}')
check([p.values() for p in w.pages]==before,'the form values changed with the language')
check(json.load(open(W.profile('settings.json')))=={'language':'en'} and W.first_language()=='en','choice remembered')
for code,yes in (('en','Yes'),('ko','예')):
    pick(w,code); box=QMessageBox(QMessageBox.Question,'x','x',QMessageBox.Yes|QMessageBox.No,w)
    check(yes in box.button(QMessageBox.Yes).text(),f'Yes button in {code}: {box.button(QMessageBox.Yes).text()}'); box.setParent(None)
    for i,p in enumerate(w.pages):
        w.list.setCurrentRow(i); p.adv_btn.setChecked(False); shot(w,f'{p.a.id}-{code}'); p.adv_btn.setChecked(True); w.resize(1240,1500); shot(w,f'{p.a.id}-{code}-advanced'); w.resize(1240,800)
        # wider than its place: cut off, because the form does not scroll sideways
        area=next(a for a in p.findChildren(W.QScrollArea)); print(p.a.id,code,'form',p.form.minimumSizeHint().width(),'of',area.viewport().width()); check(p.form.minimumSizeHint().width()<=area.viewport().width(),f'{p.a.id} {code}: form {p.form.minimumSizeHint().width()} > {area.viewport().width()}')
diff=set(ko)^set(texts(w)); check(not diff,f'going back to Korean gives other texts: {diff}')
pick(w,'en')
for p in w.pages:  # every message of prepare() that a wrong form can give
    for f in p.a.fields():
        if f.kind!='text': continue
        try: p.a.prepare([reads],{**{x.key:x.default for x in p.a.fields()},'genome_size':'1m','genome':reads,f.key:'?'},tmp,False)
        except InputError as e: check(not HANGUL.search(str(e)),str(e))
print('OK' if not bad else f'{len(bad)} FAILED',len(en),'texts'); sys.stdout.flush(); os._exit(bool(bad))
