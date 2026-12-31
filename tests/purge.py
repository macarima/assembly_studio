# purge.py APPDIR OUT SHOTDIR: Racon example, its button to purge_dups, then other cutoffs in the same folder (alignments must not run again),
# all through the window; at the end the button to BUSCO, if BUSCO is there
import os,sys,time
sys.path.insert(0,sys.argv[1]); out,shots=map(os.path.abspath,sys.argv[2:4])
from PySide6.QtWidgets import QApplication,QMessageBox,QPushButton
from studio import window as W
msgs=[]; opened=[]; W.AssemblerPage.warn=lambda s,t: msgs.append(t); W.QDesktopServices.openUrl=lambda u: opened.append(u.toLocalFile())
class Box(QMessageBox):
    def exec(self): self.hit=next(b for b in self.buttons() if b.text()=='Resume')
    def clickedButton(self): return self.hit
app=QApplication([]); W.use_language('en'); W.QMessageBox=Box; w=W.Window(); w.show()
def wait(c,t):
    e=time.time()+t
    while not c() and time.time()<e: app.processEvents(); time.sleep(.02)
    return c()
def go(p,name):
    p.finished_ok=False; p.start(); ok=wait(lambda:p.finished_ok or msgs,300); wait(lambda:False,.5); w.grab().save(f'{shots}/purge-{name}.png')
    print(name,ok,msgs,p.status.text(),p.result_label.text() if p.finished_ok else p.log.toPlainText()[-2500:],[c.text() for _,c in p.stage_rows.values()])
    if not ok or msgs: sys.exit(1)
def press(p,name): next(b for b in p.result_box.findChildren(QPushButton) if name in b.text()).click(); return w.stack.currentWidget()
a=next(p for p in w.pages if p.a.id=='racon'); w.select(a.a); a.load_example(); a.out_edit.setText(out+'/이어 하기'); go(a,'racon')
b=press(a,'purge_dups'); v=b.values(); assert b.a.id=='purge_dups' and b.files.files()==a.files.files() and v['genome']==a.result_path and v['read_type']=='ont',v
go(b,'auto'); assert 'progress map 0/' in b.log.toPlainText()
b.report_btn.click(); assert opened[-1].endswith('coverage.html') and os.path.getsize(opened[-1])>5000,opened
b.set_values({'low':'3','mid':'20','high':'400'}); go(b,'by hand'); log=b.log.toPlainText()
assert 'skip finished step: coverage' in log and 'skip finished step: self' in log and 'low 3, mid 20, high 400' in log,log
if w.busco: c=press(b,'BUSCO'); assert c is w.busco,c
print('OK'); sys.stdout.flush(); os._exit(0)
