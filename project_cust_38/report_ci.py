from __future__ import annotations

import datetime
import json
import os
import pickle
import pprint
from collections import defaultdict
from statistics import mean
import project_cust_38.Cust_Functions as F
import project_cust_38.Zamechaniya as ZMCH
from PyQt5 import QtCore
from PyQt5.QtWidgets import QVBoxLayout, QApplication, QTableWidget
import re
try:
    from PyQt5 import QtWebEngineWidgets
except:
    print(f'PyQt5 не подгружен QtWebEngineWidgets')
    pass

import project_cust_38.Cust_Excel as CEX
import project_cust_38.Cust_config as CFG
import project_cust_38.Cust_Qt as CQT
from datetime import datetime as DT, timedelta, time
import project_cust_38.Cust_SQLite as CSQ
import project_cust_38.Cust_mes as CMS
# from project_cust_38.Cust_virbotka import koeff_double_pay_holydays as koeff_holy, calc_month_rates_c
import project_cust_38.xml_v_drevo as XML
import project_cust_38.Cust_odata_erp as ODAT
import project_cust_38.Cust_perko as SCUD
import project_cust_38.Cust_config as USRCNF
import project_cust_38.competence_matrix as MTXCMP
import project_cust_38.Cust_emoji as CEMOJ
from functools import partial
from dataclasses import dataclass, field
import project_cust_38.api_erp_commands as APIERP
import project_cust_38.Cust_docs as CDCS
try:
    import reports_of_personal as RPTP
except:
    pass
try:
    import project_cust_38.sub_mes.kro.manage_kro as MKRO
except:
    print(f'!!! ERROR IMPORT  MODULE manage_kro')
try:
    import project_cust_38.Cust_b24 as СB24
except:
    print(f'!!! ERROR IMPORT  MODULE Cust_b24')
try:
    import plotly.graph_objects as go
except:
    print(f'!!! ERROR IMPORT  MODULE plotly')

try:
    from project_cust_38.Cust_virbotka import koeff_double_pay_holydays, calc_month_rates_c
except:
    pass


import copy
from dateutil.relativedelta import relativedelta
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from Viewer import mywindow

CFG_o = CFG.Config
CFG_prj = CFG_o.project

KOEF_NEDEL_OTH = 1 - 0.26
PROIZVODITELNOST_POST_SM = 121
KOEF_VNEPLANA = 1  # 0.7
minut_smen = 450
KOEF_RASKLADKI = 1  # 1/(2.32 * 0.4584)
KOEF_EFF_VREM = 0.8
KOEF_NORMIROVSCHICI = 1 / 1.15


@dataclass
class GroupReport:
    name:str
    text:str
    descr:str
    emo:str
    hidden:bool = False
    
    def __str__(self):
        return self.text

    def __eq__(self, value):
        if isinstance(value, GroupReport):
            if self.text == value.text:
                return True
        return False

    def __lt__(self, other):
        return self.text < other.text

    def __repr__(self):
        return f"""{self.emo}{self.text}"""

class GroupsReport(str):
    PLANNING = GroupReport("PLANNING","Планирование и KPI","","🎯")
    ACCOUNTING = GroupReport("ACCOUNTING","Контроль учета и выгрузки","","🧾")
    OPERATIONS = GroupReport("OPERATIONS","Оперативный контроль и персонал","","🛠️")
    ANALYTICS = GroupReport("ANALYTICS","Аналитика и спецотчеты","","📊")
    ADVANCED_ANALYTICS = GroupReport("ADVANCED_ANALYTICS","Расширенная аналитика","","⚙️")
    TECHNICAL = GroupReport("TECHNICAL","Технические отчеты","","🔧",True)


DICT_VID_OTCH =  {
    "project_assignment_history_for_monthly_plan": {
        "Название": 'История нарядов по проекту в контексте плана месяца',
        "Группа": GroupsReport.ANALYTICS,
        "Примечание": "24.12.2026 для Захаровой"
    },
    "access_log_commercial_secrets": {
        "Название": 'Журнал доступа к КТ',
        "Группа": GroupsReport.TECHNICAL,
        "Примечание": "Для Аудита"
    },"upload_dates_sign_KT": {
        "Название": 'Загрузка в 1С дат подписи КТ',
        "Группа": GroupsReport.TECHNICAL,
        "Примечание": "Для Аудита"
    },
    "register_of_commercial_secrets": {
        "Название": 'реестр коммерческой тайны',
        "Группа": GroupsReport.TECHNICAL,
        "Примечание": "Для Аудита"
    },
    "register_of_commercial_secrets_docs": {
        "Название": 'реестр коммерческой тайны из Docs',
        "Группа": GroupsReport.TECHNICAL,
        "Примечание": "Для Аудита"
    },
    "compare_nomen_tnved_code": {
        "Название": 'Присвоение кодов ТН ВЭД номенклатуре в 1С',
        "Группа": GroupsReport.ANALYTICS,
        "Примечание": "Для выгрузки СМК"
    },
    "statistics_frequency_nomenclature": {
        "Название": 'Статистика повторяемости номенклатуры',
        "Группа": GroupsReport.OPERATIONS,
        "Примечание": "Статистика по частоте/повторяемости номенклатуры"
    },
    "backlog_workshop_summary_with_table": {
        "Название": 'сводная по "заделу" цеха',
        "Группа": GroupsReport.OPERATIONS,
        "Примечание": "таблица должна быть динамичной и «остаток» должен обновляться ежедневно ТЗ. отчет для ПДО и ГД 08.12.2026"
    },
    "backlog_workshop": {
        "Название": '"задел" цеха',
        "Группа": GroupsReport.OPERATIONS,
        "Примечание": "вес по освоенным нарядам сборочного цеха, по НЕ закрытым МК"
    },
    "product_acceptance": {
        "Название": "Приемка продукции",
        "Группа": GroupsReport.ACCOUNTING,
        "Примечание": "Переход от эксель ведомости 09.11.2026"
    },
    "bonds_zp_kpl": {
        "Название": "Миграция ЗК из 1с в КПЛ",
        "Группа": GroupsReport.ANALYTICS,
        "Примечание": "Муратшин 27.10.2026"
    },
    "analytics_otk": {
        "Название": "Аналитика по нарядам ОТК",
        "Группа": GroupsReport.ANALYTICS,
        "Примечание": "Муратшин 27.10.2026"
    },
    "analytics_for_all_PGVU_valves": {
        "Название": "Аналитика по все клапанам пгву,",
        "Группа": GroupsReport.ANALYTICS,
        "Примечание": "Муратшин 19.10.2026"
    },
    "sequence_steps_order_process": {
        "Название": "Этапность протекания заказа",
        "Группа": GroupsReport.PLANNING,
        "Примечание": "Серегин 05.10.2026"
    },
    "monthly_plan_execution": {
        "Название": "Исполнение плана месяца",
        "Группа": GroupsReport.PLANNING,
        "Примечание": ""
    },
    "active_projects_execution": {
        "Название": "Выполнение проектов находящихся в производстве без привязке к периоду",
        "Группа": GroupsReport.PLANNING,
        "Примечание": "Задача № 100046611 Моренко"
    },
    "work_distribution_by_direction": {
        "Название": "Распределение работ по направлениям",
        "Группа": GroupsReport.PLANNING,
        "Примечание": "Для МХ"
    },
    "project_schedule_deviations": {
        "Название": "Отклонения от плановых дат по проектам",
        "Группа": GroupsReport.PLANNING,
        "Примечание": "Для совещания"
    },
    "assembly_specific_labor_intensity": {
        "Название": "Усредненная удельная трудоемкость сборки по видам",
        "Группа": GroupsReport.PLANNING,
        "Примечание": "Для совещания"
    },
    "unplanned_work_by_direction": {
        "Название": "Внеплановые работы по направлениям",
        "Группа": GroupsReport.PLANNING,
        "Примечание": "Для совещания"
    },
    "monthly_plan_fact_schedule": {
        "Название": "План-фактный график по месяцам",
        "Группа": GroupsReport.PLANNING,
        "Примечание": "Для совещания"
    },
    "assembly_productivity_schedule": {
        "Название": "График удельной производительности сборочного цеха",
        "Группа": GroupsReport.PLANNING,
        "Примечание": "Для совещания"
    },

    "not_exported_work_orders": {
        "Название": "Не выгруженные в 1С наряды",
        "Группа": GroupsReport.ACCOUNTING,
        "Примечание": "для сборочного к примеру..."
    },
    "labor_costs": {
        "Название": "Трудозатраты",
        "Группа": GroupsReport.ACCOUNTING,
        "Примечание": "Сверка для выгрузки трудозатрат в ЕРП"
    },
    "timesheet_labor_deviation_report": {
        "Название": "Отчет по отклонениям табеля и трудозатрат",
        "Группа": GroupsReport.ACCOUNTING,
        "Примечание": "Для оператора производственного учета"
    },

    "work_log": {
        "Название": "Журнал работ",
        "Группа": GroupsReport.OPERATIONS,
        "Примечание": ""
    },
    "current_work": {
        "Название": "Текущие работы",
        "Группа": GroupsReport.OPERATIONS,
        "Примечание": ""
    },
    "employee_output": {
        "Название": "Выработка сотрудника",
        "Группа": GroupsReport.OPERATIONS,
        "Примечание": ""
    },
    "employees_output": {
        "Название": "Выработка сотрудников",
        "Группа": GroupsReport.OPERATIONS,
        "Примечание": ""
    },
    "personnel_reporting": {
        "Название": "Отчетность персонала",
        "Группа": GroupsReport.OPERATIONS,
        "Примечание": ""
    },
    "by_open_naryads": {
        "Название": "По открытым нарядам",
        "Группа": GroupsReport.OPERATIONS,
        "Примечание": "Задача № 100066910 16.02.2026"
    },

    "employee_productivity_dynamics": {
        "Название": "Динамика производительности сотрудников",
        "Группа": GroupsReport.ANALYTICS,
        "Примечание": "Задача № 100045854 от 13.11.2024 13:06"
    },
    "weekly_output_shipping_schedule": {
        "Название": "Понедельный график выработки и отгрузок",
        "Группа": GroupsReport.ANALYTICS,
        "Примечание": ""
    },
    "shop_output_by_work_order": {
        "Название": "Выработка цеха понарядно",
        "Группа": GroupsReport.ANALYTICS,
        "Примечание": ""
    },
    "mk_weight_statistics": {
        "Название": "Статистика нормо-весовых харктеристик МК",
        "Группа": GroupsReport.ANALYTICS,
        "Примечание": ""
    },
    "selector_report": {
        "Название": "Селекторное",
        "Группа": GroupsReport.ANALYTICS,
        "Примечание": ""
    },
    "selector_detailed_report": {
        "Название": "Отчет для селектора",
        "Группа": GroupsReport.ANALYTICS,
        "Примечание": "по ТЗ Моренко от 03.03.2025"
    },

    "created_work_orders_unprocessed_weight": {
        "Название": "Неосвоенный_вес_по_созданным_нарядам",
        "Группа": GroupsReport.ADVANCED_ANALYTICS,
        "Примечание": ""
    },
    "material_norms_completed_orders": {
        "Название": "Норматив материалов по завершенным нарядам",
        "Группа": GroupsReport.ADVANCED_ANALYTICS,
        "Примечание": ""
    },
    "time_norm_comparison_by_direction": {
        "Название": "Сравнение норм времени по направлениям",
        "Группа": GroupsReport.ADVANCED_ANALYTICS,
        "Примечание": ""
    },
    "tech_card_log": {
        "Название": "Журнал_техкарт",
        "Группа": GroupsReport.ADVANCED_ANALYTICS,
        "Примечание": ""
    },
    "top_output": {
        "Название": "Выработка_ТОП",
        "Группа": GroupsReport.ADVANCED_ANALYTICS,
        "Примечание": ""
    },
    "remarks_log": {
        "Название": "Журнал_замечаний",
        "Группа": GroupsReport.ADVANCED_ANALYTICS,
        "Примечание": ""
    },
    "remarks_dynamics": {
        "Название": "Журнал замечаний динамика",
        "Группа": GroupsReport.ADVANCED_ANALYTICS,
        "Примечание": "Для совещания"
    },
    "projects_in_progress_registry": {
        "Название": "Реестр проектов в работе",
        "Группа": GroupsReport.ADVANCED_ANALYTICS,
        "Примечание": "по ТЗ от ГД 25.01.2024"
    },
    "work_efficiency_per_minute": {
        "Название": "Анализ эффективности работ на минуту",
        "Группа": GroupsReport.ADVANCED_ANALYTICS,
        "Примечание": "по ТЗ от ГД 30.05.2024"
    },
    "unplanned_work_analysis": {
        "Название": "Анализ внеплана по видам работ",
        "Группа": GroupsReport.ADVANCED_ANALYTICS,
        "Примечание": "по ТЗ от ГД 04.06.2024"
    },
    "plan_fact_orders_with_unplanned": {
        "Название": "ПланФакт наряды с внепланом",
        "Группа": GroupsReport.ADVANCED_ANALYTICS,
        "Примечание": "по ТЗ от Р 06.06.2024"
    },
    "monthly_employee_output_report": {
        "Название": "О выработке сотрудников за месяц",
        "Группа": GroupsReport.ADVANCED_ANALYTICS,
        "Примечание": "Отчет для ФЭО"
    },
    "equipment_load_report": {
        "Название": "Отчет по загрузке оборудования",
        "Группа": GroupsReport.ADVANCED_ANALYTICS,
        "Примечание": "по ТЗ от П 09.2024"
    },
    "project_report": {
        "Название": "Отчет по проекту",
        "Группа": GroupsReport.ADVANCED_ANALYTICS,
        "Примечание": "по ТЗ от CC 13.02.2025"
    },
    "report_builder": {
        "Название": "Компоновщик",
        "Группа": GroupsReport.ADVANCED_ANALYTICS,
        "Примечание": ""
    },
    "shop_output_by_direction": {
        "Название": "Выработка цеха по направлению",
        "Группа": GroupsReport.ANALYTICS,
        "Примечание": ""
    },

    "unplanned_work": {
        "Название": "Внеплановые работы",
        "Группа": GroupsReport.ANALYTICS,
        "Примечание": ""
    },

    "competency_matrix": {
        "Название": "Матрицы компетенций",
        "Группа": GroupsReport.ANALYTICS,
        "Примечание": "по ТЗ 100060096 от 24.11.2025"
    },
    "manage_kro": {
        "Название": "Управление КРО",
        "Группа": GroupsReport.ANALYTICS,
        "Примечание": "по задаче 100059628 от 02.09.2025"
    },
    "diver_trdz_1c_mes": {
        "Название": "Расхождение трудозатрат 1С и МЕС",
        "Группа": GroupsReport.ACCOUNTING,
        "Примечание": "по задаче 100074067 от 29.07.2026"
    },
    "weight_by_closed_mk": {
        "Название": "Вес по закрытым МК",
        "Группа": GroupsReport.ANALYTICS,
        "Примечание": "по задаче 100075917 от 03.09.2026"
    },
}

GROUP_ICONS = {
    "Планирование и KPI": "🎯",
    "Контроль учета и выгрузки": "🧾",
    "Оперативный контроль и персонал": "🛠️",
    "Аналитика и спецотчеты": "📊",
    "Расширенная аналитика": "⚙️",
}





@CQT.onerror
def get_list_month_fact(self: mywindow):
    self.list_month_fact = CSQ.custom_request_c(self.bd_naryad, f"""
    SELECT 
        mk."Пномер", 
        mk."Направление", 
        mk."Вес",
        mk."Дата_завершения",
        mk.xml, 
        zagot."Вес_по_рес" 
    FROM mk 
    LEFT JOIN plan 
             ON plan."Пномер" = mk."НомКплан" 
    LEFT JOIN zagot ON zagot."Ном_МК" = mk."Пномер"          
             WHERE "Дата_завершения" != '' and plan.poki = {self.place.poki} """,
                                                rez_dict=True, attach_dbs=self.db_kplan)

def _______SELECT_SUB_TYPE_REPORT_____________():
    pass

@CQT.onerror
def vibor_additional_sort_report(self: mywindow, *args):
    def fill_cmb_addit_sort_c_report_by_podr(self: mywindow,podr):
        set_users_empl_all = {_ for _ in self.DICT_EMPLOEE_FULL_WITH_DEL if
                     self.DICT_EMPLOEE_FULL_WITH_DEL[_]['Подразделение'] == podr and
                              self.DICT_EMPLOEE_FULL_WITH_DEL[_]['Компания'] == USRCNF.Config.place.Имя} #28.01.2026
        set_users_empl = {_ for _ in self.DICT_EMPLOEE_FULL if
                     self.DICT_EMPLOEE_FULL[_]['Подразделение'] == podr and
                              self.DICT_EMPLOEE_FULL_WITH_DEL[_]['Компания'] == USRCNF.Config.place.Имя}

        
        self.ui.cmb_addit_sort_c_report.clear()
        data_nach = self.ui.le_start_of_period.text()
        data_kon = self.ui.le_end_of_period.text()
        poki = USRCNF.Config.place.poki

        query = CSQ.SqlQuery(
            sqlite=f"""SELECT distinct jurnal.ФИО AS "ФИО_журнал" FROM jurnal 
                            INNER JOIN naryad ON naryad.Пномер = jurnal.Номер_наряда
                            INNER JOIN коды_веплана_для_наряда ON коды_веплана_для_наряда.code = naryad.Внеплан
                            WHERE datetime(jurnal.Дата) >= datetime("{data_nach}") 
                            and datetime(jurnal.Дата) <= datetime("{data_kon}") 
                            AND коды_веплана_для_наряда.poki = {poki} """,
            postgres=f"""SELECT distinct jurnal."ФИО" AS "ФИО_журнал" 
            FROM jurnal 
                            INNER JOIN naryad ON naryad."Пномер" = jurnal."Номер_наряда"
                            INNER JOIN коды_веплана_для_наряда ON коды_веплана_для_наряда.code = naryad."Внеплан"
                            WHERE (jurnal."Дата")::timestamp >= ('{data_nach}')::timestamp
                            and (jurnal."Дата")::timestamp <= ('{data_kon}')::timestamp
                            AND коды_веплана_для_наряда.poki = {poki} """
        )
        rez_jur = CSQ.custom_request_c(self.bd_naryad, query, hat_c=False, one_column=True)
        set_users = {_ for _ in rez_jur if _ in set_users_empl_all}
        list_users = list(set_users.union(set_users_empl))
        
        list_users.sort()
        list_users.insert(0, '')
        self.ui.cmb_addit_sort_c_report.setEnabled(True)
        self.ui.cmb_addit_sort_c_report.clear()
        self.ui.cmb_addit_sort_c_report.addItems(list_users)

    lbl_report = CQT.CustLabel(self.ui.lbl_sort_c_report)

    name_report = lbl_report.get_user_data()

    if name_report == 'employee_output':
        podr = self.ui.cmb_podrazdelenie.currentText()
        if podr == '':
            return
        fill_cmb_addit_sort_c_report_by_podr(self,podr)
        self.ui.cmb_addit_sort_c_report.setEnabled(True) #08.07.25

    if name_report == 'employee_productivity_dynamics':
        podr = self.ui.cmb_podrazdelenie.currentText()
        if podr == '':
            return
        fill_cmb_addit_sort_c_report_by_podr(self,podr)

    if name_report == 'personnel_reporting':
        type_rep = self.ui.cmb_podrazdelenie.currentText()
        if type_rep == '':
            return
        if 'Отчет' in type_rep:
            self.ui.cmb_addit_sort_c_report.setEnabled(True)
            RPTP.fill_cmb_users_with_rules(self.ui.cmb_addit_sort_c_report,filtr_by_owner_user=True)
        elif 'Документы' in type_rep:
            self.ui.cmb_addit_sort_c_report.setEnabled(True)
            RPTP.fill_cmb_users_with_rules(self.ui.cmb_addit_sort_c_report,filtr_by_current_user=True)
        else:
            self.ui.cmb_addit_sort_c_report.setDisabled(True)

    if name_report == 'competency_matrix':
        type_rep = self.ui.cmb_podrazdelenie.currentData(CQT.Qt.UserRole)
        self.ui.cmb_addit_sort_c_report.clear()
        if type_rep == '':
            return
        if type_rep == 'by_emploee' :
            self.ui.cmb_addit_sort_c_report.setEnabled(True)
            MTXCMP.fill_cmb_to_select_dep(self.ui.cmb_addit_sort_c_report,CFG_o.place.poki)
        elif type_rep == 'by_depatment':
            self.ui.cmb_addit_sort_c_report.setEnabled(False)


def _______SELECT_REPORT_____________():
    pass

@CQT.onerror
def vibor_sort_c_report_c(self: mywindow, *args):
    lbl_report = CQT.CustLabel(self.ui.lbl_sort_c_report)
    clear_text = lbl_report.get_user_data('clear_text','clear_text')
    name_otch = lbl_report.get_user_data()
    slug = F.clear_row_for_file_name_c(F.transliteration(clear_text))
    # from PyQt5 import QtWidgets
    # self.ui.tbl_report_c: QtWidgets.QTableWidget

    CQT.setCustData(self.ui.tbl_report_c, f'tbl_report_c_{slug}','report_name')
    CQT.setCustData(self.ui.tbl_report_c_filtr, f'tbl_report_c_filtr_{slug}', 'report_filtr_name')
    self.ui.fr_params_plan.setHidden(True)
    self.ui.le_end_of_period.setEnabled(True)
    self.ui.le_start_of_period.setEnabled(True)
    self.ui.rbut_start_of_per.setEnabled(True)
    self.ui.rbut_end_of_period.setEnabled(True)
    self.ui.cmb_addit_sort_c_report.setEnabled(False)

    self.ui.cmb_podrazdelenie.setVisible(True)
    self.ui.cmb_addit_sort_c_report.setVisible(True)
    self.ui.fr_select_type.setVisible(False)

    self.DTCLS.report_init_mngr.clear_data()

    if name_otch == 'weight_by_closed_mk':
        dat = F.date_add_days(F.datetostr(DT.today()), -1)

        konec = F.start_end_dates_c(date=dat, vid='d')[1]
        nach = F.start_end_dates_c(date=dat, vid='d')[0]
        self.ui.le_end_of_period.setText(konec)
        self.ui.le_start_of_period.setText(nach)
        cmb = self.ui.cmb_podrazdelenie
        cmb.clear()
        cmb.addItem('-')
        self.ui.cmb_podrazdelenie.setDisabled(True)


    if name_otch == 'diver_trdz_1c_mes':
        dat = F.date_add_days(F.datetostr(DT.today()), -1)

        konec = F.start_end_dates_c(date=dat, vid='d')[1]
        nach = F.start_end_dates_c(date=dat, vid='d')[0]
        if konec == self.ui.le_end_of_period.text() and nach == self.ui.le_start_of_period.text():
            pass
        else:
            if CQT.msgboxgYN(f'Установить даты периода текущим днем?'):
                self.ui.le_end_of_period.setText(konec)
                self.ui.le_start_of_period.setText(nach)
                # self.ui.fr_params_plan.setHidden(False)
        cmb = self.ui.cmb_podrazdelenie
        cmb.clear()
        cmb.addItem('-')

    if name_otch == 'competency_matrix':
        now = F.now("")
        dates = F.start_end_dates_c(now, '', 'd', "%Y-%m-%d %H:%M:%S")
        konec = dates[1]
        nach = dates[0]
        self.ui.le_end_of_period.setText(konec)
        self.ui.le_start_of_period.setText(nach)
        self.ui.cmb_podrazdelenie.clear()
        MTXCMP.fill_cmb_to_select_type_report(self.ui.cmb_podrazdelenie)
        self.ui.cmb_podrazdelenie.setEnabled(True)

    if name_otch == 'by_open_naryads':
        now = F.now("")
        prev_month = F.now("") - relativedelta(months=1)
        dates = F.start_end_dates_c(prev_month, '', 'm', "%Y-%m-%d %H:%M:%S")
        konec = dates[1]
        nach = dates[0]
        self.ui.le_end_of_period.setText(konec)
        self.ui.le_start_of_period.setText(nach)
        cmb = self.ui.cmb_podrazdelenie
        cmb.clear()
        cmb.addItem('-')
        self.ui.cmb_podrazdelenie.setDisabled(True)

    if name_otch == 'manage_kro':
        now = F.now("")
        dates = F.start_end_dates_c(now, '', 'm', "%Y-%m-%d %H:%M:%S")
        konec = dates[1]
        nach = dates[0]
        self.ui.le_end_of_period.setText(konec)
        self.ui.le_start_of_period.setText(nach)
        self.ui.cmb_podrazdelenie.clear()
        self.ui.cmb_podrazdelenie.setDisabled(False)
        MKRO.fill_cmb_to_select_regime()
        CQT.select_cmb_by_data(self.ui.cmb_podrazdelenie, MKRO.Regimes.insert.name)

    if name_otch == 'personnel_reporting':
        now = F.now("")
        dates = F.start_end_dates_c(now, '', 'm', "%Y-%m-%d %H:%M:%S")
        konec = dates[1]
        nach = dates[0]
        self.ui.le_end_of_period.setText(konec)
        self.ui.le_start_of_period.setText(nach)
        self.ui.cmb_podrazdelenie.clear()
        self.ui.cmb_podrazdelenie.setDisabled(False)
        RPTP.fill_cmb_to_select_regime()
        RPTP.init_rules()


    if name_otch == 'not_exported_work_orders':
        next_month = F.now("")
        konec = F.start_end_dates_c(next_month, '', 'm', "%Y-%m-%d %H:%M:%S")[1]
        nach = F.start_end_dates_c(next_month, '', 'm', "%Y-%m-%d %H:%M:%S")[0]
        self.ui.le_end_of_period.setText(konec)
        self.ui.le_start_of_period.setText(nach)
        podrazdel_none(self)


    if name_otch == 'timesheet_labor_deviation_report':
        next_month = F.now("") - relativedelta(months=1)
        konec = F.start_end_dates_c(next_month, '', 'm', "%Y-%m-%d %H:%M:%S")[1]
        nach = F.start_end_dates_c(next_month, '', 'm', "%Y-%m-%d %H:%M:%S")[0]
        self.ui.le_end_of_period.setText(konec)
        self.ui.le_start_of_period.setText(nach)
        podrazdel_none(self)


    if name_otch == 'active_projects_execution':
        self.ui.le_start_of_period.setText("2023-01-01 00:00:01")
        last_month = F.now("")
        konec = F.start_end_dates_c(last_month, '', 'm', "%Y-%m-%d %H:%M:%S")[0]
        self.ui.le_end_of_period.setText(konec)
        self.ui.cmb_podrazdelenie.clear()
        self.ui.cmb_podrazdelenie.setDisabled(True)
        podrazdel_none(self)


    if name_otch == 'bonds_zp_kpl':
        self.ui.le_start_of_period.setText("2026-09-01 00:00:01")
        last_month = F.now("")
        konec = F.start_end_dates_c(last_month, '', 'm', "%Y-%m-%d %H:%M:%S")[0]
        self.ui.le_end_of_period.setText(konec)
        self.ui.cmb_podrazdelenie.clear()
        self.ui.cmb_podrazdelenie.setDisabled(True)
        podrazdel_none(self)

    if name_otch == 'upload_dates_sign_KT':
        self.ui.cmb_podrazdelenie.setVisible(False)
        self.ui.cmb_addit_sort_c_report.setVisible(False)
        self.ui.fr_select_type.setVisible(False)


        date_none(self)
        podrazdel_none(self)

    if name_otch == 'project_assignment_history_for_monthly_plan':
        self.ui.cmb_podrazdelenie.setVisible(False)
        self.ui.cmb_addit_sort_c_report.setVisible(False)
        self.ui.fr_select_type.setVisible(True)
        def fnc_oform_tbl(t:CQT.TableContext):
            t.set_selection_behavior(CQT.SelectionBehaviors.SelectRows)
            t.set_selection_mode(CQT.SelectionModes.ExtendedSelection)
        report_init_mngr_o = self.DTCLS.report_init_mngr
        report_init_mngr_o.init_report(name_otch,report_init_mngr_o.load_list_projects,'_id','Проект', True,
                                       '2619|2623|2625|2626|2643|2644|2645|2646|2744|2745')
        report_init_mngr_o.fnc_oform_tbl = fnc_oform_tbl
        podrazdel_none(self)
        date_none(self)

    if name_otch == 'access_log_commercial_secrets':
        self.ui.cmb_podrazdelenie.setVisible(False)
        self.ui.cmb_addit_sort_c_report.setVisible(False)
        self.ui.fr_select_type.setVisible(False)

        self.ui.le_start_of_period.setText("2021-05-01 00:00:01")

        konec = F.start_end_dates_c(F.now(""), '', 'm', "%Y-%m-%d %H:%M:%S")[0]

        self.ui.le_end_of_period.setText(konec)

        podrazdel_none(self)

    if name_otch == 'register_of_commercial_secrets_docs':
        self.ui.cmb_podrazdelenie.setVisible(False)
        self.ui.cmb_addit_sort_c_report.setVisible(False)
        self.ui.fr_select_type.setVisible(False)

        self.ui.le_start_of_period.setText("2021-05-01 00:00:01")

        konec = F.start_end_dates_c(F.now(""), '', 'm', "%Y-%m-%d %H:%M:%S")[0]

        self.ui.le_end_of_period.setText(konec)
        podrazdel_none(self)

    if name_otch == 'register_of_commercial_secrets':
        self.ui.cmb_podrazdelenie.setVisible(False)
        self.ui.cmb_addit_sort_c_report.setVisible(False)
        self.ui.fr_select_type.setVisible(False)

        self.ui.le_start_of_period.setText("2021-05-01 00:00:01")

        konec = F.start_end_dates_c(F.now(""), '', 'm', "%Y-%m-%d %H:%M:%S")[0]

        self.ui.le_end_of_period.setText(konec)
        podrazdel_none(self)



    if name_otch == 'compare_nomen_tnved_code':
        self.ui.cmb_podrazdelenie.setVisible(False)
        self.ui.cmb_addit_sort_c_report.setVisible(False)
        self.ui.fr_select_type.setVisible(True)

        report_init_mngr_o = self.DTCLS.report_init_mngr
        report_init_mngr_o.init_report(name_otch,report_init_mngr_o.load_type_nomen,'_ref',
                                       'Наименование',
                                       pre_filter_row= '7a4592c1-3cf2-11ea-80ea-4ccc6a67082d|adf869d1-572c-11ec-8463-00d861dd2b4a|52106bb5-4cf3-11ec-8463-00d861dd2b4a|52efd6c0-dfa7-11e9-80e6-4ccc6a67082d|b2c08c57-a327-11e9-80e4-4ccc6a67082d|3aa175bf-6e9a-11ea-8432-00d861c603dc|cd359ade-e133-11e9-80e7-4ccc6a67082d|fb9ab8da-5335-11ec-8463-00d861dd2b4a|ca4891a8-3cf2-11ea-80ea-4ccc6a67082d|d9609084-3cf2-11ea-80ea-4ccc6a67082d|2f1e3872-4e8c-11ec-8463-00d861dd2b4a|1b54f37c-74be-11ea-8432-00d861c603dc|e4a0fb63-b0cd-11ec-8466-00d861dd2b4a|49f78c41-3dd0-11ea-80ea-4ccc6a67082d|65a207a0-7020-11ea-8432-00d861c603dc'
                                       )
        podrazdel_none(self)
        date_none(self)

    if name_otch == 'statistics_frequency_nomenclature':

        last_year = F.date_add_period(vid='y',count = -1)
        start = F.start_end_dates_c(last_year, vid='y')[0]
        self.ui.le_start_of_period.setText(start)
        self.ui.le_end_of_period.setText(F.start_end_dates_c( vid='d')[0])
        podrazdel_none(self)

    if name_otch == 'backlog_workshop_summary_with_table':
        fill_podrazd_by_empl_full(self)
        date_none(self)

    if name_otch == 'backlog_workshop':
        fill_podrazd_by_empl_full(self)
        date_none(self)

    if name_otch == 'product_acceptance':
        self.ui.le_start_of_period.setText("2026-09-01 00:00:01")
        last_month = F.now("")
        konec = F.start_end_dates_c(last_month, '', 'm', "%Y-%m-%d %H:%M:%S")[0]
        self.ui.le_end_of_period.setText(konec)
        self.ui.cmb_podrazdelenie.clear()
        self.ui.cmb_podrazdelenie.setDisabled(True)
        podrazdel_none(self)

    if name_otch == 'analytics_otk':
        self.ui.le_start_of_period.setText("2026-09-01 00:00:01")
        last_month = F.now("")
        konec = F.start_end_dates_c(last_month, '', 'm', "%Y-%m-%d %H:%M:%S")[0]
        self.ui.le_end_of_period.setText(konec)
        self.ui.cmb_podrazdelenie.clear()
        self.ui.cmb_podrazdelenie.setDisabled(True)

        podrazdel_none(self)
    if name_otch == 'analytics_for_all_PGVU_valves':
        self.ui.le_start_of_period.setText("2026-01-01 00:00:01")
        last_month = F.now("")
        konec = F.start_end_dates_c(last_month, '', 'm', "%Y-%m-%d %H:%M:%S")[0]
        self.ui.le_end_of_period.setText(konec)
        self.ui.cmb_podrazdelenie.clear()
        self.ui.cmb_podrazdelenie.setDisabled(True)
        podrazdel_none(self)

    if name_otch == 'sequence_steps_order_process':
        self.ui.le_start_of_period.setText("2025-01-01 00:00:01")
        last_month = F.now("")
        konec = F.start_end_dates_c(last_month, '', 'm', "%Y-%m-%d %H:%M:%S")[0]
        self.ui.le_end_of_period.setText(konec)
        self.ui.cmb_podrazdelenie.clear()
        self.ui.cmb_podrazdelenie.setDisabled(True)
        podrazdel_none(self)

    if name_otch == 'monthly_plan_execution':
        self.ui.le_start_of_period.setText("2023-01-01 00:00:01")
        self.ui.le_end_of_period.setText("2023-01-01 00:00:01")
        self.ui.cmb_podrazdelenie.setEnabled(True)
        self.ui.rbut_start_of_per.setEnabled(False)
        self.ui.rbut_end_of_period.setEnabled(False)
        self.ui.le_end_of_period.setEnabled(False)
        self.ui.le_start_of_period.setEnabled(False)
        self.ui.cmb_podrazdelenie.clear()
        self.ui.cmb_podrazdelenie.addItem('-')
        list_month = CSQ.custom_request_c(self.db_kplan,
                                          f"""SELECT "Дата", "Пномер" FROM mnts_plan WHERE file_poz_plan NOT NULL;""",
                                          rez_dict=True)
        list_month_str = [_['Дата'] for _ in list_month]
        self.ui.cmb_podrazdelenie.addItems(list_month_str)

    if name_otch == 'work_distribution_by_direction':
        self.ui.le_start_of_period.setText("2023-01-01 00:00:01")
        last_month = F.now("")
        konec = F.start_end_dates_c(last_month, '', 'm', "%Y-%m-%d %H:%M:%S")[0]
        self.ui.le_end_of_period.setText(konec)
        self.ui.cmb_podrazdelenie.clear()
        self.ui.cmb_podrazdelenie.setDisabled(True)
        podrazdel_none(self)

    if name_otch == 'project_schedule_deviations':
        dat = F.date_add_days(F.datetostr(DT.today()), -31)
        konec = F.start_end_dates_c(date=dat, vid='m')[1]
        nach = '2023-01-01 00:00:00'
        self.ui.le_start_of_period.setText(nach)
        self.ui.le_end_of_period.setText(konec)
        podrazdel_none(self)
    if name_otch == 'top_output':
        next_month = F.now("") - relativedelta(months=1)
        konec = F.start_end_dates_c(next_month, '', 'm', "%Y-%m-%d %H:%M:%S")[1]
        nach = F.start_end_dates_c(next_month, '', 'm', "%Y-%m-%d %H:%M:%S")[0]
        self.ui.le_end_of_period.setText(konec)
        self.ui.le_start_of_period.setText(nach)
        podrazdel_list(self, ['По направлениям', 'По сотрудникам',
                              'По направлениям будни', 'По сотрудникам будни', 'По сотрудникам выходные',
                              'По сотрудникам выходные за год',
                              'По направлениям за год', 'По сотрудникам за год',
                              'По направлениям будни за год', 'По сотрудникам будни за год', ])
    if name_otch == 'assembly_specific_labor_intensity':
        dat = F.date_add_days(F.datetostr(DT.today()), -31)
        konec = F.start_end_dates_c(date=dat, vid='m')[1]
        nach = F.start_end_dates_c(dat)[0]
        self.ui.le_start_of_period.setText(nach)
        self.ui.le_end_of_period.setText(konec)
        podrazdel_none(self)
    if name_otch == 'unplanned_work_by_direction':
        dat = F.date_add_days(F.datetostr(DT.today()), -31)
        nach, konec = F.start_end_dates_c(date=dat, vid='y') #07.07.25
        # nach = '2023-01-01 00:00:00'
        self.ui.le_start_of_period.setText(nach)
        self.ui.le_end_of_period.setText(konec)
        self.ui.fr_params_plan.setHidden(False)
        self.ui.cmb_podrazdelenie.clear()
        self.ui.cmb_podrazdelenie.addItems([k for k,v in self.DICT_NAPRAVL.items() if v['poki'] == CFG_o.place.poki])
        self.ui.cmb_podrazdelenie.addItem('Все')
        self.ui.cmb_podrazdelenie.setDisabled(False)
        list_etaps = sorted(list(set([_['этап'] for _ in self.Data.ETAP_BY_FIO.values() if _['этап'] != None])))
        self.ui.fr_params_plan.setHidden(False)
        self.ui.cmb_gant_tochnost_dat.setEnabled(True)
        self.ui.cmb_gant_tochnost_dat.clear()
        self.ui.cmb_gant_tochnost_dat.addItem('')
        self.ui.cmb_gant_tochnost_dat.addItems(list_etaps)

    if name_otch == 'monthly_plan_fact_schedule':
        dat = F.date_add_days(F.datetostr(DT.today()), -31)
        konec = F.start_end_dates_c(date=dat, vid='m')[1]
        nach = '2024-01-01 00:00:00'
        self.ui.le_start_of_period.setText(nach)
        self.ui.le_end_of_period.setText(konec)
        podrazdel_none(self)

    if name_otch == 'assembly_productivity_schedule':
        nach = '2024-01-01 00:00:00'
        dat = F.date_add_days(F.datetostr(DT.today()), -31)
        konec = F.start_end_dates_c(date=dat, vid='m')[1]
        self.ui.le_start_of_period.setText(nach)
        self.ui.le_end_of_period.setText(konec)
        podrazdel_none(self)

    if name_otch == 'material_norms_completed_orders':
        next_month = F.now("") - relativedelta(months=1)
        konec = F.start_end_dates_c(next_month, '', 'm', "%Y-%m-%d %H:%M:%S")[1]
        nach = F.start_end_dates_c(next_month, '', 'm', "%Y-%m-%d %H:%M:%S")[0]
        self.ui.le_end_of_period.setText(konec)
        self.ui.le_start_of_period.setText(nach)
        podrazdel_none(self)

    if name_otch == 'created_work_orders_unprocessed_weight':
        self.ui.le_end_of_period.setEnabled(False)
        self.ui.le_start_of_period.setEnabled(False)
        podrazdel_kod(self)

    if name_otch == 'monthly_employee_output_report':
        dat = F.date_add_days(F.datetostr(DT.today()), -1)
        konec = F.start_end_dates_c(date=dat, vid='m')[1]
        nach = F.start_end_dates_c(date=dat, vid='m')[0]
        self.ui.le_end_of_period.setText(konec)
        self.ui.le_start_of_period.setText(nach)
        podrazdel_none(self)

    if name_otch == 'labor_costs':
        dat = F.date_add_days(F.datetostr(DT.today()), -1)

        konec = F.start_end_dates_c(date=dat, vid='d')[1]
        nach = F.start_end_dates_c(date=dat, vid='d')[0]
        if konec == self.ui.le_end_of_period.text() and nach == self.ui.le_start_of_period.text():
            pass
        else:
            if CQT.msgboxgYN(f'Установить даты периода текущим днем?'):
                self.ui.le_end_of_period.setText(konec)
                self.ui.le_start_of_period.setText(nach)

        #self.ui.fr_params_plan.setHidden(False)
        list_podr = sorted(
            list(set([_['Подразделение'] for _ in self.Data.ETAP_BY_FIO.values() if _['этап'] not in (None, '') and  _['Компания'] == self.place.Имя])))
        self.ui.cmb_podrazdelenie.setDisabled(False)
        self.ui.cmb_podrazdelenie.clear()
        self.ui.cmb_podrazdelenie.addItem('')

        for podr in list_podr:
            self.ui.cmb_podrazdelenie.addItem(podr)

        # podrazdel_kod(self)
    if name_otch == 'mk_weight_statistics':
        podrazdel_kod(self)

    if name_otch == 'shop_output_by_direction':
        dat = F.date_add_days(F.datetostr(DT.today()), -30)
        konec = F.start_end_dates_c(date=dat, vid='m')[1]
        nach = F.start_end_dates_c(date=dat, vid='m')[0]
        self.ui.le_end_of_period.setText(konec)
        self.ui.le_start_of_period.setText(nach)
        list_etaps = sorted(list(set([_['этап'] for _ in self.Data.ETAP_BY_FIO.values() if _['этап'] != None])))
        self.ui.cmb_podrazdelenie.setEnabled(True)
        self.ui.cmb_podrazdelenie.clear()
        self.ui.cmb_podrazdelenie.addItem('')
        self.ui.cmb_podrazdelenie.addItems(list_etaps)
    if name_otch == 'shop_output_by_work_order':
        podrazdel_kod(self)
    if name_otch == 'work_log':
        nach_kon_mes(self, 'kon')
        podrazdel_none(self)
    if name_otch == 'unplanned_work':
        nach_kon_mes(self, 'kon')
        podrazdel_none(self)
    if name_otch == 'employee_output':
        nach_kon_mes(self, 'kon')
        fill_podrazd_by_empl_full(self)

    if name_otch == 'employee_productivity_dynamics':
        nach_kon_mes(self, 'kon')
        fill_podrazd_by_empl_full(self)
        #emploee(self)
    if name_otch == 'employees_output':
        nach_kon_mes(self, kon='end')
        podrazdel_from_dolgn_etap(self)
    if name_otch == 'current_work':
        nach_kon_mes(self, 'kon')
        podrazdel_kod(self)

    if name_otch == 'weekly_output_shipping_schedule':
        nach = '2023-01-01 00:00:00'
        self.ui.le_start_of_period.setText(nach)
        podrazdel_kod(self)
    if name_otch == 'selector_report':
        self.ui.le_start_of_period.setText(F.now("%Y-%m-%d %H:%M:%S"))
        self.ui.le_end_of_period.setText(F.now("%Y-%m-%d %H:%M:%S"))
        self.ui.cmb_podrazdelenie.clear()
        self.ui.cmb_podrazdelenie.addItems(
            ('Добавлено', 'Закрыто', 'Не закрыто', 'По плану закрыть', 'Просрочены', 'Все'))
        self.ui.cmb_podrazdelenie.setDisabled(False)
    if name_otch == 'tech_card_log':
        dat = F.date_add_days(F.datetostr(DT.today()), -1)
        konec = F.start_end_dates_c(date=dat, vid='d')[1]
        nach = F.start_end_dates_c(date=dat, vid='d')[0]
        self.ui.le_end_of_period.setText(konec)
        self.ui.le_start_of_period.setText(nach)
        podrazdel_none(self)
    if name_otch == 'remarks_log':
        last_month = F.now("") - relativedelta(months=1)
        konec = F.start_end_dates_c(last_month, '', 'm', "%Y-%m-%d %H:%M:%S")[1]
        nach = F.start_end_dates_c(last_month, '', 'm', "%Y-%m-%d %H:%M:%S")[0]
        self.ui.le_end_of_period.setText(konec)
        self.ui.le_start_of_period.setText(nach)
        podrazdel_none(self)
    if name_otch == 'selector_detailed_report':
        last_month = F.now("") - relativedelta(months=1)
        konec = F.start_end_dates_c(last_month, '', 'm', "%Y-%m-%d %H:%M:%S")[1]
        nach = F.start_end_dates_c(last_month, '', 'm', "%Y-%m-%d %H:%M:%S")[0]
        self.ui.le_end_of_period.setText(konec)
        self.ui.le_start_of_period.setText(nach)
        podrazdel_none(self)
    if name_otch == 'remarks_dynamics':
        dat = F.date_add_days(F.datetostr(DT.today()), -31)
        konec = F.start_end_dates_c(date=dat, vid='m')[1]
        nach = '2023-01-01 00:00:00'
        self.ui.le_start_of_period.setText(nach)
        self.ui.le_end_of_period.setText(konec)
        podrazdel_none(self)
    if name_otch == 'time_norm_comparison_by_direction':
        last_month = F.now("") - relativedelta(months=1)
        konec = F.start_end_dates_c(last_month, '', 'm', "%Y-%m-%d %H:%M:%S")[1]
        self.ui.le_start_of_period.setText("2023-01-01 00:00:00")
        self.ui.le_end_of_period.setText(konec)
        podrazdel_none(self)

    if name_otch == 'projects_in_progress_registry':

        podrazdel_kod(self)

    if name_otch == 'work_efficiency_per_minute':
        last_month = F.now("") - relativedelta(months=1)
        konec = F.start_end_dates_c(last_month, '', 'm', "%Y-%m-%d %H:%M:%S")[1]
        self.ui.le_start_of_period.setText("2024-04-01 00:00:00")
        self.ui.le_end_of_period.setText(konec)
        podrazdel_none(self)
    if name_otch == 'unplanned_work_analysis':
        last_month = F.now("") - relativedelta(months=1)
        konec = F.start_end_dates_c(last_month, '', 'm', "%Y-%m-%d %H:%M:%S")[1]
        self.ui.le_start_of_period.setText("2024-04-01 00:00:00")
        self.ui.le_end_of_period.setText(konec)
        podrazdel_none(self)
    if name_otch == 'plan_fact_orders_with_unplanned':
        last_month = F.now("") - relativedelta(months=1)
        konec = F.start_end_dates_c(last_month, '', 'm', "%Y-%m-%d %H:%M:%S")[1]
        self.ui.le_start_of_period.setText("2024-04-01 00:00:00")
        self.ui.le_end_of_period.setText(konec)
        podrazdel_none(self)
    if name_otch == 'equipment_load_report':

        podrazdel_none(self)
    if name_otch == 'project_report':
        self.ui.cmb_podrazdelenie.setDisabled(False)
        self.ui.cmb_podrazdelenie.clear()
        self.ui.cmb_podrazdelenie.addItem('Выбрать год в календаре')
    if name_otch == 'report_builder':
        name_type_path = 'viewer_builder_excel_path'
        path = CMS.load_tmp_path(name_type_path)
        file_path = CQT.f_dialog_name(self, 'Выбрать файл', path,'*.xlsx')
        if file_path == '.':
            return
        CMS.save_tmp_path(name_type_path, file_path,True)
        self.excel_parser = CEX.ExcelParser(file_path)
        worksheets = self.excel_parser.worksheets
        self.ui.cmb_podrazdelenie.clear()
        worksheets_cmb_values = ['Выберите лист', *worksheets]
        self.ui.cmb_podrazdelenie.addItems(worksheets_cmb_values)
        nach_kon_mes(self, 'kon')
        CQT.msgbox('Книга успешно загружена. Выберите лист')
@CQT.onerror
def get_list_py_by_year(self:mywindow,years:list):
    
    list_py = CSQ.custom_request_c(self.db_kplan,f"""
    SELECT 
        знпр."№ERP" || ' | ' || знпр."№проекта" || ' | ' || napravl_deyat."Псевдоним" || ' | ' || plan."Позиция" || ' | ' || пл_оуп."НомПл" || ' | ' || пл_оуп."Вес_кг"
    FROM знпр 
      INNER JOIN пл_оуп ON пл_оуп."Пномер_ЗП" = знпр."s_num" 
      INNER JOIN plan ON plan."Пномер" = пл_оуп."НомПл" 
      INNER JOIN napravl_deyat ON plan."Направление_деятельности" = napravl_deyat."Пномер" 
      
      WHERE знпр."Год" IN({CSQ.prepare_list_to_tuple(list(years))}) and plan.poki = {USRCNF.Config.place.poki}""", hat_c=False,one_column=True)
    DICT_COLOR = {k:F.align_colors(v['Цвет'])  for k,v in F.deploy_dict_c(self.Data.NAPRAVL_D,'Псевдоним').items()}
    tbl =[row.split(' | ') for row in list_py]
    tbl = [ {'№ERP':_[0],
             '№проекта':_[1],
            'Псевдоним':_[2],
            'Позиция':_[3],
            'НомПл':_[4],
             'Вес_кг': _[5]
    } for _ in tbl]
    proj = CQT.msgboxg_get_table(self,f'Выбрать проект {years[0]} года',tbl,selection_from_tbl=True,ExtendedSelection=False)
    
    CQT.fill_list_combobx(self,self.ui.cmb_podrazdelenie,list_py,[DICT_COLOR[_.split(" | ")[2]]for _ in list_py])
    if proj:
        self.ui.cmb_podrazdelenie.clear()
        self.ui.cmb_podrazdelenie.addItem(' | '.join(list(proj.values())))


@CQT.onerror
def nach_kon_mes(self: mywindow, kon="today", *args):
    # dat = F.datetostr(DT.today())
    dat = F.datetostr(QtCore.QDate.toPyDate(self.ui.calendarWidget.selectedDate()))
    konec = F.start_end_dates_c(date=dat, vid='m')[1]
    nach = F.start_end_dates_c(date=dat, vid='m')[0]
    if kon == "today":
        self.ui.le_end_of_period.setText(dat)
    else:
        self.ui.le_end_of_period.setText(konec)
    self.ui.le_start_of_period.setText(nach)

def check_interval(report_name: str, start: str, end: str):
    if not F.is_date(start) or not F.is_date(end):
        return
    if report_name == 'unplanned_work_analysis':
        interval = F.strtodate(start) - F.strtodate(end)
        if interval.days > 190:
            CQT.msgbox('Интервал дат для данного отчета не должен превышать 6 месяца ')
            return False
    return True

def _______GENERATE_REPORT_____________():
    pass

@CQT.progress_decorator
@CQT.onerror
def report_c(self: mywindow,hook_prog_bar=None,  *args):
    def oform_tbl(report_name):
        tbl = self.ui.tbl_report_c

        if report_name == 'employee_output':
            col_bad = CMS.Color_tbl(0)
            col_good = CMS.Color_tbl(100)

            col_start = CMS.Color_tbl(30)
            col_pause = CMS.Color_tbl(60)
            col_end = CMS.Color_tbl(90)

            for i in range(tbl.rowCount()):
                row = CQT.get_dict_line_form_tbl(tbl, i)
                if row['Подтвержд_вып'] == '0':
                    CQT.set_color_wtab_c(tbl, i, CQT.num_col_by_name_c(tbl, 'Подтвержд_вып'), *col_bad.rgb)
                else:
                    CQT.set_color_wtab_c(tbl, i, CQT.num_col_by_name_c(tbl, 'Подтвержд_вып'), *col_good.rgb)

                if row['Внеплан'] in ('1', '3'):
                    CQT.set_color_wtab_c(tbl, i, CQT.num_col_by_name_c(tbl, 'Внеплан'), *col_bad.rgb)
                if row['Учет'] == 'Учтен':
                    CQT.set_color_wtab_c(tbl, i, CQT.num_col_by_name_c(tbl, 'Учет'), *col_good.rgb)
                elif row['Учет'] == 'Не учтен':
                    CQT.set_color_wtab_c(tbl, i, CQT.num_col_by_name_c(tbl, 'Учет'), *col_bad.rgb)

                if row['Статус'] == 'Начат':
                    CQT.set_color_wtab_c(tbl, i, CQT.num_col_by_name_c(tbl, 'Статус'), *col_start.rgb)
                elif row['Статус'] == 'Приостановлен':
                    CQT.set_color_wtab_c(tbl, i, CQT.num_col_by_name_c(tbl, 'Статус'), *col_pause.rgb)
                elif row['Статус'] == 'Завершен':
                    CQT.set_color_wtab_c(tbl, i, CQT.num_col_by_name_c(tbl, 'Статус'), *col_end.rgb)

                if F.is_numeric(row['Коэфф_сложности']) and F.valm(row['Коэфф_сложности']) > 1 and F.valm(
                        row['Коэфф_сложности']) <= 2:
                    CQT.set_color_wtab_c(tbl, i, CQT.num_col_by_name_c(tbl, 'Коэфф_сложности'), *col_bad.rgb)
                if F.is_numeric(row['Коэфф_сложности']) and F.valm(row['Коэфф_сложности']) < 1:
                    CQT.set_color_wtab_c(tbl, i, CQT.num_col_by_name_c(tbl, 'Коэфф_сложности'), *col_good.rgb)


            # for j in range(tbl.columnCount()):
            #     tbl.setColumnWidth(j, tbl.columnWidth(j) + 8)
            #     CQT.font_cell_size_format(tbl, tbl.rowCount() - 2, j, bold=True)
            CQT._load_tbl(tbl,self.ui.tbl_report_c_filtr,True)

        if report_name == 'labor_costs':
            #self.ui.tbl_report_c.setToolTip(
            #    f'Необходимо попасть в диапазон от {self.PROC_OTKL_TRUDOZATRAT[0]} до {self.PROC_OTKL_TRUDOZATRAT[1]}')
            nk_proc = CQT.num_col_by_name_c(self.ui.tbl_report_c, 'Соответствие_%')
            nf_post_erp = CQT.num_col_by_name_c(self.ui.tbl_report_c, 'Минут_выгружено_ЕРП')
            nf_summ_min = CQT.num_col_by_name_c(self.ui.tbl_report_c, 'Сумм_Минут')
            for i in range(self.ui.tbl_report_c.rowCount()):
                val_of_proc = F.valm(self.ui.tbl_report_c.item(i, nk_proc).text())
                if val_of_proc < 100 and val_of_proc >= self.PROC_OTKL_TRUDOZATRAT[0]:
                    delta = (100 - val_of_proc) * 6
                    CQT.set_color_wtab_c(self.ui.tbl_report_c, i, nk_proc, 255, 255, 255 - delta)
                if val_of_proc > 100 and val_of_proc <= self.PROC_OTKL_TRUDOZATRAT[1]:
                    delta = val_of_proc - 100
                    CQT.set_color_wtab_c(self.ui.tbl_report_c, i, nk_proc, 255 - delta, 255, 255 - delta)
                if val_of_proc < self.PROC_OTKL_TRUDOZATRAT[0] or val_of_proc > self.PROC_OTKL_TRUDOZATRAT[1]:
                    CQT.set_color_wtab_c(self.ui.tbl_report_c, i, nk_proc, 255, 55, 55)
                dir_path = CMS.load_tmp_path('tdz_dir')
                self.ui.le_path_save.setText(dir_path)
                koef = 0
                val_summ_min = F.valm(self.ui.tbl_report_c.item(i, nf_summ_min).text())
                if val_summ_min > 0:
                    val_erp_min, koef = F.valm(self.ui.tbl_report_c.item(i, nf_post_erp).text().split('('))
                    koef = round(F.valm(koef.replace('%)','')))
                obj_col = CMS.Color_tbl(koef)
                CQT.set_color_wtab_c(self.ui.tbl_report_c, i, nf_post_erp, obj_col.r, obj_col.g, obj_col.b)

        if report_name == 'timesheet_labor_deviation_report':
            tbl = self.ui.tbl_report_c

            list_vals = []
            list_vals_scud = []
            nf_otkl_trdz = CQT.num_col_by_name_c(tbl, 'Отклонение трдз от таб,%')
            nf_state = CQT.num_col_by_name_c(tbl, 'Статус')
            nf_podr = CQT.num_col_by_name_c(tbl, 'Подразделение')
            nf_otkl_scud = CQT.num_col_by_name_c(tbl, 'Отклонение СКУД от таб,%')
            
            for i in range(tbl.rowCount()):
                list_vals_scud.append(F.valm(tbl.item(i,nf_otkl_trdz).text()))
            max_val_scud = max([abs(min(list_vals_scud)), max(list_vals_scud)])
            delta_scud = 100/max_val_scud
            
            for i in range(tbl.rowCount()):
                list_vals.append(F.valm(tbl.item(i,nf_otkl_scud).text()))
            max_val = max([abs(min(list_vals)), max(list_vals)])
            delta = 100/max_val
            
            clr_bad = CMS.Color_tbl(0)
            clr_good = CMS.Color_tbl(100)
            clr_middle = CMS.Color_tbl(50)
            for i in range(tbl.rowCount()):
                otkl = abs(F.valm(tbl.item(i,nf_otkl_trdz).text()))*delta
                clr = CMS.Color_tbl(otkl,True)
                CQT.set_color_wtab_c(tbl,i,nf_otkl_trdz,clr.r,clr.g,clr.b)
                
                otkl_scud = abs(F.valm(tbl.item(i,nf_otkl_scud).text()))*delta_scud
                clr = CMS.Color_tbl(otkl_scud,True)
                CQT.set_color_wtab_c(tbl,i,nf_otkl_scud,clr.r,clr.g,clr.b)
                
                if tbl.item(i,nf_state).text() == 'Работа':
                    CQT.set_color_wtab_c(tbl, i, nf_state, clr_good.r, clr_good.g, clr_good.b)
                elif tbl.item(i,nf_state).text() == 'Увольнение':
                    CQT.set_color_wtab_c(tbl, i, nf_state, clr_bad.r, clr_bad.g, clr_bad.b)
                else:
                    CQT.set_color_wtab_c(tbl, i, nf_state, clr_middle.r, clr_middle.g, clr_middle.b)
                
                if tbl.item(i,nf_podr).text() in self.DICT_PODR_RC:
                    clr_p_r,clr_p_g,clr_p_b = self.DICT_PODR_RC[tbl.item(i,nf_podr).text()]['Цвет'].split(',')
                    CQT.set_color_wtab_c(tbl, i, nf_podr, clr_p_r,clr_p_g,clr_p_b)
                
        if report_name == 'competency_matrix':
            tbl = self.ui.tbl_report_c
            t = CQT.TableContext(tbl)
            t.hide('id_user')
            t.hide('id_comp')
            t.hide('_color_dep')
            t.hide('id_depatment_mes')


    #self.ui.tbl_report_c.setToolTip('')
    self.ui.btn_save_txt.setDisabled(True)
    self.ui.fr_save_txt.setHidden(True)
    self.ui.fr_addition_tbl.setHidden(True)
    self.ui.fr_erp_handler.setHidden(True)
    self.ui.fr_params_plan.setHidden(True)
    self.ui.btn_save_txt.setText(f'Выгрузить')
    self.ui.le_path_save.setEnabled(True)
    nach = self.ui.le_start_of_period.text()
    konec = self.ui.le_end_of_period.text()
    lbl_report = CQT.CustLabel(self.ui.lbl_sort_c_report)
    clear_text = lbl_report.get_user_data('', 'clear_text')
    report_name = lbl_report.get_user_data()
    podrazd = self.ui.cmb_podrazdelenie.currentText()
    podrazd_data = self.ui.cmb_podrazdelenie.currentData(QtCore.Qt.UserRole)

    add_val = self.ui.cmb_addit_sort_c_report.currentText()
    self.ui.fr_mk_zamech.setHidden(True)
    self.ui.frame.setHidden(True)
    self.ui.fr_personal.setHidden(True)
    if self.ui.le_start_of_period.isEnabled() and self.ui.le_end_of_period.isEnabled():
        if not check_interval(report_name, nach, konec):
            return
        if nach == '' or F.is_date(nach) == False:
            CQT.msgbox('Не корректная дата начала')
            return
        if konec == '' or F.is_date(konec) == False:
            CQT.msgbox('Не корректная дата конца')
            return
        nach_dt = F.strtodate(nach)
        konec_dt = F.strtodate(konec)

    if clear_text == '':
        CQT.msgbox('Не выбран вид отчета')
        return
    if podrazd == '':
        CQT.msgbox('Не выбрано подразделение')
        return

    hook_prog_bar.open()
    hook_prog_bar.set(0)
    hook_prog_bar.text('Очистка таблиц')
    tbl = self.ui.tbl_report_c
    CQT.clear_tbl(tbl)
    CQT.clear_tbl(self.ui.tbl_report_add)
    CQT.clear_tbl(self.ui.tbl_report_add_summ)
    CQT.clear_tbl(self.ui.tbl_report_add_filtr)
    CQT.clear_tbl(self.ui.tbl_viev_etaps_name)
    CQT.set_color_sort_cell_table_c(self.ui.tbl_report_c,SelectionRow=False)
    CQT.set_color_sort_cell_table_c(self.ui.tbl_report_add,SelectionRow=False)
    CQT.set_color_sort_cell_table_c(self.ui.tbl_viev_etaps_name, SelectionRow=False)
    CQT.set_color_sort_cell_table_c(self.ui.tbl_viev_etaps_erp, SelectionRow=False)
    rez_spis = [[]]
    
    self.permission = False
    self.filter_combo_dict_widget = None
    self.filter_check_box_dict_widget = None
    self.global_arm_oper_user_fio = None
    clear_graf(self)
    CMS.save_tmp_stukt(report_name, 'last_used_report')
    # self.fill_cmb_sorts_repot()
    hook_prog_bar.set(5)
    hook_prog_bar.text('Расчет данных')

    def report_excel_builder(self):
        cur_sheet = self.ui.cmb_podrazdelenie.currentText()
        if cur_sheet in self.excel_parser.worksheets:
            return self.excel_parser.data_by_worksheet(cur_sheet)
        return []

    fnc_oform = None

    self.DICT_ALIASES_FIELDS_REPORT = None
    self.autotype_report_table = False

    if report_name == 'weight_by_closed_mk':
        rez_spis, fnc_oform = weight_by_closed_mk(self,nach,konec)


    if report_name == 'diver_trdz_1c_mes':
        rez_spis, fnc_oform = diver_trdz_1c_mes(self,nach,konec)

    if report_name == 'by_open_naryads':
        rez_spis, fnc_oform = report_by_open_naryads(self,nach,konec)

    if report_name == 'manage_kro':
        if podrazd_data == 'insert':
            rez_spis = report_add_new_kro(self,nach,konec)
        if podrazd_data == 'report':
            rez_spis = report_kro(self,nach,konec)

    if report_name == 'competency_matrix':
        if podrazd_data == 'by_depatment':
            rez_spis = report_matrix_competence_by_depatment(self,nach,konec)
        elif podrazd_data == 'by_emploee':
            rez_spis = report_matrix_competence(self,nach)

    if report_name == 'report_builder':
        rez_spis = report_excel_builder(self)

    if report_name == 'not_exported_work_orders':
        rez_spis = not_upload_erp_nar(self, nach, konec)

    if report_name == 'employee_productivity_dynamics':
        rez_spis = dinam_proizv_sotr(self, nach, konec, add_val)
    if report_name == 'timesheet_labor_deviation_report':
        rez_spis = otkl_tabel_trdz(self, nach, konec, podrazd)
    if report_name == 'active_projects_execution':
        rez_spis = ispoln_pl_month_all(self, self.db_kplan, self.db_resxml, self.bd_naryad, self.bd_users, self.Data.DICT_PROFESSIONS,
                                   self.Data.DICT_VID_RABOT, podrazd)
    if report_name == 'bonds_zp_kpl':
        rez_spis, fnc_oform = bonds_zp_kpl(self, nach, konec)
    if report_name == 'product_acceptance':
        rez_spis, fnc_oform = product_acceptance(self, nach, konec)

    if report_name == 'compare_nomen_tnved_code':
        rez_spis, fnc_oform = compare_nomen_tnved_code(self,self.DTCLS.report_init_mngr.selected_uuid)

    if report_name == 'upload_dates_sign_KT':
        rez_spis, fnc_oform = upload_dates_sign_KT(self)

    if report_name == 'project_assignment_history_for_monthly_plan':
        rez_spis, fnc_oform = project_assignment_history_for_monthly_plan(self,self.DTCLS.report_init_mngr.selected_data)

    if report_name == 'access_log_commercial_secrets':
        rez_spis, fnc_oform = access_log_commercial_secrets(self,nach_dt, konec_dt)


    if report_name == 'register_of_commercial_secrets_docs':
        rez_spis, fnc_oform = register_of_commercial_secrets_docs(self,nach_dt, konec_dt)

    if report_name == 'register_of_commercial_secrets':
        rez_spis, fnc_oform = register_of_commercial_secrets(self,nach_dt, konec_dt)

    if report_name == 'statistics_frequency_nomenclature':
        rez_spis, fnc_oform = statistics_frequency_nomenclature(self, nach_dt, konec_dt)

    if report_name == 'backlog_workshop_summary_with_table':
        rez_spis, fnc_oform = backlog_workshop_summary_with_table(self,podrazd_data)
    if report_name == 'backlog_workshop':
        rez_spis, fnc_oform = backlog_workshop(self,podrazd_data)

    if report_name == 'analytics_otk':
        rez_spis, fnc_oform = analytics_otk(self, nach, konec)
    if report_name == 'analytics_for_all_PGVU_valves':
        rez_spis, fnc_oform = analytics_for_all_PGVU_valves(self, nach, konec)
    if report_name == 'sequence_steps_order_process':
        rez_spis, fnc_oform = sequence_steps_order_process(self, nach, konec)
    if report_name == 'monthly_plan_execution':
        rez_spis = ispoln_pl_month(self.db_kplan, self.db_resxml, self.bd_naryad, self.Data.DICT_PROFESSIONS,
                                   self.Data.DICT_VID_RABOT, podrazd)
    if report_name == 'work_distribution_by_direction':
        rez_spis = raspredelenie_po_naprfvleniam_proc(self, nach, konec)
    if report_name == 'project_schedule_deviations':
        rez_spis = divergence_of_date_proj(self, nach, konec)
    if report_name == 'top_output':
        rez_spis = virabotka_top(self, nach, konec, podrazd)
    if report_name == 'assembly_specific_labor_intensity':
        rez_spis, fnc_oform = udel_trud_sort_c(self, nach, konec)
        self.ui.btn_save_txt.setDisabled(False)
        self.ui.fr_save_txt.setHidden(False)
    if report_name == 'unplanned_work_by_direction':
        napr = podrazd
        podrazd = self.ui.cmb_gant_tochnost_dat.currentText()
        if podrazd == '':
            podrazd = 'Сборка+сварка'
        rez_spis = vneplan_po_napravl(self, nach, konec, napr, podrazd)
    if report_name == 'monthly_plan_fact_schedule':
        rez_spis = plan_fact_grafic_mes(self, nach, konec)
    if report_name == 'assembly_productivity_schedule':
        rez_spis = gr_ud_proizv_cexa(self, nach, konec)
    if report_name == 'remarks_log':
        rez_spis = jurnal_zamech(self, nach, konec)
        self.ui.fr_mk_zamech.setHidden(False)
        ZMCH.load_table_add(self)
        ZMCH.load_table_zamech(self)
    if report_name == 'remarks_dynamics':
        rez_spis = jurnal_zamech_dinamic(self, nach, konec)
    if report_name == 'tech_card_log':
        rez_spis = jurnal_tk(self, nach, konec)
    if report_name == 'material_norms_completed_orders':
        rez_spis = norm_mat_po_zav_nar(self, nach, konec)
    if report_name == 'created_work_orders_unprocessed_weight':
        rez_spis = neosv_ves_po_sozd_nar(self, podrazd)
    if report_name == 'monthly_employee_output_report':
        rez_spis = virabotka_sotr_za_mes(self, nach, konec)
    if report_name == 'personnel_reporting':
        rez_spis = None

        date_start = F.strtodate(self.ui.le_start_of_period.text())
        date_end = F.strtodate(self.ui.le_end_of_period.text())
        RPTP.init_dates_reports(date_start,date_end)
        self.ui.fr_addition_tbl.setHidden(False)
        if podrazd_data == 'events':
            RPTP.load_pers_events()
        if podrazd_data == 'settings':
            RPTP.load_pers_rules()
        if podrazd_data == 'report':
            RPTP.load_pers_report()
        self.ui.fr_personal.setHidden(False)

    if report_name == 'labor_costs':
        self.ui.fr_params_plan.setHidden(False)
        self.current_podr_text = podrazd
        self.current_podr_data = podrazd_data
        rez_spis = trudozatraty(self, nach, konec, podrazd)
        self.ui.btn_save_txt.setDisabled(False)
        self.ui.fr_save_txt.setHidden(False)
        self.ui.frame.setHidden(False)
        self.ui.fr_erp_handler.setHidden(False)
        if self.ARM_oper_using:
            self.ui.fr_addition_tbl.setHidden(False)
            self.ui.fr_addition_tbl.setHidden(False)
        CQT.set_color_sort_cell_table_c(self.ui.tbl_report_c, SelectionRow=True)
        CQT.set_color_sort_cell_table_c(self.ui.tbl_report_add, SelectionRow=True)
        CQT.set_color_sort_cell_table_c(self.ui.tbl_viev_etaps_name, SelectionRow=True)
        CQT.set_color_sort_cell_table_c(self.ui.tbl_viev_etaps_erp, SelectionRow=True)

    if report_name == 'mk_weight_statistics':
        rez_spis = statistic_normoweight_MK_c(self, nach, konec, podrazd)
    if report_name == 'shop_output_by_direction':
        rez_spis = virabotka_ceha(self, nach, konec, podrazd, f_napravl=True)
    if report_name == 'shop_output_by_work_order':
        rez_spis = virabotka_ceha_ponaryadno(self, nach, konec, podrazd)
    if report_name == 'work_log':
        rez_spis = jurnal_rabot(self, nach, konec)
    if report_name == 'unplanned_work':
        rez_spis = vneplan_rabot(self, nach, konec)
    if report_name == 'employee_output':
        rez_spis = virabotka_sotr(self, nach, konec, add_val)
    if report_name == 'employees_output':
        rez_spis = virabotka_sotrudnikov(self, nach, konec, podrazd)
        self.ui.fr_save_txt.setHidden(False)
        self.ui.btn_save_txt.setText(f'Выгрузить в ЕРП')
        self.ui.le_path_save.setEnabled(False)
        self.ui.btn_save_txt.setDisabled(False)
    if report_name == 'current_work':
        rez_spis = tekush_raboty(self, podrazd)
    if report_name == 'weekly_output_shipping_schedule':
        rez_spis = ponedelniy_grafik_vir_otgr(self, nach, konec, podrazd)

    if report_name == 'selector_report':
        rez_spis = report_c_selector(self, nach, konec, podrazd)
    if report_name == 'selector_detailed_report':
        rez_spis = report_c_selector_2(self, nach, konec, podrazd)
    if report_name == 'time_norm_comparison_by_direction':
        rez_spis = sravn_nv_napr(self, nach, konec)

    if report_name == 'projects_in_progress_registry':
        rez_spis = ready_procent_ver2(self, nach, konec, podrazd)


    if report_name == 'work_efficiency_per_minute':
        rez_spis = analysis_effectiv_work_per_minute(self, nach, konec, podrazd)
    if report_name == 'unplanned_work_analysis':

        rez_spis = analysis_vneplan_by_vid_rab(self, nach, konec, podrazd)
        self.ui.fr_save_txt.setHidden(False)
        self.ui.btn_save_txt.setText(f'Выгрузить коэфф. в БД')
        self.ui.le_path_save.setEnabled(False)
        self.ui.btn_save_txt.setDisabled(False)
    if report_name == 'plan_fact_orders_with_unplanned':
        rez_spis = planfact_nar_s_vneplan(self, nach, konec, podrazd)
    if report_name == 'equipment_load_report':
        rez_spis = report_of_load_machine(self, nach,konec, podrazd)
    if report_name == 'project_report':
        rez_spis = report_by_proj(self, nach, konec, podrazd)


    if rez_spis == None:
        return

    hook_prog_bar.set(80)
    hook_prog_bar.text('Заполение таблиц')

    CQT.fill_wtabl(rez_spis,tbl,auto_type=self.autotype_report_table,height_row=24,sortingEnabled=True,
                   aliases_header=self.DICT_ALIASES_FIELDS_REPORT)
    t = CQT.TableContext(tbl)
    t.reload()

    hook_prog_bar.set(90)
    hook_prog_bar.text('Оформление таблиц')

    if fnc_oform:
        fnc_oform(tbl)


    # --- apply_summ_с со sredn=True
    if report_name in (
            'projects_in_progress_registry',
            'shop_output_by_work_order',
            'weekly_output_shipping_schedule',
            'mk_weight_statistics',
            'monthly_employee_output_report',
            'created_work_orders_unprocessed_weight',
            'material_norms_completed_orders',
            'tech_card_log',
            'remarks_log',
            'time_norm_comparison_by_direction',
            'assembly_productivity_schedule',
            'top_output',
            'project_schedule_deviations',
            'monthly_plan_fact_schedule',
            'employee_productivity_dynamics'
    ):
        CMS.apply_summ_с(self, tbl, sredn=True)

    # --- apply_summ_с со sredn=False
    if report_name in ('work_distribution_by_direction',
               'employees_output',
               'work_log',
               'employee_output',

               ):
        CMS.apply_summ_с(self, tbl, sredn=False)

    # --- отдельное оформление плана
    if report_name in (
            'monthly_plan_execution',
            'active_projects_execution'
    ):
        oform_tbl_execute_monh_plan(tbl)

    # --- особый случай с правами
    if report_name == 'remarks_log':
        self.permission = CMS.user_access(
            self.bd_naryad,
            'просмотр_журнал_замечаний_корректировка_вн',
            F.user_full_namre(),
            False
        )

    CMS.fill_filtr_c(self, self.ui.tbl_report_c_filtr, tbl, hidden_scroll=True,combo_dict=self.filter_combo_dict_widget,
                     check_box_dict=self.filter_check_box_dict_widget,save_data = True)
    CMS.update_width_filtr(tbl, self.ui.tbl_report_c_filtr)

    if self.fnc_oform_after_filter:
        self.fnc_oform_after_filter(tbl,self.ui.tbl_report_c_filtr)


    # --- только оформление таблицы
    if report_name in (
            'labor_costs',
            'timesheet_labor_deviation_report',
            'employee_output',
            'competency_matrix',
    ):
        oform_tbl(report_name)
    hook_prog_bar.set(100)
    hook_prog_bar.text('')





    if self.chk_autohide:
        self.up_down()


def report_by_proj(self:mywindow,  nach, konec, podrazd=None, *args):
    if podrazd == None or podrazd.count(' | ') != 5:
        return
    py,proj,napravl_deyat,poz, kpl, ves = podrazd.split(' | ')
    list = CSQ.custom_request_c(self.bd_naryad,fr"""
    SELECT 
        "mk"."Пномер", "mk"."Номенклатура", "mk"."Вес", "mk"."Количество", "mk"."Статус", 
    "дорезки_мк"."Причина" AS "дорезки_мк_Причина", 

            "тип_дорезок"."Имя" AS "тип_дорезок_Имя", 
            "тип_дорезок"."Коэффициент_наряда" AS "тип_дорезок_Коэффициент_наряда", 

            "тип_доработок"."Имя" AS "тип_доработок_Имя", 
            "тип_доработок"."Коэффициент_наряда" AS "тип_доработок_Коэффициент_наряда", 

            "Тип_мк"."Имя" AS "Тип_мк_Имя", 
    
    "naryad"."Пномер" as "Наряд Пномер", 
    "naryad"."Дата" as "Наряд Дата", 
    "naryad"."Внеплан" as "Наряд Внеплан", 
    "naryad"."Распред_дата" as "Наряд Распред_дата",
    '' as  "Наряд Этап", 
    "naryad"."ФИО" as "Наряд ФИО", 
    "naryad"."Фвремя" as "Наряд Фвремя", 
    "naryad"."ФИО2" as "Наряд ФИО2", 
    "naryad"."Фвремя2" as "Наряд Фвремя2", 
    "naryad"."Твремя" as "Наряд Твремя", 
    "naryad"."Норма_времени" as "Наряд Норма_времени", 
    "naryad"."Подтвержд_вып_дата" as "Наряд Подтвержд_вып_дата", 
    "naryad"."Подтвержд_вып_фио" as "Наряд Подтвержд_вып_фио", 
    "naryad"."Кол_повт_приемок" as "Наряд Кол_повт_приемок",
    "naryad"."Виды_работ" as "Наряд Виды_работ",  

    
    "jurnal"."Пномер" as "Журнал работ Пномер",
    "jurnal"."Дата" as "Журнал работ Дата",
    "jurnal"."ФИО" as "Журнал работ ФИО",
    "jurnal"."Подытог" as "Журнал работ Подытог",
    "jurnal"."Подытог_нормы" as "Журнал работ Подытог_нормы",
    "jurnal"."Дата_выгрузки_ЕРП" as "Журнал работ Дата_выгрузки_ЕРП",
    "jurnal"."ФИО_выгрузки_ЕРП" as "Журнал работ ФИО_выгрузки_ЕРП",
    "jurnal"."Минут_выгружено_ЕРП" as "Журнал работ Минут_выгружено_ЕРП",
    "jurnal"."Статус" as "Журнал работ Статус", 
    "jurnal"."Примечание" as "Журнал работ Примечание" 
    FROM mk 
    INNER JOIN "naryad" on naryad."Номер_мк" = mk."Пномер" 
    INNER JOIN "jurnal" on jurnal."Номер_наряда" = naryad."Пномер" 
    LEFT JOIN "дорезки_мк" ON дорезки_мк."Номер_мк" = mk."Пномер"  
    LEFT JOIN "тип_дорезок" ON тип_дорезок."Пномер" = дорезки_мк."Причина"  
    LEFT JOIN "тип_доработок" ON тип_доработок."Пномер" = mk."Тип_доработки" 
    LEFT JOIN "Тип_мк" ON Тип_мк."Пномер" = mk."Тип" 
WHERE mk."НомКплан" = {kpl}; 
""", rez_dict=True)
    for item in list:

        if item["Наряд Виды_работ"] != '':
            first_vid = item["Наряд Виды_работ"].split('|')[0]
            if first_vid in self.DICT_VID_RABOT:
                item["Наряд Этап"] = self.DICT_VID_RABOT[first_vid]['этап']

    return list

def report_of_load_machine(self, nach, konec, podrazd=None, *args):
    tbl = [['Станок', 'Твремя', 'Фвремя', 'Должности']]
    db_naryad = 'SRV:Naryad.db'
    db_resxml = 'SRV:BD_resxml.db'
    query = CSQ.SqlQuery(
        sqlite=f"""
            SELECT * FROM jurnal j 
            INNER JOIN naryad n ON n.Пномер = j.Номер_наряда 
            WHERE datetime(j.Дата) > datetime("{nach}") and datetime(j.Дата) < datetime("{konec}")
                AND j."Статус" = 'Завершен'
                AND n."Номер_мк" != 0
        """,
        postgres=f"""
            SELECT * FROM jurnal j 
            INNER JOIN naryad n ON n."Пномер" = j."Номер_наряда" 
            WHERE (j."Дата")::timestamp > ('{nach}')::timestamp and (j."Дата")::timestamp < ('{konec}')::timestamp
                AND j."Статус" = 'Завершен'
                AND n."Номер_мк" != 0
        """,
    )
    list_naryad = CSQ.custom_request_c(
        db_naryad,
        query,
        rez_dict=True,
        hat_c=False
    )
    request = """
            SELECT 
            "mk"."Пномер",
            "mk"."Дата",
            "mk"."Статус",
            "mk"."Номенклатура",
            "mk"."Номер_заказа",
            "mk"."Номер_проекта",
            "mk"."Вид",
            "mk"."Примечание",
            "mk"."Основание",
            "mk"."Прогресс",
            "mk"."Приоритет",
            "mk"."Направление",
            "mk"."Вес",
            "mk"."xml",
            "mk"."Количество",
            "mk"."Статус_ЧПУ",
            "mk"."Ресурсная",
            "mk"."Дата_завершения",
            "mk"."Коэф_парал",
            "mk"."Обеспечение",
            "mk"."Место",
            "mk"."Искл_план_рм",
            "mk"."Тип",
            "mk"."Ресурсная_дата",
            "mk"."ФИО",
            "mk"."НомКплан",
            "mk"."check_execute_opers",
            "mk"."Тип_доработки",
            "mk"."На_удал",

            "дорезки_мк"."Причина" AS "дорезки_мк_Причина",

            "тип_дорезок"."Имя" AS "тип_дорезок_Имя",
            "тип_дорезок"."Коэффициент_наряда" AS "тип_дорезок_Коэффициент_наряда",

            "тип_доработок"."Имя" AS "тип_доработок_Имя",
            "тип_доработок"."Коэффициент_наряда" AS "тип_доработок_Коэффициент_наряда",

            "Тип_мк"."Имя" AS "Тип_мк_Имя",
            "Тип_мк"."rgb" AS "Тип_мк_rgb"

             FROM mk LEFT JOIN дорезки_мк ON "дорезки_мк"."Номер_мк" = "mk"."Пномер"  
            LEFT JOIN "тип_дорезок" ON "тип_дорезок"."Пномер" = "дорезки_мк"."Причина"  
            LEFT JOIN "тип_доработок" ON "тип_доработок"."Пномер" = "mk"."Тип_доработки" 
            LEFT JOIN "Тип_мк" ON "Тип_мк"."Пномер" = "mk"."Тип"
            WHERE "mk"."Пномер" IN ({nums}) AND "mk"."Пномер" != 0;"""

    res_xml_query = '''SELECT "Номер_мк", "data" FROM res WHERE "Номер_мк" IN ({nums})'''

    nums_mk = {
        str(naryad['Номер_мк']): {'naryad': naryad}
        for naryad in list_naryad
    }

    response_mk = CSQ.custom_request_c(db_naryad, request.format(nums=', '.join(nums_mk.keys())), rez_dict=True,
                                       hat_c=False)
    response_res = CSQ.custom_request_c(db_resxml, res_xml_query.format(nums=', '.join(nums_mk.keys())), hat_c=False)
    dict_res = dict(response_res)
    machines = defaultdict(dict)
    mach = defaultdict(list)
    for mk in response_mk:
        mk_pk = mk['Пномер']
        operations_nar = nums_mk[str(mk_pk)]['naryad']['Операции'].split('|')
        operations_times = nums_mk[str(mk_pk)]['naryad']['Опер_время'].split('|')
        fact_time_1 = nums_mk[str(mk_pk)]['naryad']['Фвремя'] if nums_mk[str(mk_pk)]['naryad']['Фвремя'] else float()
        fact_time_2 = nums_mk[str(mk_pk)]['naryad']['Фвремя2'] if nums_mk[str(mk_pk)]['naryad']['Фвремя2'] else float()
        fact_time = float(fact_time_1) + float(fact_time_2)
        instance = CMS.Marshrut_cards(mk_pk, db_naryad, db_resxml, row_from_db=mk,
                                      byte_data_res_from_db=dict_res.get(mk_pk))
        if instance.res:
            for res in instance.res:
                for operation_res in res.get('Операции', []):
                    oper_name = operation_res.get('Опер_наименование')
                    machine_name = operation_res.get('Опер_оборудование_наименование')
                    machines[oper_name]['Операция_instance'] = operation_res
                    mach[machine_name].append(machines[oper_name])
                    machines[oper_name]['name'] = operation_res.get('Опер_оборудование_наименование')
                    machines[oper_name].setdefault('Фвремя', float())
                    machines[oper_name].setdefault('Твремя', float())
                    machines[oper_name].setdefault('Должности', set()).add(
                        operation_res.get('Опер_профессия_наименование', ''))

            operation_times = [
                float(op_time)
                for op_time in operations_times
            ]

            if (
                    not operations_nar
                    or len(operations_nar) != len(operation_times)
            ):
                print(
                    f'МК {mk_pk}: не совпадает количество '
                    f'операций и времён '
                    f'({len(operations_nar)}/{len(operation_times)})'
                )
                continue

            remains_time = (
                                   fact_time - sum(operation_times)
                           ) / len(operation_times)

            for op_nar, op_time in zip(
                    operations_nar,
                    operation_times
            ):
                _, name = op_nar.split('$', 1)

                machines[name]['Твремя'] += op_time
                machines[name]['Фвремя'] += (
                        op_time + remains_time
                )

    for k, v in mach.items():
        machine = {'Станок': k, 'Твремя': 0, 'Фвремя': 0}
        for oper in v:
            machine['Твремя'] += oper['Твремя']
            machine['Фвремя'] += oper['Фвремя']
        machine['Твремя'] = abs(round(machine['Твремя']))
        machine['Фвремя'] = abs(round(machine['Фвремя']))
        machine['Должности'] = v and ', '.join(d for d in v[0]['Должности'] if d)
        tbl.append(list(machine.values()))

    return tbl

def oform_tbl_execute_monh_plan(tbl):
    list_exclude_fields_oform = ['Примечание', 'Примечание_сб']
    tbl_color = []
    for i in range(tbl.rowCount()):
        tmp_row_color = []
        row = CQT.get_dict_line_form_tbl(tbl, i)
        for j, key in enumerate(row.keys()):
            str_color = f'rgb(255,255,255,0.7)'
            if key not in list_exclude_fields_oform:
                if '/' in row[key] and row[key].count('/')==1:
                    val, summ = row[key].split('/')
                    if F.valm(val) == 0 and F.valm(summ) == 0:
                        tmp_row_color.append(str_color)
                        continue
                    percent = 0
                    if F.valm(summ) > 0:
                        percent = F.valm(val) / F.valm(summ) * 100
                    else:
                        percent = 100
                    clr = CMS.Color_tbl(percent)
                    CQT.set_color_wtab_c(tbl, i, j, clr.r, clr.g, clr.b)
                    str_color = f'rgb({clr.r},{clr.g},{clr.b},0.7)'
                elif '%' in key and row[key] != '':
                    percent = F.valm(row[key])
                    clr = CMS.Color_tbl(percent)
                    CQT.set_color_wtab_c(tbl, i, j, clr.r, clr.g, clr.b)
                    str_color = f'rgba({clr.r},{clr.g},{clr.b},0.7)'
            tmp_row_color.append(str_color)
        tbl_color.append(tmp_row_color)
    return tbl_color


def rc_po_fio(self, fio):
    fio_rc = False
    if fio in self.DICT_EMPLOEE_FULL:
        fio_podrazd = self.DICT_EMPLOEE_FULL[fio]['Подразделение']
        for podr in self.DICT_RC.keys():
            if self.DICT_RC[podr]['empl_Подразделение'] == fio_podrazd:
                fio_rc = podr
    return fio_rc


def gr_ud_proizv_cexa(self: mywindow, nach, konec, *args):
    def get_ves_from_res_and_xml():
        def podgotovka_xml(self, spis_xml: list, xml_head='', show_negruz=False):
            if spis_xml == None:
                return
            rez = []
            if xml_head == '':

                self.xml_head = 0
            else:
                self.xml_head = xml_head

            for i in range(len(spis_xml)):
                if spis_xml[i]['data']['Покупное изделие'] == '1':
                    if spis_xml[i]['data']['Обозначение полное'].strip() == '':
                        spis_xml[i]['data']['Обозначение полное'] = F.shifr(spis_xml[i]['data']['Наименование'])[:13]
                else:
                    if spis_xml[i]['data']['Обозначение полное'].strip() == '':
                        CQT.msgbox(
                            f"Ошибка {spis_xml[i]['data']['Наименование']} {spis_xml[i]['data']['Обозначение полное']} не имеет Обозначение/не покупная")
                        return
                if 'Классификатор изделия' in spis_xml[i]['data']:
                    if spis_xml[i]['data']['Классификатор изделия'] == None:
                        spis_xml[i]['data']['Классификатор изделия'] = ''
                if 'Код ERP' in spis_xml[i]['data']:
                    if spis_xml[i]['data']['Код ERP'] == None:
                        spis_xml[i]['data']['Код ERP'] = ''

                mat = "/".join(
                    (str(spis_xml[i]['data']['Масса']).replace(',', '.'),
                     F.clear_row_for_file_name_c(str(spis_xml[i]['data']['Материал'])),
                     F.clear_row_for_file_name_c(str(spis_xml[i]['data']['Материал2'])),
                     F.clear_row_for_file_name_c(str(spis_xml[i]['data']['Материал3']))))
                spis_xml[i]['data']['Масса/М1,М2,М3'] = mat
                spis_xml[i]['data'].pop('Материал', None)
                spis_xml[i]['data'].pop('Материал2', None)
                spis_xml[i]['data'].pop('Материал3', None)
                spis_xml[i]['data']['Наименование'] = F.clear_row_for_file_name_c(spis_xml[i]['data']['Наименование'])
                spis_xml[i]['data']['Обозначение полное'] = F.clear_row_for_file_name_c(
                    spis_xml[i]['data']['Обозначение полное'])
                if 'Сводное наименование' in spis_xml[i]['data']:
                    spis_xml[i]['data']['Сводное наименование'] = F.clear_row_for_file_name_c(
                        spis_xml[i]['data']['Сводное наименование'])

                if 'Тип' in spis_xml[i]['data']:
                    if show_negruz:
                        rez.append(spis_xml[i])
                    else:
                        if spis_xml[i]['data']['Тип'] not in self.TIP_NEGRUZ_DSE:
                            rez.append(spis_xml[i])
                        else:
                            tek_ur = spis_xml[i]['level_c']
                            if i == 0:
                                pred_ur = -1
                            else:
                                pred_ur = spis_xml[i - 1]['level_c']
                            delta_ur = tek_ur - pred_ur
                            for j in range(i + 1, len(spis_xml)):
                                if spis_xml[j]['level_c'] <= tek_ur:
                                    break
                                spis_xml[j]['level_c'] -= delta_ur
                else:
                    rez.append(spis_xml[i])
            return rez

        self.TIP_NEGRUZ_DSE = ('Сборочный чертёж', 'Изделие проекта', 'Монтажный чертёж', 'Материал')
        DICT_MAT = F.deploy_dict_c(CSQ.custom_request_c(self.bd_mat, f"""SELECT * FROM nomen""", rez_dict=True), 'Код')
        DICT_FILTR = F.deploy_dict_c(
            CSQ.custom_request_c(self.bd_mat, f"""SELECT * FROM complex_filtr""", rez_dict=True), 'kod')
        query = CSQ.SqlQuery(
            sqlite=f"""SELECT mk."Пномер", mk."Дата_завершения", mk."Количество", mk.xml  FROM mk WHERE "Дата_завершения" != ""
                    and datetime(Дата_завершения) >= datetime("{nach}") and datetime(Дата_завершения) < datetime("{konec}")""",
            postgres=f"""
            SELECT 
                mk."Пномер", 
                mk."Дата_завершения", 
                mk."Количество", 
                mk."xml"  
            FROM mk WHERE "Дата_завершения" != ''
                    and CAST(NULLIF(TRIM("Дата_завершения"), '') AS TIMESTAMP) >= CAST('{nach}' AS TIMESTAMP) 
                    and CAST(NULLIF(TRIM("Дата_завершения"), '') AS TIMESTAMP) < CAST('{konec}' AS TIMESTAMP)"""
        )
        rez_mk = CSQ.custom_request_c(self.bd_naryad, query, rez_dict=True)

        list_hz_mat = []

        for item in rez_mk:
            nom_mk = int(item['Пномер'])
            kol_vo_izd = int(item['Количество'])

            CMS.calc_and_fill_weight_by_xml_and_res(self, self.db_resxml, self.bd_naryad, self.bd_mat, nom_mk,
                                                    kol_vo_izd, DICT_FILTR,
                                                    DICT_MAT)
            # try:
            #    CMS.calc_and_fill_weight_by_xml(self,self.db_resxml,nom_mk,kol_vo_izd,self.bd_naryad)
        # except:
        #    print(f'Некорректные данные хмл {nom_mk}')

        # list_hz_mat = CMS.calc_and_fill_weight_by_res(self,self.db_resxml, nom_mk, DICT_FILTR, list_hz_mat, DICT_MAT)

        # F.save_file('unknown_mats.txt', list_hz_mat)
        return

    def add_time_tmp_empl(self, fio, norma, fact, month):
        if fio in self.Data.VID_RABOT_PO_EMPL:
            if self.Data.VID_RABOT_PO_EMPL[fio]['Этап'] == 'Сборка+сварка':
                fiod = fio + "|" + "&"
                if fio in self.DICT_EMPLOEE_FULL:
                    fiod = fio + "|" + self.DICT_EMPLOEE_FULL[fio]['Должность']
                if fiod not in self.dict_tmp_emp_min[month]:
                    self.dict_tmp_emp_min[month][fiod] = {'Норм': 0, 'Факт': 0}
                self.dict_tmp_emp_min[month][fiod]['Норм'] += norma
                self.dict_tmp_emp_min[month][fiod]['Факт'] += fact

    def add_time(self, item, minut_old):
        def add__(self, fio, minut_old):
            if fio and fio in self.Data.VID_RABOT_PO_EMPL:
                if self.Data.VID_RABOT_PO_EMPL[fio]['Этап'] == 'Сборка+сварка':
                    minut_old += F.valm(item['Твремя'])
            else:
                print(f"{fio} не найден в емплое")
            return minut_old

        if item['ФИО'] != '':
            minut_old = add__(self, item['ФИО'], minut_old)
        if item['ФИО2'] != '':
            minut_old = add__(self, item['ФИО2'], minut_old)
        return minut_old

    def add_time_f(self, item, minut_old):
        def add__(self, fio, minut_old, fact_time):
            if fio and fio in self.Data.VID_RABOT_PO_EMPL:
                if self.Data.VID_RABOT_PO_EMPL[fio]['Этап'] == 'Сборка+сварка':
                    minut_old += F.valm(fact_time)
            else:
                print(f"{fio} не найден в емплое")
            return minut_old

        if item['ФИО'] != '':
            minut_old = add__(self, item['ФИО'], minut_old, item['Фвремя'])
        if item['ФИО2'] != '':
            minut_old = add__(self, item['ФИО2'], minut_old, item['Фвремя2'])
        return minut_old

    # get_ves_from_res_and_xml() #ПЕРСЧЕТ норм По ресурсной включать раз месяц
    if F.strtodate(nach) < F.strtodate('01.01.2024', "%d.%m.%Y"):
        CQT.msgbox(f'Дата начала слишком ранняя')
        return

        # ====================Подсчет выработки =================
    query = CSQ.SqlQuery(
        sqlite=f"""SELECT mk.Вес, naryad.Твремя, naryad.ДСЕ_ID, naryad.Операции, naryad.Опер_время, naryad.Номер_мк, naryad.Внеплан, naryad.ФИО, naryad.ФИО2,  
            naryad.Фвремя, naryad.Фвремя2, naryad.Подтвержд_вып_дата, naryad.Виды_работ, naryad.Пномер FROM naryad INNER JOIN
             mk ON mk.Пномер = naryad.Номер_мк WHERE
        datetime(naryad.Подтвержд_вып_дата) > datetime("{nach}") and 
        datetime(naryad.Подтвержд_вып_дата) <= datetime("{konec}") AND naryad.Внеплан = 0 AND naryad.Подтвержд_вып = 1""",
        postgres=f"""SELECT mk."Вес", naryad."Твремя", naryad."ДСЕ_ID", naryad."Операции", naryad."Опер_время", naryad."Номер_мк", naryad."Внеплан", naryad."ФИО", naryad."ФИО2",  
            naryad."Фвремя", naryad."Фвремя2", naryad."Подтвержд_вып_дата", naryad."Виды_работ", naryad."Пномер" 
        FROM naryad 
        INNER JOIN mk ON mk.Пномер = naryad.Номер_мк WHERE
        NULLIF(naryad."Подтвержд_вып_дата", '')::timestamp > ('{nach}')::timestamp and 
        NULLIF(naryad."Подтвержд_вып_дата", '')::timestamp <= ('{konec}')::timestamp AND naryad."Внеплан" = 0 AND NULLIF(naryad."Подтвержд_вып", 0) = 1"""
    )
    query = CSQ.custom_request_c(self.bd_naryad, query, hat_c=True, rez_dict=True)

    rez = dict()
    self.dict_tmp_emp_min = dict()
    for item in query:
        month = F.datetostr(F.strtodate(item['Подтвержд_вып_дата']), "%Y-%m")

        if month not in rez:
            rez[month] = {'minut': 0, 'minut_fact': 0, 'days': dict(), 'ves': 0, 'ves_list': 0, 'ves_xml': 0,
                          'ves_kplan': 0}
        minut = 0
        minut_f = 0

        minut = add_time(self, item, minut)
        minut_f = add_time_f(self, item, minut_f)

        rez[month]['minut'] += minut
        rez[month]['minut_fact'] += minut_f

    for item in query:
        month = F.datetostr(F.strtodate(item['Подтвержд_вып_дата']), "%Y-%m")
        if month not in self.dict_tmp_emp_min:
            self.dict_tmp_emp_min[month] = dict()

        teor = F.valm(item['Твремя'])
        if item['ФИО'] != '':
            add_time_tmp_empl(self, item['ФИО'], teor, F.valm(item['Фвремя']), month)
        if item['ФИО2'] != '':
            add_time_tmp_empl(self, item['ФИО2'], teor, F.valm(item['Фвремя2']), month)

    # ===================подсчет постов   days ========================================
    custom_request_c = f"""SELECT jurnal.Дата, jurnal.ФИО FROM jurnal WHERE datetime(jurnal.Дата) > datetime("{nach}") 
            and datetime(jurnal.Дата) < datetime("{konec}")"""
    query = CSQ.SqlQuery(
        sqlite=f"""SELECT jurnal.Дата, jurnal.ФИО FROM jurnal WHERE datetime(jurnal.Дата) > datetime("{nach}") 
            and datetime(jurnal.Дата) < datetime("{konec}")""",
        postgres=f"""SELECT "jurnal"."Дата", "jurnal"."ФИО" FROM jurnal WHERE ("jurnal"."Дата")::timestamp > ('{nach}')::timestamp 
            and ("jurnal"."Дата")::timestamp < ('{konec}')::timestamp;"""
    )
    rez_jur = CSQ.custom_request_c(self.bd_naryad, query, hat_c=True, rez_dict=True)
    for item in rez_jur:
        data = F.datetostr(F.strtodate(item['Дата']), '%Y-%m-%d')
        month = F.datetostr(F.strtodate(item['Дата']), "%Y-%m")
        if month not in rez:
            rez[month] = {'minut': 0, 'minut_fact': 0, 'days': dict(), 'ves': 0, 'ves_list': 0, 'ves_xml': 0,
                          'ves_kplan': 0}
        if data not in rez[month]['days']:
            rez[month]['days'][data] = set()
        if item['ФИО'] in self.Data.VID_RABOT_PO_EMPL:
            if self.Data.VID_RABOT_PO_EMPL[item['ФИО']]['Этап'] == 'Сборка+сварка':
                rez[month]['days'][data].add(item['ФИО'])
        else:
            print(f"{item['ФИО']} не учтен в расчтете постов")
    # =====================================================================================
    # ===================подсчет табеля  ========================================
    plan_tab_time_req = F.deploy_dict_c(CSQ.custom_request_c(self.db_kplan,f"""SELECT month, SUM(normo_smen)  FROM plan_tabel_workforce 
     WHERE depatment = 'сборочный цех производства' and poki = {USRCNF.Config.place.poki} GROUP BY month ;""",rez_dict=True),'month')

    # ===================подсчет веса по МК,КД,РЕС   ========================================
    custom_request_c = f"""
        SELECT 
            "plan"."МК", 
            "пл_топ"."Уд_вес_ВО" as "Вес_ВО", 
            '' as "used" 
        FROM plan 
        INNER JOIN "пл_топ" ON "пл_топ"."НомПл" = plan."Пномер" WHERE "plan"."МК" != 0;"""
    rez_kplan_ves_kd = F.deploy_dict_c(CSQ.custom_request_c(self.db_kplan, custom_request_c, rez_dict=True), 'МК')

    query = CSQ.SqlQuery(
        sqlite=f"""
        SELECT mk."Пномер", mk."Номер_заказа", mk."Номер_проекта", mk."Вес", mk."Дата_завершения", mk."Ресурсная", mk."xml", mk."Количество", mk."Тип",
     zagot."Вес_по_рес" 
     FROM mk 
     INNER JOIN zagot ON zagot."Ном_МК" = mk."Пномер" 
     WHERE mk."Дата_завершения" != ''
            and datetime(mk.Дата_завершения) >= datetime("{nach}") and datetime(mk.Дата_завершения) < datetime("{konec}")""",
        postgres=f"""
        SELECT mk."Пномер", mk."Номер_заказа", mk."Номер_проекта", mk."Вес", mk."Дата_завершения", mk."Ресурсная", mk."xml", mk."Количество", mk."Тип",
     zagot."Вес_по_рес" 
     FROM mk 
     INNER JOIN zagot ON zagot."Ном_МК" = mk."Пномер" 
     WHERE mk."Дата_завершения" != ''
            and NULLIF(mk."Дата_завершения", '')::timestamp >= ('{nach}')::timestamp 
            and NULLIF(mk."Дата_завершения", '')::timestamp < ('{konec}')::timestamp
""")
    rez_mk = CSQ.custom_request_c(self.bd_naryad, query, rez_dict=True)

    viv = []
    minus = 0
    list_err = []
    for item in rez_mk:
        # print(f'МК {item["Пномер"]}')
        viv.append(
            [item["Пномер"], item["Номер_заказа"], item["Номер_проекта"], item["Вес"], item["Вес_по_рес"], item["xml"]])
        month = F.datetostr(F.strtodate(item['Дата_завершения']), "%Y-%m")
        if month not in rez:
            rez[month] = {'minut': 0, 'minut_fact': 0, 'days': dict(), 'ves': 0, 'ves_list': 0, 'ves_xml': 0,
                          'ves_kplan': 0}

        rez[month]['ves_list'] += item['Вес_по_рес'] * KOEF_RASKLADKI
        rez[month]['ves'] += item['Вес']
        # print(f"вес по МК  {item['Вес']}| сумм:{rez[month]['ves']}")
        if item['xml'] == '' and item['Тип'] == 1:
            print(f'МК {item["Пномер"]} не загружен вес xml в МК')
            #list_err.append([f'МК {item["Пномер"]} не загружен вес xml в МК'])
            rez[month]['ves_xml'] += F.valm(item['Вес_по_рес'])
        else:

            rez[month]['ves_xml'] += F.valm(item['xml'])
        print(
            f"Номер_заказа {item['Номер_заказа']}   Номер_заказа {item['Номер_заказа']}   Пномер {item['Пномер']}  Вес: {item['Вес']} xml: {F.valm(item['xml'])}")
        print(f"вес ХМЛ  {F.valm(item['xml'])}| сумм:{rez[month]['ves_xml']}")
        if item["Пномер"] in rez_kplan_ves_kd:
            if rez_kplan_ves_kd[item["Пномер"]]['used'] == '':
                rez_kplan_ves_kd[item["Пномер"]]['used'] = '+'
                rez[month]['ves_kplan'] += F.valm(rez_kplan_ves_kd[item['Пномер']]['Вес_ВО'])
                print(f"вес ВО  {F.valm(rez_kplan_ves_kd[item['Пномер']]['Вес_ВО'])}| сумм:{rez[month]['ves_kplan']}")
            else:
                minus += F.valm(rez_kplan_ves_kd[item['Пномер']]['Вес_ВО'])
        else:
            #rez[month]['ves_kplan'] += F.valm(item['xml'])
            print(f"не найдент весВО , принято хМЛ {F.valm(item['xml'])}| сумм:{rez[month]['ves_kplan']}")

        print(f"")
    # =====================================================================================
    print(f'minus {minus}')
    if len(list_err) > 0:
        CQT.msgbox(pprint.pformat(list_err))
        return
    F.save_file('viv_ves.txt', viv)

    rez_tbl = [['Месяц', 'Чел./смен', 'Выработка, н-недель', 'Доступно табель, н-недель', 'Уровень выполнения норм, %',
                'Присутствие, недель', 'Выработка, н-смен/чел.',
                'Вес Рес.ИЗД, т. без скелета', 'Вес Рес.только лист без скелета, т.', 'Вес хмл КО, т.', 'Вес по черт.']]
    list_month = sorted(rez.keys())
    for month in list_month:
        plan_tab_time = 0
        if plan_tab_time_req != None and len(plan_tab_time_req):
            month_wd= f'{month}-01'
            if month_wd in plan_tab_time_req:
                plan_tab_time = round(plan_tab_time_req[month_wd], 2)

        name_table = F.datetostr(F.strtodate(month, "%Y-%m"), 'mtdz_%Y_%m_01')
        rab_dn_count = 0
        q_days = CSQ.custom_request_c(self.bd_users, f"""SELECT * FROM "{name_table}" WHERE "Пномер" = 1""")
        for j in range(3, len(q_days[0])):
            if q_days[1][j] == 0:
                rab_dn_count += 1
        list_count_days = []
        for day in rez[month]['days']:
            list_count_days.append(len(rez[month]['days'][day]))

        emploee_cnt = plan_tab_time / rab_dn_count
        virabotka = rez[month]['minut'] / 450
        prisutstvie = rez[month]['minut_fact'] / 450 / 7
        proizv = virabotka / emploee_cnt
        virabotka = virabotka / 7
        rez_tbl.append([month, round(emploee_cnt, 1), round(virabotka,1),
                        round(plan_tab_time/7, 1), round(rez[month]['minut']/rez[month]['minut_fact']*100,1),
                        round(prisutstvie,1), round(proizv, 2),
                        round(rez[month]['ves'] / 1000, 2),
                        round(rez[month]['ves_list'] / 1000, 2),
                        round(rez[month]['ves_xml'] / 1000, 2),
                        round(rez[month]['ves_kplan'] / 1000, 2),
                        ])

    load_browser(self)
    create_gant(self, rez_tbl)
    rez_tbl.append(['' for _ in rez_tbl[0]])
    rez_tbl.append(['' for _ in rez_tbl[0]])
    return rez_tbl


def jurnal_zamech_dinamic(self, nach, konec, generate_chart=True):
    data = jurnal_zamech(self, nach, konec, False)
    data = F.list_of_lists_to_list_of_dicts(data[:-2])
    dict_month = dict()
    dict_podr = dict()
    for item in data:
        kod_vp = item['Рц_вп']
        if kod_vp in self.DICT_RC:
            kod_vp = self.DICT_RC[kod_vp]['empl_Подразделение']
        if kod_vp not in dict_podr:
            dict_podr[kod_vp] = 0
            dict_podr[kod_vp + "(принятые)"] = 0
    for item in data:
        if F.is_date(item['Дата_создания']):
            kod_vp = item['Рц_вп']
            if kod_vp in self.DICT_RC:
                kod_vp = self.DICT_RC[kod_vp]['empl_Подразделение']
            month = F.datetostr(F.strtodate(item['Дата_создания']), "%Y-%m")
            if month not in dict_month:
                dict_month[month] = copy.deepcopy(dict_podr)
            dict_month[month][kod_vp] += 1
            if not item['Код_вп'] == 'возражаю(см_пояснение)':
                dict_month[month][kod_vp + "(принятые)"] += 1

    list_dicts = []
    for month in dict_month.keys():
        tmp = {'month': month}
        for k, v in dict_month[month].items():
            tmp[k] = v
        list_dicts.append(tmp)
    
    if generate_chart:
        try:
            load_browser(self)
            create_gant(self, list_dicts)
        except:
            print(f'err create_gant')
            pass
    return F.list_of_dicts_to_list_of_lists(list_dicts)


def jurnal_zamech(self, nach, konec, generate_chart=True):
    custom_request_c = f"""SELECT "zamech"."Пномер",
"zamech"."Дата_создания",
"mk"."Номенклатура",
"mk"."Номер_заказа",
"mk"."Номер_проекта",
"mk"."Вид",
"zamech"."Инициатор",
"zamech"."Виновное_подразделение",
"zamech"."Виновное_подразделение" as Рц_вп,
"zamech"."Фсмещение_дней",
"zamech"."Фпотери_времени_час",
"zamech"."Фпотери_материала_марка",
"zamech"."Фпотери_материала_вес",
"zamech"."Содержание",
"kod_zamech"."Имя" as Код_замечания,
"zamech"."Примечание",
"zamech"."Пояснение_вп",
"kod_zamech_vp"."Имя" as Код_вп,
"zamech"."Ответственный",
"zamech"."ФИО_виновный"
FROM "zamech" 
INNER JOIN mk ON "mk"."Пномер" = "zamech"."МК"
INNER JOIN kod_zamech ON "kod_zamech"."Пномер" = "zamech"."Код"
INNER JOIN kod_zamech_vp ON "kod_zamech_vp"."Пномер" = "zamech"."Код_вп"
    WHERE 
                           datetime(zamech."Дата_создания") > datetime("{nach}") 
                           and datetime(zamech."Дата_создания") < datetime("{konec}")"""
    query = CSQ.SqlQuery(
        sqlite=f"""SELECT "zamech"."Пномер",
"zamech"."Дата_создания",
"mk"."Номенклатура",
"mk"."Номер_заказа",
"mk"."Номер_проекта",
"mk"."Вид",
"zamech"."Инициатор",
"zamech"."Виновное_подразделение",
"zamech"."Виновное_подразделение" as Рц_вп,
"zamech"."Фсмещение_дней",
"zamech"."Фпотери_времени_час",
"zamech"."Фпотери_материала_марка",
"zamech"."Фпотери_материала_вес",
"zamech"."Содержание",
"kod_zamech"."Имя" as Код_замечания,
"zamech"."Примечание",
"zamech"."Пояснение_вп",
"kod_zamech_vp"."Имя" as Код_вп,
"zamech"."Ответственный",
"zamech"."ФИО_виновный"
FROM "zamech" 
INNER JOIN mk ON "mk"."Пномер" = "zamech"."МК"
INNER JOIN kod_zamech ON "kod_zamech"."Пномер" = "zamech"."Код"
INNER JOIN kod_zamech_vp ON "kod_zamech_vp"."Пномер" = "zamech"."Код_вп"
    WHERE 
                           datetime(zamech."Дата_создания") > datetime("{nach}") 
                           and datetime(zamech."Дата_создания") < datetime("{konec}")""",
        postgres=f"""SELECT "zamech"."Пномер",
"zamech"."Дата_создания",
"mk"."Номенклатура",
"mk"."Номер_заказа",
"mk"."Номер_проекта",
"mk"."Вид",
"zamech"."Инициатор",
"zamech"."Виновное_подразделение",
"zamech"."Виновное_подразделение" as Рц_вп,
"zamech"."Фсмещение_дней",
"zamech"."Фпотери_времени_час",
"zamech"."Фпотери_материала_марка",
"zamech"."Фпотери_материала_вес",
"zamech"."Содержание",
"kod_zamech"."Имя" as Код_замечания,
"zamech"."Примечание",
"zamech"."Пояснение_вп",
"kod_zamech_vp"."Имя" as Код_вп,
"zamech"."Ответственный",
"zamech"."ФИО_виновный"
FROM "zamech" 
INNER JOIN mk ON "mk"."Пномер" = "zamech"."МК"
INNER JOIN kod_zamech ON "kod_zamech"."Пномер" = "zamech"."Код"
INNER JOIN kod_zamech_vp ON "kod_zamech_vp"."Пномер" = "zamech"."Код_вп"
    WHERE (zamech."Дата_создания")::timestamp > ('{nach}')::timestamp 
                           and (zamech."Дата_создания")::timestamp < ('{konec}')::timestamp"""
    )
    rez = CSQ.custom_request_c(self.bd_naryad, custom_request_c, hat_c=True)
    nk_podr = F.num_col_by_name_in_hat_c(rez, 'Виновное_подразделение')
    for i in range(len(rez)):
        if rez[i][nk_podr] in self.DICT_RC:
            rez[i][nk_podr] = self.DICT_RC[rez[i][nk_podr]]['Сокр_наим_СТО']
        else:
            print(f'podr не найден в бд')
    rez.append(['' for _ in rez[0]])
    rez.append(['' for _ in rez[0]])
    if generate_chart:
        try:
            load_browser(self)
            create_gant(self, rez)
        except:
            print(f'err create_gant')
            pass
    return rez

def load_browser(self):
    try:
        self.parent_for_grafic.removeWidget(self.browser)
        self.browser.deleteLater()
    except Exception:
        pass

    self.browser = QtWebEngineWidgets.QWebEngineView(self)

    layout = self.parent_for_grafic
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(0)

    layout.addWidget(self.browser)

@CQT.onerror
def report_kro(self:mywindow, start:str, end:str)->list[dict]:

    window_kro = MKRO.Krowindow(self,filter_mk=None)
    window_kro.showMaximized()
    
@CQT.onerror
def report_add_new_kro(self:mywindow, start:str, end:str)->list[dict]:

    window_kro = MKRO.Krowindow(self,MKRO.Regimes.insert)
    window_kro.showMaximized()

    return 
   

    




@CQT.onerror
def report_matrix_competence_by_depatment(self:mywindow, start:str, end:str)->list[dict]:
    tbl_data = MTXCMP.gen_report_data_by_department(start,end)

    def fnc_gen_grafic_departments(parent_self, data: list[dict]):


        from collections import defaultdict


        if not data:
            return

        # ----------------------------------
        # 1. Группировка по подразделению
        # ----------------------------------
        data_by_dep = defaultdict(list)
        for row in data:
            data_by_dep[row['id_depatment_mes']].append(row)

        fig = go.Figure()
        target_value = data[0]['Целевой балл']

        # ----------------------------------
        # 2. Строим линию для каждого подразделения
        # ----------------------------------
        for dep_id, dep_rows in data_by_dep.items():

            dep_name = dep_rows[0]['Подразделение']

            by_date_changes = defaultdict(list)
            value_by_date = {}

            for row in dep_rows:
                day = F.strtodate(row['Дата'], '%Y-%m-%d')

                by_date_changes[day].append(
                    f"<b>{row['ФИО']}</b><br>"
                    f"Было: {row['Было']} → Стало: {row['Стало']}<br>"
                    f"{row['Компетенция']}"
                )

                value_by_date[day] = max(
                    value_by_date.get(day, 0),
                    row['Балл по цеху']
                )

            dates_sorted = sorted(by_date_changes.keys())
            y_values = [value_by_date[d] for d in dates_sorted]

            # Ограничение размера тултипа
            hover_text = []
            for d in dates_sorted:
                changes = by_date_changes[d]

                max_rows = 10
                if len(changes) > max_rows:
                    visible = changes[:max_rows]
                    hidden_count = len(changes) - max_rows
                    visible.append(f"<br><i>... ещё {hidden_count} записей</i>")
                    hover_text.append("<br><br>".join(visible))
                else:
                    hover_text.append("<br><br>".join(changes))

            clr = 'rgba(55,55,55,0.57)'
            if data_by_dep[dep_id]:
                clr = f"rgba({data_by_dep[dep_id][0]['_color_dep']},1)"
            fig.add_trace(
                go.Scatter(
                    x=dates_sorted,
                    y=y_values,
                    mode='lines+markers',
                    name=dep_name,
                    customdata=hover_text,
                    line=dict(
                        color=clr,
                        width=2
                    ),
                    hovertemplate=
                    'Дата: %{x|%d.%m.%Y}<br><br>'
                    '%{customdata}'
                    '<extra></extra>'
                )
            )

        # ----------------------------------
        # 3. Линия целевого балла
        # ----------------------------------
        all_dates = sorted(
            set(
                F.strtodate(r['Дата'], '%Y-%m-%d')
                for r in data
            )
        )

        fig.add_trace(
            go.Scatter(
                x=all_dates,
                y=[target_value] * len(all_dates),
                mode='lines',
                name='Целевой балл',
                line=dict(color='red', width=2, dash='dash')
            )
        )

        # ----------------------------------
        # 4. Настройка отображения
        # ----------------------------------
        fig.update_layout(
            template='plotly_white',
            xaxis=dict(
                title='Дата',
                type='date',
                tickformat='%d.%m.%Y'
            ),
            yaxis=dict(
                title='Балл'
            ),
            hoverlabel=dict(
                align='left',
                font=dict(size=11,color='rgba(22,22,22,0.97)'),
                bgcolor='rgba(255,255,255,0.57)',
                bordercolor='rgba(120,120,120,0.5)'
            ),
            legend=dict(
                orientation='v',
                x=1.02,
                y=1,
                xanchor='left'
            ),
            margin=dict(l=60, r=180, t=40, b=40)
        )

        # ----------------------------------
        # 5. Вывод
        # ----------------------------------
        load_browser(parent_self)
        try:
            CQT.output_gant(
                parent_self,
                fig,
                parent_self.browser,
                'График_подразделений'
            )
        except PermissionError:
            import tempfile
            CQT.output_gant(
                parent_self,
                fig,
                parent_self.browser,
                'График_подразделений',
                dir=tempfile.gettempdir()
            )

        tab = parent_self.ui.tabw_otchet
        tab.setCurrentIndex(
            CQT.number_table_by_name_c(tab, 'График')
        )

    fnc_gen_grafic_departments(self, tbl_data)
    return tbl_data

@CQT.onerror
def  report_matrix_competence(self:mywindow, day:str):

    def fnc_gen_grafic_user_btn(self, parent_self: mywindow, row, column, user: MTXCMP.User):
        fnc_gen_grafic_user(parent_self,user)
    
    def fnc_gen_grafic_user(parent_self:mywindow, user:MTXCMP.User):

        users_map = CSQ.custom_request_c(CFG_prj.db_users,
                            f"""SELECT competence_vals.value, 
                            competence_vals.created_at, competence_vals.id_comp
                  FROM competence_vals
                       
                 WHERE 
                       competence_vals.id_user = '{user.ID_ФизЛица}'
                 ORDER BY competence_vals.created_at;
                """,rez_dict=True)


        def color_by_user(user_id: str) -> str:
            base = abs(hash(user_id)) % 360
            return f'hsl({base}, 65%, 45%)'

        

        def color_by_value(value: int) -> str:
            r, g, b = CMS.Color_tbl(value*25,dark_mode=True).rgb
            return f'rgb({r},{g},{b})'
        
        
        load_browser(parent_self)

        total_by_date = {}
        comp_count = len(user.base_competencies.COMPETENCE_SHABL)
        list_all_dates = sorted(list(set([r['created_at'] for r in users_map])))

        fig = go.Figure()
        for comp_data in user.base_competencies.COMPETENCE_SHABL:
            comp_id = comp_data['params_s_num']
            comp_name = comp_data['params_name_competence']
            user_points = [r for r in users_map if r['id_comp'] == comp_id]

            

            for r in user_points:
                day = r['created_at']
                if day not in total_by_date:
                    total_by_date[day] = 0
                total_by_date[day] += r['value']

            if not user_points:
                continue

            user_points.sort(key=lambda x: x['created_at'])

            x_dates = [r['created_at'] for r in user_points]
            y_fio = [comp_name] * len(user_points)
            values = [r['value'] for r in user_points]

            # ======расчет цветов линий======
            koef_color_line = 50
            if len(values) > 1:
                if values[-2] > values[-1]:
                    koef_color_line = 0
                if values[-2] < values[-1]:
                    koef_color_line = 100

            for all_date in list_all_dates:
                if all_date>x_dates[-1]:
                    x_dates.append(all_date)
                    y_fio.append(comp_name)
                    values.append(values[-1])

            weak_marks = set()
            for i, val in enumerate(values):
                if i>0 and values[i] == values[i-1]:
                    weak_marks.add(i)
                
            


            r, g, b = CMS.Color_tbl(koef_color_line, dark_mode=True).rgb
            color_line = f'rgb({r},{g},{b})'
            #==========================================
            line_width = 3
            fig.add_trace(
                go.Scatter(
                    x=x_dates,
                    y=y_fio,
                    mode='lines+markers',
                    name=comp_name,
                    line=dict(
                        color=color_line,
                        width=line_width
                    ),
                    marker=dict(
                        size=[6 + v * line_width if i not in weak_marks else line_width for i, v in enumerate(values)],
                        color=[color_by_value(v) for v in values] ,
                        line=dict(width=0.5, color='rgba(0,0,0,0.4)')
                    ),
                    hovertemplate=

                    'Дата: %{x|%d.%m.%Y}<br>' +
                    'Оценка: %{customdata}',
                    customdata=values
                )
            )

        if total_by_date:
            dates_sorted = sorted(total_by_date.keys())
            avg_values = [
                round(total_by_date[d] / comp_count, 2)
                for d in dates_sorted
            ]

            fig.add_trace(
                go.Scatter(
                    x=dates_sorted,
                    y=['Итоговый балл'] * len(dates_sorted),
                    mode='lines+markers',
                    name='Итоговый балл',
                    line=dict(
                        color='rgb(120,80,80)',
                        width=3
                    ),
                    marker=dict(
                        size=[6 + v * 3 for v in avg_values],
                        color=[color_by_value(int(round(v))) for v in avg_values],
                        line=dict(width=1, color='rgba(0,0,0,0.6)')
                    ),
                    hovertemplate=

                    'Дата: %{x|%d.%m.%Y}<br>'
                    'Средний балл: %{customdata}',
                    customdata=avg_values
                )
            )

        fig.update_layout(
             autosize=True,
            title=dict(
                text=
                f'Компетенции для {user.ФИО} ({user.Должность})<br>'
                '<span style="font-size:9px;color:rgb(80,80,80);line-height:50%;display:block;text-align:left">'
                '<b>Критерии оценки:</b><br>'
'1 — начальный уровень, теория | 2 — работает самостоятельно под наблюдением | 3 — выполняет самостоятельно, нужное качество и количество | 4 — эксперт, способен обучать',
                x=0.5,  # центр по графику
                xanchor='center'
            ),

            template='plotly_white',
            xaxis=dict(
                title='Дата',
                type='date',
                tickformat='%d.%m.%Y',
                showgrid=True
            ),
            yaxis=dict(
                domain=[0.02, 0.98]
            ),
            legend=dict(
                orientation='v',
                x=1.0,
                y=0.8,
                xanchor='left',
                yanchor='top'
            ),

            margin=dict(l=100,
                        r=160,
                        t=40,
                        b=40)
        )
        try:
            lbl_report = CQT.CustLabel(parent_self.ui.lbl_sort_c_report)
            clear_text = lbl_report.get_user_data('clear_text', 'clear_text')
            CQT.output_gant(parent_self, fig, parent_self.browser, clear_text + '_' + parent_self.ui.cmb_podrazdelenie.currentText())
        except PermissionError: #05.02.2026
            import tempfile
            CQT.output_gant(parent_self, fig, parent_self.browser,
                            clear_text + '_' + parent_self.ui.cmb_podrazdelenie.currentText(),
                            dir=tempfile.gettempdir()
                            )

        tab = parent_self.ui.tabw_otchet
        tab.setCurrentIndex(CQT.number_table_by_name_c(tab,'График'))
        return

    def fnc_gen_grafic_comp(self:mywindow, comp:MTXCMP.Competence):
        CQT.msgbox(f'В разработке')
        return
        parent_self =  self
        users_map = CSQ.custom_request_c(CFG_prj.db_users,
                            f"""SELECT competence_vals.value, 
                            competence_vals.created_at, competence_vals.id_comp
                  FROM competence_vals
                       
                 WHERE 
                       competence_vals.id_user == "{user.ID_ФизЛица}"
                 ORDER BY competence_vals.created_at;
                """,rez_dict=True)


        def color_by_user(user_id: str) -> str:
            base = abs(hash(user_id)) % 360
            return f'hsl({base}, 65%, 45%)'

        

        def color_by_value(value: int) -> str:
            r, g, b = CMS.Color_tbl(value*25,dark_mode=True).rgb
            return f'rgb({r},{g},{b})'
        
        
        load_browser(parent_self)

        total_by_date = {}
        comp_count = len(user.base_competencies.COMPETENCE_SHABL)
        
        fig = go.Figure()
        for comp_data in user.base_competencies.COMPETENCE_SHABL:
            comp_id = comp_data['params_s_num']
            comp_name = comp_data['params_name_competence']
            user_points = [r for r in users_map if r['id_comp'] == comp_id]

            

            for r in user_points:
                day = r['created_at']
                if day not in total_by_date:
                    total_by_date[day] = 0
                total_by_date[day] += r['value']

            if not user_points:
                continue

            user_points.sort(key=lambda x: x['created_at'])

            x_dates = [r['created_at'] for r in user_points]
            y_fio = [comp_name] * len(user_points)
            values = [r['value'] for r in user_points]
            weak_marks = set()
            for i, val in enumerate(values):
                if i>0 and values[i] == values[i-1]:
                    weak_marks.add(i)
                
            
            #======расчет цветов линий======
            koef_color_line = 50
            if len(values) > 1:
                if values[-2] > values[-1]:
                    koef_color_line = 0
                if values[-2] < values[-1]:
                    koef_color_line = 100

            r, g, b = CMS.Color_tbl(koef_color_line, dark_mode=True).rgb
            color_line = f'rgb({r},{g},{b})'
            #==========================================
            line_width = 3
            fig.add_trace(
                go.Scatter(
                    x=x_dates,
                    y=y_fio,
                    mode='lines+markers',
                    name=comp_name,
                    line=dict(
                        color=color_line,
                        width=line_width
                    ),
                    marker=dict(
                        size=[6 + v * line_width if i not in weak_marks else line_width for i, v in enumerate(values)],
                        color=[color_by_value(v) for v in values] ,
                        line=dict(width=0.5, color='rgba(0,0,0,0.4)')
                    ),
                    hovertemplate=

                    'Дата: %{x|%d.%m.%Y}<br>' +
                    'Оценка: %{customdata}',
                    customdata=values
                )
            )

        if total_by_date:
            dates_sorted = sorted(total_by_date.keys())
            avg_values = [
                round(total_by_date[d] / comp_count, 2)
                for d in dates_sorted
            ]

            fig.add_trace(
                go.Scatter(
                    x=dates_sorted,
                    y=['Итоговый балл'] * len(dates_sorted),
                    mode='lines+markers',
                    name='Итоговый балл',
                    line=dict(
                        color='rgb(120,80,80)',
                        width=3
                    ),
                    marker=dict(
                        size=[6 + v * 3 for v in avg_values],
                        color=[color_by_value(int(round(v))) for v in avg_values],
                        line=dict(width=1, color='rgba(0,0,0,0.6)')
                    ),
                    hovertemplate=

                    'Дата: %{x|%d.%m.%Y}<br>'
                    'Средний балл: %{customdata}',
                    customdata=avg_values
                )
            )

        fig.update_layout(
             autosize=True,
            title=dict(
                text=
                f'Компетенции для {user.ФИО} ({user.Должность})<br>'
                '<span style="font-size:9px;color:rgb(80,80,80);line-height:50%;display:block;text-align:left">'
                '<b>Критерии оценки:</b><br>'
'1 — начальный уровень, теория | 2 — работает самостоятельно под наблюдением | 3 — выполняет самостоятельно, нужное качество и количество | 4 — эксперт, способен обучать',
                x=0.5,  # центр по графику
                xanchor='center'
            ),

            template='plotly_white',
            xaxis=dict(
                title='Дата',
                type='date',
                tickformat='%d.%m.%Y',
                showgrid=True
            ),
            yaxis=dict(
                domain=[0.02, 0.98]
            ),
            legend=dict(
                orientation='v',
                x=1.0,
                y=0.8,
                xanchor='left',
                yanchor='top'
            ),

            margin=dict(l=100,
                        r=160,
                        t=40,
                        b=40)
        )
        lbl_report = CQT.CustLabel(parent_self.ui.lbl_sort_c_report)
        clear_text = lbl_report.get_user_data('clear_text', 'clear_text')
        CQT.output_gant(parent_self, fig, parent_self.browser, clear_text + '_' + parent_self.ui.cmb_podrazdelenie.currentText())
        tab = parent_self.ui.tabw_otchet
        tab.setCurrentIndex(CQT.number_table_by_name_c(tab,'График'))
        return

    @CQT.onerror
    def fncContextMenu(self: mywindow, tbl: QtWidgets.QTableWidget, row: int, col: int,
                       menu_builder: CQT.ContextMenuBuilder):
        EXCLUDE_COLUMNS_NAME = {
        'ФИО',
        'Должность',
        'Ответственный',
        'Итоговыйбалл',
        }
        def fnc_set_state(self: mywindow, s_num_state: int, list_s_num: tuple[int]):
            r, g, b = self.Data_plan.DICT_STATUS_POZ[s_num_state]['color'].split(';')
            state_name = self.Data_plan.DICT_STATUS_POZ[s_num_state]['Имя']
            CSQ.custom_request_c(USRCNF.Config.project.db_kplan,
                                 f"""UPDATE "plan" SET "Статус" = {s_num_state}
                                     WHERE "Пномер" in ({CSQ.prepare_list_to_tuple(list_s_num)})""")
            with CQT.table_updating(tbl):
                for row_tbl in range(tbl.rowCount()):
                    if int(tbl.item(row_tbl, nf['plan.Пномер']).text()) in list_s_num:
                        tbl.item(row_tbl, nf['plan.Статус']).setText(state_name)
                        CQT.set_color_wtab_c(tbl, row_tbl, nf['plan.Статус'], r, g, b)

        emoji: CEMOJ.EmojiItem = CEMOJ.EmojiMain.ДокументыДанные.analysis
        menu_builder.add_submenu(f"{emoji.symbol} График")
        
        nf = CQT.nums_col_by_name_dict(tbl)
        row_data = CQT.get_dict_line_form_tbl(tbl)
        col_name = tbl.horizontalHeaderItem(col).data(CQT.Qt.UserRole)

        emoji: CEMOJ.EmojiItem = CEMOJ.EmojiMain.ПерсоналРоли.operator
        user = comps.get_usr(tbl.item(row, nf['ID_ФизЛица']).text())
        fnc = partial(fnc_gen_grafic_user, self, user)
        menu_builder.add_menu(f'{emoji.symbol} По персоналу',
                              fnc)
        
        if col_name not in EXCLUDE_COLUMNS_NAME and F.is_numeric(col_name):
            comp_num = int(col_name)
            if comp_num  in comps.DICT_COMPETENCE_SHABL:
                comp = comps.DICT_COMPETENCE_SHABL[comp_num]
                emoji: CEMOJ.EmojiItem = CEMOJ.EmojiMain.ПерсоналРоли.training 
                fnc = partial(fnc_gen_grafic_comp, self, comp)
                menu_builder.add_menu(f'{emoji.symbol} По компетенции',
                                      fnc)


    cmb = self.ui.cmb_addit_sort_c_report
    depatment = cmb.currentData(CQT.Qt.UserRole)
    if depatment == '':
        CQT.msgbox(f'Не выбран цех')
        return

    tbl = MTXCMP.Tbl_comp(self.ui.tbl_report_c)
    comps = MTXCMP.Competencies(depatment, tbl,self.ui.tbl_report_c_filtr)
    from dataClass import data_app as DTCLS
    DTCLS.obj_Competencies = comps
    comps.refill()
    nf = CQT.nums_col_by_name_dict(tbl.tbl)

    CQT.add_context_menu(tbl.tbl, self, fncContextMenu)

    for i in range(tbl.tbl.rowCount()):
        val = tbl.tbl.item(i,nf['ФИО']).text()
        user = comps.get_usr(tbl.tbl.item(i,nf['ID_ФизЛица']).text())
        widg = CQT.add_interactive_label(tbl.tbl, i, nf['ФИО'], val,
                                         parent_self=self,grab_style_from_cell=True)

        widg.add_button('', 'График',
                        fnc_gen_grafic_user_btn,
                        cell_val=user, img_path=F.sep().join([F.path_to_execut_file_c(),
                                                              'icons', 'trending-up']))




@CQT.onerror
def report_by_open_naryads(self:mywindow, nach_data, kon_data):
    lbl_report = CQT.CustLabel(self.ui.lbl_sort_c_report)
    clear_text = lbl_report.get_user_data('clear_text', 'clear_text')
    dict_de = F.grouping_list_dicts(
            CSQ.custom_request_c(self.bd_users, f"""SELECT rab_c."Код", rab_c."ref_Подразделения"   FROM rab_c
    
    WHERE rab_c.poki = {CFG_o.place.poki}
""", rez_dict=True),
                                                                            'ref_Подразделения')

    dict_dolgn_by_name = F.grouping_list_dicts(
            CSQ.custom_request_c(self.bd_users, f"""SELECT "Должности"."Наименование", "Должности"."Подразделение_Key",
            "Подразделения"."Наименование" as "Подразделениe"  FROM "Должности" 
    INNER JOIN "Подразделения" ON "Подразделения"."Подразделение_Key" = "Должности"."Подразделение_Key" 
    WHERE "Должности"."Организация_Key" = '{CFG_o.place.Организация_Key}'
""", rez_dict=True),
                                                                            'Наименование')

    dict_rc = F.deploy_dict_c(
        CSQ.custom_request_c(self.bd_users, f"""SELECT rab_c."Код", rab_c."empl_Подразделение" as "Имя", rab_c."Цвет", etaps.name    FROM rab_c

        INNER JOIN etaps ON etaps.s_num = rab_c.etaps_num AND rab_c.poki = {CFG_o.place.poki}
    """, rez_dict=True,attach_dbs=self.bd_naryad),
        'Код')
    cuted_dict_rc = {k[:-1]:v for k,v in dict_rc.items()}
    dt_nach = F.strtodate(nach_data)
    dt_kon = F.strtodate(kon_data)
    text = CSQ.SqlQuery(
        sqlite=f"""
SELECT 
         знпр.№проекта,
         знпр.№ERP,
       naryad.Пномер,
       naryad.Номер_мк,
       '' as podrazdel,
       '' as _podrazdel_clr,
       '' as etap_name,
       '' as list_rc,
       mk.Статус,
       
       naryad.Дата,
       
       naryad.Распред_ФИО,
       naryad.Распред_дата,
       naryad.Примечание,
       naryad.Твремя,
       naryad.Норма_времени,
       
       naryad.ФИО,
       naryad.Фвремя,
       '' as Дельта,
       naryad.ФИО2,
       naryad.Фвремя2,
       '' as Дельта2,
       
       naryad.Подтвержд_вып_дата,
       naryad.Подтвержд_вып_фио,
       naryad.Профессии as _Профессии,
       naryad.ДСЕ_ID as _ДСЕ_ID,
       naryad.Операции as _Операции,
       naryad.РЦ_наряд as _РЦ_наряд
       
  FROM naryad
   INNER JOIN mk ON mk.Пномер == naryad.Номер_мк 
    INNER JOIN пл_оуп ON пл_оуп.НомПл = mk.НомКплан 
    INNER JOIN знпр ON знпр.s_num = пл_оуп.Пномер_ЗП 
    INNER JOIN plan ON plan.Пномер = mk.НомКплан 
   where 
  Date(naryad.Дата) BETWEEN "{F.datetostr(dt_nach,"%Y-%m-%d")}" AND "{F.datetostr(dt_kon,"%Y-%m-%d")}"
  AND plan.poki =  {CFG_o.place.poki}
  ;
    
    """,
        postgres=f"""
SELECT 
         знпр."№проекта",
         знпр."№ERP",
       naryad."Пномер",
       naryad."Номер_мк",
       '' as "podrazdel",
       '' as "_podrazdel_clr",
       '' as "etap_name",
       '' as "list_rc",
       mk."Статус",
       
       naryad."Дата",
       
       naryad."Распред_ФИО",
       naryad."Распред_дата",
       naryad."Примечание",
       naryad."Твремя",
       naryad."Норма_времени",
       
       naryad."ФИО",
       naryad."Фвремя",
       '' as "Дельта",
       naryad."ФИО2",
       naryad."Фвремя2",
       '' as "Дельта2",
       
       naryad."Подтвержд_вып_дата",
       naryad."Подтвержд_вып_фио",
       naryad."Профессии" as "_Профессии",
       naryad."ДСЕ_ID" as "_ДСЕ_ID",
       naryad."Операции" as "_Операции",
       naryad."РЦ_наряд" as "_РЦ_наряд"
       
  FROM "naryad"
   INNER JOIN "mk" ON mk."Пномер" = naryad."Номер_мк" 
    INNER JOIN "пл_оуп" ON пл_оуп."НомПл" = mk."НомКплан" 
    INNER JOIN "знпр" ON знпр."s_num" = пл_оуп."Пномер_ЗП" 
    INNER JOIN "plan" ON plan."Пномер" = mk."НомКплан" 
   where 
  Date(naryad."Дата") BETWEEN '{F.datetostr(dt_nach,"%Y-%m-%d")}' AND '{F.datetostr(dt_kon,"%Y-%m-%d")}'
  AND plan.poki =  {CFG_o.place.poki}
  ;
    """
    )
    rez = CSQ.custom_request_c(self.bd_naryad, text, rez_dict=True, attach_dbs=(self.db_kplan))

    if rez is None:
        CQT.msgbox(f'Ошибка запроса {clear_text}')
        return None, None
    def calc_delta(nr:float,fact:float):
        delta = ''
        if fact:
            delta = nr - fact
            return round(delta,2)
        return delta

    list_mk = CMS.Marshrut_cards_list(set([_['Номер_мк'] for _ in rez]))
    dict_mk = {mk.Пномер:mk for mk in list_mk.marshrut_cards}


    for it in rez:

        it['Дельта'] = calc_delta(it['Твремя'],it['Фвремя'])
        it['Дельта2'] = calc_delta(it['Твремя'],it['Фвремя2'])

        list_prof = it['_Профессии'].split('|')
        list_dse = it['_ДСЕ_ID'].split('|')
        list_opers = it['_Операции'].split('|')
        list_rc = []
        if it['Номер_мк'] in dict_mk:
            mk_o = dict_mk[it['Номер_мк']]
            res_o = mk_o.res_o
            for idx in range(len(list_dse)):
                dse_id = int(list_dse[idx])
                oper = list_opers[idx]
                oper_num,oper_name = oper.split('$')
                dse_o = res_o.get_dse(dse_id)
                oper_o = dse_o.get_oper(oper_num)

                list_rc.append(oper_o.Опер_РЦ_код)
            pass




        #=======ЧЕРЕЗ ПОДРАЗДЕЛЕНИЯ=====
        #
        #list_refs_podrs = []
        #for prof in list_prof:
        #    if prof in dict_dolgn_by_name:
        #        list_refs_podrs.extend(dict_dolgn_by_name[prof])
        #
        #for data_podr in list_refs_podrs:
        #    if data_podr['Подразделение_Key'] in dict_de:
        #        for data_rc in dict_de[data_podr['Подразделение_Key']]:
        #            list_rc.append(data_rc['Код'])
        # =============================

        list_rc = sorted(list(set(list_rc)))
        it['list_rc'] = '; '.join(list_rc)
        full_rc = it['_РЦ_наряд']
        if full_rc in cuted_dict_rc:
            it['podrazdel'] = cuted_dict_rc[full_rc]['Имя']
            it['_podrazdel_clr'] = cuted_dict_rc[full_rc]['Цвет']
            it['etap_name'] = cuted_dict_rc[full_rc]['name']

    self.DICT_ALIASES_FIELDS_REPORT = {
        '№проекта':'Номер проекта',
        '№ERP':'Номер заказа',
        'Пномер':'№ наряда',
        'Номер_мк':'Номер_МК',
        'podrazdel':'Подразделение',
        'etap_name':'etaps_num',
        'list_rc':'РЦ в наряде (списком)',
        'Статус':'Статус',
        'Дата':'Дата создания',
        'Распред_ФИО':'Распред_ФИО',
        'Распред_дата':'Распред_дата',
        'Примечание':'Примечание',
        'Твремя':'Твремя',
        'Норма_времени':'Норма_времени',
        'ФИО':'ФИО',
        'Фвремя':'Фвремя',
        'Дельта':'Дельта',
        'ФИО2':'ФИО2',
        'Фвремя2':'Фвремя2',
        'Дельта2':'Дельта2',
        'Подтвержд_вып_дата':'Подтвержд_вып_дата',
        'Подтвержд_вып_фио':'Подтвержд_вып_ФИО',

    }

    def fnc_oform(tbl:CQT.QtWidgets.QMainWindow):
        t = CQT.TableContext(tbl)
        t.tbl.setStyleSheet(CQT.MES_EDIT_CSS)
        for row in t.rows():
            clr_str = row.value('_podrazdel_clr')
            if clr_str:
                clr_o = CMS.Color(clr_str)
                clr_o.align_colors(level_percent= -5,saturation_percent=-45)
                row.set_color_background(*clr_o.rgb,col_name='podrazdel')
        t.hide_startsunderscore()
        pass

    return rez , fnc_oform


@CQT.onerror
def not_upload_erp_nar(self:mywindow, nach_data, kon_data):
    mark_sudden_tasks = USRCNF.Config.place.КодыНарядов.Плановая #24.12.2025
    custom_request_c = CSQ.SqlQuery(
        sqlite=f"""
        SELECT 
            strftime('%d.%m.%Y',jurnal.Дата) as Дата, 
            CASE WHEN знпр.№ERP IS NOT NULL 
                THEN знпр.№ERP 
                ELSE mk.Номер_заказа 
            END AS ПУ, 
            CASE WHEN знпр.№проекта IS NOT NULL 
                THEN знпр.№проекта 
                ELSE mk.Номер_проекта 
            END AS "Номер проекта", 
            jurnal.ФИО,
            "" as Должность, 
            "" as Подразделение,  
            naryad.Пномер as 'Номер наряда',
            naryad.Подтвержд_вып_дата as Подтвержден,
            jurnal.Подытог_нормы as "Труды в ЕРП",
            jurnal.Дата_выгрузки_ЕРП as "Выгружено в ЕРП"
        FROM jurnal
            INNER JOIN naryad ON naryad.Пномер == jurnal.Номер_наряда 
            INNER JOIN mk ON mk.Пномер == naryad.Номер_мк 
            LEFT JOIN пл_оуп ON пл_оуп.НомПл = mk.НомКплан 
            LEFT JOIN знпр ON знпр.s_num = пл_оуп.Пномер_ЗП 
        WHERE  naryad.Внеплан == {mark_sudden_tasks} 
            and jurnal.Статус == 'Начат' 
            and datetime(jurnal.Дата) > datetime("{nach_data}") 
            and datetime(jurnal.Дата) < datetime("{kon_data}")
               """,
        postgres=f"""
        SELECT 
            TO_CHAR(TO_DATE(jurnal."Дата", 'YYYY.MM.DD'), 'YYYY.MM.DD') AS "Дата",
            CASE WHEN знпр."№ERP" IS NOT NULL 
                THEN знпр."№ERP" 
                ELSE mk."Номер_заказа" 
            END AS "ПУ", 
            CASE WHEN знпр."№проекта" IS NOT NULL 
                THEN знпр."№проекта" 
                ELSE mk."Номер_проекта" 
            END AS "Номер проекта", 
            jurnal."ФИО",
            '' as "Должность", 
            '' as "Подразделение",  
            naryad."Пномер" as "Номер наряда",
            naryad."Подтвержд_вып_дата" as "Подтвержден",
            jurnal."Подытог_нормы" as "Труды в ЕРП",
            jurnal."Дата_выгрузки_ЕРП" as "Выгружено в ЕРП"
        FROM jurnal
            INNER JOIN "naryad" ON "naryad"."Пномер" = "jurnal"."Номер_наряда" 
            INNER JOIN "mk" ON "mk"."Пномер" = "naryad"."Номер_мк" 
            LEFT JOIN "пл_оуп" ON "пл_оуп"."НомПл" = "mk"."НомКплан" 
            LEFT JOIN "знпр" ON "знпр"."s_num" = "пл_оуп"."Пномер_ЗП" 
        WHERE naryad."Внеплан" = {mark_sudden_tasks} 
            and jurnal."Статус" = 'Начат' 
            and ("jurnal"."Дата")::timestamp > ('{nach_data}')::timestamp 
            and ("jurnal"."Дата")::timestamp < ('{kon_data}')::timestamp
               """
    )
    rez = CSQ.custom_request_c(self.bd_naryad, custom_request_c, hat_c=True, rez_dict=True,attach_dbs=(self.db_kplan))
    for item in rez:
        if item['ФИО'] in self.DICT_EMPLOEE_FULL_WITH_DEL:
            item['Должность'] = self.DICT_EMPLOEE_FULL_WITH_DEL[item['ФИО']]['Должность']
            item['Подразделение'] = self.DICT_EMPLOEE_FULL_WITH_DEL[item['ФИО']]['Подразделение']
            
    rez = F.sort_by_column_c(rez,'Номер наряда',)
    rez = F.sort_by_column_c(rez, 'ФИО', )
    rez = F.sort_by_column_c(rez, 'ПУ', )
    rez = F.sort_by_column_c(rez, 'Дата',date_time=True ,date_format='%d.%m.%Y')
    rez = F.sort_by_column_c(rez, "Подтвержден") 
    rez = F.sort_by_column_c(rez, "Выгружено в ЕРП" )
    
    rez = F.list_of_dicts_to_list_of_lists(rez)
    return rez

def dinam_proizv_sotr(self:mywindow, nach_data, kon_data, fio):
    if not fio:
        CQT.msgbox(f'Выберите сотрудника!')
        return []
    nach_data_obj =  F.strtodate(nach_data)
    kon_data_obj = F.strtodate(kon_data)
    custom_request_c = CSQ.SqlQuery(
        sqlite=f"""SELECT 
                            naryad.ФИО, 
                            naryad.Фвремя, 
                            naryad.ФИО2, 
                            naryad.Фвремя2, 
                            naryad.Твремя, 
                            naryad.Норма_времени,
                            naryad.Подтвержд_вып_дата
                          FROM naryad
                           WHERE (naryad.ФИО == "{fio}" OR naryad.ФИО2 == "{fio}") AND   naryad.Внеплан == 0 and naryad.Подтвержд_вып == 1 
                           and datetime(naryad.Подтвержд_вып_дата) > datetime("{nach_data}") 
                           and datetime(naryad.Подтвержд_вып_дата) < datetime("{kon_data}")
               """,
        postgres=f"""SELECT 
                            naryad."ФИО", 
                            naryad."Фвремя", 
                            naryad."ФИО2", 
                            naryad."Фвремя2", 
                            naryad."Твремя", 
                            naryad."Норма_времени",
                            naryad."Подтвержд_вып_дата"
                          FROM naryad
                           WHERE (naryad."ФИО" = '{fio}' OR naryad."ФИО2" = '{fio}') AND   naryad."Внеплан" = 0 and naryad."Подтвержд_вып" = 1 
                            AND NULLIF(naryad."Подтвержд_вып_дата", '')::TIMESTAMP > ('{nach_data}')::TIMESTAMP 
                            AND NULLIF(naryad."Подтвержд_вып_дата", '')::TIMESTAMP < ('{kon_data}')::TIMESTAMP
               """
    )
    rez = CSQ.custom_request_c(self.bd_naryad, custom_request_c, hat_c=True, rez_dict=True)

    dict_week = dict()
    for item in rez:
        count_user = 1
        if item['ФИО'] != '' and item['ФИО2'] != '':
            count_user = 2
        fact = None
        if item['ФИО'] == fio:
            fact = item['Фвремя']
        if item['ФИО2'] == fio:
            fact = item['Фвремя2']
        if fact == None:
            print(f'Не найден {fio} в наряде {item}')
            continue


        if item['Подтвержд_вып_дата'] == '' or not F.is_date(item['Подтвержд_вып_дата']):
            continue
        week = F.start_end_dates_c(item['Подтвержд_вып_дата'],vid='n',format_out= "%Y-%m-%d")[0]
        if week not in dict_week:
            dict_week[week] = {'Факт':0,
                               'Твремя':0,
                               'Норма':0}

        dict_week[week]['Факт'] += fact
        dict_week[week]['Твремя'] += item['Твремя']
        dict_week[week]['Норма'] += item['Норма_времени']

    list_week = [ {'week':k,'Факт':round(v['Факт']),'Твремя':round(v['Твремя']),'Норма':round(v['Норма']),} for k,v in dict_week.items()]
    list_week = F.sort_by_column_c(list_week,'week',False,True,"%Y-%m-%d",False)
    create_gant(self, list_week)
    list_week.append({k:'' for k,v in list_week[0].items()})
    list_week.append({k:'' for k,v in list_week[0].items()})

    return  list_week

def otkl_tabel_trdz(self:mywindow, nach_data, kon_data, podrazd):
    nach_data_obj =  F.strtodate(nach_data)
    kon_data_obj = F.strtodate(kon_data)
    
    SET_PODRAZD = {'Заготовительный',
'Механическая обработка',
'Слесарно-каркасные и сборочно-сварочые работы',
'Нанесение покрытия',
'Производство',
'Отдел комплектации',
'Ремонтный цех Производства',
}
    division_nums = ','.join([str(_['СКУД_id']) for _ in self.DICT_RC.values() if _['СКУД_id'] != None and _['Имя'] in SET_PODRAZD])
    client = SCUD.PerkoClient()
    params = SCUD.PerkoParams(
        dateBegin=F.datetostr(nach_data_obj,"%Y-%m-%d"),
        dateEnd=F.datetostr(kon_data_obj,"%Y-%m-%d"),
        division=division_nums
    )
    result = client.time_tracking(params)
    dict_perco = dict()
    for data in result:
        time_min = 0
        list_presence_time = data['presence_time'].split(':')
        if len(list_presence_time) == 2:
            time_min = F.valm(list_presence_time[0]) * 60  + F.valm(list_presence_time[1])
        elif len(list_presence_time) == 1:
            time_min = F.valm(list_presence_time[0]) * 60
        dict_perco[data['fio']] = time_min


    SET_USED_PODR = {
        'Заготовительный цех Производства',
        'Отдел комплектации',
        'Цех механической обработки Производства',
        'Цех выпуска готовой продукции Производства',
        'Сборочный цех Производства',
    }
    set_fields_hat = {'Должность','Статус','Подразделение','ДатаИзмененияДолжности'}

    str_date_start = F.datetostr(nach_data_obj,"%Y-%m-%dT%H:%M:%S")
    str_date_kon = F.datetostr(kon_data_obj,"%Y-%m-%dT%H:%M:%S")
    m = ODAT.OrdersComposit(self.ERP_base_name)
    data_trdz_regisr = m.get_response('AccumulationRegister_ТрудозатратыКОформлению/',
                                         f"""BalanceAndTurnovers(StartPeriod=datetime'{str_date_start}', 
                                          EndPeriod=datetime'{str_date_kon}', 
                                          Condition='Организация_Key eq guid'{self.place.Организация_Key}'')?$select=Исполнитель, КоличествоOpeningBalance, 
                                            КоличествоTurnover, 
                                            КоличествоReceipt, 
                                            КоличествоExpense
                                            """)
    if not isinstance(data_trdz_regisr,list):
        CQT.msgbox(f'Ошибка загрузки базы из "{self.ERP_base_name}" {data_trdz_regisr}')
        return 
    dict_data_trdz_regisr = dict()
    for item in data_trdz_regisr:
        if item['Исполнитель'] not in dict_data_trdz_regisr:
            dict_data_trdz_regisr[item['Исполнитель']] = 0
        dict_data_trdz_regisr[item['Исполнитель']] += item['КоличествоReceipt']



    tabels = CMS.Tabels_erp(self.ERP_base_name)
    tabels.get_list_tab_headers()
    
    dict_tabs_filtred = dict()
    for tab in tabels.list_tab_headers:
        if tab.ПериодРегистрации.year == nach_data_obj.year and tab.ПериодРегистрации.month == nach_data_obj.month and tab.Комментарий.lower() =='фактическая явка':
            tab.load_data()
            dict_tabs_filtred[tab.Подразделение] = tab
            
    set_err = set()
    rez = []
    SET_USED_TIME_VID = {'Явка(Я)','Праздники(РВ)','Ночные часы(Н)'} 
    for name, item in self.Data.DICT_EMPL_FULL.items():
        if item['Статус'] == "Увольнение" and (item['ДатаИзмененияДолжности'] == '' or F.strtodate(item['ДатаИзмененияДолжности']) < nach_data_obj):
            continue
        if item['Подразделение'] in SET_USED_PODR and item['Режим'] != 'Абстракт':
            tmp_dict= dict()
            tmp_dict['ФИО'] = name

            for k,v in item.items():
                if k in set_fields_hat:
                    tmp_dict[k] = v
            tmp_dict['Табель, час.'] = 0

            if item['Подразделение'] in dict_tabs_filtred:
                if name in  dict_tabs_filtred[item['Подразделение']].data:
                    for vid_time in SET_USED_TIME_VID:
                        tmp_dict['Табель, час.'] += dict_tabs_filtred[item['Подразделение']].data[name]['dict_summ'][vid_time]
                else:
                    set_err.add(f'{name} не найден в табеле {tab.Number} {tab.ПериодРегистрации}')
            else:
                set_err.add(f"{item['Подразделение']} не найдено в табелях от {nach_data}")

            tmp_dict['Трудозатрат в этапах, час.'] = 0
            if item['ID_ФизЛица'] in dict_data_trdz_regisr:
                tmp_dict['Трудозатрат в этапах, час.'] = round(dict_data_trdz_regisr[item['ID_ФизЛица']]/60,2)
                
            tmp_dict['Отклонение трдз от таб,%'] = 0
            if tmp_dict['Табель, час.'] > 0:
                tmp_dict['Отклонение трдз от таб,%'] =round((tmp_dict['Табель, час.']-tmp_dict['Трудозатрат в этапах, час.'])/tmp_dict['Табель, час.']*100,2)
            else:
                if tmp_dict['Трудозатрат в этапах, час.'] > 0:
                    tmp_dict['Отклонение трдз от таб,%'] = 100
                    
            tmp_dict['СКУД, час.'] = -1
            if name in dict_perco:
                tmp_dict['СКУД, час.'] = round(dict_perco[name]/60,2)

            tmp_dict['Отклонение СКУД от таб,%'] = 0
            if tmp_dict['СКУД, час.'] == -1:
                tmp_dict['Отклонение СКУД от таб,%'] = 100
            else:
                if tmp_dict['Табель, час.'] > 0:
                    tmp_dict['Отклонение СКУД от таб,%'] = round(
                        (tmp_dict['Табель, час.'] - tmp_dict['СКУД, час.']) /
                        tmp_dict['Табель, час.'] * 100, 2)
                else:
                    if tmp_dict['Трудозатрат в этапах, час.'] > 0:
                        tmp_dict['Отклонение СКУД от таб,%'] = 100
            
            rez.append(tmp_dict)
            
            
            

    rez = F.sort_by_column_c(rez,'Отклонение трдз от таб,%')
    rez = F.sort_by_column_c(rez, 'Подразделение')
    if set_err:
        CQT.msgbox(pprint.pformat(set_err))
        pprint.pprint(set_err)
    return rez

def jurnal_tk(self, nach, konec):
    custom_request_c = CSQ.SqlQuery(
        sqlite=f"""SELECT * FROM jurnal_td WHERE 
                           datetime(Дата) > datetime("{nach}") 
                           and datetime(Дата) < datetime("{konec}")""",
        postgres=f"""SELECT * FROM jurnal_td WHERE 
                           ("Дата")::timestamp > ('{nach}')::timestamp 
                           and ("Дата")::timestamp < ('{konec}')::timestamp"""
    )
    rez = CSQ.custom_request_c(self.db_dse, custom_request_c, hat_c=True)
    rez.append(['' for _ in rez[0]])
    rez.append(['' for _ in rez[0]])
    return rez


def norm_mat_po_zav_nar(self, nach_data, kon_data):
    custom_request_c = CSQ.SqlQuery(
        sqlite=f"""SELECT DISTINCT
                           naryad.Пномер, naryad.Номер_мк, mk.Номенклатура, mk.Номер_заказа, naryad.Твремя, naryad.Внеплан, 
                           naryad.ФИО as ФИО , naryad.ФИО2 as ФИО2, 
                           naryad.Фвремя, naryad.Фвремя2 ,  jurnal.ФИО as ФИОЖ, naryad.Примечание, naryad.ДСЕ, 
                           naryad.Операции, naryad.Опер_время, naryad.ДСЕ_ID, naryad.Опер_колво, naryad.Виды_работ
                          FROM jurnal
                           INNER JOIN naryad ON jurnal.Номер_наряда = naryad.Пномер
                           INNER JOIN mk ON mk.Пномер = naryad.Номер_мк
                           WHERE  naryad.Внеплан = 0 and naryad.Подтвержд_вып = 1 and
                           jurnal.Статус == "Завершен" and datetime(jurnal.Дата) > datetime("{nach_data}") 
                           and datetime(jurnal.Дата) < datetime("{kon_data}")
               """,
        postgres=f"""SELECT DISTINCT
        "naryad"."Пномер", 
        "naryad"."Номер_мк", 
        "mk"."Номенклатура", 
        "mk"."Номер_заказа", 
        "naryad"."Твремя", 
        "naryad"."Внеплан", 
        "naryad"."ФИО" as ФИО , 
        "naryad"."ФИО2" as ФИО2, 
        "naryad"."Фвремя", 
        "naryad"."Фвремя2",  
        "jurnal"."ФИО" as "ФИОЖ", 
        "naryad"."Примечание", 
        "naryad"."ДСЕ", 
        "naryad"."Операции", 
        "naryad"."Опер_время", 
        "naryad"."ДСЕ_ID", 
        "naryad"."Опер_колво", 
        "naryad"."Виды_работ"
    FROM jurnal
    INNER JOIN "naryad" ON "jurnal"."Номер_наряда" = "naryad"."Пномер"
    INNER JOIN "mk" ON "mk"."Пномер" = "naryad"."Номер_мк"
    WHERE "naryad"."Внеплан" = 0 
        AND "naryad"."Подтвержд_вып" = 1 
        AND "jurnal"."Статус" = "Завершен" 
        AND ("jurnal"."Дата")::timestamp > ('{nach_data}')::timestamp 
        AND ("jurnal"."Дата")::timestamp < ('{kon_data}')::timestamp;"""
    )
    rez = CSQ.custom_request_c(self.bd_naryad, custom_request_c, hat_c=True, rez_dict=True)

    tuple_mk = tuple(set(_['Номер_мк'] for _ in rez))
    custom_request_c = f"""SELECT * FROM "res" WHERE "Номер_мк" in {tuple_mk};"""
    rez_res = CSQ.custom_request_c(self.db_resxml, custom_request_c, hat_c=True, rez_dict=True)
    rez_res = F.deploy_dict_c(rez_res, 'Номер_мк')
    rez_list = [
        ['Номер_мк', 'Номенклатура', 'Номер_заказа', 'Пномер наряда', 'ДСЕ', 'Вид работ', 'Мат_код', 'Мат_наименование',
         'Мат_ед_изм', 'Мат_норма']]
    for i, nar in enumerate(rez):
        if nar['Номер_мк'] in rez_res:
            koef = 1
            if nar['ФИО'] != '' and nar['ФИО2'] != '':
                koef = 2
            res = F.from_binary_pickle(rez_res[nar['Номер_мк']])
            list_dse = nar['ДСЕ_ID'].split('|')
            list_oper = nar['Операции'].split('|')
            list_kolvo = nar['Опер_колво'].split('|')
            list_sort_crab = nar['Виды_работ'].split('|')
            list_dse_str = nar['ДСЕ'].split('|')
            try:
                for j in range(len(list_dse)):
                    try:
                        vidrab = list_sort_crab[j]
                    except:
                        vidrab = 'none'
                    dse_id = list_dse[j]
                    oper_nom = list_oper[j]
                    kolvo = int(list_kolvo[j])
                    dse_str = list_dse_str[j]
                    for _ in res:
                        if _['Номерпп'] == int(dse_id):
                            max_kol = _['Количество']
                            for oper in _['Операции']:
                                if oper['Опер_номер'] + '$' + oper['Опер_наименование'] == oper_nom:
                                    for mat in oper['Материалы']:
                                        if 'Мат_норма_ед' in mat:
                                            nr = mat['Мат_норма_ед'] * kolvo / koef
                                        else:
                                            nr = mat['Мат_норма'] / max_kol * kolvo / koef
                                        rez_list.append([nar['Номер_мк'], nar['Номенклатура'], nar['Номер_заказа'],
                                                         nar['Пномер'], dse_str, vidrab, mat['Мат_код'],
                                                         mat['Мат_наименование'],
                                                         mat['Мат_ед_изм'],
                                                         '{:.6f}'.format(round(nr, 6))])
                                    break
                            break
            except:
                print(f"{nar['Номер_заказа']} ошибка разбора")
    rez_list.append(['' for _ in rez_list[0]])
    rez_list.append(['' for _ in rez_list[0]])
    return rez_list


def neosv_ves_po_sozd_nar(self, podrazd):
    podrazd = podrazd.split('|')[0]

    custom_request_c = """SELECT 
        mk."Пномер", mk."Номер_заказа", 
        mk."Номер_проекта", 
        naryad."Пномер",
        naryad."Дата", 
        naryad."ФИО", 
        naryad."Фвремя", 
        naryad."ФИО2", 
        naryad.Фвремя2, 
        naryad.Задание,
         naryad."Внеплан", 
         naryad."Автор", 
         naryad."Компл_ФИО", 
         naryad."Компл_Дата", 
         naryad."Операции", 
         naryad."Опер_время", 
         naryad."Твремя", 
         0 as "Освоено", 
         0 as "Освоено2", 
         0 as "Неосв_кг_сумм" 
    FROM naryad 
    INNER JOIN mk ON mk.Пномер = naryad.Номер_мк
     WHERE (("naryad"."ФИО" != '' and "naryad"."Фвремя" = '') 
        OR ("naryad"."ФИО2" != '' and "naryad"."Фвремя2" = '') 
        OR ("naryad"."ФИО2" = '' and "naryad"."ФИО" = '')) 
        AND "mk"."Дата_завершения" = '';"""
    rez = CSQ.custom_request_c(self.bd_naryad, custom_request_c, hat_c=True, rez_dict=True)
    list_res = []
    for i in range(len(rez)):
        fio = rez[i]['ФИО']
        fio2 = rez[i]['ФИО2']
        neosv1 = 0
        neosv2 = 0
        fl1 = True
        if fio != '':
            fio_rc = rc_po_fio(self, fio)
            if fio_rc == podrazd:

                nom_nar = rez[i]['Пномер']
                summ = CSQ.custom_request_c(self.bd_naryad,
                                            f"""SELECT SUM("Подытог") FROM "jurnal" WHERE "ФИО" = '{fio}' and "Номер_наряда" = {nom_nar}""")
                rez[i]['Освоено'] == summ[-1][0]
                try:
                    if rez[i]['Освоено'] < rez[i]['Твремя']:
                        neosv1 = rez[i]['Твремя'] - rez[i]['Освоено']
                except:
                    print(f"nar{nom_nar}  {rez[i]['Освоено']} {rez[i]['Твремя']}")
                    neosv1 = 0
            else:
                fl1 = False
        fl2 = True
        if fio2 != '':
            fio2_rc = rc_po_fio(self, fio)
            if fio2_rc == podrazd:
                nom_nar = rez[i]['Пномер']
                summ = CSQ.custom_request_c(self.bd_naryad,
                                            f"""SELECT SUM("Подытог") FROM jurnal WHERE "ФИО" = '{fio2}' and "Номер_наряда" = {nom_nar}; """)
                rez[i]['Освоено2'] == summ[-1][0]
                try:
                    if rez[i]['Освоено2'] < rez[i]['Твремя']:
                        neosv2 = rez[i]['Твремя'] - rez[i]['Освоено2']
                except:
                    print(f"nar{nom_nar}  {rez[i]['Освоено']} {rez[i]['Твремя']}")
                    neosv2 = 0
            else:
                fl2 = False
        if fio2 == '' and fio == '':
            list_opers = rez[i]['Операции'].split("|")
            list_vrem = rez[i]['Опер_время'].split("|")
            summ = 0
            for i in range(len(list_opers)):
                if not list_opers[i]:
                    continue
                num, name = list_opers[i].split('$')
                if name in self.DICT_OPER_FULL:
                    rc = self.DICT_OPER_FULL[name]['rc'][:4] + '00'
                    if rc == podrazd:
                        summ += F.valm(list_vrem[i])
            if summ > 0:
                fl1 = True
                fl2 = True
            rez[i]['Освоено2'] == 0
            neosv1 = summ
            neosv2 = 0
        rez[i]['Неосв_кг_сумм'] = round((neosv1 + neosv2) * 102 / 480)
        if fl1 == True or fl2 == True:
            list_res.append(rez[i])
    list_res.append({_:'' for _ in list_res[0].keys()})
    list_res.append({_:'' for _ in list_res[0].keys()})
    return list_res


def virabotka_sotr_za_mes(self: mywindow, nach_data, kon_data, *args):
    list_prich_pauz = F.load_file(rf'{F.cfg["data_f"]}\Выполнение\Data\Prich_pauz.txt')
    list_prich_pauz.append('')
    list_prich_pauz.append(None)
    rez = [["п/п", "Работник", "Должность", "Подразделение", "Наименование", "Вид работ", "Тариф", "Единица измерения",
            "Факт, мин.",
            "Норма, мин.", "Фонд оплаты труда(План, руб.)", "Фонд оплаты труда(Факт, руб.)",
            "Отклонение фактических показателей от предельных норм  мощностей, в мин.", "Причина отклонения",
            "Соблюдение норм/достижение результата, в %"]]
    pp = 1
    custom_request_c = CSQ.SqlQuery(
        sqlite=f"""SELECT DISTINCT
                        naryad.Пномер, naryad.Твремя, naryad.Внеплан, 
                        naryad.ФИО as ФИО , naryad.ФИО2 as ФИО2, 
                        naryad.Фвремя, naryad.Фвремя2 ,  jurnal.ФИО as ФИОЖ, naryad.Примечание, naryad.ДСЕ, naryad.Операции, naryad.Опер_время,
                         naryad.Категория_внепл, naryad.Виды_работ FROM jurnal
                        INNER JOIN naryad ON jurnal.Номер_наряда = naryad.Пномер
                        WHERE naryad.Внеплан != 1 AND naryad.Подтвержд_вып == 1 and 
                        jurnal.Статус == "Завершен" and datetime(jurnal.Дата) > datetime("{nach_data}") 
                        and datetime(jurnal.Дата) < datetime("{kon_data}")
            """,
        postgres=f"""
                SELECT DISTINCT
                    "naryad"."Пномер", 
                    "naryad"."Твремя", 
                    "naryad"."Внеплан", 
                    "naryad"."ФИО" as "ФИО", 
                    naryad."ФИО2" as "ФИО2", 
                    "naryad"."Фвремя", 
                    "naryad"."Фвремя2" ,  
                    "jurnal"."ФИО" as "ФИОЖ", 
                    "naryad"."Примечание", 
                    "naryad"."ДСЕ", 
                    "naryad"."Операции", 
                    "naryad"."Опер_время",
                    "naryad"."Категория_внепл", 
                    "naryad"."Виды_работ" 
                FROM jurnal
                INNER JOIN naryad ON "jurnal"."Номер_наряда" = "naryad"."Пномер"
                WHERE "naryad"."Внеплан" != 1 
                    AND "naryad"."Подтвержд_вып" = 1 
                    AND jurnal."Статус" = 'Завершен' 
                    AND (jurnal."Дата")::timestamp > ('{nach_data}')::timestamp 
                    AND (jurnal."Дата")::timestamp < ('{kon_data}')::timestamp
            """
    )
    list_naryadov = CSQ.custom_request_c(self.bd_naryad, custom_request_c, hat_c=False, rez_dict=True)
    for i, item in enumerate(list_naryadov):
        nom_nar = item['Пномер']
        fio = item['ФИОЖ']
        if fio not in self.DICT_EMPLOEE_FULL:
            query = f"""SELECT "Должность", "Подразделение" FROM employee WHERE "ФИО" = '{fio}'"""
            empl = CSQ.custom_request_c(self.bd_users, query, rez_dict=True)
            if empl != False and len(empl) >= 1:
                dolgn = empl[0]['Должность']
                podrazdel = empl[0]['Подразделение']
            else:
                print(f"{item['ФИОЖ']} не найден в employee")
                continue
        else:
            dolgn = self.DICT_EMPLOEE_FULL[fio]['Должность']
            podrazdel = self.DICT_EMPLOEE_FULL[fio]['Подразделение']

        str_sort_c_rabot = item['Виды_работ']
        str_time_rabot = item['Опер_время']
        fact = item['Фвремя'] if fio == item['ФИО'] else item['Фвремя2']
        norma = item['Твремя']

        list_sort_c_rabot = str_sort_c_rabot.split("|")
        list_time_rabot = [F.valm(_) for _ in str_time_rabot.split("|")]
        list_dse = item['ДСЕ'].split("|")
        list_prim = CSQ.custom_request_c(self.bd_naryad,
                                         f"""SELECT "Примечание" FROM "jurnal" WHERE "Номер_наряда" = {nom_nar} AND "ФИО" = '{fio}';""",
                                         hat_c=False)

        try:
            str_prim = '; '.join([_[0] for _ in list_prim if [0] != None and _[0].strip() not in list_prich_pauz])
        except:
            str_prim = ''

        if item['ФИОЖ'] in self.Data.VID_RABOT_PO_EMPL:
            vid = self.Data.VID_RABOT_PO_EMPL[item['ФИОЖ']]['Вид_работ']
            tarif = self.Data.VID_RABOT_PO_EMPL[item['ФИОЖ']]['Руб_мин']
        else:

            continue

        koef = norma / fact

        for j in range(len(list_dse)):
            dse = list_dse[j].replace("$", ' ')
            norma_dse = list_time_rabot[j]
            fact_dse = round(norma_dse / koef, 2)

            fot_pl = round(tarif * norma_dse)
            fot_f = round(tarif * fact_dse
                          )
            if fact_dse <= 1:
                rez_precent = "-"
            else:
                rez_precent = round(norma_dse / fact_dse * 100)

            tmp = [pp, fio, dolgn, podrazdel, dse, vid, tarif, "мин.", fact_dse,
                   norma_dse, fot_pl, fot_f,
                   round(norma_dse - fact_dse, 2), str_prim,
                   rez_precent]
            rez.append(tmp)
            pp += 1
    rez.append(['' for _ in rez[0]])
    rez.append(['' for _ in rez[0]])
    return rez


@CQT.onerror
def load_parametrs_gant(self, *args):
    self.ui.cmb_gant_vert.clear()
    self.ui.cmb_gant_vert.addItems(self.plan_for_gant[0])
    self.ui.cmb_gant_colour.clear()
    self.ui.cmb_gant_colour.addItems(self.plan_for_gant[0])
    self.ui.cmb_gant_tochnost_dat.clear()
    self.ui.cmb_gant_tochnost_dat.addItems(['Подетально', 'Помаршрутно', 'Отчет вспомогательных материалов'])


@CQT.onerror
def vibor_pole_gant(self, *args):
    self.ui.cmb_gant_vert_val.clear()
    rez_set = set()
    pole = self.ui.cmb_gant_vert.currentText()
    nk = F.num_col_by_name_in_hat_c(self.plan_for_gant, pole)
    rez_set.add('')
    for i in range(1, len(self.plan_for_gant)):
        rez_set.add(self.plan_for_gant[i][nk])
    rez = sorted(list(rez_set))
    self.ui.cmb_gant_vert_val.addItems(rez)


@CQT.onerror
def create_podreport_c(self, *args):
    return 
    #if self.ui.cmb_gant_tochnost_dat.currentText() == 'Отчет вспомогательных материалов':
    #    name = f'plan_materials_{F.now("%Y-%m-%d")}.xlsx'
    #    nach = self.ui.le_start_of_period.text()
    #    konec = self.ui.le_end_of_period.text()
    #    PL.save_excell_plan_materials(self, self.rez_plan, self.files_tmp, name, nach, konec)
    #if self.ui.cmb_gant_tochnost_dat.currentText() in ['Подетально', 'Помаршрутно']:
    #    create_gant(self)


@CQT.onerror
def create_gant(self, *args):




    def fig_stage_lifecycle_stacked(self, rez_spis,
                                    group_col='napravl_deyat',
                                    min_label_pct=4.0):

        def _to_float(v):
            try:
                return float(v) if v not in (None, '') else 0.0
            except (TypeError, ValueError):
                return 0.0

        def prepare_stage_lifecycle_dataset(rez_spis, group_col='napravl_deyat', mode='mean_prc'):
            """
            % этапа к ЖИЗНЕННОМУ ЦИКЛУ (full_days).
            НЕ нормализует к 100% — этапы параллельны, сумма может быть ≠ 100.

            Отрицательный день или full_days <= 0 → 0% для этого этапа.

            mode:
              'mean_prc' — средний % этапа по заказам направления
              'sum_days' — суммарные дни по направлению (для справки, не %)

            Возвращает:
              {
                'index':   [направление, ...],
                'columns': [stage_key, ...],
                'labels':  [...], 'colors': [...],
                'data':    {napr: {stage_key: value}},
                'totals':  {napr: сумма значений по строке},   # ≈ средний % покрытия цикла
                'stats':   {napr: {'valid': int, 'total': int}},
              }
            """
            STAGE_META = [
                ('customer_order_processing', 'Проработка ЗК', '#3B75A5'),  # Глубокий синий
                ('customer_order_approval', 'Согласование ЗК', '#E07B00'),  # Темно-оранжевый
                ('reserve_stage', 'Стадия резерв', '#D64545'),  # Насыщенный красный
                ('rkd_development', 'Разработка РКД', '#2E8B89'),  # Темная бирюза (было светло-голубым)
                ('mk_rs_creation', 'Создание МК/РС', '#4B9B41'),  # Темно-зеленый
                ('preparation_stage', 'Стадия подготовка', '#D4A017'),  # Золотой (было ядовито-желтым)
                ('production_stage', 'Стадия производство', '#9A5B88'),  # Темно-пурпурный
            ]
            
            stage_keys = [k for k, _, _ in STAGE_META]
            labels = [l for _, l, _ in STAGE_META]
            colors = [c for _, _, c in STAGE_META]

            if not rez_spis:
                return {'index': [], 'columns': stage_keys, 'labels': labels,
                        'colors': colors, 'data': {}, 'totals': {}, 'stats': {}}

            grouped = defaultdict(lambda: defaultdict(list))
            plan_grouped = defaultdict(list)
            stats = defaultdict(lambda: {'valid': 0, 'total': 0})
            order, seen = [], set()

            for r in rez_spis:
                napr = r.get(group_col) or '—'
                if napr not in seen:
                    seen.add(napr)
                    order.append(napr)

                stats[napr]['total'] += 1
                full = _to_float(r.get('full_days'))
                if full > 0:
                    stats[napr]['valid'] += 1

                plan_prc = _to_float(r.get('full_plan_days_prc'))
                plan_grouped[napr].append(plan_prc)


                for k in stage_keys:
                    if mode == 'mean_prc':
                        day = _to_float(r.get(k))
                        pct = (day * 100.0 / full) if (day > 0 and full > 0) else 0.0
                        grouped[napr][k].append(pct)
                    else:  # 'sum_days'
                        grouped[napr][k].append(max(_to_float(r.get(k)), 0.0))

            data, totals, plan_data = {}, {}, {}
            for napr in order:
                row = {k: (mean(grouped[napr][k]) if grouped[napr][k] else 0.0)
                       for k in stage_keys}
                data[napr] = row
                totals[napr] = sum(row.values())

                plan_data[napr] = mean(plan_grouped[napr]) if plan_grouped[napr] else 0.0


            return {'index': order, 'columns': stage_keys, 'labels': labels,
                    'colors': colors, 'data': data, 'totals': totals, 'stats': stats, 'plan_data': plan_data}

        legend_text = (
            "<b>Границы этапов:</b><br>"
            "• <b>Проработка:</b> Создание Заказа клиента в 1С → Занесение в МЕС/дата поставновки резерва<br>"
            "• <b>Согласование:</b> Создание Заказа клиента в 1С → Создание Заказа на производство<br>"
            "• <b>Резерв:</b> Создание Заказа на производство → Занесение в МЕС/дата поставновки резерва<br>"
            "• <b>Разработка РКД:</b> Создание Заказа клиента в 1С → Получение РКД<br>"
            "• <b>Создание МК/РС:</b> Получение РКД → Выдача МК/РС<br>"
            "• <b>Подготовка:</b> Создание Заказа на производство → Статус 'К производству'<br>"
            "• <b>Производство:</b> Постановка в План месяца → Звершение производства"
        )


        lbl_report = CQT.CustLabel(self.ui.lbl_sort_c_report)

        clear_text = lbl_report.get_user_data('clear_text', 'clear_text')

        fig = go.Figure()
        if not rez_spis:
            return fig

        ds = prepare_stage_lifecycle_dataset(rez_spis, group_col, mode='mean_prc')
        if not ds['index']:
            return fig

        stage_keys, labels, colors = ds['columns'], ds['labels'], ds['colors']
        data = ds['data']

        # направления, где хоть что-то посчиталось
        dirs = [d for d in ds['index'] if ds['totals'][d] > 0]
        if not dirs:
            return fig
        dirs.sort(key=lambda d: ds['totals'][d])  # по возрастанию покрытия

        dirs_labels = []
        for d in dirs:
            cnt = ds['stats'].get(d, {}).get('total', 0)
            dirs_labels.append(f"{d} ({cnt})")

        for k, label, color in zip(stage_keys, labels, colors):
            xs = [data[d][k] for d in dirs]
            texts = [f'{v:.0f}%' if v >= min_label_pct else '' for v in xs]
            fig.add_trace(go.Bar(
                y=dirs_labels, x=xs, name=label, orientation='h',
                marker=dict(color=color, line=dict(width=0)),
                text=texts, textposition='inside', insidetextanchor='middle',
                textfont=dict(color='white', size=11),
                hovertemplate=f'{label}: %{{x:.1f}}%<extra></extra>',
            ))

        plan_x = [ds['plan_data'].get(d, 0.0) for d in dirs]
        fig.add_trace(go.Scatter(
            x=plan_x,
            y=dirs_labels,
            mode='markers',
            name='Плановая отгрузка',
            marker=dict(
                symbol='line-ns',  # вертикальная насечка
                size=28,  # высота насечки (подбери под толщину бара)
                color='rgba(0, 0, 0, 0.5)',  # цвет насечки
                line=dict(width=2, color='black'),
                opacity=0.5
                
            ),
            hovertemplate='<b>Плановая отгрузка</b>: %{x:.1f}%<extra></extra>',
            showlegend=True
        ))

        # 100% — «полный жизненный цикл»
        fig.add_vline(x=100, line_dash='dash', line_color='black', line_width=2)
        fig.add_annotation(
            x=100, y=1.02, xref='x', yref='paper',
            text='100% цикла', showarrow=False,
            font=dict(size=11, color='black'),
        )

        fig.update_layout(
            barmode='stack',
            title=f'{clear_text}. Доля этапа в жизненном цикле заказа '
                  f'(этапы параллельны — сумма может быть ≠ 100%)',
            xaxis=dict(title='% от жизненного цикла (от Дата ЗК до завершения производства)', ticksuffix='%'),
            yaxis=dict(title='Направление'),
            legend=dict(title='Этап', x=1.02, y=1, orientation='v'),
            plot_bgcolor='white', bargap=0.15,
        )
        fig.update_xaxes(showgrid=True, gridcolor='rgba(0,0,0,0.06)', zeroline=False)
        fig.update_yaxes(showgrid=False)

        fig.add_annotation(
            x=1.02,
            y=0.45,  # Позиция чуть ниже легенды (подбери под свой размер экрана)
            xref="paper",
            yref="paper",
            text=legend_text,
            showarrow=False,
            align="left",  # Выравнивание текста по левому краю
            font=dict(size=11, color="#2a3f5f"),  # Цвет как у шрифта графика
            bgcolor="rgba(245, 245, 245, 0.8)",  # Легкий серый фон, чтобы выделить блок
            bordercolor="lightgray",
            borderwidth=1,
            borderpad=10
        )
        return fig

    def fig_gr_dinam_proizv(self, spis):
        lbl_report = CQT.CustLabel(self.ui.lbl_sort_c_report)
        clear_text = lbl_report.get_user_data('clear_text', 'clear_text')
        fig = go.Figure()
        if not spis:
            return fig
        weeks = [_['week'] for _ in spis]
        dict_fields = dict()
        info_dict = {'Факт': {
            'color': '#228B22',
            'type_line': 'solid'
        },
            'Твремя': {
                'color': '#E9967A',
                'type_line': 'solid'
            },
            'Норма': {
                'color': '#00FFFF',
                'type_line': 'dash'
            }
        }


        for field_name,val in spis[0].items():
            if field_name == 'week':
                continue
            # '''"solid", "dot", "dash",
            #            "longdash", "dashdot", or "longdashdot"'''

            fig.add_trace(go.Scatter(x=weeks, y=[_[field_name] for _ in spis], name=field_name,
                                     line=dict(color=info_dict[field_name]['color'], width=4,
                                               dash=info_dict[field_name]['type_line'])))

        # Edit the layout
        fig.update_layout(
            title=f'{clear_text}',
            xaxis_title='Группировка `Подтвержд. вып. дата` нарядов по неделям',
            yaxis_title='Минуты')
        return fig

    def fig_sravn_norm_vr_po_napr(self, spis, dict_color):
        lbl_report = CQT.CustLabel(self.ui.lbl_sort_c_report)
        clear_text = lbl_report.get_user_data('clear_text', 'clear_text')
        month = [_[0] for _ in spis[1:]]
        dict_fields = dict()
        for j, field in enumerate(spis[0][1:]):
            dict_fields[field] = [_[j + 1] for _ in spis[1:]]

        fig = go.Figure()
        for field in dict_fields.keys():
            # Create and style traces
            napr = field.split("_")[0]
            color = 'firebrick'
            if napr in dict_color:
                list_color = [int(_) for _ in dict_color[napr].split(';')]
                color = F.rgb_to_hex(list_color)
            type_line = 'solid'
            # '''"solid", "dot", "dash",
            #            "longdash", "dashdot", or "longdashdot"'''
            if '_абс' in field:
                type_line = 'dot'
            fig.add_trace(go.Scatter(x=month, y=dict_fields[field], name=field,
                                     line=dict(color=color, width=4,
                                               dash=type_line)))

        # Edit the layout
        fig.update_layout(
            title=f'{clear_text}  "(Тп-Тф)*100/Тп" (абс - как абсолютное значение разницы план-факт)',
            xaxis_title='Месяц',
            yaxis_title='%')
        return fig

    def fig_gr_ud_prt_cex(self, spis):
        lbl_report = CQT.CustLabel(self.ui.lbl_sort_c_report)
        clear_text = lbl_report.get_user_data('clear_text', 'clear_text')
        month = [_[0] for _ in spis[1:]]
        postov = [_[1] for _ in spis[1:]]
        virabotka = [_[2] for _ in spis[1:]]
        prisutstvie = [_[3] for _ in spis[1:]]
        proizv = [_[4] for _ in spis[1:]]
        ves = [_[5] for _ in spis[1:]]
        ves_list = [_[6] for _ in spis[1:]]
        ves_xml = [_[7] for _ in spis[1:]]
        ves_kplan = [_[8] for _ in spis[1:]]

        fig = go.Figure()
        color = 'firebrick'
        type_line = 'solid'
        # '''"solid", "dot", "dash",
        #            "longdash", "dashdot", or "longdashdot"'''
        fig.add_trace(go.Scatter(x=month, y=proizv, name=spis[0][4],
                                 line=dict(color='#E63A3E', width=4,
                                           dash=type_line), text=proizv,
                                 textposition='top right',
                                 textfont=dict(color='#E63A3E', size=16),
                                 mode='lines+text'))
        fig.add_trace(go.Scatter(x=month, y=postov, name=spis[0][1],
                                 line=dict(color='#069435', width=4,
                                           dash=type_line), text=postov,
                                 textposition='top right',
                                 textfont=dict(color='#069435', size=16),
                                 mode='lines+text'))
        fig.add_trace(go.Scatter(x=month, y=virabotka, name=spis[0][2],
                                 line=dict(color='#0070C0', width=4,
                                           dash=type_line), text=virabotka,
                                 textposition='top right',
                                 textfont=dict(color='#0070C0', size=16),
                                 mode='lines+text'))
        fig.add_trace(go.Scatter(x=month, y=prisutstvie, name=spis[0][3],
                                 line=dict(color='#0090C0', width=4,
                                           dash="longdash"), text=prisutstvie,
                                 textposition='top right',
                                 textfont=dict(color='#0070C0', size=16),
                                 mode='lines+text'))
        fig.add_trace(go.Scatter(x=month, y=ves, name=spis[0][5],
                                 line=dict(color='#FFD966', width=4,
                                           dash=type_line), text=ves,
                                 textposition='top right',
                                 textfont=dict(color='#FFD966', size=16),
                                 mode='lines+text'))
        fig.add_trace(go.Scatter(x=month, y=ves_list, name=spis[0][6],
                                 line=dict(color='#6600FF', width=4,
                                           dash=type_line), text=ves_list,
                                 textposition='top right',
                                 textfont=dict(color='#6600FF', size=16),
                                 mode='lines+text'))
        fig.add_trace(go.Scatter(x=month, y=ves_xml, name=spis[0][7],
                                 line=dict(color='#669900', width=4,
                                           dash=type_line), text=ves_xml,
                                 textposition='top right',
                                 textfont=dict(color='#669900', size=16),
                                 mode='lines+text'))

        fig.add_trace(go.Scatter(x=month, y=ves_kplan, name=spis[0][8],
                                 line=dict(color='#808000', width=4,
                                           dash=type_line), text=ves_kplan,
                                 textposition='top right',
                                 textfont=dict(color='#808000', size=16),
                                 mode='lines+text'))
        # Edit the layout
        fig.update_layout(
            title=f'{clear_text}',
            xaxis_title='Месяц',
            yaxis_title='')
        return fig

    def fig_gr_pf_gr_mes(self, spis):
        lbl_report = CQT.CustLabel(self.ui.lbl_sort_c_report)
        clear_text = lbl_report.get_user_data('clear_text', 'clear_text')
        # [['Месяц', 'План, н-см.', 'Отгрузка, т.', 'Факт, н-см.', 'Внеплан, н-см.', 'Сумм. Факт, н-см.']]
        month = [_[0] for _ in spis[1:]]
        # plan_tonn = [_[1] for _ in spis[1:]]
        otgruzka = [_[1] for _ in spis[1:]]
        plan_nned = [_[2] for _ in spis[1:]]
        fact_ns = [_[3] for _ in spis[1:]]
        vnepalan = [_[4] for _ in spis[1:]]
        summ_fact = [_[5] for _ in spis[1:]]
        pl_tabel =  [_[6] for _ in spis[1:]]
        fact_plan_from_vir_sotr = [_[7] for _ in spis[1:]]
        fact_pl_time_n_sm = [_[8] for _ in spis[1:]]
        fig = go.Figure()
        color = 'firebrick'
        type_line = 'solid'
        # '''"solid", "dot", "dash",
        #            "longdash", "dashdot", or "longdashdot"'''
        # fig.add_trace(go.Scatter(x=month, y=plan_tonn, name=spis[0][1],
        #                             line=dict(color='#1f77b4', width=4,
        #                                       dash=type_line), text=plan_tonn ,
        #                         textposition='top right',
        #                          textfont=dict(color='#1f77b4',size = 16),
        #                          mode='lines+text'))
        fig.add_trace(go.Scatter(x=month, y=otgruzka, name=spis[0][1],
                                 line=dict(color='#bfbf00', width=4,
                                           dash=type_line), text=otgruzka,
                                 textposition='top right',
                                 textfont=dict(color='#bfbf00', size=16),
                                 mode='lines+text'))
        fig.add_trace(go.Scatter(x=month, y=plan_nned, name=spis[0][2],
                                 line=dict(color='#E66761', width=4,
                                           dash=type_line), text=plan_nned,
                                 textposition='top right',
                                 textfont=dict(color='#bfbf00', size=16),
                                 mode='lines+text'))

        fig.add_trace(go.Scatter(x=month, y=fact_ns, name=spis[0][3],
                                 line=dict(color='#007f00', width=4,
                                           dash=type_line), text=fact_ns,
                                 textposition='top right',
                                 textfont=dict(color='#007f00', size=16),
                                 mode='lines+text'))

        fig.add_trace(go.Scatter(x=month, y=vnepalan, name=spis[0][4],
                                 line=dict(color='#ff0000', width=4,
                                           dash=type_line), text=vnepalan,
                                 textposition='top right',
                                 textfont=dict(color='#ff0000', size=16),
                                 mode='lines+text'))

        fig.add_trace(go.Scatter(x=month, y=summ_fact, name=spis[0][5],
                                 line=dict(color='#c6580f', width=4,
                                           dash=type_line), text=summ_fact,
                                 textposition='top right',
                                 textfont=dict(color='#c6580f', size=16),
                                 mode='lines+text'))
        fig.add_trace(go.Scatter(x=month, y=pl_tabel, name=spis[0][6],
                                 line=dict(color='#9999ff', width=4,
                                           dash=type_line), text=pl_tabel,
                                 textposition='top right',
                                 textfont=dict(color='#9999ff', size=16),
                                 mode='lines+text'))
        fig.add_trace(go.Scatter(x=month, y=fact_plan_from_vir_sotr, name=spis[0][7],
                                 line=dict(color='#b366ff', width=4,
                                           dash=type_line), text=fact_plan_from_vir_sotr,
                                 textposition='top right',
                                 textfont=dict(color='#b366ff', size=16),
                                 mode='lines+text'))
        fig.add_trace(go.Scatter(x=month, y=fact_pl_time_n_sm, name=spis[0][8],
                                 line=dict(color='#45161C', width=4,
                                           dash=type_line), text=fact_pl_time_n_sm,
                                 textposition='top right',
                                 textfont=dict(color='#45161C', size=16),
                                 mode='lines+text'))
        # Edit the layout
        fig.update_layout(
            title=f'{clear_text}',
            xaxis_title='Месяц',
            yaxis_title='')
        return fig

    def fig_gr_vnepl_rab(self, spis, napravl=''):
        lbl_report = CQT.CustLabel(self.ui.lbl_sort_c_report)
        clear_text = lbl_report.get_user_data('clear_text', 'clear_text')
        gp = check_import_modyle('gant_ploty')
        if gp is None:
            import gant_ploty as gp
        # ['Месяц', 'Внеплан, н-см.', 'Сумм св_швов, м.', 'Брак производственный', 'Ошибка нормирования и технологии', 'Доработка КД', 'Обучение', 'Работы на внешней площадке', 'Ошибка планирования нарядов', 'Отсутвие заказа на производство', 'Доработка оборудования(исправление чужого брака)', 'Цеховая оснастка', 'Простой']
        month = [_[0] for _ in spis[1:]]
        DICT_FORM = {'Месяц': ["", " "],
                     'Внеплан сумма, н-см./чел.': ["#C80E09", "solid"],
                     'Сумм св_швов, м.': ["#bfbf00", "longdashdot"],
                     'План, н-см./чел.': ["#3CB93D", "solid"],
                     'Брак производственный': ["#C15911", "solid"],
                     'Ошибка нормирования и технологии': ["#599f21", "dash"],
                     'Доработка КД': ["#5D14F0", "dash"],
                     'Обучение': ["#BC4890", "dash"],
                     'Работы на внешней площадке': ["#0DD6F7", "dot"],
                     'Ошибка планирования нарядов': ["#766d0b", "dot"],
                     'Отсутвие заказа на производство': ["#7BA85C", "dot"],
                     'Исправление чужого брака': ["#C8A2C8", "solid"],
                     'Цеховая оснастка(для нужд цеха)': ["#A06468", "dash"],
                     'Простой': ["#293133", "dot"],
                     'Некомплект': ["#766d0b", "dot"],
                     'Выход из строя оборудования': ["#002fa7", "dot"],
                     'Ожидание ОТК': ["#3EB489", "dot"],
                     'ПХД': ["#B0E0E6", "dot"],
                     '': ["#689B9C", "longdash"],
                     'Дорезка': ["#29AB87", "longdash"],
                     'Дорезка_брак(гибка)': ["#6E5160", "longdash"],
                     'Дорезка_брак(резка)': ["#FFB300", "longdash"],
                     'Дорезка_брак(сборка)': ["#FF8E0D", "longdash"],
                     'Дорезка_вырезали из другой толщины': ["#9F8200", "longdash"],
                     'Дорезка_вырезали по неактуальным чертежам': ["#2271B3", "longdash"],
                     'Дорезка_изменение кд': ["#EF98AA", "longdash"],
                     'Дорезка_неверная заявка на дорезку': ["#75151E", "longdash"],
                     'Дорезка_неверное csv': ["#308446", "longdash"],
                     'Дорезка_технологические доработки': ["#CA3767", "longdash"],
                     'Дорезка_утеря на заготовительном': ["#FBCEB1", "longdash"],
                     'Дорезка_утеря на сборке': ["#304B26", "longdash"],
                     'Дорезка_утеря на складе либо при перемещении': ["#42AAFF", "longdash"],
                     'Испытания': ["#141613", "solid"],
                     'Покрытие': ["#696969", "solid"],
                     'Доработка(без дорезки)': ["#689B9C", "dot"],
                     'Доработка_брак(гибка)': ['#5D9B9B', "dot"],
                     'Доработка_брак(резка)': ['#9370D8', "dot"],
                     'Доработка_брак(сборка)': ['#87CEEB', "dot"],
                     'Доработка_вырезали по неактуальным чертежам': ['#46394B', "dot"],
                     'Доработка_изменение кд': ['#C6DF90', 'dot'],
                     'Доработка_неверная заявка на дорезку': ['#6A5D4D', "dot"],
                     'Доработка_неверное csv': ['#252850', "dot"],
                     'Доработка_технологические доработки': ['#252850', "dot"],
                     'Доработка_обучение': ['#F984E5', "dot"],
                     'Доработка_работы на внешней площадке': ['#FF9966', "dot"],
                     'Доработка_цеховая оснастка(для нужд цеха)': ['#F9DFCF', "dot"],
                     'Доработка_выход из строя оборудования': ['#9E9764', "dot"],
                     }

        fig = go.Figure()
        color = 'firebrick'
        type_line = 'solid'
        # '''"solid", "dot", "dash",
        #            "longdash", "dashdot", or "longdashdot"'''
        for column in range(1, len(spis[0])):
            print(spis[0][column])
            color = color = 'firebrick'
            type_line = 'solid'
            try:
                color = DICT_FORM[spis[0][column]][0]
                type_line = DICT_FORM[spis[0][column]][1]
            except:
                pass
            fig.add_trace(go.Scatter(x=month, y=[_[column] for _ in spis[1:]], name=spis[0][column],
                                     line=dict(color=color, width=4,
                                               dash=type_line), text=[_[column] for _ in spis[1:]],
                                     textposition='top right',
                                     textfont=dict(color=color, size=14),
                                     mode='lines+text'))

        # Edit the layout
        fig.update_layout(
            title=f'{clear_text}. {napravl}',
            xaxis_title='Месяц',
            yaxis_title='')
        return fig
    lbl_report = CQT.CustLabel(self.ui.lbl_sort_c_report)
    report_name = lbl_report.get_user_data()
    report_clear_text = lbl_report.get_user_data('clear_text','clear_text')

    if report_name == 'sequence_steps_order_process':
        if args == None or len(args) == 0:
            return
        fig = fig_stage_lifecycle_stacked(self, args[0])
        load_browser(self)
        CQT.output_gant(self, fig, self.browser, report_clear_text + '_' + self.ui.cmb_addit_sort_c_report.currentText())

    if report_name == 'employee_productivity_dynamics':
        if args == None or len(args) == 0:
            return
        fig = fig_gr_dinam_proizv(self, args[0])
        load_browser(self)
        CQT.output_gant(self, fig, self.browser, report_clear_text + '_' + self.ui.cmb_addit_sort_c_report.currentText())

    if report_name == 'unplanned_work_by_direction':
        if args == None or len(args) == 0:
            return
        fig = fig_gr_vnepl_rab(self, args[0], args[-1])
        load_browser(self)
        CQT.output_gant(self, fig, self.browser, report_clear_text + '_' + self.ui.cmb_podrazdelenie.currentText())

    if report_name == 'monthly_plan_fact_schedule':
        if args == None or len(args) == 0:
            return
        fig = fig_gr_pf_gr_mes(self, args[0])
        load_browser(self)
        CQT.output_gant(self, fig, self.browser, report_clear_text + '_' + self.ui.cmb_podrazdelenie.currentText())

    if report_name == 'assembly_productivity_schedule':
        if args == None or len(args) == 0:
            return
        fig = fig_gr_ud_prt_cex(self, args[0])
        load_browser(self)
        CQT.output_gant(self, fig, self.browser, report_clear_text + '_' + self.ui.cmb_podrazdelenie.currentText())

    if report_name == 'time_norm_comparison_by_direction':
        if args == None or len(args) == 0:
            return
        data_list = args[0]
        dict_color = CSQ.custom_request_c(self.db_kplan,
                                          f"""SELECT "napravlenie"."Цвет" , "napravlenie"."name" FROM "napravlenie"; """,
                                          rez_dict=True)
        dict_color = F.deploy_dict_c(dict_color, 'name')
        fig = fig_sravn_norm_vr_po_napr(self, data_list, dict_color)
        load_browser(self)
        CQT.output_gant(self, fig, self.browser, report_clear_text + '_' + self.ui.cmb_podrazdelenie.currentText())

    if report_name == 'remarks_dynamics':
        if args == None or len(args) == 0:
            return
        dict_podrs = F.deploy_dict_c(F.list_of_lists_to_list_of_dicts(F.dict_of_dicts_to_list_of_lists(self.DICT_RC)),'empl_Подразделение')
        title = report_clear_text
        labels_cod_wet = [_ for _ in args[0][0].keys() if _ != 'month']
        colors = ['rgb(67,67,67)', 'rgb(115,115,115)', 'rgb(49,130,189)', 'rgb(189,189,189)']
        colors = []
        for podr in args[0][0].keys():
            if podr != 'month':
                color = 'rgb(67,67,67)'
                podr_kod = podr
                if "(" in podr:
                    podr_kod = podr.split("(")[0]
                if podr_kod in dict_podrs: 
                    color = f'rgb({dict_podrs[podr_kod]["Цвет"]})'
                colors.append(color)

        x_data = [[_['month'] for _ in args[0]] for line in range(len(labels_cod_wet))]
        y_data_wet = [[line[pd] for line in args[0]] for pd in labels_cod_wet]

        filtr_rate = 5
        y_data = []
        labels_cod = []
        for i in range(len(y_data_wet)):
            fl_del = True
            for j in range(len(y_data_wet[i])):
                if y_data_wet[i][j] > filtr_rate:
                    fl_del = False
                    break
            if not fl_del:
                y_data.append(y_data_wet[i])
                labels_cod.append(labels_cod_wet[i])

        labels = labels_cod
        
        fig = go.Figure()

        # '''"solid", "dot", "dash",
        #            "longdash", "dashdot", or "longdashdot"'''

        for i in range(0, len(labels)):
            type_line = 'solid'
            if "_" in labels[i]:
                type_line = 'dot'
            fig.add_trace(go.Scatter(x=x_data[i], y=y_data[i], mode='lines+text',
                                     name=labels[i],
                                     line=dict(color=colors[i], width=3, dash=type_line),
                                     text=y_data[i], textposition='top right',
                                     textfont=dict(color=colors[i], size=12),
                                     connectgaps=True))
            """
            # endpoints
            fig.add_trace(go.Scatter(
                x=[x_data[i][0], x_data[i][-1]],
                y=[y_data[i][0], y_data[i][-1]],
                mode='markers',
                marker=dict(color=colors[i], size=mode_size[i])
            ))"""

            fig.update_layout(
                xaxis=dict(
                    showline=True,
                    showgrid=False,
                    showticklabels=True,
                    linecolor='rgb(204, 204, 204)',
                    linewidth=2,
                    ticks='outside',
                    tickfont=dict(
                        family='Arial',
                        size=12,
                        color='rgb(82, 82, 82)',
                    ),
                ),
                yaxis=dict(
                    showgrid=False,
                    zeroline=False,
                    showline=False,
                    showticklabels=False,
                ),
                autosize=True,

                showlegend=True,
                plot_bgcolor='white'
            )

        annotations = []
        i = 1
        # Adding labels
        for y_trace, label, color in zip(y_data, labels, colors):
            # labeling the left_side of the plot
            """if label != '':
                i +=1
                annotations.append(dict(xref='paper', x=0.05, y=y_trace[0] + (i*0.5),
                                        xanchor='right', yanchor='middle',
                                        text=label + ' {}%'.format(y_trace[0]),
                                        font=dict(family='Arial',
                                                  size=8),
                                        showarrow=False))
            # labeling the right_side of the plot
            annotations.append(dict(xref='paper', x=0.95, y=y_trace[-1],
                                    xanchor='left', yanchor='middle',
                                    text='{}%'.format(y_trace[-1]),
                                    font=dict(family='Arial',
                                              size=10),
                                    showarrow=False))"""
        # Title
        annotations.append(dict(xref='paper', yref='paper', x=0.5, y=1.05,
                                xanchor='center', yanchor='bottom',
                                text='Замечания в динамике',
                                font=dict(family='Arial',
                                          size=18,
                                          color='rgb(37,37,37)'),
                                showarrow=False))
        # Source
        annotations.append(dict(xref='paper', yref='paper', x=0.5, y=-0.1,
                                xanchor='center', yanchor='top',
                                text='Источник: журнал замечаний',
                                font=dict(family='Arial',
                                          size=12,
                                          color='rgb(150,150,150)'),
                                showarrow=False))

        fig.update_layout(annotations=annotations)
        CQT.output_gant(self, fig, self.browser, report_clear_text + '_' + self.ui.cmb_podrazdelenie.currentText())

    if report_name == 'remarks_log':
        if args == None or len(args) == 0:
            return
        data_list = args[0]
        data_dict = F.list_to_dict(data_list[:-2])

        dict_tmp = dict()
        tmp_kod_sort_c_vp = copy.deepcopy(self.DICT_KOD_VP)
        for key in tmp_kod_sort_c_vp:
            tmp_kod_sort_c_vp[key] = 0
        tmp_kod_sort_c = copy.deepcopy(self.DICT_KOD_ZAM)
        for key in tmp_kod_sort_c:
            tmp_kod_sort_c[key] = copy.deepcopy(tmp_kod_sort_c_vp)

        for zam in data_dict:
            if zam['Виновное_подразделение'] not in dict_tmp:
                dict_tmp[zam['Виновное_подразделение']] = copy.deepcopy(tmp_kod_sort_c)

        for zam in data_dict:
            try:
                dict_tmp[zam['Виновное_подразделение']][zam['Код_замечания']][zam['Код_вп']] += 1
            except:
                print(f'ОШибка {zam}')
        # START(По задаче 100054795 ) 28.05.2025

        data = []
        for podr in dict_tmp:
            for kod in dict_tmp[podr]:
                for kod_vp in dict_tmp[podr][kod]:
                    data.append({
                        'podr': podr,
                        'kod_vp': kod_vp,
                        'kod': kod,
                        'list_zam_count': dict_tmp[podr][kod][kod_vp]
                    })
        # df = pd.DataFrame(
        #     dict(podr=list_podr, kod=list_kod, kod_vp=list_kod_vp, число_замечаний=list_zam_count)
        # )
        # print(df)
        # fig = px.sunburst(df, path=['podr', 'kod', 'kod_vp'], values='число_замечаний',
        #                   title='Диаграмма замечаний за пероид')
        labels = []
        parents = []
        values = []
        colors = []
        for entry in data:
            podr_color = '122,122,122'
            for item in self.DICT_PODR_RC.values():
                if item['Сокр_наим_СТО'] == entry["podr"]:
                    podr_color = item['Цвет']
                    break
            # 1 кольцо(подр)
            if entry["podr"] not in labels:
                labels.append(entry["podr"])
                parents.append("")
                values.append(sum(e["list_zam_count"] for e in data if e["podr"] == entry["podr"]))
                colors.append(f'rgb({podr_color})')
            # 2 кольцо(замечание)
            podr_kod = f"{entry['podr']}-{entry['kod']}"
            if podr_kod not in labels:
                labels.append(podr_kod)
                parents.append(entry["podr"])
                values.append(
                    sum(e["list_zam_count"] for e in data if e["podr"] == entry["podr"] and e["kod"] == entry["kod"]))
                colors.append(f'rgb({podr_color})')
            # 3 кольцо(код_вп)
            kod_kodvp = f"{podr_kod}-{entry['kod_vp']}"
            if kod_kodvp not in labels:
                labels.append(kod_kodvp)
                parents.append(podr_kod)
                values.append(entry["list_zam_count"])
                colors.append(f'rgb({podr_color})')
        fig = go.Figure(go.Sunburst(
            labels=labels,
            parents=parents,
            values=values,
            branchvalues="total",
            marker=dict(colors=colors)

        ))

        fig.update_layout(
            title="Диаграмма замечаний за пероид",
            margin=dict(t=30, l=0, r=0, b=0),
        )
        # STOP(По задаче 100054795 ) 28.05.2025
        CQT.output_gant(self, fig, self.browser, report_clear_text + '_' + self.ui.cmb_podrazdelenie.currentText())


@CQT.onerror
def calendar_select(self:mywindow, *args):
    if not len(args):
        return 
    type_date = args[0]
    kon = self.ui.le_end_of_period.text()
    if not F.is_date(kon):
        return
    if len(type_date)>1:
        if type_date.startswith('p'):
            kon = F.datetostr(F.add_months(F.strtodate(kon), -1))
            type_date = type_date[1:]
        if type_date.startswith('n'):
            kon = F.datetostr(F.add_months(F.strtodate(kon), +1))
            type_date = type_date[1:]
    start, end = F.start_end_dates_c(kon, "%Y-%m-%d %H:%M:%S", type_date, "%Y-%m-%d")
    self.ui.le_start_of_period.setText(start + " 00:00:00")
    self.ui.le_end_of_period.setText(end + " 23:59:59")


@CQT.onerror
def btn_select_dates(self, *args):
    succ, dates = CQT.get_data_dialog_choose(self,'Выберите даты',range_dates=True)
    if not succ:
        return
    calendar_click(self, dates["date_from"],dates["date_to"])

@CQT.onerror
def calendar_click(self, date_start:datetime.datetime=None, date_end:datetime.datetime = None, *args):

    start_mode = False
    end_mode = False

    if date_start is None and date_end is None:
        data = self.ui.calendarWidget.selectedDate()
        data_dt = QtCore.QDate.toPyDate(data)
        if self.ui.rbut_start_of_per.isChecked():
            start_mode = True
            date_start = data_dt
        if self.ui.rbut_end_of_period.isChecked():
            end_mode = True
            date_end = data_dt
    else:
        if date_start:
            start_mode = True
        if date_end:
            end_mode = True
    lbl_report = CQT.CustLabel(self.ui.lbl_sort_c_report)
    name_report = lbl_report.get_user_data()
    if start_mode:
        self.ui.le_start_of_period.setText(F.datetostr(date_start, "%Y-%m-%d 00:00:00"))
        if name_report == 'competency_matrix':
            konec = F.start_end_dates_c(date=self.ui.le_start_of_period.text(), vid='d')[1]
            self.ui.le_end_of_period.setText(konec)
        if name_report == 'labor_costs':
            konec = F.start_end_dates_c(date=self.ui.le_start_of_period.text(), vid='d')[1]
            self.ui.le_end_of_period.setText(konec)
        if name_report == 'monthly_employee_output_report':
            konec = F.start_end_dates_c(date=self.ui.le_start_of_period.text(), vid='m')[1]
            self.ui.le_end_of_period.setText(konec)

    if end_mode:
        self.ui.le_end_of_period.setText(F.datetostr(date_end, "%Y-%m-%d 23:59:59"))
        if name_report == 'competency_matrix':
            nach = F.start_end_dates_c(date=self.ui.le_end_of_period.text(), vid='d')[0]
            self.ui.le_start_of_period.setText(nach)
        if name_report == 'labor_costs':
            nach = F.start_end_dates_c(date=self.ui.le_end_of_period.text(), vid='d')[0]
            self.ui.le_start_of_period.setText(nach)
        if name_report == 'monthly_employee_output_report':
            nach = F.start_end_dates_c(date=self.ui.le_end_of_period.text(), vid='m')[0]
            self.ui.le_start_of_period.setText(nach)

    if name_report == 'project_report' :
        self.ui.le_start_of_period.setText(F.datetostr(date_start, "%Y-%m-%d 00:00:00"))
        self.ui.le_end_of_period.setText(F.datetostr(date_end, "%Y-%m-%d 23:59:59"))
        years  = range(F.strtodate(self.ui.le_start_of_period.text()).year, F.strtodate(self.ui.le_end_of_period.text()).year+1)
        get_list_py_by_year(self,years)


@CQT.onerror
def podrazdel_etapi(self, *args):
    self.ui.cmb_podrazdelenie.clear()
    self.ui.cmb_podrazdelenie.addItem('')
    set_etapi = set()
    for key in self.DICT_ETAPI.keys():
        set_etapi.add(self.DICT_ETAPI[key])
    list_etapi = list(set_etapi)
    list_etapi.sort()
    for etap in list_etapi:
        self.ui.cmb_podrazdelenie.addItem(etap)


@CQT.onerror
def emploee(self, *args):
    self.ui.cmb_podrazdelenie.setDisabled(False)
    self.ui.cmb_podrazdelenie.clear()
    self.ui.cmb_podrazdelenie.addItem('')
    spis = set()
    for empl in self.DICT_EMPLOEE_RC.keys():
        spis.add(empl)
    spis = sorted(list(spis))
    for empl in spis:
        self.ui.cmb_podrazdelenie.addItem(empl)


@CQT.onerror
def fill_podrazd_by_empl_full(self):
    self.ui.cmb_podrazdelenie.setEnabled(True)
    self.ui.cmb_podrazdelenie.clear()
    company = self.place.Имя
    list_podr = list(set([_['Подразделение'] for _ in self.DICT_EMPLOEE_FULL_WITH_DEL.values() if
                          len(_['Подразделение']) > 2 and _['Компания'] == company and
                          _['Подразделение'] in self.DICT_PODR_RC]))
    list_podr.sort()
    list_colors = []
    list_tooltip = []
    list_data = []
    for podr in list_podr:
        clr = ''
        tooltip = ''
        if podr in self.DICT_PODR_RC:
            clr = self.DICT_PODR_RC[podr]['Цвет']
            tooltip = self.DICT_PODR_RC[podr]['Код']
        list_colors.append(F.align_colors(clr,',',sep_out=','))
        list_tooltip.append(tooltip)
        list_data.append(tooltip)
    CQT.fill_list_combobx(self, self.ui.cmb_podrazdelenie, list_podr, list_colors, list_tooltip, ',',
                          first_void=True,list_data=list_data)

@CQT.onerror
def podrazdel_none(self, *args):
    self.ui.cmb_podrazdelenie.clear()
    self.ui.cmb_podrazdelenie.addItem('-')
    self.ui.cmb_podrazdelenie.setDisabled(True)

@CQT.onerror
def date_none(self, *args):
    self.ui.le_end_of_period.clear()

    self.ui.le_end_of_period.setDisabled(True)
    self.ui.le_start_of_period.clear()
    self.ui.le_start_of_period.setDisabled(True)


@CQT.onerror
def podrazdel_list(self, list_vals: list, *args):
    self.ui.cmb_podrazdelenie.setDisabled(False)
    self.ui.cmb_podrazdelenie.clear()
    self.ui.cmb_podrazdelenie.addItem('')
    self.ui.cmb_podrazdelenie.addItems(list_vals)


@CQT.onerror
def podrazdel_kod(self, *args):
    self.ui.cmb_podrazdelenie.setDisabled(False)
    self.ui.cmb_podrazdelenie.clear()
    self.ui.cmb_podrazdelenie.addItem('')
    custom_request_c = f'''SELECT * FROM "rab_c";'''
    spis_cexov = CSQ.custom_request_c(self.bd_users, custom_request_c, hat_c=False)
    for cex in spis_cexov:
        if cex[0][-2:] == '00':
            self.ui.cmb_podrazdelenie.addItem(f'{cex[0]}|{cex[1]}({cex[2]})')

@CQT.onerror
def podrazdel_from_dolgn_etap(self, *args):
    self.ui.cmb_podrazdelenie.setDisabled(False)
    self.ui.cmb_podrazdelenie.clear()
    self.ui.cmb_podrazdelenie.addItem('')
    custom_request_c = f'''
        SELECT 
            DISTINCT "Подразделение" 
        FROM "dolgn_etap" 
        WHERE "Производство" = '{self.USER_CONFIG.Organization['Значение']}' 
        ORDER BY "Подразделение";'''
    spis_cexov = CSQ.custom_request_c(self.bd_naryad, custom_request_c,one_column=True,hat_c=False)
    self.ui.cmb_podrazdelenie.addItems(spis_cexov)

@CQT.onerror
def plan_rabot(self, nach, konec, podrazd, *args):
    return []
    #modifiers = QApplication.keyboardModifiers()
    #delete_cash_plan = False
    #if modifiers == QtCore.Qt.ShiftModifier:
    #    delete_cash_plan = True
    #    print('delete_cash_plan = True')
    #plan_full_spis = PL.load_plan(self, delete_cash_plan)
    #plan = self.generate_list_plan(plan_full_spis)
    #if plan == None:
    #    return
    #rez = [plan[0]]
    #nk_nachalo = plan[0].index('Начало')
    #for item in plan[1:]:
    #    # print(item)
    #    if F.strtodate(item[nk_nachalo][:19]) >= F.strtodate(nach) and F.strtodate(item[nk_nachalo][:19]) < F.strtodate(
    #            konec):
    #        rez.append(item)
    #rez.append(['' for _ in rez[0]])
    #rez.append(['' for _ in rez[0]])
    #return rez


def svar_vir(self, data_nach, data_kon):
    return


@CQT.onerror
def ready_procent(self):
    ''' строки формируются списками, нулевая строка- заголовки
    '''

    def get_max_time_order(orders):
        # получить максимальное время по нарядам
        max_time_orders = {}
        for order in orders:
            current_order = max_time_orders.get(order[0])
            if current_order:
                if current_order < order[1]:
                    max_time_orders[order[0]] = order[1]
            else:
                max_time_orders[order[0]] = order[1]
        return max_time_orders

    def get_full_time(orders):
        res = 0
        for time in orders.values():
            res += time
        return round(res / 60, 1)  # перевод часы в минуты

    def get_order_project_time(pu, get_current_month=False):
        # получение времени работы по нарядам
        if get_current_month:
            query = f"""SELECT "jurnal"."Номер_наряда", "jurnal"."Подытог" FROM jurnal 
                        INNER JOIN naryad ON "jurnal"."Номер_наряда" = "naryad"."Пномер" 
                        INNER JOIN mk ON naryad."Номер_мк" = mk."Пномер" WHERE mk."Номер_заказа" = '{pu}' AND naryad."РЦ_наряд" IN ('0101') """  # AND (MONTH(naryad.Дата) = MONTH(CURRENT_DATE()) AND YEAR(naryad.Дата) = YEAR(CURRENT_DATE()))
        else:
            query = f"""SELECT "jurnal"."Номер_наряда", "jurnal"."Подытог" FROM jurnal 
                        INNER JOIN naryad ON "jurnal"."Номер_наряда" = "naryad"."Пномер" 
                        INNER JOIN mk ON naryad."Номер_мк" = mk."Пномер" WHERE mk."Номер_заказа" = '{pu}' """

        summ_time = CSQ.custom_request_c(self.bd_naryad, query, hat_c=False, rez_dict=False)
        orders = get_max_time_order(summ_time)
        orders_time = get_full_time(orders)
        return orders_time

    res = []
    DB_PATH = r'Z:\Data\бд_проекты\plans'
    CURRENT_MONTH = str(DT.now().month).zfill(2)
    CURRENT_YEAR = str(DT.now().year).zfill(4)
    DEST = f'{DB_PATH}{F.sep()}{CURRENT_MONTH}.{CURRENT_YEAR}.pickle'
    if not os.path.exists(DEST):
        CQT.msgbox('Планы не загружены в MES начальником ПДО')
        return None
    with open(DEST, 'rb') as file:
        month_plan = pickle.load(file)
    headers = ['Номер проекта', 'План покраска(ч)', 'План Лазерная резка(ч)', 'План мех обработка(ч)',
               'План сборочно-сварочных работ(ч)', 'Фактически отработанное время по МК(ч)',
               'общий % выполнения сборочно-сварочных работ', 'Плановое время сборочно-сварочных работ за месяц(ч)',
               'работы выполненные в текущем месяце']  # , 'Выполнено в текущем месяце'] # проект, время итого на сборку сварку, потреблено времени Х, осталось времени Y
    res.append(headers)
    for pu, details in month_plan.items():
        row = []
        row.append(pu)
        w1 = details.get('Покраска, час')
        row.append(round(w1, 1) if w1 else '')

        w1 = details.get('Лазерная резка,час')
        row.append(round(w1, 1) if w1 else '')

        w1 = details.get('Мех обработка, час')
        row.append(round(w1, 1) if w1 else '')

        plan_sb_sv = details.get('Сборочно сварочные работы (слесарные+вспомогательные), час')
        row.append(round(plan_sb_sv, 1) if w1 else '')

        current_time = get_order_project_time(pu)  # общее фактически отработтаное вреямя по нарядам
        row.append(current_time)

        if plan_sb_sv and current_time:
            row.append(round(100 * current_time / plan_sb_sv, 1))
        else:
            row.append('')

        w2 = details.get('Нормо часы за текущий период')
        row.append(w2 if w2 else '')

        current_month = get_order_project_time(pu, get_current_month=True)  # работы выполненные в текущем месяце
        row.append(current_month)

        res.append(row)

    return res


@CQT.onerror
def planfact_nar_s_vneplan(self: mywindow, nach, konec, podrazd=None, *args):
    lbl_report = CQT.CustLabel(self.ui.lbl_sort_c_report)
    clear_text = lbl_report.get_user_data('clear_text', 'clear_text')
    tbl = [['Заказ наряд на изделие ',
            'н/ч норматив',
            'н/ч факт',
            'Отклонение %',
            'Цех',
            'Тип',
            'Дата']]
    rez, list_vid_rab = get_plan_vneplan_data(self, nach, konec, vid='Все', etap='Все')
    for type_nar, etap_user, kat, time, item in list_vid_rab:  # etap_user, type_vneplan, add_time, item_zav_nar
        if time > 0:
            tbl.append([item['Пномер'], round(time / 60, 2),
                        round((F.valm(item['Фвремя']) + F.valm(item['Фвремя2'])) / 60, 2),
                        round(((F.valm(item['Фвремя']) + F.valm(item['Фвремя2'])) - time) / time * 100, 2),
                        "Сборочный цех Производства",
                        type_nar,
                        item['Подтвержд_вып_дата']])
    F.save_file(f'{clear_text}.txt', tbl)
    return tbl


@CQT.onerror
def analysis_vneplan_by_vid_rab(self: mywindow, nach, konec, podrazd=None, *args):
    DICT_REPLACE_VIDS = {
        '18549': 'Слесарно-сборочные работы 3 разряд',
        'Слесарно-сборочные работы': 'Слесарно-сборочные работы 3 разряд',
    }
    poki = CFG_o.place.poki
    DICT_KAT_VNEPL = F.deploy_dict_c(
        CSQ.custom_request_c(self.bd_naryad, f"""SELECT * FROM category_vnepl WHERE kod > 0 and poki = {poki}""",
                             rez_dict=True), 'value')
    RESP_PROF = CSQ.custom_request_c(
        self.bd_users,
        f'''
            SELECT * FROM "professions" 
            INNER JOIN "vid_rab_po_dolg" ON "vid_rab_po_dolg"."Вид_работ" = "professions"."вид_работ"
            INNER JOIN "group_vid_rab_for_plan" ON "group_vid_rab_for_plan"."name" = "vid_rab_po_dolg"."group_for_plan" 
            WHERE "group_vid_rab_for_plan"."composite" = 0'''
                                     , hat_c=False, rez_dict=True)
    DICT_PROF_ALL = F.deploy_dict_c(RESP_PROF, 'Вид_работ')
    DICT_PROF_ALL_BY_PROF_COD = F.deploy_dict_c(RESP_PROF, 'код')
    rez, list_vid_rab = get_plan_vneplan_data(self, nach, konec, vid='Все', etap='Все')

    list_group = list({_['Группы_для_отчетов'] for _ in DICT_PROF_ALL.values()})

    res_list = []
    set_mk = set()
    nar_pnoms = ', '.join(str(item['Пномер']) for _, _, _, _, item in list_vid_rab)
    response = CSQ.custom_request_c(self.bd_naryad, f'''SELECT 
       "jurnal"."Пномер",
       "jurnal"."Дата",
       "jurnal"."Штамп",
       "jurnal"."Номер_наряда",
       "jurnal"."ФИО",
       "jurnal"."Подытог",
       "jurnal"."Подытог_нормы",
       "jurnal"."Статус",
       "jurnal"."Примечание",
       "jurnal"."Ном_заверш",
       "jurnal"."Дата_выгрузки_ЕРП",
       "jurnal"."ФИО_выгрузки_ЕРП",
       "jurnal"."Файл_выгрузки_ЕРП",
       "jurnal"."Минут_выгружено_ЕРП",
       "jurnal"."base_ERP"
     
    FROM jurnal 
    INNER JOIN "naryad" ON naryad."Пномер" = "jurnal"."Номер_наряда"
    INNER JOIN "mk" ON mk."Пномер" = "naryad"."Номер_мк"
    INNER JOIN "plan" ON plan."Пномер" = "mk"."НомКплан" 
    WHERE "jurnal"."Номер_наряда" IN ({nar_pnoms}) 
    and plan.poki = {self.place.poki}''' , rez_dict=True, attach_dbs=self.db_kplan)
    journal_list = defaultdict(list)
    for item in response:
        journal_list[item['Номер_наряда']].append(item)

    dict_date_first_rabot = dict()
    
    for type_nar, etap, kat, time, item in list_vid_rab:
        if kat in DICT_KAT_VNEPL:
            if DICT_KAT_VNEPL[kat]['Коэффициент_наряда'] != 1:
                continue
        jurs = journal_list[item['Пномер']]
        jur_obj = CMS.Jurnal_nar(self.bd_naryad, item['Пномер'], list_dicts_jur=jurs)
        dict_prim = jur_obj.get_dict_primech()
        cex = ''
        if item['fio_jur_zav'] in self.DICT_EMPLOEE_FULL:
            cex = self.DICT_EMPLOEE_FULL[item['fio_jur_zav']]['Подразделение']
        vid_po_napr = ''
        if item['виды_по_напр'] in self.Data.DICT_VID_PO_NAPR:
            vid_po_napr = self.Data.DICT_VID_PO_NAPR[item['виды_по_напр']]['Имя']
            vid_po_napr_id = item['виды_по_напр']
        Фвремя = item['Фвремя']
        if item['fio_jur_zav'] == item['ФИО2']:
            Фвремя = item['Фвремя2']
        
        if int(item['Номер_мк']) not in dict_date_first_rabot:
            dict_date_first_rabot[int(item['Номер_мк'])] = item['Дата_журнал']
        
        tmp_dict = {'Дата_журнал_нач.\n/Дата нач.мк': item['Дата_журнал_нач.'],
                    'Дата_журнал_кон.\n/Дата зав.мк': item['Дата_журнал_кон.'],
                    'Этап': etap,
                    'Вид_по_напр': vid_po_napr,
                    'Вид_по_напр_id': vid_po_napr_id,
                    'Направление': item['Вид'],
                    'ПУ': item['Номер_заказа'],
                    'Номенклатура': item['Номенклатура'],
                    'Количество изд. в мк': item['Количество'],
                    'Тип': type_nar,
                    'Категория': kat,
                    'N кпл': item['НомКплан'],
                    'N Наряда': item['Пномер'],
                    'ФИО': item['fio_jur_zav'],
                    'N МК': item['Номер_мк'],
                    'Tвремя': time,
                    'Норма_времени': item['Норма_времени'],
                    'Фвремя': Фвремя,
                    'Дата_выгрузки_ЕРП':item['Дата_выгрузки_ЕРП'],
                    'ФИО_выгрузки_ЕРП':item['ФИО_выгрузки_ЕРП'],
                    'Минут_выгружено_ЕРП':item['Минут_выгружено_ЕРП'],
                    'base_ERP':item['base_ERP'],
                    'Примечание журнал': str(dict_prim),
                    'Примечание наряд': item['Примечание'],
                    'Подтвержд_вып_дата': item['Подтвержд_вып_дата'],
                    'Коэфф_сложности': item['Коэфф_сложности'],
                    'Цех': cex
                    }
        if item['Дата_завершения']:
            set_mk.add(item['Номер_мк'])
        for k in list_group:
            tmp_dict[k] = 0
        nar = CMS.Naryads(item)
        if kat in DICT_KAT_VNEPL:
            tmp_dict['Сборка+сварка'] += nar.Твремя

        for param in nar.params:
            vid_param = param['Виды_работ']
            if vid_param in DICT_REPLACE_VIDS:
                vid_param = DICT_REPLACE_VIDS[vid_param]
            if vid_param in DICT_PROF_ALL:
                group_tmp = DICT_PROF_ALL[vid_param]['Группы_для_отчетов']
                if group_tmp in tmp_dict:
                    if nar.count_users() > 0:
                        tmp_dict[group_tmp] += param['Опер_время'] / nar.count_users()
                else:
                    print(vid_param)
            else:
                print(f'if {vid_param} not in DICT_PROF_ALL')
        res_list.append(tmp_dict)
    self.analysis_vneplan_by_vid_rab_tmp_res_list = res_list

    mk_o = CMS.Marshrut_cards_list(set_mk,True)
    for mk in set_mk:
        mk = mk_o.marshrut_cards_dict[mk]
        if mk.res == None:
            continue
        kat = ''
        if mk.Тип_мк_Имя != 'Плановая':
            if mk.дорезки_мк_Причина != None and mk.дорезки_мк_Причина != '':
                kat = mk.дорезки_мк_Причина
            elif mk.тип_доработок_Имя != None and mk.тип_доработок_Имя != '':
                kat = mk.тип_доработок_Имя
            elif mk.тип_дорезок_Имя != None and mk.тип_дорезок_Имя != '':
                kat = mk.тип_доработок_Имя
        date_nach_mk = ''
        if mk.Пномер in dict_date_first_rabot:
            date_nach_mk = dict_date_first_rabot[mk.Пномер]
        tmp_dict = {'Дата_журнал_нач.\n/Дата нач.мк': date_nach_mk,
                    'Дата_журнал_кон.\n/Дата зав.мк': mk.Дата_завершения,
                    'Этап': '',
                    'Направление': mk.Вид,
                    'ПУ': mk.Номер_заказа,
                    'Номенклатура': mk.Номенклатура,
                    'Количество изд. в мк': mk.Количество,
                    'ФИО': "Неосвоенные цехом работы",
                    'Тип': mk.Тип_мк_Имя,
                    'Категория': kat,
                    'N кпл': mk.НомКплан,
                    'N Наряда': 0,
                    'N МК': mk.Пномер,
                    'Tвремя': 0,
                    'Подтвержд_вып_дата':''
                    }
        for k in list_group:
            tmp_dict[k] = 0

        for dse in mk.res:
            for oper in dse['Операции']:
                neosv = dse['Количество']
                if 'Закрыто,шт.' in oper:
                    neosv = dse['Количество'] - oper['Закрыто,шт.']
                if neosv <= 0:
                    continue
                if oper['Опер_профессия_код'] in DICT_PROF_ALL_BY_PROF_COD:
                    group_tmp = DICT_PROF_ALL_BY_PROF_COD[oper['Опер_профессия_код']]['Группы_для_отчетов']
                    if group_tmp in tmp_dict:
                        tmp_dict[group_tmp] -= (oper['Опер_Тпз'] + oper['Опер_Тшт_ед'] * neosv)
                    else:
                        print(group_tmp)
        res_list.append(tmp_dict)
    return res_list


@CQT.onerror
def analysis_effectiv_work_per_minute(self: mywindow, nach, konec, podrazd=None, *args):
    """
    1 Вычислить все МК, закрытые в периоде, разнести по ПУ и по месяцам
    2 все МК представить в виде трудовпо видам(ресурсная)
        2.1 отразить труды плановые и освоенные плановые
        2.2 отразить внеплановые МК с осваяемыми трудами
    3 по кадому месяцу из табеля ЕРП получить факт. присутствие по видам работ
    3 по каждому виду работ посчитать среднюю по месяцу (  план, осваяемый план, внеплан, присутствие по ЕРП)
    4 вывести таблицу, в минутах среднюю за месяц
        строки- виды работ
        колонки -(  план, осваяемый план, внеплан, присутствие по ЕРП) в минутах
    """

    def summ_dict_vid_rab(base_dict, add_dict, koef_downgrade=1):
        if koef_downgrade == 0:
            return base_dict
        for k, v in add_dict.items():
            if k in base_dict:
                base_dict[k] += v / koef_downgrade
            else:
                base_dict[k] = v / koef_downgrade
        return base_dict

    def calc_deviation_dicts_vid_rab(plan_dict, vneplan_dict):
        dict_deviation = dict()

        for k, v in plan_dict.items():
            if k not in dict_deviation:
                dict_deviation[k] = dict()
                dict_deviation[k]['План'] = 0
                dict_deviation[k]['Внеплан'] = 0
            dict_deviation[k]['План'] += v

        for k, v in vneplan_dict.items():
            if k not in dict_deviation:
                dict_deviation[k] = dict()
                dict_deviation[k]['План'] = 0
                dict_deviation[k]['Внеплан'] = 0
            dict_deviation[k]['Внеплан'] += v

        for k, v in dict_deviation.items():
            dict_deviation[k]['План'] = round(dict_deviation[k]['План'])
            dict_deviation[k]['Внеплан'] = round(dict_deviation[k]['Внеплан'])
            dict_deviation[k]['deviation_%'] = 0
            if v['План'] == 0 and v['Внеплан'] != 0:
                dict_deviation[k]['deviation_%'] = 100
            elif v['План'] == 0 and v['Внеплан'] == 0:
                dict_deviation[k]['deviation_%'] = 0
            else:
                dict_deviation[k]['deviation_%'] = round(v['Внеплан'] / v['План'] * 100, 2)
        return {k: v['deviation_%'] for k, v in dict_deviation.items()}

    name_file = F.put_po_umolch() + F.sep() + F.now("analysis_effectiv_work_per_minute_list_mk_%Y%m%d.pickle")
    if F.existence_file_c(name_file):
        list_mk = F.load_file_pickle(name_file)
    else:
        query = CSQ.SqlQuery(
            sqlite=f"""
                SELECT 
                mk.Пномер,
                mk.Дата,
                mk.Статус,
                mk.Номенклатура,
                mk.Номер_заказа,
                mk.Номер_проекта,
                mk.Вид,
                mk.Примечание,
                mk.Основание,
                mk.Прогресс,
                mk.Приоритет,
                mk.Направление,
                mk.Вес,
                mk.xml,
                mk.Количество,
                mk.Статус_ЧПУ,
                mk.Ресурсная,
                mk.Дата_завершения,
                mk.Коэф_парал,
                mk.Обеспечение,
                mk.Место,
                mk.Искл_план_рм,
                mk.Тип,
                mk.Ресурсная_дата,
                mk.ФИО,
                mk.НомКплан,
                mk.check_execute_opers,
                mk.Тип_доработки,
                mk.На_удал,
                
                дорезки_мк.Причина AS дорезки_мк_Причина,
                
                тип_дорезок.Имя AS тип_дорезок_Имя,
                тип_дорезок.Коэффициент_наряда AS тип_дорезок_Коэффициент_наряда,
                
                тип_доработок.Имя AS тип_доработок_Имя,
                тип_доработок.Коэффициент_наряда AS тип_доработок_Коэффициент_наряда,
                
                Тип_мк.Имя AS Тип_мк_Имя,
                Тип_мк.rgb AS Тип_мк_rgb

                 FROM mk LEFT JOIN дорезки_мк ON дорезки_мк.Номер_мк = mk.Пномер  
                LEFT JOIN тип_дорезок ON тип_дорезок.Пномер = дорезки_мк.Причина  
                LEFT JOIN тип_доработок ON тип_доработок.Пномер = mk.Тип_доработки 
                                LEFT JOIN Тип_мк ON Тип_мк.Пномер = mk.Тип            
                                WHERE mk.Дата_завершения != ""
            and datetime(mk.Дата_завершения) >= datetime("{nach}") and datetime(mk.Дата_завершения) < datetime("{konec}")
                   ;""",
            postgres=f"""
            SELECT 
                "mk"."Пномер",
                "mk"."Дата",
                "mk"."Статус",
                "mk"."Номенклатура",
                "mk"."Номер_заказа",
                "mk"."Номер_проекта",
                "mk"."Вид",
                "mk"."Примечание",
                "mk"."Основание",
                "mk"."Прогресс",
                "mk"."Приоритет",
                "mk"."Направление",
                "mk"."Вес",
                "mk"."xml",
                "mk"."Количество",
                "mk"."Статус_ЧПУ",
                "mk"."Ресурсная",
                "mk"."Дата_завершения",
                "mk"."Коэф_парал",
                "mk"."Обеспечение",
                "mk"."Место",
                "mk"."Искл_план_рм",
                "mk"."Тип",
                "mk"."Ресурсная_дата",
                "mk"."ФИО",
                "mk"."НомКплан",
                "mk"."check_execute_opers",
                "mk"."Тип_доработки",
                "mk"."На_удал",
                
                "дорезки_мк"."Причина" AS "дорезки_мк_Причина",
                
                "тип_дорезок"."Имя" AS "тип_дорезок_Имя",
                "тип_дорезок"."Коэффициент_наряда" AS "тип_дорезок_Коэффициент_наряда",
                
                "тип_доработок"."Имя" AS "тип_доработок_Имя",
                "тип_доработок"."Коэффициент_наряда" AS "тип_доработок_Коэффициент_наряда",
                
                "Тип_мк"."Имя" AS "Тип_мк_Имя",
                "Тип_мк"."rgb" AS "Тип_мк_rgb"

            FROM mk 
            LEFT JOIN "дорезки_мк" ON "дорезки_мк"."Номер_мк" = "mk"."Пномер"  
            LEFT JOIN "тип_дорезок" ON "тип_дорезок"."Пномер" = "дорезки_мк"."Причина"  
            LEFT JOIN "тип_доработок" ON "тип_доработок"."Пномер" = "mk"."Тип_доработки" 
            LEFT JOIN "Тип_мк" ON "Тип_мк"."Пномер" = "mk"."Тип"            
            WHERE mk.Дата_завершения != ''
                AND NULLIF(mk."Дата_завершения", '')::timestamp >= ('{nach}')::timestamp 
                AND NULLIF(mk."Дата_завершения", '')::timestamp < ('{konec}')::timestamp;""")
        list_mk = CSQ.custom_request_c(self.bd_naryad, query, rez_dict=True)
        F.save_file_pickle(name_file, list_mk)

    DICT_PROF_ALL = F.deploy_dict_c(CSQ.custom_request_c(
        self.bd_users,
        f'''
        SELECT * 
        FROM professions 
        INNER JOIN "vid_rab_po_dolg" ON "vid_rab_po_dolg"."Вид_работ" = "professions"."вид_работ"
        INNER JOIN "group_vid_rab_for_plan" ON "group_vid_rab_for_plan"."name" = "vid_rab_po_dolg"."group_for_plan" 
        WHERE "group_vid_rab_for_plan"."composite" = 0;'''
                                                         , hat_c=False, rez_dict=True), 'код')

    name_file = F.put_po_umolch() + F.sep() + F.now("analysis_effectiv_work_per_minute_dict_res_%Y%m%d.pickle")
    if F.existence_file_c(name_file):
        dict_res = F.load_file_pickle(name_file)
    else:
        list_nom_mk = [_['Пномер'] for _ in list_mk]
        list_res = CSQ.custom_request_c(self.db_resxml, f'''SELECT 
        "Номер_мк", data FROM res WHERE "Номер_мк" in ({CSQ.prepare_list_to_tuple(list_nom_mk)});''', rez_dict=True)
        dict_res = F.deploy_dict_c(list_res, 'Номер_мк')
        F.save_file_pickle(name_file, dict_res)

    dict_moth = dict()
    dict_moth_calc_ed = dict()

    for item in list_mk:
        mk = CMS.Marshrut_cards(0, self.bd_naryad, self.db_resxml, True, item, dict_res[item['Пномер']])

        nom_kpl = mk.НомКплан
        if nom_kpl not in dict_moth:
            dict_moth[nom_kpl] = {'Кол_во_план': 0,
                                  'План_рес_ед(мин.)': dict(),
                                  'План_освоено_ед(мин.)': dict(),
                                  'Внеплан_кол': dict(),
                                  'month': ''
                                  }

        month = mk.get_month_zaversh()

        if month not in dict_moth_calc_ed:
            dict_moth_calc_ed[month] = dict()
            dict_moth_calc_ed[month]['План_рес_ед(мин.)'] = dict()
            dict_moth_calc_ed[month]['План_освоено_ед(мин.)'] = dict()
            dict_moth_calc_ed[month]['Внеплан_ед(мин.)'] = dict()

        if mk.Тип_мк_Имя == 'Плановая':
            dict_moth[nom_kpl]['Кол_во_план'] += mk.count_izdeliy()
            dict_moth[nom_kpl]['План_рес_ед(мин.)'] = summ_dict_vid_rab(dict_moth[nom_kpl]['План_рес_ед(мин.)'],
                                                                        mk.get_dict_vid_rab(DICT_PROF_ALL))
            dict_moth[nom_kpl]['План_освоено_ед(мин.)'] = summ_dict_vid_rab(dict_moth[nom_kpl]['План_освоено_ед(мин.)'],
                                                                            mk.get_dict_vid_rab(DICT_PROF_ALL, True))
            dict_moth[nom_kpl]['month'] = month
        else:
            dict_moth[nom_kpl]['Внеплан_кол'] = summ_dict_vid_rab(dict_moth[nom_kpl]['Внеплан_кол'],
                                                                  mk.get_dict_vid_rab(DICT_PROF_ALL, True,
                                                                                      by_one_izd=False))

    for num_kpl in dict_moth.keys():
        if dict_moth[num_kpl]['Кол_во_план'] == 0:
            continue
        month = dict_moth[num_kpl]['month']
        dict_moth_calc_ed[month]['План_рес_ед(мин.)'] = summ_dict_vid_rab(dict_moth_calc_ed[month]['План_рес_ед(мин.)'],
                                                                          dict_moth[num_kpl]['План_рес_ед(мин.)'])
        dict_moth_calc_ed[month]['План_освоено_ед(мин.)'] = summ_dict_vid_rab(
            dict_moth_calc_ed[month]['План_освоено_ед(мин.)'], dict_moth[num_kpl]['План_освоено_ед(мин.)'])
        dict_moth_calc_ed[month]['Внеплан_ед(мин.)'] = summ_dict_vid_rab(dict_moth_calc_ed[month]['Внеплан_ед(мин.)'],
                                                                         dict_moth[num_kpl]['Внеплан_кол'],
                                                                         dict_moth[num_kpl]['Кол_во_план'])

    for month in dict_moth_calc_ed.keys():
        dict_moth_calc_ed[month]['Отклонение_в_%'] = calc_deviation_dicts_vid_rab(
            dict_moth_calc_ed[month]['План_рес_ед(мин.)'], dict_moth_calc_ed[month]['Внеплан_ед(мин.)'])
        dict_moth_calc_ed[month]['План_рес_ед(мин.)'] = {k: round(v) for k, v in
                                                         dict_moth_calc_ed[month]['План_рес_ед(мин.)'].items()}
        dict_moth_calc_ed[month]['План_освоено_ед(мин.)'] = {k: round(v) for k, v in
                                                             dict_moth_calc_ed[month]['План_освоено_ед(мин.)'].items()}
        dict_moth_calc_ed[month]['Внеплан_ед(мин.)'] = {k: round(v) for k, v in
                                                        dict_moth_calc_ed[month]['Внеплан_ед(мин.)'].items()}

    name_file = F.put_po_umolch() + F.sep() + F.now("result_analysis_effectiv_work_per_minute_%Y%m%d.json")
    F.write_json_c(dict_moth_calc_ed, name_file, False)
    print()
    list_of_dicts = []
    for month in dict_moth_calc_ed.keys():
        for type_data in dict_moth_calc_ed[month].keys():
            tmp = copy.deepcopy(dict_moth_calc_ed[month][type_data])
            tmp['Тип'] = type_data
            tmp['Месяц'] = month
            list_of_dicts.append(tmp)
    res = F.list_of_dicts_to_list_of_lists(list_of_dicts)
    res.append(['' for _ in res[0]])
    res.append(['' for _ in res[0]])
    return res


@CQT.onerror
def ready_procent_ver2(self, nach, konec, podrazd='010301', *args):
    ''' строки формируются списками, нулевая строка- заголовки
    '''
    query = f'''SELECT "naryad"."Номер_мк", "naryad"."Подтвержд_вып_дата" 
, "mk"."Номер_заказа" 
, "mk"."Номер_проекта" 
, "mk"."Вид" 
, "mk"."Вес" 
, "mk"."Номенклатура"  
, "Тип_мк"."Имя"  as Тип
, "naryad"."ФИО" 
, "naryad"."Фвремя" 
, "naryad"."ФИО2" 
, "naryad"."Фвремя2" 
, "naryad"."Твремя" 
, "naryad"."Операции" 
, "naryad"."Опер_время" 
 FROM naryad 
INNER JOIN mk ON "mk"."Пномер" = "naryad"."Номер_мк"
INNER JOIN "Тип_мк" ON "Тип_мк"."Пномер" = "mk"."Тип" 
WHERE "mk"."Статус" = 'Открыта';'''
    resp = CSQ.custom_request_c(self.bd_naryad, query, rez_dict=True)

    dict_mk = dict()
    for item in resp:
        list_opers = item['Операции'].split("|")
        list_time = item['Опер_время'].split("|")
        if item['Номер_мк'] not in dict_mk:
            dict_mk[item['Номер_мк']] = {
                'Номер_заказа': item['Номер_заказа'],
                'Номер_проекта': item['Номер_проекта'],
                'Вид': item['Вид'],
                'Вес': item['Вес'],
                'Номенклатура': item['Номенклатура'],
                'Тип': item['Тип'],
                'План': dict(),
                'Факт': dict(),
            }
        for i, oper in enumerate(list_opers):
            oper_name = oper.split("$")[-1]
            if oper_name not in self.DICT_OPER_FULL:
                continue
            etap = self.DICT_OPER_FULL[oper_name]['rc']
            time = list_time[i]
            if etap not in dict_mk[item['Номер_мк']]['План']:
                dict_mk[item['Номер_мк']]['План'][etap] = 0
                dict_mk[item['Номер_мк']]['Факт'][etap] = 0
            dict_mk[item['Номер_мк']]['Факт'][etap] += F.valm(time)

    for nom_mk in dict_mk:
        res = CMS.load_res(nom_mk)
        for dse in res:
            for oper in dse['Операции']:
                kod = oper['Опер_РЦ_код']
                time = oper['Опер_Тпз'] + oper['Опер_Тшт']
                if kod not in dict_mk[nom_mk]['План']:
                    dict_mk[nom_mk]['План'][kod] = 0
                    dict_mk[nom_mk]['Факт'][kod] = 0
                dict_mk[nom_mk]['План'][kod] += time

    res = [['Номер_МК', 'Номер_заказа', 'Номер_проекта', 'Вид', 'Номенклатура', 'Тип', 'Вес,кг*(с поправкой)',
            'Всего, н-см.', 'Освоено, н-см.', "Процент %", 'Вес_осталось,кг']]
    for nom_mk in dict_mk:
        plan = 0
        fact = 0
        for kod in dict_mk[nom_mk]['План']:
            if kod[:4] == podrazd[:4]:
                plan += dict_mk[nom_mk]['План'][kod]
        for kod in dict_mk[nom_mk]['Факт']:
            if kod[:4] == podrazd[:4]:
                fact += dict_mk[nom_mk]['Факт'][kod]
        if fact <= 0:
            continue
        proc = 0
        if plan > 0:
            proc = round(fact / plan * 100, 1)
        ves = round(F.valm(dict_mk[nom_mk]['Вес']) / 1.482, 1)
        ost = round((100 - proc) * ves / 100, 1)
        if ost < 0:
            ost = 0
        tmp = [nom_mk, dict_mk[nom_mk]['Номер_заказа'], dict_mk[nom_mk]['Номер_проекта'], dict_mk[nom_mk]['Вид']
            , dict_mk[nom_mk]['Номенклатура'], dict_mk[nom_mk]['Тип']
            , ves, round(plan / 480, 1), round(fact / 480, 1), proc, ost]
        res.append(tmp)

    res = F.sort_by_column_c(res, 'Процент %')
    res.append(['' for _ in res[0]])
    res.append(['' for _ in res[0]])
    return res


def sravn_nv_napr(self, data_nach, data_kon):
    query = CSQ.SqlQuery(
        sqlite=f"""SELECT DISTINCT naryad.Пномер, naryad.Дата, naryad.Твремя, naryad.Фвремя, naryad.Фвремя2, 
    naryad.ФИО, naryad.ФИО2, mk.Направление, naryad.Опер_время, naryad.Операции FROM naryad 
INNER JOIN mk ON mk.Пномер == naryad.Номер_мк
INNER JOIN jurnal ON jurnal.Номер_наряда = naryad.Пномер
WHERE naryad.Подтвержд_вып == 1 AND datetime(naryad.Дата) > datetime("{data_nach}") 
                and datetime(naryad.Дата) < datetime("{data_kon}") and mk.Направление != 'ПТ' and naryad.Внеплан = 0""",
        postgres=f"""SELECT DISTINCT "naryad"."Пномер", "naryad"."Дата", "naryad"."Твремя", "naryad"."Фвремя", "naryad"."Фвремя2", 
    "naryad"."ФИО", "naryad"."ФИО2", "mk"."Направление", "naryad"."Опер_время", "naryad"."Операции" FROM naryad 
INNER JOIN mk ON "mk"."Пномер" = "naryad"."Номер_мк"
INNER JOIN jurnal ON "jurnal"."Номер_наряда" = "naryad"."Пномер"
WHERE naryad."Подтвержд_вып" = 1 
    AND (naryad."Дата")::timestamp > ('{data_nach}')::timestamp 
    AND (naryad."Дата")::timestamp < ('{data_kon}')::timestamp 
    AND mk."Направление" != 'ПТ' 
    AND "naryad"."Внеплан" = 0;""")
    dict_rez = dict()
    responce = CSQ.custom_request_c(self.bd_naryad, query, rez_dict=True)
    set_napr = set()
    for item in responce:
        set_napr.add(item['Направление'])
    list_napr = sorted(list(set_napr))
    dict_shabl_napr = dict()

    for napr in list_napr:
        dict_shabl_napr[napr] = {'val_abs': 0, 'val': 0, 'count': 0}
    for item in responce:
        fl_add = True
        list_oper = [_.split("$")[-1] for _ in item['Операции'].split("|")]
        for oper in list_oper:
            if oper in self.DICT_OPER_FULL:
                if self.DICT_OPER_FULL[oper]['Вспомогат']:
                    fl_add = False
                    break
        if fl_add == False:
            continue
        month = F.datetostr(F.strtodate(item['Дата']), "%Y-%m")
        if month not in dict_rez:
            dict_rez[month] = copy.deepcopy(dict_shabl_napr)
        fvrem = F.valm(item['Фвремя']) + F.valm(item['Фвремя2'])
        tvrem = F.valm(item['Твремя']) * bool(item['ФИО']) + F.valm(item['Твремя']) * bool(item['ФИО2'])
        if fvrem == 0 or tvrem == 0:
            continue
        delta_abs = abs(tvrem - fvrem) / tvrem * 100
        delta = (tvrem - fvrem) / tvrem * 100
        if delta_abs < 400:
            dict_rez[month][item['Направление']]['val_abs'] += delta_abs
            dict_rez[month][item['Направление']]['val'] += delta
            dict_rez[month][item['Направление']]['count'] += 1
        else:
            print(f"{item['Пномер']} - abs {delta_abs}")
    rez = []
    for month in dict_rez.keys():
        tmp_line = {'Месяц': month}
        summ_napr = 0
        summ_napr_abs = 0
        count_summ_napr = 0
        for napr in dict_rez[month]:
            tmp_line[f'{napr}_абс'] = round(dict_rez[month][napr]['val_abs'] / dict_rez[month][napr]['count'])
            tmp_line[f'{napr}'] = round(dict_rez[month][napr]['val'] / dict_rez[month][napr]['count'])
            summ_napr += dict_rez[month][napr]['val'] / dict_rez[month][napr]['count']
            summ_napr_abs += dict_rez[month][napr]['val_abs'] / dict_rez[month][napr]['count']
            count_summ_napr += 1
        summ_napr = round(summ_napr / count_summ_napr)
        summ_napr_abs = round(summ_napr_abs / count_summ_napr)
        tmp_line[f'Среднее'] = summ_napr
        tmp_line[f'Среднее_абс'] = summ_napr_abs
        rez.append(tmp_line)
    rez = F.list_of_dicts_to_list_of_lists(rez)
    rez = F.sort_by_column_c(rez, "Месяц", date_time=True, date_format="%Y-%m")
    create_gant(self, rez)
    rez.append(['' for _ in rez[0]])
    rez.append(['' for _ in rez[0]])
    return rez


@CQT.onerror
def report_c_selector_2(self, nach, konec, vid, *args):
    text =f""" SELECT 
        napravlenie."name" as "Направление", 
        napravl_deyat."Псевдоним" as "Псевдоним", 
        пл_оуп."№проекта"  as "№ проекта", 
        знпр."№проекта"  as "Заказ на производство.№проекта", 
        знпр."№ERP"  as "Номер заказа на производство", 
        plan."Пномер" as "Номер КПЛ",
        plan."Дата_внесения" as "Дата внесения в МЕС",
        пл_заг."ПДата_нач_заг" as "Плановая дата начала заготовительного участка",
        пл_компл."ПДата_зав_комплект_упаковки" as "Плановая Дата завершения комплектации упаковки",
        пл_оуп."Дата_отгрузки_ПУ" as "Плановая Дата отгрузки ПУ",
        plan."Фдата_получения_КД" as "Фактическая дата получения КД",
        пл_сб."Прогноз_дата_зав_сб" as "Прогнозируемая дата завершения производства",
        plan."Позиция" as "Позиция",
        пл_оуп."Количество" as "Количество",
        пл_оуп."Номенклатура_ЕРП" as "Номенклатура ЕРП",
        пл_сб."Примечание_сб" as "Примечание сборочный участок",
        plan."Примечание" as "ПДО Примечание",
        пл_осил."Примечание" as "ПДО Заявки на закуп",
        plan."Статус" as "Статус",
        plan."Статус_норм" as "Статус норм",
        plan."МК" as "Плановая МК №"
    FROM plan 
    LEFT JOIN пл_оуп ON "пл_оуп"."НомПл" = "plan"."Пномер" 
    LEFT JOIN пл_заг ON "пл_заг"."НомПл" = "plan"."Пномер" 
    LEFT JOIN пл_компл ON "пл_компл"."НомПл" = "plan"."Пномер" 
    LEFT JOIN пл_сб ON "пл_сб"."НомПл" = "plan"."Пномер" 
    LEFT JOIN пл_осил ON "пл_осил"."НомПл" = "plan"."Пномер" 
    LEFT JOIN знпр ON "знпр"."s_num" = "пл_оуп"."Пномер_ЗП" 
    LEFT JOIN napravl_deyat ON "napravl_deyat"."Пномер" = "plan"."Направление_деятельности" 
    LEFT JOIN napravlenie ON "napravlenie"."Пномер" = "napravl_deyat"."Направление"   
    LEFT JOIN status_poz ON "status_poz"."Пномер" = "plan"."Статус"   
    
     WHERE "status_poz"."Имя" IN ('Резерв','Подготовка','Изготовление','Приостановлена','К производству'); """
    
    rez = CSQ.custom_request_c(self.db_kplan,text,rez_dict=True)
    return rez

@CQT.onerror
def report_c_selector(self, nach, konec, type_action, *args):

    list_zamech = CSQ.custom_request_c(self.bd_selector, '''SELECT * FROM "zamech";''', hat_c=True, rez_dict=True)
    hat_c = list(list_zamech[0].keys())
    block_add = []
    block_zakr = []
    block_nezakr = []
    block_plan = []
    block_prosrochka = []
    rez = []
    nach = F.strtodate(nach)
    konec = F.strtodate(konec)

    for item in list_zamech:
        d_vopr = F.strtodate(item['Дата_вопроса'], "%Y-%m-%d")
        d_plan = F.date_add_days(d_vopr, item['Дней_на_решение'], '', '')
        if item['Дата_решения'] == '':
            d_zaversh = ''
        else:
            d_zaversh = F.strtodate(item['Дата_решения'], "%Y-%m-%d")
        if d_vopr >= nach and d_vopr <= konec:
            block_add.append(item)
        if d_zaversh != '':
            if d_zaversh >= nach and d_zaversh <= konec:
                block_zakr.append(item)
        else:
            block_nezakr.append(item)
        if d_plan >= nach and d_plan <= konec:
            block_plan.append(item)

        if d_vopr >= nach and d_vopr <= konec:
            if item['Дата_решения'] == '':
                if d_plan < F.now(''):
                    block_prosrochka.append(item)
            else:
                if d_plan < d_zaversh:
                    block_prosrochka.append(item)

    if type_action == 'Добавлено':
        block_add = F.list_of_dicts_to_list_of_lists(block_add)
        return block_add
    if type_action == 'Закрыто':
        block_zakr = F.list_of_dicts_to_list_of_lists(block_zakr)
        return block_zakr
    if type_action == 'Не закрыто':
        block_nezakr = F.list_of_dicts_to_list_of_lists(block_nezakr)
        return block_nezakr
    if type_action == 'Все':
        list_zamech = F.list_of_dicts_to_list_of_lists(list_zamech)
        return list_zamech
    if type_action == 'По плану закрыть':
        block_plan = F.list_of_dicts_to_list_of_lists(block_plan)
        return block_plan
    if type_action == 'Просрочены':
        block_prosrochka = F.list_of_dicts_to_list_of_lists(block_prosrochka)
        return block_prosrochka
    return


@CQT.onerror
def tekush_raboty(self, podrazd, *args):
    # custom_request_c = f'''SELECT * FROM user_rc'''
    # rez = CSQ.custom_request_c(self.bd_users,custom_request_c,rez_dict=True)
    itog = [['ФИО', 'Раб.место', 'Смена', "Номер_проекта", "Номер_заказа", "Направление", "Номер_наряда",
             "Дата", "Примечание наярда", "Задание"]]
    con, cur = CSQ.connect_bd(self.bd_naryad)
    for user in self.DICT_EMPLOEE_RC.keys():
        fio = ' '.join(user.split()[:3])
        if self.DICT_EMPLOEE_RC[user][:4] == podrazd[:4]:
            custom_request_c = f'''
                SELECT 
                    '' as "ФИО",
                    '' as "РМ", 
                    '' as "Смена", 
                    mk."Номер_проекта", 
                    mk."Номер_заказа", 
                    mk."Направление", 
                    jurnal."Номер_наряда",
                    jurnal."Дата", 
                    naryad."Примечание", 
                    naryad."Задание" 
                FROM jurnal 
                INNER JOIN "naryad" ON "jurnal"."Номер_наряда" = "naryad"."Пномер" 
                INNER JOIN mk ON naryad."Номер_мк" = mk."Пномер" WHERE jurnal."ФИО" = '{fio}' AND
                    jurnal."Статус" = 'Начат' and jurnal."Подытог" = 0'''
            rez = CSQ.custom_request_c(self.bd_naryad, custom_request_c, hat_c=False, conn=con)
            if len(rez) != 0:
                rez[0][0] = fio
                rez[0][1] = f"{self.DICT_EMPLOEE_RM[user]['Пномер']}({self.DICT_EMPLOEE_RM[user]['Прозвище']})"
                rez[0][2] = f"{self.DICT_EMPLOEE_RM[user]['Смена']}"
                itog.append(rez[0])
            else:
                itog.append([fio, f"{self.DICT_EMPLOEE_RM[user]['Пномер']}({self.DICT_EMPLOEE_RM[user]['Прозвище']})",
                             f"{self.DICT_EMPLOEE_RM[user]['Смена']}", "", "", "", "", "", "",
                             ""])
    CSQ.close_bd(con)
    return itog


@CQT.onerror
def vneplan_rabot(self, data_nach, data_kon, *args):
    poki = USRCNF.Config.place.poki
    custom_request_c = CSQ.SqlQuery(
        sqlite=f"""SELECT mk.Номер_проекта, mk.Номер_заказа, mk.Направление,
                naryad.Твремя, jurnal.ФИО AS "ФИО_журнал", jurnal.Примечание AS "Примеч_журнал",  
                naryad.ФИО, naryad.Фвремя, naryad.ФИО2, 
                naryad.Фвремя2, naryad.Задание,naryad.Пномер as "Наряд_пномер",  naryad.Примечание AS "Примеч_наряд", 
                naryad.Номер_мк, naryad.Внеплан , category_vnepl.value FROM jurnal 
                INNER JOIN naryad ON jurnal.Номер_наряда == naryad.Пномер 
                INNER JOIN mk ON naryad.Номер_мк == mk.Пномер 
                INNER JOIN category_vnepl ON category_vnepl.kod == naryad.Категория_внепл AND category_vnepl.poki = {poki}
                WHERE jurnal.Статус == "Завершен" AND naryad.Внеплан != 0 AND datetime(jurnal.Дата) > datetime("{data_nach}") 
                and datetime(jurnal.Дата) < datetime("{data_kon}") """,
        postgres=f"""SELECT mk."Номер_проекта", mk."Номер_заказа", mk."Направление",
                naryad."Твремя", jurnal."ФИО" AS "ФИО_журнал", jurnal."Примечание" AS "Примеч_журнал",  
                naryad."ФИО", naryad."Фвремя", naryad."ФИО2", 
                naryad."Фвремя2", naryad."Задание",naryad."Пномер" as "Наряд_пномер",  naryad."Примечание" AS "Примеч_наряд", 
                naryad."Номер_мк", naryad."Внеплан" , category_vnepl.value FROM jurnal 
                INNER JOIN naryad ON jurnal."Номер_наряда" = naryad."Пномер" 
                INNER JOIN mk ON naryad."Номер_мк" = mk."Пномер" 
                INNER JOIN category_vnepl ON category_vnepl."kod" = naryad."Категория_внепл" AND category_vnepl.poki = {poki}
                WHERE jurnal."Статус" = 'Завершен' AND naryad."Внеплан" != 0 AND (jurnal."Дата")::timestamp > ('{data_nach}')::timestamp 
                and (jurnal."Дата")::timestamp < ('{data_kon}')::timestamp; """
    )
    rez_jur = CSQ.custom_request_c(self.bd_naryad, custom_request_c, hat_c=True)
    if rez_jur == []:
        CQT.msgbox('Пусто')
        return
    return rez_jur


@CQT.onerror
def jurnal_rabot(self, data_nach, data_kon, *args): #28.01.2026
    custom_request_c = CSQ.SqlQuery(
        sqlite=f"""
        SELECT                                  
            CASE WHEN знпр."№проекта" 
                IS NOT NULL 
                THEN знпр."№проекта" 
                ELSE mk."Номер_проекта" 
            END AS "Номер_проекта", 
            CASE WHEN знпр."№ERP" IS NOT NULL 
                THEN знпр."№ERP" 
                ELSE mk."Номер_заказа" 
            END AS "Номер_заказа", 
            jurnal."Дата" as "Дата_журнал", 
            jurnal."ФИО" AS "ФИО_журнал", 
            jurnal."ФИО" AS "Должность", 
            jurnal."Статус", 
            jurnal."Подытог", 
            jurnal."Подытог_нормы" as "Для трудозатрат",
            jurnal."Дата_выгрузки_ЕРП",
            jurnal."ФИО_выгрузки_ЕРП",
            jurnal."Минут_выгружено_ЕРП", 
            jurnal."Примечание" AS "Примеч_журнал", 
            naryad."Твремя", 
            naryad."Пномер" as "Наряд_пномер", 
            naryad."ФИО", 
            naryad."Фвремя", 
            naryad."ФИО2", 
            naryad."Фвремя2", 
            naryad."Задание", 
            naryad."Примечание" AS "Примеч_наряд", 
            naryad."Номер_мк", 
            коды_веплана_для_наряда.name AS "Внеплан"
        FROM jurnal 
        INNER JOIN naryad ON jurnal.Номер_наряда == naryad.Пномер 
        LEFT JOIN коды_веплана_для_наряда ON коды_веплана_для_наряда.code = naryad.Внеплан 
        INNER JOIN mk ON naryad.Номер_мк == mk.Пномер
        LEFT JOIN plan ON plan.Пномер = mk.НомКплан 
        LEFT JOIN пл_оуп ON пл_оуп.НомПл = mk.НомКплан
        LEFT JOIN знпр ON знпр.s_num = пл_оуп.Пномер_ЗП 
        WHERE коды_веплана_для_наряда.poki == {self.place.poki} and datetime(jurnal.Дата) > datetime("{data_nach}") 
            and datetime(jurnal.Дата) < datetime("{data_kon}") """,
        postgres=f"""
        SELECT                                  
            CASE WHEN знпр."№проекта" 
                IS NOT NULL 
                THEN знпр."№проекта" 
                ELSE mk."Номер_проекта" 
            END AS "Номер_проекта", 
            CASE WHEN знпр."№ERP" IS NOT NULL 
                THEN знпр."№ERP" 
                ELSE mk."Номер_заказа" 
            END AS "Номер_заказа", 
            jurnal."Дата" as "Дата_журнал", 
            jurnal."ФИО" AS "ФИО_журнал", 
            jurnal."ФИО" AS "Должность", 
            jurnal."Статус", 
            jurnal."Подытог", 
            jurnal."Подытог_нормы" as "Для трудозатрат",
            jurnal."Дата_выгрузки_ЕРП",
            jurnal."ФИО_выгрузки_ЕРП",
            jurnal."Минут_выгружено_ЕРП", 
            jurnal."Примечание" AS "Примеч_журнал", 
            naryad."Твремя", 
            naryad."Пномер" as "Наряд_пномер", 
            naryad."ФИО", 
            naryad."Фвремя", 
            naryad."ФИО2", 
            naryad."Фвремя2", 
            naryad."Задание", 
            naryad."Примечание" AS "Примеч_наряд", 
            naryad."Номер_мк", 
            коды_веплана_для_наряда.name AS "Внеплан"
        FROM jurnal 
        INNER JOIN naryad ON jurnal."Номер_наряда" = "naryad"."Пномер" 
        LEFT JOIN коды_веплана_для_наряда ON коды_веплана_для_наряда."code" = "naryad"."Внеплан" 
        INNER JOIN mk ON naryad."Номер_мк" = "mk"."Пномер"
        LEFT JOIN plan ON plan."Пномер" = "mk"."НомКплан" 
        LEFT JOIN пл_оуп ON пл_оуп."НомПл" = "mk"."НомКплан"
        LEFT JOIN знпр ON знпр."s_num" = "пл_оуп"."Пномер_ЗП" 
        WHERE коды_веплана_для_наряда.poki = {self.place.poki} and ("jurnal"."Дата")::timestamp > ('{data_nach}')::timestamp 
            and ("jurnal"."Дата")::timestamp < ('{data_kon}')::timestamp """
    )

    rez_jur = CSQ.custom_request_c(self.bd_naryad, custom_request_c, hat_c=True,attach_dbs=(self.db_kplan))
    if rez_jur == False:
        CQT.msgbox(f'Не удалось загрузить данные из БД, занята попробуй позже.')
        return
    nk_dolgn = F.num_col_by_name_in_hat_c(rez_jur, 'Должность')
    for i in range(1, len(rez_jur)):
        if rez_jur[i][nk_dolgn] in self.DICT_EMPLOEE:
            rez_jur[i][nk_dolgn] = self.DICT_EMPLOEE[rez_jur[i][nk_dolgn]]
        else:
            rez_jur[i][nk_dolgn] = 'Не найдено в БД'
    rez_summ = ['' for _ in rez_jur[0]]
    rez_jur.append(rez_summ)
    if rez_jur == []:
        CQT.msgbox('Пусто')
        return
    return rez_jur


@CQT.onerror
def plan_rabot_preload(self, nach, konec, podrazd):
    lbl_report = CQT.CustLabel(self.ui.lbl_sort_c_report)
    clear_text = lbl_report.get_user_data('clear_text', 'clear_text')
    gp = check_import_modyle('gant_ploty')
    if gp is None:
        import gant_ploty as gp
    list_tables = CSQ.get_list_of_tables_c(self.bd_users)
    max_date = 'mtdz_2000_06_01'
    for table in list_tables:
        if F.is_date(table, "mtdz_%Y_%m_%d"):
            if F.strtodate(table, "mtdz_%Y_%m_%d") > F.strtodate(max_date, "mtdz_%Y_%m_%d"):
                max_date = table
    max_date_dt = F.strtodate(max_date, "mtdz_%Y_%m_%d")
    if F.strtodate(self.ui.le_end_of_period.text(), "%Y-%m-%d %H:%M:%S") > max_date_dt:
        CQT.msgbox(f'Конец периода не может быть больше {max_date}')
        return
    rez_spis = plan_rabot(self, nach, konec, podrazd)
    if rez_spis == None:
        return
    self.plan_for_gant = rez_spis
    load_parametrs_gant(self)
    try:
        load_browser(self)
        fig = gp.fig_podetalno_narc_projects(self.plan_for_gant, 'РЦ',
                                             "01030",
                                             "ДСЕ", self.ui.cmb_gant_tochnost_dat.currentText())
        CQT.output_gant(self, fig, self.browser, clear_text + '_' + self.ui.cmb_podrazdelenie.currentText())
    except:
        CQT.msgbox(f'Проблема с выводом графика')
    return rez_spis


def check_import_modyle(name: str) -> object:
    import sys
    return next((mod for mod_name, mod in sys.modules.items() if name == mod_name.split('.')[-1]), None)



@CQT.onerror
def ponedelniy_grafik_vir_otgr(self, data_nach, data_kon, etap, *args):
    GR = check_import_modyle('grafics')
    if GR is None:
        import grafics as GR
    KOEFF_TKANI = 1
    self.debug = []
    tmp_data = F.strtodate(data_nach)
    conn, cur = CSQ.connect_bd(self.bd_naryad)
    conn_mat, cur_mat = CSQ.connect_bd(self.bd_mat)
    rez = [['Дата начала', "Дата конца", "Выработка, н-см.", "Заверш. вес, кг.", "Чист. вес, кг.", "%Техн. от выработ.",
            "Постов", "Произв-ть,н-см./см."]]
    rez_gr = [['Дата начала', "Дата конца", "Выработка, н-см.", "Заверш. вес, кг.", "Чист. вес, кг.", "Постов",
               "Произв-ть,н-см./см."]]
    while tmp_data < F.strtodate(data_kon):
        tmp_data_nach, tmp_data_kon = F.start_end_dates_c(F.datetostr(tmp_data), vid='n')
        self.debug.append(f'{tmp_data_nach} - {tmp_data_kon}')
        vir, ves, ves_tehn = vir_otgr(self, tmp_data_nach, tmp_data_kon, etap, conn, conn_mat)
        posesh = rasch_posesh(self, tmp_data_nach, tmp_data_kon, etap, conn)
        poizvodit = 0
        if posesh > 0:
            poizvodit = round((vir / 5) / posesh, 2)
        rez.append([tmp_data_nach, tmp_data_kon, vir, round(ves * KOEFF_TKANI), ves_tehn,
                    f'{round(100 * (ves_tehn + 1) / (vir + 1), 1)}%', posesh / 2, poizvodit])
        rez_gr.append([tmp_data_nach.split()[0], tmp_data_kon.split()[0], vir, round(ves / 100, 2), ves_tehn,
                       posesh / 2 * 10, int(poizvodit * 100)])
        tmp_data = tmp_data + timedelta(days=7)
    CSQ.close_bd(conn)
    CSQ.close_bd(conn_mat)
    # fig = GR.test()
    try:
        self.parent_for_grafic.removeWidget(self.toolbar)
        self.parent_for_grafic.removeWidget(self.canvas)
    except:
        pass
    GR.load_elements(self, rez_gr, 'weekly_output_shipping_schedule')
    self.parent_for_grafic.addWidget(self.toolbar)
    self.parent_for_grafic.addWidget(self.canvas)
    rez.append(['' for _ in rez[0]])
    rez.append(['' for _ in rez[0]])
    return rez


@CQT.onerror
def rasch_posesh(self, data_nach, data_kon, etap, conn, *args):
    custom_request_c = CSQ.SqlQuery(
        sqlite=f"""SELECT jurnal.Дата, jurnal.ФИО  FROM jurnal INNER JOIN naryad
            ON jurnal.Номер_наряда = naryad.Пномер WHERE datetime(jurnal.Дата) > datetime("{data_nach}") 
        and datetime(jurnal.Дата) < datetime("{data_kon}")""",
        postgres=f"""
        SELECT "jurnal"."Дата", "jurnal"."ФИО"  
        FROM jurnal 
        INNER JOIN naryad ON jurnal."Номер_наряда" = naryad."Пномер" 
        WHERE ("jurnal"."Дата")::timestamp > ('{data_nach}')::timestamp
            and ("jurnal"."Дата")::timestamp < ('{data_kon}')::timestamp; """
    )
    rez_jur = CSQ.custom_request_c(self.bd_naryad, custom_request_c, hat_c=True, rez_dict=True, conn=conn)
    dict_poseshenie = dict()
    list_full_empl = [key for key in self.DICT_EMPLOEE_RC.keys() if self.DICT_EMPLOEE_RC[key][:4] == '0103']
    for naryad in rez_jur:
        fio_rc = self.calc_stage(naryad['ФИО'])
        if fio_rc == None:
            print(f'Не найден этап для {naryad["ФИО"]}')
            self.debug.append(f'Не найден этап для {naryad["ФИО"]}')
            continue
        if fio_rc[:4] == self.ui.cmb_podrazdelenie.currentText()[:4]:
            day = F.start_end_dates_c(naryad['Дата'], vid="d", format_out="%Y-%m-%d")[0]
            if day in dict_poseshenie:
                dict_poseshenie[day][naryad['ФИО']] = 1
            else:
                dict_poseshenie[day] = dict()
                dict_poseshenie[day][naryad['ФИО']] = 1

    posesh_count = 0
    for day in dict_poseshenie.keys():
        print(f'{day} : {len(dict_poseshenie[day].keys()) / 2}')
        # list_full_empl_tmp = copy.deepcopy(list_full_empl)
        for fio in dict_poseshenie[day].keys():
            if fio not in self.DICT_EMPLOEE:
                print(f'Надо занести в ЕМПЛ {fio}')
            else:
                fiod = f'{fio} {self.DICT_EMPLOEE[fio]}'
                # print(fiod)
                if fiod in list_full_empl:
                    pass
                #    list_full_empl_tmp.remove(fiod)
                else:
                    print(f'Надо занести в РЦ {fiod}')
        posesh_count += len(dict_poseshenie[day].keys())
        # print(f'Не было {list_full_empl_tmp}')
    posesh = posesh_count / 5
    return posesh


@CQT.onerror
def vir_otgr(self, data_nach, data_kon, etap, conn, conn_mat, *args):
    minut_smen = 480

    # PROIZVODITELNOST_POST_SM = 34
    # в ДБ с рейтин юсерз вписать рц чей работник, провести цикл на сравнение фамилий завершено с цехомю.
    custom_request_c = CSQ.SqlQuery(
        sqlite=f"""SELECT jurnal.Дата, jurnal.ФИО, jurnal.Статус, jurnal.Номер_наряда, 
        naryad.Твремя, naryad.ДСЕ_ID, naryad.Операции,naryad.Опер_время, naryad.Номер_мк, naryad.Внеплан, naryad.ФИО, naryad.ФИО2,  
        naryad.Фвремя, naryad.Фвремя2 FROM jurnal INNER JOIN naryad
        ON jurnal.Номер_наряда = naryad.Пномер WHERE jurnal.Статус == "Завершен"
    and datetime(jurnal.Дата) > datetime("{data_nach}") and datetime(jurnal.Дата) < datetime("{data_kon}") AND naryad.Внеплан != 1 AND naryad.Подтвержд_вып == 1""",
        postgres=f"""
            SELECT jurnal."Дата", jurnal."ФИО", jurnal."Статус", jurnal."Номер_наряда", 
                naryad."Твремя", 
                naryad."ДСЕ_ID", 
                naryad."Операции",
                naryad."Опер_время", 
                naryad."Номер_мк", 
                naryad."Внеплан", 
                naryad."ФИО", 
                naryad."ФИО2",  
                "naryad"."Фвремя", "naryad"."Фвремя2" 
            FROM jurnal 
            INNER JOIN naryad ON "jurnal"."Номер_наряда" = "naryad"."Пномер" 
            WHERE "jurnal"."Статус" = 'Завершен'
                and ("jurnal"."Дата")::timestamp > ('{data_nach}')::timestamp 
                and ("jurnal"."Дата")::timestamp < ('{data_kon}')::timestamp 
                AND "naryad"."Внеплан" != 1 AND "naryad"."Подтвержд_вып" = 1
        """
    )
    rez_jur = CSQ.custom_request_c(self.bd_naryad, custom_request_c, hat_c=True, rez_dict=True, conn=conn)
    summ = 0
    list_full_empl = [key for key in self.DICT_EMPLOEE_RC.keys() if self.DICT_EMPLOEE_RC[key][:4] == '0103']
    for naryad in rez_jur:
        fio_rc = self.calc_stage(naryad['ФИО'])
        if fio_rc == None:
            continue
        if fio_rc[:4] == self.ui.cmb_podrazdelenie.currentText()[:4]:

            if naryad['Внеплан'] == 0:
                bilo = naryad['Твремя']
                if self.ui.cmb_podrazdelenie.currentText()[:4] == '0103':
                    naryad['Твремя'] = ochistka_normi(self, naryad)
                print(f'уменьшилось на {round((bilo - naryad["Твремя"]) * 100 / bilo)}')
            summ += naryad['Твремя']

    vir = round(summ / minut_smen)
    self.debug.append(f'Выработка за {data_nach} {data_kon} - {vir} кг.')

    custom_request_c = CSQ.SqlQuery(
        sqlite=f"""SELECT SUM(Вес) as ВЕС FROM mk WHERE Дата_завершения != ""
        and datetime(Дата_завершения) > datetime("{data_nach}") and datetime(Дата_завершения) < datetime("{data_kon}")""",
        postgres=f"""
    SELECT 
        SUM("Вес") as "ВЕС" 
    FROM mk WHERE "Дата_завершения" != ''
        and NULLIF("Дата_завершения", '')::TIMESTAMP > ('{data_nach}')::timestamp 
        and NULLIF("Дата_завершения", '')::TIMESTAMP < ('{data_kon}')::timestamp;"""
    )
    rez_mk = CSQ.custom_request_c(self.bd_naryad, custom_request_c, conn=conn, rez_dict=True)
    ves = 0
    if rez_mk[0]['ВЕС'] != None:
        ves = round(rez_mk[0]['ВЕС'])
    self.debug.append(f'Вес {ves}')
    summ_ves_tehn = 0

    custom_request_c = CSQ.SqlQuery(
        postgres=f"""
        SELECT 
            "Пномер", 
            "Количество", 
            "Вес" 
        FROM mk 
        WHERE "Дата_завершения" != ''
            and NULLIF("Дата_завершения", '')::TIMESTAMP > ('{data_nach}')::timestamp 
            and NULLIF("Дата_завершения", '')::TIMESTAMP < ('{data_kon}')::timestamp;""",
        sqlite=f"""SELECT Пномер, Количество, Вес FROM mk WHERE Дата_завершения != ""
        and datetime(Дата_завершения) > datetime("{data_nach}") and datetime(Дата_завершения) < datetime("{data_kon}")"""
    )
    spis_nom_mk = CSQ.custom_request_c(self.bd_naryad, custom_request_c, conn=conn, hat_c=False)
    for mk in spis_nom_mk:
        # ves_tehn = ves_tehnolohicheskiy(self, mk[0], mk[1], mk[2], conn=conn, conn_mat=conn_mat)
        ves_tehn = 0
        summ_ves_tehn += ves_tehn

    return vir, ves, round(summ_ves_tehn)


@CQT.onerror
def upload_kty_into_erp(self:mywindow):
    BASE_MSG_COMMENT = f'|внесено авт. из МЕС'
    STORE = self.DTCLS.ReferenceStore
    nach =  self.ui.le_start_of_period.text()
    if not F.is_date(nach):
        CQT.msgbox(f'Некорректный формат даты')
        return
    date_erp_str = F.dateStrToStr(nach,format_out="ДАТАВРЕМЯ(%Y, %m, %d, %H, %M, %S)")
    date_denided = 'ДанныеДляРасчетаЗарплаты.ДатаЗапрета КАК ДатаЗапрета'
    if CFG_o.user_config.ERP_base_name['Значение'] == 'ERP_MES1':
        date_denided = '"" КАК ДатаЗапрета'
    wet_req_text = f"""ВЫБРАТЬ
                    ДанныеДляРасчетаЗарплаты.ВидДокумента.Наименование КАК Документ,
                     ПРЕДСТАВЛЕНИЕ(УНИКАЛЬНЫЙИДЕНТИФИКАТОР(ДанныеДляРасчетаЗарплаты.Ссылка)) КАК _ref,
                    ДанныеДляРасчетаЗарплаты.ПометкаУдаления КАК _ПометкаУдаления,
                    Ложь КАК _blocked,
                    ДанныеДляРасчетаЗарплаты.Проведен КАК Проведен,
                    ДанныеДляРасчетаЗарплаты.Номер КАК Номер,
                    ДанныеДляРасчетаЗарплаты.Дата КАК Дата,
                    ДанныеДляРасчетаЗарплаты.Подразделение.Наименование КАК Подразделение,
                    ДанныеДляРасчетаЗарплаты.Период КАК Период,
                    ДанныеДляРасчетаЗарплаты.ПериодОкончания КАК ПериодОкончания,
                    
                    ДанныеДляРасчетаЗарплаты.Комментарий КАК Комментарий,
                     ДанныеДляРасчетаЗарплаты.КраткийСоставДокумента КАК Состав,

                    {date_denided}

                ИЗ
                    Документ.ДанныеДляРасчетаЗарплаты КАК ДанныеДляРасчетаЗарплаты
                ГДЕ
                    ДанныеДляРасчетаЗарплаты.ВидДокумента.Наименование = "КТУ" 
                    И ДанныеДляРасчетаЗарплаты.Период = {date_erp_str}
                    И ДанныеДляРасчетаЗарплаты.Организация = &Организация
                                    """

    refs = APIERP.Refs_wet(wet_req_text)
    ref_res = APIERP.Ref_wet('Организация', 'Справочники.Организации', CFG_o.place.Организация_Key)
    refs.add_ref(ref_res)

    key, data_rez = APIERP.get_wet_request(wet_req_text, refs=refs)

    if key != 200:

        CQT.msgbox(f'Ошибка получения данных, код ({key}) из ERP')
        return

    def fnc_oform_select_doc(tbl:CQT.QTableWidget, *args):
        t = CQT.TableContext(tbl)
        t.hide_if_not_dev(CFG_o.user_config.is_developer)
        for row in t.rows():
            if row.value('_blocked'):
                row.set_color_font(*CMS.Colors.dull_black.rgb)

    list_docs = data_rez['data']
    for it in list_docs:
        if it['Проведен']:
            it['Проведен'] = CEMOJ.EmojiMain.СтатусыПроизводства.success.symbol
            it['_blocked'] = True
        else:
            it['Проведен'] = CEMOJ.EmojiMain.ДокументыДанные.document.symbol
        if it['_ПометкаУдаления']:
            it['Проведен'] = CEMOJ.EmojiMain.СтатусыПроизводства.error.symbol
        it['Дата'] = F.dateStrToStr(it['Дата'],"%Y-%m-%dT%H:%M:%S","%d.%m.%Y %H:%M:%S",it['Дата'])
        it['Период'] = F.dateStrToStr(it['Период'],"%Y-%m-%dT%H:%M:%S","%d.%m.%Y",it['Период'])
        it['ПериодОкончания'] = F.dateStrToStr(it['ПериодОкончания'],"%Y-%m-%dT%H:%M:%S","%d.%m.%Y",it['ПериодОкончания'])
        it['ДатаЗапрета'] = F.dateStrToStr(it['ДатаЗапрета'],"%Y-%m-%dT%H:%M:%S","%d.%m.%Y",it['ДатаЗапрета'])

    select_doc = CQT.msgboxg_get_table(self,f'Выберите документ',list_docs,selectRows=True,selection_from_tbl=True,
                                       ExtendedSelection=False,styleSheet=CQT.MES_CSS,func_oform_tbl=fnc_oform_select_doc)
    if not  select_doc:
        return
    if select_doc['_blocked']:
        CQT.msgbox(f'В проведенном документе изменение запрещено!',app_self = self)
        return
    ref_doc = select_doc['_ref']
    pass

    wet_req_text = f"""ВЫБРАТЬ
                ДанныеДляРасчетаЗарплатыЗначенияПоказателей.НомерСтроки КАК НомерСтроки,
                ПРЕДСТАВЛЕНИЕ(ДанныеДляРасчетаЗарплатыЗначенияПоказателей.Объект.ФизическоеЛицо) КАК ФИО,
                ДанныеДляРасчетаЗарплатыЗначенияПоказателей.Значение КАК Было,
                "" как Расчетное,
                "" как Перенос,
                 ПРЕДСТАВЛЕНИЕ(УНИКАЛЬНЫЙИДЕНТИФИКАТОР(ДанныеДляРасчетаЗарплатыЗначенияПоказателей.Объект.ФизическоеЛицо)) КАК _ФИО_ref,
                ДанныеДляРасчетаЗарплатыЗначенияПоказателей.Значение КАК Стало,
                
                ДанныеДляРасчетаЗарплатыЗначенияПоказателей.Период КАК Период,
                ДанныеДляРасчетаЗарплатыЗначенияПоказателей.ПериодОкончания КАК ПериодОкончания,
                ДанныеДляРасчетаЗарплатыЗначенияПоказателей.Комментарий КАК _БылоКомментарий,
                ДанныеДляРасчетаЗарплатыЗначенияПоказателей.Комментарий КАК Комментарий
            ИЗ
                Документ.ДанныеДляРасчетаЗарплаты.ЗначенияПоказателей КАК ДанныеДляРасчетаЗарплатыЗначенияПоказателей
            ГДЕ
                ДанныеДляРасчетаЗарплатыЗначенияПоказателей.Ссылка.Ссылка = &Ссылка
                УПОРЯДОЧИТЬ ПО
                                        НомерСтроки
                                        """

    refs = APIERP.Refs_wet(wet_req_text)
    ref_res = APIERP.Ref_wet('Ссылка', 'Документы.ДанныеДляРасчетаЗарплаты', ref_doc)
    refs.add_ref(ref_res)

    key, data_rez = APIERP.get_wet_request(wet_req_text, refs=refs)

    if key != 200:
        CQT.msgbox(f'Ошибка получения данных, код ({key}) из ERP')
        return

    list_data_kty = data_rez['data']


    def is_as_new(row)->bool:
        val_calced = row.value('Расчетное')
        if not F.is_numeric(val_calced):
            return False

        val_edited = F.valm(row.value('Стало'))
        val_calced = F.valm(val_calced)

        if val_edited == val_calced:
            return True
        return False

    def is_as_old(row)->bool:
        val_edited = F.valm(row.value('Стало'))
        val_old = F.valm(row.value('Было'))

        if val_edited == val_old:
            return True
        return False

    def update_clrs(t):
        for row in t.rows():
            move_emo =  row.value('Перенос')
            if not move_emo:
                row.set_color_font(*CMS.Colors.dull_black.rgb)
            else:
                row.set_font_format(18,True,col_name='Перенос')

            if F.is_numeric(row.value('Расчетное')):
                if is_as_new(row):
                    row.set_color_background(*CMS.Color_tbl(90).rgb,col_name= 'Перенос')
                elif is_as_old(row):
                    row.set_color_background(*CMS.Color_tbl(0).rgb,col_name='Перенос')
                else:
                    row.set_color_background(*CMS.Colors.uneditable.rgb, col_name='Перенос')

    def fnc_edit_cell(tbl:CQT.QTableWidget,item:CQT.QtWidgets.QTableWidgetItem,t:CQT.TableContext,*args):
        #
        #item.text()
        update_clrs(t)
        return True

    def fnc_oform_tbl_kty(tbl: CQT.QTableWidget, *args):

        def fnc_dbl_click(t:CQT.TableContext,i:int,clmn_name:str,app_self:mywindow,*args):
            #TODO выход если нет эмоджи тут
            row = t.get_row(i)
            if not row.value('Перенос'):
                return
            if is_as_old(row):
                row.set_value('Стало',row.value('Расчетное'))
            else:
                row.set_value('Стало', row.value('Было'))
            update_clrs(t)


        t = CQT.TableContext(tbl)
        t.hide_if_not_dev(CFG_o.user_config.is_developer)
        update_clrs(t)
        t.add_column_events('Перенос',on_double_click=fnc_dbl_click,parent_self=self)
        t.set_editable('Стало')
        t.set_editable('Комментарий')
        t.set_font_format('Стало')
        CQT.connect_cell_edit(t.tbl,fnc_edit_cell,t)


    t_kty_main = CQT.TableContext(self.ui.tbl_report_c)
    dict_kty = {}
    for row in t_kty_main.rows():
        fio = row.value('ФИО')
        kty_val = row.value('КТУ%')
        user_o = STORE.DICT_ФизическиеЛица_by_FIO.get(fio,'')
        if user_o:
            dict_kty[user_o.ФизическоеЛицо_Key] = kty_val


    for it in list_data_kty:
        it['Период'] = F.dateStrToStr(it['Период'], "%Y-%m-%dT%H:%M:%S", "%d.%m.%Y", it['Период'])
        it['ПериодОкончания'] = F.dateStrToStr(it['ПериодОкончания'], "%Y-%m-%dT%H:%M:%S", "%d.%m.%Y",
                                               it['ПериодОкончания'])

        it['Расчетное'] = "-"
        if it['_ФИО_ref'] in dict_kty:
            it['Расчетное'] = dict_kty[it['_ФИО_ref']]
            it['Перенос'] = CEMOJ.EmojiMain.ДокументыДанные.revers.symbol

        if BASE_MSG_COMMENT in it['Комментарий']:
            fix_comment = it['Комментарий'].split(BASE_MSG_COMMENT)[0]
            it['Комментарий'] = fix_comment
            it['_БылоКомментарий'] = fix_comment

    def fnc_result(data:list[dict],*args):
        filtred_data = []
        for it in data:
            if it['Стало'] != it['Было'] or it['_БылоКомментарий'] != it['Комментарий']:
                filtred_data.append(it)


        return filtred_data

    accept_edit_kty = CQT.msgboxg_get_table(self, f'Заполнениие КТУ', list_data_kty, selectRows=True, selection_from_tbl=False,
                                       ExtendedSelection=False, styleSheet=CQT.MES_EDIT_CSS, sortingEnabled=True,
                                       func_oform_tbl=fnc_oform_tbl_kty,func_validate=fnc_result,auto_type=True)
    if  accept_edit_kty is False:
        return

    if not accept_edit_kty:
        CQT.msgbox(f'Не изменений')
        return
    ref_doc
    for_exchange ={'ref_doc':ref_doc,
                   'tbl': [{'_ФИО_ref':_['_ФИО_ref'],'Стало':_['Стало'],'Комментарий':f'{_['Комментарий']}{BASE_MSG_COMMENT} {F.now()}'} for _ in accept_edit_kty]}

    result_code, result_data = APIERP.post_kty_json(for_exchange,erp_base_name=CFG_o.user_config.ERP_base_name['Значение'])
    if result_code == 200:
        CQT.msgbox(f'Успешно')
        return
    CQT.msgbox(f'Ошибка {result_data['Ошибки']}')


    pass

@CQT.onerror
def virabotka_sotrudnikov(self, data_nach, data_kon, etap, *args):
    nach_tmp , kon_tmp = F.start_end_dates_c(data_nach, vid='m',format_out="%Y-%m-%d")
    if nach_tmp != F.datetostr(F.strtodate(data_nach),"%Y-%m-%d") or kon_tmp != F.datetostr(F.strtodate(kon_tmp),"%Y-%m-%d"):
        CQT.msgbox(f'В  этом отчете, диапазон дат может быть только первым и последним числом месяца')
        return
    if F.strtodate(data_nach) >= F.strtodate('2024-07-01 00:00:00'):
        CALC_BASE_ONLY_PREM = True
    else:
        CALC_BASE_ONLY_PREM = False
        if 'shift' in CQT.get_key_modifiers(self):
            CALC_BASE_ONLY_PREM = True
    spis_vir_sotr, err, DICT_MASTERS = CMS.calc_productivity_c(data_nach, F.bdcfg('BD_users'), F.bdcfg('Naryad'),
                                                               F.bdcfg('BDact'), self.db_kplan,
                                                               self.DICT_EMPLOEE_FULL_WITH_DEL, self.DICT_PRICE_BRAK,
                                                               CALC_BASE_ONLY_PREM=CALC_BASE_ONLY_PREM,podrazdelenie =etap,organization=self.USER_CONFIG.Organization['Значение'])
    date_month = F.datetostr(F.strtodate(data_nach), "%Y-%m")
    if spis_vir_sotr == '':
        print(err)
        return ''
    rez = [
        ['Месяц', 'ФИО', 'Профес.', 'Выработка включая вычет,%', 'Выработка чистая,%', "Вычет,%", "КТУ%",
         "Закр. труд-т, час. с коэфф.(сложность+выходные)", "Закр. труд-т, час. без коэфф.",'Норма времени(Астр-кая),час.', "Ставка(табель), час.", "Список нарядов", 'Режим работы',
         'Подытог норм(труды в ЕРП), час.','Номер Док ЕРП','Час. ЕРП']
    ]
    spis_vir_sotr = F.sort_by_column_c(spis_vir_sotr, 'Итог') 
    # dict_vir_sotr = F.list_of_lists_to_list_of_dicts(spis_vir_sotr)
    set_nar_for_block = set()
    for item in spis_vir_sotr:
        fio_rc = self.calc_stage(item['ФИО'])
        nom_doc_erp = ''
        hour_from_erp = 0
        if fio_rc == None:
            continue

        vir = 0

        if CALC_BASE_ONLY_PREM:
            if item['сумма_часов_по_табелю'] > 0:
                vir = round((item['Сумма_теор_часов_с_коэфф'] / item['сумма_часов_по_табелю'] * 100))
            kpi = round(item['Итог'], 2)
        else:
            if item['сумма_часов_по_табелю'] > 0:
                vir = round((item['Сумма_теор_часов_с_коэфф'] / item['сумма_часов_по_табелю'] * 100 - 50) * 2) + 100
            kpi = round(item['Итог'] - 100, 2)
        rez.append([date_month,
                    item['ФИО'],
                    item['Должность'],
                    item['Итог'],
                    vir,
                    item['Брак'],
                    kpi,
                    item['Сумма_теор_часов_с_коэфф'],
                    item['Сумма_теор_часов_без_коэфф'],
                    item['Норма времени(Астр)'],
                    item['сумма_часов_по_табелю'],
                    item['Наряды'],
                    item['Режим'],
                    item['Подытог_по_нормам'],
                    nom_doc_erp,
                    hour_from_erp]
                   )

        set_nar_for_block = set_nar_for_block.union(item['Сет_нарядов'])


    rez.append(['' for _ in rez[0]])
    return rez


@CQT.onerror
def get_summ_brak_fio(DICT_PRICE_BRAK, fio, rez_jur_brak):
    # =========braki
    summ_brak = 0
    count_ispr = 0
    count_neispr = 0
    for item in rez_jur_brak:
        if fio in item['usrs']:
            if item['name'] in DICT_PRICE_BRAK:
                count_tmp = copy.copy(item['count_dse'])
                if count_tmp > 158:
                    count_tmp = 158
                count = count_tmp - (
                        0.0001 * count_tmp * (count_tmp * (210 - count_tmp)))
                if item['neisprav'] == 1:
                    type_brak_str = 'Неисправимый'
                    count_neispr += count
                else:
                    type_brak_str = 'Исправимый'
                    count_ispr += count

                summ_brak += DICT_PRICE_BRAK[item['name']][type_brak_str] * count

    # =========
    return {"Испр_число": count_ispr, "Неиспр_число": count_neispr, 'Сумма': summ_brak}


@CQT.onerror
def get_jur_brak(bd_naryad, data_nach, data_kon):
    request_brak = CSQ.SqlQuery(
        sqlite=f"""SELECT  brak.s_num , list_brak.group_1 || "$" || list_brak.group_2 || "$" || list_brak.group_3 as name, 
        list_brak.neisprav, list_brak.count_dse, brak.usr_1  || "$" ||  brak.usr_2 as usrs, brak.date FROM brak INNER JOIN 
        list_brak ON list_brak.num_list_brak = brak.s_num WHERE datetime(brak.date) > datetime("{data_nach}") 
                    AND datetime(brak.date) < datetime("{data_kon}") """,
        postgres=f"""
            SELECT  
                brak.s_num , 
                list_brak.group_1 || '$' || list_brak.group_2 || '$' || list_brak.group_3 as name, 
                list_brak.neisprav, 
                list_brak.count_dse, 
                brak.usr_1  || '$' ||  brak.usr_2 as usrs, 
                brak.date 
            FROM brak 
            INNER JOIN list_brak ON list_brak.num_list_brak = brak.s_num 
            WHERE NULLIF(brak.date, '')::timestamp > ('{data_nach}')::timestamp 
                    AND NULLIF(brak.date, '')::timestamp < ('{data_kon}')::timestamp;"""
    )
    rez_jur_brak = CSQ.custom_request_c(bd_naryad, request_brak, hat_c=True, rez_dict=True)

    # =========
    return rez_jur_brak


@CQT.onerror
def virabotka_sotr(self, data_nach, data_kon, empl, *args, CALC_BASE_ONLY_PREM=True):
    if empl == '':
        return CQT.msgbox('Сначала выберите сотрудника!') if CFG_o.app.is_ui else print('report_ci.virabotka_sotr не выбран сотрудник')
    if F.strtodate(data_nach) >= F.strtodate('2024-07-01 00:00:00'):
        CALC_BASE_ONLY_PREM = True
    else:
        CALC_BASE_ONLY_PREM = False
    custom_request_c = CSQ.SqlQuery(
        sqlite=f"""SELECT 
            "пл_оуп"."№проекта" as "Номер_проекта", 
            "пл_оуп"."№ERP" as "Номер_заказа", 
        jurnal.Дата, jurnal.ФИО AS "ФИО_журнал", jurnal.Статус, 
                jurnal.Подытог, jurnal.Номер_наряда, jurnal.Примечание AS "Примеч_журнал", 
                naryad.Твремя, 
                naryad.ФИО, naryad.Фвремя, naryad.ФИО2, 
                naryad.Фвремя2, "Учтен" AS Учет, naryad.Примечание AS "Примеч_наряд", 
                "" AS "Подытог Норм", naryad.Внеплан, naryad.Коэфф_сложности, "" AS "Коэфф_вых", "" AS "Коэфф_вых_ставка", naryad.Подтвержд_вып FROM jurnal 
                INNER JOIN naryad ON jurnal.Номер_наряда == naryad.Пномер 
                INNER JOIN mk ON naryad.Номер_мк == mk.Пномер 
                LEFT JOIN "пл_оуп" ON "пл_оуп"."НомПл" = "mk"."НомКплан"
                
                WHERE jurnal.ФИО == "{empl}" AND datetime(jurnal.Дата) >= datetime("{data_nach}") 
                and datetime(jurnal.Дата) <= datetime("{data_kon}") AND 
                jurnal.Номер_наряда in (SELECT jurnal.Номер_наряда FROM jurnal WHERE jurnal.ФИО = "{empl}" AND datetime(jurnal.Дата) >= datetime("{data_nach}") 
                and datetime(jurnal.Дата) <= datetime("{data_kon}") AND jurnal.Статус == "Завершен")""",
        postgres=f"""
        SELECT 
            "пл_оуп"."№проекта" as "Номер_проекта", 
            "пл_оуп"."№ERP" as "Номер_заказа", 
            "jurnal"."Дата", 
            "jurnal"."ФИО" AS "ФИО_журнал", 
            "jurnal"."Статус", 
            "jurnal"."Подытог", 
            "jurnal"."Номер_наряда", 
            "jurnal"."Примечание" AS "Примеч_журнал", 
            "naryad"."Твремя", 
            "naryad"."ФИО", 
            "naryad"."Фвремя", 
            "naryad"."ФИО2", 
            "naryad"."Фвремя2", 
            'Учтен' AS "Учет", 
            "naryad"."Примечание" AS "Примеч_наряд", 
            '' AS "Подытог Норм", 
            "naryad"."Внеплан", 
            "naryad"."Коэфф_сложности", 
            '' AS "Коэфф_вых", 
            '' AS "Коэфф_вых_ставка", 
            "naryad"."Подтвержд_вып" 
        FROM jurnal 
        INNER JOIN "naryad" ON "jurnal"."Номер_наряда" = "naryad"."Пномер" 
        INNER JOIN "mk" ON "naryad"."Номер_мк" = "mk"."Пномер" 
        LEFT JOIN "пл_оуп" ON "пл_оуп"."НомПл" = "mk"."НомКплан"
        WHERE "jurnal"."ФИО" = '{empl}' 
            AND ("jurnal"."Дата")::timestamp >= ('{data_nach}')::timestamp 
            AND ("jurnal"."Дата")::timestamp <= ('{data_kon}')::timestamp 
            AND "jurnal"."Номер_наряда" in (
                        SELECT "jurnal"."Номер_наряда" 
                        FROM jurnal 
                        WHERE jurnal.ФИО = '{empl}' 
                            AND ("jurnal"."Дата")::TIMESTAMP >= ('{data_nach}')::TIMESTAMP 
                            AND ("jurnal"."Дата")::TIMESTAMP <= ('{data_kon}')::TIMESTAMP 
                            AND jurnal."Статус" = 'Завершен');"""
    )
    rez_jur = CSQ.custom_request_c(self.bd_naryad, custom_request_c, hat_c=True, rez_dict=True,
                                   attach_dbs=CFG_prj.db_kplan)

    custom_request_c = CSQ.SqlQuery(
        sqlite=f"""
SELECT mk.Номер_проекта, mk.Номер_заказа, jurnal.Дата, jurnal.ФИО AS "ФИО_журнал", jurnal.Статус, 
                jurnal.Подытог, jurnal.Номер_наряда, jurnal.Примечание AS "Примеч_журнал", 
                naryad.Твремя, 
                naryad.ФИО, naryad.Фвремя, naryad.ФИО2, 
                naryad.Фвремя2, "Не учтен" AS Учет, naryad.Примечание AS "Примеч_наряд", 
                jurnal.Подытог_нормы AS "Подытог Норм", naryad.Внеплан, naryad.Коэфф_сложности, "" AS "Коэфф_вых", "" AS "Коэфф_вых_ставка",
                 naryad.Подтвержд_вып FROM jurnal 
INNER JOIN naryad ON naryad.Пномер = jurnal.Номер_наряда 
INNER JOIN mk ON naryad.Номер_мк == mk.Пномер  
WHERE jurnal.Номер_наряда not in (SELECT jurnal.Номер_наряда  FROM jurnal WHERE 
jurnal.Статус = "Завершен" AND jurnal.ФИО = "{empl}") AND 
 datetime(jurnal.Дата) <= datetime("{data_kon}") AND 
datetime(jurnal.Дата) >= datetime("{data_nach}") AND jurnal.ФИО == "{empl}"
""",
        postgres=f"""
SELECT 
    "mk"."Номер_проекта", 
    "mk"."Номер_заказа", 
    "jurnal"."Дата", 
    "jurnal"."ФИО" AS "ФИО_журнал", 
    "jurnal"."Статус", 
    "jurnal"."Подытог", 
    "jurnal"."Номер_наряда", 
    "jurnal"."Примечание" AS "Примеч_журнал", 
    "naryad"."Твремя", 
    "naryad"."ФИО", 
    "naryad"."Фвремя", 
    "naryad"."ФИО2", 
    "naryad"."Фвремя2", 'Не учтен' AS "Учет", 
    "naryad"."Примечание" AS "Примеч_наряд", 
    "jurnal"."Подытог_нормы" AS "Подытог Норм", 
    "naryad"."Внеплан", 
    "naryad"."Коэфф_сложности", 
    '' AS "Коэфф_вых", 
    '' AS "Коэфф_вых_ставка",
    "naryad"."Подтвержд_вып" 
FROM jurnal 
INNER JOIN "naryad" ON "naryad"."Пномер" = "jurnal"."Номер_наряда" 
INNER JOIN "mk" ON "naryad"."Номер_мк" = "mk"."Пномер"  
WHERE 
    jurnal.Номер_наряда not in (
        SELECT jurnal.Номер_наряда  
        FROM jurnal 
        WHERE 
            jurnal."Статус" = 'Завершен' 
            AND "jurnal"."ФИО" = '{empl}'
    ) 
    AND (jurnal."Дата")::timestamp <= ('{data_kon}')::timestamp 
    AND (jurnal."Дата")::timestamp >= ('{data_nach}')::timestamp 
    AND jurnal."ФИО" = '{empl}'
"""
    )
    rez_jur_nezav = CSQ.custom_request_c(self.bd_naryad, custom_request_c, hat_c=True, rez_dict=True)
    if rez_jur == [] or rez_jur == False:
        return CQT.msgbox('Внимание! завершенных нарядов у него нет, одни недоделки', icon_str='Warning') if CFG_o.app.is_ui else print('report_ci.virabotka_sotr пустая выборка rez_jur')


    for item in rez_jur_nezav:
        rez_jur.append(item)

    rez_jur = F.sort_by_column_c(rez_jur, 'Дата', date_time=True)

    dict_user_brak = get_summ_brak_fio(self.DICT_PRICE_BRAK, empl,
                                       get_jur_brak(self.bd_naryad, data_nach, data_kon))

    table_name = F.start_end_dates_c(data_nach, vid='m')[0].split()[0].replace('-', '_')
    custom_request_c = F'''SELECT * FROM "mtdz_{table_name}";'''
    if custom_request_c == False:
        CQT.msgbox(f'Не найдена таблица {table_name}')
        return
    tabel = CSQ.custom_request_c(F.bdcfg('BD_users'), custom_request_c)
    if tabel == '':
        print('Не найден табель')
        raise ('Err')

    set_nar = set()
    summ_tvr = 0
    summ_tvr_koef = 0
    summ_tvr_max = 0
    summ_fvr = 0
    summ_poditog = 0
    for i, item in enumerate(rez_jur):
        if rez_jur[i]['ФИО2'] ==empl:
            rez_jur[i]['ФИО'] = rez_jur[i]['ФИО2']
            rez_jur[i]['Фвремя'] = rez_jur[i]['Фвремя2']
        if rez_jur[i]['Номер_наряда'] in set_nar:
            rez_jur[i]['Твремя'] = 0
            rez_jur[i]['Фвремя'] = 0
            # rez_jur[i]['Номер_наряда'] = ''
        else:
            if rez_jur[i]['Твремя'] == '':
                CQT.msgbox(f"Наряд {rez_jur[i]['Номер_наряда']} не отнормирован./ ПРОСТОЙ по заврешении нормируется.")
                rez_jur[i]['Твремя'] = 0
            set_nar.add(rez_jur[i]['Номер_наряда'])
            if F.strtodate(data_nach) >= F.strtodate('2024-08-01 00:00:00'):
                rez_jur[i]['Коэфф_вых'] = 1
                rez_jur[i]['Коэфф_вых_ставка'] = "С 08.2024 учет в ЕРП"
            else:
                rez_jur[i]['Коэфф_вых'] = koeff_double_pay_holydays(rez_jur, rez_jur[i]['Номер_наряда'], tabel)
                if rez_jur[i]['Коэфф_вых'] > 1:
                    rez_jur[i]['Коэфф_вых_ставка'] = "1.5"
                else:
                    rez_jur[i]['Коэфф_вых_ставка'] = "1"
            if rez_jur[i]['Внеплан'] != 1 and rez_jur[i]['Подтвержд_вып'] == 1 and rez_jur[i]['Учет'] == 'Учтен':
                summ_tvr += rez_jur[i]['Твремя']
                summ_tvr_koef += rez_jur[i]['Твремя'] * rez_jur[i]['Коэфф_сложности'] * rez_jur[i]['Коэфф_вых']
                print(
                    f"{rez_jur[i]['Твремя']} == {rez_jur[i]['Твремя'] * rez_jur[i]['Коэфф_сложности'] * rez_jur[i]['Коэфф_вых']}")
            else:
                print(
                    f"не учтён {rez_jur[i]['Твремя']} == {rez_jur[i]['Твремя'] * rez_jur[i]['Коэфф_сложности'] * rez_jur[i]['Коэфф_вых']}")
            summ_tvr_max += rez_jur[i]['Твремя'] * rez_jur[i]['Коэфф_сложности'] * rez_jur[i]['Коэфф_вых']
            summ_fvr += F.valm(rez_jur[i]['Фвремя'])
        summ_poditog += F.valm(rez_jur[i]["Подытог Норм"])

    rez_jur.append({_: '' for _ in rez_jur[0].keys()})

    name_table = F.datetostr(F.strtodate(data_kon), 'mtdz_%Y_%m_01')
    custom_request_c = f'''SELECT * FROM "{name_table}"; '''
    data_tabel = CSQ.custom_request_c(self.bd_users, custom_request_c,rez_dict=True)

    miutes = CMS.time_by_repo_card(empl, data_tabel)
    rez_jur[-1]['Номер_проекта'] = f'ПОДЫТОГ:'
    if miutes == 0:
        eff = 0
        prem = 0
        prem_max = 0
    else:
        eff = round(summ_fvr / miutes * 100)
        if CALC_BASE_ONLY_PREM:
            prem = round((summ_tvr_koef) / miutes * 100,2)
            prem_max = round((summ_tvr_max) / miutes * 100,2)
        else:
            prem = round((summ_tvr_koef) / miutes * 200,2) - 100
            prem_max = round((summ_tvr_max) / miutes * 200,2) - 100
    rez_jur[-1]['Дата'] = f'Эффективность {eff}%'
    rez_jur[-1]['Примеч_журнал'] = f'По табелю {round(miutes / 60, 2)} час.'
    brak = round(dict_user_brak['Сумма'], 2)
    prem -= brak
    if prem < 0:
        prem = 0

    rez_jur[-1]['Примеч_наряд'] = f'Премия {prem}% (без учета брака)'
    rez_jur[-1]['Подтвержд_вып'] = f'Премия max {prem_max - brak}% (брак+внеплан+подтвержд+неучтен)'
    rez_jur[-1]['Твремя'] = f'{round((summ_tvr) / 60, 2)} час.'
    rez_jur[-1]["Подытог Норм"] = f'{round((summ_poditog) / 60, 2)} час.'
    rez_jur[-1]['Коэфф_сложности'] = f'Вычет БРАК {brak}%'
    rez_jur[-1]['Коэфф_вых'] = f'Общ. итог {round((summ_tvr_koef) / 60, 2)} час.'
    rez_jur[-1]['Коэфф_вых_ставка'] = f'Премия {prem - brak}% (включая брак)'
    rez_jur.append({_: '' for _ in rez_jur[0].keys()})
    rez_jur = F.list_of_dicts_to_list_of_lists(rez_jur)
    rez_jur = F.delete_column(rez_jur, ['ФИО_журнал', 'ФИО', 'ФИО2', 'Фвремя2'])
    return rez_jur


@CQT.onerror
def virabotka_ceha_ponaryadno(self, data_nach, data_kon, etap, *args):
    # в ДБ с рейтин юсерз вписать рц чей работник, провести цикл на сравнение фамилий завершено с цехомю.

    query = CSQ.SqlQuery(
        sqlite= f"""SELECT jurnal.Дата, jurnal.ФИО, jurnal.Статус, jurnal.Номер_наряда, 
            naryad.Твремя, naryad.ДСЕ_ID, naryad.Операции, naryad.Номер_мк, naryad.Внеплан, naryad.ФИО, naryad.ФИО2,  
            naryad.Фвремя, naryad.Фвремя2, naryad.Примечание, naryad.Категория_внепл,
            naryad.Опер_время, mk.Вид, mk.Вес, mk.Направление, mk.Номер_проекта, mk.Номер_заказа FROM jurnal 
            INNER JOIN naryad ON jurnal.Номер_наряда = naryad.Пномер
            INNER JOIN mk ON mk.Пномер = naryad.Номер_мк
            WHERE jurnal.Статус = "Завершен"
        and datetime(jurnal.Дата) > datetime("{data_nach}") and datetime(jurnal.Дата) < datetime("{data_kon}") 
    AND naryad.Внеплан != 1 AND naryad.Подтвержд_вып = 1""",
        postgres= f"""
        SELECT "jurnal"."Дата", "jurnal"."ФИО", "jurnal"."Статус", "jurnal"."Номер_наряда", 
            naryad."Твремя", naryad."ДСЕ_ID", naryad."Операции", naryad."Номер_мк", naryad."Внеплан", naryad."ФИО", naryad."ФИО2",  
            naryad."Фвремя", naryad."Фвремя2", naryad."Примечание", naryad."Категория_внепл",
            "naryad"."Опер_время", "mk"."Вид", "mk"."Вес", "mk"."Направление", "mk"."Номер_проекта", "mk"."Номер_заказа" FROM jurnal 
        INNER JOIN "naryad" ON "jurnal"."Номер_наряда" = "naryad"."Пномер"
        INNER JOIN "mk" ON "mk"."Пномер" = "naryad"."Номер_мк"
            WHERE "jurnal"."Статус" = 'Завершен'
        and ("jurnal"."Дата")::timestamp > ('{data_nach}')::timestamp and ("jurnal"."Дата")::timestamp < ('{data_kon}')::timestamp 
    AND naryad."Внеплан" != 1 AND naryad."Подтвержд_вып" = 1"""
    )
    rez_jur = CSQ.custom_request_c(self.bd_naryad, query, hat_c=True, rez_dict=True)
    if rez_jur == []:
        CQT.msgbox('Пусто')
        return
    set_oper = set()
    for naryad in rez_jur:
        name_oper = naryad['Операции'].split('|')
        for oper in name_oper:
            set_oper.add(oper.split('$')[1])
    list_oper = sorted(list(set_oper))

    ponaryadno = [
        ['Проект', 'Вeс_мк', 'Номер_наряда', 'Твремя_мин', f'кг_наряд({PROIZVODITELNOST_POST_SM} пр-ть)', 'Фвремя_мин',
         "Примечание", "Категория_внепл", "Вид", 'Направление']]
    for oper in list_oper:
        ponaryadno[0].append(oper)
    set_weight_MK_c = set()
    for naryad in rez_jur:
        fio_rc = self.calc_stage(naryad['ФИО'])
        if fio_rc == None:
            continue
        if fio_rc[:4] == self.ui.cmb_podrazdelenie.currentText()[:4]:
            vrem_fact = naryad['Твремя']
            if naryad['ФИО'] == naryad['9_ФИО']:
                vrem_fact = naryad['Фвремя']
            if naryad['ФИО'] == naryad['ФИО2']:
                vrem_fact = naryad['Фвремя2']
            count_executors = 1
            if naryad['9_ФИО'] != '' and naryad['ФИО2'] != '':
                count_executors = 2
            ves = naryad['Вес']
            nppy = naryad['Номер_проекта'] + "$" + naryad['Номер_заказа']
            if nppy in set_weight_MK_c:
                ves = 0
            set_weight_MK_c.add(nppy)
            # custom_request_c = f"""SELECT Дата_завершения,Вес,Направление,Номер_проекта,Номер_заказа FROM mk WHERE Пномер == {naryad['Номер_мк']}"""
            # rez_mk = CSQ.custom_request_c(self.bd_naryad, custom_request_c, rez_dict=True, one=True)
            tmp = [nppy, ves, naryad['Номер_наряда'],
                   naryad['Твремя'], round(PROIZVODITELNOST_POST_SM * naryad['Твремя'] / minut_smen),
                   F.valm(vrem_fact), naryad['Примечание'], naryad['Категория_внепл'], naryad['Вид'],
                   naryad['Направление']]
            for oper in list_oper:
                tmp.append('')

            list_name_oper = naryad['Операции'].split('|')
            list_time_oper = naryad['Опер_время'].split('|')
            if len(list_name_oper) != len(list_time_oper):
                print(f'{nppy} {naryad["Номер_наряда"]} не сходятся операции и время опреаций')
            else:
                for i in range(len(list_name_oper)):
                    name_oper = list_name_oper[i].split('$')[1]
                    time_oper = list_time_oper[i]
                    nk_oper = F.num_col_by_name_in_hat_c(ponaryadno, name_oper)
                    if tmp[nk_oper] == '':
                        tmp[nk_oper] = 0
                    tmp[nk_oper] = round(tmp[nk_oper] + F.valm(time_oper) / count_executors, 2)

            ponaryadno.append(tmp)
    ponaryadno.append(['' for _ in ponaryadno[0]])
    ponaryadno.append(['' for _ in ponaryadno[0]])
    return ponaryadno


def plan_fact_grafic_mes(self, data_nach, data_kon, *args):
    if F.strtodate(data_nach) < F.strtodate('01.01.2024', "%d.%m.%Y"):
        CQT.msgbox(f'Дата начала слишком ранняя')
        return

    self.DICT_NN_NTK = CMS.load_dict_dse(self.db_dse)
    query = CSQ.SqlQuery(
        sqlite=f"""SELECT * FROM mnts_plan WHERE 
            datetime(Дата) >= datetime("{data_nach}") 
            and datetime(Дата) < datetime("{data_kon}") and poki = {USRCNF.Config.place.poki}""",
        postgres=f"""SELECT * FROM mnts_plan WHERE 
            ("Дата")::timestamp >= CAST('{data_nach}'AS TIMESTAMP ) 
            and ("Дата")::timestamp < CAST('{data_kon}'AS TIMESTAMP)  and poki = {USRCNF.Config.place.poki}"""
    )
    self.list_month_plan = list_month_plan = CSQ.custom_request_c(self.db_kplan, query, rez_dict=True)
    get_list_month_fact(self)


    self.dict_dorezok = F.deploy_dict_c(CSQ.custom_request_c(self.bd_naryad, f"""SELECT "дорезки_мк"."Номер_мк",  "тип_дорезок"."Имя" 
         FROM дорезки_мк INNER JOIN тип_дорезок ON "тип_дорезок"."Пномер" = "дорезки_мк"."Причина";""", rez_dict=True),
                                   "Номер_мк")

    rezult_vneplan_po_napravl = vneplan_po_napravl(self, data_nach, data_kon, 'Все', generate_graf=False, )
    if rezult_vneplan_po_napravl is None:
        CQT.msgbox(f'Ошибка получиния данных по внеплановым работам')
        return
    table_vnepan = F.list_of_lists_to_dict_of_dicts(rezult_vneplan_po_napravl, 'Месяц')

    
    plan_tab_time_req = F.deploy_dict_c(CSQ.custom_request_c(self.db_kplan,f"""SELECT month, SUM(normo_smen)  FROM plan_tabel_workforce 
     WHERE depatment = 'сборочный цех производства' and poki = {USRCNF.Config.place.poki} GROUP BY month ;""",rez_dict=True),'month')
        

    rez = [['Месяц', 'Факт, уд.т.','По xml,т.', 'План(ПДО), н-см.', 'Освоено (МК Тип = Плановая), н-см.', 'Внеплан, %',
            'Освоено(план+внеплан работы), н-см.','Плановое табельное время, н-см.','Сумм. осв. время по журналу, н-см.(Подытог норм)']]
    for item in list_month_plan:
        summ_ves = 0
        data = item['Дата']
        month = F.datetostr(F.strtodate(data), "%Y-%m-%d")
        ves_pl = 0
        fact_tab_time = 0
        plan_tab_time = 0
        ves_xml_met = 0
        spis_vir_sotr, err, DICT_MASTERS = CMS.calc_productivity_c(data, F.bdcfg('BD_users'), F.bdcfg('Naryad'),
                                                                   F.bdcfg('BDact'), self.db_kplan,
                                                                   self.DICT_EMPLOEE_FULL_WITH_DEL,
                                                                   self.DICT_PRICE_BRAK,
                                                                   
                                                                   podrazdelenie='Сборочный цех Производства',
                                                                   organization=self.USER_CONFIG.Organization[
                                                                       'Значение'],additional_fix=False)

        fact_tab_time = round(sum([_['Подытог_по_нормам'] for _ in spis_vir_sotr])/8,2)
        #CQT.msgboxg_get_table(self,'',spis_vir_sotr)

        if plan_tab_time_req != None and len(plan_tab_time_req):
            if month in plan_tab_time_req:
                plan_tab_time = round(plan_tab_time_req[month], 2)
            
            
        for vid_tmp in self.DICT_NAPRAVL.keys():
            if vid_tmp in item:
                ves_pl += item[vid_tmp]

        # selected =  [_ for _ in self.list_month_fact if F.start_end_dates_c(F.strtodate(_['Дата_завершения'], "%Y-%m-%d %H:%M:%S"), '', vid='m', format_out="%Y-%m-%d")[0] == data]
        # F.save_file_pickle('check_mks.pickle',selected)

        for mk in self.list_month_fact:

            dat_str = mk['Дата_завершения']
            dat_f = F.start_end_dates_c(F.strtodate(dat_str, "%Y-%m-%d %H:%M:%S"), '', vid='m', format_out="%Y-%m-%d")[
                0]
            if dat_f == data:
                summ_ves += mk['Вес'] * KOEF_RASKLADKI
                if F.valm(mk['xml']) == 0:
                    if F.valm(mk['Вес_по_рес']) == 0:
                        ves_xml_met += F.valm(mk['Вес'])
                    else:
                        ves_xml_met += F.valm(mk['Вес_по_рес'])
                else:
                    ves_xml_met += F.valm(mk['xml'])
        nach_data, kon_data = F.start_end_dates_c(F.strtodate(data, "%Y-%m-%d"), '', vid='m',
                                                  format_out="%Y-%m-%d %H:%M:%S")

        dxict_moth = table_vnepan[data]
        # rez = [['Месяц', 'План, т.', 'Факт, т.', 'План(ПДО), н-нед.', 'Освоено плановых, н-нед.', 'Внеплан, %','Освоено(план+внеплан работы), н-нед.']]
        summ_vrem_osvoeno = dxict_moth['План, н-см./чел.']
        summ_vrem_osv_vneplan = dxict_moth['Внеплан сумма, н-см./чел.']
        summ_ves_fact = summ_vrem_osvoeno + summ_vrem_osv_vneplan
        k = 0
        try:
            summ_ves_vir_vneplan_proc = round(100 * summ_vrem_osv_vneplan / summ_ves_fact, 2)
        except ZeroDivisionError as e: #27.11.2025
            summ_ves_vir_vneplan_proc = 'Проигнорировано т.к. "План, н-см./чел." и "Внеплан сумма, н-см./чел." равны нулю'
        if summ_vrem_osvoeno > 0:
            k = summ_ves_fact / summ_vrem_osvoeno
        plan_normo_sm = round((item['Нормо_смены_сб'] + item['Нормо_смены_св'] + item['Нормо_смены_зачист']), 2)
        # rez = [['Месяц',    'План, т.',              'Отгрузка, т.', '           Факт, н-нед.'
        tmp = [data, round(summ_ves / 1000, 2),round(ves_xml_met / 1000, 2), plan_normo_sm, round(summ_vrem_osvoeno * KOEF_VNEPLANA, 2),
               summ_ves_vir_vneplan_proc, round(summ_ves_fact * KOEF_VNEPLANA, 2), plan_tab_time, fact_tab_time]
        # ,  'Внеплан, н-нед.',                      'Сумм. Факт, н-нед.']]
        rez.append(tmp)

    rez = F.sort_by_column_c(rez,'Месяц',False,True,date_format="%Y-%m-%d")

    load_browser(self)
    create_gant(self, rez)

    rez.append(['' for _ in rez[0]])
    rez.append(['' for _ in rez[0]])
    return rez


def calc_tehpodgotovka_per_month(bd_naryad, bd_users, db_resxml, db_dse, data_nach, data_kon, tip, *args):
    query = f"""SELECT * FROM "jurnal_td" WHERE "Статус" = 'Создание';"""
    DICT_DSE = F.deploy_dict_c(CSQ.custom_request_c(db_dse, query, rez_dict=True), 'ДСЕ')
    query = CSQ.SqlQuery(
        sqlite=f"""SELECT mk.Пномер, mk.Дата, mk.Направление, mk.Вес, mk.Количество FROM mk 
        WHERE  date(strftime('%Y-%m-%d','20'||Дата)) > date("{data_nach}") 
                        and date(strftime('%Y-%m-%d','20'||Дата)) < date("{data_kon}")""",
        postgres=f"""
        SELECT 
            mk."Пномер", mk."Дата", mk."Направление", "mk"."Вес", "mk"."Количество" 
        FROM mk 
        WHERE  TO_DATE('20' || "Дата", 'YYYY-MM-DD') > TO_DATE('{data_nach}', 'YYYY-MM-DD') 
                        and TO_DATE('20' || "Дата", 'YYYY-MM-DD') < TO_DATE('{data_kon}', 'YYYY-MM-DD');"""
    )
    dict_rez_napr = dict()
    dict_rez_users = dict()
    responce = CSQ.custom_request_c(bd_naryad, query, rez_dict=True)
    tmp_dict_napr = {_['Направление']:
                         {'операций': 0, 'переходов': 0, 'материалов': 0, 'документов': 0, 'инструмента': 0,
                          'оснастки': 0, 'дсе': 0} for _ in responce}

    dict_zamech = CSQ.custom_request_c(bd_naryad,
                                       f"""SELECT "МК", "Код" from "zamech" WHERE "Код" in (4,5,6,8) AND "Виновное_подразделение" = '030000' and "Код_вп" in (1,3,4)""",
                                       rez_dict=True)
    DICT_VES_ZAMECH = {4: 20, 5: 20, 6: 20, 8: 20}  # 100 проц

    dict_date_vih = CMS.DICT_CLD_KPLAN(None)

    for item in responce:
        date_month = F.datetostr(F.strtodate(item['Дата'], "%y-%m-%d"), "%Y-%m")

        if 'за год' in tip:
            month = F.datetostr(F.strtodate(item['Дата'], "%y-%m-%d"), "%Y")
            mask = "%Y"
        else:
            month = date_month
            mask = "%Y-%m"

        if month not in dict_rez_napr:
            rab_dney = 0
            for day in dict_date_vih.keys():
                day_dat = F.datetostr(F.strtodate(day, 'd_%Y_%m_%d'), mask)
                if day_dat == date_month:
                    if not dict_date_vih[day].is_holyday:
                        rab_dney += 1

            dict_rez_napr[month] = {'rab_dn': rab_dney, 'napr': copy.deepcopy(tmp_dict_napr)}
            dict_rez_users[month] = {'rab_dn': rab_dney, 'users': dict()}
    dict_count_dse_per_napr = {'КЛ': {'дсе': 0, 'мк': 0, 'вес_ед': 0}, 'КТ': {'дсе': 0, 'мк': 0, 'вес_ед': 0},
                               'ШГ': {'дсе': 0, 'мк': 0, 'вес_ед': 0}, 'ПР': {'дсе': 0, 'мк': 0, 'вес_ед': 0}}
    for item in responce:
        date_mk = F.strtodate(item['Дата'], "%y-%m-%d")
        month = F.datetostr(date_mk, "%Y-%m")
        if 'за год' in tip:
            month = F.datetostr(date_mk, "%Y")
        nom_mk = int(item['Пномер'])
        count_zamech = 0
        for item_zamech in dict_zamech:
            if item_zamech['МК'] == nom_mk:
                count_zamech += DICT_VES_ZAMECH[item_zamech['Код']]
        if count_zamech > 80:
            count_zamech = 80
        koef_vichet_zam = 1 - count_zamech / 100
        # print(f'МК {nom_mk} вычет на ТК {count_zamech}%')
        napr = item['Направление']
        dict_count_dse_per_napr[napr]['мк'] += 1
        # ves_ed = item['Вес']/item['Количество']
        dict_count_dse_per_napr[napr]['вес_ед'] += item['Вес']
        custom_request_c = f"""SELECT data FROM res WHERE "Номер_мк" = {nom_mk}"""
        rez = CSQ.custom_request_c(db_resxml, custom_request_c)
        if rez == None or rez == False:
            # print(f'ресурсная для {nom_mk} не найдена')
            continue
        res = F.from_binary_pickle(rez[-1][0])
        if res == None:
            # print(f'ресурсная для {nom_mk} не распознана')
            continue
        dict_users_from_mk = dict()
        dse_count = 0

        for dse in res:
            dict_count_dse_per_napr[napr]['дсе'] += 1
            oper_count = 0
            pereh_count = 0
            mat_count = 0
            docum_count = 0
            instr_count = 0
            osnast_count = 0
            name = dse['Номенклатурный_номер']
            if name not in DICT_DSE:
                # print(f"{name} не считается не найдена в журнале")
                continue
            koef_30d = 1
            if F.strtodate(DICT_DSE[name]['Дата']) < F.date_add_days(date_mk, -30, format_out=''):
                # print(f"{name} koef = 0,05 сделана {F.strtodate(DICT_DSE[name]['Дата'])} ранее чем мк {F.date_add_days(date_mk,-30, format_out='')}")
                koef_30d = 0.05

            date_day = F.datetostr(F.strtodate(DICT_DSE[name]['Дата']), 'd_%Y_%m_%d')
            if date_day not in dict_date_vih:
                # print(f'{date_day} не найден в табеле')
                raise 'err'
            if 'будни' in tip:
                if dict_date_vih[date_day]:
                    # print(f" {name} не считается сделана {DICT_DSE[name]['Дата']} в выходной")
                    continue
            if 'выходные' in tip:
                if not dict_date_vih[date_day]:
                    # print(f" {name} не считается сделана {DICT_DSE[name]['Дата']} в будни")
                    continue

            name_user = DICT_DSE[name]['ФИО']
            for oper in dse['Операции']:
                oper_count += 1 * koef_30d * koef_vichet_zam
                pereh_count += len(oper['Переходы']) * koef_30d * koef_vichet_zam
                mat_count += len(oper['Материалы']) * koef_30d * koef_vichet_zam
                docum_count += len(oper['Опер_документы']) * koef_30d * koef_vichet_zam
                instr_count += len(oper['Опер_инстумент']) * koef_30d * koef_vichet_zam
                osnast_count += len(oper['Опер_оснастка']) * koef_30d * koef_vichet_zam
            if name_user not in dict_users_from_mk:
                dict_users_from_mk[name_user] = {'операций': 0, 'переходов': 0, 'материалов': 0, 'документов': 0,
                                                 'инструмента': 0, 'оснастки': 0, 'дсе': 0, 'days': dict()}
            dict_users_from_mk[name_user]['операций'] += oper_count
            dict_users_from_mk[name_user]['переходов'] += pereh_count
            dict_users_from_mk[name_user]['материалов'] += mat_count
            dict_users_from_mk[name_user]['документов'] += docum_count
            dict_users_from_mk[name_user]['инструмента'] += instr_count
            dict_users_from_mk[name_user]['оснастки'] += osnast_count
            dict_users_from_mk[name_user]['дсе'] += 1
            if date_day not in dict_users_from_mk[name_user]['days']:
                dict_users_from_mk[name_user]['days'][date_day] = 0
            dict_users_from_mk[name_user]['days'][date_day] += 1

            dict_rez_napr[month]['napr'][napr]['операций'] += oper_count
            dict_rez_napr[month]['napr'][napr]['переходов'] += pereh_count
            dict_rez_napr[month]['napr'][napr]['материалов'] += mat_count
            dict_rez_napr[month]['napr'][napr]['документов'] += docum_count
            dict_rez_napr[month]['napr'][napr]['инструмента'] += instr_count
            dict_rez_napr[month]['napr'][napr]['оснастки'] += osnast_count
            dict_rez_napr[month]['napr'][napr]['дсе'] += 1

        for user in dict_users_from_mk:
            if user not in dict_rez_users[month]['users']:
                dict_rez_users[month]['users'][user] = {'операций': 0, 'переходов': 0, 'материалов': 0, 'документов': 0,
                                                        'инструмента': 0, 'оснастки': 0, 'дсе': 0, 'дсе_в_день': dict()}
            dict_rez_users[month]['users'][user]['операций'] += dict_users_from_mk[user]['операций']
            dict_rez_users[month]['users'][user]['переходов'] += dict_users_from_mk[user]['переходов']
            dict_rez_users[month]['users'][user]['материалов'] += dict_users_from_mk[user]['материалов']
            dict_rez_users[month]['users'][user]['документов'] += dict_users_from_mk[user]['документов']
            dict_rez_users[month]['users'][user]['инструмента'] += dict_users_from_mk[user]['инструмента']
            dict_rez_users[month]['users'][user]['оснастки'] += dict_users_from_mk[user]['оснастки']
            dict_rez_users[month]['users'][user]['дсе'] += dict_users_from_mk[user]['дсе']
            for day in dict_users_from_mk[name_user]['days']:
                if day not in dict_rez_users[month]['users'][user]['дсе_в_день']:
                    dict_rez_users[month]['users'][user]['дсе_в_день'][day] = 0
                dict_rez_users[month]['users'][user]['дсе_в_день'][day] += dict_users_from_mk[name_user]['days'][day]

    for month in dict_rez_users:
        for user in dict_rez_users[month]['users']:
            dse_per_day = 0
            for day in dict_rez_users[month]['users'][user]['дсе_в_день']:
                dse_per_day += dict_rez_users[month]['users'][user]['дсе_в_день'][day]
            dse_per_day = round(dse_per_day / len(dict_rez_users[month]['users'][user]['дсе_в_день']), 1)
            dict_rez_users[month]['users'][user]['дсе_в_день'] = dse_per_day
    for napr in dict_count_dse_per_napr:
        if dict_count_dse_per_napr[napr]['мк'] == 0:
            dict_count_dse_per_napr[napr]['aver'] = 0
            dict_count_dse_per_napr[napr]['вес_ед'] = 0
        else:
            dict_count_dse_per_napr[napr]['aver'] = round(
                dict_count_dse_per_napr[napr]['дсе'] / dict_count_dse_per_napr[napr]['мк'], 2)
            dict_count_dse_per_napr[napr]['вес_ед'] = round(
                dict_count_dse_per_napr[napr]['вес_ед'] / dict_count_dse_per_napr[napr]['мк'], 2)
    return dict_rez_users, dict_rez_napr


def virabotka_top(self: mywindow, data_nach, data_kon, tip, *args):
    dict_users, dict_napr = calc_tehpodgotovka_per_month(self.bd_naryad, self.bd_users, self.db_resxml, self.db_dse,
                                                         data_nach, data_kon, tip, *args)
    if 'По направлениям' in tip:
        table_rez = [['Месяц', 'Направление']]
        set_keys = set()
        for month in dict_napr:
            for napr in dict_napr[month]['napr']:
                for key in dict_napr[month]['napr'][napr]:
                    set_keys.add(key)
        for key in sorted(list(set_keys)):
            table_rez[0].append(key)
        for month in dict_napr:
            for napr in dict_napr[month]['napr']:
                tmp_list = [month, napr]
                for field in table_rez[0][2:]:
                    if field in dict_napr[month]['napr'][napr]:
                        tmp_list.append(round(dict_napr[month]['napr'][napr][field], 2))
                    else:
                        tmp_list.append(0)
                table_rez.append(tmp_list)
    if 'По сотрудникам' in tip:
        table_rez = [['Месяц', 'Сотрудник']]
        set_keys = set()
        for month in dict_users:
            for user in dict_users[month]['users']:
                for key in dict_users[month]['users'][user]:
                    set_keys.add(key)
        for key in sorted(list(set_keys)):
            table_rez[0].append(key)
        for month in dict_users:
            for user in dict_users[month]['users']:
                tmp_list = [month, user]
                for field in table_rez[0][2:]:
                    if field in dict_users[month]['users'][user]:
                        tmp_list.append(round(dict_users[month]['users'][user][field], 2))
                    else:
                        tmp_list.append(0)
                table_rez.append(tmp_list)
    table_rez.append(['' for _ in table_rez[0]])
    table_rez.append(['' for _ in table_rez[0]])
    return table_rez


def divergence_of_date_proj(self: mywindow, data_nach, data_kon, *args):
    def check_date_zp(item, tmp_dict):
        if F.is_date(item['Дата_ЗП'], "%Y-%m-%d"):
            tmp_dict['Дата_ЗП'] = item['Дата_ЗП']
            return True
        if F.is_date(item['Дата_ЗП_2'], "%Y-%m-%d"):
            tmp_dict['Дата_ЗП'] = item['Дата_ЗП_2']
            return True
        return False

    def check_date_kd(item, tmp_dict):
        if F.is_date(item['Дата_КД'], "%Y-%m-%d"):
            tmp_dict['Дата_КД'] = item['Дата_КД']
            return True
        if F.is_date(item['Дата_КД_2'], "%Y-%m-%d"):
            tmp_dict['Дата_КД'] = item['Дата_КД_2']
            return True
        return False

    def check_date_td(item, tmp_dict):
        if F.is_date(item['Дата_ТД'], "%Y-%m-%d"):
            tmp_dict['Дата_ТД'] = item['Дата_ТД']
            return True
        if F.is_date(item['Дата_ТД'], "%Y-%m-%d"):
            tmp_dict['Дата_ТД'] = item['Дата_ТД_2']
            return True
        if F.is_date(item['Дата_ТД_3'], "%Y-%m-%d"):
            tmp_dict['Дата_ТД'] = item['Дата_ТД_3']
            return True
        return False

    def check_date_otgr(item, tmp_dict):
        if F.is_date(item['Дата_отгрузки'], "%Y-%m-%d"):
            tmp_dict['Дата_отгрузки'] = item['Дата_отгрузки']
            return True
        return False

    def check_norm(item, tmp_dict):
        summ = 0
        summ += F.valm(item['Нчас_заг'])
        summ += F.valm(item['Нчас_мехобр'])
        summ += F.valm(item['Нчас_покр'])

        summ += F.valm(item['Нчас_контр'])
        summ += F.valm(item['Нчас_упаковки'])
        summ += F.valm(item['Нчас_вспом'])
        summ += (1 + F.valm(item['Нчас_сб']) * 0.27) / 2  # простои
        summ += F.valm(item['Нчас_сб']) / 2
        summ = round(summ / 8, 1)

        tmp_dict['Смен'] = summ

        tmp_dict['Направление'] = item['Имя']
        tmp_dict['№ERP'] = item['№ERP'] + "_"
        tmp_dict['№проекта'] = item['№проекта'] + "_"
        tmp_dict['Пномер'] = str(item['Пномер']) + "_"
        tmp_dict['Уд.кг.'] = round(F.valm(item['Нчас_сб']) / 16 * PROIZVODITELNOST_POST_SM, 1)
        if summ == 0:
            return False
        return True

    query = f"""SELECT 
        "plan"."Пномер", 
        "пл_оуп"."№проекта", 
        "пл_оуп"."№ERP", 
        "napravl_deyat"."Имя", 
        "пл_заг"."Нчас_заг", 
        "пл_мех"."Нчас_мехобр", 
        "пл_покр"."Нчас_покр", 
        "пл_сб"."Нчас_сб", 
        "пл_отк"."Нчас_контр" , 
        "пл_компл"."Нчас_упаковки", 
        "plan"."Нчас_вспом", 
        "plan"."Фдата_получения_КД" as "Дата_КД", 
        "пл_ко"."Фдата_зав_КДрев2" as "Дата_КД_2", 
        "пл_топ"."Фдата_зав_спецЕРП" as "Дата_ТД",
        "пл_топ"."Дата_МК" as "Дата_ТД_2" ,
        "пл_топ"."Фдата_зав_ТД" as "Дата_ТД_3",
        "пл_оуп"."Дата_заявки_на_произв" as "Дата_ЗП", 
        "plan"."Дата_внесения" as "Дата_ЗП_2",
        "пл_оуп"."Дата_отгрузки_ПУ" as "Дата_отгрузки" 
       
        FROM plan 
        INNER JOIN "пл_ко" ON "пл_ко"."НомПл" = "plan"."Пномер"
        INNER JOIN "пл_топ" ON "пл_топ"."НомПл" = "plan"."Пномер"
        INNER JOIN "пл_оуп" ON "пл_оуп"."НомПл" = plan.Пномер
        INNER JOIN "napravl_deyat" ON "napravl_deyat"."Пномер" = "plan"."Направление_деятельности"
        INNER JOIN "пл_заг"  ON "пл_заг"."НомПл" = "plan"."Пномер"  
        INNER JOIN "пл_мех"  ON "пл_мех"."НомПл" = "plan"."Пномер"  
        INNER JOIN "пл_покр" ON "пл_покр"."НомПл" = "plan"."Пномер"  
        INNER JOIN "пл_сб"   ON "пл_сб"."НомПл" = "plan"."Пномер"  
        INNER JOIN "пл_отк"  ON "пл_отк"."НомПл" = "plan"."Пномер" 
        INNER JOIN "пл_компл" ON "пл_компл"."НомПл" = "plan"."Пномер"
        WHERE "plan"."Статус" IN (2,3,4,7)
"""
    responce = CSQ.custom_request_c(self.db_kplan, query, rez_dict=True)
    all_poz_dict = dict()
    for item in responce:
        tmp_dict = dict()
        if not check_date_zp(item, tmp_dict):
            continue
        if not check_date_kd(item, tmp_dict):
            continue
        if not check_date_td(item, tmp_dict):
            continue
        if not check_date_otgr(item, tmp_dict):
            continue
        if not check_norm(item, tmp_dict):
            continue
        tmp_dict['Время_на_проект_факт_дн'] = (
                    F.strtodate(tmp_dict['Дата_отгрузки']) - F.strtodate(tmp_dict['Дата_ЗП'])).days
        tmp_dict['Время_на_КД_факт_дн'] = (F.strtodate(tmp_dict['Дата_КД']) - F.strtodate(tmp_dict['Дата_ЗП'])).days
        tmp_dict['Время_на_ТД_факт_дн'] = (F.strtodate(tmp_dict['Дата_ТД']) - F.strtodate(tmp_dict['Дата_КД'])).days

        zak_days = 1
        if tmp_dict['Направление'] in self.Data.NAPRAVL_DEYAT:
            if self.Data.NAPRAVL_DEYAT[tmp_dict['Направление']]['Направление'] == 3:
                zak_days = 14
            if self.Data.NAPRAVL_DEYAT[tmp_dict['Направление']]['Направление'] == 1:
                zak_days = 14
            if self.Data.NAPRAVL_DEYAT[tmp_dict['Направление']]['Направление'] == 2:
                zak_days = 2
            tmp_dict['Время_на_материал_факт_дн'] = zak_days

        tmp_dict['Время_на_изгот_остаток'] = (F.strtodate(tmp_dict['Дата_отгрузки']) - F.strtodate(
            tmp_dict['Дата_ТД'])).days - zak_days
        tmp_dict['Дефицит_смен'] = round(tmp_dict['Смен'] - tmp_dict['Время_на_изгот_остаток'])
        tmp_dict['Уд. Дефицит_смен'] = round(tmp_dict['Уд.кг.'] / 1000 * tmp_dict['Дефицит_смен'], 1)
        if tmp_dict['Направление'] not in all_poz_dict:
            all_poz_dict[tmp_dict['Направление']] = [tmp_dict]
        all_poz_dict[tmp_dict['Направление']].append(tmp_dict)
        for key in tmp_dict:
            if F.is_numeric(tmp_dict[key]):
                all_poz_dict[tmp_dict['Направление']][0][key] += tmp_dict[key]
    rez = []
    list_to_del = ["Дата_ЗП",
                   "Дата_КД",
                   "Дата_ТД",
                   "Дата_отгрузки",
                   "№ERP",
                   "№проекта",
                   "Пномер"]
    for key in all_poz_dict:
        for key2 in all_poz_dict[key][0].keys():
            if F.is_numeric(all_poz_dict[key][0][key2]):
                all_poz_dict[key][0][key2] = round(all_poz_dict[key][0][key2] / len(all_poz_dict[key]) - 1, 1)
        rez.append(all_poz_dict[key][0])
        for item in list_to_del:
            rez[-1].pop(item)

    #rez.append(['' for _ in rez[0]])
    #rez.append(['' for _ in rez[0]])
    return rez


def udel_trud_sort_c(self: mywindow, data_nach, data_kon, *args):
    shablon_etaps = dict()
    rez = []
    base_fields = ['Код из бд','Утверждено', 'Выборка,шт.', "Направление", 'Наименование (мин/кг)', 'кг/чел/см_факт', 'кг/чел/см_норм',
         'кг/чел/см_средн', 'кг/чел/см_кпл','внеплан_k']
    dict_shablon_etaps = {_['etap']:0 for _ in self.DICT_OPER_FULL.values() if _['etap'] is not None}
    full_fields = copy.copy(base_fields).extend(list(dict_shablon_etaps.keys()))

    list_tbls = CSQ.get_list_of_tables_c(self.db_kplan)

    
    podrs = CSQ.custom_request_c(self.db_kplan,f"""
SELECT "Пномер",
       "Имя",
       "Имя_поля",
       "Это_группа_сборки",
       poki
  FROM podrazdel WHERE poki = {CFG_o.place.poki} and synthetic = 0;
""",rez_dict= True)

    inner = "\n".join(
        [f''' INNER JOIN "{_["Имя"]}" ON "{_["Имя"]}"."НомПл" = "пл_оуп"."НомПл" ''' for _ in podrs
    ])[:-1]
    select = []
    dinamic_names_fields = []
    group_names_fields = []
    for item in podrs:
        list_names = item["Имя_поля"].split(';')
        for i, name in enumerate(list_names):
            if len(list_names) == 1 or i > 0:
                select.append(f'"{item["Имя"]}"."{name}"')
                dinamic_names_fields.append(name)
            if i>0:
                group_names_fields.append(name)
    select = ", ".join(select)
    
    query = f"""SELECT пл_оуп."№проекта" || '$' || пл_оуп."№ERP" as "Проект", пл_оуп."Количество", plan."Пномер", 
        пл_топ."Вид", пл_ко."Вес_ВО",
     plan."Нчас_вспом", {select}
     FROM пл_оуп
    INNER JOIN "plan" ON "plan"."Пномер"    = "пл_оуп"."НомПл"
    INNER JOIN "пл_топ" ON "пл_топ"."НомПл" = "пл_оуп"."НомПл"
    INNER JOIN "пл_ко"  ON "пл_ко"."НомПл" = "пл_оуп"."НомПл"
    {inner}
    """
    responce = CSQ.custom_request_c(self.db_kplan, query, rez_dict=True)
    dict_kpl = dict()

    template = {'Нчпс': 0, 'Вес': 0, 'Кол_во': 0}
    for field in dinamic_names_fields:
        template[field] = 0
    for item in responce:
        if item['Вид'] not in dict_kpl:

            dict_kpl[item['Вид']] = copy.deepcopy(template)


        kol = F.valm(item['Количество'])
        if kol == 0:
            continue
        dict_kpl[item['Вид']]['Вес'] += F.valm(item['Вес_ВО']) / kol
        for name in dinamic_names_fields:
            dict_kpl[item['Вид']][name] += item[name] / kol

        summ_val = 0
        for name in group_names_fields:
            summ_val += item[name]
        if summ_val == 0:
            continue

        npsm = (F.valm(item['Вес_ВО']) / kol) / (
                    (summ_val / kol) / 8)

        if npsm < 10 or npsm > 300:
            continue
        dict_kpl[item['Вид']]['Нчпс'] += npsm
        dict_kpl[item['Вид']]['Кол_во'] += 1

    for item in dict_kpl:

        if dict_kpl[item]['Кол_во']:
            count_izd = dict_kpl[item]['Кол_во']

            dict_kpl[item]['Вес'] = round(dict_kpl[item]['Вес'] / dict_kpl[item]['Кол_во'], 1)
            dict_kpl[item]['Нчпс'] = round(dict_kpl[item]['Нчпс'] / dict_kpl[item]['Кол_во'], 2)
            for name in dinamic_names_fields:
                dict_kpl[item][name] = round(dict_kpl[item][name] / count_izd, 2)


        else:
            dict_kpl[item]['Вес'] = 0
            for name in dinamic_names_fields:
                dict_kpl[item][name] = 0

    query = CSQ.SqlQuery(
        sqlite=f"""SELECT DISTINCT naryad.Номер_мк, naryad.Пномер, naryad.Дата, naryad.Твремя, naryad.Фвремя, naryad.Фвремя2, 
        naryad.ФИО, naryad.ФИО2, napravlenie.name as Направление, naryad.Опер_время, naryad.Операции, mk.Вес, 
         пл_топ.Вид , mk.Тип  as "Тип_мк" FROM naryad 
    INNER JOIN mk ON mk.Пномер == naryad.Номер_мк 
    INNER JOIN jurnal ON jurnal.Номер_наряда = naryad.Пномер 
    INNER JOIN plan ON plan.Пномер = mk.НомКплан 
    INNER JOIN пл_топ ON пл_топ.НомПл = plan.Пномер 
    INNER JOIN napravl_deyat ON napravl_deyat.Пномер = plan.Направление_деятельности 
    INNER JOIN napravlenie ON napravlenie.Пномер = napravl_deyat.Направление  
    WHERE naryad.Подтвержд_вып == 1 AND datetime(naryad.Дата) > datetime("{data_nach}") 
                    and datetime(naryad.Дата) < datetime("{data_kon}") and mk.Направление != 'ПТ' 
                     and naryad.Внеплан in(10, 0) AND пл_топ.Вид != 1 and plan.poki == {self.place.poki} """,
        postgres=f"""SELECT DISTINCT 
            naryad."Номер_мк", naryad."Пномер", naryad."Дата", naryad."Твремя", naryad."Фвремя", naryad."Фвремя2", 
            naryad."ФИО", naryad."ФИО2", napravlenie."name" as "Направление", naryad."Опер_время", naryad."Операции", mk."Вес", 
         пл_топ."Вид" , mk."Тип"  as "Тип_мк"
    FROM naryad 
    INNER JOIN mk ON "mk"."Пномер" = "naryad"."Номер_мк" 
    INNER JOIN "jurnal" ON "jurnal"."Номер_наряда" = "naryad"."Пномер" 
    INNER JOIN "plan" ON plan.Пномер = mk.НомКплан 
    INNER JOIN "пл_топ" ON "пл_топ"."НомПл" = "plan"."Пномер" 
    INNER JOIN "napravl_deyat" ON "napravl_deyat"."Пномер" = "plan"."Направление_деятельности" 
    INNER JOIN "napravlenie" ON "napravlenie"."Пномер" = "napravl_deyat"."Направление"  
    WHERE "naryad"."Подтвержд_вып" = 1 AND (naryad."Дата")::timestamp > ('{data_nach}')::timestamp 
                    and (naryad."Дата")::timestamp < ('{data_kon}')::timestamp and "mk"."Направление" != 'ПТ' 
                     and naryad."Внеплан" IN (10, 0) AND пл_топ."Вид" != 1 and plan.poki = {self.place.poki} """
    )
    dict_rez = dict()
    responce = CSQ.custom_request_c(self.bd_naryad, query, rez_dict=True,attach_dbs=(self.db_kplan))

    #query = f"""SELECT plan.МК, пл_топ.Вид FROM plan INNER JOIN пл_топ ON пл_топ.НомПл = plan.Пномер WHERE plan.МК != 0 AND пл_топ.Вид != 1"""
    #dict_mk_sort_c = F.deploy_dict_c(CSQ.custom_request_c(self.db_kplan, query, rez_dict=True), 'МК')
    dict_sort_c = self.Data.DICT_VID_PO_NAPR #18.07.25

    list_napr = sorted(list(dict_sort_c.keys()))
    dict_shabl_napr = dict()

    for napr in list_napr:
        dict_shabl_napr[napr] = dict()
        dict_shabl_napr[napr]['etap_fakt'] = copy.deepcopy(dict_shablon_etaps)
        dict_shabl_napr[napr]['etap_fakt_vneplan'] = copy.deepcopy(dict_shablon_etaps)
        dict_shabl_napr[napr]['etap_norm'] = copy.deepcopy(dict_shablon_etaps)
        dict_shabl_napr[napr]['Вес'] = 0
        dict_shabl_napr[napr]['Кол'] = 0

    tmp_dict_mk = dict()
    for item in responce:
        napr_deyat = item['Направление']
        koef_vneplana = 1
        koef_pogr_norm = 1
        try:
            koef_vneplana = \
                self.Data.DICT_NAPRAVL[napr_deyat]['koef_vneplana']
            koef_pogr_norm = \
                self.Data.DICT_NAPRAVL[napr_deyat]['koef_pogr_norm']
        except:
            CQT.msgbox(f'Не корректно занесен направление')
            return
        fvrem = F.valm(item['Фвремя']) + F.valm(item['Фвремя2'])
        tvrem = F.valm(item['Твремя']) * bool(item['ФИО']) + F.valm(item['Твремя']) * bool(item['ФИО2'])
        if fvrem == 0 or tvrem == 0:
            continue
        if item['Номер_мк'] not in tmp_dict_mk:
            tmp_dict_mk[item['Номер_мк']] = {'Вес': item['Вес'],
                                             'Вид': item['Вид'],
                                             'Этапы': copy.deepcopy(dict_shablon_etaps),
                                             'Этапы_нома': copy.deepcopy(dict_shablon_etaps),
                                             'koef_vneplana': koef_vneplana,
                                             'koef_pogr_norm': koef_pogr_norm,
                                             'vneplan':  item['Тип_мк'] != 1}
        koef = tvrem / fvrem
        list_oper = [_.split("$")[-1] for _ in item['Операции'].split("|")]
        list_time = [F.valm(_) for _ in item['Опер_время'].split("|")]
        for i in range(len(list_oper)):
            if list_oper[i] not in self.DICT_OPER_FULL:
                continue
            if len(list_oper) > len(list_time):
                continue
            etap = self.DICT_OPER_FULL[list_oper[i]]['etap']
            if etap is None:
                continue
            time_fact = list_time[i] / koef
            tmp_dict_mk[item['Номер_мк']]['Этапы'][etap] += time_fact
            tmp_dict_mk[item['Номер_мк']]['Этапы_нома'][etap] += list_time[i]


    estimated_vid_rab_names_fact = {v['Имя'] for k, v in self.Data.DICT_GROUP_PODR_VID_RAB_FOR_PLAN.items()
                                    if
                                    v['estimated'] and v['poki'] == CFG_o.place.poki}
    def calc_estimated_etap(etap):
        estimated = False
        if etap in self.Data.DICT_ETAPI_FULL:
            etap_data = self.Data.DICT_ETAPI_FULL[etap]
            if etap_data['sopost_etapov_vo'] is not None:
                sopost_etapov_vo = etap_data['sopost_etapov_vo'].split("|")
                for elem in sopost_etapov_vo:
                    if elem.split('.')[0] in estimated_vid_rab_names_fact:
                        estimated = True
                        break
        return estimated

    for mk in tmp_dict_mk.keys():
        ves = tmp_dict_mk[mk]['Вес'] * KOEF_RASKLADKI
        vid = tmp_dict_mk[mk]['Вид']
        vneplan = tmp_dict_mk[mk]['vneplan']
        try:
            dict_shabl_napr[vid]['Вес'] += ves                
        except:
            pass
        dict_shabl_napr[vid]['Кол'] += 1
        for etap in tmp_dict_mk[mk]['Этапы'].keys():
            if calc_estimated_etap(etap):
                add_fact_time = tmp_dict_mk[mk]['Этапы'][etap] * tmp_dict_mk[mk][
                    'koef_pogr_norm'] * tmp_dict_mk[mk]['koef_vneplana']
                dict_shabl_napr[vid]['etap_fakt'][etap] += add_fact_time
                dict_shabl_napr[vid]['etap_norm'][etap] += tmp_dict_mk[mk]['Этапы_нома'][etap] * tmp_dict_mk[mk][
                    'koef_pogr_norm'] * tmp_dict_mk[mk]['koef_vneplana']
                if vneplan:
                    dict_shabl_napr[vid]['etap_fakt_vneplan'][etap] += add_fact_time
            else:
                dict_shabl_napr[vid]['etap_fakt'][etap] += tmp_dict_mk[mk]['Этапы'][etap] * tmp_dict_mk[mk][
                    'koef_pogr_norm']
                dict_shabl_napr[vid]['etap_norm'][etap] += tmp_dict_mk[mk]['Этапы_нома'][etap] * tmp_dict_mk[mk][
                    'koef_pogr_norm']
    for vid in dict_shabl_napr.keys():
        ves = dict_shabl_napr[vid]['Вес']
        kol_vo = dict_shabl_napr[vid]['Кол']
        fl_approved = dict_sort_c[vid]['Утверждены_нормы']

        if ves == 0:
            continue
        tmp_vals = [vid, fl_approved, kol_vo, self.Data.NAPRAVL_DEYAT_KOD[dict_sort_c[vid]['Направл']]['Направление'],
               dict_sort_c[vid]['Имя'], 0, 0, 0, 0,0]
        tmp = {base_fields[i]: tmp_vals[i] for i in range(len(base_fields))}

        for etap in dict_shabl_napr[vid]['etap_fakt'].keys():
            if etap in ['Вес', 'Кол']:
                continue
            dict_shabl_napr[vid]['etap_fakt'][etap] = round(dict_shabl_napr[vid]['etap_fakt'][etap] / ves, 1)
            dict_shabl_napr[vid]['etap_norm'][etap] = round(dict_shabl_napr[vid]['etap_norm'][etap] / ves, 1)
            dict_shabl_napr[vid]['etap_fakt_vneplan'][etap] = round(dict_shabl_napr[vid]['etap_fakt_vneplan'][etap] / ves, 1)

        summ_estimated_fakt_vneplan = 0
        for etap,val in dict_shabl_napr[vid]['etap_fakt_vneplan'].items():
             if calc_estimated_etap(etap):
                 summ_estimated_fakt_vneplan += val
        summ_estimated_fakt = 0
        for etap,val in dict_shabl_napr[vid]['etap_fakt'].items():
             if calc_estimated_etap(etap):
                 summ_estimated_fakt += val
        summ_estimated_norm  = 0
        for etap,val in dict_shabl_napr[vid]['etap_norm'].items():
             if calc_estimated_etap(etap):
                 summ_estimated_norm += val

        if summ_estimated_fakt:

            tmp['кг/чел/см_факт'] = 0
            tmp['кг/чел/см_норм'] = 0
            tmp['кг/чел/см_средн'] = 0
            tmp['кг/чел/см_кпл'] = 0
            tmp['внеплан_k'] = 0
            tmp['внеплан_k'] = round(summ_estimated_fakt_vneplan/summ_estimated_fakt,2)
            if vid in dict_kpl:
                tmp['кг/чел/см_кпл'] = dict_kpl[vid]['Нчпс']
            if summ_estimated_fakt > 0:
                tmp['кг/чел/см_факт'] = round(480 / summ_estimated_fakt)
            if summ_estimated_norm > 0:
                tmp['кг/чел/см_норм'] = round(480 / summ_estimated_norm)

            if tmp['кг/чел/см_факт'] != 0 and tmp["кг/чел/см_кпл"] != 0:
                tmp['кг/чел/см_средн'] = round((tmp['кг/чел/см_факт'] + tmp["кг/чел/см_кпл"]) / 2, 1)

            if tmp['кг/чел/см_факт'] == 0:
                tmp['кг/чел/см_средн'] = tmp["кг/чел/см_кпл"]
            if tmp["кг/чел/см_кпл"] == 0:
                tmp['кг/чел/см_средн'] = tmp['кг/чел/см_факт']

        dict_shabl_napr[vid]['Вес'] = '*'

        for rez_etap in dict_shablon_etaps.keys():
            tmp[rez_etap] = 0
            if dict_shabl_napr[vid]['etap_fakt'][rez_etap] == 0 and dict_shabl_napr[vid]['etap_norm'][rez_etap] != 0:
                tmp[rez_etap] = dict_shabl_napr[vid]['etap_norm'][rez_etap]
            if dict_shabl_napr[vid]['etap_fakt'][rez_etap] != 0 and dict_shabl_napr[vid]['etap_norm'][rez_etap] == 0:
                tmp[rez_etap] = dict_shabl_napr[vid]['etap_fakt'][rez_etap]
            if dict_shabl_napr[vid]['etap_fakt'][rez_etap] != 0 and dict_shabl_napr[vid]['etap_norm'][rez_etap] != 0:
                tmp[rez_etap] = round((dict_shabl_napr[vid]['etap_fakt'][rez_etap] + dict_shabl_napr[vid]['etap_norm'][rez_etap]) / 2, 3)
        rez.append(tmp)
    llist = F.list_of_dicts_to_list_of_lists(rez)
    for i,it in enumerate(llist[0]):
        llist[0][i] = llist[0][i]+'_мин/кг' if llist[0][i] in dict_shablon_etaps else llist[0][i]

    def fnc_oform(tbl:CQT.QtWidgets.QTableWidget,*args):
        t = CQT.TableContext(tbl)
        t.set_selection_behavior(CQT.SelectionBehaviors.SelectRows)
        t.set_selection_mode(CQT.SelectionModes.ExtendedSelection)


    return llist, fnc_oform


@CQT.onerror
def get_plan_vneplan_data(self, data_nach, data_kon, vid='Все', etap='Сборка+сварка'):
    if vid == '-':
        vid = 'Все'
    if etap == '':
        CQT.msgbox(f'Подразделение не выбрано')
        return [[]]

    def clac_fio_for_pfanal(self, fio):
        if fio != '' and fio in self.Data.ETAP_BY_FIO:
            return True
        return False

    def calc_sb_sv_time_minutes(item, fio_zav):
        summ = 0
        if item['ФИО'] == fio_zav:
            summ += F.valm(item['Твремя']) * clac_fio_for_pfanal(self, item['ФИО'])
        if item['ФИО2'] == fio_zav:
            summ += F.valm(item['Твремя']) * clac_fio_for_pfanal(self, item['ФИО2'])
        return summ

    if "DICT_NN_NTK" not in self.__dict__ or self.DICT_NN_NTK == None:
        self.DICT_NN_NTK = CMS.load_dict_dse(self.db_dse)

    TUPLE_DOUBLE_SHOVOV = (
        'Т3', "Н2", "С7", "С12", "С14", "С15", "С16", "С43", "С21", "С45", "С23", "С25", "С26", "С27", "С39",
        "С40", "У5", "У7", "У8", "У10", "Т7", "Т2", "Т8", "Т9", "Т5",)



    query = CSQ.SqlQuery(
        sqlite=f"""SELECT * FROM mnts_plan WHERE 
                    datetime(Дата) >= datetime("{data_nach}") 
                    and datetime(Дата) < datetime("{data_kon}") and poki == {self.place.poki}""",
        postgres=f"""SELECT * FROM mnts_plan 
            WHERE 
                    ("Дата")::timestamp >= ('{data_nach}')::timestamp 
                    and ("Дата")::timestamp < ('{data_kon}')::timestamp and poki = {self.place.poki}"""
    )
    self.list_month_plan  = CSQ.custom_request_c(self.db_kplan, query, rez_dict=True)
    list_month_plan = self.list_month_plan

    if 'list_month_fact' not in self.__dict__ or self.list_month_fact == None:
        get_list_month_fact(self)
    list_month_fact = self.list_month_fact


    rez = [['Месяц', 'Этап', 'Внеплан сумма, н-см./чел.', 'План, н-см./чел.']]
    dict_cat_vnepl = dict()
    list_by_vid_rab = []

    list_kat_vnepl = [ _['value'] for _ in self.Data.KAT_VNEPL if _['kod'] > 0]
    dict_type_mk_names = self.Data.DICT_TYPE_MK_NAMES

    dict_type_dorez = self.Data.DICT_TYPE_DOREZ

    dict_type_dorez_names = F.deploy_dict_c(dict_type_dorez, 'Имя')
    dict_type_dorez_nums = F.deploy_dict_c(dict_type_dorez, 'Пномер')

    dict_type_dorab_ = self.Data.DICT_TYPE_DORAB

    dict_type_dorab_names = F.deploy_dict_c(dict_type_dorab_
                                            , 'Имя')
    dict_type_dorab_nums = F.deploy_dict_c(dict_type_dorab_
                                           , 'Пномер')
    if 'dict_dorezok' not in self.__dict__ or self.dict_dorezok == None:
        self.dict_dorezok = F.deploy_dict_c(CSQ.custom_request_c(self.bd_naryad,
                                                                 f"""SELECT "дорезки_мк"."Номер_мк", "тип_дорезок"."Имя" 
         FROM "дорезки_мк" 
         INNER JOIN "тип_дорезок" ON "тип_дорезок"."Пномер" = "дорезки_мк"."Причина";""", rez_dict=True),
                                   "Номер_мк")
    dict_dorezok = self.dict_dorezok
    # TODO ПРИВЯЗАТЬ КАТЕГОРИИ ДОРЕЗОК И ДОРАБОТОК В ОТЧЕТ ЧЕРЕЗ ОБЩИЙ ВИД
    for kat in list_kat_vnepl:
        if 'не использовать' in kat.lower():
            continue
        rez[0].append(kat)
        dict_cat_vnepl[kat] = 0

    for name in dict_type_dorez_names:
        name_full = 'Дорезка_' + name
        rez[0].append(name_full)
        dict_cat_vnepl[name_full] = 0
    rez[0].append('Дорезка')
    dict_cat_vnepl['Дорезка'] = 0
    for name in dict_type_dorab_names:
        if name == '':
            name_full = 'Доработка(без дорезки)'
        else:
            name_full = 'Доработка_' + name
        rez[0].append(name_full)
        dict_cat_vnepl[name_full] = 0
    rez[0].append('Испытания')
    dict_cat_vnepl['Испытания'] = 0
    rez[0].append('Покрытие')
    dict_cat_vnepl['Покрытие'] = 0
    # не работал тип
    # dict_cat_vnepl["Доработка(без дорезки)"] = 0
    # rez[0].append("Доработка(без дорезки)")
    # ===============================
    for item in list_month_plan:
        for kat in dict_cat_vnepl.keys():
            dict_cat_vnepl[kat] = 0

        data = item['Дата']
        for mk in list_month_fact:
            if mk['Направление'] == vid or vid == 'Все':
                dat_str = mk['Дата_завершения']
                dat_f = \
                F.start_end_dates_c(F.strtodate(dat_str, "%Y-%m-%d %H:%M:%S"), '', vid='m', format_out="%Y-%m-%d")[
                    0]

        nach_data, kon_data = F.start_end_dates_c(F.strtodate(data, "%Y-%m-%d"), '', vid='m',
                                                  format_out="%Y-%m-%d %H:%M:%S")
        postfix = ''
        if vid != 'Все':
            postfix = f'napravlenie.name = "{vid}" AND '

        DICT_VID_NAPR = F.deploy_dict_c(
            CSQ.custom_request_c(self.db_kplan, f"""SELECT "НомПл", "Вид" FROM пл_топ;""", rez_dict=True), 'НомПл')
        place = USRCNF.Config.place #17.04.2026
        unconfirm_work_code = place.КодыНарядов.НеподтвержденныйВнеплан
        poki = place.poki
        query = CSQ.SqlQuery(
            sqlite=f"""SELECT DISTINCT napravlenie.name,
                                    naryad.Пномер, naryad.Твремя, naryad.Норма_времени,  naryad.Номер_мк, naryad.Внеплан, 
                        naryad.ФИО  as ФИО , naryad.ФИО2  as ФИО2, 
                                    naryad.Фвремя, naryad.Фвремя2, naryad.Примечание,naryad.ДСЕ,naryad.ДСЕ_ID,naryad.Опер_колво,
                                    naryad.Профессии, naryad.Операции, naryad.Опер_время, naryad.Виды_работ, mk.Вид, mk.Направление, 
                                     Тип_мк.Имя as Тип, тип_доработок.Имя as Доработка, naryad.Коэфф_сложности,
                        mk.Вес, 
                                CASE WHEN знпр.№ERP IS NOT NULL 
                       THEN знпр.№ERP 
                       ELSE mk.Номер_заказа 
                       END AS Номер_заказа,  
                       
                         CASE WHEN знпр.№проекта IS NOT NULL 
                       THEN знпр.№проекта 
                       ELSE mk.Номер_проекта 
                       END AS Номер_проекта,  
                       
                        mk.Дата_завершения, mk.Количество, 
                        mk.Номенклатура, mk.НомКплан, jurnal.Пномер as ПномерЖ, jurnal.Дата as Дата_журнал , jurnal.ФИО as fio_jur_zav, 
                        "" as Дата_выгрузки_ЕРП, "" as ФИО_выгрузки_ЕРП, 0 as Минут_выгружено_ЕРП, "" as base_ERP, 
                        category_vnepl.value as Категория_внепл , 
                        naryad.Подтвержд_вып_дата as Подтвержд_вып_дата ,
                        mk.Дата as Дата_мк,
                        mk.Дата as ДатаМК
                        FROM jurnal 
                                    INNER JOIN naryad ON jurnal.Номер_наряда = naryad.Пномер  
                                    INNER JOIN mk ON mk.Пномер = naryad.Номер_мк  
                                    LEFT JOIN category_vnepl ON category_vnepl.kod = naryad.Категория_внепл AND (category_vnepl.poki = {poki} OR category_vnepl.poki IS NULL) 
                                    INNER JOIN Тип_мк ON Тип_мк.Пномер = mk.Тип 
                                    INNER JOIN тип_доработок ON тип_доработок.Пномер = mk.Тип_доработки  
                                    LEFT JOIN plan ON plan.Пномер = mk.НомКплан  
                                    LEFT JOIN пл_оуп ON пл_оуп.НомПл = mk.НомКплан 
                                    LEFT JOIN знпр ON знпр.s_num = пл_оуп.Пномер_ЗП 
                                    left join napravl_deyat on napravl_deyat.Пномер = plan.Направление_деятельности
                                    left join napravlenie on napravlenie.Пномер = napravl_deyat.Направление
                        WHERE {postfix} naryad.Внеплан != {unconfirm_work_code} AND naryad.Подтвержд_вып == 1 AND naryad.Аутсорсинг == 0 and 
                        jurnal.Статус == "Завершен" and plan.poki == {poki} and datetime(jurnal.Дата) >= datetime("{nach_data}") 
                        and datetime(jurnal.Дата) <= datetime("{kon_data}")
            """,
            postgres=f"""SELECT DISTINCT napravlenie.name,
                                    naryad."Пномер", naryad."Твремя", naryad."Норма_времени",  naryad."Номер_мк", naryad."Внеплан", 
                        naryad."ФИО"  as "ФИО", 
                        naryad."ФИО2" as "ФИО2", 
                                    naryad."Фвремя", naryad."Фвремя2", naryad."Примечание",naryad."ДСЕ",naryad."ДСЕ_ID",naryad."Опер_колво",
                                    naryad."Профессии", naryad."Операции", naryad."Опер_время", naryad."Виды_работ", mk."Вид", mk."Направление", 
                                     Тип_мк."Имя" as "Тип", тип_доработок."Имя" as "Доработка", naryad."Коэфф_сложности",
                        mk.Вес, 
                                CASE WHEN знпр."№ERP" IS NOT NULL 
                       THEN знпр."№ERP" 
                       ELSE mk."Номер_заказа" 
                       END AS "Номер_заказа",  
                       
                         CASE WHEN знпр."№проекта" IS NOT NULL 
                           THEN знпр."№проекта" 
                           ELSE mk."Номер_проекта" 
                       END AS "Номер_проекта",  
                       
                        mk."Дата_завершения", mk."Количество", 
                        mk."Номенклатура", 
                        mk."НомКплан", 
                        jurnal."Пномер" as "ПномерЖ", 
                        jurnal."Дата" as "Дата_журнал" , 
                        jurnal."ФИО" as "fio_jur_zav", 
                        '' as "Дата_выгрузки_ЕРП", 
                        '' as "ФИО_выгрузки_ЕРП", 
                        0 as "Минут_выгружено_ЕРП", 
                        '' as "base_ERP", 
                        category_vnepl.value as "Категория_внепл" , 
                        naryad."Подтвержд_вып_дата" as "Подтвержд_вып_дата" ,
                        mk."Дата" as "Дата_мк",
                        mk."Дата" as "ДатаМК",
                        FROM jurnal 
                        INNER JOIN "naryad" ON "jurnal"."Номер_наряда" = "naryad"."Пномер"  
                        INNER JOIN "mk" ON "mk"."Пномер" = "naryad"."Номер_мк"  
                        LEFT JOIN "category_vnepl" ON "category_vnepl"."kod" = "naryad"."Категория_внепл" 
                            AND (category_vnepl."poki" = {poki} OR category_vnepl."poki" IS NULL) 
                        INNER JOIN "Тип_мк" ON "Тип_мк"."Пномер" = "mk"."Тип" 
                        INNER JOIN "тип_доработок" ON "тип_доработок"."Пномер" = "mk"."Тип_доработки"  
                        LEFT JOIN "plan" ON "plan"."Пномер" = "mk"."НомКплан"  
                        LEFT JOIN "пл_оуп" ON "пл_оуп"."НомПл" = "mk"."НомКплан" 
                        LEFT JOIN "знпр" ON "знпр"."s_num" = "пл_оуп"."Пномер_ЗП" 
                        left join napravl_deyat on napravl_deyat."Пномер" = plan."Направление_деятельности"
                        left join napravlenie on napravlenie."Пномер" = napravl_deyat."Направление"
                        WHERE {postfix} naryad."Внеплан" != {unconfirm_work_code} AND "naryad"."Подтвержд_вып" = 1 AND naryad."Аутсорсинг" = 0 and 
                            "jurnal"."Статус" = 'Завершен' 
                            and plan.poki = {poki} 
                            and (jurnal."Дата")::timestamp >= ('{nach_data}')::timestamp 
                            and ("jurnal"."Дата")::timestamp <= ('{kon_data}')::timestamp
            """
        )
        list_zav_nar_po = CSQ.custom_request_c(self.bd_naryad, query, rez_dict=True, attach_dbs=self.db_kplan) # 06.07.2026
        s_num_nars = list({_['Пномер'] for _ in list_zav_nar_po})
        starts_with_params_erp_upload = CSQ.custom_request_c(
            self.bd_naryad,
            f"""SELECT 
                jurnal."Пномер" as "ПномерЖ", 
                jurnal."Дата", 
                jurnal."Номер_наряда", 
                jurnal."ФИО" as "fio_jur_zav", 
                jurnal."Дата_выгрузки_ЕРП", 
                jurnal."ФИО_выгрузки_ЕРП", 
                "jurnal"."Минут_выгружено_ЕРП", 
                "jurnal"."base_ERP"
            FROM "jurnal" 
             WHERE "jurnal"."Номер_наряда" IN ({CSQ.prepare_list_to_tuple(s_num_nars)})
             AND "jurnal"."Статус" = 'Начат' 
             ORDER BY jurnal."Пномер" DESC""",rez_dict=True)

        summ_ves_plan = 0
        summ_ves_vir_vneplan = 0

        l_svar = 0
        set_errors = set()
        etap_user = type_vneplan = ''
        for item_zav_nar in list_zav_nar_po:
            item_zav_nar['Дата_журнал_нач.'] = ''
            item_zav_nar['Дата_журнал_кон.'] = item_zav_nar['Дата_журнал']
            item_zav_nar['Дата_выгрузки_ЕРП'] = ''
            for item_params_erp in starts_with_params_erp_upload:
                if item_params_erp['fio_jur_zav'] == item_zav_nar['fio_jur_zav']:
                    if item_params_erp['Номер_наряда'] == item_zav_nar['Пномер']:
                        if item_params_erp['ПномерЖ'] < item_zav_nar['ПномерЖ']:
                            if item_zav_nar['Дата_журнал_нач.'] == '' or F.strtodate(item_zav_nar['Дата_журнал_нач.']) >  F.strtodate(item_params_erp['Дата']):
                                item_zav_nar['Дата_журнал_нач.'] = item_params_erp['Дата']
                            if item_zav_nar['Дата_журнал_кон.'] == '' or F.strtodate(item_zav_nar['Дата_журнал_кон.']) <  F.strtodate(item_params_erp['Дата']):
                                item_zav_nar['Дата_журнал_кон.'] = item_params_erp['Дата']
                            item_zav_nar['Дата_выгрузки_ЕРП'] = item_zav_nar['Дата_выгрузки_ЕРП'] + ";" + item_params_erp['Дата_выгрузки_ЕРП']
                            item_zav_nar['ФИО_выгрузки_ЕРП'] = item_params_erp['ФИО_выгрузки_ЕРП']
                            item_zav_nar['Минут_выгружено_ЕРП'] += item_params_erp['Минут_выгружено_ЕРП']
                            item_zav_nar['base_ERP'] = item_params_erp['base_ERP']
            item_zav_nar['Дата_выгрузки_ЕРП'] = item_zav_nar['Дата_выгрузки_ЕРП'][1:]

            item_zav_nar['виды_по_напр'] = 1
            if item_zav_nar['НомКплан'] in DICT_VID_NAPR:
                item_zav_nar['виды_по_напр'] = DICT_VID_NAPR[item_zav_nar['НомКплан']]
            fio_zav = item_zav_nar['fio_jur_zav']
            add_time = calc_sb_sv_time_minutes(item_zav_nar, fio_zav)
            if fio_zav not in self.Data.ETAP_BY_FIO:
                CQT.msgbox(f'{fio_zav} не найден в ETAP_BY_FIO')
                return None, None
            etap_user = self.Data.ETAP_BY_FIO[fio_zav]['этап']
            if etap_user == None:
                CQT.msgbox(f'Для {fio_zav} не указан этап в DB dolgn_etap')
                return None, None

            if etap_user != etap and etap != 'Все':
                continue
            try:
                if item_zav_nar['Тип'] == 'Плановая':  # Плановая
                    if item_zav_nar['Внеплан'] in (0,10):
                        summ_ves_plan += add_time
                        list_by_vid_rab.append(['план', etap_user, '', add_time, item_zav_nar])

                    else:  # ===item['Внеплан'] == 2 ===Внеплановый наряд по плановой МК
                        if item_zav_nar['Категория_внепл'] in dict_cat_vnepl:
                            summ_ves_vir_vneplan += add_time
                            list_by_vid_rab.append(
                                ['внеплан', etap_user, item_zav_nar['Категория_внепл'], add_time, item_zav_nar])
                            dict_cat_vnepl[item_zav_nar['Категория_внепл']] += add_time

                else:
                    if item_zav_nar['Тип'] == 'Дорезка':
                        if item_zav_nar['Номер_мк'] not in dict_dorezok:
                            type_vneplan = "Дорезка"
                        else:
                            type_vneplan = 'Дорезка_' + dict_dorezok[item_zav_nar['Номер_мк']]

                            if type_vneplan not in dict_cat_vnepl:
                                type_vneplan = "Дорезка"

                        summ_ves_vir_vneplan += add_time
                        dict_cat_vnepl[type_vneplan] += add_time

                    if item_zav_nar['Тип'] == 'Испытание':
                        type_vneplan = 'Испытания'
                        summ_ves_vir_vneplan += add_time
                        dict_cat_vnepl[type_vneplan] += add_time
                    if item_zav_nar['Тип'] == 'Покрытие':
                        type_vneplan = 'Покрытие'
                        summ_ves_vir_vneplan += add_time
                        dict_cat_vnepl[type_vneplan] += add_time
                    if item_zav_nar['Тип'] == 'Доработка(без дорезки)':
                        type_vneplan = 'Доработка(без дорезки)'
                        if 'Доработка_' + item_zav_nar['Доработка'] in dict_cat_vnepl:
                            type_vneplan = 'Доработка_' + item_zav_nar['Доработка']
                        summ_ves_vir_vneplan += add_time
                        dict_cat_vnepl[type_vneplan] += add_time
                    list_by_vid_rab.append(['внеплан', etap_user, type_vneplan, add_time, item_zav_nar])
            except:
                print(f'err {item_zav_nar}')

        summ_ves_plan = summ_ves_plan / 480
        summ_ves_vir_vneplan = summ_ves_vir_vneplan / 480
        summ_ves_fact = summ_ves_plan + summ_ves_vir_vneplan
        k = 0
        if summ_ves_plan > 0:
            k = summ_ves_fact / summ_ves_plan
        tmp = [data, etap_user,
               round(summ_ves_vir_vneplan, 2), round(summ_ves_plan, 2)]

        for kat in dict_cat_vnepl.keys():
            tmp.append(round(dict_cat_vnepl[kat] / 480, 2))

        rez.append(tmp)
    rez = F.sort_by_column_c(rez,'Месяц',date_time=True,date_format="%Y-%m-%d")
    return rez, list_by_vid_rab
    CQT.msgboxg_get_table_ok_inf(self,'Отладка',
                                 [{'_Тип':_[0],
                                   '_Этап':_[1],
                                   '_Категория_внепл':_[2],
                                   '_add_time': _[3],
                                   **{k:v for k,v in _[4].items()}
                                   } for _ in list_by_vid_rab]
                                 )

def vneplan_po_napravl(self, data_nach, data_kon, vid, etap='Сборка+сварка', generate_graf=True, *args):
    results = get_plan_vneplan_data(self, data_nach, data_kon, vid, etap)
    if results == None:
        return 
    rez, *args = results
    if rez == None:
        return
        # F.save_file('vneplan_data.txt',summ_list_vneplan)
    if generate_graf:

        list_delete = []
        for column in range(1, len(rez[0])):
            delete_ = True
            for row in range(len(rez)):
                if F.valm(rez[row][column]) > 0:
                    delete_ = False
                    break
            if delete_:
                list_delete.append(column)
        rez = F.delete_column(rez, numbers_del=list_delete)
        load_browser(self)
        create_gant(self, rez, vid)
        rez.append(['' for _ in rez[0]])
        rez.append(['' for _ in rez[0]])
    return rez



def clear_graf(self):
    try:
        self.parent_for_grafic.removeWidget(self.toolbar)
        self.parent_for_grafic.removeWidget(self.canvas)
    except:
        pass
    try:
        self.parent_for_grafic.removeWidget(self.browser)
    except:
        pass


@CQT.onerror
def SHABLON_NEW_REPORT(self, data_nach, data_kon, podrazd='-', *args):
    PRJ = CFG_prj
    query = CSQ.SqlQuery(
        sqlite=f""" """,
        postgres=f""" """
    )
    resp = [{'': 'Ошибка загрузки данных'}]
    resp = CSQ.custom_request_c(PRJ.db_naryad, query, rez_dict=True, attach_dbs=PRJ.db_kplan)
    resp = []

    def fnc_oform(tbl:CQT.QtWidgets.QTableWidget):
        t = CQT.TableContext(tbl)
        for row in t.rows():
            pass
        t.hide_if_not_dev(CFG,forced_text=True)

    self.DICT_ALIASES_FIELDS_REPORT = dict()
    return resp, fnc_oform

@CQT.onerror
def weight_by_closed_mk(self, data_nach, data_kon, podrazd='-', *args):
    PRJ = CFG_prj
    dt_nach = F.strtodate(data_nach)
    dt_kon = F.strtodate(data_kon)
    resp = [{'':'Ошибка загрузки данных'}]
    query = CSQ.SqlQuery(
        sqlite=f"""SELECT 
        
        mk."НомКплан" as "НомКплан", 
        mk."Пномер" as "Пномер", 
        Тип_мк."Имя" as "Тип", 
        napravlenie."name" as "Направление", 
        napravl_deyat."Имя" as "НД", 
        виды_по_направлению."Имя" as "Техн. вид", 
        виды_по_направлению."кг_на_пост_см" as "Техн. вид\nкг/пост/см", 
        mk."Вес" as "_Вес",
        mk."Дата_завершения" as "Дата_завершения",
        mk.xml as "_xml", 
        zagot."Вес_по_рес" as "_Вес_по_рес",
        '' as summ_ves,
        '' as ves_xml_met,
        знпр."№ERP" as "№ERP",
        знпр."№проекта" as "№проекта",
        пл_оуп."Номенклатура_ЕРП" as "Номенклатура_ЕРП",
        mk."Примечание" as "МК Примечание"
        
         FROM mk 
         LEFT JOIN plan ON plan."Пномер" = mk."НомКплан" 
        LEFT JOIN zagot ON zagot."Ном_МК" = mk."Пномер"      
        LEFT JOIN Тип_мк ON Тип_мк."Пномер" = mk."Тип"      
        LEFT JOIN napravl_deyat ON napravl_deyat."Пномер" = plan."Направление_деятельности"      
        LEFT JOIN napravlenie ON napravlenie."Пномер" = napravl_deyat."Направление"      
        LEFT JOIN пл_оуп ON пл_оуп."НомПл" = mk."НомКплан" 
        LEFT JOIN пл_топ ON пл_топ."НомПл" = mk."НомКплан" 
        LEFT JOIN виды_по_направлению ON виды_по_направлению."Пномер" = пл_топ."Вид" 
        LEFT JOIN знпр ON знпр."s_num" = пл_оуп."Пномер_ЗП" 
         
         WHERE  (date(mk."Дата_завершения") BETWEEN 
         "{F.datetostr(dt_nach,"%Y-%m-%d")}" AND "{F.datetostr(dt_kon,"%Y-%m-%d")}" )
         and plan.poki = {self.place.poki} order by date(mk."Дата_завершения")
         ;""",
        postgres=f""" """
    )

    resp = CSQ.custom_request_c(PRJ.db_naryad, query, rez_dict=True, attach_dbs=PRJ.db_kplan)

    for mk in resp:
        summ_ves = 0
        ves_xml_met = 0

        summ_ves = mk['_Вес'] * KOEF_RASKLADKI
        if F.valm(mk['_xml']) == 0:
            if F.valm(mk['_Вес_по_рес']) == 0:
                ves_xml_met = F.valm(mk['_Вес'])
            else:
                ves_xml_met = F.valm(mk['_Вес_по_рес'])
        else:
            ves_xml_met = F.valm(mk['_xml'])
        mk['summ_ves'] = summ_ves
        mk['ves_xml_met'] = ves_xml_met

    def fnc_oform(tbl:CQT.QtWidgets.QTableWidget):
        t = CQT.TableContext(tbl)
        for row in t.rows():
            pass
        t.hide_if_not_dev(CFG,forced_text=True)

    self.DICT_ALIASES_FIELDS_REPORT = {
        'summ_ves':'Факт, уд.кг.',
    'ves_xml_met':'По xml,кг.',
    }
    return resp, fnc_oform

@CQT.onerror
def diver_trdz_1c_mes(self, data_nach, data_kon, podrazd='-', *args):
    PRJ = CFG_prj
    query = CSQ.SqlQuery(
        sqlite=f"""SELECT знпр.Ref_Key_py as "_ref_zp", jurnal.Пномер as "_id_jur",
     знпр.№ERP as ПУ, знпр.№проекта as "Проект", plan.Пномер as "КПЛ",
     mk.Пномер as "МК",   jurnal.ФИО, "" as Должность, 
     "" as Подразделение, naryad.Пномер as "Наряд", 
     jurnal.Дата as Дата,
    jurnal.Подытог_нормы AS "Минут\nнормы",
    "" as "Расхождениe\nнаряд",
    jurnal.Минут_выгружено_ЕРП AS "Выгружено\n ЕРП(МЕС)",
    "" as "Расхождениe\nвыгрузка",
     "" as "Труды\nв ЕРП"
     FROM jurnal INNER JOIN naryad ON jurnal.Номер_наряда = naryad.Пномер  
     INNER JOIN mk ON mk.Пномер = naryad.Номер_мк
     INNER JOIN Тип_мк ON Тип_мк.Пномер = mk.Тип
     LEFT JOIN plan ON plan.Пномер = mk.НомКплан 
     LEFT JOIN пл_оуп ON пл_оуп.НомПл = plan.Пномер
     LEFT JOIN знпр ON знпр.s_num = пл_оуп.Пномер_ЗП
    WHERE jurnal.Подытог <> 0 AND jurnal.Статус = 'Начат'   and mk.Пномер != 0  AND plan.poki = {self.place.poki}
    and datetime(jurnal.Дата) > datetime("{data_nach}") 
    and datetime(jurnal.Дата) <= datetime("{data_kon}") ;""",
        postgres=f"""SELECT 
            знпр."Ref_Key_py" as "_ref_zp", 
            jurnal."Пномер" as "_id_jur",
            знпр."№ERP" as "ПУ", 
            знпр."№проекта" as "Проект", 
            plan.Пномер as "КПЛ",
            mk."Пномер" as "МК",   
            jurnal."ФИО", 
            '' as "Должность", 
            '' as "Подразделение", 
            naryad."Пномер" as "Наряд", 
            jurnal."Дата" as "Дата",
            jurnal."Подытог_нормы" AS "Минут\nнормы",
            '' as "Расхождениe\nнаряд",
            jurnal."Минут_выгружено_ЕРП" AS "Выгружено\n ЕРП(МЕС)",
            '' as "Расхождениe\nвыгрузка",
            '' as "Труды\nв ЕРП"
     FROM "jurnal" 
     INNER JOIN "naryad" ON jurnal."Номер_наряда" = "naryad"."Пномер"  
     INNER JOIN "mk" ON mk."Пномер" = "naryad"."Номер_мк"
     INNER JOIN "Тип_мк" ON Тип_мк."Пномер" = "mk"."Тип"
     LEFT JOIN "plan" ON plan."Пномер" = "mk"."НомКплан" 
     LEFT JOIN "пл_оуп" ON пл_оуп."НомПл" = "plan"."Пномер"
     LEFT JOIN "знпр" ON знпр."s_num" = "пл_оуп"."Пномер_ЗП"
    WHERE "jurnal"."Подытог" <> 0 
        AND "jurnal"."Статус" = 'Начат' 
        and "mk"."Пномер" != 0  
        AND plan.poki = {self.place.poki}
        and ("jurnal"."Дата")::timestamp > ('{data_nach}')::timestamp 
        and ("jurnal"."Дата")::timestamp <= ('{data_kon}')::timestamp ;"""
    )
    rez_jur = CSQ.custom_request_c(PRJ.db_naryad, query, rez_dict=True, attach_dbs=PRJ.db_kplan)
    for i in range(len(rez_jur)):
        fio = rez_jur[i]['ФИО']
        if fio in self.DICT_EMPLOEE_FULL_WITH_DEL:
            rez_jur[i]["Подразделение"] = self.DICT_EMPLOEE_FULL_WITH_DEL[fio]["Подразделение"]
            rez_jur[i]["Должность"] = self.DICT_EMPLOEE_FULL_WITH_DEL[fio]["Должность"]

    list_zp_ref = list(set([_['_ref_zp'] for _ in rez_jur]))
    list_zp_ref_str_name = [(f'Расп{i}',_) for i,_ in enumerate( list_zp_ref)]
    wet_req_text = f"""
            ВЫБРАТЬ
            ПРЕДСТАВЛЕНИЕ(УНИКАЛЬНЫЙИДЕНТИФИКАТОР(ЭтапПроизводства2_2Трудозатраты.Ссылка.Распоряжение)) КАК _ЗП,
            ЭтапПроизводства2_2Трудозатраты.ВидРабот КАК ВидРабот,
            ЭтапПроизводства2_2Трудозатраты.Количество КАК Количество,
            ЭтапПроизводства2_2Трудозатраты.Исполнитель КАК Исполнитель,
            ЭтапПроизводства2_2Трудозатраты.ДатаВыполнения КАК ДатаВыполнения,
            ЭтапПроизводства2_2Трудозатраты.НомерЧертежа КАК НомерЧертежа
        
        ИЗ
            Документ.ЭтапПроизводства2_2.Трудозатраты КАК ЭтапПроизводства2_2Трудозатраты
        ГДЕ
            ЭтапПроизводства2_2Трудозатраты.Ссылка.Распоряжение В ( {', '.join([f'&{_[0]}' for _ in list_zp_ref_str_name])})
    """
    refs = APIERP.Refs_wet(wet_req_text)
    for it in list_zp_ref_str_name:
        ref_res = APIERP.Ref_wet(it[0], 'Документы.ЗаказНаПроизводство2_2', it[1])
        refs.add_ref(ref_res)

    key, data_rez = APIERP.get_wet_request(wet_req_text, refs=refs)

    if key == 200:
        list_etaps = data_rez['data']
    else:
        CQT.msgbox(f'Ошибка {key}')
        return
    dict_data_erp = dict()
    for it in list_etaps:
        key_row = it['НомерЧертежа']
        if '_' not in key_row:
            continue
        id_j_erp = key_row.split('_')[0]
        if id_j_erp not in  dict_data_erp:
            dict_data_erp[id_j_erp] = 0
        dict_data_erp[id_j_erp] += it['Количество']

    for it in rez_jur:
        id_jur_str = str( it['_id_jur'])
        if id_jur_str in dict_data_erp:
            it["Труды\nв ЕРП"] = round(dict_data_erp[id_jur_str],2)
            if round(it["Труды\nв ЕРП"],1) != round(it["Минут\nнормы"],1):
                it["Расхождениe\nнаряд"] = round(it["Труды\nв ЕРП"]-it["Минут\nнормы"],2)
            if round(it["Труды\nв ЕРП"],1) != round(it["Выгружено\n ЕРП(МЕС)"],1):
                it["Расхождениe\nвыгрузка"] = round(it["Труды\nв ЕРП"]-it["Выгружено\n ЕРП(МЕС)"],2)




    def fnc_oform(tbl:CQT.QtWidgets.QTableWidget):
        t = CQT.TableContext(tbl)
        for row in t.rows():
            delta = row.value("Расхождениe\nнаряд")
            if delta:
                row.set_color_background(*CMS.Color_tbl(10).as_color_o.rgba, col_name="Минут\nнормы")

            delta = row.value("Расхождениe\nвыгрузка")
            if delta:
                if F.valm(delta) > 0.1:
                    row.set_color_background(*CMS.Color_tbl(10).as_color_o.rgba, col_name="Выгружено\n ЕРП(МЕС)")
        t.hide_if_not_dev(CFG,forced_text=True)

    return rez_jur, fnc_oform

@CQT.onerror
def trudozatraty(self, data_nach, data_kon, podrazd='-', *args, podrazd_key=None):

    def _labor_costs_staff(self, day: datetime.date):
        next_day = (day + timedelta(days=1)).isoformat()
        query = """
                WITH contracts AS (SELECT h.*, \
                                          ROW_NUMBER() OVER (
                    PARTITION BY h."ФизическоеЛицо_Key", h."Сотрудник_Key"
                    ORDER BY h."Период" DESC, h.id DESC
                ) AS contract_rank \
                                   FROM "КадроваяИстория" h \
                                   WHERE h."Организация_Key" = ? \
                                     AND h."Период" < ? \
                                     AND h."Событие" <> 'Неподтвержденные данные'), \
                     staff AS (SELECT c.*, \
                                      ROW_NUMBER() OVER (
                    PARTITION BY c."ФизическоеЛицо_Key"
                    ORDER BY CASE WHEN c."Событие" = 'Увольнение' THEN 1 ELSE 0 END,
                             c."Период" DESC, c.id DESC
                ) AS staff_rank \
                               FROM contracts c \
                               WHERE c.contract_rank = 1)
                SELECT p."Наименование"               AS "ФИО", \
                       s."ФизическоеЛицо_Key"         AS "ID_ФизЛица",
                       d."Наименование"               AS "Подразделение", \
                       d."Подразделение_Key",
                       COALESCE(j."Наименование", '') AS "Должность", \
                       s."Событие"
                FROM staff s
                         INNER JOIN "ФизическиеЛица" p ON p."ФизическоеЛицо_Key" = s."ФизическоеЛицо_Key"
                         JOIN "Подразделения" d ON d."Подразделение_Key" = s."Подразделение_Key"
                    AND d."Организация_poki" = ?
                         LEFT JOIN "Должности" j ON j."Ref_Key" = s."Должность_Key"
                    AND j."Организация_Key" = s."Организация_Key"
                    AND j."Подразделение_Key" = s."Подразделение_Key"
                WHERE s.staff_rank = 1
                ORDER BY p."Наименование" \
                """
        return CSQ.custom_request_c(self.bd_users, query, rez_dict=True,
                                    list_of_lists_c=[[self.place.Организация_Key, next_day, self.place.poki]])

    def refresh_labor_costs_departments(self, *args):
        if CQT.CustLabel(self.ui.lbl_sort_c_report).get_user_data() != 'labor_costs':
            return
        date_start = self.ui.le_start_of_period.text()
        date_end = self.ui.le_end_of_period.text()
        rows = []
        if F.is_date(date_start) and F.is_date(date_end):
            day = F.strtodate(date_start).date()
            if day == F.strtodate(date_end).date():
                rows = _labor_costs_staff(self, day)
        cmb = self.ui.cmb_podrazdelenie
        selected_key = cmb.currentData(QtCore.Qt.UserRole)
        with QtCore.QSignalBlocker(cmb):
            cmb.clear()
            cmb.addItem('')
            for name, key in sorted({(row['Подразделение'], row['Подразделение_Key']) for row in rows or []}):
                cmb.addItem(name, key)
            cmb.setCurrentIndex(max(0, cmb.findData(selected_key)))
            cmb.setDisabled(False)

    LIST_UNCHECK_PROF = ['Оператор лазерных установок', 'Инженер-технолог']
    day = F.strtodate(data_nach).date()
    staff = _labor_costs_staff(self, day)
    cmb = self.ui.cmb_gant_tochnost_dat
    cmb.setEnabled(True)
    cmb.clear()
    cmb.addItem('')
    if staff is False or staff is None:
        CQT.msgbox('Не удалось получить кадровую историю для отчёта')
        return
    field = 'Подразделение_Key' if podrazd_key else 'Подразделение'
    selected = podrazd_key or podrazd
    staff = [row for row in staff if row[field] == selected]
    if not staff:
        CQT.msgbox('В подразделении нет сотрудников по кадровой истории на выбранный день')
        return

    day_start = f'{day.isoformat()} 00:00:00'
    day_end = f'{(day + timedelta(days=1)).isoformat()} 00:00:00'
    journal_query = """
                    WITH totals AS (SELECT j."ФИО", \
                                           SUM(j."Подытог")             AS "Сумм_Минут", \
                                           SUM(j."Подытог_нормы")       AS "Сумм_Минут_нормы", \
                                           SUM(j."Минут_выгружено_ЕРП") AS "Минут_выгружено_ЕРП", \
                                           MIN(m."Пномер")              AS "Пномер" \
                                    FROM jurnal j \
                                             INNER JOIN naryad n ON j."Номер_наряда" = n."Пномер" \
                                             INNER JOIN mk m ON m."Пномер" = n."Номер_мк" \
                                    WHERE j."Подытог" <> 0 \
                                      AND j."Статус" = 'Начат' \
                                      AND {journal_date} >= {day_start} AND {journal_date} < {day_end}
                    GROUP BY j."ФИО"
                        )
                    SELECT t.*, m."Номенклатура", m."Номер_заказа", m."Номер_проекта"
                    FROM totals t
                             INNER JOIN mk m ON m."Пномер" = t."Пномер" \
                    """
    query = CSQ.SqlQuery(
        sqlite=journal_query.format(journal_date='datetime(j."Дата")', day_start='datetime(?)', day_end='datetime(?)'),
        postgres=journal_query.format(journal_date='j."Дата"::timestamp', day_start='?::timestamp',
                                      day_end='?::timestamp'),
    )
    rez_jur = CSQ.custom_request_c(self.bd_naryad, query, rez_dict=True, list_of_lists_c=[[day_start, day_end]])
    if rez_jur is False or rez_jur is None:
        CQT.msgbox('Не удалось получить журнал работ для отчёта')
        return

    name_table = day.strftime('mtdz_%Y_%m_01')
    name_column = day.strftime('d_%Y_%m_%d')
    tabel = CSQ.custom_request_c(self.bd_users, f'''
            SELECT "ФИО", "{name_column}" AS "Часы"
            FROM "{name_table}" WHERE "Пномер" > 2
        ''', rez_dict=True)
    names = {' '.join(row['ФИО'].split()) for row in staff}
    minutes_by_name = defaultdict(int)
    for row in tabel or []:
        name = ' '.join((row['ФИО'] or '').split())
        while name and name not in names:
            name = name.rpartition(' ')[0].rstrip()
        if name and F.is_numeric(row['Часы']):
            minutes_by_name[name] += F.valm(row['Часы']) * 60

    self.PROC_OTKL_TRUDOZATRAT = [85, 110]
    journal_by_name = {row['ФИО']: row for row in rez_jur}
    set_mk = set()
    rez = []
    for user in staff:
        fio = user['ФИО']
        minyt = minutes_by_name.get(' '.join(fio.split()), 'Не найден')
        current_user = self.DICT_EMPLOEE_FULL_WITH_DEL.get(fio, {})
        mode = ''
        if current_user.get('ID_ФизЛица') == user['ID_ФизЛица'] and current_user.get('Компания') == self.place.Имя:
            mode = current_user.get('Режим', '')
        work = journal_by_name.get(fio)
        summ_min = 0
        mes_hours = 0
        percentage = 0
        erp_text = '0(0%)'
        if work:
            summ_min = work['Сумм_Минут']
            if F.is_numeric(minyt) and minyt > 0:
                mes_hours = str(round(summ_min / 60, 3)).replace('.', ',')
                percentage = round(summ_min / minyt * 100)
            if user['Должность'] in LIST_UNCHECK_PROF:
                percentage = 100
            set_mk.add('|'.join(str(work[key] or '') for key in ('Пномер', 'Номенклатура', 'Номер_заказа', 'Номер_проекта')))
            norm = work['Сумм_Минут_нормы'] or 0
            if norm > 0:
                erp_min = work['Минут_выгружено_ЕРП'] or 0
                erp_text = f'{erp_min}({round(erp_min / norm * 100)}%)'
        roles = CEMOJ.EmojiMain.ПерсоналРоли
        state = roles.fired if user['Событие'] == 'Увольнение' else roles.active
        rez.append({'': state.symbol,
                    'ФИО': fio,
                    'Должность': user['Должность'],
                    'Подразделение': user['Подразделение'],
                    'Режим': mode,
                    'Сумм_Минут': summ_min,
                    'Табель_Минут': minyt,
                    'МЕС_час': mes_hours,
                    'Соответствие_%': percentage,
                    'Минут_выгружено_ЕРП': erp_text})
    rez = F.sort_by_column_c(rez, 'Соответствие_%')
    cmb.addItems(sorted(set_mk))
    
    def fnc_oform_filter(tbl,tblf, *args):
        t = CQT.TableContext(tblf)
        row = t.get_row(0)
        #row.set_value("",'👷')
        widget:CQT.QtWidgets.QComboBox = row.widget("")
        widget.setCurrentText(row.value(""))
        #CQT.apply_filtr_c(self, tblf,tbl)

    self.filter_combo_dict_widget = {"": None}
    self.fnc_oform_after_filter = fnc_oform_filter
    
    return F.list_of_dicts_to_list_of_lists(rez)


@CQT.onerror
def statistic_normoweight_MK_c(self, data_nach, data_kon, etap, *args):
    minut_smen = 450
    query = CSQ.SqlQuery(
        sqlite=f"""SELECT jurnal.Дата, jurnal.ФИО as ФИОЖ, jurnal.Статус, jurnal.Номер_наряда, 
            naryad.Твремя, naryad.ДСЕ_ID, naryad.Операции,naryad.Опер_время, naryad.Номер_мк, naryad.Внеплан, 
naryad.ФИО  as ФИО , naryad.ФИО2  as ФИО2,  
            naryad.Фвремя, naryad.Фвремя2, naryad.Примечание, naryad.Категория_внепл, naryad.Автор, mk.Вид, 
mk.Вес, mk.Номер_заказа, mk.Номер_проекта, mk.Дата_завершения, mk.Количество FROM jurnal 
            INNER JOIN naryad ON jurnal.Номер_наряда = naryad.Пномер
            INNER JOIN mk ON mk.Пномер = naryad.Номер_мк
            WHERE jurnal.Статус == "Завершен"
        and datetime(mk.Дата_завершения) > datetime("{data_nach}") and datetime(mk.Дата_завершения) < datetime("{data_kon}") 
    AND naryad.Внеплан != 1 AND naryad.Подтвержд_вып == 1""",
        postgres=f"""SELECT 
            jurnal."Дата", 
            jurnal."ФИО" as "ФИОЖ", 
            jurnal."Статус", 
            jurnal."Номер_наряда", 
            naryad."Твремя", 
            naryad."ДСЕ_ID", 
            naryad."Операции",
            naryad."Опер_время", 
            naryad."Номер_мк", 
            naryad."Внеплан", 
            naryad."ФИО"  as "ФИО" , 
            naryad."ФИО2"  as "ФИО2",  
            naryad."Фвремя", naryad."Фвремя2", 
            naryad."Примечание", 
            naryad."Категория_внепл", 
            naryad."Автор", 
            mk."Вид", 
            mk."Вес", 
            mk."Номер_заказа", 
            mk."Номер_проекта", 
            mk."Дата_завершения", 
            mk."Количество" 
        FROM jurnal 
        INNER JOIN "naryad" ON "jurnal"."Номер_наряда" = "naryad"."Пномер"
        INNER JOIN "mk" ON "mk"."Пномер" = "naryad"."Номер_мк"
        WHERE "jurnal"."Статус" = 'Завершен'
        and NULLIF(mk."Дата_завершения", '')::timestamp > ('{data_nach}')::timestamp 
        and NULLIF(mk."Дата_завершения", '')::timestamp < ('{data_kon}')::timestamp 
        AND "naryad"."Внеплан" != 1 AND "naryad"."Подтвержд_вып" = 1;"""
    )
    rez_jur = CSQ.custom_request_c(self.bd_naryad, query, hat_c=True, rez_dict=True)
    if rez_jur == []:
        CQT.msgbox('Пусто')
        return
    maska = ''
    spis_mk = [['Дата_завершения', 'Номер_заказа', 'Номер_проекта', 'Номер_мк', 'Вид', 'Вес', 'Твремя', 'Факт',
                'Эффективность', 'Производительность_теор', 'Производительность_факт', 'Количество']]
    for naryad in rez_jur:
        fio_rc = self.calc_stage(naryad['ФИО'])
        if fio_rc == None:
            print(f"{naryad['ФИО']} не учтен в нарядах, не найден его РЦ")
            continue
        if fio_rc[:4] == self.ui.cmb_podrazdelenie.currentText()[:4]:
            if naryad['Внеплан'] == 0:
                bilo = naryad['Твремя']
                if self.ui.cmb_podrazdelenie.currentText()[:4] == '0103':
                    naryad['Твремя'] = ochistka_normi(self, naryad)
                print(f'уменьшилось на {round((bilo - naryad["Твремя"]) * 100 / bilo)}')

            vrem_fact = naryad['Твремя']
            if naryad['ФИОЖ'] == naryad['ФИО']:
                vrem_fact = naryad['Фвремя']
            if naryad['ФИОЖ'] == naryad['ФИО2']:
                vrem_fact = naryad['Фвремя2']
            spis_mk.append(
                [naryad['Дата_завершения'], naryad['Номер_заказа'], naryad['Номер_проекта'], naryad['Номер_мк'],
                 naryad['Вид'], naryad['Вес'],
                 naryad['Твремя'], vrem_fact,
                 '', '', '', naryad['Количество']])
    spis_mk_sort = F.sort_by_column_c(spis_mk, 'Номер_мк')
    nom_mk = ''
    nk_ves = F.num_col_by_name_in_hat_c(spis_mk_sort, 'Вес')
    nk_nom_mk = F.num_col_by_name_in_hat_c(spis_mk_sort, 'Номер_мк')
    nk_teor = F.num_col_by_name_in_hat_c(spis_mk_sort, 'Твремя')
    nk_fact = F.num_col_by_name_in_hat_c(spis_mk_sort, 'Факт')
    nk_eff = F.num_col_by_name_in_hat_c(spis_mk_sort, 'Эффективность')
    nk_prteor = F.num_col_by_name_in_hat_c(spis_mk_sort, 'Производительность_теор')
    nk_prfact = F.num_col_by_name_in_hat_c(spis_mk_sort, 'Производительность_факт')
    rez = [['Дата_завершения', 'Номер_заказа', 'Номер_проекта', 'Номер_мк', 'Вид', 'Вес', 'Твремя смен', 'Факт смен',
            'Эффективность', 'Производительность_теор кг/пост/смену', 'Производительность_факт кг/пост/смену',
            'Количество']]
    for i in range(1, len(spis_mk_sort)):
        fl_naid = False
        if spis_mk_sort[i][nk_nom_mk] != nom_mk:
            if nom_mk != '':
                tmp[nk_teor] = round(tmp[nk_teor] / 480, 3)
                tmp[nk_fact] = round(tmp[nk_fact] / 480, 3)
                tmp[nk_eff] = round(tmp[nk_teor] / tmp[nk_fact] * 100)
                if tmp[nk_teor] == 0:
                    tmp[nk_prteor] = 0
                else:
                    tmp[nk_prteor] = round(tmp[nk_ves] / tmp[nk_teor], 2) * 2
                tmp[nk_prfact] = round(tmp[nk_ves] / tmp[nk_fact], 2) * 2
                rez.append(tmp)
            nom_mk = spis_mk_sort[i][nk_nom_mk]
            tmp = spis_mk_sort[i]
        else:
            spis_mk_sort[i][nk_ves] = 0
            tmp[nk_ves] += spis_mk_sort[i][nk_ves]
            tmp[nk_teor] += spis_mk_sort[i][nk_teor]
            tmp[nk_fact] += spis_mk_sort[i][nk_fact]
    rez.append(['' for _ in rez[0]])
    rez.append(['' for _ in rez[0]])
    return rez


@CQT.onerror
def ochistka_normi(self, naryad, *args):
    name_oper = naryad['Операции'].split('|')
    time_oper = naryad['Опер_время'].split('|')
    rez = 0
    for i in range(len(name_oper)):
        if name_oper[i].split('$')[1] in self.DICT_ETAPI:
            if self.DICT_ETAPI[name_oper[i].split('$')[1]] == 'Сборка+сварка':
                rez += F.valm(time_oper[i])
        else:
            rez += F.valm(time_oper[i])
    if naryad['ФИО'] != '' and naryad['ФИО2'] != '':
        rez /= 2
    return rez


@CQT.onerror
def ispoln_pl_month_all(self, db_kplan, db_resxml, bd_naryad,db_users, DICT_PROFESSIONS, DICT_VID_RABOT,
                    from_reiting_py=False):
    def calc_count_vipusk_erp(name_poz, num_py, zp_date, num_kpl):
        if not F.is_date(zp_date, "%Y-%m-%d"):
            msg = f'!!! КПЛ№ {num_kpl}, в позиции {name_poz} Дата_заявки_на_произв не указана корректно - "{zp_date}" выпуск не учтен!!!'
            print(msg)
            if from_reiting_py:
                try:
                    bitrix = СB24.B24('chat48346')
                    bitrix.msg(msg)
                except:
                    pass
            return 0
        key = '$'.join([num_py, F.datetostr(F.strtodate(zp_date), "%Y"), name_poz])
        if key not in DICT_VIPUSK_ERP:
            return 0
        else:
            return DICT_VIPUSK_ERP[key]

    
    count_vipusk_erp = 0
    DICT_VIPUSK_ERP = dict()
    list_releases = CSQ.custom_request_c(db_kplan, f"""SELECT * FROM releases_from_erp""", rez_dict=True)
    for item in list_releases:
        key = '$'.join([item['py_zp'], F.datetostr(F.strtodate(item['zp_date']), "%Y"), item['nomen_name']])
        if key not in DICT_VIPUSK_ERP:
            DICT_VIPUSK_ERP[key] = 0
        DICT_VIPUSK_ERP[key] += item['nomen_count']

    query = CSQ.SqlQuery(
        sqlite=f"""
            SELECT 
            "plan"."Пномер", 
            '' as "Статус в тек. периоде", 
            "napravl_deyat"."Псевдоним" as "Направление", 
            "пл_оуп"."Дата_заявки_на_произв", 
            "пл_оуп"."№ERP", 
            "пл_оуп"."№проекта", 
            plan."Позиция", 
            пл_оуп."Номенклатура_ЕРП", 
            пл_оуп."Количество" as "Количество_заказ",  
            знпр."client_order_Key" as "Дата по ЗК", 
            status_poz."Имя" as "Статус позиции", 
            '' as "Примечание", 
              
            CASE WHEN "пл_сб"."Прогноз_дата_зав_сб" != '' 
                THEN strftime('%d.%m.%Y', пл_сб.Прогноз_дата_зав_сб) 
                ELSE пл_сб.Прогноз_дата_зав_сб 
            END AS "Прогноз. дата зав.сб.", 
              пл_сб."Примечание_сб", 
            '' as "Всего н-смен на поз.",
            '' as "Зав_мк из" 
            FROM plan 
            INNER JOIN пл_оуп ON пл_оуп.НомПл = plan.Пномер, пл_топ ON пл_топ.НомПл = plan.Пномер,  знпр ON знпр.s_num = пл_оуп.Пномер_ЗП 
            INNER JOIN napravl_deyat ON napravl_deyat.Пномер = plan.Направление_деятельности
            INNER JOIN status_poz ON status_poz.Пномер = plan.Статус 
            INNER JOIN пл_сб on пл_сб.НомПл = plan.Пномер
            INNER JOIN napravlenie ON napravlenie.Пномер = napravl_deyat.Направление WHERE plan.Статус IN (2,3,7)""",
        postgres=f"""
            SELECT 
                "plan"."Пномер", 
                '' as "Статус в тек. периоде", 
                "napravl_deyat"."Псевдоним" as "Направление", 
                "пл_оуп"."Дата_заявки_на_произв", 
                "пл_оуп"."№ERP", 
                "пл_оуп"."№проекта", 
                plan."Позиция", 
                пл_оуп."Номенклатура_ЕРП", 
                пл_оуп."Количество" as "Количество_заказ",  
                знпр."client_order_Key" as "Дата по ЗК", 
                status_poz."Имя" as "Статус позиции", 
                '' as "Примечание", 
              
                CASE WHEN "пл_сб"."Прогноз_дата_зав_сб" != '' 
                    THEN TO_CHAR(TO_DATE(NULLIF(пл_сб."Прогноз_дата_зав_сб", ''), 'DD.MM.YYYY'))
                    ELSE пл_сб."Прогноз_дата_зав_сб" 
                END AS "Прогноз. дата зав.сб.", 
                пл_сб."Примечание_сб", 
                '' as "Всего н-смен на поз.",
                '' as "Зав_мк из" 
            FROM plan 
            INNER JOIN пл_оуп ON пл_оуп."НомПл" = plan."Пномер"
            INNER JOIN пл_топ ON пл_топ."НомПл" = plan."Пномер"
            INNER JOIN знпр ON знпр."s_num" = пл_оуп."Пномер_ЗП" 
            INNER JOIN napravl_deyat ON napravl_deyat."Пномер" = plan."Направление_деятельности"
            INNER JOIN status_poz ON status_poz."Пномер" = plan."Статус" 
            INNER JOIN пл_сб on пл_сб."НомПл" = plan."Пномер"
            INNER JOIN napravlenie ON napravlenie."Пномер" = napravl_deyat."Направление" 
            WHERE plan."Статус" IN (2,3,7)
    """
    )
    rez = CSQ.custom_request_c(db_kplan, query, rez_dict=True)


    pozs_obj = CMS.Pozitions([_['Пномер'] for _ in rez],db_kplan,bd_naryad,db_resxml,db_users)
    dict_poz_obj = pozs_obj.dict_pozs

    req_mk = f"""SELECT "Пномер", "Дата_завершения", "НомКплан" FROM mk WHERE "НомКплан" IN ({CSQ.prepare_list_to_tuple([_['Пномер'] for _ in rez])});"""
    list_mk_from_plan = CSQ.custom_request_c(bd_naryad, req_mk, rez_dict=True)
    list_vid_rab = CMS.get_shablon_vidov(DICT_PROFESSIONS)

    list_all_nar_by_month = CSQ.custom_request_c(bd_naryad, f"""SELECT * FROM naryad WHERE 
        naryad."Номер_мк" IN ({CSQ.prepare_list_to_tuple([_['Пномер'] for _ in list_mk_from_plan])}) """,
                                                 rez_dict=True)

    if rez == []:
        print('Таблица пустая некорректная загрузка из БД')
        return rez

    set_mk_for_zam = {_['Пномер'] for _ in list_mk_from_plan}
    list_zam = CSQ.custom_request_c(bd_naryad, f"""SELECT zamech."Пномер", kod_zamech."Имя" as "Код", mk."НомКплан" 
     FROM zamech 
     INNER JOIN mk on mk."Пномер" = zamech."МК"
     INNER JOIN kod_zamech ON kod_zamech."Пномер" = zamech."Код" 
     WHERE МК IN ({CSQ.prepare_list_to_tuple(set_mk_for_zam)}); """, rez_dict=True)

    dict_napravl = dict()
    dict_res = dict()
    list_fields_for_summ = copy.deepcopy(list_vid_rab)
    
    m = ODAT.OrdersComposit(USRCNF.Config.user_config.ERP_base_name['Значение'])
    cod, data_client_order = m.get_response(doc_name='Document_ЗаказКлиента',
                               wet_filtr=f"?$filter=Статус ne 'Закрыт'&$select=Ref_Key,ДатаОтгрузки",with_cod=True)
    if cod != 200:
        CQT.msgbox('Досуп к датам 1с не обеспечен')
        data_client_order = dict()
    else:
        data_client_order = F.deploy_dict_c(data_client_order,'Ref_Key')
    month_str = F.now("%Y-%m-%d")
    data_nach, data_kon = F.start_end_dates_c(month_str, "%Y-%m-%d", 'm',format_out="%Y-%m-%d")
    plan = CMS.Month_plan(data_nach, db_kplan)
    list_pnums_plan = {}
    if plan.data != None:
        list_pnums_plan = {_ for _ in plan.data.keys()}




    for i in range(len(rez)):
        dict_vip_rab = {_: 0 for _ in list_vid_rab}
        count_mk = 0
        count_zakr_mk = 0
        count_control_oper_mk = 0
        zav_control_oper_mk = 0
        poz = dict_poz_obj[rez[i]['Пномер']]
        if rez[i]["Пномер"] in list_pnums_plan:
            rez[i]["Статус в тек. периоде"] = 'В палне'


        if rez[i]["Дата по ЗК"] != '':
            if rez[i]["Дата по ЗК"] in data_client_order:
                rez[i]["Дата по ЗК"] = data_client_order[rez[i]["Дата по ЗК"]]
                if F.is_date(rez[i]["Дата по ЗК"],"%Y-%m-%dT%H:%M:%S"):
                    rez[i]["Дата по ЗК"] = F.datetostr(F.strtodate(rez[i]["Дата по ЗК"],"%Y-%m-%dT%H:%M:%S"), "%d.%m.%Y" )
        
        
        for mk_from_plan in list_mk_from_plan:
            if mk_from_plan['НомКплан'] == rez[i]['Пномер']:
                if mk_from_plan['Пномер'] not in dict_res:
                    mk_obj = CMS.Marshrut_cards(mk_from_plan['Пномер'], bd_naryad, db_resxml, True)
                    dict_res[mk_from_plan['Пномер']] = mk_obj.res
                res = dict_res[mk_from_plan['Пномер']]
                for dse_res in res:
                    for oper in dse_res['Операции']:
                        if oper['Опер_код'] in ("0220", "0250", "0386", "0230", "0251"):
                            count_control_oper_mk += 1
                            if 'Закрыто,шт.' in oper:
                                if oper['Закрыто,шт.'] >= dse_res['Количество']:
                                    zav_control_oper_mk += 1

                count_mk += 1
                if mk_from_plan['Дата_завершения'] != '':
                    count_zakr_mk += 1
                for nar in list_all_nar_by_month:
                    if nar['Номер_мк'] == mk_from_plan['Пномер']:
                        nar_obj = CMS.Naryads(nar, bd_naryad)
                        if nar_obj.row == []:
                            continue
                        for dse in nar_obj.params:
                            vid_r = dse['Виды_работ']

                            if vid_r == '':
                                for dse_res in res:
                                    if dse_res['Номерпп'] == dse['ДСЕ_ID']:
                                        for oper in dse_res['Операции']:
                                            if oper['Опер_номер'] == dse['Операции_номер']:
                                                prof = oper['Опер_профессия_код']
                                                if prof in DICT_PROFESSIONS:
                                                    nick = DICT_PROFESSIONS[prof]['nick_name']
                                                    dict_vip_rab[nick] += dse[
                                                        'Норма_времени_пооперационно']  # nar_obj.Твремя * nar_obj.count_users()
                                                break
                                        break
                            else:
                                if vid_r in DICT_VID_RABOT:
                                    nick = DICT_VID_RABOT[vid_r]['nick_name']
                                    dict_vip_rab[nick] += dse[
                                        'Норма_времени_пооперационно']  # nar_obj.Твремя * nar_obj.count_users()

        rez[i]["Зав_мк из"] = f'{count_zakr_mk}/{count_mk}'
        min_count = rez[i]['Количество_заказ']

        dict_napravl[rez[i]['Пномер']] = rez[i]['Направление']
        rez[i]["Подытог(по МК)%"] = '0'

        for vid_r in list_vid_rab:
            ostatok_n_sm = 0
            name_etap = self.Data.DICT_GROUP_VID_RAB_FOR_PLAN_NICKNAME[vid_r]['name']
            if name_etap in poz.row_time_etap:
                plan_hour = poz.row_time_etap[name_etap]
            else:
                plan_hour = poz.row_time_add_etap[name_etap]
            
            rez[i][vid_r] = f"""{round(dict_vip_rab[vid_r] / 480, 2)}/{round(plan_hour/8, 2)}"""

        rez[i]["Итог(н_см)%"] = '0'
        rez[i]["Зав_ОТК"] = f'{zav_control_oper_mk}/{count_control_oper_mk}'



        SET_USED_ETAPS = {
                        'Нчас_заг',
                        'Нчас_упаковки',
                        'Нчас_мехобр',
                        'Нчас_покр',
                        'Нчас_сб',
                        'Нчас_св',
                        'Нчас_слсб',
                        'Нчас_зач',}
        rez[i]["Всего н-смен на поз."] = round(sum([v/8 for k,v in  poz.row_time_etap.items() if  k.split('.')[-1] in SET_USED_ETAPS]), 2)
        


        count_vipusk_erp = calc_count_vipusk_erp(rez[i]['Номенклатура_ЕРП'], rez[i]['№ERP'],
                                                 rez[i]['Дата_заявки_на_произв'], rez[i]['Пномер'])
        rez[i]["Выпуски"] = f"{count_vipusk_erp}/{rez[i]['Количество_заказ']}"

    count_poz = 0
    zav_poz = 0
    for i in range(len(rez)):
        itog = 0
        isp_summ = 0
        count_summ = 0
        itog_ed = 0
        for field in list_fields_for_summ:
            if '_н_см' in field:
                if '/' in rez[i][field]:
                    isp, count = rez[i][field].split("/")
                    isp_summ += F.valm(isp)
                    count_summ += F.valm(count)
        itog = 0
        if count_summ > 0:
            itog = round(isp_summ / count_summ * 100)
        if itog > 0:
            rez[i]["Итог(н_см)%"] = str(itog)
        if '/' in rez[i]["Зав_мк из"]:
            isp, count = rez[i]["Зав_мк из"].split("/")
            if F.valm(count) > 0:
                rez[i]["Подытог(по МК)%"] = round(F.valm(isp) / F.valm(count) * 100)
        if rez[i]['Статус позиции'] != '':
            if rez[i]['Статус позиции'] == 'Завершена':
                zav_poz += F.valm(rez[i]['Количество_заказ'])
            count_poz += F.valm(rez[i]['Количество_заказ'])
    percent = 0
    if F.is_numeric(count_poz) and F.valm(count_poz) > 0:
        percent = round(zav_poz / count_poz * 100)
    rez[-1]['Статус позиции'] = str(percent) + " %"

    for i in range(len(rez)):
        dict_zam = dict()
        rez[i]['Замечания'] = ''
        if rez[i]['Пномер'] != '':
            nom_kpl = int(rez[i]['Пномер'])
            for zam in list_zam:
                if zam['НомКплан'] == nom_kpl:
                    if zam['Код'] not in dict_zam:
                        dict_zam[zam['Код']] = 0
                    dict_zam[zam['Код']] += 1
            rez[i]['Замечания'] = pprint.pformat(dict_zam)

    rez.append({_: '' for _ in rez[0]})
    rez[-1]["Всего н-смен на поз."] = "ИТОГ:"

    itog_percent = 0
    list_fields_for_summ.append('Зав_мк из')
    list_fields_for_summ.append('Зав_ОТК')
    list_fields_for_summ.append('Выпуски')
    for field in list_fields_for_summ:
        isp_summ = 0
        count_summ = 0
        for i in range(0, len(rez) - 1):
            if field in rez[i] and isinstance(rez[i][field], str) and '/' in rez[i][field]:
                isp, count = rez[i][field].split("/")
                isp_summ += F.valm(isp)
                count_summ += F.valm(count)
        rez[-1][field] = f"{round(isp_summ, 2)}/{round(count_summ, 2)}"
    return rez


@CQT.onerror
def ispoln_pl_month(db_kplan, db_resxml, bd_naryad, DICT_PROFESSIONS, DICT_VID_RABOT, month_str: str,from_reiting_py=False):
    def calc_count_vipusk_erp(name_poz, num_py, zp_date,num_kpl):
        if not F.is_date(zp_date,"%Y-%m-%d"):
            msg = f'!!! КПЛ№ {num_kpl}, в позиции {name_poz} Дата_заявки_на_произв не указана корректно - "{zp_date}" выпуск не учтен!!!'
            print(msg)
            if from_reiting_py:
                try:
                    bitrix = СB24.B24('chat48346')
                    bitrix.msg(msg)
                except:
                    pass
            return 0
        key = '$'.join([num_py, F.datetostr(F.strtodate(zp_date), "%Y"), name_poz])
        if key not in DICT_VIPUSK_ERP:
            return 0
        else:
            return DICT_VIPUSK_ERP[key]

    if not F.is_date(month_str, "%Y-%m-%d"):
        print(f'{month_str} не дата %Y-%m-%d')
        return
    data_nach, data_kon = F.start_end_dates_c(month_str, "%Y-%m-%d", 'm')

    count_vipusk_erp = 0
    DICT_VIPUSK_ERP = dict()
    list_releases = CSQ.custom_request_c(db_kplan, f"""SELECT * FROM releases_from_erp WHERE 
     datetime(date_rel) >= datetime("{data_nach}") and datetime(date_rel) < datetime("{data_kon}")""", rez_dict=True)
    for item in list_releases:
        key = '$'.join([item['py_zp'], F.datetostr(F.strtodate(item['zp_date']), "%Y"), item['nomen_name']])
        if key not in DICT_VIPUSK_ERP:
            DICT_VIPUSK_ERP[key] = 0
        DICT_VIPUSK_ERP[key] += item['nomen_count']
    list_pnums = []
    plan = CMS.Month_plan(month_str, db_kplan)
    if  plan.data == None:
        print(f'!!!!!! План за {month_str} не обнаружен')
        return []
    list_pnums = [_ for _ in plan.data.keys() if
                  'Тип' not in plan.data[_] or ('Тип' in plan.data[_] and plan.data[_]['Тип'] != 'Внеплан')]
    list_pnums_vnepl_pl = [_ for _ in plan.data.keys() if 'Тип' in plan.data[_] and plan.data[_]['Тип'] == 'Внеплан']
    req = f"""
SELECT 
    plan."Пномер", 
    'План' as "Статус", 
    napravl_deyat."Псевдоним" as "Направление", 
    пл_оуп."Дата_заявки_на_произв", 
    "пл_оуп"."№ERP", 
    "пл_оуп"."№проекта", 
    plan."Позиция", 
    пл_оуп."Номенклатура_ЕРП", 
    пл_топ."Спецификация_ЕРП", 
    пл_топ."Спецификация_код_ЕРП", 
    "Штука" as "Ед. изм.",
    пл_оуп.Количество as "Количество_заказ", 
    '' as "Количество", 
    '' as "Дата", 
    '' as "Статус РС", 
    "status_poz"."Имя" as "Статус позиции", 
    '' as "Примечание", 
    "пл_сб"."Прогноз_дата_зав_сб", 
    "пл_сб"."Примечание_сб", 
    '' as "Всего н-смен на поз.",
    '' as "Зав_мк из" 
FROM plan 
INNER JOIN пл_оуп ON "пл_оуп"."НомПл" = "plan"."Пномер"
INNER JOIN пл_топ ON "пл_топ"."НомПл" = "plan"."Пномер" 
INNER JOIN napravl_deyat ON "napravl_deyat"."Пномер" = "plan"."Направление_деятельности"
INNER JOIN status_poz ON "status_poz"."Пномер" = "plan"."Статус" 
INNER JOIN пл_сб on "пл_сб"."НомПл" = "plan"."Пномер"
INNER JOIN napravlenie ON "napravlenie"."Пномер" = "napravl_deyat"."Направление" 
WHERE plan."Пномер" IN ({CSQ.prepare_list_to_tuple(list_pnums)});"""
    rez = CSQ.custom_request_c(db_kplan, req, rez_dict=True)
    if len(list_pnums_vnepl_pl):
        req = f"""
SELECT 
    "plan"."Пномер",  
    "Внеплан" as "Статус", 
    "napravl_deyat"."Псевдоним" as "Направление", 
    "пл_оуп"."Дата_заявки_на_произв", 
    пл_оуп.№ERP, 
    пл_оуп.№проекта, 
    "plan"."Позиция", 
    "пл_оуп"."Номенклатура_ЕРП", 
    "пл_топ"."Спецификация_ЕРП", 
    "пл_топ"."Спецификация_код_ЕРП", 
    "Штука" as "Ед. изм.",
    "пл_оуп"."Количество" as "Количество_заказ", 
    '' as "Количество", 
    '' as "Дата", 
    '' as "Статус РС" , 
    status_poz.Имя as "Статус позиции", 
    '' as "Примечание", 
    "пл_сб"."Прогноз_дата_зав_сб", 
    "пл_сб"."Примечание_сб", 
    '' as "Всего н-смен на поз.",
    '' as "Зав_мк из" 
FROM plan 
INNER JOIN пл_оуп ON "пл_оуп"."НомПл" = "plan"."Пномер" 
INNER JOIN пл_топ ON "пл_топ"."НомПл" = "plan"."Пномер"  
INNER JOIN napravl_deyat ON "napravl_deyat"."Пномер" = "plan"."Направление_деятельности"
INNER JOIN status_poz ON "status_poz"."Пномер" = "plan"."Статус" 
INNER JOIN пл_сб on "пл_сб"."НомПл" = "plan"."Пномер"
INNER JOIN napravlenie ON "napravlenie"."Пномер" = "napravl_deyat"."Направление" 
WHERE plan.Пномер IN ({CSQ.prepare_list_to_tuple(list_pnums_vnepl_pl)});"""
        rez_vnepl_pl = CSQ.custom_request_c(db_kplan, req, rez_dict=True)
        for item in rez_vnepl_pl:
            rez.append(item)

    req_mk = f"""SELECT "Пномер", "Дата_завершения", "НомКплан" FROM mk WHERE "НомКплан" IN ({CSQ.prepare_list_to_tuple(list_pnums)});"""
    list_mk_from_plan = CSQ.custom_request_c(bd_naryad, req_mk, rez_dict=True)
    list_vid_rab = CMS.get_shablon_vidov(DICT_PROFESSIONS)

    list_all_nar_by_month = CSQ.custom_request_c(bd_naryad, f"""SELECT * FROM naryad WHERE 
        date(Подтвержд_вып_дата) >= datetime("{data_nach}") and date(Подтвержд_вып_дата) < datetime("{data_kon}")""",
                                                 rez_dict=True)

    if rez == []:
        print('Таблица пустая некорректная загрузка из БД')
        return rez

    set_all_mk_by_month = {_['Номер_мк'] for _ in list_all_nar_by_month}
    set_mk_fom_plan = {_['Пномер'] for _ in list_mk_from_plan}
    set_mk_wo_plan = set_all_mk_by_month - set_mk_fom_plan

    req = f"""SELECT НомКплан FROM mk WHERE mk.Пномер IN 
     ({CSQ.prepare_list_to_tuple(set_mk_wo_plan)});"""
    list_vnepl_kpl = CSQ.custom_request_c(bd_naryad, req, hat_c=False, one_column=True)
    set_vnepl_kpl = set(list_vnepl_kpl)
    req = f"""SELECT plan.Пномер, "Внеплан" as Статус, napravl_deyat.Псевдоним as "Направление", пл_оуп.Дата_заявки_на_произв, пл_оуп.№ERP, пл_оуп.№проекта, plan.Позиция, 
            пл_оуп.Номенклатура_ЕРП, 
            пл_топ.Спецификация_ЕРП, пл_топ.Спецификация_код_ЕРП, "Штука" as "Ед. изм.",
            пл_оуп.Количество as "Количество_заказ", "" as "Количество", "" as "Дата", "" as "Статус РС" , 
            status_poz.Имя as "Статус позиции", "" as "Примечание", пл_сб.Прогноз_дата_зав_сб, пл_сб.Примечание_сб, "" as "Всего н-смен на поз.","" as "Зав_мк из" FROM plan 
            INNER JOIN пл_оуп ON пл_оуп.НомПл = plan.Пномер, пл_топ ON пл_топ.НомПл = plan.Пномер,  
            napravl_deyat ON napravl_deyat.Пномер = plan.Направление_деятельности,
            status_poz ON status_poz.Пномер = plan.Статус, 
            пл_сб on пл_сб.НомПл = plan.Пномер,
            napravlenie ON napravlenie.Пномер = napravl_deyat.Направление WHERE plan.Пномер IN 
                 ({CSQ.prepare_list_to_tuple(set_vnepl_kpl)})"""
    rez_vnepl = CSQ.custom_request_c(db_kplan, req, rez_dict=True)
    for item in rez_vnepl:
        rez.append(item)

    req_mk = f"""SELECT "Пномер", "Дата_завершения", "НомКплан" FROM mk WHERE "НомКплан" IN ({CSQ.prepare_list_to_tuple([_['Пномер'] for _ in rez])});"""
    list_mk_from_plan = CSQ.custom_request_c(bd_naryad, req_mk, rez_dict=True)

    set_mk_for_zam = {_['Пномер'] for _ in list_mk_from_plan}
    list_zam = CSQ.custom_request_c(bd_naryad, f"""SELECT "zamech"."Пномер", "kod_zamech"."Имя" as "Код", "mk"."НомКплан" 
     FROM zamech 
     INNER JOIN "mk" on "mk"."Пномер" = "zamech"."МК"
     INNER JOIN "kod_zamech" ON "kod_zamech"."Пномер" = "zamech"."Код" 
     WHERE МК IN ({CSQ.prepare_list_to_tuple(set_mk_for_zam)}); """, rez_dict=True)

    dict_napravl = dict()
    dict_res = dict()
    list_fields_for_summ = copy.deepcopy(list_vid_rab)

    for i in range(len(rez)):
        dict_vip_rab = {_: 0 for _ in list_vid_rab}
        count_mk = 0
        count_zakr_mk = 0
        count_control_oper_mk = 0
        zav_control_oper_mk = 0

        for mk_from_plan in list_mk_from_plan:
            if mk_from_plan['НомКплан'] == rez[i]['Пномер']:
                if mk_from_plan['Пномер'] not in dict_res:
                    mk_obj = CMS.Marshrut_cards(mk_from_plan['Пномер'], bd_naryad, db_resxml, True)
                    dict_res[mk_from_plan['Пномер']] = mk_obj.res
                res = dict_res[mk_from_plan['Пномер']]
                for dse_res in res:
                    for oper in dse_res['Операции']:
                        if oper['Опер_код'] in ("0220", "0250", "0386", "0230", "0251"):
                            count_control_oper_mk += 1
                            if 'Закрыто,шт.' in oper:
                                if oper['Закрыто,шт.'] >= dse_res['Количество']:
                                    zav_control_oper_mk += 1

                count_mk += 1
                if mk_from_plan['Дата_завершения'] != '':
                    count_zakr_mk += 1
                for nar in list_all_nar_by_month:
                    if nar['Номер_мк'] == mk_from_plan['Пномер']:
                        nar_obj = CMS.Naryads(nar, bd_naryad)
                        if nar_obj.row == []:
                            continue
                        for dse in nar_obj.params:
                            vid_r = dse['Виды_работ']

                            if vid_r == '':
                                for dse_res in res:
                                    if dse_res['Номерпп'] == dse['ДСЕ_ID']:
                                        for oper in dse_res['Операции']:
                                            if oper['Опер_номер'] == dse['Операции_номер']:
                                                prof = oper['Опер_профессия_код']
                                                if prof in DICT_PROFESSIONS:
                                                    nick = DICT_PROFESSIONS[prof]['nick_name']
                                                    dict_vip_rab[nick] += dse[
                                                        'Норма_времени_пооперационно']  # nar_obj.Твремя * nar_obj.count_users()
                                                break
                                        break
                            else:
                                if vid_r in DICT_VID_RABOT:
                                    nick = DICT_VID_RABOT[vid_r]['nick_name']
                                    dict_vip_rab[nick] += dse[
                                        'Норма_времени_пооперационно']  # nar_obj.Твремя * nar_obj.count_users()

        rez[i]["Зав_мк из"] = f'{count_zakr_mk}/{count_mk}'
        min_count = rez[i]['Количество_заказ']
        norma_poz = 0
        dict_napravl[rez[i]['Пномер']] = rez[i]['Направление']
        rez[i]["Подытог(по МК)%"] = '0'

        for vid_r in list_vid_rab:
            if rez[i]['Пномер'] not in plan.data:
                rez[i][vid_r] = f"""{round(dict_vip_rab[vid_r] / 480, 2)}/0"""
            else:
                ostatok_n_sm = 0
                if vid_r  in plan.data[rez[i]['Пномер']]['Группы_работ']:
                    
                    if rez[i]['Пномер'] in plan.data and plan.data[rez[i]['Пномер']]['Группы_работ'][vid_r][
                        'Норма_н_см'] > 0:
                        if plan.data[rez[i]['Пномер']]['Группы_работ'][vid_r]['Остаток_шт'] < min_count:
                            min_count = plan.data[rez[i]['Пномер']]['Группы_работ'][vid_r]['Остаток_шт']
                        norma_poz += plan.data[rez[i]['Пномер']]['Группы_работ'][vid_r]['Норма_н_см']
                        ostatok_n_sm = plan.data[rez[i]['Пномер']]['Группы_работ'][vid_r]['Остаток_н_см']
                rez[i][vid_r] = f"""{round(dict_vip_rab[vid_r] / 480, 2)}/{round(ostatok_n_sm, 2)}"""

        rez[i]["Итог(н_см)%"] = '0'
        rez[i]["Зав_ОТК"] = f'{zav_control_oper_mk}/{count_control_oper_mk}'

        if rez[i]["Спецификация_код_ЕРП"] != '':
            rez[i]["Статус РС"] = "Создана"
        rez[i]["Дата"] = ''
        if rez[i]['Пномер'] in plan.data:
            rez[i]["Дата"] = plan.data[rez[i]['Пномер']]['max_date']
        rez[i]["Всего н-смен на поз."] = round(norma_poz, 2)

        rez[i]['Количество'] = 0
        if rez[i]['Пномер'] in plan.data:
            if 'Количество' not in plan.data[rez[i]['Пномер']] or plan.data[rez[i]['Пномер']]['Количество'] == -1:
                plan.data[rez[i]['Пномер']]['Количество'] = F.round_up(min_count)
            rez[i]['Количество'] = plan.data[rez[i]['Пномер']]['Количество']
            if 'Примечание' in plan.data[rez[i]['Пномер']]:
                rez[i]['Примечание'] = plan.data[rez[i]['Пномер']]['Примечание']
        count_vipusk_erp = calc_count_vipusk_erp(rez[i]['Номенклатура_ЕРП'], rez[i]['№ERP'],
                                                 rez[i]['Дата_заявки_на_произв'],rez[i]['Пномер'])
        rez[i]["Выпуски"] = f'{count_vipusk_erp}/{rez[i]["Количество"]}'

    count_poz = 0
    zav_poz = 0
    for i in range(len(rez)):
        itog = 0
        isp_summ = 0
        count_summ = 0
        itog_ed = 0
        for field in list_fields_for_summ:
            if '_н_см' in field:
                if '/' in rez[i][field]:
                    isp, count = rez[i][field].split("/")
                    isp_summ += F.valm(isp)
                    count_summ += F.valm(count)
        itog = 0
        if count_summ > 0:
            itog = round(isp_summ / count_summ * 100)
        if itog > 0:
            rez[i]["Итог(н_см)%"] = str(itog)
        if '/' in rez[i]["Зав_мк из"]:
            isp, count = rez[i]["Зав_мк из"].split("/")
            if F.valm(count) > 0:
                rez[i]["Подытог(по МК)%"] = round(F.valm(isp) / F.valm(count) * 100)
        if rez[i]['Статус позиции'] != '':
            if rez[i]['Статус позиции'] == 'Завершена':
                zav_poz += F.valm(rez[i]['Количество'])
            count_poz += F.valm(rez[i]['Количество'])
    percent = 0
    if F.is_numeric(count_poz) and F.valm(count_poz) > 0:
        percent = round(zav_poz / count_poz * 100)
    rez[-1]['Статус позиции'] = str(percent) + " %"

    for i in range(len(rez)):
        dict_zam = dict()
        rez[i]['Замечания'] = ''
        if rez[i]['Пномер'] != '':
            nom_kpl = int(rez[i]['Пномер'])
            for zam in list_zam:
                if zam['НомКплан'] == nom_kpl:
                    if zam['Код'] not in dict_zam:
                        dict_zam[zam['Код']] = 0
                    dict_zam[zam['Код']] += 1
            rez[i]['Замечания'] = pprint.pformat(dict_zam)

    rez.append({_: '' for _ in rez[0]})
    rez[-1]["Всего н-смен на поз."] = "ПЛАН:"
    rez.append({_: '' for _ in rez[0]})
    list_fields_for_summ = copy.deepcopy(list_fields_for_summ)
    list_fields_for_summ.append("Зав_мк из")
    list_fields_for_summ.append("Зав_ОТК")
    list_fields_for_summ.append("Выпуски")
    itog_percent = 0
    # list_fields_for_summ_int = ["Итог(н_см)%"]
    for field in list_fields_for_summ:
        isp_summ = 0
        count_summ = 0
        for i in range(0, len(rez) - 1):
            if rez[i]['Статус'] != 'План':
                continue
            if field in rez[i] and isinstance(rez[i][field], str) and '/' in rez[i][field]:
                isp, count = rez[i][field].split("/")
                isp_summ += F.valm(isp)
                count_summ += F.valm(count)
        rez[-1][field] = f"{round(isp_summ, 2)}/{round(count_summ, 2)}"

    rez.append({_: '' for _ in rez[0]})
    rez[-1]["Всего н-смен на поз."] = "ВНЕПЛАН:"
    rez.append({_: '' for _ in rez[0]})
    itog_percent = 0

    for field in list_fields_for_summ:
        isp_summ = 0
        count_summ = 0
        for i in range(0, len(rez) - 1):
            if rez[i]['Статус'] != 'Внеплан':
                continue
            if field in rez[i] and isinstance(rez[i][field], str) and '/' in rez[i][field]:
                isp, count = rez[i][field].split("/")
                isp_summ += F.valm(isp)
                # count_summ += F.valm(count)
        rez[-1][field] = f"{round(isp_summ, 2)}/{round(count_summ, 2)}"

    rez.append({_: '' for _ in rez[0]})
    rez[-1]["Всего н-смен на поз."] = "ИТОГ:"
    rez.append({_: '' for _ in rez[0]})
    itog_percent = 0

    for field in list_fields_for_summ:
        isp_summ = 0
        count_summ = 0
        for i in range(0, len(rez) - 1):
            if rez[i]['Статус'] == '':
                continue
            if field in rez[i] and isinstance(rez[i][field], str) and '/' in rez[i][field]:
                isp, count = rez[i][field].split("/")
                isp_summ += F.valm(isp)
                if rez[i]['Статус'] == 'План':
                    count_summ += F.valm(count)
        rez[-1][field] = f"{round(isp_summ, 2)}/{round(count_summ, 2)}"

    return rez


def raspredelenie_po_naprfvleniam_proc(self, data_nach, data_kon):
    query = CSQ.SqlQuery(
        sqlite=f'''SELECT naryad.Пномер
, naryad.Дата       
, naryad.Автор      
, naryad.Номер_мк   
, naryad.Внеплан    
, naryad.Задание    
, naryad.Компл_ФИО  
, naryad.Компл_Дата 
, naryad.Компл_номер_тара
, naryad.Компл_адрес
, naryad.ФИО        
, naryad.Фвремя     
, naryad.ФИО2       
, naryad.Фвремя2    
, naryad.Твремя     
, naryad.ДСЕ        
, naryad.ДСЕ_ID     
, naryad.Операции   
, naryad.Опер_время 
, naryad.Опер_колво 
, naryad.Примечание 
, naryad.Коэфф_сложности
, naryad.Подтвержд_вып
, naryad.Категория_внепл
, naryad.Виды_работ 
, naryad.Номер_замечания_журнал
, naryad.Подтвержд_вып_дата
, naryad.Подтвержд_вып_фио
, naryad.Профессии  
, naryad.РЦ_наряд   

, mk.Дата as mk_data
, mk.Статус
, mk.Номенклатура
, mk.Номер_заказа
, mk.Номер_проекта
, mk.Вид
, mk.Примечание as mk_primech
, mk.Основание
, mk.Прогресс
, mk.Приоритет
, mk.Направление
, mk.Вес
, mk.xml
, mk.Количество
, mk.Статус_ЧПУ
, mk.Ресурсная
, mk.Дата_завершения
, mk.Коэф_парал
, mk.Обеспечение
, mk.Место
, mk.Искл_план_рм
, mk.Тип
, mk.Ресурсная_дата
, mk.ФИО as mk_fio
, mk.НомКплан
, mk.check_execute_opers 
, '' as Направление_деятельности 
, '' as dolya  
, zagot.Вес_по_рес 
 FROM naryad INNER JOIN mk 
    ON mk.Пномер = naryad.Номер_мк, 
   zagot ON mk.Пномер = zagot.Ном_МК
     WHERE datetime(Подтвержд_вып_дата) > datetime("{data_nach}") 
    and datetime(Подтвержд_вып_дата) < datetime("{data_kon}") 
        AND Внеплан != 1 AND Подтвержд_вып = 1''',
        postgres=f'''SELECT naryad.Пномер
, "naryad"."Дата"       
, "naryad"."Автор"      
, "naryad"."Номер_мк"   
, "naryad"."Внеплан"    
, "naryad"."Задание"    
, "naryad"."Компл_ФИО"  
, "naryad"."Компл_Дата" 
, "naryad"."Компл_номер_тара"
, "naryad"."Компл_адрес"
, "naryad"."ФИО"        
, "naryad"."Фвремя"     
, "naryad"."ФИО2"       
, "naryad"."Фвремя2"    
, "naryad"."Твремя"     
, "naryad"."ДСЕ"        
, "naryad"."ДСЕ_ID"     
, "naryad"."Операции"   
, "naryad"."Опер_время" 
, "naryad"."Опер_колво" 
, "naryad"."Примечание" 
, "naryad"."Коэфф_сложности"
, "naryad"."Подтвержд_вып"
, "naryad"."Категория_внепл"
, "naryad"."Виды_работ" 
, "naryad"."Номер_замечания_журнал"
, "naryad"."Подтвержд_вып_дата"
, "naryad"."Подтвержд_вып_фио"
, "naryad"."Профессии"  
, "naryad"."РЦ_наряд"   

, "mk"."Дата" as mk_data
, "mk"."Статус"
, "mk"."Номенклатура"
, "mk"."Номер_заказа"
, "mk"."Номер_проекта"
, "mk"."Вид"
, "mk"."Примечание" as mk_primech
, "mk"."Основание"
, "mk"."Прогресс"
, "mk"."Приоритет"
, "mk"."Направление"
, "mk"."Вес"
, "mk"."xml"
, "mk"."Количество"
, "mk"."Статус_ЧПУ"
, "mk"."Ресурсная"
, "mk"."Дата_завершения"
, "mk"."Коэф_парал"
, "mk"."Обеспечение"
, "mk"."Место"
, "mk"."Искл_план_рм"
, "mk"."Тип"
, "mk"."Ресурсная_дата"
, "mk"."ФИО" as mk_fio
, "mk"."НомКплан"
, "mk"."check_execute_opers" 
, '' as "Направление_деятельности" 
, '' as "dolya"  
, "zagot"."Вес_по_рес" 
 FROM naryad 
 INNER JOIN "mk" 
    ON "mk"."Пномер" = naryad."Номер_мк" 
 INNER JOIN "zagot" ON mk."Пномер" = zagot."Ном_МК"
     WHERE ("Подтвержд_вып_дата")::timestamp > ('{data_nach}')::timestamp 
    and ("Подтвержд_вып_дата")::timestamp < ('{data_kon}')::timestamp 
        AND "Внеплан" != 1 AND "Подтвержд_вып" = 1; '''
    )



    rez_jur = CSQ.custom_request_c(self.bd_naryad, query, hat_c=True, rez_dict=True)

    query_kplan = f"""SELECT plan."МК", napravl_deyat."Имя", пл_ко."Вес_КД" 
FROM plan
INNER JOIN napravl_deyat ON napravl_deyat."Пномер" = plan."Направление_деятельности"
INNER JOIN пл_ко ON пл_ко."НомПл" = plan."Пномер"
"""

    rez_kplan = F.deploy_dict_c(CSQ.custom_request_c(self.db_kplan, query_kplan, hat_c=True, rez_dict=True), 'МК')

    rez_jur_2 = []
    dict_mk_summ_tdz = dict()
    for i in range(len(rez_jur)):
        napr_d = '?'
        rez_jur[i]['Вес'] = rez_jur[i]['Вес_по_рес']
        if rez_jur[i]['Номер_мк'] in rez_kplan:
            napr_d = rez_kplan[rez_jur[i]['Номер_мк']]['Имя']
            ves_kd = F.valm(rez_kplan[rez_jur[i]['Номер_мк']]['Вес_КД'])
            ves_xml = F.valm(rez_jur[i]['xml'])
            if ves_xml > ves_kd:
                ves_kd = ves_xml
            rez_jur[i]['Вес'] = ves_kd
        else:

            rez_jur[i]['Вес'] = F.valm(rez_jur[i]['xml'])
        rez_jur[i]['Направление_деятельности'] = napr_d

        rc = None
        if rez_jur[i]['ФИО'] != '':
            rc = self.calc_stage(rez_jur[i]['ФИО'])
        else:
            if rez_jur[i]['ФИО2'] != '':
                rc = self.calc_stage(rez_jur[i]['ФИО2'])
        if rc != None:
            if rc[:4] == '0103':
                rez_jur_2.append(rez_jur[i])

                if rez_jur[i]['Номер_мк'] not in dict_mk_summ_tdz:
                    dict_mk_summ_tdz[rez_jur[i]['Номер_мк']] = 0
                dict_mk_summ_tdz[rez_jur[i]['Номер_мк']] += F.valm(rez_jur[i]['Фвремя'])
                dict_mk_summ_tdz[rez_jur[i]['Номер_мк']] += F.valm(rez_jur[i]['Фвремя2'])

    for i in range(len(rez_jur_2)):
        rez_jur_2[i]['dolya'] = (F.valm(rez_jur_2[i]['Фвремя']) + F.valm(rez_jur_2[i]['Фвремя2'])) / \
                                dict_mk_summ_tdz[rez_jur_2[i]['Номер_мк']] * rez_jur_2[i]['Вес']

    rez_dict = {'План': dict(), 'Внеплан': dict(), }

    set_month = set()

    for item in rez_jur_2:
        month = F.datetostr(F.strtodate(item['Подтвержд_вып_дата']), '%m.%Y') + "(" + \
                F.month_rus_from_date(F.strtodate(item['Подтвержд_вып_дата']), rodit_padej=False) + ")"

        set_month.add(month)
        napr = item['Направление']
        napr_d = item['Направление_деятельности']
        if napr_d == '?':
            napr_d = napr
        napr_d = napr_d + "$" + napr
        ves = item['dolya']
        nchas = F.valm(item['Фвремя']) + F.valm(item['Фвремя2'])
        vneplan = item['Внеплан']

        if vneplan == 0:
            pl_vnpl = 'План'

        else:
            pl_vnpl = 'Внеплан'

        if napr_d not in rez_dict[pl_vnpl]:
            rez_dict[pl_vnpl][napr_d] = dict()

        if month not in rez_dict[pl_vnpl][napr_d]:
            rez_dict[pl_vnpl][napr_d][month] = dict()

        if 'Вес' not in rez_dict[pl_vnpl][napr_d][month]:
            rez_dict[pl_vnpl][napr_d][month]['Вес'] = 0
            rez_dict[pl_vnpl][napr_d][month]['Нчас'] = 0

        rez_dict[pl_vnpl][napr_d][month]['Вес'] += ves
        rez_dict[pl_vnpl][napr_d][month]['Нчас'] += nchas

    list_vid = ['План', 'Внеплан']
    rez_list_plan = [['Направление_д', 'Вид', 'План']]
    for month in sorted(list(set_month)):
        rez_list_plan[0].append(month + '_Нчас')
        rez_list_plan[0].append(month + '_кг')

    for vid in list_vid:
        for napr in rez_dict[vid]:
            tmp = [napr.split('$')[0], napr.split('$')[1], vid]
            for month in rez_list_plan[0][3:]:
                if '_кг' in month:
                    continue
                month_str = month.split('_')[0]
                if month_str in rez_dict[vid][napr]:
                    tmp.append(round(rez_dict[vid][napr][month_str]['Нчас'] / 60, 2))
                    tmp.append(round(rez_dict[vid][napr][month_str]['Вес'], 2))
                else:
                    tmp.append(0)
                    tmp.append(0)
            rez_list_plan.append(tmp)
    rez_list_plan.append(['' for _ in rez_list_plan[0]])
    return rez_list_plan

def project_assignment_history_for_monthly_plan(self,selected_data:list[dict]) -> list[dict]:
    rezult = []


    list_naryads = CSQ.custom_request_c(CFG_prj.db_kplan, f"""
    SELECT 
        
        "пл_оуп"."НомПл" as "КПЛ",
        "" as "КПЛ В плане месяца",
        
        mk."Пномер" as  "№ МК",
        mk."Номенклатура",
       "20" || mk."Дата" as  "Дата МК",
        "Тип_мк"."Имя" as "Тип",
        "тип_доработок"."Имя" as "Тип доработки",
        mk."Примечание",
        mk."ФИО" as "Автор МК",
        
        naryad."Пномер" as  "№ Наряд", 
        naryad."Дата" as  "Дата Наряд", 
        naryad."Фвремя",
        naryad."ФИО",
        naryad."Фвремя2",
        naryad."ФИО2"
        
        FROM naryad 
        INNER JOIN mk ON naryad."Номер_мк" = mk."Пномер"
        INNER JOIN "пл_оуп" ON "пл_оуп"."НомПл" = mk."НомКплан"
        INNER JOIN "Тип_мк" ON "Тип_мк"."Пномер" = mk."Тип"
        INNER JOIN "тип_доработок" ON "тип_доработок"."Пномер" = mk."Тип_доработки"
        
        
        WHERE  "пл_оуп"."Пномер_ЗП" IN ({CSQ.prepare_list_to_tuple([_['_id'] for _ in selected_data])})

""",rez_dict=True,attach_dbs=CFG_prj.db_naryad)

    list_months = sorted( [_ for _ in set([F.dateStrToStr(_["Дата Наряд"],"%Y-%m-%d %H:%M:%S","%Y-%m-01",None) for _ in list_naryads]) if _ is not None])
    planned_kpls = dict()
    for month_str in list_months:
        month_plan_o = CMS.Month_plan(month_str,CFG_prj.db_kplan)
        for k in month_plan_o.data.keys():
            if k not in planned_kpls:
                planned_kpls[k] = set()
            planned_kpls[k].add(month_plan_o.month)

    for it in list_naryads:
        if it["КПЛ"] in planned_kpls:
            it["КПЛ В плане месяца"] = ", ".join(planned_kpls[it["КПЛ"]])


    def fnc_oform(tbl, *args):
        t = CQT.TableContext(tbl)
        t.tbl.setStyleSheet(CQT.MES_EDIT_CSS)
        t.hide_if_not_dev(CFG, True)
        for name_field in t.nf.keys():
            if t.width(name_field) > 500:
                t.set_width(name_field, 500)
        for row in t.rows():
            pass

    self.autotype_report_table = True
    self.DICT_ALIASES_FIELDS_REPORT = dict()

    return list_naryads, fnc_oform

def access_log_commercial_secrets(self,date_from_dt:DT,date_to_dt:DT=None) -> list[dict]:

    rezult, dict_headers = generate_access_log_secrets()

    PUT_KT = "O://ОБЩАЯ//Обмен//Реестр сведений КТ"
    PUT_KT = "C://Users//a.belyakov//Work folders//Desktop//временная"
    book_name = "1С_Журнал_доступа"
    sheet_name = "Доступы"

    book_info = save_data_to_book(rezult, PUT_KT, book_name, sheet_name,
                            dict_headers)

    info = f'{CEMOJ.СтатусыПроизводства.running} Журнал доступа КТ на {F.datetostr(date_to_dt, "%d.%m.%Y")} обновлен\n{book_info}'

    def fnc_oform(tbl, *args):
        t = CQT.TableContext(tbl)
        t.tbl.setStyleSheet(CQT.MES_EDIT_CSS)
        t.hide_if_not_dev(CFG, True)
        for name_field in t.nf.keys():
            if t.width(name_field) > 500:
                t.set_width(name_field, 500)
        for row in t.rows():
            pass

    self.autotype_report_table = True
    self.DICT_ALIASES_FIELDS_REPORT = dict_headers

    return rezult, fnc_oform

def upload_dates_sign_KT(self) -> list[dict]:


    class SimpClsDatesKT(F._SimpMeta):

        UID_ATTR_NAME = None# None for gen_default or setup into DICT_ALIASES:dict[str,AttrInfo] ... is_uid = True

        DICT_ALIASES: dict[str, F.AttrInfo] = {
            "Сотрудник": F.AttrInfo(alias="Сотрудник", visible=True, is_uid=False),
            "дата": F.AttrInfo(alias="дата", visible=True, is_uid=False),
        }

        SET_PROFS = {'-техн','аскройщ','швея'}

        def __init__(self,Сотрудник,дата):
            super().__init__()
            self.wet_row = Сотрудник
            list_name = Сотрудник.strip().replace('  ', ' ').split(' ')
            self.list_name: list[str] | None = list_name[:3]
            self.дата: DT | None = дата if isinstance(дата, DT) else None

            self.second_name = None
            self.name =None
            self.father_name = None
            self.inic_name = None
            self.inic_father_name = None
            self.method:str = None
            self.ref_key = None
            self.old_date_erp = None

        def replace_sub_symbols(self,text)->str:
            DICT_REPLACES = {'ё': 'е', 'Ё': 'Е'}
            for k, v in DICT_REPLACES.items():
                text = text.replace(k, v)
            return text


        def is_profession(self,text)->bool:
            for it in self.SET_PROFS:
                if it in text:
                    return True
            return False

        @property
        def is_full_fio(self):
            if len(self.list_name) == 3:
                if len(self.list_name[1]) > 2 and len(self.list_name[2]) > 2 and not self.is_profession(self.list_name[2]):
                    return True

        @property
        def is_fio_inic(self):
            if len(self.list_name) >= 2 and len(self.list_name[1]) == 4 and '.'  in self.list_name[1]:
                return True

        @property
        def is_second_name_only(self):
            if len(self.list_name) == 1:
                return True

        @property
        def is_second_name_and_first_letter_name(self):
            if len(self.list_name) == 2:
                if len(self.list_name[1]) == 1 or '.' in self.list_name[1]:
                    return True
        @property
        def is_second_name_and_name(self):
            if len(self.list_name) == 2 and len(self.list_name[1]) >=2 and '.' not in self.list_name[1]:
                return True

        @property
        def full_name(self)->str:
            return  f'{self.second_name} {self.name} {self.father_name}'

        @property
        def inicials(self)->str:
            return f'{self.inic_name}.{self.inic_father_name}.'




        def mark_name(self):
            if self.is_full_fio:
                self.second_name = self.list_name[0]
                self.name = self.list_name[1]
                self.father_name = self.list_name[2]
                self.method = 'is_full_fio'
                self._fix_symbols()
                return
            if self.is_fio_inic:
                self.second_name = self.list_name[0]
                self.inic_name = self.list_name[1].split('.')[0]
                self.inic_father_name = self.list_name[1].split('.')[1]
                self.method = 'is_fio_inic'
                self._fix_symbols()
                return
            if self.is_second_name_only:
                self.second_name = self.list_name[0]
                self.method = 'is_second_name_only'
                self._fix_symbols()
                return

            if self.is_second_name_and_first_letter_name:
                self.second_name = self.list_name[0]
                self.inic_name = self.list_name[1].replace('.', '')
                self.method = 'is_second_name_and_first_letter_name'
                self._fix_symbols()
                return
            if self.is_second_name_and_name:
                self.second_name = self.list_name[0]
                self.name = self.list_name[1]
                self.method = 'is_second_name_and_name'
                self._fix_symbols()
                return


            print('Не определено')

        def _fix_symbols(self):
            self.name = self.replace_sub_symbols(self.name) if self.name is not None else self.name
            self.second_name = self.replace_sub_symbols(self.second_name) if self.second_name is not None else self.second_name
            self.father_name = self.replace_sub_symbols(self.father_name) if self.father_name is not None else self.father_name
            self.inic_name = self.replace_sub_symbols(self.inic_name) if self.inic_name is not None else self.inic_name
            self.inic_father_name = self.replace_sub_symbols(self.inic_father_name) if self.inic_father_name is not None else self.inic_father_name

        def __str__(self):
            rez =     f"method =  {self.method}, "+\
                '' if not self.wet_row else f"wet_row =  {self.wet_row},    "+\
                '' if not self.second_name else f"second_name =  {self.second_name}, "+\
                '' if not self.name else f"name = {self.name}, "+\
                '' if not self.father_name else f"father_name =  {self.father_name}, "+\
                '' if not self.inic_name else f"inic_name =  {self.inic_name}, "+\
                '' if not self.inic_father_name else f"inic_father_name =  {self.inic_father_name}, "

            return rez

    class SimpClsFiz_users_erp_data(F._SimpMeta):


        DICT_ALIASES: dict[str, F.AttrInfo] = {
            "ref_key": F.AttrInfo(alias="ref_key", visible=True, is_uid=True),
            "Код": F.AttrInfo(alias="Код", visible=True, is_uid=False),
            "Наименование": F.AttrInfo(alias="Наименование", visible=True, is_uid=False),
            "Фамилия": F.AttrInfo(alias="Фамилия", visible=True, is_uid=False),
            "Имя": F.AttrInfo(alias="Имя", visible=True, is_uid=False),
            "Отчество": F.AttrInfo(alias="Отчество", visible=True, is_uid=False),
            "Инициалы": F.AttrInfo(alias="Инициалы", visible=True, is_uid=False),
            "ДатаРегистрации": F.AttrInfo(alias="ДатаРегистрации", visible=True, is_uid=False),
            "ПометкаУдаления": F.AttrInfo(alias="ПометкаУдаления", visible=True, is_uid=False),
            "MES_ДатаПодписанияКТ": F.AttrInfo(alias="MES_ДатаПодписанияКТ", visible=True, is_uid=False),
        }

        def __init__(self, ref_key: str = None, Код: str = None, Наименование: str = None, Фамилия: str = None,
                     Имя: str = None, Отчество: str = None, Инициалы: str = None, ДатаРегистрации: str = None,
                     ПометкаУдаления: bool = None, MES_ДатаПодписанияКТ: str = None):
            super().__init__()

            self.ref_key: str | None = ref_key
            self.Код: str | None = Код
            self.Наименование: str | None = self.replace_sub_symbols(Наименование.strip().lower())
            self.Фамилия: str | None = self.replace_sub_symbols(Фамилия.strip().lower())
            self.Имя: str | None = self.replace_sub_symbols(Имя.strip().lower())
            self.Отчество: str | None = self.replace_sub_symbols(Отчество.strip().lower())
            self.Инициалы: str | None = self.replace_sub_symbols(Инициалы.strip().lower()).replace(' ', '')
            self.ДатаРегистрации: str | None = ДатаРегистрации
            self.ПометкаУдаления: bool | None = ПометкаУдаления
            self.MES_ДатаПодписанияКТ: str | None = MES_ДатаПодписанияКТ

        def replace_sub_symbols(self,text)->str:
            DICT_REPLACES = {'ё': 'е', 'Ё': 'Е'}
            for k, v in DICT_REPLACES.items():
                text = text.replace(k, v)
            return text

    class SimpClsDatesKTSpace(F.ObjectSpace[SimpClsDatesKT]):
        def __init__(self):
            super().__init__(SimpClsDatesKT)
            self.data_erp:list[SimpClsFiz_users_erp_data] = None
            self.new_dates = dict()
            self.load_erp_data()
        def hand_search(self):
            return [_.Наименование for _ in self.data_erp if 'умянцева' in _.Наименование]
            return [_.Наименование for _ in self.data_erp if _.Имя and _.Отчество and 'п' == _.Имя[0] and 'п' == _.Отчество[0]]

        def send_erp(self):
            for ref,date in self.new_dates.items():
                text_post = f"""
                СсылкаФизЛица = MES_РаботаСДаннымиСервер.СсылкаПоУникальномуИдентификатору("{ref}");
                ФизЛицоОб = СсылкаФизЛица.ПолучитьОбъект();
                Результат = Новый Структура("Имя,Код,ДатаСтарая,Дата", "", "", "", "");
                Результат.ДатаСтарая = ФизЛицоОб.MES_ДатаПодписанияКТ;
                
                ФизЛицоОб.MES_ДатаПодписанияКТ = {F.datetostr(date,"'%Y%m%d%H%M%S'")};
                ФизЛицоОб.ОбменДанными.Загрузка = Истина;
                ФизЛицоОб.Записать();
                
                Результат.Имя = ФизЛицоОб.Наименование;
                Результат.Код = ФизЛицоОб.Код;
                Результат.Дата = ФизЛицоОб.MES_ДатаПодписанияКТ;
                """


                answ_o = APIERP.post_wet_code(text_post,'ERP')
                if answ_o.error:
                    print(f'ConnectionError({answ_o.errors_str})')
                else:
                    result = answ_o.data['Результат']
                    print(result)
                    pass



        def mark_refs(self):


            for elem in self.elems:
                founded = []
                if elem.method == 'is_full_fio':
                    founded = [ _ for _ in self.data_erp if _.Наименование == elem.full_name.lower()]
                elif elem.method == 'is_fio_inic':
                    founded = [ _ for _ in self.data_erp if _.Фамилия == elem.second_name.lower() and _.Инициалы == elem.inicials.lower()]
                elif elem.method == 'is_second_name_only':
                    founded = [ _ for _ in self.data_erp if _.Фамилия == elem.second_name.lower()]
                elif elem.method == 'is_second_name_and_first_letter_name':
                    founded = [ _ for _ in self.data_erp if _.Фамилия == elem.second_name.lower() and _.Имя[0] == elem.inic_name.lower()]
                elif elem.method == 'is_second_name_and_name':
                    founded = [ _ for _ in self.data_erp if _.Фамилия == elem.second_name.lower() and _.Имя == elem.name.lower()]
                if not founded:
                    #raise ValueError('Не найдено')
                    pass

                for founded_elem in founded:
                    if isinstance(elem.дата, DT):
                        self.new_dates[founded_elem.ref_key] = elem.дата



        def load_erp_data(self):
            data = None
            if F.existence_file_c('fiz_users_erp_data'):
                data = F.load_file_pickle('fiz_users_erp_data')
            if data is None:
                wet_req_text = f"""
                    ВЫБРАТЬ
                        ПРЕДСТАВЛЕНИЕ(УНИКАЛЬНЫЙИДЕНТИФИКАТОР(ФизическиеЛица.Ссылка)) КАК ref_key,
                        ФизическиеЛица.Код КАК Код,
                        ФизическиеЛица.Наименование КАК Наименование,
                        ФизическиеЛица.Фамилия КАК Фамилия,
                        ФизическиеЛица.Имя КАК Имя,
                        ФизическиеЛица.Отчество КАК Отчество,
                        ФизическиеЛица.Инициалы КАК Инициалы,
                        ФизическиеЛица.ДатаРегистрации КАК ДатаРегистрации,
                        ФизическиеЛица.ПометкаУдаления КАК ПометкаУдаления,
                        ФизическиеЛица.MES_ДатаПодписанияКТ КАК MES_ДатаПодписанияКТ
                    ИЗ
                        Справочник.ФизическиеЛица КАК ФизическиеЛица
                    ГДЕ
                        ФизическиеЛица.ЭтоГруппа = ЛОЖЬ

                    УПОРЯДОЧИТЬ ПО
                        ДатаРегистрации УБЫВ
                    """
                if wet_req_text:
                    key, data_rez = APIERP.get_wet_request(wet_req_text)

                    if key == 200:
                        data = data_rez['data']
                    else:
                        CQT.msgbox(f'Ошибка {key}')
                        return
                    F.save_file_pickle('fiz_users_erp_data', data)
            self.data_erp = [SimpClsFiz_users_erp_data._from_dict(_) for _ in data]

        def mark_names(self):
            for elem in self.elems:
                elem.mark_name()


    rezult = []
    data_exel = CEX.read_file(fr'C:\Users\a.belyakov\Downloads\Пауэрз КТ (1).xlsx','Лист_1',r1=2,c1=2)
    list_dict = F.list_of_lists_to_list_of_dicts(data_exel)

    space = SimpClsDatesKTSpace()
    space.add_elems([SimpClsDatesKT._from_dict(_) for _ in list_dict])
    space.mark_names()
    space.mark_refs()
    space.send_erp()

    pass


    def fnc_oform(tbl, *args):
        t = CQT.TableContext(tbl)
        t.tbl.setStyleSheet(CQT.MES_EDIT_CSS)
        t.hide_if_not_dev(CFG, True)
        for name_field in t.nf.keys():
            if t.width(name_field) > 500:
                t.set_width(name_field, 500)
        for row in t.rows():
            pass

    self.autotype_report_table = True
    self.DICT_ALIASES_FIELDS_REPORT = (
        SimpClsElementRegisterSecrets.DICT_ALIASES.to_ui_alias_map()
    )

    return rezult, fnc_oform




def register_of_commercial_secrets_docs(self, start_dt, end_dt) -> list[dict]:
    rezult_tbls, dict_headers =  generate_register_of_commercial_secrets_docs(start_dt, end_dt,test_mode=True)
    # PUT_KT = "O://ОБЩАЯ//Обмен//Реестр сведений КТ"
    PUT_KT = "C://Users//a.belyakov//Work folders//Desktop//временная"
    info_save_rows = []
    for it in rezult_tbls:
        result_save = save_data_to_book(it["rows"],PUT_KT,it["book"],it["sheet"],dict_headers)
        info_save_rows.append(result_save)
    if info_save_rows:
        info_lines = [
            f'{CEMOJ.СтатусыПроизводства.running} Реестр документов КТ Docs '
            f'на {F.datetostr(end_dt, "%d.%m.%Y")} обновлен:'
        ]
        info_lines.extend(info_save_rows)
    else:
        info_lines = [
            f'{CEMOJ.СтатусыПроизводства.stopped} Реестр документов КТ Docs '
            f'на {F.datetostr(end_dt, "%d.%m.%Y")} ошибка обновления'
        ]

    rezult = [{'Результат':_} for _ in info_lines]

    def fnc_oform(tbl, *args):
        t = CQT.TableContext(tbl)
        t.tbl.setStyleSheet(CQT.MES_EDIT_CSS)
        t.hide_if_not_dev(CFG, True)
        for name_field in t.nf.keys():
            if t.width(name_field) > 500:
                t.set_width(name_field, 500)
        for row in t.rows():
            pass

    self.autotype_report_table = True
    self.DICT_ALIASES_FIELDS_REPORT = dict()

    return rezult, fnc_oform

def register_of_commercial_secrets(self, start_dt, end_dt) -> list[dict]:
    if not CQT.msgboxgYN(f"Выгрузка в таблицу не предусмотрена - сразу в файл"):
        return
    rezult_tbls, dict_headers = generate_register_of_commercial_secrets(start_dt, end_dt,test_mode=True)

    # PUT_KT = "O://ОБЩАЯ//Обмен//Реестр сведений КТ"
    PUT_KT = "C://Users//a.belyakov//Work folders//Desktop//временная"
    info_save_rows = []
    for it in rezult_tbls:
        result_save = save_data_to_book(it["rows"],PUT_KT,it["book"],it["sheet"],dict_headers)
        info_save_rows.append(result_save)

    info_lines = [
        f'{CEMOJ.СтатусыПроизводства.running} Реестр документов КТ '
        f'на {F.datetostr(end_dt, "%d.%m.%Y")} обновлен:'
    ]
    info_lines.extend(info_save_rows)
    rezult = [{'Результат':_} for _ in info_lines]

    def fnc_oform(tbl, *args):
        t = CQT.TableContext(tbl)
        t.tbl.setStyleSheet(CQT.MES_EDIT_CSS)
        t.hide_if_not_dev(CFG, True)
        for name_field in t.nf.keys():
            if t.width(name_field) > 500:
                t.set_width(name_field, 500)
        for row in t.rows():
            pass

    self.autotype_report_table = True
    self.DICT_ALIASES_FIELDS_REPORT = dict()

    return rezult, fnc_oform


def compare_nomen_tnved_code(self,vid_nomen_uuid:str)->list[dict]:
    class SimpClsNomenclature(F._SimpMeta):
        uuid: str
        Артикул: str
        НаименованиеПолное: str

        DICT_ALIASES = {
            "uuid": "uuid",
            "Артикул": "Артикул",
            "НаименованиеПолное": "НаименованиеПолное",
        }

    @dataclass
    class Result:
        block: str
        status: str  # "ok" | "needs_review" | "unknown"
        reason: str = ""
        hits: list = field(default_factory=list)

    def calc_vids():
        list_sortament = [
            'Винт с шестигранной головкой ГОСТ Р ИСО 4017 - M10x60-8.8-A6J',
            'Винт с шестигранной головкой ГОСТ Р ИСО 4017 - M14x50-A2-70',
            'Гайка шестигранная нормальная ГОСТ ISO 4032-M10-А2-70',
            'Гайка шестигранная нормальная ГОСТ ISO 4032-M14-А2-70',
            'Гайка шестигранная нормальная ГОСТ ISO 4032-M24-8-A6J',
            'Гайка шестигранная нормальная ГОСТ ISO 4032-M24LH-8-A6J',
            'Круг В1-16 ГОСТ 2590-2006 / 12Х18Н10Т ГОСТ 5949-2018',
            'Круг В1-25 ГОСТ 2590-2006 / 09Г2С ГОСТ 19281-2014',
            'Круг В1-30 ГОСТ 2590-2006 / 45 ГОСТ 1050-2013',
            'Круг В1-45 ГОСТ 2590-2006 / 12Х18Н10Т ГОСТ 5949-2018',
            'Круг В1-60 ГОСТ 2590-2006 / 12Х18Н10Т ГОСТ 5949-2018',
            'Круг В1-80 ГОСТ 2590-2006 / 12Х18Н10Т ГОСТ 5949-2018',
            'Круг В1-80 ГОСТ 2590-2006 / 45Х ГОСТ 4543-2016',
            'Лист Б-ПН-1 ГОСТ 19903-2015 / 08Х13 ГОСТ 5582-75 1250 x 2500',
            'Лист Б-ПН-10 ГОСТ 19903-2015 / 09Г2С ГОСТ 19281-2014 1500 x 3000',
            'Лист Б-ПН-10ГОСТ 19903-2015 / 12Х18Н10Т ГОСТ 7350-77 1500 x 3000',
            'Лист Б-ПН-12 ГОСТ 19903-2015 / 09Г2С ГОСТ 19281-2014 1500 x 3000',
            'Лист Б-ПН-16 ГОСТ 19903-2015 / 09Г2С ГОСТ 19281-2014 1500 x 3000',
            'Лист Б-ПН-16 ГОСТ 19903-2015 / 12Х18Н10Т ГОСТ 7350-77 1500 x 3000',
            'Лист Б-ПН-2 ГОСТ 19903-2015 / Ст3сп5 ГОСТ 16523-97 1250 x 2500',
            'Лист Б-ПН-3 ГОСТ 19903-2015 / 12Х18Н10Т ГОСТ 5582-75 1500 x 3000',
            'Лист Б-ПН-5 ГОСТ 19903-2015 / 12Х18Н10Т ГОСТ 7350-77 1500 x 3000',
            'Лист Б-ПН-6 ГОСТ 19903-2015 / 12Х18Н10Т ГОСТ 7350-77 1500 x 3000',
            'Лист Б-ПН-8 ГОСТ 19903-2015 / 12Х18Н10Т ГОСТ 7350-77 1500 x 3000',
            'Подшипниковый узел фланцевый UCF 208',
            'Труба 32х3,5 ГОСТ 8734-75 / 09Г2С ГОСТ 8733-74',
            'Труба 48x3 - 12Х18Н10Т ГОСТ 9941-22',
            'Труба 60x5 - 12Х18Н10Т ГОСТ 9940-81',
            'Шайба 10 12Х18Н10Т ГОСТ 6402-70',
            'Шайба 14 12Х18Н10Т ГОСТ 6402-70',
            'Шайба C.10.21 ГОСТ 11371-78',
            'Шайба C.14.21 ГОСТ 11371-78',
            'Шайба C.16.01.016 ГОСТ 11371-78',
            'Шплинт 4х28.016 ГОСТ 397-79',
            'Винт с шестигранной головкой ГОСТ Р ИСО 4017 - M10x60-A2-70',
            'Винт с шестигранной головкой ГОСТ Р ИСО 4017 - M14x50-8.8-A6J',
            'Лист Б-ПН-12 ГОСТ 19903-2015 / 12Х18Н10Т ГОСТ 7350-77 1500 x 3000',
            'Лист Б-ПН-14 ГОСТ 19903-2015 / 12Х18Н10Т ГОСТ 7350-77 1500 x 3000',
            'Лист Б-ПН-2 ГОСТ 19903-2015 / 09Г2С ГОСТ 19281-2014 1250 x 2500',
            'Лист Б-ПН-25 ГОСТ 19903-2015 / 09Г2С ГОСТ 19281-2014 1500 x 3000',
            'Труба 60х11-12Х18Н10Т ТУ 14-3Р-55-2001',
            'Гайка шестигранная нормальная ГОСТ ISO 4032-M10-8-A6J',
            'Гайка шестигранная нормальная ГОСТ ISO 4032-M14-8-A6J',
            'Круг В1-24 ГОСТ 2590-2006 / 20 ГОСТ 1050-2013',
            'Круг В1-25 ГОСТ 2590-2006 / 45 ГОСТ 1050-2013',
            'Круг В1-45 ГОСТ 2590-2006 / 45 ГОСТ 1050-2013',
            'Круг В1-60 ГОСТ 2590-2006 / 09Г2С ГОСТ 19281-2014',
            'Лист Б-ПН-3 ГОСТ 19903-2015 / 09Г2С ГОСТ 19281-2014 1500 x 3000',
            'Лист Б-ПН-5 ГОСТ 19903-2015 / 09Г2С ГОСТ 19281-2014 1500 x 3000',
            'Лист Б-ПН-6 ГОСТ 19903-2015 / 09Г2С ГОСТ 19281-2014 1500 x 3000',
            'Лист Б-ПН-8 ГОСТ 19903-2015 / 09Г2С ГОСТ 19281-2014 1500 x 3000',
            'Труба 32х4 ГОСТ 8732-78 / Б20 ГОСТ 8731-74',
            'Труба 50х4 ГОСТ 8732-78 / Б20 ГОСТ 8731-74',
            'Труба 76х12-20 ТУ 14-3Р-55-2001',
            'Шайба 10 65Г 016 ГОСТ 6402-70',
            'Шайба 14 65Г 016 ГОСТ 6402-70',
            'Шайба C.10.01.016 ГОСТ 11371-78',
            'Шайба C.14.01.016 ГОСТ 11371-78',
            'Шайба C.20.01.016 ГОСТ 11371-78',
            'Шплинт 5х36.016 ГОСТ 397-79',
            'Винт с шестигранной головкой ГОСТ Р ИСО 4017 - M10x40-8.8-A6J',
            'Винт с шестигранной головкой ГОСТ Р ИСО 4017 - M8x50-8.8-A6J',
            'Гайка шестигранная нормальная ГОСТ ISO 4032-M8-8-A6J',
            'Грунт-эмаль АК-21 ТУ 20.30.12-031-43711444-2019 (серая)',
            'Круг В1-25 ГОСТ 2590-2006 / 20 ГОСТ 1050-2013',
            'Круг В1-36 ГОСТ 2590-2006 / 09Г2С ГОСТ 19281-2014',
            'Круг В1-56 ГОСТ 2590-2006 / 45 ГОСТ 4543-2016',
            'Круг В1-6 ГОСТ 2590-2006 / 20 ГОСТ 1050-2013',
            'Лист Б-ПН-4 ГОСТ 19903-2015 / 09Г2С ГОСТ 19281-2014 1500 x 3000',
            'Набивка уплотнительная АП 6х6 ГОСТ 5152-84',
            'Подшипниковый узел фланцевый UCFL 204',
            'Пруток ПКРН 35,0 БраЖ9-4 ГОСТ 1628-2019',
            'Сварочная проволока Св-08Г2С 0,8 ГОСТ 2246-70',
            'Сварочная проволока Св08Г2С 1,0 мм ГОСТ 2246-70',
            'Труба 27х4 ГОСТ 8734-75 / 09Г2С ГОСТ 8733-74',
            'Труба 34х4 ГОСТ 8734-75 / 09Г2С ГОСТ 8733-74',
            'Шайба 8 65Г.016 ГОСТ 6402-70',
            'Шайба C.8.01.016 ГОСТ 11371-78',
            'Винт с шестигранной головкой ГОСТ Р ИСО 4017 - M12x30-8.8-A6J',
            'Гайка шестигранная нормальная ГОСТ ISO 4032-M16-8-A6J',
            'Гайка шестигранная нормальная ГОСТ ISO 4032-M16LH-8-A6J',
            'Грунт-эмаль ХВ-0278 (серая) ТУ 6-27-174-2000',
            'Круг В1-16 ГОСТ 2590-2006 / 20 ГОСТ 1050-2013',
            'Лист Б-ПН-10 ГОСТ 19903-2015 / Ст3сп5 ГОСТ 14637-89 1500 x 3000',
            'Лист Б-ПН-12 ГОСТ 19903-2015 /Ст3сп5 ГОСТ 16523-97 1500 x 3000',
            'Лист Б-ПН-3 ГОСТ 19903-2015 / Ст3сп5 ГОСТ 16523-97 1500 x 3000',
            'Лист Б-ПН-5 ГОСТ 19903-2015 / Ст3сп5 ГОСТ 14637-89 1500 x 3000',
            'Лист Б-ПН-6 ГОСТ 19903-2015 / Ст3сп5 ГОСТ 14637-89 1500 x 3000',
            'Лист Б-ПН-8 ГОСТ 19903-2015 / Ст3сп5 ГОСТ 14637-89 1500 x 3000',
            'Подшипниковый узел фланцевый UCFL 208',
            'Сварочная проволока Св08Г2С 1,2 мм ГОСТ 2246-70',
            'Труба 48х3,5 ГОСТ 8734-75 / Б09Г2С ГОСТ 8733-74',
            'Труба 60х12-20 ТУ 14-3Р-55-2001',
            'Труба 60х5-20 ТУ 14-3Р-55-2001',
            'Шайба 12 65Г 016 ГОСТ 6402-70',
            'Шайба C.12.01.016 ГОСТ 11371-78',

        ]
        dict_vids = dict()
        for it in list_sortament:
            wet_req_text = f"""
            ВЫБРАТЬ
         ПРЕДСТАВЛЕНИЕ(УНИКАЛЬНЫЙИДЕНТИФИКАТОР(Номенклатура.ВидНоменклатуры)) КАК _ref,
        Номенклатура.ВидНоменклатуры.Наименование КАК ВидНоменклатурыНаименование
    ИЗ
        Справочник.Номенклатура КАК Номенклатура
    ГДЕ
        Номенклатура.Наименование = "{it}"
        """
            key, data_rez = APIERP.get_wet_request(wet_req_text,  lazy_method_huours=1)

            if key != 200:
                CQT.msgbox(f'Ошибка получения данных, код ({key}) из ERP')
                return
            if not data_rez['data']:
                print(f'Не найден {it}')
                continue
            row_rez =data_rez['data'][0]

            dict_vids[row_rez['_ref']] = row_rez['ВидНоменклатурыНаименование']

        print('|'.join(list(dict_vids.keys())))

    #     self.calc_vids()

    rezult = []
    wet_req_text = f"""
    ВЫБРАТЬ
     ПРЕДСТАВЛЕНИЕ(УНИКАЛЬНЫЙИДЕНТИФИКАТОР(Номенклатура.Ссылка)) КАК uuid,
    
    Номенклатура.Артикул КАК Артикул,

    Номенклатура.НаименованиеПолное КАК НаименованиеПолное
    
ИЗ
    Справочник.Номенклатура КАК Номенклатура
ГДЕ
    Номенклатура.ВидНоменклатуры = &ВидНоменклатуры
    
"""
    refs = APIERP.Refs_wet(wet_req_text)
    ref_res = APIERP.Ref_wet('ВидНоменклатуры', 'Справочники.ВидыНоменклатуры', vid_nomen_uuid)
    refs.add_ref(ref_res)

    key, data_rez = APIERP.get_wet_request(wet_req_text, refs=refs,lazy_method_huours= 10)

    if key != 200:
        CQT.msgbox(f'Ошибка получения данных, код ({key}) из ERP')
        return
    data_rez = [SimpClsNomenclature._from_dict(_) for _ in data_rez['data']]

    # ============================================================
    # БЛОК 1. ПРАВИЛА КЛАССИФИКАЦИИ
    # ============================================================
    # (блок, [регэкспы], приоритет)
    # приоритет: цветные металлы > крепёж > прокат стальной

    # блоки, у которых парсим числовой размер
    SIZE_BLOCKS = frozenset({
        "fastener_bolt", "fastener_screw", "fastener_nut", "fastener_stud",
        "fastener_washer", "fastener_pin", "fastener_other",
        "pipe_fitting", "sealing_packing",
        "rolled_steel_pipe", "rolled_steel_section", "rolled_steel_sheet",
        "rolled_steel_round", "rolled_steel_rebar", "forging",
        "rolled_titanium", "rolled_aluminum", "rolled_copper", "rolled_other",
        "profiled_sheet", "titanium_sheet", "aluminum_sheet", "steel_strip",
    })

    # блоки ЛКМ/химии — парсим атрибуты, не размер
    PAINT_BLOCKS = frozenset({
        "paint_water", "paint_solvent", "paint_oil",
        "paint_powder", "solvent", "putty",
    })
    BRAND_MAP = {
        # brand (в normalize-форме) : (block, kind, polymer)
        "hardtop": ("paint_solvent", "эмаль", "polyurethane"),  # Jotun полиуретан
        "jotamastic": ("paint_solvent", "эмаль", "epoxy"),  # Jotun эпоксид
        "jotun": ("paint_solvent", "эмаль", "other"),
        "jotun_": ("paint_solvent", "эмаль", "other"),
    }
    RULES = [
        # СВАРКА — ВЫШЕ всего проката, иначе «пруток» и «ВТ1» перехватывают
        ("welding", [
            r"\bэлектрод",                         # электроды
            r"свар\w*\s+(проволок|прут)",          # сварочная проволока/прутки
            r"(проволок\w*|прут\w*)\s+свар",           # проволока/прутки сварочные
            r"\bсв[-\s]\d",                        # Св-08Г2С, св 04Х19Н9
            r"\bautrod\b", r"\btigrod\b",          # ESAB бренды
            r"\bmig\s+ewc\b", r"\bok\s+autrod\b",
            r"наплав\w*\s+проволок",               # наплавочная
        ], 96),
        ("profiled_sheet", [
            r"профнастил", r"профилирован",
            r"\bн\d{2,3}\s+\d+",  # Н57 750
            r"\bс\d{2,3}\s+\d{3,4}\b",  # С21 1000 — но НЕ С255 4
        ], 95),

        ("titanium_sheet", [
            r"(?:лист|плит|лент).*(?:\bвт1|\bтитан)",
            r"(?:\bвт1|\bтитан).*(?:лист|плит)",
        ], 94),

        ("aluminum_sheet", [
            r"(?:лист|плит).*(?:алюмин|\bал\.|\bамг|\bамц|\bад|\bд16|\bв95|\b1915|\b1561)",
            r"(?:алюмин|\bал\.|\bамг|\bамц|\bад|\bд16|\bв95|\b1915|\b1561).*(?:лист|плит)",
        ], 93),

        ("steel_strip", [r"\bлент"], 92),

        ("rolled_titanium", [r"\bвт1", r"\bтитан"], 90),
        ("rolled_aluminum", [
            r"алюмин", r"\bал\.", r"\bамг", r"\bамц",
            r"\bад\b", r"\bад\d", r"\bд16", r"\bв95", r"\b1915", r"\b1561",
        ], 90),
        ("rolled_copper", [r"\bмед[ьи]\b", r"латун", r"бронз"], 90),

        # ЛКМ и химия — ВЫШЕ rolled_other
        ("paint_powder", [r"\bпорошков"], 96),
        ("paint_water", [
            r"водоэмульс", r"водно[.\s-]?дисперс",
            r"водн\w*\s*эмульс", r"латексн",
        ], 95),
        ("paint_oil", [
            r"\bмаслян", r"\bма[\s-]?\d{2,3}\b", r"\bолиф",
        ], 95),

        ("paint_solvent", [
            r"\bэмал", r"\bгрунт", r"\bлак\b", r"\bкраск",
            r"\bбелил", r"\bпокрыт", r"\bцинкор",
            r"\bкомпозици", r"\bлкм\b",
            r"\bорганосиликат", r"\bполисилоксан",
            r"\bполиситэк", r"\bцерта\b", r"\bcerta\b",
            r"\bармокот",  # ← новое: Армокот F100
            r"\bко[\s-]?\d{3,4}",
        ], 94),

        # ПОНИЖЕН с 97 → 90: комплект «Грунт + отвердитель» уйдёт в paint_solvent
        ("paint_hardener", [r"\bотвердит"], 90),

        ("solvent", [
            r"\b646\b", r"\b647\b", r"\b648\b",
            r"нефрас", r"уайт[.\s-]?спирит",
            r"растворит", r"разбавит",
        ], 94),
        ("putty", [r"шпатл", r"замазк"], 94),

        # металлы — ниже ЛКМ
        ("rolled_other", [r"никел", r"\bцинк"], 90),

        # НОВОЕ: арматура и поковки
        ("rolled_steel_rebar", [r"\bарматур"], 15),
        ("forging", [r"\bпоковк", r"\bпоков"], 15),

        ("fastener_bolt", [r"\bболт"], 55),
        ("fastener_screw", [r"\bвинт", r"\bшуруп", r"\bсаморез", r"\bсамонареза"], 55),
        ("fastener_nut", [r"\bгайк"], 55),
        ("fastener_stud", [r"\bшпильк"], 55),
        ("fastener_pin", [r"\bшплинт", r"\bштифт"], 50),
        ("fastener_washer", [r"\bшайб"], 50),
        ("fastener_other", [r"\bзакл[её]пк", r"\bанкер", r"\bдюбел"], 45),

        ("sealing_packing", [r"набивк", r"\bграфлекс", r"\bфум\b", r"\bтрг\b"], 85),
        ("cable_gland", [r"\bwiska", r"\bemug", r"кабельн\w*\s*ввод"], 80),
        ("bearing_unit", [
            r"подшипников\w*\s+узел",
            r"\buс?[cf]p?\s*\d", r"\bucfl?\s*\d", r"\buct\s*\d",
            r"\bsn[hl]?\s*\d", r"\bsng\s*\d",
        ], 30),
        ("bearing", [r"\bподшипник"], 25),
        ("steel_ball", [r"\bшарик\b", r"\bшары?\b"], 25),

        ("pipe_fitting", [r"муфт", r"\bфланец\b|\bфланцев\w*\s+(соединен|арматур)", r"\bотвод", r"тройник",
                          r"\bниппел", r"\bсгон"], 20),

        ("rolled_steel_pipe", [r"\bтруб"], 10),
        ("rolled_steel_section", [r"уголок", r"швеллер", r"двутавр",
                                  r"\bполос[аы]\b", r"\bпрофиль\b"], 10),
        ("rolled_steel_sheet", [r"\bлист", r"\bлистов", r"\bрулон",
                                r"\bплит", r"\bоц\b", r"оцинк"], 10),
        ("rolled_steel_round", [r"\bкруг\b", r"\bпруток", r"\bпрут\b",
                                r"\bстержень", r"\bкатанк"], 10),
        ("rolled_copper", [
            r"\bмед[ьи]\b", r"латун", r"бронз",
            r"\bбр[а-яё]*\d",  # БрО6, Бр05, БраЖ9
            r"\bлс?\d",  # ЛС59, Л63
            r"\bдкр|пкрн",  # ДКРВТ/ДКРНМ/ДКРНП, ПКРН/ПКРНК/ПКРНТ/ПКРНХ
        ], 90),
    ]

    # ГОСТ/ТУ/DIN/ISO — шум для поиска
    NOISE = re.compile(r"(гост|ту|din|iso|gost|стб)\s*[\d\-–\.]+", re.IGNORECASE)

    # признаки размера: [мm]\d+ — и кириллица, и латиница, без \b
    REQUIRED_HINTS = {
        "welding": r"\d",
        "SHEET_SIZE": r"\d+[.,]\d+|\b\d{1,2}\b|\d+\s*[xх]\s*\d+",
        "fastener_bolt": r"[мm]?\s*\d+[.,]?\d*\s*[xх]\s*\d+|[мm]\d+",
        "fastener_screw": r"[мm]?\s*\d+[.,]?\d*\s*[xх]\s*\d+|[мm]\d+",
        "fastener_nut": r"[мm]\d+|\b\d{1,3}\b",  # М14, m14, 2М12, АМ16 — всё ловится
        "fastener_pin":    r"\d",
        "fastener_washer": r"(?<!\d)\d{1,3}(?:[.,]\d+)?(?!\d)",
        "fastener_stud": r"[мm]\d+",
        "rolled_steel_round": r"(?<!\d)\d{1,3}(?!\d)",
        "rolled_steel_section": r"\d+",
        "rolled_steel_pipe": r"\d+\s*[xх]\s*\d+",
        "rolled_steel_rebar": r"\b\d{1,3}\b",
        "forging": r"\b\d{1,4}\b",
        "rolled_titanium": r"\b\d{1,3}\b|\d+\s*[xх]\s*\d+",
        "pipe_fitting": r"\d+",
        "rolled_aluminum": r"\d+",
        "rolled_copper": r"\d+",
        "cable_gland": r"\d+",
        "sealing_packing": r"\d+",
        "profiled_sheet": r"\d+[.,]\d+|\b\d{1,2}\b|\d+\s*[xх]\s*\d+",
        "titanium_sheet": r"\d+[.,]\d+|\b\d{1,2}\b|\d+\s*[xх]\s*\d+",
        "aluminum_sheet": r"\d+[.,]\d+|\b\d{1,2}\b|\d+\s*[xх]\s*\d+",
        "steel_strip": r"\d+[.,]\d+|\b\d{1,2}\b|\d+\s*[xх]\s*\d+",
        "rolled_steel_sheet": r"\d+[.,]\d+|\b\d{1,2}\b|\d+\s*[xх]\s*\d+",
        "bearing": r"\d",
        "bearing_unit": r"\d",
        "steel_ball": r"\d",
    }

    def parse_housing(name: str):
        s = normalize(name or "").upper()
        # кириллические двойники → латиница
        s = s.replace("С", "C").replace("Р", "P").replace("У", "Y").replace("Х", "X")
        # порядок важен: UCFL до UCF, UCP до UC
        if "UCFL" in s: return "UCFL"
        if "UCP" in s: return "UCP"
        if "UCT" in s: return "UCT"
        if "UCF" in s: return "UCF"
        if "SNH" in s: return "SNH"
        if "SNG" in s: return "SNG"
        return ""
    def _num(x):
        """'4,2' или '4.2' → 4.2; '4' → 4; кривое → None."""
        x = str(x).replace(",", ".")
        try:
            f = float(x)
            return int(f) if f.is_integer() else f
        except (ValueError, TypeError):
            return None

    def _find_thickness(s2):
        """Толщина листа: дробное приоритетно, иначе целое 1–30, без марок."""
        s3 = re.sub(r"\bвт1[-\s]?0\b", " ", s2)
        s3 = re.sub(r"\bамг\S*\b", " ", s3)
        s3 = re.sub(r"\bамц\S*\b", " ", s3)
        s3 = re.sub(r"\bад-?[0-9]*[а-я0-9]*\b", " ", s3)
        s3 = re.sub(r"\b[0-9]{2}х[0-9]{2}[а-я0-9]*\b", " ", s3)
        s3 = re.sub(r"\bст[0-9]+[а-я0-9]*\b", " ", s3)
        s3 = re.sub(r"\b[а-я][0-9]+[а-я0-9]*\b", " ", s3)
        m = re.search(r"(\d+[.,]\d+)", s3)
        if m:
            return _num(m.group(1))
        for mm in re.finditer(r"\b(\d{1,2})\b", s3):
            v = int(mm.group(1))
            if 1 <= v <= 30:
                return v
        return None

    def parse_welding(name: str):
        s = normalize(name or "")
        out = {"wtype": "", "wmaterial": "", "diameter": None}

        # ---------- 1) тип ----------
        if re.search(r"порошков|flux[\s-]?cored|\bfcw\b|e71t", s):
            out["wtype"] = "wire_flux"
        elif re.search(r"проволок|\bautrod\b", s):
            out["wtype"] = "wire"
        elif re.search(r"\bпрут|\btigrod\b", s):
            out["wtype"] = "rod"
        elif re.search(r"\bэлектрод", s):
            out["wtype"] = "electrode"

        # ---------- 2) материал ----------
        if re.search(r"\bвт1|титан", s):
            out["wmaterial"] = "titanium"
        elif re.search(r"5356|4047|алюмин|\bал\b|\bамг", s):
            out["wmaterial"] = "aluminum"
        elif re.search(r"nicrmo|nife|\bni\d|\bn1\b", s):  # + N1
            out["wmaterial"] = "nickel"
        elif re.search(r"панч|наплав", s):
            out["wmaterial"] = "hardfacing"
        elif re.search(r"308l|309l|316l|347l?|904l|\b430\b|430\s", s):
            out["wmaterial"] = "stainless"
        elif re.search(r"х\d+н\d+|х\d+х\d+", s):  # БЕЗ \b — ловит «04х19н9»
            out["wmaterial"] = "stainless"
        elif re.search(r"crmo|хмф|хгс|хн2м|08г2с|er70s|\bsg[23]\b|09г2с", s):
            out["wmaterial"] = "carbon_lowalloy"
        elif re.search(r"\b1[23]\s+\d{2}\b", s):
            out["wmaterial"] = "carbon_lowalloy"
        else:
            out["wmaterial"] = "other"

        # ---------- 3) диаметр ----------
        s2 = s
        s2 = re.sub(r"\bвт1[\s-]*0+", " ", s2)
        s2 = re.sub(r"гост\s*\d+(\s*[-–]?\s*\d+)?", " ", s2)
        s2 = re.sub(r"\bсв[\s-]*[а-яё\d]+", " ", s2)
        # марки: 08ХГ2С, 04Х19Н9, 10Х16Н25
        s2 = re.sub(r"\b\d{2}[хx][а-яё\d]*", " ", s2)
        # одиночная цифра + X (9ХС, 8Х4) — но НЕ трогает 4 в «2.4х1000»
        s2 = re.sub(r"(?<![\d.,])\d[хx][а-яё\d]*", " ", s2)
        # 308LSI, 316LSI (но не «5356» — там нет «s»)
        s2 = re.sub(r"\b\d{3,4}l?si?\b", " ", s2)
        s2 = re.sub(r"\bnicrmo[\s-]?\d*\b", " ", s2)
        s2 = re.sub(r"\bcrmo\s*\d*\b", " ", s2)
        s2 = re.sub(r"\bn\d\b", " ", s2)
        s2 = re.sub(r"\bsg\d\b", " ", s2)
        s2 = re.sub(r"\ber70s[\s-]?\d\b", " ", s2)

        def _valid(v):
            return v is not None and 0.1 <= v <= 20

        # 3.1 Ø / ф / д / d
        for pat in (r"[øØ]\s*(\d+(?:[.,]\d+)?)",
                    r"\bф\.?\s*(\d+(?:[.,]\d+)?)",
                    r"\b[дd]\s*[=\.]?\s*(\d+(?:[.,]\d+)?)"):
            m = re.search(pat, s2)
            if m:
                v = _num(m.group(1))
                if _valid(v):
                    out["diameter"] = v
                    return out

        # 3.2 D×L
        m = re.search(r"(\d+(?:[.,]\d+)?)\s*[xх*]\s*\d+", s2)
        if m:
            v = _num(m.group(1))
            if _valid(v):
                out["diameter"] = v
                return out

        # 3.3 «N мм» — N ≤ 20; для «350 мм» ищем мелкое число перед «мм»
        for m_mm in re.finditer(r"(\d+(?:[.,]\d+)?)\s*(?:мм|mm)\b", s2):
            v = _num(m_mm.group(1))
            if _valid(v):
                out["diameter"] = v
                return out
            prefix = s2[:m_mm.start()]
            for m_pre in re.finditer(r"(?<![а-яёa-z\d])(\d{1,2}(?:[.,]\d+)?)(?!\d)", prefix):
                pv = _num(m_pre.group(1))
                if pv is not None and 0.1 <= pv <= 10:
                    out["diameter"] = pv
                    return out

        # 3.4 fallback
        m = re.search(r"(?<![а-яёa-z\d])(\d{1,2}(?:[.,]\d+)?)(?!\d)", s2)
        if m:
            v = _num(m.group(1))
            if _valid(v):
                out["diameter"] = v

        return out


    def parse_bearing(name: str, block: str):
        s = normalize(name or "")
        out = {"btype": "", "bore": ""}

        # ---------- 1) описательное слово ----------
        if re.search(r"игольчат", s):
            out["btype"] = "needle"
        elif re.search(r"шариков|шарик\b", s):
            out["btype"] = "ball"
        elif re.search(r"роликов", s):
            out["btype"] = "roller_cyl"
        elif re.search(r"коническ", s):
            out["btype"] = "tapered"
        elif re.search(r"сферическ", s):
            out["btype"] = "roller_spherical"
        elif re.search(r"\bnj\d|\bnu\d|\bnup\d|\bn\d{3}\b", s):
            out["btype"] = "roller_cyl"
        elif re.search(r"\bjp\d|\bjm\d", s):
            out["btype"] = "tapered"
        # ---------- 2) упорный ----------
        if re.search(r"\bупорн", s):
            base = out["btype"] or "ball"
            # упорный шариковый → ball_thrust; упорный роликовый → roller_thrust
            if base in ("ball",):
                out["btype"] = "ball_thrust"
            elif base in ("roller_cyl", "roller_spherical", "tapered", "needle"):
                out["btype"] = "roller_thrust"
            else:
                out["btype"] = "ball_thrust"

        # ---------- 3) из обозначения ----------
        if not out["btype"]:
            m = re.search(r"(?<![\d.])(\d{3,7})(?![\d.])", s)
            if m:
                num = m.group(1)
                # 3.0 ГОСТ-серии: пробуем с префиксом и без (класс точности 1,2,5,6,7)
                if len(num) >= 4 and not out["btype"]:
                    series_map = {
                        "36": "ball_angular", "46": "ball_angular", "66": "ball_angular",
                        "32": "roller_cyl",
                        "35": "roller_spherical",
                        "72": "tapered", "73": "tapered", "75": "tapered", "76": "tapered",
                    }
                    for cand in (num, num[1:] if num[0] in "12567" else None):
                        if cand and len(cand) >= 4 and cand[:2] in series_map:
                            out["btype"] = series_map[cand[:2]]
                            break
                # 3.1 ISO 4-значные
                if len(num) == 4 and num[0] != "0":
                    a, b = num[0], num[1]
                    if a == "6" and b in "0123":
                        out["btype"] = "ball"  # 60xx/61xx/62xx/63xx — radial ball
                    elif a == "6" and b in "789":
                        out["btype"] = "ball_angular"  # 67xx/68xx/69xx — angular
                    elif a == "7" and b in "0123":
                        out["btype"] = "tapered"
                    elif a == "8" and b in "1234":
                        out["btype"] = "ball_thrust"
                    elif a == "9":
                        out["btype"] = "roller_thrust"
                    elif a == "5":
                        out["btype"] = "roller_spiral"

                # 3.2 ГОСТ 3-значные (208, 304, 113)
                if not out["btype"] and len(num) == 3 and num[0] in "1234":
                    out["btype"] = "ball"

                # 3.3 ГОСТ 4-значные (1312, 3614)
                if not out["btype"] and len(num) == 4 and num[0] != "0":
                    gost_map = {
                        "1": "ball",  # шариковый радиальный (НЕ сферический)
                        "2": "roller_cyl",
                        "3": "roller_spherical",
                        "4": "roller_cyl",  # 4-значные 4xxx = роликовый; игольчатый — с 5+ цифр
                        "5": "roller_spiral",
                        "6": "ball_angular",
                        "7": "tapered",
                        "8": "ball_thrust",
                        "9": "roller_thrust",
                    }
                    out["btype"] = gost_map.get(num[0], "")

                # 3.4 5+ цифр: срезаем префикс точности (1, 2, 5, 6, 7), потом 3-4 цифры
                if not out["btype"] and len(num) >= 5:
                    # первая цифра класса точности — 1, 2, 5, 6, 7
                    core = num
                    if core[0] in "12567":
                        core = core[1:]
                    # теперь 3–4 цифры; если 4 — тип = первая цифра
                    if len(core) >= 4:
                        sub = core[:4]
                        gost_map = {
                            "1": "ball", "2": "roller_cyl", "3": "roller_spherical",
                            "4": "roller_cyl", "5": "roller_spiral", "6": "ball_angular",
                            "7": "tapered", "8": "ball_thrust", "9": "roller_thrust",
                        }
                        out["btype"] = gost_map.get(sub[0], "")
                    elif len(core) == 3 and core[0] in "1234":
                        out["btype"] = "ball"
        # ---------- 5) шарик: диаметр после Ø или просто число ----------
        if block == "steel_ball":
            m = re.search(r"[øØ]\s*(\d+(?:[.,]\d+)?)", s)
            if not m:
                m = re.search(r"(?<!\d)(\d+(?:[.,]\d+)?)\s*мм", s)
            if not m:
                m = re.search(r"(?<!\d)(\d+(?:[.,]\d+)?)(?!\d)", s)
            if m:
                out["bore"] = _num(m.group(1))
            out["btype"] = "ball"
            return out
        # ---------- 4) bore ----------
        # 4.1 явные габариты DхDхD
        m = re.search(r"(\d+)\s*[xх]\s*(\d+)\s*[xх]\s*(\d+)", s)
        if m:
            out["bore"] = int(m.group(1))
        else:
            # 4.2 из обозначения: для ISO и ГОСТ последние 2 цифры = код диаметра
            m = re.search(r"(?<![\d.])(\d{3,7})(?![\d.])", s)
            if m:
                num = m.group(1)
                # для 5+ цифр берём хвост: 1000908 → 0908 → 08 → 40
                if len(num) >= 5:
                    tail = num[-4:] if len(num) >= 4 else num
                    dcode = int(tail[-2:])
                else:
                    dcode = int(num[-2:])
                if dcode == 0:
                    out["bore"] = 10
                elif dcode == 1:
                    out["bore"] = 12
                elif dcode == 2:
                    out["bore"] = 15
                elif dcode == 3:
                    out["bore"] = 17
                elif dcode >= 4:
                    b = dcode * 5
                    if b <= 200:  # реалистичный диаметр
                        out["bore"] = b
                    # иначе — оставляем пусто, человек проверит

        return out
    def parse_paint(name: str, block: str):
        s = normalize(name or "")
        out = {"kind": "", "medium": "", "polymer": ""}

        # ---- kind ----
        if re.search(r"\bэмал", s):
            out["kind"] = "эмаль"
        elif re.search(r"\bгрунт", s):
            out["kind"] = "грунт"
        elif re.search(r"\bлак\b", s):
            out["kind"] = "лак"
        elif re.search(r"\bкраск", s):
            out["kind"] = "краска"
        elif re.search(r"\bшпатл", s):
            out["kind"] = "шпатлёвка"
        elif re.search(r"\bолиф", s):
            out["kind"] = "олифа"
        elif re.search(r"\bбелил", s):
            out["kind"] = "белила"
        elif re.search(r"\bпокрыт", s):
            out["kind"] = "покрытие"
        elif re.search(r"\bкомпозици", s):
            out["kind"] = "композиция"
        elif re.search(r"\bполиситэк", s):
            out["kind"] = "композиция"  # ← новое
        elif re.search(r"\bцерта\b|\bcerta\b", s):
            out["kind"] = "эмаль"  # ← новое (термостойкая)
        elif re.search(r"\bцинкор", s):
            out["kind"] = "покрытие"  # ← новое
        elif re.search(r"\bлкм\b", s):
            out["kind"] = "лкм"
        elif re.search(r"\bрастворит|\bнефрас|\bуайт", s):
            out["kind"] = "растворитель"
        elif re.search(r"\bотвердит", s):
            out["kind"] = "отвердитель"

        # ---- medium ----
        if block == "paint_powder":
            out["medium"] = "powder"
        elif re.search(r"водоэмульс|водно[.\s-]?дисперс|водн\w*\s*эмульс|латексн", s):
            out["medium"] = "water"
        elif re.search(r"\bмаслян|\bолиф|\bма[\s-]?\d", s):
            out["medium"] = "oil"
        elif re.search(r"\bрастворит|\bнефрас|\bуайт", s):
            out["medium"] = "solvent"
        else:
            out["medium"] = "solvent"

        # ---- polymer ----
        if block == "paint_powder":
            # порошковые: PE = полиэстер, EP = эпоксид, PU = полиуретан
            if re.search(r"\bpe[\s-]?\d|полиэфир", s):
                out["polymer"] = "polyester_alkyd"
            elif re.search(r"\bep[\s-]?\d|эпоксид", s):
                out["polymer"] = "epoxy"
            elif re.search(r"\bpu[\s-]?\d|полиуретан", s):
                out["polymer"] = "polyurethane"
            else:
                out["polymer"] = "other"
        elif re.search(r"органосиликат|кремнийорган|\bко[\s-]?\d{3}"
                       r"|полисилоксан|силикон|полиситэк", s):
            out["polymer"] = "silicone"
        elif re.search(r"силикат|цинк[.\s-]?силикат|этилсиликат", s):
            out["polymer"] = "silicate"
        elif re.search(r"акрил|винил|\bхв[\s-]?\d|\bхс[\s-]?\d|перхлорвинил", s):
            out["polymer"] = "acrylic_vinyl"
        elif re.search(r"полиэфир|алкид|\bпф[\s-]?\d|\bгф[\s-]?\d|\bфл[\s-]?\d", s):
            out["polymer"] = "polyester_alkyd"
        elif re.search(r"эпоксид|\bэп[\s-]?\d", s):
            out["polymer"] = "epoxy"
        elif re.search(r"полиуретан|\bпу\b|\bpur\b", s):
            out["polymer"] = "polyurethane"
        elif re.search(r"нитроцеллюлоз|\bнц[\s-]?\d", s):
            out["polymer"] = "nitro"
        elif re.search(r"битум", s):
            out["polymer"] = "bitumen"
        elif re.search(r"\bма[\s-]?\d|\bмаслян|\bолиф", s):
            out["polymer"] = "oil"
        else:
            out["polymer"] = "other"

        return out

    def parse_material(name: str, block: str) -> str:
        s = normalize(name or "")
        if block == "sealing_packing":
            # ФУМ/ПТФЭ — раньше остальных, т.к. «ФУМ» может соседствовать с «асбест»
            if re.search(r"\bфум\b|птфэ|тефлон|фторопласт", s):
                return "ptfe"
            # графит: ТРГ, Графлекс, терморасширен, ЛПМ
            if re.search(r"\bтрг\b|графлекс|\bлпм\b|терморасширен|графит", s):
                return "graphite"
            # безасбестовые — ДО проверки на асбест
            if re.search(r"асбест", s) and not re.search(r"безасбест|\bбез\s+асбест", s):
                return "asbestos"
            if re.search(r"(?<![а-яё])(ап|ас|апк|аги|асс)(?![а-яё])", s):
                return "asbestos"

            # всё остальное — безасбестовые (UrTex, RK-240, МС500)
            return "other"

        # заглушки для других блоков — на будущее
        return "other"
    def parse_size(name: str, block: str, art: str = ""):
        s = normalize(name or "")
        if not s:
            return None


        def _clean_rod(s):
            """Убирает марки, префиксы, маркеры — оставляет только размер."""
            s = s.split("/")[0]  # 1. отрезать марку после "/"

            # 2. бронза: БрО6Ц6С3, Бр05Ц5С5, БраЖ9-4, БрАЖ9-4
            s = re.sub(r"\bбр[а-яё]*\d[\dа-яё\-]*", " ", s)
            # 3. латунь: ЛС59-1, Л63
            s = re.sub(r"\bлс?\d[\d\-]*", " ", s)
            # 4. медь: М1, М2, М3
            s = re.sub(r"\bм[123]\b", " ", s)
            # 5. алюминий: АМг6, АМц, АД31, Д16, В95, 1915, 1561
            s = re.sub(r"\bамг\d*", " ", s)
            s = re.sub(r"\bамц\b", " ", s)
            s = re.sub(r"\bад\d*", " ", s)
            s = re.sub(r"\bд\d+\b", " ", s)
            s = re.sub(r"\bв95\b", " ", s)
            s = re.sub(r"\b1915\b", " ", s)
            s = re.sub(r"\b1561\b", " ", s)
            # 6. титан: ВТ1-0 (после normalize — "вт1 0")
            s = re.sub(r"\bвт1[\s\-]?0\b", " ", s)
            # 7. сталь: 09Г2С, 12Х1МФ, 40Х, 20Х13, 12Х18Н10Т
            s = re.sub(r"\b\d{2}[хx][а-яё\d]*", " ", s)
            s = re.sub(r"\b\d[хx][а-яё\d]*", " ", s)  # 9ХС, 8Х4, 5ХНМ
            # 8. Ст3сп5
            s = re.sub(r"\bст\d+[а-яё0-9]*", " ", s)
            # 9. С255, С345
            s = re.sub(r"\bс\d{3}\b", " ", s)
            # 10. ЧХ3, ЧХ16
            s = re.sub(r"\bчх\d+", " ", s)
            # 11. У8А, У10А, А240С, Д16
            s = re.sub(r"\b[а-яё]\d+[а-яё0-9]*", " ", s)
            # 12. AISI 304, AISI 310S
            s = re.sub(r"\baisi\s*\d+[a-z]*", " ", s)
            # 13. В1, B1, В-1, В2
            s = re.sub(r"\b[вb][\s\-]?\d{1,2}\b", " ", s)
            # 14. В-II, B-I, II, IV
            s = re.sub(r"\b[вb][\s\-]*(?:i{1,3}|iv)\b", " ", s)
            s = re.sub(r"\b(?:i{1,3}|iv)\b", " ", s)
            # 15. НД, h9 (латиница+цифра)
            s = re.sub(r"\bнд\b", " ", s)
            s = re.sub(r"\b[a-z]\d+\b", " ", s)
            # 16. одиночные буквы (У, С, ...)
            s = re.sub(r"\b[а-яё]\b", " ", s)
            return s


        # ---------- ГАЙКА / ШПИЛЬКА: только М-размер, DxL не применяем ----------
        if block in ("fastener_nut", "fastener_stud"):
            # М с шагом (М20х1.5, M24x2)
            m = re.search(r"[мm]\s*(\d{1,3})(?:[хx]\s*\d)", s)
            if m:
                return int(m.group(1))
            # просто М (М14, M12LH, 2М12, АМ16)
            m = re.search(r"[мm]\s*(\d{1,3})(?![0-9])", s)
            if m:
                return int(m.group(1))
            # контргайки / накидные без М
            if block == "fastener_nut" and re.search(r"контр[о]?г|накидн", s):
                m = re.search(r"\b(\d{1,3})\b", s)
                if m:
                    return int(m.group(1))
            return None

        # ---------- БОЛТ / ВИНТ: М-размер, затем DxL ----------
        if block in ("fastener_bolt", "fastener_screw"):
            # М с шагом
            m = re.search(r"[мm]\s*(\d{1,3})(?:[хx]\s*\d)", s)
            if m:
                return int(m.group(1))
            # просто М
            m = re.search(r"[мm]\s*(\d{1,3})(?![0-9])", s)
            if m:
                return int(m.group(1))
            # DxL без М (Болт 20х80, Винт 4,2x16)
            m = re.search(r"(\d+(?:[.,]\d+)?)\s*[xх]\s*(\d+(?:[.,]\d+)?)", s)
            if m:
                return _num(m.group(1))
            return None

        # ---------- ШПЛИНТ / ШТИФТ: DxL, D — float ----------
        if block == "fastener_pin":
            s2 = re.sub(r"\.\d{2,3}\b", " ", s)  # .016, .2 (покрытие)
            s2 = re.sub(r"\bоц\b", " ", s2)  # оцинкованный
            m = re.search(r"(\d+(?:[.,]\d+)?)\s*[xх]\s*(\d+(?:[.,]\d+)?)", s2)
            if m:
                return _num(m.group(1))
            return None

        # ---------- ШАЙБА: только диаметр ----------
        if block == "fastener_washer":
            s2 = re.sub(r"\b\d{2}[хx][а-яё\d]*", " ", s)  # марка 20Х23Н18
            m = re.search(r"[мm]\s*(\d{1,3})(?:[.,]\d+)?(?!\d)", s2)
            if m:
                return _num(m.group(1))
            m = re.search(r"\bс\s*(\d{1,3})(?:[.,]\d+)?(?!\d)", s2)
            if m:
                return _num(m.group(1))
            m = re.search(r"(?<!\d)(\d{1,3}(?:[.,]\d+)?)(?!\d)", s2)
            if m:
                return _num(m.group(1))
            if art:
                m = re.search(r"\((\d{1,3})\)", art)
                if m:
                    return int(m.group(1))
            return None

        # ---------- ФИТИНГИ ----------
        if block == "pipe_fitting":
            m = re.search(r"\b(\d{1,3})\b", s)
            if m:
                return int(m.group(1))
            return None

            # ---------- ТРУБЫ ----------
        if block == "rolled_steel_pipe":
            m = re.search(r"(\d+(?:[.,]\d+)?)\s*[xх]\s*(\d+(?:[.,]\d+)?)", s)
            if m:
                return f"{_num(m.group(1))}x{_num(m.group(2))}"
            return None

        # ---------- ЦВЕТНОЙ ПРОКАТ / ТИТАН: труба → DxS, пруток → D ----------
        if block in ("rolled_aluminum", "rolled_copper", "rolled_titanium"):
            if re.search(r"\bтруб", s):
                m = re.search(r"(\d+(?:[.,]\d+)?)\s*[xх]\s*(\d+(?:[.,]\d+)?)", s)
                if m:
                    return f"{_num(m.group(1))}x{_num(m.group(2))}"
                return None
            # пруток → падает в общую круговую ветку ниже

        # ---------- КРУГ / ПРУТОК / АРМАТУРА / ПОКОВКА / ЦВЕТНОЙ ПРУТОК ----------
        if block in ("rolled_steel_round", "rolled_steel_rebar", "forging",
                     "rolled_titanium", "rolled_aluminum", "rolled_copper"):
            s_clean = _clean_rod(s)
            m = re.search(r"(?<!\d)(\d{1,3}(?:[.,]\d+)?)(?!\d)", s_clean)
            if m:
                return _num(m.group(1))
            return None

        # ---------- ЛИСТ / ПРОФНАСТИЛ / ЛЕНТА / ТИТАН-ЛИСТ / АЛЮМИНИЙ-ЛИСТ ----------
        if block in ("rolled_steel_sheet", "profiled_sheet", "steel_strip",
                     "titanium_sheet", "aluminum_sheet"):
            m = re.search(
                r"(\d+(?:[.,]\d+)?)\s*[xх]\s*(\d+(?:[.,]\d+)?)\s*[xх]\s*(\d+(?:[.,]\d+)?)",
                s,
            )
            if m:
                return (f"{_num(m.group(1))}x{_num(m.group(2))}x{_num(m.group(3))}")

            m = re.search(r"(\d+(?:[.,]\d+)?)\s*[xх]\s*(\d+(?:[.,]\d+)?)", s)
            if m:
                a, b = _num(m.group(1)), _num(m.group(2))
                if (isinstance(a, (int, float)) and isinstance(b, (int, float))
                        and a >= 100 and b >= 100):
                    rest = s[:m.start()] + " " + s[m.end():]
                    t = _find_thickness(rest)
                    if t is not None:
                        return f"{t}x{a}x{b}"
                    return f"{a}x{b}"
                return f"{a}x{b}"

            m = re.search(r"(?:\bs\s*=\s*|толщ\w*\s*)?(\d+(?:[.,]\d+)?)\s*мм", s)
            if m:
                return _num(m.group(1))
            m = re.search(r"\bs\s*=\s*(\d+(?:[.,]\d+)?)", s)
            if m:
                return _num(m.group(1))

            return _find_thickness(s)

        # ---------- НАБИВКИ ----------
        if block == "sealing_packing":
            m = re.search(r"(\d+(?:[.,]\d+)?)\s*[xх]\s*(\d+(?:[.,]\d+)?)", s)
            if m:
                return f"{_num(m.group(1))}x{_num(m.group(2))}"
            m = re.search(r"ду\s*(\d+)", s)
            if m:
                return f"Ду{int(m.group(1))}"
            m = re.search(r"(\d+(?:[.,]\d+)?)\s*мм", s)
            if m:
                return _num(m.group(1))
            return None

        return None

    def parse_material(name: str, block: str) -> str:
        s = normalize(name or "")
        if block == "sealing_packing":
            # 1) ФУМ/ПТФЭ — первым, т.к. «ФУМ» может соседствовать с «асбест»
            if re.search(r"\bфум\b|птфэ|тефлон|фторопласт", s):
                return "ptfe"

            # 2) ГРАФИТ — ДО асбеста: «безасбестовая Графлекс» должна стать graphite
            if re.search(r"\bтрг\b|графлекс|\bлпм\b|терморасширен|графит", s):
                return "graphite"

            # 3) АСБЕСТ — только если это НЕ «безасбест»
            is_asbestos_word = re.search(r"асбест", s) is not None
            is_asbestos_free = re.search(r"безасбест|\bбез\s+асбест", s) is not None
            if is_asbestos_word and not is_asbestos_free:
                return "asbestos"

            # 4) короткие ГОСТ-коды асбестовых набивок: АП, АС, АПК, АГИ, АСС
            if re.search(r"(?<![а-яё])(ап|ас|апк|аги|асс)(?![а-яё])", s):
                return "asbestos"

            # 5) всё остальное — безасбестовые (UrTex, RK-240, МС500)
            return "other"

        return "other"

    def normalize(name: str) -> str:
        if not isinstance(name, str):
            return ""
        s = name.lower().replace("ё", "е")
        s = s.replace(",", ".")
        s = NOISE.sub(" ", s)
        s = re.sub(r"[^\wа-я.]+", " ", s)
        s = re.sub(r"\s+", " ", s).strip()
        return s

    def tnved_bearing_unit(row: dict) -> tuple[str, bool]:
        """Подшипниковые узлы: 8483 20 (со встроенным подшипником) / 8483 30 (корпус без)."""
        ht = row.get("housing_type", "")
        # UCP/UCF/UCFL/UCT — со встроенным подшипником → 8483 20
        if ht in ("UCP", "UCF", "UCFL", "UCT"):
            return ("848320", True)
        # SNH/SNG — разъёмный корпус, БЕЗ подшипника → 8483 30
        if ht in ("SNH", "SNG"):
            return ("848330", True)
        # неизвестно — 8483 20 как более вероятный (узлы обычно с подшипником)
        return ("848320", True)
    def tnved_bearing(row: dict) -> tuple[str, bool]:
        """(6-значный код, нужен_ли_ручной_10-й_знак)."""
        bt = row.get("btype", "")
        if bt in ("ball", "ball_angular"):
            return ("848210", True)  # 8482 10 — шариковые
        if bt == "tapered":
            return ("848220", True)  # 8482 20 — конические роликовые
        if bt == "roller_spherical":
            return ("848230", True)  # 8482 30 — сферические роликовые
        if bt == "needle":
            return ("848240", True)  # 8482 40 — игольчатые
        if bt == "roller_cyl":
            return ("848250", True)  # 8482 50 — прочие цилиндрические роликовые
        if bt in ("ball_thrust", "roller_thrust"):
            return ("848280", True)  # 8482 80 — прочие, включая упорные
        if bt == "combined":
            return ("848280", True)  # комбинированные — тоже 8482 80
        # btype пусто — оставляем для ручной проверки
        return ("", True)
    def tnved_welding(row: dict) -> tuple[str, bool]:
        wtype = row.get("wtype", "")
        if wtype == "electrode":
            return ("831110", True)
        if wtype == "wire_flux":
            return ("831120", True)
        if wtype in ("rod", "wire"):
            return ("831190", True)
        return ("", True)

    def tnved_pipe(row: dict) -> tuple[str, bool]:
        s = (
                (row.get("НаименованиеПолное") or "") + " " + (row.get("Артикул") or "")
        ).lower().replace("ё", "е")
        # наименование отдельно — приоритет у того, что в нём
        s_name = (row.get("НаименованиеПолное") or "").lower().replace("ё", "е")

        welded_profile = re.search(r"(?<!\d)8639(?!\d)|(?<!\d)8645(?!\d)", s)
        welded_round = re.search(
            r"(?<!\d)10704(?!\d)|(?<!\d)10705(?!\d)|(?<!\d)10706(?!\d)"
            r"|(?<!\d)10707(?!\d)|(?<!\d)3262(?!\d)|(?<!\d)20295(?!\d)", s
        )
        # сварная, если 10704/3262 явно в НАИМЕНОВАНИИ (а не только в артикуле)
        welded_in_name = re.search(
            r"(?<!\d)10704(?!\d)|(?<!\d)10705(?!\d)|(?<!\d)3262(?!\d)", s_name
        )
        seamless_hot = re.search(
            r"(?<!\d)8732(?!\d)|(?<!\d)9940(?!\d)|(?<!\d)32528(?!\d)", s
        )
        seamless_cold = re.search(
            r"(?<!\d)8734(?!\d)|(?<!\d)9941(?!\d)|(?<!\d)14162(?!\d)", s
        )
        tu_casing = re.search(r"ту\s*14[- ]?3[- ]?р?[- ]?\d", s)

        is_stainless = bool(re.search(
            r"(?<!\d)(?:\d{2})?х\d+н\d+"
            r"|(?<!\d)(?:\d{2})?х\d+[юх]"
            r"|(?<!\d)08х13|(?<!\d)12х13|(?<!\d)20х13"
            r"|(?<!\d)30х13|(?<!\d)40х13"
            r"|aisi\s*[34]\d{2}"
            r"|(?<!\d)12х18н|(?<!\d)08х18н|(?<!\d)10х17н"
            r"|(?<!\d)03х17н|(?<!\d)06хн28|(?<!\d)20х23н"
            r"|(?<!\d)10х23н|(?<!\d)02х18н",
            s
        ))

        # эвристика по стенке, если оба 9941 И 9940
        if seamless_hot and seamless_cold:
            m = re.search(r"\d+[.,]?\d*\s*[xх]\s*(\d+[.,]?\d*)", s)
            wall = None
            if m:
                try:
                    wall = float(m.group(1).replace(",", "."))
                except ValueError:
                    pass
            if wall is not None and wall > 6:
                seamless_cold = None
            else:
                seamless_hot = None

        # --- приоритеты ---
        # 1) профильная (8639) — всегда сварная
        if welded_profile:
            return ("730640", True)
        # 2) 10704/3262 явно в наименовании — это сварная, даже если в артикуле 9941/9940
        if welded_in_name:
            return _tnved_welded_round(s, is_stainless)
        # 3) бесшовная
        if seamless_hot:
            return ("730451" if is_stainless else "730459", True)
        if seamless_cold:
            return ("730441" if is_stainless else "730449", True)
        # 4) сварная только по артикулу
        if welded_round:
            return _tnved_welded_round(s, is_stainless)
        # 5) ТУ 14-3Р (обсадные)
        if tu_casing:
            return ("730424" if is_stainless else "730429", True)
        return ("", True)

    def _tnved_welded_round(s: str, is_stainless: bool) -> tuple[str, bool]:
        """Сварные круглые: 7306 21 (нерж), 7306 29 (D ≤ 406.4), 7306 30 (D > 406.4)."""
        m = re.search(r"(\d+[.,]?\d*)\s*[xх]", s)
        d_out = None
        if m:
            try:
                d_out = float(m.group(1).replace(",", "."))
            except ValueError:
                pass
        if is_stainless:
            return ("730621", True)
        if d_out and d_out > 406.4:
            return ("730630", True)
        return ("730629", True)
    def tnved_aluminum(row: dict) -> tuple[str, bool]:
        """Алюминиевый прокат: трубы (7608) / прутки (7604) / прочее."""
        s = normalize(row.get("НаименованиеПолное", ""))

        # сплав (АМг, АМц, АД, Д16, В95, 1915, 1561) — не чистый алюминий
        is_alloy = bool(re.search(r"\bамг|\bамц|\bад\b|\bд16|\bв95|\b1915|\b1561", s))

        if re.search(r"\bтруб", s):
            return ("760820" if is_alloy else "760810", True)  # 7608 20 / 7608 10
        if re.search(r"\bпрут|\bкруг\b|\bстержень", s):
            return ("760429" if is_alloy else "760410", True)  # 7604 29 / 7604 10
        return ("", True)
    def tnved_welding(row: dict) -> tuple[str, bool]:
        """(6-значный код, нужен_ли_ручной_10-й_знак)."""
        wtype = row.get("wtype", "")
        if wtype == "electrode":
            return ("831110", True)  # 8311 10 — по покрытию
        if wtype == "wire_flux":
            return ("831120", True)  # 8311 20
        if wtype in ("rod", "wire"):
            return ("831190", True)  # 8311 90 — без покрытия
        return ("", True)  # unknown
    def tnved_sealing_packing(row: dict) -> tuple[str, bool]:
        """(6-значный код, нужен_ли_ручной_10-й_знак)."""
        m = row.get("smaterial", "")
        if m == "asbestos":
            return ("681299", True)
        if m == "graphite":
            return ("681510", True)
        if m == "ptfe":
            return ("392690", True)
        if m == "other":
            return ("848420", True)
        return ("", True)  # unknown — не присваивать

    def tnved_code(row: dict) -> tuple[str, bool]:
        block = row.get("block", "")
        if block == "sealing_packing":
            return tnved_sealing_packing(row)
        if block == "welding":
            return tnved_welding(row)
        if block == "bearing":
            return tnved_bearing(row)
        if block == "bearing_unit":
            return tnved_bearing_unit(row)
        if block == "steel_ball":
            s = normalize(row.get("НаименованиеПолное", ""))
            if "3722" in s or re.search(r"подшипник", s):
                return ("848291", True)  # шары для подшипников
            return ("732611", True)  # прочие стальные шары
        if block == "rolled_steel_pipe":
            return tnved_pipe(row)
        if block == "rolled_aluminum":
            return tnved_aluminum(row)
        return ("", True)


    def classify_ex(name: str, art: str = "") -> Result:
        s = normalize(name or "")
        if not s:
            return Result("unknown", "unknown", "пустое наименование")

        hits = []
        for block, patterns, prio in RULES:
            for p in patterns:
                if re.search(p, s):
                    hits.append((block, prio))
                    break

        if not hits:
            # бренды без родового слова
            for brand, (blk, kind, poly) in BRAND_MAP.items():
                if brand in s:
                    return Result(blk, "ok", f"brand:{brand}", [blk])
            # fallback на артикул
            if art:
                r2 = classify_ex(art, "")
                if r2 is not None and r2.status != "unknown":
                    r2.reason = "определено по артикулу"
                    return r2
            return Result("unknown", "unknown", "нет ключевых слов")

        hits.sort(key=lambda x: -x[1])
        top_prio = hits[0][1]
        top_blocks = [b for b, p in hits if p == top_prio]
        block = top_blocks[0]

        if len(top_blocks) > 1:
            return Result(
                block, "needs_review",
                f"конфликт блоков: {', '.join(sorted(set(top_blocks)))}",
                [b for b, _ in hits],
            )

        hint = REQUIRED_HINTS.get(block)
        if hint and not re.search(hint, s):
            return Result(
                block, "needs_review",
                "нет размера/марки в наименовании",
                [b for b, _ in hits],
            )

        return Result(block, "ok", "", [b for b, _ in hits])
    # ============================================================
    # БЛОК 2. ГЕНЕРАЦИЯ РЕЗУЛЬТАТА
    # ============================================================
    def generate_blocks(rows):
        out = []
        for r in rows:
            res = classify_ex(r.НаименованиеПолное or "", r.Артикул or "")
            if res is None:
                res = Result("unknown", "unknown", "classify_ex вернул None")

            row = {
                "uuid": r.uuid,
                "Артикул": r.Артикул,
                "НаименованиеПолное": r.НаименованиеПолное,
                "block": res.block,
                "status": res.status,
                "reason": res.reason,
                "hits": ", ".join(res.hits) if res.hits else "",
                "size": "",
                "kind": "",
                "medium": "",
                "polymer": "",
                "btype": "",
                "bore": "",
                "housing_type": "",
                "smaterial": "",
                "tnved6": "",
                "tnved_manual": "",

            }

            # --- подшипники и узлы ---
            if res.block == "bearing":
                b = parse_bearing(r.НаименованиеПолное, res.block) or {}
                row["btype"] = b.get("btype", "") or ""
                row["bore"] = b.get("bore", "") if b.get("bore") is not None else ""

            # --- сварочные материалы ---
            elif res.block == "welding":
                w = parse_welding(r.НаименованиеПолное) or {}
                row["wtype"] = w.get("wtype", "") or ""
                row["wmaterial"] = w.get("wmaterial", "") or ""
                d = w.get("diameter")
                row["size"] = d if d is not None else ""

            elif res.block == "bearing_unit":
                h = parse_housing(r.НаименованиеПолное) or ""
                row["housing_type"] = h
                b = parse_bearing(r.НаименованиеПолное, res.block) or {}
                # для узла btype не имеет смысла, bore — внутренний диаметр подшипника — оставляем
                row["bore"] = b.get("bore", "") if b.get("bore") is not None else ""

            elif res.block == "steel_ball":
                b = parse_bearing(r.НаименованиеПолное, res.block) or {}
                row["btype"] = b.get("btype", "") or "ball"
                row["bore"] = b.get("bore", "") if b.get("bore") is not None else ""

            # --- ЛКМ ---
            elif res.block in PAINT_BLOCKS:
                p = parse_paint(r.НаименованиеПолное, res.block) or {}
                row["kind"] = p.get("kind", "") or ""
                row["medium"] = p.get("medium", "") or ""
                row["polymer"] = p.get("polymer", "") or ""
            # --- набивки / уплотнения ---
            elif res.block == "sealing_packing":
                row["smaterial"] = parse_material(r.НаименованиеПолное, res.block) or ""
                sz = parse_size(r.НаименованиеПолное, res.block, r.Артикул or "")
                row["size"] = sz if sz is not None else ""
            # --- числовой размер ---
            elif res.block in SIZE_BLOCKS:
                sz = parse_size(r.НаименованиеПолное, res.block, r.Артикул or "")
                row["size"] = sz if sz is not None else ""
            # --- ТН ВЭД ---
            code6, manual = tnved_code(row)
            row["tnved6"] = code6
            row["tnved_manual"] = "да" if manual else ""
            # else: unknown / cable_gland / служебные — всё пусто

            out.append(row)

        status_order = {"unknown": 0, "needs_review": 1, "ok": 2}
        out.sort(key=lambda x: (status_order.get(x["status"], 9), x["block"]))

        from collections import Counter
        print("[TNVED] Всего строк:", len(out))
        print("[TNVED] По статусам:", dict(Counter(x["status"] for x in out)))
        print("[TNVED] По блокам:", dict(Counter(x["block"] for x in out)))

        return out
    stats = generate_blocks(data_rez)

    # ============================================================
    # БЛОК 3. ОФОРМЛЕНИЕ ТАБЛИЦЫ
    # ============================================================


    def fnc_oform(tbl, *args):
        t = CQT.TableContext(tbl)
        t.tbl.setStyleSheet(CQT.MES_EDIT_CSS)
        t.hide_if_not_dev(CFG, True)
        for name_field in t.nf.keys():
            if t.width(name_field) > 500:
                t.set_width(name_field, 500)

        for row in t.rows():
            pass

    self.autotype_report_table = True
    self.DICT_ALIASES_FIELDS_REPORT = dict()
    return stats, fnc_oform

def statistics_frequency_nomenclature(self, nach:datetime.datetime, konec:datetime.datetime):
    class SimpClsErp(F._SimpMeta):
        НоменклатураКод: str
        НоменклатураНаименование: str
        НоменклатураВидНоменклатурыНаименование: str
        НачалоДействия: str
        ref: str

        DICT_ALIASES = {
            "НоменклатураКод": "НоменклатураКод",
            "НоменклатураНаименование": "НоменклатураНаименование",
            "НоменклатураВидНоменклатурыНаименование": "НоменклатураВидНоменклатурыНаименование",
            "НачалоДействия": "НачалоДействия",
            "ref": "ref",
        }
    class StatNomen():
        def __init__(self):
            self.years = set()
            self.resources = set()

        def reg(self, date:str, ref:str):
            year = F.dateStrToStr(date, "%Y-%m-%dT%H:%M:%S", '%Y',"")
            self.years.add(year)
            self.resources.add(ref)

        @property
        def years_str(self)->str:
            return '; '.join(list(self.years))

        @property
        def count_rs(self)->int:
            return len(self.resources)

    rez_spis = []
    СтруктураПредприятияНаименование = CFG.Config.place.Имя
    postfix = f'И СтруктураПредприятия.Наименование = "{СтруктураПредприятияНаименование}"'
    wet_req_text = f"""ВЫБРАТЬ
    РесурсныеСпецификацииМатериалыИУслуги.Номенклатура.Код КАК НоменклатураКод,
    РесурсныеСпецификацииМатериалыИУслуги.Номенклатура.Наименование КАК НоменклатураНаименование,
    РесурсныеСпецификацииМатериалыИУслуги.Номенклатура.ВидНоменклатуры.Наименование КАК НоменклатураВидНоменклатурыНаименование,
    РесурсныеСпецификацииМатериалыИУслуги.Ссылка.НачалоДействия КАК НачалоДействия,
    ПРЕДСТАВЛЕНИЕ(УНИКАЛЬНЫЙИДЕНТИФИКАТОР(РесурсныеСпецификацииМатериалыИУслуги.Ссылка.Ссылка)) КАК ref
ИЗ
    Справочник.РесурсныеСпецификации.МатериалыИУслуги КАК РесурсныеСпецификацииМатериалыИУслуги
ГДЕ
    РесурсныеСпецификацииМатериалыИУслуги.Ссылка.ПометкаУдаления = ЛОЖЬ 
    И РесурсныеСпецификацииМатериалыИУслуги.Ссылка.НачалоДействия >= {F.datetostr(nach,"ДАТАВРЕМЯ(%Y, %m, %d, %H, %M, %S)")}
    И РесурсныеСпецификацииМатериалыИУслуги.Ссылка.НачалоДействия <= {F.datetostr(konec,"ДАТАВРЕМЯ(%Y, %m, %d, %H, %M, %S)")}
    И РесурсныеСпецификацииМатериалыИУслуги.Ссылка.Ответственный.Подразделение.Ссылка В ИЕРАРХИИ            (ВЫБРАТЬ ПЕРВЫЕ 1
                СтруктураПредприятия.Ссылка КАК Ссылка
            ИЗ
                Справочник.СтруктураПредприятия КАК СтруктураПредприятия
            ГДЕ
                СтруктураПредприятия.ПометкаУдаления = ЛОЖЬ {postfix}) """
    key, data_rez = APIERP.get_wet_request(wet_req_text, lazy_method_huours=1)
    if key != 200:
        CQT.msgbox(f'Ошибка получения данных код ({key}) из ERP')
        return
    data_erp = [SimpClsErp._from_dict(_) for _ in data_rez['data']]
    statistic_nomen:dict[str,StatNomen] = dict()

    set_rs = set()



    for it in data_erp:
        fl_unique = False
        if it.ref not in set_rs:
            set_rs.add(it.ref)
            fl_unique = True
        if it.НоменклатураКод not in statistic_nomen:
            statistic_nomen[it.НоменклатураКод] ={'Код':it.НоменклатураКод,
                                            'Номенклатура':it.НоменклатураНаименование,
                   'Вид номенклатуры':it.НоменклатураВидНоменклатурыНаименование,
                                                  'stat': StatNomen(),'unique':0}
        statistic_nomen[it.НоменклатураКод]['stat'].reg(it.НачалоДействия,it.ref)
        if fl_unique:
            statistic_nomen[it.НоменклатураКод]['unique']+=1
    rezult = []

    for code, it in statistic_nomen.items():

        tmp_row = {'Код':code, 'Номенклатура':it['Номенклатура'],
                   'Вид номенклатуры':it['Вид номенклатуры'],
                   'Количество РС(ТКПа\n+ боевых), где\nвстречается':it['stat'].count_rs,
                    'Год':it['stat'].years_str,'Уникальных РС':it['unique']
        }
        rezult.append(tmp_row)



    def fnc_oform(tbl, *args):
        t = CQT.TableContext(tbl)
        t.tbl.setStyleSheet(CQT.MES_EDIT_CSS)
        t.hide_if_not_dev(CFG, True)
        for name_field in t.nf.keys():
            if t.width(name_field) > 500:
                t.set_width(name_field, 500)

        for row in t.rows():
            pass
    self.autotype_report_table = True
    self.DICT_ALIASES_FIELDS_REPORT = dict()
    return rezult, fnc_oform

def backlog_workshop_summary_with_table(self,selected_podr_code):
    def calc_predict_summ_n_sm(name_table: str)->float:
        data_secondary_months = CSQ.custom_request_c(CFG_prj.db_kplan, f"""
           SELECT * FROM {name_table} where "Подразделение" in ({CSQ.prepare_list_to_tuple(tabels_secondary_months)})

       """, rez_dict=True)
        summ_hours = 0
        for row in data_secondary_months:
            summ_table_hours = sum([val for day, val in row.items() if F.is_date(day, "d_%Y_%m_%d")])
            summ_hours += summ_table_hours
        return round(summ_hours / 8, 2)

    def calc_summ_ramins()->float:
        summ_n_sm = 0
        table_backlog_workshop , nothing_important = backlog_workshop(self, selected_podr_code)
        for row in table_backlog_workshop:
            summ_n_sm += row['trdz_remains']
        return round(summ_n_sm, 2)

    rez_spis = []

    current_month_str = F.start_end_dates_c(format_out="%Y-%m-%d", vid='m')[0]
    name_etap = self.DICT_RC[selected_podr_code]['etaps_name']
    vids_rab = [_['Вид_работ'] for _ in self.DICT_VID_RABOT.values() if _['Группы_для_отчетов'] == name_etap]
    tabels_secondary_months = set( [_['name_tbl'] for _ in self.DICT_VID_RABOT.values() if _['Группы_для_отчетов'] == name_etap])
    data_tabel = CSQ.custom_request_c(CFG_prj.db_kplan,f"""
        SELECT SUM(normo_smen) as summ_normo_smen FROM plan_tabel_workforce where 
        month = "{current_month_str}" and
        vid_rabot in ({CSQ.prepare_list_to_tuple(vids_rab)}) and poki == {CFG_o.place.poki}
        
        ;
    """,rez_dict=True,one=True)
    if not data_tabel:
        raise Exception('Нет данных по табелю')
    summ_normo_smen = data_tabel['summ_normo_smen']
    summ_ramins = calc_summ_ramins()

    def gen_month_str(date:DT)->str:
        return F.month_rus_from_date(date,rodit_padej=False)


    rez_spis.append({
                    'Месяц':f'{gen_month_str(F.now(''))}',
                    'План н-смен X2':f'{summ_normo_smen*2}',
                     'Остаток н-смен':f'{summ_ramins}',
                     'Недозагрузка н-смен':f'{round(summ_normo_smen*2-summ_ramins ,2)}'})

    ADDIT_MONTHS = 2

    for i in range(1,ADDIT_MONTHS+1):
        next_month_str = F.start_end_dates_c(F.add_months(F.now(''),i),format_in = '',vid='m',format_out="m_cld_%Y_%m_%d")[0]
        predict_summ_n_sm = calc_predict_summ_n_sm(next_month_str)
        rez_spis.append({
            'Месяц': f'{gen_month_str(F.strtodate(next_month_str,"m_cld_%Y_%m_%d"))}',
            'План н-смен X2': f'{predict_summ_n_sm*2}',
                         'Остаток н-смен': f'',
                         'Недозагрузка н-смен': f'',})



    def fnc_oform(tbl, *args):
        t = CQT.TableContext(tbl)
        t.tbl.setStyleSheet(CQT.MES_EDIT_CSS)
        t.hide_if_not_dev(CFG,True)
        for name_field in t.nf.keys():
            if t.width(name_field) > 500:
                t.set_width(name_field,500)

        for row in t.rows():
            pass

    self.filter_check_box_dict_widget = {'etap':None}

    #self.DICT_ALIASES_FIELDS_REPORT = DICT_ALIASES
    return rez_spis, fnc_oform



def backlog_workshop(self,selected_podr_code):
    rez_spis = []

    data_rc = self.DICT_RC[selected_podr_code]
    еtap = data_rc['etaps_name']
    ref_rc = data_rc['Подразделение_Key']
    select_o = CMS.Employee_spread_select()
    select_o.ФизическиеЛица = {'Наименование':'ФИО'}
    select_o.Подразделения = {'Наименование':'Подразделения','Подразделение_Key':'Подразделение_Key'}
    users = CMS.Emploee_spread_db().get_list_active_users(select_o)
    set_filtered_fio = set([_['ФИО'] for _ in users if _['Подразделение_Key'] == ref_rc])

    list_naryads =CSQ.custom_request_c(CFG_prj.db_naryad,f"""
    SELECT naryad."Пномер"  as "naryad_id", mk."Пномер" as "mk_id" from naryad
     INNER JOIN mk ON  mk."Пномер" = naryad."Номер_мк"
          INNER JOIN plan 
             ON plan."Пномер" = mk."НомКплан" 
      WHERE mk."Статус" = "Открыта" and plan.poki = {self.place.poki}
     
""",rez_dict=True, attach_dbs=(CFG_prj.db_kplan))

    set_mk = set([_["mk_id"] for _ in list_naryads])
    set_naryads = set([_["naryad_id"] for _ in list_naryads])


    naryads_o = CMS.Naryad_list(set_naryads)
    if naryads_o.error:
        return
    filtered_naryads = {k:v for k,v in naryads_o.dict_naryads.items() if (v.ФИО and v.ФИО in set_filtered_fio) or (v.ФИО2 and v.ФИО2 in set_filtered_fio)}

    naryads_mastered_dict = {mk:[] for mk in set_mk}
    for naryad in filtered_naryads.values():
        naryads_mastered_dict[naryad.Номер_мк].append(naryad)


    plan_data_rows = CSQ.custom_request_c(CFG_prj.db_kplan, f"""SELECT 
    plan."Пномер" as kpl, 
    plan."Дата_внесения_в_план_месяца" as date_in_plan, 
    status_poz."Имя" as plan_state,
    napravl_deyat.Имя as 'napravl_deyat',
     знпр."№ERP" as 'n_erp',
     знпр."№проекта" as 'n_proj'
    from mk 
    INNER JOIN plan 
             ON plan."Пномер" = mk."НомКплан" 
    INNER JOIN status_poz 
             ON status_poz."Пномер" = plan."Статус" 
    inner join  пл_оуп on пл_оуп."НомПл" = plan."Пномер"
     inner join  знпр on знпр.s_num = пл_оуп."Пномер_ЗП"         
    inner join  napravl_deyat on napravl_deyat."Пномер" = plan."Направление_деятельности"         
             WHERE mk."Пномер" in ({CSQ.prepare_list_to_tuple(set_mk)})""",rez_dict=True,attach_dbs=CFG_prj.db_naryad)

    plan_data_dict = F.deploy_dict_c(plan_data_rows,'kpl',True)

    list_res_o = CMS.ResSpecs(set_mk)

    for res_o in list_res_o.dict_res.values():
        res_o:CMS.ResSpec
        weight = res_o.mk.Вес
        dict_vid_r = res_o.get_vids_rab(by_one_izd=False)
        summ_trdz = sum([v for v in dict_vid_r.values()])
        koef = 0
        if summ_trdz:
            koef = weight/summ_trdz

        def add_row(
                mk: CMS.Marshrut_cards,
                vid_rab: str,
                trdz_base: float,
                trdz_mastered: float,
                trdz_finished: float,

        ):

            row = {
                'kpl': plan_data_dict.get(mk.НомКплан,{"kpl":''})["kpl"],
                'date_in_plan': plan_data_dict.get(mk.НомКплан,{"date_in_plan":''})["date_in_plan"],
                'plan_state': plan_data_dict.get(mk.НомКплан,{"plan_state":''})["plan_state"],
                'n_erp': plan_data_dict.get(mk.НомКплан,{"n_erp":''})["n_erp"],
                'n_proj': plan_data_dict.get(mk.НомКплан,{"n_proj":''})["n_proj"],
                'mk': mk.Пномер,
                'Номенклатура': mk.Номенклатура,
                'Направление': plan_data_dict.get(mk.НомКплан,{"napravl_deyat":''})["napravl_deyat"],
                'count': mk.Количество,
                'Дата': f'20{mk.Дата}',
                   'vid_rab': vid_rab,

                   'trdz_base': round(trdz_base,1),
                   'trdz_mastered': round(trdz_mastered,1),
                   'trdz_finished': round(trdz_finished,1),
                   'trdz_remains': round((trdz_base-trdz_finished)/480,1),
                   'mass_base': round(trdz_base * koef),
                   'mass_mastered': round(trdz_mastered * koef),
                   'mass_finished': round(trdz_finished * koef),
                   'mass_remains': round((trdz_base-trdz_finished) * koef),
            "wtype": "",
            "wmaterial": "",
                   }

            rez_spis.append(row)

        dict_trdz_base = {k:{'base':v,'mastered':0,'finished':0} for k,v in dict_vid_r.items()}

        naryads_mastered = naryads_mastered_dict[res_o.mk.Пномер]

        for naryad in naryads_mastered:
            naryad:CMS.Naryads
            fl_finished =  naryad.is_closed()
            for params_o in naryad.params_o:
                vid_rab = params_o.Виды_работ
                trdz = params_o.Опер_время
                if vid_rab not in dict_trdz_base:
                    dict_trdz_base[vid_rab] = {'base':0,'mastered':0,'finished':0}

                dict_trdz_base[vid_rab]['mastered'] += trdz
                if fl_finished:
                    dict_trdz_base[vid_rab]['finished'] += trdz
        DICT_ALIASES = {
            'kpl': 'КПЛ',
            'date_in_plan': 'Дата появления в плане',
            'plan_state': 'Статус в плане',
            'n_erp': 'ЗП',
            'n_proj': 'Проект',
        "mk": "№ МК",
        "Номенклатура": "Номенклатура",
        "Направление": "Направление",
        "Дата": "Дата",
        "count": "Кол-во",
        "vid_rab": "Вид работ",

        "trdz_base": "Заложено,\nмин.",
        "trdz_mastered": "Освоено,\nмин.",
        "trdz_finished": "Завершено,\nмин.",
        "trdz_remains": "Остаток,\nн-смен.",
        "mass_base": "Заложено,\nкг.",
        "mass_mastered": "Освоено,\nкг.",
        "mass_finished": "Завершено,\nкг.",
        "mass_remains": "Остаток,\nкг.",
        }
        for vid_rab, info_time in dict_trdz_base.items():
            if self.DICT_VID_RABOT.get(vid_rab,{'этап':''})['этап'] == еtap:
                add_row(res_o.mk,vid_rab,info_time['base'],info_time['mastered'],info_time['finished'])

    def fnc_oform(tbl, *args):
        t = CQT.TableContext(tbl)
        t.tbl.setStyleSheet(CQT.MES_EDIT_CSS)
        t.hide_if_not_dev(CFG,True)
        for name_field in t.nf.keys():
            if t.width(name_field) > 500:
                t.set_width(name_field,500)

        for row in t.rows():
            pass

    self.filter_check_box_dict_widget = {'vid_rab':None}

    self.DICT_ALIASES_FIELDS_REPORT = DICT_ALIASES
    return rez_spis, fnc_oform



def product_acceptance(self, data_nach, data_kon):
    class SimpClsRows_acceptance(F._SimpMeta):
        Пномер: int
        Номер_наряда: int
        Номер_журнала: int
        Дата: str
        Примечание: str
        Операции: str
        Контр_покрытие_дата: str
        Контр_покрытие_ФИО: str
        Контр_покрытие_журнал: None
        финиш_в_операции: str


    rez_spis = []

    def get_plan_otk_alias_by_poki(poki):
        return CSQ.custom_request_c(
            CFG.Config.project.db_kplan,
            f'SELECT "Имя" FROM podrazdel WHERE is_control = 1 AND poki = {poki} LIMIT 1',
            hat_c=False,
            one=True,
            one_column=True
        )

    name_tbl_otk = get_plan_otk_alias_by_poki(CFG_o.place.poki)
    list_kontrol_opers = {k for k,v in self.DICT_OPER_FULL.items() if v['kontrol_opers']}
    postfix_where = ' OR '.join([f'naryad."Операции" LIKE  "%{_}%"' for _ in list_kontrol_opers])

    text_request = f""" 
        SELECT plan."Пномер", jurnal."Номер_наряда" , jurnal."Пномер" as "Номер_журнала", jurnal."Дата", jurnal."Примечание", naryad."Операции", 
          "{name_tbl_otk}"."Контр_покрытие_дата", 
            "{name_tbl_otk}"."Контр_покрытие_ФИО", 
            "{name_tbl_otk}"."Контр_покрытие_журнал", 
            '' as "финиш_в_операции"
          FROM jurnal 
        INNER JOIN naryad ON naryad."Пномер" = jurnal."Номер_наряда" 
        INNER JOIN mk ON mk."Пномер" = naryad."Номер_мк"
        inner JOIN plan ON plan."Пномер" = mk."НомКплан" 
        inner JOIN "{name_tbl_otk}" ON "{name_tbl_otk}"."НомПл" = plan."Пномер"

        WHERE jurnal.Статус = "Завершен" AND ({postfix_where}) AND
         jurnal.Дата BETWEEN '{F.dateStrToStr(data_nach,format_out='%Y-%m-%d')}' and '{F.dateStrToStr(data_kon,format_out='%Y-%m-%d')}'
"""
    data_acceptance = CSQ.custom_request_c(self.bd_naryad, text_request,rez_dict=True,attach_dbs=(self.db_kplan))
    data_acceptance_o = [SimpClsRows_acceptance._from_dict(_) for _ in data_acceptance]

    for row in data_acceptance_o:
        if 'иниш' in row.Операции:
            row.финиш_в_операции = 'Да'
        if 'инальное' in row.Примечание:
            row.финиш_в_операции = 'Прим.'

    rez_spis = [ _.to_dict() for _ in data_acceptance_o ]
    #TODO удалить записи из КПЛ.ОТКК и проставить только те где есть финиш.
    DICT_ALIASES = {
        "Пномер": "Пномер",
        "Номер_наряда": "Номер наряда",
        "Номер_журнала": "Номер журнала",
        "Дата": "Дата",
        "Примечание": "Примечание",
        "Операции": "_Операции",
        "Контр_покрытие_дата": "Контр_покрытие_дата",
        "Контр_покрытие_ФИО": "Контр_покрытие_ФИО",
        "Контр_покрытие_журнал": "Контр_покрытие_журнал",
        "финиш_в_операции": "_финиш_в_операции"
    }
    def fnc_oform(tbl, *args):
        t = CQT.TableContext(tbl)
        t.tbl.setStyleSheet(CQT.MES_EDIT_CSS)
        t.hide_if_not_dev(CFG,True)
        for name_field in t.nf.keys():
            if t.width(name_field) > 500:
                t.set_width(name_field,500)

        for row in t.rows():
            pass


    self.DICT_ALIASES_FIELDS_REPORT = DICT_ALIASES
    return rez_spis, fnc_oform


def bonds_zp_kpl(self:mywindow, data_nach, data_kon):
    bonds_zp_kpl = CMS.BondsZpKpl(F.strtodate(data_nach))
    rez_spis = bonds_zp_kpl.load()

    DICT_ALIASES = {
        "ЗаказКлиента": "Заказ клиента",
        "ЗаказКлиентаДата": "ЗК Дата",
        "ЗаказКлиентаАвтор": "ЗК Автор",
        "ЗаказКлиентаСтатус": "ЗК Статус",
        "ЗаказКлиента_ref": "_ЗаказКлиента_ref",
        "ЗаказНаПроизводство": "Заказ на производство",
        "ЗаказНаПроизводствоДата": "ЗП Дата",
        "ЗаказНаПроизводствоСтатус": "ЗП Статус",
        "ЗаказНаПроизводство_ref": "_ЗаказНаПроизводство_ref",
        "Номенклатура": "Номенклатура",
        "Номенклатура_ref": "_Номенклатура_ref",
        "КПЛ": "№ КПЛ",
        "passed": "Проверено",
        "ЗаказКлиентаДопКоммент": "Примечаниие",
    }

    def fnc_dbl_click(t:CQT.TableContext,i:int,name_clmn:str,*args):
        row = t.get_row(i)
        ref = None
        doc_name = None
        if name_clmn == 'ЗаказКлиента':
            ref = row.value('ЗаказКлиента_ref')
            doc_name = 'Документ.ЗаказКлиента'
        if name_clmn == 'ЗаказНаПроизводство':
            ref = row.value('ЗаказНаПроизводство_ref')
            doc_name = 'Документ.ЗаказНаПроизводство2_2'
        if name_clmn == 'Номенклатура':
             ref = row.value('Номенклатура_ref')
             doc_name = 'Справочник.Номенклатура'
        if not ref:
            CQT.msgbox('Не найден документ')
            return
        APIERP.open_in_1c(ref,doc_name)
        
        pass

    def fnc_oform_after_filter(tbl, *args):
        pass


    self.fnc_oform_after_filter = fnc_oform_after_filter

    def fnc_oform(tbl, *args):
        t = CQT.TableContext(tbl)
        def fnc_to_passed(val:bool,row:CQT.TableRow,name_field:str,addit_data,*args):#val,self,name_field,addit_data
            row.set_value('passed',str(int(val)))
            bonds_zp_kpl.set_zk_passed(row.value('ЗаказКлиента_ref'),val)

        def fnc_edit_check(t:CQT.TableContext,row_o:CQT.TableRow,name_field:str,new_val:str,old_val:str,addit_data,*args)->bool:
            bonds_zp_kpl.set_zk_comment(row_o.value('ЗаказКлиента_ref'),new_val)
            return True

        t.connect_cell_edit(fnc_edit_check)
        t.set_fields_movable(tbl_f=self.ui.tbl_report_c_filtr)
        t.tbl.setStyleSheet(CQT.MES_EDIT_CSS)
        t.hide_if_not_dev(CFG,True)
        t.set_editable('ЗаказКлиентаДопКоммент')
        t.add_column_events('ЗаказКлиента',on_double_click=fnc_dbl_click)
        t.set_color_font(*CMS.Colors.link_blue.rgb,col_name= 'ЗаказКлиента')
        t.set_font_format('ЗаказКлиента',underline=True)
        t.add_column_events('ЗаказНаПроизводство',on_double_click=fnc_dbl_click)
        t.set_color_font(*CMS.Colors.link_blue.rgb, col_name= 'ЗаказНаПроизводство')
        t.set_font_format('ЗаказНаПроизводство', underline=True)
        t.add_column_events('Номенклатура',on_double_click=fnc_dbl_click)
        t.set_color_font(*CMS.Colors.link_blue.rgb,col_name=  'Номенклатура')
        t.set_font_format('Номенклатура', underline=True)



        for name_field in t.nf.keys():
            if t.width(name_field) > 500:
                t.set_width(name_field,500)
            if 'ЗаказКлиента' in name_field or name_field in ('АвторНаименование','Состояние'):
                t.set_color_background( *CMS.Colors.accent_orange_l90.rgb,col_name= name_field)
            if 'ЗаказНаПроизводство' in name_field:
                t.set_color_background(*CMS.Colors.accent_blue_l95.rgb,col_name= name_field)

        t.set_color_background(*CMS.Colors.editable.rgb, col_name='ЗаказКлиентаДопКоммент')

        for row in t.rows():
            if not row.value('КПЛ') and not int(row.value('passed')):
                row.set_color_background(*CMS.Color_tbl(10).rgb)
            row.add_check_box('passed',F.boolm(row.value('passed')),fnc_to_passed,addit_data=row)



    self.DICT_ALIASES_FIELDS_REPORT = DICT_ALIASES
    return rez_spis, fnc_oform


class SimpClsEmpty_code(F._SimpMeta):
    НомПл: int
    code_predv: str



def analytics_otk(self, data_nach, data_kon):
    class SimpClsNaryad_jurnal(F._SimpMeta):
        jurnal_Пномер: int
        jurnal_Дата: str
        jurnal_ФИО: str
        jurnal_Подытог: float
        jurnal_Подытог_нормы: float
        jurnal_Статус: str
        jurnal_Примечание: str
        naryad_Пномер: int
        naryad_Дата: str
        naryad_Автор: str
        naryad_Номер_мк: int
        naryad_Внеплан: int
        naryad_Задание: str
        naryad_Распред_ФИО: str
        naryad_Распред_дата: str
        naryad_ФИО: str
        naryad_Фвремя: float
        naryad_ФИО2: str
        naryad_Фвремя2: str
        naryad_Твремя: float
        naryad_Норма_времени: float
        naryad_Примечание: str
        naryad_Номер_замечания_журнал: str
        naryad_РЦ_наряд: str
        naryad_ФИО_для_ОТК: str
        naryad_ФИО_для_ОТК_от_мастера: str
        naryad_Заводской_комплект: str
        naryad_Кол_повт_приемок: int
        brak_msg: None
        list_brak_group_1: None
        list_brak_group_2: None
        list_brak_group_3: None
        list_brak_neisprav: None
        list_brak_count_dse: None

    rez_spis = []
    list_kontrol_opers = {k for k,v in self.DICT_OPER_FULL.items() if v['kontrol_opers']}
    postfix_where = ' OR '.join([f'naryad."Операции" LIKE  "%{_}%"' for _ in list_kontrol_opers])

    text = f""" 
    SELECT
    jurnal.Пномер as jurnal_Пномер,
    jurnal.Дата as jurnal_Дата,
    jurnal.ФИО as jurnal_ФИО,
    jurnal.Подытог as jurnal_Подытог,
    jurnal.Подытог_нормы as jurnal_Подытог_нормы,
    jurnal.Статус as jurnal_Статус,
    jurnal.Примечание as jurnal_Примечание,
    naryad.Пномер as naryad_Пномер,
    naryad.Дата as naryad_Дата,
    naryad.Автор as naryad_Автор,
    naryad.Номер_мк as naryad_Номер_мк,
    naryad.Внеплан as naryad_Внеплан,
    naryad.Задание as naryad_Задание,
    naryad.Распред_ФИО as naryad_Распред_ФИО,
    naryad.Распред_дата as naryad_Распред_дата,
    naryad.ФИО as naryad_ФИО,
    naryad.Фвремя as naryad_Фвремя,
    naryad.ФИО2 as naryad_ФИО2,
    naryad.Фвремя2 as naryad_Фвремя2,
    naryad.Твремя as naryad_Твремя,
    naryad.Норма_времени as naryad_Норма_времени,
    naryad.Примечание as naryad_Примечание,

    naryad.Номер_замечания_журнал as naryad_Номер_замечания_журнал,
    naryad.РЦ_наряд as naryad_РЦ_наряд,
    naryad.ФИО_для_ОТК as naryad_ФИО_для_ОТК,
    naryad.ФИО_для_ОТК_от_мастера as naryad_ФИО_для_ОТК_от_мастера,
    naryad.Заводской_комплект as naryad_Заводской_комплект,
    naryad.Кол_повт_приемок as naryad_Кол_повт_приемок,
    brak.msg as brak_msg,
    list_brak.group_1 as list_brak_group_1,
    list_brak.group_2 as list_brak_group_2,
    list_brak.group_3 as list_brak_group_3,
    list_brak.neisprav as list_brak_neisprav,
    list_brak.count_dse as list_brak_count_dse
    
    
    FROM jurnal
    INNER join naryad ON naryad.Пномер = jurnal.Номер_наряда   
    LEFT JOIN brak ON brak.nom_nar = naryad.Пномер
    LEFT JOIN list_brak ON list_brak.num_list_brak = brak.s_num
    
     WHERE  jurnal.Дата BETWEEN '{F.dateStrToStr(data_nach,format_out='%Y-%m-%d')}' 
    and '{F.dateStrToStr(data_kon,format_out='%Y-%m-%d')}' and ({postfix_where} )
    
"""

    rez_spis = CSQ.custom_request_c(CFG_prj.db_naryad,f"""{text}""",rez_dict=True,lazy_method_hours=1)
    F.gen_class(rez_spis,'naryad_jurnal')
    for i, it in enumerate(rez_spis):
        ob = SimpClsNaryad_jurnal._from_dict(it)
        ob.naryad_Задание = ob.naryad_Задание.replace('LF','\n')
        rez_spis[i] = ob.to_dict()
        


    DICT_ALIASES = {

    'jurnal_Пномер':'№ действия',
    'jurnal_Дата':'Дата\nдействия',
    'jurnal_ФИО':'ФИО',
    'jurnal_Подытог':'Подытог\nдействия',
    'jurnal_Подытог_нормы':'Подытог действия\nот нормы',
    'jurnal_Статус':'Статус',
    'jurnal_Примечание':'Примечание',
    'naryad_Пномер':'№ наряда',
    'naryad_Дата':'Дата\nнаряда',
    'naryad_Автор':'Автор\nнаряда',
    'naryad_Номер_мк':'№ МК',
    'naryad_Внеплан':'Внеплан',
    'naryad_Задание':'Задание',
    'naryad_Распред_ФИО':'Распределил\nФИО',
    'naryad_Распред_дата':'Распределил\nдата',
    'naryad_ФИО':'Исполнитель\nФИО',
    'naryad_Фвремя':'Факт. время\nисполнения',
    'naryad_ФИО2':'Исполнитель 2\nФИО',
    'naryad_Фвремя2':'Факт. время\nисполнения 2',
    'naryad_Твремя':'Т\nвремя',
    'naryad_Норма_времени':'Норма\nвремени',
    'naryad_Примечание':'Примечание наряда',

    'naryad_Номер_замечания_журнал':'№ замечания\nжурнал',
    'naryad_РЦ_наряд':'РЦ наряд',
    'naryad_ФИО_для_ОТК':'Проверяемый\nнаряд',
    'naryad_ФИО_для_ОТК_от_мастера':'Проверяемый\nФИО',
    'naryad_Заводской_комплект':'Заводской\nкомплект',
    'naryad_Кол_повт_приемок':'Кол.повт.\nприемок',
    'brak_msg':'Описание\nбрака',
    'list_brak_group_1':'Категория\nбрака 1',
    'list_brak_group_2':'Категория\nбрака 2',
    'list_brak_group_3':'Категория\nбрака 3',
    'list_brak_neisprav':'Неисправность\nбрака',
    'list_brak_count_dse':'Кол-во\nДСЕ',
    }
    def fnc_oform(tbl, *args):
        t = CQT.TableContext(tbl)
        t.tbl.setStyleSheet(CQT.MES_EDIT_CSS)
        t.hide_if_not_dev(CFG)
        for name_field in t.nf.keys():
            if t.width(name_field) > 500:
                t.set_width(name_field,500)
    self.DICT_ALIASES_FIELDS_REPORT = DICT_ALIASES
    return rez_spis, fnc_oform


def analytics_for_all_PGVU_valves(self, data_nach, data_kon):
    # data_tkp = CSQ.custom_request_c(CFG_prj.db_kplan,"""
    # select
    #
    #  пл_топ."НомПл" as 'НомПл',
    #  пл_топ."Предв_спецификация_ЕРП" as 'code_predv'
    #     FROM пл_топ WHERE
    #     пл_топ."Предв_спецификация_ЕРП" != "" and пл_топ."Предв_спецификация_ЕРП" not like "00-%"
    #     and пл_топ."Предв_спецификация_ЕРП" like "0%"
    #
    # """,rez_dict=True)
    # data_tkp = [SimpClsEmpty_code._from_dict(_) for _ in data_tkp]
    # for it in data_tkp: #F.gen_class(data_tkp,'empty_code')
    #
    #     code_erp = f'00-{it.code_predv.strip()}'
    #     rez =CSQ.custom_request_c(CFG_prj.db_kplan,f"""
    #     update пл_топ set "Предв_спецификация_ЕРП" = "{code_erp}" where "НомПл" = {it.НомПл};""")
    #     if not rez:
    #         raise
    # else:
    #     pass
    #
    # return
    rez_spis = []

    req = f"""
        select 
     plan.Пномер as 'kpl',
     napravl_deyat.Имя as 'napravl_deyat',
     виды_по_направлению.Имя as 't_type',
     пл_топ."Размерный_ряд" as 'diametr',
     пл_топ."Предв_спецификация_ЕРП" as 'code_predv',
     "" as 'date_res',
     знпр."№ERP" as 'n_erp',
     знпр."№проекта" as 'n_proj',
     plan."Позиция" as 'position',
     "plan"."МК" as '_mk',
     mk."Вес" as 'weight',
     mk."Номенклатура" as 'nomen',
     пл_ко."Ссылка_КД" as 'link_docs'
     from plan 
     inner join  пл_оуп on пл_оуп."НомПл" = plan."Пномер"
     inner join  пл_ко on пл_ко."НомПл" = plan."Пномер"
     inner JOIN mk ON "mk"."Пномер" = "plan"."МК"
     inner join  пл_топ on пл_топ."НомПл" = plan."Пномер"
     inner join  знпр on знпр.s_num = пл_оуп."Пномер_ЗП"
     inner join  napravl_deyat on napravl_deyat."Пномер" = plan."Направление_деятельности"
     inner join  виды_по_направлению on виды_по_направлению."Пномер" =  пл_топ."Вид"
     inner join  res on res."Номер_мк" =  "plan"."МК" 

    WHERE  plan.poki = {self.place.poki}  and
     plan.Дата_внесения between "{F.dateStrToStr(data_nach,format_out='%Y-%m-%d')}" AND
      "{F.dateStrToStr(data_kon,format_out='%Y-%m-%d')}" and пл_топ.Вид 
     in (
        25,
        26,
        27,
        28,
        91,
        92,
        93,
        94,
        95
     )
    ;
    """
    rez_req = CSQ.custom_request_c(CFG_prj.db_kplan, req, rez_dict=True, attach_dbs=(CFG_prj.db_naryad,CFG_prj.db_resxml))

    DICT_ALIASES = {
        'kpl': 'КПЛ',
        'napravl_deyat': 'Направление',
        't_type': 'ТВид',
        'diametr': 'Ду',
        'nomen': 'Номенклатура',
        'n_erp': 'ПУ',
        'n_proj': '№ проекта',
        'position': 'номер позиции',
        'weight': 'вес клапана',
        'code_predv': 'Код предв.спец.',
        'date_res': 'Начало действия',
        'link_docs': 'ссылка на кд',
        'delta': 'откл. Сб+св+зч ткп, %'

    }
    MESURING_POINTS_STR = f' (мин./кг.)'
    MARK_TKP_STR = f'_ткп'
    etaps = CSQ.custom_request_c(CFG_prj.db_users,
                                 f"""SELECT etaps.name as etaps_name, rab_c."Код" , rab_c."Имя" FROM rab_c 
                    INNER JOIN etaps ON 
                    etaps.s_num = rab_c.etaps_num 
                    WHERE rab_c.poki = {CFG_o.place.poki}""",
                                 attach_dbs=CFG_prj.db_naryad, rez_dict=True)
    dict_etaps = F.deploy_dict_c(etaps, 'Код')
    
    res_specs_o = CMS.ResSpecs(
        [_['_mk'] for _ in rez_req]
    )
    DICT_ALIASES_FULL = copy.deepcopy(DICT_ALIASES)
    
    set_sb_sv_types = set([_['вид_работ'] for _ in res_specs_o.DICT_PROF_BY_COD.values() if _['этап'] in ('Сборка+сварка','Зачистка')])
    set_sb_sv_tkp_types = set([f"{_['вид_работ']}{MARK_TKP_STR}" for _ in res_specs_o.DICT_PROF_BY_COD.values() if _['этап'] in ('Сборка+сварка','Зачистка')])
    SB_SV_NAME_FIELD = f'Сб+св+зч*{MESURING_POINTS_STR}'
    SB_SV_NAME_TKP_FIELD = f'Сб+св+зч*{MARK_TKP_STR}{MESURING_POINTS_STR}'
    
    set_type_of_works = sorted(list(set([_['вид_работ'] for _ in res_specs_o.DICT_PROF_BY_COD.values() if _['poki'] == 0 and _['Вкл'] == 1])))
    DICT_ALIASES_FULL.update({_ : _ for _ in set_type_of_works})
    
    DIAMETER_MARKS = {' ду',' dn','-dn',' (уг)', ' пгву' }
    DIMENSIONS_MARKS = {'x','х'}

    def search_dimensions_into_name_dse(res:CMS.ResSpec)->str|None:
        def sanitize(row:str)->str:
            if not row:
                return ''

            row = row.replace('-',' ')
            row = row.strip()
            return row

        def fishing_diam(row:str)->str:
            list_separs = ['-','(',' ']
            for sep in list_separs:
                if sep in row:
                    row_parts = row.split(sep)
                    row = row_parts[0]
            return row

        def is_dimensions_like(row_str:str)->bool:
            row = sanitize(row_str.lower())
            list_parts = row.split(' ')
            for part in list_parts:
                for mark in DIMENSIONS_MARKS:
                    if mark not in part:
                        continue
                    list_splited = part.split(mark)
                    if len(list_splited) != 2:
                        continue
                    lenght_str, width_str = list_splited
                    if F.is_numeric_positive_integer(lenght_str) and F.is_numeric_positive_integer(width_str):
                        lenght, width = int(lenght_str), int(width_str)
                        if lenght > width:
                            return f'{lenght}x{width}'
                        else:
                            return f'{width}x{lenght}'
            return False

        dimensions_of_product = None
        for dse in res.data:
            dimensions = is_dimensions_like(dse.full_name)
            if dimensions:
                dimensions_of_product = dimensions
                break
            dimensions = is_dimensions_like(dse.Наименование)
            if dimensions:
                dimensions_of_product = dimensions
                break
        return dimensions_of_product

    def search_diam_into_name_dse(res:CMS.ResSpec)->str|None:
        def sanitize(row:str)->str:
            if not row:
                return ''
            row = row.strip()
            if row[0] == '-':
                row = row[1:]
            return row

        def fishing_diam(row:str)->str:
            list_separs = ['-','(',' ']
            for sep in list_separs:
                if sep in row:
                    row_parts = row.split(sep)
                    row = row_parts[0]
            return row

        def is_diam_like(row_str:str)->bool:
            row = row_str.lower()
            for mark in DIAMETER_MARKS:
                if mark in row:
                    list_splited = row.split(mark)
                    right_part = sanitize(list_splited[1])
                    str_diam = fishing_diam(right_part)
                    if F.is_numeric(str_diam):
                        return str_diam

            return False

        diameter_of_product = None
        for dse in res.data:
            diam = is_diam_like(dse.full_name)
            if diam:
                diameter_of_product = diam
                break
            diam = is_diam_like(dse.Наименование)
            if diam:
                diameter_of_product = diam
                break
        return diameter_of_product

    def fill_diameter_of_product_into_plan(kpl:int, diameter_of_product:str):
        rez = CSQ.custom_request_c(CFG_prj.db_kplan,f"""
        UPDATE "пл_топ" SET "Размерный_ряд" = '{diameter_of_product}' WHERE пл_топ."НомПл" == {kpl};""")
        if not rez:
            CQT.msgbox(f"Не удалось обновить диаметр в план {kpl} ")
            return False
        return True

    @CQT.onerror
    def calc_res_data_1c(code_predv_res:list[str], err_view=False):
        str_in = ', '.join([f'"{x}"' for x in code_predv_res if x])
        wet_req_text = f"""ВЫБРАТЬ
                                    РесурсныеСпецификацииТрудозатраты.Количество КАК Количество,
                                    РесурсныеСпецификацииТрудозатраты.Этап.Наименование КАК ЭтапНаименование,
                                    РесурсныеСпецификацииТрудозатраты.ВидРабот.Наименование КАК ВидРабот,
                                    РесурсныеСпецификацииТрудозатраты.Ссылка.ОсновноеИзделиеНоменклатура.Наименование КАК ОсновноеИзделиеНоменклатураНаименование,
                                    РесурсныеСпецификацииТрудозатраты.Ссылка.Код КАК Код,
                                    РесурсныеСпецификацииТрудозатраты.Ссылка.НачалоДействия КАК Дата
                                ИЗ
                                    Справочник.РесурсныеСпецификации.Трудозатраты КАК РесурсныеСпецификацииТрудозатраты
                                ГДЕ
                                    РесурсныеСпецификацииТрудозатраты.Ссылка.Код В ({str_in});"""
        key, data_rez = APIERP.get_wet_request(wet_req_text,lazy_method_huours=1)
        if key != 200:
            if err_view:
                CQT.msgbox(f'Ошибка получения данных код ({key}) из ERP')
            return
        rezult = []
        for it in data_rez['data']:
            it['Код'] = it['Код'].strip()
            rezult.append(it)
        
        return rezult



    list_codes = [_['code_predv'] if '-' in _['code_predv'] else "00-" + _['code_predv'] for _ in rez_req if _['code_predv']]
    gr_code_data_trdz_1c = dict()
    if list_codes:
        data_trdz_1c = calc_res_data_1c(list_codes)
        gr_code_data_trdz_1c = F.grouping_list_dicts(data_trdz_1c, 'Код')
    set_vid_rac_1c = set()
    [[set_vid_rac_1c.update({f"{_['ВидРабот']}{MARK_TKP_STR}"}) for _ in gr] for gr in gr_code_data_trdz_1c.values()]
    list_vid_rac_1c = sorted(list(set_vid_rac_1c))
    DICT_ALIASES_FULL.update({_: _ for _ in list_vid_rac_1c})


    for it in rez_req:
        diameter_of_product = it['diametr']
        item = dict()
        res:CMS.ResSpec = res_specs_o.dict_res[it['_mk']]
        if not res:
            continue
        if not diameter_of_product:
            diameter_of_product = search_diam_into_name_dse(res)
            if not diameter_of_product:
                diameter_of_product = search_dimensions_into_name_dse(res)

        if diameter_of_product and not it['diametr']:
            if not fill_diameter_of_product_into_plan(it['kpl'], diameter_of_product):
                return

        dict_norm_by_product = res.get_vids_rab()
        weight_by_product = res.mk.Вес/res.count
        specific_norms = {k: round(v/weight_by_product,3) for k, v in dict_norm_by_product.items()}

        it.update(specific_norms)
        
        if it['code_predv'] and it['code_predv'] in gr_code_data_trdz_1c:
            norms_tkp = {f"{_['ВидРабот']}{MARK_TKP_STR}": _['Количество'] for _ in gr_code_data_trdz_1c[it['code_predv']]}
            specific_norms_tkp = {k: round(v / weight_by_product, 3) for k, v in norms_tkp.items()}
            it.update(specific_norms_tkp)
            if gr_code_data_trdz_1c[it['code_predv']]:
                date_res = gr_code_data_trdz_1c[it['code_predv']][0]['Дата']
                if F.is_date(date_res,"%Y-%m-%dT%H:%M:%S"):
                    it['date_res'] = F.dateStrToStr(date_res,"%Y-%m-%dT%H:%M:%S","%d.%m.%Y","")
                    
        sb_sv_val = 0
        sb_sv_tkp_val = 0
        for name, alias in DICT_ALIASES_FULL.items():
            val = ''
            if name in it:
                val = it[name]
                if name in set_sb_sv_types:
                    sb_sv_val += val
                if name in set_sb_sv_tkp_types:
                    sb_sv_tkp_val += val
            if name not in DICT_ALIASES:
                name = f'{name}{MESURING_POINTS_STR}'
            item[name] = val
        item[SB_SV_NAME_FIELD] = round(sb_sv_val,2)
        item[SB_SV_NAME_TKP_FIELD] = round(sb_sv_tkp_val,2)
        item['delta'] = 0 if item[SB_SV_NAME_TKP_FIELD]==0 else round(100-item[SB_SV_NAME_FIELD]*100/item[SB_SV_NAME_TKP_FIELD])
        item['weight'] = round(weight_by_product)
        item['diametr'] = diameter_of_product if diameter_of_product else ''
        rez_spis.append(item)

   



    def fnc_oform(tbl, *args):
        t = CQT.TableContext(tbl)
        t.tbl.setStyleSheet(CQT.MES_EDIT_CSS)
        for row in t.rows():
            delta = F.valm(row.value('delta'))
            
            clr = CMS.Color_tbl(abs(delta),True)
            row.set_color_background(*clr.rgb,col_name='delta')

    self.DICT_ALIASES_FIELDS_REPORT = DICT_ALIASES
    return rez_spis, fnc_oform

def sequence_steps_order_process(self, data_nach, data_kon):
    """
    Дата занесения проекта в МЕС (первое занесение от ПДО),
    дата изменения в МЕС с присвоением статуса "Подготовка",
    дата постановки в план со статусом "Производство",
    дата закрытия МК.
    Мне даже не сами даты нужны, а количество дней.

    от даты подписания договора до выдачи КД - выдача ТД - Дата постановки в План (статус) - закрытие МК.
+   вид_направления.
    """
    req = f"""
    select
 plan.Пномер as 'kpl',
 napravl_deyat.Имя as 'napravl_deyat',
 napravl_deyat.Цвет as '_napravl_deyat_clr',
 виды_по_направлению.Имя as 't_type',
 знпр."№ERP" as 'n_erp',
 знпр."№проекта" as 'n_proj',
 plan."Позиция" as 'position',
  plan.Дата_внесения as  'date_insertion',
  знпр.client_order_date as  'date_zk',
  знпр.Дата_заявки_на_произв as  'date_zp',
  plan.Фдата_получения_КД as  'date_receipt_kd',
  пл_топ.Дата_МК as 'date_td',
  знпр.date_crate_etaps as 'date_state_to_production',
  пл_оуп.Дата_движение_гп_зав as  'date_transfer_finished_warehouse',
  plan.Дата_внесения_в_план_месяца as  'date_insertion_monthly_plan',
  пл_оуп.Дата_отгрузки_ПУ as  'date_plan_finished',

   '' as 'customer_order_processing',
   '' as 'customer_order_approval',
   '' as 'reserve_stage',
   '' as 'rkd_development',
   '' as 'mk_rs_creation',
   '' as 'preparation_stage',
   '' as 'production_stage',
   '' as 'full_plan_days',
   
   '' as 'full_days',
   '' as 'customer_order_processing_prc',   
   '' as 'customer_order_approval_prc',   
   '' as 'reserve_stage_prc',   
   '' as 'rkd_development_prc',   
   '' as 'mk_rs_creation_prc',   
   '' as 'preparation_stage_prc',   
   '' as 'production_stage_prc',
   '' as 'full_plan_days_prc'
   
   
 from plan 
 inner join  пл_оуп on пл_оуп.НомПл = plan.Пномер
 inner join  пл_топ on пл_топ.НомПл = plan.Пномер
 inner join  знпр on знпр.s_num = пл_оуп.Пномер_ЗП
 inner join  napravl_deyat on napravl_deyat.Пномер = plan.Направление_деятельности
 inner join  виды_по_направлению on виды_по_направлению.Пномер =  пл_топ.Вид

WHERE  plan.poki = {self.place.poki} 
and plan.Дата_внесения != '' 
and знпр.client_order_date != '' 
and знпр.Дата_заявки_на_произв != '' 
and  plan.Фдата_получения_КД != '' 
and  пл_топ.Дата_МК != '' 
and  знпр.date_crate_etaps != '' 
and  пл_оуп.Дата_движение_гп_зав != '' 
and  plan.Дата_внесения_в_план_месяца != '' 
and знпр.Дата_заявки_на_произв between "{F.dateStrToStr(data_nach, format_out="%Y-%m-%d")}" and "{F.dateStrToStr(data_kon, format_out= "%Y-%m-%d")}"
"""
    rez_req = CSQ.custom_request_c(CFG_prj.db_kplan, req,rez_dict=True)

    DICT_ALIASES = {
        'kpl':'КПЛ',
        'napravl_deyat':'Направление',
        '_napravl_deyat_clr':'_Направление_цвет',
        't_type':'ТВид',
        'n_erp':'ПУ',
        'n_proj':'Проект',
        'position':'Позиция',
        'date_insertion':'Дата занесения в МЕС/\nдата поставновки резерва',
        'date_zk':'Дата создания\nЗаказа клиента в 1С',
        'date_zp':'Дата создания\nЗаказа на производство',
        'date_receipt_kd':'Дата\nполучения РКД',
        'date_td':'Дата\nвыдачи МК/РС',
        'date_state_to_production':'Дата Смены статуса\nЗаказа на произвордство\nна "К производству"',
        'date_transfer_finished_warehouse':'Дата завершения\nпроизводства',
        'date_insertion_monthly_plan':'Дата постановки\nв план месяца',
        'date_plan_finished': '_Дата планового завершения по ЗП',
        'full_days':'_Полных дней',
         'customer_order_processing': 'Проработка\nЗаказа клиента',#//Дата создания Заказа клиента в 1С - Дата занесения в МЕС/дата поставновки резерва
          'customer_order_processing_prc':'_Проработка Заказа клиента(%)',
         'customer_order_approval': 'Согласование\nЗК',#//Дата создания Заказа на производство - Дата создания Заказа клиента в 1С
          'customer_order_approval_prc':'_Согласование ЗК(%)',
         'reserve_stage': 'Стадия\nрезерв',#//Дата создания Заказа на производство - Дата занесения в МЕС/дата поставновки резерва
          'reserve_stage_prc':'_Стадия резерв(%)',
         'rkd_development': 'Разработка\nРКД',#//Дата получения РКД - Дата создания Заказа клиента в 1С
          'rkd_development_prc':'_Разработка РКД(%)',
         'mk_rs_creation': 'Создание\nМК и РС',#//Дата выдачи МК/РС - Дата получения РКД
          'mk_rs_creation_prc':'_Создание МК и РС(%)',
         'preparation_stage': 'Стадия\nподготовка',#//Дата Смены статуса Заказа на произвордство на "К производству" - Дата создания Заказа на производство
          'preparation_stage_prc':'_Стадия подготовка(%)',
         'production_stage': 'Стадия\nпроизводство',#//Дата завершения производства - Дата постановки в План месяца
          'production_stage_prc':'_Стадия производство(%)',
         'full_plan_days': 'Дней\nпо ЗП',#//Дата создания Заказа клиента в 1С - Дата планового завершения по ЗП
          'full_plan_days_prc':'_Дней по ЗП(%)',

    }

    def is_date(str_date):
        return F.is_date(str_date, "%Y-%m-%d")

    def strtodate(str_date)->datetime.datetime|None:
        if is_date(str_date) and str_date != '0001-01-01':
            return F.strtodate(str_date, "%Y-%m-%d")

    def delta_days(date1:datetime.datetime|None, date2:datetime.datetime|None)->int:
        if date1 is None or date2 is None:
            return ''
        return F.delta_days(date1, date2).days

    def _prc(day, full):
        if not day or not full or full <= 0 or day == '0001-01-01':
            return 0
        return round(day * 100 / full)

    def _to_float(v):
        try:
            return float(v) if v not in (None, '') else 0.0
        except (TypeError, ValueError):
            return 0.0
        
    rez_spis = []
    for it in rez_req:

        it['customer_order_processing'] = delta_days(strtodate(it['date_zk']) , strtodate(it['date_insertion']))
        it['customer_order_approval'] = delta_days(strtodate(it['date_zk']) , strtodate(it['date_zp']))
        it['reserve_stage'] = delta_days(strtodate(it['date_zp']) , strtodate(it['date_insertion']))
        it['rkd_development'] = delta_days(strtodate(it['date_zk']) , strtodate(it['date_receipt_kd']))
        it['mk_rs_creation'] = delta_days(strtodate(it['date_receipt_kd']) , strtodate(it['date_td']))
        it['preparation_stage'] = delta_days(strtodate(it['date_zp']) , strtodate(it['date_state_to_production']))
        it['production_stage'] = delta_days(strtodate(it['date_insertion_monthly_plan']) , strtodate(it['date_transfer_finished_warehouse']))
        it['full_plan_days'] = delta_days(strtodate(it['date_zk']) , strtodate(it['date_plan_finished']))
        full_days= delta_days(strtodate(it['date_zk']) , strtodate(it['date_transfer_finished_warehouse']))
        it['full_days'] = full_days if full_days else 0



        it['customer_order_processing_prc'] = _prc(it['customer_order_processing'], it['full_days'])
        it['customer_order_approval_prc'] = _prc(it['customer_order_approval'], it['full_days'])
        it['reserve_stage_prc'] = _prc(it['reserve_stage'], it['full_days'])
        it['rkd_development_prc'] = _prc(it['rkd_development'], it['full_days'])
        it['mk_rs_creation_prc'] = _prc(it['mk_rs_creation'], it['full_days'])
        it['preparation_stage_prc'] = _prc(it['preparation_stage'], it['full_days'])
        it['production_stage_prc'] = _prc(it['production_stage'], it['full_days'])
        it['full_plan_days_prc'] = _prc(it['full_plan_days'], it['full_days'])

        rez_spis.append(it)
        

    def fnc_oform(tbl, *args):
        t = CQT.TableContext(tbl)
        t.hide_if_not_dev(CFG_o,   True)
        for row in t.rows():
            clr = row.value('_napravl_deyat_clr')
            if not clr:
                continue
            clr_o = CMS.Color(clr)
            row.set_color_background(*clr_o.rgb,a = 165)
        t.tbl.setStyleSheet(CQT.MES_EDIT_CSS)
        


    create_gant(self, rez_spis)

    self.DICT_ALIASES_FIELDS_REPORT = DICT_ALIASES
    return rez_spis, fnc_oform


@CQT.onerror
def virabotka_ceha(self, data_nach, data_kon, etap, f_napravl=False, *args):
    # dict_napr[napr] = F.list_of_lists_to_dict_of_dicts(vneplan_po_napravl(self, data_nach, data_kon, napr, generate_graf= False),
    #                                                'Месяц')
    # dict_napr["ПТ"] = F.list_of_lists_to_dict_of_dicts(vneplan_po_napravl(self, data_nach, data_kon, napr, generate_graf= False ),
    #                                                   'Месяц')
    vid = 'Все'

    rez, list_vneplan_po_napravl = get_plan_vneplan_data(self, data_nach, data_kon, vid, etap)
    if list_vneplan_po_napravl == None:
        return
    rez_dict = dict()
    shablon_line = {'Вид': '',
                    "План, н.-см.": 0,
                    "Внеплан,н. -см.": 0,
                    'Н.-см.(Доля %)': '',
                    "Завершено, кг.": 0,
                    'Проекты в работе': set(),
                    'МК завершено': set()
                    }
    for item in list_vneplan_po_napravl:
        nar = item[4]
        napr = nar['Направление']
        if napr not in rez_dict:
            rez_dict[napr] = copy.deepcopy(shablon_line)
            rez_dict[napr]['Вид'] = napr
        if item[0] == 'план':
            rez_dict[napr]["План, н.-см."] += item[3]
        else:
            rez_dict[napr]["Внеплан,н. -см."] += item[3]

    # =======================================================================================================================
    query = CSQ.SqlQuery(
        sqlite=f"""SELECT Дата_завершения,Вид,Направление,Вес,Номер_проекта,Номер_заказа,Пномер FROM mk WHERE Статус == "Закрыта"
    and datetime(Дата_завершения) > datetime("{data_nach}") and datetime(Дата_завершения) < datetime("{data_kon}")""",
        postgres=f"""SELECT "Дата_завершения","Вид","Направление","Вес","Номер_проекта","Номер_заказа","Пномер" FROM mk WHERE "Статус" = 'Закрыта'
    and (NULLIF(TRIM("Дата_завершения"), ''))::timestamp > ('{data_nach}')::timestamp and (NULLIF(TRIM("Дата_завершения"), ''))::timestamp < ('{data_kon}')::timestamp;"""
    )
    rez_mk = CSQ.custom_request_c(self.bd_naryad, query, rez_dict=True)
    for mk in rez_mk:
        napr = mk['Направление']
        if napr not in rez_dict:
            rez_dict[napr] = copy.deepcopy(shablon_line)
        rez_dict[napr]["Завершено, кг."] += mk['Вес']
        rez_dict[napr]['Проекты в работе'].add(mk['Номер_проекта'] + "$" + mk['Номер_заказа'])
        rez_dict[napr]['МК завершено'].add(str(mk['Пномер']) + f'({round(mk["Вес"])})')
    # =======================================================================================================================

    # ====ПОДЫТОГ===================================================================================================================

    summ_normpsmen = 0
    summ_kg = 0
    srednaya_proizvodit = 0
    summ_vneplan_normosmen = 0
    summ_vneplan_kg = 0
    summ_zaversheno = 0
    chet = 0
    summ_dolya = 0

    for napr in rez_dict.keys():
        rez_dict[napr]["План, н.-см."] = round(rez_dict[napr]["План, н.-см."] / 480, 2)
        summ_normpsmen += rez_dict[napr]["План, н.-см."]
        rez_dict[napr]["Внеплан,н. -см."] = round(rez_dict[napr]["Внеплан,н. -см."] / 480, 2)
        summ_vneplan_normosmen += rez_dict[napr]["Внеплан,н. -см."]
        rez_dict[napr]['Завершено, кг.'] = round(rez_dict[napr]['Завершено, кг.'])
        summ_zaversheno += rez_dict[napr]['Завершено, кг.']

        rez_dict[napr]['Н.-см.(Доля %)'] = \
            rez_dict[napr]["План, н.-см."] + \
            rez_dict[napr]["Внеплан,н. -см."]
        summ_dolya += rez_dict[napr]['Н.-см.(Доля %)']

        rez_dict[napr]['Проекты в работе'] = '; '.join(rez_dict[napr]['Проекты в работе'])
        rez_dict[napr]['МК завершено'] = '; '.join(rez_dict[napr]['МК завершено'])

    rez_spis = F.list_of_dicts_to_list_of_lists([j for i, j in F.dict_to_list(rez_dict)])
    if summ_dolya == 0:
        for i in range(1, len(rez_spis)):
            rez_spis[i][F.num_col_by_name_in_hat_c(rez_spis, 'Н.-см.(Доля %)')] = \
                str(rez_spis[i][F.num_col_by_name_in_hat_c(rez_spis, 'Н.-см.(Доля %)')])
    else:
        for i in range(1, len(rez_spis)):
            rez_spis[i][F.num_col_by_name_in_hat_c(rez_spis, 'Н.-см.(Доля %)')] = \
                str(round(rez_spis[i][F.num_col_by_name_in_hat_c(rez_spis, 'Н.-см.(Доля %)')], 2)) + \
                f'({round(rez_spis[i][F.num_col_by_name_in_hat_c(rez_spis, "Н.-см.(Доля %)")] / summ_dolya * 100)}%)'

    tmp_itog = ['Подытог', round(summ_normpsmen), round(summ_vneplan_normosmen),
                round(summ_normpsmen + summ_vneplan_normosmen), round(summ_zaversheno), '', '']
    rez_spis.append(tmp_itog)
    rez_spi = F.delete_column(rez_spis, ['Завершено, кг.'])
    return rez_spis


def clck_otch(self: mywindow, *args):
    lbl_report = CQT.CustLabel(self.ui.lbl_sort_c_report)
    report_name = lbl_report.get_user_data()

    def change_kod_vp(self: mywindow, text, row, col, *args):
        print([text, row, col])
        nk_prim = CQT.num_col_by_name_c(self.ui.tbl_report_c, 'Пояснение_вп')
        nk_otv = CQT.num_col_by_name_c(self.ui.tbl_report_c, 'Ответственный')
        if self.ui.tbl_report_c.item(row, nk_prim).text() == '':
            CQT.msgbox(f'Пояснение не может быть пустым')
            self.ui.tbl_report_c.item(row, col).setText('')
            self.ui.tbl_report_c.cellWidget(row, col).setCurrentText('')
            return False
        pnom = int(CQT.valt(self.ui.tbl_report_c, 'Пномер', row))
        CSQ.custom_request_c(self.bd_naryad, f"""UPDATE zamech SET ("Пояснение_вп","Код_вп","Ответственный")
        = (?,?,?) WHERE Пномер = {pnom};""",
                             list_of_lists_c=[[
                                 self.ui.tbl_report_c.item(row, nk_prim).text(),
                                 self.DICT_KOD_VP[text],
                                 F.user_full_namre()
                             ]])
        self.ui.tbl_report_c.item(row, col).setText(text)
        self.ui.tbl_report_c.item(row, nk_otv).setText(F.user_full_namre())
        self.ui.tbl_report_c.removeCellWidget(row, col)
        return True

    def change_nk_fio_vin(self: mywindow, text, row, col, *args):
        print([text, row, col])
        if text == '':
            return

        pnom = int(CQT.valt(self.ui.tbl_report_c, 'Пномер', row))
        CSQ.custom_request_c(self.bd_naryad, f"""UPDATE zamech SET "ФИО_виновный"
        = '{text}' WHERE "Пномер" = {pnom};""")
        self.ui.tbl_report_c.item(row, col).setText(text)
        self.ui.tbl_report_c.removeCellWidget(row, col)
        return True

    if report_name == 'remarks_log':
        if not self.permission:
            return
        nk_kod_vp = CQT.num_col_by_name_c(self.ui.tbl_report_c, 'Код_вп')
        nk_prim = CQT.num_col_by_name_c(self.ui.tbl_report_c, 'Пояснение_вп')
        nk_fio_vin = CQT.num_col_by_name_c(self.ui.tbl_report_c, 'ФИО_виновный')
        nk_podr_vin = CQT.num_col_by_name_c(self.ui.tbl_report_c, 'Виновное_подразделение')
        for i in range(self.ui.tbl_report_c.rowCount()):
            self.ui.tbl_report_c.removeCellWidget(i, nk_kod_vp)
            self.ui.tbl_report_c.item(i, nk_prim).setFlags(QtCore.Qt.ItemIsSelectable | QtCore.Qt.ItemIsEnabled)
            self.ui.tbl_report_c.removeCellWidget(i, nk_fio_vin)
            CQT.set_color_wtab_c(self.ui.tbl_report_c, i, nk_prim, 225, 225, 225)
        row = self.ui.tbl_report_c.currentRow()
        if self.ui.tbl_report_c.item(row, nk_kod_vp).text() not in self.DICT_KOD_VP:
            return

        if self.DICT_KOD_VP[self.ui.tbl_report_c.item(row, nk_kod_vp).text()] != 1:
            if self.DICT_KOD_VP[self.ui.tbl_report_c.item(row, nk_kod_vp).text()] == 4:
                if self.ui.tbl_report_c.item(row, nk_fio_vin).text() != '':
                    return
                vp = ''
                for kod_rc in self.DICT_RC.keys():
                    if self.DICT_RC[kod_rc]['Сокр_наим_СТО'] == self.ui.tbl_report_c.item(row, nk_podr_vin).text():
                        vp = self.DICT_RC[kod_rc]['empl_Подразделение']
                if vp == '':
                    CQT.msgbox(f'Не найден БД {self.ui.tbl_report_c.item(row, nk_podr_vin).text()}')
                    return
                list_empl = [_ for _ in self.DICT_EMPLOEE_FULL.keys() if
                             self.DICT_EMPLOEE_FULL[_]['Подразделение'] == vp]
                list_empl.insert(0, '')
                CQT.add_combobox(self, self.ui.tbl_report_c, row, nk_fio_vin, list_empl, False, change_nk_fio_vin)
            return
        list_kod = list(self.DICT_KOD_VP.keys())
        CQT.add_combobox(self, self.ui.tbl_report_c, row, nk_kod_vp, list_kod, False, change_kod_vp)
        self.ui.tbl_report_c.item(row, nk_prim).setFlags(
            QtCore.Qt.ItemIsSelectable | QtCore.Qt.ItemIsEnabled | QtCore.Qt.ItemIsEditable)
        CQT.set_cell_editable(self.ui.tbl_report_c, row, nk_prim, True)
        CQT.set_color_wtab_c(self.ui.tbl_report_c, row, nk_prim, 245, 245, 245)

    if report_name == "labor_costs":
        arm_pr_oper = check_import_modyle('arm_pr_oper')
        if arm_pr_oper is None:
            import arm_pr_oper
        arm_pr_oper.fill_tbl_report_add(self)

    if report_name == "personnel_reporting":
        RPTP.clck_user()

@CQT.onerror
def dbl_clck_otch(self, *args):
    lbl_report = CQT.CustLabel(self.ui.lbl_sort_c_report)
    report_name = lbl_report.get_user_data()
    if report_name == 'weekly_output_shipping_schedule':
        column = self.ui.tbl_report_c.currentColumn()
        row = self.ui.tbl_report_c.currentRow()
        nk_nach = CQT.num_col_by_name_c(self.ui.tbl_report_c, 'Дата начала')
        nk_kon = CQT.num_col_by_name_c(self.ui.tbl_report_c, 'Дата конца')
        nach = self.ui.tbl_report_c.item(row, nk_nach).text()
        kon = self.ui.tbl_report_c.item(row, nk_kon).text()
        self.ui.le_start_of_period.setText(nach)
        self.ui.le_end_of_period.setText(kon)
        current_ceh = self.ui.cmb_podrazdelenie.currentText()

        report = None
        if column == 0:
            report = [_ for _ in self.data_sort_reports if _['_name'] == "shop_output_by_work_order"]


        else:
            report = [_ for _ in self.data_sort_reports if _['_name'] == "shop_output_by_direction"]

        if not report:
            return
        report = report[0]
        lbl_report.set_data((f'{report['']} {report['Название']}', report['_name'],
                             report['Примечание']))

        self.ui.cmb_podrazdelenie.setCurrentText("current_ceh")
        report_c(self)
    if report_name == "personnel_reporting":
        RPTP.dbl_clck_user()

@CQT.onerror
def ves_tehnolohicheskiy(self, nom_mk: int, kolvo_izd, ves, conn, conn_mat, *args):
    LIST_ED_IZM_MAT = ['Килограмм', 'кг']
    custom_request_c = f"""SELECT data FROM res WHERE "Номер_мк" = {nom_mk}"""
    rez = CSQ.custom_request_c(self.db_resxml, custom_request_c)

    if rez == None or rez == False:
        self.debug.append(f'{nom_mk} nom_mk')
        custom_request_c = f"""SELECT "Вес" FROM mk WHERE "Пномер" = {nom_mk}"""
        rez = CSQ.custom_request_c(self.bd_naryad, custom_request_c, conn=conn, one=True, rez_dict=True)
        return rez['Вес']
    else:
        res = F.from_binary_pickle(rez[-1][0])
    kd_ves = 0
    summ_ves = 0
    try:
        for dse in res:
            self.debug.append(f"{dse['Номенклатурный_номер']}")
            list_ves_kd = dse['Мат_кд'].split('/')
            if list_ves_kd[1] != '' and list_ves_kd[2] != '':
                kd_ves += F.valm(list_ves_kd[0]) * dse['Количество']
                self.debug.append(
                    f"$по кд {F.valm(list_ves_kd[0]) * dse['Количество']} кг. {list_ves_kd[1]} {list_ves_kd[2]}")
            for oper in dse['Операции']:
                for mat in oper['Материалы']:
                    if mat['Мат_ед_изм'] in LIST_ED_IZM_MAT:
                        resp_mat = CSQ.custom_request_c(self.bd_mat,
                                                        f"""SELECT "Вид" FROM nomen WHERE "Код" = '{mat['Мат_код']}' """,
                                                        conn=conn_mat)
                        if len(resp_mat) == 1:
                            self.debug.append(f'!Не найден материал {mat}')
                            continue
                        vid_mat = resp_mat[-1][0]
                        if vid_mat in self.LIST_VID_MAT:
                            summ_ves += mat['Мат_норма']
                            self.debug.append(f"+по тк {mat['Мат_норма']} кг. {mat['Мат_наименование']}")
                        else:
                            self.debug.append(f'-Не учтен материал {mat} как основной')
    except:
        print(f'Ошибка в рес {nom_mk}')
        pass
    self.debug.append("Итог:")
    self.debug.append(
        f'*мк№ {nom_mk}: вес по бд(мес) {ves}, по техкартам {round(kd_ves)}, кол-во {kolvo_izd} изд. разница {round(kd_ves - ves)}')
    self.debug.append('')
    self.debug.append('')
    return summ_ves


def ______________common_functions______________():pass

@F.time_of_exec_func_c
def save_data_to_book( rows: list[dict],
                             path:str,
                             book_file_name:str,
                             sheet_name:str,
                            aliases:dict[str,str])->str:
    path_o = F.Cust_path(path)
    path_o.create()
    if not book_file_name.endswith(".xlsx"):
        book_file_name += ".xlsx"
    path_o = path_o / book_file_name
    print(f'{F.now()} start write into {path_o.path_str}')
    msg = f'{F.now("%d.%m.%Y %H:%M:%S")}:  → {book_file_name} / Лист "{sheet_name}": {len(rows)} строк'
    try:
        CEX.write_sheet_to_book(rows, path_o.path_str, sheet_name, aliases)
    except PermissionError as e:
        raise PermissionError(
            f'{F.now("%d.%m.%Y %H:%M:%S")}:  → {e}'
        ) from e

    print(msg)
    print(f'{F.now()} end write into {path_o.path_str}')
    return msg


def generate_access_log_secrets(date_from_dt:DT=None,date_to_dt:DT=None)->tuple[list,dict]:
    if date_from_dt is None:
        date_from_dt = F.strtodate("2021-05-01 00:00:01")
    if date_to_dt is None:
        date_to_dt = F.now('')

    class SimpClsErpAccessLog(F._SimpMeta):

        DICT_ALIASES: dict[str, F.AttrInfo] = {
            "number": F.AttrInfo(alias="Рег. номер", visible=True, is_uid=True),
            "fio": F.AttrInfo(alias="ФИО работника", visible=True, is_uid=False),
            "account": F.AttrInfo(alias="Учётная запись", visible=True, is_uid=False),
            "event": F.AttrInfo(alias="Событие", visible=True, is_uid=False),
            "dateFrom": F.AttrInfo(alias="Дата начала", visible=True, is_uid=False),
            "dateTo": F.AttrInfo(alias="Дата окончания", visible=True, is_uid=False),
            "position": F.AttrInfo(alias="Должность", visible=True, is_uid=False),
            "department": F.AttrInfo(alias="Подразделение", visible=True, is_uid=False),
            "order": F.AttrInfo(alias="Приказ № и дата", visible=True, is_uid=False),
            "basis": F.AttrInfo(alias="Основание допуска", visible=True, is_uid=False),
            "clauses": F.AttrInfo(alias="Пункты перечня", visible=True, is_uid=False),
            "clauseUuids": F.AttrInfo(alias="UUID пункта", visible=True, is_uid=False),
            "clauseNames": F.AttrInfo(alias="Наименование пункта", visible=True, is_uid=False),
            "signDate": F.AttrInfo(alias="Дата подписания Положения", visible=True, is_uid=False),
            "status": F.AttrInfo(alias="Статус", visible=True, is_uid=False),
            "comment": F.AttrInfo(alias="Комментарий", visible=True, is_uid=False),
        }

        def __init__(self, number: int = None, fio: str = None, account: str = None, event: str = None,
                     dateFrom: str = None, dateTo: str = None, position: str = None, department: str = None,
                     order: str = None, basis: str = None, clauses: str = None, clauseUuids: str = None,
                     clauseNames: str = None, signDate: str = None, status: str = None, comment: str = None):
            super().__init__()

            self.number: int | None = number
            self.fio: str | None = fio
            self.account: str | None = account
            self.event: str | None = event
            self.dateFrom: str | None = dateFrom
            self.dateTo: str | None = dateTo
            self.position: str | None = position
            self.department: str | None = department
            self.order: str | None = order
            self.basis: str | None = basis
            self.clauses: str | None = clauses
            self.clauseUuids: str | None = clauseUuids
            self.clauseNames: str | None = clauseNames
            self.signDate: str | None = signDate
            self.status: str | None = status
            self.comment: str | None = comment

    class SimpClsErpAccessLogSpace(F.ObjectSpace[SimpClsErpAccessLog]):

        def __init__(self):
            super().__init__(SimpClsErpAccessLog)

    @F.time_of_exec_func_c
    def get_data() -> list[dict]:
        code, data = APIERP.get_access_log_of_commercial_secrets(
            date_from=F.datetostr(date_from_dt),
            date_to=F.datetostr(date_to_dt),

        )
        if code != 200:
            CQT.msgbox(f"error {code} за справочники {data}")
            return []
        return data["data"]["РезультатЗапроса"] or []



    data = get_data()

    space = SimpClsErpAccessLogSpace()
    space.add_elems_listdict(data)

    dict_headers = space.DICT_ALIASES.to_ui_alias_map()

    rezult = space.to_list_dict()
    return rezult,dict_headers

def generate_register_of_commercial_secrets_docs(start_dt: DT = None, end_dt: DT = None,test_mode:bool=False) -> tuple[list[dict], dict]:
    if start_dt is None:
        start_dt = F.start_end_dates_c(vid='m', format_out=None)[0]
    if end_dt is None:
        end_dt = F.now('')
    start_tmp = F.start_end_dates_c(start_dt, "", 'm', '')[0]
    result_tbl = []
    while True:
        if start_tmp > end_dt:
            break

        year = start_tmp.year
        month = start_tmp.month

        with CDCS.TFlexTkpProcessClient() as client:
            key, data_process = client.get_list_documents_kt(year=year, month=month)
        if not key == 200:
            CQT.msgbox(f'Ошибка получения данных из DOCs код {key}')
            return [], []

        name_month = F.capital_letter_c( F.month_rus_from_date(f'1999-{month}-01',"%Y-%m-%d",False))
        result_tbl.append({
            'rows':data_process,
            'book':f'DOCs_{year}',
            'sheet':f'{month}. {name_month}'
        })
        start_tmp = F.add_months(start_tmp, 1)

    return result_tbl, {k:k for k in result_tbl[0]['rows'][0].keys()}

def generate_register_of_commercial_secrets(start_dt: DT = None, end_dt: DT = None,test_mode:bool=False) -> tuple[list[dict], dict]:
    if start_dt is None:
        start_dt = F.start_end_dates_c(vid='m', format_out=None)[0]
    if end_dt is None:
        end_dt = F.now('')

    class SimpClsElementRegisterSecrets(F._SimpMeta):
        book: str
        regNumber: str
        regDateTime: str
        source: str
        identifier: str
        numberAndDate: str
        nameAndType: str
        owner: str
        accessSubjects: str
        basis: str
        actionType: str
        mediaType: str
        ktMark: str
        clauseNumber: str
        confidentialityPeriod: str
        fileHash: str
        status: str
        enteredBy: str
        verificationMark: str
        comment: str

        DICT_ALIASES: F._SimpTemplateAliases = {
            "book": F.AttrInfo(alias="_Книга/Лист", visible=False, is_uid=False),
            "book_name": F.AttrInfo(alias="_Книга", visible=False, is_uid=False),
            "sheet_name": F.AttrInfo(alias="_Лист", visible=False, is_uid=False),
            "regNumber": F.AttrInfo(alias="Сквозной регномер", visible=True, is_uid=True),
            "regDateTime": F.AttrInfo(alias="Дата и время регистрации", visible=True, is_uid=False),
            "source": F.AttrInfo(alias="Источник", visible=True, is_uid=False),
            "identifier": F.AttrInfo(alias="Идентификатор в источнике", visible=True, is_uid=False),
            "numberAndDate": F.AttrInfo(alias="Номер и дата документа", visible=True, is_uid=False),
            "nameAndType": F.AttrInfo(alias="Наименование и тип документа", visible=True, is_uid=False),
            "owner": F.AttrInfo(alias="Владелец (ответственное лицо)", visible=True, is_uid=False),
            "accessSubjects": F.AttrInfo(alias="Субъекты доступа", visible=True, is_uid=False),
            "basis": F.AttrInfo(alias="Основание доступа", visible=True, is_uid=False),
            "actionType": F.AttrInfo(alias="Вид действия", visible=True, is_uid=False),
            "mediaType": F.AttrInfo(alias="Тип носителя", visible=True, is_uid=False),
            "ktMark": F.AttrInfo(alias="Гриф КТ", visible=True, is_uid=False),
            "clauseNumber": F.AttrInfo(alias="Пункт перечня сведений КТ", visible=True, is_uid=False),
            "confidentialityPeriod": F.AttrInfo(alias="Срок конфиденциальности", visible=True, is_uid=False),
            "fileHash": F.AttrInfo(alias="Хеш файла SHA-256", visible=True, is_uid=False),
            "status": F.AttrInfo(alias="Статус доступа", visible=True, is_uid=False),
            "enteredBy": F.AttrInfo(alias="Кто внёс", visible=True, is_uid=False),
            "verificationMark": F.AttrInfo(alias="Отметка сверки", visible=True, is_uid=False),
            "comment": F.AttrInfo(alias="Комментарий", visible=True, is_uid=False),
        }

        MONTHS_RU: ClassVar[List[str]] = [
            "", "Январь", "Февраль", "Март", "Апрель", "Май", "Июнь",
            "Июль", "Август", "Сентябрь", "Октябрь", "Ноябрь", "Декабрь",
        ]

        @property
        def book_name(self) -> str:
            s = (self.book or "").strip()
            if len(s) >= 4 and s[:4].isdigit():
                return s[:4]
            r = (self.regDateTime or "").strip()
            head = r.split(" ")[0] if r else ""
            if "." in head:
                parts = head.split(".")
                if len(parts) >= 3 and parts[2][:4].isdigit():
                    return parts[2][:4]
            if len(head) >= 10 and head[:4].isdigit():
                return head[:4]
            return ""

        def _raw_month(self) -> str:
            s = (self.book or "").strip()
            if len(s) >= 7 and s[:4].isdigit() and s[4] == "-":
                m = s[5:7]
                if m.isdigit():
                    return m
            r = (self.regDateTime or "").strip()
            head = r.split(" ")[0] if r else ""
            if "." in head:
                parts = head.split(".")
                if len(parts) >= 2 and parts[1].isdigit():
                    return parts[1].zfill(2)
            if len(head) >= 10 and head[:4].isdigit():
                m = head[5:7]
                if m.isdigit():
                    return m
            return ""

        @property
        def sheet_name(self) -> str:
            m = self._raw_month()
            try:
                mi = int(m)
            except (TypeError, ValueError):
                return m or "(без месяца)"
            if 1 <= mi <= 12:
                return f"{mi:02d}. {self.MONTHS_RU[mi]}"
            if mi == 0:
                return "00. Не определено"
            return m or "(без месяца)"


        @property
        def book_year(self) -> str:
            parts = (self.book or "").split("-")
            return parts[0] if parts and parts[0] else ""

        @property
        def sheet_month(self) -> str:
            parts = (self.book or "").split("-")
            return parts[1] if len(parts) >= 2 and parts[1] else ""

        @property
        def sheet_month_ru(self) -> str:
            try:
                m = int(self.sheet_month)
                if 1 <= m <= 12:
                    return self.MONTHS_RU[m]
            except (ValueError, TypeError):
                pass
            return self.sheet_month

        def normalize(self, max_len: int = 32000) -> "SimpClsElementRegisterSecrets":
            for attr, info in self.DICT_ALIASES.items():
                if not info.visible:
                    continue
                if isinstance(getattr(type(self), attr, None), property):
                    continue
                val = getattr(self, attr, None)
                if val is None:
                    setattr(self, attr, "")
                    continue
                s = str(val)
                s = s.replace("\r", " ").replace("\n", " ").replace("\t", " ")
                s = "".join(ch for ch in s if ch >= " " or ch == " ")
                while "  " in s:
                    s = s.replace("  ", " ")
                s = s.strip()
                if len(s) > max_len:
                    s = s[: max_len - 3] + "..."
                setattr(self, attr, s)
            return self

        def validate(self) -> list:
            warnings = []
            if not self.regNumber:
                warnings.append("Пустой regNumber")
            if not self.regDateTime:
                warnings.append("Пустой regDateTime")
            if not self.book:
                warnings.append("Пустой book (не попадёт в разбиение)")
            return warnings

    class SimpClsElementRegisterSecretsSpace(F.ObjectSpace[SimpClsElementRegisterSecrets]):
        def __init__(self):
            super().__init__(SimpClsElementRegisterSecrets)

        def group_by_book(self) -> dict[str, list]:
            res: dict[str, list] = {}
            for el in self.elems:
                res.setdefault(el.book_name or "(без года)", []).append(el)
            return dict(sorted(res.items()))

        def group_by_sheet(self, book_name: str) -> dict[str, list]:
            res: dict[str, list] = {}
            for el in self.elems:
                if (el.book_name or "(без года)") != book_name:
                    continue
                res.setdefault(el.sheet_name, []).append(el)
            return dict(sorted(res.items()))

        def group_by_book_sheet(self) -> dict[str, dict[str, list]]:
            res: dict[str, dict[str, list]] = {}
            for el in self.elems:
                bn = el.book_name or "(без года)"
                sn = el.sheet_name
                res.setdefault(bn, {}).setdefault(sn, []).append(el)
            return {bn: dict(sorted(s.items())) for bn, s in sorted(res.items())}

        def stats(self) -> dict[str, dict[str, int]]:
            return {
                bn: {sn: len(items) for sn, items in s.items()}
                for bn, s in self.group_by_book_sheet().items()
            }

        def get_books(self) -> list[str]:
            return list(self.group_by_book_sheet().keys())

        def get_sheets(self, book_name: str) -> list[str]:
            return list(self.group_by_book_sheet().get(book_name, {}).keys())

        def get_rows_for_sheet(self, book_name: str, sheet_name: str) -> list[dict]:
            items:list[TS] = self.group_by_book_sheet().get(book_name, {}).get(sheet_name, [])
            return [el.to_dict(show_invisible=False) for el in items]


        def normalize_all(self) -> "SimpClsElementRegisterSecretsSpace":
            for el in self.elems:
                el.normalize()
            return self

    import calendar
    import gc

    result_tbl = []

    headers = SimpClsElementRegisterSecrets.DICT_ALIASES.to_ui_alias_map()

    def get_reference_rows(date_from: str, date_to: str) -> list[dict]:
        code, data = APIERP.get_register_of_commercial_secrets(
            date_from=date_from,
            date_to=date_to,
            types="Справочник,Отчет,РегистрСведений,РегистрНакопления",
            limit = 5 if test_mode else -1
        )
        if code != 200:
            CQT.msgbox(f"error {code} за справочники {data}")
            return []
        return data["data"]["РезультатЗапроса"] or []

    def _group_reference_by_month(ref_rows: list[dict], first_month: tuple, last_month: tuple) -> dict:
        """
        Раскладывает справочники/агрегаты по (year, month) из их book/UUID.
        - key == (0, 0): неопределённая дата → остаётся (0, 0),
          попадает в файл 1С_0000.xlsx / лист "00. Не определено".
        - key вне диапазона: пропускается.
        - без даты: пропускается.
        """
        grouped: dict[tuple[int, int], list[dict]] = {}
        skipped_no_date = 0
        skipped_bad = 0
        skipped_out_of_range = 0
        undef_count = 0

        for r in ref_rows:
            try:
                el = SimpClsElementRegisterSecrets._from_dict(r)
            except Exception:
                skipped_bad += 1
                continue

            y_str = el.book_name
            m_str = el._raw_month()
            if not y_str or not m_str:
                skipped_no_date += 1
                continue

            try:
                key = (int(y_str), int(m_str))
            except (TypeError, ValueError):
                skipped_no_date += 1
                continue

            # Неопределённая дата → в лист 00, всегда
            if key == (0, 0):
                grouped.setdefault((0, 0), []).append(r)
                undef_count += 1
                continue

            # Вне диапазона → пропускаем
            if key < first_month or key > last_month:
                skipped_out_of_range += 1
                continue

            grouped.setdefault(key, []).append(r)

        if skipped_no_date or skipped_bad or skipped_out_of_range or undef_count:
            print(f"      справочники: пропущено без даты {skipped_no_date}, "
                  f"битых {skipped_bad}, вне диапазона {skipped_out_of_range}, "
                  f"в лист 00 {undef_count}")
        return grouped

    def _save_register_to_books(space) -> list[str]:

        dict_to_result = {"book":None,
                          "sheet":None,
                          "rows":None,
                          'info': None}

        for book in space.get_books():
            book_name = f"1С_{book}"


            for sheet in space.get_sheets(book):

                rows = space.get_rows_for_sheet(book, sheet)

                line = f'   → {book_name} / Лист "{sheet}": {len(rows)} строк'

                dict_to_result["book"] = book_name
                dict_to_result["sheet"] = sheet
                dict_to_result["rows"] = rows
                dict_to_result['info'] = line
                print(line)
                result_tbl.append(dict_to_result)
        return

    s_y, s_m, s_d = start_dt.year, start_dt.month, start_dt.day
    e_y, e_m, e_d = end_dt.year, end_dt.month, end_dt.day
    first_month = (s_y, s_m)
    last_month = (e_y, e_m)
    # --- [1/2] справочники и агрегаты за весь период (один запрос) ---
    print(f"[1/2] Запрос справочников и агрегатов с {s_y}-{s_m:02d} по {e_y}-{e_m:02d}...")
    ref_rows = get_reference_rows(
        date_from=f"{s_y}-{s_m:02d}-{s_d:02d}",
        date_to=f"{e_y}-{e_m:02d}-{e_d:02d}",
    )
    print(f"      получено строк: {len(ref_rows)}")

    ref_by_month = _group_reference_by_month(ref_rows, first_month, last_month)
    print(f"      разложено по месяцам: {sorted(ref_by_month.keys())}")

    # --- Месяцы к обработке = диапазон документов + все UUID-месяцы справочников ---
    all_months: set[tuple[int, int]] = set()
    cur_y, cur_m = s_y, s_m
    while (cur_y, cur_m) <= (e_y, e_m):
        all_months.add((cur_y, cur_m))
        if cur_m == 12:
            cur_y += 1
            cur_m = 1
        else:
            cur_m += 1

    for key in ref_by_month.keys():
        all_months.add(key)

    # --- [2/2] цикл по всем месяцам ---
    print(f"[2/2] Запрос документов и сборка файлов...")
    saved_lines: list[str] = []
    total_docs = 0
    total_refs = 0

    for (cur_y, cur_m) in sorted(all_months):

        in_range = (s_y, s_m) <= (cur_y, cur_m) <= (e_y, e_m)

        # Документы: только если месяц в запрошенном диапазоне
        doc_rows: list[dict] = []
        if in_range:
            last_day_num = calendar.monthrange(cur_y, cur_m)[1]
            day_from = s_d if (cur_y == s_y and cur_m == s_m) else 1
            day_to = e_d if (cur_y == e_y and cur_m == e_m) else last_day_num
            str_from = f"{cur_y}-{cur_m:02d}-{day_from:02d}"
            str_to = f"{cur_y}-{cur_m:02d}-{day_to:02d}"

            code, data = APIERP.get_register_of_commercial_secrets(
                date_from=str_from,
                date_to=str_to,
                types="Документ",
                limit = 5 if test_mode else -1
            )
            if code != 200:
                CQT.msgbox(f"error {code} за {str_from}—{str_to}")
            else:
                doc_rows = data["data"]["РезультатЗапроса"] or []

        # Справочники/агрегаты этого месяца (по UUID)
        mref_rows = ref_by_month.get((cur_y, cur_m), [])

        all_raw = doc_rows + mref_rows
        if not all_raw:
            continue

        space = SimpClsElementRegisterSecretsSpace()
        try:
            space.add_elems([SimpClsElementRegisterSecrets._from_dict(_) for _ in all_raw])
            space.normalize_all()
            _save_register_to_books(space)
            total_docs += len(doc_rows)
            total_refs += len(mref_rows)
            print(f"{cur_y}-{cur_m:02d}: +{len(doc_rows)} док., +{len(mref_rows)} спр.")
            if (cur_y, cur_m) == (0, 0):
                print(f"   → в space: {len(space.elems)} (ожидали {len(doc_rows) + len(mref_rows)})")
        except Exception as e:
            CQT.msgbox(f"Ошибка {cur_y}-{cur_m:02d}: {e}")
        finally:
            try:
                space.clear_data()
            except Exception:
                pass
            try:
                del space
            except Exception:
                pass
            gc.collect()

    print(f"ИТОГО: {total_docs} док., {total_refs} спр.")

    return result_tbl, headers