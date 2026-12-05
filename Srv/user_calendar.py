import sys
from collections import defaultdict

from project_cust_38.Cust_prod_calendar import ProdCalendar
from project_cust_38 import dynamic_db_models as DDM
import datetime
import project_cust_38.Cust_Functions as F
import project_cust_38.Cust_SQLite as CSQ
import project_cust_38.Cust_mes as CMS
import project_cust_38.api_erp_commands as APIERP
from project_cust_38 import Cust_b24 as CB24
import project_cust_38.Cust_config as CFG
import copy

#F.test_path()
put_db = F.bdcfg('BD_users')
put_emploee = F.tcfg('employee')
db_kplan = F.bdcfg('DB_kplan')
db_files = CFG.Config.project.db_files
plecho = 15
WEEK_STEP_DAYS = -7



def count_empl_by_workforce(tabel_workforce,date_str,count_rab_day,podr,DICT_PODRAZD):
    data_month = tabel_workforce[date_str]
    summ_minutes = 0
    for key in data_month.keys():
        if key.startswith(podr):
            summ_minutes += data_month[key]/480
    count = summ_minutes/count_rab_day
    # ========db mnts_plan учет больных и прогулов по статистике ==========================
    statistic_deficit_emploers_time_percent = 0
    if podr in DICT_PODRAZD:
        statistic_deficit_emploers_time_percent = DICT_PODRAZD[podr]['statistic_deficit_emploers_time_percent']
    count *= (1 - statistic_deficit_emploers_time_percent / 100)
    # ========
    return round(count,2)


def count_empl(podr, spis_empl, DICT_PODRAZD, DICT_MNTS_PLAN, month,count_rab_day):
    count = 0
    #if month in DICT_MNTS_PLAN and DICT_PODRAZD[podr]['mnts_plan_names'] != '':
    #    list_mnts_fields = DICT_PODRAZD[podr]['mnts_plan_names'].split(';')
    #    for mnts_field in list_mnts_fields:
    #        if mnts_field in DICT_MNTS_PLAN[month]:
    #            count += DICT_MNTS_PLAN[month][mnts_field]
    #        else:
    #            print(f'{mnts_field} not in DICT_MNTS_PLAN[month]')
    #    count /= count_rab_day
    #    #========db mnts_plan учет больных и прогулов по статистике ==========================
    #    count *= (1 - DICT_MNTS_PLAN[month]['statistic_deficit_emploers_time_percent']/100)
    #    # ========
    #    return round(count,2)

    name_podr_ERP = ''
    if podr in DICT_PODRAZD:
        name_podr_ERP = DICT_PODRAZD[podr]['Наименование_ЕРП']
    else:
        print(f'{podr} не найден в DICT_PODRAZD')
    if name_podr_ERP is None:
        print(f'{podr} в DICT_PODRAZD is None')
        sys.exit()
    for i in range(len(spis_empl)):
        if name_podr_ERP in spis_empl[i][4]:
            count += 1


    return count * 0.762

def count_rab_days(clnd_dict):
    count= 0
    for i in clnd_dict:
        if clnd_dict[i].value == 0:
            count+=1
    return count
def add_jurnal_kplan(dict_podr, res, ima_table_jurnal_kplan,spis_empl,DICT_PODRAZD,DICT_MNTS_PLAN,month_str):

    list_podr_range = []
    for i in range(len(dict_podr)):
        for name in dict_podr.keys():
            if dict_podr[name]['Порядок'] == i:
                list_podr_range.append(name)
    cols = []
    cols_stat = ['', 'Выходные']
    cols_dn = ['podr', 'День недели']
    row_empl = []
    count_rab_day = count_rab_days(res)
    for i in range(len(list_podr_range)):
        row_empl.append([])
        row_empl[-1].append(list_podr_range[i])
        row_empl[-1].append(count_empl(dict_podr[list_podr_range[i]]['Наименование'],spis_empl,DICT_PODRAZD,DICT_MNTS_PLAN, month_str,count_rab_day))

    for i in res:
        cols.append('d_' + i.replace('.', '_'))
        cols_stat.append(res[i].value)
        cols_dn.append(F.strtodate(i, '%Y.%m.%d').weekday() + 1)
        for podr in row_empl:
            if res[i].value == 1:
                podr.append(0)
            else:
                podr.append(8 * podr[1])
    text = ' INTEGER, '.join(cols)
    frase_tmp = f"""CREATE TABLE IF NOT EXISTS {ima_table_jurnal_kplan}(
                           Пномер INTEGER PRIMARY KEY AUTOINCREMENT NOT NULL UNIQUE ON CONFLICT ROLLBACK,
                           Подразделение TEXT,
                            Примечание TEXT,
                           {text} INTEGER);
                        """
    CSQ.create_db_sql_c(db_kplan, frase_tmp)
    CSQ.add_line_into_db_sql_c(db_kplan, ima_table_jurnal_kplan, [cols_stat])
    CSQ.add_line_into_db_sql_c(db_kplan, ima_table_jurnal_kplan, [cols_dn])
    CSQ.add_line_into_db_sql_c(db_kplan, ima_table_jurnal_kplan, row_empl)
    print(f'    Добавлен {ima_table_jurnal_kplan}')


