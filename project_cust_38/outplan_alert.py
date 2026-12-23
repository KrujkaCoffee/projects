import argparse
import io
import json
import logging
import math
import pickle
import pickletools
import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from threading import Thread
from uuid import UUID

from . import Constants


MIN_EXCESS_PERCENT = 4.0

ERP_MIN_WAGE_UNITS = {'минзаработнплат', 'минимальнаязаработнаяплата'}

OPCODES = set('''PROTO FRAME EMPTY_LIST EMPTY_DICT EMPTY_TUPLE MEMOIZE MARK NONE
    NEWTRUE NEWFALSE BININT BININT1 BININT2 LONG1 LONG4 BINFLOAT SHORT_BINUNICODE
    BINUNICODE BINUNICODE8 SHORT_BINBYTES BINBYTES BINBYTES8 BINGET LONG_BINGET
    BINPUT LONG_BINPUT SETITEM SETITEMS APPEND APPENDS TUPLE TUPLE1 TUPLE2 TUPLE3 STOP'''.split())


STAGE_NAMES = {
    'пл_заг.Нчас_заг': 'Заготовка',
    'пл_мех.Нчас_мехобр': 'Мехобработка',
    'пл_сб.Нчас_слсб': 'Слесарно-сборочные',
    'пл_сб.Нчас_св': 'Сварка',
    'пл_сб.Нчас_зач': 'Зачистка',
    'пл_отк.Нчас_контр': 'ОТК',
    'пл_покр.Нчас_покр': 'Покрытие',
    'пл_компл.Нчас_упаковки': 'Упаковка',
    'plan.Нчас_вспом': 'Вспомогательные',
}


class __RouteUnpickler(pickle.Unpickler):
    def find_class(self, module, name):
        raise pickle.UnpicklingError('РС содержит объект класса')

    def persistent_load(self, pid):
        raise pickle.UnpicklingError('РС содержит внешнюю ссылку')


def __load_route(blob):
    if not blob or len(blob) > 20_000_000:
        raise ValueError('РС пустая или превышает лимит размера в 20 МБ')
    blob = bytes(blob)
    if any(op.name not in OPCODES for op, _, _ in pickletools.genops(blob)):
        raise ValueError('РС содержит неподдерживаемые типы')
    route = __RouteUnpickler(io.BytesIO(blob)).load()
    if not isinstance(route, list) or not route:
        raise ValueError('В РС отсутствует корневая ДСЕ')
    return route


def __integer(value):
    return int(value or 0)


def __number(value):
    result = float(value)
    if not math.isfinite(result) or result < 0:
        raise ValueError('Отрицательное или неопределённое число')
    return result


def timestamp(value):
    try:
        return datetime.fromisoformat(str(value))
    except ValueError:
        return None


def __card_date(value):
    value = str(value or '')
    parsed = timestamp('20' + value if len(value) == 8 else value)
    return parsed.date() if parsed else None


def __load_dictionaries(query):
    ops = query('SELECT kod, name, kr_default, kal_pl_podr FROM operacii WHERE poki=0')
    by_code = {row['kod']: row for row in ops}
    by_name = {row['name']: row for row in ops}
    for row in query('''SELECT r.old_name, o.kod FROM operacii_renames r
                       JOIN operacii o ON o.kod=r.kod WHERE o.poki=0'''):
        by_name[row['old_name']] = by_name[by_code[row['kod']]['name']]
    centers = {row['code']: row for row in query('''
        SELECT c."Код" AS code, c.use_in_estimate_plan AS enabled,
               e."Опер_код_для_ткп_стат" AS fallback_operation
        FROM rab_c c JOIN etaps e ON e.s_num=c.etaps_num
        JOIN "Подразделения" u ON u."Подразделение_Key"=c."ref_Подразделения"
        JOIN "СтруктураПредприятия" s ON s."Ref"=c."ref_СтруктураПредприятия"
        WHERE c.poki=0''')}
    stages = set()
    for row in query('''SELECT "Имя" AS tab, "Имя_поля" AS fields
                        FROM podrazdel WHERE poki=0 OR poki IS NULL'''):
        stages.update(f"{row['tab']}.{field}" for field in (row['fields'] or '').split(';') if field)
    return by_name, by_code, centers, stages


def __calculate_card(route, count, dictionaries, report):
    by_name, by_code, centers, stages = dictionaries
    units = __number(count)
    root_count = __number(route[0]['Количество'])
    if not units or not root_count:
        raise ValueError('Нулевое количество по МК или в корне РС')
    result = Counter()
    for node in route:
        for operation in node['Операции']:
            name = operation.get('Опер_наименование') or operation.get('Опер_наименовние')
            code = operation.get('Опер_код')
            center = operation.get('Опер_РЦ_код')
            entry = {
                'dse': node.get('Номерпп'), 'operation': operation.get('Опер_номер'),
                'code': code, 'name': name, 'work_center': center,
            }
            report['operations'].append(entry)
            try:
                policy = centers.get(center)
                if policy is None:
                    raise ValueError('РЦ отсутствует в справочнике Пауэрза')
                if not policy['enabled']:
                    entry.update(status='excluded', reason='РЦ исключён из расчёта плана')
                    continue
                if not name and policy['fallback_operation'] in by_code:
                    code = policy['fallback_operation']
                    name = by_code[code]['name']
                    entry.update(effective_code=code, effective_name=name)
                distribution = by_name.get(name, {}).get('kal_pl_podr')
                if not distribution or code not in by_code:
                    raise ValueError('Отсутствует операция или раскладка kal_pl_podr')
                allocations = []
                for mapping in distribution.split('|'):
                    stage, share = mapping.split('%')
                    if stage not in stages:
                        raise ValueError(f'Неизвестный этап {stage}')
                    allocations.append((stage, __number(share)))
                if not math.isclose(sum(share for _, share in allocations), 100.0, abs_tol=0.01):
                    raise ValueError('Доли этапов не складываются в 100%')
                quantity = __number(node['Количество']) / root_count * units
                piece = __number(operation['Опер_Тшт_ед'])
                setup = __number(operation['Опер_Тпз'])
                piece_batch = piece * quantity
                kr = by_code[code]['kr_default']
                post = 1 / 0.7 if kr == 2 else 1.0
                shift_setup = (math.ceil(piece_batch / 480) - 1) * setup
                entry.update(status='included', quantity=quantity, piece_minutes=piece,
                             batch_piece_minutes=piece_batch, setup_minutes=setup,
                             kr=kr, post_factor=post, allocations=[])
                for index, (stage, share) in enumerate(allocations):
                    repeat_setup = shift_setup if index == 0 else 0.0
                    minutes = (setup + piece_batch * post) * share / 100 + repeat_setup
                    result[stage] += minutes
                    entry['allocations'].append({'stage': stage, 'share_percent': share,
                                                 'repeat_setup_minutes': repeat_setup, 'minutes': minutes})
            except (ValueError, KeyError, TypeError) as error:
                entry.update(status='blocked', reason=str(error))
    return result


