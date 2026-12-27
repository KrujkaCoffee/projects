import contextlib
import logging
import os
import builtins
import ipaddress
import subprocess
import socket
import copy
import sys
from datetime import datetime, timedelta #28.10.25
from typing import Any, Callable
import project_cust_38.Cust_dates as CDT
if socket.gethostname() == 'SRV-MES':#"POW-ING22":
    now = datetime.now().strftime('%Y-%m')
    logging.basicConfig(filename=rf'C:\srv_mes\srv_mes\db_logs\Reiting_{now}.log', level=logging.INFO, force=True, encoding='utf-8')
    _orig_print = builtins.print

    def logging_print(*args, **kwargs):
        sep = kwargs.get('sep', ' ')
        end = kwargs.get('end', '\n')
        s = sep.join(map(str, args)) + ('' if end == '' else end)
        logging.getLogger('PRINT').info(s.rstrip('\n'))
        _orig_print(*args, **kwargs)

    builtins.print = logging_print

import typing
import pprint
from dateutil.relativedelta import relativedelta
from collections import defaultdict

if __name__ != '__main__':
    exit()
import requests
import project_cust_38.Cust_Functions as F
import time
import copy
import project_cust_38.report_ci as reports
import project_cust_38.Cust_SQLite as CSQ
import project_cust_38.Cust_Qt as CQT
import project_cust_38.Cust_mes as CMS
# import project_cust_38.nomenklatura as nomen_erp # организовано в отдельной службе по интеграциям 28.10.2025
import project_cust_38.Cust_odata_erp as ERP
import project_cust_38.Cust_config as USRCNF
from PyQt5 import QtWidgets
import project_cust_38.api_erp_commands as APIERP
import project_cust_38.Cust_Excel as CEX
import project_cust_38.cust_pars_common_exel_b24 as GETPLIT
from project_cust_38 import Cust_b24 as CB24
from project_cust_38 import Cust_calendar as CCLD
import user_calendar


CFG_prj = USRCNF.Config.project
CFG = USRCNF.Config
# pyinstaller.exe --onefile main.py

# m = ERP.OrdersComposit()

# Condition=Номенклатура_Key eq guid'a7aeaba7-6da4-11ea-8432-00d861c603dc'
# prices = m.get_response(doc_name=r"InformationRegister_ЦеныНоменклатуры25_RecordType/SliceLast("
#                                 r" Condition=ВидЦены_Key eq guid'0135f909-5b65-11ee-84bf-00d861dd2b4a' and Цена gt 0)",#, Condition=ВидЦены_Key eq guid'0135f909-5b65-11ee-84bf-00d861dd2b4a'
#                                       wet_filtr=f"?$select= Цена, Номенклатура_Key ")#Condition=ВидЦены_Key eq guid'0135f909-5b65-11ee-84bf-00d861dd2b4a'  Номенклатура_Key, Цена
#
# print()
# dict_prices = F.deploy_dict_c(prices,'Номенклатура_Key')
# dict_prices['a7aeaba7-6da4-11ea-8432-00d861c603dc']
# tmp_list = [_ for _ in prices if _['Номенклатура_Key'] == 'a7aeaba7-6da4-11ea-8432-00d861c603dc']

import logging
import traceback
from datetime import datetime, timezone

import requests

logger = logging.getLogger("Reiting")
logger.setLevel(logging.INFO)
CQT.msgbox = logger.info

console_handler = logging.StreamHandler()


class CalendarErpForShedule(CCLD.CalendarErp):
    def __init__(self,
                 start: datetime = datetime(2021, 1, 1, 0, 0, 1),
                 end: datetime = F.now('')):
        super().__init__(start=start, end=end)
        [setattr(_, 'vacation_employees', set()) for _ in self.dict_days.values()]

    def count_work_vacation_days(self,empl_name:str)-> int:
        res = 0
        for day in self.dict_days.values():
            if empl_name in day.vacation_employees:
                if not day.is_holyday:
                    res += 1
        if res:
            #print(f'Для {empl_name} {res} рабочих дней отпуска в рабочих днях')
            pass
        return res

    def count_work_days(self,empl_name:str)-> int:
        lst_types = [_ for _ in CCLD.ErpTypeDay_s.values() if _ not
                                      in [CCLD.ErpTypeDay_s.non_working_day, CCLD.ErpTypeDay_s.holiday]]
        res = 0
        for day in self.dict_days.values():
            if empl_name in day.vacation_employees:
                continue
            if day.type_day not in lst_types:
                continue
            res += 1
        if res:
            #print(f'Для {empl_name} {res} рабочих дней отпуска')
            pass
        return res



class ErrorRequestHandler(logging.Handler):
    def __init__(self):
        super().__init__(level=logging.ERROR)
        self.sender = CB24.B24Sender()

    def emit(self, record: logging.LogRecord) -> None:
        try:
            trace = getattr(record, 'traceback_text', None) or record.exc_text

            if not trace and record.exc_info and record.exc_info[0] is not None:
                trace = "".join(traceback.format_exception(*record.exc_info))
            if not trace:
                trace = record.stack_info or 'Стек исключения не передан в запись лога'
            msg = f"""
{record.getMessage()}
[B]Модуль[/B]:             {record.module}
[B]Ошибка в строке[/B]:    {record.lineno}
[B]Трэйс[/B]:              
{trace}
            """
            self.sender.send_msg_by_chat_id(
                'chat77068',
                msg
            )

        except Exception:
            self.handleError(record)


error_request_handler = ErrorRequestHandler()
logger.addHandler(console_handler)
logger.addHandler(error_request_handler)


@contextlib.contextmanager
def decorated_log(action: str):
    logger.info('\n===' * 30)
    logger.info(f'{action} старт')
    result = {'success': False}
    try:
        yield result
    except Exception as e:
        logger.error(f'[{action}] {type(e).__name__}: {e}', exc_info=True, stack_info=True,
                     extra={'traceback_text': traceback.format_exc()})
        logger.info(f'{action} завершено с ошибкой')
    else:
        result['success'] = True
        logger.info(f'{action} финиш')
    logger.info(('===' * 30) + '\n')


def load_ip_hostnames() -> list[dict]:

    from concurrent.futures import ThreadPoolExecutor, as_completed
    def ping_and_resolve(ip: str):
        """Проверяет, жив ли IP, и пытается получить hostname"""
        try:
            output = subprocess.run(
                ["ping", "-n", "1", "-w", "50", ip],  # Windows: 1 пакет, таймаут 50 мс
                capture_output=True, text=True
            )
            if "TTL=" not in output.stdout:
                return None
            try:
                hostname = socket.gethostbyaddr(ip)[0]
            except socket.herror:
                hostname = None
            return (ip, hostname)
        except Exception:
            return None

    def scan_subnet(subnet: str, max_threads=100):
        """Сканирует один /24 диапазон"""
        net = ipaddress.ip_network(subnet, strict=False)
        results = []
        with ThreadPoolExecutor(max_threads) as executor:
            futures = {executor.submit(ping_and_resolve, str(ip)): ip for ip in net.hosts()}
            for future in as_completed(futures):
                result = future.result()
                if result:
                    results.append(result)
        return results


    # список нужных диапазонов
    subnets = [
        "192.168.14.0/24",
        "192.168.18.0/24",
        "192.168.19.0/24",
        "192.168.20.0/24",
        "192.168.21.0/24",
    ]

    all_devices = []
    with ThreadPoolExecutor(len(subnets)) as executor:  # параллельно сканируем все подсети
        futures = {executor.submit(scan_subnet, subnet): subnet for subnet in subnets}
        for future in as_completed(futures):
            all_devices.extend(future.result())
    rez = []
    # сортируем по IP
    for ip, host in sorted(all_devices, key=lambda x: list(map(int, x[0].split(".")))):
        print(f"{ip:15} -> {host}")
        rez.append({'ip':ip,'host':host})
    return rez

# ++ 28.10.25
class CacheDbByDate(typing.NamedTuple):
    table_name: str
    column_name: str
    delete_after_hours: int
    database: str

class CacheDbByEq(typing.NamedTuple):
    table_name: str
    column_name: str
    value: typing.Any
    database: str

class DbCacheCleaner:
    DB_CREDENTIALS = ( # Описательная часть таблиц, подлежащих очистке по характеристикам
        CacheDbByDate(table_name='odata_lazy_resps', column_name='resp_date', delete_after_hours=24 * 30, database=USRCNF.Config.project.db_files),
        CacheDbByDate(table_name='exchange', column_name='date', delete_after_hours=24 * 120, database=USRCNF.Config.project.db_files),
        CacheDbByEq(table_name='exchange', column_name='is_test', value=1, database=USRCNF.Config.project.db_files),
    )

    @classmethod
    def clean(cls):
        print("[DbCacheCleaner.clean] Чистка устаревшего кэша таблиц начало...")
        for instance in cls.DB_CREDENTIALS:
            match instance:
                case CacheDbByDate(db_cred):
                    date_after = (
                            datetime.now() -
                            timedelta(hours=instance.delete_after_hours)
                    ).strftime('%Y-%m-%d %H:%M:%S')
                    query = f"""DELETE FROM {instance.table_name} 
                        WHERE datetime({date_after!r}) > datetime({instance.column_name})
                    """
                case CacheDbByEq(db_cred):
                    query = f"""DELETE FROM {instance.table_name} 
                        WHERE {instance.column_name} = {instance.value!r}
                    """
                case _:
                    print(f"Неудлось найти соответствие для: {instance}")
                    continue
            print("=" * 40)
            print(f"[DbCacheCleaner.clean] Чистка таблицы: {instance.table_name!r} по колонке: {instance.column_name}")
            result = CSQ.custom_request_c(instance.database, query)
            print(f"[DbCacheCleaner.clean] Статус удаления: {result}")
            print("=" * 40 + "\n")

# -- 28.10.25

## ++ 24.06.2026

@APIERP.ping_http_services_decorator
def fill_worker_history(full_update: bool = False):
    where = ''
    if not full_update:
        result = CSQ.custom_request_c(
            db_users, 'SELECT MAX("Период") AS last_period FROM "КадроваяИстория"',
            rez_dict=True, one=True,
        )
        if not isinstance(result, dict) or 'last_period' not in result:
            logger.warning('Не удалось получить дату кадровой истории')
            return False
        last_period = result['last_period']
        if last_period is not None:
            try:
                dt = datetime.fromisoformat(str(last_period))
            except ValueError:
                logger.warning('Некорректная дата кадровой истории')
                return False
            since = min(dt, datetime.now()) - timedelta(days=62)
            str_date_1c = f"ДАТАВРЕМЯ({since.strftime('%Y, %m, %d, %H, %M, %S')})"
            where = f"ГДЕ КадроваяИсторияСотрудников.Период >= {str_date_1c}"
    query = f"""
    ВЫБРАТЬ
        КадроваяИсторияСотрудников.Период КАК Период,
        УНИКАЛЬНЫЙИДЕНТИФИКАТОР(КадроваяИсторияСотрудников.Сотрудник) КАК Сотрудник_Key,
        УНИКАЛЬНЫЙИДЕНТИФИКАТОР(КадроваяИсторияСотрудников.ГоловнаяОрганизация) КАК ГоловнаяОрганизация,
        УНИКАЛЬНЫЙИДЕНТИФИКАТОР(КадроваяИсторияСотрудников.ФизическоеЛицо) КАК ФизическоеЛицо_Key,
        УНИКАЛЬНЫЙИДЕНТИФИКАТОР(КадроваяИсторияСотрудников.Организация) КАК Организация_Key,
        УНИКАЛЬНЫЙИДЕНТИФИКАТОР(КадроваяИсторияСотрудников.Подразделение) КАК Подразделение_Key,
        УНИКАЛЬНЫЙИДЕНТИФИКАТОР(КадроваяИсторияСотрудников.Должность) КАК Должность_Key,
        КадроваяИсторияСотрудников.ВидСобытия КАК Событие,
        КадроваяИсторияСотрудников.ГоловнойСотрудник КАК ГоловнойСотрудник
    ИЗ
        РегистрСведений.КадроваяИсторияСотрудников КАК КадроваяИсторияСотрудников
    {where}
    """

    code, result_1c = APIERP.get_wet_request(
        text=query,
    )

    fields_for_fill = (
        'ФизическоеЛицо_Key',
        'Должность_Key',
        'Подразделение_Key',
        'Организация_Key',
        'Сотрудник_Key',
        'Событие',
        'Период'
    )
    keys = ','.join(f'"{key}"' for key in fields_for_fill)
    quests = ','.join('?' for _ in fields_for_fill)
    if code != 200 or not isinstance(result_1c, dict) or not isinstance(result_1c.get('data'), list):
        logger.warning('Некорректный ответ 1С по кадровой истории')
        return False

    body = [[item[key] for key in fields_for_fill] for item in result_1c['data']]
    if not body:
        return True

    is_done = CSQ.custom_request_c(
        db_users,
        f'INSERT INTO "КадроваяИстория"({keys}) VALUES({quests}) ON CONFLICT({keys}) DO NOTHING',
        list_of_lists_c=body
    )
    logger.info(f'Получено {len(body)} записей кадровой истории. Статус insert: {is_done}')
    return is_done is not False and is_done is not None


@APIERP.ping_http_services_decorator
def fill_professions():
    current_date = F.now('ДАТАВРЕМЯ(%Y, %m, %d)') #06.07.2026
    query = f"""
ВЫБРАТЬ РАЗЛИЧНЫЕ
    ШтатноеРасписание.Владелец КАК Организация,
    УНИКАЛЬНЫЙИДЕНТИФИКАТОР(
        Должности.Ссылка
    ) КАК Ref_Key,
    Должности.Наименование КАК Наименование,
    Должности.НаименованиеКраткое КАК НаименованиеКраткое,
    ШтатноеРасписание.Подразделение КАК Подразделение,
    УНИКАЛЬНЫЙИДЕНТИФИКАТОР(
        ШтатноеРасписание.Подразделение
    ) КАК Подразделение_Key,
    УНИКАЛЬНЫЙИДЕНТИФИКАТОР(
        ШтатноеРасписание.Владелец
    ) КАК Организация_Key
ИЗ
    Справочник.ШтатноеРасписание КАК ШтатноеРасписание
        ВНУТРЕННЕЕ СОЕДИНЕНИЕ Справочник.Должности КАК Должности
        ПО ШтатноеРасписание.Должность = Должности.Ссылка
ГДЕ
    ШтатноеРасписание.Утверждена = ИСТИНА
	    И ШтатноеРасписание.ДатаУтверждения <= {current_date}
    И ШтатноеРасписание.ПометкаУдаления = ЛОЖЬ
    И Должности.ПометкаУдаления = ЛОЖЬ
    И ШтатноеРасписание.Владелец
        <> ЗНАЧЕНИЕ(Справочник.Организации.ПустаяСсылка)
    И ШтатноеРасписание.Подразделение.ПометкаУдаления = ЛОЖЬ
    И ШтатноеРасписание.ГруппаПозицийПодразделения = ЛОЖЬ
    И ШтатноеРасписание.КоличествоСтавок > 0
СГРУППИРОВАТЬ ПО 
	ШтатноеРасписание.Владелец,
	Должности.Ссылка,
	Должности.Наименование,
	Должности.НаименованиеКраткое,
	ШтатноеРасписание.Подразделение

ОБЪЕДИНИТЬ

ВЫБРАТЬ РАЗЛИЧНЫЕ
    История.Организация,
    УНИКАЛЬНЫЙИДЕНТИФИКАТОР(История.Должность),
    История.Должность.Наименование,
    История.Должность.НаименованиеКраткое,
    История.Подразделение,
    УНИКАЛЬНЫЙИДЕНТИФИКАТОР(История.Подразделение),
    УНИКАЛЬНЫЙИДЕНТИФИКАТОР(История.Организация)
ИЗ
    РегистрСведений.КадроваяИсторияСотрудников КАК История
ГДЕ
    История.Должность <> ЗНАЧЕНИЕ(Справочник.Должности.ПустаяСсылка)
    """
    organization_keys = CSQ.custom_request_c(db_naryad, 'SELECT "Организация_Key" FROM places', one_column=True, hat_c=False)
    if not organization_keys:
        return False
    unique_keys = ('Ref_Key', 'Организация_Key', 'Подразделение_Key')
    update_keys = ('НаименованиеКраткое', 'Наименование')
    fields_for_fill = (*unique_keys, *update_keys)
    code, result_1c = APIERP.get_wet_request(
        text=query,
    )
    if code != 200 or not isinstance(result_1c, dict) or not isinstance(result_1c.get('data'), list):
        logger.warning('Некорректный ответ 1С по должностям')
        return False
    keys = ','.join(f'"{key}"' for key in fields_for_fill)
    unique_keys_str = ','.join(f'"{key}"' for key in unique_keys)
    excluded = ','.join(f'"{key}" = excluded."{key}"' for key in update_keys)
    quests = ','.join('?' for _ in fields_for_fill)

    body = {
        tuple(item[key] for key in unique_keys): [item[key] for key in fields_for_fill]
        for item in result_1c['data'] if item['Организация_Key'] in organization_keys and item['Наименование']
    }
    if not body:
        logger.warning('1С не вернула должности для настроенных организаций')
        return False

    query = f"""
        INSERT INTO "Должности"({keys}) VALUES({quests})
        ON CONFLICT({unique_keys_str})
        DO UPDATE SET {excluded}
    """
    is_done = CSQ.custom_request_c(
        db_users,
        query,
        list_of_lists_c=list(body.values())
    )
    logger.info(f'Обновление таблицы "Должности" статус: {is_done}')
    return is_done is not False and is_done is not None

## -- 24.06.2026


