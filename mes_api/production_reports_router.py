import hmac
import logging
import os
import re
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer


router = APIRouter(prefix='/api/v1/production-reports', tags=['production-reports'])
service_token = HTTPBearer(auto_error=False)
logger = logging.getLogger(__name__)
MOSCOW = timezone(timedelta(hours=3))


def require_report_token(credentials: HTTPAuthorizationCredentials | None = Depends(service_token)):
    token = os.environ.get('MES_PRODUCTION_REPORTS_TOKEN', '').strip()
    if not token:
        raise HTTPException(status_code=503, detail='MES_REPORT_TOKEN_NOT_CONFIGURED')
    if credentials is None or not hmac.compare_digest(token.encode(), credentials.credentials.encode()):
        raise HTTPException(status_code=401, detail='MES_REPORT_AUTH_REQUIRED', headers={'WWW-Authenticate': 'Bearer'})


def moscow_now():
    return datetime.now(MOSCOW)


def report_period(period):
    if re.fullmatch(r'20[0-9]{2}-(0[1-9]|1[0-2])', period) is None:
        raise HTTPException(status_code=422, detail='MES_REPORT_PERIOD_INVALID')
    start = datetime.fromisoformat(f'{period}-01T05:00:00').replace(tzinfo=MOSCOW)
    end = (start + timedelta(days=32)).replace(day=1)
    if end > moscow_now():
        raise HTTPException(status_code=409, detail='MES_REPORT_PERIOD_NOT_CLOSED')
    return start.strftime('%Y-%m-%d %H:%M:%S'), end.strftime('%Y-%m-%d %H:%M:%S')


def report_rows(CSQ, sql, params=()):
    rows = CSQ.custom_request_c(CSQ.DB_NAMES.db_naryad, sql, list_of_lists_c=[list(params)], rez_dict=True, debug=False)
    if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
        raise RuntimeError('MES_REPORT_QUERY_FAILED')
    return rows


@router.get('/monthly-source', dependencies=[Depends(require_report_token)])
def monthly_source(response: Response, period: str = Query(min_length=7, max_length=7),
                   after_id: int = Query(default=0, ge=0, le=9223372036854775807),
                   limit: int = Query(default=500, ge=1, le=2000)):
    # The workday in Cust_virbotka starts at 05:00.
    start, end = report_period(period)
    response.headers['Cache-Control'] = 'no-store'
    try:
        from project_cust_38 import Cust_SQLite as CSQ

        # Source projection for Cust_virbotka.list_per_month_new_c.
        # Keep statuses and confirmation flags for an independent audit in Bitrix.
        rows = report_rows(CSQ, '''
            SELECT j."Пномер" AS journal_id, j."Дата" AS work_time, j."ФИО" AS fio,
                   j."Статус" AS status, j."Подытог" AS journal_minutes, j."Подытог_нормы" AS fragment_norm_minutes,
                   n."Пномер" AS order_id, n."Твремя" AS norm_minutes, n."Норма_времени" AS astronomical_minutes,
                   n."Коэфф_сложности" AS complexity, n."Внеплан" AS order_code, n."Подтвержд_вып" AS confirmed,
                   n."Номер_мк" AS card_id, mk."Номер_проекта" AS project_number, mk."НомКплан" AS plan_id
            FROM jurnal j
            INNER JOIN naryad n ON n."Пномер" = j."Номер_наряда"
            INNER JOIN mk ON mk."Пномер" = n."Номер_мк"
            WHERE j."Пномер" > ?
              AND REPLACE(SUBSTR(CAST(j."Дата" AS TEXT), 1, 19), 'T', ' ') >= ?
              AND REPLACE(SUBSTR(CAST(j."Дата" AS TEXT), 1, 19), 'T', ' ') < ?
            ORDER BY j."Пномер"
            LIMIT ?
        ''', (after_id, start, end, limit + 1))
        places = report_rows(CSQ, '''
            SELECT poki, "Имя" AS organization, "Организация_Key" AS organization_ref
            FROM places ORDER BY poki
        ''')
        order_codes = report_rows(CSQ, '''
            SELECT poki, code, name FROM "коды_веплана_для_наряда" ORDER BY poki, code
        ''')
        if not places or not order_codes:
            raise RuntimeError('MES_REPORT_CATALOG_EMPTY')
    except Exception as error:
        logger.error('MES report source failed for %s (%s)', period, type(error).__name__)
        raise HTTPException(status_code=503, detail='MES_REPORT_SOURCE_UNAVAILABLE') from None

    page = rows[:limit]
    return {
        'period': period,
        'window': {'from': start, 'to_exclusive': end},
        'rows': page,
        'next_after_id': page[-1]['journal_id'] if len(rows) > limit else None,
        'organizations': places,
        'order_codes': order_codes,
    }
