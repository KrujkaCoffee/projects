import sys
from pathlib import Path

# Получаем абсолютный путь к родительскому каталогу текущего файла
parent_dir = str(Path(__file__).parent.parent)  # Дважды parent для поднятия на уровень выше

# Добавляем родительский каталог в sys.path
if parent_dir not in sys.path:
    sys.path.append(parent_dir)


import os
import socket
from flask import Flask, render_template, url_for, request, redirect
import project_cust_38.Cust_SQLite as CSQ
import graf_pad_mosh as GRAF
from jinja2 import Environment, BaseLoader, nodes
from threading import Thread
from flask import Response, json, jsonify, send_file
import datetime
import project_cust_38.api_erp_commands as APIERP
import project_cust_38.Cust_Functions as F
from report_parser import start_daemon_thread, get_pictures_type, check_report, DEPATMENTS, excel_maker
import settings
from remark_journal import Remark


def generate_html(html):
    source = nodes.Template([nodes.Output([nodes.TemplateData(html)])])
    return Environment(loader=BaseLoader()).from_string(source)

# https://fontawesome.ru/all-icons/

if F.existence_file_c('templates') is False:
    F.create_dir_c('templates')

if F.existence_file_c('static/css') is False:
    F.create_dir_c('static/css')

if F.existence_file_c('static/images') is False:
    F.create_dir_c('static/images')

list_projects = [{"way":"КЛ","nn":'0193-21'},{"way":"КТ","nn":'0134-721'},
                 {"way":"КЛ","nn":'3193-21'},{"way":"КТ","nn":'3134-721'}]
list_ways = sorted(list({x['way'] for x in list_projects}))

#Z:\MES_setup\vbs\Setup.vbs
INSTRUMENTS_MENU = [
    {'Наименование': 'Десктопное приложение МЕС',
                    'Подсказка': True,
     'Описание': 'Такая версия позволяет получить доступ к более богатому набору функций, '
                 'которые часто отсутствуют в мобильных приложениях.', 'Ссылка': r'http://mesinfo.powerz.ru:20011/hs/mes/open_local_path_dir/MES_setup/Setup.lnk'},
    {'Наименование': 'Выработка цеха', 'Описание': 'Выработка сборочного цеха', 'Ссылка': 'http://stat.powerz.ru/'},
    {'Наименование': 'Веб приложение МЕС', 'Описание': 'Модули обсчета и пр.', 'Ссылка': 'http://mesinfo.powerz.ru:20013/'},
]

zag_pr = ['Заготовительное производство', ["""Выполняет раскрой изделий чёрных и нержавеющих заготовок из 
листового металлопроката- способом лазерной резки металла. Имеем гильотину для резки металла. Имеет возможность 
оказывать услуги гибочных работ по металлу, а также пробивные работы листового металлопроката. """]]
meh_pr = ['Участок механической обработки', ["""Имеет возможность обрабатывать изделия из
 нержавеющих, черных сталей, титана. Используем токарные станки, сверлильно-расточные аппараты, фрезерные станки. 
"""]]
sb_pr = ['Слесарно-каркасный сборочно-сварочный цех ', ["""Выполняет вальцовку деталей, нарезание резьбы в отверстиях,
 разметку, рубку, рихтовку, сверление, полировку и сборку металлоконструкций. Производит сварочные работы : 
 газовая сварка и резка металла, различные режимы полуавтоматической сварки, различные режимы аргонодуговой 
 сварки вольфрамовым электродами, включая пульсирующий режим, точечная сварка"""]]
mal_pr = ['Цех покрытий и финишной обработки', ["""Производит работы по пескоструйной обработке металла, покрасочные
 работы. Выполняется покраска серийной продукции и мелких партий 
 металлоконструкций. Покрасочное производство ориентировано на большое количество различных мелких деталей, 
 работы по металлу выполняются с помощью ручных распылителей с электростатических эффектом. Применяется для 
 быстрой окраски больших плоских поверхностей"""]]

divisions = [['Отдел комплектации', ["""Контролирует условия хранения оборудования, упаковывание продукции и 
комплектующих изделий, правильность их консервации и обеспечение сохранности. Организует ведение учёта наличия и 
движения оборудования и комплектующих изделий, ответственные при передаче продукции на склад. """, ]],
             ['Технологический отдел производства', ["""Разрабатывает технологические нормативы, инструкции, 
             схемы сборки, маршрутные карты, карты технического уровня и качества продукции и другую 
             технологическую документацию, вносит изменения в техническую документацию в связи с корректировкой 
             технологических процессов и режимов производства""", ]],
             ['Планово-диспетчерский отдел', ["""Контроль выполнения графика выпуска продукции цехом и прохождения 
             ДСЕ в цикле производства, ведение производственного плана на предприятие и предоставление отчётности по
              эффективности его выполнения. """, ]],
             ['Производственные цеха', ["""Основное производственное подразделение предприятия, участвует в общем
              процессе производства, выполняют определенные функции по изготовлению продукции по маршрутной карте 
              проекта. """, ]],
             ['Отдел механика', ["""Основная задача отдела является организация бесперебойной и технически правильной 
             эксплуатации и надежной работы тепло-энергического оборудования, содержание его в работоспособном 
             состоянии и на требуемом уровне точности""", ]],
             ['Главный сварщик', ["""Руководит технологической подготовкой выполнения сварочных работ, обеспечивает 
             изготовление и выпуск высококачественной продукции, совершенствование конструкций изделий, их 
             технологичность, экологичность, высокую производительность труда.""", ]], ]

