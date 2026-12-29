# memory_guard.py APPDIR OUT [commit]: the guard must stop a run when memory runs short, and leave no engine running (Windows).
# The PC only pretends to have 1 GB, without anything free, or (commit) with a page file of a fixed size and nothing left to promise.
# Its real memory is not filled
import sys,time
sys.path.insert(0,sys.argv[1])
from types import SimpleNamespace as N
import psutil
from PySide6.QtWidgets import QApplication
from studio import runner as R, window as W
msgs=[]; W.AssemblerPage.warn=lambda s,t: msgs.append(t)
app=QApplication([]); w=W.Window(); w.show()
p=next(p for p in w.pages if p.a.id=='nextdenovo'); w.select(p.a); p.load_example(); p.out_edit.setText(sys.argv[2])
me=psutil.Process(); before=set(me.children(recursive=True)); seen={}  # before: conhost.exe of this test
end=time.time()+300
commit='commit' in sys.argv[3:]
if commit: R._page_files=lambda: ['C:\\pagefile.sys 4096 4096']; W.COMMIT_LEFT=1000
psutil.virtual_memory=lambda: N(total=2**30,available=2**30 if commit else 0)
p.start(); time.sleep(.2); stopped=False
while time.time()<end and not stopped:
    app.processEvents(); time.sleep(.02)
    for c in set(me.children(recursive=True))-before: seen[c.pid]=c
    stopped=bool(seen) and (p.finished_ok or p.runner.stopped)
e=time.time()+10
while time.time()<e: app.processEvents(); time.sleep(.02)
left=[c for c in seen.values() if c.is_running()]
print('status:',p.status.text()); print('messages:',msgs); print('log:',p.log.toPlainText()[-600:]); print('seen',len(seen),'left',left)
ok=bool(seen) and p.runner.stopped and not p.finished_ok and not left
print('passed' if ok else 'FAILED'); sys.exit(not ok)
