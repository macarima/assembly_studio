# memory_guard.py APPDIR OUT: the guard must stop a run when memory runs short, and leave no engine running (Windows).
# The PC only pretends to have 1 GB without anything free; its real memory is not filled
import sys,time
sys.path.insert(0,sys.argv[1])
from types import SimpleNamespace as N
import psutil
from PySide6.QtWidgets import QApplication
from studio import window as W
msgs=[]; W.AssemblerPage.warn=lambda s,t: msgs.append(t)
app=QApplication([]); w=W.Window(); w.show()
p=next(p for p in w.pages if p.a.id=='nextdenovo'); w.select(p.a); p.load_example(); p.out_edit.setText(sys.argv[2])
me=psutil.Process(); seen={}; end=time.time()+300
psutil.virtual_memory=lambda: N(total=2**30,available=0,percent=100,used=2**30,free=0)
p.start(); time.sleep(.2); stopped=False
while time.time()<end and not stopped:
    app.processEvents(); time.sleep(.02)
    for c in me.children(recursive=True): seen[c.pid]=c
    stopped=bool(seen) and (p.finished_ok or p.runner.stopped)
e=time.time()+10
while time.time()<e: app.processEvents(); time.sleep(.02)
left=[c for c in seen.values() if c.is_running()]
print('status:',p.status.text()); print('messages:',msgs); print('log:',p.log.toPlainText()[-600:]); print('seen',len(seen),'left',left)
ok=bool(seen) and p.runner.stopped and not p.finished_ok and not left
print('passed' if ok else 'FAILED'); sys.exit(not ok)