leaderships = [['Антон Беляков', 'Обращаться по вопросам организации системы управления производства '],            #8
               ['', ''],                                                                                            #9
               ['', ''],                                                                                            #10
               ['Максим Моренко', 'Обращаться по вопросам сроков изготовления продукции, планов работ'],            #12
               ['Виктор Егоров', 'Обращаться по вопросам ремонта и технического обслуживания оборудования'],        #13
               ['Александр Серегин', 'Обращаться по вопросам выполнения производственных заданий и планов'],]      #14

dict_info_ind = {'title': 'Производство Powerz', """o_nas""": ["""Энергия сильных людей - энергия лучших идей
""", ''],
                 'opportunity': [[zag_pr[0], zag_pr[1]],
                                 [meh_pr[0], meh_pr[1]],
                                 [sb_pr[0], sb_pr[1]],
                                 [mal_pr[0], mal_pr[1]], ],
                 'documents': {'title': """ Целью 
                 политики в области качества является разработка, 
                 выпуск и реализация конкурентоспособной продукции в установленные сроки, в заданных объемах, с уровнем 
                 качества, удовлетворяющим требованиям и ожиданиям наших потребителей и других заинтересованных сторон,
                  обеспечение устойчивого экономического положения организации, здоровья и безопасности персонала""",
                               "body": [
                                        """В своей работе мы руководствуемся –  законодательством РФ, а также 
                 собственной совестью. Неотъемлемой частью нашей работы является качество и сроки продукции.""","""Важно 
                 следовать документам, стандартам предприятия. """,]},
                 'fun_msg': ["""Пылесос был изобретен случайно. Один инженер заметил, что его новейший отпугиватель 
                 котов еще и неплохо втягивает пыль.""", 'Народное'],
                 'media': ['Медиа', 'о нас','https://novgorod-tv.ru/news/novgorodskaya-kompaniya-pauerz-prodolzhaet-narashhivat-zarubezhnye-rynki-sbyta-nevziraya-na-sankczii/',
                           "https://novgorod-tv.ru/novosti/58018-novgorodskoe-predpriyatie-kelast-planiruet-zapustit-novyj-tsekh.html"]}

dict_info_elem = {'title': 'План работ'}
r"""Sub ads()
          Set wb = Application.ActiveWorkbook
          Call FF.vigruzit_v_txt("C:\Python\Flusk_test2\templates\", "table.txt", "Çàäà÷è (4).xlsx", "Ëèñò1", 1, 10, "|")
End Sub
"""
db_users = r'SRV:BD_users.db\\BD_users.db'
db_kplan = r"SRV:DB_kplan.db\\DB_kplan.db"



def calc_dict_group_podr_vid_rab_for_plan(*args):
    return  F.deploy_dict_c(CSQ.custom_request_c(db_kplan, """SELECT 
       podrazdel.Пномер,
       podrazdel.Имя,
       podrazdel.Имя_поля,
       podrazdel.Имя_первичного_поля,
       podrazdel.Имя_начала_этапа,
       podrazdel.Имя_конца_этапа,
       podrazdel.Порядок,
       podrazdel.Группа_для_расч_норм_и_ганта,
       podrazdel.Это_группа_сборки,
       podrazdel.Цвет,
       podrazdel.Наименование,
       podrazdel.mnts_plan_names as "podrazdel_mnts_plan_names",
       podrazdel.icon_flet,
       podrazdel.Наименование_СТО,
       podrazdel.Сокращ_наименование,
       podrazdel.Наименование_ЕРП,
       podrazdel.Наименование_rab_c,
       podrazdel.Имя_начала_этапа_факт,
       podrazdel.Имя_конца_этапа_факт,
       podrazdel.poki,
       podrazdel.statistic_deficit_emploers_time_percent,
       group_vid_rab_for_plan.name,
       REPLACE(group_vid_rab_for_plan.name, 'Нчас_', 'Фчас_') as name_fact,
       group_vid_rab_for_plan.nick_name,
       group_vid_rab_for_plan.color,
       group_vid_rab_for_plan.sort,
       group_vid_rab_for_plan.mnts_plan_names,
       group_vid_rab_for_plan.name_field_obespech,
       group_vid_rab_for_plan.composite,
       group_vid_rab_for_plan.estimated,
       group_vid_rab_for_plan.koef_estimate,
       group_vid_rab_for_plan.num_podr
     FROM 
    group_vid_rab_for_plan INNER JOIN 
    podrazdel ON group_vid_rab_for_plan.num_podr == podrazdel.Пномер""", rez_dict=True, attach_dbs=db_users), 'name')


DICT_GROUP_PODR_VID_RAB_FOR_PLAN = calc_dict_group_podr_vid_rab_for_plan()


def load_pr_proj():
    return  F.open_file_c(r'O:\Журналы и графики\Ведомости для передачи\table_pr_proj.txt',False,"|")

def clear_py(py):
    old_fr = r"Отдел технолога\В работе\Заказы для собственных нужд"
    py = py.replace(old_fr, '')
    py = py.replace('\\', '')
    return  py


def calc_changes_plans():

    path = r'O:\Журналы и графики\Ведомости для передачи\Даты плана'
    list_files = F.list_of_files_c(path)[0][2]
    list_dates_files = [['dates']]
    for file in list_files:
        list_dates_files.append([F.throw_out_extention_c(file)])
        pass
    list_dates_files = F.sort_by_column_c(list_dates_files, 'dates', date_time=True, date_format="%d.%m.%Y")
    dict_projects = dict()

    for name in list_dates_files:
        # print(f'{name[0]}.txt')
        list_proj = F.open_file_c(path + F.sep() + f'{name[0]}.txt', separ="|")
        list_proj = F.list_of_lists_to_list_of_dicts(list_proj)
        for row in list_proj:
            if 'Дата_н' not in row:
                break
            np = row['№ проекта']
            py = row['номер ПУ']
            nppy = np + "$" + py
            if nppy not in dict_projects:
                dict_projects[nppy] = {'Вид': row['Вид'], 'На дату': dict()}
            if name[0] not in dict_projects[nppy]['На дату']:
                dict_projects[nppy]['На дату'][name[0]] = dict()
                dict_projects[nppy]['На дату'][name[0]]['Дата_н'] = row['Дата_н']
                dict_projects[nppy]['На дату'][name[0]]['Дата_к'] = row['Дата_к']
    return dict_projects


