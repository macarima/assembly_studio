# cfgrun.py APPDIR OUT TOOL MODE [CFG]: MODE cfg = import CFG and run; preset = example settings saved, wiped, applied again and run. Prints MD5
import sys,os,time,glob,hashlib,traceback
sys.path.insert(0,sys.argv[1]); out,tool,mode=sys.argv[2:5]
from PySide6.QtCore import QStandardPaths; QStandardPaths.setTestModeEnabled(True)
from PySide6.QtWidgets import QApplication
from studio import window as W
sys.excepthook=lambda *a:(traceback.print_exception(*a),os._exit(3))
msgs=[]; W.AssemblerPage.warn=lambda s,t: msgs.append(t); W.AssemblerPage.tell=lambda s,t: print('안내:',t.replace('\n',' | '))
W.AssemblerPage.ask_fit=lambda s,n,h: (print('맞추기 질문',n,h),True)[1]
W.QInputDialog.getText=lambda *a,**k:('시험 설정 '+tool,True); W.QMessageBox.question=lambda *a,**k:W.QMessageBox.Yes
app=QApplication([]); w=W.Window(); w.show()
p=next(p for p in w.pages if p.a.id==tool); w.list.setCurrentRow(W.ASSEMBLERS.index(p.a))
def wait(c,t):
    e=time.time()+t
    while not c() and time.time()<e: app.processEvents(); time.sleep(.02)
    return c()
if mode=='cfg': p.load_settings(sys.argv[5])
else:
    p.load_example(); th='2' if tool=='nextdenovo' else '1'; p.set_values({'threads':th}); p.touched.add('threads'); want=p.values(); p.save_preset(); p.reset(); p.fill_presets()
    p.apply_preset('시험 설정 '+tool); got=p.values(); auto=set(p.a.suggest([],4,16)); assert {k:v for k,v in got.items() if k not in auto}=={k:v for k,v in want.items() if k not in auto}; assert got['threads']==th; p.delete_preset(); assert not p.presets
os.makedirs(out,exist_ok=True); p.out_edit.setText(out); print(p.values()); t=time.time(); p.start(); wait(lambda:p.finished_ok or msgs,900); wait(lambda:False,.5); w.grab().save(out+'/window.png')
print(tool,mode,'OK' if p.finished_ok else 'FAILED',msgs,f'{time.time()-t:.0f}s',p.result_label.text() if p.finished_ok else p.log.toPlainText()[-2500:])
for n in ('nd.asm.fasta','genome.nextpolish.fasta','asm.cns.fa','assembly.fasta'):
    for f in glob.glob(out+'/**/'+n,recursive=True): print(hashlib.md5(open(f,'rb').read()).hexdigest(),n)
sys.stdout.flush(); os._exit(0)