def __collect(query, request_id):
    link = '''FROM jur_vnepl j JOIN mk m ON m."Пномер"=j."МК"
        JOIN plan p ON p."Пномер"=m."НомКплан"
        JOIN "пл_оуп" u ON u."НомПл"=p."Пномер"
        JOIN "знпр" z ON z.s_num=u."Пномер_ЗП"'''
    orders = query(f'''SELECT DISTINCT z.s_num AS order_id,z."№ERP" AS pu,z."Год" AS year
                       {link} WHERE j."Пномер"=? AND p.poki=0''', (request_id,))
    if len(orders) != 1:
        raise ValueError('У заявки должна быть одна однозначная связь с ПУ Пауэрза')
    order = orders[0]
    positions = query('''SELECT DISTINCT p."Пномер" AS position_id,p."МК" AS card
        FROM plan p JOIN "пл_оуп" u ON u."НомПл"=p."Пномер"
        WHERE u."Пномер_ЗП"=? AND p.poki=0 ORDER BY position_id''', (order['order_id'],))
    requests = query(f'''SELECT DISTINCT j."Пномер" AS request_id,j."МК" AS base_card,
        j."Номер_нов_мк" AS extra_card,j."Номер_внепланового_наряда" AS direct_work_order,
        j."Статус" AS status,j."Утверждено" AS approval,j.code_category AS category
        {link} WHERE z.s_num=? AND p.poki=0''', (order['order_id'],))
    card_ids = sorted({__integer(row['card']) for row in positions} |
                      {__integer(row['extra_card']) for row in requests})
    marks = ','.join('?' for _ in card_ids)
    cards = {row['card']: row for row in query(f'''SELECT "Пномер" AS card,"НомКплан" AS position_id,
        "Количество" AS quantity,"Тип" AS type,"Дата" AS date,"На_удал" AS retired
        FROM mk WHERE "Пномер" IN ({marks})''', card_ids)}
    extras_on_positions = query('''SELECT DISTINCT m."Пномер" AS card,m."НомКплан" AS position_id,
        m."Тип" AS type FROM mk m JOIN "пл_оуп" u ON u."НомПл"=m."НомКплан"
        WHERE u."Пномер_ЗП"=? AND m."Тип" IN (2,5) ORDER BY card''', (order['order_id'],))
    return order, positions, requests, cards, extras_on_positions


