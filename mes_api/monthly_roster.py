"""Diagnostic roster from local read-only MES snapshots."""

from collections import Counter, defaultdict
from datetime import date
import json
import os
from pathlib import Path
import re
import sqlite3
import sys
import uuid

ACTIVE_EXCLUDED = {"", "увольнение"}
UNCONFIRMED = "Неподтвержденные данные"


def norm(value):
    return " ".join((value or "").casefold().replace("ё", "е").split())


def guid(value):
    try:
        value = uuid.UUID(str(value))
    except (ValueError, TypeError):
        return None
    return str(value) if value.int else None


def source(path):
    resolved = Path(path).resolve(strict=True)
    conn = sqlite3.connect(f"{resolved.as_uri()}?mode=ro&immutable=1", uri=True)
    conn.row_factory = sqlite3.Row
    return conn


def category(role):
    tokens = re.findall(r"[а-яa-z]+", norm(role))
    if any("мастер" in token for token in tokens):
        return "master"
    if any(token.startswith("начальник") for token in tokens):
        if any(token.startswith("производств") for token in tokens):
            return "production_head"
        if any(token.startswith("цех") for token in tokens):
            return "shop_head"
    return None


def rows_for(conn, sql, params=()):
    return [dict(row) for row in conn.execute(sql, params)]


