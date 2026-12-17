import hmac
import logging
import math
import os
import re
from collections import Counter, defaultdict
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer


router = APIRouter(prefix='/api/v1/production-reports', tags=['production-reports'])
service_token = HTTPBearer(auto_error=False)
logger = logging.getLogger(__name__)
MOSCOW = timezone(timedelta(hours=3))


def require_report_token(credentials: HTTPAuthorizationCredentials | None = Depends(service_token)):
    token = os.environ.get('MES_PRODUCTION_REPORTS_TOKEN', '').strip()
    # if not token:
    #     raise HTTPException(status_code=503, detail='MES_REPORT_TOKEN_NOT_CONFIGURED')
    # if credentials is None or not hmac.compare_digest(token.encode(), credentials.credentials.encode()):
    #     raise HTTPException(status_code=401, detail='MES_REPORT_AUTH_REQUIRED', headers={'WWW-Authenticate': 'Bearer'})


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


WORKDAY_START = time(5)
MISSING_REF = "00000000-0000-0000-0000-000000000000"


def display_text(value):
    return " ".join((value or "").split())


def reference(value):
    value = str(value).strip().lower() if value is not None else ""
    return value if value and value != MISSING_REF else None


def finite_number(value):
    return type(value) in (int, float) and math.isfinite(value) and value >= 0


def period_bounds(period):
    try:
        start = date.fromisoformat(f"{period}-01")
        if start.isoformat()[:7] != period:
            raise ValueError(period)
    except ValueError:
        raise ValueError("Месяц должен быть в формате ГГГГ-ММ") from None
    next_month = date(start.year + (start.month == 12), start.month % 12 + 1, 1)
    return start, next_month


def get_scope(users, naryad):
    organizations = [
        {"poki": row["poki"], "name": row["Имя"], "organization_key": reference(row["Организация_Key"])}
        for row in naryad.execute('SELECT poki, "Имя", "Организация_Key" FROM places ORDER BY poki, "Имя"')
    ]
    departments = [
        {"poki": row["Организация_poki"], "department_key": reference(row["Подразделение_Key"]),
         "name": row["Наименование"], "deleted": row["for_deletion"] == 1}
        for row in users.execute("""
            SELECT "Организация_poki", "Подразделение_Key", "Наименование", "for_deletion"
            FROM "Подразделения"
            ORDER BY "Организация_poki", "Наименование", "Подразделение_Key"
        """)
        if reference(row["Подразделение_Key"])
    ]
    return organizations, departments


def get_assignments(users, first, after, scope_by_key, problems):
    events = defaultdict(dict)
    rows = users.execute("""
        SELECT h."ФизическоеЛицо_Key" AS person_id, h."Сотрудник_Key" AS contract_id,
               h."Организация_Key" AS organization_key, h."Подразделение_Key" AS department_key,
               h."Период" AS period, h."Событие" AS event, j."Наименование" AS profession
        FROM "КадроваяИстория" h
        LEFT JOIN "Должности" j ON j."Ref_Key" = h."Должность_Key"
          AND j."Организация_Key" = h."Организация_Key"
          AND j."Подразделение_Key" = h."Подразделение_Key"
        WHERE h."Событие" <> 'Неподтвержденные данные'
        ORDER BY h."Период", h.id
    """)
    for row in rows:
        raw_date = str(row["period"] or "")[:10]
        try:
            day = date.fromisoformat(raw_date)
            if day.isoformat() != raw_date:
                raise ValueError(raw_date)
        except ValueError:
            problems["INVALID_PERSONNEL_DATE"] += 1
            continue
        if day >= after:
            continue
        person, contract = reference(row["person_id"]), reference(row["contract_id"])
        if not person or not contract:
            if day >= first:
                problems["MISSING_PERSONNEL_REFERENCE"] += 1
            continue
        organization_key = reference(row["organization_key"])
        profession = display_text(row["profession"])
        events[person, contract][day] = {
            "contract_id": contract,
            "poki": scope_by_key.get(organization_key),
            "department_key": reference(row["department_key"]),
            "profession": profession if profession not in ("", "-", "+") else None,
            "event": row["event"],
        }

    assignments = defaultdict(list)
    for (person, _contract), daily in sorted(events.items()):
        changes = sorted(daily.items())
        for index, (day, assignment) in enumerate(changes):
            end = min(after, changes[index + 1][0]) if index + 1 < len(changes) else after
            if assignment["event"] == "Увольнение":
                end = min(end, day + timedelta(days=1))
            begin = max(first, day)
            if begin >= end:
                continue
            assignments[person].append({
                **assignment,
                "from": begin.isoformat(),
                "to_exclusive": end.isoformat(),
            })
            if assignment["poki"] is None or not assignment["department_key"] or not assignment["profession"]:
                problems["INCOMPLETE_PERSONNEL_ASSIGNMENT"] += 1
    return assignments