def __calculate(query, request_id, as_of=None):
    order, positions, requests, cards, extras = __collect(query, request_id)
    target = next(row for row in requests if row['request_id'] == request_id)
    target_time = timestamp(target['approval'])
    if target['status'] != 'Принято' or target_time is None:
        raise ValueError('Нужна принятая заявка с датой утверждения')
    available_on = as_of.date() if as_of else target_time.date()
    if available_on < target_time.date():
        raise ValueError('Дата расчёта предшествует утверждению целевой заявки')
    baseline, previous, current = Counter(), Counter(), Counter()
    report = {'order': order, 'request_id': request_id, 'approval': target_time.isoformat(sep=' '),
              'check_card_creation_through': available_on.isoformat(), 'positions': [], 'requests': [],
              'resource_version': 'РС из источника чтения. Версия на дату утверждения не восстановлена.',
              'route_calculation': {'reserve_factor': 1, 'uncertainty_factor': 1, 'cards': []},
              'issues': []}
    dictionaries = __load_dictionaries(query)

    def add_card(card, role, accumulator):
        card_id = card['card']
        entry = {'card': card_id, 'role': role, 'quantity': card['quantity'], 'operations': []}
        report['route_calculation']['cards'].append(entry)
        try:
            routes = query('SELECT data FROM res WHERE "Номер_мк"=?', (card_id,))
            if len(routes) != 1:
                raise ValueError('Ожидается одна ресурсная спецификация')
            result = __calculate_card(__load_route(routes[0]['data']), card['quantity'], dictionaries, entry)
            entry['minutes_by_stage'] = dict(result)
            if any(row['status'] == 'blocked' for row in entry['operations']):
                raise ValueError('Есть операции с неполным расчётом, см. operations')
            accumulator.update(result)
            entry['status'] = 'included'
            return True
        except (ValueError, TypeError, KeyError, AttributeError, pickle.UnpicklingError) as error:
            entry.update(status='blocked', reason=str(error))
            report['issues'].append({'card': card_id, 'reason': str(error)})
            return False

    position_ids = {row['position_id'] for row in positions}
    base_ids = set()
    for row in positions:
        entry = dict(row)
        report['positions'].append(entry)
        card = cards.get(__integer(row['card']))
        if not card or card['type'] != 1 or card['retired'] or card['position_id'] != row['position_id']:
            entry.update(status='blocked', reason='Нет действующей плановой МК позиции')
            report['issues'].append({'position': row['position_id'], 'reason': entry['reason']})
        elif __card_date(card['date']) and __card_date(card['date']) > available_on:
            entry.update(status='blocked', reason='Текущая плановая МК появилась позже среза')
            report['issues'].append({'position': row['position_id'], 'reason': entry['reason']})
        else:
            base_ids.add(card['card'])
            entry['status'] = 'included' if add_card(card, 'plan', baseline) else 'blocked'

    used = set()
    requests.sort(key=lambda row: (timestamp(row['approval']) or datetime.max, row['request_id']))
    for row in requests:
        entry = dict(row, status_in_calculation='excluded')
        report['requests'].append(entry)
        approved = timestamp(row['approval'])
        card_id = __integer(row['extra_card'])
        card = cards.get(card_id)
        if row['status'] != 'Принято':
            reason = 'Статус заявки отличается от «Принято»'
        elif approved is None:
            reason = 'Нет даты утверждения'
        elif (approved, row['request_id']) > (target_time, request_id):
            reason = 'Утверждена после выбранной заявки'
        elif row['category'] == 18 or card_id == row['base_card'] or card_id in base_ids:
            reason = 'Финишный ОТК или ссылка на исходную МК'
        elif card_id in used:
            reason = 'Доп-МК уже учтена по более ранней заявке'
        elif card and (card['type'] not in (2, 5) or card['retired']):
            reason = 'МК другого типа или помечена на удаление'
        elif not card or card['position_id'] not in position_ids:
            reason = 'Доп-МК отсутствует или связана с другим ПУ'
            entry['status_in_calculation'] = 'blocked'
        elif __card_date(card['date']) and __card_date(card['date']) > available_on:
            reason = 'МК создана позже даты готовности расчёта'
            entry['status_in_calculation'] = 'blocked'
        else:
            is_target = row['request_id'] == request_id
            ready = add_card(card, 'current' if is_target else 'previous', current if is_target else previous)
            entry['status_in_calculation'] = 'included' if ready else 'blocked'
            reason = 'Расчёт по РС доп-МК' if ready else 'Проверь расшифровку РС'
            used.add(card_id)
        entry['reason'] = reason
        if entry['status_in_calculation'] == 'blocked' or (
                row['request_id'] == request_id and entry['status_in_calculation'] != 'included'):
            report['issues'].append({'request': row['request_id'], 'reason': reason})
    linked = {__integer(row['extra_card']) for row in requests}
    report['extra_cards_without_request'] = [dict(row, reason='У МК нет связанной заявки')
                                             for row in extras if row['card'] not in linked]
    target_card = __integer(target['extra_card'])
    if target_card:
        report['work_orders_for_reference'] = query('''SELECT "Пномер" AS work_order,
            "Дата" AS created_at,"Распред_дата" AS assigned_at,"Внеплан" AS kind,
            "Опер_колво" AS operation_quantity,"Опер_время" AS operation_minutes,
            "Твремя" AS work_order_minutes,"Норма_времени" AS work_order_norm_minutes
            FROM naryad WHERE "Номер_мк"=? ORDER BY "Пномер"''', (target_card,))
        report['work_orders_usage'] = 'Справочно. Вместо минут нарядов в расчёт входит норма РС доп-МК.'
    return report, baseline, previous, current


def __erp_rows(api, text, ref_kind, ref, action):
    refs = api.Refs_wet(text)
    refs.add_ref(api.Ref_wet('Ссылка', ref_kind, ref))
    code, payload = api.get_wet_request(text=text, refs=refs, lazy_method_huours=0, timeout=(5, 30))
    rows = payload.get('data') if isinstance(payload, dict) else None
    if code != 200 or not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows):
        raise ValueError(f'1С не вернула {action}. Код ответа {code}.')
    return rows


def __erp_ref(value):
    if not value:
        return ''
    guid = UUID(str(value).strip())
    return str(guid) if guid.int else ''


def __erp_unit_key(unit):
    return ''.join(char for char in str(unit).casefold() if char.isalnum())


def __erp_minutes(value, unit, *, legacy_minutes=False):
    key = __erp_unit_key(unit)
    if key in {'мин', 'минута', 'минуты', 'минут', 'нмин', 'нормомин', 'нормоминута', 'нормоминуты',
               'нормоминут', 'челмин', 'человекомин', 'человекоминут', 'человекоминуты',
               'человекоминута'}:
        return __number(value)
    if key in {'ч', 'час', 'часы', 'часов', 'нч', 'нормоч', 'нормочас', 'нормочасы', 'нормочасов',
               'челч', 'челчас', 'человекочас', 'человекочасы', 'человекочасов'}:
        return __number(value) * 60
    if key in ERP_MIN_WAGE_UNITS:
        if legacy_minutes:
            return __number(value)
        raise ValueError(f'Единица 1С {unit!r} (ОКЕИ 560). Для проверенной РС укажи её код '
                         'в Constants.OUTPLAN_ALERT_MINUTE_UNIT_SPECIFICATIONS.')
    raise ValueError(f'Неизвестная единица трудозатрат 1С {unit!r}')


def __erp_mapping(query):
    rows = query('''SELECT g.name AS field,g.etap_name_from_erp_1c AS erp_stage
        FROM group_vid_rab_for_plan g JOIN podrazdel p ON p."Пномер"=g.num_podr
        WHERE (p.poki=0 OR p.poki IS NULL) AND g.composite=0''')
    by_stage = defaultdict(set)
    primary = {row['field'] for row in rows}
    for row in rows:
        for label in (row['erp_stage'] or '').split(';'):
            if label.strip():
                by_stage[label.strip().casefold()].add(row['field'])
    work_refs = query('''SELECT "ref_Key_erp" AS ref,group_for_plan AS field
                         FROM vid_rab_po_dolg WHERE "ref_Key_erp" IS NOT NULL''')
    by_work = defaultdict(set)
    for row in work_refs:
        if row['field'] in primary:
            ref = __erp_ref(row['ref'])
            if ref:
                by_work[ref].add(row['field'])
    return by_stage, by_work