def load_projects(poki=None):
    # dict_mk = CSQ.custom_request_c(
    #     r"SRV:Naryad.db\\Naryad.db",
    #     f"""SELECT Пномер, Номенклатура, Номер_заказа || "$" || Номер_проекта FROM mk WHERE Статус != 'НаУдаление'""",
    #     rez_dict=True)
    def check_late_dates(tbl):
        nk_end = F.num_col_by_name_in_hat_c(tbl,'Текущая плановая дата зав. упаковки')
        for i in range(len(tbl)):
            for j in range(len(tbl[i])):
                if F.is_date(tbl[i][j],"%Y-%m-%d"):
                    tbl[i][j] = F.datetostr(F.strtodate(tbl[i][j],"%Y-%m-%d"),"%d.%m.%Y")
            if F.is_date(tbl[i][nk_end],"%d.%m.%Y"):
                if F.strtodate(tbl[i][nk_end],"%d.%m.%Y") < F.now(""):
                    tbl[i][nk_end] = "'" + tbl[i][nk_end]
        return tbl

    def add_line(tbl,row):
        napr = row['alias']
        def first_date(list_dates):
            min_date = None
            for item in list_dates:
                tmp_date = item.split("/")[0]
                if F.is_date(tmp_date,"%Y-%m-%d"):
                    if min_date == None or F.strtodate(tmp_date,"%Y-%m-%d") < F.strtodate(min_date,"%Y-%m-%d"):
                        min_date = tmp_date
            if min_date != None:
                min_date = F.add_days(F.strtodate(min_date,"%Y-%m-%d"),datetime.timedelta(days=-25),True)
                min_date = F.datetostr(min_date,"%d.%m.%Y")
            else:
                min_date = ''
            return min_date
        if row['Кд'] is None or row['Кд'] == 'None':
            row['Кд'] = ''
        if poki == 0:
            list_etaps_dates = [row['Резка'],
                                row['Мех_обработка'],
                                row['Сборка+сварка'],
                                row['Упаковка'],
                                row['ТОП']]
            poz_name = row['Позиция']
            count = str(row['Количество'])
            if row['Кд'] != '' or row['Статус'] == 'Резерв':
                min_date = ''
            else:
                min_date = first_date(list_etaps_dates)
                if min_date != '':
                    fmt = "%d.%m.%Y"
                    min_date_dt = F.strtodate(min_date, fmt) #- F.relativedelta(day=5)
                    min_date = min_date_dt.strftime(fmt)
                    days_delta = (min_date_dt - F.now('')).days
                    if days_delta <0:
                        min_date = f"'{min_date}"
                    if 5 > days_delta > 0:
                        min_date = f"`{min_date}"
            py = clear_py(row['Номер заявки'])
            prpy = row['Номер проекта'] + "$" + row['Номер заявки']
            primech = row['Примечание_сб']
            prognoz_date = row['Прогноз_дата_зав_сб']

            date_sb = row['Сборка+сварка'].split('/')[1]
            date_upak = row['Упаковка'].split('/')[1]
            date_rezka_start = row['Резка'].split('/')[0]
            if prognoz_date != '' and F.is_date(prognoz_date,"%Y-%m-%d") and F.is_date(date_upak,"%Y-%m-%d") and F.is_date(date_sb,"%Y-%m-%d"):
                delta = F.delta_days(F.strtodate(date_sb),F.strtodate(date_upak),True)
                date_sb = F.datetostr(F.strtodate(prognoz_date),"%d.%m.%Y")
                date_upak = F.datetostr(F.add_days(F.strtodate(date_upak) , delta,True),"%d.%m.%Y")

            # mk_list = []
            mk_is = '' if row['Маршрутки'] == 0 else 'Да'
            # for item in dict_mk:
            #     # if item['Номер_заказа || "$" || Номер_проекта'] == row['Номер заявки'] + '$' + row['Номер проекта']:
            #     if item['Пномер'] == row['Маршрутки']:
            #         mk_list.append(item['Номенклатура'].replace(';','; '))
            #         break
            # if len(mk_list) > 0:
            #     mk_is = 'Да'

            date_contract = row['Дата_отгрузки_ПУ']
            date_add_kpl = row['Дата_внесения']

            otkl_dog = 0
            date_dirty = row['Упаковка'].split('/')[1]
            if date_contract != '' and date_dirty != '' and F.is_date(date_dirty,"%Y-%m-%d"):
                otkl_dog = (F.strtodate(row['Упаковка'].split('/')[1],"%Y-%m-%d") - F.strtodate(date_contract,)).days
            otkl_dog = str(otkl_dog)
            pdo_prim = row['Примечание_ПДО']
            pdo_zayav = row["ПДО_Заявки_на_закуп"]
            date_add_plan_month = row["Дата занесения в план месяца"] #05.12.2025
            list_dates_obesp = []
            for key, item in DICT_GROUP_PODR_VID_RAB_FOR_PLAN.items():
                if not poki == item['poki']:
                    continue
                name_field_obespech = item['name_field_obespech']
                if name_field_obespech in row:
                    dates_obesp = row[name_field_obespech]
                    if dates_obesp and F.is_date(dates_obesp,"%Y-%m-%d"):
                        list_dates_obesp.append(f"{name_field_obespech}: {row[name_field_obespech]}")
            str_dates_obesp = '\n'.join(list_dates_obesp)

            date_zk = ''
            if (row['Ref_Key_py'],row['Номенклатура_ЕРП']) in DICT_ZK_DATES:
                date_zk = DICT_ZK_DATES[(row['Ref_Key_py'],row['Номенклатура_ЕРП'])]
                if date_zk == None:
                    date_zk = ''
                else:
                    if F.is_date(date_zk,"%Y-%m-%dT%H:%M:%S"):
                        date_zk = F.datetostr(F.strtodate(date_zk,"%Y-%m-%dT%H:%M:%S"),"%d.%m.%Y")

            tbl.append({
                'Направление': napr,  # 0
                         'Псевдоним': row['Псевдоним'],  # 1
                         'Номер проекта': row['Номер проекта'],  # 2
                         'Номер заявки': py,  # 3
                         'Поз.': poz_name,  # 4
                         'Кол-во': count,  # 5
                'Номенклатура ЕРП': row['Номенклатура_ЕРП'],                    # 29.06.2026 задача 100072745
                'Нормо-час сб': str(row['Нормо-час сб']),  # 6
                         'Статус': row['Статус'],  # 7
                         'Дата внесения в МЕС': date_add_kpl,  # 8
                         'Требуемая дата КД': min_date,  # 9
                         'Ф.Дата получения КД': row['Кд'],  # 10
                         'Тех. МК': mk_is,  # 11
                         'Плановая дата начала загот. участка': date_rezka_start,  # 12
                         'Текущая плановая дата зав. сборки': date_sb,  # 13
                         'Текущая плановая дата зав. упаковки': date_upak,  # 14
                         'Дата по договору': date_contract,  # 15
                'Дата занесения в план месяца': date_add_plan_month,            # 29.06.2026 задача 100072745
                # 'Дата по ЗК': date_zk,                                        # 29.06.2026 задача 100072745
                         'Прогноз дата зав.сб.': prognoz_date,  # 16
                         'Откл. от дог.': otkl_dog,  # 17
                         'Примечание сб. участок': primech,  # 18
                         'ПДО Примечание': pdo_prim,  # 19
                         'ПДО Заявки на закуп': pdo_zayav,  # 20
                    'Даты обеспечения по этапам': str_dates_obesp,              # 29.06.2026 задача 100072745

            })
        elif poki == 1:
            list_etaps_dates = [row['Раскрой'],
                                row['Сборка'],
                                row['Упаковка'],]
            poz_name = row['Позиция']
            comment_sbbsi = row['Примечание сббси']
            count = str(row['Количество'])
            if row['Кд'] != '' or row['Статус']=='Резерв':
                min_date = ''
            else:
                min_date = first_date(list_etaps_dates)
                if min_date != '':
                    days_delta = (F.strtodate(min_date,"%d.%m.%Y") - F.now('')).days
                    if days_delta <0:
                        min_date = f"'{min_date}"
                    if 5> days_delta >0:
                        min_date = f"`{min_date}"
            py = clear_py(row['Номер заявки'])
            prpy = row['Номер проекта'] + "$" + row['Номер заявки']
            primech = row['Примечание_сб']
            pack_prim = row['Примечание_упаковка']

            prognoz_date = row['Прогноз_дата_зав_сб']

            date_sb = row['Сборка'].split('/')[1]
            date_upak = row['Упаковка'].split('/')[1]
            date_rezka_start = row['Раскрой'].split('/')[0]
            if prognoz_date != '' and F.is_date(prognoz_date,"%Y-%m-%d") and F.is_date(date_upak,"%Y-%m-%d") and F.is_date(date_sb,"%Y-%m-%d"):
                delta = F.delta_days(F.strtodate(date_sb),F.strtodate(date_upak),True)
                date_sb = F.datetostr(F.strtodate(prognoz_date),"%d.%m.%Y")
                date_upak = F.datetostr(F.add_days(F.strtodate(date_upak) , delta,True),"%d.%m.%Y")
            mk_is = '' if row['Маршрутки'] == 0 else 'Да'
            date_contract = row['Дата_отгрузки_ПУ']
            date_add_kpl = row['Дата_внесения']

            otkl_dog = 0
            if date_contract != '' and row['Упаковка'].split('/')[1] != '':
                otkl_dog = (F.strtodate(row['Упаковка'].split('/')[1],) - F.strtodate(date_contract,)).days
            otkl_dog = str(otkl_dog)
            pdo_prim = row['Примечание_ПДО']
            pdo_zayav = row["ПДО_Заявки_на_закуп"]
            tbl.append({
                 'Направление': napr,  # 0
                 'Псевдоним': row['Псевдоним'],  # 1
                 'Номенклатура':row['Номенклатура_ЕРП'],   # 2
                 'Номер проекта': row['Номер проекта'],   # 3
                 'Номер заявки': py,   # 4
                 'Поз.': poz_name,   # 5
                 'Кол-во': count,   # 6
                 'Нормо-час сб': str(row['Нормо-час сб']),   # 7
                 'Статус': row['Статус'],   # 8
                 'Дата внесения в МЕС': date_add_kpl,   # 9 ?
                 'Требуемая дата КД': min_date,   # 10
                 'Ф.Дата получения КД': row['Кд'],   # 11
                 'Тех. МК': mk_is,   # 12
                 'Плановая дата начала раскр. участка': date_rezka_start,   # 13
                 'Текущая плановая дата зав. сборки': date_sb,   # 14
                 'Текущая плановая дата зав. упаковки': date_upak,   # 15
                 'Дата по договору': date_contract,   # 16
                 'Прогноз дата зав.сб.': prognoz_date,   # 17
                 'Откл. от дог.': otkl_dog,   # 18
                 'Примечание производства': comment_sbbsi,   # 18
                 'Примечание сб. участок': primech,
                 'Примечание рскр. участок': row['Примечание_рскр'],
                 'Примечание оснтк. участок': row['Примечание_оснтк'],
                 'Примечание швей. участок': row['Примечание_швк'],
                 'Примечание набив. участок': row['Примечание_нбвк'],
                'Примечание упаковка': pack_prim,
                 'ПДО Примечание': pdo_prim,
            })

    postfix = ''
    postfix_2 = ''
    if not poki == None:
        postfix = f"AND plan.poki = {poki}"
        postfix_2 = f"and poki = {poki}"

    #list_table = F.open_file_c(r'O:\Журналы и графики\Ведомости для передачи\Sroki_etapov.txt', False, "|")
    #list_table = F.list_to_dict(list_table)
    if poki == 0:
        DICT_ZK_DATES = dict()
        wet_req_text = f"""ВЫБРАТЬ

    ВЫБОР
        КОГДА ЗаказКлиентаТовары.Ссылка.НеОтгружатьЧастями = ИСТИНА
            ТОГДА ЗаказКлиентаТовары.Ссылка.ДатаОтгрузки
        ИНАЧЕ ЗаказКлиентаТовары.ДатаОтгрузки
    КОНЕЦ КАК ДатаОтгрузки,
    ЗаказКлиентаТовары.Номенклатура.Наименование КАК НоменклатураНаименование,
    ПРЕДСТАВЛЕНИЕ(УНИКАЛЬНЫЙИДЕНТИФИКАТОР(ЗаказНаПроизводство2_2Продукция.Ссылка)) КАК RefKey
ИЗ
    Документ.ЗаказНаПроизводство2_2.Продукция КАК ЗаказНаПроизводство2_2Продукция
        ЛЕВОЕ СОЕДИНЕНИЕ Документ.ЗаказКлиента.Товары КАК ЗаказКлиентаТовары
        ПО (ЗаказКлиентаТовары.Ссылка.Ссылка = ЗаказНаПроизводство2_2Продукция.Ссылка.ДокументОснование.Ссылка)
            И (ЗаказКлиентаТовары.Номенклатура = ЗаказНаПроизводство2_2Продукция.Номенклатура)
            И (ЗаказКлиентаТовары.Количество = ЗаказНаПроизводство2_2Продукция.Количество)
ГДЕ
    ЗаказНаПроизводство2_2Продукция.Ссылка.ПометкаУдаления = ЛОЖЬ
    И ЗаказНаПроизводство2_2Продукция.Ссылка.Проведен = ИСТИНА
    И ЗаказНаПроизводство2_2Продукция.Ссылка.Статус = ЗНАЧЕНИЕ(Перечисление.СтатусыЗаказовНаПроизводство2_2.КПроизводству)"""

        key, data_rez = APIERP.get_wet_request(wet_req_text)
        if key != 200:
            print(f' Ошибка получения данных код ({key}) из ERP')
        else:
            if data_rez['data']:
                DICT_ZK_DATES = {(i['RefKey'],i['НоменклатураНаименование']):i['ДатаОтгрузки'] for i in data_rez['data']}



        select = f"""
                пл_оуп.№проекта AS "Номер проекта", 
                пл_оуп.№ERP AS "Номер заявки", 
                знпр.Ref_Key_py AS "Ref_Key_py", 
                знпр.Дата_занесения_в_план_месяца AS "Дата занесения в план месяца",  
                пл_оуп.Номенклатура_ЕРП AS "Номенклатура_ЕРП", 
                plan.Позиция AS "Позиция", 
                plan.Примечание as 'Примечание_ПДО',
                пл_осил.Примечание as "ПДО_Заявки_на_закуп",
                plan.Дата_внесения as "Дата_внесения",
                пл_оуп.Количество AS "Количество", 
                napravlenie.name AS "Направление", 
                napravlenie.alias AS "alias", 
                status_poz.Имя AS "Статус", 
                plan.Фдата_получения_КД AS "Кд", 
                пл_сб.Нчас_сб AS "Нормо-час сб", 
                plan.МК AS "Маршрутки", 
                пл_заг.ПДата_нач_заг || "/" || пл_заг.ПДата_зав_заг AS "Резка", 
                пл_мех.Пдата_нач_мехобр  || "/" || пл_мех.Пдата_зав_мехобр AS "Мех_обработка", 
                пл_топ.Пдата_нач_ТД  || "/" || пл_топ.Пдата_зав_ТД AS "ТОП", 
                пл_сб.Пдата_нач_сб  || "/" || пл_сб.Пдата_зав_сб  AS "Сборка+сварка", 
                "/" AS "Зачистка", 
                пл_покр.Пдата_нач_покр    || "/" || пл_покр.Пдата_зав_покр  AS "Покрытие", 
                пл_компл.ПДата_нач_комплект_упаковки   || "/" || пл_компл.ПДата_зав_комплект_упаковки  AS "Упаковка", 
                plan.Пдата_нач_вспом   || "/" || plan.Пдата_зав_вспом  AS "Всп", 
                "`" AS "Сумм_н`Сумм_к",
                 пл_оуп.Дата_отгрузки_ПУ AS "Дата_отгрузки_ПУ",
                 пл_сб.Примечание_сб,
                 пл_сб.Прогноз_дата_зав_сб,
                 napravl_deyat.Псевдоним """ #05.12.2025
        join = f"""
                LEFT JOIN napravl_deyat ON napravl_deyat.Пномер = plan.Направление_деятельности  
                LEFT JOIN napravlenie ON napravlenie.Пномер = napravl_deyat.Направление
                LEFT JOIN status_poz ON status_poz.Пномер = plan.Статус 
                LEFT JOIN пл_осил ON пл_осил.НомПл = plan.Пномер 
                LEFT JOIN пл_оуп ON пл_оуп.НомПл = plan.Пномер 
                LEFT JOIN пл_мех ON пл_мех.НомПл = plan.Пномер 
                LEFT JOIN пл_сб ON пл_сб.НомПл = plan.Пномер 
                LEFT JOIN пл_компл ON пл_компл.НомПл = plan.Пномер 
                LEFT JOIN пл_заг ON пл_заг.НомПл = plan.Пномер 
                LEFT JOIN пл_покр ON пл_покр.НомПл = plan.Пномер 
                LEFT JOIN знпр ON пл_оуп.Пномер_ЗП = знпр.s_num
                LEFT JOIN пл_топ ON пл_топ.НомПл = plan.Пномер
"""
        for key, item in DICT_GROUP_PODR_VID_RAB_FOR_PLAN.items():
            if not poki == item['poki']:
                continue
            if item['estimated']:
                continue
            tbl, field = key.split('.')
            name_field_obespech = item['name_field_obespech']
            if f'LEFT JOIN {tbl}' not in join:
                join += f'\nLEFT JOIN {tbl} ON {tbl}.НомПл = plan.Пномер '
            select = f'{tbl}.{name_field_obespech}, \n' + select


        custom_request_c = f"""SELECT 
        {select}
                 FROM plan 
               {join} 
                WHERE status_poz.Имя NOT IN ("Завершена","На удаление") {postfix}; 
                """
    elif poki == 1:
        custom_request_c = f"""SELECT 
                пл_оуп.№проекта AS "Номер проекта", 
                пл_оуп.№ERP AS "Номер заявки", 
                plan.Позиция AS "Позиция", 
                plan.Примечание as 'Примечание_ПДО',
                пл_осил.Примечание as "ПДО_Заявки_на_закуп",
                plan.Дата_внесения as "Дата_внесения",
                пл_оуп.Количество AS "Количество", 
                napravlenie.name AS "Направление", 
                napravlenie.alias AS "alias", 
                status_poz.Имя AS "Статус", 
                plan.Фдата_получения_КД AS "Кд", 
                пл_сбтк.Нчас_сбтк AS "Нормо-час сб", 
                plan.МК AS "Маршрутки", 
                пл_рскр.ПДата_нач_рскр || "/" || пл_рскр.ПДата_зав_рскр AS "Раскрой", 
                пл_сбтк.ПДата_нач_сбтк  || "/" || пл_сбтк.ПДата_зав_сбтк  AS "Сборка", 
                пл_упквк.ПДата_нач_упквк   || "/" || пл_упквк.ПДата_зав_упквк  AS "Упаковка", 
                plan.Пдата_нач_вспом   || "/" || plan.Пдата_зав_вспом  AS "Всп", 
                "`" AS "Сумм_н`Сумм_к",
                 пл_оуп.Дата_отгрузки_ПУ AS "Дата_отгрузки_ПУ",
                 пл_оуп.Номенклатура_ЕРП AS "Номенклатура_ЕРП",
                 пл_сбтк.Примечание_сбтк as "Примечание_сб",
                 пл_рскр.Примечание_рскр as "Примечание_рскр",
                 пл_оснтк.Примечание_оснтк as "Примечание_оснтк",
                 пл_швк.Примечание_швк as "Примечание_швк",
                 пл_нбвк.Примечание_нбвк as "Примечание_нбвк",
                 пл_упквк.Примечание_упквк as "Примечание_упаковка",
                 "" as "Прогноз_дата_зав_сб",
                 пл_сббси.Примечание_сббси as "Примечание сббси",
                 napravl_deyat.Псевдоним 
                 FROM plan 
                LEFT JOIN napravl_deyat ON napravl_deyat.Пномер = plan.Направление_деятельности  
                LEFT JOIN napravlenie ON napravlenie.Пномер = napravl_deyat.Направление
                LEFT JOIN status_poz ON status_poz.Пномер = plan.Статус 
                LEFT JOIN пл_осил ON пл_осил.НомПл = plan.Пномер 
                LEFT JOIN пл_оуп ON пл_оуп.НомПл = plan.Пномер 
                LEFT JOIN пл_сббси ON пл_сббси.НомПл = plan.Пномер 
                LEFT JOIN пл_рскр ON пл_рскр.НомПл = plan.Пномер 
                LEFT JOIN пл_оснтк ON пл_оснтк.НомПл = plan.Пномер 
                LEFT JOIN пл_швк ON пл_швк.НомПл = plan.Пномер 
                LEFT JOIN пл_нбвк ON пл_нбвк.НомПл = plan.Пномер 
                LEFT JOIN пл_сбтк ON пл_сбтк.НомПл = plan.Пномер 
                LEFT JOIN пл_упквк ON пл_упквк.НомПл = plan.Пномер 
                WHERE status_poz.Имя NOT IN ("Завершена","На удаление") {postfix}; 
                """
    else:
        return []

    list_table = CSQ.custom_request_c(db_kplan,custom_request_c,rez_dict=True)

    #====================================changes


    dict_first_day_py = dict() #calc_changes_plans()

    # ================================
    custom_request_c = f'''SELECT * FROM napravlenie WHERE val > 0 {postfix_2}'''
    list_d_napr = CSQ.custom_request_c(db_kplan, custom_request_c, rez_dict=True)

    # dict_napr = {_['alias']:[hat_c].copy() for _ in list_d_napr}
    dict_napr = {_['alias']: [] for _ in list_d_napr}

    for i in range(len(list_table)):
        add_line(dict_napr[list_table[i]['alias']], list_table[i])
    for name, napr in dict_napr.items():
        lst = F.list_of_dicts_to_list_of_lists(napr)
        tbl_ = F.sort_by_column_c(lst,'Текущая плановая дата зав. сборки', date_time=True,date_format="%d.%m.%Y")
        tbl_ = check_late_dates(tbl_)
        dict_napr[name]=tbl_
    return dict_napr

