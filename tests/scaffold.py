# scaffold.py APPDIR OUT SHOTDIR: Racon example, its button to RagTag (the reads must not end up as the reference), then the example of
# RagTag, resumed with estimated gaps (the alignment must not run again), and its button to ntJoin, all through the window
import os,sys,time
sys.path.insert(0,sys.argv[1]); out,shots=map(os.path.abspath,sys.argv[2:4])
from PySide6.QtWidgets import QApplication,QMessageBox,QPushButton
from studio import window as W
msgs=[]; W.AssemblerPage.warn=lambda s,t: msgs.append(t)
class Box(QMessageBox):
    def exec(self): self.hit=next(b for b in self.buttons() if b.text()=='Resume')
    def clickedButton(self): return self.hit
app=QApplication([]); W.use_language('en'); W.QMessageBox=Box; w=W.Window(); w.show()
def wait(c,t):
    e=time.time()+t
    while not c() and time.time()<e: app.processEvents(); time.sleep(.02)
    return c()
def go(p,name):
    p.finished_ok=False; p.start(); ok=wait(lambda:p.finished_ok or msgs,300); wait(lambda:False,.5); w.grab().save(f'{shots}/scaffold-{name}.png')
    print(name,ok,msgs,p.status.text(),p.result_label.text() if p.finished_ok else p.log.toPlainText()[-2500:],[c.text() for _,c in p.stage_rows.values()])
    if not ok or msgs: sys.stdout.flush(); os._exit(1)
def press(p,name): next(b for b in p.result_box.findChildren(QPushButton) if name in b.text()).click(); return w.stack.currentWidget()
page=lambda i: next(p for p in w.pages if p.a.id==i)
a=page('racon'); w.select(a.a); a.load_example(); a.out_edit.setText(out+'/다듬기'); go(a,'racon')
r=press(a,'RagTag'); v=r.values(); assert r.a.id=='ragtag' and not r.files.files() and v['genome']==a.result_path and v['reads']==a.files.files() and v['check_type']=='ont',v
r.start(); assert len(msgs)==1 and 'reference' in msgs.pop()
r.load_example(); r.out_edit.setText(out+'/이어 하기'); go(r,'ragtag'); assert not r.values()['reads']
r.set_values({'gaps':True}); go(r,'ragtag gaps'); assert 'skip finished alignment' in r.log.toPlainText()
n=press(r,'ntJoin'); v=n.values(); assert n.a.id=='ntjoin' and n.files.files()==r.files.files() and v['genome']==r.result_path,v
ref=n.files.files(); n.load_example(); n.out_edit.setText(out+'/ntJoin 결과'); go(n,'ntjoin')
p=press(n,'purge_dups'); assert p.a.id=='purge_dups' and not p.files.files() and p.values()['genome']==n.result_path
print('OK'); sys.stdout.flush(); os._exit(0)