def __read_erp_budget(query, report, api, minute_unit_specs=()):
    order = report['order']
    audit = report['erp'] = {'positions': [], 'labor_rows': [], 'mapping': [],
                             'order_rows': [], 'unmatched_order_rows': [],
                             'revision_scope': 'Текущая версия РС по строке заказа. История изменений не загружается.',
                             'legacy_minute_unit_specifications': sorted(minute_unit_specs)}
    positions = query('''SELECT DISTINCT p."Пномер" AS position_id,z."Ref_Key_py" AS order_ref,
        u."Номенклатура_ЕРП_ref" AS item_ref,u."Количество" AS quantity,
        top."Спецификация_код_ЕРП" AS expected_code,top."Предв_спецификация_ЕРП" AS preliminary_code,
        top."Фдата_зав_спецЕРП" AS finished_on
        FROM plan p JOIN "пл_оуп" u ON u."НомПл"=p."Пномер"
        JOIN "знпр" z ON z.s_num=u."Пномер_ЗП"
        LEFT JOIN "пл_топ" top ON top."НомПл"=p."Пномер"
        WHERE z.s_num=? AND p.poki=0 ORDER BY position_id''', (order['order_id'],))
    audit['positions'] = positions
    expected_positions = {row['position_id'] for row in report['positions']}
    if len(positions) != len(expected_positions) or {row['position_id'] for row in positions} != expected_positions:
        raise ValueError('Неоднозначная связь позиций КПЛ с ПУ')
    order_refs = {__erp_ref(row['order_ref']) for row in positions}
    if len(order_refs) != 1 or '' in order_refs:
        raise ValueError('Не найден однозначный GUID заказа на производство из 1С')
    order_ref = order_refs.pop()
    audit['order_ref'] = order_ref
    rows = __erp_rows(api, '''ВЫБРАТЬ
        Строки.Ссылка.Номер КАК НомерПУ,
        ГОД(Строки.Ссылка.Дата) КАК ГодПУ,
        Строки.Ссылка.Проведен КАК Проведен,
        Строки.Ссылка.ПометкаУдаления КАК ПометкаУдаления,
        Строки.НомерСтроки КАК НомерСтроки,
        Строки.Количество КАК Количество,
        ПРЕДСТАВЛЕНИЕ(УНИКАЛЬНЫЙИДЕНТИФИКАТОР(Строки.Номенклатура.Ссылка)) КАК НоменклатураRef,
        ПРЕДСТАВЛЕНИЕ(УНИКАЛЬНЫЙИДЕНТИФИКАТОР(Строки.Спецификация.Ссылка)) КАК РСRef,
        Строки.Спецификация.Код КАК КодРС
        ИЗ Документ.ЗаказНаПроизводство2_2.Продукция КАК Строки
        ГДЕ Строки.Ссылка = &Ссылка''', 'Документы.ЗаказНаПроизводство2_2', order_ref, 'позиции заказа')
    audit['order_rows'] = rows
    if not rows or any(str(row['НомерПУ']).strip() != str(order['pu']).strip()
                       or __integer(row['ГодПУ']) != __integer(order['year'])
                       or row['Проведен'] is not True or row['ПометкаУдаления'] is not False for row in rows):
        raise ValueError('1С не подтвердила номер, год и проведение заказа')

    specs = {}
    used_lines = set()
    acceptance = timestamp(report['approval'])
    by_stage, by_work = __erp_mapping(query)
    budget = Counter()
    for pos in positions:
        code = str(pos['expected_code'] or '').strip()
        item = __erp_ref(pos['item_ref'])
        quantity = __number(pos['quantity'])
        if not code or not item or not quantity:
            raise ValueError(f"КПЛ {pos['position_id']}: нужны код РС, GUID номенклатуры и количество")
        finished = timestamp(pos['finished_on'])
        if finished and finished.date() > acceptance.date():
            raise ValueError(f"КПЛ {pos['position_id']}: РС {code} завершена позже согласования заявки")
        candidates = [row for row in rows if __erp_ref(row['НоменклатураRef']) == item
                      and str(row['КодРС'] or '').strip() == code
                      and math.isclose(__number(row['Количество']), quantity, abs_tol=1e-8)]
        if len(candidates) != 1 or candidates[0]['НомерСтроки'] in used_lines:
            raise ValueError(f"КПЛ {pos['position_id']}: 1С не подтвердила единственную строку с РС {code} и количеством {quantity:g}")
        line = candidates[0]
        used_lines.add(line['НомерСтроки'])
        spec_ref = __erp_ref(line['РСRef'])
        if not spec_ref:
            raise ValueError(f'У РС {code} нет GUID в заказе')
        if spec_ref not in specs:
            specs[spec_ref] = __erp_specification(api, spec_ref, code, acceptance)
        header, labor = specs[spec_ref]
        scale = quantity / __number(header['БазовоеКоличество'])
        pos.update(erp_line=line['НомерСтроки'], specification_ref=spec_ref,
                   specification=header, budget_quantity=quantity, scale=scale)

        for row in labor:
            entry = dict(row, position_id=pos['position_id'], specification_code=code, status='pending')
            audit['labor_rows'].append(entry)
            try:
                __allocate_erp_row(row, scale, by_stage, by_work, budget, entry,
                                 legacy_minutes=code in minute_unit_specs)
            except (ValueError, KeyError, TypeError) as error:
                entry.update(status='blocked', reason=str(error))
                report['issues'].append({'erp_labor_row': row.get('НомерСтроки'), 'specification': code,
                                         'reason': f'РС {code}. {error}'})
    audit['unmatched_order_rows'] = [row for row in rows if row['НомерСтроки'] not in used_lines]
    if audit['unmatched_order_rows']:
        raise ValueError('Есть строки заказа 1С без однозначной позиции КПЛ. Общий лимит неполный.')
    if sum(budget.values()) <= 0:
        raise ValueError('В РС заказа не найден положительный лимит трудозатрат')
    codes = {str(header['Код']).strip() for header, _ in specs.values()}
    return budget, 'РС 1С ' + ', '.join(sorted(codes))