def get_employees(users, assignments, organization_names, problems):
    fis = {}
    aliases = defaultdict(set)
    for row in users.execute("""
        SELECT "ФизическоеЛицо_Key", "Наименование", "id_bitrix"
        FROM "ФизическиеЛица" WHERE COALESCE(CAST("ЭтоГруппа" AS INTEGER), 0) = 0
    """):
        person = reference(row["ФизическоеЛицо_Key"])
        if not person:
            continue
        fio = display_text(row["Наименование"])
        if fio:
            aliases[person].add(fio)
        bitrix = row["id_bitrix"]
        fis[person] = (fio, bitrix if type(bitrix) is int and bitrix > 0 else None)

    current = {}
    for row in users.execute("""
        SELECT "Пномер", "ID_ФизЛица", "ФИО", "Компания", "Подразделение", "Должность", "Статус"
        FROM employee ORDER BY "Пномер"
    """):
        person = reference(row["ID_ФизЛица"])
        fio = display_text(row["ФИО"])
        if not person or not fio:
            continue
        aliases[person].add(fio)
        current[person] = {
            "fio": fio,
            "organization": row["Компания"],
            "company": row["Компания"],
            "department": row["Подразделение"],
            "profession": row["Должность"],
            "status": row["Статус"],
        }
    people = []
    for person in sorted(assignments.keys() | current.keys()):
        active = current.get(person)
        if person not in assignments and not (
            active and active["company"] in organization_names and active["status"] == "Работа"
        ):
            continue
        fio, bitrix = fis.get(person, ("", None))
        fio = fio or (active["fio"] if active else "")
        if not fio:
            problems["MISSING_PERSONNEL_NAME"] += 1
        people.append({
            "employee_id": person,
            "fio": fio,
            "bitrix_user_id": bitrix,
            "aliases": sorted(aliases[person]),
            "current": active,
            "assignments": assignments.get(person, []),
        })
    return sorted(people, key=lambda row: (row["fio"].casefold(), row["employee_id"]))


def get_journal(naryad, start, end, problems):
    codes = defaultdict(set)
    for row in naryad.execute('SELECT poki, code, name FROM "коды_веплана_для_наряда"'):
        codes[row["code"]].add((row["poki"], row["name"]))

    groups = {}
    accepted_statuses = Counter()
    seen_orders = {}
    examples = []

    def problem(code, row):
        problems[code] += 1
        if sum(item["code"] == code for item in examples) < 3:
            examples.append({"code": code, "journal_id": row["journal_id"], "order_id": row["order_id"]})

    count = 0
    for row in naryad.execute("""
        SELECT j."Пномер" AS journal_id, j."ФИО" AS fio, j."Дата" AS event_time,
               j."Статус" AS status, j."Номер_наряда" AS order_id, j."Подытог_нормы" AS started_norm,
               n."Пномер" AS existing_order_id, n."Внеплан" AS plan_code,
               n."Подтвержд_вып" AS confirmed, n."Твремя" AS norm_minutes,
               n."Коэфф_сложности" AS complexity, n."Норма_времени" AS astronomical_minutes,
               m."Пномер" AS card_id
        FROM jurnal j
        LEFT JOIN naryad n ON n."Пномер" = j."Номер_наряда"
        LEFT JOIN mk m ON m."Пномер" = n."Номер_мк"
        WHERE SUBSTR(CAST(j."Дата" AS TEXT), 1, 10) >= ? AND SUBSTR(CAST(j."Дата" AS TEXT), 1, 10) <= ?
        ORDER BY j."Дата", j."Пномер"
    """, (start.date().isoformat(), end.date().isoformat())):
        try:
            event_time = row["event_time"]
            stamp = datetime.fromisoformat(event_time)
            if stamp.tzinfo is not None or len(event_time) < 19 or event_time[10] not in (" ", "T"):
                raise ValueError(row["event_time"])
        except (ValueError, TypeError):
            problem("INVALID_JOURNAL_DATE", row)
            continue
        if not start <= stamp < end:
            continue
        count += 1
        if row["existing_order_id"] is None:
            problem("ORDER_NOT_FOUND", row)
            continue
        if row["confirmed"] != 1:
            problems["UNCONFIRMED"] += 1
            continue
        options = codes[row["plan_code"]]
        if len(options) != 1:
            problem("UNKNOWN_PLAN_CODE" if not options else "AMBIGUOUS_PLAN_CODE", row)
            continue
        poki, code = next(iter(options))
        if type(poki) is not int:
            problem("INVALID_ORGANIZATION_CODE", row)
            continue
        if code == "НеподтвержденныйВнеплан":
            problems["UNCONFIRMED_UNPLANNED"] += 1
            continue
        fio = display_text(row["fio"])
        if not fio:
            problem("MISSING_JOURNAL_NAME", row)
            continue
        workday = (stamp - timedelta(hours=WORKDAY_START.hour)).date().isoformat()
        group_key = poki, fio, workday
        if group_key not in groups:
            groups[group_key] = {
                "poki": poki, "fio": fio, "workday": workday, "status_counts": Counter(),
                "closed_order_ids": [], "norm_minutes": 0, "weighted_norm_minutes": 0,
                "astronomical_norm_minutes": 0, "started_norm_minutes": 0,
                "duplicate_order_ids": set(), "invalid_order_ids": set(),
            }
        group = groups[group_key]
        status = str(row["status"] or "")
        if status not in {"Начат", "Приостановлен", "Завершен"}:
            problem("UNKNOWN_JOURNAL_STATUS", row)
        group["status_counts"][status] += 1
        accepted_statuses[status] += 1
        if status == "Начат":
            if finite_number(row["started_norm"]) and math.isfinite(group["started_norm_minutes"] + row["started_norm"]):
                group["started_norm_minutes"] += row["started_norm"]
            else:
                problem("INVALID_STARTED_NORM", row)
        elif status == "Завершен":
            order_id = row["order_id"]
            order_key = poki, fio.casefold().replace("ё", "е"), order_id
            if order_key in seen_orders:
                group["duplicate_order_ids"].add(order_id)
                groups[seen_orders[order_key]]["duplicate_order_ids"].add(order_id)
                problem("DUPLICATE_COMPLETED_ORDER", row)
                continue
            seen_orders[order_key] = group_key
            norm, complexity = row["norm_minutes"], row["complexity"]
            astronomical = row["astronomical_minutes"]
            if row["card_id"] is None or not all(finite_number(value) for value in (norm, complexity, astronomical)):
                group["invalid_order_ids"].add(order_id)
                problem("INVALID_COMPLETED_NORM", row)
                continue
            weighted = norm * complexity
            if not all(math.isfinite(value) for value in (group["norm_minutes"] + norm,
                       group["weighted_norm_minutes"] + weighted, group["astronomical_norm_minutes"] + astronomical)):
                group["invalid_order_ids"].add(order_id)
                problem("INVALID_COMPLETED_NORM", row)
                continue
            group["closed_order_ids"].append(order_id)
            group["norm_minutes"] += norm
            group["weighted_norm_minutes"] += weighted
            group["astronomical_norm_minutes"] += astronomical

    for group in groups.values():
        for key in ("closed_order_ids", "duplicate_order_ids", "invalid_order_ids"):
            group[key] = sorted(group[key])
    return [groups[key] for key in sorted(groups)], count, accepted_statuses, examples