def add_tbl_empl(DICT_EMPLOYEE,res,ima_table_empl,dict_rab_vrema):
    cols = []
    cols_stat = ['', 'Выходные']
    cols_dn = ['ФИО', 'День недели']
    row_empl = []
    for empl in DICT_EMPLOYEE:
        if empl['Статус'] == "":
            continue
        row_empl.append([])
        row_empl[-1].append(f"{empl['ФИО']} {empl['Должность']}")
        row_empl[-1].append('')
    for i in res:
        cols.append('d_' + i.replace('.', '_'))
        cols_stat.append(res[i].value)
        cols_dn.append(F.strtodate(i, '%Y.%m.%d').weekday() + 1)
        for rc in row_empl:
            if res[i].value == 1:
                rc.append(0)
            else:
                norma = 8
                if ' '.join(rc[0].split()[:3]) in dict_rab_vrema:
                    norma = dict_rab_vrema[' '.join(rc[0].split()[:3])]
                rc.append(norma)
    text = ' INTEGER, '.join(cols)
    frase_tmp = f"""CREATE TABLE IF NOT EXISTS {ima_table_empl}(
                       Пномер INTEGER PRIMARY KEY AUTOINCREMENT NOT NULL UNIQUE ON CONFLICT ROLLBACK,
                       ФИО TEXT,
                        Примечание TEXT,
                       {text} INTEGER);
                    """
    CSQ.create_db_sql_c(put_db, frase_tmp)
    CSQ.add_line_into_db_sql_c(put_db, ima_table_empl, [cols_stat])
    CSQ.add_line_into_db_sql_c(put_db, ima_table_empl, [cols_dn])
    CSQ.add_line_into_db_sql_c(put_db, ima_table_empl, row_empl)
    print(f'    Добавлен {ima_table_empl}')


def add_tbl_jurnaltdz(list_rc,res,ima_table_empl):
    cols = []
    cols_stat = ['', 'Выходные']
    cols_dn = ['РЦ', 'Отв./День недели']
    row_rc = []
    for rc in list_rc.keys():
        if rc[:3] == '010' and rc[-2:] == '00' and '0000' not in rc:
            row_rc.append([])
            row_rc[-1].append(rc)
            row_rc[-1].append(list_rc[rc]['Отв_мастер_тдз'])
    for i in res:
        cols.append('d_' + i.replace('.', '_'))
        cols_stat.append(res[i].value)
        cols_dn.append(F.strtodate(i, '%Y.%m.%d').weekday() + 1)
        for rc in row_rc:
            if res[i].value == 1:
                rc.append(1)
            else:
                rc.append(0)
    text = ' INTEGER, '.join(cols)
    frase_tmp = f"""CREATE TABLE IF NOT EXISTS {ima_table_empl}(
                       Пномер INTEGER PRIMARY KEY AUTOINCREMENT NOT NULL UNIQUE ON CONFLICT ROLLBACK,
                       РЦ TEXT,
                        Примечание TEXT,
                       {text} INTEGER);
                    """
    CSQ.create_db_sql_c(put_db, frase_tmp)
    CSQ.add_line_into_db_sql_c(put_db, ima_table_empl, [cols_stat])
    CSQ.add_line_into_db_sql_c(put_db, ima_table_empl, [cols_dn])
    CSQ.add_line_into_db_sql_c(put_db, ima_table_empl, row_rc)
    print(f'    Добавлен {ima_table_empl}')

def add_tbl_eq(row_equip, res, ima_table_eq):
    row_equip_tmp = copy.deepcopy(row_equip)
    cols = []
    cols_stat = ['', 'Выходные']
    cols_dn = ['Пномер_оборудования', 'День недели']
    for i in res:
        cols.append('d_' + i.replace('.', '_'))
        cols_stat.append(res[i].value)
        cols_dn.append(F.strtodate(i, '%Y.%m.%d').weekday() + 1)
        for rc in row_equip_tmp:
            kol_vo = rc[0]
            if res[i].value == 1:
                rc.append(24*kol_vo)
            else:
                rc.append(24*kol_vo)
    for rc in row_equip_tmp:
        rc.pop(0)
    text = ' INTEGER, '.join(cols)
    frase_tmp = f"""CREATE TABLE IF NOT EXISTS {ima_table_eq}(
                       Пномер INTEGER PRIMARY KEY AUTOINCREMENT NOT NULL UNIQUE ON CONFLICT ROLLBACK,
                       Пномер_оборудования INTEGER,
                        Примечание TEXT,
                       {text} INTEGER);
                    """
    CSQ.create_db_sql_c(put_db, frase_tmp)
    CSQ.add_line_into_db_sql_c(put_db, ima_table_eq, [cols_stat])
    CSQ.add_line_into_db_sql_c(put_db, ima_table_eq, [cols_dn])
    CSQ.add_line_into_db_sql_c(put_db, ima_table_eq, row_equip_tmp)
    print(f'    Добавлен {ima_table_eq}')

def add_tbl_rm(row_rm, res, ima_table_rm):
    row_rm_tmp = copy.deepcopy(row_rm)
    cols = []
    cols_stat = ['', 'Выходные']
    cols_dn = ['Пномер_рм', 'День недели']
    for i in res:
        cols.append('d_' + i.replace('.', '_'))
        cols_stat.append(res[i].value)
        cols_dn.append(F.strtodate(i, '%Y.%m.%d').weekday() + 1)
        for rc in row_rm_tmp:
            if res[i].value == 1:
                rc.append(96)
            else:
                rc.append(96)
    text = ' INTEGER, '.join(cols)
    frase_tmp = f"""CREATE TABLE IF NOT EXISTS {ima_table_rm}(
                       Пномер INTEGER PRIMARY KEY AUTOINCREMENT NOT NULL UNIQUE ON CONFLICT ROLLBACK,
                       Пномер_рм INTEGER,
                        Примечание TEXT,
                       {text} INTEGER);
                    """
    CSQ.create_db_sql_c(put_db, frase_tmp)
    CSQ.add_line_into_db_sql_c(put_db, ima_table_rm, [cols_stat])
    CSQ.add_line_into_db_sql_c(put_db, ima_table_rm, [cols_dn])
    CSQ.add_line_into_db_sql_c(put_db, ima_table_rm, row_rm_tmp)
    print(f'    Добавлен {ima_table_rm}')

