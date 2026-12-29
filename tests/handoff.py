# NextDenovo example, then its NextPolish button, all through the window; NextPolish runs in the folder that the window suggests
import sys,time
sys.path.insert(0,sys.argv[1]); out,shots=sys.argv[2:4]
from PySide6.QtWidgets import QApplication,QPushButton
from studio import window as W
msgs=[]; W.AssemblerPage.warn=lambda s,t: msgs.append(t)
app=QApplication([]); w=W.Window(); w.show()
def wait(c,t):
    e=time.time()+t
    while not c() and time.time()<e: app.processEvents(); time.sleep(.02)
    return c()
def go(p,o=''):
    if o: p.out_edit.setText(o)
    p.start(); ok=wait(lambda:p.finished_ok or msgs,400); wait(lambda:False,.5)
    print(p.a.name,ok,msgs,p.status.text(),p.result_label.text() if p.finished_ok else p.log.toPlainText()[-2500:],[c.text() for _,c in p.stage_rows.values()])
a=next(p for p in w.pages if p.a.id=='nextdenovo'); a.load_example(); go(a,out+'/denovo')
w.grab().save(shots+'/ho1.png')
if not a.finished_ok: sys.exit(1)
press=lambda n: next(b for b in a.result_box.findChildren(QPushButton) if n in b.text()).click()
press('Racon'); r=w.stack.currentWidget(); print(r.a.id,r.files.files(),r.values()['genome'],r.values()['read_type']); assert r.a.id=='racon' and r.files.files() and r.values()['genome']
press('NextPolish')
b=w.stack.currentWidget(); print(b.files.files(),b.values()); wait(lambda:False,.5); w.grab().save(shots+'/ho2.png')
assert b.out_edit.text()==W.norm(out+'/denovo/nextpolish'); go(b); assert b.finished_ok and a.a.result(a.outdir); w.grab().save(shots+'/ho3.png')