def load_change_projects(poki):

    list_table_etap = F.open_file_c(r'O:\Журналы и графики\Ведомости для передачи\Sroki_etapov.txt', False, "|")
    list_table_smena = F.open_file_c(r'O:\Журналы и графики\Ведомости для передачи\Изменение сроков сб.txt', False, "|")
    rez = [["Дата записи","Номер проекта","Номер заявки","Было","Стало","Разница,дней","Примечание",'Вид']]
    for i in range(len(list_table_smena)-1,0,-1):
        item = list_table_smena[i]
        np = item[1]
        py = item[2]

        for etap_row in list_table_etap:
            if etap_row[0] == np and etap_row[1] == py and etap_row[3] in ['к производству','подготовка','резерв','завершен']:
                if item[5] != '-'and item[5] != 'новый':
                    item[2] = clear_py(item[2])
                    item.append(etap_row[2])
                    d1 = F.strtodate(item[3],"%d.%m.%Y")
                    d2 = F.strtodate(item[4], "%d.%m.%Y")
                    item[5] = (d2-d1).days
                    rez.append(item)
                break


    return rez


app = Flask(__name__)


@app.route("/")
@app.route("/index")
def root():
    print(url_for('root'))
    return render_template('index.html', title=dict_info_ind['title'], o_nas=dict_info_ind['o_nas'],
                           opportunity=dict_info_ind['opportunity'], documents=dict_info_ind['documents'],
                           fun_msg=dict_info_ind['fun_msg'], divisions=divisions, media=dict_info_ind['media'],
                           leaderships=leaderships)


