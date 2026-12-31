import json
import os
import re
import subprocess
import sys
import time

from PySide6.QtCore import QLibraryInfo, QLocale, QSize, QStandardPaths, Qt, QThread, QTimer, QTranslator, QUrl, Signal
from PySide6.QtGui import QDesktopServices, QFontDatabase, QIcon, QPalette
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QFileDialog, QFormLayout, QFrame, QGraphicsOpacityEffect, QGroupBox, QHBoxLayout,
    QInputDialog, QLabel, QLineEdit,
    QListWidget, QListWidgetItem, QMainWindow, QMessageBox, QPlainTextEdit, QProgressBar, QPushButton, QScrollArea,
    QSplitter, QStackedWidget, QTabWidget, QToolButton, QVBoxLayout, QWidget)

from .assemblers import ASSEMBLERS, GROUPS, SECTIONS, InputError
from .assemblers.base import READ_EXT, ROOT
from .lang import LANGUAGES, T, follow, language, say, set_language
from .runner import Runner, commit_left, keep_awake
from .settings import FILE_KINDS, Presets, clean, load_file, save_file, without_files, write_json

APP = 'Assembly Studio'
STATE_FILE = 'studio.json'
SIZE_ROLE = Qt.UserRole + 1
WAITING = '대기', 'waiting'
MAC = sys.platform == 'darwin'
WIN = os.name == 'nt'
MEMORY_LIMIT = 0.85  # of the RAM; beyond it macOS starts to swap and becomes unusable
MEMORY_LEFT = 0.08  # of the RAM; with less than this free, Windows is about to move memory to the disk
COMMIT_LEFT = 0.03  # of the RAM; with less than this left to promise, programs on Windows soon fail


def file_filter(endings=READ_EXT):
    return T('서열 파일', 'Sequence files') + f' ({" ".join("*" + e for e in endings)});;' + all_files()


def all_files():
    return T('모든 파일 (*)', 'All files (*)')


def button(ko, en, slot, tip=None):
    b = QPushButton()
    say(b, 'setText', ko, en)
    if tip:
        say(b, 'setToolTip', *tip)
    b.clicked.connect(lambda: slot())
    return b


def group(ko, en):
    box = QGroupBox()
    say(box, 'setTitle', ko, en)
    return box


def machine():
    import psutil
    return psutil.cpu_count() or 4, psutil.virtual_memory().total / 2**30


def dim(label):
    """secondary text; the placeholder color of macOS is too faint to read"""
    if MAC:
        e = QGraphicsOpacityEffect(label)
        e.setOpacity(0.75)
        label.setGraphicsEffect(e)
    else:
        label.setForegroundRole(QPalette.PlaceholderText)