def __erp_specification(api, ref, code, acceptance):
    meta = __erp_rows(api, '''ВЫБРАТЬ РС.Код КАК Код,РС.Наименование КАК Наименование,
        РС.Статус КАК Статус,РС.ПометкаУдаления КАК ПометкаУдаления,
        РС.ЭтоГруппа КАК ЭтоГруппа,РС.НачалоДействия КАК НачалоДействия,
        РС.КонецДействия КАК КонецДействия,РС.ВерсияДанных КАК ВерсияДанных,
        РС.ОсновноеИзделиеКоличествоУпаковок КАК БазовоеКоличество
        ИЗ Справочник.РесурсныеСпецификации КАК РС ГДЕ РС.Ссылка = &Ссылка''',
        'Справочники.РесурсныеСпецификации', ref, f'карточку РС {code}')
    if len(meta) != 1:
        raise ValueError(f'Не найдена единственная карточка РС {code}')
    header = meta[0]
    if (str(header['Код']).strip() != code or str(header['Статус']).strip() != 'Действует'
            or header['ПометкаУдаления'] is not False or header['ЭтоГруппа'] is not False):
        raise ValueError(f'1С не подтвердила действующую РС {code}')
    for key in ('НачалоДействия', 'КонецДействия'):
        raw = header[key]
        if raw and not timestamp(raw):
            raise ValueError(f'РС {code}: не удалось прочитать {key}')
    start, end = timestamp(header['НачалоДействия']), timestamp(header['КонецДействия'])
    if ((start and start.year > 1 and start.date() > acceptance.date()) or
            (end and end.year > 1 and end.date() < acceptance.date())):
        raise ValueError(f'РС {code}: дата утверждения заявки вне периода действия')
    if not __number(header['БазовоеКоличество']):
        raise ValueError(f'РС {code}: отсутствует базовое количество выпуска')
    labor = __erp_rows(api, '''ВЫБРАТЬ Т.НомерСтроки КАК НомерСтроки,
        Т.Количество КАК Количество,Т.Этап.Наименование КАК Этап,
        Т.ВидРабот.Наименование КАК ВидРабот,
        ПРЕДСТАВЛЕНИЕ(УНИКАЛЬНЫЙИДЕНТИФИКАТОР(Т.ВидРабот.Ссылка)) КАК ВидРаботRef,
        ПРЕДСТАВЛЕНИЕ(Т.ВидРабот.ЕдиницаИзмерения) КАК Единица
        ИЗ Справочник.РесурсныеСпецификации.Трудозатраты КАК Т
        ГДЕ Т.Ссылка.Ссылка = &Ссылка УПОРЯДОЧИТЬ ПО Т.НомерСтроки''',
        'Справочники.РесурсныеСпецификации', ref, f'трудозатраты РС {code}')
    if not labor:
        raise ValueError(f'В РС {code} нет строк трудозатрат')
    if len({row['НомерСтроки'] for row in labor}) != len(labor):
        raise ValueError(f'В РС {code} повторяются номера строк трудозатрат')
    return header, labor


def __allocate_erp_row(row, scale, by_stage, by_work, budget, entry, *, legacy_minutes=False):
    if __number(row['Количество']) == 0:
        entry.update(status='excluded', reason='Нулевой норматив в РС 1С')
        return
    minutes = __erp_minutes(row['Количество'], row['Единица'], legacy_minutes=legacy_minutes) * scale
    if legacy_minutes and __erp_unit_key(row['Единица']) in ERP_MIN_WAGE_UNITS:
        entry['unit_conversion'] = 'ОКЕИ 560 прочитана как минуты МЕС по настройке РС, множитель 1'
    label = str(row['Этап'] or '').strip()
    fields = by_stage.get(label.casefold(), set())
    work_fields = by_work.get(__erp_ref(row['ВидРаботRef']), set())
    entry.update(minutes=minutes, work_type_fields=sorted(work_fields))
    if fields and work_fields and not work_fields.intersection(fields):
        raise ValueError(f'Этап и вид работ 1С указывают на разные группы КПЛ: {label!r}, {row["ВидРабот"]!r}')
    if not fields and len(work_fields) == 1:
        single = next(iter(work_fields))
        candidates = {tuple(sorted(candidate)) for candidate in by_stage.values() if single in candidate}
        if len(candidates) > 1:
            raise ValueError(f'Вид работ {row["ВидРабот"]!r} входит в несколько групп этапов')
        fields = set(next(iter(candidates))) if candidates else work_fields
    if not fields:
        raise ValueError(f'У этапа {label!r} и вида работ {row["ВидРабот"]!r} нет сопоставления с КПЛ')
    group = tuple(sorted(fields))
    entry.update(status='included', mes_fields=list(group), mapping='erp_stage' if label.casefold() in by_stage else 'work_type_ref')
    budget[group] += minutes


def __stage_result(base, before, batch, budget):
    forecast_before = base + before
    forecast = forecast_before + batch
    return {'plan_minutes': base, 'previous_extra_minutes': before, 'request_minutes': batch,
            'budget_minutes': budget, 'forecast_minutes': forecast, 'delta_minutes': forecast - budget,
            'before_percent': 100 * (forecast_before - budget) / budget if budget else None,
            'percent': 100 * (forecast - budget) / budget if budget else None}


def __compare_erp(report, base, before, batch, budget):
    groups = {}
    used = set()
    labels = defaultdict(set)
    for row in report['erp']['labor_rows']:
        if row['status'] == 'included' and str(row['Этап'] or '').strip():
            labels[tuple(row['mes_fields'])].add(str(row['Этап']).strip())
    for fields, minutes in sorted(budget.items()):
        if used.intersection(fields):
            report['issues'].append({'reason': 'Лимиты 1С пересекаются по полям КПЛ', 'mes_fields': list(fields)})
            continue
        used.update(fields)
        name = ' / '.join(sorted(labels[fields])) or ' + '.join(STAGE_NAMES.get(k, k) for k in fields)
        groups['|'.join(fields)] = dict(__stage_result(sum(base[k] for k in fields), sum(before[k] for k in fields),
                                                    sum(batch[k] for k in fields), minutes),
                                        name=name, mes_fields=list(fields))
    report['erp']['mapping'] = [{k: row[k] for k in ('name', 'mes_fields', 'budget_minutes')} for row in groups.values()]
    report['erp']['mes_fields_without_erp_budget'] = {
        key: dict(__stage_result(base[key], before[key], batch[key], 0), name=STAGE_NAMES.get(key, key),
                  reason='В РС 1С нет сопоставленного лимита по этому полю')
        for key in sorted((set(base) | set(before) | set(batch)) - used)
        if base[key] or before[key] or batch[key]
    }
    total = __stage_result(sum(base[k] for k in used), sum(before[k] for k in used), sum(batch[k] for k in used),
                         sum(row['budget_minutes'] for row in groups.values()))
    return groups, total


