import ast
import datetime
import sqlite3
import unittest
from collections import defaultdict
from math import isfinite
from pathlib import Path
from statistics import mean
from types import SimpleNamespace

from dateutil.relativedelta import relativedelta


NAME = 'Тестов Семён Сергеевич'
PERSON = '11111111-1111-1111-1111-111111111111'
EMPLOYMENT = '22222222-2222-2222-2222-222222222222'
JOB = 'Слесарь'
NEXT_JOB = 'Монтажник'
ORG = 'Тестовый завод'
SHOP = 'Сборочный цех'


class ProductionEmployeeOutputTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        source = Path(__file__).resolve().parents[1] / 'project_cust_38' / 'report_ci.py'
        nodes = ast.parse(source.read_text(encoding='utf-8-sig')).body
        functions = [node for node in nodes if isinstance(node, ast.FunctionDef)
                     and (node.name.startswith('_employee_output_') or node.name == 'build_employee_output_report')]
        cls.builder_code = compile(ast.Module(body=functions, type_ignores=[]), str(source), 'exec')

    def setUp(self):
        self.users = sqlite3.connect(':memory:')
        self.naryad = sqlite3.connect(':memory:')
        for db in (self.users, self.naryad):
            db.row_factory = sqlite3.Row
            self.addCleanup(db.close)
        day_fields = ', '.join(f'"d_2026_01_{day:02d}" REAL DEFAULT 0' for day in range(1, 32))
        self.users.executescript(f'''
            CREATE TABLE employee ("Пномер" INTEGER, "ФИО" TEXT, "Должность" TEXT, "Статус" TEXT,
                                   "Подразделение" TEXT, "Компания" TEXT, "ID_ФизЛица" TEXT);
            CREATE TABLE "ФизическиеЛица" ("ФизическоеЛицо_Key" TEXT, "Наименование" TEXT,
                                          "ПометкаУдаления" INTEGER DEFAULT 0);
            CREATE TABLE "КадроваяИстория" (id INTEGER, "ФизическоеЛицо_Key" TEXT, "Сотрудник_Key" TEXT,
                                           "Должность_Key" TEXT, "Подразделение_Key" TEXT,
                                           "Период" TEXT, "Организация_Key" TEXT, "Событие" TEXT);
            CREATE TABLE "Должности" ("Ref_Key" TEXT, "Наименование" TEXT,
                                     "Организация_Key" TEXT, "Подразделение_Key" TEXT);
            CREATE TABLE "Подразделения" ("Подразделение_Key" TEXT, "Наименование" TEXT, "Организация_poki" INTEGER);
            CREATE TABLE mtdz_2026_01_01 ("Пномер" INTEGER, "ФИО" TEXT, "Примечание" TEXT DEFAULT '', {day_fields});
            INSERT INTO "Подразделения" VALUES ('shop', '{SHOP}', 0);
            INSERT INTO "Должности" VALUES ('job', '{JOB}', 'org', 'shop'), ('job2', '{NEXT_JOB}', 'org', 'shop');
        ''')
        self.users.execute('INSERT INTO "ФизическиеЛица" VALUES (?, ?, 0)', (PERSON, NAME))
        self.users.execute('INSERT INTO employee VALUES (1, ?, ?, ?, ?, ?, ?)',
                           (NAME, JOB, 'Увольнение', SHOP, ORG, PERSON))
        self.position(1, 'job', '2025-11-01')
        self.naryad.executescript(f'''
            CREATE TABLE places ("Имя" TEXT, poki INTEGER, "Организация_Key" TEXT);
            INSERT INTO places VALUES ('{ORG}', 0, 'org');
            CREATE TABLE "коды_веплана_для_наряда" (poki INTEGER, code INTEGER, name TEXT);
            INSERT INTO "коды_веплана_для_наряда" VALUES (0, 0, 'Плановая');
            CREATE TABLE mk ("Пномер" INTEGER);
            INSERT INTO mk VALUES (1);
            CREATE TABLE naryad ("Пномер" INTEGER, "Номер_мк" INTEGER, "Внеплан" INTEGER,
                                 "Подтвержд_вып" INTEGER, "Твремя" REAL,
                                 "Коэфф_сложности" REAL, "Норма_времени" REAL);
            CREATE TABLE jurnal ("Пномер" INTEGER, "ФИО" TEXT, "Дата" TEXT,
                                 "Статус" TEXT, "Номер_наряда" INTEGER, "Подытог_нормы" REAL);
        ''')
        ns = {'DT': datetime.datetime, 'datetime': datetime, 'timedelta': datetime.timedelta,
              'relativedelta': relativedelta, 'defaultdict': defaultdict, 'mean': mean,
              'isfinite': isfinite, 'CSQ': SimpleNamespace(custom_request_c=self.select)}
        exec(self.builder_code, ns)
        self.builder = ns['build_employee_output_report']

    def select(self, db, query, rez_dict, list_of_lists_c=None):
        self.assertTrue(query.lstrip().startswith('SELECT'), query)
        self.assertTrue(rez_dict)
        parameters = list_of_lists_c[0] if list_of_lists_c else ()
        return [dict(row) for row in db.execute(query, parameters)]

    def position(self, number, profession, day):
        self.users.execute('INSERT INTO "КадроваяИстория" VALUES (?, ?, ?, ?, ?, ?, ?, ?)',
                           (number, PERSON, EMPLOYMENT, profession, 'shop', day, 'org', 'Прием'))

    def attendance(self, number, suffix, day, hours):
        self.users.execute(
            f'INSERT INTO mtdz_2026_01_01 ("Пномер", "ФИО", "d_2026_01_{day:02d}") VALUES (?, ?, ?)',
            (number, f'{NAME} {suffix}', hours),
        )

    def closed_order(self, number, when, minutes):
        self.naryad.execute('INSERT INTO naryad VALUES (?, 1, 0, 1, ?, 1, ?)', (number, minutes, minutes))
        self.naryad.execute('INSERT INTO jurnal VALUES (?, ?, ?, ?, ?, 0)',
                            (number, NAME, when, 'Завершен', number))

    def report(self, **kwargs):
        return self.builder('2026-01', db_users=self.users, db_naryad=self.naryad,
                            organization=ORG, department=SHOP, **kwargs)

    @staticmethod
    def erp_attendance(day, hours):
        return [{'Ref_Физлица': PERSON, 'Ref': EMPLOYMENT,
                 **{f'Часов{index}': hours if index == day else 0 for index in range(1, 32)}}]

    def test_includes_first_order_and_04_59_59_for_worker_employed_in_period(self):
        self.attendance(3, JOB, 31, 16)
        self.closed_order(1, '2026-02-01 04:59:59', 480)
        self.closed_order(2, '2026-02-01 05:00:00', 480)
        result = self.report()
        self.assertEqual(result['status'], 'READY')
        self.assertEqual(result['rows'][0]['completed_order_ids'], [1])
        self.assertEqual(result['rows'][0]['clean_percent'], 50)

    def test_resolves_transfer_by_day(self):
        self.position(2, 'job2', '2026-01-02')
        self.attendance(3, JOB, 1, 8)
        self.attendance(4, NEXT_JOB, 2, 6)
        self.closed_order(1, '2026-01-02 12:00:00', 420)
        result = self.report()
        self.assertEqual(result['status'], 'READY')
        self.assertEqual(result['rows'][0]['tabular_hours'], 14)
        self.assertEqual(result['rows'][0]['clean_percent'], 50)

    def test_discards_positive_fio_only_row_and_blocks_delivery(self):
        self.attendance(3, JOB, 1, 8)
        self.attendance(4, '', 1, 28)
        self.closed_order(1, '2026-01-01 12:00:00', 480)
        result = self.report()
        self.assertEqual(result['status'], 'BLOCKED')
        self.assertEqual(result['rows'][0]['tabular_hours'], 8)
        self.assertIsNone(result['average_clean_percent'])

    def test_missing_and_overlapping_attendance_do_not_produce_clean_percentage(self):
        self.closed_order(1, '2026-01-01 12:00:00', 480)
        result = self.report()
        self.assertEqual(result['status'], 'BLOCKED')
        self.assertIsNone(result['rows'][0]['clean_percent'])
        self.attendance(3, JOB, 1, 8)
        self.attendance(4, JOB, 1, 8)
        result = self.report()
        self.assertEqual(result['status'], 'BLOCKED')
        self.assertIn('OVERLAPPING_ATTENDANCE', result['rows'][0]['issue_codes'])

    def test_1c_confirms_the_same_worked_days(self):
        self.attendance(3, JOB, 1, 8)
        self.closed_order(1, '2026-01-01 12:00:00', 480)
        result = self.report(attendance_1c=self.erp_attendance(1, 8))
        self.assertEqual(result['status'], 'READY')
        self.assertTrue(result['attendance_1c_verified'])
        self.assertEqual(result['rows'][0]['clean_percent'], 100)

    def test_1c_detects_another_month_hours_on_a_valid_role_row(self):
        self.attendance(3, JOB, 1, 12)
        self.closed_order(1, '2026-01-01 12:00:00', 480)
        result = self.report(attendance_1c=self.erp_attendance(1, 8))
        self.assertEqual(result['status'], 'BLOCKED')
        self.assertFalse(result['attendance_1c_verified'])
        self.assertIsNone(result['average_clean_percent'])

    def test_1c_rejects_missing_employee_contract(self):
        self.attendance(3, JOB, 1, 8)
        self.closed_order(1, '2026-01-01 12:00:00', 480)
        source = self.erp_attendance(1, 8)
        source[0]['Ref'] = 'another-contract'
        result = self.report(attendance_1c=source)
        self.assertEqual(result['status'], 'BLOCKED')
        self.assertFalse(result['attendance_1c_verified'])