def resources():
    """what the suggested settings may use; the system and the other programs need the rest"""
    cpus, ram = machine()
    if WIN:  # 90% of the threads, so that the PC never runs at its limit for hours
        cpus = max(1, cpus * 9 // 10)
    return cpus, max(4, ram - 4) if MAC or WIN else ram


def out_of_memory(used):
    """must a run that uses `used` bytes stop before the computer freezes?"""
    import psutil
    ram = psutil.virtual_memory()
    if WIN:  # memory may be promised but never touched there, so what is really left decides
        left = commit_left()  # with a page file of a fixed size, promised memory runs out too
        short = ram.available < ram.total * MEMORY_LEFT or left is not None and left < ram.total * COMMIT_LEFT
        return short and used > ram.total * 0.5
    return used > ram.total * MEMORY_LIMIT


def norm(p):
    return os.path.normpath(p)


def new_folder(parent, name):
    """path in `parent` that no run has used yet: name, name-2, name-3, ..."""
    path, n = os.path.join(parent, name), 1
    while os.path.lexists(path):
        n += 1
        path = os.path.join(parent, f'{name}-{n}')
    return path


def human(n):
    for unit in ('B', 'KB', 'MB', 'GB'):
        if n < 1024:
            return f'{n:.0f} {unit}' if unit == 'B' else f'{n:.1f} {unit}'
        n /= 1024
    return f'{n:.1f} TB'


def elapsed(sec):
    sec = int(sec)
    return f'{sec // 3600}:{sec // 60 % 60:02d}:{sec % 60:02d}'


class FileList(QListWidget):
    changed = Signal()

    def __init__(self, endings=READ_EXT):
        super().__init__()
        self.endings = endings
        self.setAcceptDrops(True)
        self.setSelectionMode(QListWidget.ExtendedSelection)
        self.setMinimumHeight(90)
        self.setMaximumHeight(140)
        follow(self, self.write_names)

    def files(self):
        return [self.item(i).data(Qt.UserRole) for i in range(self.count())]

    def add(self, paths):
        have = {os.path.normcase(f) for f in self.files()}
        for p in map(norm, paths):
            if os.path.normcase(p) in have:
                continue
            have.add(os.path.normcase(p))
            item = QListWidgetItem()
            item.setToolTip(p)
            item.setData(Qt.UserRole, p)
            item.setData(SIZE_ROLE, human(os.path.getsize(p)) if os.path.exists(p) else '')
            self.addItem(item)
        self.write_names()
        self.changed.emit()

    def write_names(self):
        for item in map(self.item, range(self.count())):
            size = item.data(SIZE_ROLE) or T('파일 없음', 'file not found')
            item.setText(f'{os.path.basename(item.data(Qt.UserRole))}   ({size})')

    def remove_selected(self):
        for item in self.selectedItems():
            self.takeItem(self.row(item))
        self.changed.emit()

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    dragMoveEvent = dragEnterEvent

    def dropEvent(self, e):
        paths = [u.toLocalFile() for u in e.mimeData().urls()]
        self.add(p for p in paths if p.lower().endswith(self.endings))
        e.acceptProposedAction()


class PathEdit(QWidget):
    """one file: `kind='file'` fields"""

    def __init__(self, label, optional):
        super().__init__()
        self.label = label  # function: the text in the current language
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self.edit = QLineEdit()
        if optional:
            say(self.edit, 'setPlaceholderText', '선택 사항', 'Optional')
        pick = button('찾기…', 'Browse…', self.pick)
        lay.addWidget(self.edit, 1); lay.addWidget(pick)

    def pick(self):
        path, _ = QFileDialog.getOpenFileName(self, self.label(), self.edit.text(), file_filter())
        if path:
            self.edit.setText(norm(path))

    def value(self):
        t = self.edit.text().strip().strip('"')
        return norm(t) if t else ''

    def set_value(self, v):
        self.edit.setText(v or '')


class PathList(QWidget):
    """any number of files: `kind='files'` fields"""

    def __init__(self, label):
        super().__init__()
        self.label = label
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self.list = FileList()
        self.list.setMinimumHeight(56)
        self.list.setMaximumHeight(80)
        row = QHBoxLayout()
        row.addWidget(button('파일 추가…', 'Add files…', self.pick))
        row.addWidget(button('빼기', 'Remove', self.list.remove_selected))
        row.addStretch()
        lay.addWidget(self.list); lay.addLayout(row)

    def pick(self):
        paths, _ = QFileDialog.getOpenFileNames(self, self.label(), '', file_filter())
        self.list.add(paths)

    def value(self):
        return self.list.files()

    def set_value(self, v):
        self.list.clear()
        self.list.add(v or [])


class LinesEdit(QPlainTextEdit):
    """several lines of text: `kind='lines'` fields"""

    def __init__(self):
        super().__init__(tabChangesFocus=True, lineWrapMode=QPlainTextEdit.NoWrap)
        self.setFixedHeight(80)

    def value(self):
        return self.toPlainText().strip()

    def set_value(self, v):
        self.setPlainText(v or '')


def profile(name):
    """file in the user's profile, which outlives an update of the program"""
    return os.path.join(QStandardPaths.writableLocation(QStandardPaths.GenericDataLocation), 'AssemblyStudio', name)


def preset_store():
    return Presets(profile('presets.json'))


def system_language():
    if MAC:  # Qt only looks at LANG there, which is not set for an app opened in the Finder
        try:
            r = subprocess.run(['/usr/bin/defaults', 'read', '-g', 'AppleLanguages'], capture_output=True, text=True, timeout=5)
            return re.findall(r'[\w-]+', r.stdout)[0]
        except (OSError, subprocess.SubprocessError, IndexError):
            pass
    return ''.join(QLocale.system().uiLanguages()[:1])


def first_language():
    """what the user picked last time, else Korean on a Korean computer and English on any other"""
    try:
        with open(profile('settings.json'), encoding='utf-8') as f:
            code = json.load(f)['language']
        if code in dict(LANGUAGES):
            return code
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return 'ko' if system_language().startswith('ko') else 'en'


def use_language(code):
    """our texts, and those of Qt: OK, Cancel, Yes, No, the menu of text fields"""
    app = QApplication.instance()
    old = getattr(app, 'qt_texts', None)
    if old:
        app.removeTranslator(old)
    app.qt_texts = QTranslator()
    if code != 'en' and app.qt_texts.load(f'qtbase_{code}', QLibraryInfo.path(QLibraryInfo.TranslationsPath)):
        app.installTranslator(app.qt_texts)
    set_language(code)


def remember_language(code):
    try:
        os.makedirs(os.path.dirname(profile('settings.json')), exist_ok=True)
        write_json(profile('settings.json'), {'language': code})
    except OSError:
        pass  # asked for again next time, nothing else is lost


class ResultLoader(QThread):
    """reading a multi-gigabase assembly takes a while"""
    done = Signal(object)

    def __init__(self, assembler, outdir):
        super().__init__()
        self.assembler, self.outdir = assembler, outdir

    def run(self):
        try:
            self.done.emit(self.assembler.result(self.outdir))
        except OSError:
            self.done.emit(None)


class AssemblerPage(QWidget):
    """form, progress and log of one assembler"""
    state_changed = Signal()
    hand_over = Signal(object, object, dict, str)  # next tool, reads or None, values, output folder of this run

    def __init__(self, assembler):
        super().__init__()
        self.a = assembler
        self.inputs = {}
        self.rows = {}  # field key -> widget, its label, its hint
        self.touched = set()  # resource fields the user edited: do not overwrite them with suggestions
        self.outdir = ''
        self.error_logs = []
        self.finished_ok = False
        self.runner = Runner()
        self.runner.line.connect(self.on_line)
        self.runner.finished.connect(self.on_finished)
        self.timer = QTimer(self, interval=1000)
        self.timer.timeout.connect(self.tick)
        self.build()
        self.suggest()

    # ---- layout
    def build(self):
        root = QVBoxLayout(self)
        title = QLabel(self.a.name)
        f = title.font(); f.setPointSizeF(f.pointSizeF() * 1.6); f.setBold(True); title.setFont(f)
        root.addWidget(title)
        summary = QLabel(wordWrap=True)
        follow(summary, lambda: summary.setText(self.a.summary))
        root.addWidget(summary)
        split = QSplitter(Qt.Horizontal)
        split.setChildrenCollapsible(False)
        root.addWidget(split, 1)
        split.addWidget(self.build_form())
        split.addWidget(self.build_progress())
        split.setStretchFactor(0, 0)
        split.setStretchFactor(1, 1)
        split.setSizes([540, 520] if MAC else [470, 560])

        bar = QHBoxLayout()
        self.status = QLabel('')
        self.status.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.start_btn = button('', '', self.start)
        follow((self.start_btn, 'setText'), lambda: self.start_btn.setText(T(f'{self.a.job} 시작', f'Start {self.a.job.lower()}')))
        self.start_btn.setDefault(True)
        self.stop_btn = button('중지', 'Stop', self.confirm_stop)
        self.stop_btn.setEnabled(False)
        for b in (self.start_btn, self.stop_btn):
            b.setMinimumSize(110, 34)
        bar.addWidget(self.status, 1)
        bar.addWidget(self.stop_btn)
        bar.addWidget(self.start_btn)
        root.addLayout(bar)

    def build_form(self):
        self.form = QWidget()
        lay = QVBoxLayout(self.form)
        lay.setContentsMargins(0, 0, 8, 0)

        box = QGroupBox()
        follow(box, lambda box=box: box.setTitle(self.a.reads_label))
        b = QVBoxLayout(box)
        self.files = FileList(self.a.read_ext)
        self.files.changed.connect(self.suggest)
        b.addWidget(self.files)
        row = QHBoxLayout()
        row.addWidget(button('파일 추가…', 'Add files…', self.pick_files))
        row.addWidget(button('선택 항목 빼기', 'Remove selected', self.files.remove_selected))
        row.addStretch()
        if self.a.example():
            row.addWidget(button('예제로 시험', 'Try the example', self.load_example,
                                 ('함께 들어 있는 작은 데이터로 설정을 채웁니다. 저장 폴더만 고르면 실행할 수 있습니다.',
                                  'Fills in the settings with a small bundled data set. You only choose the output folder.')))
        b.addLayout(row)
        lay.addWidget(box)

        lay.addWidget(self.build_presets())

        box = group('설정', 'Settings')
        basic = QFormLayout(box, fieldGrowthPolicy=QFormLayout.AllNonFixedFieldsGrow)
        out = QHBoxLayout()
        self.out_edit = QLineEdit()
        say(self.out_edit, 'setPlaceholderText', '빈 폴더를 고르세요', 'Choose an empty folder')
        out.addWidget(self.out_edit); out.addWidget(button('찾기…', 'Browse…', self.pick_out))
        label = QLabel()
        say(label, 'setText', '저장 폴더', 'Output folder')
        basic.addRow(label, out)
        lay.addWidget(box)

        self.adv_btn = QToolButton(checkable=True, autoRaise=True, arrowType=Qt.RightArrow)
        say(self.adv_btn, 'setText', '고급 설정', 'Advanced settings')
        self.adv_btn.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        if MAC:  # the native look puts white text on light gray in dark mode
            self.adv_btn.setStyleSheet('QToolButton { border: none; }')
        self.adv = QGroupBox()
        adv = QFormLayout(self.adv, fieldGrowthPolicy=QFormLayout.AllNonFixedFieldsGrow)
        self.adv.hide()

        def toggle(on):
            self.adv.setVisible(on)
            self.adv_btn.setArrowType(Qt.DownArrow if on else Qt.RightArrow)
        self.adv_btn.toggled.connect(toggle)
        lay.addWidget(self.adv_btn)
        lay.addWidget(self.adv)

        for fd in self.a.fields():
            if fd.kind == 'choice':
                w = QComboBox(sizeAdjustPolicy=QComboBox.AdjustToMinimumContentsLengthWithIcon)  # fills its row anyway
                for value, label in fd.choices:
                    w.addItem(label, value)
                w.setCurrentIndex(w.findData(fd.default))
            elif fd.kind == 'bool':
                w = QCheckBox(fd.label)
                w.setChecked(fd.default)
            elif fd.kind == 'file':
                w = PathEdit(lambda k=fd.key: self.field(k).label, fd.optional)
            elif fd.kind == 'files':
                w = PathList(lambda k=fd.key: self.field(k).label)
            elif fd.kind == 'lines':
                w = LinesEdit()
            else:
                w = QLineEdit(fd.default)
                w.textEdited.connect(lambda _, k=fd.key: self.touched.add(k))
            self.inputs[fd.key] = w
            form = adv if fd.advanced else basic
            label = hint = None
            if fd.kind == 'bool':
                form.addRow(w)
            else:
                label = QLabel()
                form.addRow(label, w)
            if fd.tip and not fd.advanced:
                hint = QLabel(wordWrap=True)
                dim(hint)
                form.addRow('', hint)
            self.rows[fd.key] = w, label, hint
        follow((self, 'fields'), self.write_fields)
        lay.addStretch()

        area = QScrollArea(widgetResizable=True, frameShape=QFrame.NoFrame)
        area.setWidget(self.form)
        area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        area.setMinimumWidth(430)
        return area

    def field(self, key):
        return next(f for f in self.a.fields() if f.key == key)

    def write_fields(self):
        for fd in self.a.fields():
            w, label, hint = self.rows[fd.key]
            w.setToolTip(fd.tip)
            (label or w).setText(fd.label)
            if hint:
                hint.setText(fd.tip)
            if fd.kind == 'choice':
                for i, (_, text) in enumerate(fd.choices):
                    w.setItemText(i, text)

    def build_presets(self):
        box = group('자주 쓰는 설정', 'Saved settings')
        b = QVBoxLayout(box)
        row = QHBoxLayout()
        self.preset_box = QComboBox()
        say(self.preset_box, 'setToolTip', '고르면 저장해 둔 설정으로 바꿉니다. 리드 파일과 저장 폴더는 그대로 둡니다.',
            'Applies the saved settings you choose. Read files and output folder stay as they are.')
        self.preset_box.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.preset_box.activated.connect(lambda i: self.apply_preset(self.preset_box.itemText(i)))
        self.preset_save = button('저장…', 'Save…', self.save_preset,
                                  ('지금 설정에 이름을 붙여 저장합니다. 리드 파일과 저장 폴더는 저장하지 않습니다.',
                                   'Saves the current settings under a name, without read files and output folder.'))
        self.preset_del = button('삭제', 'Delete', self.delete_preset)
        row.addWidget(self.preset_box, 1); row.addWidget(self.preset_save); row.addWidget(self.preset_del)
        b.addLayout(row)
        row = QHBoxLayout()
        cfg = bool(self.a.cfg_names)
        row.addWidget(button('설정 파일 불러오기…', 'Load setting file…', self.pick_settings,
                             (('직접 쓴 run.cfg나 ' if cfg else '') + '이 프로그램에서 만든 .json 설정 파일을 불러옵니다.',
                              'Loads ' + ('your own run.cfg or ' if cfg else '') + 'a .json setting file made by this program.')))
        row.addWidget(button('파일로 내보내기…', 'Export to file…', self.export_settings,
                             ('지금 설정을 .json 파일로 저장합니다. 다른 컴퓨터에서 불러올 수 있습니다.',
                              'Saves the current settings as a .json file, which can be loaded on another computer.')))
        row.addStretch()
        b.addLayout(row)
        self.fill_presets()
        return box

    def build_progress(self):
        self.tabs = QTabWidget()
        page = QWidget()
        lay = QVBoxLayout(page)
        self.stage_rows = {}
        names = {}
        for sid, _ in self.a.stages:
            row = QHBoxLayout()
            name, bar, count = QLabel(), QProgressBar(textVisible=False), QLabel()
            say(count, 'setText', *WAITING)
            names[sid] = name
            name.setMinimumWidth(150)
            count.setMinimumWidth(70)
            count.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            bar.setMaximum(1)
            row.addWidget(name); row.addWidget(bar, 1); row.addWidget(count)
            lay.addLayout(row)
            self.stage_rows[sid] = (bar, count)
        follow((self, 'stages'), lambda: [names[sid].setText(text) for sid, text in self.a.stages])
        self.result_box = QGroupBox()
        follow(self.result_box, lambda: self.result_box.setTitle(T(f'{self.a.job} 결과', f'{self.a.job} result')))
        r = QVBoxLayout(self.result_box)
        self.result_label = QLabel(textFormat=Qt.RichText)
        self.result_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        r.addWidget(self.result_label)
        self.open_btn = button('결과 폴더 열기', 'Open result folder',
                               lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(self.result_dir)))
        buttons = [self.open_btn]
        if self.a.report:
            self.report_btn = button('보고서 열기', 'Open report',
                                     lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(self.a.report_page(self.result_path))))
            buttons.insert(0, self.report_btn)
        for b in ASSEMBLERS:
            if b.available and b.follows(self.a):
                btn = button('', '', lambda b=b: self.hand_over.emit(
                    b, *b.from_run(self.a, self.run_files, self.run_values, self.result_path), self.outdir))
                follow((btn, 'setText'), lambda b=b, btn=btn: btn.setText(b.go_on_label))
                buttons.append(btn)
        for i in range(0, len(buttons), 2):
            row = QHBoxLayout()
            for btn in buttons[i:i + 2]:
                row.addWidget(btn)
            row.addStretch()
            r.addLayout(row)
        self.result_box.hide()
        lay.addSpacing(8)
        lay.addWidget(self.result_box)
        lay.addStretch()
        self.tabs.addTab(page, '')
        self.log = QPlainTextEdit(readOnly=True, maximumBlockCount=20000, lineWrapMode=QPlainTextEdit.NoWrap)
        self.log.setFont(QFontDatabase.systemFont(QFontDatabase.FixedFont))
        self.tabs.addTab(self.log, '')
        follow(self.tabs, lambda: [self.tabs.setTabText(i, t) for i, t in enumerate((T('진행 상황', 'Progress'), T('로그', 'Log')))])
        return self.tabs

    # ---- form values
    def values(self):
        out = {}
        for k, w in self.inputs.items():
            out[k] = w.value() if isinstance(w, (PathEdit, PathList, LinesEdit)) else w.currentData() if isinstance(w, QComboBox) else w.isChecked() if isinstance(w, QCheckBox) else w.text()
        return out

    def set_values(self, values):
        for k, v in values.items():
            w = self.inputs.get(k)
            if isinstance(w, (PathEdit, PathList, LinesEdit)):
                w.set_value(v)
            elif isinstance(w, QComboBox):
                w.setCurrentIndex(max(0, w.findData(v)))
            elif isinstance(w, QCheckBox):
                w.setChecked(bool(v))
            elif w:
                w.setText(str(v))

    def suggest(self):
        s = self.a.suggest(self.files.files(), *resources())
        self.set_values({k: v for k, v in s.items() if k not in self.touched})

    def pick_files(self):
        paths, _ = QFileDialog.getOpenFileNames(self, T('리드 파일 선택', 'Choose read files'), '', file_filter(self.a.read_ext))
        self.files.add(paths)

    def pick_out(self):
        d = QFileDialog.getExistingDirectory(self, T('저장 폴더 선택', 'Choose the output folder'), self.out_edit.text())
        if d:
            self.set_outdir(norm(d))

    def set_outdir(self, d):
        self.out_edit.setText(d)
        state = self.read_state(d)
        if state and state.get('assembler') == self.a.id and not self.files.count():
            if QMessageBox.question(self, APP, T(
                    '이 폴더에는 이전에 실행한 작업이 있습니다. 그 설정을 불러올까요?',
                    'This folder holds an earlier run. Load its settings?')) == QMessageBox.Yes:
                self.load(state)

    def load(self, state):
        self.reset()
        self.files.clear()
        self.touched = {f.key for f in self.a.fields()}
        self.set_values(clean(self.a, state['values']))
        self.files.add(state['files'])

    def defaults(self):
        return {f.key: f.default for f in self.a.fields() if f.kind not in FILE_KINDS}

    def reset(self):
        """everything but the files and the output folder"""
        self.touched.clear()
        self.set_values(self.defaults())
        self.preset_box.setCurrentIndex(-1)

    # ---- presets and setting files
    def fill_presets(self, current=''):
        self.presets = preset_store().all(self.a)
        self.preset_box.clear()
        self.preset_box.addItems(list(self.presets))
        say(self.preset_box, 'setPlaceholderText',
            *(('골라서 적용', 'Choose to apply') if self.presets else ('저장한 설정이 없습니다', 'No saved settings')))
        self.preset_box.setCurrentIndex(self.preset_box.findText(current, Qt.MatchExactly | Qt.MatchCaseSensitive) if current else -1)
        self.preset_box.setEnabled(bool(self.presets))
        self.preset_del.setEnabled(bool(self.presets))

    def apply(self, values, files=None):
        """replace the settings; files stay unless new ones are given, and suggestions fill in what `values` leaves out"""
        self.reset()
        self.touched = set(values)
        self.set_values(values)
        if files is not None:
            self.files.clear()
            self.files.add(files)
        self.suggest()
        if values.get('cfg_extra'):
            self.adv_btn.setChecked(True)

    def own_settings(self):
        """without files, and without suggested numbers that the user did not change: they depend on data and computer"""
        auto = set(self.a.suggest(self.files.files(), *resources())) - self.touched
        return {k: v for k, v in without_files(self.a, self.values()).items() if k not in auto}

    def apply_preset(self, name):
        self.apply(without_files(self.a, clean(self.a, self.presets[name])))
        self.preset_box.setCurrentText(name)

    def save_preset(self):
        name, ok = QInputDialog.getText(self, APP, T('설정 이름', 'Name of the settings'), QLineEdit.Normal, self.preset_box.currentText())
        name = ' '.join(name.split())
        if not ok or not name:
            return
        self.fill_presets(self.preset_box.currentText())  # another window may have saved some
        if name in self.presets and QMessageBox.question(self, APP, T(
                f'"{name}" 설정이 이미 있습니다. 지금 설정으로 바꿀까요?',
                f'"{name}" already exists. Replace it with the current settings?')) != QMessageBox.Yes:
            return
        try:
            preset_store().save(self.a, name, self.own_settings())
        except OSError as e:
            return self.warn(T(f'설정을 저장하지 못했습니다.\n{e}', f'Could not save the settings.\n{e}'))
        self.fill_presets(name)

    def delete_preset(self):
        name = self.preset_box.currentText()
        if not name:
            return self.warn(T('삭제할 설정을 먼저 목록에서 골라 주세요.', 'First choose the settings to delete from the list.'))
        if QMessageBox.question(self, APP, T(f'저장한 설정 "{name}"을(를) 삭제할까요?',
                                             f'Delete the saved settings "{name}"?')) != QMessageBox.Yes:
            return
        try:
            preset_store().delete(self.a, name)
        except OSError as e:
            return self.warn(T(f'설정을 삭제하지 못했습니다.\n{e}', f'Could not delete the settings.\n{e}'))
        self.fill_presets()

    def export_settings(self):
        name = self.preset_box.currentText() or T('설정', 'settings')
        name = ''.join('_' if c in '\\/:*?"<>|' else c for c in f'{self.a.name} {name}.json')
        path, _ = QFileDialog.getSaveFileName(self, T('설정을 파일로 내보내기', 'Export settings to a file'),
                                              os.path.join(self.out_edit.text().strip(), name),
                                              T('설정 파일 (*.json)', 'Setting files (*.json)'))
        if not path:
            return
        try:
            save_file(path, self.a, self.own_settings())
        except OSError as e:
            self.warn(T(f'설정을 저장하지 못했습니다.\n{e}', f'Could not save the settings.\n{e}'))

    def pick_settings(self):
        path, _ = QFileDialog.getOpenFileName(self, T('설정 파일 불러오기', 'Load a setting file'), '',
                                              T('설정 파일 (*.cfg *.json)', 'Setting files (*.cfg *.json)') + ';;' + all_files())
        if path:
            self.load_settings(norm(path))

    def load_settings(self, path):
        try:
            got = load_file(path, self.a)
            need, have = self.a.demand(got.values), machine()
            if need[0] > have[0] or need[1] > have[1]:
                fit = self.ask_fit(need, have)
                if fit is None:
                    return
                if fit:
                    got = load_file(path, self.a, fit=True)
        except InputError as e:
            return self.warn(str(e))
        self.apply(got.values, got.files)
        name = os.path.basename(path)
        self.tell('\n\n'.join([T(f'설정을 불러왔습니다: {name}', f'Settings loaded: {name}')] + got.notes
                              + ([] if self.out_edit.text().strip() else
                                 [T('저장 폴더를 고른 뒤 시작해 주세요.', 'Choose the output folder, then start.')])))

    def ask_fit(self, need, have):
        """-> True: suggest numbers for this computer, False: as in the file, None: cancel"""
        parts = []
        if need[0] > have[0]:
            parts.append(T(f'스레드 {need[0]}개 (이 컴퓨터는 {have[0]}개)', f'{need[0]} threads (this computer has {have[0]})'))
        if need[1] > have[1]:
            parts.append(T(f'정렬 메모리 {need[1]:.0f} GB (이 컴퓨터는 {have[1]:.0f} GB)',
                           f'{need[1]:.0f} GB of memory for sorting (this computer has {have[1]:.0f} GB)'))
        box = QMessageBox(QMessageBox.Question, APP, T('이 설정 파일은 이 컴퓨터보다 큰 컴퓨터에 맞춰져 있습니다.',
                                                          'This setting file was made for a larger computer than this one.'), parent=self)
        box.setInformativeText(T('동시에 쓰는 양: ', 'Used at the same time: ') + ', '.join(parts) + T(
            '\n작업 수, 스레드 수, 메모리를 이 컴퓨터에 맞게 바꿀까요? 나머지 설정은 그대로 씁니다.',
            '\nAdjust jobs, threads and memory to this computer? The other settings stay as they are.'))
        yes = box.addButton(T('맞게 바꾸기', 'Adjust'), QMessageBox.AcceptRole)
        no = box.addButton(T('파일 그대로', 'Keep as in file'), QMessageBox.DestructiveRole)
        box.addButton(T('취소', 'Cancel'), QMessageBox.RejectRole)
        box.setDefaultButton(yes)
        box.exec()
        return True if box.clickedButton() is yes else False if box.clickedButton() is no else None

    def receive(self, files, values, outdir):
        """take over what a finished run of another tool in `outdir` gives; files None: leave the reads as they are.
        The new run gets a folder of its own: some tools use the same names for their files"""
        if files is not None:
            self.files.clear()
        self.touched.clear()
        self.out_edit.setText(new_folder(outdir, self.a.id))
        self.set_values(values)
        self.files.add(files or [])

    def load_example(self):
        files, values = self.a.example()
        self.reset()
        self.files.clear()
        self.set_values(values)
        self.files.add(files)

    @staticmethod
    def read_state(d):
        try:
            with open(os.path.join(d, STATE_FILE), encoding='utf-8') as f:
                s = json.load(f)
            return s if isinstance(s.get('files'), list) and isinstance(s.get('values'), dict) else None
        except (OSError, ValueError, AttributeError):
            return None

    # ---- running
    def warn(self, text):
        QMessageBox.warning(self, APP, text)

    def tell(self, text):
        QMessageBox.information(self, APP, text)

    def start(self):
        if self.runner.running():
            return
        files, values = self.files.files(), self.values()
        out = self.out_edit.text().strip()
        if not files and not self.a.reads_optional:
            return self.warn(T('입력 리드 파일을 추가해 주세요.', 'Add the input read files.'))
        extra = []
        for fd in self.a.fields():
            if fd.kind in ('file', 'files'):
                v = values[fd.key]
                if not v and not fd.optional:
                    return self.warn(T(f'파일을 골라 주세요: {fd.label}', f'Choose a file: {fd.label}'))
                extra += v if fd.kind == 'files' else [v] if v else []
        missing = [f for f in files + extra if not os.path.isfile(f)]
        if missing:
            return self.warn(T('파일을 찾을 수 없습니다:\n', 'Files not found:\n') + '\n'.join(missing[:5]))
        if not out or not os.path.isabs(out):
            return self.warn(T('저장 폴더를 골라 주세요.', 'Choose the output folder.'))
        out = norm(out)

        restart = False
        old = self.read_state(out)
        own = self.a.uses_own_work(files + extra, out)
        same = False
        if old:
            resource = {f.key for f in self.a.fields() if f.resource}

            def key(s):
                return s.get('assembler'), s['files'], {k: v for k, v in {**self.defaults(), **s['values']}.items() if k not in resource}
            same = key(old) == key({'assembler': self.a.id, 'files': files, 'values': values})
        if not same and (own or old and old.get('assembler') != self.a.id):
            out = self.ask_new_folder(out, old)
            if not out:
                return
            self.out_edit.setText(out)
        elif old:
            box = QMessageBox(QMessageBox.Question, APP, '', parent=self)
            if same:
                box.setText(T('이 폴더에 같은 설정으로 실행한 작업이 있습니다.', 'This folder holds a run with the same settings.'))
                box.setInformativeText(T('이어서 실행하면 끝난 단계는 건너뜁니다.', 'If you resume it, finished steps are skipped.'))
                go = box.addButton(T('이어서 실행', 'Resume'), QMessageBox.AcceptRole)
            else:
                box.setText(T('이 폴더에 다른 입력이나 설정으로 실행한 작업이 있습니다.',
                              'This folder holds a run with other input or settings.'))
                box.setInformativeText(T('처음부터 실행하면 이전 중간 결과는 이름을 바꿔 그대로 보관합니다.',
                                         'If you start over, the earlier intermediate results are renamed and kept.'))
                go = None
            # starting over would move the input files away if they are results in this folder
            again = None if own else box.addButton(T('처음부터 실행', 'Start over'), QMessageBox.DestructiveRole)
            box.addButton(T('취소', 'Cancel'), QMessageBox.RejectRole)
            box.exec()
            if box.clickedButton() not in (go, again) or box.clickedButton() is None:
                return
            restart = box.clickedButton() is again
        try:
            os.makedirs(out, exist_ok=True)
            argv = self.a.prepare(files, values, out, restart)
            with open(os.path.join(out, STATE_FILE), 'w', encoding='utf-8') as f:
                json.dump({'assembler': self.a.id, 'files': files, 'values': values}, f, ensure_ascii=False, indent=1)
            self.reset_progress()
            self.runner.start(argv, out)
        except InputError as e:
            return self.warn(str(e))
        except OSError as e:
            return self.warn(T(f'시작하지 못했습니다.\n{e}', f'Could not start.\n{e}'))
        self.outdir, self.run_files, self.run_values = out, files, values
        self.t0, self.peak, self.over_limit = time.time(), 0, False
        self.log.appendPlainText(f'$ {" ".join(argv)}')
        self.set_running(True)

    def ask_new_folder(self, out, old):
        """`out` holds results that this run must not touch -> path of a new folder in it, or None: cancel"""
        new = new_folder(out, self.a.id)
        name = next((a.name for a in ASSEMBLERS if old and a.id == old.get('assembler')), '')
        box = QMessageBox(QMessageBox.Question, APP, T(f'이 폴더에는 {name} 작업 결과가 있습니다.', f'This folder holds results of {name}.')
                          if name else T('이 폴더에는 이번에 입력으로 쓸 이전 결과가 있습니다.',
                                         'This folder holds earlier results that are the input of this run.'), parent=self)
        box.setInformativeText(T(f'이전 결과는 그대로 두고, 그 안에 새 폴더를 만들어 {self.a.name} 결과를 저장합니다.\n\n{new}',
                                 f'They stay as they are. {self.a.name} saves its results in a new folder inside it.\n\n{new}'))
        yes = box.addButton(T('새 폴더에 저장하고 시작', 'Start in the new folder'), QMessageBox.AcceptRole)
        box.addButton(T('취소', 'Cancel'), QMessageBox.RejectRole)
        box.setDefaultButton(yes)
        box.exec()
        return new if box.clickedButton() is yes else None

    def reset_progress(self):
        self.error_logs = []
        self.finished_ok = False
        self.result_box.hide()
        self.log.clear()
        self.tabs.setCurrentIndex(0)
        for bar, count in self.stage_rows.values():
            bar.setMaximum(1); bar.setValue(0); say(count, 'setText', *WAITING)

    def set_running(self, on):
        self.start_btn.setEnabled(not on)
        self.stop_btn.setEnabled(on)
        self.form.setEnabled(not on)
        if on:
            self.timer.start()
            self.tick()
        else:
            self.timer.stop()
        self.state_changed.emit()

    def tick(self):
        took = elapsed(time.time() - self.t0)
        ko, en = f'실행 중 · {took}', f'Running · {took}'
        used = self.runner.memory()
        if used:
            self.peak = max(self.peak, used)
            ko += f' · 메모리 {human(used)} (최대 {human(self.peak)})'
            en += f' · memory {human(used)} (peak {human(self.peak)})'
            if self.window().memory_guard.isChecked() and not self.runner.stopped and out_of_memory(self.runner.committed()):
                self.over_limit = True
                self.runner.stop()
        say(self.status, 'setText', ko, en)

    def on_line(self, line):
        self.log.appendPlainText(line)
        ev = self.a.parse(line)
        if not ev:
            return
        if ev[0] == 'error_log':
            self.error_logs.append(ev[1])
        elif ev[1] in self.stage_rows:
            _, sid, done, total = ev
            bar, count = self.stage_rows[sid]
            bar.setMaximum(max(1, total)); bar.setValue(done)
            say(count, 'setText', *(('완료', 'done') if done >= total else (f'{done}/{total}',)))

    def confirm_stop(self):
        if QMessageBox.question(self, APP, T('실행을 중지할까요? 끝난 단계는 남아 있어 나중에 이어서 실행할 수 있습니다.',
                                             'Stop the run? Finished steps are kept, and you can resume it later.')) == QMessageBox.Yes:
            self.runner.stop()

    def on_finished(self, code):
        took = elapsed(time.time() - self.t0)
        peak = human(self.peak) if self.peak else ''

        def ended(ko, en):
            say(self.status, 'setText', f'{ko} · {took}' + (f' · 메모리 최대 {peak}' if peak else ''),
                f'{en} · {took}' + (f' · peak memory {peak}' if peak else ''))
        self.runner.cleanup()
        self.set_running(False)
        if self.runner.stopped:
            ended('중지했습니다', 'Stopped')
            if self.over_limit:
                self.warn(T('메모리를 너무 많이 써서, 컴퓨터가 멈추지 않도록 실행을 중지했습니다. 끝난 단계는 남아 있습니다.\n'
                            '동시에 실행할 작업 수나 스레드 수를 줄이고 같은 저장 폴더로 이어서 실행해 보세요.',
                            'The run used too much memory and was stopped before the computer froze. Finished steps are kept.\n'
                            'Lower the parallel jobs or threads and resume with the same output folder.'))
            return
        if code != 0:
            ended('실패했습니다', 'Failed')
            self.show_errors()
            return
        ended('끝났습니다', 'Finished')
        self.loader = ResultLoader(self.a, self.outdir)
        self.loader.done.connect(self.show_result)
        self.loader.start()

    def show_errors(self):
        text = ''
        for path in self.error_logs[:3]:
            try:
                with open(path, encoding='utf-8', errors='replace') as f:
                    tail = f.readlines()[-15:]
            except OSError:
                continue
            text += f'\n--- {path}\n' + ''.join(tail)
        if text:
            self.log.appendPlainText(text)
        self.tabs.setCurrentIndex(1)
        hint = ''
        if 'emory' in text or 'alloc' in text:
            hint = T('\n\n메모리가 부족한 것 같습니다. 동시에 실행할 작업 수나 스레드 수를 줄이고 이어서 실행해 보세요.',
                     '\n\nIt seems that memory ran out. Lower the parallel jobs or threads, then resume.')
        elif 'No space' in text or 'disk full' in text:
            hint = T('\n\n저장할 디스크 공간이 부족합니다. 공간을 확보한 뒤 이어서 실행해 보세요.',
                     '\n\nThe disk is full. Free some space, then resume.')
        self.warn(T(f'{self.a.job} 중 오류가 나서 멈췄습니다. 로그 탭에서 원인을 볼 수 있습니다.',
                    f'{self.a.job} stopped because of an error. The Log tab shows the cause.') + hint)

    def show_result(self, result):
        if not result:
            self.warn(T('실행은 끝났지만 결과 파일을 찾지 못했습니다. 로그 탭을 확인해 주세요.',
                        'The run ended, but no result file was found. Please check the Log tab.'))
            return
        self.finished_ok = True
        path, stats = result
        self.result_path, self.result_dir = path, os.path.dirname(path)

        def write():
            rows = ''.join(f'<tr><td>{T(*k)}&nbsp;&nbsp;</td><td align="right"><b>{v}</b></td></tr>' for k, v in stats)
            self.result_label.setText(f'<table cellspacing="3">{rows}</table><p>{norm(path)}</p>')
        follow(self.result_label, write)
        self.result_label.setWordWrap(True)
        self.result_box.show()
        QApplication.alert(self.window())


