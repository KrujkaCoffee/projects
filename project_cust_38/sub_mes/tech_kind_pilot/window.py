from pathlib import Path

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSpinBox,
    QTabWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from .connector import Context, PilotConnector
from .xml_import import read_structure


class PilotWindow(QMainWindow):
    def __init__(self, connector: PilotConnector):
        super().__init__()
        self.connector = connector
        self.structure = None
        self.tech_kind_labels = {}
        self.associations = {}
        self.shop_blocks = {}
        self.allowed_ids = None

        self.setWindowTitle('Технологические виды и магазин ТК — пилот')
        self.resize(960, 620)
        tabs = QTabWidget()
        tabs.addTab(self._build_import_tab(), 'Структура XML')
        tabs.addTab(self._build_shop_tab(), 'Магазин по ДСЕ')
        self.setCentralWidget(tabs)
        self.statusBar().showMessage(f'Площадка МЕС {self.connector.place} · запись в базу пилота')
        self._refresh()

    @staticmethod
    def _table(columns):
        table = QTableWidget(0, len(columns))
        table.setHorizontalHeaderLabels(columns)
        table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        table.setSelectionBehavior(QAbstractItemView.SelectRows)
        table.setSelectionMode(QAbstractItemView.SingleSelection)
        table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        table.setAlternatingRowColors(True)
        return table

    def _build_import_tab(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)
        toolbar = QHBoxLayout()
        open_button = QPushButton('Открыть XML…')
        open_button.clicked.connect(self._open_xml)
        self.source_label = QLabel('Выберите XML со структурой изделия.')
        self.source_label.setTextFormat(Qt.PlainText)
        self.source_label.setWordWrap(True)
        toolbar.addWidget(open_button)
        toolbar.addWidget(self.source_label, 1)
        layout.addLayout(toolbar)

        form = QFormLayout()
        self.tech_kind = QComboBox()
        self.tech_kind.currentIndexChanged.connect(self._update_import_button)
        self.dn = QSpinBox()
        self.dn.setRange(0, 100000)
        self.dn.setSpecialValueText('Укажите Ду')
        self.dn.valueChanged.connect(self._update_import_button)
        form.addRow('Технологический вид', self.tech_kind)
        form.addRow('Ду', self.dn)
        layout.addLayout(form)

        self.structure_table = self._table(('Обозначение', 'Наименование', 'Тип в XML', 'ДСЕ', 'Техкарта'))
        layout.addWidget(self.structure_table, 1)
        self.import_label = QLabel('Связи сохраняются в локальной базе пилота.')
        self.import_label.setWordWrap(True)
        self.import_button = QPushButton('Сохранить связи')
        self.import_button.setEnabled(False)
        self.import_button.clicked.connect(self._save_associations)
        actions = QHBoxLayout()
        actions.addWidget(self.import_label, 1)
        actions.addWidget(self.import_button)
        layout.addLayout(actions)
        return tab

    def _build_shop_tab(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)
        form = QFormLayout()
        self.designation = QComboBox()
        self.designation.currentIndexChanged.connect(self._refresh_contexts)
        self.context = QComboBox()
        self.context.currentIndexChanged.connect(self._refresh_permissions)
        form.addRow('ДСЕ', self.designation)
        form.addRow('Техвид и Ду', self.context)
        layout.addLayout(form)

        tools = QHBoxLayout()
        self.allowed_only = QCheckBox('Только разрешённые')
        self.allowed_only.toggled.connect(self._show_blocks)
        refresh_button = QPushButton('Обновить')
        refresh_button.clicked.connect(self._refresh)
        tools.addWidget(self.allowed_only)
        tools.addStretch()
        tools.addWidget(refresh_button)
        layout.addLayout(tools)

        self.block_table = self._table(('№', 'Блок магазина', 'Вид', 'Теги', 'Разрешение'))
        self.block_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.Interactive)
        self.block_table.setColumnWidth(3, 160)
        self.block_table.itemSelectionChanged.connect(self._show_selected_block)
        layout.addWidget(self.block_table, 1)
        self.block_preview = QPlainTextEdit()
        self.block_preview.setReadOnly(True)
        self.block_preview.setPlaceholderText('Выберите блок для просмотра.')
        self.block_preview.setMaximumHeight(125)
        layout.addWidget(self.block_preview)

        actions = QHBoxLayout()
        self.shop_label = QLabel()
        self.shop_label.setWordWrap(True)
        self.allow_button = QPushButton('Разрешить блок')
        self.allow_button.setEnabled(False)
        self.allow_button.clicked.connect(self._change_permission)
        actions.addWidget(self.shop_label, 1)
        actions.addWidget(self.allow_button)
        layout.addLayout(actions)
        return tab

    def _refresh(self):
        selected_kind = self.tech_kind.currentData()
        try:
            kinds = self.connector.list_tech_kinds()
        except Exception as error:
            kinds = []
            self._report_error('Технологические виды', error)
        self.tech_kind_labels = {kind.id: kind.label for kind in kinds}
        self.tech_kind.blockSignals(True)
        self.tech_kind.clear()
        self.tech_kind.addItem('Выберите технологический вид', None)
        for kind in kinds:
            self.tech_kind.addItem(kind.label, kind.id)
        self.tech_kind.setCurrentIndex(max(0, self.tech_kind.findData(selected_kind)))
        self.tech_kind.blockSignals(False)
        try:
            self.shop_blocks = {block.id: block for block in self.connector.list_shop()}
        except Exception as error:
            self.shop_blocks = {}
            self._report_error('Магазин', error)
        self._refresh_associations()
        self._update_import_button()

    def _open_xml(self):
        filename, _ = QFileDialog.getOpenFileName(self, 'Открыть структуру изделия', '', 'XML (*.xml)')
        if not filename:
            return
        path = Path(filename)
        self.structure = None
        self.structure_table.setRowCount(0)
        self.source_label.setText(path.name)
        self.source_label.setToolTip(str(path))
        self.import_label.setText('Связи сохраняются в локальной базе пилота.')
        self.tech_kind.setCurrentIndex(0)
        self.dn.setValue(0)
        try:
            structure = read_structure(path)
            dse_by_designation = self.connector.lookup_dse(
                tuple(dict.fromkeys(part.designation for part in structure.parts))
            )
        except Exception as error:
            self._report_error('Чтение структуры', error)
            self._update_import_button()
            return
        self.structure = structure
        self.source_label.setText(f'{path.name} — {structure.title}' if structure.title else path.name)
        self.dn.setValue(structure.dn or 0)
        self.structure_table.setRowCount(len(structure.parts))
        for row, part in enumerate(structure.parts):
            dse = dse_by_designation.get(part.designation)
            values = (
                part.designation,
                part.name or (dse.name if dse else ''),
                part.kind,
                'Найдена' if dse else 'Отсутствует',
                dse.card if dse else '',
            )
            for column, value in enumerate(values):
                self.structure_table.setItem(row, column, QTableWidgetItem(str(value or '')))
        self.import_label.setText(
            f'Позиций в XML — {len(structure.parts)}. Записываются только локальные связи пилота.'
        )
        self._update_import_button()

    def _update_import_button(self):
        self.import_button.setEnabled(bool(
            self.structure and self.structure.parts and self.tech_kind.currentData() is not None
            and self.dn.value() > 0
        ))

    def _save_associations(self):
        if not self.import_button.isEnabled():
            return
        designations = tuple(dict.fromkeys(part.designation for part in self.structure.parts))
        try:
            context = Context(self.tech_kind.currentData(), self.dn.value())
            added = self.connector.assign_structure(designations, context)
        except Exception as error:
            self._report_error('Сохранение связей', error)
            return
        self.import_label.setText(f'Новых локальных связей — {added}. Всего обозначений — {len(designations)}.')
        self._refresh_associations(select_designation=designations[0], select_context=context)

    def _refresh_associations(self, select_designation=None, select_context=None):
        selected = select_designation or self.designation.currentData()
        try:
            self.associations = self.connector.list_associations()
        except Exception as error:
            self.associations = {}
            self._report_error('Связи ДСЕ', error)
        self.designation.blockSignals(True)
        self.designation.clear()
        for designation in sorted(self.associations, key=str.casefold):
            self.designation.addItem(designation, designation)
        self.designation.setCurrentIndex(max(0, self.designation.findData(selected)))
        self.designation.blockSignals(False)
        self._refresh_contexts(select_context=select_context)

    def _refresh_contexts(self, _index=None, *, select_context=None):
        selected = select_context or self.context.currentData()
        contexts = self.associations.get(self.designation.currentData(), ())
        self.context.blockSignals(True)
        self.context.clear()
        if len(contexts) > 1:
            self.context.addItem('Выберите техвид и Ду', None)
        for context in contexts:
            name = self.tech_kind_labels.get(context.tech_kind_id, f'Технологический вид №{context.tech_kind_id}')
            self.context.addItem(f'{name} · Ду{context.dn}', context)
        if selected in contexts:
            self.context.setCurrentIndex(contexts.index(selected) + int(len(contexts) > 1))
        self.context.blockSignals(False)
        self._refresh_permissions()

    def _refresh_permissions(self):
        context = self.context.currentData()
        self.allowed_ids = None
        if self.designation.currentData() is None:
            self.shop_label.setText('Загрузите структуру и сохраните связи для выбора ДСЕ.')
        else:
            self.shop_label.setText('Выберите техвид и Ду для этой ДСЕ.')
        if context is not None:
            try:
                self.allowed_ids = self.connector.permitted_block_ids(context)
                self.shop_label.setText('Разрешение действует для выбранных техвида и Ду в пилоте.')
            except Exception as error:
                self._report_error('Разрешения магазина', error)
                self.shop_label.setText('Не удалось прочитать разрешения.')
                self._clear_blocks()
                return
        self._show_blocks()

    def _clear_blocks(self):
        self.block_table.setRowCount(0)
        self._show_selected_block()

    def _show_blocks(self):
        if self.allowed_ids is None:
            self._clear_blocks()
            return
        selected = self._selected_block_id()
        blocks = [block for block in self.shop_blocks.values()
                  if not self.allowed_only.isChecked() or block.id in self.allowed_ids]
        self.block_table.blockSignals(True)
        self.block_table.clearContents()
        self.block_table.setRowCount(len(blocks))
        selected_row = 0
        for row, block in enumerate(blocks):
            values = (block.id, block.title, block.kind, block.tags,
                      'Разрешён' if block.id in self.allowed_ids else 'Не разрешён')
            for column, value in enumerate(values):
                item = QTableWidgetItem('' if value is None else str(value))
                if column == 0:
                    item.setData(Qt.UserRole, block.id)
                self.block_table.setItem(row, column, item)
            if block.id == selected:
                selected_row = row
        if blocks:
            self.block_table.setCurrentCell(selected_row, 0)
        self.block_table.blockSignals(False)
        self._show_selected_block()

    def _selected_block_id(self):
        item = self.block_table.item(self.block_table.currentRow(), 0)
        return item.data(Qt.UserRole) if item else None

    def _show_selected_block(self):
        block = self.shop_blocks.get(self._selected_block_id())
        self.allow_button.setEnabled(block is not None and self.allowed_ids is not None)
        allowed = block is not None and self.allowed_ids is not None and block.id in self.allowed_ids
        self.allow_button.setText('Запретить блок' if allowed else 'Разрешить блок')
        if block is None:
            self.block_preview.clear()
            return
        lines = [block.title or f'Блок №{block.id}']
        if block.tags:
            lines.append(str(block.tags))
        for index, row in enumerate(str(block.body or '').split('@')):
            fields = row.split('|')
            if not fields[0].strip():
                continue
            if index == 0 and fields[0].strip() == block.title:
                continue
            indent = int(fields[20]) if len(fields) > 20 and fields[20] in ('0', '1', '2') else 0
            line = f'{"    " * indent}{fields[0]}'
            if indent:
                norms = [f'{label} {val}' for label, val in zip(('Тпз', 'Тшт'), fields[6:8]) if val]
                if norms:
                    line += ' · ' + ' · '.join(norms)
            lines.append(line)
        self.block_preview.setPlainText('\n'.join(lines))

    def _change_permission(self):
        context = self.context.currentData()
        block_id = self._selected_block_id()
        if context is None or block_id is None or self.allowed_ids is None:
            return
        try:
            self.connector.set_block_allowed(context, block_id, block_id not in self.allowed_ids)
        except Exception as error:
            self._report_error('Изменение разрешения', error)
        self._refresh_permissions()

    def _report_error(self, title, error):
        QMessageBox.warning(self, title, str(error))
