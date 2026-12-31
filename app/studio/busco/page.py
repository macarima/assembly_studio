"""BUSCO's page in the window: new jobs, the queue with its results, and the datasets."""
import datetime
import os
import re
import shutil
import time

from PySide6.QtCore import QRectF, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QBrush, QColor, QDesktopServices, QFontDatabase, QPainter, QPalette
from PySide6.QtWidgets import (
    QAbstractItemView, QApplication, QComboBox, QFileDialog, QFormLayout, QFrame, QHBoxLayout, QHeaderView, QLabel,
    QLineEdit, QMessageBox, QPlainTextEdit, QProgressBar, QScrollArea, QSpinBox, QSplitter, QStyle, QStyledItemDelegate,
    QTableWidget, QTableWidgetItem, QTabWidget, QToolButton, QVBoxLayout, QWidget)

from ..lang import T, follow, language, say
from ..runner import Runner
from ..window import (
    APP, MAC, FileList, button, dim, elapsed, file_filter, group, human, machine, norm, out_of_memory, resources)
from . import datasets, report, store
from .jobs import (
    AUGUSTUS, AUTO, DONE, FAILED, MODES, PLACEMENT, RUNNING, SEQ_EXT, STATES, STOPPED, TBLASTN, WAITING, InputError, Job,
    augustus_species, clean_name, load_result, sniff, stem, unique_name)

TOOLS = {'bbtools': ('조립 통계', 'Assembly statistics'), 'prodigal': ('유전자 예측 (Prodigal)', 'Gene prediction (Prodigal)'),
         'miniprot_index': ('게놈 색인 (miniprot)', 'Genome index (miniprot)'),
         'miniprot_align': ('단백질 정렬 (miniprot)', 'Protein alignment (miniprot)'),
         'metaeuk': ('유전자 예측 (MetaEuk)', 'Gene prediction (MetaEuk)'), 'hmmsearch': ('BUSCO 확인 (HMMER)', 'BUSCO check (HMMER)'),
         'sepp': ('가까운 분류 찾기 (SEPP)', 'Placement in the tree of life (SEPP)'),
         'makeblastdb': ('검색 색인 (BLAST)', 'Search index (BLAST)'), 'tblastn': ('후보 위치 찾기 (BLAST)', 'Candidate regions (BLAST)'),
         'augustus': ('유전자 예측 (Augustus)', 'Gene prediction (Augustus)'),
         'gff2gbSmallDNA.pl': ('학습 자료 준비 (Augustus)', 'Training data (Augustus)'),
         'new_species.pl': ('학습 준비 (Augustus)', 'Training setup (Augustus)'), 'etraining': ('학습 (Augustus)', 'Training (Augustus)')}
COUNT = re.compile(r'\[([\w.]+)\]\s+(\d+) of (\d+) task')
STARTED = re.compile(r'Running \d+ job\(s\) on ([\w.]+?),? ')
STATE_COLOR = {DONE: '#0a7a1c', FAILED: '#c22f30', STOPPED: '#9a6200', RUNNING: '#1b64be'}
STATE_COLOR_DARK = {DONE: '#5fd37a', FAILED: '#ff8a8a', STOPPED: '#f0b95a', RUNNING: '#8dbdff'}


def state_color(state):
    dark = QApplication.palette().color(QPalette.Base).lightness() < 128
    return QColor((STATE_COLOR_DARK if dark else STATE_COLOR)[state])


def hint(ko='', en=''):
    label = QLabel(wordWrap=True)
    dim(label)
    say(label, 'setText', ko, en)
    return label


def add_row(form, ko, en, field):
    label = QLabel()
    say(label, 'setText', ko, en)
    form.addRow(label, field)


def cell(text, data=None, tip='', align=None):
    it = QTableWidgetItem(text)
    it.setFlags(Qt.ItemIsSelectable | Qt.ItemIsEnabled)
    if data is not None:
        it.setData(Qt.UserRole, data)
    if tip:
        it.setToolTip(tip)
    if align:
        it.setTextAlignment(align)
    return it


class RowDelegate(QStyledItemDelegate):
    """colored states would be hard to read on the selection color"""
    def initStyleOption(self, option, index):
        super().initStyleOption(option, index)
        if option.state & QStyle.State_Selected:
            option.palette.setColor(QPalette.Text, option.palette.color(QPalette.HighlightedText))


def table(headers, widths, stretch):
    """headers: (Korean, English) of each column"""
    t = QTableWidget(0, len(headers))
    follow((t, 'headers'), lambda: t.setHorizontalHeaderLabels([T(*h) for h in headers]))
    t.verticalHeader().hide()
    t.setSelectionBehavior(QAbstractItemView.SelectRows)
    t.setSelectionMode(QAbstractItemView.ExtendedSelection)
    t.setShowGrid(False)
    t.setAlternatingRowColors(True)
    t.setWordWrap(False)
    t.setItemDelegate(RowDelegate(t))
    h = t.horizontalHeader()
    h.setHighlightSections(False)
    h.setSectionResizeMode(QHeaderView.Interactive)
    h.setSectionResizeMode(stretch, QHeaderView.Stretch)
    for i, w in enumerate(widths):
        t.setColumnWidth(i, w)
    return t


class ResultBar(QWidget):
    """the S/D/F/M bar of the HTML report, with the numbers written below it"""

    def __init__(self):
        super().__init__()
        self.setFixedHeight(22)
        self.parts = []

    def set_result(self, res):
        c, n = report.counts(res)
        self.parts = [(c[k], color) for k, _, _, color in report.PARTS if c[k]]
        self.setToolTip('  '.join(f'{T(*label)} {c[k]:,}/{n:,}' for k, label, _, _ in report.PARTS))
        self.update()

    def paintEvent(self, _):
        total = sum(n for n, _ in self.parts)
        if not total:
            return
        p = QPainter(self)
        x, w = 0.0, self.width() - 2 * (len(self.parts) - 1)
        for n, color in self.parts:
            p.fillRect(QRectF(x, 0, w * n / total, self.height()), QColor(color))
            x += w * n / total + 2