@app.route("/elements")
def elements():
    # table_pr_proj = load_pr_proj()
    return render_template(
        'elements.html',
        title=dict_info_elem['title'],
        leaderships=leaderships,
        divisions=divisions,
        list_ways=list_ways,
        INSTRUMENTS_MENU=INSTRUMENTS_MENU
    )

@app.route("/projects")
def projects():
    print(url_for('projects'))




    custom_request_c = f'''SELECT * FROM napravl_deyat'''
    list_d_napr = CSQ.custom_request_c(db_kplan, custom_request_c, rez_dict=True)
    dict_napr_d = dict()
    for item in list_d_napr:
        clr = f"rgb({item['Цвет'].replace(';',', ')})"
        dict_napr_d[item['Псевдоним']] = clr

    dict_companies = F.deploy_dict_c(CSQ.custom_request_c(r'SRV:Naryad.db\\Naryad.db' ,f'''SELECT Код,
       Имя,
       Примечание,
       Организация_Key,
       poki,
       letter,
       doc_prefix,
       ИспПроверкуВнесенияТрудозатрат,
       ИспПроверкуТехартыВнесениеВидаИВесаТО,
       РодительВидаРабот,
       ИспользоватьФильтрМКПоплану,
       prefix_projects_localnet_path,
       projects_localnet_path,
       УИД_ЕРП_договора_виртуального_поставщика,
       УИД_ЕРП_Отдел_снабжения,
       evaluation_department_podrazdel_for_reports,
       view_on_site
  FROM places
  WHERE view_on_site = 1
''',rez_dict=True), 'poki')
    grafics_pad_mosh = []
    comp_projects = {}
    today = datetime.date.fromisoformat(F.now("%Y-%m-%d"))
    for poki, company in dict_companies.items():
        graf_pad_mosh = GRAF.graf_html(poki, today=today)
        graf = generate_html(graf_pad_mosh)
        grafics_pad_mosh.append( {'name': company['Имя'],
                                  'poki': poki,
            'graf': graf})

        projects = load_projects(poki)
        comp_projects[(company['Имя'], poki)] = projects
        #changes = load_change_projects(poki)

    dict_colors_states =F.deploy_dict_c(CSQ.custom_request_c(db_kplan,f"""SELECT Имя, color FROM status_poz""",rez_dict=True),'Имя')
    for k in dict_colors_states:
        dict_colors_states[k] = f' rgb({dict_colors_states[k].split(";")[0]}, {dict_colors_states[k].split(";")[1]}, {dict_colors_states[k].split(";")[2]})'
    submenu = [
        {'id': 'start', 'name': 'В начало'},
        {'id': 'graf-0', 'name': 'Графики Пауэрз'},
        {'id': 'proj-0', 'name': 'Проекты Пауэрз'},
        {'id': 'graf-1', 'name': 'Графики Келаст'},
        {'id': 'proj-1', 'name': 'Проекты Келаст'},
    ]
    return render_template('projects.html', title=dict_info_elem['title'],
                           comp_projects=comp_projects,
                           submenu=submenu,
                           changes=[],
                           date_now = F.now("%H:%M %d.%m.%Y"),grafics_pad_mosh = grafics_pad_mosh,dict_colors_states =dict_colors_states,dict_napr_d = dict_napr_d)


