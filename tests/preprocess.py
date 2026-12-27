# preprocess.py APPDIR OUT SHOTDIR: fastp example, then its buttons to FastQC, GenomeScope and NextPolish, all through the window
# (NextPolish is only filled in, not run)
import os,sys,time
sys.path.insert(0,sys.argv[1]); out,shots=map(os.path.abspath,sys.argv[2:4])
from PySide6.QtWidgets import QApplication,QPushButton
from studio import window as W
msgs=[]; opened=[]; W.AssemblerPage.warn=lambda s,t: msgs.append(t); W.QDesktopServices.openUrl=lambda u: opened.append(u.toLocalFile())
app=QApplication([]); w=W.Window(); w.show()
def wait(c,t):
    e=time.time()+t
    while not c() and time.time()<e: app.processEvents(); time.sleep(.02)
    return c()
def go(p,o):
    p.out_edit.setText(o); p.start(); ok=wait(lambda:p.finished_ok or msgs,300); wait(lambda:False,.5); w.grab().save(f'{shots}/pre-{p.a.id}.png')
    print(p.a.name,ok,msgs,p.status.text(),p.result_label.text() if p.finished_ok else p.log.toPlainText()[-2500:],[c.text() for _,c in p.stage_rows.values()])
    if not ok or msgs: sys.exit(1)
    p.report_btn.click(); assert os.path.getsize(opened[-1])>1000,opened
def press(p,name): next(b for b in p.result_box.findChildren(QPushButton) if name in b.text()).click(); return w.stack.currentWidget()
a=next(p for p in w.pages if p.a.id=='fastp'); w.select(a.a); a.load_example(); go(a,out+'/정리')
clean=a.a.cleaned(a.result_path); assert len(clean)==2 and all(map(os.path.exists,clean)),clean
b=press(a,'FastQC'); assert b.a.id=='fastqc' and b.files.files()==list(map(W.norm,clean)); go(b,out+'/품질')
c=press(a,'GenomeScope'); assert c.a.id=='genomescope' and c.files.files()==list(map(W.norm,clean)); c.set_values({'ploidy':'1'}); go(c,out+'/게놈')
d=next(p for p in w.pages if p.a.id=='nextpolish'); d.files.add([clean[0]]); d.set_values({'genome':clean[0]}); assert press(a,'NextPolish') is d
v=d.values(); assert v['short_reads']==list(map(W.norm,clean)) and not v['unpaired'] and v['genome'] and d.files.files(),v
e=press(b,'fastp'); assert e is a and a.files.files()==b.files.files()
print('OK'); sys.stdout.flush(); os._exit(0)
