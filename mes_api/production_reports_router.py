import hmac
import logging
import os
import re
from datetime import date, datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer


router = APIRouter(prefix='/api/v1/production-reports', tags=['production-reports'])
service_token = HTTPBearer(auto_error=False)
logger = logging.getLogger(__name__)


def require_report_token(credentials: HTTPAuthorizationCredentials | None = Depends(service_token)):
    token = os.environ.get('MES_PRODUCTION_REPORTS_TOKEN', '').strip()
    if not token:
        raise HTTPException(status_code=503, detail='Доступ к производственным отчётам не настроен')
    if credentials is None or not hmac.compare_digest(token.encode(), credentials.credentials.encode()):
        raise HTTPException(status_code=401, detail='Требуется токен службы', headers={'WWW-Authenticate': 'Bearer'})


def moscow_now():
    return datetime.now(timezone(timedelta(hours=3)))


def load_report(month, organization, department):
    from Srv.user_calendar import load_employee_attendance
    from project_cust_38.Cust_config import Config
    from project_cust_38.report_ci import build_employee_output_report

    attendance = load_employee_attendance(date.fromisoformat(f'{month}-01'))
    return build_employee_output_report(
        month, db_users=Config.project.db_users, db_naryad=Config.project.db_naryad,
        organization=organization, department=department, attendance_1c=attendance or [],
    )


@router.get('/employee-output', dependencies=[Depends(require_report_token)])
def employee_output(response: Response, month: str = Query(min_length=7, max_length=7),
                    organization: str = Query(min_length=1, max_length=160),
                    department: str = Query(min_length=1, max_length=160)):
    response.headers['Cache-Control'] = 'no-store'
    if re.fullmatch(r'[0-9]{4}-(0[1-9]|1[0-2])', month) is None or month[:4] == '0000':
        raise HTTPException(status_code=422, detail='Месяц указывается в формате ГГГГ-ММ')
    organization, department = organization.strip(), department.strip()
    if not organization or not department:
        raise HTTPException(status_code=422, detail='Выберите организацию и подразделение')

    now = moscow_now()
    first_of_month = now.replace(day=1, hour=5, minute=0, second=0, microsecond=0)
    if now < first_of_month:
        first_of_month = first_of_month - timedelta(days=1)
    if month >= first_of_month.strftime('%Y-%m'):
        response.status_code = 409
        return {'period': month, 'organization': organization, 'department': department,
                'status': 'BLOCKED', 'issues': [{'code': 'PERIOD_NOT_CLOSED'}], 'rows': []}

    try:
        report = load_report(month, organization, department)
    except ValueError:
        raise HTTPException(status_code=404, detail='Организация или подразделение не найдены') from None
    except Exception:
        logger.exception('Ошибка расчёта производственного отчёта за %s', month)
        raise HTTPException(status_code=503, detail='MES не удалось сформировать отчёт') from None

    verified = report.get('attendance_1c_verified') is True
    ready = report['status'] == 'READY' and verified
    codes = {issue['code'] for issue in report['issues']}
    if report['status'] == 'READY' and not verified:
        codes.add('ERP_ATTENDANCE_NOT_VERIFIED')
    if not ready:
        response.status_code = 409
    result = {
        'period': report['period'],
        'organization': report['organization'],
        'department': report['department'],
        'department_id': report.get('department_id'),
        'status': 'READY' if ready else 'BLOCKED',
        'attendance_1c_verified': verified,
        'issues': [{'code': code} for code in sorted(codes)],
        'average_clean_percent': None,
        'rows': [],
    }
    if ready:
        fields = ('fio', 'professions', 'norm_hours', 'tabular_hours', 'clean_percent')
        result['rows'] = [{field: row[field] for field in fields} for row in report['rows']]
        result['average_clean_percent'] = report['average_clean_percent']
    return result


@router.get('/monthly-source', dependencies=[Depends(require_report_token)])
def monthly_source(response: Response, period: str = Query(min_length=7, max_length=7)):
    if re.fullmatch(r'[0-9]{4}-(0[1-9]|1[0-2])', period) is None or period < '2000-01':
        raise HTTPException(status_code=422, detail='MES_INVALID_PERIOD')

    now = moscow_now()
    cutoff = now.replace(day=1, hour=5, minute=0, second=0, microsecond=0)
    if now < cutoff:
        cutoff -= timedelta(days=1)
    if period >= cutoff.strftime('%Y-%m'):
        raise HTTPException(status_code=409, detail='MES_PERIOD_NOT_CLOSED')

    try:
        from monthly_source import load_monthly_source

        result = load_monthly_source(period, now.date())
    except Exception as error:
        logger.error('MES monthly source failed for %s (%s)', period, type(error).__name__)
        raise HTTPException(status_code=503, detail='MES_MONTHLY_SOURCE_UNAVAILABLE') from None
    response.headers['Cache-Control'] = 'no-store'
    return result