def reload_tbl_empl_old(ima_table_empl, LIST_DICT_EMPLOYEE_FULL, res, dict_rab_vrema):
    USE_SINCHRON_FACT_TIME = False
    list_erp_tabels = []
    if 'mtdz' in ima_table_empl:
        USE_SINCHRON_FACT_TIME =True

    week_step = F.datetostr(F.date_add_days(F.now(''),WEEK_STEP_DAYS,'',''),"mtdz_%Y_%m_01")
    now_month = F.strtodate(F.now()).month
    iter_month = F.strtodate(ima_table_empl, "mtdz_%Y_%m_01").month
    is_previous_month = now_month > iter_month
    if USE_SINCHRON_FACT_TIME and (ima_table_empl == F.now("mtdz_%Y_%m_01") or week_step == ima_table_empl):
        ПериодРегистрации = F.datetostr(F.strtodate(ima_table_empl,"mtdz_%Y_%m_%d"),"ДАТАВРЕМЯ(%Y, %m, %d)")
        ПериодРегистрации_str = F.datetostr(F.strtodate(ima_table_empl, "mtdz_%Y_%m_%d"), "%d.%m.%Y")
        text = f"""
       ВЫБРАТЬ
    ТабельУчетаРабочегоВремениДанныеОВремени.Сотрудник.Наименование КАК Сотрудник,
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
ГДЕ
    (ВЫРАЗИТЬ(ТабельУчетаРабочегоВремениДанныеОВремени.Ссылка.Комментарий КАК СТРОКА(20))) = "Фактическая явка"
    И ТабельУчетаРабочегоВремениДанныеОВремени.Ссылка.ПериодРегистрации = {ПериодРегистрации}

СГРУППИРОВАТЬ ПО
    ТабельУчетаРабочегоВремениДанныеОВремени.Сотрудник.Наименование
    """

        key, result_req = APIERP.get_wet_request(text=text)
        if key != 200:
            print(f'Ошибка получения данных из ЕРП')
            return
        if not result_req['data']:
            print(f'Табели Факт. явки за  {ПериодРегистрации_str} пуст')
            return
        else:
            list_erp_tabels = result_req['data']

    def calc_summ_time(fio:str, day:str)->int|float:
        summ = 0
        name_field_erp = F.datetostr(F.strtodate(day,"d_%Y_%m_%d"),"Часов%#d")
        for item in list_erp_tabels:
            if item['Сотрудник'] == fio:
                for erp_day, erp_val_item in item.items():
                    if erp_day == name_field_erp:
                        summ+=erp_val_item

        return summ

    def update_time_fields(res,Пномер,start=None, end = None, clear=False):
        if start == None:
            for item in res:
                start = F.strtodate(item, "%Y.%m.%d")
                break

        if end == None:
            for item in res:
                end = F.strtodate(item, "%Y.%m.%d")


        list_fields = ['"Примечание"']
        list_times = ["'Увольнение'"]
        for i in res:
            obj_date_res = F.strtodate(i, "%Y.%m.%d")
            if obj_date_res >=  start and obj_date_res <= end:
                list_fields.append(F.datetostr(obj_date_res, 'd_%Y_%m_%d'))
                if clear:
                    list_times.append("0")
                else:
                    if res[i].value == 1:
                        list_times.append('0')
                    else:
                        list_times.append('8')

        CSQ.custom_request_c(put_db, f"""UPDATE "{ima_table_empl}" SET ({', '.join(list_fields)}) = 
                 ({', '.join(list_times)}) WHERE "Пномер" = {Пномер};""")

    custom_request_c = f"""SELECT * FROM "{ima_table_empl}" WHERE "Пномер" > 2 and "ФИО" != '';"""
    list_from_scedule_month = CSQ.custom_request_c(put_db, custom_request_c,rez_dict=True)
    list_to_add_scedule = []
    print(f'    Обновление времени {ima_table_empl} ')
    used_indexes = set()
    for empl in LIST_DICT_EMPLOYEE_FULL:
        if empl['Режим'] == 'Абстракт': # or empl['Статус'] == 'Увольнение':
                continue
        fio = empl['ФИО']
        Пномер = None

        for idx, item_scedule in enumerate(list_from_scedule_month):
            if f"{fio} {empl['Должность']}" == item_scedule['ФИО']:
                if USE_SINCHRON_FACT_TIME and list_erp_tabels:
                    Пномер = item_scedule['Пномер']# Если юзер найден в табеле то обновляем его
                    used_indexes.add(idx)
                    for day, val in item_scedule.items():
                        if 'd_' in day:
                            erp_val = calc_summ_time(fio,day)
                            if erp_val != val:
                                CSQ.custom_request_c(
                                    put_db,
                                    f"""UPDATE "{ima_table_empl}" SET "{day}" = {erp_val} WHERE "Пномер" = {Пномер};""")
                                print(f"        {fio}   {empl['Должность']}    {F.datetostr(F.strtodate(day, 'd_%Y_%m_%d'),'%d.%m.%Y')},  было {val} / стало {erp_val} час." )

                break
        if Пномер == None and not is_previous_month: # Если юзер не найден в табеле то добавляем его

            strok = [f"{fio} {empl['Должность']}", '']
            tek_dat = F.now('')  # Если он удален
            if empl['ДатаИзмененияДолжности'] != '':
                tek_dat = F.strtodate(empl['ДатаИзмененияДолжности'], "%Y-%m-%d")
            for i in res:
                if F.strtodate(i, "%Y.%m.%d") <= tek_dat:
                    strok.append(0)
                else:
                    if res[i].value == 1:
                        strok.append(0)
                    else:
                        norma = 8
                        if fio in dict_rab_vrema:
                            norma = dict_rab_vrema[fio]
                        strok.append(norma)
            list_to_add_scedule.append(strok)
    # ++ 04.07.25 по задаче 100056115 (Задвоение времени при смене должности + ошибка в отчете из-за дубликатов имен)
    for idx, item_scedule in enumerate(list_from_scedule_month):
        if idx not in used_indexes and item_scedule['Примечание'] != 'Увольнение':
            fields_to_update = {'Примечание': 'Увольнение'}
            pk = item_scedule['Пномер']
            for key, val in item_scedule.items():
                if F.is_date(key, 'd_%Y_%m_%d'):
                    fields_to_update[key] = 0
            fields = ','.join(f'"{key}" = {val!r}' for key, val in fields_to_update.items())
            CSQ.custom_request_c('SRV:BD_users.db', f'UPDATE "{ima_table_empl}" SET {fields} WHERE "Пномер" = {pk}')
    # -- 04.07.25

    for empl in LIST_DICT_EMPLOYEE_FULL:
        if is_previous_month:
            continue
        if empl['Режим'] == 'Абстракт' or empl['Статус'] != 'Увольнение':
            continue
        Пномер = None
        for item_scedule in list_from_scedule_month:
            if f"{empl['ФИО']} {empl['Должность']}" == item_scedule['ФИО'] and item_scedule['Примечание'] != 'Увольнение':
                Пномер = item_scedule['Пномер']
                break
        if Пномер == None:
            continue
        tek_dat =F.now("")# Если юзер ! найден в табеле
        if empl['ДатаИзмененияДолжности'] != '':
            tek_dat = F.strtodate(empl['ДатаИзмененияДолжности'], "%Y-%m-%d")
        else:
            tek_dat = F.strtodate(F.start_end_dates_c(tek_dat,format_in='',format_out="%Y-%m-%d",vid='m')[0])
            CSQ.custom_request_c(
                put_db,
                f"""UPDATE "{ima_table_empl}" SET "Примечание" = '{empl['Статус']}' WHERE "Пномер" = {Пномер};""")
        update_time_fields(res,Пномер,tek_dat,None,True)

    if len(list_to_add_scedule)>0:
        CSQ.add_line_into_db_sql_c(put_db, ima_table_empl, list_to_add_scedule)
    print(f'        delete duplicaters')
    delete_duplicates(put_db,ima_table_empl,'ФИО')