def __at_threshold(row):
    percent = row['percent']
    return row['request_minutes'] > 0 and percent is not None and (
        percent >= MIN_EXCESS_PERCENT or math.isclose(percent, MIN_EXCESS_PERCENT, rel_tol=0, abs_tol=1e-10))


def __apply_threshold(report):
    eligible = []
    for field, stage in report['stages'].items():
        stage['passes_threshold'] = __at_threshold(stage)
        if stage['passes_threshold']:
            eligible.append(field)
    total = report['total']
    total['passes_threshold'] = __at_threshold(total)
    report['notification'] = {'min_excess_percent': MIN_EXCESS_PERCENT,
                              'qualifying_stages': eligible, 'total_passes': total['passes_threshold'],
                              'eligible': bool(eligible) or total['passes_threshold']}


def __display_number(value):
    return f'{value:,.2f}'.replace(',', ' ').replace('.', ',')


def hours(minutes):
    return __display_number(minutes / 60) + ' н·ч'


def __message_text(report):
    order, overall = report['order'], report['total']
    lines = [f"Превышение плановых трудозатрат · {order['pu']} ({order['year']}) · заявка №{report['request_id']}"]
    for stage, row in report['stages'].items():
        if not row['passes_threshold']:
            continue
        name = row.get('name') or STAGE_NAMES.get(stage, stage)
        lines.append(f"{name} · +{__display_number(row['percent'])}% · лимит {hours(row['budget_minutes'])} · "
                     f"прогноз {hours(row['forecast_minutes'])} · по заявке +{hours(row['request_minutes'])}.")
    lines.extend([
        f"Итого по сопоставленным этапам · {__display_number(overall['percent'])}% · "
        f"лимит {hours(overall['budget_minutes'])} · прогноз {hours(overall['forecast_minutes'])} · "
        f"по заявке +{hours(overall['request_minutes'])}.",
        f"Источник лимита · {report['comparison']['source']}.",
    ])
    return '\n'.join(lines)


def evaluate(query, api, request_id, as_of, minute_unit_specs):
    report, base, before, batch = __calculate(query, request_id, as_of)
    report['mes_full'] = __stage_result(sum(base.values()), sum(before.values()), sum(batch.values()), sum(base.values()))
    report['mes_stages'] = {key: __stage_result(base[key], before[key], batch[key], base[key])
                           for key in sorted(set(base) | set(before) | set(batch))}
    if report['issues']:
        return report
    try:
        budget, label = __read_erp_budget(query, report, api, minute_unit_specs)
        report['comparison'] = {'kind': 'erp_budget', 'source': label}
        report['stages'], report['total'] = __compare_erp(report, base, before, batch, budget)
        if report['total']['budget_minutes'] <= 0 or sum(batch.values()) <= 0:
            report['issues'].append({'reason': 'Нужны положительный лимит и объём целевой заявки'})
    except (KeyError, TypeError, ValueError) as error:
        report['issues'].append({'reason': f'Лимит не рассчитан: {error}'})
    if not report['issues']:
        __apply_threshold(report)
        if report['notification']['eligible']:
            report['message'] = __message_text(report)
    return report


LOGGER = logging.getLogger(__name__)
SEND_TIMEOUT = (5, 20)


@dataclass(frozen=True)
class AlertSettings:
    mode: str
    debug_user_id: int
    prod_chat_id: str
    minute_specs: frozenset[str]