class DatasetPage(QWidget):
    changed = Signal()

    def __init__(self, settings):
        super().__init__()
        self.s = settings
        self.rows, self.local, self.worker, self.loader = [], {}, None, None
        lay = QVBoxLayout(self)
        lay.addWidget(hint('BUSCO 분석에는 생물 분류에 맞는 ODB 데이터셋이 필요합니다. 한 번 받아 두면 인터넷 없이도 쓸 수 있습니다. '
                           '분석할 생물에 가장 가까운(좁은) 분류를 고르는 것이 좋습니다.',
                           'BUSCO needs an ODB dataset that fits the organism. Once downloaded, it works without the internet. '
                           'The closest (narrowest) lineage of your organism is the best choice.'))
        row = QHBoxLayout()
        self.search = QLineEdit(clearButtonEnabled=True)
        say(self.search, 'setPlaceholderText', '이름 검색 (예: fungi, 곤충)', 'Search by name (such as fungi)')
        self.domain, self.version = QComboBox(), QComboBox()
        for v in ('', *datasets.DOMAINS):
            self.domain.addItem('', v)
        self.version.addItem('', '')
        follow((self, 'choices'), self.write_choices)
        self.search.textChanged.connect(self.show_rows)
        self.domain.currentIndexChanged.connect(self.show_rows)
        self.version.currentIndexChanged.connect(self.show_rows)
        self.refresh_btn = button('목록 새로 고침', 'Refresh list', self.load)
        row.addWidget(self.search, 1)
        for w in (self.domain, self.version, self.refresh_btn):
            row.addWidget(w)
        lay.addLayout(row)
        self.table = table([('데이터셋', 'Dataset'), ('설명', ''), ('생물', 'Organisms'), ('날짜', 'Date'), ('상태', 'State')],
                           (230, 150, 90, 100, 190), 0)
        self.table.itemSelectionChanged.connect(self.update_buttons)
        self.table.itemDoubleClicked.connect(lambda _: self.download())
        lay.addWidget(self.table, 1)
        self.message = hint()
        lay.addWidget(self.message)
        self.bar = QProgressBar()
        self.bar.hide()
        lay.addWidget(self.bar)
        self.get_btn = button('선택한 데이터셋 받기', 'Download selected', self.download)
        self.cancel_btn = button('받기 취소', 'Cancel download', self.cancel)
        self.del_btn = button('선택한 데이터셋 삭제', 'Delete selected', self.delete)
        self.own_btn = button('직접 받은 데이터 위치 지정 (폴더)…', 'Use datasets in a folder…', self.add_own,
                              ('압축을 푼 데이터셋 폴더나, 데이터셋 또는 tar.gz 파일이 들어 있는 폴더를 지정합니다.',
                               'Choose an unpacked dataset, or a folder that holds datasets or their tar.gz files.'))
        self.import_btn = button('tar.gz 파일 지정…', 'Add tar.gz files…', self.import_files,
                                 ('직접 받은 데이터셋 압축 파일을 그대로 등록합니다.', 'Adds dataset archives that you downloaded yourself.'))
        row = QHBoxLayout()
        for b in (self.get_btn, self.cancel_btn, self.del_btn, self.own_btn, self.import_btn):
            row.addWidget(b)
        row.addStretch()
        lay.addLayout(row)
        row = QHBoxLayout()
        self.folder_label = QLabel()
        self.folder_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        row.addWidget(self.folder_label, 1)
        self.folder_btn = button('저장 폴더 바꾸기…', 'Change folder…', self.pick_folder)
        row.addWidget(self.folder_btn)
        lay.addLayout(row)
        self.own_box = QVBoxLayout()
        lay.addLayout(self.own_box)
        self.failed = {}
        self.find_local()
        follow((self, 'rows'), self.write_local)
        self.load(online=False)

    @property
    def root(self):
        return self.s['data']

    def busy(self):
        return self.worker is not None

    def write_choices(self):
        labels = [('모든 생물', 'All organisms'), *datasets.DOMAINS.values()]
        for i, text in enumerate(labels):
            self.domain.setItemText(i, T(*text))
        self.version.setItemText(0, T('모든 ODB 버전', 'All ODB versions'))

    def find_local(self):
        self.local = datasets.installed(self.root, self.s.setdefault('own', []))

    def reload_local(self):
        self.find_local()
        self.write_local()
        self.changed.emit()

    def write_local(self):
        self.folder_label.setText(T('받은 데이터셋 저장 폴더: ', 'Downloaded datasets are in: ') + self.root)
        while self.own_box.count():
            old = self.own_box.takeAt(0).widget()
            old.hide()
            old.deleteLater()
        for d in self.s['own']:
            n = sum(c.get('_own', False) and (c['_path'] + os.sep).startswith(d.rstrip(os.sep) + os.sep) for c in self.local.values())
            line = QWidget()
            row = QHBoxLayout(line)
            row.setContentsMargins(0, 0, 0, 0)
            if n:
                note = T(f'(데이터셋 {n}개 사용)', f'(datasets in use: {n})')
            elif datasets.scan(d)[0]:
                note = T('(저장 폴더에 같은 데이터셋이 있습니다)', '(the same datasets are in the download folder)')
            else:
                note = T('(폴더가 없거나 쓸 데이터셋이 없습니다)', '(folder missing, or no dataset in it)')
            text = QLabel(T('직접 지정한 폴더: ', 'Your folder: ') + d + '  ' + note)
            text.setTextInteractionFlags(Qt.TextSelectableByMouse)
            row.addWidget(text, 1)
            b = button('', '', lambda d=d: self.remove_own(d))
            b.setText(T('지정 해제', 'Remove'))
            b.setToolTip(T('목록에서만 뺍니다. 파일은 지우지 않습니다.', 'Only removes it from this list. No file is deleted.'))
            row.addWidget(b)
            self.own_box.addWidget(line)
        self.table.setColumnHidden(1, language() != 'ko')  # Korean names of the lineages
        self.show_rows()

    def tell(self, ko, en=None):
        say(self.message, 'setText', ko, en)

    def load(self, online=True):
        if self.loader:
            return
        self.refresh_btn.setEnabled(False)
        if online:
            self.tell('데이터셋 목록을 받는 중입니다…', 'Getting the list of datasets…')
        self.loader = datasets.ListLoader(self.root, online)
        self.loader.done.connect(self.loaded)
        self.loader.start()

    def loaded(self, rows, error):
        online = self.loader.online
        self.loader.wait()
        self.loader = None
        self.refresh_btn.setEnabled(True)
        self.rows = rows or []
        versions = sorted({datasets.odb(r['name']) for r in self.rows} | {datasets.odb(n) for n in self.local},
                          key=lambda v: float(v[3:] or 0), reverse=True)
        if [self.version.itemData(i) for i in range(1, self.version.count())] != versions:
            keep = self.version.currentData() or (versions[0] if versions and self.rows else '')
            self.version.blockSignals(True)
            while self.version.count() > 1:
                self.version.removeItem(1)
            for v in versions:
                self.version.addItem(v, v)
            self.version.setCurrentIndex(max(0, self.version.findData(keep)))
            self.version.blockSignals(False)
        if error:
            self.tell('BUSCO 서버에서 목록을 받지 못했습니다. 인터넷 연결이나 회사·학교 방화벽을 확인해 주세요. '
                      + ('전에 받은 목록을 보여 드립니다.' if self.rows else ''),
                      'Could not get the list from the BUSCO servers. Check the internet connection, or the firewall at work. '
                      + ('The list from last time is shown.' if self.rows else ''))
        elif online:
            self.tell(f'데이터셋 {len(self.rows)}개가 있습니다.', f'{len(self.rows)} datasets are available.')
        self.show_rows()

    def first_use(self):
        """the list is fetched when the tab is opened, not at every start of the program"""
        if not self.rows and not self.loader:
            self.load()

    def show_rows(self):
        text, dom, ver = self.search.text().strip().lower(), self.domain.currentData(), self.version.currentData()
        rows = {r['name']: (r['date'], datasets.domain(r['domain'])) for r in self.rows}
        for n, cfg in self.local.items():
            rows.setdefault(n, (cfg.get('creation_date', ''), datasets.domain(cfg['domain'])))
        keep = set(self.selected())
        self.table.blockSignals(True)
        self.table.setRowCount(0)
        for name in sorted(rows, key=lambda n: (n not in self.local, n)):
            date, domain = rows[name]
            ko = datasets.korean(name)
            if (text and text not in name.lower() and text not in ko) or (dom and dom != domain) or (ver and ver != datasets.odb(name)):
                continue
            state = tip = ''
            if name in self.local:
                have = self.local[name].get('creation_date', '')
                tip = self.local[name]['_path']
                state = (T('지정한 폴더 사용', 'In your folder') if self.local[name].get('_own') else T('받음', 'Downloaded') if have == date
                         else T(f'받음 (새 버전 {date} 있음)', f'Downloaded (new: {date})'))
            elif name in self.failed:
                state, tip = T('실패', 'Failed'), T(*self.failed[name])
            i = self.table.rowCount()
            self.table.insertRow(i)
            for c, it in enumerate((cell(name, name), cell(ko), cell(datasets.domain_label(domain)), cell(date), cell(state, tip=tip))):
                if c == 4 and state:
                    it.setForeground(QBrush(state_color(DONE if name in self.local else FAILED)))
                self.table.setItem(i, c, it)
        for i in range(self.table.rowCount()):
            if self.table.item(i, 0).data(Qt.UserRole) in keep:
                for c in range(5):
                    self.table.item(i, c).setSelected(True)
        self.table.blockSignals(False)
        self.update_buttons()

    def selected(self):
        return [self.table.item(i.row(), 0).data(Qt.UserRole) for i in self.table.selectionModel().selectedRows()]

    def update_buttons(self):
        sel, busy = self.selected(), self.busy()
        known = {r['name'] for r in self.rows}
        self.get_btn.setEnabled(not busy and any(n in known for n in sel))
        self.del_btn.setEnabled(not busy and any(self.can_delete(n) for n in sel))
        self.cancel_btn.setVisible(busy)
        for b in (self.import_btn, self.own_btn, self.folder_btn):
            b.setEnabled(not busy)

    def download(self, names=None):
        names = names or self.selected()
        dates = {n: c.get('creation_date') for n, c in self.local.items()}
        rows = [r for r in self.rows if r['name'] in names and dates.get(r['name']) != r['date']]
        if not rows:
            if names and all(n in self.local for n in names):
                self.tell('고른 데이터셋은 이미 최신 버전으로 받아 두었습니다.', 'The newest version of the selected datasets is already here.')
            return
        self.start(rows, [])

    def import_files(self):
        paths, _ = QFileDialog.getOpenFileNames(self, T('BUSCO 데이터셋 파일 선택', 'Choose BUSCO dataset files'), '',
                                                T('BUSCO 데이터셋', 'BUSCO datasets') + ' (*.tar.gz *.tgz *.tar)')
        if paths:
            self.start([], [norm(p) for p in paths])

    def can_delete(self, name):
        return name in self.local and not self.local[name].get('_own')  # never the user's own files

    def add_own(self):
        d = QFileDialog.getExistingDirectory(self, T('데이터셋이 있는 폴더 선택 (예: bacteria_odb12.2 또는 busco_downloads)',
                                                     'Choose the folder of the datasets (such as bacteria_odb12.2 or busco_downloads)'))
        if d:
            self.use_own(norm(d))

    def use_own(self, d):
        if '%' in d or '|' in d:
            QMessageBox.warning(self, APP, T('경로에 % 나 | 문자가 없는 폴더를 골라 주세요.', 'Choose a folder without % or | in its path.'))
            return
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            found, archives = datasets.scan(d)
        finally:
            QApplication.restoreOverrideCursor()
        renamed = [p for p, _ in found if not datasets.NAME.match(os.path.basename(p))]
        ready = {os.path.basename(p) for p, _ in found} | set(self.local)
        archives = [a for a in archives if datasets.ARCHIVE_NAME.match(os.path.basename(a)).group(1) not in ready]
        if not found and not archives:
            QMessageBox.warning(self, APP, T(
                '이 폴더에 새로 쓸 BUSCO 데이터셋이 없습니다. dataset.cfg 파일이 있는 데이터셋 폴더(예: bacteria_odb12.2)나 '
                '그 폴더 또는 tar.gz 파일이 들어 있는 폴더를 골라 주세요.',
                'This folder has no BUSCO dataset that is not yet in the list. Choose the folder of a dataset (such as bacteria_odb12.2, '
                'with a file dataset.cfg), or a folder that holds such folders or tar.gz files.'))
            return
        if len(found) > len(renamed) and d not in self.s['own'] and os.path.normcase(d) != os.path.normcase(self.root):
            self.s['own'].append(d)
            store.save('settings', self.s)
        self.reload_local()
        n = len(found) - len(renamed)
        self.tell(f'데이터셋 {n}개를 지정한 폴더에서 바로 씁니다.', f'Datasets used directly from your folder: {n}')
        if archives or renamed:
            self.start([], renamed + archives)

    def remove_own(self, d):
        self.s['own'].remove(d)
        store.save('settings', self.s)
        self.reload_local()

    def start(self, rows, archives):
        if self.busy():
            return
        self.total, self.count, self.errors = len(rows) + len(archives), 0, []
        self.worker = datasets.Downloader(self.root, rows, archives)
        self.worker.progress.connect(self.on_progress)
        self.worker.one_done.connect(self.on_done)
        self.worker.finished.connect(self.on_finished)
        self.bar.setRange(0, 0)
        self.bar.show()
        self.worker.start()
        self.update_buttons()

    def on_progress(self, name, phase, done, total):
        count = f'({self.count + 1}/{self.total}) ' if self.total > 1 else ''
        size = f' · {human(done)}' + (f' / {human(total)}' if total else '') if done else ''
        self.tell(f'{count}{name} {phase[0]}{size}', f'{count}{name}: {phase[1]}{size}')
        self.bar.setRange(0, 1000 if total else 0)
        if total:
            self.bar.setValue(int(1000 * done / total))

    def on_done(self, name, error):
        self.count += 1
        self.failed.pop(name, None)
        if error and tuple(error) != datasets.CANCELLED:
            self.failed[name] = tuple(error)
            self.errors.append((name, *error))
        self.reload_local()

    def on_finished(self):
        cancelled = self.worker.cancel.is_set()
        self.worker = None
        self.bar.hide()
        if cancelled:
            self.tell('취소했습니다.', 'Cancelled.')
        elif self.errors:
            self.tell('받지 못한 데이터셋이 있습니다. ' + ' / '.join(f'{n}: {ko}' for n, ko, _ in self.errors[:3]),
                      'Some datasets are missing. ' + ' / '.join(f'{n}: {en}' for n, _, en in self.errors[:3]))
        else:
            self.tell('끝났습니다.', 'Finished.')
        self.update_buttons()

    def cancel(self):
        if self.worker:
            self.worker.cancel.set()
            self.tell('취소하는 중입니다…', 'Cancelling…')

    def delete(self):
        names = [n for n in self.selected() if self.can_delete(n)]
        if not names or QMessageBox.question(self, APP, T('다음 데이터셋을 지울까요?\n', 'Delete these datasets?\n') + '\n'.join(names[:10])
                                             + ('\n…' if len(names) > 10 else '')) != QMessageBox.Yes:
            return
        for n in names:
            try:
                shutil.rmtree(os.path.join(self.root, 'lineages', n))
            except OSError as e:
                QMessageBox.warning(self, APP, T(f'{n} 데이터셋을 지우지 못했습니다.\n{e}', f'Could not delete {n}.\n{e}'))
        self.reload_local()

    def pick_folder(self):
        d = QFileDialog.getExistingDirectory(self, T('데이터셋 저장 폴더 선택', 'Choose the folder for downloaded datasets'), self.root)
        if not d:
            return
        d = norm(d)
        if '%' in d:
            QMessageBox.warning(self, APP, T('경로에 % 문자가 없는 폴더를 골라 주세요.', 'Choose a folder without % in its path.'))
            return
        if os.path.basename(d) == 'lineages' and datasets.installed(os.path.dirname(d)):
            d = os.path.dirname(d)  # the folder inside an existing busco_downloads
        self.s['data'] = d
        store.save('settings', self.s)
        self.rows = []
        self.reload_local()
        self.load()