#++12.11.25
def load_employee_attendance(month):
    ПериодРегистрации = month.strftime('ДАТАВРЕМЯ(%Y, %m, %d)')
    text = f"""
ВЫБРАТЬ
    УНИКАЛЬНЫЙИДЕНТИФИКАТОР(ТабельУчетаРабочегоВремениДанныеОВремени.Сотрудник.ФизическоеЛицо.Ссылка) КАК Ref_Физлица,
    УНИКАЛЬНЫЙИДЕНТИФИКАТОР(ТабельУчетаРабочегоВремениДанныеОВремени.Сотрудник.Ссылка) КАК Ref,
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
ГДЕ
    (ВЫРАЗИТЬ(ТабельУчетаРабочегоВремениДанныеОВремени.Ссылка.Комментарий КАК СТРОКА(20))) = "Фактическая явка"
    И ТабельУчетаРабочегоВремениДанныеОВремени.Ссылка.ПериодРегистрации = {ПериодРегистрации}
СГРУППИРОВАТЬ ПО
    ТабельУчетаРабочегоВремениДанныеОВремени.Сотрудник.Ссылка,
    ТабельУчетаРабочегоВремениДанныеОВремени.Сотрудник.ФизическоеЛицо.Ссылка
    """
    code, response = APIERP.get_wet_request(text=text)
    if code != 200 or not isinstance(response, dict) or not isinstance(response.get('data'), list):
        print(f'[user_calendar] Не получен табель 1С за {month:%Y-%m}')
        return None
    return response['data']


def load_employee_history(organizations):
    org_keys = [organization.Организация_Key for organization in organizations if organization.Организация_Key]
    if not org_keys:
        return []
    query = f"""
        SELECT h."ФизическоеЛицо_Key", h."Сотрудник_Key", h."Организация_Key",
               h."Период", h."Событие", p."Наименование" AS "ФИО",
               j."Наименование" AS "Должность"
        FROM "КадроваяИстория" h
        LEFT JOIN "ФизическиеЛица" p ON p."ФизическоеЛицо_Key" = h."ФизическоеЛицо_Key"
        LEFT JOIN "Должности" j ON j."Ref_Key" = h."Должность_Key"
            AND j."Организация_Key" = h."Организация_Key" AND j."Подразделение_Key" = h."Подразделение_Key"
        WHERE h."Организация_Key" IN ({CSQ.questions_for_mask(org_keys)})
          AND h."Событие" <> 'Неподтвержденные данные'
        ORDER BY h."Период", h.id
    """
    return CSQ.custom_request_c(put_db, query, rez_dict=True, list_of_lists_c=[org_keys])


def employee_month_positions(history, days):
    known = defaultdict(set)
    events = defaultdict(list)
    for row in history:
        person = row['ФизическоеЛицо_Key']
        contract = row['Сотрудник_Key']
        fio = (row['ФИО'] or '').strip()
        profession = (row['Должность'] or '').strip()
        label = ' '.join(f'{fio} {profession}'.split()) if fio and profession not in ('', '-', '+') else None
        if label:
            known[label].add(person)
        if person and contract:
            day = datetime.date.fromisoformat(str(row['Период'])[:10])
            if day <= days[-1]:
                events[person, contract].append((day, label, row['Событие'] == 'Увольнение', row['Организация_Key']))

    positions = defaultdict(set)
    slots = {}
    fired = set()
    active_at_end = set()
    for key, records in events.items():
        if len({record[3] for record in records}) != 1:
            continue
        state = None
        slots[key] = {}
        index = 0
        for day in days:
            while index < len(records) and records[index][0] <= day:
                state = records[index]
                index += 1
                event_day, label, dismissed, _ = state
                if event_day == day and label:
                    positions[label].add(key)
                    if dismissed:
                        fired.add(label)
            if state is None:
                continue
            event_day, label, dismissed, _ = state
            if label and (not dismissed or event_day == day):
                positions[label].add(key)
                slots[key][day] = label
                if not dismissed and day == days[-1]:
                    active_at_end.add(label)
    return known, positions, slots, fired - active_at_end


