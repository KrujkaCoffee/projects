from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from uuid import UUID

from monthly_journal import collect_month
from monthly_roster import collect as collect_roster


MOSCOW = timezone(timedelta(hours=3))


def source_value(value):
    # Match the SQLite export contract when psycopg returns typed values.
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, datetime) and value.utcoffset() is not None:
        value = value.astimezone(MOSCOW).replace(tzinfo=None)
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    if isinstance(value, UUID):
        return str(value)
    return value


class MonthlySourceDatabase:
    def __init__(self, request, database):
        self.request = request
        self.database = database

    def execute(self, query, params=()):
        # A single parameter set is needed by both CSQ backends.
        rows = self.request(
            self.database, query, list_of_lists_c=[list(params)], rez_dict=True, debug=False,
        )
        if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
            raise RuntimeError("MES_SOURCE_QUERY_FAILED")
        return [{key: source_value(value) for key, value in row.items()} for row in rows]


def validate_scope(mes):
    orgs = mes["organizations"]
    departments = mes["departments"]
    pokis = [row["poki"] for row in orgs]
    refs = [row["organization_key"] for row in orgs if row["organization_key"]]
    dept_keys = [(row["poki"], row["department_key"]) for row in departments]
    if not refs or not departments or len(pokis) != len(set(pokis)) or len(refs) != len(set(refs)):
        raise RuntimeError("MES_ORGANIZATION_CATALOG_INVALID")
    if len(dept_keys) != len(set(dept_keys)):
        raise RuntimeError("MES_DEPARTMENT_CATALOG_INVALID")


def load_monthly_source(period, as_of):
    # Import the database bridge only inside a request, independently of the Viewer.
    from project_cust_38 import Cust_SQLite as CSQ

    users = MonthlySourceDatabase(CSQ.custom_request_c, CSQ.DB_NAMES.db_users)
    orders = MonthlySourceDatabase(CSQ.custom_request_c, CSQ.DB_NAMES.db_naryad)
    mes = collect_month(users, orders, period)
    validate_scope(mes)
    return {"mes": mes, "roster": collect_roster(users, orders, as_of)}