# ++ 02.02.26
class AutoBreaks:
    class NaryadInfo(typing.NamedTuple):
        naryad_id: int
        fio: str
        ref: str
        is_idle: bool
        interval: int | float

    def get_end_date_for_pause(self, **kwargs):
        return datetime.now().replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(seconds=1)

    def pause_group_naryads(self):
        end = self.get_end_date_for_pause()
        dict_employee = CMS.dict_emploee_full(USRCNF.Config.project.db_users)
        started_journals = CMS.find_not_close_groups()
        if started_journals is None:
            raise Exception('Не удалось запросить незаконченные группы. Продолжение невозможно')
        errors = 0
        for group_journal in started_journals:
            try:
                journal_instance = CMS.Jurnal_nar(db_nar=CSQ.DB_NAMES.db_naryad, nom_nar=group_journal.naryad_pk, user=group_journal.fio)
                journal_instance.set_selected_fragment(group_journal.journa_pk)
                if journal_instance.selected_fragment_start_s_num != group_journal.journa_pk:
                    raise Exception(f'Не удалось выбрать начало группового наряда {group_journal.naryad_pk}')
                if journal_instance.selected_fragment_end_s_num is not None:
                    continue
                if F.strtodate(journal_instance.selected_fragment_start_date) >= end:
                    continue
                if not journal_instance.add_new_row(
                    DICT_EMPL_FULL=dict_employee,
                    lbl_abstract_text='',
                    date_time=end.strftime('%Y-%m-%d %H:%M:%S'),
                    state='Приостановлен',
                    primech='Автоматическая постановка на паузу'
                ):
                    raise Exception(f'Не удалось приостановить групповой наряд {group_journal.naryad_pk}')
            except Exception as e:
                errors += 1
                logger.error(
                    f'[Приостановка группового наряда] наряд={group_journal.naryad_pk}, '
                    f'журнал={group_journal.journa_pk}, ФИО={group_journal.fio}: {type(e).__name__}: {e}',
                    exc_info=True, extra={'traceback_text': traceback.format_exc()}
                )
        if errors:
            raise RuntimeError(f'Не удалось приостановить групповые наряды: ошибок {errors} из {len(started_journals)}')

    def pause_single_naryads(self):
        end = self.get_end_date_for_pause()

        dict_employee = CMS.dict_emploee_full(USRCNF.Config.project.db_users)
        query = """
WITH ranked AS (
    SELECT j."ФИО", j."Номер_наряда", j."Дата", j."Пномер", j."Статус",
        ROW_NUMBER() OVER (
            PARTITION BY j."ФИО", j."Номер_наряда"
            ORDER BY DATETIME(j."Дата") DESC, j."Пномер" DESC
        ) AS rn
    FROM jurnal j
)
SELECT r."Номер_наряда", r."Пномер", r."ФИО",
    EXISTS (
        SELECT 1 FROM коды_веплана_для_наряда k
        WHERE k.code = n."Внеплан" AND k.name = 'Простой'
    ) AS is_idle
FROM ranked r
INNER JOIN naryad n ON n."Пномер" = r."Номер_наряда"
WHERE r.rn = 1 AND r."Статус" = 'Начат'
    AND NOT EXISTS (
        SELECT 1 FROM naryad_groups ng
        WHERE ng.id_nar = r."Номер_наряда" AND ng.fio = r."ФИО"
    )
        """
        started_journals = CSQ.custom_request_c(
            CSQ.DB_NAMES.db_naryad,
            CSQ.SqlQuery(sqlite=query, postgres=query.replace('DATETIME(j."Дата")', 'CAST(j."Дата" AS TIMESTAMP)')),
            rez_dict=True
        )
        if not isinstance(started_journals, list):
            raise Exception('Не удалось запросить незаконченные одиночные наряды. Продолжение невозможно')
        errors = 0
        for single_journal in started_journals:
            try:
                journal_instance = CMS.Jurnal_nar(db_nar=CSQ.DB_NAMES.db_naryad, nom_nar=single_journal['Номер_наряда'], user=single_journal['ФИО'])
                journal_instance.rows.sort(key=lambda row: (F.strtodate(row['Дата']), row['Пномер']))
                if not journal_instance.rows or journal_instance.rows[-1]['Пномер'] != single_journal['Пномер']:
                    continue
                journal_instance.set_selected_fragment(single_journal['Пномер'])
                if journal_instance.selected_fragment_start_s_num != single_journal['Пномер']:
                    raise Exception(f'Не удалось выбрать начало наряда {single_journal["Номер_наряда"]}')
                if journal_instance.selected_fragment_end_s_num is not None:
                    continue
                if F.strtodate(journal_instance.selected_fragment_start_date) >= end:
                    continue
                if not journal_instance.add_new_row(
                    DICT_EMPL_FULL=dict_employee,
                    lbl_abstract_text='',
                    date_time=end.strftime('%Y-%m-%d %H:%M:%S'),
                    state='Приостановлен',
                    primech='Автоматическая постановка на паузу',
                    is_idle=single_journal['is_idle']
                ):
                    raise Exception(f'Не удалось приостановить одиночный наряд {single_journal["Номер_наряда"]}')
            except Exception as e:
                errors += 1
                logger.error(
                    f'[Приостановка одиночного наряда] наряд={single_journal.get("Номер_наряда")}, '
                    f'журнал={single_journal.get("Пномер")}, ФИО={single_journal.get("ФИО")}: {type(e).__name__}: {e}',
                    exc_info=True, extra={'traceback_text': traceback.format_exc()}
                )
        if errors:
            raise RuntimeError(f'Не удалось приостановить одиночные наряды: ошибок {errors} из {len(started_journals)}')

    def get_dict_worker_breaks_by_worker_ref(self):
        query_schedules = """
                          SELECT employee_phys_ref, period, schedule, error_margin
                          FROM schedule_break
                          """

        breaks = CSQ.custom_request_c(
            USRCNF.Config.project.db_users,
            query_schedules,
            rez_dict=True
        )
        schedules = {}

        for break_ in breaks:
            schedules.setdefault(break_['employee_phys_ref'], []).append(break_)
        return schedules

    def minutes_diff_hhmm(self, t1: str, t2: str) -> int:
        fmt = "%H:%M"
        a = datetime.strptime(t1, fmt)
        b = datetime.strptime(t2, fmt)
        return int((a - b).total_seconds() // 60)

    def prepare_date(self):
        ago = (datetime.now() - timedelta(days=7)).strftime('%Y-%m-%d')
        result = CMS.get_start_stop_journal_pairs(between_start_datetime=ago)
        dict_employee = CMS.dict_emploee_full(USRCNF.Config.project.db_users)

        idle_codes = CSQ.custom_request_c(
            USRCNF.Config.project.db_naryad,
            f'SELECT code FROM коды_веплана_для_наряда WHERE name = "Простой"',
            one_column=True,
            hat_c=False
        )
        naryads = []
        for segment_journal in result:
            fio_segment = segment_journal['ФИО']
            pk_naryad = segment_journal['Номер_наряда']
            interval = segment_journal['duration_min']
            limit_minutes = 15 * 60
            if interval > limit_minutes:
                print(f'Наряд #{pk_naryad} был проигнорирован т.к. интервал отрезка равен {interval}')
                continue
            if fio_segment not in dict_employee:
                continue
            profile = dict_employee[fio_segment]
            phys_ref = profile['ID_ФизЛица']

            code_vneplan = CSQ.custom_request_c(
                USRCNF.Config.project.db_naryad,
                f'SELECT Внеплан FROM naryad WHERE Пномер = {pk_naryad}',
                one_column=True,
                one=True,
                hat_c=False
            )
            is_idle = code_vneplan in idle_codes
            yield AutoBreaks.NaryadInfo(
                naryad_id=pk_naryad,
                is_idle=is_idle,
                fio=fio_segment,
                ref=phys_ref,
                interval=interval
            )
        return naryads

    def is_intersection_date(self, date_str: str, next_segments: list[dict]):
        date = datetime.strptime(date_str, '%Y-%m-%d %H:%M:%S')

        for next_segment in next_segments:
            start_datetime_str = next_segment['start_dt']
            end_datetime_str = next_segment['end_dt']
            start_datetime = datetime.strptime(start_datetime_str, '%Y-%m-%d %H:%M:%S')

            end_datetime = datetime.strptime(end_datetime_str, '%Y-%m-%d %H:%M:%S')
            if start_datetime <= date <= end_datetime:
                return True
        return False

    def run(self):
        """
        Создание перерывов в нарядах

        case 1 - [07:00-07:15] Если наряд начат вне диапазона перерыва нпр  06:53 и окончил/запаузил в течении перерыва - игнорируем
        case 2 - [07:00-07:15] Начал до перерыва нпр 06:53 и окончил/запаузил в 15:02 - ставим паузу в 07:00 и старт в 07:15 + пересчет подытога в 15:02
        case 3 - [07:00-07:15] Начал до перерыва 24-12-2025 06:53:00 окончил 25-12-2025 07:53:00 - если интервал больше 15 часов - игнорируем
        case 4 - [06:00-06:15] Начал после начала перерыва ( с учетом margin) нпр 06:03 и окончен 15:04
            переносим время старта, на время конца перерыва 6:15 + пересчет подытога по 15:04 (концу отрезка)
        case 5 - [06:00-06:15] Если наряд начат во время перерыва и окончен во время перерыва - игнорируем
        case 6 - [14:30-14:45] Перерыв начался перед окончанием наряда и продолжился после
            например наряд начался в 6:53 окончился в 14:35, сдвигаем концовку до 14:30
        """

        schedules_by_user_ref = self.get_dict_worker_breaks_by_worker_ref()
        dict_employee = CMS.dict_emploee_full(USRCNF.Config.project.db_users)

        naryads = self.prepare_date()
        messages = []

        for item in naryads:
            if item.ref not in schedules_by_user_ref:
                continue
            schedules = copy.deepcopy(schedules_by_user_ref[item.ref])
            used_dates: set[str] = set()
            while schedules:
                schedule = schedules.pop(0)
                journals = CMS.get_start_stop_journal_pairs(
                    num_naryad=item.naryad_id,
                    ex_fio=item.fio,
                    between_start_datetime=(datetime.now() - timedelta(days=7)).strftime('%Y-%m-%d')
                )

                fio_segment = item.fio
                pk_naryad = item.naryad_id
                start_period_hour, end_period_hour = schedule['schedule'].split('-')
                error_margin = schedule.get('error_margin') and 0

                count_segments = len(journals)

                for current_segment, segment_journal in enumerate(journals):
                    end_status = segment_journal['end_status']
                    interval = segment_journal['duration_min']
                    start_datetime_str = segment_journal['start_dt']
                    end_datetime_str = segment_journal['end_dt']
                    used_dates.update((start_datetime_str, end_datetime_str))
                    limit_minutes = 15 * 60
                    if interval > limit_minutes:
                        print(f'Наряд #{pk_naryad} был проигнорирован т.к. интервал отрезка равен {interval}')
                        continue

                    start_datetime = datetime.strptime(start_datetime_str, '%Y-%m-%d %H:%M:%S')
                    start_date_str = datetime.strftime(start_datetime, '%Y-%m-%d')

                    end_datetime = datetime.strptime(end_datetime_str, '%Y-%m-%d %H:%M:%S')
                    end_date_str = datetime.strftime(end_datetime, '%Y-%m-%d')
                    start_journal_pk = segment_journal['start_pnomer']
                    end_journal_pk = segment_journal['end_pnomer']
                    if abs(self.minutes_diff_hhmm(start_period_hour, end_period_hour)) >= interval:
                        continue

                    start_period_datetime = datetime.strptime(f"{start_date_str} {start_period_hour}:00", '%Y-%m-%d %H:%M:%S')
                    start_period_datetime_with_margin = start_period_datetime + timedelta(minutes=error_margin)
                    end_period_datetime = datetime.strptime(f"{end_date_str} {end_period_hour}:00", '%Y-%m-%d %H:%M:%S')
                    end_period_datetime_with_margin = end_period_datetime - timedelta(minutes=error_margin)

                    # Старт до перерыва и находится в промежутке между стартом(с учетом margin) и концом отрезка
                    start_before_condition = start_datetime < start_period_datetime_with_margin and start_period_datetime_with_margin < end_datetime and end_datetime > end_period_datetime_with_margin
                    # Старт после начала перерыва(с учетом margin), не превышающий конец отрезка
                    start_after_condition = start_datetime > start_period_datetime_with_margin and start_datetime < end_period_datetime_with_margin

                    start_before_and_end_after_condition = start_datetime < start_period_datetime_with_margin and start_period_datetime_with_margin < end_datetime and end_datetime < end_period_datetime_with_margin
                    if start_before_condition == False and start_after_condition == False and start_before_and_end_after_condition == False:
                        continue
                    template = {'Наряд': pk_naryad}
                    if start_before_condition:
                        journal = CMS.Jurnal_nar(USRCNF.Config.project.db_naryad, pk_naryad, user=fio_segment)
                        journal.set_selected_fragment(start_journal_pk)

                        schedule_start_datetime_str = f"{start_date_str} {start_period_hour}:00"
                        if schedule_start_datetime_str in used_dates:
                            schedule_start_datetime_str = f"{start_date_str} {start_period_hour}:15"
                        schedule_end_datetime_str = f"{end_date_str} {end_period_hour}:00"
                        if schedule_end_datetime_str in used_dates:
                            schedule_end_datetime_str = f"{end_date_str} {end_period_hour}:15"


                        pk_stop_by_scedule = journal.add_new_row(dict_employee, "", schedule_start_datetime_str, state='Приостановлен', primech='Перерыв начало', is_idle=item.is_idle)
                        used_dates.add(schedule_start_datetime_str)
                        journal.refresh()
                        journal.set_selected_fragment(pk_stop_by_scedule)
                        pk_start_by_schedule = journal.add_new_row(dict_employee, "", schedule_end_datetime_str, state='Начат', primech='Перерыв конец', is_idle=item.is_idle)
                        used_dates.add(schedule_end_datetime_str)

                        journal.refresh()
                        journal.set_selected_fragment(pk_start_by_schedule)
                        journal.update_row(
                            dict_employee,
                            "",
                            journal_id=end_journal_pk,
                            date_time=end_datetime_str,
                            is_idle=item.is_idle,
                            state=end_status
                        )
                        msg = f'Наряд {pk_naryad} создание перерывов Пауза - {schedule_start_datetime_str}; Начало - {schedule_end_datetime_str}'
                        messages.append({**template, 'Инфо': msg})
                        print(msg)
                    if start_after_condition:
                        new_schedule_start_datetime_str = f"{start_date_str} {end_period_hour}:00"
                        if new_schedule_start_datetime_str in used_dates:
                            new_schedule_start_datetime_str = f"{start_date_str} {end_period_hour}:15"

                        if not self.is_intersection_date(new_schedule_start_datetime_str,
                                                                  journals[:current_segment]):
                            logger.info(
                                f'Наряд {pk_naryad} сдвиг концовки пропущен т.к. дата: {new_schedule_start_datetime_str!r} заходит за пределы следующего сегмента')
                            continue
                        journal = CMS.Jurnal_nar(USRCNF.Config.project.db_naryad, pk_naryad, user=fio_segment)
                        journal.update_row(
                            dict_employee,
                            lbl_abstract_text="",
                            journal_id=start_journal_pk,
                            is_idle=item.is_idle,
                            date_time=new_schedule_start_datetime_str,
                        )
                        used_dates.add(new_schedule_start_datetime_str)
                        journal.refresh()
                        journal.set_selected_fragment(start_journal_pk)
                        journal.update_row(
                            dict_employee,
                            lbl_abstract_text="",
                            journal_id=end_journal_pk,
                            is_idle=item.is_idle,
                            state=end_status,
                            date_time=end_datetime_str
                        )

                        msg = f'Наряд {pk_naryad} сдвиг старта было: {start_datetime_str}; стало: {new_schedule_start_datetime_str}'
                        messages.append({**template, 'Инфо': msg})
                        print(msg)
                    if start_before_and_end_after_condition:
                        journal = CMS.Jurnal_nar(USRCNF.Config.project.db_naryad, pk_naryad, user=fio_segment)
                        new_schedule_end_datetime_str = f"{end_date_str} {start_period_hour}:00"
                        if new_schedule_end_datetime_str in used_dates:
                            new_schedule_end_datetime_str = f"{end_date_str} {start_period_hour}:15"

                        if (
                            current_segment + 1 < count_segments
                            and not self.is_intersection_date(new_schedule_end_datetime_str, journals[current_segment + 1:])):
                            logger.info(f'Наряд {pk_naryad} сдвиг концовки пропущен т.к. дата: {new_schedule_end_datetime_str!r} заходит за пределы следующего сегмента')
                            continue



                        journal.update_row(
                            dict_employee,
                            is_idle=item.is_idle,
                            lbl_abstract_text="",
                            journal_id=end_journal_pk,
                            date_time=new_schedule_end_datetime_str,
                        )

                        msg = f'Наряд {pk_naryad} сдвиг концовки было: {end_datetime_str}; стало: {new_schedule_end_datetime_str}'
                        messages.append({**template, 'Инфо': msg})
                        print(msg)
        if messages:
            sender = CB24.B24Sender()
            sender.send_msg_table_by_action(
                action='Корректировки данных',
                title='Автоматически перерывы',
                tbl=messages)


def export_data_for_excel_plan():
    query2 = "SELECT * FROM jurnal;"  # arr = select_SQL(putdb, query2, True)
    F.save_file(r'Z:\Data\for_exel_plan\query2.txt', CSQ.custom_request_c(db_naryad, query2), False)
    query3 = "SELECT naryad.Пномер, naryad.Номер_мк, mk.Номер_проекта, mk.Номер_заказа FROM naryad INNER JOIN mk ON mk.Пномер = naryad.Номер_мк;"  # arr_nar = select_SQL(putdb, query3, True)
    F.save_file(r'Z:\Data\for_exel_plan\query3.txt', CSQ.custom_request_c(db_naryad, query3), False)
    query4 = 'SELECT ФИО, Должность FROM employee WHERE Статус != "Увольнение";'  # arr_emp = select_SQL(putdb_users, query4, True)
    F.save_file(r'Z:\Data\for_exel_plan\query4.txt', CSQ.custom_request_c(db_users, query4), False)
    query5 = "SELECT Номер_проекта, Номер_заказа  FROM mk;"  # arr_mk = select_SQL(putdb_mk, query5, True)
    F.save_file(r'Z:\Data\for_exel_plan\query5.txt', CSQ.custom_request_c(db_naryad, query5), False)


def update_employee_registr_states_from_1c():
    print(f'======= update_employee_registr_states_from_1c =======')
    def get_empl_states():
        data = None

        code, data = APIERP.get_enum('СостоянияСотрудника',erp_base_name='ERP')
        if code == 200:
            return data

    empl_states = get_empl_states()

    if empl_states == None:
        print(f'update_employee_registr_states_from_1c ERROR data')
        return
    set_empl_erp = {_['Ссылка'] for _ in empl_states['data']}
    DICT_EMPLOYEE_REGISTR_STATES = \
        F.deploy_dict_c(CSQ.custom_request_c(db_users, f"""
                SELECT * FROM employee_registr_states;""", rez_dict=True), 'name')
    set_empl = set(DICT_EMPLOYEE_REGISTR_STATES.keys())
    for_add = set_empl_erp - set_empl
    for_del = set_empl - set_empl_erp
    if for_add:
        CSQ.custom_request_c(db_users, f"""INSERT INTO employee_registr_states (name) VALUES (?)""",list_of_lists_c=[[_] for _ in for_add])
        print(f'    INSERT INTO employee_registr_states:')
        print('\n'.join(list(for_add)))
    if for_del:
        print(f'    DELETE FROM employee_registr_states:')
        for item in for_del:
            print(item)
            CSQ.custom_request_c(db_users, f"""DELETE FROM employee_registr_states WHERE name = '{item}';""",)
    print(f'=======END   update_employee_registr_states_from_1c =======')


def plan_it_form_b24():
    SET_UPLOADED_FIELDS = {'НОМЕР',
                           'ТИП',
                           'НАЗВАНИЕ ЗАДАЧИ',
                           'ПП',
                           'ЗАДАЧА',
                           'ОПИСАНИЕ',
                           'КОММЕНТАРИИ',
                           'ПОСТАНВОЩИК',
                           'ПРИОРИТЕТ',
                           'ОТВЕТСТВЕННЫЙ',
                           'ДАТА НАЧАЛА',
                           'В МЕСЯЦЕ',
                           'ДАТА ОКОНЧАНИЯ',
                           'ПРИЛОЖЕНИЕ',
                           'ПРОЦЕНТ ВЫПОЛНЕНИЯ',
                           'ПРОД-НОСТЬ, РАБ. ДН',
                           }

    try:
        bitrix_file_reader = GETPLIT.GetBitrixFiles('34b9c2938b7d2fccaad26e33ac866397')
        data_plan_it = bitrix_file_reader.parse_xlsx_data(sheet_name='Диаграмма Ганта')

        data_plan_it = [{k: v for k, v in _.items() if k in SET_UPLOADED_FIELDS} for _ in data_plan_it]
        name_file = "plan_it_form_b24(gen by reiting).pickle"
        z_path = fr'Z:\Data' + F.sep() + name_file
        F.save_file_pickle(z_path, data_plan_it)
        print(f'План ИТ сохранен в {z_path}')
        F.save_file_pickle(name_file, data_plan_it)
        print(f'План ИТ сохранен в {F.path_to_execut_file_c() + name_file}')
    except:
        print(f'ERROR GetBitrixFiles')


def update_dolgn_etap():
    list_company_dolgh_podr_mes = CSQ.custom_request_c(db_naryad,
                                                      f"""SELECT 
                                                        Должность as Должность, 
                                                        Подразделение as Подразделение, 
                                                        Производство as Компаня 

                                                     FROM dolgn_etap""", rez_dict=True)

    query = f"""
        ВЫБРАТЬ РАЗЛИЧНЫЕ
        КадроваяИсторияСотрудниковСрезПоследних.Должность.Наименование КАК ДолжностьНаименование,
        КадроваяИсторияСотрудниковСрезПоследних.Подразделение.Наименование КАК ПодразделениеНаименование,
        КадроваяИсторияСотрудниковСрезПоследних.Организация.Наименование КАК ОрганизацияНаименование
    ИЗ
        РегистрСведений.КадроваяИсторияСотрудников.СрезПоследних КАК КадроваяИсторияСотрудниковСрезПоследних
    
    УПОРЯДОЧИТЬ ПО
        ДолжностьНаименование,
        ПодразделениеНаименование
        """
    code, data = APIERP.get_wet_request(
        text=query,
    )
    if code != 200:
        logger.warning('Ошибка получения данных из регистра КадроваяИсторияСотрудников.СрезПоследних')
        return
    pairs_dolg_podr = data['data']
    set_pairs_dolg_podr_mes = set([tuple(_.values()) for _ in list_company_dolgh_podr_mes])
    set_pairs_dolg_podr_erp = set([tuple(_.values()) for _ in pairs_dolg_podr])
    delta = set_pairs_dolg_podr_erp - set_pairs_dolg_podr_mes
    if delta:
        CSQ.custom_request_c(db_naryad, f"""INSERT INTO dolgn_etap
                                     (Должность, Подразделение, Производство)
                                     VALUES (?, ?, ?);""", list_of_lists_c=list(delta))
    pass



    dict_podr_etap = F.deploy_dict_c(CSQ.custom_request_c(db_naryad,f"""SELECT places.Имя || "$" || rab_c.empl_Подразделение as Компания$Подразделение, etaps.name as Этап 
            FROM rab_c INNER JOIN 
            etaps ON etaps.s_num == rab_c.etaps_num, 
            places ON places.poki == rab_c.poki 

""",rez_dict=True,attach_dbs=db_users),"Компания$Подразделение")

    list_company_podr_etap_mes = CSQ.custom_request_c(db_naryad,
                                                f"""SELECT Производство || "$" || Подразделение as Компания$Подразделение,  этап, Пномер
                                                 FROM dolgn_etap""",rez_dict=True)

    for item in list_company_podr_etap_mes:
        komp_podr = item['Компания$Подразделение']
        if komp_podr in dict_podr_etap:
            if dict_podr_etap[komp_podr] != item['этап']:
                if item['этап'] != None:
                    print(f"""Не обновлено, dolgn_etap есть несоответствие этапа для {komp_podr} : {dict_podr_etap[komp_podr]} FROM rab_c  != {item['этап']} dolgn_etap""")
                    pass
                else:
                    print(
                        f"""Обновлено несоответствие этапа dolgn_etap ({item['Пномер']}) для {komp_podr} : {dict_podr_etap[komp_podr]} FROM rab_c """)
                    CSQ.custom_request_c(db_naryad,f"""UPDATE dolgn_etap SET (этап) = ("{dict_podr_etap[komp_podr]}") WHERE Пномер == {item['Пномер']}""")

@APIERP.ping_http_services_decorator
def update_vid_rab_from_1c():



    DICT_CTALOGS = {"Новые виды работ": {'Code': '00-000060', 'Description': 'Новые виды работ', 'Ref_Key': 'a99e57e8-4e02-11ed-8469-00d861dd2b4a'},
                    'Келаст': {'Code': '00-000012', 'Description': 'Келаст', 'Ref_Key': '03181fa9-fc30-11e7-80cd-4ccc6a67082d'},
                    'Таткуз': {'Code': '00-000092', 'Description': 'Таткуз', 'Ref_Key': '1ace4f2d-9cfb-11ef-85c2-00d861dd2b4a'},
                    }


    m = ERP.OrdersComposit()

    dict_prices = F.deploy_dict_c(m.get_response(doc_name=r"InformationRegister_РасценкиРаботСотрудников/SliceLast("
                                     r" Condition= Расценка gt 0)",
                                           wet_filtr=f"?$select= ВидРабот_Key, Расценка"), 'ВидРабот_Key')

    prfix = ' or '.join([f"Parent_Key eq guid'{_['Ref_Key']}'" for _ in DICT_CTALOGS.values()])

    list_vid_rab = m.get_response(doc_name='Catalog_ВидыРаботСотрудников',
                                  wet_filtr=f"?$filter= {prfix} &$select=Ref_Key,Description,Parent_Key,DeletionMark")
    dict_catalog = F.deploy_dict_c(DICT_CTALOGS.values(), 'Ref_Key')

    list_mes_vid_rab = CSQ.custom_request_c(db_users, f"SELECT * FROM vid_rab_po_dolg WHERE ref_Key_erp IS NOT NULL",
                                            rez_dict=True)
    dict_mes_vid_rab = F.deploy_dict_c(list_mes_vid_rab, 'ref_Key_erp')
    dict_mes_vid_rab_descr = F.deploy_dict_c(list_mes_vid_rab, 'ERP_name')
    for item in list_vid_rab:

        if item['Ref_Key'] not in dict_mes_vid_rab:
            list_insert = [item['Description'], item['Description'], item['Ref_Key'],
                           dict_catalog[item['Parent_Key']]['Code'], 0, item['DeletionMark']]
            CSQ.custom_request_c(db_users, f"INSERT INTO vid_rab_po_dolg "
                                           f"(Вид_работ,ERP_name,ref_Key_erp,Родитель,Руб_мин,DeletionMark) VALUES "
                                           f" ({CSQ.questions_for_mask(list_insert)})", list_of_lists_c=[list_insert])
        else:
            if dict_mes_vid_rab[item['Ref_Key']]['ERP_name'] != item['Description']:
                CSQ.custom_request_c(db_users, f'UPDATE vid_rab_po_dolg SET '
                                               f' ERP_name = "{item["Description"]}" WHERE ref_Key_erp = "{item["Ref_Key"]}";')
            if dict_mes_vid_rab[item['Ref_Key']]['Родитель'] != dict_catalog[item['Parent_Key']]['Code']:
                CSQ.custom_request_c(db_users, f'UPDATE vid_rab_po_dolg SET '
                                               f' Родитель = "{dict_catalog[item["Parent_Key"]]["Code"]}" WHERE ref_Key_erp = "{item["Ref_Key"]}";')
            if dict_mes_vid_rab_descr[item['Description']]['ref_Key_erp'] != item['Ref_Key']:
                ERP_name =item['Description']
                CSQ.custom_request_c(db_users, f'UPDATE vid_rab_po_dolg SET '
                                               f' ref_Key_erp = "{item["Ref_Key"]}" WHERE ERP_name = "{ERP_name}" and Родитель = "{dict_catalog[item["Parent_Key"]]["Code"]}";')
            if dict_mes_vid_rab[item['Ref_Key']]['DeletionMark'] != item['DeletionMark']:
                CSQ.custom_request_c(db_users, f'UPDATE vid_rab_po_dolg SET '
                                               f' DeletionMark = "{item["DeletionMark"]}" WHERE ref_Key_erp = "{item["Ref_Key"]}";')

            if item['Ref_Key'] in dict_prices:
                if dict_mes_vid_rab[item['Ref_Key']]['Руб_мин'] != dict_prices[item['Ref_Key']]:
                    CSQ.custom_request_c(db_users, f'UPDATE vid_rab_po_dolg SET '
                                                   f' Руб_мин = {dict_prices[item["Ref_Key"]]} WHERE ref_Key_erp = "{item["Ref_Key"]}";')
            else:
                if dict_mes_vid_rab[item['Ref_Key']]['Руб_мин'] != 0:
                    CSQ.custom_request_c(db_users, f'UPDATE vid_rab_po_dolg SET '
                                                   f' Руб_мин = 0 WHERE ref_Key_erp = "{item["Ref_Key"]}";')


@APIERP.ping_http_services_decorator
def update_emploee_to_db_from_1c(write=False):

    print(f'===== {F.now()} UPDATE SPREAD EMPLOYEE========')
    obj = CMS.Emploee_spread_db()
    obj.update_fiz_users()

    print(f'==============================')
    obj = CMS.Emploee_db(F.bdcfg('BD_users'))
    # rezult = obj.update_db(F.bdcfg('Naryad'),False)
    # print(rezult)
    print(f'===== {F.now()} UPDATE EMPLOYEE========')
    print(f'\n')
    obj.update_db(F.bdcfg('Naryad'), write)
    print(f'==============================')

    print(f'\n')
    print(f'\n')


def DEL_update_emploee_to_db(write=False):
    putf = F.tcfg('employee')
    put_db = F.bdcfg('BD_users')
    db_naryad = F.bdcfg('Naryad')
    if F.existence_file_c(putf) == False:
        print(f'Не найден файл employee')
        return
    empolee = F.load_file(putf, ',')
    spis_empolee = []
    for emploer in empolee:
        if emploer[4] == 'Пауэрз':
            spis_empolee.append([emploer[0], emploer[1], emploer[2], emploer[3], emploer[5], emploer[6]])
    if spis_empolee == []:
        print(f'Файл emploee пустой')
        return
    spis_empolee.append(["", "", "", "", "", ""])
    spis_empolee.append(["-", "", "", "-", "-", "-"])
    spis_empolee.append(["+", "", "", "+", "+", "+"])
    # |_| вакант = нет
    # - не нужен = нет
    # + не нужен = есть
    conn, cur = CSQ.connect_bd(put_db)
    spis_tabls = CSQ.get_list_of_tables_c(put_db, conn=conn)
    if 'employee' not in spis_tabls:
        print('employee таблица не найдена')
        frase = """CREATE TABLE employee (
                    Пномер    INTEGER PRIMARY KEY
                      UNIQUE
                      NOT NULL,
                        ФИО       TEXT    NOT NULL,
                    Должность TEXT    NOT NULL,
                    Статус TEXT     DEFAULT []
                            );"""
        CSQ.create_db_sql_c(put_db, frase, conn=conn)
        custom_request_c = """INSERT INTO employee
                                      (ФИО, Должность, Статус)
                                      VALUES (?, ?, ?);"""
        CSQ.custom_request_c(put_db, custom_request_c, list_of_lists_c=[['', '', ''], ['-', '-', ''], ['+', '+', '']],
                             conn=conn)
        print('employee таблица создана')
    print('employee обновление')
    users_db = CSQ.custom_request_c(put_db, '''SELECT * FROM employee WHERE Статус != "Увольнение"''', conn=conn)
    nk_fio = F.num_col_by_name_in_hat_c(users_db, 'ФИО')
    nk_dolg = F.num_col_by_name_in_hat_c(users_db, 'Должность')
    nk_stat = F.num_col_by_name_in_hat_c(users_db, 'Статус')
    nk_pnom = F.num_col_by_name_in_hat_c(users_db, 'Пномер')
    nk_podr = F.num_col_by_name_in_hat_c(users_db, 'Подразделение')
    nk_rejim = F.num_col_by_name_in_hat_c(users_db, 'Режим')
    spis_add = []
    spis_edit = []

    # ================= проверка на увольнение(нет фио в списке)
    for i in range(1, len(users_db)):
        fl_naid = False
        if users_db[i][nk_rejim] == 'Абстракт':
            continue
        for user in spis_empolee:
            fio = ' '.join(user[:3]).strip()
            dolg = user[3].replace('.', '')
            dolg = dolg.replace('  ', ' ')
            if users_db[i][nk_fio] == fio and users_db[i][nk_dolg] == dolg:
                fl_naid = True
                break
        if fl_naid == False:
            if write:
                CSQ.custom_request_c(put_db,
                                     f'''UPDATE employee SET Статус = "Увольнение" WHERE Пномер = {users_db[i][nk_pnom]} ''',
                                     conn=conn)
            print(f'{users_db[i][nk_fio]} {users_db[i][nk_dolg]} уволен')
    # ==================== проверка на устройство(нет фио в бд)
    for user in spis_empolee:
        fio = ' '.join(user[:3]).strip()
        dolg = user[3].replace('.', '')
        dolg = dolg.replace('  ', ' ')
        podr = user[4]
        fl_naid = False
        for user_db in users_db:
            if fio == user_db[nk_fio] and dolg == user_db[nk_dolg] and user_db[nk_stat] == '':
                fl_naid = True
                break
        if fl_naid == False:
            spis_add.append([fio, dolg, '', podr])
            print(f'Добавлен {fio} {dolg} {podr}')

    custom_request_c = """INSERT INTO employee
                              (ФИО, Должность, Статус, Подразделение)
                              VALUES (?, ?, ?, ?);"""
    if write:
        if len(spis_add) > 0:
            CSQ.custom_request_c(put_db, custom_request_c, list_of_lists_c=spis_add, conn=conn)
    # ==================== проверка на режим и подразделение
    for user in spis_empolee:
        fio = ' '.join(user[:3]).strip()
        dolg = user[3].replace('.', '')
        dolg = dolg.replace('  ', ' ')
        podr = user[4]
        regim = user[5]

        for user_db in users_db:
            if user_db[nk_stat] == 'Увольнение' or user_db[nk_rejim] == 'Абстракт':
                continue
            if fio == user_db[nk_fio] and dolg == user_db[nk_dolg] and user_db[nk_stat] == '':
                if write:
                    if podr != user_db[nk_podr]:
                        CSQ.custom_request_c(put_db,
                                             f"""UPDATE employee SET Подразделение = "{podr}"
                                             WHERE Пномер = {user_db[nk_pnom]}""")
                    if regim != user_db[nk_rejim]:
                        CSQ.custom_request_c(put_db,
                                             f"""UPDATE employee SET Режим = "{regim}" 
                                             WHERE Пномер = {user_db[nk_pnom]}""")
                else:
                    if podr != user_db[nk_podr]:
                        spis_edit.append(f'{fio} Подразд. Было {user_db[nk_podr]}     Стало {podr}')
                    if regim != user_db[nk_rejim]:
                        spis_edit.append(f'{fio} Режим. Было {user_db[nk_rejim]}     Стало {regim}')
                break
    if not write:
        print(pprint.pformat(spis_edit))
    CSQ.close_bd(conn)

    if write:
        list_from_empl = CSQ.custom_request_c(put_db,
                                              f"""SELECT DISTINCT Должность, Подразделение, Компания FROM employee WHERE Подразделение != '' and Подразделение not in ("+","-")""",
                                              rez_dict=True)
        list_from_etaps = CSQ.custom_request_c(db_naryad,
                                               f"""SELECT DISTINCT Должность, Подразделение, Производство FROM dolgn_etap """,
                                               rez_dict=True)
        list_add = []
        for item in list_from_empl:
            fl_naid = False
            for item_et in list_from_etaps:
                if item['Должность'] == item_et['Должность'] and item['Подразделение'] == item_et['Подразделение'] and item['Компания'] == item_et['Производство']:
                    fl_naid = True
                    break
            if fl_naid == False:
                list_add.append([item['Должность'], item['Подразделение'], item['Компания']])
        if len(list_add) > 0:
            CSQ.custom_request_c(db_naryad, f"""INSERT INTO dolgn_etap
                              (Должность, Подразделение, Производство)
                              VALUES (?, ?, ?);""", list_of_lists_c=list_add)


# =================for db.kplan releases_from_erp=============================
@APIERP.ping_http_services_decorator
def upload_two_years_docs_releases(month=False):
    def date_fix(date_erp):
        return F.datetostr(F.strtodate(date_erp, "%Y-%m-%dT%H:%M:%S"))

    def get_list_nomen(list_vids):

        str_refs_template = ','.join(f'&ref_{num}' for num, ref in enumerate(list_vids))
        query = f"""
            ВЫБРАТЬ 
                ПРЕДСТАВЛЕНИЕ(УНИКАЛЬНЫЙИДЕНТИФИКАТОР(Номенклатура.Ссылка)) КАК Ref_Key,
                ПРЕДСТАВЛЕНИЕ(УНИКАЛЬНЫЙИДЕНТИФИКАТОР(Номенклатура.ВидНоменклатуры.Ссылка)) КАК ВидНоменклатуры_Key,
                Номенклатура.Код КАК Code,
                Номенклатура.Артикул КАК Артикул,
                Номенклатура.Наименование КАК Description,
                Номенклатура.ПометкаУдаления КАК DeletionMark
            ИЗ Справочник.Номенклатура КАК Номенклатура
            ГДЕ Номенклатура.ВидНоменклатуры.Ссылка В ({str_refs_template})
        """
        refs = APIERP.Refs_wet(query)
        for num, ref in enumerate(list_vids):
            refs.add_ref(APIERP.Ref_wet(f'ref_{num}', 'Справочники.ВидыНоменклатуры', ref))

        code, response = APIERP.get_wet_request(query, refs)
        if code != 200 or not response or response['data'] is None:
            return None
        return response['data']

    print(f'===== {F.now()} UPDATE RELEASES_FROM_ERP========')
    print(f'\n')

    dict_releases_mes = F.deploy_dict_c(CSQ.custom_request_c(db_kplan, f"""SELECT s_num,
     ref_key FROM releases_from_erp""", rez_dict=True), 'ref_key')

    m = ERP.OrdersComposit()
    name_tmp_file_releases = CMS.tmp_dir() + F.sep() + 'tmp_file_dict_docs_vip.pickle'
    name_tmp_file_dict_nomens = CMS.tmp_dir() + F.sep() + 'name_tmp_file_dict_nomens.pickle'

    tmp_is_empty = False
    try:
        dict_docs_vip = F.load_file_pickle(name_tmp_file_releases)
        dict_nomens = F.load_file_pickle(name_tmp_file_dict_nomens)
    except:
        tmp_is_empty = True

    if tmp_is_empty:
        list_vids_names = m.get_response(doc_name='Catalog_ВидыНоменклатуры',
                                         wet_filtr=f"?$filter=Parent_Key eq guid'f193e0db-9ed7-11e7-80c5-4ccc6a67082d'&$select= "
                                                   f" Description, Ref_Key")
        if tmp_is_empty is None:
            logging.warning('Не удалось обратится к Catalog_ВидыНоменклатуры по ODATA')
            return
        ADDITIONAL_VIDS = {'6408f542-48c8-11ee-84b8-00d861dd2b4a', # todo жестко вшитые refs
                           '334d2619-7c39-11ed-8472-00d861dd2b4a',
                           '50089bf2-917d-11ed-8475-00d861dd2b4a',
                           'a515ce0f-72f1-11ec-8464-00d861dd2b4a',
                           '12a92ef4-131c-11ed-8468-00d861dd2b4a',
                           '3fdaec00-2ea1-11ed-8469-00d861dd2b4a',
                           '7f67988e-82dd-11ea-8437-00d861c603dc',
                           'cb6da273-0585-11e8-80cd-4ccc6a67082d',
                           'a48c91cf-48c8-11ee-84b8-00d861dd2b4a',
                           'ff24f7a2-cb33-11ee-8505-00d861dd2b4a'
                           }
        list_vids_refs = [_['Ref_Key'] for _ in list_vids_names]
        for add_vid in ADDITIONAL_VIDS:
            list_vids_refs.append(add_vid)
        dict_nomens = F.deploy_dict_c(get_list_nomen(list_vids_refs), 'Ref_Key')
        ref_key_skl = m.get_response(doc_name='Catalog_Склады',
                                     wet_filtr=f"?$filter=DeletionMark eq false and Description eq "
                                               f" 'Склад готовой продукции Пауэрз'&$select= Ref_Key")[0]['Ref_Key']
        this_year = F.now("%Y")
        if month == False:

            begin_year = F.start_end_dates_c(F.date_add_days(F.now(), -365), format_out="%Y-%m-%d 00:00:01")[0]
            last_year = F.datetostr(F.strtodate(begin_year), "%Y")

            docs_vip = m.get_response(doc_name='Document_ДвижениеПродукцииИМатериалов',
                                      wet_filtr=f"?$filter="
                                                f"DeletionMark eq false and (year(Date) eq {last_year} or year(Date) eq {this_year}) "
                                                f" and Статус eq 'Принято' and ХозяйственнаяОперация eq 'ПередачаПродукцииИзПроизводства' and Получатель eq cast(guid'{ref_key_skl}','Catalog_Склады')&$"
                                                f"select= Ref_Key, Number, Date, Комментарий, Распоряжение, Товары/Номенклатура_Key, Товары/Количество")  #
        else:
            this_month = F.valm(F.now("%m"))
            last_month = F.valm(F.datetostr(F.add_months(F.now(''), -1), "%m"))
            docs_vip = m.get_response(doc_name='Document_ДвижениеПродукцииИМатериалов',
                                      wet_filtr=f"?$filter="
                                                f"DeletionMark eq false and year(Date) eq {this_year} and (month(Date) eq {this_month} or month(Date) eq {last_month}) "
                                                f" and Статус eq 'Принято' and ХозяйственнаяОперация eq 'ПередачаПродукцииИзПроизводства' and Получатель eq cast(guid'{ref_key_skl}','Catalog_Склады')&$"
                                                f"select= Ref_Key, Number, Date, Комментарий, Распоряжение, Товары/Номенклатура_Key, Товары/Количество")  #
        if isinstance(docs_vip, str):
            print(f'         !!!!Данные из Document_ДвижениеПродукцииИМатериалов не получены {docs_vip}')
            return

        dict_docs_vip = F.deploy_dict_c(docs_vip,
                                        'Ref_Key')

        F.save_file_pickle(name_tmp_file_releases, dict_docs_vip)
        F.save_file_pickle(name_tmp_file_dict_nomens, dict_nomens)
    c_er = 0
    for k, doc in dict_docs_vip.items():
        c_er += 1
        # print(f'{c_er}/{len(dict_docs_vip)}')
        if k in dict_releases_mes:
            continue
        ref_key_etap = doc['Распоряжение']
        ref_key_zp = m.get_response(doc_name='Document_ЭтапПроизводства2_2',
                                    wet_filtr=f"?$filter=Ref_Key eq guid'{ref_key_etap}'&$select=Распоряжение_Key")[0][
            'Распоряжение_Key']  # filter=Распоряжение eq cast(guid'2212fdef-5a87-11ed-846a-00d861dd2b4a' ,'Document_ЭтапПроизводства2_2')
        zp = m.get_response(doc_name='Document_ЗаказНаПроизводство2_2',
                            wet_filtr=f"?$filter=Ref_Key eq guid'{ref_key_zp}'&$select= Number,Date")[0]
        list_add_db = []
        msg_add_kt = []
        msg_add_pw = []

        for i, obj in enumerate(doc['Товары']):
            dict_docs_vip[k]['Товары'][i]['Description'] = ''
            if obj['Номенклатура_Key'] not in dict_nomens:
                print(f"{obj['Номенклатура_Key']} не найден в выборке по видам")
                print(m.get_response(doc_name='Catalog_Номенклатура', # todo запрос в цикле
                                     wet_filtr=f"?$filter=Ref_Key eq guid'{obj['Номенклатура_Key']}' &$select=Ref_Key,ВидНоменклатуры_Key,Code,"
                                               f"Артикул,Description,DeletionMark"))
                continue

            tmp_dict_add = {
                "ref_key": k,
                "number": doc['Number'],
                "date_rel": date_fix(doc['Date']),
                "comment": doc['Комментарий'],
                "py_zp": zp['Number'],
                "zp_date": date_fix(zp['Date']),
                "nomen_name": dict_nomens[obj['Номенклатура_Key']]['Description'],
                "nomen_count": obj['Количество'],
            }
            list_add_db.append(tmp_dict_add)
            chat = 'chat21323'  # pw
            list_poz_nom_name_napr = CSQ.custom_request_c(db_kplan, f"""SELECT Пномер FROM plan INNER JOIN 
             пл_оуп ON пл_оуп.НомПл = plan.Пномер WHERE 
             пл_оуп.Номенклатура_ЕРП = "{dict_nomens[obj['Номенклатура_Key']]['Description']}" AND plan.Направление_деятельности = 10 """,
                                                          rez_dict=True)
            if list_poz_nom_name_napr != None and len(list_poz_nom_name_napr) > 0:
                chat = 'chat17309'  # kt
            if chat == 'chat21323':
                msg_add_pw.append(f"   {dict_nomens[obj['Номенклатура_Key']]['Description']} - {obj['Количество']} шт.")
            else:
                msg_add_kt.append(f"   {dict_nomens[obj['Номенклатура_Key']]['Description']} - {obj['Количество']} шт.")
        if len(list_add_db):
            list_add_db_list = F.list_of_dicts_to_list_of_lists(list_add_db)[1:]
            CSQ.custom_request_c(db_kplan, f"""INSERT INTO releases_from_erp (ref_key, number, date_rel, comment, py_zp, zp_date, nomen_name, nomen_count) 
                            VALUES ({CSQ.questions_for_mask(list_add_db_list[0])})""", list_of_lists_c=list_add_db_list)
            str_msg_add_kt = '\n'.join(msg_add_kt)
            str_msg_add_pw = '\n'.join(msg_add_pw)
            if len(msg_add_kt) > 0:
                full_msg = f"Выпуск готов. Передача продукции из производства {doc['Number']} от {date_fix(doc['Date'])}:\n{str_msg_add_kt}"
                CMS.send_info_mk_b24(None, full_msg, 'chat17309')
            if len(msg_add_pw) > 0:
                full_msg = f"Выпуск готов. Передача продукции из производства {doc['Number']} от {date_fix(doc['Date'])}:\n{str_msg_add_pw}"
                #CMS.send_info_mk_b24(None, full_msg, 'chat21323')#отключено по просьбе Нисиной 06.07.2026 из ЛС.
    F.delete_file_c(name_tmp_file_releases)
    F.delete_file_c(name_tmp_file_dict_nomens)
    print(f'==============================')
    print(f'\n')
    print(f'\n')
    return


# ========================calc report_by_execute_month_plan=================
def calc_execute_month_plan():
    month_str = F.now("%Y-%m-01")
    print(f'генерация месячного отчета')
    rez_spis = reports.ispoln_pl_month(db_kplan, db_resxml, db_naryad, DICT_PROFESSIONS, DICT_VID_RABOT, month_str,
                                       from_reiting_py=True)
    if not rez_spis:
        print(f'ошибка при генерации месячного отчета')
        return
    print(f'сохранение месячного отчета')
    dir_z = r'Z:\Data\viewer'
    F.save_file_pickle(dir_z + F.sep() + 'isp_month_' + month_str.replace('-', '_') + f'.pickle', rez_spis)
    app = QtWidgets.QApplication(['', '--no-sandbox'])
    tbl_qt = QtWidgets.QTableWidget()
    CQT.fill_wtabl_old_c(None, rez_spis, tbl_qt, separ='', isp_hat_c=True, max_vis_row=500)
    tbl_color = reports.oform_tbl_execute_monh_plan(tbl_qt)
    F.save_file_pickle(dir_z + F.sep() + 'tbl_color_isp_month_' + month_str.replace('-', '_') + f'.pickle', tbl_color)
    wb_name = 'isp_month_' + month_str.replace('-', '_')
    ws_name = '1'
    file_path = CEX.save_table_colour_openpyxl(tbl_qt, dir_z, wb_name, ws_name) #01.09.25
    print(f'======= СОХРАНЕНИЕ МЕСЯЧНОГО ОТЧЕТА УСПЕШНО ======')


def calc_fact_naruads_for_kpl():
    print(f'======= calc_fact_naruads_for_kpl =======')
    list_places =  CSQ.custom_request_c(USRCNF.Config.project.db_naryad, f'''SELECT poki  
             FROM places WHERE autoload_fact_kpl_onoff = 1'''
                                             , one_column=True,hat_c=False)

    DICT_DATA_DOLGN_ETAP = CMS.prepare_dolg_etap_for_calc_pozition_fact_kpl()
    for poki in list_places:

        DICT_NAPRAVLENIE_poki = F.deploy_dict_c(CMS.calc_dict_napravlenie(poki=poki), 'Пномер')
        DICT_VID_RABOT = CMS.calc_dict_vid_rabot(poki)
        NAPR_DEYAT = CMS.calc_napr_deyat(poki)
        DICT_NAPR_DEYAT = F.deploy_dict_c(NAPR_DEYAT, 'Пномер')
        DICT_NAPR_DEYAT_NAME = F.deploy_dict_c(NAPR_DEYAT, 'Имя')

        DICT_OP, DICT_OP_NAME = CMS.calc_dicts_opers(poki)

        list_poz = CSQ.custom_request_c(USRCNF.Config.project.db_kplan,f"""SELECT plan.Пномер 
         FROM plan INNER JOIN
        status_poz ON status_poz.Пномер = plan.Статус 
        WHERE plan.poki == {poki} and plan.МК > 0  AND status_poz.Имя IN (
        "Изготовление","К производству");""",one_column=True,hat_c=False)
        start = F.now('')

        DICT_DATA_FOR_JURNAL = CMS.prepare_data_for_jurnal_for_calc_pozition_fact_kpl(list_poz)
        POZ_DICT_MK_DATA = CMS.prepare_pozs_for_calc_pozition_fact_kpl(list_poz)
        POZ_DICT_LIST_NARS = CMS.prepare_list_nars_for_calc_pozition_fact_kpl(list_poz)
        DICT_DAY_PLAN_ETAP_JURNAL = CMS.prepare_day_plan_etap_jurnal_for_calc_pozition_fact_kpl(list_poz)
        pr = USRCNF.Config.project
        pozs = CMS.Pozitions(list_poz, pr.db_kplan, pr.db_naryad, pr.db_resxml, pr.db_users, None,
                             list_names_preload_tbls=['пл_топ'])
        DICT_OPERS = CMS.calc_dicts_opers(poki)
        FIELDS_DB_INFO = CMS.Fields_db_info(poki=poki)
        cnter = 1
        cnt = len(list_poz)
        for kpl in list_poz :
            result = CMS.calc_pozition_fact_kpl(None, kpl,
                                   DICT_GROUP_PODR_VID_RAB_FOR_PLAN,
                                   DICT_VID_RABOT,
                                   DICT_NAPR_DEYAT,
                                   DICT_VID_PO_NAPR,
                                   DICT_NAPRAVLENIE_poki,
                                   DICT_NAPR_DEYAT_NAME,
                                   DICT_DOLGN_ETAP,
                                   DICT_EMPLOEE_FULL_WITH_DEL,
                                   DICT_OP_NAME,
                                   DICT_CLD,
                                   DICT_PODR,
                                    FIELDS_DB_INFO,
                                                dict_data_for_jurnal=DICT_DATA_FOR_JURNAL, pozs=pozs,
                                                DICT_OPERS=DICT_OPERS,
                                                POZ_DICT_MK_DATA=POZ_DICT_MK_DATA,
                                                POZ_DICT_LIST_NARS=POZ_DICT_LIST_NARS,
                                                DICT_DAY_PLAN_ETAP_JURNAL=DICT_DAY_PLAN_ETAP_JURNAL,
                                                DICT_DATA_DOLGN_ETAP=DICT_DATA_DOLGN_ETAP
                                   )
            if result is None:
                print(f'kpl {kpl} err CMS.calc_pozition_fact_kpl')
            else:
                print(f'{kpl} recalcied fact_kpl (poki={poki}) success {cnter}/{cnt}')
                cnter += 1
            F.sleep(0.2)
        F.microseconds_passed(start, len(list_poz))
    print(f'=======  END calc_fact_naruads_for_kpl    =======')


@APIERP.ping_http_services_decorator
def get_znpr_orders(refs_zp: list[str]):
    code, order_statuses = APIERP.get_enum('СтатусыЗаказовНаПроизводство2_2', 'ERP_MES1')
    if code != 200 or not order_statuses['data']:
        return None

    refs_for_template = ','.join(f"&Ref_{num}" for num, cr_ref in enumerate(refs_zp) if cr_ref)

    query = f"""
    ВЫБРАТЬ 
        ПРЕДСТАВЛЕНИЕ(УНИКАЛЬНЫЙИДЕНТИФИКАТОР(ЗаказНаПроизводство2_2.Ссылка)) КАК Ref_Key,
        ЗаказНаПроизводство2_2.Статус КАК Статус,
        ЗаказНаПроизводство2_2.Дата КАК Date,
        ПРЕДСТАВЛЕНИЕ(ЗаказНаПроизводство2_2.ДатаПотребности) КАК ДатаПотребности,
        ЗаказНаПроизводство2_2.Комментарий КАК Комментарий
    ИЗ Документ.ЗаказНаПроизводство2_2 КАК ЗаказНаПроизводство2_2
    ГДЕ 
         ЗаказНаПроизводство2_2.Ссылка В ({refs_for_template})
         И ЗаказНаПроизводство2_2.ПометкаУдаления = ЛОЖЬ
         И ЗаказНаПроизводство2_2.Проведен = ИСТИНА
    """
    refs = APIERP.Refs_wet(query)

    for num, cr_ref in enumerate(refs_zp):
        if cr_ref:
            refs.add_ref(APIERP.Ref_wet(f"Ref_{num}", 'Документы.ЗаказНаПроизводство2_2', cr_ref))

    statuses_by_actual_name = F.deploy_dict_c(order_statuses['data'], 'Ссылка')

    code, orders = APIERP.get_wet_request(query, refs)
    if code != 200 or not orders['data']:
        return None
    response = []
    for order in orders['data']:
        if not order or order['Статус'] not in statuses_by_actual_name:
            continue
        key_status = statuses_by_actual_name[order['Статус']]['Имя']
        response.append({**order, 'Статус': key_status})
    return response


@APIERP.ping_http_services_decorator
def get_ready_orders_without_zero(order_refs):
    params = ', '.join(f'&Ref_{i}' for i in range(len(order_refs)))
    query = f"""
        ВЫБРАТЬ
            УНИКАЛЬНЫЙИДЕНТИФИКАТОР(ЗП.Ссылка) КАК Ref_Key
        ИЗ Документ.ЗаказНаПроизводство2_2 КАК ЗП
            ЛЕВОЕ СОЕДИНЕНИЕ Документ.ЭтапПроизводства2_2 КАК Э
            ПО Э.Распоряжение = ЗП.Ссылка И Э.ПометкаУдаления = ЛОЖЬ
        ГДЕ ЗП.Ссылка В ({params})
            И ЗП.Проведен = ИСТИНА И ЗП.ПометкаУдаления = ЛОЖЬ
            И ЗП.Статус = ЗНАЧЕНИЕ(Перечисление.СтатусыЗаказовНаПроизводство2_2.КПроизводству)
        СГРУППИРОВАТЬ ПО УНИКАЛЬНЫЙИДЕНТИФИКАТОР(ЗП.Ссылка)
        ИМЕЮЩИЕ СУММА(ВЫБОР КОГДА Э.НЭ_НулевойЭтап ТОГДА 1 ИНАЧЕ 0 КОНЕЦ) = 0
            И СУММА(ВЫБОР КОГДА Э.Проведен ТОГДА 1 ИНАЧЕ 0 КОНЕЦ) > 0
    """
    refs = APIERP.Refs_wet(query)
    for i, ref in enumerate(order_refs):
        refs.add_ref(APIERP.Ref_wet(f'Ref_{i}', 'Документы.ЗаказНаПроизводство2_2', ref))

    reply = APIERP.get_wet_request(query, refs)
    if not APIERP.is_validate_wet_response(reply) or not isinstance(reply[1]['data'], list):
        raise RuntimeError('Не удалось проверить этапы ЗП в 1С')

    return {row['Ref_Key'].lower() for row in reply[1]['data']}


def sync_prepared_without_zero():
    candidates = """
        FROM plan p
        JOIN пл_оуп o ON o."НомПл" = p."Пномер"
        JOIN знпр z ON z.s_num = o."Пномер_ЗП"
        JOIN places pl ON pl.poki = p.poki
        WHERE p."Статус" = 2 AND pl.auto_change_state_kplan = 1
          AND z.s_num > 0 AND length(trim(o."Номенклатура_ЕРП_ref")) = 36
          AND trim(o."Номенклатура_ЕРП_ref") <> '00000000-0000-0000-0000-000000000000'
    """
    refs = CSQ.custom_request_c(
        db_kplan, 'SELECT DISTINCT lower(trim(z."Ref_Key_py")) ' + candidates,
        attach_dbs=db_naryad, hat_c=False, one_column=True)
    if refs is None or refs is False:
        raise RuntimeError('Не удалось прочитать позиции КПЛ в подготовке')
    refs = [ref for ref in refs if ref and F.is_unique_identifier(ref)
            and ref != '00000000-0000-0000-0000-000000000000']

    sql = f"""
        UPDATE plan SET "Статус" = 7
        WHERE "Статус" = 2 AND "Пномер" IN (
            SELECT p."Пномер" {candidates} AND lower(trim(z."Ref_Key_py")) = ?
        )
        RETURNING "Пномер"
    """
    for start in range(0, len(refs), 100):
        batch = refs[start:start + 100]
        try:
            ready = get_ready_orders_without_zero(batch)
        except Exception:
            logger.exception('Ошибка сверки этапов для %s заказов', len(batch))
            continue

        for ref in batch:
            if ref not in ready:
                continue
            changed = CSQ.custom_request_c(
                db_kplan, sql, list_of_lists_c=[[ref]], attach_dbs=db_naryad,
                hat_c=False, one_column=True)
            if changed is None or changed is False:
                raise RuntimeError(f'Не удалось обновить КПЛ заказа {ref}')
            if changed:
                msg = CMS.Msg_b24(db_kplan, db_naryad, db_resxml, db_users, min(changed))
                msg.send_msg('state_poz_for_production')

# ========================calc обновление статусов КПЛ ТЧ=================

def check_and_calc_plan_kpl():
    print(f'===== {F.now()} UPDATE КПЛ МЕС И ERP========')

    # =================================UDATE_KPL_INSERT_ZP_TABLE=======================
    def FIX_FIELDS_ADD_ZNPR():
        # CSQ.custom_request_c(db_kplan, 'DELETE FROM знпр WHERE s_num > 0')

        list_proj = CSQ.custom_request_c(db_kplan, f"""SELECT 
                пл_оуп.Дата_заявки_на_произв, 
                пл_оуп.№ERP, 
                пл_оуп.№проекта, 
                plan.Статус_поз_ЕРП, 
                plan.Заказ_клиента, 
                пл_оуп.Дата_отгрузки_ПУ, 
                plan.ЗП_келаст_КЭ, 
                plan.Этапы_ЕРП,
                пл_оуп.НомПл  
                                FROM пл_топ INNER JOIN
                           plan ON plan.Пномер = пл_топ.НомПл,
                           пл_оуп ON пл_оуп.НомПл = пл_топ.НомПл
                           ;""", rez_dict=True)

        dict_zp_mes = F.deploy_dict_c(CSQ.custom_request_c(db_kplan, f"""SELECT 
                s_num, Год || "$" || №ERP as pyear 
                                FROM знпр 
                           ;""", rez_dict=True), 'pyear')

        dict_zp = dict()
        for item in list_proj:
            if 'ПУ' not in item["№ERP"]:
                continue
            py = item["№ERP"]
            if r'Отдел технолога' in item["№ERP"]:
                py = item["№ERP"].split(F.sep())[-1]
                CSQ.custom_request_c(db_kplan, f"""UPDATE пл_оуп SET №ERP = "{py}" WHERE НомПл = {item["НомПл"]}""")
            year = F.datetostr(F.strtodate(item['Дата_заявки_на_произв']), "%Y")
            pyear = f'{year}${py}'
            if pyear in dict_zp:
                continue
            dict_zp[pyear] = item
        list_to_add = []
        m = ERP.OrdersComposit()
        for pyear, vals in dict_zp.items():
            if pyear not in dict_zp_mes:
                year, py = pyear.split('$')
                ref_Key_py_from_erp = m.get_response(doc_name='Document_ЗаказНаПроизводство2_2',
                                                     wet_filtr=f"?$filter= year(Date) eq {year} and Number eq '{py}'&$select=Ref_Key")
                if len(ref_Key_py_from_erp):
                    ref_Key_py = ref_Key_py_from_erp[0]['Ref_Key']
                    list_to_add.append(
                        [int(year), vals['Дата_заявки_на_произв'], py, vals['№проекта'], vals['Статус_поз_ЕРП'],
                         vals['Заказ_клиента'], vals['Дата_отгрузки_ПУ'], vals['ЗП_келаст_КЭ'], vals['Этапы_ЕРП'],
                         ref_Key_py])
                else:
                    print(pyear)
        if len(list_to_add):
            CSQ.custom_request_c(db_kplan, f"""INSERT INTO знпр (Год, 
                Дата_заявки_на_произв, 
                №ERP, 
                №проекта, 
                Статус_поз_ЕРП, 
                Заказ_клиента, 
                Дата_отгрузки_ПУ, 
                ЗП_келаст_КЭ, 
                Этапы_ЕРП,
                Ref_Key_py) VALUES ({CSQ.questions_for_mask(list_to_add[0])})""", list_of_lists_c=list_to_add)

        dict_zp_mes = F.deploy_dict_c(CSQ.custom_request_c(db_kplan, f"""SELECT 
            s_num, Год || "$" || №ERP as pyear 
                                    FROM знпр 
                               ;""", rez_dict=True), 'pyear')
        i = 0
        for poz in list_proj:
            print(f'{i}/{len(list_proj)}')
            i += 1
            if 'ПУ' not in poz["№ERP"]:
                CSQ.custom_request_c(db_kplan, f"""UPDATE пл_оуп SET (Пномер_ЗП) = (0) WHERE НомПл = {poz['НомПл']}""")
                continue
            year = F.datetostr(F.strtodate(poz['Дата_заявки_на_произв']), "%Y")
            pyear = f'{year}${poz["№ERP"]}'

            if pyear in dict_zp_mes:
                s_num = dict_zp_mes[pyear]
                CSQ.custom_request_c(db_kplan,
                                     f"""UPDATE пл_оуп SET (Пномер_ЗП) = ({s_num}) WHERE НомПл = {poz['НомПл']}""")
        # ============================================================================

    # FIX_FIELDS_ADD_ZNPR()

    # ==================================CHECK_STATE_RES_ERP==============================

    list_kod_res = CSQ.custom_request_c(db_kplan, f"""SELECT пл_оуп.Пномер_ЗП, 
     пл_топ.НомПл, пл_топ.Спецификация_код_ЕРП,
    пл_топ.Спецификация_ЕРП,
     пл_топ.Рес_действует, 
     '' as 'Статус_в_ерп', 
     plan.poki as poki,
     '' as 'Description' 
     FROM пл_топ INNER JOIN
    пл_оуп ON пл_оуп.НомПл = пл_топ.НомПл, 
    plan ON plan.Пномер = пл_топ.НомПл, 
    status_poz ON status_poz.Пномер = plan.Статус 
    WHERE Спецификация_код_ЕРП != '' AND status_poz.Имя IN (
    "Подготовка",
    "Приостановлена",
    "К производству",
    "Перепроверка");""", rez_dict=True)
    # [_ for _ in list_kod_res if '070471' in _['Спецификация_код_ЕРП']]
    list_py_mes = CSQ.custom_request_c(db_kplan, f"""
    SELECT 
        знпр.s_num, 
        знпр.Год, 
        знпр.Статус_поз_ЕРП, 
        знпр.№ERP, 
        знпр.Дата_заявки_на_произв,
        знпр.Ref_Key_py, 
        знпр.Дата_отгрузки_ПУ, 
        знпр.Комментарий,
        EXISTS (
            SELECT 1
            FROM пл_оуп
            WHERE пл_оуп.Пномер_ЗП = знпр.s_num
              AND пл_оуп.Дата_отгрузки_ПУ IS DISTINCT FROM знпр.Дата_отгрузки_ПУ
        ) AS Есть_расхождение_даты_отгрузки
    FROM знпр 

        WHERE Статус_поз_ЕРП != "Закрыт" and s_num > 0;""",
                                       rez_dict=True)

    dict_py_mes = F.deploy_dict_c(list_py_mes, 's_num')

    for item in list_kod_res:
        item['Спецификация_код_ЕРП'] = F.clear_str_ntrs(item['Спецификация_код_ЕРП'])

    m = ERP.OrdersComposit()

    @APIERP.ping_http_services_decorator
    def get_list_res(list_erp_codes: list[str] | set[str]) -> dict[str, dict] | None:
        code_template = ','.join(f'"{code}"' for code in list_erp_codes if code)
        query = f"""
        ВЫБРАТЬ 
            РесурсныеСпецификации.Статус КАК Статус,
            РесурсныеСпецификации.Наименование КАК Description,
            РесурсныеСпецификации.Код КАК Code
        ИЗ Справочник.РесурсныеСпецификации КАК РесурсныеСпецификации
        ГДЕ РесурсныеСпецификации.Код В ({code_template})
            И РесурсныеСпецификации.ПометкаУдаления = ЛОЖЬ
            И РесурсныеСпецификации.ЭтоГруппа = ЛОЖЬ
        """
        code, response = APIERP.get_wet_request(query)
        if code != 200 or not response['data']:
            return None
        result = {}
        for item in response['data']:
            key = F.clear_str_ntrs(item['Code'])
            result[key] = item
        return result

    def get_not_poz_valid(list_kod_res, list_poz_form_erp, s_num_py):
        list_not_valid = []
        for prod in list_poz_form_erp:
            name_poz = prod['Наименование']
            for item in list_kod_res:
                if item["Спецификация_ЕРП"] == name_poz and item['Пномер_ЗП'] == s_num_py:
                    if item['Рес_действует'] == 0:
                        list_not_valid.append(item['Спецификация_ЕРП'])
        return list_not_valid

    @APIERP.ping_http_services_decorator
    def get_position_products(lst_positions: list[dict], dict_py: dict[str, dict]):
        refs_py = set()
        for item in lst_positions:
            if item['Пномер_ЗП'] != 0 and item['Пномер_ЗП'] in dict_py:
                refs_py.add(dict_py[item['Пномер_ЗП']]['Ref_Key_py'])
        refs_string = ','.join(f'&ref_{num}' for num, ref in enumerate(refs_py) if ref)
        query = f"""
            ВЫБРАТЬ 
                ПРЕДСТАВЛЕНИЕ(УНИКАЛЬНЫЙИДЕНТИФИКАТОР(ЗаказНаПроизводство2_2Продукция.Ссылка)) КАК Ref_Key_py,
                ЗаказНаПроизводство2_2Продукция.Номенклатура.Наименование КАК Наименование
            ИЗ Документ.ЗаказНаПроизводство2_2.Продукция КАК ЗаказНаПроизводство2_2Продукция
            ГДЕ 
                ЗаказНаПроизводство2_2Продукция.Номенклатура.ПометкаУдаления = ЛОЖЬ
                И ЗаказНаПроизводство2_2Продукция.Ссылка.ПометкаУдаления = ЛОЖЬ
                И ЗаказНаПроизводство2_2Продукция.Ссылка.Проведен = ИСТИНА
                И ЗаказНаПроизводство2_2Продукция.Ссылка В ({refs_string})
        """
        refs = APIERP.Refs_wet(query)
        for num, ref in enumerate(refs_py):
            refs.add_ref(APIERP.Ref_wet(f'ref_{num}', 'Документы.ЗаказНаПроизводство2_2', ref))
        code, response = APIERP.get_wet_request(query, refs)
        if code != 200 or response is None or response['data'] is None:
            return None
        group_by_order_ref = defaultdict(list)
        for item in response['data']:
            group_by_order_ref[item['Ref_Key_py']].append(item)
        return group_by_order_ref

    mes_lst_erp_codes = set(
        str(item['Спецификация_код_ЕРП']).strip() for item in list_kod_res if item['Спецификация_код_ЕРП'])
    result_from_erp = get_list_res(mes_lst_erp_codes)
    products_by_order_ref = get_position_products(list_kod_res, dict_py_mes)

    if not result_from_erp:
        return
    for resoutse_mes_item in list_kod_res:
        if resoutse_mes_item['Спецификация_код_ЕРП'] in result_from_erp:
            resoutse_mes_item['Description'] = result_from_erp[resoutse_mes_item['Спецификация_код_ЕРП']]['Description']
            state_str = result_from_erp[resoutse_mes_item['Спецификация_код_ЕРП']]['Статус']
            resoutse_mes_item['state_str'] = state_str
            if state_str == 'Действует':
                resoutse_mes_item['Статус_в_ерп'] = 1
            else:
                resoutse_mes_item['Статус_в_ерп'] = 0  # [_ for _ in result_from_erp.values() if '070795' in _['Code']]
            # [_ for _ in list_kod_res if _['НомПл'] == 7228]
    for i, resoutse_mes_item in enumerate(list_kod_res):
        if resoutse_mes_item['Description'] != resoutse_mes_item['Спецификация_ЕРП']:
            CSQ.custom_request_c(db_kplan, f"""UPDATE пл_топ SET (Спецификация_ЕРП) 
             = ("{resoutse_mes_item['Description']}") WHERE НомПл = {resoutse_mes_item['НомПл']}""")
            obj_msg = CMS.Msg_b24(db_kplan, db_naryad, db_resxml, db_users, resoutse_mes_item['НомПл'])
            obj_msg.send_msg('fix_name_res',
                             f"По рес. код {resoutse_mes_item['Спецификация_код_ЕРП']} исправлено наименование в МЕС."
                             f'\nБыло "{resoutse_mes_item["Спецификация_ЕРП"]}"\nСтало "{resoutse_mes_item["Description"]}"')
            list_kod_res[i]['Спецификация_ЕРП'] = resoutse_mes_item['Description']

        if resoutse_mes_item['Рес_действует'] == 1 and resoutse_mes_item['Статус_в_ерп'] == 0:
            rez = CSQ.custom_request_c(db_kplan, f"""UPDATE пл_топ SET Рес_действует 
                                     = 0 WHERE НомПл = {resoutse_mes_item['НомПл']}""")
            print('fix _err')
        if resoutse_mes_item['Статус_в_ерп'] == 1 and resoutse_mes_item[
            'Рес_действует'] == 0:  # resoutse_mes_item['Рес_действует'] = 0
            rez = CSQ.custom_request_c(db_kplan, f"""UPDATE пл_топ SET (Рес_действует) 
                         = (1) WHERE НомПл = {resoutse_mes_item['НомПл']}""")
            if rez:
                print(f'{resoutse_mes_item['НомПл']} - {resoutse_mes_item['Спецификация_код_ЕРП']} set ON')
            else:
                print(f'err')

            if resoutse_mes_item['Статус_в_ерп'] == 1:
                list_kod_res[i]['Рес_действует'] = resoutse_mes_item['Статус_в_ерп']
                obj_msg = CMS.Msg_b24(db_kplan, db_naryad, db_resxml, db_users, resoutse_mes_item['НомПл'])

                obj_msg.send_msg('state_valid_kod_res_recalc')
                if resoutse_mes_item['Пномер_ЗП'] != 0 and resoutse_mes_item['Пномер_ЗП'] in dict_py_mes:
                    ref_key_pu = dict_py_mes[resoutse_mes_item['Пномер_ЗП']]['Ref_Key_py']

                    list_poz_form_erp = products_by_order_ref[ref_key_pu]

                    list_not_valid_poz = get_not_poz_valid(list_kod_res, list_poz_form_erp,
                                                           resoutse_mes_item['Пномер_ЗП'])

                    if len(list_not_valid_poz) == 0:
                        obj_msg.send_msg('state_valid_kod_res_all')
                    else:
                        obj_msg.send_msg('state_valid_kod_res_one',
                                         pprint.pformat(list_not_valid_poz))
                else:
                    obj_msg.send_msg('state_valid_kod_res_one_wo_py')

    # ==================================CHECK_STATE_POZ_ERP==============================

    list_proj = list_py_mes
    projects_1c = get_znpr_orders([item['Ref_Key_py'] for item in list_proj if item['Ref_Key_py']])
    if not projects_1c:
        return
    orders_1c_by_ref_key = F.deploy_dict_c(projects_1c, 'Ref_Key')
    print()
    m = ERP.OrdersComposit()
    for item in list_proj:
        if item['Ref_Key_py'] not in orders_1c_by_ref_key:
            logger.warning('%s был пропущен не найден в 1с (не проведен/на удалении/)' % item['Ref_Key_py'])
            continue
        order_1c = orders_1c_by_ref_key[item['Ref_Key_py']]
        state_1c = order_1c['Статус']
        date_1c = order_1c['Date']
        require_date_1c = order_1c['ДатаПотребности']
        comment_1c = order_1c['Комментарий']
        if item['Статус_поз_ЕРП'] != state_1c:
            if state_1c == 'КПроизводству':
                list_poz = CSQ.custom_request_c(db_kplan, f"""SELECT plan.Статус, plan.Пномер, places.auto_change_state_kplan  FROM plan 
                INNER JOIN пл_оуп ON пл_оуп.НомПл = plan.Пномер
                INNER JOIN places ON places.poki = plan.poki

                 WHERE пл_оуп.Пномер_ЗП == {item['s_num']}""",
                                                rez_dict=True, attach_dbs=db_naryad)
                num_kpl_poz = False
                for poz in list_poz:
                    if poz['auto_change_state_kplan'] and poz['Статус'] in (1, 2):
                        CSQ.custom_request_c(db_kplan,
                                             f"""UPDATE plan SET (Статус) = (7) WHERE Пномер = {poz['Пномер']};""")
                        num_kpl_poz = poz['Пномер']

                if num_kpl_poz:
                    obj_msg = CMS.Msg_b24(db_kplan, db_naryad, db_resxml, db_users, num_kpl_poz)
                    obj_msg.send_msg('state_poz_for_production')

            upd = True
            if item['s_num'] == 1224:  # просьба Козырькова для теста в келаст от 05.09.2025
                if F.now('') < F.strtodate('2025-09-12 14:00:20'):
                    upd = False
            if upd:
                CSQ.custom_request_c(db_kplan,
                                     f"""UPDATE знпр SET (Статус_поз_ЕРП) = ("{state_1c}") WHERE s_num = {item['s_num']};""")

        msg1 = f'В ЗП {item["№ERP"]} от {item["Год"]}г. изменились  данные\n'
        msg2 = f'\nСпециалисту ПДО необходимо провести ревизию'
        id_chat = 'chat48346'
        date = F.datetostr(F.strtodate(date_1c, "%Y-%m-%dT%H:%M:%S"), "%Y-%m-%d")
        date_otgr = F.datetostr(F.strtodate(require_date_1c, "%d.%m.%Y %H:%M:%S"), "%Y-%m-%d")
        if item['Дата_заявки_на_произв'] != date:
            CSQ.custom_request_c(db_kplan,
                                 f"""UPDATE знпр SET Дата_заявки_на_произв = "{date}" WHERE s_num = {item['s_num']};""")
            CSQ.custom_request_c(db_kplan,
                                 f"""UPDATE пл_оуп SET Дата_заявки_на_произв = "{date}" WHERE Пномер_ЗП = {item['s_num']};""")

            # CMS.send_info_mk_b24(None,msg1 + f"Дата_заявки_на_произв\n    было {item['Дата_заявки_на_произв']}\n    стало {date}" + msg2,id_chat)

        if comment_1c != item['Комментарий']:
            CSQ.custom_request_c(db_kplan,
                                 f"""UPDATE знпр SET Комментарий = ?
                                 WHERE s_num = ?;""", list_of_lists_c=[[comment_1c, item['s_num']]])
            # CMS.send_info_mk_b24(None,
            #                     msg1 + f"Комментарий\n    было {item['Комментарий']}\n    стало {resp[0]['Комментарий']}" + msg2,
            #                     id_chat)
        if not date_otgr:
            continue
        date_otgr_changed = date_otgr != item['Дата_отгрузки_ПУ']
        if date_otgr_changed:
            CSQ.custom_request_c(db_kplan,
                                 """UPDATE знпр SET Дата_отгрузки_ПУ = ? WHERE s_num = ?;""",
                                 list_of_lists_c=[[date_otgr, item['s_num']]])
        if date_otgr_changed or item['Есть_расхождение_даты_отгрузки']:
            CSQ.custom_request_c(db_kplan,
                                 """UPDATE пл_оуп SET Дата_отгрузки_ПУ = ?
                                    WHERE Пномер_ЗП = ? AND Дата_отгрузки_ПУ IS DISTINCT FROM ?;""",
                                 list_of_lists_c=[[date_otgr, item['s_num'], date_otgr]])
        if date_otgr_changed:
            CMS.send_info_mk_b24(None,
                                 msg1 + f"Дата_отгрузки_ПУ\n    было {item['Дата_отгрузки_ПУ']}\n    стало {date_otgr}" + msg2,
                                 id_chat)
    # ===================================================================================

    # ==================================CHECK_ETAPS_ERP==============================

    # ================================================================================


#++23.09.25

MONTHS_TO_LOAD_PLAN = 3             #Количество месяцев загружаемых для плана (Текущий + n)
MONTHS_TO_LOAD_FACT = 1             # Количество месяцев загружаемых для факта (Текущий - n)
DAY_AFTER_WHICH_PLAN_LOADS = 3      # День после, которого месяц актуален для загрузки плана
DAY_AFTER_WHICH_FACT_LOADS = 3      # День после, которого месяц актуален для загрузки факта

def get_places():
    query = "SELECT * FROM places WHERE view_on_site = 1"
    return CSQ.custom_request_c(USRCNF.Config.project.db_naryad, query, rez_dict=True)

def get_work_types_by_poki(poki: int):
    stmt = f"""
        SELECT имя, вид_работ 
        FROM professions 
        WHERE Вкл = 1 AND poki = {poki}
    """
    return F.deploy_dict_c(CSQ.custom_request_c(F.scfg('BD_users'), stmt, rez_dict=True), 'имя')

def delete_insert_vid_to_month(table_name: str, month: str, vid_rabot: str, department: str, value: float, poki: int):
    response = set()
    body = {
        'vid_rabot': vid_rabot,
        'month': month,
        'normo_smen': value,
        'depatment': department,
        'poki': poki,
    }
    keys = ','.join(body.keys())
    values = ','.join(repr(val) for val in body.values())
    instructions = (
        f'''DELETE FROM {table_name} WHERE vid_rabot = "{vid_rabot}" AND month = "{month}" AND poki = {poki}''',
        f'''INSERT INTO {table_name}({keys}) VALUES ({values})'''
    )
    for instruction in instructions:
        result:bool = CSQ.custom_request_c(USRCNF.Config.project.db_kplan, instruction)
        response.add(result)
    return all(response)




def get_time_from_vacation_schedule(month:str,place:dict,calendar_o:CalendarErpForShedule):
    def get_actual_employee()->list[dict]:
        text = f"""
                    // 1. Последняя дата, когда у физлица был заполнен график
ВЫБРАТЬ
    КадроваяИсторияСотрудников.ФизическоеЛицо КАК ФизическоеЛицо,
    МАКСИМУМ(КадроваяИсторияСотрудников.Период) КАК Период
ПОМЕСТИТЬ ВТПоследняяДатаГрафика
ИЗ
    РегистрСведений.КадроваяИсторияСотрудников КАК КадроваяИсторияСотрудников
ГДЕ
    КадроваяИсторияСотрудников.Период <= {F.dateStrToStr(month_dt,
                None,
                "ДАТАВРЕМЯ(%Y, %m, %d, %H, %M, %S)")}
    И КадроваяИсторияСотрудников.Организация = &Организация
    И КадроваяИсторияСотрудников.ВидСобытия <> ЗНАЧЕНИЕ(Перечисление.ВидыКадровыхСобытий.Увольнение)
    И КадроваяИсторияСотрудников.Регистратор.ГрафикРаботы <> ЗНАЧЕНИЕ(Справочник.ГрафикиРаботыСотрудников.ПустаяСсылка)
СГРУППИРОВАТЬ ПО
    КадроваяИсторияСотрудников.ФизическоеЛицо
;

// 2. Сам график на эту дату
ВЫБРАТЬ
    КадроваяИсторияСотрудников.ФизическоеЛицо КАК ФизическоеЛицо,
    ВТПоследняяДатаГрафика.Период КАК ПериодГрафика,
    МАКСИМУМ(КадроваяИсторияСотрудников.Регистратор.ГрафикРаботы) КАК ГрафикРаботы
ПОМЕСТИТЬ ВТПоследнийГрафик
ИЗ
    РегистрСведений.КадроваяИсторияСотрудников КАК КадроваяИсторияСотрудников
    ВНУТРЕННЕЕ СОЕДИНЕНИЕ ВТПоследняяДатаГрафика КАК ВТПоследняяДатаГрафика
        ПО КадроваяИсторияСотрудников.ФизическоеЛицо = ВТПоследняяДатаГрафика.ФизическоеЛицо
        И КадроваяИсторияСотрудников.Период = ВТПоследняяДатаГрафика.Период
ГДЕ
    КадроваяИсторияСотрудников.Организация = &Организация
    И КадроваяИсторияСотрудников.ВидСобытия <> ЗНАЧЕНИЕ(Перечисление.ВидыКадровыхСобытий.Увольнение)
    И КадроваяИсторияСотрудников.Регистратор.ГрафикРаботы <> ЗНАЧЕНИЕ(Справочник.ГрафикиРаботыСотрудников.ПустаяСсылка)
СГРУППИРОВАТЬ ПО
    КадроваяИсторияСотрудников.ФизическоеЛицо,
    ВТПоследняяДатаГрафика.Период
;

// 3. Часы по каждому графику
ВЫБРАТЬ
    ДанныеОРабочихЧасах.Ссылка КАК ГрафикРаботы,
    МАКСИМУМ(ДанныеОРабочихЧасах.НомерДняЦикла) КАК МаксНомерДняЦикла,
    СУММА(ДанныеОРабочихЧасах.Часов) КАК СуммаЧасов,
    ВЫБОР
        КОГДА МАКСИМУМ(ДанныеОРабочихЧасах.НомерДняЦикла) = 0
            ТОГДА 0
        ИНАЧЕ ОКР(
            СУММА(ДанныеОРабочихЧасах.Часов) / МАКСИМУМ(ДанныеОРабочихЧасах.НомерДняЦикла),
            2)
    КОНЕЦ КАК ЧасовВДень
ПОМЕСТИТЬ ВТЧасыПоГрафикам
ИЗ
    Справочник.ГрафикиРаботыСотрудников.ДанныеОРабочихЧасах КАК ДанныеОРабочихЧасах
СГРУППИРОВАТЬ ПО
    ДанныеОРабочихЧасах.Ссылка
;

// 4. Основной запрос — срез последних + последний график + часы графика
ВЫБРАТЬ
    КадроваяИсторияСотрудниковСрезПоследних.Период КАК Период,
    ПРЕДСТАВЛЕНИЕ(КадроваяИсторияСотрудниковСрезПоследних.ФизическоеЛицо) КАК ФизическоеЛицо,
    ПРЕДСТАВЛЕНИЕ(КадроваяИсторияСотрудниковСрезПоследних.Организация) КАК Организация,
    ПРЕДСТАВЛЕНИЕ(КадроваяИсторияСотрудниковСрезПоследних.Подразделение) КАК Подразделение,
    ПРЕДСТАВЛЕНИЕ(КадроваяИсторияСотрудниковСрезПоследних.Должность) КАК Должность,
    ПРЕДСТАВЛЕНИЕ(КадроваяИсторияСотрудниковСрезПоследних.ВидСобытия) КАК ВидСобытия,
    КадроваяИсторияСотрудниковСрезПоследних.КоличествоСтавок КАК КоличествоСтавок,
    ПРЕДСТАВЛЕНИЕ(ВТПоследнийГрафик.ГрафикРаботы) КАК ПоследнийГрафикРаботы,
    ВТЧасыПоГрафикам.МаксНомерДняЦикла КАК МаксНомерДняЦикла,
    ВТЧасыПоГрафикам.СуммаЧасов КАК СуммаЧасов,
    ВТЧасыПоГрафикам.ЧасовВДень КАК ЧасовВДень
ИЗ
    РегистрСведений.КадроваяИсторияСотрудников.СрезПоследних({F.dateStrToStr(month_dt,
                None,
                "ДАТАВРЕМЯ(%Y, %m, %d, %H, %M, %S)")}, Организация = &Организация) КАК КадроваяИсторияСотрудниковСрезПоследних
    ЛЕВОЕ СОЕДИНЕНИЕ ВТПоследнийГрафик КАК ВТПоследнийГрафик
        ПО КадроваяИсторияСотрудниковСрезПоследних.ФизическоеЛицо = ВТПоследнийГрафик.ФизическоеЛицо
    ЛЕВОЕ СОЕДИНЕНИЕ ВТЧасыПоГрафикам КАК ВТЧасыПоГрафикам
        ПО ВТПоследнийГрафик.ГрафикРаботы = ВТЧасыПоГрафикам.ГрафикРаботы
ГДЕ
    КадроваяИсторияСотрудниковСрезПоследних.ВидСобытия <> ЗНАЧЕНИЕ(Перечисление.ВидыКадровыхСобытий.Увольнение)
УПОРЯДОЧИТЬ ПО
    Период
            """
        refs = APIERP.Refs_wet(text)
        ref = APIERP.Ref_wet('Организация', 'Справочники.Организации', place['Организация_Key'])

        refs.add_ref(ref)
        key, result_req = APIERP.get_wet_request(text=text, refs=refs)
        return result_req['data']

    def get_vacation_schedule(month_dt:datetime)->list[dict]:
        start_dt, end_dt = F.start_end_dates_c(month_dt,None,'m',None)
        start_str = F.datetostr(start_dt, "ДАТАВРЕМЯ(%Y, %m, %d, %H, %M, %S)")
        end_str = F.datetostr(end_dt, "ДАТАВРЕМЯ(%Y, %m, %d, %H, %M, %S)")
        text = f"""
                    ВЫБРАТЬ
                ПРЕДСТАВЛЕНИЕ(ГрафикОтпусковСотрудники.ФизическоеЛицо) КАК ФизическоеЛицо,
                ГрафикОтпусковСотрудники.ДатаНачала КАК ДатаНачала,
                ГрафикОтпусковСотрудники.ДатаОкончания КАК ДатаОкончания
            
            ИЗ
                Документ.ГрафикОтпусков.Сотрудники КАК ГрафикОтпусковСотрудники
            ГДЕ
                ГрафикОтпусковСотрудники.ДатаНачала <= {end_str}
                И ГрафикОтпусковСотрудники.ДатаОкончания >= {start_str}
                И ГрафикОтпусковСотрудники.Ссылка.Организация = &Организация
            """
        refs = APIERP.Refs_wet(text)
        ref = APIERP.Ref_wet('Организация', 'Справочники.Организации', place['Организация_Key'])

        refs.add_ref(ref)
        key, result_req = APIERP.get_wet_request(text=text, refs=refs)
        res = []
        for it in result_req['data']:
            res.append({'ФизическоеЛицо' :it['ФизическоеЛицо'],
                        'ДатаНачала':CDT.CustDateTime(it['ДатаНачала']),
                        'ДатаОкончания':CDT.CustDateTime(it['ДатаОкончания'])
                        })
        return res

    month_dt = F.strtodate(month, '%Y-%m-%d')

    calendar_o_month:CalendarErpForShedule = CalendarErpForShedule.truncate_calendar(calendar_o, month_dt.year, month_dt.month)

    work_types = get_work_types_by_poki(place['poki'])

    employees = get_actual_employee()
    vacations = get_vacation_schedule(month_dt)
    for row in vacations:
        for dt, day_o in calendar_o_month.items():
            if dt >= row['ДатаНачала'] and dt <= row['ДатаОкончания']:
                day_o.vacation_employees.add(row['ФизическоеЛицо'])

    debug_table = []

    acc = {}
    is_null = set()
    for it in employees:
        dolgn = it['Должность']
        department = it['Подразделение']
        employee = it['ФизическоеЛицо']
        work_type = work_types.get(dolgn)
        if work_type is None:
            is_null.add(dolgn)
            continue

        if department not in acc:
            acc[department] = dict()
        if work_type not in acc[department]:
            acc[department][work_type] = 0
        employee_work_days = (calendar_o_month.count_work_days(employee)
                              * it['ЧасовВДень']/8)

        acc[department][work_type] += employee_work_days
        #if work_type == 'Гибка металла':
        #    print(f'new|{employee}|{employee_work_days*8}')
        debug_table.append({'ФизическоеЛицо': employee,
                            'Должность': dolgn, 'Подразделение': department,
                            'Смен':employee_work_days})
        for dep, data_wt in acc.items():
            for wt, time in data_wt.items():
                acc[dep][wt] = round(time, 3)
    return acc
    ['|'.join([str(it) for it in _]) for _ in F.list_of_dicts_to_list_of_lists(debug_table)]

@APIERP.ping_http_services_decorator
def reduce_working_types_time_by_department(
        org_ref_key: str,
        org_poki: int,
        org_name: str,
        month: str,
        tabel_type: str
):
    work_types = get_work_types_by_poki(org_poki)
    is_null = set()

    considered_date = F.datetostr(F.strtodate(month, "%Y-%m-%d"), "ДАТАВРЕМЯ(%Y, %m, %d)")
    text = f"""
    ВЫБРАТЬ
    ТабельУчетаРабочегоВремениДанныеОВремени.Сотрудник.Наименование КАК Сотрудник,
    	ДанныеДляПодбора.Должность КАК ТекущаяДолжность,
    	ДанныеДляПодбора.МестоВСтруктуреПредприятия КАК ТекущееМестоВСтруктуреПредприятия,
    	ДанныеДляПодбора.Организация КАК ТекущаяОрганизация,
    	ДанныеДляПодбора.Подразделение КАК ТекущееПодразделение,
    	ДанныеДляПодбора.ВидЗанятости КАК ТекущийВидЗанятости,
    	ДанныеДляПодбора.ФизическоеЛицо КАК ФизическоеЛицо,
    СУММА(ВЫБОР
        КОГДА ТабельУчетаРабочегоВремениДанныеОВремени.ВидВремени1.БуквенныйКод В ("Я", "Н", "РВ", "С")
            ТОГДА ТабельУчетаРабочегоВремениДанныеОВремени.Часов1
        ИНАЧЕ 0
    КОНЕЦ) КАК Часов1,
    СУММА(ВЫБОР
        КОГДА ТабельУчетаРабочегоВремениДанныеОВремени.ВидВремени2.БуквенныйКод В ("Я", "Н", "РВ", "С")
            ТОГДА ТабельУчетаРабочегоВремениДанныеОВремени.Часов2
        ИНАЧЕ 0
    КОНЕЦ) КАК Часов2,
    СУММА(ВЫБОР
        КОГДА ТабельУчетаРабочегоВремениДанныеОВремени.ВидВремени3.БуквенныйКод В ("Я", "Н", "РВ", "С")
            ТОГДА ТабельУчетаРабочегоВремениДанныеОВремени.Часов3
        ИНАЧЕ 0
    КОНЕЦ) КАК Часов3,
    СУММА(ВЫБОР
        КОГДА ТабельУчетаРабочегоВремениДанныеОВремени.ВидВремени4.БуквенныйКод В ("Я", "Н", "РВ", "С")
            ТОГДА ТабельУчетаРабочегоВремениДанныеОВремени.Часов4
        ИНАЧЕ 0
    КОНЕЦ) КАК Часов4,
    СУММА(ВЫБОР
        КОГДА ТабельУчетаРабочегоВремениДанныеОВремени.ВидВремени5.БуквенныйКод В ("Я", "Н", "РВ", "С")
            ТОГДА ТабельУчетаРабочегоВремениДанныеОВремени.Часов5
        ИНАЧЕ 0
    КОНЕЦ) КАК Часов5,
    СУММА(ВЫБОР
        КОГДА ТабельУчетаРабочегоВремениДанныеОВремени.ВидВремени6.БуквенныйКод В ("Я", "Н", "РВ", "С")
            ТОГДА ТабельУчетаРабочегоВремениДанныеОВремени.Часов6
        ИНАЧЕ 0
    КОНЕЦ) КАК Часов6,
    СУММА(ВЫБОР
        КОГДА ТабельУчетаРабочегоВремениДанныеОВремени.ВидВремени7.БуквенныйКод В ("Я", "Н", "РВ", "С")
            ТОГДА ТабельУчетаРабочегоВремениДанныеОВремени.Часов7
        ИНАЧЕ 0
    КОНЕЦ) КАК Часов7,
    СУММА(ВЫБОР
        КОГДА ТабельУчетаРабочегоВремениДанныеОВремени.ВидВремени8.БуквенныйКод В ("Я", "Н", "РВ", "С")
            ТОГДА ТабельУчетаРабочегоВремениДанныеОВремени.Часов8
        ИНАЧЕ 0
    КОНЕЦ) КАК Часов8,
    СУММА(ВЫБОР
        КОГДА ТабельУчетаРабочегоВремениДанныеОВремени.ВидВремени9.БуквенныйКод В ("Я", "Н", "РВ", "С")
            ТОГДА ТабельУчетаРабочегоВремениДанныеОВремени.Часов9
        ИНАЧЕ 0
    КОНЕЦ) КАК Часов9,
    СУММА(ВЫБОР
        КОГДА ТабельУчетаРабочегоВремениДанныеОВремени.ВидВремени10.БуквенныйКод В ("Я", "Н", "РВ", "С")
            ТОГДА ТабельУчетаРабочегоВремениДанныеОВремени.Часов10
        ИНАЧЕ 0
    КОНЕЦ) КАК Часов10,
    СУММА(ВЫБОР
        КОГДА ТабельУчетаРабочегоВремениДанныеОВремени.ВидВремени11.БуквенныйКод В ("Я", "Н", "РВ", "С")
            ТОГДА ТабельУчетаРабочегоВремениДанныеОВремени.Часов11
        ИНАЧЕ 0
    КОНЕЦ) КАК Часов11,
    СУММА(ВЫБОР
        КОГДА ТабельУчетаРабочегоВремениДанныеОВремени.ВидВремени12.БуквенныйКод В ("Я", "Н", "РВ", "С")
            ТОГДА ТабельУчетаРабочегоВремениДанныеОВремени.Часов12
        ИНАЧЕ 0
    КОНЕЦ) КАК Часов12,
    СУММА(ВЫБОР
        КОГДА ТабельУчетаРабочегоВремениДанныеОВремени.ВидВремени13.БуквенныйКод В ("Я", "Н", "РВ", "С")
            ТОГДА ТабельУчетаРабочегоВремениДанныеОВремени.Часов13
        ИНАЧЕ 0
    КОНЕЦ) КАК Часов13,
    СУММА(ВЫБОР
        КОГДА ТабельУчетаРабочегоВремениДанныеОВремени.ВидВремени14.БуквенныйКод В ("Я", "Н", "РВ", "С")
            ТОГДА ТабельУчетаРабочегоВремениДанныеОВремени.Часов14
        ИНАЧЕ 0
    КОНЕЦ) КАК Часов14,
    СУММА(ВЫБОР
        КОГДА ТабельУчетаРабочегоВремениДанныеОВремени.ВидВремени15.БуквенныйКод В ("Я", "Н", "РВ", "С")
            ТОГДА ТабельУчетаРабочегоВремениДанныеОВремени.Часов15
        ИНАЧЕ 0
    КОНЕЦ) КАК Часов15,
    СУММА(ВЫБОР
        КОГДА ТабельУчетаРабочегоВремениДанныеОВремени.ВидВремени16.БуквенныйКод В ("Я", "Н", "РВ", "С")
            ТОГДА ТабельУчетаРабочегоВремениДанныеОВремени.Часов16
        ИНАЧЕ 0
    КОНЕЦ) КАК Часов16,
    СУММА(ВЫБОР
        КОГДА ТабельУчетаРабочегоВремениДанныеОВремени.ВидВремени17.БуквенныйКод В ("Я", "Н", "РВ", "С")
            ТОГДА ТабельУчетаРабочегоВремениДанныеОВремени.Часов17
        ИНАЧЕ 0
    КОНЕЦ) КАК Часов17,
    СУММА(ВЫБОР
        КОГДА ТабельУчетаРабочегоВремениДанныеОВремени.ВидВремени18.БуквенныйКод В ("Я", "Н", "РВ", "С")
            ТОГДА ТабельУчетаРабочегоВремениДанныеОВремени.Часов18
        ИНАЧЕ 0
    КОНЕЦ) КАК Часов18,
    СУММА(ВЫБОР
        КОГДА ТабельУчетаРабочегоВремениДанныеОВремени.ВидВремени19.БуквенныйКод В ("Я", "Н", "РВ", "С")
            ТОГДА ТабельУчетаРабочегоВремениДанныеОВремени.Часов19
        ИНАЧЕ 0
    КОНЕЦ) КАК Часов19,
    СУММА(ВЫБОР
        КОГДА ТабельУчетаРабочегоВремениДанныеОВремени.ВидВремени20.БуквенныйКод В ("Я", "Н", "РВ", "С")
            ТОГДА ТабельУчетаРабочегоВремениДанныеОВремени.Часов20
        ИНАЧЕ 0
    КОНЕЦ) КАК Часов20,
    СУММА(ВЫБОР
        КОГДА ТабельУчетаРабочегоВремениДанныеОВремени.ВидВремени21.БуквенныйКод В ("Я", "Н", "РВ", "С")
            ТОГДА ТабельУчетаРабочегоВремениДанныеОВремени.Часов21
        ИНАЧЕ 0
    КОНЕЦ) КАК Часов21,
    СУММА(ВЫБОР
        КОГДА ТабельУчетаРабочегоВремениДанныеОВремени.ВидВремени22.БуквенныйКод В ("Я", "Н", "РВ", "С")
            ТОГДА ТабельУчетаРабочегоВремениДанныеОВремени.Часов22
        ИНАЧЕ 0
    КОНЕЦ) КАК Часов22,
    СУММА(ВЫБОР
        КОГДА ТабельУчетаРабочегоВремениДанныеОВремени.ВидВремени23.БуквенныйКод В ("Я", "Н", "РВ", "С")
            ТОГДА ТабельУчетаРабочегоВремениДанныеОВремени.Часов23
        ИНАЧЕ 0
    КОНЕЦ) КАК Часов23,
    СУММА(ВЫБОР
        КОГДА ТабельУчетаРабочегоВремениДанныеОВремени.ВидВремени24.БуквенныйКод В ("Я", "Н", "РВ", "С")
            ТОГДА ТабельУчетаРабочегоВремениДанныеОВремени.Часов24
        ИНАЧЕ 0
    КОНЕЦ) КАК Часов24,
    СУММА(ВЫБОР
        КОГДА ТабельУчетаРабочегоВремениДанныеОВремени.ВидВремени25.БуквенныйКод В ("Я", "Н", "РВ", "С")
            ТОГДА ТабельУчетаРабочегоВремениДанныеОВремени.Часов25
        ИНАЧЕ 0
    КОНЕЦ) КАК Часов25,
    СУММА(ВЫБОР
        КОГДА ТабельУчетаРабочегоВремениДанныеОВремени.ВидВремени26.БуквенныйКод В ("Я", "Н", "РВ", "С")
            ТОГДА ТабельУчетаРабочегоВремениДанныеОВремени.Часов26
        ИНАЧЕ 0
    КОНЕЦ) КАК Часов26,
    СУММА(ВЫБОР
        КОГДА ТабельУчетаРабочегоВремениДанныеОВремени.ВидВремени27.БуквенныйКод В ("Я", "Н", "РВ", "С")
            ТОГДА ТабельУчетаРабочегоВремениДанныеОВремени.Часов27
        ИНАЧЕ 0
    КОНЕЦ) КАК Часов27,
    СУММА(ВЫБОР
        КОГДА ТабельУчетаРабочегоВремениДанныеОВремени.ВидВремени28.БуквенныйКод В ("Я", "Н", "РВ", "С")
            ТОГДА ТабельУчетаРабочегоВремениДанныеОВремени.Часов28
        ИНАЧЕ 0
    КОНЕЦ) КАК Часов28,
    СУММА(ВЫБОР
        КОГДА ТабельУчетаРабочегоВремениДанныеОВремени.ВидВремени29.БуквенныйКод В ("Я", "Н", "РВ", "С")
            ТОГДА ТабельУчетаРабочегоВремениДанныеОВремени.Часов29
        ИНАЧЕ 0
    КОНЕЦ) КАК Часов29,
    СУММА(ВЫБОР
        КОГДА ТабельУчетаРабочегоВремениДанныеОВремени.ВидВремени30.БуквенныйКод В ("Я", "Н", "РВ", "С")
            ТОГДА ТабельУчетаРабочегоВремениДанныеОВремени.Часов30
        ИНАЧЕ 0
    КОНЕЦ) КАК Часов30,
    СУММА(ВЫБОР
        КОГДА ТабельУчетаРабочегоВремениДанныеОВремени.ВидВремени31.БуквенныйКод В ("Я", "Н", "РВ", "С")
            ТОГДА ТабельУчетаРабочегоВремениДанныеОВремени.Часов31
        ИНАЧЕ 0
    КОНЕЦ) КАК Часов31
    ИЗ
    Документ.ТабельУчетаРабочегоВремени.ДанныеОВремени КАК ТабельУчетаРабочегоВремениДанныеОВремени
    ЛЕВОЕ СОЕДИНЕНИЕ РегистрСведений.ДанныеДляПодбораСотрудников КАК ДанныеДляПодбора
        ПО ДанныеДляПодбора.Сотрудник = ТабельУчетаРабочегоВремениДанныеОВремени.Сотрудник 
    ГДЕ
    ТабельУчетаРабочегоВремениДанныеОВремени.Ссылка.ПериодРегистрации = {considered_date}
    	И ДанныеДляПодбора.Начало <= {considered_date}
    	И ДанныеДляПодбора.Окончание >= {considered_date}
    	И ДанныеДляПодбора.Организация = &Организация
    	И (ВЫРАЗИТЬ(ТабельУчетаРабочегоВремениДанныеОВремени.Ссылка.Комментарий КАК СТРОКА(20))) = "{tabel_type}"

    СГРУППИРОВАТЬ ПО
    ТабельУчетаРабочегоВремениДанныеОВремени.Сотрудник.Наименование,
    ДанныеДляПодбора.Должность,
    ДанныеДляПодбора.МестоВСтруктуреПредприятия,
    ДанныеДляПодбора.Организация,
    ДанныеДляПодбора.Подразделение,
    ДанныеДляПодбора.ВидЗанятости,
    ДанныеДляПодбора.ФизическоеЛицо
    """
    refs = APIERP.Refs_wet(text)
    ref = APIERP.Ref_wet('Организация', 'Справочники.Организации', org_ref_key)
    refs.add_ref(ref)
    key, result_req = APIERP.get_wet_request(text=text, refs=refs)
    acc = {}

    for i in result_req['data']:
        dolgn = i['ТекущаяДолжность']
        department = i['ТекущееПодразделение']
        work_type = work_types.get(dolgn)
        if work_type is None:
            is_null.add(dolgn)
            continue

        acc.setdefault(department, defaultdict(int))

        for key, val in i.items():
            if key.startswith('Часов'):
                acc[department][work_type] += val / 8
                #if work_type == 'Гибка металла':
                #    print(f'old|{i["ФизическоеЛицо"]}|{val}')
    return acc

def write_times_result_into_table(
        reduced_time: dict[str, dict[str, float]],
        tabel_type: str,
        table_name: str,
        month: str,
        org_name: str,
        org_poki: int
):
    print("=" * 36)
    print(f' Обновление {tabel_type!r} Месяц: {month!r} по Организации: {org_name!r}')
    print()
    for dep, types in reduced_time.items():
        for vid, val in types.items():
            response = delete_insert_vid_to_month(
                table_name=table_name,
                month=month,
                vid_rabot=vid,
                value=val,
                department=dep.lower(),
                poki=org_poki,
            )
            status = 'Успешно' if response else 'Неудачно'
            print(f'Подразделение: {dep!r} Вид работ: {vid} Новое значение: {val} Статус занесения: {status!r}')

    print()
    print("=" * 36)


def recalc_month_plan_from_vacation_schedule( month: str,calendar_o:CalendarErpForShedule,
                                              write_db:bool):
    tabel_type="Плановый табель"
    table_name="plan_tabel_workforce"
    result_by_places = {}
    for place in get_places():
        org_name = place['Имя']
        org_poki = place['poki']
        reduced_time = get_time_from_vacation_schedule(month,place,calendar_o)


        result_by_places[place['Имя']] = reduced_time
        if write_db:
            write_times_result_into_table(reduced_time=reduced_time, tabel_type=tabel_type, table_name=table_name,
                                     month=month, org_name=org_name,
                                     org_poki=org_poki)
    return result_by_places

def recalc_month_plan_fact(tabel_type: str, table_name: str, month: str,write_db:bool):
    result_by_places = {}
    for place in get_places():
        org_name = place['Имя']
        org_poki = place['poki']
        reduced_time = reduce_working_types_time_by_department(
            org_ref_key=place['Организация_Key'],
            org_poki=place['poki'],
            org_name=place['Имя'],
            month=month,
            tabel_type=tabel_type
        )
        result_by_places[place['Имя']] = reduced_time
        if write_db:
            write_times_result_into_table(reduced_time=reduced_time, tabel_type=tabel_type, table_name=table_name, month=month, org_name=org_name,
                                      org_poki=org_poki)
    return result_by_places

def generate_plan_months()->list[str]:
    now = datetime.now()
    start = 0
    result = []
    if now.day > DAY_AFTER_WHICH_PLAN_LOADS:
        start = 1
    for num in range(start, MONTHS_TO_LOAD_PLAN + start):
        new_date = (now + relativedelta(months=num)).replace(day=1)
        date_to_str = new_date.strftime('%Y-%m-%d')
        result.append(date_to_str)
    return result

def generate_fact_months():
    now = datetime.now()
    result = []
    if now.day >= DAY_AFTER_WHICH_FACT_LOADS:
        for num in range(1, 1 + MONTHS_TO_LOAD_FACT):
            new_date = (now - relativedelta(months=num)).replace(day=1)
            result.append(new_date.strftime('%Y-%m-%d'))
    return result

def check_plan_fact_workforce_tables(write_db:bool = True):
    def diff_branch_values(a: dict, b: dict, tol: float = 1e-9) -> dict:
        """
        Сравнивает две вложенные структуры вида:
            {верхний_ключ: {ветка: {подветка: число}}}
        Возвращает структуру той же формы, где значения — это разность (a - b),
        но только ненулевые: положительные или отрицательные. Нули отбрасываются.

        Если ветка/подветка/верхний ключ есть только в одной из структур,
        отсутствующая часть считается равной 0, поэтому разность = значение
        из присутствующей (с соответствующим знаком: a - b).
        """
        result = {}
        all_top = set(a) | set(b)

        for top in all_top:
            branches_a = a.get(top, {}) or {}
            branches_b = b.get(top, {}) or {}

            top_result = {}
            all_branches = set(branches_a) | set(branches_b)

            for branch in all_branches:
                sub_a = branches_a.get(branch, {}) or {}
                sub_b = branches_b.get(branch, {}) or {}

                sub_result = {}
                all_keys = set(sub_a) | set(sub_b)
                for key in all_keys:
                    va = sub_a.get(key, 0) or 0
                    vb = sub_b.get(key, 0) or 0
                    delta = va - vb
                    if abs(delta) > tol:  # отбрасываем нули
                        sub_result[key] = delta

                if sub_result:  # пустые ветки не включаем
                    top_result[branch] = sub_result

            if top_result:  # пустые верхние ключи не включаем
                result[top] = top_result

        return result
    print('=' * 26)
    print()
    print('Обновление нормо-часов план/факт по таблицам plan_tabel_workforce, fact_tabel_workforce')
    lst_of_months = generate_plan_months()
    end_month = F.start_end_dates_c(lst_of_months[-1],"%Y-%m-%d",'m',None)[1]
    calendar_o = CalendarErpForShedule(start=F.now(''), end=end_month)
    try:
        for month in lst_of_months:
            #old_dict = recalc_month_plan_fact(tabel_type="Плановый табель", table_name="plan_tabel_workforce", month=month)
            new_dict = recalc_month_plan_from_vacation_schedule(month,calendar_o,write_db)
            #diff_branch_values(old_dict, new_dict)

        for month in generate_fact_months():
            pass
            recalc_month_plan_fact(tabel_type="Фактическая явка", table_name="fact_tabel_workforce",
                                   month=month,write_db=write_db)
    except Exception as e:
        print(f"[check_plan_fact_workforce_tables] Ошибка: {e}")
    print()
    print('=' * 26)


@APIERP.ping_http_services_decorator
def update_napravl_deyat():
    print('=' * 26)
    print()
    print('Обновление направления деятельности по таблицам napravl_deyat')
    try:
        text = f"""
                ВЫБРАТЬ
                    НаправленияДеятельности.Ссылка КАК Ссылка
                ПОМЕСТИТЬ ВременнаяТаблица_П
                ИЗ
                    Справочник.НаправленияДеятельности КАК НаправленияДеятельности
                ГДЕ
                    НаправленияДеятельности.Ссылка В ИЕРАРХИИ
                            (ВЫБРАТЬ
                                НаправленияДеятельности.Ссылка КАК Ссылка
                            ИЗ
                                Справочник.НаправленияДеятельности КАК НаправленияДеятельности
                            ГДЕ
                                НаправленияДеятельности.Наименование = "Направления деятельности Пауэрз")
                ;
                
                ////////////////////////////////////////////////////////////////////////////////
                ВЫБРАТЬ
                    НаправленияДеятельности.Ссылка КАК Ссылка
                ПОМЕСТИТЬ ВременнаяТаблица_К
                ИЗ
                    Справочник.НаправленияДеятельности КАК НаправленияДеятельности
                ГДЕ
                    НаправленияДеятельности.Ссылка В ИЕРАРХИИ
                            (ВЫБРАТЬ
                                НаправленияДеятельности.Ссылка КАК Ссылка
                            ИЗ
                                Справочник.НаправленияДеятельности КАК НаправленияДеятельности
                            ГДЕ
                                НаправленияДеятельности.Наименование = "Направления деятельности Келаст")
                ;
                 ////////////////////////////////////////////////////////////////////////////////
                ВЫБРАТЬ
                    НаправленияДеятельности.Ссылка КАК Ссылка
                ПОМЕСТИТЬ ВременнаяТаблица_Т
                ИЗ
                    Справочник.НаправленияДеятельности КАК НаправленияДеятельности
                ГДЕ
                    НаправленияДеятельности.Ссылка В ИЕРАРХИИ
                            (ВЫБРАТЬ
                                НаправленияДеятельности.Ссылка КАК Ссылка
                            ИЗ
                                Справочник.НаправленияДеятельности КАК НаправленияДеятельности
                            ГДЕ
                                НаправленияДеятельности.Наименование = "Направления деятельности ТатКуз")
                ;
                
                ////////////////////////////////////////////////////////////////////////////////
                ВЫБРАТЬ
                    ВременнаяТаблица_П.Ссылка КАК Ссылка,
                    4 КАК Направление,
                    0 КАК poki
                ПОМЕСТИТЬ ВременнаяТаблица_соед
                ИЗ
                    ВременнаяТаблица_П КАК ВременнаяТаблица_П
                
                ОБЪЕДИНИТЬ ВСЕ
                
                ВЫБРАТЬ
                    ВременнаяТаблица_К.Ссылка,
                    5,
                    1
                ИЗ
                    ВременнаяТаблица_К КАК ВременнаяТаблица_К
                
                ОБЪЕДИНИТЬ ВСЕ
                
                ВЫБРАТЬ
                    ВременнаяТаблица_Т.Ссылка,
                    7,
                    3
                ИЗ
                    ВременнаяТаблица_Т КАК ВременнаяТаблица_Т
                ;
                
                ////////////////////////////////////////////////////////////////////////////////
                ВЫБРАТЬ
                    ПРЕДСТАВЛЕНИЕ(УНИКАЛЬНЫЙИДЕНТИФИКАТОР(ВременнаяТаблица_соед.Ссылка)) КАК Ref,
                    ВременнаяТаблица_соед.poki КАК poki,
                    ВременнаяТаблица_соед.Направление КАК Направление,
                    ВременнаяТаблица_соед.Ссылка.Наименование КАК Наименование,
                    ВременнаяТаблица_соед.Ссылка.Комментарий КАК Комментарий
                ИЗ
                    ВременнаяТаблица_соед КАК ВременнаяТаблица_соед
                ГДЕ
                    ВременнаяТаблица_соед.Ссылка.ЭтоГруппа = ЛОЖЬ
                    И ВременнаяТаблица_соед.Ссылка.Родитель.ПометкаУдаления = ЛОЖЬ
                    И ВременнаяТаблица_соед.Ссылка.ПометкаУдаления = ЛОЖЬ
                    И ВременнаяТаблица_соед.Ссылка.Статус = ЗНАЧЕНИЕ(Перечисление.СтатусыНаправленияДеятельности.Используется)
                    
                """

        key, result_req = APIERP.get_wet_request(text=text)


        if not key == 200:
            raise ConnectionError(f'Ошибка получения данных из ЕРП')
        if not  result_req['data']:
            raise ValueError(f'Пустые данные из ЕРП')
        data_erp = F.deploy_dict_c(result_req['data'],'Ref')


        result = CSQ.custom_request_c(USRCNF.Config.project.db_kplan, f"""SELECT Пномер, Имя, Псевдоним, Примечание,
                            Направление, poki, ref_erp, delete_in_erp  FROM napravl_deyat """,rez_dict=True)
        mes_dict_result = F.deploy_dict_c(result, 'ref_erp')
        dict_edit = dict()
        dict_add = dict()
        for mes_item in result:
            if mes_item['ref_erp'] is None:
                continue
            if mes_item['ref_erp'] in data_erp:
                erp_item = data_erp[mes_item['ref_erp']]
                if mes_item['delete_in_erp'] != 0:
                    if mes_item['ref_erp'] not in dict_edit:
                        dict_edit[mes_item['ref_erp']] = dict()
                    dict_edit[mes_item['ref_erp']]['delete_in_erp'] = 0

                if mes_item['Имя'] != erp_item['Наименование']:
                    if mes_item['ref_erp'] not in dict_edit:
                        dict_edit[mes_item['ref_erp']] = dict()
                    dict_edit[mes_item['ref_erp']]['Имя'] = erp_item['Наименование']
                if mes_item['Примечание'] != erp_item['Комментарий'] and erp_item['Комментарий'].strip() != '':
                    if mes_item['ref_erp'] not in dict_edit:
                        dict_edit[mes_item['ref_erp']] = dict()
                    dict_edit[mes_item['ref_erp']]['Примечание'] = erp_item['Комментарий']
            else:
                if mes_item['ref_erp'] not in dict_edit:
                    dict_edit[mes_item['ref_erp']] = dict()
                dict_edit[mes_item['ref_erp']]['delete_in_erp'] = 1

        for ref, data in data_erp.items():
            if ref not in mes_dict_result:
                dict_add[ref] = {
                    'Имя': data['Наименование'],
                    'Примечание':data['Комментарий'],
                    'delete_in_erp':0,
                    'poki':data['poki'],
                    'ref_erp':ref,
                    'Направление':data['Направление'],
                    'Псевдоним':'New',
                    'state_on_off':0,
                                 }
        if dict_add:
            types_mes = CSQ.dict_types_tbl(USRCNF.Config.project.db_kplan, 'napravl_deyat')
            for ref, data_add in dict_add.items():
                data_add = CSQ.convert_dict_to_sqlite_types(data_add, types_mes)
                fields = list(data_add.keys())
                vals = list(data_add.values())

                CSQ.custom_request_c(USRCNF.Config.project.db_kplan, f"""INSERT INTO napravl_deyat
                                     ({', '.join(fields)})
                                  VALUES ({CSQ.questions_for_mask(fields)})
                                   ;""", list_of_lists_c=[vals])
                print(f'Добавлен:{data_add}')

        if dict_edit:
            types_mes = CSQ.dict_types_tbl(USRCNF.Config.project.db_kplan,'napravl_deyat')
            for ref , data_edit in dict_edit.items():
                data_edit = CSQ.convert_dict_to_sqlite_types(data_edit,types_mes)
                fields = list(data_edit.keys())
                vals = list(data_edit.values())

                CSQ.custom_request_c(USRCNF.Config.project.db_kplan, f"""UPDATE napravl_deyat
                           SET  ({', '.join(fields)})
                          = ({CSQ.questions_for_mask(fields)})
                           WHERE ref_erp = '{ref}' ;""" ,list_of_lists_c=[vals])
                print(f'Изменен:{data_edit}')

    except Exception as e:
        logger.error('Ошибка при попытке обновить db_kplan.napravl_deyat', exc_info=e)

    print()
    print('=' * 26)


def update_organization_structure():
    print('=' * 26)
    print()
    print('Обновление СтруктураПредприятия из 1С')

    @APIERP.ping_http_services_decorator
    def get_data_from_erp(ref_org:str)->dict[str,dict]|None:
        text = f"""
            ВЫБРАТЬ
                ПРЕДСТАВЛЕНИЕ(УНИКАЛЬНЫЙИДЕНТИФИКАТОР(СтруктураПредприятия.Ссылка)) КАК Ref,
                СтруктураПредприятия.ПометкаУдаления КАК for_deletion,
                ПРЕДСТАВЛЕНИЕ(УНИКАЛЬНЫЙИДЕНТИФИКАТОР(СтруктураПредприятия.Родитель)) КАК РодительRef,
                СтруктураПредприятия.Код КАК Код,
                СтруктураПредприятия.Наименование КАК Наименование
            ИЗ
                Справочник.СтруктураПредприятия КАК СтруктураПредприятия
            ГДЕ
                СтруктураПредприятия.Ссылка В ИЕРАРХИИ (&Ссылка) И СтруктураПредприятия.ПометкаУдаления = ЛОЖЬ
                """
        refs = APIERP.Refs_wet(text)
        ref_obj = APIERP.Ref_wet('Ссылка', 'Справочники.СтруктураПредприятия', ref_org)
        refs.add_ref(ref_obj)
        key, data_rez = APIERP.get_wet_request(text=text, refs=refs)
        if key != 200:
            print(f' Ошибка получения данных update_organization_structure код ({key}) из ERP')
            return None

        return F.deploy_dict_c(data_rez['data'],'Ref')
    def get_data_from_mes(poki:int)->dict[str,dict]:
        data_podrs = CSQ.custom_request_c(USRCNF.Config.project.db_users, f'''SELECT * 
                     FROM СтруктураПредприятия WHERE poki = {poki};''', rez_dict=True)
        return F.deploy_dict_c(data_podrs,'Ref')

    try:
        data_organizations = CSQ.custom_request_c(USRCNF.Config.project.db_naryad, f'''SELECT poki, СтруктураПредприятия_Key 
                 FROM places''' , rez_dict=True)

        for org_data in data_organizations:
            poki = org_data['poki']
            data_podrs_mes:dict[str,dict] = get_data_from_mes(poki)
            if data_podrs_mes is None or data_podrs_mes == False:
                continue
            data_podrs_1C:dict[str,dict]|None = get_data_from_erp(org_data['СтруктураПредприятия_Key'])
            if data_podrs_1C is None:
                continue

            set_ref_1c = set(data_podrs_1C.keys())
            set_ref_mes = set(data_podrs_mes.keys())
            set_delete:set[str] = set_ref_mes - set_ref_1c
            set_add:set[str] = set_ref_1c - set_ref_mes
            dict_edit = dict()
            #===========DELETE==============================
            for ref in set_delete:
                if ref not in dict_edit:
                    dict_edit[ref] = dict()
                dict_edit[ref]['for_deletion'] = 1
                print(f'ref {ref}  set deleted')
            # ===========EDIT=============================
            for ref, item_mes in data_podrs_mes.items():
                item_1c = data_podrs_1C[ref]
                SET_COMPARE = {"Наименование","Код","РодительRef"}

                for name_field in SET_COMPARE:
                    if item_1c[name_field] != item_mes[name_field]:
                        if ref not in dict_edit:
                            dict_edit[ref] = dict()
                        dict_edit[ref][name_field] = item_1c[name_field]
                        print(f'ref {ref} set {name_field} = "{item_1c[name_field]}"')
                if item_mes['for_deletion']:
                    dict_edit[ref]['for_deletion'] = 0

            for ref, data_edit in dict_edit.items():
                list_fields = list(data_edit.keys())
                list_vals = list(data_edit.values())
                CSQ.custom_request_c(USRCNF.Config.project.db_users, f'''UPDATE СтруктураПредприятия
                                SET  ({','.join(list_fields)})
                                    = ({CSQ.questions_for_mask(list_fields)})
                                            WHERE Ref == "{ref}" ;''',list_of_lists_c=[list_vals])
            # ===========ADD=============================
            if set_add:
                list_add = []
                for ref in set_add:
                    name = data_podrs_1C[ref]['Наименование']
                    code = data_podrs_1C[ref]['Код']
                    parent_ref = data_podrs_1C[ref]['РодительRef']
                    Ref = ref
                    list_add.append([Ref,name,code,parent_ref,poki])
                    print(f'ref {Ref}, "{name}", poki {poki} added')
                CSQ.custom_request_c(USRCNF.Config.project.db_users, f'''INSERT INTO 
                СтруктураПредприятия(Ref, Наименование, Код, РодительRef, poki) 
                                      VALUES ({CSQ.questions_for_mask(list_add[0])});''', list_of_lists_c=list_add)
                pass
    except Exception as e:
        logger.error('Ошибка при попытке обновить db_users.СтруктураПредприятия', exc_info=e)

    print()
    print('=' * 26)


def update_podrazdeleniya():
    print('=' * 26)
    print()
    print('Обновление поздразделений из 1С')

    @APIERP.ping_http_services_decorator
    def get_data_from_erp(ref_org:str)->dict[str,dict]|None:
        text = f"""
        ВЫБРАТЬ
            ПРЕДСТАВЛЕНИЕ(УНИКАЛЬНЫЙИДЕНТИФИКАТОР(ПодразделенияОрганизаций.Владелец.Ссылка)) КАК Ref_Организация,
            ПодразделенияОрганизаций.Наименование КАК Наименование,
            ПРЕДСТАВЛЕНИЕ(УНИКАЛЬНЫЙИДЕНТИФИКАТОР(ПодразделенияОрганизаций.Ссылка)) КАК Ref_Подразделение
        ИЗ
            Справочник.ПодразделенияОрганизаций КАК ПодразделенияОрганизаций
        ГДЕ
            ПодразделенияОрганизаций.ПометкаУдаления = ЛОЖЬ
            И ПодразделенияОрганизаций.Расформировано = ЛОЖЬ
            И ПодразделенияОрганизаций.Владелец.Ссылка = &Организация
                """
        refs = APIERP.Refs_wet(text)
        ref_obj = APIERP.Ref_wet('Организация', 'Справочники.Организации', ref_org)
        refs.add_ref(ref_obj)
        key, data_rez = APIERP.get_wet_request(text=text, refs=refs)
        if key != 200:
            print(f' Ошибка получения данных update_podrazdeleniya код ({key}) из ERP')
            return None

        return F.deploy_dict_c(data_rez['data'],'Ref_Подразделение')
    def get_data_from_mes(poki:int)->dict[str,dict]:
        data_podrs = CSQ.custom_request_c(USRCNF.Config.project.db_users, f'''SELECT * 
                     FROM Подразделения WHERE Организация_poki = {poki};''', rez_dict=True)
        return F.deploy_dict_c(data_podrs,'Подразделение_Key')

    try:
        data_organizations = CSQ.custom_request_c(USRCNF.Config.project.db_naryad, f'''SELECT poki, Организация_Key 
                 FROM places''' , rez_dict=True)

        for org_data in data_organizations:
            poki = org_data['poki']
            data_podrs_mes:dict[str,dict] = get_data_from_mes(poki)
            if data_podrs_mes is None or data_podrs_mes == False:
                continue
            data_podrs_1C:dict[str,dict] = get_data_from_erp(org_data['Организация_Key'])
            if data_podrs_1C is None:
                continue

            set_ref_1c = set(data_podrs_1C.keys())
            set_ref_mes = set(data_podrs_mes.keys())
            set_delete:set[str] = set_ref_mes - set_ref_1c
            set_add = set_ref_1c - set_ref_mes
            dict_edit = dict()
            #===========DELETE==============================
            for ref in set_delete:
                if ref not in dict_edit:
                    dict_edit[ref] = dict()
                dict_edit[ref]['for_deletion'] = 1
                print(f'ref {ref}  set deleted')
            # ===========EDIT=============================
            for ref, item_mes in data_podrs_mes.items():
                item_1c = data_podrs_1C[ref]
                Наименование = item_1c['Наименование']
                if Наименование != item_mes['Наименование']:
                    dict_edit[ref]['Наименование'] = Наименование
                    print(f'ref {ref} set Наименование = "{Наименование}"')
                if item_mes['for_deletion']:
                    dict_edit[ref]['for_deletion'] = 0

            for ref, data_edit in dict_edit.items():
                list_fields = list(data_edit.keys())
                list_vals = list(data_edit.values())
                CSQ.custom_request_c(USRCNF.Config.project.db_users, f'''UPDATE Подразделения
                                SET  ({','.join(list_fields)})
                                    = ({CSQ.questions_for_mask(list_fields)})
                                            WHERE Подразделение_Key == "{ref}" ;''',list_of_lists_c=[list_vals])
            # ===========ADD=============================
            if set_add:
                list_add = []
                for ref in set_add:
                    name = data_podrs_1C[ref]['Наименование']
                    Подразделение_Key = ref
                    list_add.append([name,Подразделение_Key,poki])
                    print(f'ref {Подразделение_Key}, "{name}", poki {poki} added')
                CSQ.custom_request_c(USRCNF.Config.project.db_users, f'''INSERT INTO 
                Подразделения(Наименование, Подразделение_Key, Организация_poki) 
                                      VALUES (?, ?, ?);''', list_of_lists_c=list_add)

    except Exception as e:
        logging.error('Ошибка обновления подразделений db_users.Подразделения', exc_info=e)

    logger.info('\n' + ('=' * 26))


#---23.09.25
try:

    db_users = CFG_prj.db_users
    db_naryad = CFG_prj.db_naryad
    db_act = CFG_prj.db_act
    BD_dse = CFG_prj.db_dse
    db_mater = CFG_prj.db_nomen
    spis_empolee = F.load_file(F.tcfg('employee'))
    db_kplan = CFG_prj.db_kplan
    db_resxml = CFG_prj.db_resxml
    # DICT_EMPLOEE = CMS.dict_emploee(db_users)
    DICT_EMPLOEE = CMS.dict_emploee_full(db_users)
    custom_request_c = f'''SELECT * FROM professions INNER JOIN vid_rab_po_dolg 
    ON vid_rab_po_dolg.Вид_работ = professions.вид_работ,
     group_vid_rab_for_plan ON group_vid_rab_for_plan.name=vid_rab_po_dolg.group_for_plan WHERE Вкл = 1 and group_vid_rab_for_plan.composite = 0'''
    SPIS_prof = CSQ.custom_request_c(db_users, custom_request_c, hat_c=False, rez_dict=True)
    LIST_PROFESSIONS = SPIS_prof
    DICT_PROFESSIONS = F.deploy_dict_c(SPIS_prof, 'код')
    DICT_VID_RABOT = F.deploy_dict_c(SPIS_prof, 'вид_работ')
    DICT_PRICE_BRAK = CMS.DICT_PRICE_BRAK(db_naryad)

    DICT_GROUP_PODR_VID_RAB_FOR_PLAN = CMS.calc_dict_group_podr_vid_rab_for_plan()
    VID_PO_NAPR = CMS.TypesWorkingByDirections().get_old_view_response()  # DB_kplan.виды_по_направлению 18.07.25
    DICT_VID_PO_NAPR = F.deploy_dict_c(VID_PO_NAPR, 'Пномер')
    DICT_EMPLOEE_FULL_WITH_DEL = CMS.dict_emploee_full_with_del(USRCNF.Config.project.db_users)
    LIST_NAPRAVLENIE = CMS.calc_dict_napravlenie()
    DICT_NAPRAVLENIE = F.deploy_dict_c(LIST_NAPRAVLENIE, 'Пномер')
    DICT_DOLGN_ETAP = F.deploy_dict_c(CSQ.custom_request_c(USRCNF.Config.project.db_naryad, f"""
        SELECT * FROM dolgn_etap""", rez_dict=True), "Должность")
    DICT_CLD = CMS.DICT_CLD_KPLAN(USRCNF.Config.project.db_kplan)
    DICT_PODR = F.deploy_dict_c(CMS.calc_dict_podr(), 'Имя')
except Exception as e:
    logger.error('Ошибка запроса справочников', exc_info=e)
    time.sleep(160)
    sys.exit(1)


def recalc_power_for_tv():
    itog, metka, dict_masters = CMS.calc_productivity_c(F.now(), CFG_prj.db_users, CFG_prj.db_naryad, CFG_prj.db_act,
                                                        CFG_prj.db_kplan, DICT_EMPLOEE,
                                                        DICT_PRICE_BRAK, CALC_BASE_ONLY_PREM=True,
                                                        podrazdelenie='Сборочный цех Производства',
                                                        organization='Пауэрз')

    if itog == '':
        print(f'Ошибка {metka}')
        return
    [_.pop('Сет_нарядов', None) for _ in itog]
    itog_wo_set_nar = itog
    F.write_json_c(itog_wo_set_nar, r"Z:\Data\Virabotka_sbdn.json", False)

    # arr_msg = F.open_file_c(r"Z:\ProdSoft\Data\Создание\Data\Msg_tel.txt",utf8=True)
    list_masters_brak = [[dict_masters[_]['Подразделение'], _, str(round(dict_masters[_]['Вычет']))] for _ in
                         dict_masters.keys()]
    list_masters_brak.insert(0, ['Подразделение', 'ФИО', 'Вычет, %'])
    F.write_json_c(list_masters_brak, r"Z:\Data\msg_sbdn.json", False)

    arr_msg = F.list_txt_table_c(list_masters_brak)

    def gen_ans_save_xml(arr_msg, itog_wo_set_nar):
        XML_mssg = []
        XML_mssg.append('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>')
        XML_mssg.append('<Root xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">')
        for i in arr_msg:
            XML_mssg.append('        <msg>' + i + "</msg>")
        XML_mssg.append('</Root>')
        F.write_file_c(r"Z:\Data\msg_sbdn.xml", XML_mssg, '', False, True)
        F.write_file_c(r"O:\Журналы и графики\Ведомости для передачи\msg_sbdn.xml", XML_mssg, '', False, True)
        try:
            F.write_file_c(r"C:\DB_srv\msg_sbdn.xml", XML_mssg, '', False, True)
        except:
            print(fr'Ошибка выгрузки C:\DB_srv\msg_sbdn.xml')
            pass

        metka = 'формировка таблицы'
        XML = []
        XML.append('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>')
        XML.append('<Root xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">')
        XML.append("<date>" + F.now("%d.%m.%Y %H:%M:%S") + "</date>")
        spis_isp_kol = ['fio', 'dol', 'prc', 'e_prc']
        for i in range(len(itog_wo_set_nar)):
            XML.append('    <Emploe>')
            if itog_wo_set_nar[i]["Итог"] < 300:
                XML.append('        <' + spis_isp_kol[
                    0] + '>' + f'{str(itog_wo_set_nar[i]["ФИО"])}            (Итог {str(itog_wo_set_nar[i]["Итог"])}%)</{spis_isp_kol[0]}>')
                XML.append(
                    '        <' + spis_isp_kol[1] + '>' + str(itog_wo_set_nar[i]["Должность"]) + "</" +
                    spis_isp_kol[
                        1] + ">")
                XML.append(
                    '        <' + spis_isp_kol[2] + '>' + str(itog_wo_set_nar[i]["кг."]) + "</" + spis_isp_kol[
                        2] + ">")
                XML.append(
                    '        <' + spis_isp_kol[3] + '>' + str(
                        round(F.valm(itog_wo_set_nar[i]['Брак']), 1)) + "</" +
                    spis_isp_kol[3] + ">")
            XML.append('    </Emploe>')
        XML.append('</Root>')
        F.write_file_c(r"Z:\Data\Virabotka_sbdn.xml", XML, '', False, True)
        # F.write_file_c(r"Z:\Data\Virabotka_sbdn.txt",itog_wo_set_nar,'|')
        F.write_file_c(r"O:\Журналы и графики\Ведомости для передачи\Virabotka_sbdn.xml", XML, '', False, True)
        try:
            F.write_file_c(r"C:\DB_srv\Virabotka_sbdn.xml", XML, '', False, True)
        except:
            print(fr'Ошибка выгрузки C:\DB_srv\Virabotka_sbdn.xml')
            pass

    gen_ans_save_xml(arr_msg, itog_wo_set_nar)

    # F.write_file_c(r"O:\Журналы и графики\Ведомости для передачи\Virabotka_sbdn.txt",itog_wo_set_nar,'|')

    # CMS.list_calc_tehnologs(F.bdcfg('Naryad'),F.bdcfg('BD_users'),F.bdcfg('db_resxml'),BD_dse) #Отключено жо момента как нач ТО доработает методу управления выработкой( обрабатывается в модуле ТК )



# def sync_required_kd_date():
#     rows = CSQ.custom_request_c(db_kplan, """
#         SELECT p."Пномер", s."Имя", p."Фдата_получения_КД", k."Пдата_треб_КД",
#                z."ПДата_нач_заг", m."Пдата_нач_мехобр", sb."Пдата_нач_сб",
#                u."ПДата_нач_комплект_упаковки", t."Пдата_нач_ТД"
#         FROM plan p
#         JOIN пл_ко k ON k."НомПл" = p."Пномер"
#         LEFT JOIN status_poz s ON s."Пномер" = p."Статус"
#         LEFT JOIN пл_заг z ON z."НомПл" = p."Пномер"
#         LEFT JOIN пл_мех m ON m."НомПл" = p."Пномер"
#         LEFT JOIN пл_сб sb ON sb."НомПл" = p."Пномер"
#         LEFT JOIN пл_компл u ON u."НомПл" = p."Пномер"
#         LEFT JOIN пл_топ t ON t."НомПл" = p."Пномер"
#         WHERE p.poki = 0
#     """, hat_c=False)
#     if rows is False or rows is None:
#         raise RuntimeError("Не удалось прочитать даты этапов КПЛ")
#
#     fmt = "%Y-%m-%d"
#     changes = []
#     for plan_id, status, kd_received, saved_date, *stage_starts in rows:
#         new_date = ""
#         if (status not in (None, "Резерв", "Завершена", "На удаление")
#                 and kd_received in (None, "", "None")):
#             dates = [
#                 F.strtodate(value, fmt)
#                 for value in stage_starts
#                 if value and F.is_date(value, fmt)
#             ]
#             if dates:
#                 new_date = F.add_days(min(dates), timedelta(days=-25), True).strftime(fmt)
#
#         if new_date != saved_date:
#             changes.append([new_date, plan_id, saved_date])
#
#     if changes:
#         ok = CSQ.custom_request_c(db_kplan, """
#             UPDATE пл_ко SET "Пдата_треб_КД" = ?
#             WHERE "НомПл" = ? AND "Пдата_треб_КД" = ?
#         """, list_of_lists_c=changes)
#         if ok is False or ok is None:
#             raise RuntimeError("Не удалось обновить требуемую дату КД")


KT_REPORT_PATH = r"\\srv-fs\Disk_O\Common\Обмен\Реестр сведений КТ"
KT_REPORT_CHAT_ID = 112572


def gen_save_send(CHAT_ID, NAME_MAINTAIN,fnc_generate:Callable[[],list[str]|None]):
    print(f'{F.now()} "{NAME_MAINTAIN}" gen_save_send START')
    EMO_SUCCESS = CMS.CEMOJ.СтатусыПроизводства.running
    EMO_ERROR = CMS.CEMOJ.СтатусыПроизводства.stopped
    msg = None
    try:
        base_msg = [f'{EMO_SUCCESS} {NAME_MAINTAIN} на {F.now("%d.%m.%Y")} обновлен']
        msg_details = fnc_generate()
        if msg_details is not None:
            base_msg.extend(msg_details)
            msg = '\n'.join(base_msg)
    except Exception as e:
        msg = f'{EMO_ERROR} Ошибка обновления {NAME_MAINTAIN} на {F.now("%d.%m.%Y")}\n{e}'
        logger.error(msg, exc_info=e)
    finally:
        if msg is not None:
            sender = CB24.B24Sender()
            if not sender.send_msg_by_chat_id(CHAT_ID, msg):
                logger.warning('Не удалось отправить уведомление об обновлении %s', NAME_MAINTAIN)
        print(f'{F.now()} "{NAME_MAINTAIN}" gen_save_send END')

def update_secrets(debug: bool = False):
    if CFG.app_constants.IS_SERVER:
        debug = False
    CHAT_ID = KT_REPORT_CHAT_ID if not debug else 90445
    PUT_KT = KT_REPORT_PATH
    if debug:
        if USRCNF.Config.user_config.User.login == 'a.belyakov':
            PUT_KT = "C://Users//a.belyakov//Work folders//Desktop//временная"
    NAME_MAINTAIN = '' # что за обработка
    # ================== Журнал доступа ====================
    NAME_MAINTAIN = 'Журнал доступа КТ 1С'

    def fnc_gen_access_log():
        tbl_data, dict_headers = reports.generate_access_log_secrets()
        book_name = "1С_Журнал_доступа"
        sheet_name = "Доступы"
        book_info = reports.save_data_to_book(tbl_data, PUT_KT, book_name, sheet_name,
                                              dict_headers)
        return [book_info]

    gen_save_send(CHAT_ID, NAME_MAINTAIN, fnc_gen_access_log)
    # ================== Реестр документов Докс====================
    NAME_MAINTAIN = 'Реестр документов КТ Докс'

    def fnc_gen_register_docs():
        tbl_data, dict_headers = reports.generate_register_of_commercial_secrets_docs(test_mode=debug)

        info_save_rows = []
        for it in tbl_data:
            result_save = reports.save_data_to_book(it["rows"], PUT_KT, it["book"],
                                                    it["sheet"], dict_headers)
            info_save_rows.append(result_save)
        return info_save_rows

    gen_save_send(CHAT_ID, NAME_MAINTAIN, fnc_gen_register_docs)


    # ================== Реестр документов ====================
    NAME_MAINTAIN = 'Реестр документов КТ 1С'

    def fnc_gen_register():
        tbl_data, dict_headers = reports.generate_register_of_commercial_secrets(test_mode=debug)

        info_save_rows = []
        for it in tbl_data:
            result_save = reports.save_data_to_book(it["rows"], PUT_KT, it["book"],
                                                    it["sheet"], dict_headers)
            info_save_rows.append(result_save)
        return info_save_rows

    gen_save_send(CHAT_ID, NAME_MAINTAIN, fnc_gen_register)
def update_secrets_b24():
    def fnc_gen_register():
        from b24_kt_month import export_month
        result = export_month(KT_REPORT_PATH)
        logger.info('Реестр КТ Битрикс24: %s, путь %s, срез %s, строк %s',
                    result.status, result.path, result.through, result.rows)
        if result.status == 'saved':
            return [f'→ {result.path.name}, строк {result.rows}, данные по {result.through:%d.%m.%Y}']
        return None

    gen_save_send(KT_REPORT_CHAT_ID, 'Реестр выгрузок КТ Битрикс24', fnc_gen_register)


data = F.now()

CALC_SINCHRONS = True
CALC_user_calendar = True

metka = ''

vrem = 600 # 10 минут

counter_timer_middle = 3600 * 24 # каждые 24 часа обновление
count_reset_middle = 3600 * 0.5  # каждые 0.5 часа сброс

counter_timer_2h = 3600 * 2
count_reset_2h = 3600 * 2  # каждые 2 часа обновление

counter_timer = 3600 * 0.5
count_reset = 3600 * 0.5  # каждые 0.5 часа обновление

class IntervalTrigger:
    """
    Триггер «раз в N минут» с опцией «заряжен сразу».

    Параметры конструктора:
        name (str)        — имя для логов.
        interval_min (int|float) — интервал срабатывания в минутах.
        charged (bool)    — если True, экземпляр СРАЗУ считается набравшим
                            интервал: первый же подходящий по окну тик
                            сработает. Нужно, чтобы после рестарта
                            не пропустить ночное окно.
                            По умолчанию False (копится с нуля).

    Пример:
        t24h = IntervalTrigger('ночная обработка', 24*60, charged=True)
        t2h  = IntervalTrigger('раз в 2ч',        2*60)
        t30m = IntervalTrigger('раз в 30м',       30)

        while True:
            t24h.tick(10); t2h.tick(10); t30m.tick(10)

            # окно проверяем снаружи, до consume()
            if t24h.is_due() and (current_hour >= 23 or current_hour <= 6):
                t24h.consume()
                do_treatment_24h()

            if t2h.is_due_and_consume():
                do_2h()

            if t30m.is_due_and_consume():
                do_30m()
    """

    def __init__(self, name: str, interval_min: float, charged: bool = False):
        if interval_min <= 0:
            raise ValueError('interval_min должен быть > 0')
        self.name = name
        self.interval_min = interval_min
        # charged=True → интервал уже «набран», is_due() сразу True
        self._elapsed_min = interval_min if charged else 0.0

    def tick(self, minutes: float) -> None:
        """Сообщить, что прошло `minutes` минут."""
        if minutes <= 0:
            raise ValueError('minutes должен быть > 0')
        self._elapsed_min += minutes

    def is_due(self) -> bool:
        """Только смотрит. НЕ сбрасывает. Безопасно для проверок в окне."""
        return self._elapsed_min >= self.interval_min

    def consume(self) -> None:
        """Сбросить счётчик. Вызывать, когда реально сработали."""
        self._elapsed_min = 0.0

    def is_due_and_consume(self) -> bool:
        """Удобный шорткат: check + reset. Для триггеров без окна."""
        if self._elapsed_min >= self.interval_min:
            self._elapsed_min = 0.0
            return True
        return False

    def mark_due(self) -> None:
        """Принудительно зарядить (например, по внешнему событию)."""
        self._elapsed_min = self.interval_min

    def reset(self) -> None:
        self._elapsed_min = 0.0

    @property
    def elapsed_min(self) -> float:
        return self._elapsed_min

    def __repr__(self) -> str:
        return f'<IntervalTrigger {self.name!r}: {self._elapsed_min:.1f}/{self.interval_min} мин>'

class FinishDay():
    def __init__(self):
        self.flag_finished:bool = False

    def _day_started(self):
        self.flag_finished = False

    def _day_treated(self):
        self.flag_finished = True
    
    def processing(self,current_hour:int):
        if (6 < current_hour <= 23):  # 27.10.2026
            print('Заряжено')
            self._day_started()
            return
        if not self.flag_finished and (0 <= current_hour <= 6):  # 27.10.2026
            print('Обработка')
            if self._day_treatment():
                self._day_treated()
            pass

    def _day_treatment(self)->bool:
        try:
            instance = AutoBreaks()
            with decorated_log('Приостановка групповых нарядов') as group_result:
                instance.pause_group_naryads()
            with decorated_log('Приостановка одиночных нарядов') as single_result:
                instance.pause_single_naryads()
        except Exception as e:
            logger.error(f'Создание перерывов ошибка: {type(e).__name__}: {e}', exc_info=True,
                         extra={'traceback_text': traceback.format_exc()})
            return False
        return group_result['success'] and single_result['success']


t24h = IntervalTrigger('раз в 24ч', interval_min=24 * 60, charged=True) # каждые 24 часа обновление
t24h_1C_kt = IntervalTrigger('реестр КТ 1С', interval_min=24 * 60, charged=True) # каждые 24 часа обновление
t24h_b24_kt = IntervalTrigger('реестр выгрузок КТ Битрикс24', interval_min=24 * 60)
t2h  = IntervalTrigger('раз в 2ч',  interval_min=2 * 60) # каждые 2 часа обновление
t30m = IntervalTrigger('раз в 30м', interval_min=30) # каждые 0.5 часа обновление
t10m = IntervalTrigger('раз в 10м', interval_min=10) # каждые 10 мин обновление
if bool('test') == False:
    update_secrets(True)
    #update_secrets_b24()
    quit()


finish_day_o = FinishDay() #«ровно один раз за ночь, рестарт не страшен, пропуск ночи — страшен».
while True:
    t24h.tick(vrem/60) #«раз в 24ч от последнего выстрела, рестарт сбрасывает прогресс, пропуск окна переживается»
    t24h_b24_kt.tick(vrem/60)
    t24h_1C_kt.tick(vrem/60)
    t2h.tick(vrem/60)
    t30m.tick(vrem/60)
    t10m.tick(vrem/60)

    print(f'{F.now()} {t24h} | {t2h} | {t30m}')


    current_hour = datetime.now().hour
    try:
        finish_day_o.processing(current_hour) #Приостановка групповых и одиночных нарядов

        if t24h_1C_kt.is_due() and (current_hour >= 23 or current_hour <= 3):
            t24h_1C_kt.consume()
            # ============== Обновление данных по КТ ==============
            print(f'{F.now()} Start update KT 1C, Docs')
            update_secrets()
            print(f'{F.now()} End update KT 1C, Docs')
            # ============================================================

        if (
            CFG.app_constants.IS_SERVER
            and t24h_b24_kt.is_due_and_consume()
        ):
            update_secrets_b24()

        if t10m.is_due_and_consume():
            print(f'#==={F.now()}====#')
            print(f'Расчет производительности')
            metka = 'подготовка расчета производительности '
            recalc_power_for_tv()

        if t30m.is_due_and_consume():
            # обновление статусов КПЛ ТЧ
            # check_and_calc_plan_kpl()
            try:
                if CALC_SINCHRONS:
                    print('\n')
                    check_and_calc_plan_kpl()
            except Exception as e:
                logger.error('Неудачная попытка обновления статусов КПЛ ТЧ', exc_info=e)

            # # обновление материалов 23.09.25
            # try:
            #     if CALC_SINCHRONS:
            #         print('\n')
            #         nomen_erp.obn_mat_erp_file(db_mater)
            #     pass
            # except:
            #     print(f'Не удачная попытка обновления материалов')

            # обновление выпусков db.kplan releases_from_erp
            try:
                if CALC_SINCHRONS:
                    upload_two_years_docs_releases(True)
                pass
            except Exception as e:
                logger.error(f'Неудачная попытка обновления выпусков', exc_info=e)

        if t2h.is_due_and_consume():
            # Выставление статусов
            if CALC_SINCHRONS:
                try:
                    sync_prepared_without_zero()
                except Exception:
                    logger.exception('Ошибка повторной сверки статусов КПЛ')
            ## обновление сотрудников
            try:
                if CALC_SINCHRONS:
                    with decorated_log('Синхронизация подразделений / структуры предприятия'):
                        update_organization_structure()
                        update_podrazdeleniya()
                        update_employee_registr_states_from_1c()
                        update_emploee_to_db_from_1c(True)
                history_ok = fill_worker_history()
                professions_ok = fill_professions()
                if CALC_user_calendar:
                    with decorated_log('Синхронизация календарей user_calendar'):
                        user_calendar.main(refresh_employee=bool(history_ok and professions_ok))
            except Exception as e:
                logger.error(f'Неудачная попытка обновления сотрудников', exc_info=e)

            try:
                print('\n')
                calc_fact_naruads_for_kpl()
            except Exception as e:
                logger.error(f'Неудачная попытка обновления Факт нарядов для плана', exc_info=e)

        if t24h.is_due() and current_hour >= 0 and current_hour <= 6: #01.09.25
            t24h.consume()
            try:
                instance = AutoBreaks()
                with decorated_log('Приостановка групповых нарядов'):
                    instance.pause_group_naryads()
                with decorated_log('Создание перерывов'):
                    instance.run()
            except Exception as e:
                logger.error('Создание перерывов ошибка', exc_info=e)

            ## обновление update_napravl_deyat
            try:
                if CALC_SINCHRONS:
                    update_napravl_deyat()
            except Exception as e:
                logger.error('Ошибка при попытке обновить db_kplan.napravl_deyat', exc_info=e)

            ## обновление dolgn_etap
            try:
                if CALC_SINCHRONS:
                    update_dolgn_etap()
            except Exception as e:
                logger.error(f'Ошибка при обновлении db_naryad.dolgn_etap', exc_info=e)

            ## обновление видов работ
            try:
                if CALC_SINCHRONS:
                    update_vid_rab_from_1c()
            except:
                print(f'Не удачная попытка обновление видов работ')

            # обновление месячного отчета
            try:
                if CALC_SINCHRONS:
                    print('\n')
                    calc_execute_month_plan()
                pass
            except:
                print(f'Не удачная попытка обновления месячного отчета')

            try:
                check_plan_fact_workforce_tables() #23.09.25
            except:
                print(f'Не удачная попытка обновления плановых и фактических мощностей')

            try:
                plan_it_form_b24() #23.09.25
            except:
                print(f'Не удачная попытка обновления плана ИТ из Б24')
            ## скачивание плана ИТ Б24

            try: #28.10.25
                """Чистка кэша БД"""
                DbCacheCleaner.clean()
            except Exception as e:
                logger.error(f'Ошибка чистки временных таблиц', exc_info=e)

    except KeyboardInterrupt:
        logger.info('Перезагрузка...')
        sys.exit()
    except Exception as e:
        logger.error('Критическая ошибка в основном цикле', exc_info=e) # 24.06.2026
        import traceback
        tb_to_str = traceback.print_exc()
        print(tb_to_str)
        print(f'Ошибка {metka}')
    finally:
        print('Цикл ожидание.')
        time.sleep(vrem)
# pyinstaller.exe --onefile Reiting.py