def reload_tbl_employee(ima_table_empl, history, res, today):
    days = sorted(datetime.date.fromisoformat(day.replace('.', '-')) for day in res)
    columns = [day.strftime('d_%Y_%m_%d') for day in days]
    known, positions, slots, fired = employee_month_positions(history, days)
    sync_fact = days[0] <= today
    raw_attendance = load_employee_attendance(days[0]) if sync_fact else []
    confirmed = set()
    incomplete = set()
    invalid_rows = 0
    empty_ref = '00000000-0000-0000-0000-000000000000'
    totals = defaultdict(lambda: [0] * len(days))
    for item in raw_attendance or []:
        if not isinstance(item, dict):
            invalid_rows += 1
            continue
        key = (item.get('Ref_Физлица'), item.get('Ref'))
        if any(not isinstance(ref, str) or ref.strip() in ('', empty_ref) for ref in key):
            invalid_rows += 1
            continue
        hours = [item.get(f'Часов{day.day}') for day in days]
        dates = slots.get(key, {})
        if key in confirmed or any(not isinstance(value, (int, float)) or
                                   (value != 0 and not dates.get(day)) for day, value in zip(days, hours)):
            incomplete.add(key)
            continue
        confirmed.add(key)
        for i, (day, value) in enumerate(zip(days, hours)):
            if day in dates:
                totals[dates[day]][i] += value
    confirmed.difference_update(incomplete)
    incomplete_count = len(incomplete) + invalid_rows

    stored = CSQ.custom_request_c(put_db, f'''
        SELECT * FROM "{ima_table_empl}" WHERE "Пномер" > 2 ORDER BY "Пномер"
    ''', rez_dict=True)
    if not isinstance(stored, list):
        print(f'[user_calendar] Не прочитан {ima_table_empl}')
        return
    by_label = defaultdict(list)
    for row in stored:
        by_label[' '.join((row['ФИО'] or '').split())].append(row)

    def is_empty(row):
        return row['Примечание'] in (None, '', 'Увольнение') and all(row[name] in (None, 0) for name in columns)

    report = []
    to_delete = []
    conflicts = 0
    add_rows = []
    updates = []
    for label, contracts in positions.items():
        rows = by_label.get(label, [])
        used = [row for row in rows if not is_empty(row)]
        if len(known[label]) != 1 or len(used) > 1:
            conflicts += 1
            continue
        note = 'Увольнение' if label in fired else ''
        hours = totals[label] if contracts <= confirmed else None
        if not rows:
            add_rows.append([label, note, *(hours if hours is not None else [0] * len(days)), label])
            continue

        keep = (used or rows)[0]
        changes = {name: value for name, value in zip(columns, hours or []) if keep[name] != value}
        old_note = keep['Примечание']
        update_note = old_note in (None, '', 'Увольнение') and old_note != note
        if changes or update_note:
            updates.append([*[changes.get(name) for name in columns], note, keep['Пномер'], keep['ФИО']])
            for name, value in changes.items():
                report.append({'Сотрудник': label, 'Дата': name[2:], 'Время было / стало': f'{keep[name]} / {value}'})
        to_delete.extend(row for row in rows if row['Пномер'] != keep['Пномер'] and is_empty(row))

    if add_rows:
        fields = ', '.join(f'"{name}"' for name in columns)
        values = CSQ.questions_for_mask(['ФИО', 'Примечание', *columns])
        done = CSQ.custom_request_c(put_db, f'''
            INSERT INTO "{ima_table_empl}" ("ФИО", "Примечание", {fields})
            SELECT {values} WHERE NOT EXISTS (SELECT 1 FROM "{ima_table_empl}" WHERE "Пномер" > 2 AND "ФИО" = ?)
        ''', list_of_lists_c=add_rows)
        if done is False or done is None:
            print(f'[user_calendar] Новые строки {ima_table_empl} не добавлены')
            return
    if updates:
        assignments = ', '.join(f'"{name}" = COALESCE(?, "{name}")' for name in columns)
        done = CSQ.custom_request_c(put_db, f'''
            UPDATE "{ima_table_empl}" SET {assignments},
                "Примечание" = CASE WHEN COALESCE("Примечание", '') IN ('', 'Увольнение')
                                    THEN ? ELSE "Примечание" END
            WHERE "Пномер" = ? AND "ФИО" = ?
        ''', list_of_lists_c=updates)
        if done is False or done is None:
            print(f'[user_calendar] Значения {ima_table_empl} не обновлены')
            return
    if not sync_fact or (raw_attendance and not incomplete_count):
        for label in known.keys() - positions.keys():
            if len(known[label]) == 1:
                to_delete.extend(row for row in by_label.get(label, []) if is_empty(row))
    if to_delete:
        empty_days = ' AND '.join(f'COALESCE("{name}", 0) = 0' for name in columns)
        CSQ.custom_request_c(put_db, f'''
            DELETE FROM "{ima_table_empl}"
            WHERE "Пномер" = ? AND "Пномер" > 2 AND "ФИО" = ?
              AND COALESCE("Примечание", '') IN ('', 'Увольнение') AND {empty_days}
        ''', list_of_lists_c=[[row['Пномер'], row['ФИО']] for row in to_delete])
    if incomplete_count or conflicts:
        print(f'[user_calendar] {ima_table_empl}: неполных назначений 1С {incomplete_count}, конфликтных строк {conflicts}')
    # if report:
    #     CB24.B24Sender().send_msg_table_by_action(
    #         action='Корректировки данных', title='Обновление табеля МЕС', tbl=report,
    #     )


