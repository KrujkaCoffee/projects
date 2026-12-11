import json
import os
import sqlite3
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path


_APPLICATION_ID = 0x544B504C
_SCHEMA_VERSION = 1
_TECH_KINDS = """
    SELECT v."Пномер" AS id, v."Имя" AS label
    FROM "виды_по_направлению" AS v
    JOIN napravl_deyat AS d ON d."Пномер" = v."Направл"
    WHERE d.poki = ? OR d.poki IS NULL
    ORDER BY v."Имя", v."Пномер"
"""
_SHOP = """
    SELECT "Пномер" AS id, "Вид" AS kind, "Теги" AS tags, "Запись" AS body
    FROM blocks WHERE poki = ?
"""


@dataclass(frozen=True, order=True)
class Context:
    tech_kind_id: int
    dn: int

    def __post_init__(self):
        if self.tech_kind_id < 1 or self.dn < 1:
            raise ValueError('Укажите техвид и положительное значение Ду.')


@dataclass(frozen=True)
class TechKind:
    id: int
    label: str


@dataclass(frozen=True)
class Dse:
    id: int
    designation: str
    name: str
    card: str


@dataclass(frozen=True)
class ShopBlock:
    id: int
    title: str
    kind: str
    tags: str
    body: str


class PilotConnector:
    def __init__(self, *, planning_db, dse_db, shop_db, pilot_db, place):
        self.place = place
        self._planning_db = self._normalize_source(planning_db)
        self._dse_db = self._normalize_source(dse_db)
        self._shop_db = self._normalize_source(shop_db)
        self.pilot_db = Path(pilot_db).expanduser().resolve()
        sources = (self._planning_db, self._dse_db, self._shop_db)
        if os.path.normcase(str(self.pilot_db)) in sources:
            raise ValueError('Файл пилота должен отличаться от файлов источников МЕС.')
        self._scope = json.dumps([place, *sources], ensure_ascii=False)
        self._initialize()

    @staticmethod
    def _normalize_source(source):
        if not source:
            raise ValueError('Не настроен путь к источнику данных МЕС.')
        source = os.fspath(source)
        if source.startswith('SRV:'):
            return source
        return os.path.normcase(str(Path(source).expanduser().resolve()))

    @staticmethod
    def _read_rows(source, query, params):
        if source.startswith('SRV:'):
            from project_cust_38.Cust_SQLite import custom_request_c

            rows = custom_request_c(source, query, rez_dict=True, list_of_lists_c=[list(params)])
            if not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows):
                raise OSError(f'МЕС не вернула результат чтения {source}.')
            return rows

        uri = Path(source).as_uri()
        if not uri.startswith('file:///'):
            uri = 'file:////' + uri.removeprefix('file://')
        with closing(sqlite3.connect(uri + '?mode=ro', uri=True)) as db:
            db.row_factory = sqlite3.Row
            return db.execute(query, params).fetchall()

    def _connect_pilot(self):
        return sqlite3.connect(self.pilot_db, timeout=10)

    def _initialize(self):
        self.pilot_db.parent.mkdir(parents=True, exist_ok=True)
        with closing(self._connect_pilot()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            application_id = db.execute('PRAGMA application_id').fetchone()[0]
            if application_id == _APPLICATION_ID:
                version = db.execute('PRAGMA user_version').fetchone()[0]
                if version != _SCHEMA_VERSION:
                    raise ValueError(f'Версия файла пилота {version} не поддерживается.')
                return
            if application_id != 0 or db.execute('SELECT 1 FROM sqlite_master LIMIT 1').fetchone():
                raise ValueError('Выбранный файл уже принадлежит другой базе данных.')
            db.execute('''
                CREATE TABLE dse_context (
                    scope TEXT NOT NULL, designation TEXT NOT NULL,
                    tech_kind_id INTEGER NOT NULL, dn INTEGER NOT NULL,
                    PRIMARY KEY (scope, designation, tech_kind_id, dn)
                )
            ''')
            db.execute('''
                CREATE TABLE shop_context (
                    scope TEXT NOT NULL, tech_kind_id INTEGER NOT NULL, dn INTEGER NOT NULL,
                    block_id INTEGER NOT NULL,
                    PRIMARY KEY (scope, tech_kind_id, dn, block_id)
                )
            ''')
            db.execute(f'PRAGMA application_id = {_APPLICATION_ID}')
            db.execute(f'PRAGMA user_version = {_SCHEMA_VERSION}')

    def list_tech_kinds(self):
        rows = self._read_rows(self._planning_db, _TECH_KINDS, (self.place,))
        return [TechKind(int(row['id']), row['label'] or '') for row in rows]

    def lookup_dse(self, designations):
        result = {}
        keys = list(dict.fromkeys(designations))
        for offset in range(0, len(keys), 400):
            batch = keys[offset:offset + 400]
            placeholders = ', '.join('?' for _ in batch)
            query = f'''
                SELECT "Пномер" AS id, "Номенклатурный_номер" AS designation,
                       "Наименование" AS name, "Номер_техкарты" AS card
                FROM dse WHERE poki = ? AND "Номенклатурный_номер" IN ({placeholders})
            '''
            rows = self._read_rows(self._dse_db, query, (self.place, *batch))
            for row in rows:
                key = row['designation']
                result[key] = Dse(int(row['id']), key, row['name'] or '', row['card'] or '')
        return result

    def assign_structure(self, designations, context):
        keys = dict.fromkeys(designation for designation in designations if designation.strip())
        values = [(self._scope, key, context.tech_kind_id, context.dn) for key in keys]
        with closing(self._connect_pilot()) as db, db:
            cursor = db.executemany('INSERT OR IGNORE INTO dse_context VALUES (?, ?, ?, ?)', values)
            return cursor.rowcount

    def list_associations(self):
        with closing(self._connect_pilot()) as db:
            rows = db.execute('''
                SELECT designation, tech_kind_id, dn FROM dse_context
                WHERE scope = ? ORDER BY designation, tech_kind_id, dn
            ''', (self._scope,)).fetchall()
        associations = {}
        for designation, tech_kind_id, dn in rows:
            associations.setdefault(designation, []).append(Context(tech_kind_id, dn))
        return associations

    def list_shop(self):
        rows = self._read_rows(self._shop_db, _SHOP + ' ORDER BY "Пномер"', (self.place,))
        blocks = []
        for row in rows:
            body = row['body'] or ''
            title = body.partition('|')[0].strip() or f'Блок {row["id"]}'
            blocks.append(ShopBlock(int(row['id']), title, row['kind'] or '', row['tags'] or '', body))
        return blocks

    def permitted_block_ids(self, context):
        with closing(self._connect_pilot()) as db:
            rows = db.execute('''
                SELECT block_id FROM shop_context WHERE scope = ? AND tech_kind_id = ? AND dn = ?
            ''', (self._scope, context.tech_kind_id, context.dn))
            return {row[0] for row in rows}

    def set_block_allowed(self, context, block_id, allowed):
        values = (self._scope, context.tech_kind_id, context.dn, block_id)
        if allowed and not self._read_rows(
            self._shop_db, _SHOP + ' AND "Пномер" = ?', (self.place, block_id)
        ):
            raise ValueError('Выбранный блок больше недоступен в магазине этой площадки.')
        with closing(self._connect_pilot()) as db, db:
            if allowed:
                db.execute('INSERT OR IGNORE INTO shop_context VALUES (?, ?, ?, ?)', values)
            else:
                db.execute('''
                    DELETE FROM shop_context
                    WHERE scope = ? AND tech_kind_id = ? AND dn = ? AND block_id = ?
                ''', values)