class JobPage(QWidget):
    need_datasets = Signal()
    state_changed = Signal()

    def __init__(self, settings, data):
        super().__init__()
        self.s, self.data = settings, data
        self.jobs = []
        for d in store.load('jobs', []):
            try:
                self.jobs.append(Job.from_dict(d))
            except (TypeError, AttributeError):
                pass
        self.current, self.queue_on, self.logs, self.over_limit = None, False, {}, False
        self.runner = Runner()
        self.runner.line.connect(self.on_line)
        self.runner.finished.connect(self.on_finished)
        self.timer = QTimer(self, interval=1000)
        self.timer.timeout.connect(self.tick)
        lay = QVBoxLayout(self)
        split = QSplitter(Qt.Horizontal)
        split.setChildrenCollapsible(False)
        split.addWidget(self.build_form())
        split.addWidget(self.build_queue())
        split.setStretchFactor(0, 0)
        split.setStretchFactor(1, 1)
        split.setSizes([460, 560] if MAC else [410, 600])
        lay.addWidget(split)
        data.changed.connect(self.fill_lineages)
        follow((self, 'form'), self.fill_lineages)
        follow((self, 'jobs'), self.show_jobs)

    # ---- new job
    def build_form(self):
        self.form = QWidget()
        lay = QVBoxLayout(self.form)
        lay.setContentsMargins(0, 0, 8, 0)
        box = group('새 작업', 'New job')
        b = QVBoxLayout(box)
        label = QLabel()
        say(label, 'setText', '입력 서열 (FASTA, .gz 가능)', 'Input sequences (FASTA, .gz allowed)')
        b.addWidget(label)
        self.files = FileList(SEQ_EXT)
        self.files.setMaximumHeight(100)
        say(self.files, 'setToolTip', '파일을 여기로 끌어다 놓아도 됩니다. 파일마다 작업이 하나씩 만들어집니다.',
            'You can also drop files here. Each file becomes a job.')
        self.files.changed.connect(self.on_files)
        b.addWidget(self.files)
        row = QHBoxLayout()
        row.addWidget(button('파일 추가…', 'Add files…', self.pick_files))
        row.addWidget(button('선택 항목 빼기', 'Remove selected', self.files.remove_selected))
        row.addStretch()
        b.addLayout(row)
        f = QFormLayout(fieldGrowthPolicy=QFormLayout.AllNonFixedFieldsGrow)
        self.mode = QComboBox()
        for k in MODES:
            self.mode.addItem('', k)
        follow((self, 'modes'), lambda: [self.mode.setItemText(i, T(*v)) for i, v in enumerate(MODES.values())])
        self.mode.currentIndexChanged.connect(self.on_choice)
        add_row(f, '서열 종류', 'Sequence type', self.mode)
        self.lineage = QComboBox(sizeAdjustPolicy=QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.lineage.setMaxVisibleItems(20)
        self.lineage.currentIndexChanged.connect(self.on_choice)
        row = QHBoxLayout()
        row.addWidget(self.lineage, 1)
        row.addWidget(button('받기 · 지정…', 'Get…', self.need_datasets.emit,
                             ('ODB 데이터셋 탭에서 데이터셋을 받거나, 직접 받은 데이터의 위치를 지정합니다.',
                              'Opens the tab where you download datasets or point to those that you have.')))
        add_row(f, '데이터셋', 'Dataset', row)
        self.lineage_hint = hint()
        f.addRow('', self.lineage_hint)
        self.out = QLineEdit(self.s.get('out', ''))
        say(self.out, 'setPlaceholderText', '결과를 저장할 폴더', 'Folder for the results')
        row = QHBoxLayout()
        row.addWidget(self.out, 1)
        row.addWidget(button('찾기…', 'Browse…', self.pick_out))
        add_row(f, '저장 폴더', 'Output folder', row)
        self.name = QLineEdit()
        say(self.name, 'setPlaceholderText', '비워 두면 파일 이름을 씁니다', 'Empty: the name of the file')
        add_row(f, '작업 이름', 'Job name', self.name)
        b.addLayout(f)

        self.adv_btn = QToolButton(checkable=True, autoRaise=True, arrowType=Qt.RightArrow)
        say(self.adv_btn, 'setText', '고급 설정', 'Advanced settings')
        self.adv_btn.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        if MAC:
            self.adv_btn.setStyleSheet('QToolButton { border: none; }')
        self.adv = QWidget()
        g = self.adv_form = QFormLayout(self.adv, fieldGrowthPolicy=QFormLayout.AllNonFixedFieldsGrow)
        self.predictor = QComboBox(sizeAdjustPolicy=QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.predictor.currentIndexChanged.connect(self.on_predictor)
        add_row(g, '유전자 예측', 'Gene prediction', self.predictor)
        self.species = QComboBox(sizeAdjustPolicy=QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.species.addItem('', '')
        for name in augustus_species() if AUGUSTUS else ():
            self.species.addItem(name, name)
        add_row(g, '시작 종', 'Starting species', self.species)
        say(self.species, 'setToolTip', 'Augustus가 처음 쓰는 매개변수입니다. 찾은 BUSCO 유전자로 다시 학습해서 한 번 더 예측합니다.',
            'The parameters that Augustus starts with. It then learns from the BUSCO genes that it found and predicts again.')
        self.predictor_hint = hint('Augustus는 miniprot보다 훨씬 오래 걸립니다. 예전 BUSCO 결과와 비교할 때 고르세요.',
                                   'Augustus takes much longer than miniprot. Choose it to compare with results of older BUSCO versions.')
        g.addRow('', self.predictor_hint)
        cpus = machine()[0]
        self.cpu = QSpinBox(minimum=1, maximum=cpus, value=max(1, min(cpus, self.s.get('cpu') or resources()[0])))
        add_row(g, '스레드 수', 'Threads', self.cpu)
        self.gap = QSpinBox(minimum=1, maximum=100000, value=10)
        say(self.gap, 'setToolTip', 'N이 이 개수 이상 이어지면 컨티그를 나눠 통계를 냅니다. 조립 통계에만 영향을 줍니다.',
            'A run of at least this many N ends a contig. This only affects the assembly statistics.')
        add_row(g, '컨티그를 나눌 N 개수', 'N that split contigs', self.gap)
        self.adv.hide()

        def toggle(on):
            self.adv.setVisible(on)
            self.adv_btn.setArrowType(Qt.DownArrow if on else Qt.RightArrow)
        self.adv_btn.toggled.connect(toggle)
        b.addWidget(self.adv_btn)
        b.addWidget(self.adv)
        self.add_btn = button('작업 목록에 추가', 'Add to the job list', self.add_jobs)
        self.add_btn.setMinimumHeight(34)
        b.addWidget(self.add_btn)
        lay.addWidget(box)
        lay.addStretch()
        area = QScrollArea(widgetResizable=True, frameShape=QFrame.NoFrame)
        area.setWidget(self.form)
        area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        area.setMinimumWidth(390)
        return area

    def fill_lineages(self):
        keep = self.lineage.currentData() or self.s.get('lineage')
        self.lineage.blockSignals(True)
        self.lineage.clear()
        for n in sorted(self.data.local, key=lambda n: (-float(datasets.odb(n)[3:] or 0), n)):
            ko = T(datasets.korean(n), '')
            self.lineage.addItem(f'{n}  ({ko})' if ko else n, n)
        for k, (label, _, _) in AUTO.items():
            self.lineage.addItem(T(*label), k)
        self.lineage.setCurrentIndex(max(0, self.lineage.findData(keep)))
        self.lineage.blockSignals(False)
        self.on_choice()

    def domain(self):
        return self.data.local.get(self.lineage.currentData(), {}).get('domain', '')

    def on_choice(self):
        lin, mode, dom = self.lineage.currentData(), self.mode.currentData(), self.domain()
        text = ''
        if lin in AUTO and PLACEMENT:
            text = T('가장 가까운 분류를 찾아 그 데이터셋으로 분석합니다. 필요한 데이터셋은 실행 중에 BUSCO 서버에서 받으므로 인터넷 연결이 필요합니다.',
                     'Finds the closest lineage and uses its dataset. Datasets are downloaded from the BUSCO server during the run, '
                     'so the internet is needed.')
        elif not self.data.local:
            text = T('아직 받은 데이터셋이 없습니다. 받기 버튼을 눌러 받거나, 직접 받은 데이터의 위치를 지정해 주세요.',
                     'There is no dataset yet. Use the Get button to download one or to point to those that you have.')
        elif lin in AUTO:
            missing = [n for n in (f'{x}_odb12.2' for x in AUTO[lin][2]) if n not in self.data.local]
            if missing:
                text = T('먼저 받아야 하는 데이터셋: ', 'Datasets to download first: ') + ', '.join(missing)
            else:
                text = T('위 분류 중 점수가 가장 높은 것을 고릅니다. 더 좁은 분류까지 찾는 기능은 Windows 버전에 없으니, 결과를 본 뒤 '
                         '가까운 데이터셋으로 한 번 더 분석하는 것이 좋습니다.',
                         'Takes the best of these groups. The version for Windows cannot go on to narrower lineages, so run it once more '
                         'with a closer dataset when you know the result.')
        elif mode == 'transcriptome' and dom == 'prokaryota' and not TBLASTN:
            text = T('원핵생물 전사체 분석은 macOS 14 이상이 필요합니다.', 'Transcriptomes of prokaryotes need macOS 14 or later.')
        self.lineage_hint.setText(text)
        self.lineage_hint.setVisible(bool(text))
        usual = T(' (기본)', ' (default)')
        if mode == 'genome':
            if lin in AUTO:
                options = [(T('자동 (진핵 miniprot, 원핵 Prodigal)', 'Automatic (miniprot or Prodigal)'), 'default')]
            elif dom == 'eukaryota':
                options = [(T('miniprot (기본, 빠름)', 'miniprot (default, fast)'), 'default'), ('MetaEuk', 'metaeuk')]
                if AUGUSTUS:
                    options.append(('Augustus', 'augustus'))
            else:
                options = [('Prodigal' + usual, 'default')]
                if self.has_reference(lin):
                    options.append(('miniprot', 'miniprot'))
        elif mode == 'transcriptome':
            options = [('tblastn' if dom == 'prokaryota' else 'MetaEuk', 'default')]
        else:
            options = [(T('필요 없음', 'Not needed'), 'default')]
        keep = self.predictor.currentData()
        self.predictor.blockSignals(True)
        self.predictor.clear()
        for label, v in options:
            self.predictor.addItem(label, v)
        self.predictor.setCurrentIndex(max(0, self.predictor.findData(keep)))
        self.predictor.blockSignals(False)
        self.predictor.setEnabled(len(options) > 1)
        species = self.data.local.get(lin, {}).get('species', '')
        self.species.setItemText(0, T('데이터셋이 정한 종', 'As set in the dataset') + (f' ({species})' if species else ''))
        self.on_predictor()

    def on_predictor(self):
        on = self.predictor.currentData() == 'augustus'
        self.adv_form.setRowVisible(self.species, on)
        self.adv_form.setRowVisible(self.predictor_hint, on)

    def has_reference(self, lineage):
        d = self.data.local.get(lineage, {}).get('_path') or ''
        return any(os.path.exists(os.path.join(d, f)) for f in ('refseq_db.faa.gz', 'refseq_db.faa'))

    def on_files(self):
        files = self.files.files()
        self.name.setEnabled(len(files) < 2)
        if files:
            kind = sniff(files[-1])
            if kind == 'protein' and self.mode.currentData() != 'proteins':
                self.mode.setCurrentIndex(self.mode.findData('proteins'))
            elif kind == 'dna' and self.mode.currentData() == 'proteins':
                self.mode.setCurrentIndex(self.mode.findData('genome'))
            if not self.out.text().strip():
                self.out.setText(os.path.join(os.path.dirname(files[0]), 'BUSCO'))

    def receive(self, files, values, outdir):
        """the result of an assembly or polishing run in `outdir`; it only fills in the form"""
        self.files.clear()
        self.mode.setCurrentIndex(self.mode.findData('genome'))
        self.out.setText(os.path.join(outdir, 'busco'))
        self.files.add(files)
        self.name.setText(values.get('name', ''))

    def pick_files(self):
        paths, _ = QFileDialog.getOpenFileNames(self, T('서열 파일 선택', 'Choose sequence files'), '', file_filter(SEQ_EXT))
        self.files.add(paths)

    def pick_out(self):
        d = QFileDialog.getExistingDirectory(self, T('저장 폴더 선택', 'Choose the output folder'), self.out.text())
        if d:
            self.out.setText(norm(d))

    def warn(self, text):
        QMessageBox.warning(self, APP, text)

    def add_jobs(self):
        files, out = self.files.files(), self.out.text().strip().strip('"')
        lin, mode = self.lineage.currentData(), self.mode.currentData()
        if not files:
            return self.warn(T('입력 서열 파일을 추가해 주세요.', 'Add an input sequence file.'))
        if not out or not os.path.isabs(out):
            return self.warn(T('저장 폴더를 골라 주세요.', 'Choose the output folder.'))
        if not lin or (lin not in AUTO and lin not in self.data.local):
            return self.warn(T('데이터셋을 골라 주세요. 받은 데이터셋이 없으면 ODB 데이터셋 탭에서 먼저 받아야 합니다.',
                               'Choose a dataset. If you have none, first download one in the ODB datasets tab.'))
        out = norm(out)
        if mode == 'transcriptome' and (lin in AUTO or self.domain() == 'prokaryota' and not TBLASTN):
            return self.warn(T('전사체 분석은 데이터셋을 직접 골라야 합니다.', 'For a transcriptome, choose a dataset yourself.') if lin in AUTO
                             else self.lineage_hint.text())
        for p in files:
            if not os.path.isfile(p):
                return self.warn(T('파일을 찾을 수 없습니다:\n', 'Files not found:\n') + p)
            kind = sniff(p)
            if not kind:
                return self.warn(T('FASTA 형식의 파일이 아닙니다:\n', 'This is not a FASTA file:\n') + p)
            if (kind == 'protein') != (mode == 'proteins'):
                name = os.path.basename(p)
                return self.warn(T(
                    f'{name} 파일은 {"단백질" if kind == "protein" else "DNA"} 서열로 보입니다. 서열 종류를 바꿔 주세요.',
                    f'{name} seems to hold {"protein" if kind == "protein" else "DNA"} sequences. Please change the sequence type.'))
        new = []
        for p in files:
            base = clean_name(self.name.text().strip() if len(files) == 1 and self.name.text().strip() else stem(p))
            taken = [j.name for j in self.jobs + new if os.path.normcase(j.out_path) == os.path.normcase(out)]
            predictor = self.predictor.currentData()
            job = Job(unique_name(base, out, taken), p, mode, lin, out, predictor,
                      self.species.currentData() if predictor == 'augustus' else '', self.cpu.value(), self.gap.value(), self.data.root,
                      {n: c['_path'] for n, c in self.data.local.items() if c.get('_own')})
            try:
                job.check()
            except InputError as e:
                return self.warn(str(e))
            new.append(job)
        self.jobs += new
        self.s.update(out=out, lineage=lin, cpu=self.cpu.value())
        store.save('settings', self.s)
        self.files.clear()
        self.name.clear()
        self.name.setEnabled(True)
        self.save()
        self.show_jobs(select=new[0])

    # ---- queue
    def build_queue(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(8, 0, 0, 0)
        top = QHBoxLayout()
        self.start_btn = button('시작', 'Start', self.start_queue,
                                ('대기 중인 작업을 위에서부터 차례로 실행합니다.', 'Runs the waiting jobs from top to bottom.'))
        self.stop_btn = button('중지', 'Stop', self.stop_queue)
        self.report_btn = button('HTML 리포트 저장…', 'Save HTML report…', self.save_report,
                                 ('고른 작업(없으면 완료된 모든 작업)을 HTML 파일 하나로 저장합니다.',
                                  'Saves the selected jobs, or all that are done, as one HTML file.'))
        for b in (self.start_btn, self.stop_btn, self.report_btn):
            b.setMinimumSize(90, 34)
            top.addWidget(b)
        top.addStretch()
        lay.addLayout(top)
        self.status = QLabel('', wordWrap=True)
        lay.addWidget(self.status)
        split = QSplitter(Qt.Vertical)
        split.setChildrenCollapsible(False)
        upper = QWidget()
        u = QVBoxLayout(upper)
        u.setContentsMargins(0, 0, 0, 0)
        self.table = table([('작업', 'Job'), ('데이터셋', 'Dataset'), ('종류', 'Type'), ('상태', 'State'), ('완전(C)', 'Complete'),
                            ('걸린 시간', 'Time')], (130, 150, 90, 70, 75, 70), 0)
        self.table.itemSelectionChanged.connect(self.show_detail)
        u.addWidget(self.table, 1)
        row = QHBoxLayout()
        self.up_btn = button('위로', 'Up', lambda: self.move_job(-1))
        self.down_btn = button('아래로', 'Down', lambda: self.move_job(1))
        self.again_btn = button('다시 대기', 'Queue again', self.requeue,
                                ('끝났거나 멈춘 작업을 다시 실행할 수 있게 대기 상태로 돌립니다.', 'Sets ended or stopped jobs to waiting, so that they run again.'))
        self.remove_btn = button('목록에서 빼기', 'Remove from list', self.remove,
                                 ('결과 폴더는 지우지 않습니다.', 'The folder of the results is kept.'))
        for b in (self.up_btn, self.down_btn, self.again_btn, self.remove_btn):
            row.addWidget(b)
        row.addStretch()
        u.addLayout(row)
        split.addWidget(upper)
        self.tabs = QTabWidget()
        page = QWidget()
        d = QVBoxLayout(page)
        self.title = QLabel(textInteractionFlags=Qt.TextSelectableByMouse, wordWrap=True)
        self.bar = ResultBar()
        self.detail = QLabel(textFormat=Qt.RichText, textInteractionFlags=Qt.TextSelectableByMouse, wordWrap=True)
        self.step = QLabel()
        self.progress = QProgressBar()
        row = QHBoxLayout()
        self.open_report = button('리포트 보기', 'Open report', lambda: self.open_path('report.html'))
        self.open_folder = button('결과 폴더 열기', 'Open result folder', lambda: self.open_path(''))
        row.addWidget(self.open_report)
        row.addWidget(self.open_folder)
        row.addStretch()
        for x in (self.title, self.step, self.progress, self.bar, self.detail):
            d.addWidget(x)
        d.addLayout(row)
        d.addStretch()
        area = QScrollArea(widgetResizable=True, frameShape=QFrame.NoFrame)
        area.setWidget(page)
        self.tabs.addTab(area, '')
        self.log = QPlainTextEdit(readOnly=True, maximumBlockCount=20000, lineWrapMode=QPlainTextEdit.NoWrap)
        self.log.setFont(QFontDatabase.systemFont(QFontDatabase.FixedFont))
        self.tabs.addTab(self.log, '')
        follow(self.tabs, lambda: [self.tabs.setTabText(i, t) for i, t in enumerate((T('결과', 'Result'), T('로그', 'Log')))])
        split.addWidget(self.tabs)
        split.setSizes([300, 300])
        lay.addWidget(split, 1)
        return w

    def save(self):
        try:
            store.save('jobs', [j.to_dict() for j in self.jobs])
        except OSError:
            pass  # the run goes on; only the list is not remembered

    def selected(self):
        return [self.jobs[r] for r in sorted(i.row() for i in self.table.selectionModel().selectedRows()) if r < len(self.jobs)]

    def show_jobs(self, select=None):
        keep = [select] if select else self.selected()
        self.table.blockSignals(True)
        self.table.setRowCount(len(self.jobs))
        for i, j in enumerate(self.jobs):
            c = re.match(r'C:([\d.]+%)', j.summary)
            right = Qt.AlignRight | Qt.AlignVCenter
            for col, it in enumerate((
                    cell(j.name, tip=j.input), cell(j.lineage_label()), cell(T(*MODES[j.mode]).split()[0]), cell(T(*STATES[j.state])),
                    cell(c.group(1) if c else '', align=right), cell(elapsed(j.seconds) if j.seconds else '', align=right))):
                if col == 3 and j.state in STATE_COLOR:
                    it.setForeground(QBrush(state_color(j.state)))
                self.table.setItem(i, col, it)
        self.table.clearSelection()
        for i, j in enumerate(self.jobs):
            if any(j is k for k in keep):
                for col in range(6):
                    self.table.item(i, col).setSelected(True)
        self.table.blockSignals(False)
        self.show_detail()

    def update_buttons(self):
        sel = self.selected()
        idle = [j for j in sel if j.state != RUNNING]
        self.start_btn.setEnabled(not self.queue_on and not self.runner.running() and any(j.state == WAITING for j in self.jobs))
        self.stop_btn.setEnabled(self.queue_on)
        self.up_btn.setEnabled(len(sel) == 1 and self.jobs.index(sel[0]) > 0)
        self.down_btn.setEnabled(len(sel) == 1 and self.jobs.index(sel[0]) < len(self.jobs) - 1)
        self.again_btn.setEnabled(any(j.state in (DONE, FAILED, STOPPED) for j in idle))
        self.remove_btn.setEnabled(bool(idle))
        self.report_btn.setEnabled(any(j.state == DONE for j in self.jobs))

    def show_detail(self):
        self.update_buttons()
        sel = self.selected()
        j = sel[0] if sel else None
        self.title.setText(f'<b>{report.esc(j.name)}</b><br>{report.esc(j.input)}' if j else T(
            '왼쪽에서 작업을 추가한 다음 시작을 누르면 위에서부터 차례로 실행합니다.',
            'Add jobs on the left, then press Start to run them from top to bottom.') if not self.jobs else T(
            '작업을 고르면 결과를 볼 수 있습니다.', 'Select a job to see its result.'))
        self.log.setPlainText('\n'.join(self.logs.get(id(j)) or self.old_log(j)) if j else '')
        self.log.verticalScrollBar().setValue(self.log.verticalScrollBar().maximum())
        running = j is not None and j.state == RUNNING
        self.step.setVisible(running)
        self.progress.setVisible(running)
        res = load_result(j.folder) if j and j.state == DONE else None
        self.bar.setVisible(res is not None)
        self.open_report.setVisible(res is not None)
        self.open_folder.setVisible(j is not None and j.created)
        text = ''
        if res:
            self.bar.set_result(res)
            c, n = report.counts(res)
            rows = ''.join(f'<tr><td><span style="color:{color}">■</span> {T(*label)} ({k})&nbsp;&nbsp;</td><td align="right">{c[k]:,}&nbsp;&nbsp;</td>'
                           f'<td align="right">{report.part_percent(res, k)}</td></tr>' for k, label, _, color in report.PARTS)
            text = (f'<p><b>{report.esc(j.summary)}</b> · {report.esc(res["lineage_dataset"]["name"])}</p><table cellspacing="3">{rows}</table>')
        elif j and j.state == DONE:
            text = '<p>' + T('결과 폴더를 찾을 수 없습니다. 옮기거나 지운 것 같습니다.', 'The result folder is not there any more. It was moved or deleted.') + '</p>'
        elif j and j.state == FAILED:
            text = '<p>' + T('오류가 나서 끝내지 못했습니다. 로그 탭에서 원인을 볼 수 있습니다.',
                             'This job ended with an error. The Log tab shows the cause.') + '</p>' + self.reason(j)
        elif j and j.state == STOPPED:
            text = '<p>' + T('중간에 멈춘 작업입니다. 다시 대기로 돌린 뒤 시작하면 끝난 단계는 건너뛰고 이어서 실행합니다.',
                             'This job was stopped. Queue it again and press Start: finished steps are skipped.') + '</p>'
        self.detail.setText(text)

    def reason(self, j):
        lines = self.logs.get(id(j)) or self.old_log(j)
        text = '\n'.join(lines)
        errors = [l.split('\t', 1)[-1] for l in lines if ' ERROR:' in l or ' CRITICAL:' in l]
        out = f'<p>{report.esc(errors[0][:400])}</p>' if errors else ''
        more = ''
        if 'cannot be trained' in text:
            more = T('이 게놈에서는 Augustus를 학습시킬 만큼 온전한 유전자를 찾지 못했습니다. miniprot이나 MetaEuk로 분석해 주세요.',
                     'Not enough complete genes were found in this genome to train Augustus. Use miniprot or MetaEuk instead.')
        elif 'did not recognize any genes' in text or 'No genes' in text:
            more = T('유전자를 하나도 찾지 못했습니다. 데이터셋과 서열 종류가 맞는지 확인해 주세요.',
                     'No gene was found. Check that the dataset and the sequence type fit the file.')
        elif 'MemoryError' in text or 'llocat' in text:
            more = T('메모리가 부족한 것 같습니다. 스레드 수를 줄여 다시 실행해 보세요.', 'It seems that memory ran out. Try again with fewer threads.')
        elif 'No space left' in text:
            more = T('디스크 공간이 부족합니다.', 'The disk is full.')
        return out + (f'<p>{more}</p>' if more else '')

    @staticmethod
    def old_log(j):
        try:
            with open(os.path.join(j.folder, 'studio.log'), encoding='utf-8', errors='replace') as f:
                return f.read().splitlines()[-5000:]
        except OSError:
            return []

    def open_path(self, name):
        sel = self.selected()
        if not sel:
            return
        j = sel[0]
        path = os.path.join(j.folder, name) if name else j.folder
        if name:  # written again, in the language that is shown now
            try:
                report.write([(j.name, j.folder, j)], path)
            except (OSError, ValueError) as e:
                if not os.path.exists(path):
                    return self.warn(T('리포트를 만들지 못했습니다.\n', 'Could not make the report.\n') + str(e))
        QDesktopServices.openUrl(QUrl.fromLocalFile(path))

    def move_job(self, step):
        i = self.jobs.index(self.selected()[0])
        j = self.jobs.pop(i)
        self.jobs.insert(i + step, j)
        self.save()
        self.show_jobs(select=j)

    def remove(self):
        gone = [j for j in self.selected() if j.state != RUNNING]
        self.jobs = [j for j in self.jobs if not any(j is g for g in gone)]
        self.table.clearSelection()
        self.save()
        self.show_jobs()

    def requeue(self):
        for j in self.selected():
            if j.state in (DONE, FAILED, STOPPED):
                j.resume = j.state == STOPPED
                j.state, j.summary, j.seconds, j.finished = WAITING, '', 0, ''
        self.save()
        self.show_jobs()

    def start_queue(self):
        if self.queue_on or self.runner.running():
            return
        self.queue_on = True
        self.fails = 0
        self.next_job()

    def next_job(self):
        while self.queue_on:
            job = next((j for j in self.jobs if j.state == WAITING), None)
            if job is None:
                self.end_queue('모든 작업이 끝났습니다.' + (f' 실패한 작업이 {self.fails}개 있습니다.' if self.fails else ''),
                               'All jobs have ended.' + (f' Failed: {self.fails}.' if self.fails else ''))
                return
            try:
                job.check()
                job.prepare_resume()
                os.makedirs(job.out_path, exist_ok=True)
                self.logs[id(job)] = []
                self.runner.start(job.argv(), job.out_path)
            except (InputError, OSError) as e:
                job.state = FAILED
                self.fails += 1
                self.logs[id(job)] = [f'- ERROR:\t{e}']
                self.save()
                self.show_jobs()
                continue
            job.created, job.state, self.current, self.t0 = True, RUNNING, job, time.time()
            self.peak, self.over_limit = 0, False
            say(self.step, 'setText', '준비 중', 'Preparing')
            self.progress.setRange(0, 0)
            self.save()
            self.show_jobs(select=job)
            self.timer.start()
            self.tick()
            self.state_changed.emit()
            return

    def end_queue(self, ko, en):
        self.queue_on = False
        self.timer.stop()
        say(self.status, 'setText', ko, en)
        self.show_jobs()
        self.state_changed.emit()
        QApplication.alert(self.window())

    def stop_queue(self, ask=True):
        if ask and QMessageBox.question(self, APP, T('실행 중인 작업을 중지할까요?\n나머지 작업은 대기 상태로 남습니다.',
                                                     'Stop the running job?\nThe other jobs stay in the list.')) != QMessageBox.Yes:
            return
        if not self.queue_on:
            return
        self.queue_on = False
        say(self.status, 'setText', '중지하는 중입니다…', 'Stopping…')
        self.timer.stop()
        self.runner.stop()
        self.update_buttons()

    def tick(self):
        if not self.current:
            return
        left = sum(j.state == WAITING for j in self.jobs)
        took = elapsed(time.time() - self.t0)
        ko, en = f'{self.current.name} 실행 중 · {took}', f'Running {self.current.name} · {took}'
        used = self.runner.memory()
        if used:
            self.peak = max(self.peak, used)
            ko += f' · 메모리 {human(used)} (최대 {human(self.peak)})'
            en += f' · memory {human(used)} (peak {human(self.peak)})'
        if left:
            ko += f' · 대기 {left}개'
            en += f' · {left} waiting'
        say(self.status, 'setText', ko, en)
        self.table.item(self.jobs.index(self.current), 5).setText(took)
        if used and self.window().memory_guard.isChecked() and out_of_memory(self.runner.committed()):
            self.over_limit = True
            self.stop_queue(ask=False)

    def on_line(self, line):
        if not self.current:
            return
        self.logs[id(self.current)].append(line)
        sel = self.selected()
        if sel and sel[0] is self.current:
            self.log.appendPlainText(line)
        m = COUNT.search(line)
        if m:
            say(self.step, 'setText', *TOOLS.get(m.group(1), (m.group(1),)))
            self.progress.setRange(0, int(m.group(3)))
            self.progress.setValue(int(m.group(2)))
            return
        m = STARTED.search(line)
        if m:
            say(self.step, 'setText', *TOOLS.get(m.group(1), (m.group(1),)))
            self.progress.setRange(0, 0)
        elif 'Decompressing' in line or 'parsing' in line.lower():
            self.progress.setRange(0, 0)

    def on_finished(self, code):
        job, stopped = self.current, self.runner.stopped
        self.runner.cleanup()
        self.current = None
        job.seconds = time.time() - self.t0
        job.finished = datetime.datetime.now().strftime('%Y-%m-%d %H:%M')
        res = load_result(job.folder) if code == 0 else None
        if stopped:
            job.state = STOPPED
        elif res:
            job.state, job.resume = DONE, False
            job.summary = res['results']['one_line_summary'].strip()
            try:
                report.write([(job.name, job.folder, job)], os.path.join(job.folder, 'report.html'))
            except (OSError, ValueError) as e:
                self.logs[id(job)].append(T(f'HTML 리포트를 만들지 못했습니다: {e}', f'Could not make the HTML report: {e}'))
        else:
            job.state = FAILED
            self.fails += 1
        if os.path.isdir(job.folder):
            try:
                with open(os.path.join(job.folder, 'studio.log'), 'w', encoding='utf-8') as f:
                    f.write('\n'.join(self.logs[id(job)]) + '\n')
            except OSError:
                pass
        else:
            job.created = False
        if job.lineage in AUTO:
            self.data.reload_local()  # BUSCO may have downloaded datasets
        self.save()
        self.show_jobs()
        if stopped or not self.queue_on:
            self.end_queue('중지했습니다.', 'Stopped.')
            if self.over_limit:
                self.warn(T('메모리를 너무 많이 써서, 컴퓨터가 멈추지 않도록 실행을 중지했습니다. 끝난 단계는 남아 있습니다.\n'
                            '고급 설정에서 스레드 수를 줄여 새 작업으로 실행해 보세요.',
                            'The run used too much memory and was stopped before the computer froze. Finished steps are kept.\n'
                            'Try a new job with fewer threads in the advanced settings.'))
        else:
            self.next_job()

    def save_report(self):
        jobs = [j for j in self.selected() if j.state == DONE] or [j for j in self.jobs if j.state == DONE]
        name = f'BUSCO_{jobs[0].name}.html' if len(jobs) == 1 else f'BUSCO_report_{datetime.date.today():%Y%m%d}.html'
        path, _ = QFileDialog.getSaveFileName(self, T('HTML 리포트 저장', 'Save HTML report'), os.path.join(jobs[0].out_path, name), 'HTML (*.html)')
        if not path:
            return
        try:
            report.write([(j.name, j.folder, j) for j in jobs], path)
        except (OSError, ValueError) as e:
            return self.warn(T('리포트를 저장하지 못했습니다.\n', 'Could not save the report.\n') + str(e))
        say(self.status, 'setText', f'작업 {len(jobs)}개의 리포트를 저장했습니다.', f'Report saved. Jobs in it: {len(jobs)}')
        QDesktopServices.openUrl(QUrl.fromLocalFile(path))


class BuscoPage(QWidget):
    """what the window needs to know: a, runner, state_changed, receive(), leave()"""
    state_changed = Signal()

    def __init__(self, assembler):
        super().__init__()
        self.a = assembler
        s = store.load('settings', {})
        s['data'] = norm(s.get('data') or store.data_folder())
        root = QVBoxLayout(self)
        title = QLabel(assembler.name)
        f = title.font(); f.setPointSizeF(f.pointSizeF() * 1.6); f.setBold(True); title.setFont(f)
        root.addWidget(title)
        summary = QLabel(wordWrap=True)
        follow(summary, lambda: summary.setText(assembler.summary))
        root.addWidget(summary)
        self.data = DatasetPage(s)
        self.jobs = JobPage(s, self.data)
        self.runner = self.jobs.runner
        self.tabs = QTabWidget()
        self.tabs.addTab(self.jobs, '')
        self.tabs.addTab(self.data, '')
        follow(self.tabs, lambda: [self.tabs.setTabText(i, t) for i, t in enumerate((T('작업', 'Jobs'), T('ODB 데이터셋', 'ODB datasets')))])
        self.tabs.currentChanged.connect(lambda i: i == 1 and self.data.first_use())
        self.jobs.need_datasets.connect(lambda: self.tabs.setCurrentWidget(self.data))
        self.jobs.state_changed.connect(self.state_changed)
        root.addWidget(self.tabs, 1)

    def receive(self, files, values, outdir):
        self.tabs.setCurrentWidget(self.jobs)
        self.jobs.receive(files, values, outdir)

    def leave(self):
        """the window closes"""
        if self.data.worker:
            self.data.worker.cancel.set()
            self.data.worker.wait(20000)
        if self.runner.running():
            job = self.jobs.current
            self.jobs.stop_queue(ask=False)
            if job:
                job.state = STOPPED
        self.jobs.save()