def delete_duplicates(put_db, tbl,name_row):
    CSQ.custom_request_c(put_db,f"""DELETE FROM "{tbl}" 
    WHERE rowid not in (select  min(rowid)
             from  {tbl} 
             group by {name_row});""")

def reload_tbl_eq(ima_table_eq, row_equip, res):
    row_equip_tmp = copy.deepcopy(row_equip)
    print(f'    {ima_table_eq} на месте')
    print(f'     обновление')
    custom_request_c = f'''
SELECT "Пномер_оборудования" 
FROM "{ima_table_eq}" 
WHERE "Пномер_оборудования" != '' AND "Пномер" > 2
'''
    rez = CSQ.custom_request_c(put_db, custom_request_c, hat_c=False)
    rez = [i[0] for i in rez]
    strok_rez = []
    for i in range(len(row_equip_tmp)):
        if row_equip_tmp[i][1] not in rez:
            strok = [row_equip_tmp[i][1], '']
            tek_dat = F.now()
            for day in res:
                if F.strtodate(day, "%Y.%m.%d") <= F.strtodate(tek_dat):
                    strok.append(0)
                else:
                    strok.append(24*row_equip_tmp[i][0])
            strok_rez.append(strok)
    CSQ.add_line_into_db_sql_c(put_db, ima_table_eq, strok_rez)


def reload_tbl_jurnaltdz(list_podr, ima_table_jurnaltdz):
    custom_request_c = f'SELECT * FROM "{ima_table_jurnaltdz}" '
    rez = CSQ.custom_request_c(put_db, custom_request_c, rez_dict=True)
    for i in range(len(rez)):
        if rez[i]['РЦ'] in list_podr:
            if rez[i]['Примечание'] != list_podr[rez[i]['РЦ']]['Отв_мастер_тдз']:
                CSQ.custom_request_c(put_db,f"""UPDATE "{ima_table_jurnaltdz}" SET "Примечание" 
                = '{list_podr[rez[i]['РЦ']]['Отв_мастер_тдз']}' WHERE "Пномер" = {rez[i]['Пномер']}""")


def reload_tbl_rm(ima_table_rm, row_rm, res):
    row_rm_tmp = copy.deepcopy(row_rm)
    print(f'    {ima_table_rm} на месте')
    print(f'     обновление')
    custom_request_c = f"""SELECT "Пномер_рм" FROM "{ima_table_rm}" WHERE "Пномер_рм" != '' AND "Пномер" > 2"""
    rez = CSQ.custom_request_c(put_db, custom_request_c, hat_c=False)
    rez = [i[0] for i in rez]
    strok_rez = []
    for i in range(len(row_rm_tmp)):
        if row_rm_tmp[i][0] not in rez:
            strok = [row_rm_tmp[i][0], '']
            tek_dat = F.now()
            for i in res:
                if F.strtodate(i, "%Y.%m.%d") <= F.strtodate(tek_dat):
                    strok.append(0)
                else:
                    strok.append(96)
            strok_rez.append(strok)
    CSQ.add_line_into_db_sql_c(put_db, ima_table_rm, strok_rez)