class __Alerts:
    def __init__(self, mode=None):
        from . import Cust_SQLite, api_erp_commands
        from .Cust_config import Config

        self.settings = self.__settings(mode)
        project = Config.project
        self.__sql = Cust_SQLite.custom_request_c
        self.__database = project.db_naryad
        self.__attached = (project.db_kplan, project.db_resxml, project.db_users)
        self.__api = api_erp_commands

    @staticmethod
    def __settings(mode):
        mode = mode or Constants.OUTPLAN_ALERT_MODE
        if mode not in {'off', 'dev', 'prod'}:
            raise ValueError('Допустимые OUTPLAN_ALERT_MODE: off, dev, prod')
        user = Constants.OUTPLAN_ALERT_DEBUG_USER_ID
        if type(user) is not int or user <= 0:
            raise ValueError('OUTPLAN_ALERT_DEBUG_USER_ID должен быть положительным ID пользователя')
        chat = Constants.OUTPLAN_ALERT_PROD_CHAT_ID
        if mode == 'prod' and (not isinstance(chat, str) or not re.fullmatch(r'chat[1-9]\d*', chat)):
            raise ValueError('Для prod требуется OUTPLAN_ALERT_PROD_CHAT_ID в формате chat123')
        return AlertSettings(mode, user, chat if mode == 'prod' else '',
                             Constants.OUTPLAN_ALERT_MINUTE_UNIT_SPECIFICATIONS)

    @staticmethod
    def __encode(value):
        if isinstance(value, (date, datetime)):
            return value.isoformat()
        if isinstance(value, (UUID, Decimal)):
            return str(value)
        raise TypeError(f'Неподдерживаемое значение диагностики: {type(value).__name__}')

    @classmethod
    def __report_json(cls, report):
        return json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False, default=cls.__encode)

    @staticmethod
    def __debug_text(report):
        order = report['order']
        lines = [f"МЕС · диагностика · {order['pu']} ({order['year']}) · заявка №{report['request_id']}",
                 f"{report['comparison']['source']} · порог {MIN_EXCESS_PERCENT:g}%."]
        for row in [*report['stages'].values(), dict(report['total'], name='Итого по сопоставленным этапам')]:
            lines.append(f"{row['name']} · план {hours(row['plan_minutes'])} · "
                         f"прежние допы {hours(row['previous_extra_minutes'])} · "
                         f"заявка {hours(row['request_minutes'])} · лимит {hours(row['budget_minutes'])} · "
                         f"прогноз {hours(row['forecast_minutes'])} · {row['percent']:+.2f}%")
        excluded = report['erp']['mes_fields_without_erp_budget']
        if excluded:
            names = ', '.join(row['name'] for row in excluded.values())
            lines.append(f'Этапы без лимита РС 1С · {names}.')
        previous = [str(row['request_id']) for row in report['requests']
                    if row['status_in_calculation'] == 'included' and row['request_id'] != report['request_id']]
        if previous:
            ids = ', '.join(previous[:12])
            remaining = f' и ещё {len(previous) - 12}' if len(previous) > 12 else ''
            lines.append(f'Учтённые прежние заявки · {ids}{remaining}.')
        ignored = sum(row['status_in_calculation'] != 'included' for row in report['requests'])
        lines.append(f'Заявки вне расчёта · {ignored}. Полный разбор сохранён в журнале МЕС.')
        override = {row['specification_code'] for row in report['erp']['labor_rows'] if row.get('unit_conversion')}
        if override:
            lines.append('ОКЕИ 560 прочитана как минуты МЕС для РС ' + ', '.join(sorted(override)) + '.')
        return '\n'.join(lines)

    def __rows(self, sql, params=(), *, attach=False):
        attached = self.__attached if attach else ()
        rows = self.__sql(self.__database, sql.strip(), list_of_lists_c=[list(params)],
                          attach_dbs=attached, rez_dict=True, debug=False)
        if not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows):
            raise ValueError('Шлюз МЕС не вернул строки запроса')
        return rows

    def __calc_read(self, sql, params=()):
        return self.__rows(sql, params, attach=True)

    def install(self):
        result = self.__sql(self.__database, '''CREATE TABLE IF NOT EXISTS powerz_outplan_alert (
            request_id BIGINT NOT NULL, mode TEXT NOT NULL, approved_at TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'pending', debug_to BIGINT NOT NULL, prod_chat TEXT NOT NULL,
            debug_body TEXT, user_body TEXT, report_json TEXT, debug_id BIGINT, user_id BIGINT,
            in_flight TEXT, error TEXT, PRIMARY KEY (request_id, mode)
        )''', debug=False)
        if result is not True:
            raise ValueError('Шлюз МЕС не подтвердил установку журнала')

    def __approval(self, request_id):
        rows = self.__rows('''SELECT DISTINCT CAST(j."Утверждено" AS TEXT) AS approved_at
            FROM jur_vnepl j JOIN mk m ON m."Пномер"=j."МК" JOIN plan p ON p."Пномер"=m."НомКплан"
            WHERE j."Пномер"=? AND j."Статус"='Принято' AND p.poki=0
              AND COALESCE(j.code_category,0)<>18''', (request_id,), attach=True)
        return rows[0]['approved_at'] if len(rows) == 1 else None

    def register(self, request_id, expected_approval=None):
        approved_at = self.__approval(request_id)
        recorded = timestamp(approved_at)
        if recorded is None or (expected_approval is not None and recorded != timestamp(expected_approval)):
            return False
        self.__rows('''INSERT INTO powerz_outplan_alert(request_id,mode,approved_at,debug_to,prod_chat)
            VALUES (?,?,?,?,?) ON CONFLICT(request_id,mode) DO UPDATE SET
            approved_at=excluded.approved_at, status='pending', debug_to=excluded.debug_to,
            prod_chat=excluded.prod_chat, debug_body=NULL, user_body=NULL, report_json=NULL, error=NULL
            WHERE powerz_outplan_alert.approved_at<>excluded.approved_at
              AND powerz_outplan_alert.status IN ('pending','ready','below_threshold')
              AND powerz_outplan_alert.debug_id IS NULL AND powerz_outplan_alert.user_id IS NULL
            RETURNING request_id''', (request_id, self.settings.mode, approved_at,
                                       self.settings.debug_user_id, self.settings.prod_chat_id))
        return True

    def resume_for_card(self, card_id):
        rows = self.__rows('''SELECT DISTINCT a.request_id,a.approved_at
            FROM mk saved JOIN "пл_оуп" pu_saved ON pu_saved."НомПл"=saved."НомКплан"
            JOIN "пл_оуп" pu_order ON pu_order."Пномер_ЗП"=pu_saved."Пномер_ЗП"
            JOIN mk base_mk ON base_mk."НомКплан"=pu_order."НомПл"
            JOIN jur_vnepl j ON j."МК"=base_mk."Пномер"
            JOIN powerz_outplan_alert a ON a.request_id=j."Пномер"
            WHERE saved."Пномер"=? AND saved."Тип" IN (2,5) AND a.mode=?
              AND a.status IN ('pending','ready') AND j."Статус"='Принято'
            ORDER BY a.approved_at,a.request_id''', (int(card_id), self.settings.mode), attach=True)
        for row in rows:
            self.process(row['request_id'])

    def journal(self, request_id):
        rows = self.__rows('SELECT * FROM powerz_outplan_alert WHERE request_id=? AND mode=?',
                           (request_id, self.settings.mode))
        return rows[0] if rows else None

    def preview(self, request_id):
        try:
            return evaluate(self.__calc_read, self.__api, request_id, datetime.now(), self.settings.minute_specs)
        except Exception as error:
            reason = str(error) if type(error) is ValueError else type(error).__name__
            return {'request_id': request_id, 'issues': [{'reason': reason}]}

    def process(self, request_id):
        row = self.journal(request_id)
        if not row or row['status'] not in {'pending', 'ready'} or self.__approval(request_id) != row['approved_at']:
            return
        status = row['status']
        if status == 'pending':
            report = self.preview(request_id)
            diagnostic = body = None
            status = 'pending'
            if not report['issues']:
                status = 'below_threshold'
                if report['notification']['eligible']:
                    status, body = 'ready', report['message']
                    if row['mode'] == 'dev':
                        diagnostic = self.__debug_text(report)
            saved = self.__rows('''UPDATE powerz_outplan_alert SET status=?,report_json=?,debug_body=?,user_body=?
                WHERE request_id=? AND mode=? AND approved_at=? AND status='pending' RETURNING request_id''',
                (status, self.__report_json(report), diagnostic, body, request_id, row['mode'], row['approved_at']))
            if not saved:
                return
        if status == 'ready':
            self.__deliver(request_id, row['mode'])

    def export(self, report, destination):
        destination.write_text(self.__report_json(report) + '\n', encoding='utf-8')

    def describe(self, report):
        if report['issues']:
            return '\n'.join(issue['reason'] for issue in report['issues'])
        if report['notification']['eligible']:
            return '\n\n'.join((self.__debug_text(report), report['message']))
        return f'Порог {MIN_EXCESS_PERCENT:g}% не достигнут.'

    def __deliver(self, request_id, mode):
        from .Cust_b24 import B24Sender

        sender = B24Sender()
        for purpose in (('debug', 'user') if mode == 'dev' else ('user',)):
            id_field = {'debug': 'debug_id', 'user': 'user_id'}[purpose]
            rows = self.__rows(f'''UPDATE powerz_outplan_alert SET status='sending', in_flight=?
                WHERE request_id=? AND mode=? AND status='ready' AND {id_field} IS NULL
                  AND prod_chat=?
                  AND EXISTS (SELECT 1 FROM jur_vnepl j WHERE j."Пномер"=powerz_outplan_alert.request_id
                    AND j."Статус"='Принято' AND COALESCE(j.code_category,0)<>18
                    AND CAST(j."Утверждено" AS TEXT)=powerz_outplan_alert.approved_at)
                RETURNING debug_to,prod_chat,debug_body,user_body''',
                (purpose, request_id, mode, self.settings.prod_chat_id))
            if not rows:
                current = self.journal(request_id)
                if purpose == 'debug' and current and current['debug_id']:
                    continue
                return
            row = rows[0]
            try:
                if mode == 'dev':
                    message_id = sender.send_msg_to_user(row['debug_to'], row[f'{purpose}_body'], timeout=SEND_TIMEOUT)
                else:
                    message_id = sender.send_msg_by_chat_id(row['prod_chat'], row['user_body'], timeout=SEND_TIMEOUT)
                if type(message_id) is not int or message_id <= 0:
                    raise ValueError('Битрикс24 не подтвердил ID сообщения')
            except Exception as error:
                self.__rows('''UPDATE powerz_outplan_alert SET status='unconfirmed', error=?
                    WHERE request_id=? AND mode=? AND status='sending' AND in_flight=? RETURNING request_id''',
                    (type(error).__name__, request_id, mode, purpose))
                LOGGER.warning('Доставка %s по заявке %s требует сверки в Битрикс24', purpose, request_id)
                return
            status = 'ready' if purpose == 'debug' else 'sent'
            self.__rows(f'''UPDATE powerz_outplan_alert SET {id_field}=?, status=?, in_flight=NULL
                WHERE request_id=? AND mode=? AND status='sending' AND in_flight=? RETURNING request_id''',
                (message_id, status, request_id, mode, purpose))