@app.route("/projects/<way>", methods = ["POST","GET"])
def way(way):
    print(url_for('way', way =way))
    if request.method == 'POST':
        print(request.form)
    return render_template("way.html", title = way, list_projects = [_ for _ in list_projects if _['way'] == way])


@app.route("/projects/<way>/<proj>")
def info(way,proj):
    print(url_for('info', way = way, proj = proj))
    return f'Проект инфо {way}, {proj}'


@app.route("/reporting")
def reporting():
    print(url_for('reporting'))
    print(get_pictures_type(is_html=False))
    return render_template('reporting.html', title='Отчетность', report_cards=get_pictures_type(is_html=False))

@app.route("/report/<int:page_id>")
def report_page(page_id):
    pictures_di = get_pictures_type(is_html=True)
    return render_template(f'temp_html/{pictures_di[page_id]}')


@app.route('/download/projects/xlsx/')
def download_list_projects():
    from project_writer import ProjectWriter
    poki = int(request.args.get('poki'))
    projects = load_projects(poki)
    pw_obj = ProjectWriter(data=projects)
    filename = pw_obj.build()
    if not filename or not os.path.exists(filename):
        print('[/download/projects/xlsx/]Некорректный путь файла')
        return redirect(url_for('projects'))
    return send_file(filename, download_name='projects.xlsx')