def reload_jurnal_kplan(dict_podr, res, ima_table_jurnal_kplan,spis_empl,DICT_PODRAZD,DICT_MNTS_PLAN,month_str,
                        tabel_workforce)->bool:
    fl_dirty = False
    def count_empl_adapt(month_str, tabel_workforce,DICT_PODRAZD,podr,count_rab_day,DICT_MNTS_PLAN,spis_empl):
        if month_str in tabel_workforce and DICT_PODRAZD[podr]['Группа_для_расч_норм_и_ганта'] != '':
            count_user = count_empl_by_workforce(tabel_workforce, month_str, count_rab_day, podr,DICT_PODRAZD)
            if count_user == 0:
                count_user = count_empl(podr, spis_empl, DICT_PODRAZD, DICT_MNTS_PLAN, month_str, count_rab_day)
        else:
            count_user = count_empl(podr, spis_empl, DICT_PODRAZD, DICT_MNTS_PLAN, month_str, count_rab_day)
        return count_user


    print(f'    {ima_table_jurnal_kplan} обновление')
    dict_podr_old = F.deploy_dict_c(CSQ.custom_request_c(db_kplan,f"""SELECT "Подразделение",
     "Примечание" FROM "{ima_table_jurnal_kplan}";""",rez_dict=True),'Подразделение')
    dict_to_add = dict()
    dict_to_edit = dict()
    count_rab_day = count_rab_days(res)
    for podr in dict_podr.keys():
        count_user = count_empl_adapt(month_str, tabel_workforce, DICT_PODRAZD, podr, count_rab_day, DICT_MNTS_PLAN,
                                      spis_empl)
        if podr not in dict_podr_old:
            dict_to_add[podr] = count_user
        else:
            if round( F.valm(dict_podr_old[podr]),3) != round(count_user,3):
                CSQ.custom_request_c(db_kplan,f"""UPDATE "{ima_table_jurnal_kplan}" SET "Примечание" = '{count_user}' WHERE "Подразделение" = '{podr}';""")
                fl_dirty = True
                dict_to_edit[podr] = count_user
    if len(dict_to_add) > 0:
        row_empl = []
        for name_podr, count_empl_int in dict_to_add.items():
            row_empl.append([])
            row_empl[-1].append(name_podr)
            row_empl[-1].append(count_empl_int)
        for date_clnd in res:
            for podr in row_empl:
                if res[date_clnd].value == 1:
                    podr.append(0)
                else:
                    podr.append(8 * podr[1])

        list_kol = CSQ.list_of_columns_c(db_kplan, ima_table_jurnal_kplan)[1:]
        CSQ.custom_request_c(db_kplan,f"""INSERT INTO "{ima_table_jurnal_kplan}" ({", ".join(list_kol)}) 
         VALUES ({CSQ.questions_for_mask(row_empl[0])})""",list_of_lists_c=row_empl)
        fl_dirty = True
        print(f'    Добавлены {dict_to_add}')

    if len(dict_to_edit) != 0:
        row_empl = []

        for podr in dict_to_edit.keys():
            row_empl.append([])
            row_empl[-1].append(podr)
            row_empl[-1].append(dict_to_edit[podr])
        list_kol = CSQ.list_of_columns_c(db_kplan, ima_table_jurnal_kplan)[1:]
        tmp_list_kol = [list_kol[0],list_kol[1]]
        for i, name_podr in enumerate(res):
            if F.now('') >= F.strtodate(name_podr, "%Y.%m.%d"):
                continue
            tmp_list_kol.append(list_kol[i + 2])
            for podr in row_empl:
                if res[name_podr].value == 1:
                    podr.append(0)
                else:
                    podr.append(8 * podr[1])
        for podr in row_empl:
            CSQ.custom_request_c(db_kplan,f"""UPDATE "{ima_table_jurnal_kplan}" SET ({", ".join(tmp_list_kol)}) 
             = ({CSQ.questions_for_mask(row_empl[0])}) WHERE Подразделение = "{podr[0]}";""",list_of_lists_c=[podr])
            fl_dirty = True
        print(f'    Изменены {dict_to_edit.keys()}')

    #==============UPDATE HOLYDAYS+++++++++++++++++
    dict_holy_old = CSQ.custom_request_c(db_kplan,f"""SELECT * FROM "{ima_table_jurnal_kplan}" WHERE "Пномер" = 1""", one=True, rez_dict=True)
    for k,v in dict_holy_old.items():
        if not F.is_date(k,'d_%Y_%m_%d'):
            continue
        date_for_api = F.datetostr(F.strtodate(k,'d_%Y_%m_%d'),"%Y.%m.%d")
        if v != int(res[date_for_api]):
            CSQ.custom_request_c(
                db_kplan,
                f"""UPDATE "{ima_table_jurnal_kplan}" SET "{k}" = {int(res[date_for_api])} WHERE "Пномер" = 1""")
            print(f'Обновлен выходной {ima_table_jurnal_kplan} - {k} было {v} стало {int(res[date_for_api])}')
            fl_dirty = True

    return fl_dirty



def check_empl(ima_table_empl, history, res, today):
    if not history:
        return
    days = sorted(res)
    columns = [f'd_{day.replace(".", "_")}' for day in days]
    fields = ', '.join(f'"{name}"' for name in columns)
    types = ', '.join(f'"{name}" REAL' for name in columns)
    schema = f'''
        CREATE TABLE IF NOT EXISTS "{ima_table_empl}" (
            "Пномер" {{primary_key}}, "ФИО" TEXT, "Примечание" TEXT, {types}
        )
    '''
    query = CSQ.SqlQuery(
        sqlite=schema.format(primary_key='INTEGER PRIMARY KEY AUTOINCREMENT'),
        postgres=schema.format(primary_key='BIGINT GENERATED BY DEFAULT AS IDENTITY (START WITH 3) PRIMARY KEY'),
    )
    done = CSQ.custom_request_c(put_db, query)
    if done is False or done is None:
        return
    done = CSQ.custom_request_c(put_db, f'''
        INSERT INTO "{ima_table_empl}" ("Пномер", "ФИО", "Примечание", {fields})
        VALUES ({CSQ.questions_for_mask(['Пномер', 'ФИО', 'Примечание', *columns])})
        ON CONFLICT("Пномер") DO NOTHING
    ''', list_of_lists_c=[
        [1, '', 'Выходные', *[res[day].value for day in days]],
        [2, 'ФИО', 'День недели', *[F.strtodate(day, '%Y.%m.%d').weekday() + 1 for day in days]],
    ])
    if done is not False and done is not None:
        reload_tbl_employee(ima_table_empl, history, res, today)

def check_eq(ima_table_eq, row_equip, res):
    if ima_table_eq not in CSQ.get_list_of_tables_c(put_db):
        add_tbl_eq(row_equip, res, ima_table_eq)
    else:
        print(f'    {ima_table_eq} на месте')
        print(f'     обновление')
        reload_tbl_eq(ima_table_eq, row_equip, res)

def check_rm(ima_table_rm, row_rm, res):
    if ima_table_rm not in CSQ.get_list_of_tables_c(put_db):
        add_tbl_rm(row_rm, res, ima_table_rm)
    else:
        print(f'    {ima_table_rm} на месте')
        print(f'     обновление')
        reload_tbl_rm(ima_table_rm, row_rm, res)

def check_jurnal_kplan(ima_table_jurnal_kplan, res, spis_empl,DICT_PODRAZD,DICT_MNTS_PLAN,month_str,
                       tabel_workforce)->bool:
    fl_dirty =False
    list_podr = CSQ.custom_request_c(db_kplan, f"""SELECT * FROM podrazdel WHERE synthetic = 0""", rez_dict=True)
    list_podr = F.deploy_dict_c(list_podr, 'Имя')
    if ima_table_jurnal_kplan not in CSQ.get_list_of_tables_c(db_kplan):
        add_jurnal_kplan(list_podr, res, ima_table_jurnal_kplan,spis_empl,DICT_PODRAZD,DICT_MNTS_PLAN,
                         month_str)
        fl_dirty = True
    else:
        print(f'    {ima_table_jurnal_kplan} на месте')
        print(f'     обновление')
        dirty = reload_jurnal_kplan(list_podr, res, ima_table_jurnal_kplan,spis_empl,DICT_PODRAZD,DICT_MNTS_PLAN,
                                       month_str,tabel_workforce)
        if dirty:
            fl_dirty = True
    return fl_dirty