class PlannedPage(QWidget):
    def __init__(self, assembler):
        super().__init__()
        self.a = assembler
        lay = QVBoxLayout(self)
        t = QLabel(f'<h2>{assembler.name}</h2><p>{assembler.summary}</p><p>{T("아직 포팅하지 않았습니다.", "Not ported yet.")}</p>')
        t.setAlignment(Qt.AlignCenter)
        lay.addWidget(t)


class Window(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(APP)
        self.resize(1240, 800)
        self.list = QListWidget()
        self.list.setFixedWidth(215)
        self.pages = []  # with the form of an AssemblerPage
        self.busco = None
        self.stack = QStackedWidget()
        for section, *name in SECTIONS:
            tools = [a for a in ASSEMBLERS if a.section == section]
            if tools:
                self.add_heading(name)
            last = ''
            for a in tools:
                if a.group and a.group != last:
                    self.add_heading(GROUPS[a.group], small=True)
                last = a.group
                self.add_tool(a)
        self.list.setSpacing(2)
        self.list.currentItemChanged.connect(lambda item: item and self.stack.setCurrentIndex(item.data(Qt.UserRole)))
        self.select(ASSEMBLERS[0])
        c = QWidget()
        lay = QHBoxLayout(c)
        left = QVBoxLayout()
        head = QLabel()
        say(head, 'setText', '프로그램', 'Tools')
        left.addWidget(head)
        left.addWidget(self.list, 1)
        cpus, ram = machine()
        info = QLabel()
        say(info, 'setText', f'이 컴퓨터\n논리 코어 {cpus}개\n메모리 {ram:.0f} GB',
            f'This computer\n{cpus} logical cores\n{ram:.0f} GB memory')
        dim(info)
        left.addWidget(info)
        self.memory_guard = QCheckBox(checked=True, visible=False)
        say(self.memory_guard, 'setText', '메모리 부족 시\n자동 중지', 'Stop when memory\nruns short')
        if WIN:
            say(self.memory_guard, 'setToolTip',
                '컴퓨터의 메모리가 바닥나기 직전에 작업을 중지합니다. 끝난 단계는 남아 있어 이어서 실행할 수 있습니다.',
                'Stops a run just before the computer runs out of memory. Finished steps are kept, and you can resume it.')
        else:
            say(self.memory_guard, 'setToolTip',
                f'실행 중인 작업이 메모리의 {MEMORY_LIMIT:.0%}를 넘게 쓰면 중지합니다. 끝난 단계는 남아 있어 이어서 실행할 수 있습니다.',
                f'Stops a run that uses more than {MEMORY_LIMIT:.0%} of the memory. Finished steps are kept, and you can resume it.')
        if MAC or WIN:
            left.addWidget(self.memory_guard)
            self.memory_guard.show()
        left.addWidget(QLabel('언어 / Language'))
        self.language = QComboBox()
        for code, name in LANGUAGES:
            self.language.addItem(name, code)
        self.language.setCurrentIndex(self.language.findData(language()))
        self.language.activated.connect(self.change_language)
        left.addWidget(self.language)
        lay.addLayout(left)
        lay.addWidget(self.stack, 1)
        self.setCentralWidget(c)

    def add_heading(self, name, small=False):
        """name of a section, or of a group inside it (small), in the list: cannot be selected"""
        item = QListWidgetItem()
        item.setFlags(Qt.NoItemFlags)
        f = item.font(); f.setBold(not small); item.setFont(f)
        item.setForeground(self.palette().color(QPalette.PlaceholderText if small else QPalette.WindowText))
        follow((self, name[1]), lambda: item.setText(('  ' if small else '') + T(*name)))
        if self.list.count() and not small:
            item.setSizeHint(QSize(0, 40))
            item.setTextAlignment(Qt.AlignLeft | Qt.AlignBottom)
        self.list.addItem(item)

    def add_tool(self, a):
        item = QListWidgetItem()
        item.setData(Qt.UserRole, self.stack.count())
        follow((self, a.id), lambda: (
            item.setText('   ' + a.name + ('' if a.available else T('\n   준비 중', '\n   not ready'))), item.setToolTip(a.summary)))
        self.list.addItem(item)
        if a.id == 'busco':
            from .busco.page import BuscoPage
            page = self.busco = BuscoPage(a)
            page.state_changed.connect(self.update_title)
        elif not a.available:
            page = PlannedPage(a)
        else:
            page = AssemblerPage(a)
            page.state_changed.connect(self.update_title)
            page.hand_over.connect(self.open_with)
            self.pages.append(page)
        self.stack.addWidget(page)

    def select(self, assembler):
        index = next(i for i in range(self.stack.count()) if self.stack.widget(i).a is assembler)
        self.list.setCurrentItem(next(i for i in map(self.list.item, range(self.list.count())) if i.data(Qt.UserRole) == index))

    def change_language(self):
        code = self.language.currentData()
        use_language(code)
        remember_language(code)

    def open_with(self, assembler, files, values, outdir):
        page = self.busco if assembler.id == 'busco' else next(p for p in self.pages if p.a is assembler)
        if page is not self.busco and page.runner.running():  # BUSCO has a queue
            QMessageBox.warning(self, APP, T(f'{assembler.name} 작업이 실행 중입니다. 끝난 뒤에 다시 눌러 주세요.',
                                                f'{assembler.name} is running. Try again when it has ended.'))
            return
        page.receive(files, values, outdir)
        self.select(assembler)

    def busy(self):
        return [p for p in (*self.pages, self.busco) if p and p.runner.running()]

    def update_title(self):
        keep_awake(bool(self.busy()))
        say(self, 'setWindowTitle', *((f'{APP} (실행 중)', f'{APP} (running)') if self.busy() else (APP,)))

    def closeEvent(self, e):
        busy = self.busy()
        if busy:
            if QMessageBox.question(self, APP, T('작업이 실행 중입니다. 창을 닫으면 중지됩니다. 닫을까요?\n'
                                                 '끝난 단계는 남아 있어 나중에 이어서 실행할 수 있습니다.',
                                                 'A run is in progress. Closing the window stops it. Close?\n'
                                                 'Finished steps are kept, and you can resume it later.')) != QMessageBox.Yes:
                e.ignore()
                return
        elif self.busco and self.busco.data.busy() and QMessageBox.question(self, APP, T(
                '데이터셋을 받는 중입니다. 창을 닫으면 취소됩니다. 닫을까요?',
                'A dataset is being downloaded. Closing the window cancels it. Close?')) != QMessageBox.Yes:
            e.ignore()
            return
        if self.busco:
            self.busco.leave()
        for p in busy:
            if p is not self.busco:
                p.runner.stop()
        e.accept()


def main():
    app = QApplication(sys.argv)
    app.setApplicationName(APP)
    use_language(first_language())
    icon = os.path.join(ROOT, 'app', 'icon.ico')
    if os.path.exists(icon):
        app.setWindowIcon(QIcon(icon))
    w = Window()
    w.show()
    if len(sys.argv) == 3 and sys.argv[1] == '--open':  # reopen a run folder
        state = AssemblerPage.read_state(sys.argv[2])
        page = next((p for p in w.pages if state and p.a.id == state.get('assembler')), w.pages[0])
        w.select(page.a)
        page.out_edit.setText(norm(sys.argv[2]))
        if state:
            page.load(state)
    code = app.exec()
    if w.busco and w.busco.data.loader:  # still waiting for a server that does not answer
        os._exit(code)
    return code