@app.route("/remark_journal", methods = ["POST","GET"])
def remark_journal():
    print(url_for('remark_journal'))
    if request.method == 'POST':
        start_date = request.form.get('start_date')
        stop_date = request.form.get('stop_date')
        check_start = datetime.datetime.strptime(start_date, '%Y-%m-%d')
        check_stop = datetime.datetime.strptime(stop_date, '%Y-%m-%d')
        if check_start > check_stop:
            return render_template('remark_journal.html', title='Журнал замечаний', is_error=True)
        if not stop_date or not start_date:
            return render_template('remark_journal.html', title='Журнал замечаний', is_error=True)
        rmk = Remark(start=start_date, stop=stop_date)
        div_labels, div_values = rmk.get_result_labels_values()
        vp_labels, vp_values = rmk.get_result_labels_values(is_kod_vp=True)
        kod_labels, kod_values = rmk.get_result_labels_values(is_kod_zamech=True)
        full_remarks = rmk.get_result_labels_values(is_full=True)
        return render_template('remark_journal.html', title='Журнал замечаний', div_labels=div_labels, div_values=div_values, vp_labels=vp_labels, vp_values=vp_values, kod_labels=kod_labels, kod_values=kod_values, full_remark=full_remarks)
    else:
        return render_template('remark_journal.html', title='Журнал замечаний')