def collect_month(users, naryad, month):
    first, after = period_bounds(month)
    start, end = datetime.combine(first, WORKDAY_START), datetime.combine(after, WORKDAY_START)
    problems = Counter()
    organizations, departments = get_scope(users, naryad)
    scope_by_key = {row["organization_key"]: row["poki"] for row in organizations if row["organization_key"]}
    production_units = naryad.execute("""
        SELECT DISTINCT "Производство" AS organization, "Подразделение" AS department
        FROM dolgn_etap
        WHERE "Производство" IS NOT NULL AND "Подразделение" IS NOT NULL
          AND "Производство" <> '' AND "Подразделение" <> ''
        ORDER BY organization, department
    """)
    if len(scope_by_key) != len(organizations) or len({org["poki"] for org in organizations}) != len(organizations):
        raise RuntimeError("MES_REPORT_ORGANIZATIONS_INVALID")
    assignments = get_assignments(users, first, after, scope_by_key, problems)
    employees = get_employees(users, assignments, {row["name"] for row in organizations}, problems)
    journal, count, statuses, examples = get_journal(naryad, start, end, problems)
    return {
        "schema_version": 1,
        "period": month,
        "window": {"from": start.isoformat(sep=" "), "to_exclusive": end.isoformat(sep=" "),
                   "day_start": WORKDAY_START.isoformat()},
        "organizations": organizations,
        "departments": departments,
        "production_units": production_units,
        "employees": employees,
        "journal_daily": journal,
        "diagnostics": {"journal_rows_in_window": count, "journal_eligible": sum(statuses.values()),
                        "accepted_status_counts": dict(statuses), "problems": dict(problems),
                        "journal_examples": examples},
    }


class ReportSource:
    def __init__(self, CSQ, database):
        self.CSQ = CSQ
        self.database = database

    def execute(self, query, params=()):
        rows = self.CSQ.custom_request_c(
            self.database, query, list_of_lists_c=[list(params)], rez_dict=True, debug=False,
        )
        if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
            raise RuntimeError('MES_REPORT_QUERY_FAILED')
        return [{key: report_source_value(value) for key, value in row.items()} for row in rows]


def report_source_value(value):
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, datetime) and value.utcoffset() is not None:
        value = value.astimezone(MOSCOW).replace(tzinfo=None)
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    if isinstance(value, UUID):
        return str(value)
    return value


@router.get('/monthly-output-input', dependencies=[Depends(require_report_token)])
def monthly_output_input(response: Response, period: str = Query(min_length=7, max_length=7)):
    report_period(period)
    response.headers['Cache-Control'] = 'no-store'
    try:
        from project_cust_38 import Cust_SQLite as CSQ

        users = ReportSource(CSQ, CSQ.DB_NAMES.db_users)
        orders = ReportSource(CSQ, CSQ.DB_NAMES.db_naryad)
        return collect_month(users, orders, period)
    except Exception as error:
        logger.error('MES report input failed for %s (%s)', period, type(error).__name__)
        raise HTTPException(status_code=503, detail='MES_REPORT_SOURCE_UNAVAILABLE') from None