def check_jurnaltdz(ima_table_jurnaltdz, res):
    list_podr = CSQ.custom_request_c(put_db,f"""SELECT * FROM rab_c""", rez_dict=True)
    list_podr = F.deploy_dict_c(list_podr,'Код')
    if ima_table_jurnaltdz not in CSQ.get_list_of_tables_c(put_db):
        add_tbl_jurnaltdz(list_podr, res, ima_table_jurnaltdz)
    else:
        print(f'    {ima_table_jurnaltdz} на месте')
        print(f'     обновление')
        reload_tbl_jurnaltdz(list_podr, ima_table_jurnaltdz)

def delta_time(nach,konec):
    d_nach = F.shtamp_from_date(f'2022-01-11 {nach}', "%Y-%m-%d %H:%M")
    d_konec = F.shtamp_from_date(f'2022-01-11 {konec}', "%Y-%m-%d %H:%M")
    if d_nach > d_konec:
        d_konec += 86400
    if d_konec - d_nach > 1800:
        delta = (d_konec - d_nach-1800) / 3600
    else:
        delta = (d_konec - d_nach) / 3600
    return round(delta,1)

def get_dict_prof_vid(db_users):
    custom_request_c = f'''
    SELECT * 
    FROM professions 
    INNER JOIN vid_rab_po_dolg 
        ON vid_rab_po_dolg.Вид_работ = professions.вид_работ
    INNER JOIN group_vid_rab_for_plan 
        ON group_vid_rab_for_plan.name = vid_rab_po_dolg.group_for_plan 
    WHERE Вкл = 1 and group_vid_rab_for_plan.composite = 0'''
    SPIS_prof = CSQ.custom_request_c(db_users, custom_request_c, hat_c=False,rez_dict=True,)
    if SPIS_prof == False:
        return  False
    DICT_VID_RABOT = F.deploy_dict_c(SPIS_prof, 'вид_работ')
    DICT_PROFESSIONS = F.deploy_dict_c(SPIS_prof, 'код')
    return DICT_PROFESSIONS,DICT_VID_RABOT


def main(refresh_employee=True):
    calendar = ProdCalendar(locale='ru')
    print('==================================')
    print('Проверка производственного календаря...')
    organizations = list(DDM.Places.object_manager.all())
    today = F.now('').date()
    first_month = (today + datetime.timedelta(days=WEEK_STEP_DAYS)).replace(day=1)
    months = [first_month] + [F.add_months(first_month, i).date() for i in range(1, plecho + 1)]
    history = load_employee_history(organizations) if refresh_employee else None
    if history:
        for month in months:
            check_empl(month.strftime('mtdz_%Y_%m_01'), history, calendar.month(month), today)
    return

    spis_empl_live = CSQ.custom_request_c(put_db, """SELECT * FROM employee WHERE "Статус" = 'Работа';""")

    query = f"""SELECT Кол_во, Пномер, '' AS Прим FROM equipment"""
    row_equip = CSQ.custom_request_c(put_db,query,hat_c=False)

    query = f"""SELECT Пномер, '' AS Прим FROM rab_mesta"""
    row_rm = CSQ.custom_request_c(put_db,query,hat_c=False)
    DICT_PODRAZD = F.deploy_dict_c(CSQ.custom_request_c(db_kplan, """SELECT * FROM podrazdel """,rez_dict=True),'Имя')
    DICT_MNTS_PLAN = F.deploy_dict_c(CSQ.custom_request_c(db_kplan, """SELECT * FROM mnts_plan """,rez_dict=True),'Дата')
    DICT_PROFESSIONS, DICT_VID_RABOT = get_dict_prof_vid(put_db)

    for organization in organizations: # type: DDM.Places
        tabel_workforce = CMS.load_tabel_workforce(db_kplan,DICT_PROFESSIONS, DICT_VID_RABOT,'name',
                                                   poki=organization.poki)
        fl_dirty = False
        for m in months:
            ima_table_eq = 'eq_' + str(m).replace('-', '_')
            ima_table_rm = 'rm_' + str(m).replace('-', '_')
            ima_table_jur_tdz = 'jurnaltdz_' + str(m).replace('-', '_')
            ima_table_jurnal_kplan = 'm_cld_' + str(m).replace('-', '_')

            month_str = F.datetostr(m,"%Y-%m-%d")

            calendar_dict = calendar.month(m)

            dirty = check_jurnal_kplan(ima_table_jurnal_kplan, calendar_dict, spis_empl_live,DICT_PODRAZD,DICT_MNTS_PLAN,
                               month_str, tabel_workforce)
            if dirty:
                fl_dirty = True
            check_eq(ima_table_eq, row_equip, calendar_dict)
            check_rm(ima_table_rm, row_rm, calendar_dict)
            check_jurnaltdz(ima_table_jur_tdz, calendar_dict)


        print('Проверка производственного календаря завершено')
        if fl_dirty:
            print('Генерация агрегированной таблицы')
            if not getattr(CMS, 'agregate_m_cld',False):
                CMS.agregate_m_cld()
            print('Генерация агрегированной таблицы завершена')
        else:
            print('Генерация агрегированной таблицы не требуется')

        print('==================================')
    calendar.close()
    return
print('==================================')
if __name__ == '__main__':
    main()