@app.route('/table_reports', methods = ["POST","GET"])
def table_reports():
    print(url_for('table_reports'))
    header = 'Табличные отчеты'
    all_reports = [
        'Исполнение плана месяца'
    ]  # list(settings.dict_sort_c_report_c.keys())
    # all_depatments ={}# {name:key for key, name  in DEPATMENTS}
    # depatments_li = list(all_depatments.keys())
    dir_z = r'Z:\Data\viewer'
    dict_files = {_.replace('isp_month_','').replace('.pickle','') :[dir_z + F.sep() + _, dir_z + F.sep() + 'tbl_color_' +_, ] for _ in F.list_of_files_c(dir_z)[0][2] if ('isp_month' in _ and '.pickle' in _ and 'tbl_color' not in _)}
    all_month = list(dict_files.keys())
    if request.method == 'POST':
        report = request.form.get('reports')
        selected_month = request.form.get('sel_month')


        if not selected_month or selected_month == '' or not report or report == '':  # not stop_date or not start_date or not
            return render_template('tables_.html', title=header, is_error=True, all_reports=all_reports,all_month=all_month)
        file = dict_files[selected_month][0]
        _, filename = os.path.split(file)
        filename = filename.replace('.pickle', '.xlsx')
        file_data = F.load_file_pickle(file)
        for i in range(len(file_data)):
            for k,v in file_data[i].items():
                file_data[i][k] = str(v)

        table = F.list_of_dicts_to_list_of_lists(file_data)
        tbl_color = F.load_file_pickle(dict_files[selected_month][1])
        return render_template('tables_.html', all_reports=all_reports, table=table, all_month=all_month,tbl_color=tbl_color, filename=filename)
    else:
        return render_template('tables_.html', title=header, all_reports=all_reports, all_month=all_month)


@app.route('/download_report', methods = ["POST"])
def download_report():
    filename = request.form.get('filename')
    return send_file(
        os.path.normpath(f'Z:/Data/viewer/{filename}'),
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")



if __name__ == "__main__":
    app.config['TEMPLATES_AUTO_RELOAD'] = True

    # if app.config['TEMPLATES_AUTO_RELOAD']:
    #     p = Thread(target=start_daemon_thread, args=(settings.TIME_CHECK_HTML,), daemon=True)
    #     p.start()
    if socket.gethostname() == "POW18-08": # для локальных werkzeug
        app.run(debug=True, host='192.168.17.140', port=20000)  # a.a.fedorov
    elif socket.gethostname() == "POW18-15": # для локальных werkzeug
        app.run(debug=False, host='192.168.14.71', port=20001)#a.belyakov
    else: # для прода waitres
        from waitress import serve
        import logging
        logging.basicConfig(level=logging.INFO)
        serve(app, host='mesinfo.powerz.ru', port=20000, _quiet=False, threads=4)  # SRVmes 'http://mesinfo.powerz.ru:20000/'
        print('mesinfo.powerz.ru')

