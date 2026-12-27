# guiex.py APPDIR OUT SHOTDIR TOOL [key=value...]: run a tool's example through the window
import sys,time
sys.path.insert(0,sys.argv[1]); out,shots,tool=sys.argv[2:5]
from PySide6.QtWidgets import QApplication
from studio import window as W
msgs=[]; W.AssemblerPage.warn=lambda s,t: msgs.append(t)
app=QApplication([]); w=W.Window(); w.show()
p=next(p for p in w.pages if p.a.id==tool); w.list.setCurrentRow(W.ASSEMBLERS.index(p.a))
def wait(c,t):
    e=time.time()+t
    while not c() and time.time()<e: app.processEvents(); time.sleep(.02)
    return c()
p.load_example(); p.set_values(dict(a.split('=',1) for a in sys.argv[5:])); p.out_edit.setText(out); print(p.values())
wait(lambda:False,.5); p.adv_btn.setChecked(True); wait(lambda:False,.3); w.grab().save(f'{shots}/{tool}-form.png'); p.adv_btn.setChecked(False)
p.start(); ok=wait(lambda:p.finished_ok or msgs,500); wait(lambda:False,.5); w.grab().save(f'{shots}/{tool}-done.png')
print(ok,msgs,p.status.text()); print(p.result_label.text() if p.finished_ok else p.log.toPlainText()[-2500:]); print([c.text() for _,c in p.stage_rows.values()])
