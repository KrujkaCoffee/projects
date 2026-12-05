import os
import sys
import unittest
from datetime import date, datetime
from types import SimpleNamespace
from unittest.mock import Mock, patch

from fastapi import FastAPI
from fastapi.testclient import TestClient

from mes_api import production_reports_router


class ProductionReportsHttpTests(unittest.TestCase):
    def setUp(self):
        app = FastAPI()
        app.include_router(production_reports_router.router)
        self.client = TestClient(app)
        self.addCleanup(self.client.close)
        self.params = {'month': '2026-11', 'organization': 'Пауэрз', 'department': 'Сборочный цех'}
        self.headers = {'Authorization': 'Bearer test-token'}
        self.enterContext(patch.dict(os.environ, {'MES_PRODUCTION_REPORTS_TOKEN': 'test-token'}))
        self.now = self.enterContext(patch.object(production_reports_router, 'moscow_now',
                                                  return_value=datetime(2026, 12, 5, 10)))
        self.load = self.enterContext(patch.object(production_reports_router, 'load_report'))

    def get(self, headers=None, **params):
        return self.client.get('/api/v1/production-reports/employee-output',
                               params={**self.params, **params}, headers=headers)

    def test_denies_requests_before_accessing_data(self):
        for headers in ({}, {'Authorization': 'Bearer wrong-token'}):
            with self.subTest(headers=headers):
                result = self.get(headers)
                self.assertEqual(result.status_code, 401)
                self.assertEqual(result.headers['WWW-Authenticate'], 'Bearer')
        self.load.assert_not_called()

    def test_denies_access_with_no_service_token(self):
        with patch.dict(os.environ, {'MES_PRODUCTION_REPORTS_TOKEN': ''}):
            self.assertEqual(self.get(self.headers).status_code, 503)
        self.load.assert_not_called()

    def test_rejects_bad_period_and_whitespace_scope(self):
        self.assertEqual(self.get(self.headers, month='2026-13').status_code, 422)
        self.assertEqual(self.get(self.headers, month='0000-11').status_code, 422)
        self.assertEqual(self.get(self.headers, department='   ').status_code, 422)
        self.load.assert_not_called()

    def test_waits_until_05_00_to_read_preceding_month(self):
        self.now.return_value = datetime(2026, 12, 1, 4, 59, 59)
        result = self.get(self.headers)
        self.assertEqual(result.status_code, 409)
        self.assertEqual(result.json()['issues'], [{'code': 'PERIOD_NOT_CLOSED'}])
        self.load.assert_not_called()
        self.now.return_value = datetime(2026, 12, 1, 5, 0)
        self.load.return_value = self.report()
        self.assertEqual(self.get(self.headers).status_code, 200)

    def test_ready_exposes_report_fields_without_internal_ids(self):
        self.load.return_value = self.report()
        result = self.get(self.headers)
        self.assertEqual(result.status_code, 200, result.text)
        self.assertEqual(result.headers['Cache-Control'], 'no-store')
        self.assertEqual(result.json()['rows'], [{'fio': 'Тестовый сотрудник', 'professions': ['Слесарь'],
                         'norm_hours': 80, 'tabular_hours': 100, 'clean_percent': 80}])
        self.load.assert_called_once_with('2026-11', 'Пауэрз', 'Сборочный цех')

    def test_blocked_exposes_codes_without_partial_totals_or_employee_data(self):
        self.load.return_value = self.report(status='BLOCKED',
                                              issues=[{'code': 'NO_ATTENDANCE', 'employee_id': 'internal'}])
        result = self.get(self.headers)
        self.assertEqual(result.status_code, 409)
        self.assertEqual(result.json()['issues'], [{'code': 'NO_ATTENDANCE'}])
        self.assertEqual(result.json()['rows'], [])
        self.assertIsNone(result.json()['average_clean_percent'])

    def test_unknown_scope_and_source_error_are_controlled(self):
        self.load.side_effect = ValueError('internal scope detail')
        self.assertEqual(self.get(self.headers).status_code, 404)
        self.load.side_effect = RuntimeError('internal database detail')
        with self.assertLogs('mes_api.production_reports_router', level='ERROR'):
            result = self.get(self.headers)
        self.assertEqual(result.status_code, 503)
        self.assertNotIn('internal database detail', result.text)

    def test_requires_verified_1c_attendance_before_releasing_rows(self):
        self.load.return_value = self.report(attendance_1c_verified=False)
        result = self.get(self.headers)
        self.assertEqual(result.status_code, 409)
        self.assertEqual(result.json()['issues'], [{'code': 'ERP_ATTENDANCE_NOT_VERIFIED'}])
        self.assertEqual(result.json()['rows'], [])

    @staticmethod
    def report(**changes):
        return {
            'period': '2026-11', 'organization': 'Пауэрз', 'department': 'Сборочный цех',
            'department_id': 'department-test-ref', 'status': 'READY', 'issues': [],
            'attendance_1c_verified': True,
            'average_clean_percent': 80,
            'rows': [{'employee_id': 'internal', 'work_orders': ['internal'],
                      'fio': 'Тестовый сотрудник', 'professions': ['Слесарь'],
                      'norm_hours': 80, 'tabular_hours': 100, 'clean_percent': 80}],
            **changes,
        }


class ProductionReportSourceTests(unittest.TestCase):
    def test_passes_month_and_live_1c_rows_to_the_report_builder(self):
        erp = [{"Ref_Физлица": "person", "Ref": "employment", "Часов1": 8}]
        read_attendance = Mock(side_effect=(erp, None))
        build_report = Mock(return_value={"status": "BLOCKED"})
        modules = {
            "Srv.user_calendar": SimpleNamespace(load_employee_attendance=read_attendance),
            "project_cust_38.Cust_config": SimpleNamespace(
                Config=SimpleNamespace(project=SimpleNamespace(db_users="users", db_naryad="naryad"))
            ),
            "project_cust_38.report_ci": SimpleNamespace(build_employee_output_report=build_report),
        }
        with patch.dict(sys.modules, modules):
            for expected in (erp, []):
                production_reports_router.load_report("2026-11", "Пауэрз", "Сборочный цех")
                read_attendance.assert_called_with(date(2026, 11, 1))
                build_report.assert_called_with("2026-11", db_users="users", db_naryad="naryad",
                                               organization="Пауэрз", department="Сборочный цех",
                                               attendance_1c=expected)
