# one.py APPDIR OUT TOOL TIMEOUT key=value... : one run through the window with real reads. files=, short_reads= are comma separated
import sys, time
sys.path.insert(0, sys.argv[1]); out, tool, limit = sys.argv[2], sys.argv[3], float(sys.argv[4])
from PySide6.QtWidgets import QApplication
from studio import window as W
msgs = []; W.AssemblerPage.warn = lambda s, t: msgs.append(t)
app = QApplication([]); w = W.Window(); w.show()
p = next(p for p in w.pages if p.a.id == tool); w.list.setCurrentRow(W.ASSEMBLERS.index(p.a))
v = dict(a.split('=', 1) for a in sys.argv[5:]); files = v.pop('files').split(',')
if 'short_reads' in v: v['short_reads'] = v['short_reads'].split(',')
p.files.add(files); p.set_values(v); p.out_edit.setText(out); print(p.values(), flush=True)
def wait(c, t):
    e = time.time() + t
    while not c() and time.time() < e: app.processEvents(); time.sleep(.02)
    return c()
p.start(); wait(lambda: p.runner.running() or msgs, 10)
wait(lambda: p.finished_ok or msgs or not p.runner.running(), limit); wait(lambda: False, 1)
w.grab().save(out + '/window.png')
print('ok' if p.finished_ok else 'FAILED', msgs, p.status.text(), [c.text() for _, c in p.stage_rows.values()])
print(p.result_label.text() if p.finished_ok else p.log.toPlainText()[-2500:])
sys.exit(0 if p.finished_ok else 1)