def collect(people_db, naryad_db, as_of):
    people = rows_for(people_db, """
        SELECT "ФизическоеЛицо_Key", "Наименование", "ПометкаУдаления", "ЭтоГруппа", "id_bitrix"
        FROM "ФизическиеЛица"
    """)
    places = rows_for(naryad_db, 'SELECT "Имя", "poki", "Организация_Key" FROM "places"')
    departments = rows_for(people_db, """
        SELECT "Наименование", "Подразделение_Key", "Организация_poki", "for_deletion" FROM "Подразделения"
    """)
    cards = rows_for(people_db, """
        SELECT "Пномер", "ФИО", "Должность", "Подразделение", "Компания", "Статус",
               "ID_ФизЛица", "ДатаИзмененияДолжности", "ВидЗанятости"
        FROM "employee" ORDER BY "Пномер"
    """)
    history = rows_for(people_db, """
        SELECT h.id, h."ФизическоеЛицо_Key", h."Сотрудник_Key", h."Организация_Key",
               h."Подразделение_Key", h."Должность_Key", d."Наименование" AS "Должность",
               h."Период", h."Событие"
        FROM "КадроваяИстория" h
        LEFT JOIN "Должности" d ON d."Ref_Key" = h."Должность_Key"
            AND d."Организация_Key" = h."Организация_Key"
            AND d."Подразделение_Key" = h."Подразделение_Key"
        WHERE substr(CAST(h."Период" AS TEXT), 1, 10) <= ? AND h."Событие" <> ?
        ORDER BY h."Период", h.id
    """, (as_of.isoformat(), UNCONFIRMED))

    by_person = defaultdict(list)
    by_company = defaultdict(list)
    by_scoped_department = defaultdict(list)
    by_scoped_dept_id = defaultdict(list)
    history_latest = {}
    local_latest = {}
    people_names = {}

    for person in people:
        person_id = guid(person["ФизическоеЛицо_Key"])
        if person_id:
            by_person[person_id].append(person)
    for place in places:
        if guid(place["Организация_Key"]):
            by_company[norm(place["Имя"])].append(place)
    for dept in departments:
        poki = dept["Организация_poki"]
        if guid(dept["Подразделение_Key"]):
            by_scoped_department[(poki, norm(dept["Наименование"]))].append(dept)
            by_scoped_dept_id[(poki, guid(dept["Подразделение_Key"]))].append(dept)
    for card in cards:
        changed = card["ДатаИзмененияДолжности"]
        if changed and changed[:10] > as_of.isoformat():
            continue
        physical_id = guid(card["ID_ФизЛица"])
        person_key = physical_id or norm(card["ФИО"])
        if not person_key:
            continue
        key = (person_key, norm(card["Компания"]), norm(card["Должность"]))
        local_latest[key] = card
        if physical_id:
            people_names[physical_id] = card["ФИО"]
    for row in history:
        physical_id, employer_id, org_id = (
            guid(row[field]) for field in ("ФизическоеЛицо_Key", "Сотрудник_Key", "Организация_Key")
        )
        if physical_id and employer_id and org_id:
            history_latest[(physical_id, employer_id, org_id)] = row

    local_candidates = []
    for (person_key, _, _), card in local_latest.items():
        kind = category(card["Должность"])
        status = norm(card["Статус"])
        if not kind or status in ACTIVE_EXCLUDED:
            continue
        physical_id = guid(card["ID_ФизЛица"])
        places = by_company[norm(card["Компания"])]
        place = places[0] if len(places) == 1 else {}
        org_ref = guid(place.get("Организация_Key"))
        poki = place.get("poki")
        matching_depts = by_scoped_department[poki, norm(card["Подразделение"])]
        current_depts = [dept for dept in matching_depts if not dept["for_deletion"]]
        dept_ref_candidates = sorted({guid(dept["Подразделение_Key"]) for dept in current_depts})
        cards_for_physical = by_person.get(physical_id, [])
        valid_bitrix_ids = sorted({
            int(item["id_bitrix"]) for item in cards_for_physical
            if not item["ПометкаУдаления"] and not item["ЭтоГруппа"]
            and str(item["id_bitrix"]).isdigit() and int(item["id_bitrix"]) > 0
        })
        joined = [
            row for (phys, _, org), row in history_latest.items()
            if phys == physical_id and org == org_ref and norm(row["Событие"]) != "увольнение"
        ]
        role_matches = [
            row for row in joined if norm(row["Должность"]) == norm(card["Должность"])
        ]
        scope_matches = [
            row for row in role_matches if guid(row["Подразделение_Key"]) in dept_ref_candidates
        ]
        route_dept_refs = sorted({guid(row["Подразделение_Key"]) for row in scope_matches})
        dept_ref = (route_dept_refs or dept_ref_candidates)[0] if len(route_dept_refs or dept_ref_candidates) == 1 else None
        row = dict(
            category=kind, fio=card["ФИО"], role=card["Должность"], status=card["Статус"],
            employee_number=card["Пномер"], employment=card["ВидЗанятости"],
            physical_ref=physical_id, bitrix_id=valid_bitrix_ids[0] if len(valid_bitrix_ids) == 1 else None,
            org=card["Компания"], org_ref=org_ref, poki=poki, department=card["Подразделение"],
            department_ref=dept_ref, department_ref_candidates=dept_ref_candidates,
            department_deleted_count=sum(bool(dept["for_deletion"]) for dept in matching_depts),
            current_company_hr=[dict(
                employee_ref=guid(item["Сотрудник_Key"]), role=item["Должность"],
                department_ref=guid(item["Подразделение_Key"]), event=item["Событие"], period=item["Период"],
            ) for item in joined],
            has_matching_hr_scope=bool(scope_matches),
        )
        local_candidates.append(row)

    by_org = defaultdict(list)
    for place in [item for all_places in by_company.values() for item in all_places]:
        by_org[guid(place["Организация_Key"])].append(place)
    history_candidates = []
    for (physical_id, employer_id, org_id), row in history_latest.items():
        kind = category(row["Должность"])
        if not kind or norm(row["Событие"]) == "увольнение" or org_id not in by_org:
            continue
        place_options = by_org[org_id]
        place = place_options[0] if len(place_options) == 1 else {}
        poki = place.get("poki")
        dept_id = guid(row["Подразделение_Key"])
        by_id = by_scoped_dept_id[poki, dept_id]
        dept_options = [dept for dept in by_id if not dept["for_deletion"]]
        dept = dept_options[0] if len(dept_options) == 1 else {}
        person_options = by_person[physical_id]
        person = person_options[0] if len(person_options) == 1 else {}
        bitrix_id = person.get("id_bitrix") if not person.get("ПометкаУдаления") and not person.get("ЭтоГруппа") else None
        bitrix_id = int(bitrix_id) if str(bitrix_id).isdigit() and int(bitrix_id) > 0 else None
        history_candidates.append(dict(
            category=kind, fio=person.get("Наименование") or people_names.get(physical_id),
            role=row["Должность"], event=row["Событие"], period=row["Период"], physical_ref=physical_id,
            employee_ref=employer_id, bitrix_id=bitrix_id, physical_deleted=bool(person.get("ПометкаУдаления")),
            org=place.get("Имя"), org_ref=org_id, poki=poki, department=dept.get("Наименование"),
            department_ref=dept_id, department_deleted_count=sum(bool(item["for_deletion"]) for item in by_id),
        ))

    key = lambda item: (item["category"], item["org"] or "", item["department"] or "", item["role"] or "", item["fio"] or "")
    return {
        "as_of": as_of.isoformat(),
        "roster_from_latest_employee": sorted(local_candidates, key=key),
        "roster_from_latest_1c_employment_events": sorted(history_candidates, key=key),
    }


def main():
    if len(sys.argv) != 5:
        raise SystemExit("usage: build_roster.py BD_users.db Naryad.db YYYY-MM-DD output.json")
    with source(sys.argv[1]) as people_db, source(sys.argv[2]) as naryad_db:
        results = collect(people_db, naryad_db, date.fromisoformat(sys.argv[3]))
    path = Path(sys.argv[4])
    os.umask(0o077)
    with path.open("x", encoding="utf-8") as file:
        json.dump(results, file, ensure_ascii=False, indent=2)
    path.chmod(0o600)
    for key, rows in results.items():
        if isinstance(rows, list):
            counts = Counter(item["category"] for item in rows)
            print(key, len(rows), dict(counts))
            print("groups:", dict(Counter((item["category"], item["org"], item["department"]) for item in rows)))
            print("missing bitrix id", sum(item["bitrix_id"] is None for item in rows))


if __name__ == "__main__":
    main()