def __run_action(action, identifier):
    try:
        action(identifier)
    except Exception as error:
        LOGGER.error('Пауэрз · уведомления о внеплане · %s · %s', identifier, type(error).__name__)


def __start_action(action, identifier):
    Thread(target=__run_action, args=(action, identifier), name='powerz-outplan-alert', daemon=False).start()


def on_approval(row):
    if not isinstance(row, dict) or row.get('Статус') != 'Принято' or not row.get('Утверждено') or row.get('code_category') == 18:
        return
    request_id = row['Пномер']

    def register_and_process(identifier):
        alerts = __Alerts()
        if alerts.settings.mode != 'off' and alerts.register(identifier, row['Утверждено']):
            __start_action(alerts.process, identifier)

    __run_action(register_and_process, request_id)


def on_card_saved(card_id):
    if not card_id:
        return

    def resume(identifier):
        alerts = __Alerts()
        if alerts.settings.mode != 'off':
            __start_action(alerts.resume_for_card, identifier)

    __run_action(resume, card_id)


def main(argv=None):
    parser = argparse.ArgumentParser(description='Уведомления Пауэрза по согласованному внеплану')
    parser.add_argument('--mode', choices=('dev',), help='Режим dev для этого запуска')
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument('--install', action='store_true', help='Создать журнал через шлюз МЕС')
    action.add_argument('--request', type=int, help='Проверить принятую заявку')
    parser.add_argument('--send', action='store_true', help='Отправить пару сообщений в dev')
    parser.add_argument('--retry', action='store_true', help='Продолжить уже зарегистрированный расчёт')
    parser.add_argument('--journal', action='store_true', help='Выгрузить сохранённый разбор и результат доставки')
    args = parser.parse_args(argv)
    if sum((args.send, args.retry, args.journal)) > 1 or (args.install and (args.send or args.retry or args.journal)):
        parser.error('--send, --retry и --journal используются по одному с --request')
    alerts = __Alerts(args.mode)
    if args.install:
        alerts.install()
        print('Журнал уведомлений МЕС готов.')
        return
    if args.send and alerts.settings.mode != 'dev':
        parser.error('Для ручной отправки добавь --mode dev')
    if (args.retry or args.journal) and alerts.settings.mode == 'off':
        parser.error('Для работы с пилотным журналом добавь --mode dev')
    if args.retry or (args.send and alerts.register(args.request)):
        alerts.process(args.request)
    if args.send or args.retry or args.journal:
        report = alerts.journal(args.request)
        if not report:
            print('Заявка отсутствует в журнале выбранного режима.')
            return
        report['calculation'] = json.loads(report.pop('report_json') or 'null')
        print(f"Статус {report['status']}, ID разбора {report['debug_id']}, ID уведомления {report['user_id']}")
        suffix = alerts.settings.mode
    else:
        report = alerts.preview(args.request)
        print(alerts.describe(report))
        suffix = 'preview'
    destination = Path(f'outplan_{args.request}_{suffix}.json')
    alerts.export(report, destination)
    print(destination.resolve())


if __name__ == '__main__':
    main()
