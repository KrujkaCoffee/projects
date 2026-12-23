import argparse
import json
import logging
import os
import re
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from threading import Thread
from uuid import UUID

from . import powerz_outplan_calc as calc


LOGGER = logging.getLogger(__name__)
SEND_TIMEOUT = (5, 20)


@dataclass(frozen=True)
class AlertSettings:
    mode: str
    debug_user_id: int
    prod_chat_id: str
    minute_specs: tuple[str, ...]


def __config_path(explicit=None):
    value = explicit or os.environ.get('MES_OUTPLAN_ALERT_CONFIG')
    if value:
        return Path(value)
    from . import Cust_Functions as functions

    setup = functions.scfg('setup')
    return Path(setup) / 'powerz_outplan_alert.json' if setup else None


class __Alerts:
    def __init__(self, path):
        from . import Cust_SQLite, api_erp_commands
        from .Cust_config import Config

        self.__path = path
        self.settings = self.__settings(path)
        project = Config.project
        self.__sql = Cust_SQLite.custom_request_c
        self.__database = project.db_naryad
        self.__attached = (project.db_kplan, project.db_resxml, project.db_users)
        self.__api = api_erp_commands

    @staticmethod
    def __settings(path):
        raw = json.loads(path.read_text(encoding='utf-8-sig')) if path and path.is_file() else {}
        if not isinstance(raw, dict):
            raise ValueError('Ожидается объект JSON с настройками уведомлений')
        mode = raw.get('mode', 'off')
        if mode not in {'off', 'dev', 'prod'}:
            raise ValueError('Допустимые mode: off, dev, prod')
        user = raw.get('debug_user_id', 3076)
        if type(user) is not int or user <= 0:
            raise ValueError('debug_user_id должен быть положительным ID пользователя')
        chat = raw.get('prod_chat_id') or ''
        if mode == 'prod' and (not isinstance(chat, str) or not re.fullmatch(r'chat[1-9]\d*', chat)):
            raise ValueError('Для prod требуется prod_chat_id в формате chat123')
        specs = raw.get('minute_unit_specifications', [])
        if not isinstance(specs, list) or not all(isinstance(s, str) and s.strip() for s in specs):
            raise ValueError('minute_unit_specifications должен быть списком кодов РС')
        return AlertSettings(mode, user, chat if mode == 'prod' else '', tuple(s.strip() for s in specs))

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
                 f"{report['comparison']['source']} · порог {calc.MIN_EXCESS_PERCENT:g}%."]
        for row in [*report['stages'].values(), dict(report['total'], name='Итого по сопоставленным этапам')]:
            lines.append(f"{row['name']} · план {calc.hours(row['plan_minutes'])} · "
                         f"прежние допы {calc.hours(row['previous_extra_minutes'])} · "
                         f"заявка {calc.hours(row['request_minutes'])} · лимит {calc.hours(row['budget_minutes'])} · "
                         f"прогноз {calc.hours(row['forecast_minutes'])} · {row['percent']:+.2f}%")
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
        recorded = calc.timestamp(approved_at)
        if recorded is None or (expected_approval is not None and recorded != calc.timestamp(expected_approval)):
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
            return calc.evaluate(self.__calc_read, self.__api, request_id, datetime.now(), self.settings.minute_specs)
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
        return f'Порог {calc.MIN_EXCESS_PERCENT:g}% не достигнут.'

    def __deliver(self, request_id, mode):
        from .Cust_b24 import B24Sender

        sender = B24Sender()
        for purpose in (('debug', 'user') if mode == 'dev' else ('user',)):
            settings = self.__settings(self.__path)
            if settings.mode != mode:
                return
            id_field = {'debug': 'debug_id', 'user': 'user_id'}[purpose]
            rows = self.__rows(f'''UPDATE powerz_outplan_alert SET status='sending', in_flight=?
                WHERE request_id=? AND mode=? AND status='ready' AND {id_field} IS NULL
                  AND prod_chat=?
                  AND EXISTS (SELECT 1 FROM jur_vnepl j WHERE j."Пномер"=powerz_outplan_alert.request_id
                    AND j."Статус"='Принято' AND COALESCE(j.code_category,0)<>18
                    AND CAST(j."Утверждено" AS TEXT)=powerz_outplan_alert.approved_at)
                RETURNING debug_to,prod_chat,debug_body,user_body''', (purpose, request_id, mode, settings.prod_chat_id))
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
        alerts = __Alerts(__config_path())
        if alerts.settings.mode != 'off' and alerts.register(identifier, row['Утверждено']):
            __start_action(alerts.process, identifier)

    __run_action(register_and_process, request_id)


def on_card_saved(card_id):
    if not card_id:
        return

    def resume(identifier):
        alerts = __Alerts(__config_path())
        if alerts.settings.mode != 'off':
            __start_action(alerts.resume_for_card, identifier)

    __run_action(resume, card_id)


def main(argv=None):
    parser = argparse.ArgumentParser(description='Уведомления Пауэрза по согласованному внеплану')
    parser.add_argument('--config', type=Path)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument('--install', action='store_true', help='Создать журнал через шлюз МЕС')
    action.add_argument('--request', type=int, help='Проверить принятую заявку')
    parser.add_argument('--send', action='store_true', help='Отправить пару сообщений в dev')
    parser.add_argument('--retry', action='store_true', help='Продолжить уже зарегистрированный расчёт')
    parser.add_argument('--journal', action='store_true', help='Выгрузить сохранённый разбор и результат доставки')
    args = parser.parse_args(argv)
    if sum((args.send, args.retry, args.journal)) > 1 or (args.install and (args.send or args.retry or args.journal)):
        parser.error('--send, --retry и --journal используются по одному с --request')
    alerts = __Alerts(__config_path(args.config))
    if args.install:
        alerts.install()
        print('Журнал уведомлений МЕС готов.')
        return
    if args.send and alerts.settings.mode != 'dev':
        parser.error('Ручная отправка новой заявки доступна в режиме dev')
    if (args.retry or args.journal) and alerts.settings.mode == 'off':
        parser.error('Укажи настройки режима dev или prod')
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
    destination = Path(f'powerz_outplan_{args.request}_{suffix}.json')
    alerts.export(report, destination)
    print(destination.resolve())


if __name__ == '__main__':
    main()
