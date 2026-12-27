from __future__ import annotations

import dataclasses
import logging
import datetime
import pathlib
import pprint
import re
from enum import IntEnum, StrEnum  # 19.06.2026
import random
import asyncio
import typing
from itertools import accumulate
from collections import defaultdict, OrderedDict
import project_cust_38.Cust_odata_erp as ODAT
import project_cust_38.Cust_Functions as F
import os
import project_cust_38.Cust_SQLite as CSQ
from PyQt5 import QtWidgets, QtGui, QtCore
import sys
import project_cust_38.Cust_Qt as CQT
import hashlib
from project_cust_38 import Cust_config as CFG
import project_cust_38.Cust_Excel as CEX
import project_cust_38.Cust_virbotka as VIR
import project_cust_38.xml_v_drevo as XML
import project_cust_38.report_ci as report_ci
import project_cust_38.Cust_docs as CDOCS
import project_cust_38.Cust_storage as CSTORE
from project_cust_38 import Cust_progressBar as CPB
import copy
from datetime import timedelta, date, time
from dateutil.relativedelta import relativedelta
import subprocess
import winreg
import project_cust_38.api_erp_commands as APIERP
import project_cust_38.Cust_emoji as CEMOJ
import project_cust_38.border_painter as BORDERP
import project_cust_38.sub_mes.access_mngr.main_mngr as ACCSSMNGR
import project_cust_38.sub_mes.discussions.main_discuss as DISCUSS
from functools import partial

try:
    from project_cust_38.Сust_prod_calendar import ProdCalendar
except:
    print(f'isdayoff err import')
try:
    import project_cust_38.Erp_connector_plan as ERP
    import project_cust_38.Cust_b24 as CB24
    from project_cust_38 import Cust_xl_formul as CXLF
except:
    print(f'Erp_connector_plan err import')
    print(f'Cust_b24 err import')
    pass
import project_cust_38.operacii as operacii
from project_cust_38.sub_mes.manual_mngr.manual_mngr import CentralWindow as MNL
from project_cust_38.Cust_dict_packs import Packs as DPACKS
# exclude import calculate_vo 11.11.25
CFG_prj = CFG.Config.project
FOLDER_CLOSED = f'{CEMOJ.EmojiMain.ДокументыДанные.folder_closed.symbol}{CEMOJ.EmojiMain.ДокументыДанные.plus_circled.symbol}'
FOLDER_OPEN = f'{CEMOJ.EmojiMain.ДокументыДанные.folder.symbol}{CEMOJ.EmojiMain.ДокументыДанные.minus_circled.symbol}'
DOC_EMOJI = f'    {CEMOJ.EmojiMain.ДокументыДанные.document.symbol}'


def send_err_msg_dev_chat(base_msg: str = '', tbl_info: list[dict] | None = None):
    template = CB24.MessageBuilder(base_msg)
    if tbl_info:
        template.add_table(tbl_info)
    template.add_delimiter()
    template.send_by_chat_id('chat103927')


def is_user_profession(prof_name: str, dict_employee: dict = None) -> bool:  # 09.02.2026
    if dict_employee is None:
        dict_employee = dict_emploee_full(CFG.Config.project.db_users)
    user = F.user_full_namre()
    if user not in dict_employee:
        return False
    prof = dict_employee[user]['Должность']
    return prof == prof_name


def get_dict_worker_breaks(user_phys_ref: str, grouped_by_period: bool = False):  # 27.04.2026
    query_schedules = f"""
                      SELECT employee_phys_ref, period, schedule, error_margin
                      FROM schedule_break
                      WHERE employee_phys_ref = {user_phys_ref!r}
                      """

    result = CSQ.custom_request_c(
        CFG.Config.project.db_users,
        query_schedules,
        rez_dict=True
    )
    if isinstance(result, list) and grouped_by_period:
        return F.deploy_dict_c(result, 'period')
    return result


@CQT.onerror
def recalc_naryad(pk_naryad: int, fio: str = None):  # 30.04.2026
    result = get_start_stop_journal_pairs(
        num_naryad=pk_naryad,
        ex_fio=fio,
    )
    dict_dolgn_etap = dict_empl = dict_opers = None
    dict_employee = dict_emploee_full(CFG.Config.project.db_users)
    db_nar = CFG.Config.project.db_naryad
    for idx, pair in enumerate(result):
        print(f'{idx}/{len(result)}')
        num_nar = pair['Номер_наряда']
        name = CSQ.custom_request_c(
            CFG.Config.project.db_naryad,
            f'SELECT коды_веплана_для_наряда.name FROM naryad INNER JOIN коды_веплана_для_наряда ON коды_веплана_для_наряда.code = naryad."Внеплан" WHERE naryad.Пномер = {num_nar}',
            one_column=True,
            one=True,
            hat_c=False
        )
        is_idle = name != 'Плановая'
        journal = Jurnal_nar(
            db_nar=CFG.Config.project.db_naryad,
            nom_nar=pair['Номер_наряда'],
            user=pair['ФИО']
        )
        journal.set_selected_fragment(pair['start_pnomer'])
        journal.calc_and_set_poditog(
            state=pair['end_status'],
            now=pair['end_dt'],
            is_idle=is_idle
        )
        if pair['end_status'] == 'Завершен':
            journal.calc_and_fill_nar_by_zaversh(dict_employee, '')
            nar_obj = Naryads(pair['Номер_наряда'], db_nar, dict_dolgn_etap=dict_dolgn_etap,
                              dict_empl=dict_empl, dict_opers=dict_opers)
            if nar_obj.АвтоПодтвержд:
                auto_podtv(pair['ФИО'], nar_obj)

            dict_dolgn_etap = nar_obj.dict_dolgn_etap
            dict_empl = nar_obj.dict_empl
            dict_opers = nar_obj.dict_opers


class _MiniManager():
    def __init__(self):
        pass

    @property
    def as_dict(self) -> dict[int, Result_state]:
        if not getattr(self, '_child_class', False):
            raise AttributeError(f'В классе не указано свойство _child_class')
        if not getattr(self, '_dict_states', False):
            rez = dict()
            for it in F.get_all_attrs_with_properties(self.__class__).values():
                if isinstance(it, self._child_class):
                    rez[it.id] = it
            self._dict_states = rez
        return self._dict_states


class _ImportDb():

    def parce_row_dict(self, item: dict, silent: bool = False,declared_only:bool = False):
        attrs = F.get_all_attrs_with_properties(self, include_private=True)
        for key, val in item.items():
            fix_key = str(key).replace(".", "_")
            if fix_key not in attrs:
                if declared_only:
                    continue
                if not silent:
                    print(f'class {self.__class__.__name__} ImportDbRow attr not declared :{fix_key}')

            exec(f'self.{fix_key} = val')

    def __repr__(self):
        return (f"{', '.join([f'"{k}" : {v if F.is_numeric(v) else f'"{v}"'}' for k, v in self.__dict__.items()])}")


class _DbRow(_ImportDb):
    TABLE: str = ''
    PK: str = 'id'
    FIELDS: tuple = ()

    def __init__(self, parent, item: dict | None = None):
        setattr(self, 'parent', parent)
        self._db = self.parent._db
        for field in self.FIELDS:
            setattr(self, field, None)
        if item:
            self.parce_row_dict(item)

    def _data(self) -> list:
        return [getattr(self, f) for f in self.FIELDS if f != self.PK]

    def _fields_without_pk(self) -> list:
        return [f for f in self.FIELDS if f != self.PK]

    def _insert(self):

        fields = ",".join(self._fields_without_pk())
        data = self._data()

        result = CSQ.custom_request_c(
            self._db,
            f"""INSERT INTO {self.TABLE}
            ({fields})
            VALUES ({CSQ.questions_for_mask(data)})
            RETURNING {self.PK}""",
            list_of_lists_c=data,
            rez_dict=True
        )

        if result:
            setattr(self, self.PK, result[0][self.PK])
            return True
        return False

    def update(self):

        fields = ",".join(self._fields_without_pk())
        data = self._data()

        result = CSQ.custom_request_c(
            self._db,
            f"""UPDATE {self.TABLE}
                SET ({fields})
                = ({CSQ.questions_for_mask(data)})
                WHERE {self.PK} = {getattr(self, self.PK)}""",
            list_of_lists_c=data
        )

        return bool(result)

    def save(self):
        if getattr(self, self.PK) is None:
            return self._insert()
        return self.update()

    def delete(self):
        result = CSQ.custom_request_c(
            self._db,
            f"""DELETE FROM {self.TABLE}
                WHERE {self.PK} = {getattr(self, self.PK)}"""
        )
        return bool(result)

    def to_dict(self):
        return {f: getattr(self, f) for f in self.FIELDS}


class _DbTable:
    ROW_CLASS = None
    TABLE = ''

    def __init__(self, db: str):
        self._db: str = db
        self.rows: list = []
        self.load()

    def load(self):
        self.rows = []
        rez = CSQ.custom_request_c(
            self._db,
            f"""SELECT * FROM {self.TABLE}""",
            rez_dict=True
        )
        for item in rez:
            self.rows.append(self.ROW_CLASS(self, item))

    def all(self) -> list:
        return self.rows

    def add(self) -> object:
        obj = self.ROW_CLASS(self, {})
        self.rows.append(obj)
        return obj

    def find(self, id: int):
        for row in self.rows:
            if getattr(row, row.PK) == id:
                return row

    def find_by(self, field: str, value):
        for row in self.rows:
            if getattr(row, field) == value:
                return row

    def delete(self, id: int):
        row = self.find(id)
        if row:
            if row.delete():
                self.rows.remove(row)
                return True
        return False
#======================================Заводские комплекты======================================================



class FactorySet(_ImportDb):
    def __init__(self,it:dict):
        self.id_dse: int = None
        self.dse_count: int = None
        self.id_oper: str = None
        self.id_naryad: int = None
        self.id_factory_set: int = None
        self.parce_row_dict(it,declared_only=True)

class FactoryNaryadsInfo():
    def __init__(self):
        self.dict_naryads:dict[int,FactorySet]=dict()
        self.dict_naryads_reserve:dict[int,FactorySet]=dict()
        self.dse_per_izd: int = 0

        self.free:int=0
        self.sended:int=0
        self.full:bool=False
        self.free_reserve:int=0
        self.sended_reserve:int=0
        self.full_reserve:bool=False

    def recalc(self,dse_per_izd:int):
        self.dse_per_izd = dse_per_izd

        self.sended = sum([_.dse_count for _ in self.dict_naryads.values()])
        self.sended_reserve = sum([_.dse_count for _ in self.dict_naryads_reserve.values()])

        if self.sended == self.dse_per_izd:
            self.full=True
            self.free=0
        else:
            self.full=False
            self.free=self.dse_per_izd-self.sended

        if self.sended_reserve == self.dse_per_izd:
            self.full_reserve=True
            self.free_reserve=0
        else:
            self.full_reserve=False
            self.free_reserve=self.dse_per_izd-self.sended_reserve

    def for_ui(self):
        return '; '.join([f'{x.id_naryad}({x.dse_count})' for x in self.dict_naryads.values()])

    def __repr__(self):
        return (f"FactoryNaryadsInfo(naryads={len(self.dict_naryads)}, "
                f"sended={self.sended}/{self.dse_per_izd}, "
                f"free={self.free}, full={self.full})")
    
class FactorySets:
    DICT_ALIASES = {'id_dse':'_id_dse',
                    'name_dse':"ДСЕ",
                    'id_oper':'Номер\nоперации',
                    'oper_name':'Название\nоперации',
                    'to_select_fsets':'К выбору\nк-тов, шт.',
                    'select_all':'Все',
                    'id_factory_set':'Номер\nкомплекта',
                    'to_select_dse':'Число\nДСЕ',
                    'dse_per_izd':'_dse_per_izd',
                    'alias':'Пользовательское\nимя'
                    }



    def __init__(self,id_mk:int):
        self.id_mk:int=id_mk
        
        if not self.id_mk:
            raise ValueError(f'id_mk is None')
        
        self.dict_naryads:dict = dict()
        self.dict_sets:dict[tuple[int,str],dict[int,dict[int,FactorySet]]]=dict()
        self.dict_sets_reserve:dict[tuple[int,str],dict[int,dict[int,FactorySet]]]=dict()
        self.reserve_cnter:int = 0
        self.factory_user_aliases:dict[int,str] = dict()
        self.res:ResSpec = None
        self._to_add:set[FactorySet] = set()
        self.load()

    def new_reserve_nar_id(self)->int:
        self.reserve_cnter-=1
        if not self.dict_sets_reserve:
            self.dict_sets_reserve = copy.deepcopy(self.dict_sets)
        return self.reserve_cnter

    @property
    def reserve_nar_id(self):
        return self.reserve_cnter

    def dse_per_izd(self,id_dse:int)->int:
        return self.res.get_dse(id_dse).кол_во_инф['кол_во_1_изд_по_структуре']
    
    def get_factory_sets_by_dse_oper(self,id_dse:int,id_oper:str)->dict[int,dict[int,FactorySet]]:
        if (id_dse,id_oper) in self.dict_sets:
            return self.dict_sets[(id_dse,id_oper)]
        return dict()
    
    def reload_user_aliases(self):
        data = CSQ.custom_request_c(CFG_prj.db_naryad, f"""SELECT 
                    * FROM factory_sets_user_aliases 
          
               WHERE factory_sets_user_aliases.mk = {self.id_mk};""",
                                    rez_dict=True)
        self.factory_user_aliases = {k + 1: '' for k in range(self.res.count)}
        for it in data:
            self.factory_user_aliases[it['id_factory_set']] = it['user_factory_set']
            
    def reload_sets(self):
        self.dict_sets = dict()
        data = CSQ.custom_request_c(CFG_prj.db_naryad,f"""SELECT 
            factory_sets.*, naryad."Пномер" as "exist_naryad" FROM factory_sets 
        
        LEFT JOIN naryad ON naryad."Пномер" = factory_sets.id_naryad
        WHERE factory_sets.mk = {self.id_mk};""",
                                    rez_dict=True)
        
        set_to_clear_naryads = set()
        for it in data:
            if it['exist_naryad'] is None:
                set_to_clear_naryads.add(it['id_naryad'])
                continue
            set_o = FactorySet(it)
            key = (set_o.id_dse,set_o.id_oper)
            if key not in self.dict_sets:
                self.dict_sets[(set_o.id_dse,set_o.id_oper)] = dict()
            if set_o.id_factory_set not in self.dict_sets[(set_o.id_dse,set_o.id_oper)]:
                self.dict_sets[(set_o.id_dse,set_o.id_oper)][set_o.id_factory_set] = dict()
            self.dict_sets[key][set_o.id_factory_set][set_o.id_naryad] = set_o

            if set_o.id_naryad not in self.dict_naryads:
                self.dict_naryads[set_o.id_naryad] = dict()
            if set_o.id_factory_set not in self.dict_naryads[set_o.id_naryad]:
                self.dict_naryads[set_o.id_naryad][set_o.id_factory_set] = dict()
            self.dict_naryads[set_o.id_naryad][set_o.id_factory_set][key] = set_o

        if set_to_clear_naryads:
            str_naryads = ', '.join([str(x) for x in set_to_clear_naryads])
            CSQ.custom_request_c(CFG_prj.db_naryad,f"""DELETE FROM factory_sets WHERE id_naryad IN ({str_naryads});""")
            print(f'Удалены не найденные наряды: {str_naryads}')
    
    def _load_res(self):
        self.res = ResSpec(self.id_mk)

    def load(self):
        self._load_res()
        self.reload_user_aliases()
        self.reload_sets()
        pass


    def get_naryad_str(self,id_dse:int,id_oper:str,id_set:int)->int|None:
        if (id_dse,id_oper) not in self.dict_sets:
            return
        naryads = self.dict_sets[(id_dse,id_oper)].get(id_set,None)
        if naryads is None:
            return
        return ';'.join([f'{x.id_naryad}({x.dse_count})' for x in naryads.values()])

    def _get_naryads_data(self,id_dse:int,id_oper:str,id_set:int,reserve:bool=False)->dict[int,FactorySet]|None:
        dict_naryads = self.dict_sets_reserve if reserve else self.dict_sets
        if (id_dse, id_oper) not in dict_naryads:
            return
        naryads = dict_naryads[(id_dse, id_oper)].get(id_set, None)
        return naryads

    def get_naryad(self,id_dse:int,id_oper:str,id_set:int)->FactoryNaryadsInfo:
        naryads = self._get_naryads_data(id_dse,id_oper,id_set)
        naryads_reserve = self._get_naryads_data(id_dse,id_oper,id_set,True)
        naryads_info_o = FactoryNaryadsInfo()
        if naryads:
            naryads_info_o.dict_naryads = naryads
        if naryads_reserve:
            naryads_info_o.dict_naryads_reserve = naryads_reserve
        naryads_info_o.recalc(self.dse_per_izd(id_dse))
        return naryads_info_o
     

    def get_factory_name(self,id_set:int)->str:
        user_alias = self.factory_user_aliases.get(id_set,None)
        if user_alias is None or user_alias == '':
            return  f'ЗК № {id_set}'
        return f'ЗК № {id_set}\n({user_alias})'

    def template_select_aliases(self)->tuple[list[dict],dict]:
        DICT_ALIASES = copy.deepcopy(self.DICT_ALIASES)
        list_tbl = [{'id_factory_set':k,'alias':v if v else ''} for k,v in self.factory_user_aliases.items()]
        return list_tbl,DICT_ALIASES
    
    def set_new_factory_set_user_aliases(self,dict_zk_alias:dict[int,str])->bool:
        for k,v in dict_zk_alias.items():
            v = CSQ.sanitize_sql_input(v)
            rez =CSQ.custom_request_c(CFG_prj.db_naryad,
                f"""INSERT INTO factory_sets_user_aliases (mk, id_factory_set, user_factory_set)
                VALUES (?, ?, ?)
                ON CONFLICT(mk, id_factory_set) DO UPDATE SET
                    mk = excluded.mk,
                    id_factory_set = excluded.id_factory_set,
                    user_factory_set = excluded.user_factory_set;""",list_of_lists_c=[[self.id_mk,k,v]])
            if not rez:
                return False
        return True

        
    def template_technical(self)->list[dict]:
        list_rezult,list_data,DICT_ALIASES = self._template_base(include_reserve=True)

        return list_data


    def template_show(self)->tuple[list[dict],list[dict],dict]:
        to_remove_fields = {'select_all','to_select_dse'}
        list_rezult, list_data, DICT_ALIASES = self._template_base(include_reserve=True)
        [[_.pop(f) for f in to_remove_fields] for _ in list_rezult]
        [[_.pop(f) for f in to_remove_fields] for _ in list_data]
        
        return list_rezult, list_data, DICT_ALIASES

    def _template_base(self,include_reserve:bool=False):
        DICT_ALIASES = copy.deepcopy(self.DICT_ALIASES)
        list_rezult = []
        list_data = []
        for dse in self.res.data:
            id_dse = dse.Номерпп
            name_dse = dse.full_name
            for oper in dse.Операции:
                id_oper = oper.Опер_номер
                oper_name = oper.Опер_наименование


                tmp_row = {'id_dse': id_dse, 'name_dse': name_dse, 'id_oper': id_oper, 'oper_name': oper_name,
                           'to_select_fsets': None, 'to_select_dse': None,
                           'select_all': CEMOJ.ДокументыДанные.revers.symbol}
                tmp_row_data = {'id_dse': id_dse, 'name_dse': name_dse, 'id_oper': id_oper, 'oper_name': oper_name,
                                'to_select_fsets': None, 'to_select_dse': None,
                                'select_all': CEMOJ.ДокументыДанные.revers.symbol}
                to_select = copy.copy(self.res.count)
                for i in range(self.res.count):
                    id_set = i + 1
                    naryad_info = self.get_naryad(id_dse, id_oper, id_set)
                    naryad_str = naryad_info.for_ui()
                    tmp_row[str(id_set)] = naryad_str if naryad_info.dict_naryads else ''
                    tmp_row_data[str(id_set)] = naryad_info
                    to_select -= 1 if naryad_info.full else 0
                    DICT_ALIASES[str(id_set)] = self.get_factory_name(id_set)
                tmp_row['to_select_fsets'] = to_select
                tmp_row_data['to_select_fsets'] = to_select
                list_rezult.append(tmp_row)
                list_data.append(tmp_row_data)
        return list_rezult,list_data,DICT_ALIASES


    def template_select(self)->tuple[list[dict],list[dict],dict]:
        return self._template_base()

    def _is_extists(self,set_o:FactorySet)->bool|FactorySet:
        dict_naryads =self.get_factory_sets_by_dse_oper(set_o.id_dse,set_o.id_oper)
        if not dict_naryads:
            return False
        if not set_o.id_naryad in dict_naryads:
            return False
        return dict_naryads[set_o.id_naryad]


    def add_new(self,id_dse: int,
                    id_oper: str,
                    dse_count: int,
                    id_naryad: int,
                    id_factory_set: int,):
        set_o = FactorySet(
            dict()
        )
        set_o.id_dse = id_dse
        set_o.id_oper = id_oper
        set_o.dse_count = dse_count
        set_o.id_naryad = id_naryad
        set_o.id_factory_set = id_factory_set
        if not self._is_extists(set_o):
            self._to_add.add(set_o)

    def _reserve_free_set(self,id_dse, id_oper, id_factory_set:int,count_dse:int):#резервируем номер ЗК чтобы не посчитать его в свободных больше одного раза
        
        
        if (id_dse,id_oper) not in self.dict_sets_reserve:
            self.dict_sets_reserve[(id_dse,id_oper)] = dict()
        if id_factory_set not in self.dict_sets_reserve[(id_dse,id_oper)]:
            self.dict_sets_reserve[(id_dse,id_oper)][id_factory_set] = dict()

        reserve_set = FactorySet(dict())
        reserve_set.id_dse = id_dse
        reserve_set.id_oper = id_oper
        reserve_set.id_naryad = self.reserve_nar_id
        reserve_set.dse_count = count_dse
        reserve_set.id_factory_set = id_factory_set

        self.dict_sets_reserve[(id_dse, id_oper)][id_factory_set][self.reserve_nar_id] = reserve_set

    def _get_and_reserve_free_set(self,id_dse: int, id_oper: str,dse_count:int)->list[dict]:

        class SimpClsTechnical(F._SimpMeta):
            id_dse: int
            id_oper: str
            oper_name: str
            to_select_fsets: int
        list_reserved = []
        table = [SimpClsTechnical._from_dict(_) for _ in self.template_technical()]
        dse_counter = copy.copy(dse_count)
        for row in table:
            if row.id_dse == id_dse and row.id_oper == id_oper:
                for k in row.__dict__.keys():
                    if dse_counter == 0:
                        return list_reserved
                    if not F.is_numeric(k):
                        continue
                    v:FactoryNaryadsInfo = getattr(row,k)
                    id_set = int(k)
                    if not v.full_reserve:
                        to_reserve = v.free_reserve if v.free_reserve < dse_counter else dse_counter
                        self._reserve_free_set(id_dse, id_oper, id_set,to_reserve)
                        dict_free_set = {'id_set':id_set,'count':to_reserve}
                        list_reserved.append(dict_free_set)
                        dse_counter-=to_reserve
                return list_reserved

    def add_new_by_step(self,id_dse: int,
                    id_oper: str,
                    dse_count: str,
                    id_naryad: int,)->bool:
        self.new_reserve_nar_id()
        list_free_sets_id = self._get_and_reserve_free_set(id_dse,id_oper,dse_count)
        for dict_free_set in list_free_sets_id:
            self.add_new(id_dse, id_oper, dict_free_set['count'], id_naryad, dict_free_set['id_set'])#TODO
        return True



    def save_new(self)->bool:
        data_add = []
        if not self._to_add:
            return True
        for set_o in self._to_add:
            data_add.append([self.id_mk, set_o.id_dse, set_o.id_oper,  set_o.id_naryad, set_o.dse_count, set_o.id_factory_set])
        text = f"""
        INSERT INTO factory_sets (mk, id_dse, id_oper, id_naryad, dse_count, id_factory_set)
                          VALUES ({CSQ.questions_for_mask(data_add[0])})
        """
        CSQ.custom_request_c(CFG_prj.db_naryad,text,list_of_lists_c=data_add)
        self._to_add = set()
        self.dict_sets_reserve = dict()
        self.reserve_cnter = 0
        return True

#======================================Заводские комплекты======================================================
#========================================RELATIONS===============================================================

class SimpClsRelation_kpl(F._SimpMeta):
    id: int
    parent_kpl: int
    child_kpl: int
    client_order_child_ref:str
    etap_id:int

class SimpClsRelations_zk(F._SimpMeta):
    id: int
    parent_ref: str
    child_ref: str
    parent_name: str
    child_name: str


class ZkRelations():
    EMO_CHILD = '└─'
    EMO_PARENT = '⊞┐'
    EMO_CURRENT = '🔹'
    EMO_NOT_SELECTED = CEMOJ.СтатусыПроизводства.alert.symbol
    EMO_TAB = '    '

    DICT_ALIASES = {
        "parent_name": "ЗаказКлиентаЗаказчика",
        "parent_ref": "_parent_ref",
        "СделкаЗаказчика": "СделкаЗаказчика",
        "child_name": "ЗаказКлиента",
        "child_ref": "_child_ref",
        "Сделка": "Сделка",
        "relate_kpl": "Cвязанный КПЛ",
        "etap": "Процесс в этап",
        "client_order_ref": "_client_order_ref",
        
    }
    
    def __init__(self):
        self.dict_zk_parents:dict[int,list[SimpClsRelation_row]] = dict()
        self.dict_zk_childs:dict[int,SimpClsRelation_row] = dict()
        self.dict_kpl_parents:dict[int,list[SimpClsRelation_kpl]] = dict()
        self.dict_kpl_childs:dict[int,SimpClsRelation_kpl] = dict()
        self.current_kpl:int|None = None
        self.current_zk_ref:str|None = None

    @property
    def has_zk(self)->bool:
        if self.current_zk_ref is not None:
            return True
        return False

    def set_current_kpl(self,curent_kpl:int|None=None):
        self.current_kpl = curent_kpl
        self.current_zk_ref = None
        if self.current_kpl is not None:
            self.current_zk_ref = CSQ.custom_request_c(CFG_prj.db_kplan,
                                                       f"""SELECT знпр.client_order_Key FROM знпр
            INNER JOIN "пл_оуп" ON "знпр".s_num == "пл_оуп"."Пномер_ЗП" WHERE "пл_оуп".НомПл = {self.current_kpl}""",
                                 one_column=True,one=True,hat_c=False)

    def ______________KPL_MANAGE_______________(self):pass

    def set_child_etap(self, child_kpl:int,etap:int)->bool:

        if self.current_kpl in self.dict_kpl_parents and child_kpl in self.dict_kpl_childs:
            rez = CSQ.custom_request_c(CFG_prj.db_kplan, f"""UPDATE kpl_relations SET etap_id = ? 
            WHERE parent_kpl = ? AND child_kpl = ?""", list_of_lists_c=[[etap,self.current_kpl,child_kpl]])
        else:
            rez =CSQ.custom_request_c(CFG_prj.db_kplan,
               f"""INSERT INTO kpl_relations (parent_kpl,child_kpl,etap_id) VALUES (?,?,?)
                """,list_of_lists_c=[[self.current_kpl,child_kpl,etap]])
        if not rez:
            return False
        self._reload_kpl_relations()
        return True

    def set_child_kpl(self,child_kpl:int)->bool:
        rez =CSQ.custom_request_c(CFG_prj.db_kplan,
           f"INSERT INTO kpl_relations (parent_kpl,child_kpl) VALUES (?,?)",list_of_lists_c=[[self.current_kpl,child_kpl]])
        if not rez:
            return False
        self._reload_kpl_relations()
        return True


    def template_not_selected_relate_kpl(self,ref_zk_child:str)->tuple[list[dict],list[dict],dict]:
        data_child_kpl = CSQ.custom_request_c(CFG_prj.db_kplan,f"""
                SELECT "пл_оуп"."НомПл" as "КПЛ", "знпр"."№ERP" as  "ЗП","знпр"."№проекта" as  "Проект",  
                "пл_оуп"."Номенклатура_ЕРП", 
                plan."Позиция", 
                "пл_оуп"."Количество", "пл_оуп"."Примечание"  FROM "пл_оуп" 
                 INNER JOIN plan ON plan."Пномер" == "пл_оуп"."НомПл"
                 INNER JOIN "знпр" ON "знпр".s_num == "пл_оуп"."Пномер_ЗП"
                 WHERE "знпр".client_order_Key == '{ref_zk_child}'
                """,rez_dict=True)
        data_free_child_kpl = [_ for _ in data_child_kpl if _["КПЛ"] not in self.dict_kpl_childs.keys()]

        return data_free_child_kpl,data_free_child_kpl,self.DICT_ALIASES

    def ______________LOAD_MANAGE_______________(self):pass


    def _sync(self):
        wet_req_text = f"""
                            ВЫБРАТЬ
                                ПРЕДСТАВЛЕНИЕ(ЗаказКлиентаЗаказчика.Ссылка) КАК parent_name,
                                ПРЕДСТАВЛЕНИЕ(УНИКАЛЬНЫЙИДЕНТИФИКАТОР(ЗаказКлиентаЗаказчика.Ссылка)) КАК parent_ref,
                                ПРЕДСТАВЛЕНИЕ(ЗаказКлиента.Ссылка) КАК child_name,
                                ПРЕДСТАВЛЕНИЕ(УНИКАЛЬНЫЙИДЕНТИФИКАТОР(ЗаказКлиента.Ссылка)) КАК child_ref
                            ИЗ
                                Документ.ЗаказКлиента КАК ЗаказКлиентаЗаказчика
                                    ВНУТРЕННЕЕ СОЕДИНЕНИЕ Документ.ЗаказКлиента КАК ЗаказКлиента
                                    ПО (ЗаказКлиента.MES_СделкаЗаказчика = ЗаказКлиентаЗаказчика.Сделка)
                            ГДЕ
                                НЕ ЗаказКлиентаЗаказчика.Статус = ЗНАЧЕНИЕ(Перечисление.СтатусыЗаказовКлиентов.Закрыт) и
                                НЕ ЗаказКлиента.MES_СделкаЗаказчика = ЗНАЧЕНИЕ(Справочник.СделкиСКлиентами.ПустаяСсылка)
                        """
        key, data_rez = APIERP.get_wet_request(wet_req_text, lazy_method_huours=1)
        if key != 200:
            CQT.msgbox(f'Ошибка получения данных fill_relations код ({key}) из ERP')
            return

        self._check_upd_db(data_rez['data'])


    def get_data_mes(self,set_parents:None|set[str]=None):
        where = ''
        lazy_method_hours = 0.5
        if set_parents:
            where = f""" WHERE parent_ref in ({CSQ.prepare_list_to_tuple(set_parents)})"""
            lazy_method_hours = 0
        data_mes = CSQ.custom_request_c(CFG_prj.db_kplan, f"""SELECT 
                            id,
                    parent_ref,
                    child_ref,
                    parent_name,
                    child_name
                    FROM zk_relations{where};
                    """, rez_dict=True,lazy_method_hours=lazy_method_hours)
        return data_mes

    def _reload_kpl_relations(self):
        data_rel = CSQ.custom_request_c(CFG_prj.db_kplan, f"""SELECT 
        kpl_relations.*, "знпр".client_order_Key as client_order_child_ref FROM kpl_relations
        INNER JOIN "пл_оуп" ON "пл_оуп"."НомПл" = kpl_relations.child_kpl
        INNER JOIN "знпр" ON "знпр".s_num = "пл_оуп"."Пномер_ЗП"
        ;""",rez_dict=True)
        data_rel_o = [SimpClsRelation_kpl._from_dict(_) for _ in data_rel]
        self.dict_kpl_parents = F.grouping_list_dicts(data_rel_o, 'parent_kpl')
        self.dict_kpl_childs = F.deploy_dict_c(data_rel_o, 'child_kpl')
        pass


    def load_mes(self):
        self._reload_kpl_relations()
        data_mes = self.get_data_mes()
        data_mes_o = [SimpClsRelations_zk._from_dict(_) for _ in data_mes]
        self.dict_zk_parents = F.grouping_list_dicts(data_mes_o, 'parent_ref')
        self.dict_zk_childs = F.deploy_dict_c(data_mes_o, 'child_ref')
        pass

    def load(self,sync:bool = False):
        if sync:
            self._sync()
        self.load_mes()


    def _check_upd_db(self,_raw_zk_erp:list[dict]):

        set_parents = set([_['parent_ref'] for _ in _raw_zk_erp])
        data_mes = self.get_data_mes(set_parents)

        if len(_raw_zk_erp) == len(data_mes):
            return

        CSQ.custom_request_c(CFG_prj.db_kplan, f"""DELETE FROM zk_relations WHERE 
            parent_ref in ({CSQ.prepare_list_to_tuple(set_parents)});"""
                    )

        data_to_add = [[_['parent_ref'],
                        _['child_ref'],
                        _['parent_name'],
                        _['child_name']] for _ in  _raw_zk_erp]
        if data_to_add:
            CSQ.custom_request_c(CFG_prj.db_kplan, f"""INSERT INTO zk_relations (parent_ref,
                child_ref,
                parent_name,
                child_name) VALUES ({CSQ.questions_for_mask(data_to_add[0])});""",
                        list_of_lists_c=data_to_add)


    def is_parent(self,ref:str)->bool:
        return ref in self.dict_zk_parents.keys()

    def is_child(self,ref:str)->bool:
        return ref in self.dict_zk_childs.keys()

    def get_childs_kpl(self,kpl)->list[SimpClsRelation_kpl]|None:
        if kpl in self.dict_kpl_parents:
            return self.dict_kpl_parents[kpl]

    def get_parent_kpl(self,kpl)->SimpClsRelation_kpl|None:
        if kpl in self.dict_kpl_childs:
            return self.dict_kpl_childs[kpl]


    def ui_str(self,ref:str,kpl:int):
        fl_parent = self.is_parent(ref)
        fl_child = self.is_child(ref)
        fl_not_selected = False
        if fl_parent:
            childs = self.get_childs_kpl(kpl)
            childs_refs = self.dict_zk_parents[ref]

            if childs is None or len(childs) != len(childs_refs):
                fl_not_selected = True
            else:
                for child in childs:
                    if child.etap_id is None:
                        fl_not_selected = True
                        break


        result = ''

        if fl_parent and fl_child:
            result = f'{self.EMO_CHILD}{self.EMO_CURRENT}{self.EMO_PARENT}'
        if fl_child:
            result = f'{self.EMO_CHILD}{self.EMO_CURRENT}'
        if fl_parent:
            result = f'{self.EMO_CURRENT}{self.EMO_PARENT}'
        return result + self.EMO_NOT_SELECTED if fl_not_selected else result
    
    def template(self)->tuple[list[dict],list[dict],dict]:

        client_order_ref = self.current_zk_ref
        kpl = self.current_kpl

        data_results_parents = []
        data_results_current = []
        data_results_childs = []
        results_parents = []
        results_current = []
        results_childs = []
        name_current = ''

        class TypeRow(str):
            parent = 'parent'
            child = 'child'
            current = 'current'

        def add_row(results:list[dict],data_results:list[dict] ,
                    type_row:TypeRow,client_order_ref:str,child_name:str,
                    relate_kpl:int|None=None,etap:int|None=None)->tuple[list[dict],list[dict]]:

            if type_row == TypeRow.parent:
                str_type =   self.EMO_PARENT+ self.EMO_TAB*2
                pref_name = ''
            if type_row == TypeRow.child:
                str_type =   self.EMO_TAB*2 + self.EMO_CHILD
                pref_name = self.EMO_TAB*2
            if type_row == TypeRow.current:
                str_type =   self.EMO_TAB+self.EMO_CURRENT
                pref_name = self.EMO_TAB
            results.append({'': str_type,
                                    'client_order_ref': client_order_ref,
                                    'child_name': pref_name + child_name,
                                    'relate_kpl': "" if relate_kpl is None else str(relate_kpl),
                                    'etap': "" if etap is None else str(etap),
                                    })

            data_results.append({'': type_row,
                                    'client_order_ref': client_order_ref,
                                    'child_name': child_name,
                                    'relate_kpl': relate_kpl,
                                    'etap': etap,
                                    })


            return results, data_results

        if self.is_child(client_order_ref):

            parent = self.dict_zk_childs.get(client_order_ref)
            if parent:
                if not name_current:
                    name_current=parent.child_name

                parent_kpl_val = None
                etap_kpl_val = None
                parent_kpl = self.get_parent_kpl(kpl)
                if parent_kpl:
                    parent_kpl_val = parent_kpl.parent_kpl
                    etap_kpl_val = parent_kpl.etap_id

                results_parents,data_results_parents = add_row(results_parents,data_results_parents,TypeRow.parent,
                                                               parent.parent_ref,parent.parent_name,
                                                               parent_kpl_val,etap_kpl_val)


        if self.is_parent(client_order_ref):
            childs = self.dict_zk_parents[client_order_ref]
            for child in childs:
                if not name_current:
                    name_current=child.parent_name
                child_kpl_val = None
                etap_kpl_val = None
                childs_kpl = self.get_childs_kpl(kpl)
                if childs_kpl:
                    for child_kpl_o in childs_kpl:
                        if child_kpl_o.client_order_child_ref == child.child_ref:
                            child_kpl_val = child_kpl_o.child_kpl
                            etap_kpl_val = child_kpl_o.etap_id
                            break
                results_childs, data_results_childs = add_row(results_childs, data_results_childs, TypeRow.child,
                                                              child.child_ref, child.child_name,
                                                                child_kpl_val, etap_kpl_val)

        results_current, data_results_current = add_row(results_current, data_results_current,TypeRow.current,
                                                        client_order_ref, name_current)

        results = results_parents + results_current + results_childs
        data_results = data_results_parents + data_results_current + data_results_childs
        return results,data_results,self.DICT_ALIASES


class Manual(_ImportDb):
    ALIASES = {
        'id': '_id',
        'name_app': 'Приложение',
        'name_tabs': '_name_tabs',
        'name_tab': 'Вкладка',
        'user_ref': 'Автор',
        'date': 'Дата',
        'ver': 'Версия',
    }

    def __init__(self):
        self.html: str = ''
        self.tabs: QtWidgets.QTabWidget = None
        self.index: int = None
        self.app_title: str = None
        self._dirty: bool = False

        self.id: int | None = None
        self.name_app: str | None = None
        self.name_tabs: str | None = None
        self.name_tab: str | None = None
        self.user_ref: str | None = None
        self.date: str | None = None
        self.html: str | None = None
        self.ver: int | None = None

    @classmethod
    def new(cls, tabs, index, app_title) -> 'Manual':
        manual_o = Manual()
        manual_o.tabs = tabs
        manual_o.index = index
        manual_o.app_title = app_title
        manual_o.name_app = CFG.Config.window_manager.active.parent.cfg.app
        manual_o.name_tabs = manual_o.tabs.objectName()
        manual_o.name_tab = manual_o._get_tab().objectName()
        manual_o.user_ref = CFG.Config.user_config.User.ID_ФизЛица
        if not manual_o._load_db():
            manual_o._load_shablon()
        return manual_o

    @property
    def tab_text(self) -> str:
        return self.tabs.tabText(self.index)

    def _get_tab(self) -> QtWidgets.QWidget:
        return self.tabs.widget(self.index)

    def _load_shablon(self):
        def _replaces(html):
            name_tab = f'\nВкладка "{self.tab_text}"'
            self.html = html.replace('app_name', self.app_title).replace('tab_name', name_tab)

        html = F.read_multiline(F.path_to_caller_file_c() + "manual_template.html")
        _replaces(html)

        self.id: int | None = None

        self.date: str | None = F.now()
        self.ver: int | None = 1

    def set_html(self, html: str):
        if self.html.strip() == html.strip():
            return
        self.html = html
        self._dirty = True

    def save(self):
        if not self._dirty:
            return
        self.date = F.now()
        self._save_db()

    def _save_db(self):
        ver = 0
        max_db_ver = CSQ.custom_request_c(CFG_prj.db_files, f"""SELECT id, ver FROM manuals WHERE 
                    name_app = "{self.name_app}" and 
                    name_tabs = "{self.name_tabs}" and 
                    name_tab = "{self.name_tab}" ORDER BY ver DESC LIMIT 1  
                    """, rez_dict=True, one=True)
        if max_db_ver:
            ver = max_db_ver['ver']
        self.ver = ver + 1
        row_dict = {
            'name_app': self.name_app,
            'name_tabs': self.name_tabs,
            'name_tab': self.name_tab,
            'user_ref': self.user_ref,
            'date': self.date,
            'html': self.html,
            'ver': self.ver
        }
        rez = CSQ.custom_request_c(CFG_prj.db_files, f"""INSERT INTO manuals 
                ({", ".join(row_dict.keys())}) 
                VALUES 
                ({CSQ.questions_for_mask([_ for _ in row_dict.values()])})
                RETURNING id ;""", list_of_lists_c=[[_ for _ in row_dict.values()]], rez_dict=True, one=True)
        self.id = rez['id']

    def _load_db(self) -> bool:
        last_raw = CSQ.custom_request_c(CFG_prj.db_files, f"""SELECT * FROM manuals WHERE 
                            name_app = "{self.name_app}" and 
                            name_tabs = "{self.name_tabs}" and 
                            name_tab = "{self.name_tab}" ORDER BY ver DESC LIMIT 1  
                            """, rez_dict=True, one=True)
        if not last_raw:
            return False
        self.parce_row_dict(last_raw)
        return True

    def load_ver(self, ver: int):
        last_raw = CSQ.custom_request_c(CFG_prj.db_files, f"""SELECT * FROM manuals WHERE 
                                    name_app = "{self.name_app}" and 
                                    name_tabs = "{self.name_tabs}" and 
                                    name_tab = "{self.name_tab}" and 
                                     ver = {ver}
                                    """, rez_dict=True, one=True)
        if not last_raw:
            return False
        self.parce_row_dict(last_raw)
        return True

    def load_db_list(self):
        list_raw = CSQ.custom_request_c(CFG_prj.db_files, f"""SELECT 
         id,
        user_ref,
        date,
        ver

         FROM manuals WHERE 
                                    name_app = "{self.name_app}" and 
                                    name_tabs = "{self.name_tabs}" and 
                                    name_tab = "{self.name_tab}" ORDER BY ver DESC   
                                    """, rez_dict=True)
        return list_raw


class RuleAccess(_ImportDb):
    def __init__(self,
                 raw_item
                 ):
        self.id = None
        self.rule_name = None
        self.poki = None
        self.ref_dolgn = None
        self.description = ''
        self._fl_dirty = False
        self.parce_row_dict(raw_item, silent=True)

    def delete(self):
        CSQ.custom_request_c(CFG_prj.db_naryad, f"""DELETE FROM permissions_ext WHERE id = {self.id}""")

    @classmethod
    def new(cls, rule_name: str, poki: int, ref_dolgn: str) -> RuleAccess:
        return cls({'rule_name': rule_name,
                    'poki': poki,
                    'ref_dolgn': ref_dolgn
                    })

    def update(self, attr, value):
        if attr == 'description':
            return
        if not hasattr(self, attr):
            return
        setattr(self, attr, value)
        self._fl_dirty = True

    def save(self) -> bool:

        if self.id is None:
            data_to_add = [self.rule_name, self.poki, self.ref_dolgn]

            rez = CSQ.custom_request_c(CFG_prj.db_naryad,
                                       f""" INSERT INTO permissions_ext (
                                       rule_name,
                                       poki,
                                       ref_dolgn ) VALUES ({CSQ.questions_for_mask(data_to_add)}) RETURNING id ;""",
                                       list_of_lists_c=[data_to_add], rez_dict=True, one=True)
            if not rez:
                return False
            self.id = rez['id']
            self._fl_dirty = False
            return True

        if self._fl_dirty:
            data_to_add = [self.rule_name, self.poki, self.ref_dolgn, self.id]
            if not CSQ.custom_request_c(CFG_prj.db_naryad,
                                        f""" UPDATE permissions_ext SET (
                                                   rule_name,
                                                   poki,
                                                   ref_dolgn
                                                    ) = ({CSQ.questions_for_mask(data_to_add)}) WHERE id = ? ;""",
                                        list_of_lists_c=[data_to_add]):
                return False

            self._fl_dirty = False
            return True


class RuleAccessOld(_ImportDb):
    def __init__(self,
                 raw_item
                 ):
        self.action: str | None = None
        self.value: str | None = None
        self.poki: str | None = None
        self.win_verif: str | None = None
        self.parce_row_dict(raw_item, silent=True)


class ManagerAccess:
    def __init__(self):
        self.dict_rules: dict[str, set[RuleAccess]] = dict()
        self.dict_rules_by_dolgn: dict[tuple[int, str], set[RuleAccess]] = dict()
        self.set_rules: set[RuleAccess] = set()
        self.list_active_users: list[dict] = dict()
        self.full_rules: list[dict] = dict()
        self.full_dolgn: list[dict] = dict()
        self._dict_dolgn_names = F.deploy_dict_c(CSQ.custom_request_c(CFG_prj.db_users,
                                                                      f"""
                                                                      SELECT "Должности"."Ref_Key", 
                                                                      "Должности"."Наименование", 
                           "Подразделения"."Наименование" as "Подразделениe", "Подразделения"."Организация_poki" 
                           FROM "Должности"
                        inner join "Подразделения" ON "Подразделения"."Подразделение_Key" = "Должности"."Подразделение_Key"

                        """, rez_dict=True), 'Ref_Key')

        self._load_list_active_users()

    def make_new_rule(self, name: str) -> bool:
        if name in self.full_rules:
            print(f'Правило {name} уже существует')
            return False
        rez = CSQ.custom_request_c(CFG_prj.db_naryad, f"""INSERT INTO permissions_rules
                              (name, description)
                              VALUES (?, ?);""", list_of_lists_c=[[name, F.now()]])
        if rez:
            self._load_full_rules()
        return rez

    def delete_access(self, rule_name: str, poki: int, ref_dolgn: str):
        list_access_to_delete = [_ for _ in self.dict_rules[rule_name] if _.poki == poki and _.ref_dolgn == ref_dolgn]
        for access_o in list_access_to_delete:
            access_o.delete()
            self._del_access_o_into_attrs(access_o)

    def _is_exist_access(self, rule_name: str, poki: int, ref_dolgn: str) -> bool:
        if rule_name not in self.dict_rules:
            return False
        for it in self.dict_rules[rule_name]:
            if it.poki == poki and it.ref_dolgn == ref_dolgn:
                return True
        return False

    def new_access(self, rule_name: str, poki: int, ref_dolgn: str) -> tuple[bool, str]:
        if self._is_exist_access(rule_name, poki, ref_dolgn):
            err_str = f'Доступ {rule_name}  не внесен. Уже существует для {ref_dolgn} {poki}'
            print(err_str)
            return False, err_str
        rule = RuleAccess.new(rule_name, poki, ref_dolgn)
        rule.save()
        print(f'Доступ {rule.rule_name} для {rule.ref_dolgn} {rule.poki} внесен в БД')
        self._add_access_o_into_attrs(rule)
        return True, ''

    def get_name_dolgn(self, ref_dolgn) -> str:
        return self._dict_dolgn_names[ref_dolgn]['Наименование']

    def _synch_rules(self):
        rules = CSQ.custom_request_c(CFG_prj.db_naryad, f"""SELECT * FROM permissions_rules""", rez_dict=True)
        set_rules = set([_['name'] for _ in rules])
        set_rules_ext = set(self.dict_rules.keys())
        delta_to_add = set_rules_ext - set_rules
        if delta_to_add:
            list_to_add = [[_] for _ in delta_to_add]
            CSQ.custom_request_c(CFG_prj.db_naryad, f"""INSERT INTO permissions_rules 
                        (name) VALUES (?)""", list_of_lists_c=sorted(list_to_add, key=lambda x: x[0]))

    def save(self):
        [[it.save() for it in _] for _ in self.dict_rules.values()]

    def _load_full_rules(self):
        data_rules = CSQ.custom_request_c(CFG_prj.db_naryad, f"""
                        SELECT * FROM permissions_rules  

                        """, rez_dict=True)
        self.full_rules = data_rules

    def _load_full_dolgn(self):
        data_dolgn = CSQ.custom_request_c(CFG_prj.db_users, f"""
                            SELECT "Подразделения"."Организация_poki" AS poki,
                               "Должности"."Наименование" AS "Должность",
                               "Подразделения"."Наименование" AS "Подразделениe",
                               "Должности"."Ref_Key" AS "Должность_ref"
                            FROM Должности
                               INNER JOIN
                               "Подразделения" ON "Подразделения"."Подразделение_Key" = "Должности"."Подразделение_Key"
                            ORDER BY "Должности"."Наименование",
                                  "Подразделения"."Наименование",
                                  "Подразделения"."Организация_poki"; 
                        """, rez_dict=True)
        self.full_dolgn = data_dolgn

    def load(self):
        self._load_full_rules()
        self._load_full_dolgn()
        data = CSQ.custom_request_c(CFG_prj.db_naryad, f"""
                SELECT * FROM permissions_ext 
                inner join permissions_rules ON permissions_rules.name = permissions_ext.rule_name
                """, rez_dict=True)

        self.dict_rules = {_['name']: set() for _ in self.full_rules}

        self.set_rules = set()
        self.dict_rules_by_dolgn = dict()

        for it in data:
            access_o = RuleAccess(it)
            self._add_access_o_into_attrs(access_o)

    def _add_access_o_into_attrs(self, access_o: RuleAccess):
        if access_o.rule_name not in self.dict_rules:
            self.dict_rules[access_o.rule_name] = set()
        self.dict_rules[access_o.rule_name].add(access_o)
        key_d = (access_o.poki, access_o.ref_dolgn)
        if key_d not in self.dict_rules_by_dolgn:
            self.dict_rules_by_dolgn[key_d] = set()
        self.dict_rules_by_dolgn[key_d].add(access_o)
        self.set_rules.add(access_o)

    def _del_access_o_into_attrs(self, access_o: RuleAccess):
        if access_o.rule_name in self.dict_rules:
            if access_o in self.dict_rules[access_o.rule_name]:
                self.dict_rules[access_o.rule_name].remove(access_o)
            if not self.dict_rules[access_o.rule_name]:
                self.dict_rules.pop(access_o.rule_name, None)

        key_d = (access_o.poki, access_o.ref_dolgn)
        if key_d in self.dict_rules_by_dolgn:
            if access_o in self.dict_rules_by_dolgn[key_d]:
                self.dict_rules_by_dolgn[key_d].remove(access_o)
            if not self.dict_rules_by_dolgn[key_d]:
                self.dict_rules_by_dolgn.pop(key_d, None)

        if access_o in self.set_rules:
            self.set_rules.remove(access_o)

    def _filtred_by_dolgn(self, filter: tuple[int, str]) -> set[RuleAccess] | None:
        poki, ref_d = filter
        if (poki, ref_d) in self.dict_rules_by_dolgn:
            return self.dict_rules_by_dolgn[(poki, ref_d)]
        return set()

    def template_active_users(self, key: tuple[int, str] | None) -> list[dict]:
        list_rows = []
        poki = None
        ref_dolgn = None
        if key is not None:
            poki, ref_dolgn = key

        for _ in self.list_active_users:
            if key:
                if _['Должность_ref'] == ref_dolgn and _['poki'] == poki:
                    pass
                else:
                    continue

            list_rows.append({
                '': CEMOJ.ПерсоналРоли.key.symbol if (_['poki'],
                                                      _['Должность_ref']) in self.dict_rules_by_dolgn else '',
                'ФИО': _['ФИО'],
                'winlogin_fix': _['winlogin_fix'],
                'poki': _['poki'],
                'Подразделениe': _['Подразделениe'],
                'Должность': _['Должность'],
                'id_Должность': _['id_Должность'],
                'id_Подразделениe': _['id_Подразделениe'],
                'win_login': _['win_login'],
                'Должность_ref': _['Должность_ref'],
            })

        return sorted(list(list_rows), key=lambda x: x['ФИО'])
        pass

    def template_by_rules(self, filter: tuple[int, str] | None = None) -> list[dict]:

        list_rows = []
        if filter is None:
            for it in self.full_rules:
                list_rows.append({'Правило': it['name'],
                                  'Описание': it['description']})
            return list_rows

        dataset = self._filtred_by_dolgn(filter)
        accumulator = set()
        for _ in dataset:
            tmp_d = {'Правило': _.rule_name,
                     'Описание': _.description}
            key = _.rule_name
            if key in accumulator:
                continue
            list_rows.append(tmp_d)
            accumulator.add(key)

        return sorted(list(list_rows), key=lambda x: x['Правило'])

    def _filtred_by_rule(self, name: str | None) -> set[RuleAccess] | None:
        if name in self.dict_rules:
            return self.dict_rules[name]
        return set()

    def template_by_dolgn(self, filter: str = None) -> list[dict]:
        list_rows = []
        accumulator = set()
        if filter is None:
            for it in self.full_dolgn:
                list_rows.append({'poki': it['poki'],
                                  '': CEMOJ.ПерсоналРоли.key.symbol if (it['poki'],
                                                                        it[
                                                                            'Должность_ref']) in self._set_poki_dolgn_alive else "",
                                  'Должность': it['Должность'],
                                  'Подразделениe': it['Подразделениe'],
                                  '_ref_dolgn': it['Должность_ref']})
            return list_rows

        dataset = self._filtred_by_rule(filter)

        for _ in dataset:
            tmp_d = {'poki': _.poki,
                     '': CEMOJ.ПерсоналРоли.key.symbol if (_.poki,
                                                           _.ref_dolgn) in self._set_poki_dolgn_alive else "",
                     'Должность': self.get_name_dolgn(_.ref_dolgn),
                     'Подразделениe': self._dict_dolgn_names[_.ref_dolgn]['Подразделениe'],
                     '_ref_dolgn': _.ref_dolgn}
            key = (_.poki, _.ref_dolgn)
            if key in accumulator:
                continue
            list_rows.append(tmp_d)
            accumulator.add(key)

        return sorted(list_rows, key=lambda x: (x['Должность'], x['poki']))

    def _load_list_active_users(self):
        select = Employee_spread_select()
        select.Подразделения = {'Наименование': 'Подразделениe', 'id': 'id_Подразделениe', 'Организация_poki': 'poki'}
        select.Должности = {'Наименование': 'Должность', 'id': 'id_Должность', 'Ref_Key': 'Должность_ref'}
        select.ФизическиеЛица = {'Наименование': 'ФИО', 'login': 'win_login'}
        spread = Emploee_spread_db()
        list_active_users = spread.get_list_active_users(select)
        ss = '\\'
        ss2 = r"'\'"

        [list_active_users[i].update(
            {'winlogin_fix': _['win_login'].split(ss)[-1].split(ss2)[-1] if _['win_login'] else ''}) for i, _ in
            enumerate(list_active_users)]

        self._set_poki_dolgn_alive = set()
        [self._set_poki_dolgn_alive.add((_['poki'], _['Должность_ref'])) for _ in list_active_users]

        self.list_active_users = list_active_users

    def import_from_old_db(self):

        dict_active_users_by_fio = F.deploy_dict_c(self.list_active_users, 'ФИО')
        dict_active_users_by_win_login = F.deploy_dict_c(self.list_active_users, 'winlogin_fix')
        raw_data_permission = CSQ.custom_request_c(CFG_prj.db_naryad,
                                                   f"""SELECT * FROM permissions WHERE for_mnger = 1; """,
                                                   rez_dict=True)
        for row in raw_data_permission:
            rule_o = RuleAccessOld(row)
            users = row['users'].split(';')
            users_raw = row['users']

            if users_raw:
                dict_dolgn_refs = {
                    'rule_name': '',
                    'poki': '',
                    'ref_dolgn': '',

                }
                for user in users:
                    if not user:
                        continue
                    ref_dolgn = ''
                    if rule_o.win_verif:
                        if user in dict_active_users_by_win_login:
                            ref_dolgn = dict_active_users_by_win_login[user]['Должность_ref']
                            poki = dict_active_users_by_win_login[user]['poki']
                        else:
                            print(f'Не найден пользователь {user} в базе данных')
                    else:
                        name, second_name, surname = user.split(' ')
                        user_1 = ' '.join([name, second_name, surname])
                        user_2 = ' '.join([second_name, name, surname])

                        if user_1 in dict_active_users_by_fio:
                            ref_dolgn = dict_active_users_by_fio[user_1]['Должность_ref']
                            poki = dict_active_users_by_fio[user_1]['poki']
                        elif user_2 in dict_active_users_by_fio:
                            ref_dolgn = dict_active_users_by_fio[user_2]['Должность_ref']
                            poki = dict_active_users_by_fio[user_2]['poki']
                        else:
                            print(f'Не найден пользователь {user} в базе данных - уволен')

                    if ref_dolgn:
                        dict_dolgn_refs['rule_name'] = rule_o.action
                        dict_dolgn_refs['poki'] = poki
                        dict_dolgn_refs['ref_dolgn'] = ref_dolgn
                        rule_new = RuleAccess(dict_dolgn_refs)
                        if rule_o.action not in self.dict_rules:
                            self.dict_rules[rule_o.action] = set()
                        self.dict_rules[rule_o.action].add(rule_new)

                    else:
                        pass

        pass


class ReportNarChanges:  # 30.04.2026
    def __init__(self, nom_nar: int, fio: str, title: str):
        self.nom_nar = nom_nar
        self.fio = fio
        self.editor = F.user_full_namre()
        self.message_builder = CB24.MessageBuilder(init_title=title)

    def get_info(self):
        db_naryad = CFG.Config.project.db_naryad

        query = CSQ.SqlQuery(
            sqlite=f"""
            SELECT Пномер, Статус, Дата, Подытог || "/" || Подытог_нормы as "Подытог/п.н" FROM jurnal 
            WHERE Номер_наряда = {self.nom_nar} and ФИО = ?
            ORDER BY datetime(Дата)
        """,
            postgres=f"""
                SELECT "Пномер", "Статус", "Дата", "Подытог" || '/' || "Подытог_нормы" as "Подытог/п.н" FROM jurnal 
                WHERE "Номер_наряда" = {self.nom_nar} and ФИО = %s
                ORDER BY CAST("Дата" AS TIMESTAMP)
            """
        )
        return CSQ.custom_request_c(db_naryad, query, rez_dict=True, list_of_lists_c=[self.fio])

    def __enter__(self):
        before = self.get_info()
        self.message_builder.add_message(
            f'Наряд: [B]{self.nom_nar}[/B]\n ФИО: [B]{self.fio}[/B]\n Редактор: {self.editor}')
        self.message_builder.add_delimiter(color='#000000')
        self.message_builder.add_message('Было:', bold=True)
        self.message_builder.add_table(lst_of_lists=before)
        self.message_builder.add_delimiter()

    def __exit__(self, exc_type, exc_val, exc_tb):
        after = self.get_info()
        self.message_builder.add_message('Стало:', bold=True)
        self.message_builder.add_table(lst_of_lists=after)
        self.message_builder.send_by_action(action='Корректировки данных')


class Shift():
    def __init__(self, num, start: str, end: str):
        self.num: int = num
        self.start: datetime.time = F.strtotime(start, "%H:%M")
        self.end: datetime.time = F.strtotime(end, "%H:%M")
        self.minutes_vol = Shift.minutes_between(self.start, self.end)

    @staticmethod
    def minutes_between(t1: time, t2: time) -> int:
        d = date.today()

        dt1 = datetime.datetime.combine(d, t1)
        dt2 = datetime.datetime.combine(d, t2)

        if dt2 < dt1:
            dt2 += timedelta(days=1)

        delta = dt2 - dt1
        return int(delta.total_seconds() // 60)


class Production_shifts():
    def __init__(self, user_mes_id: int, db_users: str):
        self.user_mes_id = user_mes_id
        self.db_users = db_users
        self.sm_1: Shift | None = None
        self.sm_2: Shift | None = None
        self.sm_3: Shift | None = None
        self._calc_sm_time()

    def _calc_sm_time(self):  # 13.02.2026
        rez = CSQ.custom_request_c(
            self.db_users,
            f"""SELECT 'sm_' || shift_no AS shift, * FROM schedule_work_places WHERE employee_id = {self.user_mes_id}""",
            rez_dict=True,
        ) or []
        for schedule in rez:
            shift = Shift(schedule['shift_no'], schedule['time_start'], schedule['time_end'])
            setattr(self, schedule['shift'], shift)
        print(f'[Production_shifts] Загрузка смен: sm_1: {self.sm_1}; sm_2: {self.sm_2}; sm_3: {self.sm_3};')

    def _what_is_shift(self) -> Shift:
        now = F.now("").time()
        if self.sm_1 is not None and self.sm_1.start <= now and self.sm_1.end >= now:
            return self.sm_1
        if self.sm_2 is not None and self.sm_2.start <= now and self.sm_2.end >= now:
            return self.sm_2
        if self.sm_3 is not None and self.sm_3.start <= now and self.sm_3.end >= now:
            return self.sm_3

    def minutes_till_end(self) -> float:
        sm = self._what_is_shift()
        if sm is None:
            return 0
        now = F.now("").time()
        diff = Shift.minutes_between(now, sm.end)
        return diff


class Month_cld_day():
    def __init__(self, is_holyday, day_week, dt_datetime: datetime.datetime):
        self.is_holyday: bool | None = is_holyday
        self.day_week: int | None = day_week
        self.dt_datetime: datetime.datetime | None = dt_datetime
        self.dict_podrs: dict[str, int] | None = dict()

    def add_podr(self, name, value: int = None) -> None:
        self.dict_podrs[name] = value

    def to_str(self, format="%d\n%m\n%y", custom_weekend: bool = False):
        name_day = F.get_day_name(self.day_week)
        if custom_weekend:
            name_day = CEMOJ.СтатусыПроизводства.not_allowed
        return f'{F.datetostr(self.dt_datetime, format)}\n{name_day}'

    def __eq__(self, other):
        if not isinstance(other, Month_cld_day):
            return False
        return self.dt_datetime == other.dt_datetime

    def __hash__(self):
        return hash(self.dt_datetime)

    def __repr__(self) -> str:
        """Читаемое представление объекта"""
        return f"Month_cld_day(is_holyday={self.is_holyday}, day_week={self.day_week}, podrs={self.dict_podrs})"


class Tabels_erp():
    def __init__(self, ERP_base_name):
        self._m = ODAT.OrdersComposit(ERP_base_name)
        self.list_tab_headers: list[Tabel] = []

        self.dict_sotr = F.deploy_dict_c(self._m.get_response('Catalog_Сотрудники',
                                                              f"""?$filter=DeletionMark eq false 
                                                    &$select=Ref_Key, Description"""), "Ref_Key")
        self.dict_vid_time = F.deploy_dict_c(self._m.get_response('Catalog_ВидыИспользованияРабочегоВремени',
                                                                  f"""?$filter=DeletionMark eq false 
                                                    &$select=Ref_Key, Description, БуквенныйКод"""), "Ref_Key")
        return

    def get_list_tab_headers(self):
        data_tabs = self._m.get_response('Document_ТабельУчетаРабочегоВремени?$expand=Подразделение',
                                         f"""&$filter=DeletionMark eq false and Подразделение_Key ne guid'00000000-0000-0000-0000-000000000000'
                                    &$select=Ref_Key, Комментарий, Number,ПериодРегистрации,Подразделение/Description""")
        for item in data_tabs:
            item['Подразделение'] = item['Подразделение']['Description']
            item['ПериодРегистрации'] = F.strtodate(item['ПериодРегистрации'], "%Y-%m-%dT%H:%M:%S")
            self.list_tab_headers.append(Tabel(self._m, self.dict_sotr, self.dict_vid_time, item))


class Tabel():
    def __init__(self, m: ODAT.OrdersComposit, dict_sotr: dict, dict_vid_time: dict, header: dict):
        self._m = m
        self.Ref_Key: str = header['Ref_Key']
        self.Комментарий: str = header['Комментарий']
        self.Number: str = header['Number']
        self.ПериодРегистрации: datetime.datetime = header['ПериодРегистрации']
        self.Подразделение: str = header['Подразделение']
        self.data = None
        self.dict_sotr = dict_sotr
        self.dict_vid_time = dict_vid_time
        pass

    def load_data(self):
        tmp_data = self._m.get_response('Document_ТабельУчетаРабочегоВремени',
                                        f"""?$filter=DeletionMark eq false and Ref_Key eq guid'{self.Ref_Key}'
                                            &$select=ДанныеОВремени""")

        def name_vid_time_str(item: dict):
            return f'{item["Description"]}({item["БуквенныйКод"]})'

        def calc_vid_time(item):
            dict_num_vid_time = dict()

            for item_name, item_dat in item.items():
                item_name: str = item_name
                for field in USE_FIELDS:
                    if item_name.startswith(field):
                        num = F.valm(item_name.replace('_Key', '').split(field)[-1])
                        if num not in dict_num_vid_time:
                            dict_num_vid_time[num] = dict()
                        if item_dat in self.dict_vid_time:
                            item_dat = name_vid_time_str(self.dict_vid_time[item_dat])
                        dict_num_vid_time[num][field] = item_dat
            for num in dict_num_vid_time:
                if 'ВидВремени' in dict_num_vid_time[num]:
                    val = 0
                    if 'Часов' in dict_num_vid_time[num]:
                        val = dict_num_vid_time[num]['Часов']
                    dict_num_vid_time[num] = {dict_num_vid_time[num]['ВидВремени']: val}
            return dict_num_vid_time

        USE_FIELDS = ('Часов', 'ВидВремени')
        rez_dict = dict()
        data_days: list = tmp_data[0]['ДанныеОВремени']
        setErr = set()
        shabl_vid_time = {name_vid_time_str(v): 0 for v in self.dict_vid_time.values()}

        for item in data_days:
            if self.dict_sotr[item['Сотрудник_Key']] not in rez_dict:
                rez_dict[self.dict_sotr[item['Сотрудник_Key']]] = {'data': dict(),
                                                                   'dict_summ': copy.deepcopy(shabl_vid_time)}

            dict_vid_time = calc_vid_time(item)
            for num in dict_vid_time.keys():
                if num not in rez_dict[self.dict_sotr[item['Сотрудник_Key']]]['data']:
                    rez_dict[self.dict_sotr[item['Сотрудник_Key']]]['data'][num] = dict()
                item_vid: dict = dict_vid_time[num]
                for k, v in item_vid.items():
                    rez_dict[self.dict_sotr[item['Сотрудник_Key']]]['data'][num][k] = v

        for user, item in rez_dict.items():
            for day, data_day in item['data'].items():
                for vid, time in data_day.items():
                    if vid == '00000000-0000-0000-0000-000000000000':
                        continue
                    if vid not in item['dict_summ']:
                        setErr.add(f'Несоответствие типа времени в табеле {vid}')
                        item['dict_summ'][vid] = 0
                    item['dict_summ'][vid] += time

        self.data = rez_dict
        if setErr:
            print(setErr)


class Logs():
    def __init__(self, db_files: str):
        self.db = db_files

    def get_history(self, row: int, column_name: str, obj_name: str = None):
        name_tbl, name_field = column_name.split('.')
        if obj_name == None:
            obj_name = self._generate_obj_name()
        query = CSQ.SqlQuery(
            sqlite=f"""SELECT user,datetime_change,new_val FROM journal_log 
         INNER JOIN objects_jur ON objects_jur.s_num = journal_log.obj WHERE objects_jur.name = "{obj_name}" AND 
          journal_log.row = {row} AND (journal_log.column_name = {column_name!r} OR journal_log.column_name = {name_field!r});""",
            postgres=f"""
                SELECT 
                    "user",
                    created_at as datetime_change,
                    new_val 
                FROM journal_log 
                INNER JOIN objects_jur ON objects_jur.s_num = journal_log.obj 
                WHERE objects_jur.name = '{obj_name}' 
                    AND journal_log.row = {row} 
                    AND (journal_log.column_name = {column_name!r} OR journal_log.column_name = {name_field!r});
            """,
            canBranch=True
        )
        return CSQ.custom_request_c(self.db, query, rez_dict=True)

    def add_note(self, row: int, column_name: str, val: str, name_tbl=None):
        self.obj_name = self._generate_obj_name(name_tbl)
        self.row = row
        self.column_name = column_name
        self.val = str(val)
        self.obj_s_num = None
        self.check_obj()

        add_row = [self.obj_s_num, self.row, self.column_name, F.curr_user_c(), self.val]
        query = CSQ.SqlQuery(
            sqlite=f"""INSERT INTO journal_log (
        obj, 
        row, 
        column_name, 
        user, 
        new_val 
        )
                              VALUES ({CSQ.questions_for_mask(add_row)});""",
            postgres=f"""INSERT INTO journal_log (
        obj, 
        row, 
        column_name, 
        "user", 
        new_val 
        )
                              VALUES ({CSQ.questions_for_mask(add_row, postgres=True)});""",
            canBranch=True
        )
        CSQ.custom_request_c(self.db, query, list_of_lists_c=[add_row])

    def _generate_obj_name(self, name_tbl=None):
        if name_tbl == None:
            name_tbl = str(CQT.focus_obj_name())
        name = os.path.abspath(sys.modules['__main__'].__file__).split(os.sep)[-1].replace('.py',
                                                                                           '') + "$" + name_tbl
        return name

    def get_dict_obj(self):
        dict_obj = F.deploy_dict_c(
            CSQ.custom_request_c(self.db, f"""SELECT s_num, name FROM objects_jur;""", rez_dict=True), "name")
        return dict_obj

    def check_obj(self):
        dict_obj = self.get_dict_obj()
        if self.obj_name not in dict_obj:
            self._add_obj_db()
        else:
            self.obj_s_num = dict_obj[self.obj_name]

    def _add_obj_db(self):
        CSQ.custom_request_c(self.db, f"""INSERT INTO objects_jur (name)
                              VALUES (?);""", list_of_lists_c=[[self.obj_name]])
        data_resp = CSQ.custom_request_c(self.db, f"""SELECT s_num FROM objects_jur WHERE name = "{self.obj_name}";""",
                                         rez_dict=True, one=True)
        self.obj_s_num = data_resp['s_num']


class Color_tbl():
    DICT_COLOR = {0: "248;105;107",
                  10: "249;131;112",
                  20: "250;157;117",
                  30: "252;183;122",
                  40: "253;209;127",
                  50: "255;235;132",
                  60: "224;227;131",
                  70: "193;218;129",
                  80: "162;208;127",
                  90: "131;199;125",
                  100: "99;190;123",
                  }
    DICT_COLOR_DARK = {
        0: "198;55;57",  # Более насыщенный красный
        10: "209;81;62",  # Теплый оранжево-красный
        20: "220;107;67",  # Насыщенный оранжевый
        30: "212;133;72",  # Золотисто-оранжевый
        40: "203;159;77",  # Светло-оранжевый
        50: "205;185;82",  # Желто-оранжевый
        60: "174;177;81",  # Оливково-желтый
        70: "143;168;79",  # Желто-зеленый
        80: "112;158;77",  # Светло-зеленый
        90: "81;149;75",  # Средне-зеленый
        100: "49;140;73",  # Насыщенный зеленый
    }

    @property
    def as_color_o(self) -> Color:
        return Color(tuple(self.rgb))

    def __init__(self, val: float | int, revers=False, dark_mode=False):
        """

        :param val: 0-100
        :param revers:
        :param dark_mode:

          # Разные форматы ввода
        c1 = Color("153;102;255")
        print(c1.r, c1.g, c1.b)  # 153 102 255
        print(c1.rgb)  # (153, 102, 255)

        c2 = Color("100,200,50,128")
        print(c2.rgba)  # (100, 200, 50, 128)

        c3 = Color("rgb(255 100 50)")
        print(c3.rgb)  # (255, 100, 50)

        c4 = Color("rgba(255,100,50,200)")
        print(c4.rgba)  # (255, 100, 50, 200)

        c5 = Color((64, 128, 192))
        print(c5.hex)  # #4080c0

        # Методы
        c5.set_val(100)
        print(c5.rgb)  # (100, 100, 100)

        # align_colors
        result = c1.align_colors(c2)
        print(result)  # Усредненный цвет

        """
        DICT_COLOR = Color_tbl.DICT_COLOR
        if dark_mode:
            DICT_COLOR = Color_tbl.DICT_COLOR_DARK

        self.r, self.g, self.b = DICT_COLOR[100].split(';')

        if revers:
            dict_color = {(100 - k): v for k, v in dict(reversed(DICT_COLOR.items())).items()}
        else:
            dict_color = copy.deepcopy(DICT_COLOR)
        for key, color in dict_color.items():
            if key >= val:
                self.r, self.g, self.b = color.split(';')
                break
        self.r: int = int(self.r)
        self.g: int = int(self.g)
        self.b: int = int(self.b)
        self.rgb: list[int] = [self.r, self.g, self.b]

    def str_rgb(self, sep: str = ' ,') -> str:
        return sep.join([str(_) for _ in self.rgb])


class Color:
    _BLACK: RGB = (0, 0, 0)
    _WHITE: RGB = (255, 255, 255)

    def __init__(self, color_str: str | tuple[int, int, int] | tuple[int, int, int, int] | None = None):
        self._r = 0
        self._g = 0
        self._b = 0
        self._a = 255  # альфа-канал по умолчанию (непрозрачный)
        self.none: bool = True

        if color_str is not None:
            self.none = False
            self.parse_color(color_str)

    def __bool__(self):
        if self.none:
            return False
        return True

    @classmethod
    def random(cls, alpha: int = 255,r:tuple=(0,255), g:tuple=(0,255), b:tuple=(0,255)) -> 'Color':
        """Создает случайный цвет."""
        return cls((
            random.randint(r[0], r[1]),
            random.randint(g[0], g[1]),
            random.randint(b[0], b[1]),
            alpha
        ))

    def copy(self) -> 'Color':
        return Color(self.rgba)

    def __add__(self, other):
        """Смешивание двух цветов."""
        if not isinstance(other, Color):
            return NotImplemented

        return Color((
            (self.r + other.r) // 2,
            (self.g + other.g) // 2,
            (self.b + other.b) // 2,
            (self.a + other.a) // 2,
        ))

    def __iadd__(self, other):
        """Смешивание с присваиванием."""
        if not isinstance(other, Color):
            return NotImplemented

        self.r = (self.r + other.r) // 2
        self.g = (self.g + other.g) // 2
        self.b = (self.b + other.b) // 2
        self.a = (self.a + other.a) // 2
        return self

    def __mul__(self, value):
        """Осветление/затемнение цвета множителем."""
        if not isinstance(value, (int, float)):
            return NotImplemented

        return Color((
            self._clamp(round(self.r * value)),
            self._clamp(round(self.g * value)),
            self._clamp(round(self.b * value)),
            self.a
        ))

    __rmul__ = __mul__

    def reverse(self, copy: bool = True) -> 'Color':
        """
        Инвертирует цвет.

        copy=True  - вернуть новый объект
        copy=False - изменить текущий объект
        """
        if copy:
            return Color((
                255 - self.r,
                255 - self.g,
                255 - self.b,
                self.a
            ))

        self.r = 255 - self.r
        self.g = 255 - self.g
        self.b = 255 - self.b
        return self

    def reverse_inplace(self) -> 'Color':
        """Инвертирует текущий цвет."""
        self.r = 255 - self.r
        self.g = 255 - self.g
        self.b = 255 - self.b
        return self

    def get_str(self, sep: str) -> str:
        return sep.join([str(_) for _ in self.rgb])

    def parse_color(self, color_str: str | tuple[int, int, int] | tuple[int, int, int, int]):
        """Парсит строку или кортеж в компоненты цвета"""
        if isinstance(color_str, tuple):
            if len(color_str) == 3:
                self.r, self.g, self.b = color_str
                self.a = 255
            elif len(color_str) == 4:
                self.r, self.g, self.b, self.a = color_str
            return

        # Очищаем строку от лишних пробелов
        color_str = color_str.strip()

        # --- HEX обработка ---
        if color_str.startswith('#'):
            hex_value = color_str[1:]

            if len(hex_value) == 6:
                self.r = int(hex_value[0:2], 16)
                self.g = int(hex_value[2:4], 16)
                self.b = int(hex_value[4:6], 16)
                self.a = 255
                return

            if len(hex_value) == 8:
                self.r = int(hex_value[0:2], 16)
                self.g = int(hex_value[2:4], 16)
                self.b = int(hex_value[4:6], 16)
                self.a = int(hex_value[6:8], 16)
                return

            raise ValueError(f"Invalid hex color: {color_str}")

        # Поддерживаемые разделители: ; , пробел
        # Убираем "rgb(" и "rgba(" если есть
        color_str = re.sub(r'^rgba?\(|\)$', '', color_str)

        # Разделяем по любому из разделителей
        parts = re.split(r'[;, ]+', color_str)

        # Фильтруем пустые значения
        parts = [p.strip() for p in parts if p.strip()]

        if len(parts) >= 3:
            self.r = self._clamp(int(parts[0]))
            self.g = self._clamp(int(parts[1]))
            self.b = self._clamp(int(parts[2]))

            if len(parts) >= 4:
                self.a = self._clamp(int(parts[3]), 0, 255)
            else:
                self.a = 255

    def serialize(self):
        return self.serialize_str()

    def serialize_str(self) -> str:
        """
           Сериализация цвета в строку.
           Формат: r,g,b,a
           """
        return f"{self.r},{self.g},{self.b},{self.a}"

    @classmethod
    def deserialize(cls, value: str) -> 'Color':
        """
        Восстановление цвета из serialize().
        """
        parts = value.split(",")

        if len(parts) == 3:
            return cls(tuple(map(int, parts)))

        if len(parts) == 4:
            return cls(tuple(map(int, parts)))

        raise ValueError(f"Invalid color format: {value}")

    @staticmethod
    def _clamp(value: int, min_val: int = 0, max_val: int = 255) -> int:
        """Ограничивает значение в заданном диапазоне"""
        return max(min_val, min(value, max_val))

    @property
    def luminance(self) -> float:

        def channel(value: int) -> float:
            value /= 255

            if value <= 0.03928:
                return value / 12.92

            return (
                    (value + 0.055) /
                    1.055
            ) ** 2.4

        return (
                0.2126 * channel(self.r) +
                0.7152 * channel(self.g) +
                0.0722 * channel(self.b)
        )

    def contrast(
            self,
            other: Color,
    ) -> float:

        if not isinstance(other, Color):
            raise TypeError(
                "other must be Color"
            )

        light = max(
            self.luminance,
            other.luminance,
        )

        dark = min(
            self.luminance,
            other.luminance,
        )

        return (
                light + 0.05
        ) / (
                dark + 0.05
        )

    @property
    def text_color(self) -> Color:

        white = type(self)(self._WHITE)
        black = type(self)(self._BLACK)

        if self.contrast(white) >= self.contrast(black):
            return white

        return black

    @property
    def qcolor(self) -> QtGui.QColor:
        """Возвращает QColor."""
        return QtGui.QColor(self.r, self.g, self.b, self.a)

    @property
    def red(self) -> int:
        return self.r

    @property
    def r(self) -> int:
        return self._r

    @r.setter
    def r(self, value: int):
        self._r = self._clamp(value)

    @property
    def green(self) -> int:
        return self.g

    @property
    def g(self) -> int:
        return self._g

    @g.setter
    def g(self, value: int):
        self._g = self._clamp(value)

    @property
    def blue(self) -> int:
        return self.b

    @property
    def b(self) -> int:
        return self._b

    @b.setter
    def b(self, value: int):
        self._b = self._clamp(value)

    @property
    def alpha(self) -> int:
        return self.a

    @property
    def a(self) -> int:
        return self._a

    @a.setter
    def a(self, value: int):
        self._a = self._clamp(value, 0, 255)

    @property
    def rgb(self) -> tuple[int, int, int]:
        """Возвращает кортеж (r, g, b)"""
        return (self.r, self.g, self.b)

    @property
    def rgba(self) -> tuple[int, int, int, int]:
        """Возвращает кортеж (r, g, b, a)"""
        return (self.r, self.g, self.b, self.a)

    @property
    def hex(self) -> str:
        """Возвращает hex-представление цвета"""
        return f"#{self.r:02x}{self.g:02x}{self.b:02x}"

    @property
    def hexa(self) -> str:
        """Возвращает hex-представление цвета с альфа-каналом"""
        return f"#{self.r:02x}{self.g:02x}{self.b:02x}{self.a:02x}"

    def set_val(self, val: int):
        """Устанавливает все компоненты цвета в одно значение (оттенки серого)"""
        self.r = self.g = self.b = self._clamp(val)

    def align_colors(self, level=80, level_percent=0, saturation=None, saturation_percent=None, copy=False) -> 'Color':
        r, g, b = F.align_colors(self.rgb, level=level, level_percent=level_percent,
                                 saturation=saturation,
                                 saturation_percent=saturation_percent, sep_out='')
        if copy:
            return Color((r, g, b))
        else:
            self.r, self.g, self.b = r, g, b

    def __str__(self) -> str:
        return f"Color(r={self.r}, g={self.g}, b={self.b}, a={self.a})"

    def __repr__(self) -> str:
        return self.__str__()

    def __eq__(self, other) -> bool:
        if not isinstance(other, Color):
            return False
        return (self.r, self.g, self.b, self.a) == (other.r, other.g, other.b, other.a)


class Colors():
    dull_black: Color = Color((150, 150, 150))
    link_blue: Color = Color((0, 0, 153))
    black: Color = Color((15, 15, 15))
    red_blinking: Color = Color((248, 105, 107))
    uneditable: Color = Color((240, 240, 240))
    editable: Color = Color((250, 250, 250))

    # --- Excel: строка "Стандартные цвета" ---
    dark_red: Color = Color((192, 0, 0))
    red: Color = Color((255, 0, 0))
    orange: Color = Color((255, 192, 0))
    yellow: Color = Color((255, 255, 0))
    light_green: Color = Color((146, 208, 80))
    green: Color = Color((0, 176, 80))
    light_blue: Color = Color((0, 176, 240))
    blue: Color = Color((0, 112, 192))
    dark_blue: Color = Color((0, 32, 96))
    purple: Color = Color((112, 48, 160))

    # --- Excel: цвета темы (Office) — базовые акценты ---
    accent_blue: Color = Color((68, 114, 196))
    accent_orange: Color = Color((237, 125, 49))
    accent_grey: Color = Color((165, 165, 165))
    accent_gold: Color = Color((255, 192, 0))
    accent_light_blue: Color = Color((91, 155, 213))
    accent_green: Color = Color((112, 173, 71))

    # --- Excel: фон/текст темы ---
    white: Color = Color((255, 255, 255))
    tan: Color = Color((238, 236, 225))       # Background 2
    theme_dark_blue: Color = Color((31, 73, 125))  # Text 2

    # --- Excel: светлые тона (Lighter 80 / 60 / 40 %) — как раз "не яркие" ---
    # ============ Акцент 1: Синий ============
    accent_blue_l40: Color = Color((142, 170, 219))
    accent_blue_l60: Color = Color((180, 199, 231))
    accent_blue_l80: Color = Color((217, 226, 243))
    accent_blue_l90: Color = Color((236, 241, 249))
    accent_blue_l95: Color = Color((246, 248, 252))

    # ============ Акцент 2: Оранжевый ============
    accent_orange_l40: Color = Color((244, 177, 131))
    accent_orange_l60: Color = Color((248, 203, 173))
    accent_orange_l80: Color = Color((252, 228, 214))
    accent_orange_l90: Color = Color((253, 242, 234))
    accent_orange_l95: Color = Color((254, 249, 245))

    # ============ Акцент 3: Серый ============
    accent_grey_l40: Color = Color((201, 201, 201))
    accent_grey_l60: Color = Color((219, 219, 219))
    accent_grey_l80: Color = Color((237, 237, 237))
    accent_grey_l90: Color = Color((246, 246, 246))
    accent_grey_l95: Color = Color((251, 251, 251))

    # ============ Акцент 4: Золотой ============
    accent_gold_l40: Color = Color((255, 217, 102))
    accent_gold_l60: Color = Color((255, 230, 153))
    accent_gold_l80: Color = Color((255, 242, 204))
    accent_gold_l90: Color = Color((255, 249, 230))
    accent_gold_l95: Color = Color((255, 252, 242))

    # ============ Акцент 5: Голубой ============
    accent_light_blue_l40: Color = Color((155, 194, 230))
    accent_light_blue_l60: Color = Color((189, 215, 238))
    accent_light_blue_l80: Color = Color((222, 235, 247))
    accent_light_blue_l90: Color = Color((239, 245, 251))
    accent_light_blue_l95: Color = Color((247, 250, 253))

    # ============ Акцент 6: Зелёный ============
    accent_green_l40: Color = Color((168, 208, 141))
    accent_green_l60: Color = Color((196, 224, 178))
    accent_green_l80: Color = Color((226, 239, 218))
    accent_green_l90: Color = Color((241, 247, 237))
    accent_green_l95: Color = Color((248, 251, 246))
    # ============ Акцент 7: Красный ============
    accent_red_l40: Color = Color((255, 102, 102))
    accent_red_l60: Color = Color((255, 153, 153))
    accent_red_l80: Color = Color((255, 204, 204))
    accent_red_l90: Color = Color((255, 230, 230))
    accent_red_l95: Color = Color((255, 242, 242))

    # ============ Акцент 8: Фиолетовый ============
    accent_purple_l40: Color = Color((169, 131, 198))
    accent_purple_l60: Color = Color((198, 172, 217))
    accent_purple_l80: Color = Color((226, 214, 236))
    accent_purple_l90: Color = Color((241, 234, 246))
    accent_purple_l95: Color = Color((248, 245, 250))

    # ============ Акцент 9: Жёлтый ============
    accent_yellow_l40: Color = Color((255, 255, 102))
    accent_yellow_l60: Color = Color((255, 255, 153))
    accent_yellow_l80: Color = Color((255, 255, 204))
    accent_yellow_l90: Color = Color((255, 255, 230))
    accent_yellow_l95: Color = Color((255, 255, 242))

    # --- Excel: тёмные тона (Darker 25 / 50 %) ---
    accent_blue_d25: Color = Color((47, 84, 150))
    accent_blue_d50: Color = Color((32, 56, 100))
    accent_orange_d25: Color = Color((198, 89, 17))
    accent_orange_d50: Color = Color((132, 60, 11))
    accent_grey_d25: Color = Color((123, 123, 123))
    accent_grey_d50: Color = Color((83, 83, 83))
    accent_gold_d25: Color = Color((191, 143, 0))
    accent_gold_d50: Color = Color((127, 96, 0))
    accent_light_blue_d25: Color = Color((46, 117, 182))
    accent_light_blue_d50: Color = Color((31, 78, 121))
    accent_green_d25: Color = Color((84, 130, 53))
    accent_green_d50: Color = Color((56, 87, 35))


class Emploee_usr(CFG.User_emploee):
    def __init__(self, fio: str, user_db: str):
        if F.is_unique_identifier(fio):
            data = CSQ.custom_request_c(user_db, f"""SELECT * FROM employee WHERE "ID_ФизЛица" = '{fio}';""",
                                        rez_dict=True)
        else:
            data = CSQ.custom_request_c(user_db, f"""SELECT * FROM employee WHERE "ФИО" = '{fio}';""", rez_dict=True)
        if len(data) == 0:
            raise Exception('не найден ФИО в БД')
        self.user_db = user_db
        self.ФИО = None

        self.Пномер = None
        self.Должность = None
        self.Статус = None
        self.Подразделение = None
        self.Режим = None
        self.Компания = None
        self.ID_ФизЛица = None
        self.ВидЗанятости = None
        self.ДатаИзмененияДолжности = None
        self.history = []

        truth_record = None
        for record in data:
            if record['Статус'] == 'Работа':
                truth_record = record
                break
        if not truth_record:
            truth_record = data[-1]

        for key in truth_record.keys():
            exec(f'self.{key.replace(".", "_")} = record[key]')

        for item in data:
            self.history.append(item)
        super().__init__(fio=fio, user_db=user_db)


class Emploee_spread_db_user(_ImportDb):
    def __init__(self, it: dict):
        pass


class Employee_spread_select():
    ФизическиеЛица: list[str]#{'Наименование': 'Подразделениe', 'id': 'id_Подразделениe'}  # k:v - name:alias
    Подразделения: list[str]
    Должности: list[str]


class Emploee_spread_db():

    def __init__(self):
        pass

    def update_fiz_users(self):
        text = """
                ВЫБРАТЬ
            ФизическиеЛица.Фамилия КАК Фамилия,
            ФизическиеЛица.Имя КАК Имя,
            ФизическиеЛица.Отчество КАК Отчество,
            ПРЕДСТАВЛЕНИЕ(ФизическиеЛица.Пол.Ссылка) КАК Пол,
            ФизическиеЛица.ПометкаУдаления КАК ПометкаУдаления,
            ПРЕДСТАВЛЕНИЕ(УНИКАЛЬНЫЙИДЕНТИФИКАТОР(ФизическиеЛица.Родитель.Ссылка)) КАК Родитель_key,
            ФизическиеЛица.ЭтоГруппа КАК ЭтоГруппа,
            ФизическиеЛица.Наименование КАК Наименование,
            ПРЕДСТАВЛЕНИЕ(УНИКАЛЬНЫЙИДЕНТИФИКАТОР(ФизическиеЛица.Ссылка)) КАК ФизическоеЛицо_Key,
            Пользователи.ПБ24_id_bitrix КАК id_bitrix,
            СведенияОПользователях.ПользовательОС КАК computer_name
        ИЗ
            Справочник.ФизическиеЛица КАК ФизическиеЛица
                ЛЕВОЕ СОЕДИНЕНИЕ Справочник.Пользователи КАК Пользователи
                    ПРАВОЕ СОЕДИНЕНИЕ РегистрСведений.СведенияОПользователях КАК СведенияОПользователях
                    ПО (СведенияОПользователях.Пользователь = Пользователи.Ссылка)
                ПО (Пользователи.ФизическоеЛицо = ФизическиеЛица.Ссылка)
                    И (Пользователи.ПометкаУдаления = ЛОЖЬ)
                    И (Пользователи.Недействителен = ЛОЖЬ)
        ГДЕ
            ФизическиеЛица.ПометкаУдаления = ЛОЖЬ
            И ФизическиеЛица.ЭтоГруппа = ЛОЖЬ

        УПОРЯДОЧИТЬ ПО
            Фамилия
        """
        succ, data_1C = APIERP.get_wet_request(text)
        if succ != 200:
            print(f'update_fiz_users err data_1C')
            return
        data_1C = F.deploy_dict_c(data_1C['data'], 'ФизическоеЛицо_Key', keep_key=True)

        # 17.03.2026
        data_mes = CSQ.custom_request_c(
            CFG.Config.project.db_users,
            f"""SELECT * FROM "ФизическиеЛица";""",
            rez_dict=True)
        if data_mes is None or data_mes == False:
            print(f'update_fiz_users err data_mes')
            return
        data_mes = F.deploy_dict_c(data_mes, 'ФизическоеЛицо_Key', keep_key=True)

        dict_add = dict()
        dict_edit = dict()

        def add_edit(ref, k, v):
            if ref not in dict_edit:
                dict_edit[ref] = dict()
            dict_edit[ref][k] = v

        for ref, vals_1c in data_1C.items():
            if ref not in data_mes:
                dict_add[ref] = vals_1c
                continue
            vals_mes = data_mes[ref]
            for k, v in vals_1c.items():
                if k not in vals_mes:
                    print(f'update_fiz_users err attr {k}')
                    return
                v_mes = vals_mes[k]
                if v != v_mes:
                    add_edit(ref, k, v)

        for ref, vals_mes in data_mes.items():
            if vals_mes['ПометкаУдаления'] == 1:
                continue
            if ref not in data_1C:
                add_edit(ref, 'ПометкаУдаления', True)
                continue

        if dict_edit:
            for ref, dict_vals in dict_edit.items():
                list_k = list(dict_vals.keys())
                list_v = list(dict_vals.values())
                CSQ.custom_request_c(CFG.Config.project.db_users, f"""
                        UPDATE "ФизическиеЛица" 
                SET ({','.join(list_k)})
                    = ({CSQ.questions_for_mask(list_k)})
                            WHERE "ФизическоеЛицо_Key" = '{ref}' ;""", list_of_lists_c=[list_v])
                print(f'ФизическоеЛицо_Key = "{ref}" vals({list_v})')
        if dict_add:
            fields = [list(dict_vals.keys()) for dict_vals in dict_add.values()]
            fields = fields[0]
            list_of_lists = [list(dict_vals.values()) for dict_vals in dict_add.values()]  # 17.03.2026
            CSQ.custom_request_c(CFG.Config.project.db_users, f"""INSERT INTO "ФизическиеЛица"
                              ({','.join(fields)}) 
                              VALUES ({CSQ.questions_for_mask(fields)});""", list_of_lists_c=list_of_lists)

    def get_list_active_users(self, select: Employee_spread_select) -> list[dict]:
        attrs = F.get_all_attrs_with_properties(select)
        select_str = ', '.join(
            [', '.join([f'{tbl}.{field} AS {alias}' for field, alias in wh.items()]) for tbl, wh in attrs.items()])
        text = f"""
            WITH slice AS (SELECT 
            *
            FROM (
                SELECT *,
                       ROW_NUMBER() OVER (
                           PARTITION BY ФизическоеЛицо_Key 
                           ORDER BY Период DESC
                       ) as rn
                FROM КадроваяИстория
            ) AS ranked
            WHERE rn = 1 
              AND Событие != 'Увольнение' or ФизическоеЛицо_Key = "b624edae-ee3c-11e8-80d3-4ccc6a67082d"
              ORDER BY id )  

        SELECT {select_str} FROM  slice
        INNER JOIN places On places.Организация_Key = slice.Организация_Key   
        INNER JOIN Подразделения On Подразделения.Подразделение_Key = slice.Подразделение_Key and   Подразделения.Организация_poki = places.poki
        INNER JOIN ФизическиеЛица On ФизическиеЛица.ФизическоеЛицо_Key = slice.ФизическоеЛицо_Key
        INNER JOIN Должности On Должности.Ref_Key = slice.Должность_Key 
        and Должности.Подразделение_Key = slice.Подразделение_Key  and Должности.Организация_Key = slice.Организация_Key

    """
        return CSQ.custom_request_c(CFG.Config.project.db_users, text, rez_dict=True,
                                    attach_dbs=CFG.Config.project.db_naryad)


class Emploee_db():
    URI = fr'{CFG.Config.project.ERB_BASE_URL}/ERP/hs/SDE/Staff/'

    def __init__(self, db):
        self.db = db

        self.DICT_EMPLOYEE_REGISTR_STATES = \
            F.deploy_dict_c(CSQ.custom_request_c(self.db, f"""
            SELECT * FROM employee_registr_states;""", rez_dict=True), 'name')

    def _add_registr_note(self, id: str, state: str):
        if state not in self.DICT_EMPLOYEE_REGISTR_STATES:
            print(f'ERROR _add_registr_note  {state} not in self.DICT_EMPLOYEE_REGISTR_STATES')
            return False
        state = self.DICT_EMPLOYEE_REGISTR_STATES[state]
        CSQ.custom_request_c(self.db, f"""INSERT INTO employee_registr (user_id,    state, 
         date) VALUES (?,?,?);""", list_of_lists_c=[[id, state, F.now("%Y-%m-%d")]])
        return True

    def update_db(self, db_naryad, write):
        def add_abstract(spis_empolee):
            spis_empolee.append({
                'ФИОПолные': '',
                'ID_ФизЛица': '',
                'Подразделение': '',
                'Должность': '',
                'ГрафикРаботы': '',
                'ВидЗанятости': '',
                'Состояние': '',
                'Организация': '',
                'ДатаИзмененияДолжности': '',
            }
            )
            spis_empolee.append({
                'ФИОПолные': '-',
                'ID_ФизЛица': '',
                'Подразделение': '-',
                'Должность': '-',
                'ГрафикРаботы': 'Абстракт',
                'ВидЗанятости': '',
                'Состояние': '',
                'Организация': '',
                'ДатаИзмененияДолжности': '',
            }
            )
            spis_empolee.append({
                'ФИОПолные': '+',
                'ID_ФизЛица': '',
                'Подразделение': '+',
                'Должность': '+',
                'ГрафикРаботы': 'Абстракт',
                'ВидЗанятости': '',
                'Состояние': '',
                'Организация': '',
                'ДатаИзмененияДолжности': '',
            }
            )
            return spis_empolee

        def prepare_params(fio, dolg, date):

            if F.is_date(date, "%Y-%m-%dT%H:%M:%SZ"):
                date = F.datetostr(F.strtodate(date, "%Y-%m-%dT%H:%M:%SZ"), "%Y-%m-%d")
            fio = fio.strip()
            if not len(fio.split(' ')) == 3:
                fio = f'{fio} _'
            dolg = dolg.replace('.', '').replace('  ', ' ').strip()
            return fio, dolg, date

        list_changes = []
        empolee_base = self._get_data_from_1c()
        # empolee_base = F.load_file_pickle('empolee_base.pickle')

        set_state = set()
        for item in empolee_base:
            set_state.add(item['Состояние'])

        put_db = self.db
        if empolee_base == None:
            print(f'{F.now()} Не получить данные из 1с')
            return
        # F.save_file_pickle('empolee_base.pickle',empolee_base)
        # F.delete_file_c('empolee_base.pickle')
        dict_organiztions = F.deploy_dict_c(CSQ.custom_request_c(db_naryad, f"""SELECT * FROM places""", rez_dict=True),
                                            "Имя")
        spis_empolee = [_ for _ in empolee_base if _['Организация'] in list(dict_organiztions.keys())]

        if spis_empolee == []:
            print(f'{F.now()} Не найдены сотрудники из 1с')
            return

        spis_empolee = add_abstract(spis_empolee)
        # |_| вакант = нет
        # - не нужен = нет
        # + не нужен = есть

        print('employee обновление')
        users_db = CSQ.custom_request_c(put_db, '''SELECT * FROM employee WHERE Статус != "Увольнение"''',
                                        rez_dict=True)
        spis_add = []
        spis_edit = []

        # ================= проверка на увольнение(нет фио в списке)
        for i in range(1, len(users_db)):
            fl_naid = False
            if users_db[i]['Режим'] == 'Абстракт':
                continue
            for user in spis_empolee:
                fio, dolg, date = prepare_params(user['ФИОПолные'], user['Должность'], user['ДатаИзмененияДолжности'])
                if users_db[i]['ID_ФизЛица'] == user['ID_ФизЛица'] and users_db[i]['Должность'] == dolg:
                    fl_naid = True
                    break
            if fl_naid == False:
                list_changes.append(f"{users_db[i]['ФИО']} {users_db[i]['Должность']} уволен")
                if write:
                    CSQ.custom_request_c(put_db,
                                         f'''UPDATE employee SET (Статус,ДатаИзмененияДолжности) 
                                         = ("Увольнение","{F.now("%Y-%m-%d")}") WHERE Пномер = {users_db[i]['Пномер']} ''')
                    if not self._add_registr_note(users_db[i]['ID_ФизЛица'], "Увольнение"):
                        return
        if len(list_changes) == 0:
            print('Увольнение не найдены')
        # ==================== проверка на устройство(нет фио в бд)
        for user in spis_empolee:
            fio, dolg, date = prepare_params(user['ФИОПолные'], user['Должность'], user['ДатаИзмененияДолжности'])
            podr = user['Подразделение']
            fl_naid = False
            profile = None
            gender = user['ID_ФизЛица']  # 28.11.2025
            for user_db in users_db:
                if user_db['ФИО'] != 'Абстракт' and dolg == user_db['Должность'] and fio == user_db['ФИО'] and user_db[
                    'Компания'] == "":
                    if user_db['ID_ФизЛица'] == '':
                        user_db['ID_ФизЛица'] = user['ID_ФизЛица']
                        user_db['Компания'] = user['Организация']
                        CSQ.custom_request_c(self.db, f"""UPDATE employee SET (ID_ФизЛица,Компания) = 
                        ("{user['ID_ФизЛица']}","{user['Организация']}") WHERE Пномер={user_db['Пномер']};""")
                    else:
                        user_db['Компания'] = user['Организация']
                        CSQ.custom_request_c(
                            self.db,
                            f"""UPDATE employee SET Компания = {user['Организация']!r} WHERE Пномер = {user_db['Пномер']};""")

                if user['ID_ФизЛица'] == user_db['ID_ФизЛица'] and dolg == user_db['Должность'] and user_db[
                    'Статус'] != 'Увольнение':
                    fl_naid = True
                    profile = user_db
                    break
            if fl_naid:
                if profile is not None and profile['ФИО'] != fio:
                    CSQ.custom_request_c(self.db, f"""UPDATE employee SET ФИО = ? WHERE Пномер = ?;""",
                                         list_of_lists_c=[fio, profile['Пномер']])
            else:
                spis_add.append([fio, dolg, user['Состояние'], user['Подразделение'], user['ГрафикРаботы'],
                                 user['Организация'], user['ID_ФизЛица'], user['ВидЗанятости'], date, gender])
                list_changes.append(f'Добавлен {user}')
        if len(list_changes) == 0:
            print('Новые сотрудники не найдены')

        if write:
            if len(spis_add) > 0:
                custom_request_c = f"""INSERT INTO employee
                                                          ( ФИО,
                                                            Должность,
                                                            Статус,
                                                            Подразделение,
                                                            Режим,
                                                            Компания,
                                                            ID_ФизЛица,
                                                            ВидЗанятости,
                                                            ДатаИзмененияДолжности,
                                                            gender)
                                                          VALUES ({CSQ.questions_for_mask(['' for _ in range(len(spis_add[0]))])});"""
                CSQ.custom_request_c(put_db, custom_request_c, list_of_lists_c=spis_add)
            for item in spis_add:
                if not self._add_registr_note(item[6], item[2]):
                    return
        # ==================== проверка на режим и подразделение
        for user in spis_empolee:
            fio, dolg, date = prepare_params(user['ФИОПолные'], user['Должность'], user['ДатаИзмененияДолжности'])
            pass
            for user_db in users_db:
                if user_db['Статус'] == 'Увольнение' or user_db['Режим'] == 'Абстракт':
                    continue
                if user['ID_ФизЛица'] == user_db['ID_ФизЛица'] and dolg == user_db['Должность']:
                    if write:
                        if user['Подразделение'] != user_db['Подразделение']:
                            CSQ.custom_request_c(put_db,
                                                 f"""UPDATE employee SET Подразделение = {user['Подразделение']!r}
                                                     WHERE Пномер = {user_db['Пномер']}""")
                        if user['Состояние'] != user_db['Статус']:
                            CSQ.custom_request_c(put_db,
                                                 f"""UPDATE employee SET Статус = '{user['Состояние']}'
                                                                            WHERE Пномер = {user_db['Пномер']}""")
                            if not self._add_registr_note(user['ID_ФизЛица'], user['Состояние']):
                                return
                        if user['ГрафикРаботы'] != user_db['Режим']:
                            CSQ.custom_request_c(put_db,
                                                 f"""UPDATE employee SET Режим = "{user['ГрафикРаботы']}" 
                                                     WHERE Пномер = {user_db['Пномер']}""")
                        if user['ВидЗанятости'] != user_db['ВидЗанятости']:
                            CSQ.custom_request_c(put_db,
                                                 f"""UPDATE employee SET 
                                                    ВидЗанятости = ? 
                                                     WHERE Пномер = {user_db['Пномер']}""",
                                                 list_of_lists_c=[[user['ВидЗанятости']]])
                    else:
                        if user['Подразделение'] != user_db['Подразделение']:
                            list_changes.append(
                                f"{fio} Подразд. Было {user_db['Подразделение']}     Стало {user['Подразделение']}")
                        if user['ГрафикРаботы'] != user_db['Режим']:
                            list_changes.append(
                                f"{fio} Режим. Было {user_db['Режим']}     Стало {user['ГрафикРаботы']}")
                        if user['ВидЗанятости'] != user_db['ВидЗанятости']:
                            list_changes.append(
                                f"{fio} ВидЗанятости. Было {user_db['ВидЗанятости']}     Стало {user['ВидЗанятости']}")
                    break
        if len(list_changes) == 0:
            print('Изменения состояйний не обнаружено')
        if not write:
            # print(pprint.pformat(list_changes))
            return list_changes
        else:
            print(pprint.pformat(list_changes))
            list_from_empl = CSQ.custom_request_c(put_db,
                                                  f"""SELECT DISTINCT Должность, Подразделение, Компания FROM 
                                        employee WHERE Компания != '' and Подразделение not in ("+","-")""",
                                                  rez_dict=True)
            list_from_etaps = CSQ.custom_request_c(db_naryad,
                                                   f"""SELECT DISTINCT Должность, 
                                                   Подразделение, Производство FROM dolgn_etap """,
                                                   rez_dict=True)
            list_add = []
            for item in list_from_empl:
                fl_naid = False
                for item_et in list_from_etaps:
                    if (item['Должность'] == item_et['Должность'] and item['Подразделение'] == item_et['Подразделение']
                            and item['Компания'] == item_et['Производство']):
                        fl_naid = True
                        break
                if fl_naid == False:
                    list_add.append([item['Должность'], item['Подразделение'], item['Компания']])
            if len(list_add) > 0:
                CSQ.custom_request_c(db_naryad, f"""INSERT INTO dolgn_etap
                                      (Должность, Подразделение,Производство)
                                      VALUES (?, ?, ?);""", list_of_lists_c=list_add)
            return

    @classmethod
    def get_info_user(cls, fio: str):
        try:
            import requests
        except:
            print('_get_data_from_1c err не устанволен requests')
        user = 'Obmen_proizv'
        password = 'nE6zamap'
        postfix = f'?Организация=Пауэрз&ФИОПолные={fio}'
        try:
            response = requests.get(Emploee_db.URI + fio, auth=(user, password))
            list_of_dicts = eval(F.convert_binary_to_data(response.content))
            return list_of_dicts
        except:
            pass

    def _get_data_from_1c(self):
        try:
            import requests
        except:
            print('_get_data_from_1c err не устанволен requests')
        session = requests.Session()
        user = 'Obmen_proizv'
        password = 'nE6zamap'
        try:
            response = requests.get(self.URI, auth=(user, password))
            list_of_dicts = eval(F.convert_binary_to_data(response.content))
            return list_of_dicts
        except:
            pass

    def get_gender(self, ref_key_phys: str):
        """Возвращает пол человека по uuid физ лица
            :ref_key_phys  uuid физ лица
        """
        client = ODAT.OrdersComposit()
        code, response = client.get_response(
            f'Catalog_ФизическиеЛица(guid{ref_key_phys!r})',
            wet_filtr='$select=Пол',
            with_cod=True
        )
        if code != 200:
            return
        return response['Пол']


class File_db():
    def __init__(self, db, table_name):
        self.db = db
        self.table_name = table_name

    def add_file(self, path_f):
        pass

    def open_file(self, s_nom):
        pass


# ++ 06.06.2025 (по задаче 100055177 )
def get_db_rows_pl_etaps(pnom_or_pnoms: int | list[int]):
    db_kplan = CFG.Config.project.db_kplan
    where = f'WHERE "Пномер" = %s' % str(pnom_or_pnoms)
    one = True
    if isinstance(pnom_or_pnoms, list):
        if len(pnom_or_pnoms) == 0:
            where = ''
        else:
            joined_pks = CSQ.prepare_list_to_tuple(pnom_or_pnoms)
            where = f'WHERE "Пномер" in ({joined_pks})'
        one = False
    request = f"""
                                SELECT 
                                    "plan"."Пномер", 
                                    "plan"."Пдата_зав_вспом", 
                                    "plan"."Пдата_нач_вспом", 
                                  "пл_заг"."ПДата_зав_заг", 
                                  "пл_заг"."ПДата_нач_заг",
                                  "пл_мех"."Пдата_зав_мехобр", 
                                  "пл_мех"."Пдата_нач_мехобр",
                                  "пл_сб"."Пдата_зав_сб", 
                                  "пл_сб"."Пдата_нач_сб",
                                  "пл_покр"."Пдата_зав_покр", 
                                  "пл_покр"."Пдата_нач_покр",
                                  "пл_компл"."ПДата_зав_комплект_упаковки",  
                                  "пл_компл"."ПДата_нач_комплект_упаковки",
                                  "пл_отк"."Пдата_зав_контр",  
                                  "пл_отк"."Пдата_нач_контр",
                                   "пл_топ"."Пдата_зав_ТД",  
                                   "пл_топ"."Пдата_нач_ТД",
                                   "пл_чпу"."ПДата_зав_чпу",  
                                   "пл_чпу"."ПДата_нач_чпу",


                                    "пл_топ"."Пдата_нач_ТД" AS "пл_топ.Пдата_нач_ТД", 
                                    "пл_топ"."Пдата_зав_ТД" AS "пл_топ.Пдата_зав_ТД",
                                    "plan"."Пдата_зав_вспом" AS "plan.Пдата_зав_вспом", 
                                    "plan"."Пдата_нач_вспом" AS "plan.Пдата_нач_вспом",  
                                    "пл_заг"."ПДата_зав_заг" AS "пл_заг.ПДата_зав_заг",  
                                    "пл_заг"."ПДата_нач_заг" AS "пл_заг.ПДата_нач_заг", 
                                    "пл_мех"."Пдата_зав_мехобр" AS "пл_мех.Пдата_зав_мехобр", 
                                    "пл_мех"."Пдата_нач_мехобр" AS "пл_мех.Пдата_нач_мехобр", 
                                    "пл_сб"."Пдата_зав_сб" AS "пл_сб.Пдата_зав_сб", 
                                    "пл_сб"."Пдата_нач_сб" AS "пл_сб.Пдата_нач_сб", 
                                    "пл_покр"."Пдата_зав_покр" AS "пл_покр.Пдата_зав_покр", 
                                    "пл_покр"."Пдата_нач_покр" AS "пл_покр.Пдата_нач_покр", 
                                    "пл_компл"."ПДата_зав_комплект_упаковки" AS "пл_компл.ПДата_зав_комплект_упаковки",  
                                    "пл_компл"."ПДата_нач_комплект_упаковки" AS "пл_компл.ПДата_нач_комплект_упаковки",
                                    "пл_отк"."Пдата_зав_контр" AS "пл_отк.Пдата_зав_контр",  
                                    "пл_отк"."Пдата_нач_контр" AS "пл_отк.Пдата_нач_контр",
                                    "пл_чпу"."ПДата_нач_чпу" AS "пл_чпу.ПДата_нач_чпу",

                                    пл_сб.Нчас_слсб AS "пл_сб.Нчас_слсб",
                                    пл_сб.Фчас_слсб AS "пл_сб.Фчас_слсб",
                                    пл_сб.Нчас_св AS "пл_сб.Нчас_св",
                                    пл_сб.Фчас_св AS "пл_сб.Фчас_св",
                                    пл_сб.Нчас_зач AS "пл_сб.Нчас_зач",
                                    пл_сб.Фчас_зач AS "пл_сб.Фчас_зач",

                                    "пл_топ"."Фдата_нач_ТД" AS "пл_топ.Фдата_нач_ТД", 
                                    "пл_топ"."Фдата_зав_ТД" AS "пл_топ.Фдата_зав_ТД",
                                    "plan"."Фдата_зав_вспом" AS "plan.Фдата_зав_вспом", 
                                    "plan"."Фдата_нач_вспом" AS "plan.Фдата_нач_вспом",  
                                    "пл_заг"."ФДата_зав_заг" AS "пл_заг.ФДата_зав_заг", 
                                    "пл_заг"."ФДата_нач_заг" AS "пл_заг.ФДата_нач_заг", 
                                    "пл_мех"."Фдата_зав_мехобр" AS "пл_мех.Фдата_зав_мехобр", 
                                    "пл_мех"."Фдата_нач_мехобр" AS "пл_мех.Фдата_нач_мехобр", 
                                    "пл_сб"."Фдата_зав_сб" AS "пл_сб.Фдата_зав_сб", 
                                    "пл_сб"."Фдата_нач_сб" AS "пл_сб.Фдата_нач_сб", 
                                    "пл_покр"."Фдата_зав_покр" AS "пл_покр.Фдата_зав_покр", 
                                    "пл_покр"."Фдата_нач_покр" AS "пл_покр.Фдата_нач_покр", 
                                    "пл_компл"."ФДата_зав_комплект_упаковки" AS "пл_компл.ФДата_зав_комплект_упаковки", 
                                    "пл_компл"."ФДата_нач_комплект_упаковки" AS "пл_компл.ФДата_нач_комплект_упаковки", 
                                    "пл_отк"."Фдата_зав_контр" AS "пл_отк.Фдата_зав_контр", 
                                    "пл_отк"."Фдата_нач_контр" AS "пл_отк.Фдата_нач_контр", 
                                    "пл_чпу"."ФДата_нач_чпу" AS "пл_чпу.ФДата_нач_чпу", 
                                    "пл_чпу"."ФДата_зав_чпу" AS "пл_чпу.ФДата_зав_чпу", 

                                    "пл_топ"."Нчас_ТД" AS "пл_топ.Нчас_ТД", 
                                    "пл_топ"."Фчас_ТД" AS "пл_топ.Фчас_ТД", 
                                    "пл_заг"."Нчас_заг" AS "пл_заг.Нчас_заг", 
                                    "пл_заг"."Фчас_заг" AS "пл_заг.Фчас_заг", 
                                    "пл_мех"."Нчас_мехобр" AS "пл_мех.Нчас_мехобр", 
                                    "пл_мех"."Фчас_мехобр" AS "пл_мех.Фчас_мехобр", 
                                    "пл_сб"."Нчас_сб" AS "пл_сб.Нчас_сб", 
                                    "пл_сб"."Фчас_сб" AS "пл_сб.Фчас_сб", 
                                    "пл_покр"."Нчас_покр" AS "пл_покр.Нчас_покр", 
                                    "пл_покр"."Фчас_покр" AS "пл_покр.Фчас_покр", 
                                    "пл_компл"."Нчас_упаковки" AS "пл_компл.Нчас_упаковки", 
                                    "пл_компл"."Фчас_упаковки" AS "пл_компл.Фчас_упаковки", 
                                    "пл_отк"."Нчас_контр" AS "пл_отк.Нчас_контр", 
                                    "пл_отк"."Фчас_контр" AS "пл_отк.Фчас_контр", 
                                    "plan"."Нчас_вспом" AS "plan.Нчас_вспом", 
                                    "plan"."Фчас_вспом" AS "plan.Фчас_вспом",
                                    "пл_чпу"."Фчас_чпу" AS "пл_чпу.Фчас_чпу",

                                    "пл_рскр"."Нчас_рскр" AS "пл_рскр.Нчас_рскр", 
                                    "пл_оснтк"."Нчас_оснтк" AS "пл_оснтк.Нчас_оснтк", 
                                    "пл_швк"."Нчас_швк" AS "пл_швк.Нчас_швк", 
                                    "пл_сбтк"."Нчас_сбтк" AS "пл_сбтк.Нчас_сбтк", 
                                    "пл_сбмл"."Нчас_сбмл" AS "пл_сбмл.Нчас_сбмл", 
                                    "пл_нбвк"."Нчас_нбвк" AS "пл_нбвк.Нчас_нбвк", 
                                    "пл_свг"."Нчас_свг" AS "пл_свг.Нчас_свг", 
                                    "пл_сббси"."Нчас_сббси" AS "пл_сббси.Нчас_сббси", 
                                    "пл_упквк"."Нчас_упквк" AS "пл_упквк.Нчас_упквк", 
                                    "пл_кмпл"."Нчас_кмпл" AS "пл_кмпл.Нчас_кмпл", 
                                    "пл_откк"."Нчас_откк" AS "пл_откк.Нчас_откк", 
                                    "пл_чпу"."Нчас_чпу" AS "пл_чпу.Нчас_чпу", 

                                    "пл_рскр"."Фчас_рскр" AS "пл_рскр.Фчас_рскр", 
                                    "пл_оснтк"."Фчас_оснтк" AS "пл_оснтк.Фчас_оснтк", 
                                    "пл_швк"."Фчас_швк" AS "пл_швк.Фчас_швк", 
                                    "пл_сбтк"."Фчас_сбтк" AS "пл_сбтк.Фчас_сбтк", 
                                    "пл_сбмл"."Фчас_сбмл" AS "пл_сбмл.Фчас_сбмл", 
                                    "пл_нбвк"."Фчас_нбвк" AS "пл_нбвк.Фчас_нбвк", 
                                    "пл_свг"."Фчас_свг" AS "пл_свг.Фчас_свг", 
                                    "пл_сббси"."Фчас_сббси" AS "пл_сббси.Фчас_сббси", 
                                    "пл_упквк"."Фчас_упквк" AS "пл_упквк.Фчас_упквк", 
                                    "пл_кмпл"."Фчас_кмпл" AS "пл_кмпл.Фчас_кмпл", 
                                    "пл_откк"."Фчас_откк" AS "пл_откк.Фчас_откк", 

                                    "пл_рскр"."ПДата_нач_рскр" AS "пл_рскр.ПДата_нач_рскр", 
                                    "пл_оснтк"."ПДата_нач_оснтк" AS "пл_оснтк.ПДата_нач_оснтк", 
                                    "пл_швк"."ПДата_нач_швк" AS "пл_швк.ПДата_нач_швк", 
                                    "пл_сбтк"."ПДата_нач_сбтк" AS "пл_сбтк.ПДата_нач_сбтк", 
                                    "пл_сбмл"."ПДата_нач_сбмл" AS "пл_сбмл.ПДата_нач_сбмл", 
                                    "пл_нбвк"."ПДата_нач_нбвк" AS "пл_нбвк.ПДата_нач_нбвк", 
                                    "пл_свг"."ПДата_нач_свг" AS "пл_свг.ПДата_нач_свг", 
                                    "пл_сббси"."ПДата_нач_сббси" AS "пл_сббси.ПДата_нач_сббси", 
                                    "пл_упквк"."ПДата_нач_упквк" AS "пл_упквк.ПДата_нач_упквк", 
                                    "пл_кмпл"."ПДата_нач_кмпл" AS "пл_кмпл.ПДата_нач_кмпл", 
                                    "пл_откк"."ПДата_нач_откк" AS "пл_откк.ПДата_нач_откк", 

                                    "пл_рскр"."ПДата_зав_рскр" AS "пл_рскр.ПДата_зав_рскр", 
                                    "пл_оснтк"."ПДата_зав_оснтк" AS "пл_оснтк.ПДата_зав_оснтк", 
                                    "пл_швк"."ПДата_зав_швк" AS "пл_швк.ПДата_зав_швк", 
                                    "пл_сбтк"."ПДата_зав_сбтк" AS "пл_сбтк.ПДата_зав_сбтк", 
                                    "пл_сбмл"."ПДата_зав_сбмл" AS "пл_сбмл.ПДата_зав_сбмл", 
                                    "пл_нбвк"."ПДата_зав_нбвк" AS "пл_нбвк.ПДата_зав_нбвк", 
                                    "пл_свг"."ПДата_зав_свг" AS "пл_свг.ПДата_зав_свг", 
                                    "пл_сббси"."ПДата_зав_сббси" AS "пл_сббси.ПДата_зав_сббси", 
                                    "пл_упквк"."ПДата_зав_упквк" AS "пл_упквк.ПДата_зав_упквк", 
                                    "пл_кмпл"."ПДата_зав_кмпл" AS "пл_кмпл.ПДата_зав_кмпл", 
                                    "пл_откк"."ПДата_зав_откк" AS "пл_откк.ПДата_зав_откк", 
                                    "пл_чпу"."ПДата_зав_чпу" AS "пл_чпу.ПДата_зав_чпу", 

                                    "пл_рскр"."ФДата_нач_рскр" AS "пл_рскр.ФДата_нач_рскр", 
                                    "пл_оснтк"."ФДата_нач_оснтк" AS "пл_оснтк.ФДата_нач_оснтк", 
                                    "пл_швк"."ФДата_нач_швк" AS "пл_швк.ФДата_нач_швк", 
                                    "пл_сбтк"."ФДата_нач_сбтк" AS "пл_сбтк.ФДата_нач_сбтк", 
                                    "пл_сбмл"."ФДата_нач_сбмл" AS "пл_сбмл.ФДата_нач_сбмл", 
                                    "пл_нбвк"."ФДата_нач_нбвк" AS "пл_нбвк.ФДата_нач_нбвк", 
                                    "пл_свг"."ФДата_нач_свг" AS "пл_свг.ФДата_нач_свг", 
                                    "пл_сббси"."ФДата_нач_сббси" AS "пл_сббси.ФДата_нач_сббси", 
                                    "пл_упквк"."ФДата_нач_упквк" AS "пл_упквк.ФДата_нач_упквк", 
                                    "пл_кмпл"."ФДата_нач_кмпл" AS "пл_кмпл.ФДата_нач_кмпл", 
                                    "пл_откк"."ФДата_нач_откк" AS "пл_откк.ФДата_нач_откк", 

                                    "пл_рскр"."ФДата_зав_рскр" AS "пл_рскр.ФДата_зав_рскр", 
                                    "пл_оснтк"."ФДата_зав_оснтк" AS "пл_оснтк.ФДата_зав_оснтк", 
                                    "пл_швк"."ФДата_зав_швк" AS "пл_швк.ФДата_зав_швк", 
                                    "пл_сбтк"."ФДата_зав_сбтк" AS "пл_сбтк.ФДата_зав_сбтк", 
                                    "пл_сбмл"."ФДата_зав_сбмл" AS "пл_сбмл.ФДата_зав_сбмл", 
                                    "пл_нбвк"."ФДата_зав_нбвк" AS "пл_нбвк.ФДата_зав_нбвк", 
                                    "пл_свг"."ФДата_зав_свг" AS "пл_свг.ФДата_зав_свг", 
                                    "пл_сббси"."ФДата_зав_сббси" AS "пл_сббси.ФДата_зав_сббси", 
                                    "пл_упквк"."ФДата_зав_упквк" AS "пл_упквк.ФДата_зав_упквк", 
                                    "пл_кмпл"."ФДата_зав_кмпл" AS "пл_кмпл.ФДата_зав_кмпл", 
                                    "пл_откк"."ФДата_зав_откк" AS "пл_откк.ФДата_зав_откк",

                                    "пл_заг"."Дата_обесп_заг" AS "пл_заг.Дата_обесп_заг",
                                    "пл_компл"."Дата_обесп_компл" AS "пл_компл.Дата_обесп_компл",
                                    "пл_сб"."Дата_обесп_сб" AS "пл_сб.Дата_обесп_сб",
                                    "пл_покр"."Дата_обесп_покр" AS "пл_покр.Дата_обесп_покр",
                                    "пл_мех"."Дата_обесп_мех" AS "пл_мех.Дата_обесп_мех",
                                    "пл_отк"."Дата_обесп_отк" AS "пл_отк.Дата_обесп_отк",
                                    "пл_рскр"."Дата_обесп_рскр" AS "пл_рскр.Дата_обесп_рскр",
                                    "пл_оснтк"."Дата_обесп_оснтк" AS "пл_оснтк.Дата_обесп_оснтк",
                                    "пл_швк"."Дата_обесп_швк" AS "пл_швк.Дата_обесп_швк",
                                    "пл_сбтк"."Дата_обесп_сбтк" AS "пл_сбтк.Дата_обесп_сбтк",
                                    "пл_сбмл"."Дата_обесп_сбмл" AS "пл_сбмл.Дата_обесп_сбмл",
                                    "пл_нбвк"."Дата_обесп_нбвк" AS "пл_нбвк.Дата_обесп_нбвк",
                                    "пл_свг"."Дата_обесп_свг" AS "пл_свг.Дата_обесп_свг",
                                    "пл_сббси"."Дата_обесп_сббси" AS "пл_сббси.Дата_обесп_сббси",
                                    "пл_упквк"."Дата_обесп_упквк" AS "пл_упквк.Дата_обесп_упквк",
                                    "пл_кмпл"."Дата_обесп_кмпл" AS "пл_кмпл.Дата_обесп_кмпл",
                                    "пл_откк"."Дата_обесп_откк" AS "пл_откк.Дата_обесп_откк",
                                    "пл_чпу"."Дата_обесп_чпу" AS "пл_чпу.Дата_обесп_чпу"
                                FROM plan 
                                INNER JOIN "пл_топ" ON "plan"."Пномер" = "пл_топ"."НомПл"
                                INNER JOIN "пл_заг" ON "plan"."Пномер" = "пл_заг"."НомПл"
                                INNER JOIN "пл_мех" ON "plan"."Пномер" = "пл_мех"."НомПл"
                                INNER JOIN "пл_сб" ON "plan"."Пномер" = "пл_сб"."НомПл"
                                INNER JOIN "пл_покр" ON "plan"."Пномер" = "пл_покр"."НомПл"
                                INNER JOIN "пл_компл" ON "plan"."Пномер" = "пл_компл"."НомПл" 
                                INNER JOIN "пл_отк" ON "plan"."Пномер" = "пл_отк"."НомПл" 
                                INNER JOIN "пл_рскр" ON "пл_рскр"."НомПл" = "plan"."Пномер"
                                INNER JOIN "пл_оснтк" ON "пл_оснтк"."НомПл" = "plan"."Пномер"
                                INNER JOIN "пл_швк" ON "пл_швк"."НомПл" = "plan"."Пномер"
                                INNER JOIN "пл_сбтк" ON "пл_сбтк"."НомПл" = "plan"."Пномер"
                                INNER JOIN "пл_сбмл" ON "пл_сбмл"."НомПл" = "plan"."Пномер"
                                INNER JOIN "пл_нбвк" ON "пл_нбвк"."НомПл" = "plan"."Пномер"
                                INNER JOIN "пл_свг" ON "пл_свг"."НомПл" = "plan"."Пномер"
                                INNER JOIN "пл_сббси" ON "пл_сббси"."НомПл" = "plan"."Пномер"
                                INNER JOIN "пл_упквк" ON "пл_упквк"."НомПл" = "plan"."Пномер"
                                INNER JOIN "пл_кмпл" ON "пл_кмпл"."НомПл" = "plan"."Пномер"
                                INNER JOIN "пл_откк" ON "пл_откк"."НомПл" = "plan"."Пномер"
                                INNER JOIN "пл_чпу" ON "пл_чпу"."НомПл" = "plan"."Пномер"
                                {where};"""  # 22.10.25
    return CSQ.custom_request_c(db_kplan, request, rez_dict=True, one=one)


# --06.06.2025 (по задаче 100055177 )

class _Pozition_base():

    def calc_additional_fields(self) -> set[str]:
        if getattr(self, '_additional_fields', None) is None:
            pre_additional_fields = CSQ.custom_request_c(CFG.Config.project.db_users, f"""SELECT name from group_vid_rab_for_plan
            INNER JOIN podrazdel ON podrazdel.Пномер = group_vid_rab_for_plan.num_podr 
            WHERE subord = 1 and podrazdel.poki in (NULL, {CFG.Config.place.poki})""", one_column=True, hat_c=False,
                                                         attach_dbs=CFG.Config.project.db_kplan)
            additional_fields = []
            for field in pre_additional_fields:
                additional_fields.append(field)
                additional_fields.append(field.replace('.Нчас', '.Фчас'))

            return set(additional_fields)


class Pozitions(_Pozition_base):
    def __init__(self, p_noms: list, db_kpl, db_naryad, db_resxml, db_users, parent_self=None, load_loacal_graf=False,
                 load_day_plan=False, list_names_preload_tbls: list | None = None):

        if p_noms == []:
            postfix_pnoms = ''
            postfix_pnoms_dates = ''
        else:
            postfix_pnoms = f''' WHERE plan.Пномер in ({CSQ.prepare_list_to_tuple(p_noms)})'''
            postfix_pnoms_dates = f""" 
                          WHERE Пномер in ({CSQ.prepare_list_to_tuple(p_noms)})"""

        postfix_local_graf = ''
        postfix_day_plan = ''
        postfix_local_graf_inner = ''
        if load_loacal_graf:
            postfix_local_graf = f', gant_poz.data_gant as local_graf'
            postfix_local_graf_inner = f', gant_poz ON gant_poz.id_poz = plan.Пномер'
        if load_day_plan:
            postfix_day_plan = f', plan.fact_jurnal_blolb_data'
        request = f"""
                SELECT 
                plan.Пномер,
                plan.Дата_внесения, 
                plan.Позиция, 
                plan.Направление_деятельности, 
                plan.Статус, 
                plan.Статус_норм, 
                plan.Фдата_получения_КД, 
                plan.МК, 
                plan.Нчас_заявка_мат, 
                plan.Пдата_нач_заявка_мат, 
                plan.Пдата_зав_заявка_мат, 
                plan.Фчас_заявка_мат, 
                plan.Фдата_нач_заявка_мат, 
                plan.Фдата_зав_заявка_мат, 
                plan.Нчас_заявка_аутсорс, 
                plan.Пдата_нач_заявка_аутсорс, 
                plan.Пдата_зав_заявка_аутсорс, 
                plan.Фчас_заявка_аутсорс, 
                plan.Фдата_нач_заявка_аутсорс, 
                plan.Фдата_зав_заявка_аутсорс, 
                plan.Нчас_вспом, 
                plan.Пдата_нач_вспом, 
                plan.Пдата_зав_вспом, 
                plan.Фчас_вспом, 
                plan.Фдата_нач_вспом, 
                plan.Фдата_зав_вспом, 
                plan.Фчас_доп_раб, 
                знпр.Этапы_ЕРП, 
                plan.Готовность_ПУ, 
                plan.Постановка_в_план, 
                plan.Примечание, 
                plan.Приоритет{postfix_local_graf}{postfix_day_plan} 

                 FROM plan INNER JOIN пл_оуп ON пл_оуп.НомПл = plan.Пномер,
                 знпр ON знпр.s_num = пл_оуп.Пномер_ЗП{postfix_local_graf_inner}  {postfix_pnoms}
                ;"""
        rows = CSQ.custom_request_c(db_kpl, request, rez_dict=True)  # 06.06.2025 (по задаче 100055177 )
        if rows is None:
            raise ValueError(f'error request Pozitions')

        data_etaps = F.deploy_dict_c(get_db_rows_pl_etaps(p_noms), 'Пномер')

        # rows_dates_etaps = CSQ.custom_request_c(db_kpl, request, rez_dict=True)
        self.parent_self = parent_self
        self.dict_pozs: dict[int, Pozition] = dict()
        self.additional_fields = self.calc_additional_fields()
        self._dict_kpl_table: dict[list] = dict()

        if list_names_preload_tbls:
            for tbl_name in list_names_preload_tbls:
                request = f"""
                                    SELECT * FROM {tbl_name} 
                                    WHERE НомПл in ({CSQ.prepare_list_to_tuple(p_noms)});"""
                resp = CSQ.custom_request_c(db_kpl, request, rez_dict=True)
                dict_data_resp = F.deploy_dict_c(resp, "НомПл")
                self._dict_kpl_table[tbl_name] = dict_data_resp

                if tbl_name == 'пл_оуп':
                    request = f"""  SELECT пл_оуп.НомПл as _пл_оупНомПл,  знпр.* FROM пл_оуп  
                                INNER JOIN знпр ON знпр.s_num = пл_оуп.Пномер_ЗП
                                 WHERE пл_оуп.НомПл in ({CSQ.prepare_list_to_tuple(p_noms)});"""
                    resp = CSQ.custom_request_c(db_kpl, request, rez_dict=True)
                    dict_data_resp = F.deploy_dict_c(resp, "_пл_оупНомПл")
                    self._dict_kpl_table['знпр'] = dict_data_resp

        for i, item in enumerate(rows):
            row_dates_etaps = data_etaps.get(item['Пномер'])
            tmp_poz = Pozition(item, db_kpl, db_naryad, db_resxml, db_users, self.parent_self,
                               row_dates_etaps=row_dates_etaps,
                               load_loacal_graf=load_loacal_graf,
                               load_day_plan=load_day_plan,
                               additional_fields=self.additional_fields,
                               )
            for tbl_name, list_data in self._dict_kpl_table.items():
                if tbl_name == 'знпр':
                    continue
                if tbl_name == 'пл_оуп':
                    tmp_poz.load_kpl_table(tbl_name, preload_row=list_data[tmp_poz.Пномер],
                                           preload_znpr=self._dict_kpl_table['знпр'][tmp_poz.Пномер])
                else:
                    tmp_poz.load_kpl_table(tbl_name, preload_row=list_data[tmp_poz.Пномер])

            self.dict_pozs[item['Пномер']] = tmp_poz

    def __repr__(self):
        try:
            keys = list(self.dict_pozs.keys())

            statii = []
            for p in list(self.dict_pozs.values())[:20]:  # ограничение чтобы не убить лог
                if hasattr(p, "Статус"):
                    statii.append(p.Статус)

            return (
                f"Pozitions("
                f"count={len(keys)}, "
                f"mk_count={sum(1 for p in self.dict_pozs.values() if getattr(p, 'МК', None))}, "
                f"sample_statuses={set(statii)})"
            )
        except Exception as e:
            return f"Pozitions(<repr_error {type(e).__name__}>)"

    def load_kpl_table(self, name_table):

        request = f""" 
                                SELECT * FROM {name_table} 
                                WHERE НомПл in ({CSQ.prepare_list_to_tuple(list(self.dict_pozs.keys()))});"""

        rows = CSQ.custom_request_c(CFG.Config.project.db_kplan, request, rez_dict=True)
        if name_table == 'пл_оуп':
            request = f"""
                    SELECT * FROM 
                    знпр 
                    WHERE знпр.s_num in ({CSQ.prepare_list_to_tuple([_['Пномер_ЗП'] for _ in rows])});"""
            rows_оуп = CSQ.custom_request_c(CFG.Config.project.db_kplan, request, rez_dict=True)
            row_оуп_zero = CSQ.dict_zero_val_row(CFG.Config.project.db_kplan, 'знпр')

        for num_poz, poz in self.dict_pozs.items():
            poz.dict_tables[name_table] = dict()
            row = None
            for row_iter in rows:
                if row_iter['НомПл'] == num_poz:
                    row = row_iter
            if row is None:
                raise ValueError(f'Pozitions: load_kpl_table row is None')

            for key in row.keys():
                exec(f'poz.dict_tables["{name_table}"]["{key.replace(".", "_")}"] = row[key]')

            if name_table == 'пл_оуп':
                row_оуп = None
                for row_iter_оуп in rows_оуп:
                    if row_iter_оуп['s_num'] == row['Пномер_ЗП']:
                        row_оуп = row_iter_оуп

                if row_iter_оуп is None:
                    row_оуп = row_оуп_zero
                else:
                    for key in row_оуп.keys():
                        field = key.replace(".", "_")
                        if field in poz.dict_tables[name_table]:
                            poz.dict_tables[name_table][f'{field}_base'] = poz.dict_tables[name_table][field]
                        exec(f'poz.dict_tables["{name_table}"]["{field}"] = row_оуп[key]')


class Pozition(_Pozition_base):
    def __init__(self, p_nom_or_row_preload, db_kpl: None = None, db_naryad: None = None, db_resxml: None = None,
                 db_users: None = None, parent_self=None,
                 load_loacal_graf=False, row_dates_etaps=None, load_day_plan=False, **kwargs):

        self._additional_fields = kwargs.get('additional_fields', None)
        if self._additional_fields is None:
            self._additional_fields = self.calc_additional_fields()

        db_naryad = CFG.Config.project.db_naryad
        db_resxml = CFG.Config.project.db_resxml
        db_users = CFG.Config.project.db_users
        db_kpl = CFG.Config.project.db_kplan

        if p_nom_or_row_preload is None:
            raise ValueError(f'Pozition init-> p_nom_or_row_preload is None')
        if db_kpl == None:
            db_kpl = CFG.Config.project.db_kplan
        if db_naryad == None:
            db_naryad = CFG.Config.project.db_naryad
        if db_resxml == None:
            db_resxml = CFG.Config.project.db_resxml
        if db_users == None:
            db_users = CFG.Config.project.db_users

        def get_data_etaps(Пномер):  # 06.06.2025 (по задаче 100055177 )

            if isinstance(Пномер, int):
                resp = get_db_rows_pl_etaps(Пномер)

            else:
                resp = row_dates_etaps
            row_dates_etap = {k: v for k, v in resp.items() if 'пдата_' in k.lower() and '.' not in k}
            row_dates_etap_fact = {k: v for k, v in resp.items() if 'фдата_' in k.lower()}
            row_dates_etap_plan = {k: v for k, v in resp.items() if 'пдата_' in k.lower() and '.' in k}
            row_time_etap = {k: v for k, v in resp.items() if
                             'час_' in k.lower() and k not in self._additional_fields}
            row_time_add_etap = {k: v for k, v in resp.items() if
                                 'час_' in k.lower() and k in self._additional_fields}
            row_dates_supply = {k: v for k, v in resp.items() if 'дата_обесп' in k.lower() and '.' in k}
            return (row_dates_etap, row_time_etap, row_dates_etap_fact, row_dates_etap_plan, row_time_add_etap,
                    row_dates_supply)

        self.parent_self = parent_self
        self.db = db_kpl
        self.db_naryad = db_naryad
        self.db_resxml = db_resxml
        self.db_users = db_users

        self.Пномер = None
        self.Дата_внесения = None
        self.Позиция = None
        self.Направление_деятельности = None
        self.Статус = None
        self.Статус_норм = None
        self.Фдата_получения_КД = None
        self.МК = None
        self.Нчас_заявка_мат = None
        self.Пдата_нач_заявка_мат = None
        self.Пдата_зав_заявка_мат = None
        self.Фчас_заявка_мат = None
        self.Фдата_нач_заявка_мат = None
        self.Фдата_зав_заявка_мат = None
        self.Нчас_заявка_аутсорс = None
        self.Пдата_нач_заявка_аутсорс = None
        self.Пдата_зав_заявка_аутсорс = None
        self.Фчас_заявка_аутсорс = None
        self.Фдата_нач_заявка_аутсорс = None
        self.Фдата_зав_заявка_аутсорс = None
        self.Нчас_вспом = None
        self.Пдата_нач_вспом = None
        self.Пдата_зав_вспом = None
        self.Фчас_вспом = None
        self.Фдата_нач_вспом = None
        self.Фдата_зав_вспом = None
        self.Фчас_доп_раб = None
        self.Этапы_ЕРП = None
        self.Готовность_ПУ = None
        self.Постановка_в_план = None
        self.Примечание = None
        self.Приоритет = None
        self.local_graf: Poz_gant | None = None
        self.fact_jurnal_blolb_data = None
        self.poki: int | None = None
        if F.is_numeric(p_nom_or_row_preload):
            p_nom_or_row_preload = int(p_nom_or_row_preload)
        if not isinstance(p_nom_or_row_preload, int):
            if row_dates_etaps == None:
                row_dates_etap, row_time_etap, row_dates_etap_fact, row_dates_etap_plan, row_time_add_etap, row_dates_supply = get_data_etaps(
                    p_nom_or_row_preload.Пномер)
            row = p_nom_or_row_preload
            row_dates_etap = row_dates_etaps
        else:
            p_nom = p_nom_or_row_preload
            postfix_local_graf = ''
            postfix_day_plan = ''
            postfix_local_graf_inner = ''
            if load_loacal_graf:
                postfix_local_graf = f', gant_poz.data_gant as local_graf'
                postfix_local_graf_inner = f', gant_poz ON gant_poz.id_poz = plan.Пномер'
            if load_day_plan:
                postfix_day_plan = f', plan.fact_jurnal_blolb_data'
            request = f"""
                            SELECT 
                            plan.Пномер,
                            plan.Дата_внесения, 
                            plan.Позиция, 
                            plan.Направление_деятельности, 
                            plan.Статус, 
                            plan.Статус_норм, 
                            plan.Фдата_получения_КД, 
                            plan.МК, 
                            plan.Нчас_заявка_мат, 
                            plan.Пдата_нач_заявка_мат, 
                            plan.Пдата_зав_заявка_мат, 
                            plan.Фчас_заявка_мат, 
                            plan.Фдата_нач_заявка_мат, 
                            plan.Фдата_зав_заявка_мат, 
                            plan.Нчас_заявка_аутсорс, 
                            plan.Пдата_нач_заявка_аутсорс, 
                            plan.Пдата_зав_заявка_аутсорс, 
                            plan.Фчас_заявка_аутсорс, 
                            plan.Фдата_нач_заявка_аутсорс, 
                            plan.Фдата_зав_заявка_аутсорс, 
                            plan.Нчас_вспом, 
                            plan.Пдата_нач_вспом, 
                            plan.Пдата_зав_вспом, 
                            plan.Фчас_вспом, 
                            plan.Фдата_нач_вспом, 
                            plan.Фдата_зав_вспом, 
                            plan.Фчас_доп_раб, 
                            знпр.Этапы_ЕРП, 
                            plan.Готовность_ПУ, 
                            plan.Постановка_в_план, 
                            plan.Примечание, 
                            plan.Приоритет{postfix_local_graf}{postfix_day_plan}, 
                            plan.poki 
                             FROM plan INNER JOIN пл_оуп ON пл_оуп.НомПл = plan.Пномер,
                             знпр ON знпр.s_num = пл_оуп.Пномер_ЗП{postfix_local_graf_inner} 
            WHERE plan.Пномер == {p_nom} ;"""
            row = CSQ.custom_request_c(db_kpl, request, rez_dict=True)
            if len(row) == 0:
                print(f'Pozition Остутвет в БД кпл {p_nom}')
                return

            row = row[0]

        self.dict_tables = dict()
        self.row = row
        for key in row.keys():
            exec(f'self.{key.replace(".", "_")} = row[key]')

        if load_loacal_graf:
            self.local_graf = Gant.convert_data(self.local_graf)

        row_dates_etap, row_time_etap, row_dates_etap_fact, row_dates_etap_plan, row_time_add_etap, row_dates_supply \
            = get_data_etaps(p_nom_or_row_preload)

        self.max_date = ''
        self.min_date = ''
        max_date = F.strtodate('2001-01-01', "%Y-%m-%d")
        min_date = F.strtodate('2201-01-01', "%Y-%m-%d")

        def apply_min_max(min, max, date, mask):
            if F.is_date(date, mask):
                if F.strtodate(date, mask) > max_date:
                    max = F.strtodate(date, mask)

                if F.strtodate(date, mask) < min_date:
                    min = F.strtodate(date, mask)
            return min, max

        for data in row_dates_etap.values():
            min_date, max_date = apply_min_max(min_date, max_date, data, "%Y-%m-%d")
        for data in row_dates_etap_fact.values():
            min_date, max_date = apply_min_max(min_date, max_date, data, "%Y-%m-%d")
        for data in row_dates_etap_plan.values():
            min_date, max_date = apply_min_max(min_date, max_date, data, "%Y-%m-%d")
        for data in row_dates_supply.values():
            min_date, max_date = apply_min_max(min_date, max_date, data, "%Y-%m-%d")
        if self.fact_jurnal_blolb_data:
            self.fact_jurnal_data = F.from_binary_pickle(self.fact_jurnal_blolb_data)
            if self.fact_jurnal_data:
                for etap in self.fact_jurnal_data:
                    for data in etap:
                        min_date, max_date = apply_min_max(min_date, max_date, data, "%d\n%m\n%y")

        self.max_date = F.datetostr(max_date, '%d.%m.%Y')
        self.min_date = F.datetostr(min_date, '%d.%m.%Y')

        self.row_dates_etap = row_dates_etap
        self.row_time_etap = row_time_etap
        self.row_dates_etap_fact = row_dates_etap_fact
        self.row_dates_etap_plan = row_dates_etap_plan
        self.row_time_add_etap = row_time_add_etap
        self.row_dates_supply = row_dates_supply

    def __repr__(self):
        try:
            return (
                f"Pozition("
                f"Пномер={self.Пномер}, "
                f"Позиция={self.Позиция}, "
                f"МК={self.МК}, "
                f"Статус={self.Статус}, "
                f"Этапов={len(self.row_dates_etap) if hasattr(self, 'row_dates_etap') else 0}, "

            )
        except Exception as e:
            return f"Pozition(<repr_error {type(e).__name__}>)"

    def update_dates_supply(self, dict_dates: dict[str:datetime.datetime]):
        return self.update_row_etaps(dict_dates)

    @staticmethod
    def set_flag_recalc_dates(db_kplan: str, num_poz: int, val: int):
        CSQ.custom_request_c(db_kplan,
                             f"""UPDATE plan SET Потребность_пересч_сроков = {val} WHERE Пномер = {num_poz};""")

    def get_napravl(self):
        rez = CSQ.custom_request_c(self.db, f"""SELECT * FROM napravl_deyat INNER JOIN 
        napravlenie ON napravl_deyat.Направление = napravlenie.Пномер WHERE napravl_deyat.Пномер 
         = {self.Направление_деятельности} and napravl_deyat.poki == {self.poki}""", rez_dict=True)[0]
        return rez

    def get_plan_etaps_dates(self):

        rez = {'Лазерная резка': {'нач': self.row_dates_etap['ПДата_нач_заг'],
                                  'зав': self.row_dates_etap['ПДата_зав_заг']},
               'Токарка+фрезеровка': {'нач': self.row_dates_etap['Пдата_нач_мехобр'],
                                      'зав': self.row_dates_etap['Пдата_зав_мехобр']},
               'Сборка+сварка': {'нач': self.row_dates_etap['Пдата_нач_сб'],
                                 'зав': self.row_dates_etap['Пдата_зав_сб']},
               'Зачистка': {'нач': self.row_dates_etap['Пдата_нач_сб'], 'зав': self.row_dates_etap['Пдата_зав_сб']},
               'Вспомогательная': {'нач': self.row_dates_etap['Пдата_нач_вспом'],
                                   'зав': self.row_dates_etap['Пдата_зав_вспом']},
               'Покраска': {'нач': self.row_dates_etap['Пдата_нач_покр'], 'зав': self.row_dates_etap['Пдата_зав_покр']},
               'Подготовка монтажного комплекта': {'нач': self.row_dates_etap['ПДата_нач_комплект_упаковки'],
                                                   'зав': self.row_dates_etap['ПДата_зав_комплект_упаковки']},
               'Упаковка и комплектование ЗИП': {'нач': self.row_dates_etap['ПДата_нач_комплект_упаковки'],
                                                 'зав': self.row_dates_etap['ПДата_зав_комплект_упаковки']},
               'Шеф-монтаж': {'нач': self.row_dates_etap['ПДата_нач_комплект_упаковки'],
                              'зав': self.row_dates_etap['ПДата_зав_комплект_упаковки']},
               }

        return rez

    def get_erp_data(self, last_days=0):
        m = ERP.OrdersComposit()
        # m.get_orders(last_days=2)  # find_me="Статус eq 'КПроизводству'"
        self.load_kpl_table('пл_оуп')
        year = F.datetostr(F.strtodate(self.dict_tables['пл_оуп']['Дата_заявки_на_произв'], "%Y-%m-%d"), "%Y")
        orders = m.get_orders(number=self.dict_tables['пл_оуп']['№ERP'], year=year)
        for order_name, v in orders.items():
            # print(order_name)
            nomenglatures = m.get_nomenglature_order(order_name)
        if self.dict_tables['пл_оуп']['№ERP'] in orders:
            return orders[self.dict_tables['пл_оуп']['№ERP']]
        else:
            return

    @classmethod
    def get_erp_data_last_days(cls, last_days=30):
        m = ERP.OrdersComposit()
        # m.get_orders(last_days=2)  # find_me="Статус eq 'КПроизводству'"
        orders = m.get_orders(last_days=last_days)
        for order_name, v in orders.items():
            # print(order_name)
            nomenglatures = m.get_nomenglature_order(order_name)
        return orders

    @classmethod
    def get_erp_data_py(cls, py):
        m = ERP.OrdersComposit()
        # m.get_orders(last_days=2)  # find_me="Статус eq 'КПроизводству'"
        orders = m.get_orders(number=py)
        for order_name, v in orders.items():
            # print(order_name)
            nomenglatures = m.get_nomenglature_order(order_name)
        return orders

    def load_kpl_table(self, name_table, preload_row: dict | None = None, preload_znpr: dict | None = None):
        if preload_row is None:
            request = f"""
                    SELECT * FROM {name_table} 
                    WHERE НомПл = {self.Пномер};"""
            resp = CSQ.custom_request_c(self.db, request, rez_dict=True)
            if not resp:
                return
            row = resp[0]
        else:
            row = preload_row

        self.dict_tables[name_table] = dict()
        for key in row.keys():
            exec(f'self.dict_tables["{name_table}"]["{key.replace(".", "_")}"] = row[key]')

        if name_table == 'пл_оуп':
            if preload_znpr is None:
                if self.dict_tables[name_table]['Пномер_ЗП']:
                    request = f"""
                                    SELECT * FROM знпр 
                                    WHERE s_num = {self.dict_tables[name_table]['Пномер_ЗП']};"""
                    row = CSQ.custom_request_c(self.db, request, rez_dict=True)[0]


                else:
                    row = CSQ.dict_zero_val_row(self.db, 'знпр')
            else:
                row = preload_znpr

            for key in row.keys():
                field = key.replace(".", "_")
                if field in self.dict_tables[name_table]:
                    self.dict_tables[name_table][f'{field}_base'] = self.dict_tables[name_table][field]
                exec(f'self.dict_tables["{name_table}"]["{field}"] = row[key]')

    def get_list_link_mk(self):
        list_mk = CSQ.custom_request_c(self.db_naryad, f"""SELECT Пномер FROM mk 
         WHERE НомКплан = {self.Пномер} AND Дата_завершения = "" AND На_удал = 0;""", hat_c=False, one_column=True)
        self.list_link_mk: list[int] = list_mk
        return list_mk

    def get_norm_by_range_dates(self, start_date_obj, end_date_obj, LIST_PROFESSIONS, mode='left_right') -> dict:
        dict_from_cld: dict[Table_db_info, float | int] = dict()
        data_cld = self.local_graf.dict_days
        fields_db_info: Fields_db_info = self.parent_self.Data_plan.FIELDS_DB_INFO

        def add_time_h(dict_from_cld, day_gant, mode_condition: bool):
            for etap_gant_o in day_gant.dict_etaps.values():
                tbl_db_o = fields_db_info.tables_db.dict_tables[etap_gant_o.tbl_db]
                if tbl_db_o not in dict_from_cld:
                    dict_from_cld[tbl_db_o] = {'full': 0,
                                               'condition': 0}
                cell = etap_gant_o.get_cell(Types_day_gant.plan)
                if cell:
                    h = cell.get_minutes()
                    if h:
                        dict_from_cld[tbl_db_o]['full'] += h
                        if mode_condition:
                            dict_from_cld[tbl_db_o]['condition'] += h
            return dict_from_cld

        if mode == 'after_right':
            for dt, day_gant in data_cld.items():
                dict_from_cld = add_time_h(dict_from_cld, day_gant, dt > end_date_obj)

        if mode == 'right':
            for dt, day_gant in data_cld.items():
                dict_from_cld = add_time_h(dict_from_cld, day_gant, dt <= end_date_obj)

        if mode == 'left_right':
            for dt, day_gant in data_cld.items():
                dict_from_cld = add_time_h(dict_from_cld, day_gant, start_date_obj <= dt <= end_date_obj)
        groups_vid_rab_for_plan: Groups_vid_rab_for_plan = self.parent_self.Data_plan.GROUPS_VID_RAB_FOR_PLAN
        result_minutes = dict()
        for tbl_db, data_norms in dict_from_cld.items():
            koef_data_norms = 0
            if data_norms['full']:
                koef_data_norms = data_norms['condition'] / data_norms['full']
            gr = groups_vid_rab_for_plan.find_by_tbl(tbl_db)
            if gr:
                if tbl_db.is_composite:
                    fields_comp = tbl_db.get_composite_fields(True)
                    for field_comp in fields_comp:
                        if field_comp.name_mes not in self.row_time_add_etap:
                            raise ValueError(f'В БД не соответсвтуют поля в group_vid_rab_for_plan и podrazdel')
                        norm = self.row_time_add_etap[field_comp.name_mes] * koef_data_norms
                        tbl_comp = field_comp.parent_tbale
                        gr_comp = groups_vid_rab_for_plan.find_by_tbl(tbl_comp)
                        if gr_comp.nick_name not in result_minutes:
                            result_minutes[gr_comp.nick_name] = 0
                        result_minutes[gr_comp.nick_name] += norm * 60
                if gr.nick_name not in result_minutes:
                    result_minutes[gr.nick_name] = 0
                result_minutes[gr.nick_name] += data_norms['condition']

        return result_minutes

    @CQT.onerror
    def calc_osvoeno(self, DICT_PROFESSIONS, DICT_OP_NAME, koef_vneplana=1, koef_pogr_norm=1):
        # вфбрать все марушрутки
        list_mk = self.get_list_link_mk()
        # разложить их на сумму по этапам норма и освоено
        # dict_professions(self,self.db_users)
        if len(list_mk) == 0:
            return f'Не найдено ни одной МК для  позиции {self.Пномер}, МК возможно завершена, тогда нужно сменить статус позиции'
        # dict_opers(pself,self.db_naryad)

        dict_vid_rab = {DICT_PROFESSIONS[_]['nick_name']: {'Норма_н_см': 0, 'Заверш_н_см': 0,
                                                           'sort': DICT_PROFESSIONS[_]['sort']} for _ in
                        DICT_PROFESSIONS.keys()}
        dict_vid_rab = dict(sorted(dict_vid_rab.items(), key=lambda item: item[1]['sort']))
        for key in dict_vid_rab.keys():
            dict_vid_rab[key].pop('sort')
        print(f"Пномер|Наименование|Опер_номер"
              f"Опер_наименование|vid_rab_nick|add_all_time|add_zav_time|count_dse|zaversh")
        list_mk_o = Marshrut_cards_list(list_mk)
        for mk in list_mk_o.marshrut_cards:
            # mk = Marshrut_cards(item,self.db_naryad,self.db_resxml)
            for dse in mk.res:
                count_dse = dse['Количество']

                for oper in dse['Операции']:
                    if oper['Опер_профессия_код'] not in DICT_PROFESSIONS:
                        print(f"{oper['Опер_профессия_код']} not in DICT_PROFESSIONS")
                        continue

                    vid_rab_nick = DICT_PROFESSIONS[oper['Опер_профессия_код']]['nick_name']
                    kr = 1
                    if oper['Опер_наименование'] in DICT_OP_NAME:
                        kr = DICT_OP_NAME[oper['Опер_наименование']]['kr_default']
                    koef_posta = 1
                    if kr == 2:
                        koef_posta = 1 / 0.7

                    koef_vneplana_tmp = 1

                    if DICT_PROFESSIONS[oper['Опер_профессия_код']]['name'] in ('пл_сб.Нчас_слсб', 'пл_сб.Нчас_св',
                                                                                'пл_сб.Нчас_зач'):
                        koef_vneplana_tmp = koef_vneplana

                    zaversh = 0
                    if 'Закрыто,шт.' in oper:
                        zaversh = oper['Закрыто,шт.']

                    add_time = ((oper['Опер_Тпз'] + oper['Опер_Тшт'] * koef_posta) * koef_vneplana_tmp * koef_pogr_norm)
                    dict_vid_rab[vid_rab_nick]['Норма_н_см'] += add_time
                    # print(f'{mk.Пномер}|{dse['Наименование']}{dse['Номенклатурный_номер']}|{oper['Опер_номер']} '
                    #      f'{oper['Опер_наименование']}|{vid_rab_nick}|{round(add_time,2)}|{dict_vid_rab[vid_rab_nick]['Норма_н_см']}')
                    add_zav_time = 0
                    if zaversh > 0 and count_dse > 0:
                        add_zav_time = (oper['Опер_Тпз'] + oper['Опер_Тшт_ед']) * zaversh
                        dict_vid_rab[vid_rab_nick]['Заверш_н_см'] += add_zav_time
                    print(f"{mk.Пномер}|{dse['Наименование']}{dse['Номенклатурный_номер']}|{oper['Опер_номер']} "
                          f"{oper['Опер_наименование']}|{vid_rab_nick}|{add_time}|{round(add_zav_time, 2)}|{count_dse}|{zaversh}")
        count_izd = self.dict_tables['пл_оуп']['Количество']
        for item in dict_vid_rab.keys():
            dict_vid_rab[item]['Остаток_н_см'] = round(
                dict_vid_rab[item]['Норма_н_см'] - dict_vid_rab[item]['Заверш_н_см'], 2)
            if dict_vid_rab[item]['Остаток_н_см'] < 0:
                dict_vid_rab[item]['Остаток_н_см'] = 0

            dict_vid_rab[item]['Остаток_шт'] = 0

            if dict_vid_rab[item]['Норма_н_см'] > 0:
                dict_vid_rab[item]['Остаток_шт'] = round(
                    count_izd - dict_vid_rab[item]['Заверш_н_см'] / dict_vid_rab[item][
                        'Норма_н_см'] * count_izd, 2)
                if dict_vid_rab[item]['Остаток_шт'] < 0:
                    dict_vid_rab[item]['Остаток_шт'] = 0
                dict_vid_rab[item]['Норма_н_см'] = round(dict_vid_rab[item]['Норма_н_см'], 2)

            dict_vid_rab[item]['Заверш_н_см'] = round(dict_vid_rab[item]['Заверш_н_см'] / 480, 2)
            dict_vid_rab[item]['Остаток_н_см'] = round(dict_vid_rab[item]['Остаток_н_см'] / 480, 2)
            dict_vid_rab[item]['Норма_н_см'] = round(dict_vid_rab[item]['Норма_н_см'] / 480, 2)

        self.dict_vid_rab = dict_vid_rab
        self.dict_vid_rab_tmp = copy.deepcopy(dict_vid_rab)

    def check_date_res(self, selection_res: Materials_erp_arm):
        list_res = CSQ.custom_request_c(self.db, f"""SELECT  
            s_num, 
            active, 
            file_name, 
            num_kpl, 
            date_version, 
            user, 
            primech, 
            ИдентификаторВерсииРесурсной FROM versions_res_mat WHERE num_kpl = {self.Пномер}""", rez_dict=True)
        set_dates = F.sort_by_column_c(list(set([(_['date_version']) for _ in list_res])), 0, False, True, hat_c=False)
        if F.strtodate(selection_res.date_ver) < F.strtodate(set_dates[0]):
            CQT.msgbox(f'Дата выбранной ресурсной не является самой последней')
            return False
        return True

    def check_summ_orders_mat(self, s_num_new_res):
        list_docs = CSQ.custom_request_c(self.db,
                                         f"""SELECT * from orders_res_mat WHERE pozition = {self.Пномер} and state = 2""",
                                         rez_dict=True)
        dict_docs = dict()
        for doc in list_docs:
            data = F.from_binary_pickle(F.unpack_byte_file(doc['data']))
            for etap in data.keys():
                if etap not in dict_docs:
                    dict_docs[etap] = dict()
                for kod in data[etap].keys():
                    if kod not in dict_docs[etap]:
                        dict_docs[etap][kod] = {'Количество': 0}

                    dict_docs[etap][kod]['Количество'] += data[etap][kod]

        active_res = CSQ.custom_request_c(self.db, f"""SELECT * FROM versions_res_mat WHERE s_num = {s_num_new_res}""",
                                          one=True, rez_dict=True)
        data = F.from_binary_pickle(F.unpack_byte_file(active_res['data']))
        list_errors = []
        if set(dict_docs.keys()) != set(data.keys()):
            list_errors.append(f'Не соответствует Этапы  : {dict_docs.keys()} и {data.keys()}')
            CQT.msgbox(pprint.pformat(list_errors))
            return False
        for etap in dict_docs.keys():
            if set(dict_docs[etap].keys()) != set(data[etap].keys()):
                list_errors.append(f'Не соответствует в {etap} Коды  : {dict_docs[etap].keys()} и {data[etap].keys()} ')
                CQT.msgbox(pprint.pformat(list_errors))
                return False

            for key in dict_docs[etap].keys():
                if round(dict_docs[etap][key]['Количество'], 8) != round(data[etap][key]['Количество'], 8):
                    list_errors.append(
                        f'Не соответствует в {etap}  {key}  : {dict_docs[etap][key]} и {data[etap][key]} ')

        if len(list_errors) > 0:
            CQT.msgbox(
                'Выбранная ресурсная не соответсвует сумме материалов по проведенным заявкам:\n\n' + pprint.pformat(
                    list_errors))
            return False
        return True

    def set_new_active_res(self, new_ver_res: int):
        CSQ.custom_request_c(self.db,
                             f"""UPDATE пл_топ SET ВерсияРесурсной = {new_ver_res} WHERE НомПл = {self.Пномер}""")

    def set_new_type_by_direction(self, new_type: int):  # 21.07.25
        CSQ.custom_request_c(self.db, f"""
            UPDATE пл_топ 
            SET Вид = {new_type} 
            WHERE НомПл = {self.Пномер}
            RETURNING *
        """, rez_dict=True)
        self.load_kpl_table('пл_топ')

    def get_unicue_fild_name(self, name_table):
        if name_table == 'plan':
            return 'Пномер'
        else:
            return 'НомПл'

    def update_znpr(self):

        fl = False
        if 'пл_оуп' not in self.dict_tables:
            return fl

        dict_for_update: dict = self.dict_tables['пл_оуп']
        DICT_FIELDS_SHABL = CSQ.dict_types_tbl(self.db, 'знпр')
        data_znpr: dict = CSQ.custom_request_c(self.db,
                                               f"""SELECT * FROM знпр WHERE s_num = {dict_for_update['s_num']};""",
                                               rez_dict=True, one=True)
        list_fields = []
        list_vals = []
        for field, type_val in DICT_FIELDS_SHABL.items():
            if field in dict_for_update:
                if type(dict_for_update[field]) == type(data_znpr[field]):
                    if dict_for_update[field] != data_znpr[field]:
                        list_fields.append(field)
                        list_vals.append(dict_for_update[field])
                else:
                    raise TypeError(f'update_znpr: field {field} type not match')
        if list_fields:
            str_fields = ', '.join(list_fields)

            fl = CSQ.custom_request_c(self.db,
                                      f"""UPDATE знпр SET ({str_fields}) =
                                  ({CSQ.questions_for_mask(list_fields)}) 
                                  WHERE s_num = {dict_for_update['s_num']}""", list_of_lists_c=[list_vals])
        return fl

    def update_row_etaps(self, new_row_dates_etap: dict):
        list_name_fields = []
        list_dates = []
        dict_for_update = dict()
        for k, v in new_row_dates_etap.items():
            if k in self.row_time_etap:
                if v != self.row_time_etap[k]:
                    name_tbl, field = k.split(".")
                    if name_tbl not in dict_for_update:
                        dict_for_update[name_tbl] = [[], []]
                    dict_for_update[name_tbl][0].append(field)
                    dict_for_update[name_tbl][1].append(str(v))
            if k in self.row_time_add_etap:
                if v != self.row_time_add_etap[k]:
                    name_tbl, field = k.split(".")
                    if name_tbl not in dict_for_update:
                        dict_for_update[name_tbl] = [[], []]
                    dict_for_update[name_tbl][0].append(field)
                    dict_for_update[name_tbl][1].append(str(v))
            if k in self.row_dates_etap_fact:
                if v != self.row_dates_etap_fact[k]:
                    name_tbl, field = k.split(".")
                    if name_tbl not in dict_for_update:
                        dict_for_update[name_tbl] = [[], []]
                    dict_for_update[name_tbl][0].append(field)
                    dict_for_update[name_tbl][1].append(f'"{v}"')
            if k in self.row_dates_etap_plan:
                if v != self.row_dates_etap_plan[k]:
                    name_tbl, field = k.split(".")
                    if name_tbl not in dict_for_update:
                        dict_for_update[name_tbl] = [[], []]
                    dict_for_update[name_tbl][0].append(field)
                    dict_for_update[name_tbl][1].append(f'"{v}"')
            if k in self.row_dates_supply:
                if v != self.row_dates_supply[k]:
                    name_tbl, field = k.split(".")
                    if name_tbl not in dict_for_update:
                        dict_for_update[name_tbl] = [[], []]
                    dict_for_update[name_tbl][0].append(field)
                    dict_for_update[name_tbl][1].append(f'"{v}"')
        fl = False
        for tbl in dict_for_update.keys():
            if len(dict_for_update[tbl]):
                fl = True
                str_fields = ', '.join(dict_for_update[tbl][0])
                str_vals = ', '.join(dict_for_update[tbl][1])
                unicue_field = self.get_unicue_fild_name(tbl)
                CSQ.custom_request_c(self.db,
                                     f"""UPDATE {tbl} SET ({str_fields}) = ({str_vals}) WHERE {unicue_field} = {self.Пномер}""")
        if fl:
            return dict_for_update
        return fl

    def get_state_poz_name(self):
        rez = CSQ.custom_request_c(self.db, f"""SELECT Имя from status_poz WHERE Пномер = {self.Статус}""",
                                   one_column=True, one=True, hat_c=False)
        if rez == None or rez == False:
            return rez
        return rez  # 11.11.25

    def update_day_plan_etap_jurnal(self, data: dict, clear_upd=False, precalc_old_dict: dict | None = None):
        if clear_upd:  # 18.09.2025 от Моренко
            old_dict = None  # self.get_day_plan_etap_jurnal() 02.09.2025 от Моренко
        else:
            if precalc_old_dict:
                old_dict = F.from_binary_pickle(precalc_old_dict)
            else:
                old_dict = self.get_day_plan_etap_jurnal()
        if old_dict == None or old_dict == False:
            old_dict = data
        else:
            for k, v in data.items():
                old_dict[k] = v

        blob = F.to_binary_pickle(old_dict)
        CSQ.custom_request_c(self.db, f"""UPDATE plan SET fact_jurnal_blolb_data = ? 
         WHERE Пномер = ?""", list_of_lists_c=[[blob, self.Пномер]])

    def get_day_plan_etap_jurnal(self):
        if self.fact_jurnal_blolb_data == None:
            data = CSQ.custom_request_c(self.db, f"""SELECT fact_jurnal_blolb_data FROM 
             plan WHERE Пномер = ?""", list_of_lists_c=[self.Пномер], one=True, one_column=True, hat_c=False)
            if data == None or data == False:
                return False
            self.fact_jurnal_blolb_data = data  # 11.11.25
        if F.is_empty_blob(self.fact_jurnal_blolb_data):
            return defaultdict(defaultdict)
        else:
            return F.from_binary_pickle(self.fact_jurnal_blolb_data)

    def recalc_get_day_plan_as_fact(self, name_time_etap: str) -> dict | None:  # 19/04/2026 проверено
        
        cust_wends_o = Plans_custom_weekends([self.Пномер])
        current_dict_weekends = cust_wends_o.dict_plans[self.Пномер].current_dict_weekends
        pl_name = 'план_' + name_time_etap
        f_name = 'факт_' + name_time_etap
        dict_days = self.get_day_plan_etap_jurnal()
        if f_name not in dict_days:
            return
        if name_time_etap not in self.parent_self.Data_plan.DICT_PODR:
            return
        name_field_time = name_time_etap + '.' + self.parent_self.Data_plan.DICT_PODR[name_time_etap]['Имя_поля'].split(';')[0]
        name_field_end = name_time_etap + '.' + self.parent_self.Data_plan.DICT_PODR[name_time_etap]['Имя_конца_этапа'].split(';')[0]
        name_field_start = name_time_etap + '.' + self.parent_self.Data_plan.DICT_PODR[name_time_etap]['Имя_начала_этапа'].split(';')[0]
        name_field_end_fact = name_time_etap + '.' + \
                              self.parent_self.Data_plan.DICT_PODR[name_time_etap]['Имя_конца_этапа_факт'].split(';')[0]
        dict_days[pl_name] = dict()
        dict_days_tmp = copy.deepcopy(dict_days)
        summ_fact = sum(dict_days[f_name].values())
        le_date_or_num: QtWidgets.QLineEdit = self.parent_self.ui.le_plan_day_edit_recalc_hour_per_day
        date_or_num = le_date_or_num.text().strip().replace('\t', '').replace('\n', '')
        set_masks_date = {"%d.%m.%Y", "%d.%m.%y", "%Y-%m-%d", "%y-%m-%d", }
        if self.row_dates_etap_plan[name_field_start] == '':
            CQT.msgbox(f'Пдата начала {name_field_start} не указана')
            return
        pull_time = copy.deepcopy(self.row_time_etap[name_field_time]) * 60
        if not F.is_numeric(date_or_num):
            date_target = None
            for mask in set_masks_date:
                if F.is_date(date_or_num, mask):
                    date_target_data = F.strtodate(date_or_num, mask)
                    if date_target_data < F.strtodate(self.row_dates_etap_plan[name_field_start]):
                        CQT.msgbox(f'Целевая дата не может быть меньше чем Пдата начала')
                        return
                    if date_target_data < F.now(''):
                        CQT.msgbox(f'Целевая дата не может быть меньше чем сегодня')
                        return
                    date_target = F.datetostr(date_target_data, "%d\n%m\n%y")
                    break
            if date_target == None:
                CQT.blink_obj_c(self.parent_self, 1, le_date_or_num, 'Не число и не дата')
                return

            remains_time = pull_time - summ_fact

            if len(dict_days[f_name]) > 0:
                last_date_fact = F.datetostr(max([F.strtodate(_, "%d\n%m\n%y") for _ in dict_days[f_name].keys()]),
                                             "%d\n%m\n%y")
            else:
                last_date_fact = F.datetostr(F.strtodate(self.row_dates_etap_fact[name_field_end_fact]), "%d\n%m\n%y")
            count_days_before = 0
            fl_find_day_last = False
            cld = copy.deepcopy(self.parent_self.Data_plan.DICT_CLD)
            for day, vals in cld.items():
                day_gui = F.datetostr(day, "%d\n%m\n%y")

                if fl_find_day_last and vals['Выходные'] == 0 and day > F.now(''):
                    count_days_before += 1
                if fl_find_day_last == False and day_gui == last_date_fact:
                    fl_find_day_last = True
                if date_target == day_gui:
                    break
            if count_days_before == 0:
                date_target_str = F.datetostr(F.strtodate(date_target, "%d\n%m\n%y"), "%d.%m.%Y")
                CQT.msgbox(f'Не удалось посчитать дни  до {date_target_str}')
                return
            date_or_num = round(remains_time / count_days_before / 60, 3)
            pull_time = date_or_num * 60 * count_days_before + summ_fact

        average = F.valm(date_or_num) * 60
        if average < 1:
            CQT.blink_obj_c(self.parent_self, 1, le_date_or_num, 'Не может быть меньше 0.0167')
            return

        summ_plan = 0
        DICT_CLD = self.parent_self.Data_plan.DICT_CLD

        new_last_date = self.row_dates_etap_plan[name_field_end]
        new_first_date = ''

        dict_plan_days = dict()

        for day, cld_day in DICT_CLD.items():
            cld_day: Month_cld_day
            
            day_gui = F.datetostr(day, "%d\n%m\n%y")
            plan = 0
            if pull_time == 0:
                break
            if len(dict_days_tmp[f_name]) == 0:
                if (cld_day.is_holyday == 0 and day not in current_dict_weekends and
                        day >= F.strtodate(self.row_dates_etap_plan[name_field_start]) and day > F.now('')):
                    plan = average
            else:
                if day_gui in dict_days_tmp[f_name]:
                    plan = dict_days_tmp[f_name][day_gui]
                    dict_days_tmp[f_name].pop(day_gui)
            if plan <= 0.02:
                continue

            if round(pull_time - plan, 2) <= 0:
                plan = pull_time
            pull_time -= plan
            dict_plan_days[day] = plan

        for dt_day, val in dict_plan_days.items():
            day_gui = F.datetostr(dt_day, "%d\n%m\n%y")
            dict_days[pl_name][day_gui] = round(val, 2)
            new_last_date = F.datetostr(dt_day, "%Y-%m-%d")
            if new_first_date == '':
                new_first_date = F.datetostr(dt_day, "%Y-%m-%d")

        fl = False
        new_tbl = copy.deepcopy(self.row_dates_etap_plan)
        if new_last_date != self.row_dates_etap_plan[name_field_end]:
            new_tbl[name_field_end] = new_last_date
            fl = True
        if new_first_date != self.row_dates_etap_plan[name_field_start]:
            new_tbl[name_field_start] = new_first_date
            fl = True
        if fl:
            self.update_row_etaps(new_tbl)
        self.update_day_plan_etap_jurnal(dict_days, clear_upd=True)
        return dict_days


class Tech_mat():
    def __init__(self, parent: Tech_oper, cod,
                 naimen,
                 ed_izm,
                 norma):
        self.parent: Tech_oper = parent
        self.cod: str = cod
        self.naimen: str = naimen
        self.ed_izm: str = ed_izm
        self.norma: str = norma

    def __repr__(self):
        return f'{self.cod} {self.naimen} {self.norma} {self.ed_izm}'

    def template(self):
        return f'{(self.parent.lvl + 1) * '        '}*{str(self)}'


class Tech_pereh():
    def __init__(self, parent: Tech_oper, list_data: list):
        self.parent: Tech_oper = parent
        if list_data[16] == '':
            self.params_dict = dict()
        else:
            self.params_dict = eval(list_data[16])

        self.name_ver: str = list_data[0]
        self.doc_mark: str = list_data[1]
        self.doc_card: str = list_data[13].split("$")
        self.s_name: str = list_data[2]
        self.s_name_full: str = list_data[3]
        self.t_sht: float = F.valm(list_data[7])
        self.params: str = list_data[14].split("$")
        self.prisposobs: str = list_data[11].split("$")
        self.instrums: str = list_data[12].split("$")

        self.lvl: int = int(list_data[20])

    def __repr__(self):
        return f'{self.s_name} {self.name_ver}'

    def template(self):
        return f'{self.lvl * '        '}{str(self)}'

    def get_dict_params(self):
        return self.params_dict


class Tech_oper():
    def __init__(self, parent: Tech_kard, list_data: list):
        self.parent: Tech_kard = parent
        if list_data[0] not in self.parent.parent.DICT_KOD_OPER:
            CQT.msgbox(
                f"{self.parent.parent.nn} Операция ``{list_data[0]}`` не найдена в"
                f" БД для {CFG.Config.user_config.Organization['Значение']}")
            raise ValueError
        self.materials: list[Tech_mat] = self.unpack_materials(list_data[10].split("{"))
        self.perehs: list[Tech_pereh] = []

        if list_data[16] == '':
            self.params_dict = dict()
        else:
            self.params_dict = eval(list_data[16])

        if self.parent.parent.check_val_on_unrecalcitrant_mark(list_data[7]):
            self.t_sht = list_data[7]
        else:
            self.t_sht = F.valm(list_data[7])

        if self.parent.parent.check_val_on_unrecalcitrant_mark(list_data[6]):
            self.t_pz = list_data[6]
        else:
            self.t_pz = F.valm(list_data[6])
        if self.parent.parent.validate_empty_attrs:
            if list_data[8] not in self.parent.parent.DICT_PROFESSIONS:
                if self.parent.parent.silent_mode:
                    return
                CQT.msgbox(f'Некорректный код профессии необходимо править техкарту: {self.parent.parent.nn}')
                raise ValueError

        self.cod: str = self.parent.parent.DICT_KOD_OPER[list_data[0]]
        self.name_ver: str = list_data[0]
        self.doc_mark: str = list_data[1]
        self.doc_card: str = list_data[13].split("$")
        self.doc: str = list_data[15]
        self.s_name: str = list_data[2]
        self.s_name_full: str = list_data[3]
        self.rab_centr: str = list_data[4]
        self.oborudovanie: str = list_data[5]

        self.profession: str = list_data[8]
        self.kr: int = F.valm(list_data[9])

        self.koid: int = F.valm(list_data[11])
        self.params: str = list_data[14].split("$")
        self.lvl: str = int(list_data[20])

    def __repr__(self):
        return f'{self.cod} {self.name_ver}, {len(self.materials)} materials, {len(self.perehs)} perehs'

    def template(self):
        return f'{self.lvl * '        '}{str(self)}'

    def get_dict_params(self) -> dict:
        rez = self.params_dict
        for ph in self.perehs:
            rez.update(ph.get_dict_params())
        return rez

    def add_pereh(self, list_data: list) -> Tech_pereh:
        ph = Tech_pereh(self, list_data)
        if ph:
            self.perehs.append(ph)
        return ph

    def unpack_materials(self, splited_row: list[str]) -> list[Tech_mat]:
        db_nomen = CFG.Config.project.db_nomen
        mats = []
        for _ in splited_row:
            if _ == '':
                break
            if len(_.split("$")) == 3:
                ed_izm = ''
                dict_ed_izm = CSQ.custom_request_c(db_nomen,
                                                   f"""SELECT * FROM nomen WHERE Код = "{_.split("$")[0]}"; """,
                                                   rez_dict=True)
                if len(dict_ed_izm) > 0:
                    ed_izm = dict_ed_izm[0]['ЕдиницаИзмерения']
                mats.append(Tech_mat(self, _.split("$")[0], _.split("$")[1], ed_izm,
                                     F.valm(_.split("$")[2])))
                if self.parent.parent.fix_mat:
                    self.parent.parent.fl_fix = True

            else:
                try:
                    mats.append(Tech_mat(self, _.split("$")[0], _.split("$")[1], _.split("$")[2],
                                         F.valm(_.split("$")[3])))
                except:
                    print(f'error load mats')
        return mats


class Tech_kard():
    def __init__(self, parent: Techkards, list_data: dict):
        self.parent: Techkards = parent
        self.opers: list[Tech_oper] = []
        self.name_ver: str = list_data[0]
        self.doc_mark: str = list_data[1]
        self.doc_card: str = list_data[13].split("$")
        self.doc: str = list_data[15]
        self.s_name: str = list_data[2]
        self.s_name_full: str = list_data[3]

        self.date: str = list_data[5]
        self.razrabotal: str = list_data[6]
        self.primech: str = list_data[7]
        self.params: str = list_data[14]
        self.lvl: str = int(list_data[20])

    def __repr__(self):
        return f'{self.name_ver}, {len(self.opers)} opers'

    def template(self):
        return f'{str(self)}'

    def add_oper(self, list_data: list) -> Tech_oper:
        op = Tech_oper(self, list_data)
        if op:
            self.opers.append(op)
        return op


class Techkards():
    UNRECALC_MARK = '='
    db_dse = None

    def __init__(self, nn_or_snum: str | int | list, db_dse: str = '', nom_mk: int = '', path_docs='',
                 db_nomen='',  # не используется
                 fix_mat=False,
                 DICT_OP_NAME: dict = None,
                 DICT_PROFESSIONS: dict = None,  # 31.07.25
                 silent_mode=False,
                 validate_empty_attrs=True
                 ):
        poki = CFG.Config.place.poki
        self.DICT_KOD_OPER = None
        if DICT_OP_NAME is None:
            print(f'class Techkards: DICT_OP_NAME = None')
            config = CFG.Config.project  # 10.04.25
            list_operations = CSQ.custom_request_c(config.db_naryad, f"""SELECT * FROM operacii WHERE poki = {poki}""",
                                                   rez_dict=True)
            DICT_OP_NAME = F.deploy_dict_c(list_operations, 'name')
        self.DICT_OP_NAME = DICT_OP_NAME
        self.DICT_KOD_OPER = {oper_name: creds['kod'] for oper_name, creds in self.DICT_OP_NAME.items()}  # 20.11.25
        self.fix_mat = fix_mat
        self.fl_fix = False
        self.silent_mode = silent_mode
        self.validate_empty_attrs = validate_empty_attrs

        self.DICT_PROFESSIONS = DICT_PROFESSIONS
        if DICT_PROFESSIONS is None:
            print(f'class Techkards: DICT_PROFESSIONS = None')
            dict_professions(self, db_users=CFG.Config.project.db_users)
        sp_tk = None
        Techkards.db_dse = db_dse
        fl_fix = False
        self.dse: dict = dict()
        if isinstance(nn_or_snum, str):
            self.dse = CSQ.custom_request_c(db_dse,
                                            f"""SELECT * FROM dse WHERE Номенклатурный_номер = "{nn_or_snum}" and poki = {poki};""",
                                            rez_dict=True)  # 07.04.25
        elif isinstance(nn_or_snum, int):
            self.dse = CSQ.custom_request_c(db_dse, f"""SELECT * FROM dse WHERE Пномер = {nn_or_snum};""",
                                            rez_dict=True)
        elif isinstance(nn_or_snum, list):
            sp_tk = nn_or_snum
            if isinstance(nn_or_snum[10], str):
                sp_tk = [_.split('|') for _ in sp_tk]
        else:
            raise ValueError
        self.nn = None
        if sp_tk is None:
            if self.dse == None or self.dse == False or self.dse == []:
                print(f'Не найдена {nn_or_snum} в БД')
                return None
            self.dse = self.dse[0]
            self.nn = nn = self.dse['Номенклатурный_номер']
            self.tk = None
            if nom_mk == '':
                if path_docs == "":
                    path_docs = F.scfg('add_docs')
                putf = path_docs + os.sep + self.dse['Номер_техкарты'] + "_" + self.nn + '.pickle'
            else:
                if path_docs == "":
                    path_docs = CFG.Config.project.mk_temp_folder  # 31.07.25
                putf = path_docs + os.sep + nom_mk + os.sep + self.dse['Номер_техкарты'] + '_' + self.nn + '.pickle'
            putf = self.resolve_path(putf)
            self.putf = putf
            self.nom_mk = nom_mk
            self.path_docs = path_docs
            self.xl_formulas = CXLF.XlFormula()
            if not F.existence_file_c(putf):
                print(f'Не найден файл {putf}')
                return
            sp_tk = F.open_file_c(putf, False, "|", pickl=True)

        self.tech_cards: list[Tech_kard] = []
        bodys = []
        for i in range(10, len(sp_tk)):
            if int(sp_tk[i][20]) == 0:
                tk = self.add_tech_kard(sp_tk[i])
                opers = []
                for j in range(i + 1, len(sp_tk)):
                    if int(sp_tk[j][20]) < 1:
                        break
                    if int(sp_tk[j][20]) == 1:
                        if sp_tk[j][0] not in DICT_OP_NAME:
                            if self.silent_mode:
                                continue
                            CQT.msgbox(
                                f"{self.nn} Операция ``{sp_tk[j][0]}`` не найдена в БД для {CFG.Config.user_config.Organization['Значение']}")
                            return
                        oper = tk.add_oper(sp_tk[j])

                        mats = self.unpack_materials(sp_tk[j][10].split("{"))
                        perehs = []
                        for k in range(j + 1, len(sp_tk)):
                            if int(sp_tk[k][20]) < 2:
                                break
                            if int(sp_tk[k][20]) == 2:
                                ph = oper.add_pereh(sp_tk[k])
                                if sp_tk[j][16] == '':
                                    params_dict = dict()
                                else:
                                    params_dict = eval(sp_tk[j][16])
                                pereh = {"name_ver": sp_tk[k][0],
                                         'doc_mark': sp_tk[k][1],
                                         'doc_card': sp_tk[k][13].split("$"),
                                         # 'doc': sp_tk[k][15],
                                         's_name': sp_tk[k][2],
                                         's_name_full': sp_tk[k][3],
                                         # 'rab_centr': sp_tk[k][4],

                                         't_sht': F.valm(sp_tk[k][7]),
                                         'params': sp_tk[k][14].split("$"),
                                         'prisposobs': sp_tk[k][11].split("$"),
                                         'instrums': sp_tk[k][12].split("$"),
                                         'params_dict': params_dict,
                                         'lvl': int(sp_tk[k][20]),

                                         }
                                perehs.append(pereh)

                        if sp_tk[j][16] == '':
                            params_dict = dict()
                        else:
                            params_dict = eval(sp_tk[j][16])
                        if self.check_val_on_unrecalcitrant_mark(sp_tk[j][7]):
                            t_sht = sp_tk[j][7]
                        else:
                            t_sht = F.valm(sp_tk[j][7])
                        if self.check_val_on_unrecalcitrant_mark(sp_tk[j][6]):
                            t_pz = sp_tk[j][6]
                        else:
                            t_pz = F.valm(sp_tk[j][6])

                        if sp_tk[j][8] not in self.DICT_PROFESSIONS:
                            if self.silent_mode:
                                continue
                            CQT.msgbox(f'Некорректный код профессии необходимо править техкарту: {self.nn}')
                            return
                        oper = {"cod": DICT_OP_NAME[sp_tk[j][0]]['kod'],
                                "name_ver": sp_tk[j][0],
                                'doc_mark': sp_tk[j][1],
                                'doc_card': sp_tk[j][13].split("$"),
                                'doc': sp_tk[j][15],
                                's_name': sp_tk[j][2],
                                's_name_full': sp_tk[j][3],
                                'rab_centr': sp_tk[j][4],
                                'oborudovanie': sp_tk[j][5],
                                't_pz': t_pz,
                                't_sht': t_sht,
                                'profession': sp_tk[j][8],
                                'kr': F.valm(sp_tk[j][9]),
                                'materials': mats,
                                'koid': F.valm(sp_tk[j][11]),
                                'params': sp_tk[j][14].split("$"),
                                'params_dict': params_dict,
                                'lvl': int(sp_tk[j][20]),
                                'perehs': perehs
                                }

                        opers.append(oper)

                tk = {"name_ver": sp_tk[i][0],
                      'doc_mark': sp_tk[i][1],
                      'doc_card': sp_tk[i][13].split("$"),
                      'doc': sp_tk[i][15],
                      's_name': sp_tk[i][2],
                      's_name_full': sp_tk[i][3],

                      'date': sp_tk[i][5],
                      'razrabotal': sp_tk[i][6],
                      'primech': sp_tk[i][7],
                      'params': sp_tk[i][14],
                      'lvl': int(sp_tk[i][20]),
                      'opers': opers
                      }
                bodys.append(tk)
        self.tk = {'hat': {'dse_name': sp_tk[0][0],
                           'tk_name': sp_tk[1][0],
                           'litera': sp_tk[2][0],
                           'razrabotal_name': sp_tk[3][0],
                           'razrabotal_date': sp_tk[4][0],
                           'proveril_name': sp_tk[5][0],
                           'normiroval_name': sp_tk[6][0],
                           'metrolog_exsp_name': sp_tk[7][0],
                           'normokontrol': sp_tk[8][0],
                           'primechanie': sp_tk[9][0],

                           },
                   'bodys': bodys}
        self.sp_tk = sp_tk
        if self.fix_mat and self.fl_fix:
            self.save_tk()

    @property
    def active_tk(self) -> Tech_kard | None:
        if self.tech_cards:
            return self.tech_cards[0]

    def __repr__(self):
        return f'{str(self.dse)}, {len(self.active_tk.opers)} opers'

    @staticmethod
    def resolve_path(putf):
        path = pathlib.Path(putf)
        if path.is_file() or not path.parent.is_dir():
            return putf
        key = path.name.replace(' ', '_')
        matches = [
            p for p in path.parent.iterdir()
            if p.name.replace(' ', '_') == key and p.is_file()
        ]
        if len(matches) > 1:
            raise ValueError(
                'Неоднозначное имя файла техкарты:\n' +
                '\n'.join(p.name for p in matches)
            )
        return str(matches[0]) if matches else putf

    def get_dict_params(self) -> dict:
        rez = dict()
        act_tk = self.active_tk
        for oper in act_tk.opers:
            rez.update(oper.get_dict_params())
        return rez

    def add_tech_kard(self, list_data: list) -> Tech_kard:
        tk = Tech_kard(self, list_data)
        if tk:
            self.tech_cards.append(tk)
        return tk

    def check_tk(self) -> str | None:  # 03.09.25
        """
        Проверка техкарты на доступность атрибутов для последующего парсинга
        """
        nn = self.dse["Номенклатурный_номер"]
        if self.tk is None:
            return f'Не найдена {nn!r}'
        if isinstance(self.tk, dict) and not self.tk.get('bodys'):
            return f'Техкарта {nn!r} не содержит операций'

    def recalc_materials(self, strict: bool = False) -> list[str]:  # 24.11.25
        """
        Пересчет норм материалов на операцию заложенных в db_nomenclature.complex_filtr
        @strict показывать все ошибки (для дебага)
        """
        messages = []
        nn = self.dse["Номенклатурный_номер"]
        if error := self.check_tk():
            return [error]
        for i, tk in enumerate(self.tk['bodys']):
            for j, oper in enumerate(tk['opers']):
                oper_name = oper["name_ver"]
                params = prepareed_params = oper['params_dict']
                if isinstance(params, dict):
                    prepareed_params = F.list_of_dicts_to_list_of_lists([params])
                if not isinstance(prepareed_params, list):
                    oper_name = oper["name_ver"]
                    print(f'ДСЕ: {nn} Строка: {i} Операции: {oper_name!r} некорректный тип параметров')
                    messages.append(f'ДСЕ: {nn} Строка: {i} Операции: {oper_name!r} некорректный тип параметров')
                    continue
                try:
                    recalced_mats_str = operacii.materiali(self, oper['name_ver'], prepareed_params)
                    if recalced_mats_str is None:  # Операция не найдена в функции materiali
                        continue
                except Exception as e:
                    msg = f"Ошибка при расчёте материалов к операции: {oper_name} дсе: {nn}'"
                    print(f'[Techkards.recalced_mats] {msg}')
                    if strict:
                        messages.append(msg)
                    continue
                oper['materials'] = self.unpack_materials(recalced_mats_str.split('{'))
                recalced_mats = self.unpack_materials(recalced_mats_str.split('{'))  # 21.11.25
                if recalced_mats:
                    oper['materials'] = recalced_mats
                # for new_mat in recalced_mats:
                #     replace_idx = None
                #     for idx, old_mat in enumerate(orig_mats):
                #         if new_mat['cod'] == old_mat['cod']:
                #             replace_idx = idx
                #             break
                #     if replace_idx is not None:
                #         orig_mats[replace_idx] = new_mat.copy()
                #     else:
                #         orig_mats.append(new_mat)
                # oper['materials'] = orig_mats
        return messages

    def unpack_materials(self, splited_row: list[str]):
        db_nomen = CFG.Config.project.db_nomen
        mats = []
        for _ in splited_row:
            if _ == '':
                break
            if len(_.split("$")) == 3:
                ed_izm = ''
                dict_ed_izm = CSQ.custom_request_c(db_nomen,
                                                   f"""SELECT * FROM nomen WHERE Код = "{_.split("$")[0]}"; """,
                                                   rez_dict=True)
                if len(dict_ed_izm) > 0:
                    ed_izm = dict_ed_izm[0]['ЕдиницаИзмерения']
                mats.append({"cod": _.split("$")[0], "naimen": _.split("$")[1], "ed_izm": ed_izm,
                             "norma": F.valm(_.split("$")[2])})
                if self.fix_mat:
                    self.fl_fix = True

            else:
                try:
                    mats.append({"cod": _.split("$")[0], "naimen": _.split("$")[1], "ed_izm": _.split("$")[2],
                                 "norma": F.valm(_.split("$")[3])})
                except:
                    print(f'error load mats')
        return mats

    def check_code_profession(self, code: str):  # 10.04.25
        config = CFG.Config
        query = f"SELECT COUNT(*) as Количество FROM professions WHERE код = {code!r} AND poki = {config.place.poki}"
        response = CSQ.custom_request_c(
            config.project.db_users,
            query,
            rez_dict=True,
            one=True
        )
        return isinstance(response, dict) and response.get('Количество') >= 1

    def _spis_parametrov_na_perehod(self, oper: str, spis_op: list):
        rez = []
        for i in range(len(spis_op)):
            if spis_op[i][0] == oper and len(spis_op[i]) > 2:
                spis_per = spis_op[i][2].split(';')
                for j in range(len(spis_per)):
                    rez.append(spis_per[j])
                break
        return rez

    def recalc_opers(self, list_opers_name=[], DICT_OPERS=None):
        list_errors = []
        list_edit = []
        if list_opers_name == []:
            list_opers_name = list(DICT_OPERS.keys())
        dict_tpz = {k: DICT_OPERS[k]['Tpz'] for k in DICT_OPERS.keys()}
        for oper_recalc in list_opers_name:
            for i, tk in enumerate(self.tk['bodys']):
                for j, oper in enumerate(tk['opers']):
                    if oper['name_ver'] not in list_opers_name:  # 09.06.2025 (по задаче 100055272 )
                        self.tk['bodys'][i]['opers'][j]['t_sht'] = self.clean_unrecalc_mark(oper['t_sht'])
                        self.tk['bodys'][i]['opers'][j]['t_pz'] = self.clean_unrecalc_mark(oper['t_pz'])
                    if oper['name_ver'] == oper_recalc:
                        if self.check_val_on_unrecalcitrant_mark(oper['t_sht']):
                            self.tk['bodys'][i]['opers'][j]['t_sht'] = self.clean_unrecalc_mark(oper['t_sht'])
                            self.tk['bodys'][i]['opers'][j]['t_pz'] = self.clean_unrecalc_mark(oper['t_pz'])
                            continue
                        time_pereh_summ = 0
                        time_oper_pz = dict_tpz[oper['name_ver']]
                        for k, pereh in enumerate(oper['perehs']):
                            tsht_pereh = 0
                            try:
                                tsht_pereh = operacii.vremya_tsht_perehodi(oper['name_ver'], pereh['name_ver'],
                                                                           pereh['params_dict'], oper['params_dict'])
                                if tsht_pereh is None:  # 07.04.25
                                    tsht_pereh = F.valm(pereh['t_sht'])
                                    list_edit.append(
                                        f'Переход: {pereh["name_ver"]} не был пересчитан из-за отсутствия формулы(Выставлено время из техкарты)({tsht_pereh})')
                            except Exception as e:
                                list_errors.append(
                                    f"{self.dse['Номенклатурный_номер']} ошибка расчета перехода: {oper['name_ver']!r}.{pereh['name_ver']!r} {oper['params']}")

                            time_pereh_summ += tsht_pereh
                            if tsht_pereh == 0:
                                self.tk['bodys'][i]['opers'][j]['perehs'][k]['t_sht'] = ''
                        try:
                            time_oper = operacii.vremya_tsht(oper['name_ver'], oper['params_dict'])
                            if time_oper is None:  # 07.04.25
                                time_oper = F.valm(oper['t_sht'])
                                list_edit.append(
                                    f'Операция: {oper["name_ver"]} не была пересчитана из-за отсутствия формулы(Выставлено время из техкарты)({time_oper})')
                        except Exception as e:
                            list_errors.append(
                                f"{self.dse['Номенклатурный_номер']} ошибка расчета {oper['s_name']} {oper['name_ver']} {oper['params']}")
                            continue
                        if time_oper == None:
                            list_errors.append(
                                f"{self.dse['Номенклатурный_номер']} пустые параметры в операции {oper['s_name']} {oper['name_ver']} {oper['params']}")
                            continue
                        if type(time_oper) == tuple:
                            time_oper, time_oper_pz = time_oper
                        if time_oper == 0:
                            stalo_tsht = time_pereh_summ
                        else:
                            stalo_tsht = time_oper
                        if stalo_tsht == 0 and self.xl_formulas.check_strict_calc(
                                operation=oper['name_ver']):  # 15.04.25
                            list_errors.append(
                                'Операция с обязательным пересчетом "[{s_num}]{oper}" вернула 0 тшт'.format(
                                    oper=oper['name_ver'],
                                    s_num=oper['s_name']
                                ))
                        if stalo_tsht != self.tk['bodys'][i]['opers'][j]['t_sht']:
                            msg = (
                                f"{oper['name_ver']}: Тшт= было {self.tk['bodys'][i]['opers'][j]['t_sht']}  / стало {stalo_tsht}")
                            print(msg)
                            list_edit.append(msg)
                        if time_oper_pz != self.tk['bodys'][i]['opers'][j]['t_pz']:
                            msg = (
                                f"{oper['name_ver']}: Тшт= было {self.tk['bodys'][i]['opers'][j]['t_pz']}   / стало {time_oper_pz}")
                            print(msg)
                            list_edit.append(msg)
                        self.tk['bodys'][i]['opers'][j]['t_sht'] = F.valm(stalo_tsht)  # 03.04.25
                        self.tk['bodys'][i]['opers'][j]['t_pz'] = F.valm(time_oper_pz)

            if len(list_errors) > 0:
                return list_errors, list_edit
        return None, list_edit

    def check_val_on_unrecalcitrant_mark(self, val):
        return str(val).startswith(self.UNRECALC_MARK)

    def clean_unrecalc_mark(self, val):
        cleaned_value = str(val).lstrip(self.UNRECALC_MARK)
        if not F.is_numeric(cleaned_value):
            return 0
        return float(str(val).lstrip(self.UNRECALC_MARK))

    def get_oper(self, nom_oper: str):
        if not self.tk['bodys'] or not self.tk['bodys'][0]:  # 30.07.25
            return None
        for oper in self.tk['bodys'][0]['opers']:
            if oper['s_name'] == nom_oper:
                return oper

    def get_attached_operation_files(self, num_oper: str, allowed_ext: list[str] = None):
        oper = self.get_oper(num_oper)
        tk_name = self.dse['Номер_техкарты']
        if not isinstance(oper['doc'], str) or not oper['doc'].strip():
            return []
        reestr_files = CSQ.custom_request_c(CFG.Config.project.db_files, f"""
            SELECT t_kards.file_name
            FROM t_kards
            LEFT JOIN names ON t_kards.file_name = names.name
            WHERE t_kards.t_kard_name = {tk_name!r}""", one_column=True, hat_c=False)
        filenames = []
        for filename in oper['doc'].split('%20'):
            if not filename.strip() or filename not in reestr_files:
                continue
            name, ext = os.path.splitext(filename)
            if allowed_ext and ext not in allowed_ext:
                continue
            filenames.append(filename)
        return filenames

    def _update_params_oper(self, DICT_OPERS):
        def fix_sv(params, params_db):
            if len(params_db) == len(params) + 1:
                params.append('1')
            return params

        for tk in self.tk['bodys']:
            for oper in tk['opers']:
                mark_ignore_params = self.check_val_on_unrecalcitrant_mark(
                    oper['t_sht']) or self.check_val_on_unrecalcitrant_mark(oper['t_pz'])
                if mark_ignore_params:
                    continue
                params_db = []
                if self.xl_formulas.check_op(oper['name_ver'], True):
                    params_db = []
                    for key in self.xl_formulas.get_op_params(oper['name_ver']):
                        params_db.append(key)
                elif oper['name_ver'] in operacii.Data_oper_norm.DICT_OPERS_CALC:
                    params_db = []
                    if CFG.Config.place.poki == 0:
                        for key in operacii.Data_oper_norm.DICT_OPERS_CALC[oper['name_ver']].keys():
                            params_db.append(key)
                    if oper['name_ver'] == 'Сварка':
                        oper['params'] = fix_sv(oper['params'], params_db)
                else:
                    if oper['name_ver'] in DICT_OPERS:
                        if DICT_OPERS[oper['name_ver']]['Vars']:
                            params_db = [_.split(':')[0] for _ in DICT_OPERS[oper['name_ver']]['Vars'].split(';')]
                if len(params_db) > 0:
                    if len(params_db) == len(oper['params']):
                        oper['params_dict'] = F.list_of_lists_to_list_of_dicts([params_db,
                                                                                oper['params']])[0]


                for pereh in oper['perehs']:
                    pereh_path = self.xl_formulas.get_pereh_txt_path(
                        oper_name=oper['name_ver'])  # Путь к txt с учетом poki
                    # if F.existence_file_c(F.scfg('cash') + os.sep + oper['name_ver'] + ".txt"):
                    if F.existence_file_c(pereh_path):
                        spis_pereh = F.open_file_c(pereh_path, False, "|")
                        if self.xl_formulas.check_per(oper['name_ver'], pereh['name_ver'], True):
                            params_names = self.xl_formulas.get_per_params(oper['name_ver'], pereh['name_ver'])
                        else:
                            params_names = self._spis_parametrov_na_perehod(pereh['name_ver'], spis_pereh)
                        if len(params_names) > 0:
                            if len(params_names) == len(pereh['params']):
                                pereh['params_dict'] = F.list_of_lists_to_list_of_dicts([params_names,
                                                                                         pereh['params']])[0]
                            else:
                                pereh['t_sht'] = 0
                                pereh['params'] = []
                                pereh['params_dict'] = dict()

    def save_tk(self, nom_mk: int = '', path_docs='', save_into_mk=False):
        if nom_mk == '':
            nom_mk = self.nom_mk
        if save_into_mk:
            if self.nom_mk == '':
                print(f' Techkards save_tk не заполнена nom_mk')
                return False
        if path_docs == '':
            path_docs = self.path_docs

        data_list = [[self.tk['hat']['dse_name']],
                     [self.tk['hat']['tk_name']],
                     [self.tk['hat']['litera']],
                     [self.tk['hat']['razrabotal_name']],
                     [self.tk['hat']['razrabotal_date']],
                     [self.tk['hat']['proveril_name']],
                     [self.tk['hat']['normiroval_name']],
                     [self.tk['hat']['metrolog_exsp_name']],
                     [self.tk['hat']['normokontrol']],
                     [self.tk['hat']['primechanie']],
                     ]
        for i in range(len(data_list)):
            if data_list[i] != self.sp_tk[i]:
                print(f' {self.sp_tk[i]} {data_list[i]}')

        i = 10
        for tk in self.tk['bodys']:
            tmp = [tk['name_ver'], tk['doc_mark'], tk['s_name'], tk['s_name_full'], '', tk['date'],
                   tk['razrabotal'], tk['primech'], '', '', '', '', '', "$".join(tk['doc_card']),
                   "$".join(tk['params']), tk['doc'], '', '', '', '', str(tk['lvl'])]
            data_list.append(tmp)
            for j in range(len(self.sp_tk[i])):
                if self.sp_tk[i][j] != tmp[j]:
                    # print(f' {self.sp_tk[i][j]} {tmp[j]}')
                    pass
            i += 1
            for oper in tk['opers']:

                tmp_list_mat = []
                for line_mat in oper['materials']:
                    line = "$".join([line_mat['cod'], line_mat['naimen'], line_mat['ed_izm'],
                                     '{:.8f}'.format(round(line_mat['norma'], 8))])
                    tmp_list_mat.append(line)
                mats = "{".join(tmp_list_mat)

                tmp = [oper['name_ver'], oper['doc_mark'], oper['s_name'], oper['s_name_full'], oper['rab_centr'],
                       oper['oborudovanie'],
                       str(oper['t_pz']), str(oper['t_sht']), oper['profession'], str(oper['kr']), mats,
                       str(oper['koid']), '',
                       "$".join(oper['doc_card']),
                       "$".join(oper['params']), oper['doc'], oper['params_dict'], '', '', '', str(oper['lvl'])]
                data_list.append(tmp)
                for j in range(len(self.sp_tk[i])):
                    if self.sp_tk[i][j] != tmp[j]:
                        # print(f' {self.sp_tk[i][j]} {tmp[j]}')
                        pass
                i += 1
                for pereh in oper['perehs']:
                    tmp = [pereh['name_ver'], pereh['doc_mark'], pereh['s_name'], pereh['s_name_full'], '', '', '',
                           str(pereh['t_sht']), '', '', '', "$".join(pereh['prisposobs']), "$".join(pereh['instrums']),
                           "$".join(pereh['doc_card']), "$".join(pereh['params']), '', pereh['params_dict'], '', '', '',
                           str(pereh['lvl'])]
                    data_list.append(tmp)
                    for j in range(len(self.sp_tk[i])):
                        if self.sp_tk[i][j] != tmp[j]:
                            # print(f' {self.sp_tk[i][j]} {tmp[j]}')
                            pass
                    i += 1
        if data_list != self.sp_tk:
            # print(f'ERROR')
            pass
        name_tk = self.dse['Номер_техкарты'] + '_' + self.dse['Номенклатурный_номер'] + ".txt"
        if F.existence_file_c(path_docs) == False:
            F.create_dir_c(path_docs)
        if save_into_mk != '':
            if F.existence_file_c(path_docs + os.sep + nom_mk) == False:
                F.create_dir_c(path_docs + os.sep + nom_mk)
            F.write_file_c(path_docs + os.sep + nom_mk + os.sep + name_tk, data_list, separ="|", pickl=True)
            print(f'Save successfull {path_docs + os.sep + nom_mk + os.sep + name_tk}')
        else:
            F.write_file_c(path_docs + os.sep + name_tk, data_list, separ="|", pickl=True)
            print(f'Save successfull {path_docs + os.sep + name_tk}')

    def save_approve(self, surname: str) -> bool:
        try:
            self.tk['hat']['proveril_name'] = surname
            self.save_tk()
            return True
        except Exception as e:
            return False

    def list_osn_mats(self, DICT_VID_NOMEN: dict, DICT_NOMEN: dict) -> list:
        return []


class _base_marshrut_cards(_ImportDb):
    db = db_naryad = CFG.Config.project.db_naryad
    db_resxml = CFG.Config.project.db_resxml
    db_users = CFG.Config.project.db_users
    db_kplan = CFG.Config.project.db_kplan

    @staticmethod
    def get_str_select() -> str:
        dict_fields = CSQ.dict_types_tbl(CFG_prj.db_naryad, 'mk')
        select_list = [_ for _, v in dict_fields.items() if
                       v not in [bytes] and _ not in ['Номер_заказа', 'Номер_проекта']]
        str_select = ', '.join([f'mk.{field}' for field in select_list])
        return str_select

    def _calc_dict_rc(self):
        DICT_RC = dict()
        custom_request_c = f'''SELECT 
                rab_c.Код,
                etaps.name as etaps_name,
                rab_c.Имя as Имя
             FROM rab_c INNER JOIN etaps ON etaps.s_num = rab_c.etaps_num WHERE rab_c.poki = {CFG.Config.place.poki};'''

        SPIS_RC = CSQ.custom_request_c(self.db_users, custom_request_c, hat_c=False, rez_dict=True,
                                       attach_dbs=self.db_naryad)
        DICT_RC = F.deploy_dict_c(SPIS_RC, 'Код')
        return DICT_RC


class Marshrut_cards_list(_base_marshrut_cards):
    def __init__(self, set_nums: set[int] | list[int] | tuple[int], load_resource: bool = True):
        if DPACKS.DATA_MK_PACK is not None:
            self.DICT_RC = DPACKS.DATA_MK_PACK.DICT_ETAPS_RC_BY_CODE
        else:
            self.DICT_RC = self._calc_dict_rc()

        str_select = self.get_str_select()
        postfix = 'NULL as res,'
        join_postfix = ''
        attach_dbs = [self.db_kplan]
        if load_resource:
            postfix = f'res.data as res, '
            join_postfix = f'LEFT JOIN res ON res.Номер_мк = mk.Пномер '
            if CFG.Config.project.db_resxml not in attach_dbs:
                attach_dbs.append(self.db_resxml)
        request = f"""
                        SELECT 
                        {str_select},
                        mk.Обеспечение,

                         CASE WHEN знпр."№проекта" IS NOT NULL 
                           THEN знпр."№проекта" 
                           ELSE mk.Номер_проекта 
                           END AS Номер_проекта, 


                            CASE WHEN знпр."№ERP" IS NOT NULL 
                           THEN знпр."№ERP" 
                           ELSE mk.Номер_заказа 
                           END AS Номер_заказа,

                        {postfix}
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
                        LEFT JOIN plan ON plan.Пномер = mk.НомКплан  
                       LEFT JOIN пл_оуп ON пл_оуп.НомПл = mk.НомКплан 
                        LEFT JOIN знпр ON знпр.s_num = пл_оуп.Пномер_ЗП
                                        LEFT JOIN Тип_мк ON Тип_мк.Пномер = mk.Тип 
                                        {join_postfix}
                           WHERE mk.Пномер in ({CSQ.prepare_list_to_tuple(set_nums)});"""

        data = CSQ.custom_request_c(self.db_naryad, request, rez_dict=True, attach_dbs=attach_dbs)

        req_nars = f"""SELECT ФИО, ФИО2, Фвремя, Фвремя2, 
               ДСЕ_ID, Операции, Опер_колво, Номер_мк
          FROM naryad WHERE Номер_мк in ({CSQ.prepare_list_to_tuple(set_nums)}) and Внеплан == {CFG.Config.place.КодыНарядов.Плановая};"""
        data_nars = CSQ.custom_request_c(self.db_naryad, req_nars, rez_dict=True)
        self.marshrut_cards: list[Marshrut_cards] = []
        self.marshrut_cards_dict: dict[int,Marshrut_cards] = dict()
        for it in data:
            list_nars = [_ for _ in data_nars if _['Номер_мк'] == it['Пномер']]
            mk_o =  Marshrut_cards(None, None, None, load_resource, it, it['res'], self.DICT_RC, list_nars)

            self.marshrut_cards.append(mk_o)
            self.marshrut_cards_dict[mk_o.Пномер] = mk_o


class Marshrut_cards(_base_marshrut_cards):
    def __init__(self,
                 nom_mk: int,
                 db_mk,  # del
                 db_resxml='',  # del
                 load_resource=True,
                 row_from_db: dict = None,
                 byte_data_res_from_db=None,

                 DICT_RC_BY_CODE=None,
                 list_nars: list[dict] = None,
                 dict_etaps: dict = None,
                 res_spec:ResSpec = None,
                 ):

        if row_from_db:
            row = row_from_db
        else:
            str_select = self.get_str_select()

            request = f"""
                            SELECT 
                            {str_select},
                            mk.Обеспечение,

                            CASE WHEN знпр."№проекта" IS NOT NULL 
                           THEN знпр."№проекта" 
                           ELSE mk.Номер_проекта 
                           END AS Номер_проекта, 


                            CASE WHEN знпр."№ERP" IS NOT NULL 
                           THEN знпр."№ERP" 
                           ELSE mk.Номер_заказа 
                           END AS Номер_заказа,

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
                            LEFT JOIN plan ON plan.Пномер = mk.НомКплан  
                           LEFT JOIN пл_оуп ON пл_оуп.НомПл = mk.НомКплан 
                            LEFT JOIN знпр ON знпр.s_num = пл_оуп.Пномер_ЗП
                                            LEFT JOIN Тип_мк ON Тип_мк.Пномер = mk.Тип 
                               WHERE mk.Пномер = {nom_mk};"""

            row = CSQ.custom_request_c(db_mk, request, rez_dict=True, attach_dbs=self.db_kplan)[0]

        self.row = row
        self.Пномер = None,
        self.Дата = None,
        self.Статус = None,
        self.Номенклатура = None,
        self.Номер_заказа = None,
        self.Номер_проекта = None,
        self.Вид = None,
        self.Примечание = None,
        self.Основание = None,
        self.Прогресс = None,
        self.Приоритет = None,
        self.Направление = None,
        self.Вес = None,
        self.xml = None,
        self.Количество = None,
        self.Статус_ЧПУ = None,
        self.Дата_завершения = None,
        self.Коэф_парал = None,
        self.Обеспечение = None,
        self.Место = None,
        self.Искл_план_рм = None,
        self.Тип = None,
        self.Ресурсная_дата = None,
        self.ФИО = None,
        self.НомКплан = None,
        self.check_execute_opers = None,
        self.Тип_доработки = None,
        self.На_удал = None
        self.дорезки_мк_Причина = None
        self.тип_дорезок_Имя = None
        self.тип_дорезок_Коэффициент_наряда = None
        self.тип_доработок_Имя = None
        self.тип_доработок_Коэффициент_наряда = None
        self.Тип_мк_Имя = None
        self.Тип_мк_rgb = None
        self.ТипВыгрузкиТрЗт = None
        self.xml_with_pki = None
        self.res = None
        self.res_o: ResSpec | None = None
        self.Ресурсная: bytes| None = None
        self.DICT_RC = DICT_RC_BY_CODE
        if self.DICT_RC is None:
            if DPACKS.DATA_MK_PACK is not None:
                self.DICT_RC = DPACKS.DATA_MK_PACK.DICT_ETAPS_RC_BY_CODE
            else:
                self.DICT_RC = self._calc_dict_rc()

        self.parce_row_dict(row)

        nom_mk = self.Пномер
        if self.Пномер != None:
            if load_resource:
                if res_spec:
                    self.res_o = res_spec
                    self.res_o.mk_o = self
                    self.res = self.res_o._wet_data
                else:
                    self.res = Marshrut_cards._load_res(self.Пномер, db_resxml=self.db_resxml,
                                                        byte_data_res_from_db=byte_data_res_from_db,
                                                        list_nars=list_nars,
                                                        dict_etaps=self.DICT_RC)
                    self.res_o = ResSpec(wet_data=self.res, mk_o=self)

    def get_poz(self) -> Pozition:
        self.poz: Pozition = Pozition(self.НомКплан)
        return self.poz

    def calc_poki(self) -> int | None:
        return CSQ.custom_request_c(  # 07.04.2026
            self.db_naryad,
            f"""SELECT poki FROM plan WHERE Пномер = {self.НомКплан};""", hat_c=False, one=True,
            one_column=True,
            attach_dbs=self.db_kplan
        )

    def is_del(self):
        if "На_удал" not in self.__dict__:
            return False
        if self.На_удал == None:
            return False
        return bool(self.На_удал)

    def update_norm_time(self, list_opers, db_dse, DICT_OPERS):
        print(f"Обновление МК {self.Пномер}")
        list_errors = []
        for i, dse in enumerate(self.res):
            for j, oper in enumerate(dse['Операции']):
                if oper['Опер_наименование'] in list_opers:
                    print(f"    ДСЕ {dse['Номенклатурный_номер']}:")
                    tk = Techkards(dse['Номенклатурный_номер'], db_dse, DICT_OP_NAME=self.DICT_OP_NAME)
                    tk._update_params_oper(DICT_OPERS)
                    rez_recalc = tk.recalc_opers(list_opers, DICT_OPERS)
                    if rez_recalc != None:
                        for item in rez_recalc:
                            list_errors.append(item)
                        continue
                    tk.save_tk()
                    tk.save_tk(self.Пномер, save_into_mk=True)
                    fl = False
                    dict_oper_tk = tk.get_oper(oper['Опер_номер'])
                    if oper['Опер_Тпз'] != dict_oper_tk['t_pz']:
                        print(f"        Тпз Было {oper['Опер_Тпз']}  Стало {dict_oper_tk['t_pz']}")
                        oper['Опер_Тпз'] = dict_oper_tk['t_pz']
                        fl = True
                    if oper['Опер_Тшт'] != round(dict_oper_tk['t_sht'] * dse['Количество'], 2):
                        print(
                            f"        Тшт Было {oper['Опер_Тшт']}  Стало {round(dict_oper_tk['t_sht'] * dse['Количество'], 2)}")
                        oper['Опер_Тшт'] = round(dict_oper_tk['t_sht'] * dse['Количество'], 2)
                        fl = True
                    if oper['Опер_Тшт_ед'] != dict_oper_tk['t_sht']:
                        print(f"        Тшт_ед Было {oper['Опер_Тшт_ед']}  Стало {dict_oper_tk['t_sht']}")
                        oper['Опер_Тшт_ед'] = dict_oper_tk['t_sht']
                        fl = True
                    if oper['Опер_КР'] != dict_oper_tk['kr']:
                        print(f"        КР Было {oper['Опер_КР']}  Стало {dict_oper_tk['kr']}")
                        oper['Опер_КР'] = dict_oper_tk['kr']
                        fl = True
                    if oper['Опер_КОИД'] != dict_oper_tk['koid']:
                        print(f"        КОИД Было {oper['Опер_КОИД']}  Стало {dict_oper_tk['koid']}")
                        oper['Опер_КОИД'] = dict_oper_tk['koid']
                        fl = True
        if len(list_errors) > 0:
            CQT.msgbox(pprint.pformat(list_errors))
            F.copy_bufer('\n'.join(list_errors))
        if fl:
            self.save_res()

    def update_naryads(self, DICT_OPERS):
        pass
        list_nar = CSQ.custom_request_c(self.db,
                                        f"""SELECT Пномер, Внеплан FROM naryad WHERE Номер_мк = {self.Пномер};""",
                                        rez_dict=True)
        for nom_nar in list_nar:
            nar = Naryads(nom_nar['Пномер'], self.db)
            nar.mk = self
            nar.recalc_by_mk(DICT_OPERS)

    def get_month_zaversh(self) -> str:
        if F.is_date(self.Дата_завершения):
            return F.datetostr(F.strtodate(self.Дата_завершения), "%Y-%m")
        return ''

    def get_pyear(self):
        pyear = self.Номер_заказа + "$" + F.datetostr(F.strtodate("20" + self.Дата), "%Y")

    def count_izdeliy(self):
        return self.Количество

    def get_dict_vid_rab(self, DICT_PROFESSIONS, only_osvoeno=False, by_one_izd=True):
        dict_vid_rab = dict()
        for dse in self.res:
            kol_dse = dse['Количество']
            for oper in dse['Операции']:
                kod_prof = oper['Опер_профессия_код']
                if kod_prof not in DICT_PROFESSIONS:
                    print(f'''err kod_prof = {kod_prof} {oper['Опер_профессия_наименование']} not 
                     in DICT_PROFESSIONS MK {self.Пномер}, dse {dse['Номенклатурный_номер']}, 
                      oper {oper['Опер_номер']} {oper['Опер_наименование']}''')
                    continue
                vid_rab = DICT_PROFESSIONS[kod_prof]['Вид_работ']
                if only_osvoeno:
                    minutes = 0
                    if 'Закрыто,шт.' in oper:
                        minutes = oper['Опер_Тпз'] + oper['Опер_Тшт'] / kol_dse * oper['Закрыто,шт.']
                else:
                    minutes = oper['Опер_Тпз'] + oper['Опер_Тшт']
                if vid_rab not in dict_vid_rab:
                    dict_vid_rab[vid_rab] = 0

                if by_one_izd:
                    dict_vid_rab[vid_rab] += minutes / self.count_izdeliy()
                else:
                    dict_vid_rab[vid_rab] += minutes
        return dict_vid_rab

    @staticmethod
    def _load_res(nom_mk: int, db_resxml='', byte_data_res_from_db=None, list_nars: list[dict] = None,
                  dict_etaps: dict = None)->list[dict]:
        if db_resxml == '':
            db_resxml = CFG_prj.db_resxml
        if byte_data_res_from_db:
            res = load_res(nom_mk=[nom_mk, [byte_data_res_from_db]], list_nars=list_nars, dict_etaps=dict_etaps)
        else:
            # res = CSQ.custom_request_c(db_resxml, f'''SELECT data FROM res WHERE Номер_мк == {nom_mk}''')
            res = load_res(nom_mk, db_resxml=db_resxml, list_nars=list_nars, dict_etaps=dict_etaps)

        return res

    def save_res(self, db_resxml=''):
        if db_resxml == '':
            db_resxml = CFG_prj.db_resxml
        if 'res' not in self.__dict__:
            return False
        blob1 = F.to_binary_pickle(self.res)
        blob = CSQ.for_blob(blob1)

        CSQ.custom_request_c(db_resxml, f'''UPDATE res SET data = ? WHERE Номер_мк = ?;''',
                             list_of_lists_c=[blob1, self.Пномер])
        return True

    def get_etap_by_num_operation(self, num_pp: str, oper_num: str):
        try:
            for dse in self.res:
                if int(dse['Номерпп']) == int(num_pp):
                    for oper in dse['Операции']:
                        if oper['Опер_номер'] == oper_num:
                            return self.DICT_RC[oper['Опер_РЦ_код']]['etaps_name'], oper['Опер_РЦ_код'], None
        except Exception as e:
            print(f'Marshrut_cards.get_etap_by_num_operation ошибка при поиске этапа: {e}')
        return None, None, f'Не найден этап для {num_pp} с номером операции {oper_num}'


class _Naryad_base():
    @staticmethod
    def calc_dict_empl(self=None, db_users: str=None) -> list[dict]:
        data = F.deploy_dict_c(CSQ.custom_request_c(CFG_prj.db_users, custom_request_c=f"""SELECT * FROM employee WHERE Пномер IN( SELECT Пномер FROM (SELECT
            	MAX(Пномер) as Пномер,
            	ФИО
            FROM
            	employee
            GROUP BY
            	ФИО
            HAVING COUNT(*) >= 1 )) order by ФИО;""", rez_dict=True), 'ФИО')
        return data

    def calc_dict_dolgn_etap(self, db_naryad: str) -> list[dict]:
        return F.deploy_dict_c(
            CSQ.custom_request_c(db_naryad, f"""SELECT * FROM dolgn_etap""", rez_dict=True),
            'Должность')

    @staticmethod
    def calc_dict_opers(self=None, db_naryad: str=None) -> list[dict]:
        return F.deploy_dict_c(
            CSQ.custom_request_c(CFG_prj.db_naryad, f"""SELECT * FROM operacii WHERE poki = {CFG.Config.place.poki}""",
                                 rez_dict=True),
            'name')


class Naryad_list(_Naryad_base):
    def __init__(self, set_nums:set=None,
                 dict_dolgn_etap=None,
                 dict_empl=None,
                 dict_opers=None,
                 PREPARED_DICT_DATA_DOLGN_ETAP=None,
                 mk_num:int=None
                 ):
        if set_nums is None and mk_num is None:
            raise AttributeError(f'set_nums or mk_num must be not None')

        self.db_naryad = CFG.Config.project.db_naryad
        self.db_users = CFG.Config.project.db_users
        self.error: bool = False

        if DPACKS.DATA_NARYAD_PACK is not None:
            self._dict_dolgn_etap = DPACKS.DATA_NARYAD_PACK.DICT_DOLGN_ETAP
            self._dict_empl = DPACKS.DATA_NARYAD_PACK.DICT_EMPL
            self._dict_opers = DPACKS.DATA_NARYAD_PACK.DICT_OPERS
            self._PREPARED_DICT_DATA_DOLGN_ETAP = DPACKS.DATA_NARYAD_PACK.DICT_DATA_DOLGN_ETAP
        else:
            self._dict_dolgn_etap = self.calc_dict_dolgn_etap(self.db_naryad) if dict_dolgn_etap is None else dict_dolgn_etap
            self._dict_empl = self.calc_dict_empl(self.db_users) if dict_empl is None else dict_empl
            self._dict_opers = self.calc_dict_opers(self.db_naryad) if dict_opers is None else dict_opers
            self._PREPARED_DICT_DATA_DOLGN_ETAP = prepare_dolg_etap_for_calc_pozition_fact_kpl() if PREPARED_DICT_DATA_DOLGN_ETAP is None else PREPARED_DICT_DATA_DOLGN_ETAP

        if mk_num is not None:
            data = CSQ.custom_request_c(self.db_naryad, f'''SELECT naryad.*, mk.Дата as ДатаМК FROM naryad JOIN mk ON mk.Пномер = naryad.Номер_мк 
                        WHERE mk.Пномер = {mk_num};''', rez_dict=True)
        else:
            data = CSQ.custom_request_c(self.db_naryad, f'''SELECT naryad.*, mk.Дата as ДатаМК FROM naryad JOIN mk ON mk.Пномер = naryad.Номер_мк 
            WHERE naryad.Пномер in ({CSQ.prepare_list_to_tuple(set_nums)});''', rez_dict=True)

        self.naryads: list[Naryads] = [

            ]

        for _ in data:
            try:
                nar_o = Naryads(_, self.db_naryad, self._dict_dolgn_etap, self.db_users, self._dict_empl, self._dict_opers,
                    self._PREPARED_DICT_DATA_DOLGN_ETAP)
            except:
                print(f'Naryad_list error: init naryad {_["Пномер"]}')
                self.naryads = []
                self.error = True
                return

            self.naryads.append(nar_o)

        self.dict_naryads: dict[int, Naryads] = {_.Пномер: _ for _ in self.naryads}

class Naryad_param():
    def __init__(self, parent: Naryads | None,
                 ДСЕ: str | None = None,
                 ДСЕ_ID: int | None = None,
                 Операции_номер: str | None = None,
                 Операции_имя: str | None = None,
                 Опер_колво: int | None = None,
                 Опер_время: float | None = None,
                 Профессии: str | None = None,
                 Виды_работ: str | None = None,
                 ):
        self.parent: Naryads = parent
        Наименование, НН = ДСЕ.split("$")
        self.НН: str | None = НН
        self.Наименование: str | None = Наименование
        self.ДСЕ_ID: int | None = ДСЕ_ID
        self.Операции_номер: str | None = Операции_номер
        self.Операции_имя: str | None = Операции_имя
        self.Опер_колво: int | None = Опер_колво
        self.Опер_время: float | None = Опер_время
        self.Профессии: str | None = Профессии
        self.Виды_работ: str | None = Виды_работ
        self.Норма_времени_пооперационно: float | None = copy.copy(self.Опер_время)
        self.code_oper: str | None = None
        self.recalc_code_oper()

    @property
    def dse(self):
        return '$'.join([self.Наименование, self.НН])

    def recalc_code_oper(self):
        if self.parent:
            if not hasattr(self.parent, 'dict_opers'):
                return
            data = self.parent.dict_opers.get(self.Операции_имя, None)
            if data:
                self.code_oper = data['kod']

    def recalc_time_norma(self, koef: float = 1):
        self.Норма_времени_пооперационно = round(self.Опер_время * koef, 2)

    def to_dict(self):
        return {'ДСЕ': self.dse,
                'ДСЕ_ID': self.ДСЕ_ID,
                'Операции_номер': self.Операции_номер,
                'Операции_имя': self.Операции_имя,
                'Опер_колво': self.Опер_колво,
                'Опер_время': self.Опер_время,
                'Профессии': self.Профессии,
                'Виды_работ': self.Виды_работ,
                'Норма_времени_пооперационно': self.Норма_времени_пооперационно
                }

    def __repr__(self):
        return ';  '.join([f'{k}: "{v}"' for k, v in self.__dict__.items() if k not in ('parent')])

class StateOtk(_ImportDb):
    def __init__(self, row:dict):
        self.id:int = None
        self.name:str = None
        self.text:str = None
        self.emoj:str = None
        self.for_sender:int = None
        self.for_receiver:int = None

        self.parce_row_dict(row)


    def __str__(self):
        return f'{self.emoj} {self.text}'

class StatesOtk():

    class TypesUser(StrEnum):
        SENDER = 'Предъявитель'
        RECEIVER = 'Приемщик'

    empty: StateOtk = None
    presented: StateOtk = None
    accepted: StateOtk = None
    not_accepted: StateOtk = None

    def load(self):
        data = CSQ.custom_request_c(CFG_prj.db_naryad,f"""SELECT * FROM naryad_state_otk""",rez_dict=True)
        self._dict_states_id:dict[int,StateOtk] = dict()
        for it in data:
            state_o = StateOtk(it)
            self._dict_states_id[state_o.id] = state_o
            setattr(self,it['name'],state_o)

    def data_for_cmb(self,type_user:TypeUser|None)-> tuple[list[str],list[int],list[bool]]:
        list_states_o = F.get_all_class_attrs(self,attr_type=StateOtk).values()
        sorted_list = sorted(list_states_o,key=lambda x: x.id)
        lst_text = [str(st) for st in sorted_list ]
        lst_ids = [st.id for st in sorted_list ]
        if type_user is self.TypesUser.SENDER:
            lst_views = [True if not st.for_sender else False for st in sorted_list]
        elif type_user is self.TypesUser.RECEIVER:
            lst_views = [True if not st.for_receiver else False for st in sorted_list]
        else:
            lst_views = [False for st in sorted_list]
        return lst_text,lst_ids,lst_views

    def get(self,idx:int)->StateOtk|None:
        return self._dict_states_id.get(idx,None)



class Naryads(_Naryad_base):
    def __init__(self, p_nom_or_row, db_naryad=None, dict_dolgn_etap=None, db_users=None, dict_empl=None,
                 dict_opers=None,
                 DICT_DATA_DOLGN_ETAP: dict | None = None,calc_etap_by_fio:bool=True):
        #DICT_DATA_DOLGN_ETAP - prepare_dolg_etap_for_calc_pozition_fact_kpl()
        if db_naryad == None:
            db_naryad = CFG_prj.db_naryad
        if db_users == None:
            db_users = CFG_prj.db_users

        if DPACKS.DATA_NARYAD_PACK is not None:
            dict_dolgn_etap = DPACKS.DATA_NARYAD_PACK.DICT_DOLGN_ETAP
            dict_empl = DPACKS.DATA_NARYAD_PACK.DICT_EMPL
            dict_opers = DPACKS.DATA_NARYAD_PACK.DICT_OPERS
            DICT_DATA_DOLGN_ETAP = DPACKS.DATA_NARYAD_PACK.DICT_DATA_DOLGN_ETAP

        self._fl_save_after_fix = False

        self.params = []
        self.db = CFG_prj.db_naryad
        self.row = []
        self.Пномер:int = None
        self.Дата = None
        self.Автор = None
        self.Номер_мк = None
        self.Внеплан = None
        self.Задание = None
        self.Компл_ФИО = None
        self.Компл_Дата = None
        self.Компл_номер_тара = None
        self.Компл_адрес = None
        self.Распред_ФИО = None
        self.ФИО = None  # test
        self.Фвремя = None
        self.ФИО2 = None
        self.Фвремя2 = None
        self.Твремя = None
        self.ДСЕ = None
        self.ДСЕ_ID = None
        self.Операции = None
        self.Опер_время = None
        self.Опер_колво = None
        self.Примечание = None
        self.Коэфф_сложности = None
        self.Подтвержд_вып = None
        self.Категория_внепл = None
        self.Виды_работ = None
        self.Номер_замечания_журнал = None
        self.Подтвержд_вып_дата = None
        self.Подтвержд_вып_фио = None
        self.Профессии = None
        self.РЦ_наряд = None
        self.ФИО_для_ОТК = None
        self.Коэф_норм_созд = None
        self.Аутсорсинг = None
        self.Обособленная_расценка = None
        self.Заводской_комплект = None
        self.Норма_времени = None
        self.Этап_фио_1 = None
        self.Этап_фио_2 = None
        self.ФИО_для_ОТК_от_мастера = None
        self.Кол_повт_приемок:int|None = None
        self.Распред_дата = None
        self.month_closing_block = None
        self.ДатаМК = None
        self.АвтоПодтвержд: int | None = None
        self.state_otk: int | None = None
        if type(p_nom_or_row) == int:


            row = CSQ.custom_request_c(db_naryad, f'''SELECT naryad.*, mk.Дата as ДатаМК FROM naryad JOIN mk ON mk.Пномер = naryad.Номер_мк 
            WHERE naryad.Пномер == {p_nom_or_row};''', rez_dict=True)
            if row == None or row == False or row == []:
                return
            row = row[0]
        else:
            row = p_nom_or_row
        self.row = row
        for key in row.keys():
            exec(f'self.{str(key).replace(".", "_")} = row[key]')
        self.params_o: list[Naryad_param] = []
        self.params: list[dict] = []
        self._get_strukt_params()
        self._recalc_params()
        self.db_users = db_users


        if dict_dolgn_etap == None:
            dict_dolgn_etap = self.calc_dict_dolgn_etap(self.db)
        if dict_empl == None:
            dict_empl = self.calc_dict_empl(CFG_prj.db_users)
        if dict_opers == None:
            dict_opers = self.calc_dict_opers(self.db)

        self.dict_dolgn_etap: dict[dict] = dict_dolgn_etap
        self.dict_empl: dict[dict] = dict_empl
        self.dict_opers: dict[dict] = dict_opers

        if self.ДатаМК is None:  # 07.07.25
            print('[Cust_mes.Naryads.__init__] не задано поле ДатаМК')
            row = CSQ.custom_request_c(CFG_prj.db_naryad,
                                       f'''SELECT mk.Дата as ДатаМК FROM naryad JOIN mk ON mk.Пномер = naryad.Номер_мк 
                   WHERE mk.Пномер == {self.Номер_мк};''', rez_dict=True, one=True)
            self.__dict__.update(row)

        if calc_etap_by_fio:
            if DICT_DATA_DOLGN_ETAP == None:
                DICT_DATA_DOLGN_ETAP = prepare_dolg_etap_for_calc_pozition_fact_kpl()
            if self.ФИО != '':
                self.Этап_фио_1 = self.calc_etap_by_fio(DICT_DATA_DOLGN_ETAP, self.ФИО)
            if self.ФИО2 != '':
                self.Этап_фио_2 = self.calc_etap_by_fio(DICT_DATA_DOLGN_ETAP, self.ФИО2)  # 07.07.25

        if self._fl_save_after_fix:
            self.save()

    def __str__(self)->str:
        return f'''{self.Пномер} от {self.Дата}'''

    def __repr__(self):
        pref = ''
        num = f'№{self.Пномер}'
        if self.Пномер is None:
            pref = '*'
            num = ''
        return f'{pref}{num}, МК {self.Номер_мк}, {self.Норма_времени} мин.: {self.ФИО}-{self.Фвремя}|{self.ФИО2}-{self.Фвремя2}. Вып:{self.Подтвержд_вып_дата}'

    def is_nar_for_otk(self,DICT_OPER_NAME:dict|None = None)->bool:
        if DICT_OPER_NAME is None:
            DICT_OPER = CSQ.custom_request_c(self.db_naryd, f"""SELECT * FROM operacii WHERE poki = {self.place.poki}""",
                                             rez_dict=True)
            DICT_OPER_NAME = F.deploy_dict_c(DICT_OPER, 'name')
        for param in self.params_o:
            if param.Операции_имя in DICT_OPER_NAME and DICT_OPER_NAME[param.Операции_имя]['kontrol_opers']:
                return True
        return False


    def get_state_otk(self,states_otk_o:StatesOtk)->StateOtk:
        state_o = states_otk_o.get(self.state_otk)
        return state_o


    def set_state_otk(self,state_o:StateOtk)->bool:
        if state_o is None:
            return False
        self.state_otk = state_o.id
        rez = CSQ.custom_request_c(CFG_prj.db_naryad, f'''UPDATE naryad SET state_otk = {state_o.id} WHERE Пномер = {self.Пномер};''')
        if rez:
            return True
        return False

    def calc_etap_by_fio(self, DICT_DATA_DOLGN_ETAP: dict | None, ФИО: str) -> str | None:
        etap_for_fio = None
        if DICT_DATA_DOLGN_ETAP:
            etap_for_fio = self.calc_precalc_etaps(DICT_DATA_DOLGN_ETAP, ФИО)
        if etap_for_fio is None:
            etap_for_fio = etap_by_employee(date_str=self.ДатаМК, key_employee=ФИО)  # 07.07.25
        return etap_for_fio

    def calc_precalc_etaps(self, DICT_DATA_DOLGN_ETAP: dict | None, ФИО: str) -> str | None:
        if not DICT_DATA_DOLGN_ETAP:
            return None

        if ФИО not in DICT_DATA_DOLGN_ETAP:
            return None

        for diap, data_etap_precalc in DICT_DATA_DOLGN_ETAP[ФИО].items():

            start_d, end_d = diap

            start_ok = start_d is None or start_d == '9999-12-31' or self.ДатаМК >= start_d
            end_ok = end_d is None or end_d == '9999-12-31' or self.ДатаМК < end_d

            if start_ok and end_ok:
                return data_etap_precalc['этап']

        return None

    def refresh(self):
        dict_dolgn_etap, dict_empl, dict_opers = self.dict_dolgn_etap, self.dict_empl, self.dict_opers
        del self.dict_dolgn_etap, self.dict_empl, self.dict_opers
        self.__init__(
            self.Пномер,
            db_naryad=self.db,
            dict_dolgn_etap=dict_dolgn_etap,
            db_users=CFG.Config.project.db_users,
            dict_empl=dict_empl,
            dict_opers=dict_opers
        )
        return self

    def _recalc_params(self):
        self.params = [_.to_dict() for _ in self.params_o]

    def _update_attrs_params(self):
        self.ДСЕ = '|'.join([str(_.dse) for _ in self.params_o])
        self.ДСЕ_ID = '|'.join([str(_.ДСЕ_ID) for _ in self.params_o])
        self.Операции_номер = '|'.join([str(_.Операции_номер) for _ in self.params_o])
        self.Операции_имя = '|'.join([str(_.Операции_имя) for _ in self.params_o])
        self.Опер_колво = '|'.join([str(_.Опер_колво) for _ in self.params_o])
        self.Опер_время = '|'.join([str(_.Опер_время) for _ in self.params_o])
        self.Профессии = '|'.join([str(_.Профессии) for _ in self.params_o])
        self.Виды_работ = '|'.join([str(_.Виды_работ) for _ in self.params_o])
        self.Норма_времени_пооперационно = '|'.join([str(_.Норма_времени_пооперационно) for _ in self.params_o])

    def _recalc_time_norma(self: Naryads) -> float:
        if self.Профессии == '1' and self.ДСЕ_ID == '':
            return ""
        koef = 1
        try:
            summ_time_minutes = sum([_.Опер_время for _ in self.params_o])
            if summ_time_minutes:
                koef = self.Норма_времени / summ_time_minutes

        except:
            pass
        for param_o in self.params_o:
            param_o.recalc_time_norma(koef)

    def _get_strukt_params(self):

        def _check_count_elems(data, limit, name: str):
            if len(data) == limit:
                return data
            print(f'naryad {self.Пномер} err {name}')
            return ['' for _ in range(limit)]

        def _list_dse_name_nn(self):
            if self.ДСЕ == '':
                return []
            list_dse = self.ДСЕ.split('|')
            return list_dse

        def _list_dse_id(self, limit):
            if self.ДСЕ_ID == '':
                return []
            list_dse_id = self.ДСЕ_ID.split('|')
            rez = [int(_) for _ in list_dse_id]
            return _check_count_elems(rez, limit, '_list_dse_id')

        def _list_opers_nom_name(self, limit):
            if self.ДСЕ_ID == '$':
                return []
            list_opers = self.Операции.split('|')
            rez = [pnom_name.split('$') for pnom_name in list_opers]
            return _check_count_elems(rez, limit, '_list_opers_nom_name')

        def _list_kolvo(self, limit):
            if self.Опер_колво == '':
                return []
            list_kol = self.Опер_колво.split('|')
            rez = [int(_) for _ in list_kol]
            return _check_count_elems(rez, limit, '_list_kolvo')

        def _list_prof(self, limit):
            if self.Профессии == '':
                return []
            list_prof = self.Профессии.split('|')
            return _check_count_elems(list_prof, limit, '_list_prof')

        def _list_time(self, limit):
            if self.Профессии == '1' and self.ДСЕ_ID == '':
                return []
            list_time_minutes = self.Опер_время.split('|')
            rez = [F.valm(ch) for ch in list_time_minutes]
            return _check_count_elems(rez, limit, '_list_time')

        def _list_vid_r(self, limit):
            if self.Виды_работ == '':
                return []
            list_vid_r = self.Виды_работ.split('|')
            rez = [vid_r for vid_r in list_vid_r]
            return _check_count_elems(rez, limit, '_list_vid_r')

        list_dse = _list_dse_name_nn(self)
        list_opers = _list_opers_nom_name(self, len(list_dse))
        list_kol = _list_kolvo(self, len(list_dse))
        list_time_minutes = _list_time(self, len(list_dse))
        list_dse_id = _list_dse_id(self, len(list_dse))
        list_prof = _list_prof(self, len(list_dse))
        list_vid_r = _list_vid_r(self, len(list_dse))

        def load_vid_r(self)->dict[str,str]:
             return F.deploy_dict_c(CSQ.custom_request_c(CFG_prj.db_users,
              f"""SELECT код, вид_работ FROM professions""",rez_dict=True), 'код')
        res_o = None
        DICT_VID_R = None
        if not list_prof and list_dse_id:
            res_o = ResSpec(self.Номер_мк) if res_o is None else res_o
            DICT_VID_R = load_vid_r(self) if DICT_VID_R is None else DICT_VID_R
            for i, dse_id in enumerate(list_dse_id):
                dse_o = res_o.get_dse(dse_id)
                oper_o = dse_o.get_oper(list_opers[i][0])
                list_prof.append(oper_o.Опер_профессия_наименование)
                self._fl_save_after_fix = True
        if not list_vid_r and list_dse_id:
            res_o = ResSpec(self.Номер_мк) if res_o is None else res_o
            DICT_VID_R = load_vid_r(self) if DICT_VID_R is None else DICT_VID_R
            for i, dse_id in enumerate(list_dse_id):
                dse_o = res_o.get_dse(dse_id)
                oper_o = dse_o.get_oper(list_opers[i][0])
                list_vid_r.append(DICT_VID_R.get(oper_o.Опер_профессия_код, ''))
                self._fl_save_after_fix = True

        self.params_o = []
        for i in range(len(list_dse_id)):
            if len(list_opers[i]) == 2:
                num_oper = list_opers[i][0]
                name_oper = list_opers[i][1]
            else:
                raise IndexError(f'Наряд {self.Пномер}, ошибка в номере операци {list_opers[i]}')


            param_o = Naryad_param(self, list_dse[i], int(list_dse_id[i]),
                                   num_oper, name_oper,
                                   int(list_kol[i]), F.valm(list_time_minutes[i]),
                                   list_prof[i], list_vid_r[i]
                                   )
            self.params_o.append(param_o)
        self._recalc_time_norma()
        return

    @staticmethod
    def add_new_nar(
            db_naryd, db_users, nom_mk: int, fio, zadanie_fix, nar_norma: float, prim_fix, РЦ_наряд,  # код РЦ [:5]
            spis_dse: list = [],
            spis_id: list = [],
            spis_oper: list = [],
            spis_vr: list = [],
            spis_kolvo: list = [],
            spis_sort_crab: list = [],
            spis_prof: list = [],
            kompl_fio='',
            kompl_data=F.now(),
            kompl_tara='-',
            kompl_address='Авто',
            kat_vnepl: int = 0, autcourse: int = 0, auto_confirm: int = 1, nom_zam_zhurnal='', koef_norm: float = 1
    ) -> Naryads | None:
        if koef_norm > 1:
            CQT.msgbox(f"koef_norm не может быт больше 1")
            return
        Твремя = round(nar_norma * koef_norm, 2)
        Норма_времени = round(nar_norma, 2)

        str_dse = '|'.join(spis_dse)
        str_id = '|'.join(spis_id)
        str_oper = '|'.join(spis_oper)
        str_vr = '|'.join(spis_vr)
        str_kolvo = '|'.join(spis_kolvo)
        str_sort_crab = '|'.join(spis_sort_crab)
        str_prof = '|'.join(spis_prof)

        if not kompl_fio:
            kompl_fio = fio

        def calc_koef_slogn(db_naryd, nom_mk):
            text = f"""
                                    SELECT Тип, Тип_доработки, тип_доработок.Коэффициент_наряда FROM mk left join тип_доработок 
                                    on тип_доработок.Пномер = mk.Тип_доработки
                                                                              WHERE  mk.Пномер = {nom_mk}
                                    """
            query = CSQ.custom_request_c(db_naryd,
                                         text, one=True,
                                         rez_dict=True)
            if query == None or query == False:
                CQT.msgbox(f'ОШибка расчета коэффициента сложности тип')
                return False
            if query['Тип'] == 2:
                text = f"""
                                        SELECT  тип_дорезок.Коэффициент_наряда FROM дорезки_мк
                                         inner join тип_дорезок on тип_дорезок.Пномер = дорезки_мк.Причина
                                         WHERE Номер_мк = {nom_mk}
                                        """
                query_dorez = CSQ.custom_request_c(db_naryd,
                                                   text,
                                                   rez_dict=True)

                if query_dorez == None or query_dorez == False:
                    CQT.msgbox(f'ОШибка расчета коэффициента сложности дорезка')
                    return False
                return query_dorez[0]['Коэффициент_наряда']

            if query['Тип'] == 5:
                return query['Коэффициент_наряда']
            return 1

        koef_slogn = calc_koef_slogn(db_naryd, nom_mk)
        if koef_slogn == False:
            return

        date_nar = F.now()

        code = CFG.Config.place.КодыНарядов.Плановая  # 04.09.25
        if kat_vnepl:
            code = CFG.Config.place.КодыНарядов.НеподтвержденныйВнеплан

        dict_data = {
            'Пномер': None,
            'Дата': date_nar,
            'Автор': fio,
            'Номер_мк': nom_mk,
            'Внеплан': code,
            'Задание': zadanie_fix,
            'Компл_ФИО': kompl_fio,
            'Компл_Дата': kompl_data,
            'Компл_номер_тара': kompl_tara,
            'Компл_адрес': kompl_address,
            'Распред_ФИО': '',
            'ФИО': '',
            'Фвремя': '',
            'ФИО2': '',
            'Фвремя2': '',
            'Твремя': Твремя,
            'Норма_времени': Норма_времени,
            'ДСЕ': str_dse,
            'ДСЕ_ID': str_id,
            'Операции': str_oper,
            'Опер_время': str_vr,
            'Опер_колво': str_kolvo,
            'Примечание': prim_fix,
            'Коэфф_сложности': koef_slogn,
            'Подтвержд_вып': 0,
            'Категория_внепл': kat_vnepl,
            'Виды_работ': str_sort_crab,
            'Номер_замечания_журнал': nom_zam_zhurnal,
            'Подтвержд_вып_дата': '',
            'Подтвержд_вып_фио': '',
            'Профессии': str_prof,
            'РЦ_наряд': РЦ_наряд,
            'ФИО_для_ОТК': '',
            'ФИО_для_ОТК_от_мастера': '',
            'Коэф_норм_созд': koef_norm,
            'Аутсорсинг': autcourse,
            'Обособленная_расценка': 0,
            'Заводской_комплект': '',
            'Кол_повт_приемок': 0,
            'Распред_дата': '',
            'month_closing_block': '',
            'АвтоПодтвержд': auto_confirm,
            'state_otk':1
        }
        new_nar = Naryads(dict_data, db_naryd, db_users=db_users)
        new_nar._recalc_time_norma()
        new_nar._isert_into_db()
        return new_nar

    def _isert_into_db(self):
        ins_data = [self.Дата,
                    self.Автор,
                    self.Номер_мк,
                    self.Внеплан,
                    self.Задание,
                    self.Компл_ФИО,
                    self.Компл_Дата,
                    self.Компл_номер_тара,
                    self.Компл_адрес,
                    self.ФИО,
                    self.Фвремя,
                    self.ФИО2,
                    self.Фвремя2,
                    self.Твремя,
                    self.ДСЕ,
                    self.ДСЕ_ID,
                    self.Операции,
                    self.Опер_время,
                    self.Опер_колво,
                    self.Примечание,
                    self.Коэфф_сложности,
                    self.Подтвержд_вып,
                    self.Категория_внепл,
                    self.Виды_работ,
                    self.Номер_замечания_журнал,
                    self.Подтвержд_вып_дата,
                    self.Подтвержд_вып_фио,
                    self.Профессии,
                    self.РЦ_наряд,
                    self.Коэф_норм_созд,
                    self.Аутсорсинг,
                    self.Норма_времени,
                    self.АвтоПодтвержд]

        text = f'''INSERT INTO naryad (Дата,Автор,Номер_мк,Внеплан,Задание,Компл_ФИО,Компл_Дата,
                                            Компл_номер_тара,
                                            Компл_адрес,ФИО,Фвремя,ФИО2,Фвремя2,Твремя,ДСЕ,ДСЕ_ID,Операции,Опер_время,Опер_колво,Примечание,
                                            Коэфф_сложности,
                                            Подтвержд_вып,Категория_внепл,Виды_работ,Номер_замечания_журнал,Подтвержд_вып_дата,
                                            Подтвержд_вып_фио,Профессии,
                                            РЦ_наряд,Коэф_норм_созд,Аутсорсинг,Норма_времени,АвтоПодтвержд) VALUES 
                                            ({", ".join(("?" * len(ins_data)))}) RETURNING Пномер;'''
        inf_nar = CSQ.custom_request_c(self.db, text, list_of_lists_c=ins_data, rez_dict=True, one=True)
        self.Пномер = inf_nar['Пномер']
        return

    def add_param(self, param_o: Naryad_param):
        param_o.parent = self
        self.params_o.append(param_o)
        param_o.recalc_code_oper()
        self._recalc_time_norma()
        self._recalc_params()
        self._update_attrs_params()

    def etap_by_fio(self, fio: str):  # 17.07.25
        match str(fio):
            case self.ФИО:
                return self.Этап_фио_1
            case self.ФИО2:
                return self.Этап_фио_2
            case _:
                return ''

    def recalc_jur_n_time(self, fio):
        jur = Jurnal_nar(self.db, self.Пномер, fio)
        if jur.selected_fragment_end_date == None:
            return
        jur.calc_and_set_poditog(jur.selected_fragment_end_state, jur.selected_fragment_end_date)
        if jur.selected_fragment_end_state == 'Завершен':
            if self.Фвремя in (0, '') or self.Фвремя2 in (0, ''):
                jur.calc_and_fill_nar_by_zaversh(self.dict_empl, jur.user)
        while jur.next_fragment():
            if jur.selected_fragment_end_date == None:
                break
            jur.calc_and_set_poditog(jur.selected_fragment_end_state, jur.selected_fragment_end_date)
            if jur.selected_fragment_end_state == 'Завершен':
                if self.Фвремя in (0, '') or self.Фвремя2 in (0, ''):
                    jur.calc_and_fill_nar_by_zaversh(self.dict_empl, jur.user)

    def get_list_from_jurnal(self, blob_pass=False, data_jur: list[dict] | None = None):
        jur = Jurnal_nar(self.db, self.Пномер, blob_pass=blob_pass, list_dicts_jur=data_jur)
        return jur

    def delete(self) -> bool:
        if self.get_list_from_jurnal().rows:
            print('Naryads.delete Наряд взят в работу - удаление невозможно')
            return False
        custom_request_c = f'''DELETE FROM naryad WHERE Пномер == {self.Пномер}'''
        if CSQ.custom_request_c(self.db, custom_request_c):
            return True
        else:
            print('Ошибка удаления')
            return False

    def recalc_fact(self, data_jur: list[dict] | None = None):
        jur = self.get_list_from_jurnal(data_jur=data_jur)
        summ1 = 0
        summ2 = 0
        fl_zav1 = False
        fl_zav2 = False
        for item in jur.rows:
            if self.ФИО != '' and item['ФИО'] == self.ФИО:
                summ1 += item['Подытог']
                if item['Статус'] == 'Завершен':
                    fl_zav1 = True
            if self.ФИО2 != '' and item['ФИО'] == self.ФИО2:
                summ2 += item['Подытог']
                if item['Статус'] == 'Завершен':
                    fl_zav2 = True
        if summ1 == 0:
            summ1 = ''
        if summ2 == 0:
            summ2 = ''
        if self.ФИО != '' and fl_zav1:
            self.Фвремя = summ1
        if self.ФИО2 != '' and fl_zav2:
            self.Фвремя2 = summ2
        if fl_zav1 or fl_zav2:
            self._save_nar()
        else:
            print(f'recalc_fact Наряд {self.Пномер} не выполнен нет завершения в журнале')

    def load_mats(self, DICT_PROFESSIONS, db_xml=None):
        if 'mk' not in self.__dict__:
            if db_xml == None:
                raise Exception('не указан db_xml для загрузки МК')
            self.get_mk(db_xml=db_xml, load_resource=True)
        if self.mk.res == None:
            print(f'МК № {self.mk.Пномер} не имеет ресурсной')
        fl_fix_mk = False
        for i in range(len(self.params)):
            id = self.params[i]['ДСЕ_ID']
            oper_nom = self.params[i]['Операции_номер']
            self.params[i]['Материалы'] = []
            self.params[i]['Этап_материала'] = ''
            if self.mk.res == None:
                continue
            for dse in self.mk.res:
                if dse['Номерпп'] == id:
                    for oper in dse['Операции']:
                        if oper['Опер_номер'] == oper_nom:
                            self.params[i]['Материалы'] = copy.deepcopy(oper['Материалы'])
                            self.params[i]['Этап_материала'] = oper['Этап']  # 26.06.25
                            break
                    break
        if fl_fix_mk:
            self.mk.save_res(db_xml)

    def is_closed(self):
        if self.ФИО != "" and self.Фвремя == '':
            return False
        if self.ФИО2 != "" and self.Фвремя2 == '':
            return False
        return True

    def set_koef_nar(self, val: float):
        self.Коэфф_сложности = val
        self._save_nar()

    def count_users(self):
        count = 0
        if self.ФИО != '':
            count += 1
        if self.ФИО2 != '':
            count += 1
        return count

    def is_confirmed(self):
        if self.Подтвержд_вып == '':
            return False
        return True

    def get_mk(self, db_xml='', load_resource=False):
        if db_xml == '':
            db_xml = CFG.Config.project.db_resxml
        self.mk = Marshrut_cards(self.Номер_мк, self.db, db_xml, load_resource)

    def recalc_by_mk(self, DICT_OPERS, DICT_PROFESSIONS):
        summ_time = 0
        zadanie = ''
        for i, item_nar in enumerate(self.params):
            naim, nn = item_nar['ДСЕ'].split('$')
            id = item_nar['ДСЕ_ID']
            nom_oper = item_nar['Операции_номер']
            count_nar = item_nar['Опер_колво']
            for dse_mk in self.mk.res:
                if dse_mk['Номерпп'] == id:
                    new_dse = '$'.join([dse_mk['Наименование'], dse_mk['Номенклатурный_номер']])
                    new_dse_z = ' '.join([dse_mk['Наименование'], dse_mk['Номенклатурный_номер']])
                    for oper_mk in dse_mk['Операции']:
                        if oper_mk['Опер_номер'] == nom_oper:
                            self.params[i]['ДСЕ'] = new_dse
                            self.params[i]['Опер_время'] = round(
                                oper_mk['Опер_Тпз'] + oper_mk['Опер_Тшт_ед'] * item_nar['Опер_колво'], 2)
                            docs = "; ".join(oper_mk['Опер_документы'])
                            perehod = "; ".join(oper_mk['Переходы'])
                            head = f'{new_dse_z} ' \
                                   f'({count_nar} шт.) - {self.params[i]["Опер_время"]} мин.'
                            body = f' {docs} ' + '\n' + \
                                   f'    {self.params[i]["Операции_имя"]} {self.params[i]["Операции_номер"]}' + '\n' + \
                                   f'   {perehod}'
                            zadanie += head + body + '\n' + '\n'
                            break
                    break
            summ_time += self.params[i]['Опер_время']
        self.Задание = zadanie
        if self.count_users() > 0:
            summ_time = summ_time / self.count_users()
        summ_time = round(summ_time, 2)

        self.Твремя = summ_time
        for key in self.params[0].keys():
            elem = '|'.join([str(_[key]) for _ in self.params])
            exec(f'self.{key} = "{elem}"')
        self._build_oper_attr_from_params()
        self.recalc_astronom_time(DICT_OPERS)
        self._save_nar()

    def _build_oper_attr_from_params(self):
        elem = '|'.join(['$'.join([str(_['Операции_номер']), _['Операции_имя']]) for _ in self.params])
        self.row['Операции'] = elem
        self.Операции = elem

    def _recalc_selfrow(self):
        for key in self.row.keys():
            if key in self.__dict__:
                exec(f'self.row["{key}"] = self.{key}')
        if not self.params:  # 10.11.25
            return
        for key in self.params[0].keys():
            if key in self.__dict__:
                elem = '|'.join([str(_[key]) for _ in self.params])
                self.row[key] = elem
                exec(f'self.{key} = "{elem}"')
        self._build_oper_attr_from_params()

    def save(self):
        self._save_nar()

    def _save_nar(self):
        self._recalc_selfrow()
        if self.Пномер is None:  # create
            return

        row_db = CSQ.custom_request_c(self.db, f"""SELECT * FROM naryad WHERE Пномер = {self.Пномер};""", rez_dict=True)
        if row_db == None or row_db == False:
            print(f'ОШибка загрузки наряда CMS.Naryads._save_nar')
            return
        row_db = row_db[0]
        for key in row_db:
            if key not in self.row:
                CQT.msgbox(f'_save_nar Ошибка синхронизации по полю "{key}"')
                continue
            self.fix_error_zero_f_time()
            if row_db[key] != self.row[key]:
                if type(self.row[key]) == int:
                    CSQ.custom_request_c(self.db,
                                         f"""UPDATE naryad SET {key} = {self.row[key]} WHERE Пномер = {self.Пномер};""")
                else:
                    CSQ.custom_request_c(self.db,
                                         f"""UPDATE naryad SET {key} = "{self.row[key]}" WHERE Пномер = {self.Пномер};""")

    def fix_error_zero_f_time(self):
        for key, val in self.row.items():
            if key == 'ФИО' and val == '':
                self.row['Фвремя'] = ''

            if key == 'ФИО2' and val == '':
                self.row['Фвремя2'] = ''

    def get_n_time(self):
        if self.count_users() == 2:
            return round(self.Норма_времени / 2, 2)
        else:
            return self.Норма_времени

    def get_summ_teor_time_by_empl(self):
        if self.count_users() == 2:
            return round(self.Твремя * 2, 2)
        else:
            return self.Твремя

    def recalc_tvrem(self,add_msg:str|None = None)->float|None:
        summ = 0
        old_time = self.Твремя
        for item in self.params:
            summ += item['Опер_время']
        if self.count_users() == 2:
            summ = round(summ / 2, 2)
        new_time = round(summ, 2)
        if round(old_time, 1) == round(new_time,1):
            return None
        self.Твремя = new_time
        if add_msg:
            self.Примечание = f'{add_msg} {self.Примечание}'
        self._save_nar()
        return new_time

    def recalc_astronom_time(self, DICT_OPER_NAME):
        summ = 0
        if self.count_users() == 2:
            for item in self.params:
                time = item['Опер_время']
                if item['Операции_имя'] in DICT_OPER_NAME:
                    if DICT_OPER_NAME[item['Операции_имя']]['kr_default'] == 2:
                        time = item['Опер_время'] / 0.7
                summ += time
        else:
            for item in self.params:
                summ += item['Опер_время']

        if summ >= 11:
            summ += F.round_up(summ / 480) * 5
            summ += 5

        self.Норма_времени = round(summ, 2)
        if self.Твремя > 0:
            if self.count_users() == 2:
                change = round(self.Норма_времени / self.Твремя / 2, 2)
            else:
                change = round(self.Норма_времени / self.Твремя, 2)
        self._save_nar()
        return change

    def is_month_closing_block(self):
        if not CFG.Config.place.use_month_closing_block_for_naryads:
            return False
        if self.month_closing_block == '':
            return False
        now = F.now('')
        curr_month = F.datetostr(now, "%Y-%m")
        if curr_month == self.month_closing_block:
            if now < F.add_days(F.start_end_dates_c(vid='m', format_out='')[0], timedelta(days=3)):
                return False
        return True

    @staticmethod
    def check_month_block(db_nar, org_key, DICT_EMPLOEE_FULL_WITH_DEL_ref):
        previos_month = F.start_end_dates_c(F.add_months(F.now(""), -1), format_in='', vid='m', format_out="")[0]
        previos_month_int = previos_month.month
        previos_year_int = previos_month.year
        m = ODAT.OrdersComposit()
        data = m.get_response('Document_ДанныеДляРасчетаЗарплаты',
                              f"""?$filter=DeletionMark eq false and Организация_Key eq guid'{org_key}' 
        and year(Период) eq {previos_year_int} and month(Период) eq {previos_month_int}&$top=1000&$select=Number, 
         Posted, Период, Подразделение_Key, ИспользоватьПриРасчетеПервойПоловиныМесяца, ФизическиеЛица""")
        dict_users_block = dict()
        dict_users_unblock = dict()
        for doc in data:
            name_doc = f"Данные для расчета ЗП {doc['Number']}"
            if doc['Подразделение_Key'] == '00000000-0000-0000-0000-000000000000':
                continue
            for user in doc['ФизическиеЛица']:
                if user['ФизическоеЛицо_Key'] in DICT_EMPLOEE_FULL_WITH_DEL_ref:
                    if doc['Posted']:
                        dict_users_block[DICT_EMPLOEE_FULL_WITH_DEL_ref[user['ФизическоеЛицо_Key']]['ФИО']] = name_doc
                    else:
                        dict_users_unblock[DICT_EMPLOEE_FULL_WITH_DEL_ref[user['ФизическоеЛицо_Key']]['ФИО']] = name_doc

        nach, konec = F.start_end_dates_c(F.add_months(F.now(""), -1), format_in='', vid='m',
                                          format_out="%Y-%m-%d %H:%M:00")
        custom_request_c = f'''SELECT jurnal.Номер_наряда, jurnal.ФИО, naryad.month_closing_block FROM jurnal 
        INNER JOIN naryad ON naryad.Пномер = jurnal.Номер_наряда 
        INNER JOIN mk ON mk.Пномер = naryad.Номер_мк 
        INNER JOIN plan ON plan.Пномер = mk.НомКплан   
        WHERE plan.poki = {CFG.Config.place.poki} AND jurnal.Статус == "Завершен" AND jurnal.Дата <= strftime("%Y-%m-%d %H:%M:00", datetime("{konec}")) AND 
        jurnal.Дата >= strftime("%Y-%m-%d %H:%M:00", datetime("{nach}")) AND naryad.Внеплан != 1 AND naryad.Подтвержд_вып = 1'''
        list_per_month_c = CSQ.custom_request_c(db_nar, custom_request_c, rez_dict=True,
                                                attach_dbs=(CFG.Config.project.db_kplan))

        nar_to_block = set()
        nar_to_unblock = set()
        for item in list_per_month_c:
            if item['month_closing_block'] == "" and item['ФИО'] in dict_users_block:
                nar_to_block.add(item['Номер_наряда'])
            if item['month_closing_block'] != "" and item['ФИО'] in dict_users_unblock:
                nar_to_unblock.add(item['Номер_наряда'])
        nar_to_unblock = {_ for _ in nar_to_unblock if _ not in nar_to_block}

        now = F.now('')
        # now =F.strtodate(F.datetostr(F.add_months(F.strtodate(data_kon), 1),"%Y-%m-02 15:48:38"))
        previos_month_str = F.datetostr(F.add_months(now, -1), "%Y-%m")
        if nar_to_unblock:
            CSQ.custom_request_c(db_nar, f"""UPDATE naryad SET month_closing_block =
         "" WHERE Пномер in ({CSQ.prepare_list_to_tuple(list(nar_to_unblock))})""")
        if nar_to_block:
            CSQ.custom_request_c(db_nar, f"""UPDATE naryad SET month_closing_block = 
                     "{previos_month_str}" WHERE Пномер in ({CSQ.prepare_list_to_tuple(list(nar_to_block))})""")


class Group_nar(_ImportDb):
    ALIASES = {'id': 'N', 'name': 'Название', 'date': 'Дата', 'summ': 'Сумма мин.'}

    def __init__(self, item: dict):
        self.parent: Groups_nar | None = None
        self.id: int | None = None
        self.name: str | None = None
        self.date: str | None = None
        self.summ: float | None = None
        self.user_ref: str | None = None
        self.parce_row_dict(item)

    @staticmethod
    def abstract_assignment(nar, user: str, employees: dict) -> tuple[str, str] | None:
        employee = employees.get(user)
        if not employee or employee['Режим'] == 'Абстракт':
            raise ValueError(f'Наряд №{nar.Пномер}: не определён реальный исполнитель')
        if user in (nar.ФИО, nar.ФИО2):
            return None

        department = (employee['Подразделение'] or '').strip()
        matches = []
        for field in ('ФИО', 'ФИО2'):
            assigned = getattr(nar, field)
            profile = employees.get(assigned)
            if (department and profile and profile['Режим'] == 'Абстракт'
                    and (profile['Подразделение'] or '').strip() == department):
                matches.append((field, assigned))
        if len(matches) == 1:
            field, assigned = matches[0]
            if getattr(nar, 'Фвремя' if field == 'ФИО' else 'Фвремя2') in (None, ''):
                return field, assigned
        raise ValueError(f'Наряд №{nar.Пномер}: не найдено однозначное свободное назначение для {user}')

    @staticmethod
    def split_by_group(set_nars_num: set[int], name: str, msg_jur: str, fragment: Fragment_jur) -> bool:  # 27.04.2026
        from collections import namedtuple
        _dict_emploee_full = dict_emploee_full(CFG.Config.project.db_users)
        if not _dict_emploee_full:
            CQT.msgbox('Не удалось загрузить список исполнителей')
            return False
        TimeState = namedtuple('TimeState', 'date,remain')
        worker_breaks_by_period = get_dict_worker_breaks(CFG.Config.user_config.User.ID_ФизЛица)
        end_status = fragment.end_state

        def proportional_fragment(norm_dict: dict, total_seconds: int) -> dict:
            """
            norm_dict = {id: norm_time_seconds}
            return = {id: new_fragment_seconds}
            """
            if not norm_dict or total_seconds <= 0:
                return {}

            ids = list(norm_dict.keys())
            norms = [norm_dict[i] for i in ids]

            S = sum(norms)
            n = len(norms)

            if S == 0:
                return {i: 0 for i in ids}
            # учитываем секунды разрыва между нарядами
            work_seconds = total_seconds - (n - 1)

            if work_seconds < n:
                raise ValueError("слишком маленький интервал для количества нарядов")

            # идеальное распределение
            raw = [x * work_seconds / S for x in norms]

            # базовое округление вниз
            base = [int(F.round_down(x)) for x in raw]
            base = [1 if x < 1 else x for x in base]
            # дробные хвосты
            frac = [r - b for r, b in zip(raw, base)]

            current_sum = sum(base)
            remainder = work_seconds - current_sum

            # индексы по убыванию дробной части
            idx_sorted = sorted(range(n), key=lambda i: frac[i], reverse=True)

            # распределяем остаток
            for k in range(max(0, F.round_up(remainder))):
                base[idx_sorted[k]] += 1

            return {ids[i]: base[i] for i in range(n)}

        def calc_new_time(new_time: str, is_start: bool) -> TimeState:  # 27.04.2026
            nar_time_instance = F.strtodate(new_time)
            new_time_date = nar_time_instance.strftime('%Y-%m-%d')
            for _break in worker_breaks_by_period:
                start, stop = (_break['schedule'] or ' - ').split('-')
                start_time_str = f'{new_time_date} {start}:00'
                start_time_instance = F.strtodate(start_time_str)

                stop_time_str = f'{new_time_date} {stop}:00'  # 27.04.2026
                stop_time_instance = F.strtodate(stop_time_str)
                if start_time_instance < nar_time_instance < stop_time_instance:
                    if is_start:
                        return TimeState(date=stop_time_str, remain=0)
                    remain = (nar_time_instance - start_time_instance).total_seconds()
                    return TimeState(date=start_time_str, remain=remain)
            return TimeState(date=new_time, remain=0)

        def get_schedule_seconds(start: str, stop: str):  # 30.04.2026
            start_instance = F.strtodate(start)
            stop_instance = F.strtodate(stop)
            start_date_str = start_instance.strftime('%Y-%m-%d')

            remain = 0
            for break_ in worker_breaks_by_period:
                schedule = break_['schedule'] or ' - '
                start_schedule_time_str, stop_schedule_time_str = schedule.split('-')

                schedule_datetime_start_str = f'{start_date_str} {start_schedule_time_str}:00'
                schedule_datetime_stop_str = f'{start_date_str} {stop_schedule_time_str}:00'
                schedule_datetime_start_instance = F.strtodate(schedule_datetime_start_str)
                schedule_datetime_stop_instance = F.strtodate(schedule_datetime_stop_str)

                if start_instance < schedule_datetime_start_instance and stop_instance > schedule_datetime_stop_instance:  # В отрезке присутствует перерыв
                    remain += (schedule_datetime_stop_instance - schedule_datetime_start_instance).total_seconds()
                    continue
                if schedule_datetime_start_instance < start_instance < schedule_datetime_stop_instance:  # старт частично входит в отрезок перерыва
                    remain += (schedule_datetime_stop_instance - start_instance).total_seconds()
                    continue
                if schedule_datetime_start_instance < stop_instance < schedule_datetime_stop_instance:  # стоп частично входит в отрезок перерыва
                    remain += (stop_instance - schedule_datetime_start_instance).total_seconds()
                    continue
            return remain

        if fragment.parent.nom_nar not in set_nars_num:
            CQT.msgbox(f'Группа "{name}" не содержит наряд №{fragment.parent.nom_nar}')
            return False
        needed_seconds = 2 * len(set_nars_num)
        # schedule_seconds = get_schedule_seconds(fragment.start_date, fragment.end_date) # 30.04.2026
        # print(f'SCHEDULE_SECONDS: {schedule_seconds}')
        fragment_count_seconds = fragment.count_seconds  # - schedule_seconds
        if fragment_count_seconds < needed_seconds:
            CQT.msgbox(
                f'Группа "{name}" трeбует бОльшую длительность наряда ({needed_seconds} < {fragment_count_seconds})')
            return False

        dict_new_seconds = dict()
        nars_obj = Naryad_list(set_nars_num)
        abstract_assignments = {}
        for nar in nars_obj.naryads:
            if nar.Пномер != fragment.parent.nom_nar and nar.is_closed():
                continue
            if end_status == 'Завершен':
                try:
                    assignment = Group_nar.abstract_assignment(nar, fragment.user, _dict_emploee_full)
                    if assignment is not None:
                        jur = Jurnal_nar(CFG.Config.project.db_naryad, nar.Пномер, fragment.user,
                                         list_dicts_jur=[])
                        jur.abstract_history(assignment[1], fragment.start_date)
                        abstract_assignments[nar.Пномер] = assignment
                except ValueError as err:
                    CQT.msgbox(str(err))
                    return False
            dict_new_seconds[nar.Пномер] = nar.Норма_времени
        if fragment.parent.nom_nar not in dict_new_seconds:
            CQT.msgbox(f'Не удалось загрузить основной наряд №{fragment.parent.nom_nar}')
            return False

        dict_new_seconds = proportional_fragment(dict_new_seconds, fragment_count_seconds)
        print(f'old_time: {fragment.start_date} - {fragment.end_date}')
        fragment.calc_new_end(dict_new_seconds[fragment.parent.nom_nar])
        # 27.04.2026
        main_nar = next(nar for nar in nars_obj.naryads if nar.Пномер == fragment.parent.nom_nar)  # 26.04.2026
        main_nar_is_idle = main_nar.Задание == 'ПРОСТОЙ'
        jur_obj = Jurnal_nar(CFG.Config.project.db_naryad, user=fragment.user, nom_nar=fragment.parent.nom_nar)
        jur_obj.set_selected_fragment(fragment.start_s_num)
        if not jur_obj.update_row(_dict_emploee_full, date_time=fragment.end_date,
                                  state=end_status, journal_id=fragment.end_s_num,
                                  lbl_abstract_text=fragment.user, is_idle=main_nar_is_idle,
                                  abstract_assignment=abstract_assignments.get(main_nar.Пномер)):
            return False

        # fragment.save_new_dates()
        print(f'new_time: {fragment.start_date} - {fragment.end_date}')
        start_time_state = calc_new_time(fragment.end_date, is_start=True)
        new_start = F.date_add_seconds(start_time_state.date, 1)  # 27.04.2026

        DICT_OPER_NAME = None

        previous_start = fragment.start_date
        previous_end = fragment.end_date
        delta = 0

        for nar_obj in nars_obj.naryads:
            if nar_obj.Пномер not in dict_new_seconds:
                continue
            if nar_obj.Пномер == fragment.parent.nom_nar:
                continue
            new_seconds = dict_new_seconds[nar_obj.Пномер]
            new_end = F.date_add_seconds(new_start, new_seconds)
            new_end_state = calc_new_time(new_end, is_start=False)  # 27.04.2026
            new_end = new_end_state.date

            jur_obj = Jurnal_nar(CFG.Config.project.db_naryad, user=fragment.user, nom_nar=nar_obj.Пномер)
            if new_start == previous_start:
                delta += 1
                new_start = F.date_add_seconds(new_start, delta)
                new_end = F.date_add_seconds(new_end, delta + 1)
            if F.strtodate(new_start) >= F.strtodate(new_end):
                delta += 1
                new_end = F.date_add_seconds(new_start, delta)
            start_row_num = jur_obj.add_new_row(
                DICT_EMPL_FULL=_dict_emploee_full,
                lbl_abstract_text='',
                date_time=new_start,
                primech=msg_jur
            )
            if not start_row_num:
                return False
            jur_obj.refresh()
            jur_obj.set_selected_fragment(start_row_num)
            is_idle = nar_obj.Задание == 'ПРОСТОЙ'
            jurnal_id = jur_obj.add_new_row(_dict_emploee_full, fragment.user, new_end, end_status,  # 27.04.2026
                                       msg_jur,
                                       is_idle, abstract_assignment=abstract_assignments.get(nar_obj.Пномер))
            if not jurnal_id:
                return False
            previous_start = new_start
            previous_end = new_end
            # if new_end_state.remain:
            #     new_end = add_journals_for_remain_seconds(new_end, new_end_state, nar_obj.Пномер) # 27.04.2026

            print(f'nar {nar_obj.Пномер} new_time: {jur_obj.fragment.start_date} - {new_end}')
            new_start = F.date_add_seconds(new_end, 1)

            if fragment.end_state == 'Завершен':
                if DICT_OPER_NAME is None:
                    DICT_OPER_NAME = F.deploy_dict_c(CSQ.custom_request_c(CFG.Config.project.db_naryad,
                                                                          f"""SELECT * FROM operacii""", rez_dict=True),
                                                     'name')
                glob_otk_kontrol = is_otk_nar(nar_obj.Операции, DICT_OPER_NAME)

                ending_oform_zav_nar(nar_obj, glob_otk_kontrol, fragment.user,jurnal_id)
        return True

    def remove_nar(self, list_s_num_nar: list):
        self.parent._dele_nar_gr(list_s_num_nar)

    def gen_template(self) -> dict:
        return {'id': self.id, 'date': self.date, 'summ': self.summ, 'name': self.name}

    def _update_date(self):
        CSQ.custom_request_c(self.parent.db, f"""UPDATE groups SET date = ? WHERE id = {self.id}""",
                             list_of_lists_c=[F.now()])

    def _update_sum_time(self):
        summ = self.calc_summ_time()
        if summ is None:
            return
        CSQ.custom_request_c(self.parent.db, f"""UPDATE groups SET summ = ? WHERE id = {self.id}""",
                             list_of_lists_c=[summ])
        print(f'_update_sum_time gr:{self.name} - {summ}')
        self.summ = summ

    def add_nars(self, list_nars: list) -> bool:
        if not self.parent._dele_nar_gr(list_nars):
            return False
        res = CSQ.custom_request_c(self.parent.db, f"""INSERT INTO naryad_groups (id_nar,fio,id_group)
                VALUES (?,?,?)""", list_of_lists_c=[[_, self.parent.user_fio, self.id] for _ in list_nars])

        if not res:
            CQT.msgbox(f'Ошибка заполнения', app_self=self.app_self)
            return False
        self._update_sum_time()
        self._update_date()
        return True

    def calc_summ_time(self) -> float | None:
        res = CSQ.custom_request_c(self.parent.db, f"""SELECT 
                     sum(naryad.Норма_времени) as summ 
                    FROM naryad_groups
                    INNER JOIN naryad ON naryad.Пномер = naryad_groups.id_nar 
                 WHERE id_group = {self.id};""", rez_dict=True, one=True)
        if res['summ'] is None:
            return None
        return round(res['summ'], 2)

    def load_s_nums_nar(self) -> set:
        res = CSQ.custom_request_c(self.parent.db, f"""SELECT 
                      id_nar  
                    FROM naryad_groups
                 WHERE id_group = {self.id};""", rez_dict=True)
        return set([_['id_nar'] for _ in res if not self.check_zav_nar(_['id_nar'])])

    def check_zav_nar(self, nom_nar) -> bool:
        query = f'''SELECT Дата FROM jurnal WHERE Номер_наряда = {nom_nar} and Статус = "Завершен" 
         and ФИО = "{self.parent.user_fio}"'''
        rez = CSQ.custom_request_c(self.parent.db, query, one=True)
        if len(rez) == 1 or query == False:
            return False
        return True

    def load_nars(self) -> list[dict]:
        res = CSQ.custom_request_c(self.parent.db, f"""SELECT 
                naryad.Пномер, 
                naryad.Дата, 
                naryad.Номер_мк, 
                CASE 
                    WHEN знпр."№ERP" IS NOT NULL 
                    THEN знпр."№ERP" 
                    ELSE пл_оуп."№ERP"  
                END AS "Номер_заказа", 
                CASE WHEN знпр."№проекта" IS NOT NULL 
                   THEN знпр."№проекта" 
                   ELSE пл_оуп."№проекта" 
                END AS Номер_проекта,
                naryad.ФИО, 
                naryad.ФИО2, 
                naryad.Норма_времени AS "Норматив время", 
                naryad.Примечание, 
                naryad.Внеплан,
                mk.Приоритет, 
                naryad.Распред_ФИО, 
                plan.Позиция as "Позиция",
                пл_оуп.Номенклатура_ЕРП as "Номенклатура_ЕРП"
            FROM naryad_groups 
            INNER JOIN naryad ON naryad.Пномер = naryad_groups.id_nar 
            INNER JOIN mk ON mk.Пномер = naryad.Номер_мк 
            LEFT JOIN plan ON mk.НомКплан = plan.Пномер
            LEFT JOIN пл_оуп ON mk.НомКплан = пл_оуп.НомПл
            LEFT JOIN знпр ON знпр.s_num = пл_оуп.Пномер_ЗП

         WHERE id_group = {self.id};""", rez_dict=True, attach_dbs=CFG.Config.project.db_kplan)
        return res


class Groups_nar():

    def __init__(self, db: str, app_self, user: Emploee_usr):
        self.db: str = db
        self.app_self: str = app_self
        self.user_fio: str = user.ФИО
        self.user_ref: str = user.ID_ФизЛица
        self.list_gruops: list[Group_nar] = []
        self._load_groups()

    def _load_groups(self):
        res = CSQ.custom_request_c(self.db,
                                   f"""SELECT * FROM groups WHERE user_ref = "{self.user_ref}";""", rez_dict=True)
        self.list_gruops = []
        for item in res:
            item['parent'] = self
            self.list_gruops.append(Group_nar(item))

    def _check_new_name(self, name) -> bool:
        if name in [_.name for _ in self.list_gruops]:
            return False
        return True

    def gen_template(self):
        return [_.gen_template() for _ in self.list_gruops]

    def create_new_gr(self, name) -> Group_nar | None:
        if not self._check_new_name(name):
            CQT.msgbox(f'Группа с таким именем уже существует', app_self=self.app_self)
            return
        res = CSQ.custom_request_c(self.db, f"""INSERT INTO groups (name,user_ref)
              VALUES (?,?) RETURNING id """, list_of_lists_c=[name, self.user_ref], rez_dict=True,
                                   one=True)
        new_id = res['id']
        self._load_groups()
        return self.find_gr(new_id)

    def find_gr(self, id: int) -> Group_nar | None:
        for gr in self.list_gruops:
            if gr.id == id:
                return gr

    def _delete_gr_with_one_nar(self):
        list_nars_for_del = []
        list_gr_for_del = []
        res = CSQ.custom_request_c(self.db,
                                   f"""
                                   SELECT * FROM (SELECT count(naryad_groups.id_nar) as count_g, groups.name, groups.id as gid
              FROM naryad_groups 
                   inner join groups on groups.id = naryad_groups.id_group 
              where groups.user_ref = "{self.user_ref}"
              group by groups.id) INNER JOIN naryad_groups on naryad_groups.id_group = gid  WHERE count_g = 1;
                                              """, rez_dict=True)
        for item in res:
            gr_id = item['gid']
            list_gr_for_del.append(gr_id)

        res = CSQ.custom_request_c(self.db,
                                   f"""
                                          SELECT DISTINCT  groups.id as gid
                    FROM naryad_groups 
                    right join groups on groups.id = naryad_groups.id_group 
                    WHERE naryad_groups.id_nar is null and groups.user_ref = "{self.user_ref}" and groups.date != "";
                                         """, rez_dict=True)
        for item in res:
            gr_id = item['gid']
            list_gr_for_del.append(gr_id)

        if not self.delete_gr(list_gr_for_del):
            return False
        return True

    def _dele_nar_gr(self, list_nar, call__delete=True):
        list_gr = CSQ.custom_request_c(self.db, f"""select DiSTINCT id_group FROM naryad_groups WHERE 
             id_nar in ({CSQ.prepare_list_to_tuple(list_nar)}) and fio = "{self.user_fio}"; """, rez_dict=True)

        res = CSQ.custom_request_c(self.db, f"""DELETE FROM naryad_groups WHERE 
             id_nar in ({CSQ.prepare_list_to_tuple(list_nar)}) and fio = "{self.user_fio}"; """)
        if not res:
            CQT.msgbox(f'Ошибка очистки нарядов группы', app_self=self.app_self)
            return False
        print(f'dele_nar_gr {list_nar}')

        for item in list_gr:
            gr = self.find_gr(item['id_group'])
            gr._update_sum_time()

        if call__delete:
            self._delete_gr_with_one_nar()
        return True

    def _dele_gr(self, list_id_gr):
        if not list_id_gr:
            return
        res = CSQ.custom_request_c(self.db, f"""DELETE FROM groups WHERE 
             id in ({CSQ.prepare_list_to_tuple(list_id_gr)}) and user_ref == "{self.user_ref}"; """)
        if not res:
            CQT.msgbox(f'Ошибка очистки группы', app_self=self.app_self)
            return False
        print(f'dele_gr {list_id_gr}')
        return True

    def delete_gr(self, list_id_gr):
        set_nars_for_del = set()
        for gr_num in list_id_gr:
            gr = self.find_gr(gr_num)
            set_nars_for_del.update(gr.load_s_nums_nar())
        if not self._dele_gr(list_id_gr):
            return False
        if not self._dele_nar_gr(list(set_nars_for_del), call__delete=False):
            return False
        return True


class Fragment_jur:
    __slots__ = (
        'parent',
        'rows',
        'user',
        'start_index',

        'row_start',
        'row_end',

        'start_s_num',
        'end_s_num',

        'start_date',
        'end_date',

        'end_state',
        'start_primech',
        'end_primech',
    )

    def __init__(self, parent, rows: list, user: str, start_index: int):

        if rows is None or len(rows) == 0:
            raise ValueError('rows empty')

        if start_index < 0 or start_index >= len(rows):
            raise ValueError('start_index out of range')

        self.parent: Jurnal_nar = parent
        self.rows: list = rows
        self.user: str = user
        self.start_index: int = start_index

        self.row_start: dict | None = None
        self.row_end: dict | None = None

        self.start_s_num: int | None = None
        self.end_s_num: int | None = None

        self.start_date: str | None = None
        self.end_date: str | None = None

        self.start_primech: str | None = None
        self.end_primech: str | None = None

        self.end_state: str | None = None

        self.__detect_fragment()

    def __repr__(self):

        def fmt_date(v):
            return str(v) if v is not None else "None"

        start = f"{self.start_s_num}@{fmt_date(self.start_date)}"
        end = "OPEN" if self.end_s_num is None else f"{self.end_s_num}@{fmt_date(self.end_date)}"

        minutes = None
        try:
            if self.start_date and self.end_date:
                minutes = int(
                    (F.strtodate(self.end_date) - F.strtodate(self.start_date))
                    .total_seconds() / 60
                )
        except Exception:
            pass

        return (
            f"{self.__class__.__name__}("
            f"nar={self.parent.nom_nar if self.parent else None}, "
            f"user='{self.user}', "
            f"start={start}, "
            f"end={end}, "
            f"state='{self.end_state}', "
            f"minutes={minutes}"
            f")"
        )

    def __detect_fragment(self):

        row = self.rows[self.start_index]

        if row['Статус'] != 'Начат':
            raise ValueError('fragment must start with status Начат')

        if self.user and row['ФИО'] != self.user:
            raise ValueError('fragment user mismatch')

        self.row_start = row
        self.start_s_num = row['Пномер']
        self.start_date = row['Дата']
        self.start_primech = row['Примечание']

        for i in range(self.start_index + 1, len(self.rows)):

            r = self.rows[i]

            if r['Номер_наряда'] != row['Номер_наряда']:
                break

            if r['Статус'] != 'Начат':

                if self.user and r['ФИО'] != self.user:
                    continue

                self.row_end = r
                self.end_s_num = r['Пномер']
                self.end_date = r['Дата']
                self.end_state = r['Статус']
                self.end_primech = row['Примечание']
                break

    def is_closed(self):
        return self.row_end is not None

    @property
    def count_seconds(self):
        if self.start_date is None or self.end_date is None:
            return 0
        try:
            return int(
                (F.strtodate(self.end_date) -
                 F.strtodate(self.start_date)).total_seconds()
            )
        except Exception:
            return 0

    def calc_new_end(self, seconds: int):
        self.end_date = F.date_add_seconds(self.start_date, seconds)

    def save_new_dates(self):
        CSQ.custom_request_c(self.parent.db_nar,
                             f"""UPDATE jurnal SET Дата = "{self.start_date}" WHERE Пномер = {self.start_s_num};""")
        CSQ.custom_request_c(self.parent.db_nar,
                             f"""UPDATE jurnal SET Дата = "{self.end_date}" WHERE Пномер = {self.end_s_num};""")

    def duration_minutes(self):

        if self.start_date is None or self.end_date is None:
            return None

        d1 = F.strtodate(self.start_date)
        d2 = F.strtodate(self.end_date)

        return (d2 - d1).total_seconds() / 60

    def contains_row(self, s_num: int):

        if self.row_end is None:
            return s_num == self.start_s_num

        return self.start_s_num <= s_num <= self.end_s_num


class Jurnal_nar():
    PODITOG_NORM_FOR_IDLE = 0.001  # 30.05.2025 По задаче (100054819)

    def __init__(self, db_nar: str, nom_nar: int = 0, user: str = None, list_dicts_jur=None, blob_pass=False):
        if user != None and len(user.split()) > 3:
            raise ValueError('user name error:count words')
        if nom_nar == 0 and user == None:
            raise ValueError("nom_nar== 0 and user==None")
        if list_dicts_jur == None:
            list_zap = []
            if user == '':
                pass
            else:
                postfix_nom = f'Номер_наряда = {nom_nar}'
                if nom_nar == 0 and user != None:
                    postfix_nom = ''

                postfix = ''
                if user:
                    if postfix_nom == '':
                        postfix = f"""ФИО = '{user}'"""
                    else:
                        postfix = f""" AND ФИО = '{user}'"""
                fields = '*'
                if blob_pass:
                    dict_fields = CSQ.list_types_table(db_nar, 'jurnal')
                    fields = ', '.join([k for k, v in dict_fields.items() if v != 'BLOB'])
                list_zap = CSQ.custom_request_c(db_nar, f"""SELECT {fields}
                        FROM jurnal WHERE {postfix_nom}{postfix} ORDER BY Номер_наряда, datetime(Дата) ASC;""",
                                                # 30.01.2026
                                                rez_dict=True)
        else:
            if nom_nar == 0:
                if user != None:
                    list_zap = [_ for _ in list_dicts_jur if _['ФИО'] == user]
                else:
                    raise ValueError('Jurnal_nar list_zap не определен')
            else:
                if user != None:
                    list_zap = [_ for _ in list_dicts_jur if _['ФИО'] == user and _['Номер_наряда'] == nom_nar]
                else:
                    list_zap = [_ for _ in list_dicts_jur if _['Номер_наряда'] == nom_nar]

        self.rows = list_zap
        self.user = user
        self.nom_nar = nom_nar
        self.db_nar = db_nar

        self.selected_fragment_start_s_num = None
        self.selected_fragment_start_date = None
        self.selected_fragment_start_row_obj_nom = None

        self.selected_fragment_end_s_num = None
        self.selected_fragment_end_date = None
        self.selected_fragment_end_state = None
        self.selected_fragment_end_row_obj_nom = None
        self.selected_fragment_dict_row_start = None
        self.fragment: Fragment_jur | None = None

        self.err_zhuranl = False
        if self.user != None:
            for row in self.rows:
                if row['Статус'] == 'Начат':
                    self.set_selected_fragment(row['Пномер'])
                break
            if self.rows and self.selected_fragment_dict_row_start == None:
                self.err_zhuranl = True
                CQT.msgbox(
                    f'для наряда {self.nom_nar} в журнале {self.user} не обнаружено `Начало работ` необходима правка журнала')

    def _create_fragment(self, start_index: int):
        try:
            self.fragment = Fragment_jur(self, self.rows, self.user, start_index)
        except Exception:
            self.fragment = None

    def fix_poditogs(self):
        for row in self.rows:
            if row['Статус'] == 'Начат':
                self.set_selected_fragment(row['Пномер'])
            break
        if not self.selected_fragment_end_date is None:
            self.calc_and_set_poditog(self.selected_fragment_end_state, self.selected_fragment_end_date)
        while self.next_fragment():
            if self.selected_fragment_end_date == None:
                break
            self.calc_and_set_poditog(self.selected_fragment_end_state, self.selected_fragment_end_date)

    def clear_mark_confirm(self):  # 10.04.25
        query = f"""
            UPDATE naryad
            SET Подтвержд_вып_дата = 0,
                Подтвержд_вып_дата = "",
                Подтвержд_вып_фио = ""
            WHERE Пномер = {self.nom_nar}
        """
        CSQ.custom_request_c(self.db_nar, query)

    def delete_all_rows(self):
        list_s_nums = [_['Пномер'] for _ in self.rows]
        CSQ.custom_request_c(self.db_nar,
                             f"""DELETE FROM jurnal WHERE Пномер IN ({CSQ.prepare_list_to_tuple(list_s_nums)})""")
        self.rows = []

    def next_fragment(self):
        if self.fragment is None:
            return False

        start_date = self.fragment.start_date

        for row in self.rows:

            if row['Статус'] == 'Начат' and F.strtodate(row['Дата']) > F.strtodate(start_date):
                self.set_selected_fragment(row['Пномер'])
                return True

        return False

    def select_last_fragment(self):
        for i in range(len(self.rows) - 1, -1, -1):
            row = self.rows[i]
            if row['Статус'] == 'Начат':
                self.set_selected_fragment(row['Пномер'])
                return True
        return False

    def get_s_num_start(self, s_num_end: int):
        rez = None
        row_end_num = None
        for i, row in enumerate(self.rows):
            if row['Пномер'] == s_num_end and row['Статус'] == 'Начат' and row['ФИО'] == self.user:
                return row['Пномер']
            if row['Пномер'] == s_num_end and row['Статус'] != 'Начат' and row['ФИО'] == self.user:
                row_end_num = i
                break
        if row_end_num == None:
            return False
        for j in range(row_end_num, -1, -1):
            if self.rows[j]['Статус'] == 'Начат' and self.rows[j]['ФИО'] == self.user:
                return self.rows[j]['Пномер']
        return False

    def set_selected_fragment(self, s_num_start: int):
        if isinstance(s_num_start, str) and F.is_numeric(s_num_start):
            s_num_start = int(s_num_start)

        rez = None
        start_index = None

        for i, row in enumerate(self.rows):

            if row['Пномер'] == s_num_start and row['Статус'] == 'Начат' and row['ФИО'] == self.user:
                rez = [row['Номер_наряда'], row['Пномер'], row['Дата']]
                start_index = i

                self.selected_fragment_start_row_obj_nom = i
                self.selected_fragment_dict_row_start = row

                break

        if rez is None:
            return

        self.nom_nar = rez[0]
        self.selected_fragment_start_s_num = rez[1]
        self.selected_fragment_start_date = rez[2]

        self.selected_fragment_end_s_num = None
        self.selected_fragment_end_date = None
        self.selected_fragment_end_state = None
        self.selected_fragment_end_row_obj_nom = None

        # создание нового объекта фрагмента
        self._create_fragment(start_index)

        # если fragment создан — используем его
        if self.fragment and self.fragment.row_end:

            self.selected_fragment_end_s_num = self.fragment.end_s_num
            self.selected_fragment_end_date = self.fragment.end_date
            self.selected_fragment_end_state = self.fragment.end_state

            for i, row in enumerate(self.rows):
                if row['Пномер'] == self.fragment.end_s_num:
                    self.selected_fragment_end_row_obj_nom = i
                    break

    def load_data_trdz_for_erp(self, parent_self, s_num_kpl, db_kpl, nom_nar, db_usres, db_resxml):
        data_etaps = CSQ.custom_request_c(self.db_nar, f"""SELECT Минут_выгружено_ЕРП, Файл_выгрузки_ЕРП 
          FROM jurnal WHERE Пномер = ?;""", list_of_lists_c=[[self.selected_fragment_start_s_num]], rez_dict=True)
        if data_etaps == None or data_etaps == False:
            CQT.msgbox(f'Ошибка выгрузки этапов из БД')
            return

        dict_etaps = F.from_binary_pickle(data_etaps[0]['Файл_выгрузки_ЕРП'])
        for item in data_etaps:
            print(item)
        data_for_update_mes_db = [[None, '', '', 0, 0,
                                   self.selected_fragment_start_s_num]]

        return dict_etaps, data_for_update_mes_db

    def get_data_etap_erp_from_kpl(self, s_num_kpl: int, db_kpl: str) -> tuple[dict | None, str]:
        if s_num_kpl == 0:
            return None, f'КПЛ номер 0'
        data_etap_erp = CSQ.custom_request_c(db_kpl, f"""SELECT пл_оуп."№ERP", пл_оуп.Дата_заявки_на_произв,
          знпр.Ref_Key_py
         FROM знпр INNER JOIN пл_оуп ON пл_оуп.Пномер_ЗП = знпр.s_num WHERE пл_оуп.НомПл = {s_num_kpl}""",
                                             rez_dict=True, one=True)
        if data_etap_erp == None or data_etap_erp == False:
            return None, f'Ошибка получения Пномер_ЗП'
        if F.is_date(data_etap_erp['Дата_заявки_на_произв'], "%Y-%m-%d") == False:
            return None, f'В КПЛ {s_num_kpl},Дата_заявки_на_произв не дата, обратиться в ПДО'

        return data_etap_erp, ''

    def create_data_trdz_for_erp(self, parent_self, s_num_kpl, db_kpl, nom_nar, db_usres, db_resxml, DICT_PROFESSIONS,
                                 DICT_VID_RABOT=None, day_shift_hours=1, ref_current_etap: str | None = None,
                                 foreced_ref: bool = False) -> tuple[dict | None, list | None, str]:

        dict_rez = dict()

        data_etap_erp, err = self.get_data_etap_erp_from_kpl(s_num_kpl, db_kpl)
        if data_etap_erp is None:
            return None, None, err

        ref_Key_py = data_etap_erp['Ref_Key_py']
        nar = Naryads(nom_nar, self.db_nar, parent_self.Data.DICT_DOLGN_ETAP, db_usres,
                      parent_self.Data.DICT_EMPL_FULL)  # 07.07.25 по задаче(100056203)
        etap = nar.etap_by_fio(self.user)
        if etap in parent_self.Data.DICT_ETAPI_FULL:
            if parent_self.Data.DICT_ETAPI_FULL[etap]['ДляЕРП'] == 0:
                return None, None, f'Этап {etap} не может быть выгуржен в ЕРП'
        rez_calc, err_etap_dict = calc_num_etap_from_name_etap(etap, s_num_kpl, nar.Пномер,
                                                               ref_current_etap=ref_current_etap,
                                                               foreced_ref=foreced_ref)
        if not rez_calc:
            return None, None, err_etap_dict
        etap_dict = err_etap_dict
        etap_num = etap_dict['Number']
        etap_ref_key = etap_dict['Чек']
        etap_ref_key_spec = etap_dict['Спецификация_ref']

        subtype = None
        nar.get_mk(db_resxml, True)
        nar.load_mats(DICT_PROFESSIONS, db_resxml)
        type_vneplan = nar.mk.Тип_мк_Имя
        if type_vneplan == 'Дорезка':
            subtype = nar.mk.тип_дорезок_Имя
        if type_vneplan == 'Доработка(без дорезки)':
            subtype = nar.mk.тип_доработок_Имя

        py_year = data_etap_erp['№ERP'] + "$" + F.datetostr(F.strtodate(data_etap_erp['Дата_заявки_на_произв'], ), "%Y")
        if py_year not in dict_rez:
            dict_rez[py_year] = {"Тип": type_vneplan,
                                 "Подтип": subtype,
                                 "Этапы": dict(),
                                 'Ref_Key_py': data_etap_erp['Ref_Key_py'],
                                 'Ref_Key_spec': etap_ref_key_spec, }
        if etap_num not in dict_rez[py_year]['Этапы']:
            dict_rez[py_year]['Этапы'][etap_num] = {'Расход': [],
                                                    'Традозатраты': [],
                                                    'ref_Key_etap': etap_ref_key
                                                    }
        count_users = nar.count_users()
        fiod = f"{self.user} {parent_self.Data.DICT_EMPL_FULL[self.user]['Должность']}"
        if self.selected_fragment_dict_row_start == None:
            return None, None, f'Ошибка чтения фрагмента'
        time_block = self.selected_fragment_dict_row_start['Подытог_нормы']
        time_nar = nar.Твремя
        koeff = 0
        if time_nar > 0 and F.is_numeric(time_block):
            koeff = time_block / time_nar
        dict_opers_by_vid_rab = dict()

        if DICT_VID_RABOT == None:
            custom_request_c = f'''SELECT * FROM professions INNER JOIN vid_rab_po_dolg 
                ON vid_rab_po_dolg.Вид_работ = professions.вид_работ,
                 group_vid_rab_for_plan ON group_vid_rab_for_plan.name=vid_rab_po_dolg.group_for_plan WHERE Вкл = 1 and group_vid_rab_for_plan.composite = 0'''
            SPIS_prof = CSQ.custom_request_c(db_usres, custom_request_c, hat_c=False, rez_dict=True)
            DICT_VID_RABOT = F.deploy_dict_c(SPIS_prof, 'вид_работ')

        for i_oper, oper in enumerate(nar.params):
            key_mes = f'{str(self.selected_fragment_start_s_num)}_{i_oper}'
            vid_rabot = oper['Виды_работ']  # parent_self.DICT_VID_RABOT[oper['Виды_работ']]['Вид_работ']
            if vid_rabot == None:
                continue
            if vid_rabot not in DICT_VID_RABOT:
                return None, None, f'Вид работ {vid_rabot} не найден в БД МЕС'
            if DICT_VID_RABOT[vid_rabot]['ref_Key_erp'] == None:
                continue
            nom_nar = nar.Пномер
            time_minutes = oper['Опер_время']
            if count_users:
                time_minutes = oper['Опер_время'] / count_users
            data_nar = self.selected_fragment_end_date  # resp_db_mes[i]['Дата']
            data_nar = F.datetostr(F.date_add_time(F.strtodate(data_nar), hours=-1 * day_shift_hours))
            count_min = round(time_minutes * koeff, 2)

            count_min = 0.01 if count_min == 0 else count_min
            if vid_rabot not in dict_opers_by_vid_rab:
                dict_opers_by_vid_rab[vid_rabot] = {
                    'Количество_мин': 0,
                    'Дата выполнения': '',
                    'Исполнитель': self.user.strip('_').strip(),
                    'Статья калькуляции': 'Основной ФОТ',
                    'Ключ_мес': '',
                }
            dict_opers_by_vid_rab[vid_rabot]['Количество_мин'] += count_min
            dict_opers_by_vid_rab[vid_rabot]['Дата выполнения'] = data_nar
            # dict_opers_by_vid_rab[vid_rabot]['Исполнитель'] = self.user
            # dict_opers_by_vid_rab[vid_rabot]['Статья калькуляции'] = 'Основной ФОТ'
            dict_opers_by_vid_rab[vid_rabot]['Ключ_мес'] = key_mes

            # dict_rez[py_year]['Этапы'][etap_num]['Традозатраты'].append(
            #        {'НаименованиеЭтапа': etap,
            #         'Вид работ': vid_rabot,
            #         'Количество_мин': count_min,
            #         'Дата выполнения': data_nar,
            #         'Исполнитель': self.user,
            #         'Статья калькуляции': 'Основной ФОТ',
            #         'Ключ_мес': key_mes,
            #         })
            # etap_mat_name = oper['Этап_материала'] #25.08.25 Вычисление этапа по работнику ( задача 100059237 )
            if etap in parent_self.Data.DICT_ETAPI_FULL:
                if parent_self.Data.DICT_ETAPI_FULL[etap]['ДляЕРП'] == 1:

                    etap_num_mat = etap_dict['Number']

                    for mat in oper['Материалы']:
                        if etap_num_mat not in dict_rez[py_year]['Этапы']:
                            dict_rez[py_year]['Этапы'][etap_num_mat] = {'Расход': [],
                                                                        'Традозатраты': []}
                        count_mat = round(mat['Мат_норма_ед'] * oper['Опер_колво'], 3)
                        if count_users:
                            count_mat = round(mat['Мат_норма_ед'] * oper['Опер_колво'] / count_users, 3)

                        count_mat = 0.001 if count_mat == 0 else count_mat

                        dict_rez[py_year]['Этапы'][etap_num_mat]['Расход'].append(
                            {'Артикул': mat['Мат_код'],
                             'Номенклатура': mat['Мат_наименование'],
                             'Характеристика': '',
                             'Количество': count_mat,
                             'Упаковка': '',
                             'Ед. изм.': mat['Мат_ед_изм'],
                             'Израсходован': data_nar,
                             'Статья калькуляции': 'Сырье',
                             'Задание на резку': '',
                             'Ключ_мес': key_mes
                             })

        for vid_rabot, vid_rab_data in dict_opers_by_vid_rab.items():
            dict_rez[py_year]['Этапы'][etap_num]['Традозатраты'].append(
                {'НаименованиеЭтапа': etap,
                 'Вид работ': vid_rabot,
                 'Количество_мин': vid_rab_data['Количество_мин'],
                 'Дата выполнения': vid_rab_data['Дата выполнения'],
                 'Исполнитель': self.user.strip('_').strip(),
                 'Статья калькуляции': 'Основной ФОТ',
                 'Ключ_мес': vid_rab_data['Ключ_мес'],
                 })

        data_for_update_mes_db = [[F.to_binary_pickle(dict_rez), F.user_name(), F.now(), time_block,
                                   parent_self.Data.DICT_BASES_ERP[parent_self.USER_CONFIG.ERP_base_name['Значение']][
                                       's_num'],
                                   self.selected_fragment_start_s_num]]

        return dict_rez, data_for_update_mes_db, ''

    def update_mes_db_trdz(self, data_for_update_mes_db):
        rez = CSQ.custom_request_c(self.db_nar, f"""UPDATE jurnal SET Файл_выгрузки_ЕРП = ?, 
        ФИО_выгрузки_ЕРП = ?, Дата_выгрузки_ЕРП = ?, Минут_выгружено_ЕРП = ?, base_ERP = ? WHERE Пномер = ?;""",
                                   list_of_lists_c=data_for_update_mes_db)
        return rez

    def get_ontime_naruad(self, set_as_fragment=False):
        # custom_request_c = f'''SELECT Номер_наряда, Пномер, Дата FROM jurnal WHERE ФИО == "{self.user}" AND
        #                    Статус == "Начат" and  Подытог == 0'''
        # rez = CSQ.custom_request_c(self.db_nar, custom_request_c, hat_c=False)
        rez = ['', '', '']
        for i, row in enumerate(self.rows):
            if ((row['Подытог'] == 0 and row['Статус'] == 'Начат' and row['ФИО'] == self.user) or
                    (row['Статус'] == 'Начат' and row['ФИО'] == self.user and i == len(self.rows) - 1)):
                rez = [row['Номер_наряда'], row['Пномер'], row['Дата']]
                if set_as_fragment:
                    self.set_selected_fragment(row['Пномер'])
                break
                return rez
        return rez

    def is_fregments_unclose(self) -> bool | list:
        rez = self.get_ontime_naruad()
        if rez[0] == '':
            return False
        return rez

    def calc_zadel(self):
        t_zadel = 0
        rez = self.is_fregments_unclose()
        if rez == False:
            return t_zadel
        else:
            t_zadel = (F.now("") - F.strtodate(rez[-1])).seconds // 60
        return t_zadel

    def get_last_status_nar(self):
        if self.nom_nar == 0:
            raise ValueError('self.nom_nar= 0')
        rez = CSQ.custom_request_c(self.db_nar, f"""SELECT Статус FROM jurnal WHERE Номер_наряда = {self.nom_nar} 
                    and ФИО = "{self.user}" ORDER BY datetime(Дата) DESC LIMIT 1""")[-1][0]  # 03.02.2026
        if rez == None or rez == False:
            return None
        if len(rez) == 1:
            return None
        return rez

    def clear_poditog(self):
        if self.nom_nar == None:
            self.get_tekush_naruad()
        if self.nom_nar == '':
            return None
        custom_request_c = f'UPDATE jurnal SET Подытог = ?, Подытог_нормы = ? WHERE Пномер = ?'
        param = [0, 0, self.selected_fragment_start_s_num]
        CSQ.custom_request_c(self.db_nar, custom_request_c, list_of_lists_c=param)
        self.rows[self.selected_fragment_start_row_obj_nom]['Подытог'] = 0
        self.rows[self.selected_fragment_start_row_obj_nom]['Подытог_нормы'] = 0

    def calc_and_set_poditog(self, state: str = None, now: str = None,
                             is_idle: bool = False, *, nar_obj=None):  # 30.05.2025 По задаче (100054819)
        if state == None:
            return False
        if self.nom_nar == None:
            self.get_tekush_naruad()
        if self.nom_nar == '':
            return None
        poditog, poditog_norm = self._calc_poditog(state, now, nar_obj)
        # +++ 30.05.2025 По задаче (100054819)
        if is_idle:
            poditog_norm = self.PODITOG_NORM_FOR_IDLE
        # --- 30.05.2025 По задаче (100054819)
        if poditog == None:
            return False
        param = []
        curr_pd = self.rows[self.selected_fragment_start_row_obj_nom]['Подытог']
        curr_pd_norm = self.rows[self.selected_fragment_start_row_obj_nom]['Подытог_нормы']

        set_parts = []
        param = []
        msg_parts = []
        if curr_pd != poditog:
            set_parts.append('Подытог = ?')
            param.append(poditog)
            msg_parts.append(f"{self.selected_fragment_start_date} подытог было {curr_pd} -> стало {poditog}")

        if curr_pd_norm != poditog_norm:
            set_parts.append('Подытог_нормы = ?')
            param.append(poditog_norm)
            msg_parts.append(f"{self.selected_fragment_start_date} Подытог_нормы было {curr_pd_norm} -> стало {poditog_norm}")

        if set_parts:
            param.append(self.selected_fragment_start_s_num)
            custom_request_c = f"UPDATE jurnal SET {', '.join(set_parts)} WHERE Пномер = ?"

            try:
                CSQ.custom_request_c(self.db_nar, custom_request_c, list_of_lists_c=param)
                self.rows[self.selected_fragment_start_row_obj_nom]['Подытог'] = poditog
                self.rows[self.selected_fragment_start_row_obj_nom]['Подытог_нормы'] = poditog_norm
                summ_msg = '\n'.join(msg_parts)
                print(f"Наряд: {self.nom_nar}, {self.user} запись от: {summ_msg}")
            except:
                output_def = CQT.msgbox if CFG.AppConfig.is_ui else print
                output_def(f'Ошибка занесения в Журнал')
                return False


        #if (curr_pd != poditog and
        #        self.rows[self.selected_fragment_start_row_obj_nom]['Подытог_нормы'] != poditog_norm):
        #    custom_request_c = f'UPDATE jurnal SET Подытог = ?, Подытог_нормы = ? WHERE Пномер == ?'
        #    param = [poditog, poditog_norm, self.selected_fragment_start_s_num]
        #    print(f"Наряд: {self.nom_nar}, {self.user} запись от {self.selected_fragment_start_date} подытог было {curr_pd} -> стало {poditog}")
        #if (curr_pd != poditog and
        #        self.rows[self.selected_fragment_start_row_obj_nom]['Подытог_нормы'] == poditog_norm):
        #    custom_request_c = f'UPDATE jurnal SET Подытог = ? WHERE Пномер = ?'
        #    param = [poditog, self.selected_fragment_start_s_num]
        #    print(f"Наряд: {self.nom_nar}, {self.user} запись от {self.selected_fragment_start_date} подытог было {curr_pd} -> стало {poditog}")
        #if (curr_pd == poditog and
        #        self.rows[self.selected_fragment_start_row_obj_nom]['Подытог_нормы'] != poditog_norm):
        #    custom_request_c = f'UPDATE jurnal SET Подытог_нормы = ? WHERE Пномер = ?'
        #    param = [poditog_norm, self.selected_fragment_start_s_num]
        #    print(f"Наряд: {self.nom_nar}, {self.user} запись от {self.selected_fragment_start_date} подытог было {curr_pd} -> стало {poditog}")

        return True

    def _calc_poditog(self, state: str, now=None, nar_obj=None):
        if now == None:
            now = F.now()
        if self.nom_nar == None:
            self.get_tekush_naruad()
        if self.nom_nar == '':
            return None
        date_diff = F.strtodate(now) - F.strtodate(self.selected_fragment_start_date)
        poditog = round(date_diff.total_seconds() / 60)
        poditog = 1 if poditog < 1 else poditog
        if nar_obj == None:
            nar_obj = Naryads(self.nom_nar, self.db_nar)
        norma = nar_obj.Твремя
        poditog_norm = 0
        summ_time = self.get_summ_poditog()
        ostatok_norm = round(norma - summ_time, 2)
        if state == 'Завершен':
            if ostatok_norm <= 0:
                poditog_norm = 0
            else:
                poditog_norm = ostatok_norm

        if state == 'Приостановлен':
            if ostatok_norm <= 0:
                poditog_norm = 0
            else:
                if poditog >= ostatok_norm:
                    poditog_norm = ostatok_norm
                else:
                    poditog_norm = poditog

        return round(poditog, 2), round(poditog_norm, 2)

    def get_summ_poditog(self, include_selected_fragment_start_date=False):
        fact_vr = 0

        if include_selected_fragment_start_date:
            for row in self.rows:
                if not F.is_date(row['Дата'], "%Y-%m-%d %H:%M:%S"):
                    CQT.msgbox(f'В наряде {self.nom_nar} в строке  {row}  дата в некорректном формате Подытог')
                    raise TypeError()
                if not F.is_date(self.selected_fragment_start_date, "%Y-%m-%d %H:%M:%S"):
                    CQT.msgbox(f'В наряде {self.nom_nar} дата Начала работы по журналу не найдена')
                    raise TypeError()

                if (row['ФИО'] == self.user and row['Номер_наряда'] == self.nom_nar and
                        F.strtodate(row['Дата']) <= F.strtodate(self.selected_fragment_start_date)):
                    fact_vr += row['Подытог']
        else:
            for row in self.rows:
                if (row['ФИО'] == self.user and row['Номер_наряда'] == self.nom_nar and
                        F.strtodate(row['Дата']) < F.strtodate(self.selected_fragment_start_date)):
                    fact_vr += row['Подытог']
        # custom_request_c = f'''SELECT sum(Подытог) AS "Total Salary"
        #                          FROM jurnal
        #                         WHERE ФИО == "{self.user}" AND Статус == "Начат"
        #                        AND Номер_наряда == {self.nom_nar}'''
        # fact_vr = CSQ.custom_request_c(self.db_nar, custom_request_c)[-1][0]
        return fact_vr

    def list_users(self):
        set_usres = set()
        for row in self.rows:
            set_usres.add(row['ФИО'])
        return list(set_usres)

    def set_user(self, user):
        self.rows = [_ for _ in self.rows if _['ФИО'] == user]
        self.user = user

    def calc_start_end_dates(self):
        start = None
        end = None
        for row in self.rows:
            if start == None or F.strtodate(row['Дата']) < start:
                start = F.strtodate(row['Дата'])
            if end == None or F.strtodate(row['Дата']) > end:
                end = F.strtodate(row['Дата'])
        if start != None:
            start = F.datetostr(start)
        if end != None:
            end = F.datetostr(end)
        return start, end

    def add_new_row(self, DICT_EMPL_FULL, lbl_abstract_text, date_time=None, state='Начат', primech='',
                    is_idle=False, *, abstract_assignment=None) -> int:
        if date_time == None:
            date_time = F.now()
        minutes = 0
        shtamp = F.shtamp_from_date(date_time)
        line = [date_time,
                shtamp,
                self.nom_nar,
                self.user,
                minutes,
                state,
                primech,
                '']
        if state == 'Приостановлен':
            if primech == '' or len(primech) < 4:
                CQT.msgbox('Не указана причина паузы')
                return False

        if state == 'Приостановлен' or state == 'Завершен':
            if state == 'Завершен' and abstract_assignment is not None:
                self.rows.extend(self.abstract_history(abstract_assignment[1], self.selected_fragment_start_date))
            result = self.calc_and_set_poditog(state, date_time, is_idle)
            if result == None or result == False:
                raise ValueError("Ошибка расчета подытога")

            # self.nom_nar = None

        journal_pk = CSQ.custom_request_c(self.db_nar,  # 25.01.2026
                                          f"""INSERT INTO jurnal 
            (Дата, Штамп, Номер_наряда,ФИО,Подытог,Статус,Примечание,Ном_заверш)
                     VALUES (?, ?, ?, ?, ?, ?, ?, ?) RETURNING Пномер;""", list_of_lists_c=line, one=True,
                                          one_column=True, hat_c=False)
        # F.time_sleep(2)
        # check = CSQ.custom_request_c(self.db_nar, f"""SELECT Пномер FROM jurnal WHERE Штамп = '{shtamp}'
        #          and ФИО == '{self.user}'; """, one=True)
        if not isinstance(journal_pk, int):
            self.clear_poditog()
            if CFG.Config.app.is_ui:
                CQT.msgbox(f'Ошибка занесения в Журнал_3 попробуй позже')
                return False
            else:
                raise Exception("[Cust_mes.add_new_row] Ошибка при попытке добавить строку")

        if state == 'Завершен':
            self.calc_and_fill_nar_by_zaversh(DICT_EMPL_FULL, lbl_abstract_text,
                                              abstract_assignment=abstract_assignment)
        return journal_pk

    def refresh(self):  # 02.02.2026
        self.__init__(self.db_nar, self.nom_nar, self.user)

    def update_row(  # 02.02.2026
            self,
            DICT_EMPL_FULL,
            lbl_abstract_text,
            journal_id: int,
            is_idle: bool,
            *,  # Поля таблицы
            date_time: str = None,  # Дата
            state: str = None,  # Статус
            comment: str = None,  # Примечание
            num_end: int = None,  # Ном_заверш
            load_erp_date: str = None,  # Дата_выгрузки_ЕРП
            load_erp_fio: str = None,  # ФИО_выгрузки_ЕРП
            load_erp_file: bytes = None,  # Файл_выгрузки_ЕРП
            load_erp_minutes: float | int = None,  # Минут_выгружено_ЕРП
            base_ERP: int = None,  # base_ERP
            abstract_assignment: tuple[str, str] | None = None,
    ):
        """
            Обновить строку журнала
            @ Если указан date_time, то подытог пересчитывается по новому значению
            """
        body = {}
        if date_time is not None:
            body['Дата'] = date_time
            body['Штамп'] = F.shtamp_from_date(date_time)
        if state is not None:
            body['Статус'] = state
        if comment is not None:
            body['Примечание'] = comment
        if num_end is not None:
            body['Ном_заверш'] = num_end
        if load_erp_date is not None:
            body['Дата_выгрузки_ЕРП'] = load_erp_date
        if load_erp_fio is not None:
            body['ФИО_выгрузки_ЕРП'] = load_erp_fio
        if load_erp_file is not None:
            body['Файл_выгрузки_ЕРП'] = load_erp_file
        if load_erp_minutes is not None:
            body['Минут_выгружено_ЕРП'] = load_erp_minutes
        if base_ERP is not None:
            body['base_ERP'] = base_ERP
        if not body:
            return
        update_set = ','.join(f'{k} = ?' for k, v in body.items())
        update_val = list(body.values())
        if date_time and (state == 'Приостановлен' or state == 'Завершен'):
            if state == 'Завершен' and abstract_assignment is not None:
                self.rows.extend(self.abstract_history(abstract_assignment[1], self.selected_fragment_start_date))
            result = self.calc_and_set_poditog(state, date_time, is_idle)
            if result == None or result == False:
                raise ValueError("Ошибка расчета подытога")
        journal_pk = CSQ.custom_request_c(
            self.db_nar,  # 25.01.2026
            f"""UPDATE jurnal SET {update_set} WHERE Пномер = {journal_id} RETURNING Пномер;""",
            list_of_lists_c=update_val,
            one=True,
            one_column=True,
            hat_c=False
        )
        if not isinstance(journal_pk, int):
            print('[Cust_mes.Journal_nar.update_row] Не удалось обновить строку журнала')
            return False
        if date_time and state == 'Завершен':
            self.calc_and_fill_nar_by_zaversh(DICT_EMPL_FULL, lbl_abstract_text,
                                              abstract_assignment=abstract_assignment)
        return True

    def abstract_history(self, abstract_fio: str, before: str) -> list[dict]:
        """Добавить к расчёту ранее поставленные на паузу отрезки абстракта."""
        sql = '''SELECT "Пномер", "Дата", "Статус", "Подытог", "Номер_наряда", "ФИО"
                 FROM jurnal WHERE "Номер_наряда" = ? AND "ФИО" = ?
                 ORDER BY "Дата", "Пномер"'''
        rows = CSQ.custom_request_c(self.db_nar, sql, list_of_lists_c=[[self.nom_nar, abstract_fio]], rez_dict=True)
        if not isinstance(rows, list):
            raise ValueError(f'Наряд №{self.nom_nar}: не удалось прочитать журнал абстракта')
        if len(rows) % 2:
            raise ValueError(f'Наряд №{self.nom_nar}: есть незакрытый отрезок абстракта')
        for start, stop in zip(rows[::2], rows[1::2]):
            if (start['Статус'] != 'Начат' or stop['Статус'] != 'Приостановлен'
                    or not (F.strtodate(start['Дата']) < F.strtodate(stop['Дата']) < F.strtodate(before))
                    or start['Подытог'] is None or stop['Подытог'] is None):
                raise ValueError(f'Наряд №{self.nom_nar}: неоднозначный журнал абстракта')
        return [dict(row, ФИО=self.user) for row in rows]

    def calc_and_fill_nar_by_zaversh(self, DICT_EMPL_FULL, lbl_abstract_text, *, abstract_assignment=None):
        fact_vr = self.get_summ_poditog(True)

        if abstract_assignment is not None:
            field, abstract_fio = abstract_assignment
            fact_field, other_field = {'ФИО': ('Фвремя', 'ФИО2'), 'ФИО2': ('Фвремя2', 'ФИО')}[field]
            if self.user != lbl_abstract_text or self.user == abstract_fio or not self.user or fact_vr <= 0:
                raise ValueError(f'Наряд №{self.nom_nar}: не определены исполнитель или фактическое время')

            # Сначала журнал: если запись наряда не прошла, реальное ФИО останется для повторного расчёта.
            guard = f'''"Пномер" = ? AND "{field}" = ? AND COALESCE(CAST("{fact_field}" AS TEXT), '') = ''
                         AND COALESCE("{other_field}", '') <> ?'''
            params = [self.nom_nar, abstract_fio, self.user]
            journal_updated = CSQ.custom_request_c(
                self.db_nar,
                f'''UPDATE jurnal SET "ФИО" = ? WHERE "Номер_наряда" = ? AND "ФИО" = ? AND "Дата" < ?
                    AND EXISTS (SELECT 1 FROM naryad WHERE {guard})''',
                list_of_lists_c=[[self.user, self.nom_nar, abstract_fio, self.selected_fragment_start_date, *params]],
            )
            if not journal_updated:
                raise ValueError(f'Наряд №{self.nom_nar}: не удалось обновить журнал абстракта')
            updated = CSQ.custom_request_c(
                self.db_nar,
                f'''UPDATE naryad SET "{field}" = ?, "{fact_field}" = ? WHERE {guard}
                    AND NOT EXISTS (SELECT 1 FROM jurnal WHERE "Номер_наряда" = ? AND "ФИО" = ?)
                    RETURNING "Пномер"''',
                list_of_lists_c=[self.user, fact_vr, *params, self.nom_nar, abstract_fio],
                one=True, one_column=True, hat_c=False,
            )
            if updated != self.nom_nar:
                raise ValueError(f'Наряд №{self.nom_nar}: назначение или фактическое время изменилось')
            return

        if DICT_EMPL_FULL[self.user]['Режим'] == 'Абстракт':
            custom_request_c = f'UPDATE jurnal SET ФИО = "{lbl_abstract_text}" WHERE ФИО = "{self.user}" AND Номер_наряда = {self.nom_nar}'
            CSQ.custom_request_c(self.db_nar, custom_request_c)
            print(f'Замена абстракта {self.user} на {lbl_abstract_text}')
            CSQ.custom_request_c(self.db_nar,
                                 f"""UPDATE naryad SET ФИО = "{lbl_abstract_text}" WHERE 
                                 ФИО = "{self.user}" AND Пномер = {self.nom_nar}""")
            CSQ.custom_request_c(self.db_nar,
                                 f"""UPDATE naryad SET ФИО2 = "{lbl_abstract_text}" WHERE 
                                 ФИО2 = "{self.user}" AND Пномер = {self.nom_nar}""")
            self.user = lbl_abstract_text
        custom_request_c = (f'UPDATE naryad SET Фвремя = {fact_vr} WHERE '
                            f' ФИО == "{self.user}" AND Пномер = {self.nom_nar}')
        CSQ.custom_request_c(self.db_nar, custom_request_c)
        custom_request_c = (f'UPDATE naryad SET Фвремя2 = {fact_vr} WHERE '
                            f'ФИО2 == "{self.user}" AND Пномер = {self.nom_nar}')
        CSQ.custom_request_c(self.db_nar, custom_request_c)

    def clear_nar_by_zaversh(self):
        custom_request_c = (f'UPDATE naryad SET Фвремя = "" WHERE '
                            f' ФИО == "{self.user}" AND Пномер = {self.nom_nar}')
        CSQ.custom_request_c(self.db_nar, custom_request_c)
        custom_request_c = (f'UPDATE naryad SET Фвремя2 = "" WHERE '
                            f'ФИО2 == "{self.user}" AND Пномер = {self.nom_nar}')
        CSQ.custom_request_c(self.db_nar, custom_request_c)

    def get_dict_primech(self):
        dict_users = dict()
        for row in self.rows:
            if row['Примечание'] == '':
                continue
            if row['ФИО'] not in dict_users:
                dict_users[row['ФИО']] = []
            dict_users[row['ФИО']].append(row['Примечание'])
        return dict_users


class Month_plan():
    def __init__(self, month, db_kplan):
        self.db_kplan = db_kplan
        rez = CSQ.custom_request_c(db_kplan, f"""SELECT file_poz_plan FROM mnts_plan WHERE Дата ="{month}" and poki = {CFG.Config.place.poki};""",
                                   rez_dict=True)
        self.month = month
        self.data = None
        if len(rez):
            rez = rez[0]
            if not rez['file_poz_plan'] == None:
                self.data = F.from_binary_pickle(rez['file_poz_plan'])


class Doc_order():
    def __init__(self, date=None, user=None, compare_name_left=None, compare_name_right=None, doc_data=None,
                 type_doc=None, pozition=None, s_num=None, db_kpl=None):
        if s_num == None:
            self.date = date
            self.user = user
            self.compare_name_left = compare_name_left
            self.compare_name_right = compare_name_right
            self.data = doc_data
            self.type_doc = type_doc
            self.pozition = pozition
            self.state = 1
            self.db = None
            self.s_num = None
            self.orders_res_mat_state_name = None
            self.orders_res_type_name = None
        else:
            dict_ord = CSQ.custom_request_c(db_kpl, f"""SELECT 
                orders_res_mat.s_num,
                orders_res_mat.date,
                orders_res_mat.data,
                orders_res_mat.user,
                orders_res_mat.compare_name_left,
                orders_res_mat.compare_name_right,
                orders_res_mat.pozition,
                orders_res_mat.type,
                orders_res_mat.state,
                orders_res_mat.date_status,
                orders_res_mat_states.name as orders_res_mat_state_name,
                orders_res_types.name as orders_res_type_name
             FROM orders_res_mat 
             LEFT JOIN orders_res_mat_states ON orders_res_mat_states.s_num = orders_res_mat.state
             LEFT JOIN orders_res_types ON orders_res_types.s_num = orders_res_mat.type
             WHERE s_num = {s_num};""", rez_dict=True, one=True)
            self.date = dict_ord['date']
            self.user = dict_ord['user']
            self.compare_name_left = dict_ord['compare_name_left']
            self.compare_name_right = dict_ord['compare_name_right']
            self.data = F.from_binary_pickle(F.unpack_byte_file(dict_ord['data']))
            self.type_doc = dict_ord['type']
            self.pozition = dict_ord['pozition']
            self.state = dict_ord['state']
            self.db = db_kpl
            self.s_num = s_num
            self.orders_res_mat_state_name = dict_ord['orders_res_mat_state_name']
            self.orders_res_type_name = dict_ord['orders_res_type_name']

    def get_dir_files(self, dir_local):
        return dir_local + F.sep() + str(self.s_num)

    def set_state(self, state: int):
        CSQ.custom_request_c(self.db,
                             f"""UPDATE orders_res_mat SET (state,date_status) = ({state},'{F.now("%Y-%m-%d")}') WHERE s_num = {self.s_num};""")

    def delete_from_db(self, db_kpl):
        CSQ.custom_request_c(db_kpl,
                             f"""DELETE FROM orders_res_mat WHERE data = {self.date} and user = '{self.user}'""")

    def save_db(self, db_kpl):
        type = 0
        if self.type_doc == 'prof':
            type = 1

        rez_dict = dict()
        for item in self.data:
            etap = item['Этап']
            kod = item['Код']
            val = item['Количество']
            if etap not in rez_dict:
                rez_dict[etap] = dict()
            if kod not in rez_dict[etap]:
                rez_dict[etap][kod] = 0
            rez_dict[etap][kod] += val
        bin_file = F.to_binary_pickle(rez_dict)
        packed = F.pack_byte_file(bin_file)

        list_tmp = [self.date, packed, self.user, self.compare_name_left, self.compare_name_right, type, self.pozition]
        CSQ.custom_request_c(db_kpl, f"""INSERT INTO orders_res_mat (date,
                                                                                        data,
                                                                                        user,
                                                                                        compare_name_left,
                                                                                        compare_name_right,
                                                                                        type,
                                                                                        pozition)
                              VALUES ({CSQ.questions_for_mask(list_tmp)});""", list_of_lists_c=[list_tmp])

    def divide_reser_zmvp(self, poz, DICT_NOMEN, SCHEME_SERVICE):

        def clear_data(rez_dict_docs):
            rez = dict()
            for doc in rez_dict_docs.keys():
                if 'ЗМВП' in doc:
                    tmp_tbl = []
                    for date_etap in rez_dict_docs[doc]:
                        for mat in rez_dict_docs[doc][date_etap]:
                            if rez_dict_docs[doc][date_etap][mat] == 0:
                                continue
                            tmp_tbl.append({"Ref_Key": mat,
                                            "Номенклатура": DICT_NOMEN[mat]['Наименование'],
                                            "Характеристика": "",
                                            "Действия": "К обеспечению",
                                            "Обособленно": 'Нет',
                                            'Дата отгрузки': date_etap,
                                            'Назначение': "Планово-диспетчерский отдел Производства (Пауэрз)",
                                            "Серия": "",
                                            "Упаковка": "",
                                            'Ед. изм.': DICT_NOMEN[mat]['ЕдиницаИзмерения'],
                                            'Количество': rez_dict_docs[doc][date_etap][mat],
                                            "Доступно": "",
                                            "Группа (вид) продукции": "",
                                            "Задание на резку": "",
                                            "Отменено": '',
                                            "Старое количество": ""
                                            })
                    if tmp_tbl == []:
                        rez[doc] = None
                    else:
                        rez[doc] = F.list_of_dicts_to_list_of_lists(tmp_tbl)
                if doc == 'ЗП':
                    tmp_tbl = []
                    for item in rez_dict_docs[doc]:
                        if item['Количество'] == 0:
                            continue
                        tmp_tbl.append({
                            'Ref_Key': item['Ref_Key'],
                            'Номенклатура поставщика': "",
                            'Эл архив РКД в Docs': '',
                            'Архив на общем диске О': '',
                            'Номенклатура': item['Наименование'],
                            'Характеристика': '',
                            'Назначение': '',
                            'Количество': item['Количество'],
                            'Упаковка': 'м',
                            'Ед. изм.': DICT_NOMEN[mat]['ЕдиницаИзмерения'],
                            'Вид цены': '',
                            'Цена': '',
                            '% руч.': '',
                            'Сумма руч.': '',
                            'Сумма': '',
                            'Ставка НДС': '',
                            'НДС': '',
                            'Сумма с НДС': '',
                            'Склад': item['Склад'],
                            'Подразделение-получатель': '',
                            'Статья расходов': '',
                            'Списать на расходы': 'Нет',
                            'Аналитика расходов': '',
                            'Отменено по причине': '',
                            'Отменено': 'Нет',
                            'Упаковка (Факт)': '',
                            'Количество (Факт)': '',
                            'Цена (факт)': '',
                        }

                        )
                    if tmp_tbl == []:
                        rez['ЗП'] = None
                    else:
                        rez['ЗП'] = F.list_of_dicts_to_list_of_lists(tmp_tbl)

                    tmp_tbl = []
                    for item in rez_dict_docs[doc]:
                        mat = item['Ref_Key']
                        nomen = 'Не найдено в БД'
                        sheme = ''
                        if mat in DICT_NOMEN:
                            nomen = DICT_NOMEN[mat]['Наименование']
                            key_sheme = DICT_NOMEN[mat]['СхемаОбеспечения']
                            if key_sheme != '' and key_sheme in SCHEME_SERVICE:
                                sheme = SCHEME_SERVICE[key_sheme]['ГарантированныйСрокОбеспечения']
                        tmp_tbl.append({
                            'Штрихкод': '',
                            'Код': mat,
                            'Артикул': '',
                            'Номенклатура': nomen,
                            'Характеристика': '',
                            'Количество': item['Количество'],
                            'Цена': '10',
                            '% руч.': '',
                            'Сумма руч.': '',
                            'Сумма': '',
                            'НДС': '',
                            'Сумма с НДС': '',
                            'Требуемая дата': F.date_add_days(item['Дата'], -10, "%Y-%m-%d", "%Y-%m-%d", ),
                            'Этап': item['Этап'],
                            'Проект': poz.dict_tables['пл_оуп']['№проекта'],
                            '№ERP': poz.dict_tables['пл_оуп']['№ERP'],
                            'Номенклатура изделие': poz.dict_tables['пл_оуп']['Номенклатура_ЕРП'],
                            'Схема обеспечения': sheme
                        })
                    if tmp_tbl == []:
                        rez['ЗП_mail_дозаказ'] = None
                    else:
                        rez['ЗП_mail_дозаказ'] = F.list_of_dicts_to_list_of_lists(tmp_tbl)
            return rez

        def make_tbl_editorder(order, poz):
            rez = []
            etapes_dates = poz.get_plan_etaps_dates()
            for etap in order.data.keys():
                for mat in order.data[etap]:
                    nomen = 'Не найдено в БД'
                    sheme = ''
                    if mat in self.DC.DICT_NOMEN_KOD:
                        nomen = self.DC.DICT_NOMEN_KOD[mat]
                        key_sheme = self.DC.DICT_NOMEN_KOD[mat]['СхемаОбеспечения']
                        if key_sheme != '' and key_sheme in self.DC.SCHEME_SERVICE:
                            sheme = self.DC.SCHEME_SERVICE[key_sheme]['ГарантированныйСрокОбеспечения']
                    rez.append({
                        'Код': mat,
                        'Номенклатура': nomen,
                        'Корректировка по количеству': order.data[etap][mat],
                        '№ Заказа от ПДО в ОС': '',
                        '№ Заказы от ПДО в ОС на этот материал за последний месяц': '',
                        'Позиция': '',
                        '№ERP': '',
                        'Требуемая дата': F.date_add_days(etapes_dates[etap]['нач'], -10, "%Y-%m-%d", "%Y-%m-%d", ),
                        'Этап': etap,
                        'Схема обеспечения': sheme
                    })
            tmp_tbl = dict()
            if rez == []:
                tmp_tbl['ЗП_mail_дозаказ'] = None
            else:
                tmp_tbl['ЗП_mail_дозаказ'] = F.list_of_dicts_to_list_of_lists(rez)
            return tmp_tbl

        if self.type_doc == 1:
            etapes_dates = poz.get_plan_etaps_dates()
            balance = Sclads_balance()
            dict_nomen_sclad = balance.dict_nomen_sclad
            dict_mats_from_order = copy.deepcopy(self.data)
            rez_dict_docs = dict()
            for sclad in balance.LIST_SCLADS:
                name_doc = f'ЗМВП_' + sclad.replace(' ', "_")
                if name_doc not in rez_dict_docs:
                    rez_dict_docs[name_doc] = dict()
                    for etap in dict_mats_from_order.keys():
                        date = etapes_dates[etap]['нач']
                        if date not in rez_dict_docs[name_doc]:
                            rez_dict_docs[name_doc][date] = dict()
                        for mat in dict_mats_from_order[etap].keys():
                            sclad_by_vid = DICT_NOMEN[mat]['ИмяСклад']
                            if sclad_by_vid not in dict_nomen_sclad:
                                print(
                                    f"Склад {sclad_by_vid} по {DICT_NOMEN[mat]['Наименование']} не обнаружен в Sclads_balance")
                                continue
                            if mat in dict_nomen_sclad[sclad_by_vid]:
                                if mat not in rez_dict_docs[name_doc][date]:
                                    rez_dict_docs[name_doc][date][mat] = 0
                                count_zayav = dict_mats_from_order[etap][mat]
                                count_sclad = dict_nomen_sclad[sclad_by_vid][mat]
                                if count_zayav <= count_sclad:
                                    delta = count_zayav
                                else:
                                    delta = count_zayav - count_sclad
                                rez_dict_docs[name_doc][date][mat] += delta
                                dict_mats_from_order[etap][mat] -= delta
                                dict_nomen_sclad[sclad_by_vid][mat] -= delta

            rez_dict_docs['ЗП'] = []
            for etap in dict_mats_from_order.keys():
                date = etapes_dates[etap]['нач']
                for mat in dict_mats_from_order[etap].keys():
                    rez_dict_docs['ЗП'].append({'Ref_Key': mat,
                                                'Наименование': DICT_NOMEN[mat]['Наименование'],
                                                'Количество': dict_mats_from_order[etap][mat],
                                                'Склад': DICT_NOMEN[mat]['ИмяСклад'],
                                                'Дата': date,
                                                'Этап': etap})
            self.reser_zmvp = clear_data(rez_dict_docs)
        else:
            self.reser_zmvp = make_tbl_editorder(self, poz)


class Sclads_balance():
    LIST_SCLADS = ['Склад комплектующих Пауэрз', 'Склад материалов Пауэрз']

    def __init__(self):
        m = ERP.OrdersComposit()
        list_nomen_sclad = m.get_ostat_scl(Sclads_balance.LIST_SCLADS)
        dict_nomen_sclad = dict()
        for item in list_nomen_sclad:
            if item['Description'] not in dict_nomen_sclad:
                dict_nomen_sclad[item['Description']] = dict()
            if item['Номенклатура_Key'] not in dict_nomen_sclad[item['Description']]:
                dict_nomen_sclad[item['Description']][item['Номенклатура_Key']] = 0
            dict_nomen_sclad[item['Description']][item['Номенклатура_Key']] += item['ВНаличииBalance']
        self.dict_nomen_sclad = dict_nomen_sclad


class Compare_res():
    def __init__(self, dict_data_or_pnum: dict, l_res, r_res):
        self.list_docs = None
        if isinstance(dict_data_or_pnum, int):
            pass
        else:
            self.data = dict_data_or_pnum
            self.date = F.now()
            self.user = F.user_full_namre()
            rez_docs = {'prof': [], 'def': []}
            for item in dict_data_or_pnum:
                if item['Количество'] > 0:
                    rez_docs['prof'].append(item)
                else:
                    rez_docs['def'].append(item)
            self.list_docs = rez_docs

            self.compare_name_left = l_res.s_num
            self.compare_name_right = r_res.s_num
            self.res_r_s_num = r_res.s_num
            self.new_ident = r_res.ident
            self.pozition = l_res.num_kpl

    def get_tbl(self, DICT_NOMEN_KOD):
        rez = []
        for item in self.data:
            name = 'Не найден в БД'
            mat = item['Код']
            if mat in DICT_NOMEN_KOD:
                name = DICT_NOMEN_KOD[mat]['Наименование']
                kod = DICT_NOMEN_KOD[mat]['Код']
            rez.append({'Этап': item['Этап'], 'Код': kod, 'Наименование': name, 'Количество': item['Количество']})
        return rez

    def get_list_orders(self):
        rez = []
        pozition = self.pozition
        if len(self.list_docs['prof']) > 0:
            rez.append(
                Doc_order(self.date, self.user, self.compare_name_left, self.compare_name_right, self.list_docs['prof'],
                          'prof', pozition))
        if len(self.list_docs['def']) > 0:
            rez.append(
                Doc_order(self.date, self.user, self.compare_name_left, self.compare_name_right, self.list_docs['def'],
                          'def', pozition))
        return rez


class Msg_b24():
    # DICT_CHATS = {
    #     'Занесение новых проектов в МЕС':'chat48346',
    #     'Списание_отгрузки Пауэрз на Келаст и ПР продукция Пауэрз':'chat17309',
    #     'Отгрузка на склад':'chat21323',
    #     'готовность РС':'chat58144',
    #     'Готовность Маршрутных карт':'chat41228',
    # }

    DATA_MSG_DICT = {
        'add_new_poz': {'chats': ['Занесение новых проектов в МЕС']},
        'recalc_time_technolog': {'chats': ['Занесение новых проектов в МЕС']},
        'recalc_dates_disp': {'chats': ['Занесение новых проектов в МЕС']},
        'obtained_kd': {'chats': ['Готовность РКД']},  # 26.08.25 по задаче 100058958
        'obtained_kod_res': {'chats': ['Занесение новых проектов в МЕС']},

        'state_valid_kod_res_one': {'chats': ['готовность РС']},
        'state_valid_kod_res_one_wo_py': {'chats': ['готовность РС']},
        'state_valid_kod_res_all': {'chats': ['готовность РС']},
        'state_valid_kod_res_recalc': {'chats': ['Занесение новых проектов в МЕС']},

        'state_poz_for_production': {'chats': ['Занесение новых проектов в МЕС']},
        'check_etaps': {'chats': ['Списание_отгрузки Пауэрз на Келаст и ПР продукция Пауэрз']},
        'fix_name_res': {'chats': ['Готовность Маршрутных карт']},
        'reset_py': {'chats': ['Готовность Маршрутных карт']},
        'upd_fdate_res_erp': {'chats': ['готовность РС', 'готовность РС келаст']},  # 08.04.26 по задаче 100069377

    }

    def __init__(self, db_kpl: str, db_naryad: str, db_resxml: str, db_users: str, nom_kpl: int = 0, conn=None):
        self.nom_kpl = nom_kpl
        self.data_poz: Pozition = Pozition(self.nom_kpl, db_kpl, db_naryad, db_resxml, db_users)
        self.data_poz.load_kpl_table('пл_оуп')
        self.data_poz.load_kpl_table('пл_топ')
        self.data_poz.load_kpl_table('пл_ко')
        self.napr_pseudo = self.data_poz.get_napravl()['Псевдоним']
        self.base_name_poz = (
            f"КПЛ: {self.data_poz.Пномер} Псевдоним {self.napr_pseudo}:  {self.data_poz.dict_tables['пл_оуп']['№проекта']} "
            f"{self.data_poz.dict_tables['пл_оуп']['№ERP']}, поз.{self.data_poz.Позиция} - "
            f"{self.data_poz.dict_tables['пл_оуп']['Количество']} шт.)")
        self.state_poz = self.data_poz.get_state_poz_name()
        self.base_dict = OrderedDict(
            [('КПЛ', self.data_poz.Пномер), ('Статус', self.state_poz), ('Псевдоним', self.napr_pseudo),
             ('№проекта', self.data_poz.dict_tables['пл_оуп']['№проекта']),
             ('№ERP', self.data_poz.dict_tables['пл_оуп']['№ERP']),
             ('Поз.', self.data_poz.Позиция),
             ('Количество', self.data_poz.dict_tables['пл_оуп']['Количество'])])
        self.poki: int = self.data_poz.poki

        self.basement_msg = "\n" + r'*схема: https://pruffme.com/landing/u4339904/786a93205c35098a128e574079cd5059'#https://miro.com/app/board/uXjVKvx6xCU=/?share_link_id=77704755673'

        self.fio = F.user_full_namre()

        self.additional_str = ''

    def add_erp_info(self):
        self.base_dict['Спецификация ЕРП'] = self.data_poz.dict_tables['пл_топ']['Спецификация_ЕРП']
        self.base_dict['Спецификация код ЕРП'] = self.data_poz.dict_tables['пл_топ']['Спецификация_код_ЕРП']

    def send_msg(self, type_msg: str, additional_str='', tbl: list[dict] = None):
        self.additional_str = additional_str
        if type_msg not in Msg_b24.DATA_MSG_DICT:
            raise ValueError("Тип сообщения отсутствует в классе")
        msg_str, form_dict, basement_msg = self.generate_msg(type_msg)
        print(f'{msg_str}\n{form_dict}\n{basement_msg}')
        sender = CB24.B24Sender()

        for chat in Msg_b24.DATA_MSG_DICT[type_msg]['chats']:

            chat_id = sender.get_chat_id_by_action(chat, poki=self.poki)
            if not chat_id:
                logging.warning(f'Чат {chat!r} не определен для poki={self.poki} ')
                continue
            response = sender.send_msg_by_chat_id(
                chat_id, msg_str,
                form_dict=form_dict,
                basement_msg=basement_msg)
            if not response:
                CQT.msgbox('Ошибка отправки в Б24')
            if tbl:
                send_tbl_b24_by_action('Изменения:', chat, tbl, poki=self.poki)

    def generate_msg(self, type_msg):
        base_str = 'err'
        form_dict = None
        pre_basement = ''
        if type_msg == 'upd_fdate_res_erp':
            base_str = f"""{self.fio} на """
            form_dict = self.base_dict
            pre_basement = f""",после утверждения выгрузки РС, заменил даты [B]{self.additional_str}[/B]."""
        if type_msg == 'reset_py':
            base_str = f"""{self.fio} на """
            form_dict = self.base_dict
            pre_basement = f"""установил номер ЗП ЕРП [B]`{self.additional_str}`[/B] необходимо открыть МК и сделать раскладку"""
        if type_msg == 'add_new_poz':  # trigger: kal_plan.btn_pl_ok_add_poz_click
            base_str = f"""{self.fio} Добавил в план новую позицию в статусе "{self.state_poz}"."""
            form_dict = self.base_dict
            pre_basement = f"""Технологу ТОП необходимо указать пл_топ.Уд_вес_ВО, пл_топ.Вид, пл_топ.Предв_спецификация_ЕРП."""
        if type_msg == 'recalc_time_technolog':  # trigger: kal_plan.btn_pl_ok_add_poz_click
            base_str = f"""{self.fio} указал "пл_топ.Вид" на позицию"""
            form_dict = self.base_dict
            pre_basement = f"""Технологу ТОП Необходимо пересчитать нормы времени."""
        if type_msg == 'recalc_dates_disp':  # trigger: kal_plan.btn_pl_load_norm
            base_str = f"""{self.fio} пересчитал нормы времени на позицию"""
            form_dict = self.base_dict
            pre_basement = f'''специалисту ПДО необходимо обновить гант и переопределить даты исполнения позиции.'''
        if type_msg == 'obtained_kd':  # trigger: kal_plan.btn_pl_ok_add_poz_click
            base_str = f"""{self.fio} отметил, что получено КД на позицию В статусе: {self.state_poz!r}"""
            form_dict = self.base_dict
            pre_basement = f"""ТОП необходимо разработать ТД, МК, РС \nссылка на папку: 
                {path_to_proj_NPPY_c(self.data_poz.dict_tables['пл_оуп']['№проекта'], self.data_poz.dict_tables['пл_оуп']['№ERP'])}
            ссылка на КД: 
                {self.data_poz.dict_tables['пл_ко']['Ссылка_КД']}"""  # вывод ссылка на папку ()#вывод ссылка на КД

        if type_msg == 'obtained_kod_res':  # trigger: kal_plan.btn_pl_ok_add_poz_click
            base_str = f"""{self.fio} указал пл_топ.Спецификация_код_ЕРП на позицию"""
            form_dict = self.base_dict
            pre_basement = f"""Специалисту ФЭО необходимо согласовать ресурсную {self.data_poz.dict_tables['пл_топ']['Спецификация_код_ЕРП']}"""

        if type_msg == 'state_valid_kod_res_one':  # trigger: reiting.check_and_calc_plan_kpl
            base_str = f"""Ресурсная {self.data_poz.dict_tables['пл_топ']['Спецификация_код_ЕРП']} 
                {self.data_poz.dict_tables['пл_топ']['Спецификация_ЕРП']} переведена в статус `Действует`"""
            form_dict = self.base_dict
            pre_basement = f"""Нужно к номенклатуре "{self.data_poz.dict_tables['пл_оуп']['Номенклатура_ЕРП']}" установить ресурсную и
                "{self.data_poz.dict_tables['пл_топ']['Спецификация_ЕРП']}"\nпо ЗП осталось :{self.additional_str}"""

        if type_msg == 'state_valid_kod_res_one_wo_py':  # trigger: reiting.check_and_calc_plan_kpl
            base_str = f"""Ресурсная {self.data_poz.dict_tables['пл_топ']['Спецификация_код_ЕРП']} 
                {self.data_poz.dict_tables['пл_топ']['Спецификация_ЕРП']} переведена в статус `Действует`"""
            form_dict = self.base_dict
            pre_basement = f"""Нужно к номенклатуре "{self.data_poz.dict_tables['пл_оуп']['Номенклатура_ЕРП']}" установить ресурсную и
                "{self.data_poz.dict_tables['пл_топ']['Спецификация_ЕРП']}"\nзаказ на производство к позиции [B]НЕ УСТАНОВЛЕН[/B], необходимо установить в пл_оуп."""

        if type_msg == 'state_valid_kod_res_all':  # trigger: reiting.check_and_calc_plan_kpl
            base_str = f"""Ресурсная {self.data_poz.dict_tables['пл_топ']['Спецификация_код_ЕРП']} 
{self.data_poz.dict_tables['пл_топ']['Спецификация_ЕРП']} переведена в статус `Действует`"""
            form_dict = self.base_dict
            pre_basement = f"""Нужно к номенклатуре "{self.data_poz.dict_tables['пл_оуп']['Номенклатура_ЕРП']}" установить ресурсную и
"{self.data_poz.dict_tables['пл_топ']['Спецификация_ЕРП']}"\n проверить ЗП и выставить статус "К производству")"""

        if type_msg == 'state_valid_kod_res_recalc':  # trigger: reiting.check_and_calc_plan_kpl
            base_str = f"""Ресурсная {self.data_poz.dict_tables['пл_топ']['Спецификация_код_ЕРП']} 
{self.data_poz.dict_tables['пл_топ']['Спецификация_ЕРП']} переведена в статус `Действует`"""
            form_dict = self.base_dict
            pre_basement = f"""Технологу необходимо пересчитать нормы, специалисту ПДО сроки"""

        if type_msg == 'state_poz_for_production':  # trigger: reiting.check_and_calc_plan_kpl
            base_str = f"""В ЗП выставлен статус "К производству" """
            form_dict = self.base_dict
            pre_basement = f"""Специалисту ПДО нужно создать этапы"""

        if type_msg == 'check_etaps':  # trigger:
            base_str = f"""Этапы созданы."""
            form_dict = self.base_dict
            pre_basement = f"""Ответственным по этапам проверить наличие материалов"""

        if type_msg == 'fix_name_res':
            base_str = f"""{self.additional_str}"""
            form_dict = self.base_dict

        if pre_basement:
            basement_msg = f'{pre_basement}\n{self.basement_msg}'
        else:
            basement_msg = self.basement_msg
        return base_str, form_dict, basement_msg


class Materials_erp_arm():
    shabl = ['Код', 'Количество', 'Этап']

    @classmethod
    def check_hat(cls, tbl):

        for name in cls.shabl:
            if name not in tbl[0]:
                print(f'{name} not found in tbl')
                return False
        return True

    @staticmethod
    def get_hat_res(kod: str):
        kod = kod.replace('\n', '').strip()
        m = ERP.OrdersComposit()
        res = m.get_response(doc_name="Catalog_РесурсныеСпецификации",
                             wet_filtr=f"?$filter=Code eq '{kod}' &$select=ИдентификаторВерсииДанных,Статус,Description")
        if res == []:
            CQT.msgbox(f'{kod} ресурсная не найдена в ЕРП')
            return dict()
        ident = res[0]['ИдентификаторВерсииДанных']  # TODO add to the db res
        status = res[0]['Статус']
        if status != 'Действует':
            print(f"status != 'Действует'")
            return
        name = res[0]['Description']
        return {"name": name, "status": status, "ident": ident}

    def __init__(self, path, db_kpl=None, num_kpl=None, num_kod_res=None):
        self.err = False
        self.tbl_data = None
        self.ident = None
        self.data = dict()
        if isinstance(path, str):
            if num_kpl == None:
                print(f'num_kpl == None')
                self.err = True
                return
            if F.sep() in path:  # ================================FROM TXT
                # =============== OFF========================
                data_set = F.open_file_c(path, True)
                tbl = [_.split('\t') for _ in data_set]
                if not self.check_hat(tbl):
                    print('ERROR FILE TYPE')
                    self.err = True
                    return
                if num_kod_res == None:
                    print('ERROR num_kod_res')
                    self.err = True
                    return
                new_dict = dict()
                tbl = F.list_of_lists_to_list_of_dicts(tbl)
                for item in tbl:
                    etap = item['Этап']
                    kod = item['Код']
                    val = F.valm(item['Количество'])
                    if etap not in new_dict:
                        new_dict[etap] = dict()
                    if kod not in new_dict[etap]:
                        new_dict[etap][kod] = {'Количество': 0}
                    new_dict[etap][kod]['Количество'] += val
                self.data = new_dict
                self.date_ver = F.now()
                self.num_kpl = num_kpl
                self.s_num = None
                self.active = 0
                self.user = F.user_full_namre()
                self.primech = ''

                hat = Materials_erp_arm.get_hat_res(num_kod_res)
                self.ident = hat['ident']
            else:  # ================================FROM 1C
                m = ERP.OrdersComposit()
                kod = path.replace('\n', '').strip()
                new_dict = dict()
                res = m.get_response(doc_name="Catalog_РесурсныеСпецификации",
                                     wet_filtr=f"?$filter=Code eq '{kod}' &$select=ИдентификаторВерсииДанных,Статус,Description,"
                                               f"МатериалыИУслуги/КоличествоУпаковок,МатериалыИУслуги/Номенклатура_Key,МатериалыИУслуги/Этап_Key")
                ident = res[0]['ИдентификаторВерсииДанных']  # TODO add to the db res
                status = res[0]['Статус']
                if status != 'Действует':
                    print(f"status != 'Действует'")
                    self.err = True
                    return
                name = res[0]['Description']
                data = dict()
                for item in res[0]['МатериалыИУслуги']:
                    val = item['КоличествоУпаковок']
                    etap = 'err'
                    data_etap = m.get_etap_ref(item['Этап_Key'])
                    if data_etap != None and data_etap != []:
                        etap = data_etap['Description']
                    kod = item['Номенклатура_Key']
                    if etap not in new_dict:
                        new_dict[etap] = dict()
                    if kod not in new_dict[etap]:
                        new_dict[etap][kod] = {'Количество': 0}
                    new_dict[etap][kod]['Количество'] += val
                self.data = new_dict
                self.date_ver = F.now()
                self.num_kpl = num_kpl
                self.s_num = None
                self.active = 0
                self.user = F.user_full_namre()
                self.primech = ''
                self.ident = ident

        else:  # ================================FROM DB

            if db_kpl == None:
                print(f'ERR db_kpl --- NONE')
                return

            self.s_num = path

            if path == 0:
                if num_kpl == None:
                    print(f'num_kpl == None')
                    self.err = True
                    return
                self.s_num = path
                self.data = dict()
                self.num_kpl = num_kpl

                return
            dict_res = self.load_db(path, db_kpl)
            self.data = dict_res['data']
            self.date_ver = dict_res['date_version']
            self.num_kpl = dict_res['num_kpl']
            self.active = dict_res['active']
            self.user = dict_res['user']

            self.primech = dict_res['primech']
            self.ident = dict_res['ИдентификаторВерсииРесурсной']
        self.get_table_form_from_data()
        # self.check_make_zero_res(db_kpl) = OFF

    def add_order(self, order):
        for etap in order.data.keys():
            if etap not in self.data:
                self.data[etap] = dict()
            for kod in order.data[etap].keys():
                if kod not in self.data[etap]:
                    self.data[etap][kod] = {'Количество': 0}
                self.data[etap][kod]['Количество'] += order.data[etap][kod]

    def in_db(self, db_kpl):
        rez = CSQ.custom_request_c(db_kpl, f"""SELECT s_num, 
        ИдентификаторВерсииРесурсной FROM versions_res_mat WHERE ИдентификаторВерсииРесурсной = '{self.ident}';""",
                                   rez_dict=True)
        if len(rez) > 0:
            return True
        return False

    def check_make_zero_res(self, db_kpl):
        rez = CSQ.custom_request_c(db_kpl, f"""SELECT s_num, num_kpl FROM versions_res_mat WHERE s_num = 0;""",
                                   rez_dict=True)
        if len(rez) > 0:
            return
        bin_file = F.to_binary_pickle(dict())
        packed = F.pack_byte_file(bin_file)
        tmp_list = [0, '2020-01-01 13:05:56', packed, 'user', 'ident']
        CSQ.custom_request_c(db_kpl, f"""INSERT INTO versions_res_mat 
                 (num_kpl,date_version,data,user,ИдентификаторВерсииРесурсной) 
                                      VALUES (?,?,?,?,?) """, list_of_lists_c=[tmp_list])

    def delete(self, db_kpl):
        if self.s_num == None:
            CQT.msgbox(f'Materials_erp_arm.dele  -  obj not loaded')
        CSQ.custom_request_c(db_kpl, f"DELETE FROM versions_res_mat WHERE s_num = {self.s_num};")

    def compare_with(self, right_res) -> Compare_res:
        rez = dict()
        for item_r in right_res.data:
            if item_r not in rez:
                rez[item_r] = dict()
            for mat in right_res.data[item_r]:
                if mat not in rez[item_r]:
                    rez[item_r][mat] = {'Левая рес': 0, 'Правая рес': 0, 'Разница': 0}
                rez[item_r][mat]['Правая рес'] += right_res.data[item_r][mat]['Количество']
        for item_l in self.data:
            if item_l not in rez:
                rez[item_l] = dict()
            for mat in self.data[item_l]:
                if mat not in rez[item_l]:
                    rez[item_l][mat] = {'Левая рес': 0, 'Правая рес': 0, 'Разница': 0}
                rez[item_l][mat]['Левая рес'] += self.data[item_l][mat]['Количество']
        rez_tbl = []
        for etap in rez:
            for mat in rez[etap]:
                if rez[etap][mat]['Правая рес'] != rez[etap][mat]['Левая рес']:
                    rez_tbl.append({'Этап': etap, 'Код': mat,
                                    'Количество': rez[etap][mat]['Правая рес'] - rez[etap][mat]['Левая рес']})

        obj_docs = Compare_res(rez_tbl, self, right_res)
        return obj_docs

    def get_table_form_from_data(self):
        rez = []
        for etap in self.data:
            for kod in self.data[etap]:
                rez.append({'Код': kod, 'Этап': etap, 'Количество': self.data[etap][kod]})
        self.data_tbl = rez

    def make_tbl(self, dict_nomen):
        rez = []
        for etap in self.data.keys():
            item = self.data[etap]
            for kod_ref in item:
                nomen = 'Не найдена в БД'
                if kod_ref in dict_nomen:
                    kod = dict_nomen[kod_ref]['Код']
                    if dict_nomen[kod_ref]['На_удаление'] == 1:
                        nomen = 'На_удаление'
                    else:
                        nomen = dict_nomen[kod_ref]['Наименование']
                rez.append({'Этап': etap, 'Код': kod, 'Наименование': nomen, 'Количество': item[kod_ref]['Количество']})
        self.tbl_data = rez

    @staticmethod
    def load_db(s_num, db_kpl):
        dict_res = CSQ.custom_request_c(db_kpl, f"""SELECT * FROM versions_res_mat WHERE s_num = {s_num}""",
                                        rez_dict=True, one=True)
        dict_res['data'] = F.from_binary_pickle(F.unpack_byte_file(dict_res['data']))
        return dict_res

    def add_db(self, db_kpl):
        bin_file = F.to_binary_pickle(self.data)
        packed = F.pack_byte_file(bin_file)
        tmp_list = [self.num_kpl, self.date_ver, packed, self.user, self.ident]
        CSQ.custom_request_c(db_kpl, f"""INSERT INTO versions_res_mat 
         (num_kpl, date_version,data,user,ИдентификаторВерсииРесурсной) 
                              VALUES ({CSQ.questions_for_mask(tmp_list)}) """, list_of_lists_c=[tmp_list])
        dict_s_num = CSQ.custom_request_c(db_kpl, f"""SELECT s_num, num_kpl FROM 
         versions_res_mat WHERE date_version = '{self.date_ver}' AND num_kpl = {self.num_kpl};""", rez_dict=True,
                                          one=True)
        self.s_num = dict_s_num['s_num']


class Zakaz_postavshiky:
    db = CFG.Config.project.db_kplan

    def __init__(self, num_erp: str, year: int):
        self.db = Zakaz_postavshiky.db
        self.s_num = None
        self.num_erp = None
        self.year = None
        self.Ref_Key = None
        row = CSQ.custom_request_c(self.db,
                                   f"""SELECT * FROM зп_абстракт WHERE num_erp = "{num_erp}" and year = {year};""",
                                   rez_dict=True, one=True)
        if row == None or row == False:
            return
        for key in row.keys():
            exec(f'self.{str(key).replace(".", "_")} = row[key]')

    @classmethod
    def add_new_zp(cls, Ref_Key: str, num_erp: str, date: datetime.datetime):
        year = date.year
        trying_row = CSQ.custom_request_c(cls.db, f"""SELECT * FROM зп_абстракт WHERE Ref_Key = "{Ref_Key}";""",
                                          rez_dict=True, one=True)
        if trying_row:
            pass
        else:
            rez = CSQ.custom_request_c(cls.db,
                                       f"""INSERT INTO зп_абстракт (num_erp, year, Ref_Key) VALUES (?, ?, ?);""",
                                       list_of_lists_c=[[num_erp, year, Ref_Key]])
        return cls(num_erp, year)


class Zp_kpl:
    db = CFG.Config.project.db_kplan

    def __init__(self, parent_self):
        self.parent_self = parent_self
        self.db = Zp_kpl.db

    def get_custom_compliance_etaps(self, num_kpl: int, DICT_GROUP_VID_RAB_FOR_PLAN: dict = None):

        data = CSQ.custom_request_c(self.db, f"""SELECT 
                    зп_абстракт.s_num,
                зп_абстракт.custom_compliance_etaps as compliance_blob
                 FROM сопост_кпл_зп 
                 INNER JOIN 
                 зп_абстракт ON зп_абстракт.s_num = сопост_кпл_зп.zp_num,   
                 plan on plan.Пномер = сопост_кпл_зп.kpl_num 
                 WHERE сопост_кпл_зп.kpl_num = {num_kpl} and plan.poki = {CFG.Config.place.poki};""", rez_dict=True)
        result = []
        for item in data:
            if item['compliance_blob']:
                item['custom_compliance_etaps'] = F.from_binary_pickle(item['compliance_blob'])
                if item['custom_compliance_etaps']:

                    if DICT_GROUP_VID_RAB_FOR_PLAN:
                        for mat, etap in item['custom_compliance_etaps'].items():
                            if etap not in DICT_GROUP_VID_RAB_FOR_PLAN:
                                self.set_custom_compliance_etaps(item['s_num'], mat, None)
                    result.append({'s_num': item['s_num'], 'custom_compliance_etaps': item['custom_compliance_etaps']})
        data = F.deploy_dict_c(result, 's_num')
        return data

    def set_custom_compliance_etaps(self, s_num_зп_абстракт: int, cod_mat: str, name_etap_kpl: str | None):
        data = CSQ.custom_request_c(self.db, f"""SELECT 
                        s_num,    
                        custom_compliance_etaps as compliance_blob
                         FROM зп_абстракт 

                         WHERE s_num = {s_num_зп_абстракт};""",
                                    rez_dict=True, one=True)
        data_obj = F.from_binary_pickle(data['compliance_blob'])
        if data_obj == None:
            data_obj = dict()
        if name_etap_kpl == None:
            data_obj.pop(cod_mat, None)
        else:
            data_obj[cod_mat] = name_etap_kpl
        data_blob = F.to_binary_pickle(data_obj)
        CSQ.custom_request_c(self.db, f"""UPDATE зп_абстракт SET custom_compliance_etaps
                        = ? WHERE s_num = {s_num_зп_абстракт};""", list_of_lists_c=[[data_blob]])

    def get_custom_ignore_maters(self, num_kpl: int):
        data = CSQ.custom_request_c(self.db, f"""SELECT 
                    зп_абстракт.s_num,
                зп_абстракт.custom_ignore_maters as ignore_blob
                 FROM сопост_кпл_зп 
                 INNER JOIN 
                 зп_абстракт ON зп_абстракт.s_num = сопост_кпл_зп.zp_num,   
                 plan on plan.Пномер = сопост_кпл_зп.kpl_num 
                 WHERE сопост_кпл_зп.kpl_num = {num_kpl} and plan.poki = {CFG.Config.place.poki};""", rez_dict=True)
        result = []
        for item in data:
            if item['ignore_blob']:
                item['custom_ignore_maters'] = F.from_binary_pickle(item['ignore_blob'])
                if item['custom_ignore_maters']:
                    result.append({'s_num': item['s_num'], 'custom_ignore_maters': item['custom_ignore_maters']})
        data = F.deploy_dict_c(result, 's_num')
        return data

    def set_custom_ignore_maters(self, s_num_зп_абстракт: int, cod_mat: str, num_kpl: int, delete=False):
        data = CSQ.custom_request_c(self.db, f"""SELECT 
                        s_num,    
                        custom_ignore_maters as ignore_blob
                         FROM зп_абстракт 

                         WHERE s_num = {s_num_зп_абстракт};""",
                                    rez_dict=True, one=True)
        data_obj = F.from_binary_pickle(data['ignore_blob'])
        if data_obj == None:
            data_obj = dict()

        if num_kpl not in data_obj:
            data_obj[num_kpl] = set()
        if delete:
            data_obj[num_kpl].discard(cod_mat)
        else:
            data_obj[num_kpl].add(cod_mat)

        data_blob = F.to_binary_pickle(data_obj)
        CSQ.custom_request_c(self.db, f"""UPDATE зп_абстракт SET custom_ignore_maters
                        = ? WHERE s_num = {s_num_зп_абстракт};""", list_of_lists_c=[[data_blob]])

    def get_list_refs(self, num_kpl: int):
        return CSQ.custom_request_c(self.db, f"""SELECT 
        зп_абстракт.Ref_Key as Ref_Key
         FROM сопост_кпл_зп 
         INNER JOIN зп_абстракт ON зп_абстракт.s_num = сопост_кпл_зп.zp_num   
         INNER JOIN plan on plan.Пномер = сопост_кпл_зп.kpl_num 
         WHERE сопост_кпл_зп.kpl_num = {num_kpl} and plan.poki = {CFG.Config.place.poki};""", one_column=True,
                                    hat_c=False)

    def del_compliance(self, s_num: int):
        rez = CSQ.custom_request_c(self.db, f"""DELETE FROM сопост_кпл_зп WHERE s_num = {s_num};""")
        return rez

    def add_compliance(self, num_kpl: int, list_nums_zp: [Zakaz_postavshiky]):
        if len(list_nums_zp) == 0:
            return True
        list_to_add = []
        for zp in list_nums_zp:
            list_to_add.append(zp.s_num)

        old_list = CSQ.custom_request_c(self.db, f"""SELECT kpl_num FROM сопост_кпл_зп WHERE kpl_num = {num_kpl};""",
                                        hat_c=False, one_column=True)
        delta = list(set(list_to_add) - set(old_list))

        list_to_add = []
        for zp in delta:
            list_to_add.append([num_kpl, zp])
        rez = True
        if len(list_to_add):
            rez = CSQ.custom_request_c(self.db, f"""INSERT INTO сопост_кпл_зп (kpl_num, zp_num) VALUES (?, ?)""",
                                       list_of_lists_c=list_to_add)
        return rez

    def get_all(self):
        return CSQ.custom_request_c(self.db, f"""SELECT 
        сопост_кпл_зп.s_num as s_num, 
        сопост_кпл_зп.kpl_num as КПЛ, 
        зп_абстракт.num_erp as "Номер ЗП", 
        зп_абстракт.year as Год , 
        зп_абстракт.Ref_Key as Ref_Key
         FROM сопост_кпл_зп 
         INNER JOIN 
         зп_абстракт ON зп_абстракт.s_num = сопост_кпл_зп.zp_num,
         plan on plan.Пномер = сопост_кпл_зп.kpl_num
         WHERE plan.poki = {CFG.Config.place.poki} """)

    def get_by_kpl(self, kpl: int):
        return CSQ.custom_request_c(self.db, f"""SELECT 
        сопост_кпл_зп.s_num as s_num, 
        зп_абстракт.s_num as s_num_zp, 
        сопост_кпл_зп.kpl_num as КПЛ, 
        зп_абстракт.num_erp as "Номер ЗП", 
        зп_абстракт.year as Год , 
        зп_абстракт.Ref_Key as Ref_Key_зп_абстракт
         FROM сопост_кпл_зп 
         INNER JOIN 
         зп_абстракт ON зп_абстракт.s_num = сопост_кпл_зп.zp_num,
         plan on plan.Пномер = сопост_кпл_зп.kpl_num
         WHERE plan.poki = {CFG.Config.place.poki} and сопост_кпл_зп.kpl_num = {kpl} """)


class Plans_custom_weekends():
    def __init__(self, list_snum_kplan: list[int]):
        db_kplan = CFG.Config.project.db_kplan
        dict_weekends = CSQ.custom_request_c(db_kplan, f"""SELECT Пномер, fact_jurnal_blolb_weekends FROM plan 
                                WHERE Пномер IN ({CSQ.prepare_list_to_tuple(list_snum_kplan)});""",
                                             rez_dict=True)
        self.dict_plans: dict[int, Plan_custom_weekends] = dict()
        for it in dict_weekends:
            self.dict_plans[it["Пномер"]] = Plan_custom_weekends(it["Пномер"], it['fact_jurnal_blolb_weekends'])

    def __repr__(self):
        return f"<Plans_custom_weekends: {len(self.dict_plans)} plans>"


class Plan_custom_weekends():
    db_kplan = CFG.Config.project.db_kplan
    current_pnom_kplan_select: int = None
    current_dict_weekends: dict[datetime.datetime, int] | None = None

    def __init__(self, snum_kplan: int, blob_data='None'):
        Plan_custom_weekends.current_pnom_kplan_select = snum_kplan
        self._get_dict_weekends(blob_data)

    def __repr__(self):
        plan_num = Plan_custom_weekends.current_pnom_kplan_select
        weekends_count = len(
            Plan_custom_weekends.current_dict_weekends) if Plan_custom_weekends.current_dict_weekends else 0
        return f"<Plan_custom_weekends {plan_num}: {weekends_count} weekends>"

    def is_weekend(self, day: datetime.datetime):
        if day not in Plan_custom_weekends.current_dict_weekends:
            return None
        if Plan_custom_weekends.current_dict_weekends[day] == 1:
            return True
        else:
            return False

    def _get_dict_weekends(self, blob_data='None') -> dict:
        if blob_data == 'None':
            blob_data = CSQ.custom_request_c(self.db_kplan, f"""SELECT fact_jurnal_blolb_weekends FROM plan 
                            WHERE Пномер = {Plan_custom_weekends.current_pnom_kplan_select}""", one_column=True,
                                             one=True, hat_c=False)
            if blob_data == False:  # 11.11.25
                raise ConnectionError(f'Ошибка получения данных _get_dict_weekends')
                return

        if blob_data is None or blob_data == '' or blob_data == b'':
            dict_weekends = dict()
        else:
            dict_weekends = F.from_binary_pickle(blob_data)
            if dict_weekends == None:
                dict_weekends = dict()

        rez_dict_weekends = dict()
        for k, v in dict_weekends.items():
            if isinstance(k, datetime.datetime):
                rez_dict_weekends[k] = v
            else:
                rez_dict_weekends[F.dateStrToStr(k, format_out='')] = v
        Plan_custom_weekends.current_dict_weekends = rez_dict_weekends

    def get_list_weekends(self) -> list:
        list_days_oform = [F.datetostr(_, "%Y-%m-%d") for _ in Plan_custom_weekends.current_dict_weekends]
        list_days_oform.sort()
        list_days_oform.insert(0, 'Не рабочие дни')
        return list_days_oform

    def del_days(self, set_days: {datetime.datetime}):
        for day in set_days:
            Plan_custom_weekends.current_dict_weekends.pop(day, None)
        self._save()

    def add_days(self, set_days: {datetime.datetime}):
        for day in set_days:
            Plan_custom_weekends.current_dict_weekends[day] = 1
        self._save()

    def _save(self):
        CSQ.custom_request_c(
            self.db_kplan,
            f"""UPDATE plan SET fact_jurnal_blolb_weekends = ? WHERE Пномер = ?""", list_of_lists_c=[
                [F.to_binary_pickle(Plan_custom_weekends.current_dict_weekends),
                 Plan_custom_weekends.current_pnom_kplan_select]])


class DocumentedVariables():
    def __init__(self, сontext: str):
        self.сontext = сontext
        data = CSQ.custom_request_c(CFG.Config.project.db_dse, f"""SELECT 
               "ПараметрыФормул"."Наименование", 
               "ПараметрыФормул"."Подгруппа", 
               "ПараметрыФормул"."БуквенноеОбозначение" , 
               "ЕдиницыИзмерения"."Наименование" as "ЕдиницаИзмерения", 
               "ПараметрыФормул"."Мин", 
               "ПараметрыФормул"."Макс", 
               "ПараметрыФормул"."Default_val", 
               "ПараметрыФормул"."ТипДанных", 
               "ПараметрыФормул"."КоличествоРазрядов", 
               "ПараметрыФормул"."Описание", 
               "ПараметрыФормул"."Видимый",
               "ПараметрыФормул"."Этап",
               "molding_order_stages"."emoji" as emoji,
               "ПараметрыФормул"."editable",
               "ПараметрыФормул"."allowedNullAndEmpty" as "РазрешенНульИПусто"
               FROM "ПараметрыФормул" 
               LEFT JOIN "ЕдиницыИзмерения" ON "ЕдиницыИзмерения"."refKey" =  "ПараметрыФормул"."ЕдиницаИзмерения" 
               LEFT JOIN molding_order_stages ON molding_order_stages.s_num =  "ПараметрыФормул"."Этап"  
               WHERE "ПараметрыФормул"."Контекст" = '{сontext}' and "ПараметрыФормул".disabled = 0 order by orderf;""",
                                    rez_dict=True)
        self.dict_vars = {_['Наименование']: DocumentedVariable(_) for _ in data}

    def __repr__(self):
        return f'cls DocumentedVariables, сontext: "{self.сontext}": {len(self.dict_vars)} items'

    def apply_alias_list(self, list_resp):
        dict_alias = {k: v.БуквенноеОбозначение for k, v in self.dict_vars.items()}
        if list_resp == []:
            return list_resp
        result = copy.deepcopy(list_resp)
        if isinstance(result[0], dict):
            for i in range(len(result)):
                new_dict = dict()
                for k, v in result[i].items():
                    if k in dict_alias:
                        new_dict[dict_alias[k]] = v
                    else:
                        # print(f'CMS.apply_alias_list err not found alias for {k}')
                        new_dict[k] = v
                result[i] = new_dict
        else:
            for i in range(len(result)):
                for j in range(len(result[i])):
                    fl_found = False
                    if result[i][j] in dict_alias:
                        result[i][j] = dict_alias[result[i][j]]
                        fl_found = True
                    if not fl_found:
                        print(f'CMS.apply_alias_list err not found alias for {result[i][j]}')
        return result

    def get_name_by_alias(self, alias):
        for name, data in self.dict_vars.items():
            if data.БуквенноеОбозначение == alias:
                return name


class DocumentedVariable():
    def __init__(self, row: dict):
        self.Наименование: str = None
        self.Подгруппа: str = None
        self.БуквенноеОбозначение: str = None
        self.ЕдиницаИзмерения: str | None = None
        self.Мин: float | int | None = None
        self.Макс: float | int | None = None
        self.Default_val: float | str | int = None
        self.ТипДанных: str | type = None
        self.КоличествоРазрядов: int | None = None
        self.Описание: str | None = None
        self.Видимый: int | None = None
        self.Этап: int | None = None
        self.editable: int | None = None
        self.РазрешенНульИПусто: int | None = None
        self.emoji: str | None = ''
        for key in row.keys():
            exec(f'self.{str(key).replace(".", "_")} = row[key]')
        self.is_numeric = False
        if self.ТипДанных in ('int', 'float'):
            self.is_numeric = True
        self.ТипДанных = eval(self.ТипДанных)
        self.БуквенноеОбозначение = self.БуквенноеОбозначение.replace(r'\n', '\n')

    def __repr__(self):
        return f'cls DocumentedVariable, "{self.БуквенноеОбозначение}: {self.ТипДанных}", '


class ResOper():
    def __init__(self, parent: ResDse, wet_data_row: dict):
        self.parent: ResDse = parent
        self.Этап: str | None = None
        self.Опер_наименование: str | None = None
        self.Опер_код: str | None = None
        self.Опер_вспомогательная: bool | None = None
        self.Опер_номер: str | None = None
        self.Опер_РЦ_наименование: str | None = None
        self.Опер_РЦ_код: str | None = None
        self.Опер_наименование_подразделения: str | None = None
        self.Опер_оборудование_наименование: str | None = None
        self.Опер_оборудование_код: str | None = None
        self.Опер_Тпз: float | None = None
        self.Опер_Тшт: float | None = None
        self.Опер_Тшт_ед: float | None = None
        self.Опер_профессия_наименование: str | None = None
        self.Опер_профессия_код: str | None = None
        self.Опер_КР: int | None = None
        self.Опер_КОИД: int | None = None
        self.Опер_документы: list | None = None
        self.Опер_инстумент: list | None = None
        self.Опер_оснастка: list | None = None
        self.Материалы: list | None = None
        self.Переходы: list | None = None
        for key in wet_data_row.keys():
            if key not in ('Освоено,шт.', 'Закрыто,шт.'):
                exec(f'self.{str(key).replace(".", "_").replace(" ", "")} = wet_data_row[key]')

        self.Освоено: int = wet_data_row.get('Освоено,шт.', 0)
        self.Закрыто: int = wet_data_row.get('Закрыто,шт.', 0)

    def __str__(self):
        return f'{self.Опер_номер}, {self.Опер_код} {self.Опер_наименование} - ({self.Опер_Тпз},{self.Опер_Тшт}) на {self.parent.parent.count} изд. '


class ResDse():
    _emo_dir = CEMOJ.EmojiMain.ОборудованиеИнструменты.conveyor.symbol
    _emo_det = CEMOJ.EmojiMain.ОборудованиеИнструменты.machine.symbol
    _emo_pki = CEMOJ.EmojiMain.ОперацииПроизводства.purchased.symbol

    def __init__(self, parent: ResSpec, wet_data_row: dict):
        self.parent: ResSpec = parent
        self.Номерпп: int | None = None
        self.Наименование: str | None = None
        self.Номенклатурный_номер: str | None = None
        self.Код_ERP: str | None = None

        self.Количество: int | None = None
        self.Количество_ед: int | None = None
        self.Уровень: int | None = None
        self.is_dir: bool | None = None
        self.Параметрика: dict | None = None
        self.Документы: list | None = None
        self.ПКИ: bool | None = None
        self.Мат_кд: str | None = None
        self.Ссылка: str | None = None
        self.Прим: str | None = None
        self.dreva_kod: str | None = None
        self.Способы_получения_материала: str | None = None
        self.кол_во_инф: dict | None = None

        if 'Код ERP' in wet_data_row:
            if wet_data_row['Код ERP'] == '':
                self.Код_ERP = wet_data_row['Код_ERP']
            else:
                self.Код_ERP = wet_data_row['Код ERP']
        else:
            self.Код_ERP = ''

        self.Операции = [ResOper(self, _) for _ in wet_data_row['Операции']]
        for key in wet_data_row.keys():
            if key not in ('Операции', 'Код_ERP', 'Код ERP',):
                exec(f'self.{str(key).replace(".", "_").replace(" ", "")} = wet_data_row[key]')

        self.Номерпп = int(self.Номерпп)

        if self.ПКИ is not None:
            if F.is_bool(self.ПКИ):
                self.ПКИ = F.boolm(self.ПКИ)

    @property
    def full_name(self) -> str:
        return f'{self.Наименование} {self.Номенклатурный_номер}'

    @property
    def emoj_item(self) -> str:
        return self._emo_pki if self.ПКИ else self._emo_dir if self.is_dir else self._emo_det

    def get_oper(self, num: str) -> ResOper:
        for it in self.Операции:
            if it.Опер_номер == num:
                return it

    
    def __str__(self):
        return f'N {self.Номерпп}, {self.Наименование} {self.Номенклатурный_номер} - {self.Количество} шт.'

class ResSpecs():
    def __init__(self,list_nums:list|set|tuple):
        self._list_nums:list[int] = list(list_nums) if isinstance(list_nums, (set, tuple)) else list_nums
        self.dict_res:[int,ResSpec]=dict()
        self.DICT_PROF_BY_COD: dict[dict] = dict()
        self.calc_dict_prof_by_cod()
        suc, msg = self.load_data()
        if not suc:
            raise Exception(msg)
    
    def calc_dict_prof_by_cod(self):
        if DPACKS.DATA_MK_PACK is not None:
            self.DICT_PROF_BY_COD = DPACKS.DATA_RS_PACK.DICT_PROF_BY_CODE
            return
        self.DICT_PROF_BY_COD: dict[dict] = F.deploy_dict_c(
            CSQ.custom_request_c(CFG.Config.project.db_users,
                                 """SELECT *
                                    FROM professions
                                             LEFT JOIN vid_rab_po_dolg
                                                       ON professions.вид_работ = vid_rab_po_dolg.Вид_работ""",
                                 rez_dict=True),
            'код')
    
    def load_data(self)->tuple[bool,str]:
        
        self.dict_res = dict()
        suc, dict_res = self._load_datas()
        if not suc:
            return False, dict_res
        mks_o = self._load_mk_os()
        for id_mk, wet_data in dict_res.items():
            mk_o = mks_o.marshrut_cards_dict[id_mk]
            res_o = ResSpec(wet_data=wet_data, mk_o=mk_o,DICT_PROF_BY_COD = self.DICT_PROF_BY_COD)
            self.dict_res[res_o.mk.Пномер] = res_o
        return True, ''
    
    @staticmethod
    def _calc_dict_etaps()->dict:
        etaps = CSQ.custom_request_c(CFG_prj.db_users,
                                     f"""SELECT etaps.name as etaps_name, rab_c."Код" , rab_c."Имя" FROM rab_c 
                        INNER JOIN etaps ON 
                        etaps.s_num = rab_c.etaps_num 
                        WHERE rab_c.poki = {CFG.Config.place.poki}""",
                                     attach_dbs=CFG_prj.db_naryad, rez_dict=True)
        dict_etaps = F.deploy_dict_c(etaps, 'Код')
        return dict_etaps

    def _load_mk_os(self)->Marshrut_cards_list:
        mks_o =Marshrut_cards_list(self._list_nums,False)
        return mks_o

    def _load_datas(self)->tuple[bool,dict[int,list]|str]:

        db_users = CFG_prj.db_users
        poki = CFG.Config.place.poki
        db_naryad = CFG_prj.db_naryad
        db_resxml = CFG_prj.db_resxml

        rez_dict = dict()
        if DPACKS.DATA_RS_PACK is not None:
            dict_etaps = DPACKS.DATA_RS_PACK.DICT_ETAPS_RC_BY_CODE
        else:
            dict_etaps = self._calc_dict_etaps()
        list_nars = CSQ.custom_request_c(db_naryad, f"""SELECT "Номер_мк", "ФИО", "ФИО2", "Фвремя", "Фвремя2", 
       "ДСЕ_ID", "Операции", "Опер_колво"
            FROM naryad WHERE "Номер_мк" in ({CSQ.prepare_list_to_tuple(self._list_nums)})
                            and "Внеплан" = {CFG.Config.place.КодыНарядов.Плановая};""",
                                         rez_dict=True)
        dict_naryads = F.grouping_list_dicts(list_nars,'Номер_мк')
        bin_data_list = CSQ.custom_request_c(db_resxml,
                                    f"""SELECT "Номер_мк", data FROM res 
                                                        WHERE "Номер_мк" in 
                                        ({CSQ.prepare_list_to_tuple(self._list_nums)});""",
                                    rez_dict=True
                                    )
        for data_row in bin_data_list:
            bin_data = data_row['data']
            nom_mk = data_row['Номер_мк']

            if F.is_empty_blob(bin_data):

                return False , f'Нет данных для МК {nom_mk}'
            rez_spis = F.from_binary_pickle(bin_data)


            res = add_to_res_detail_counts(rez_spis)
            res = _update_name_rc_and_etaps(res, dict_etaps=dict_etaps)
            if nom_mk in dict_naryads:
                res = fix_mastered_count(res, nom_mk,
                                         list_nars=dict_naryads[nom_mk])
            rez_dict[nom_mk] = res
        return True, rez_dict


class ResSpec():
    def __init__(self, num_mk: int | None = None, wet_data=None, mk_o: Marshrut_cards = None,DICT_PROF_BY_COD=None):
        if num_mk == wet_data == mk_o == None:
            raise ValueError(f'Не указан номер МК')

        if wet_data:
            self._wet_data = wet_data
        else:
            self._wet_data = load_res(num_mk, db_resxml=CFG.Config.project.db_resxml)
        self.DICT_PROF_BY_COD: dict[dict] = DICT_PROF_BY_COD
        if self.DICT_PROF_BY_COD is None:
            if DPACKS.DATA_MK_PACK is not None:
                self.DICT_PROF_BY_COD = DPACKS.DATA_RS_PACK.DICT_PROF_BY_CODE
            else:
                self.DICT_PROF_BY_COD = F.deploy_dict_c(
                CSQ.custom_request_c(CFG.Config.project.db_users,
                                                             """SELECT * 
                                                            FROM professions LEFT JOIN vid_rab_po_dolg 
                                                            ON professions.вид_работ = vid_rab_po_dolg.Вид_работ""",
                                                             rez_dict=True),
                                        'код')
        self.data: list[ResDse] = [ResDse(self, _) for _ in self._wet_data]
        self.count = self.data[0].Количество
        if mk_o:
            self.mk: Marshrut_cards = mk_o
        else:
            self.mk: Marshrut_cards = Marshrut_cards(num_mk, CFG.Config.project.db_naryad,
                                                     CFG.Config.project.db_resxml,
                                                     False)
        for it in self.data:
            id = it.Номерпп - 1
            lvl = it.Уровень
            it.is_dir = False
            if id == len(self.data) - 1:
                break
            next_it = self.data[id + 1]
            if next_it.Уровень > lvl:
                it.is_dir = True

    def __repr__(self):
        return f'{self.count} шт. "{self.mk.Номенклатура}"'

    @property
    def res_wet(self)->list[dict]:
        """load_res"""
        return self._wet_data

    def get_vids_rab(self, key_ref=False,by_one_izd=True) -> dict:# на 1 изделие
        count= self.count
        if not by_one_izd:
            count = 1
        dict_res = dict()
        for dse in self.data:
            for oper in dse.Операции:
                if oper.Опер_профессия_код in self.DICT_PROF_BY_COD:
                    ref_Key_erp = self.DICT_PROF_BY_COD[oper.Опер_профессия_код]['ref_Key_erp']
                    if ref_Key_erp is None:
                        continue
                    if key_ref:
                        vid_rab = ref_Key_erp
                    else:
                        vid_rab = self.DICT_PROF_BY_COD[oper.Опер_профессия_код]['вид_работ']
                    if vid_rab not in dict_res:
                        dict_res[vid_rab] = 0
                    dict_res[vid_rab] += (
                            (oper.Опер_Тпз + oper.Опер_Тшт / oper.Опер_КОИД) / count)

        dict_res = {k: round(v, 3) for k, v in dict_res.items()}
        dict_res= F.sort_dict_by_key(dict_res, lambda x: x)
        return dict_res

    def compare_vids_rab(self, name_key: str, right: dict[str, float], left_name: str, right_name: str,
                         result_key_ref: bool = False, sensitivity: int = 2) -> list[dict]:
        """сравнивает два словаря и возвращает список различий, отсортированный по ключу"""
        left = self.get_vids_rab(key_ref=True)
        all_keys = sorted(set(left) | set(right))
        result = []
        for k in all_keys:
            l_val = left.get(k, 0)
            r_val = right.get(k, 0)
            if round(l_val, sensitivity) != round(r_val, sensitivity):
                key_val = k
                if result_key_ref:
                    key_val = k
                else:
                    key_val = self._ref_vid_rab_into_name(k)
                result.append({
                    name_key: key_val,
                    left_name: l_val,
                    right_name: r_val,
                })
        return result

    def _ref_vid_rab_into_name(self, ref):
        for kod, item in self.DICT_PROF_BY_COD.items():
            if item['ref_Key_erp'] == ref:
                return item['вид_работ']

    def find_erp_res(self, num_kpl: int = None) -> list[ResSpecERP]:
        if num_kpl is None:
            num_kpl = self.mk.НомКплан
        wet_req_text = f"""ВЫБРАТЬ
                РесурсныеСпецификации.Описание КАК Описание,
                РесурсныеСпецификации.Код КАК Код,
                ПРЕДСТАВЛЕНИЕ(УНИКАЛЬНЫЙИДЕНТИФИКАТОР(РесурсныеСпецификации.Ссылка)) КАК refKey,
                РесурсныеСпецификации.Наименование КАК Наименование,
                РесурсныеСпецификации.Статус КАК Статус,
                РесурсныеСпецификации.НачалоДействия КАК НачалоДействия,
                РесурсныеСпецификации.КонецДействия КАК КонецДействия
            ИЗ
                Справочник.РесурсныеСпецификации КАК РесурсныеСпецификации
            ГДЕ
                РесурсныеСпецификации.Статус <> ЗНАЧЕНИЕ(Перечисление.СтатусыСпецификаций.Закрыта)
                И РесурсныеСпецификации.ПометкаУдаления = ЛОЖЬ
                И РесурсныеСпецификации.НачалоДействия < ДАТАВРЕМЯ(2025, 10, 21, 0, 0, 0)
                И РесурсныеСпецификации.КонецДействия > ДАТАВРЕМЯ(2025, 10, 21, 0, 0, 0)
                И (ВЫРАЗИТЬ(РесурсныеСпецификации.Описание КАК СТРОКА(15))) = "Номер проекта: "
                                                ;"""
        key, data_rez = APIERP.get_wet_request(wet_req_text)
        if key != 200:
            print(f'find_erp_res Ошибка получения данных код ({key}) из ERP')

        res = []
        for item in data_rez['data']:
            if 'Номер КПЛ' in item['Описание']:
                dict_Описание = ResSpecERP.dict_description(item['Описание'])
                if 'Номер КПЛ' in dict_Описание:
                    kpl = dict_Описание['Номер КПЛ']
                    if F.is_numeric(kpl) and int(kpl) == self.mk.НомКплан:
                        res.append(ResSpecERP(item['refKey']))
        return res

    def get_dse(self, id: int) -> ResDse | None:
        for it in self.data:
            if it.Номерпп == id:
                return it


class TchResSpecERP():
    def __init__(self, name):
        self.name: str = name
        self.data: list[dict] | None = None


class TchNamesResSpecERP():
    ВозвратныеОтходы: TchResSpecERP = TchResSpecERP('ВозвратныеОтходы')
    МатериалыИУслуги: TchResSpecERP = TchResSpecERP('МатериалыИУслуги')
    Трудозатраты: TchResSpecERP = TchResSpecERP('Трудозатраты')
    СоответствиеСвойств: TchResSpecERP = TchResSpecERP('СоответствиеСвойств')
    ДополнительныеРеквизиты: TchResSpecERP = TchResSpecERP('ДополнительныеРеквизиты')
    ОтборПоСвойствам: TchResSpecERP = TchResSpecERP('ОтборПоСвойствам')
    ПромежуточныйВыпуск: TchResSpecERP = TchResSpecERP('ПромежуточныйВыпуск')
    ВыходныеИзделия: TchResSpecERP = TchResSpecERP('ВыходныеИзделия')


class ResSpecERP():
    def __init__(self, ref: str|None=None,code:str|None=None):
        if ref is None and code is None:
            raise Exception('Не указан ни ref ни code')
        mode = ''
        if ref is None:
            if code:
                where = f'РесурсныеСпецификации.Код = "{code}"'
                mode = 'code'
        else:
            where = f"РесурсныеСпецификации.Ссылка = &Ссылка"
            mode = 'res'
                
        if True:
            self.refKey: str | None = None
            self.Ссылка: str | None = None
            self.ВерсияДанных: str | None = None
            self.ПометкаУдаления: str | None = None
            self.Родитель: str | None = None
            self.ЭтоГруппа: str | None = None
            self.Код: str | None = None
            self.Наименование: str | None = None
            self.Статус: str | None = None
            self.НачалоДействия: str | None = None
            self.КонецДействия: str | None = None
            self.МинимальнаяПартияВыпуска: str | None = None
            self.МногоэтапныйПроизводственныйПроцесс: str | None = None
            self.ВыпускПроизвольнымиПорциями: str | None = None
            self.ТипПроизводственногоПроцесса: str | None = None
            self.СпособРаспределенияЗатратНаВыходныеИзделия: str | None = None
            self.Ответственный: str | None = None
            self.Описание: str | None = None
            self.ОптимальнаяПартияВыпуска: str | None = None
            self.ОграниченСрокПролеживанияВыходныхИзделий: str | None = None
            self.МаксимальныйСрокПролеживанияВыходныхИзделий: str | None = None
            self.ОптимальноеКоличествоПередачиМеждуЭтапами: str | None = None
            self.ПечатьМаршрутнойКарты: str | None = None
            self.ОсновноеИзделиеВидНоменклатуры: str | None = None
            self.ОсновноеИзделиеНоменклатура: str | None = None
            self.ОсновноеИзделиеХарактеристика: str | None = None
            self.ОсновноеИзделиеУпаковка: str | None = None
            self.ОсновноеИзделиеКоличествоУпаковок: str | None = None
            self.ОсновноеИзделиеЭтап: str | None = None
            self.Сделка: str | None = None
            self.ДопустимоеПревышениеОптимальнойПартииВыпуска: str | None = None
            self.ВариантНазначения: str | None = None
            # self.ВариантПодбораВДокументы: str | None = None
            self.ЕстьУточняемоеОсновноеИзделие: str | None = None
            self.ЕстьПараметризацияРесурсов: str | None = None
            self.ЕстьВложенныеСпецификации: str | None = None
            self.ЕстьРасчетВероятности: str | None = None
            self.ЕстьНекратныеНормативыВРЦ: str | None = None
            self.ОписаниеУточненияПрименения: str | None = None
            self.ОтветственноеПодразделение: str | None = None
            self.РазрешитьВыборДляИзделийПобочногоВыхода: str | None = None
            self.ИдентификаторВерсииДанных: str | None = None
            self.Предопределенный: str | None = None
            self.ИмяПредопределенныхДанных: str | None = None
            self.Представление: str | None = None
            self.ВозвратныеОтходы: str | None = None
            self.МатериалыИУслуги: str | None = None
            self.Трудозатраты: str | None = None
            self.СоответствиеСвойств: str | None = None
            self.ДополнительныеРеквизиты: str | None = None
            self.ОтборПоСвойствам: str | None = None
            self.ПромежуточныйВыпуск: str | None = None
            self.ВыходныеИзделия: str | None = None
        # РесурсныеСпецификации.ВариантПодбораВДокументы КАК ВариантПодбораВДокументы, deleted
        wet_req_text = f"""ВЫБРАТЬ
            ПРЕДСТАВЛЕНИЕ(УНИКАЛЬНЫЙИДЕНТИФИКАТОР(РесурсныеСпецификации.Ссылка)) КАК refKey,
            РесурсныеСпецификации.Ссылка КАК Ссылка,
            РесурсныеСпецификации.ВерсияДанных КАК ВерсияДанных,
            РесурсныеСпецификации.ПометкаУдаления КАК ПометкаУдаления,
            РесурсныеСпецификации.Родитель КАК Родитель,
            РесурсныеСпецификации.ЭтоГруппа КАК ЭтоГруппа,
            РесурсныеСпецификации.Код КАК Код,
            РесурсныеСпецификации.Наименование КАК Наименование,
            РесурсныеСпецификации.Статус КАК Статус,
            РесурсныеСпецификации.НачалоДействия КАК НачалоДействия,
            РесурсныеСпецификации.КонецДействия КАК КонецДействия,
            РесурсныеСпецификации.МинимальнаяПартияВыпуска КАК МинимальнаяПартияВыпуска,
            РесурсныеСпецификации.МногоэтапныйПроизводственныйПроцесс КАК МногоэтапныйПроизводственныйПроцесс,
            РесурсныеСпецификации.ВыпускПроизвольнымиПорциями КАК ВыпускПроизвольнымиПорциями,
            РесурсныеСпецификации.ТипПроизводственногоПроцесса КАК ТипПроизводственногоПроцесса,
            РесурсныеСпецификации.СпособРаспределенияЗатратНаВыходныеИзделия КАК СпособРаспределенияЗатратНаВыходныеИзделия,
            РесурсныеСпецификации.Ответственный КАК Ответственный,
            РесурсныеСпецификации.Описание КАК Описание,
            РесурсныеСпецификации.ОптимальнаяПартияВыпуска КАК ОптимальнаяПартияВыпуска,
            РесурсныеСпецификации.ОграниченСрокПролеживанияВыходныхИзделий КАК ОграниченСрокПролеживанияВыходныхИзделий,
            РесурсныеСпецификации.МаксимальныйСрокПролеживанияВыходныхИзделий КАК МаксимальныйСрокПролеживанияВыходныхИзделий,
            РесурсныеСпецификации.ОптимальноеКоличествоПередачиМеждуЭтапами КАК ОптимальноеКоличествоПередачиМеждуЭтапами,
            РесурсныеСпецификации.ПечатьМаршрутнойКарты КАК ПечатьМаршрутнойКарты,
            РесурсныеСпецификации.ОсновноеИзделиеВидНоменклатуры КАК ОсновноеИзделиеВидНоменклатуры,
            РесурсныеСпецификации.ОсновноеИзделиеНоменклатура КАК ОсновноеИзделиеНоменклатура,
            РесурсныеСпецификации.ОсновноеИзделиеХарактеристика КАК ОсновноеИзделиеХарактеристика,
            РесурсныеСпецификации.ОсновноеИзделиеУпаковка КАК ОсновноеИзделиеУпаковка,
            РесурсныеСпецификации.ОсновноеИзделиеКоличествоУпаковок КАК ОсновноеИзделиеКоличествоУпаковок,
            РесурсныеСпецификации.ОсновноеИзделиеЭтап КАК ОсновноеИзделиеЭтап,
            РесурсныеСпецификации.Сделка КАК Сделка,
            РесурсныеСпецификации.ДопустимоеПревышениеОптимальнойПартииВыпуска КАК ДопустимоеПревышениеОптимальнойПартииВыпуска,
            РесурсныеСпецификации.ВариантНазначения КАК ВариантНазначения,

            РесурсныеСпецификации.ЕстьУточняемоеОсновноеИзделие КАК ЕстьУточняемоеОсновноеИзделие,
            РесурсныеСпецификации.ЕстьПараметризацияРесурсов КАК ЕстьПараметризацияРесурсов,
            РесурсныеСпецификации.ЕстьВложенныеСпецификации КАК ЕстьВложенныеСпецификации,
            РесурсныеСпецификации.ЕстьРасчетВероятности КАК ЕстьРасчетВероятности,
            РесурсныеСпецификации.ЕстьНекратныеНормативыВРЦ КАК ЕстьНекратныеНормативыВРЦ,
            РесурсныеСпецификации.ОписаниеУточненияПрименения КАК ОписаниеУточненияПрименения,
            РесурсныеСпецификации.ОтветственноеПодразделение КАК ОтветственноеПодразделение,
            РесурсныеСпецификации.РазрешитьВыборДляИзделийПобочногоВыхода КАК РазрешитьВыборДляИзделийПобочногоВыхода,
            РесурсныеСпецификации.ИдентификаторВерсииДанных КАК ИдентификаторВерсииДанных,
            РесурсныеСпецификации.Предопределенный КАК Предопределенный,
            РесурсныеСпецификации.ИмяПредопределенныхДанных КАК ИмяПредопределенныхДанных,
            РесурсныеСпецификации.Представление КАК Представление
        ИЗ
            Справочник.РесурсныеСпецификации КАК РесурсныеСпецификации
        ГДЕ
            {where}
                                                       ;"""
        refs =None
        if mode == 'ref':
            refs = APIERP.Refs_wet(wet_req_text)
            ref_res = APIERP.Ref_wet('Ссылка', 'Справочники.РесурсныеСпецификации', ref)
            
            refs.add_ref(ref_res)

        key, data_rez = APIERP.get_wet_request(wet_req_text, refs=refs)

        if key != 200:
            print(f'find_erp_res Ошибка получения данных код ({key}) из ERP')
        if data_rez['data']:
            data = data_rez['data'][0]
            for key in data.keys():
                if key not in ():
                    # print(f'self.{str(key)}: str|None = None')
                    exec(f'self.{str(key)} = data[key]')

        for tch in TchNamesResSpecERP.__dict__.keys():
            if not tch.startswith('__'):
                # print(f'self.{str(tch)}: str|None = None')
                exec(f'self.{str(tch)} = None')

        self.is_predv = False
        if self.Наименование.startswith('ТКПА_'):
            self.is_predv = True

    @staticmethod
    def dict_description(text: str) -> dict:
        """
           Парсит многострочный текст вида:
           'Ключ:  "значение"'
           и возвращает словарь {ключ: значение или None}
           """
        result = {}
        # шаблон допускает 1 или 2 двойные кавычки, чтобы покрыть оба варианта
        pattern = re.compile(r'^\s*(.+?)\s*:\s*"{1,2}(.*?)"{1,2}\s*$', re.MULTILINE)

        for match in pattern.finditer(text):
            key = match.group(1).strip()
            value = match.group(2).strip() or None
            result[key] = value

        return result

    def dict_description_self(self) -> dict:
        text: str = self.Описание
        return ResSpecERP.dict_description(text)

    def load_tch(self, tch_name: TchResSpecERP, ref_attrs: set = None) -> tuple[int, str | list[dict]]:
        ALIAS = f'РесурсныеСпецификации{tch_name.name}'
        suffix = ''
        if ref_attrs:
            suffix = ',\n'.join(
                [f'ПРЕДСТАВЛЕНИЕ(УНИКАЛЬНЫЙИДЕНТИФИКАТОР({ALIAS}.{_}.Ссылка)) КАК {_}_refKey' for _ in ref_attrs])
            suffix = ',\n' + suffix
        text = f"""ВЫБРАТЬ
                        *{suffix}
                    ИЗ
                        Справочник.РесурсныеСпецификации.{tch_name.name} КАК {ALIAS}
                    ГДЕ
                        РесурсныеСпецификации{tch_name.name}.Ссылка = &Ссылка;
                                                                           """
        refs = APIERP.Refs_wet(text)
        ref_res = APIERP.Ref_wet('Ссылка', 'Справочники.РесурсныеСпецификации', self.refKey)
        refs.add_ref(ref_res)
        code, res = APIERP.get_wet_request(text=text, refs=refs)
        if code != 200:
            return code, f'Ошибка код {code} получения данных из ЕРП РесурсныеСпецификации '
        exec(f'self.{tch_name.name} = {res["data"]}')
        return code, eval(f'self.{tch_name.name}')

    def calc_trdz_tch_as_dict(self, name_key: str) -> dict:
        if self.Трудозатраты is None:
            raise AttributeError("Атрибут 'Трудозатраты' ещё не загружен")
        dict_trdz_tch = dict()
        for row in self.Трудозатраты:
            vid_ref = row[name_key]
            val = row['Количество']
            if vid_ref not in dict_trdz_tch:
                dict_trdz_tch[vid_ref] = 0
            dict_trdz_tch[vid_ref] += val
        return dict_trdz_tch

    def __str__(self):
        return f'{self.Код}, {self.Наименование} - {self.Статус}'


class Composition(_ImportDb):
    ALIASES = {
        'id': '№',
        'name': 'Название',
        'local_num': '№Раскрой',
        'local_count': 'Из',
        'path': '_Путь',
        'signed': 'Проведен',
        'coupled': 'Связан',
        'errors': 'Ошибки',
        'finished': 'Завершен',
        'count': 'Количество',
        'material_name': 'Материал',
        'material_thickness': 'Толщина',
        'given_out': 'Выдан',
        'oper_code': '_Код_операции',
        'rc': '_rc',
        'comment': 'Примечание',
    }

    def __init__(self, item: dict):
        self.id: int | None = None
        self.local_num: int | None = None
        self.local_count: int | None = None
        self.path: str | None = None
        self.signed: bool = False
        self.coupled: bool = False
        self.errors: bool = False
        self.finished: bool = False
        self.name: str | None = None
        self.count: int | None = None
        self.material_name: int | None = None
        self.material_thickness: int | None = None
        self.given_out: int | None = None
        self.oper_code: str | None = None
        self.rc: str | None = None
        self.comment: int | None = None
        self.pozs: list[Composition_poz] | None = None
        self.poki: int = None
        self._fl_edited: bool = False
        self._dic_res_o: dict[int, ResSpec] = {}
        self.parce_row_dict(item)

    @property
    def emo_name(self) -> str:
        return f"{CEMOJ.ДокументыДанные.folder_closed.symbol} {self.name}"

    def template(self, err_not_coupled: bool = False) -> dict:
        data = F.get_all_attrs_with_properties(self)
        data = {k: v for k, v in data.items() if k in self.ALIASES}
        if data['signed'] == 0:
            data['signed'] = ''
        else:
            data['signed'] = CEMOJ.ОборудованиеИнструменты.lock.symbol
        if data['errors'] == 0:
            data['errors'] = ''
        else:
            data['errors'] = CEMOJ.СтатусыПроизводства.alert.symbol
        if data['coupled'] == 0:
            data['coupled'] = ''
            if err_not_coupled:
                data['coupled'] = CEMOJ.СтатусыПроизводства.alert.symbol
        else:
            data['coupled'] = CEMOJ.ОборудованиеИнструменты.link.symbol
        if data['finished'] == 0:
            data['finished'] = ''
        else:
            data['finished'] = CEMOJ.СтатусыПроизводства.success.symbol
        data['name'] = self.emo_name
        data = F.sort_dict_by_sample(data, self.ALIASES)
        return data

    @property
    def is_edited(self) -> bool:
        return self._fl_edited

    @property
    def is_coupled(self) -> bool:
        return self.coupled

    def get_set_nars(self, filter: set[int]) -> set[int]:
        list_nars = CSQ.custom_request_c(CFG.Config.project.db_naryad,
                                         f"""SELECT naryad_composit_poz_snum_nars.snum_nar from 
                            naryad_composit_poz_snum_nars 
                            inner join naryad_composit_poz on naryad_composit_poz_snum_nars.id_poz = naryad_composit_poz.id
                            inner join naryad_composit_files on naryad_composit_poz.id_file = naryad_composit_files.id
                            where naryad_composit_files.id = {self.id} """, hat_c=False, one_column=True)
        return set(list_nars).intersection(filter)

    def set_not_edited(self):
        self._fl_edited = False

    def recalc_finished(self):
        rez = sum([int(_.finished) for _ in self.pozs]) == len(self.pozs) and len(self.pozs) > 0
        if rez and not self.finished:
            self.finished = True
            self.upload()
        if not rez and self.finished:
            self.finished = False
            self.upload()
        return rez

    def recalc_signed(self):
        rez = False
        for _ in self.pozs:
            if _.couples:
                rez = True
                break
            if _.parts_couples:
                for it in _.parts_couples:
                    if it.id_file == self.id:
                        rez = True
                        break


        if rez and not self.signed:
            self.signed = True
            self.upload()
        if not rez and self.signed:
            self.signed = False
            self.upload()
        return rez

    def recalc_coupled(self):
        rez = sum([int(_.is_coupled) for _ in self.pozs]) == len(self.pozs) and len(self.pozs) > 0
        if rez and not self.coupled:
            self.coupled = True
            self.upload()
        if not rez and self.coupled:
            self.coupled = False
            self.upload()
        return rez

    def recalc_registred_partial(self,registred_partials:RegistredPartials):
        for poz in self.pozs:
            if not poz.parts:
                continue
            poz.set_registred_partial(registred_partials)

    def recalc_errors(self):
        rez = sum([int(_.is_deleted) for _ in self.pozs]) > 0
        if rez and not self.errors:
            self.errors = True
            self.upload()
        if not rez and self.errors:
            self.errors = False
            self.upload()
        return rez

    def load_count_by_mk(self):
        for poz in self.pozs:
            poz.calc_count_by_mk()
        #[poz.count_by_mk for poz in self.pozs]
        pass

    def delete(self, forced: bool = False) -> bool:
        if self.signed and not forced:
            return False
        if self.is_coupled and not forced:
            return False
        res = CSQ.custom_request_c(CFG.Config.project.db_naryad, f'''DELETE FROM naryad_composit_poz_snum_nars 
             WHERE id_poz in (SELECT id FROM naryad_composit_poz WHERE id_file = {self.id})''')
        if not res:
            CQT.msgbox(f'Ошибка удаления из naryad_composit_poz_snum_nars')
            return False
        res = CSQ.custom_request_c(CFG.Config.project.db_naryad, f'''DELETE FROM  
         naryad_composit_poz WHERE id_file = {self.id}''')
        if not res:
            CQT.msgbox(f'Ошибка удаления из naryad_composit_poz')
            return False
        res = CSQ.custom_request_c(CFG.Config.project.db_naryad, f'''DELETE FROM  
         naryad_composit_files WHERE id = {self.id}''')
        if not res:
            CQT.msgbox(f'Ошибка удаления из naryad_composit_files')
            return False
        return True

    def template_pozs(self) -> list[dict]:
        return [_.template() for _ in self.pozs],[_.template_data() for _ in self.pozs]

    def find_poz(self, id: int) -> Composition_poz | None:
        if self.pozs is None:
            raise Exception('self.pozs is None')
        for poz in self.pozs:
            if poz.id == id:
                return poz

    def upload(self):
        data = [self.path, self.signed, self.name, self.count, self.comment, self.given_out,
                self.material_name, self.material_thickness, self.coupled, self.local_num, self.local_count,
                self.finished, self.oper_code, self.rc, self.poki, self.errors]
        fields = f'''path, signed, name, count, comment, given_out, 
                        material_name, material_thickness, coupled, local_num, local_count, finished, oper_code, rc, 
                        poki, errors'''
        if self.id is None:
            result = CSQ.custom_request_c(CFG.Config.project.db_naryad, f"""INSERT INTO naryad_composit_files 
                              ({fields})
                              VALUES ({CSQ.questions_for_mask(data)}) RETURNING id""", list_of_lists_c=data,
                                          rez_dict=True)
            self.id = result[0]['id']
        else:
            result = CSQ.custom_request_c(CFG.Config.project.db_naryad, f"""UPDATE naryad_composit_files
                SET  ({fields})
                    = ({CSQ.questions_for_mask(data)})
                            WHERE id = {self.id} """, list_of_lists_c=data, rez_dict=True)
        if result:
            self._fl_edited = True
            return True
        return False

    def add_poz(self) -> Composition_poz:
        return Composition_poz(self, {})

    def load_dict_res_o(self)->tuple[bool,str]:
        set_mks = set([poz.mk for poz in self.pozs])
        try:
            self._dic_res_o = ResSpecs(set_mks).dict_res
        except Exception as e:
            return False, f'Ошибка загрузки ResSpec: {e}'
        for poz in self.pozs:
            poz.res_o = self._dic_res_o[poz.mk]
        return True, ''

    def load_pozs(self, mngr: ManagePartialDse):
        self.pozs: list[Composition_poz] = []
        result = CSQ.custom_request_c(CFG.Config.project.db_naryad, CSQ.SqlQuery(
            sqlite= f"""SELECT id,
                   id_file,
                   dse,
                   count,
                   proj, 
                   py,
                   mk,
                   id_dse_mk_hand_compare, 
                mk.Количество as count_izd, 
                mk.НомКплан as id_kpl, 
                пл_оуп.Количество as count_kpl 
              FROM naryad_composit_poz
            
            left join mk on mk.Пномер = naryad_composit_poz.mk
            left join пл_оуп on пл_оуп.НомПл = mk.НомКплан
               WHERE id_file = {self.id}; """,
            postgres= f"""SELECT id,
                           id_file,
                           dse,
                           count,
                           proj, 
                           py,
                           mk,
                           id_dse_mk_hand_compare, 
                        mk."Количество" as count_izd, 
                        "пл_оуп"."НомПл" as id_kpl, 
                        "пл_оуп"."Количество" as count_kpl 
                      FROM naryad_composit_poz

                    left join mk on mk."Пномер" = naryad_composit_poz.mk
                    left join "пл_оуп" on "пл_оуп"."НомПл" = mk."НомКплан"
                       WHERE id_file = {self.id}; """
        ) ,
                                      rez_dict=True, attach_dbs=CFG_prj.db_kplan)
        for item in result:
            poz = Composition_poz(self, item,mngr)

            self.pozs.append(poz)


class Compositions():
    def __init__(self, poki: int, filtr_nars: list[int] | None = None):
        self.comps: list[Composition] = []
        self.poki: int = poki
        self._load_from_db(filtr_nars)

    def template(self, err_not_coupled: bool = False) -> list[dict]:
        return [_.template(err_not_coupled=err_not_coupled) for _ in self.comps]

    def _load_from_db(self, filtr_nars: list[int] | None = None):
        self.comps = []
        filtr_str = ''
        if filtr_nars is not None:
            filtr_str = f'''
            inner join naryad_composit_poz on naryad_composit_poz.id_file = naryad_composit_files.id
            inner join naryad_composit_poz_snum_nars on naryad_composit_poz_snum_nars.id_poz = naryad_composit_poz.id
            where naryad_composit_poz_snum_nars.snum_nar in ({CSQ.prepare_list_to_tuple(filtr_nars)}) and naryad_composit_files.poki = {self.poki}'''
        else:
            filtr_str = f'''

            where naryad_composit_files.poki = {self.poki}'''

        text = f"""
            SELECT naryad_composit_files.* from 
                naryad_composit_files {filtr_str};
                    """
        rez = CSQ.custom_request_c(CFG_prj.db_naryad, text, rez_dict=True)

        for item in rez:
            self.comps.append(Composition(item))

    @staticmethod
    def add_new_comp(poki: int) -> Composition:
        comp = Composition({})
        comp.poki = poki
        return comp

    def find_by_name(self, name: str) -> Composition | None:
        for comp in self.comps:
            ext = F.keep_extention_c(comp.path)
            store_name = f'{comp.name} N{comp.local_num} из {comp.local_count}{ext}'
            if store_name.lower() == name.lower():
                return comp

    def find(self, id: int) -> Composition | None:
        for comp in self.comps:
            if comp.id == id:
                return comp


class Couple_nar_poz(_ImportDb):
    def __init__(self, item: dict):
        self.id: int | None = None
        self.id_poz: int | None = None
        self.snum_nar: int | None = None
        self.count_nar: int | None = None
        self.id_dse: int | None = None
        self.n_oper: str | None = None
        self.с_oper: str | None = None
        self.id_part: int | None = None
        self.id_file: int | None = None
        self.parce_row_dict(item)

    @classmethod
    def get(self, id: int) -> Couple_nar_poz | None:
        rez = CSQ.custom_request_c(CFG.Config.project.db_naryad,
                                   f'SELECT * FROM naryad_composit_poz_snum_nars '
                                                                 f' WHERE id ={id}', rez_dict=True)
        if rez:
            return Couple_nar_poz(rez[0])

    def get_compozition(self) -> Compozition | None:
        rez_comp = CSQ.custom_request_c(CFG.Config.project.db_naryad,
                                        f'SELECT naryad_composit_files.* FROM naryad_composit_files '
                                        f'inner join naryad_composit_poz on naryad_composit_poz.id_file = '
                                        f'naryad_composit_files.id'
                                        f' WHERE naryad_composit_poz.id = {self.id_poz}', rez_dict=True)
        if rez_comp:
            return Composition(rez_comp[0])
        return None

    def get_composition_poz(self) -> Composition_poz | None:
        rez_comp_poz = CSQ.custom_request_c(CFG.Config.project.db_naryad, f'SELECT * FROM naryad_composit_poz '
                                                                          f' WHERE id ={self.id_poz}', rez_dict=True)

        if rez_comp_poz:
            cmp_o = self.get_compozition()
            return Composition_poz(cmp_o, rez_comp_poz[0])
        return None

class RegistredPartialSegment(_ImportDb):
    def __init__(self,row:dict):
        self.segment_id:int | None = None
        self.segment_id_dse:int | None = None
        self.segment_name:str | None = None
        self.segmentcount:int | None = None
        self.parce_row_dict(row,declared_only=True)

    @property
    def name_no_ext(self)->str|None:
        if self.segment_name:
            return '.'.join(self.segment_name.split('.')[:-1])

class RegistredPartial(_ImportDb):
    def __init__(self,row:dict):
        self.partial_id:int|None = None
        self.partial_name:str|None = None
        self.partial_nn:str|None = None
        self.partial_izdel:str|None = None
        self.partial_link_to_docs_object:str|None = None
        self.partial_erp_code:str|None = None
        self.partial_raw_dir:str|None = None
        self.partial_raw_dir_nn:str|None = None
        self.partial_raw_dir_name:str|None = None
        self.parce_row_dict(row,declared_only=True)

        self.dict_segments:dict[str,RegistredPartialSegment] = dict()
    @property
    def full_name(self)->str:
        return ' '.join((self.partial_nn,self.partial_name))

    def add_segment(self,segment_o:RegistredPartialSegment):
        self.dict_segments[segment_o.name_no_ext] = segment_o

class RegistredPartials():
    def __init__(self):
        self.dict_dse:dict[tuple,RegistredPartial]=dict()

    def load_data(self):
        self.dict_dse = dict()
        rez = CSQ.custom_request_c(CFG_prj.db_naryad,f"""SELECT 
        partial.id as partial_id,
        partial.name as partial_name,
        partial.nn as partial_nn,
        partial.izdel as partial_izdel,
        partial.link_to_docs_object as partial_link_to_docs_object,
        partial.erp_code as partial_erp_code,
        partial.raw_dir as partial_raw_dir,
        partial.raw_dir_nn as partial_raw_dir_nn,
        partial.raw_dir_name as partial_raw_dir_name,
        segment.id as segment_id,
        segment.id_dse as segment_id_dse,
        segment.name as segment_name,
        segment.count as segmentcount
        
         FROM naryad_composit_parts_files as segment
            INNER JOIN naryad_composit_parts_dse as partial ON partial.id == segment.id_dse""",
                             rez_dict=True)
        for item in rez:
            partial_reg_o = RegistredPartial(item)
            key = (partial_reg_o.partial_nn,partial_reg_o.partial_name)
            if key not in self.dict_dse:
                self.dict_dse[key] = partial_reg_o

            partial_o = self.dict_dse[key]
            segment_o = RegistredPartialSegment(item)
            partial_o.add_segment(segment_o)


    def find_by_sector(self,nn:str,name:str)->RegistredPartial|None:
        for dse in self.dict_dse.values():
            if ' '.join((nn,name)) in dse.dict_segments:
                return dse

    def find_by_sector_full_name(self,full_name:str)->RegistredPartial|None:
        for dse in self.dict_dse.values():
            if full_name in dse.dict_segments:
                return dse

class ManagePartialDse():
    def __init__(self, name_dsp: str):
        self._name_dsp = name_dsp
        self.dse: dict[str, dict[int, PartialDseOld]] = {}
        self.dict_by_id_dse: dict[int, dict[int, PartialDseOld]] = {}
        self._max_part = 0
        self._load()
        self._calc_total_parts()

    def calc_min_part_count(self, id_dse: int) -> int:
        parts = self.get_dict_parts(id_dse)
        dict_parts = {}
        for part_o in parts.values():
            part_num = part_o.part
            if part_num not in dict_parts:
                dict_parts[part_num] = 0
            dict_parts[part_num] += part_o.total_count_dse
        min_part_count = min([_ for _ in dict_parts.values()])
        return min_part_count

    def check_proportions(self, id_dse: int) -> bool:
        parts = self.get_dict_parts(id_dse)
        dict_parts = {}
        for part_o in parts.values():
            part_num = part_o.part
            if part_num not in dict_parts:
                dict_parts[part_num] = 0
            dict_parts[part_num] += part_o.total_count_dse
        min_part_count = min([_ for _ in dict_parts.values()])
        for part_num, count_dse in dict_parts.items():
            if count_dse % min_part_count != 0:
                return False
        return True

    def _load(self):
        data = CSQ.custom_request_c(CFG.Config.project.db_naryad, f"""SELECT 
        naryad_composit_files.name, naryad_composit_files.local_num, naryad_composit_files.id as id_file,
        naryad_composit_poz.id as id_dse, naryad_composit_poz.dse , naryad_composit_files.count * naryad_composit_poz.count as total 
        FROM naryad_composit_poz 
        INNER JOIN naryad_composit_files ON naryad_composit_files.id = naryad_composit_poz.id_file 
            WHERE naryad_composit_files.name = "{self._name_dsp}" AND 
            LENGTH(naryad_composit_poz.dse) - LENGTH(REPLACE(naryad_composit_poz.dse, "{PartialDseOld.SEP}", "")) 
            >= {PartialDseOld.SEP_COUNT} ;""", rez_dict=True)
        for row in data:
            dse_o = PartialDseOld(row['dse'], row['id_file'], row['id_dse'], row['total'])
            if dse_o.part is None:
                continue
            if dse_o.nn not in self.dse:
                self.dse[dse_o.nn] = {}
            if dse_o.id_dse not in self.dict_by_id_dse:
                self.dict_by_id_dse[dse_o.id_dse] = {}

            ids = (dse_o.id_f, dse_o.id_dse)
            self.dse[dse_o.nn][ids] = dse_o
            self.dict_by_id_dse[dse_o.id_dse][ids] = dse_o
            if dse_o.part > self._max_part:
                self._max_part = dse_o.part

    def _calc_total_parts(self):
        for name, dse_dict in self.dse.items():
            for id, dse_o in dse_dict.items():
                if dse_o.total_parts is None:
                    self.dse[name][id].total_parts = self._max_part

    def get_dict_parts(self, id_dse: int) -> dict[int, PartialDseOld] | None:
        if id_dse in self.dict_by_id_dse:
            return self.dict_by_id_dse[id_dse]



class PartialDseOld():
    SEP = '('
    SEP_COUNT = 1
    SEP_END = ')'

    def __init__(self, nn_raw: str, id_f: int, id_dse: int, total_count_dse: int):
        if self.SEP not in nn_raw:
            raise ValueError(f'nn_raw={nn_raw} не содержит разделителя {self.SEP}')
        self.nn: str = None
        self.raw_name : str = None
        self.nn_raw: str = nn_raw
        self.part: int | None = None
        self.total_parts: int | None = None
        self.id_f: int | None = id_f
        self.id_dse: int | None = id_dse
        self.total_count_dse: int | None = total_count_dse
        self.nn, self.raw_name = nn_raw.split(self.SEP)
        pref = self.raw_name.split(self.SEP_END)[0]
        if not F.is_numeric(pref):
            self.part = None
        else:
            self.part = int(pref)


    def is_exists_registered_parts(self,registred:RegistredPartial|None)->str:
        rez = CEMOJ.СтатусыПроизводства.not_allowed
        if registred:
            if self.nn_raw in registred.dict_segments:
                rez = CEMOJ.СтатусыПроизводства.success
        return rez

    def registered_dse(self,registred:RegistredPartial|None,registred_partials: RegistredPartials|None)->str:
        rez = ''
        if registred:
            if self.nn_raw in registred.dict_segments:
                registred_partial = registred_partials.find_by_sector_full_name(self.nn_raw)
                if registred_partial:
                    rez = registred_partial.full_name
        return rez

    def registred_part(self,registred:RegistredPartial|None)-> RegistredPartialSegment:
        if registred:
            if self.nn_raw in registred.dict_segments:
                return registred.dict_segments[self.nn_raw]

    def registered_count_per_project(self,registred:RegistredPartial|None)->int:
        rez = 0
        if registred:
            if self.nn_raw in registred.dict_segments:
                segment_count = registred.dict_segments[self.nn_raw].segmentcount
                return segment_count

        return rez

    def registered_count_per_dse(self,registred:RegistredPartial|None)->int:
        rez = 0
        if registred:
            if self.nn_raw in registred.dict_segments:
                segment_count = registred.dict_segments[self.nn_raw].segmentcount
                return segment_count

        return rez

    def calc_summ_coupled(self,
                          parts_couples:list[Couple_nar_poz]|None,
                          registred: RegistredPartial|None,
                          parts:dict[tuple, PartialDseOld] | None )->int:
        #TODO проверить нужно ли использовать find_linked_couples при других расчетах кол-ва (calc_summ_coupled)
        summ_ceil_dse = 0
        if not registred:
            return summ_ceil_dse

        if parts_couples:
            list_linked_couples = self.find_linked_couples(parts_couples,parts)
            summ_ceil_dse += sum([cpl.count_nar for cpl in list_linked_couples if cpl.id_part == self.part])

        return summ_ceil_dse

    def find_linked_couples(self,couples:list[Couple_nar_poz]|None,
                           parts:dict[tuple, PartialDseOld] | None )->list[Couple_nar_poz]:

        list_linked_parts = self.find_linked_parts(parts)
        list_tuples_linked_parts = [(_.id_f, _.id_dse, _.part) for _ in list_linked_parts]
        return [cpl for cpl in couples if
                                  (cpl.id_file, cpl.id_poz, cpl.id_part) in list_tuples_linked_parts]



    def find_linked_parts(self,
                           parts:dict[tuple, PartialDseOld] | None )->list[PartialDseOld]:

        rez = []
        if parts is None :
            return rez
        for part in parts.values():
            if part.nn == self.nn:
                rez.append(part)
        return rez

class Composition_poz_summ_part():
    def __init__(self,id_reg_part):
        self.id_reg_part = id_reg_part
        self.reg_cnt:int=0
        self.by_dse_cnt:int=0

    def __repr__(self):
        return f'id_reg_part={self.id_reg_part}; reg_cnt={self.reg_cnt}; by_dse_cnt={self.by_dse_cnt}'

    def add_count_reg(self,cnt:int):
        self.reg_cnt+=cnt

    def add_count_by_dse(self,cnt:int):
        self.by_dse_cnt+=cnt

    @property
    def cnt_filled(self)->int:
        if not self.by_dse_cnt:
            return 0
        return self.reg_cnt // self.by_dse_cnt

class Composition_poz(_ImportDb):
    ALIASES = {
        'id': '№',
        'id_file': '_id_file',
        'pr_py': 'Проект',
        'proj': '_proj',
        'py': '_py',
        'mk': 'МК',
        'dse_ui': 'ДСЕ/Части',
        'nn_hand_compare_ui': 'Имя для\nсвязывания',

        'count': 'Кол-во\nна лист',
        'count_count_aggregate_dse': 'На листы\nДСЕ',
        'count_left_couple': 'Не связаны\nДСЕ',

        'count_aggregate': 'На листы\nчасти',
        'count_left_couple_parts': 'Не связаны\nчасти',
        'coupled': 'Связь',
        'deleted': 'Ошибки',
        'finished': 'Завершена',


    }
    UNREGISTERED_MARK = f'{CEMOJ.СтатусыПроизводства.alert_exclamation} Незарегистрировано'
    def __init__(self, parent, item: dict, mngr:ManagePartialDse|None=None):
        self.id: int | None = None
        self.id_file: int | None = None
        self.dse: str | None = None
        self.name: str | None = None
        self.nn: str | None = None
        self.nn_hand_compare: str | None = None  # Для сопоставления с МК
        self.id_dse_mk_hand_compare: int | None = None  # Для сопоставления с МК
        self.count: int | None = None
        self.couples: list[Couple_nar_poz] | None = None
        self.proj: str | None = None
        self.py: str | None = None
        self.mk: int | None = None
        self.parent: Composition = parent
        self.finished: bool = False
        self.deleted: bool = False
        self.id_kpl: int | None = None
        self.count_kpl: int | None = None
        self.count_izd: int | None = None
        self.parce_row_dict(item)
        self.aviable_to_composite: int | None = None
        self.aviable_to_create: int | None = None
        self.count_by_mk: int | None = None
        self.parts: dict[tuple, PartialDseOld] | None = None
        self.parts_couples: list[Couple_nar_poz] | None = None
        self.registred: RegistredPartial|None = None
        self.res_o: ResSpec | None = None
        self._load_couples()
        if mngr:
            self.apply_mngr(mngr)# грузим  self.parts , self.parts_couples из mngr
        self._calc_finished()
        self.update_nn_hand_compare()



    @property
    def dse_in_res(self,common_part=False)->bool:
        if not self.res:
            return False
        for it in self.res.data:
            if it.Наименование == self.name and it.Номенклатурный_номер == self.nn:
                return True
            if it.full_name == self.dse or it.Номенклатурный_номер == self.dse:
                return True
        return False



    @property
    def my_parts_couples(self,common_part=False)->list[Couple_nar_poz]:
        my_part = self.my_part()
        rez = []
        if not my_part:
            return rez
        if common_part:
            rez = [_ for _ in self.parts_couples if
                                  _.id_file == my_part.id_f and _.id_poz == my_part.id_dse]
        else:
            rez = [_ for _ in self.parts_couples if
                   _.id_file == my_part.id_f and _.id_poz == my_part.id_dse and _.id_part == my_part.part]
        return rez

    @property
    def parts_linked(self)->list[PartialDseOld]:
        if self.parts is None:
            return []
        my_part = self.my_part()
        if my_part is None:
            return []
        return my_part.find_linked_parts(self.parts)

    @property
    def parts_couples_linked(self)->list[Couple_nar_poz]:
        if self.parts is None:
            return []
        if self.parts_couples is None or not self.parts_couples:
            return []
        my_part = self.my_part()
        if my_part is None:
            return []

        return my_part.find_linked_couples(self.parts_couples, self.parts)


    @property
    def res(self) -> ResSpec | None:
        return self.parent._dic_res_o.get(self.mk, None)

    @property
    def nn_hand_compare_ui(self) -> str:
        nn_hand_compare = ''
        if not self.parts:
            return nn_hand_compare

        nn_hand_compare = self.UNREGISTERED_MARK
        if self.nn_hand_compare and self.registred:
            nn_hand_compare = self.nn_hand_compare
        return nn_hand_compare


    @property
    def nn_compare(self) -> str:
        if self.nn_hand_compare:
            return self.nn_hand_compare

        return self.nn



    @property
    def count_aggregate(self) -> int:#Общее количество ДСЕ
        if self.count is None or self.parent.count is None:
            return 0
        return self.count * self.parent.count


    @property
    def count_count_aggregate_dse(self) -> int:
        if self.parts:
            if not self.count_by_mk:
                return 0
            return self.count_by_mk
        else:
            return self.count_aggregate

    @property
    def count_left_couple(self) -> int:

        if self.parts:
            if not self.count_by_mk:
                return 0
            return self.count_by_mk - self.calc_summ_coupled()
        else:
            return self.count_aggregate - self.calc_summ_coupled()


    @property
    def count_left_couple_parts(self) -> int:
        return self.count_aggregate - self.calc_summ_coupled_parts()

    @property
    def is_deleted(self) -> bool:
        if self.deleted:
            return True
        return False

    @property
    def is_coupled(self) -> bool:
        if self.count_aggregate == self.calc_summ_coupled() and self.count_aggregate > 0 and not self.deleted:
            return True
        return False

    @property
    def is_coupled_parts(self) -> bool:
        if self.count_aggregate == self.calc_summ_coupled_parts() and self.count_aggregate > 0 and not self.deleted:
            return True
        return False

    @property
    def dse_ui(self) -> str:
        emoj_parts = ''
        emoj_registred = ''
        if self.parts:
            emoj_parts = " " + CEMOJ.ДокументыДанные.parts.symbol
            if not self.registred:
                emoj_registred = CEMOJ.СтатусыПроизводства.not_allowed.symbol
        else:
            if not self.dse_in_res:
                emoj_registred = CEMOJ.СтатусыПроизводства.not_allowed.symbol
        return f"{CEMOJ.ОперацииПроизводства.dse.symbol} {self.dse}{emoj_parts}{emoj_registred}"

    def __setattr__(self, key, value):
        object.__setattr__(self, key, value)
        if value:
            if key == "dse":
                self._calc_nn_naim()

    def set_registred_partial(self,registred_partials:RegistredPartials):
        self.registred = registred_partials.find_by_sector(self.nn, self.name)
        if self.registred:
            self.nn_hand_compare = self.registred.partial_nn

    def registered_count_per_project(self,part:PartialDseOld)-> int:
        return part.registered_count_per_project(self.registred)

    def registered_count_per_dse(self,part:PartialDseOld)-> int:
        registered_count_per_project_val = part.registered_count_per_project(self.registred)
        if not registered_count_per_project_val:
            return 0
        if self.count_izd and self.count_by_mk:
            count_by_izd = self.count_by_mk / self.count_izd
            return round(registered_count_per_project_val / count_by_izd)
        return 0

    
    def my_part(self) -> PartialDseOld | None:
        if not self.parts:
            return
        key = (self.id_file, self.id)

        my_part = self.parts.get((self.id_file, self.id), None)
        return my_part

    def apply_mngr(self, mngr: ManagePartialDse):
        self.parts = mngr.get_dict_parts(self.id)

        if self.parts is not None:
            self.parts_couples = []
            list_files_id = [_[0] for _ in self.parts.keys()]
            data = CSQ.custom_request_c(CFG.Config.project.db_naryad,
            f'''SELECT naryad_composit_poz_snum_nars.*, naryad_composit_poz.id_file FROM naryad_composit_poz_snum_nars 
            INNER JOIN naryad_composit_poz ON naryad_composit_poz.id = naryad_composit_poz_snum_nars.id_poz 
             WHERE naryad_composit_poz_snum_nars.id_part is not NULL and naryad_composit_poz.id_file IN ({CSQ.prepare_list_to_tuple(list_files_id)});
              ''', rez_dict=True)

            for item in data:
                self.parts_couples.append(Couple_nar_poz(item))

    def update_nn_hand_compare(self):
        if not self.id_dse_mk_hand_compare:
            return

        res = self.res
        if not res:
            return

        dse = res.get_dse(self.id_dse_mk_hand_compare)
        self.nn_hand_compare = dse.Номенклатурный_номер

    def template(self) -> dict:
        self.update_nn_hand_compare()
        data = F.get_all_attrs_with_properties(self)
        data = {k: v for k, v in data.items() if k in self.ALIASES}
        

        data['pr_py'] = '-'.join([self.proj, self.py])
        data['finished'] = CEMOJ.СтатусыПроизводства.success.symbol if data['finished'] else ''
        data['count_left_couple_parts'] = '' if not self.parts else data['count_left_couple_parts']
        data['coupled'] = CEMOJ.ОборудованиеИнструменты.link.symbol if (self.is_coupled or self.is_coupled_parts) else ''
        data['deleted'] = CEMOJ.СтатусыПроизводства.alert.symbol if data['deleted'] else ''
        data['count_aggregate'] = data['count_aggregate'] if self.parts else ''


        data = F.sort_dict_by_sample(data, self.ALIASES)
        return data

    def template_data(self) -> dict:
        self.update_nn_hand_compare()
        data = F.get_all_attrs_with_properties(self)
        data = {k: v for k, v in data.items() if k in self.ALIASES}
        emoj_parts = ''
        if self.parts:
            emoj_parts = " " + CEMOJ.ДокументыДанные.parts.symbol
        data['pr_py'] = [self.proj, self.py]
        data['coupled'] = self.is_coupled or self.is_coupled_parts
        data = F.sort_dict_by_sample(data, self.ALIASES)
        return data

    def _calc_nn_naim(self):
        if self.dse is None:
            return
        list_w = self.dse.split(' ')
        list_remove = []


        for i, w in enumerate(list_w):
            if '.' in w:
                nn = w
                list_remove.append(nn)
                for j in range(i-1,-1,-1):
                    prefix = list_w[j]
                    if prefix.upper() == list_w[j]:
                        nn =  prefix + ' ' + nn
                        list_remove.append(prefix)
                    else:
                        break
                self.nn = nn
                break
        list_name: list = copy.copy(list_w)
        if self.nn:
            for prefix in list_remove:
                list_name.remove(prefix)
            self.name = ' '.join(list_name)
        else:
            self.name = ''
            self.nn = self.dse

    def calc_code_oper(self) -> str | None:
        for c in self.couples:
            return c.с_oper

    def _calc_finished(self):
        nnars = list(set([_.snum_nar for _ in self.couples]))
        if self.parts_couples:
            nnars.extend( list(set([_.snum_nar for _ in self.parts_couples])))
        ALIASES = {'Пномер': 'Наряд',
                   'ФИО': 'ФИО',
                   'ФИО2': 'ФИО2',
                   'Фвремя': '_Фвремя',
                   'Фвремя2': '_Фвремя2',

                   }
        dict_nars = F.deploy_dict_c(CSQ.custom_request_c(CFG.Config.project.db_naryad,
                                                         f"""SELECT 
            {','.join([f'{k} AS "{v}"' for k, v in ALIASES.items()])} FROM naryad WHERE 
                                    Пномер in ({CSQ.prepare_list_to_tuple(nnars)});""",
                                                         rez_dict=True), 'Наряд')
        fl_finished = True
        fl_deleted = False
        for c in self.couples:
            if c.snum_nar not in dict_nars:
                fl_finished = False
                fl_deleted = True
            else:
                nar = dict_nars[c.snum_nar]

                if not self._is_closed_nar(nar):
                    fl_finished = False
                    break
        if self.parts_couples:
            for c in self.parts_couples:
                if c.snum_nar not in dict_nars:
                    fl_finished = False
                    fl_deleted = True
                else:
                    nar = dict_nars[c.snum_nar]

                    if not self._is_closed_nar(nar):
                        fl_finished = False
                        break

        if fl_finished and self.is_coupled:
            self.finished = True
        else:
            self.finished = False
        if fl_deleted:
            self.deleted = True
        else:
            self.deleted = False

    def calc_summ_coupled(self):
        def fill_reg_parts(dict_id_parts:dict[int, Composition_poz_summ_part]):
            def fill_parts(couples:list[Couple_nar_poz],dict_id_parts:dict[int, Composition_poz_summ_part]):
                for _ in couples:
                    if _.id_part is None:
                        continue
                    if _.id_part in dict_id_parts:

                        dict_id_parts[_.id_part].add_count_reg(_.count_nar)
                return dict_id_parts

            dict_id_parts = fill_parts(self.couples, dict_id_parts)
            dict_id_parts = fill_parts(self.parts_couples, dict_id_parts)
            return dict_id_parts

        def _calc_summ_coupled_parts()->int:
            dict_id_parts = dict()

            for part in self.parts.values():

                reg_part = part.registred_part(self.registred)
                id_part = reg_part.segment_id
                count_by_dse = self.registered_count_per_dse(part)
                if id_part not in dict_id_parts:
                    dict_id_parts[id_part] = Composition_poz_summ_part(id_part)
                    dict_id_parts[id_part].add_count_by_dse(count_by_dse)
            dict_id_parts = fill_reg_parts(dict_id_parts)

            return min([_.cnt_filled for _ in dict_id_parts.values() ])


        summ_ceil_dse = sum([_.count_nar for _ in self.couples if _.id_part is None])


        if self.parts and self.registred and self.count_by_mk:

            filled =  _calc_summ_coupled_parts()

            summ_ceil_dse += filled #TODO

        return summ_ceil_dse


    def calc_summ_coupled_parts(self):

        summ_ceil_dse = 0

        if self.parts and self.registred and self.count_by_mk:
            my_part = self.my_part()
            filled =  sum([_.count_nar for _ in self.parts_couples_linked
                           if _.id_part == my_part.part and _.id_file == my_part.id_f
                           and _.id_poz == my_part.id_dse])

            summ_ceil_dse += filled #TODO

        return summ_ceil_dse

    def del_associated_dse(self, snum_nar: int, mngr: ManagePartialDse) -> bool:
        id_poz = self.id
        rez = CSQ.custom_request_c(CFG.Config.project.db_naryad, f"""
                DELETE FROM naryad_composit_poz_snum_nars 
                                      WHERE id_poz == {id_poz} and snum_nar == {snum_nar};
                    """)
        if rez == False:
            return False
        self._load_couples()
        self.parent.load_pozs(mngr)
        self.parent.recalc_coupled()
        self.parent.recalc_signed()
        self.parent.recalc_finished()
        self.parent.recalc_errors()
        return True

    def add_associated_dse(self, snum_nar: int, id_dse: int, count_nar: int, n_oper: str,
                           с_oper: str, id_reg_part:int|None=None) -> bool:
        id_poz = self.id
        data = [id_poz, snum_nar, count_nar, id_dse, n_oper, с_oper,id_reg_part]

        rez = CSQ.custom_request_c(CFG.Config.project.db_naryad, f"""
        INSERT INTO naryad_composit_poz_snum_nars 
                              (
                                id_poz,
                                snum_nar,
                                count_nar,
                                id_dse,
                                n_oper,
                                с_oper,
                                id_part
                              ) 
                              VALUES ({CSQ.questions_for_mask(data)});
            """, list_of_lists_c=[data])
        if rez == False:
            return False

        self._load_couples()
        self.parent.recalc_coupled()
        self.parent.recalc_signed()
        self.parent.recalc_finished()
        self.parent.recalc_errors()
        return True

    def _load_couples(self):
        self.couples = []
        if self.id is None:
            return
        data = CSQ.custom_request_c(CFG.Config.project.db_naryad,
                                f'SELECT naryad_composit_poz_snum_nars.*, naryad_composit_poz.id_file FROM naryad_composit_poz_snum_nars '
                                f'INNER JOIN naryad_composit_poz ON naryad_composit_poz.id = naryad_composit_poz_snum_nars.id_poz'
                                                    f' WHERE id_poz ={self.id} and naryad_composit_poz_snum_nars.id_part is NULL', rez_dict=True)

        for item in data:
            self.couples.append(Couple_nar_poz(item))

    @staticmethod
    def _is_closed_nar(tmp_data: dict):
        if tmp_data['ФИО'] == "" and tmp_data['ФИО2'] == "":
            return False
        if tmp_data['ФИО'] != "" and tmp_data['_Фвремя'] == '':
            return False
        if tmp_data['ФИО2'] != "" and tmp_data['_Фвремя2'] == '':
            return False
        return True

    def load_template_chose_nar(self):
        rez = []
        common_сouples = []
        common_сouples.extend(self.couples)
        if self.my_parts_couples:
            common_сouples.extend(self.my_parts_couples)

        set_nnars = set([_.snum_nar for _ in common_сouples])

        nnars = list(set_nnars)
        ALIASES = {'Пномер': 'Наряд',
                   '""': 'Удален',

                   'Дата': 'От',
                   'ФИО': 'ФИО',
                   'ФИО2': 'ФИО2',
                   'Фвремя': '_Фвремя',
                   'Фвремя2': '_Фвремя2',

                   'Норма_времени': 'Норма\nвремени',
                   'Подтвержд_вып_дата': 'Подтвержд. дата',
                   'Примечание': 'Примечание',
                   }
        dict_nars = F.deploy_dict_c(CSQ.custom_request_c(CFG.Config.project.db_naryad,
                                                         f"""SELECT {','.join([f'{k} AS "{v}"' for k, v in ALIASES.items()])} FROM naryad WHERE 
                            Пномер in ({CSQ.prepare_list_to_tuple(nnars)});""",
                                                         rez_dict=True), 'Наряд')

        for couple in common_сouples:
            if couple.snum_nar not in dict_nars:
                tmp_data = {v: '' for v in ALIASES.values()}
                tmp_data['Наряд'] = couple.snum_nar
                tmp_data['Удален'] = CEMOJ.СтатусыПроизводства.error.symbol
            else:
                tmp_data = copy.deepcopy(dict_nars[couple.snum_nar])
            closed_state = ''
            if self._is_closed_nar(tmp_data):
                closed_state = CEMOJ.СтатусыПроизводства.success.symbol

            tmp_data = F.insert_key_to_dict(tmp_data, 0, 'Кол-во', couple.count_nar)
            tmp_data = F.insert_key_to_dict(tmp_data, 1, '_snum_couple', couple.id)
            tmp_data = F.insert_key_to_dict(tmp_data, 1, 'Наряд', couple.snum_nar)
            tmp_data = F.insert_key_to_dict(tmp_data, 9, 'Завершен', closed_state)
            rez.append(tmp_data)

        for it in rez:
            it['Наряд'] = f"{CEMOJ.ДокументыДанные.document.symbol} {it['Наряд']}"
        if rez:
            return rez
        else:
            return [['Количество', '_snum_couple', 'Завершен', *(ALIASES.values())]]

    def calc_count_composite(self, DICT_DOLGN_ETAP, DICT_EMPLOEE_FULL, DICT_OPER_NAME, *args) -> int:
        if self.parts:
            if self.is_coupled_parts:
                self.aviable_to_composite = 0
                return 0
        if self.is_coupled:
            self.aviable_to_composite = 0
            return 0
        template = self.calc_composite_templ(DICT_DOLGN_ETAP, DICT_EMPLOEE_FULL, DICT_OPER_NAME)
        count = sum([_['Кол-во'] for _ in template])
        self.aviable_to_composite = count
        return count

    def calc_composite_templ(self: Composition_poz, 
                             DICT_DOLGN_ETAP, 
                             DICT_EMPLOEE_FULL, 
                             DICT_OPER_NAME,
                             registered_count_per_dse=None) -> list[dict]:
        text = f'''SELECT
                пл_оуп.НомПл as KPL, 
                пл_оуп.Номенклатура_ЕРП as Номенклатура_ЕРП, 
                plan.Позиция, 
                   знпр."№проекта" as proj,
                   знпр."№ERP" as erp,
                   mk.Дата as ДатаМК,
                   naryad.*
                    
                     FROM знпр 
                     INNER JOIN пл_оуп ON пл_оуп.Пномер_ЗП == знпр.s_num 
                     INNER JOIN plan ON plan.Пномер == пл_оуп.НомПл 
                     INNER JOIN mk ON пл_оуп.НомПл = mk.НомКплан 
                     INNER JOIN naryad ON naryad.Номер_мк = mk.Пномер 
                     where mk.Пномер = {self.mk}
                   ;
                   '''
        data = CSQ.custom_request_c(CFG.Config.project.db_kplan, text, rez_dict=True,
                                    attach_dbs=(CFG.Config.project.db_naryad))
        if data == []:
            CQT.msgbox(f'Не найдено подходящих МК')
            return []
        naryads: list[Naryads] = []
        for item in data:
            naryads.append(Naryads(item,
                                   dict_dolgn_etap=
                                   DICT_DOLGN_ETAP,
                                   dict_empl=DICT_EMPLOEE_FULL,
                                   dict_opers=DICT_OPER_NAME))
        template = []

        aim_code_oper = self.calc_code_oper()
        if aim_code_oper is None:
            aim_code_oper = self.parent.oper_code

        for nar in naryads:
            for param in nar.params_o:
                naim = param.Наименование
                nn = param.НН
                id = param.ДСЕ_ID
                if self.id_dse_mk_hand_compare:
                    if id != self.id_dse_mk_hand_compare:
                        continue
                tmp_count = copy.deepcopy(param.Опер_колво)
                tmp_emo_parts = ''
                if registered_count_per_dse:
                    tmp_count =registered_count_per_dse * tmp_count
                    tmp_emo_parts = CEMOJ.ДокументыДанные.parts
                name_oper = param.Операции_имя
                if name_oper not in DICT_OPER_NAME:
                    print(f'{name_oper} not found in db')
                    continue
                oper_code = DICT_OPER_NAME[name_oper]['kod']
                if nn == self.nn_compare and oper_code == aim_code_oper:
                    for couple in self.couples:
                        if (couple.id_dse == param.ДСЕ_ID and couple.snum_nar == nar.Пномер and
                                param.Операции_номер == couple.n_oper):
                            tmp_count -= couple.count_nar
                    if self.parts_couples:
                        for couple in self.parts_couples:
                            if (couple.id_dse == param.ДСЕ_ID and couple.snum_nar == nar.Пномер and
                                    param.Операции_номер == couple.n_oper):
                                tmp_count -= couple.count_nar

                    if not tmp_count:
                        continue
                    template.append({
                        'Проект': nar.proj,
                        'ЗП': nar.erp,
                        'КПЛ': nar.KPL,
                        'поз.': nar.Позиция,
                        'Изделие': nar.Номенклатура_ЕРП,
                        'МК': nar.Номер_мк,
                        'Наряд': nar.Пномер,
                        'Норма_времени': nar.Норма_времени,
                        'Распред_дата': nar.Распред_дата,
                        'ФИО': nar.ФИО,
                        'ФИО2': nar.ФИО2,
                        'Примечание': nar.Примечание,
                        'N ДСЕ': param.ДСЕ_ID,
                        'Наименование': naim,
                        'Номер': nn,
                        '№ Опер.': param.Операции_номер,
                        'Код опер.': oper_code,
                        'Имя опер.': name_oper,
                        'Кол-во': tmp_count,
                        'Частей': tmp_emo_parts,
                        'Выбрано шт.': '',
                    })
        return template

    @CQT.onerror
    def calc_count_create(self, *args) -> int:
        if self.parts:
            if self.is_coupled_parts:
                self.aviable_to_create = 0
                return 0
        if self.is_coupled:
            self.aviable_to_create = 0
            return 0
        template = self.calc_composite_create_templ()
        count = sum([_['Доступно'] for _ in template])
        self.aviable_to_create = count
        return count

    @CQT.onerror
    def calc_count_by_mk(self, *args) -> int:
        if self.count_by_mk is not None:
            return self.count_by_mk
        template = self.calc_all_templ()
        count = sum([_['Количество'] for _ in template])
        self.count_by_mk = count
        return count

    def calc_composite_create_templ(self: Composition_poz) -> list[dict]:
        template = []  # Naryads(165205,CFG.Config.project.db_naryad,None,CFG.Config.project.db_users)
        res = self.res_o
        if res is None:
            CQT.msgbox(f'ResSpec is None')
            raise Exception
        for dse in res.data:
            id = dse.Номерпп
            if self.id_dse_mk_hand_compare:
                if id != self.id_dse_mk_hand_compare:
                    continue
            if not dse.Номенклатурный_номер == self.nn_compare:
                continue
            for oper in dse.Операции:
                if not oper.Опер_код == self.parent.oper_code:
                    continue
                available = dse.Количество - oper.Освоено  # available = 2
                if available:
                    template.append({
                        'МК': res.mk.Пномер,
                        '_ДСЕ ID': dse.Номерпп,
                        'ДСЕ Наим.': dse.Наименование,
                        'ДСЕ НН': dse.Номенклатурный_номер,
                        'Опер. Код': oper.Опер_код,
                        'Опер. Наименование': oper.Опер_наименование,
                        'Опер. Номер': oper.Опер_номер,
                        'Опер. Tпз': oper.Опер_Тпз,
                        'Опер. Tшт': oper.Опер_Тшт_ед,
                        'КОИД': oper.Опер_КОИД,
                        '_Опер. Проф.Код': oper.Опер_профессия_код,
                        '_Опер. Проф.': oper.Опер_профессия_наименование,
                        'Доступно': available,
                        'Выбрано шт.': ''
                    })
        return template

    def calc_all_templ(self: Composition_poz) -> list[dict]:
        template = []  # Naryads(165205,CFG.Config.project.db_naryad,None,CFG.Config.project.db_users)
        res = self.res_o
        if res is None:
            CQT.msgbox(f'ResSpec is None')
            raise Exception
        for dse in res.data:
            id = dse.Номерпп
            if self.id_dse_mk_hand_compare:
                if id != self.id_dse_mk_hand_compare:
                    continue
            if not dse.Номенклатурный_номер == self.nn_compare:
                continue
            for oper in dse.Операции:
                if not oper.Опер_код == self.parent.oper_code:
                    continue

                template.append({
                    'МК': res.mk.Пномер,
                    '_ДСЕ ID': dse.Номерпп,
                    'ДСЕ Наим.': dse.Наименование,
                    'ДСЕ НН': dse.Номенклатурный_номер,
                    'Опер. Код': oper.Опер_код,
                    'Опер. Наименование': oper.Опер_наименование,
                    'Опер. Номер': oper.Опер_номер,
                    'Опер. Tпз': oper.Опер_Тпз,
                    'Опер. Tшт': oper.Опер_Тшт_ед,
                    'КОИД': oper.Опер_КОИД,
                    '_Опер. Проф.Код': oper.Опер_профессия_код,
                    '_Опер. Проф.': oper.Опер_профессия_наименование,
                    'Количество': dse.Количество,
                    'Выбрано шт.': ''
                })
        return template

    def upload(self):
        data = [self.id_file, self.dse, self.count, self.proj, self.py, self.mk, self.id_dse_mk_hand_compare]
        fields = f'id_file, dse, count, proj, py, mk, id_dse_mk_hand_compare'
        if self.id is None:
            result = CSQ.custom_request_c(CFG.Config.project.db_naryad, f"""INSERT INTO naryad_composit_poz
                                      ({fields})
                                      VALUES ({CSQ.questions_for_mask(data)}) RETURNING id""", list_of_lists_c=data,
                                          rez_dict=True)
            self.id = result[0]['id']
        else:
            result = CSQ.custom_request_c(CFG.Config.project.db_naryad, f"""UPDATE naryad_composit_poz
                        SET  ({fields})
                            = ({CSQ.questions_for_mask(data)})
                                    WHERE id = {self.id} """, list_of_lists_c=data, rez_dict=True)
        if result:
            return True
        return False


class Tree_unique():
    def __init__(self):
        self.fields: list[Tree_unique_field] = []
        self.rows: list[Tree_unique_row] = []
        self.tree_q: QtWidgets.QTreeWidget | None = None
        self._state_dict: dict | None = None

    def hide(self, field: Tree_unique_field, val: bool = True):
        self.tree_q.setColumnHidden(field.idx, val)

    def _save_tree_state(self):
        tree_widget: QtWidgets.QTreeWidget = self.tree_q
        state_dict = {}
        f = self.get_primary_field()

        def traverse(item):
            state_dict[item.text(f.idx)] = item.isExpanded()
            for i in range(item.childCount()):
                traverse(item.child(i))

        for i in range(tree_widget.topLevelItemCount()):
            traverse(tree_widget.topLevelItem(i))
        self._state_dict = state_dict

    def fill_tree(self, tree_q: QtWidgets.QTreeWidget):
        self.tree_q: QtWidgets.QTreeWidget = tree_q
        self.tree_q.blockSignals(True)
        self.rows.sort(key=lambda x: (x.get(self.get_field('_tbl')), x.lvl))

        self._save_tree_state()

        tree_q.setColumnCount(len(self.fields))
        iter = 0
        for f in self.fields:
            tree_q.headerItem().setText(iter, f.name)
            iter += 1
        tree_q.clear()

        def add_item(tree, row: Tree_unique_row, parent=None):

            if parent:
                item_obj = QtWidgets.QTreeWidgetItem(parent, row.get_vals())
            else:
                item_obj = QtWidgets.QTreeWidgetItem(tree, row.get_vals())

            for i, f in enumerate(row.vals.keys()):
                if f in row.tooltips:
                    item_obj.setToolTip(i, row.tooltips[f])

                r, g, b = row.propery.color_font.rgb
                if f.propery.color_font:
                    r, g, b = f.propery.color_font.rgb
                color = QtGui.QColor.fromRgb(int(r), int(g), int(b))
                item_obj.setForeground(i, color)

                r = g = b = '244'
                if not row.odd:
                    r, g, b = row.propery.color_background.rgb
                    if f.propery.color_background:
                        r, g, b = f.propery.color_background.rgb
                else:
                    r, g, b = row.propery.color_background_odd.rgb
                    if f.propery.color_background_odd:
                        r, g, b = f.propery.color_background_odd.rgb

                color = QtGui.QColor.fromRgb(int(r), int(g), int(b))
                item_obj.setBackground(i, color)

                font = item_obj.font(i)

                bold_font = row.propery.bold_font
                if f.propery.bold_font is not None:
                    bold_font = f.propery.bold_font
                font.setBold(bold_font)

                italic_font = row.propery.italic_font
                if f.propery.italic_font is not None:
                    italic_font = f.propery.italic_font
                font.setItalic(italic_font)

                size_font = row.propery.size_font
                if f.propery.size_font is not None:
                    size_font = f.propery.size_font
                font.setPointSize(size_font)

                item_obj.setFont(i, font)

            if parent:
                parent.addChild(item_obj)
            else:
                tree.addTopLevelItem(item_obj)
            return item_obj

        dict_levels = dict()
        base_lvl = 0
        for row in self.rows:
            lvl = row.lvl
            if lvl == base_lvl:
                current_item_tree = add_item(tree_q, row)
                dict_levels[lvl] = current_item_tree
            if lvl > base_lvl:
                current_item_tree = add_item(tree_q, row, dict_levels[lvl - 1])
                dict_levels[lvl] = current_item_tree

        self._restore_tree_state()

        self.tree_q.blockSignals(False)

    def _restore_tree_state(self, ):
        tree_widget = self.tree_q
        state_dict = self._state_dict
        f = self.get_primary_field()

        def set_expanded(item):
            if item.text(f.idx) in state_dict:
                if state_dict[item.text(f.idx)]:
                    item.setExpanded(True)
                else:
                    item.setExpanded(False)
            for i in range(item.childCount()):
                set_expanded(item.child(i))

        for i in range(tree_widget.topLevelItemCount()):
            set_expanded(tree_widget.topLevelItem(i))

    def gui_expand(self):
        self.tree_q.expandAll()

    def get_field(self, name) -> Tree_unique_field | None:
        for f in self.fields:
            if f.name == name:
                return f

    def get_primary_field(self) -> Tree_unique_field | None:
        for f in self.fields:
            if f.primary:
                return f

    def add_field(self, name: str,
                  color_font: str = None,
                  color_background: str = None,
                  color_background_odd: str = None,
                  bold_font: bool = None,
                  italic_font: bool = None,
                  size_font: int = None,
                  primary: bool = False) -> Tree_unique_field:
        prop = Tree_unique_property(color_font, color_background, color_background_odd,
                                    bold_font, italic_font, size_font)
        idx = len(self.fields)
        field = Tree_unique_field(self, name, prop, primary)
        field.idx = idx
        self.fields.append(field)
        return field

    def add_row(self, lvl: int,
                tooltip: str,
                color_font='10;10;10',
                color_background='254;254;254',
                color_background_odd='254;254;254',
                bold_font=False,
                italic_font=False,
                size_font=10, ) -> Tree_unique_row:
        prop = Tree_unique_property(color_font, color_background, color_background_odd,
                                    bold_font, italic_font, size_font)
        row = Tree_unique_row(self, lvl,
                              tooltip, prop)
        odd = False
        if len(self.rows) % 2:
            odd = True
            row.odd = odd
        self.rows.append(row)
        return row


class Tree_unique_row():
    def __init__(self,
                 parent: Tree_unique,
                 lvl: int,
                 tooltip: str,
                 propery: Tree_unique_property
                 ):
        self.parent: Tree_unique = parent
        self.lvl: int = lvl
        self.vals: dict[Tree_unique_field, any] = {f: '' for f in self.parent.fields}
        self.tooltips: dict[Tree_unique_field, any] = {f: None for f in self.parent.fields}
        self.propery: Tree_unique_property = propery
        self.odd: bool = False
        self.tooltip: str = tooltip
        pass

    def __setattr__(self, key, value):
        super().__setattr__(key, value)
        if value is None:
            return
        if key in ('tooltip'):
            self._set_tooltip_on_first_column()

    def _set_tooltip_on_first_column(self):
        for k, v in self.tooltips.items():
            if v is not None:
                return
            self.tooltips[k] = self.tooltip
            return

    def get(self, field: Tree_unique_field):
        return self.vals[field]

    def add_val(self, field: Tree_unique_field, val, tooltip: str | None = None):

        if self.tooltip and not tooltip:
            self.tooltips[field] = tooltip
        if tooltip:
            self.tooltips[field] = tooltip
        self.vals[field] = val

    def get_vals(self) -> list[str]:
        return [str(val) for val in self.vals.values()]


class Tree_unique_property():
    def __init__(self,
                 color_font: str = '10;10;10',
                 color_background: str = '254;254;254',
                 color_background_odd: str = '254;254;254',
                 bold_font: bool = False,
                 italic_font: bool = False,
                 size_font: int = 10,
                 ):
        self.color_font: Color | None = Color(color_font)
        self.color_background: Color | None = Color(color_background)
        self.color_background_odd: Color | None = Color(color_background_odd)
        self.bold_font: bool | None = bold_font
        self.italic_font: bool | None = italic_font
        self.size_font: int | None = size_font


class Tree_unique_field():
    def __init__(self,
                 parent: Tree_unique,
                 name: str,
                 propery: Tree_unique_property,
                 primary=False
                 ):
        self.name: str = name
        self.parent: Tree_unique = parent
        self.propery: Tree_unique_property = propery
        self.idx: int | None = None
        self.primary: bool = primary

    def __repr__(self):
        return f'{self.idx}. {self.name}{" PRIM" if self.primary else ""}'


class ActionDevMenu:
    def __init__(self, app_self, menu_name="menu_dev", menu_title="Dev"):
        """
        Инициализация меню разработчика.

        :param menu_name: имя атрибута меню (objectName)
        :param menu_title: отображаемый заголовок меню
        """
        self.main_window = app_self
        self.ui = self.main_window.ui
        self.menubar = self.ui.menubar
        self.menu_name = menu_name
        self.menu_title = menu_title

        # Создаём меню и привязываем к ui
        menu = QtWidgets.QMenu(self.menubar)
        menu.setEnabled(True)
        menu.setObjectName(self.menu_name)
        menu.setTitle(self.menu_title)

        self.ui.__setattr__(self.menu_name, menu)
        self.menubar.addMenu(menu)
        self.add_change_user()
        self.add_reset_user()
        self.add_permission_mngr()

    def add_change_user(self):
        self.add_action('Зайти под юзером', self._tbl_change_user)

    def add_permission_mngr(self):
        self.add_action('Редактор прав', self._permission_mngr)

    def add_reset_user(self):
        self.add_action('Зайти под собой', partial(self._tbl_change_user, True))

    def _permission_mngr(self, app_self):
        permission_change(app_self)


    def _tbl_change_user(self, app_self, reset=False):
        if reset:
            fio_or_ref = F.user_full_namre()
        else:
            users = CSQ.custom_request_c(CFG.Config.project.db_users,
                                         f"""SELECT * FROM employee WHERE Статус != 'Увольнение' AND Компания = '{CFG.Config.place.Имя}';""")
            selectd_user_data = CQT.msgboxg_get_table(app_self, f"Выберите пользователя", users,
                                                      selection_from_tbl=True,
                                                      styleSheet=CQT.MES_CSS, selectRows=True, ExtendedSelection=False)
            if not selectd_user_data:
                return
            fio_or_ref = selectd_user_data['ID_ФизЛица']
        CFG.Config.user_config.init_employee(fio_or_ref)
        if CFG.Config.user_config._is_developer_by_user:
            CFG.Config.user_config.user_mode = ''
        else:
            CFG.Config.user_config.user_mode = F.now("%Y-%m-%d")

        CFG.Config.user_config.update_window_title()

    def add_action(self, name_action: str, fnc: object):
        """
        Добавляет пункт подменю.

        :param name_action: отображаемое имя пункта меню
        :param fnc: функция-обработчик (принимает self/ui как первый аргумент)
        """
        pep_name = F.to_pep8_name(f'auto_sub_action_{name_action}')

        action = QtWidgets.QAction(f"{name_action}", self.menubar)
        action.setCheckable(False)
        action.setEnabled(True)
        action.triggered.connect(lambda: fnc(self.main_window))  # <-- основной self

        self.ui.__setattr__(pep_name, action)

        menu = self.ui.__getattribute__(self.menu_name)
        menu.addAction(self.ui.__getattribute__(pep_name))

    def add_separator(self):
        """Добавляет разделитель в меню."""
        menu = self.ui.__getattribute__(self.menu_name)
        menu.addSeparator()

class SimpClsErpZP(F._SimpMeta):
    ЗаказКлиента: str
    АвторНаименование: str
    ЗаказКлиентаДата: str
    ЗаказКлиентаСтатус: str
    ЗаказКлиентаДопКоммент: str
    Состояние: str
    ЗаказКлиента_ref: str
    ЗаказНаСборку: str
    ЗаказНаПроизводство: None
    ЗаказНаПроизводствоДата: None
    ЗаказНаПроизводствоСтатус: None
    ЗаказНаПроизводство_ref: None
    Номенклатура: None
    Спецификация: None
    Номенклатура_ref: None
    КПЛ: str
    passed: bool

    @staticmethod
    def prepare(it:dict)->dict:
        for k,v in it.items():
            if F.is_date(v,"%Y-%m-%dT%H:%M:%S"):
                it[k] = F.dateStrToStr(v,"%Y-%m-%dT%H:%M:%S","%d.%m.%Y %H:%M:%S")
        return it

class BondsZpKpl():

    def __init__(self,date_start:datetime.datetime):
        self._date_start:datetime.datetime = date_start
        self.erp_data:list[SimpClsErpZP] = []
        self.err:bool = False

    class SimpClsMesZpNomenRef(F._SimpMeta):
        НомПл: int
        Номенклатура_ЕРП: str
        Номенклатура_ЕРП_ref: str
        Ref_Key_py: str

    def template(self)->list[dict]:
        return [_.to_dict() for _ in self.erp_data]


    def load(self):
        self._load_from_1C()
        if self.err:
            return
        self.сompare_with_mes()

        return self.template()

    def сompare_with_mes(self):
        data = CSQ.custom_request_c(CFG_prj.db_kplan, f"""
        SELECT 
        пл_оуп.НомПл,
        пл_оуп.Номенклатура_ЕРП,
        пл_оуп.Номенклатура_ЕРП_ref,
        знпр.Ref_Key_py
        from пл_оуп 
        INNER JOIN знпр ON знпр.s_num == пл_оуп.Пномер_ЗП
        """,rez_dict=True)
        dict_data_mes = F.grouping_list_dicts(data,"Ref_Key_py")
        dict_data_mes_o = {k : [BondsZpKpl.SimpClsMesZpNomenRef._from_dict(_) for _ in v] for k,v in dict_data_mes.items()}
        report_info = CSQ.custom_request_c(CFG_prj.db_kplan, f"""SELECT 
                                client_order_Key,
                                pass,
                                comment_pdo
                        FROM zk_report_info
                        """, rez_dict=True)
        dict_report_info = F.deploy_dict_c(report_info, 'client_order_Key')


        for it in self.erp_data:
            if it.ЗаказКлиента_ref in dict_report_info:
                it.passed = dict_report_info[it.ЗаказКлиента_ref]['pass']
                it.ЗаказКлиентаДопКоммент = dict_report_info[it.ЗаказКлиента_ref]['comment_pdo']

            if it.ЗаказНаПроизводство_ref not in dict_data_mes_o:
                continue
            mes_o:list[BondsZpKpl.SimpClsMesZpNomenRef] = dict_data_mes_o[it.ЗаказНаПроизводство_ref]

            for poz in mes_o:
                if it.Номенклатура_ref == poz.Номенклатура_ЕРП_ref:
                    it.КПЛ = poz.НомПл
                    break


    def _load_from_1C(self):
        self.err: bool = False
        key_org = CFG.Config.place.Организация_Key
        #ЗаказКлиентаАвтор
        wet_req_text = f"""
                
                
                    
                ВЫБРАТЬ
    ЗаказКлиента.Ссылка КАК Ссылка
ПОМЕСТИТЬ ВТ_отбор
ИЗ
    Документ.ЗаказКлиента КАК ЗаказКлиента
ГДЕ
    ЗаказКлиента.ПометкаУдаления = ЛОЖЬ
    И ЗаказКлиента.Проведен = ИСТИНА
    И ЗаказКлиента.Организация = &Организация
    И ЗаказКлиента.Дата >= {F.datetostr(self._date_start,"ДАТАВРЕМЯ(%Y, %m, %d, %H, %M, %S)")}
    И НЕ(ЗаказКлиента.Статус = ЗНАЧЕНИЕ(Перечисление.СтатусыЗаказовКлиентов.Закрыт)
                ИЛИ ЗаказКлиента.Статус = ЗНАЧЕНИЕ(Перечисление.СтатусыЗаказовКлиентов.НеСогласован))
;

////////////////////////////////////////////////////////////////////////////////
ВЫБРАТЬ
    ВТ_отбор.Ссылка КАК ЗаказКлиента,
    ЗаказНаПроизводство2_2Продукция.Ссылка КАК ЗаказНаПроизводствоПродукция,
    ЗаказНаПроизводство2_2Продукция.Номенклатура КАК ЗаказНаПроизводствоПродукцияНоменклатура,
    ЗаказНаПроизводство2_2Продукция.Спецификация КАК ЗаказНаПроизводствоПродукцияСпецификация,
    ЗаказНаСборку.Ссылка КАК ЗаказНаСборку,
    "по_ЗСБ" КАК Тип_в
ПОМЕСТИТЬ ВТ_по_ЗСБ
ИЗ
    ВТ_отбор КАК ВТ_отбор
        ВНУТРЕННЕЕ СОЕДИНЕНИЕ Документ.ЗаказНаСборку КАК ЗаказНаСборку
        ПО (ЗаказНаСборку.ДокументОснование = ВТ_отбор.Ссылка)
            И (ЗаказНаСборку.ПометкаУдаления = ЛОЖЬ)
        ЛЕВОЕ СОЕДИНЕНИЕ Документ.ЗаказНаПроизводство2_2.Продукция КАК ЗаказНаПроизводство2_2Продукция
        ПО (ЗаказНаПроизводство2_2Продукция.Ссылка.ДокументОснование = ЗаказНаСборку.Ссылка)
            И (ЗаказНаПроизводство2_2Продукция.Ссылка.ПометкаУдаления = ЛОЖЬ)
;

////////////////////////////////////////////////////////////////////////////////
ВЫБРАТЬ
    ВТ_отбор.Ссылка КАК ЗаказКлиента,
    ЗаказНаПроизводство2_2Продукция.Ссылка КАК ЗаказНаПроизводствоПродукция,
    ЗаказНаПроизводство2_2Продукция.Номенклатура КАК ЗаказНаПроизводствоПродукцияНоменклатура,
    ЗаказНаПроизводство2_2Продукция.Спецификация КАК ЗаказНаПроизводствоПродукцияСпецификация,
    "" КАК ЗаказНаСборку,
    "по_ЗП" КАК Тип_в
ПОМЕСТИТЬ ВТ_по_ЗП
ИЗ
    ВТ_отбор КАК ВТ_отбор
        ЛЕВОЕ СОЕДИНЕНИЕ Документ.ЗаказНаПроизводство2_2.Продукция КАК ЗаказНаПроизводство2_2Продукция
        ПО (ЗаказНаПроизводство2_2Продукция.Ссылка.ДокументОснование = ВТ_отбор.Ссылка)
            И (ЗаказНаПроизводство2_2Продукция.Ссылка.ПометкаУдаления = ЛОЖЬ)
ГДЕ
    НЕ ВТ_отбор.Ссылка В
                (ВЫБРАТЬ
                    ЗП.ЗаказКлиента
                ИЗ
                    ВТ_по_ЗСБ КАК ЗП)
;

////////////////////////////////////////////////////////////////////////////////
ВЫБРАТЬ
    ВТ_по_ЗП.ЗаказКлиента КАК ЗаказКлиента,
    ВТ_по_ЗП.ЗаказНаПроизводствоПродукция КАК ЗаказНаПроизводствоПродукция,
    ВТ_по_ЗП.ЗаказНаПроизводствоПродукцияНоменклатура КАК ЗаказНаПроизводствоПродукцияНоменклатура,
    ВТ_по_ЗП.ЗаказНаПроизводствоПродукцияСпецификация КАК ЗаказНаПроизводствоПродукцияСпецификация,
    ВТ_по_ЗП.ЗаказНаСборку КАК ЗаказНаСборку,
    ВТ_по_ЗП.Тип_в КАК Тип_в
ПОМЕСТИТЬ ВТ_итоги
ИЗ
    ВТ_по_ЗП КАК ВТ_по_ЗП

ОБЪЕДИНИТЬ ВСЕ

ВЫБРАТЬ
    ВТ_по_ЗСБ.ЗаказКлиента,
    ВТ_по_ЗСБ.ЗаказНаПроизводствоПродукция,
    ВТ_по_ЗСБ.ЗаказНаПроизводствоПродукцияНоменклатура,
    ВТ_по_ЗСБ.ЗаказНаПроизводствоПродукцияСпецификация,
    ВТ_по_ЗСБ.ЗаказНаСборку,
    ВТ_по_ЗСБ.Тип_в
ИЗ
    ВТ_по_ЗСБ КАК ВТ_по_ЗСБ
;

////////////////////////////////////////////////////////////////////////////////
ВЫБРАТЬ
    ВТ_итоги.ЗаказКлиента.Номер КАК ЗаказКлиента,
    ВТ_итоги.ЗаказКлиента.Автор.Наименование КАК АвторНаименование,
    ВТ_итоги.ЗаказКлиента.Ссылка.Дата КАК ЗаказКлиентаДата,
    ПРЕДСТАВЛЕНИЕ(ВТ_итоги.ЗаказКлиента.Статус) КАК ЗаказКлиентаСтатус,
    ВЫБОР
        КОГДА НЕ ВТ_итоги.ЗаказКлиента.Ссылка.Проведен
            ТОГДА ПРЕДСТАВЛЕНИЕ(ЗНАЧЕНИЕ(Перечисление.СостоянияЗаказовКлиентов.ПустаяСсылка))
        ИНАЧЕ ЕСТЬNULL(ПРЕДСТАВЛЕНИЕ(СостоянияЗаказовКлиентов.Состояние), ПРЕДСТАВЛЕНИЕ(ЗНАЧЕНИЕ(Перечисление.СостоянияЗаказовКлиентов.Закрыт)))
    КОНЕЦ КАК Состояние,
    "" КАК ЗаказКлиентаДопКоммент,
    ПРЕДСТАВЛЕНИЕ(УНИКАЛЬНЫЙИДЕНТИФИКАТОР(ВТ_итоги.ЗаказКлиента.Ссылка)) КАК ЗаказКлиента_ref,
    ПРЕДСТАВЛЕНИЕ(ВТ_итоги.ЗаказНаСборку) КАК ЗаказНаСборку,
    ВТ_итоги.ЗаказНаПроизводствоПродукция.Ссылка.Ссылка.Номер КАК ЗаказНаПроизводство,
    ВТ_итоги.ЗаказНаПроизводствоПродукция.Ссылка.Дата КАК ЗаказНаПроизводствоДата,
    ПРЕДСТАВЛЕНИЕ(ВТ_итоги.ЗаказНаПроизводствоПродукция.Ссылка.Статус) КАК ЗаказНаПроизводствоСтатус,
    ПРЕДСТАВЛЕНИЕ(УНИКАЛЬНЫЙИДЕНТИФИКАТОР(ВТ_итоги.ЗаказНаПроизводствоПродукция.Ссылка.Ссылка)) КАК ЗаказНаПроизводство_ref,
    ПРЕДСТАВЛЕНИЕ(ВТ_итоги.ЗаказНаПроизводствоПродукцияНоменклатура) КАК Номенклатура,
    ПРЕДСТАВЛЕНИЕ(УНИКАЛЬНЫЙИДЕНТИФИКАТОР(ВТ_итоги.ЗаказНаПроизводствоПродукцияНоменклатура)) КАК Номенклатура_ref,
    "" КАК КПЛ,
    ПРЕДСТАВЛЕНИЕ(ВТ_итоги.ЗаказНаПроизводствоПродукцияСпецификация) КАК Спецификация,
    0 КАК passed
ИЗ
    ВТ_итоги КАК ВТ_итоги
        ЛЕВОЕ СОЕДИНЕНИЕ РегистрСведений.СостоянияЗаказовКлиентов КАК СостоянияЗаказовКлиентов
        ПО (СостоянияЗаказовКлиентов.Заказ = ВТ_итоги.ЗаказКлиента)

УПОРЯДОЧИТЬ ПО
    ЗаказКлиентаДата
                                    """
        refs = APIERP.Refs_wet(wet_req_text)
        ref_res = APIERP.Ref_wet('Организация', 'Справочники.Организации', key_org)
        refs.add_ref(ref_res)

        key, data_rez = APIERP.get_wet_request(wet_req_text, refs=refs)

        if key == 200:
            self.erp_data = [SimpClsErpZP._from_dict(_) for _ in data_rez['data']]
        else:
            self.err = key

    @staticmethod
    def set_zk_passed(ref_zk,val:bool)->bool:
        return CSQ.custom_request_c(CFG_prj.db_kplan,
                 f"""
            INSERT INTO zk_report_info (client_order_Key, pass)
        VALUES (?, ?)
        ON CONFLICT(client_order_Key) DO UPDATE SET
            client_order_Key = excluded.client_order_Key,
            pass = excluded.pass;
        
        """,list_of_lists_c=[[ref_zk,F.valm(val)]]
                             )

    @staticmethod
    def set_zk_comment(ref_zk,val:str)->bool:
        return CSQ.custom_request_c(CFG_prj.db_kplan,
                 f"""
            INSERT INTO zk_report_info (client_order_Key, comment_pdo)
        VALUES (?, ?)
        ON CONFLICT(client_order_Key) DO UPDATE SET
            client_order_Key = excluded.client_order_Key,
            comment_pdo = excluded.comment_pdo;
        
        """,list_of_lists_c=[[ref_zk,F.sanitize_text(val)]]
                             )

if __name__ == "__main__":
    pass
    # db_naryd = r'SRV:Naryad.db'
    # db_resxml = r'SRV:BD_resxml.db'
    # mk = Marshrut_cards(1974,db_naryd,db_resxml)

# PLACE = Organization(CFG.Config.project.db_naryad, organization_str= CFG.Config.user_config.Organization['Значение'])


DICT_STATUS_OUT = {1: 'К оценке', 2: 'Принято', 3: 'Отклонено', 4: 'Подготовка'}

DICT_NAME_SQL = {'tkp': {'s_nom': 'Порядковый номер',
                         'date_create': 'Дата создания',
                         'user_create': 'Создал',
                         'type_tkp': 'Тип ТКП',
                         'name_tkp': 'Наименование ТКП',
                         'nnom_tkp': 'Номер ТКП',
                         'dir_rkd': 'Путь до ВО',
                         'status': 'Статус',
                         'nnom_izd': 'Номер изделия',
                         'resp_technolog': 'Ответственный технолог',
                         'date_mk': 'Дата создания МК',
                         'date_res': 'Дата создания ресурсной',
                         'name_res': 'Наименование ресурсной ЕРП',
                         'weight_wh_pki': 'Вес c ПКИ'},
                 'versions_res_mat':
                     {
                         's_num': 'Пномер',
                         'num_kpl': 'НомерКПЛ',
                         'date_version': 'ДатаВерсия',
                         'data': 'Файл',
                         'primech': 'Примечание',
                         'active': "Активная",
                         'user': 'Пользователь',
                         'ind': 'ИдентификаторВерсииРесурсной',

                     }
                 }


# for key1 in DICT_TYPE_OTK_BRAK.keys():
#    for key2 in DICT_TYPE_OTK_BRAK[key1].keys():
#        for item in DICT_TYPE_OTK_BRAK[key1][key2]:
#            print("$".join([key1,key2,item]) )

@CQT.onerror
def LIST_NEGRUZ_DSE(db_nomen: str):
    poki = CFG.Config.place.poki
    return CSQ.custom_request_c(
        db_nomen,
        f'SELECT Имя FROM ТипДсе WHERE poki = {poki} AND Вкл = 0',
        hat_c=False,
        one_column=True
    )


@CQT.onerror
def DICT_RC_TBL(db_users):  # 27.01.2026
    current_org_id = CFG.Config.place.poki
    custom_request_c = f"""SELECT rm."Пномер",
                                   pc.adress AS "Расположение",
                                   rc."Имя" AS "РЦ",
                                   rm."Прозвище",
                                   eq."Наименование" || ' ' || eq."Инв_номер" AS "Оборудование",
                                   pr.имя AS "Профессия_рм",

                                   COALESCE(e1."Должность", '') AS "Должность_1см",
                                   COALESCE(e1."ФИО", '') AS "ФИО_1см",
                                   COALESCE(sw1.employee_id, 1) AS "Пномер_emp1",
                                   COALESCE(sw1.time_start, '07:00') AS "Время_начала_1",
                                   COALESCE(sw1.time_end,   '15:30') AS "Время_конца_1",
                                   COALESCE(sw1."Нераб_мин", 75) AS "Нераб_мин1",
                                   COALESCE(sw1."Между_нар_мин", 40) AS "Между_нар_мин1",
                                   COALESCE(sw1."Коэфф_производит", 1) AS "Коэфф_производит1",

                                   COALESCE(e2."Должность", '') AS "Должность_2см",
                                   COALESCE(e2."ФИО", '') AS "ФИО_2см",
                                   COALESCE(sw2.employee_id, 1) AS "Пномер_emp2",
                                   COALESCE(sw2.time_start, '15:30') AS "Время_начала_2",
                                   COALESCE(sw2.time_end,   '23:59') AS "Время_конца_2",
                                   COALESCE(sw2."Нераб_мин", 75) AS "Нераб_мин2",
                                   COALESCE(sw2."Между_нар_мин", 40) AS "Между_нар_мин2",
                                   COALESCE(sw2."Коэфф_производит", 0.9) AS "Коэфф_производит2",

                                   COALESCE(e3."Должность", '') AS "Должность_3см",
                                   COALESCE(e3."ФИО", '') AS "ФИО_3см",
                                   COALESCE(sw3.employee_id, 1) AS "Пномер_emp3",
                                   COALESCE(sw3.time_start, '00:01') AS "Время_начала_3",
                                   COALESCE(sw3.time_end,   '07:00') AS "Время_конца_3",
                                   COALESCE(sw3."Нераб_мин", 75) AS "Нераб_мин3",
                                   COALESCE(sw3."Между_нар_мин", 40) AS "Между_нар_мин3",
                                   COALESCE(sw3."Коэфф_производит", 0.8) AS "Коэфф_производит3",

                                   rm."Примечание",
                                   rm.coord
                            FROM rab_mesta rm
                            LEFT JOIN places_capacity pc ON pc.serial = rm."Расположение"
                            LEFT JOIN rab_c rc ON rc."Код" = rm."Код_РЦ"
                            LEFT JOIN equipment eq ON eq."Пномер" = rm."Номер_осн_оборуд"
                            LEFT JOIN professions pr ON pr."код" = rm."Код_профессии"

                            LEFT JOIN schedule_work_places sw1 ON sw1.workplace_id = rm."Пномер" AND sw1.shift_no = 1
                            LEFT JOIN schedule_work_places sw2 ON sw2.workplace_id = rm."Пномер" AND sw2.shift_no = 2
                            LEFT JOIN schedule_work_places sw3 ON sw3.workplace_id = rm."Пномер" AND sw3.shift_no = 3
                            LEFT JOIN employee e1 ON e1."Пномер" = sw1."employee_id"
                            LEFT JOIN employee e2 ON e2."Пномер" = sw2."employee_id"
                            LEFT JOIN employee e3 ON e3."Пномер" = sw3."employee_id"
                            WHERE rm.poki = {current_org_id}
                            ORDER BY rm."Пномер";"""

    return CSQ.custom_request_c(db_users, custom_request_c, hat_c=False, rez_dict=True) or []


def tmp_dir():
    ima_module = F.name_of_executable_file_c().split('.')[0]
    if F.existence_file_c(os.sep.join([F.put_po_umolch(), 'mes_tmp'])) == False:
        F.create_dir_c(os.sep.join([F.put_po_umolch(), 'mes_tmp']))
    if F.existence_file_c(os.sep.join([F.put_po_umolch(), 'mes_tmp', ima_module])) == False:
        F.create_dir_c(os.sep.join([F.put_po_umolch(), 'mes_tmp', ima_module]))
    return os.sep.join([F.put_po_umolch(), 'mes_tmp', ima_module])


def load_tmp_stukt(ima, default_val=None):
    puth_name = tmp_dir() + os.sep + ima + '.pickle'
    if F.existence_file_c(puth_name) == True:
        val = F.load_file_pickle(puth_name)
        return val
    return default_val


def is_autorepeat_update_fact(db_naryad, poki):
    autoload_fact_kpl = CSQ.custom_request_c(CFG.Config.project.db_naryad, f'''SELECT 
                autoload_fact_kpl_onoff FROM places WHERE poki = {poki}'''
                                             , rez_dict=True, one=True)
    return autoload_fact_kpl['autoload_fact_kpl_onoff']


@CQT.onerror
def calc_dict_vid_rabot(poki: int):
    custom_request_c = f'''SELECT * FROM professions 
       LEFT JOIN vid_rab_po_dolg ON vid_rab_po_dolg.Вид_работ = professions.вид_работ
       LEFT JOIN group_vid_rab_for_plan ON group_vid_rab_for_plan.name=vid_rab_po_dolg.group_for_plan
       WHERE professions.poki = {poki} AND professions.Вкл = 1 and group_vid_rab_for_plan.composite = 0'''
    list_prof = CSQ.custom_request_c(CFG.Config.project.db_users, custom_request_c, hat_c=False, rez_dict=True)
    return F.deploy_dict_c(list_prof, 'вид_работ')


@CQT.onerror
def calc_dict_podr(by_poki=True):  # 06.05.2026
    where = ''
    if by_poki:
        poki = CFG.Config.place.poki
        where = f'WHERE poki = {poki} OR poki IS NULL'
    return CSQ.custom_request_c(CFG.Config.project.db_kplan, f"""SELECT * FROM podrazdel {where}""", rez_dict=True)


@CQT.onerror
def calc_list_opers(poki):
    return CSQ.custom_request_c(CFG.Config.project.db_naryad,
                                f"""SELECT * FROM operacii WHERE poki = {poki}""")


@CQT.onerror
def calc_dicts_opers(poki):
    list_opers = calc_list_opers(poki)
    DICT_OP_NAME = F.list_to_dict(list_opers, 'name')
    DICT_OP = F.list_to_dict(list_opers, 'kod')

    renames = CSQ.custom_request_c(CFG.Config.project.db_naryad,
                                   f"""SELECT * FROM operacii_renames inner join operacii
                                             on operacii.kod = operacii_renames.kod WHERE operacii.poki = {poki}""",
                                   rez_dict=True)
    for item in renames:
        old_name = item['old_name']
        kod = item['kod']
        if kod in DICT_OP:
            current_name = DICT_OP[kod]['name']
            DICT_OP_NAME[old_name] = DICT_OP_NAME[current_name]
    return DICT_OP, DICT_OP_NAME


@CQT.onerror
def calc_dict_napravlenie(*args, poki: int | None = None):
    if poki is None:
        poki = CFG.Config.place.poki  # 16.04.2026
    return CSQ.custom_request_c(CFG.Config.project.db_kplan,
                                f"""SELECT * FROM napravlenie WHERE poki = {poki} OR poki IS NULL""", rez_dict=True)


@CQT.onerror
def calc_napr_deyat(poki):
    return CSQ.custom_request_c(CFG.Config.project.db_kplan, f"""SELECT * FROM napravl_deyat 
    WHERE state_on_off = 1 and poki == {poki} OR poki is NULL""", rez_dict=True)


@CQT.onerror
def calc_dict_group_podr_vid_rab_for_plan(*args):
    return F.deploy_dict_c(CSQ.custom_request_c(CFG.Config.project.db_kplan, """SELECT 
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
       group_vid_rab_for_plan.etap_name_from_erp_1c,
       group_vid_rab_for_plan.average_efficiency,
       group_vid_rab_for_plan.num_podr
     FROM 
    group_vid_rab_for_plan INNER JOIN 
    podrazdel ON group_vid_rab_for_plan.num_podr == podrazdel.Пномер""", rez_dict=True,
                                                attach_dbs=CFG.Config.project.db_users), 'name')


@CQT.onerror
def calc_koefs_pogr(DICT_VID_PO_NAPR, DICT_NAPRAVLENIE, DICT_NAPR_DEYAT_NAME, vid_po_napr, napr_deyat):
    # koef_vneplana = self.Data_plan.DICT_NAPRAVLENIE[self.Data_plan.DICT_NAPR_DEYAT_NAME[napr_deyat]['Направление']][
    # 'koef_vneplana']
    koef_vneplana = 1
    if vid_po_napr in DICT_VID_PO_NAPR:
        koef_vneplana = 1 + DICT_VID_PO_NAPR[vid_po_napr]['vneplan_percent']
        if koef_vneplana > 6:  # 19.08.2025 Задача № 100058908
            koef_vneplana = 6
    koef_pogr_norm = DICT_NAPRAVLENIE[DICT_NAPR_DEYAT_NAME[napr_deyat]['Направление']][
        'koef_pogr_norm']
    return koef_vneplana, koef_pogr_norm


@CQT.onerror
def recalc_fact_by_date(
        DICT_GROUP_PODR_VID_RAB_FOR_PLAN,
        DICT_VID_RABOT,
        DICT_NAPR_DEYAT,
        DICT_VID_PO_NAPR, DICT_NAPRAVLENIE, DICT_NAPR_DEYAT_NAME,
        DICT_DOLGN_ETAP,
        DICT_EMPLOEE_FULL_WITH_DEL,
        DICT_OP_NAME,
        pozition_num: int,
        date_calc: datetime.datetime = None,
        dict_data_for_jurnal: dict | None = None,
        pozs: Pozitions | None = None,
        DICT_OPERS: dict | None = None,
        POZ_DICT_MK_DATA: dict | None = None,
        POZ_DICT_LIST_NARS: dict | None = None,
        DICT_DATA_DOLGN_ETAP: dict | None = None,
        *args):
    estimated_vid_rab_names_fact = {v['name_fact'] for k, v in DICT_GROUP_PODR_VID_RAB_FOR_PLAN.items()
                                    if
                                    v['estimated'] and v['poki'] == CFG.Config.place.poki}
    estimated_vid_rab_names = {v['Имя'] for k, v in DICT_GROUP_PODR_VID_RAB_FOR_PLAN.items()
                               if
                               v['estimated'] and v['poki'] == CFG.Config.place.poki}
    composite_vid_rab_names = {v['name_fact'] for k, v in DICT_GROUP_PODR_VID_RAB_FOR_PLAN.items()
                               if
                               v['composite'] and v['poki'] == CFG.Config.place.poki}
    estimated_vid_rab_names_fact = estimated_vid_rab_names_fact.union(estimated_vid_rab_names)
    estimated_vid_rab_names_fact = estimated_vid_rab_names_fact.union(composite_vid_rab_names)

    def vid_rab_into_name_plan(vid_rab: str):
        if vid_rab in DICT_VID_RABOT:
            return DICT_VID_RABOT[vid_rab]['group_for_plan_f'].split(';')
        return

    def vid_rab_into_name_etap(vid_rab: str):
        if vid_rab in DICT_VID_RABOT:
            return DICT_VID_RABOT[vid_rab]['name_tbl'].split(';')
        return

    def start_end_fakt_into_name_plan(vid_rab: str):
        if vid_rab in DICT_VID_RABOT:
            return DICT_VID_RABOT[vid_rab]['group_for_plan_start_f'].split(';'), DICT_VID_RABOT[vid_rab][
                'group_for_plan_end_f'].split(';')
        return None, None

    def calc_time(DICT_NAPR_DEYAT, DICT_VID_PO_NAPR, DICT_NAPRAVLENIE, DICT_NAPR_DEYAT_NAME,
                  DICT_DOLGN_ETAP,
                  DICT_EMPLOEE_FULL_WITH_DEL,
                  DICT_OP_NAME,
                  pozition_num, date_calc=None, dict_data_for_jurnal: dict | None = None, pozs: Pozitions | None = None,
                  DICT_OPERS: dict | None = None,
                  POZ_DICT_MK_DATA: dict | None = None,
                  POZ_DICT_LIST_NARS: dict | None = None,
                  DICT_DATA_DOLGN_ETAP: dict | None = None,
                  ):
        if pozs and pozition_num in pozs.dict_pozs:
            poz = pozs.dict_pozs[pozition_num]
        else:
            poz = Pozition(pozition_num, CFG.Config.project.db_kplan, CFG.Config.project.db_naryad,
                           CFG.Config.project.db_resxml, CFG.Config.project.db_users)
            poz.load_kpl_table('пл_топ')

        vid_po_napr = poz.dict_tables['пл_топ']['Вид']
        napr_deyat = DICT_NAPR_DEYAT[poz.Направление_деятельности]['Имя']

        try:
            koef_vneplana, koef_pogr_norm = calc_koefs_pogr(DICT_VID_PO_NAPR,
                                                            DICT_NAPRAVLENIE,
                                                            DICT_NAPR_DEYAT_NAME,
                                                            vid_po_napr, napr_deyat)
        except:
            CQT.msgbox(f'Не корректно занесен направление')
            return

        postfix = ''
        if date_calc:
            nach = F.datetostr(date_calc, "%Y-%m-%d 04:00:00")
            konec = F.datetostr(F.date_add_days(date_calc, 1, format_out=''), "%Y-%m-%d 03:59:59")
            postfix = f'datetime(jurnal.Дата) > datetime("{nach}") and datetime(jurnal.Дата) < datetime("{konec}") and'

        if POZ_DICT_LIST_NARS and poz.Пномер in POZ_DICT_LIST_NARS:
            list_nars = POZ_DICT_LIST_NARS[poz.Пномер]
        else:
            list_nars = CSQ.custom_request_c(CFG.Config.project.db_naryad, f"""SELECT DISTINCT
            {', '.join(['naryad.' + _ for _ in CSQ.list_types_table(CFG.Config.project.db_naryad, 'naryad').keys()])},
             mk.Дата as ДатаМК , mk.Тип as ТипМК 
             FROM naryad 
            INNER JOIN mk ON mk.Пномер = naryad.Номер_мк 
            INNER JOIN jurnal ON jurnal.Номер_наряда = naryad.Пномер 
            WHERE {postfix} mk.НомКплан = {pozition_num}  and naryad.Аутсорсинг = 0;""",
                                             # убрано 29.09.2025 по задаче 100060640 naryad.Подтвержд_вып_дата != ""
                                             rez_dict=True)

        # mk.Пномер as "Номер МК", mk.Номенклатура, [_['Пномер'] for _ in list_nars]
        if POZ_DICT_MK_DATA and poz.Пномер in POZ_DICT_MK_DATA:
            dict_mk_data = POZ_DICT_MK_DATA[poz.Пномер]
        else:
            list_mk_nums = [_['Номер_мк'] for _ in list_nars]
            dict_mk_data = F.deploy_dict_c(CSQ.custom_request_c(CFG.Config.project.db_naryad, f"""SELECT mk.Пномер as "Номер МК", 
             mk.Номенклатура FROM mk 
             LEFT JOIN plan ON plan.Пномер = mk.НомКплан 
            WHERE 
             mk.Пномер IN ({CSQ.prepare_list_to_tuple(list_mk_nums)}) and plan.poki = {CFG.Config.place.poki};""",
                                                                rez_dict=True,
                                                                attach_dbs=(CFG.Config.project.db_kplan)), "Номер МК")
        dict_summ_time = dict()
        dict_fact_jur = dict()
        dict_jur_data = dict()

        set_name_etaps = set()
        for row in list_nars:
            nar = Naryads(row, CFG.Config.project.db_naryad, DICT_DOLGN_ETAP, CFG.Config.project.db_users,
                          DICT_EMPLOEE_FULL_WITH_DEL, dict_opers=DICT_OPERS, DICT_DATA_DOLGN_ETAP=DICT_DATA_DOLGN_ETAP)
            data_jur = None
            if dict_data_for_jurnal:
                data_jur = dict_data_for_jurnal[nar.Пномер]
            # nar.recalc_fact(data_jur)
            # nar.recalc_jur_n_time(nar.ФИО)
            # nar.recalc_jur_n_time(nar.ФИО2)

            jur = nar.get_list_from_jurnal(blob_pass=True, data_jur=data_jur)
            start, end = jur.calc_start_end_dates()
            if start == None or end == None:
                continue

            def calc_dict_fact_jur_by_day(jur: Jurnal_nar):

                dict_fact_jur_by_day = dict()

                for item_jur in jur.rows:
                    if item_jur['Подытог_нормы'] == '':
                        continue
                    if F.is_numeric(item_jur['Подытог_нормы']) and item_jur['Подытог_нормы'] > 0 and item_jur[
                        'Статус'] == 'Начат':
                        date_jur = F.strtodate(item_jur['Дата'])
                        if date_calc:
                            if date_calc.date() != date_jur.date():
                                continue
                        day = F.datetostr(date_jur, "%d\n%m\n%y")

                        if day not in dict_fact_jur_by_day:
                            dict_fact_jur_by_day[day] = {'time': 0, 'data_jur': []}
                        dict_fact_jur_by_day[day]['time'] += item_jur['Подытог_нормы']
                        dict_fact_jur_by_day[day]['data_jur'].append(item_jur)
                return dict_fact_jur_by_day

            dict_fact_jur_by_day = calc_dict_fact_jur_by_day(jur)
            if dict_fact_jur_by_day is None:
                return
            for oper_param in nar.params:
                name_plan_list = vid_rab_into_name_plan(oper_param['Виды_работ'])

                list_name_start, list_name_end = start_end_fakt_into_name_plan(oper_param['Виды_работ'])
                if list_name_start == None or list_name_start == None:
                    continue
                for name_start in list_name_start:
                    if not start == None:
                        if name_start not in dict_summ_time or F.strtodate(start) < F.strtodate(
                                dict_summ_time[name_start]):
                            dict_summ_time[name_start] = start
                for name_end in list_name_end:
                    if not end == None:
                        if name_end not in dict_summ_time or F.strtodate(end) > F.strtodate(dict_summ_time[name_end]):
                            dict_summ_time[name_end] = end

                if name_plan_list == None:
                    continue
                if oper_param['Операции_имя'] not in DICT_OP_NAME:
                    CQT.msgbox(f'Операция "{oper_param['Операции_имя']}" отсутствует в DICT_OP_NAME')
                    return
                kr = DICT_OP_NAME[oper_param['Операции_имя']]['kr_default']
                koef_posta = 1
                if kr == 2:
                    koef_posta = 1 / 0.7

                name_etap_list = vid_rab_into_name_etap(oper_param['Виды_работ'])
                for name_etap in name_etap_list:
                    set_name_etaps.add(name_etap)
                    koef_vneplana_tmp = 1
                    if name_etap in estimated_vid_rab_names_fact:
                        koef_vneplana_tmp = copy.deepcopy(koef_vneplana)  # 19.08.2025 Задача № 100058908
                        if row['ТипМК'] in (2, 3, 5):
                            if koef_vneplana_tmp > 1.27:
                                koef_vneplana_tmp = 1.27

                    name_etap = 'факт_' + name_etap
                    if name_etap not in dict_jur_data:
                        dict_jur_data[name_etap] = []
                    if name_etap not in dict_fact_jur:
                        dict_fact_jur[name_etap] = dict()
                    for day, minutes_fact_data in dict_fact_jur_by_day.items():
                        minutes_fact = minutes_fact_data['time']

                        if day not in dict_fact_jur[name_etap]:
                            dict_fact_jur[name_etap][day] = 0
                        minutes_fact_k = minutes_fact * koef_vneplana_tmp * koef_posta * koef_pogr_norm
                        part_time = minutes_fact_k / nar.get_summ_teor_time_by_empl() * oper_param['Опер_время']
                        dict_fact_jur[name_etap][day] += part_time

                        for row_jur in minutes_fact_data['data_jur']:

                            row_jur = copy.deepcopy(row_jur)

                            minutes_fact_k_row = row_jur[
                                                     'Подытог_нормы'] * koef_vneplana_tmp * koef_posta * koef_pogr_norm
                            part_time_row = round(
                                minutes_fact_k_row / nar.get_summ_teor_time_by_empl() * oper_param['Опер_время'], 3)

                            row_jur["Номенклатура"] = ""
                            if nar.Номер_мк in dict_mk_data:
                                row_jur["Номенклатура"] = dict_mk_data[nar.Номер_мк]
                            row_jur['Этап плана'] = name_etap
                            row_jur['Дата плана'] = F.datetostr(F.strtodate(day, "%d\n%m\n%y"), '%Y-%m-%d')
                            row_jur['ДСЕ'] = oper_param['ДСЕ']
                            row_jur['Операция'] = " ".join((oper_param['Операции_номер'], oper_param['Операции_имя']))
                            row_jur['minutes_fact'] = row_jur['Подытог_нормы']
                            row_jur['Опер_время'] = oper_param['Опер_время']
                            row_jur['koef_posta'] = round(koef_posta, 2)

                            row_jur['koef_pogr_norm'] = koef_pogr_norm

                            row_jur['koef_vneplana'] = koef_vneplana_tmp
                            row_jur['minutes_fact_k'] = round(minutes_fact_k_row, 2)
                            row_jur['summ_teor_time'] = nar.get_summ_teor_time_by_empl()
                            row_jur['Подытог_нормы_для_плана_минут'] = copy.deepcopy(round(part_time_row, 3))
                            row_jur['Подытог_нормы_для_плана_час'] = copy.deepcopy(round(part_time_row / 60, 3))

                            if 'Подытог' in row_jur:
                                row_jur.pop('Подытог')
                            dict_jur_data[name_etap].append(row_jur)

                for name_plan in name_plan_list:
                    koef_vneplana_tmp = 1
                    set_name_etaps.add(name_etap)
                    if name_plan in estimated_vid_rab_names_fact:
                        koef_vneplana_tmp = copy.deepcopy(koef_vneplana)  # 19.08.2025 Задача № 100058908
                        if row['ТипМК'] in (2, 3, 5):
                            if koef_vneplana_tmp > 1.27:
                                koef_vneplana_tmp = 1.27

                    if name_plan not in dict_summ_time:
                        dict_summ_time[name_plan] = 0
                    minutes_fact = sum(
                        [_['time'] for _ in
                         list(dict_fact_jur_by_day.values())]) * koef_vneplana_tmp * koef_posta * koef_pogr_norm
                    part_time = minutes_fact / nar.get_summ_teor_time_by_empl() * oper_param['Опер_время']
                    dict_summ_time[name_plan] += round(part_time,
                                                       3)  # учитывается отдельно сумма пл_сб поэтому не надо делить на 2
                    # print(f'{name_plan} + {round(part_time,3)}')
        for k, v in dict_summ_time.items():
            if F.is_date(v):
                dict_summ_time[k] = F.datetostr(F.strtodate(v), "%Y-%m-%d")
            if F.is_numeric(v):
                dict_summ_time[k] = round(v / 60, 2)

        return poz, dict_fact_jur, dict_summ_time, dict_jur_data

    result = calc_time(
        DICT_NAPR_DEYAT,
        DICT_VID_PO_NAPR,
        DICT_NAPRAVLENIE,
        DICT_NAPR_DEYAT_NAME,
        DICT_DOLGN_ETAP,
        DICT_EMPLOEE_FULL_WITH_DEL,
        DICT_OP_NAME,
        pozition_num,
        date_calc,
        dict_data_for_jurnal,
        pozs=pozs,
        DICT_OPERS=DICT_OPERS,
        POZ_DICT_MK_DATA=POZ_DICT_MK_DATA,
        POZ_DICT_LIST_NARS=POZ_DICT_LIST_NARS,
        DICT_DATA_DOLGN_ETAP=DICT_DATA_DOLGN_ETAP
    )
    if result is None:
        return
    poz, dict_fact_jur, dict_summ_time, dict_jur_data = result
    return poz, dict_fact_jur, dict_summ_time, dict_jur_data


def prepare_day_plan_etap_jurnal_for_calc_pozition_fact_kpl(list_pnums_kpl: list[int]) -> dict:
    data = F.deploy_dict_c(
        CSQ.custom_request_c(CFG.Config.project.db_kplan,
                             f"""SELECT Пномер, fact_jurnal_blolb_data FROM 
                 plan WHERE Пномер IN ({CSQ.prepare_list_to_tuple(list_pnums_kpl)})""", rez_dict=True),
        'Пномер')
    return data


def prepare_list_nars_for_calc_pozition_fact_kpl(list_pnums_kpl: list[int]) -> dict:
    POZ_DICT_LIST_NARS = dict()
    req_poz_dict_list_nars = CSQ.custom_request_c(CFG.Config.project.db_naryad, f"""SELECT DISTINCT
                {', '.join(['naryad.' + _ for _ in CSQ.list_types_table(CFG.Config.project.db_naryad, 'naryad').keys()])},
                 mk.Дата as ДатаМК , mk.Тип as ТипМК, mk.НомКплан
                 FROM naryad 
                INNER JOIN mk ON mk.Пномер = naryad.Номер_мк 
                INNER JOIN jurnal ON jurnal.Номер_наряда = naryad.Пномер 
                WHERE mk.НомКплан IN ({CSQ.prepare_list_to_tuple(list_pnums_kpl)})  and naryad.Аутсорсинг == 0;""",
                                                  # убрано 29.09.2025 по задаче 100060640 naryad.Подтвержд_вып_дата != ""
                                                  rez_dict=True)
    for it in req_poz_dict_list_nars:
        if it['НомКплан'] not in POZ_DICT_LIST_NARS:
            POZ_DICT_LIST_NARS[it['НомКплан']] = []
        POZ_DICT_LIST_NARS[it['НомКплан']].append(it)
    return POZ_DICT_LIST_NARS


def prepare_pozs_for_calc_pozition_fact_kpl(list_pnums_kpl: list[int]) -> dict:
    pr = CFG.Config.project
    POZ_DICT_MK_DATA = dict()
    req_poz_dict_mk_data = CSQ.custom_request_c(pr.db_naryad, f"""SELECT mk.НомКплан, mk.Пномер as "Номер МК", 
                 mk.Номенклатура FROM mk 
                 LEFT JOIN plan ON plan.Пномер = mk.НомКплан 
                WHERE 
                 mk.НомКплан IN ({CSQ.prepare_list_to_tuple(list_pnums_kpl)}) ;""", rez_dict=True,
                                                attach_dbs=(pr.db_kplan))
    for it in req_poz_dict_mk_data:
        if it['НомКплан'] not in POZ_DICT_MK_DATA:
            POZ_DICT_MK_DATA[it['НомКплан']] = dict()
        POZ_DICT_MK_DATA[it['НомКплан']][it["Номер МК"]] = it['Номенклатура']
    return POZ_DICT_MK_DATA


def prepare_data_for_jurnal_for_calc_pozition_fact_kpl(list_pnums_kpl: list[int]) -> dict:
    req_for_jurnal = CSQ.custom_request_c(CFG.Config.project.db_naryad, f"""SELECT 
        jurnal.Пномер,
        jurnal.Дата,
        jurnal.Штамп,
        jurnal.Номер_наряда,
        jurnal.ФИО,
        jurnal.Подытог,
        jurnal.Подытог_нормы,
        jurnal.Статус,
        jurnal.Примечание,
        jurnal.Ном_заверш,
        jurnal.Дата_выгрузки_ЕРП,
        jurnal.ФИО_выгрузки_ЕРП,
        jurnal.Минут_выгружено_ЕРП,
        jurnal.base_ERP
                    FROM jurnal INNER JOIN naryad ON naryad.Пномер = jurnal.Номер_наряда
                    INNER JOIN mk ON  mk.Пномер = naryad.Номер_мк
                     WHERE mk.НомКплан IN ({CSQ.prepare_list_to_tuple(list_pnums_kpl)}) 
                     ORDER BY jurnal.Номер_наряда, datetime(jurnal.Дата) ASC;""", rez_dict=True)
    dict_data_for_jurnal = dict()
    for it in req_for_jurnal:
        if it['Номер_наряда'] not in dict_data_for_jurnal:
            dict_data_for_jurnal[it['Номер_наряда']] = []
        dict_data_for_jurnal[it['Номер_наряда']].append(it)
    return dict_data_for_jurnal


def prepare_dolg_etap_for_calc_pozition_fact_kpl(data_dolgn_etap:dict|None = None) -> dict:
    if data_dolgn_etap is None:
        query_dolgn_etap = f"""
            WITH etap_ranges AS (
    
            SELECT
                Должность,
                Подразделение,
                Производство,
                этап,
    
                LAG(ДействуетДо) OVER (
                    PARTITION BY Должность, Подразделение, Производство
                    ORDER BY ДействуетДо
                ) as date_from,
    
                ДействуетДо as date_to
    
            FROM dolgn_etap
    
            WHERE Производство = "{CFG.Config.place.Имя}"
        ),
    
        employee_actual AS (
    
            SELECT *
            FROM employee
            WHERE Пномер IN (
                SELECT MAX(Пномер)
                FROM employee
                GROUP BY ФИО
            )
        )
    
        SELECT
            employee_actual.ФИО,
            employee_actual.Пномер,
            employee_actual.Должность,
            employee_actual.Подразделение,
            employee_actual.Компания,
    
            etap_ranges.этап,
            etap_ranges.date_from,
            etap_ranges.date_to
    
        FROM employee_actual
    
        JOIN etap_ranges
        ON employee_actual.Должность = etap_ranges.Должность
        AND employee_actual.Подразделение = etap_ranges.Подразделение
        AND employee_actual.Компания = etap_ranges.Производство
    
    
        ORDER BY
            employee_actual.ФИО,
            etap_ranges.date_to
        """
        data_dolgn_etap = CSQ.custom_request_c(CFG.Config.project.db_naryad, query_dolgn_etap, rez_dict=True,
                                               attach_dbs=CFG.Config.project.db_users)
    DICT_DATA_DOLGN_ETAP = dict()
    for row in data_dolgn_etap:
        fio = row['ФИО']
        key = (
            row['date_from'],
            row['date_to']
        )
        if fio not in DICT_DATA_DOLGN_ETAP:
            DICT_DATA_DOLGN_ETAP[fio] = dict()

        DICT_DATA_DOLGN_ETAP[fio][key] = {
            'этап': row['этап'],
            'Пномер': row['Пномер'],
            'Должность': row['Должность'],
            'Подразделение': row['Подразделение'],
            'Компания': row['Компания'],
        }
    return DICT_DATA_DOLGN_ETAP


def calc_pozition_fact_kpl(self, pozition_num,
                           DICT_GROUP_PODR_VID_RAB_FOR_PLAN,
                           DICT_VID_RABOT,
                           DICT_NAPR_DEYAT,
                           DICT_VID_PO_NAPR,
                           DICT_NAPRAVLENIE,
                           DICT_NAPR_DEYAT_NAME,
                           DICT_DOLGN_ETAP,
                           DICT_EMPLOEE_FULL_WITH_DEL,
                           DICT_OP_NAME,
                           DICT_CLD,
                           DICT_PODR,
                           FIELDS_DB_INFO: Fields_db_info,
                           dict_data_for_jurnal: dict | None = None,
                           pozs: Pozitions | None = None,
                           DICT_OPERS: dict | None = None,
                           POZ_DICT_MK_DATA: dict | None = None,
                           POZ_DICT_LIST_NARS: dict | None = None,
                           DICT_DAY_PLAN_ETAP_JURNAL: dict | None = None,
                           DICT_DATA_DOLGN_ETAP: dict | None = None,

                           *args
                           ):
    result = recalc_fact_by_date(
        DICT_GROUP_PODR_VID_RAB_FOR_PLAN,
        DICT_VID_RABOT,
        DICT_NAPR_DEYAT,
        DICT_VID_PO_NAPR,
        DICT_NAPRAVLENIE,
        DICT_NAPR_DEYAT_NAME,
        DICT_DOLGN_ETAP,
        DICT_EMPLOEE_FULL_WITH_DEL,
        DICT_OP_NAME,
        pozition_num,
        dict_data_for_jurnal=dict_data_for_jurnal,
        pozs=pozs,
        DICT_OPERS=DICT_OPERS,
        POZ_DICT_MK_DATA=POZ_DICT_MK_DATA,
        POZ_DICT_LIST_NARS=POZ_DICT_LIST_NARS,
        DICT_DATA_DOLGN_ETAP=DICT_DATA_DOLGN_ETAP
    )
    if result is None:
        return
    poz, dict_fact_jur, dict_summ_time, dict_jur_data = result
    precalc_old_dict = None
    if DICT_DAY_PLAN_ETAP_JURNAL:
        if poz.Пномер in DICT_DAY_PLAN_ETAP_JURNAL:
            precalc_old_dict = dict()
            precalc_old_dict = DICT_DAY_PLAN_ETAP_JURNAL[poz.Пномер]
    poz.update_day_plan_etap_jurnal(dict_fact_jur, precalc_old_dict=precalc_old_dict)
    rez_update_row_etaps = poz.update_row_etaps(dict_summ_time)

    infotable_mini_data = []

    if rez_update_row_etaps:
        gant_o = Gant(DICT_CLD, FIELDS_DB_INFO)
        gant_o.load([pozition_num])
        gant_o.recalc([pozition_num])
        infotable_mini_data.append(
            {'№': poz.Пномер, 'Изм.': '; '.join([f"{k}:{v}" for k, v in dict_summ_time.items()])})
        print(f'recalc_fact_by_date: №{poz.Пномер} {dict_summ_time}')
        pass
    return dict_jur_data, rez_update_row_etaps, infotable_mini_data


class Groups_vid_rab_for_plan():
    def __init__(self, data_tbl: list):
        self.list_groups: list[Group_vid_rab_for_plan] = []
        for it in data_tbl:
            self.list_groups.append(Group_vid_rab_for_plan(it))

    def find_by_tbl(self, tbl: Table_db_info) -> Group_vid_rab_for_plan | None:
        for gr in self.list_groups:
            if gr.num_podr == tbl.id:
                return gr


class Group_vid_rab_for_plan(_ImportDb):
    def __init__(self, row_data: dict):
        self.name: str | int | float | None = None
        self.nick_name: str | int | float | None = None
        self.color: str | int | float | None = None
        self.sort: str | int | float | None = None
        self.mnts_plan_names: str | int | float | None = None
        self.name_field_obespech: str | int | float | None = None
        self.composite: bool | None = None
        self.subord: bool | None = None
        self.estimated: bool | None = None
        self.koef_estimate: str | int | float | None = None
        self.num_podr: str | int | float | None = None
        self.etap_name_from_erp_1c: str | int | float | None = None
        self.average_efficiency: str | int | float | None = None
        self.koef: str | int | float | None = None
        self.etap_id: str | int | float | None = None

        self.parce_row_dict(row_data)


class Table_db_info(_ImportDb):
    def __init__(self, parent, name, color, descr, alias, order, table_primary_name, synthetic,
                 data_tbls: dict):
        self.id: int | None = None
        self.parent: Tables_db_info = parent
        self.name: str = name
        self.color: Color = color
        self.descr: str = descr
        self.alias: str = alias
        self.order: int = order
        self.synthetic: bool = synthetic
        self.table_primary_name: str = table_primary_name
        self.set_fields: set[Field_db_info] = set()
        self.dict_types_data: dict = dict()
        self.source_table_primary_name: Field_db_info | int | None = None  # поле которое имеет ссылку на УИД по которому можно найти запись ячейки в ее таблице.
        self.source_table_for_join: Field_db_info | int | None = None
        self.join_order: int = None
        self.norm_name_field: str | None = None
        self.fact_name_field: str | None = None
        self.start_plan_name_field: str | None = None
        self.end_plan_name_field: str | None = None
        self.start_fact_name_field: str | None = None
        self.end_fact_name_field: str | None = None
        self.group_for_gant: int | None = None
        self.default_hours_day_gant: int | None = None
        self.main_group: bool | None = None
        self.poki: bool | None = None
        self.load_dict_types_data()
        self.parce_row_dict(data_tbls)
        self.calc_fact_name()

    def __eq__(self, other):
        if isinstance(other, Table_db_info):
            return self.name == other.name
        return False

    def __hash__(self):
        if not hasattr(self, 'name'):
            return 0
        return hash(self.name)

    @property
    def is_composite(self) -> bool:
        if ';' in self.norm_name_field:
            return True
        return False

    def update_default_hours_day_gant(self, new_val: float | int):
        self.default_hours_day_gant = new_val
        CSQ.custom_request_c(CFG.Config.project.db_kplan,
                             f'UPDATE podrazdel '
                             f'SET default_hours_day_gant = {self.default_hours_day_gant} '
                             f'WHERE Имя = "{self.name}";')

    def get_composite_fields(self, wo_main: bool) -> list[Field_db_info]:
        list_name_fields = self.norm_name_field.split(";")
        if wo_main:
            list_name_fields = list_name_fields[1:]
        return [self.find_field(_) for _ in list_name_fields]

    def find_field(self, name) -> Field_db_info | None:
        for f in self.set_fields:
            if f.field_mes == name:
                return f

    def dump_state(self):
        return self.name

    def get_previous(self) -> Table_db_info | None:
        tabels_ordered = self.parent.tabels_ordered
        idx = tabels_ordered.index(self)
        if not idx:
            return
        return tabels_ordered[idx - 1]

    def add_field(self, field: Field_db_info):
        self.set_fields.add(field)

    @property
    def table_primary_full_name(self) -> str:
        return f'{self.name}.{self.table_primary_name}'

    @property
    def start_plan_name_field_full_name(self) -> str:
        return f'{self.name}.{self.start_plan_name_field}'

    @property
    def end_plan_name_field_full_name(self) -> str:
        return f'{self.name}.{self.end_plan_name_field}'

    @property
    def norm_full_name(self) -> str:
        return f'{self.name}.{self.norm_name_field}'

    @property
    def fact_full_name(self) -> str:
        return f'{self.name}.{self.fact_name_field}'

    def calc_fact_name(self):
        if self.norm_name_field:
            self.fact_name_field = self.norm_name_field.replace('Нчас_', 'Фчас_')

    def load_dict_types_data(self):
        if not self.synthetic:
            self.dict_types_data = CSQ.dict_types_tbl(CFG.Config.project.db_kplan, self.name)

    def apply_poki(self):
        if self.poki:
            if isinstance(self.poki, str):
                if str(CFG.Config.place.poki) in self.poki:
                    self.poki = CFG.Config.place.poki

    def load_source_table_for_join(self):
        if isinstance(self.source_table_for_join, int):
            field = self.parent.parent.find(self.source_table_for_join)
            if field:
                self.source_table_for_join = field
                return
            raise Exception(f"place= {CFG.Config.place.Имя};  source_table_for_join not_found! field"
                            f" {self.source_table_for_join} for  tbl= {self.id} {self.name}")

    def load_source_table_primary_name(self):
        if isinstance(self.source_table_primary_name, int):
            field = self.parent.parent.find(self.source_table_primary_name)
            if field:
                self.source_table_primary_name = field

    def __repr__(self) -> str:
        return (f'{self.order}.:{self.name}; ({self.alias})')


class Tables_db_info():
    def __init__(self, parent: Fields_db_info):
        self.parent: Fields_db_info = parent
        self.tabels: set[Table_db_info] = set()
        self.dict_tables: dict[str, Table_db_info] = dict()

    def get_table(self, name) -> Table_db_info | None:
        return self.dict_tables.get(name, None)

    def load_state_table(self, state) -> Table_db_info | None:
        return self.get_table(state)

    @property
    def dict_tabels_by_names(self):
        return copy.deepcopy(self.dict_tables)

    @property
    def dict_groups_gant(self) -> dict[int, list[Table_db_info]]:
        rez: dict[int, list[Table_db_info]] = dict()
        ordered_tbls = [_ for _ in self.tabels if _.group_for_gant is not None and _.group_for_gant != '']
        ordered_tbls.sort(key=lambda x: x.order)
        for tbl in ordered_tbls:
            if tbl.group_for_gant not in rez:
                rez[tbl.group_for_gant] = []
            rez[tbl.group_for_gant].append(tbl)
        return rez

    @property
    def tabels_ordered(self) -> list[Table_db_info]:
        rez = [_ for _ in self.tabels if not _.synthetic]
        rez.sort(key=lambda x: x.order)
        return rez

    def add_table(self, name, color, descr, alias, order, table_primary_name, synthetic,
                  data_tbls: dict) -> Table_db_info:
        table = self._is_exist(name)
        if table:
            return table
        table = Table_db_info(self, name, color, descr, alias, order, table_primary_name, synthetic,
                              data_tbls)
        self.tabels.add(table)
        self.dict_tables[table.name] = table
        return table

    def _is_exist(self, name) -> Table_db_info | bool:
        for table in self.tabels:
            if table.name == name:
                return table
        return False


class Checker_val_fields_rez():
    def __init__(self, success: bool, msg: str | None = None):
        self.success: bool = success
        self.msg: str | None = msg


class Checker_val_fields():
    def __init__(self, poz: Pozition | None, DICT_ITERS_FOR_CHECK_FIELDS: dict | None):
        self.DICT_ITERS_FOR_CHECK_FIELDS: dict | None = DICT_ITERS_FOR_CHECK_FIELDS
        self._dict_checked: dict[str, Checker_val_fields_rez] = dict()
        self.poz: Pozition = poz

        STATUS_POZ = CSQ.custom_request_c(CFG.Config.project.db_kplan, f"""SELECT * FROM status_poz""", rez_dict=True)
        self.DICT_STATUS_POZ = F.deploy_dict_c(STATUS_POZ, 'Пномер')

    def get_results(self) -> dict[str, Checker_val_fields_rez]:
        return self._dict_checked

    def fix_value_field(self, val: str, field_o: Field_db_info):
        type_data = field_o.edit_rules_type_data
        if type_data is None:
            type_data = field_o.type_db_field
        if type_data:
            if type_data in (int, float):  # int,
                if isinstance(val, str):
                    if F.is_numeric(val):
                        val = F.valm(val)
            if type_data == str:  # str,
                if not isinstance(val, str):
                    val = str(val)
                val = val.strip().replace('\t', '').replace('\n', '')
            if type_data == bytes:  # bytes,
                pass
            if type_data == datetime.datetime:  # DT.datetime,
                val = F.dateStrToStr(val, format_out="%Y-%m-%d", onerror=None)
        return val

    def check_value_field(self, val: str, field_o: Field_db_info) -> bool:
        def start_check(method):
            if method is None:
                raise ValueError(f'Для правила {rule.name} обработчик отсутствует')
            if not method(val, field_o):
                return False
            return True

        methods = self.is_auto_rule_applied(field_o)
        if methods:
            for method_name in methods:
                method = getattr(self, '_check_' + method_name, None)
                if not start_check(method):
                    return False

        for rule in field_o.tuple_rules:
            method = getattr(self, '_check_' + rule.name, None)
            if not start_check(method):
                return False
        return True

    @staticmethod
    def is_auto_rule_applied(field_o: Field_db_info) -> list | None:
        name = field_o.name_mes.lower()
        if 'фчас_' in name or 'нчас_' in name:
            return ['number']
        if 'фдата_' in name or 'пдата_' in name or '.дата_' in name:
            return ['date']
        if field_o.is_id_like:
            return ['int']
        if 'примечание' in name or 'комментарий' in name:
            return ['nonthing']
        return

    def _check_free(self, val, field_o: Field_db_info):
        name_field = field_o.name_mes
        self._dict_checked[name_field] = Checker_val_fields_rez(True)
        return True

    def _check_nonthing(self, val, field_o: Field_db_info):
        name_field = field_o.name_mes
        self._dict_checked[name_field] = Checker_val_fields_rez(True)
        return True

    def _check_ref_or_empty(self, val, field_o: Field_db_info):
        name_field = field_o.name_mes
        alias = field_o.field_alias
        if val is None or val == '':
            self._dict_checked[name_field] = Checker_val_fields_rez(True)
            return True
        if not F.is_unique_identifier(val):
            self._dict_checked[name_field] = Checker_val_fields_rez(False, f'"{alias}" не является типом UID')
            return False
        self._dict_checked[name_field] = Checker_val_fields_rez(True)
        return True

    def _check_string(self, val, field_o: Field_db_info):
        name_field = field_o.name_mes
        alias = field_o.field_alias
        if not val == CSQ.sanitize_sql_input(val):
            self._dict_checked[name_field] = Checker_val_fields_rez(False, f'"{alias}" содержит запрещенные символы')
            return False
        self._dict_checked[name_field] = Checker_val_fields_rez(True)
        return True

    def _check_int(self, val, field_o: Field_db_info):
        name_field = field_o.name_mes
        alias = field_o.field_alias
        if isinstance(val, int):
            self._dict_checked[name_field] = Checker_val_fields_rez(True)
            return True

        if val is None or val == '':
            self._dict_checked[name_field] = Checker_val_fields_rez(True)
            return True
        try:
            int(val)
        except:
            self._dict_checked[name_field] = Checker_val_fields_rez(False, f'"{alias}" должно быть целое число')
            return False
        self._dict_checked[name_field] = Checker_val_fields_rez(True)
        return True

    def _check_link(self, val, field_o: Field_db_info):
        name_field = field_o.name_mes
        alias = field_o.field_alias
        if val is None or val == '':
            self._dict_checked[name_field] = Checker_val_fields_rez(True)
            return True
        if 'docs://' not in val and 'Отдел технолога\В работе' not in val and fr'O:{F.sep()}' not in val:
            self._dict_checked[name_field] = Checker_val_fields_rez(False, f'"{alias}" не корректная ссылка')
            return False
        self._dict_checked[name_field] = Checker_val_fields_rez(True)
        return True

    def _check_number(self, val, field_o: Field_db_info):
        name_field = field_o.name_mes
        alias = field_o.field_alias
        if isinstance(val, (float, int)):
            self._dict_checked[name_field] = Checker_val_fields_rez(True)
            return True
        if F.is_numeric(val) == False:
            self._dict_checked[name_field] = Checker_val_fields_rez(False, f'"{alias}" должно быть число')
            return False
        self._dict_checked[name_field] = Checker_val_fields_rez(True)
        return True

    def _check_nomen(self, val, field_o: Field_db_info):
        name_field = field_o.name_mes
        alias = field_o.field_alias
        if val == '':
            self._dict_checked[name_field] = Checker_val_fields_rez(True)
            return True
        if self.poz is None:
            self._dict_checked[name_field] = Checker_val_fields_rez(False,
                                                                    f'"{alias}" Проверка недоступна')
            return False
        if 'пл_оуп' not in self.poz.dict_tables:
            self.poz.load_kpl_table('пл_оуп')
        nomen = self.poz.dict_tables['пл_оуп']['Номенклатура_ЕРП']
        if val != nomen:
            self._dict_checked[name_field] = Checker_val_fields_rez(False,
                                                                    f'"{alias}" Наименование должно совпадать с номенклатурой: "{nomen}"')
            return False
        self._dict_checked[name_field] = Checker_val_fields_rez(True)
        return True

    def _check_db(self, val, field_o: Field_db_info):
        def find_val(iter_data, val) -> bool:
            val_str = str(val)
            val_digit = F.valm(val)
            for row in iter_data:
                for it in row:
                    if it in (val_digit, val_str):
                        return True
            return False

        name_field = field_o.name_mes
        alias = field_o.field_alias
        name_db = field_o.select_db
        if self.DICT_ITERS_FOR_CHECK_FIELDS is None:
            self.DICT_ITERS_FOR_CHECK_FIELDS = dict()
        iter_data = self.DICT_ITERS_FOR_CHECK_FIELDS.get(name_db, None)
        if iter_data is None:
            name_tbl_db, name_field_db = name_db.split('.')
            addit_fields = CSQ.get_primary_fields(CFG.Config.project.db_kplan, name_tbl_db)
            list_fields = [name_field_db]
            for addit_field in addit_fields:
                list_fields.append(addit_field)
            iter_data = CSQ.custom_request_c(CFG.Config.project.db_kplan,
                                             f"""SELECT {', '.join(list_fields)} FROM {name_tbl_db};""",
                                             hat_c=False, lazy_method_hours=0.1)

            self.DICT_ITERS_FOR_CHECK_FIELDS[name_db] = iter_data

        if not find_val(iter_data, val):
            self._dict_checked[name_field] = Checker_val_fields_rez(False, f'"{alias}" должно быть по БД')
            return False
        self._dict_checked[name_field] = Checker_val_fields_rez(True)
        return True

    def _check_choose(self, val, field_o: Field_db_info):
        name_field = field_o.name_mes
        alias = field_o.field_alias
        if val == '1':
            self._dict_checked[name_field] = Checker_val_fields_rez(False, f'"{alias}" должно быть выбрано')
            return False
        self._dict_checked[name_field] = Checker_val_fields_rez(True)
        return True

    def _check_erp_format(self, val, field_o: Field_db_info):
        def check_main_str(val, name_field, pref: str = ''):
            if f'{pref}00-0' not in val:
                self._dict_checked[name_field] = Checker_val_fields_rez(False,
                                                                        f'"{alias}" Не корректная запись')
                return False
            if f'{pref}00-000000' in val:
                self._dict_checked[name_field] = Checker_val_fields_rez(False,
                                                                        f'"{alias}" Не корректная запись')
                return False
            if not F.is_numeric(val.split(f'{pref}00-0')[-1]):
                self._dict_checked[name_field] = Checker_val_fields_rez(False,
                                                                        f'"{alias}" Не корректная запись')
                return False
            return True

        name_field = field_o.name_mes
        alias = field_o.field_alias
        if val == '':
            self._dict_checked[name_field] = Checker_val_fields_rez(True)
            return True
        if not check_main_str(val, name_field):
            if not check_main_str(val, name_field, CFG.Config.place.doc_prefix):
                return False

        self._dict_checked[name_field] = Checker_val_fields_rez(True)
        return True

    def _check_empty(self, val, field_o: Field_db_info):
        name_field = field_o.name_mes
        alias = field_o.field_alias
        if val == '':
            self._dict_checked[name_field] = Checker_val_fields_rez(False,
                                                                    f'"{alias}" Не может быть пусто')
            return False
        self._dict_checked[name_field] = Checker_val_fields_rez(True)
        return True

    def _check_date(self, val, field_o: Field_db_info):
        name_field = field_o.name_mes
        alias = field_o.field_alias
        dateformat = '%Y-%m-%d'
        if val == '' or val is None:
            self._dict_checked[name_field] = Checker_val_fields_rez(True)
            return True
        if not F.is_date(val, dateformat):
            self._dict_checked[name_field] = Checker_val_fields_rez(False,
                                                                    f'"{alias}":\nНе корректный формат даты у "{val}",\n должна быть дата формата ГГГГ-ММ-ДД')
            return False
        self._dict_checked[name_field] = Checker_val_fields_rez(True)
        return True

    def _check_state_poz(self, val, field_o: Field_db_info):
        name_field = field_o.name_mes
        alias = field_o.field_alias
        if self.poz is None:
            self._dict_checked[name_field] = Checker_val_fields_rez(False,
                                                                    f'"{alias}" Проверка недоступна')
            return False
        val_str = self.DICT_STATUS_POZ[int(self.poz.Статус)]['Имя']
        if val_str in ('К производству', 'Завершена', 'Изготовление'):
            if 'пл_оуп' not in self.poz.dict_tables:
                self.poz.load_kpl_table('пл_оуп')
            if self.poz.dict_tables['пл_оуп']['№ERP'] in ('', 0, '-'):
                self._dict_checked[name_field] = Checker_val_fields_rez(False,
                                                                        f'Статус без №ERP не может быть {val_str}')
                return False
        self._dict_checked[name_field] = Checker_val_fields_rez(True)
        return True

    def _free(self, val, field_o: Field_db_info):
        self._dict_checked[name_field] = Checker_val_fields_rez(True)
        return True

    def _check_positions_for_closed_mk(self, val, field_o: Field_db_info):
        name_field = field_o.name_mes
        alias = field_o.field_alias
        if not val == 4:
            self._dict_checked[name_field] = Checker_val_fields_rez(True)
            return True
        if self.poz is None:
            self._dict_checked[name_field] = Checker_val_fields_rez(False,
                                                                    f'"{alias}" Проверка недоступна')
            return False

        def list_unclosed_mk(s_num: int):
            list_if_status = CSQ.custom_request_c(
                CFG.Config.project.db_naryad,
                f"""SELECT Дата_завершения, Пномер, НомКплан as "КПЛ", Статус FROM mk
             WHERE НомКплан = {s_num} AND Статус = 'Открыта';""", rez_dict=True)  # 28.11.2025
            list_open_mk = []
            for item in list_if_status:
                if item['Дата_завершения'] == "":
                    list_open_mk.append(item)
            return list_open_mk

        s_num = self.poz.Пномер
        list_mk = list_unclosed_mk(s_num)
        if list_mk:
            self._dict_checked[name_field] = Checker_val_fields_rez(False,
                                                                    f'Не закрыты МК №№: {', '.join([str(_['Пномер']) for _ in list_mk])}')
            return False
        self._dict_checked[name_field] = Checker_val_fields_rez(True)
        return True


class Fields_db_info():
    _DB_ALIASES = {
        'info_fields_kpl.table_kpl': 'table_mes',
        'info_fields_kpl.name': 'field_mes',
        'info_fields_kpl.addit_poki': '_addit_poki',

        'info_fields_kpl.nickname': 'description',
        'info_fields_kpl.hide': 'sys_hide',

        'info_fields_kpl.base': 'base',
        'info_fields_kpl.hand_editable': 'hand_editable',

        'info_fields_kpl.is_system': 'is_system',
        'info_fields_kpl.s_num': 's_num',
        'info_fields_kpl.freeze': 'freeze',
        'info_fields_kpl.auto_load': 'auto_load',
        'info_fields_kpl.enable': 'enable',
        'info_fields_kpl.insert_order': 'insert_order',
        'info_fields_kpl.edit_rules_str_digit_date': 'edit_rules_type_data',

        'podrazdel.alias': 'table_alias',
        'podrazdel.Наименование': 'table_descr',
        'podrazdel.Цвет': 'table_color',
        'podrazdel.Порядок': 'table_order',
        'podrazdel.Имя_первичного_поля': 'table_primary_name',
        'podrazdel.synthetic': 'synthetic',

        'info_fields_kpl.alias_usr': 'field_alias',

        'info_fields_kpl.alias_db': 'select_db',
        'info_fields_kpl.users_rule': 'users_rule',
        'info_fields_kpl.rule_mode_1_disabled': 'rule_off',
        'info_fields_kpl.for_insert': 'for_insert',
        'info_fields_kpl.for_edit': 'for_edit',
        'info_fields_kpl.is_linklike': 'is_linklike',
        'info_fields_kpl.is_bool': 'is_bool',
        'info_fields_kpl.is_state': 'is_state',

    }

    def __init__(self, CHECK_FIELD_RULES=None, poki: int | None = None):
        if poki is None:
            poki = CFG.Config.place.poki
        self.list_fields: list[Field_db_info] = []
        self.list_unchecked: list[dict] = []
        self.force_view: bool = False
        self.first_load: bool = False
        self.use_groups: bool = False

        rez = CSQ.custom_request_c(CFG.Config.project.db_kplan, f"""
            SELECT {', '.join([f'{k} as "{v}"' for k, v in self._DB_ALIASES.items()])} 
            FROM info_fields_kpl 
             INNER JOIN podrazdel ON podrazdel.Имя = info_fields_kpl.table_kpl 
            WHERE podrazdel.poki = {poki} or podrazdel.poki IS NULL
            --{F.now()}""", rez_dict=True)  #
        if not rez:
            CQT.msgbox(f'Ошибка загрузки info_fields_kpl')
            sys.exit()
        self.tables_db: Tables_db_info = Tables_db_info(self)
        data_rules = CSQ.custom_request_c(CFG.Config.project.db_kplan,
                                          "SELECT * FROM info_fields_kpl_check_rules_val",
                                          rez_dict=True)
        data_tbls = CSQ.custom_request_c(CFG.Config.project.db_kplan, f"""SELECT
            Пномер as "id",  
            Имя,
            poki,
            Имя_поля as "norm_name_field",
            Группа_для_расч_норм_и_ганта as "group_for_gant",
            Имя_начала_этапа as "start_plan_name_field",
            Имя_конца_этапа as "end_plan_name_field",
            Имя_начала_этапа_факт as "start_fact_name_field",
            Имя_конца_этапа_факт as "end_fact_name_field",
            default_hours_day_gant as "default_hours_day_gant",
            Источник_первичного_поля_info_fields_kpl as "source_table_primary_name",
            Источник_для_join_поля_info_fields_kpl as "source_table_for_join",
            join_order as "join_order",
            Это_группа_сборки as "main_group" 
             FROM podrazdel --{F.now()}""",
                                         rez_dict=True)
        dict_data_tbls = F.deploy_dict_c(data_tbls, 'Имя')
        for it in rez:
            f: Field_db_info = Field_db_info(self, it)

            self.list_fields.append(f)
            table = self.tables_db.add_table(f.table_mes, f.table_color, f.table_descr, f.table_alias,
                                             f.table_order, f.table_primary_name, f.synthetic,
                                             dict_data_tbls[f.table_mes])
            f.parent_tbale = table
            table.add_field(f)

            if CHECK_FIELD_RULES:
                rules = [CHECK_FIELD_RULES.find(_['rule']) for _ in data_rules
                         if _['field'] == f.s_num]
                if rules:
                    f.tuple_rules = tuple(sorted(rules, key=lambda x: x.priority))
                else:
                    if f.for_edit:
                        if not Checker_val_fields.is_auto_rule_applied(f):
                            self.list_unchecked.append(
                                {'Номер': f.s_num,
                                 'Таблица': f.table_mes,
                                 'Поле': f.field_mes,
                                 'Алиас': f.field_alias,

                                 })  # f'{}. {f.name_mes}({f.field_alias})'

        for tbl in self.tables_db.tabels:
            tbl.load_source_table_primary_name()
            tbl.load_source_table_for_join()
            tbl.apply_poki()

    @property
    def dict_fields(self):
        rez: dict[str, 'Field_db_info'] = {}
        for f in self.list_fields:
            name = f"{f.table_mes}.{f.field_mes}"
            rez[name] = f
        return rez

    @property
    def dict_nums(self) -> dict[int, Field_db_info]:
        rez = dict()
        for f in self.list_fields:
            rez[f.s_num] = f
        return rez

    def _get_path_user_cfg(self, pref: str = '') -> str:
        """

        :param pref: 'f"poki_{CFG.Config.place.poki}_"'
        :return:
        """

        path = os.path.join(tmp_dir(), f'{pref}fields.pickle')
        return path

    def load_user_data(self, pref: str = '') -> dict[dict] | None:
        if F.existence_file_c(self._get_path_user_cfg(pref)):
            dict_cnf = F.load_file_pickle(self._get_path_user_cfg(pref))
            return dict_cnf
        return

    def save_user_data(self):
        rez_dict = {_.name_mes: {'hidden': not _.usr_hide, 'order': _.usr_idx} for _ in self.list_fields}
        F.save_file_pickle(self._get_path_user_cfg(f"poki_{CFG.Config.place.poki}_"), rez_dict)
        return True

    def fill_tbl_idx(self, t: CQT.TableContext):
        for name, idx in t.nf.items():
            self.dict_fields[name].tbl_idx = idx

    def get_aliases(self) -> dict[str, str]:
        return {_.name_mes: _.name_alias for _ in self.dict_fields.values()}

    def find(self, s_num: int) -> Field_db_info | None:
        if s_num in self.dict_nums:
            return self.dict_nums[s_num]
        return None

    def fix_indx(self):
        items = list([_ for _ in self.dict_fields.values() if _.is_loaded])
        items_not_load = list([_ for _ in self.dict_fields.values() if not _.is_loaded])

        # 1. фиксированные индексы (freeze)
        frozen = {it.freeze for it in items if it.freeze is not None}

        # 2. сначала расставим freeze как есть
        for it in items:
            if it.freeze is not None:
                it.usr_idx = it.freeze

        # 3. сортировка (стабильная)
        items.sort(key=lambda x: (
            x.usr_idx is None,
            x.usr_idx if x.usr_idx is not None else 0
        ))

        next_idx = 1

        for it in items:
            # freeze не трогаем вообще
            if it.freeze is not None:
                next_idx = max(next_idx, it.freeze + 1)
                continue

            # ищем ближайший свободный индекс
            candidate = next_idx

            # пропускаем занятые freeze
            while candidate in frozen:
                candidate += 1

            # всегда прижимаем к candidate
            it.usr_idx = candidate
            next_idx = candidate + 1

        # 4. пересобираем list в новом порядке
        self.list_fields = sorted(items, key=lambda x: x.usr_idx)

        for it in items_not_load:
            it.usr_idx = next_idx
            self.list_fields.append(it)
            next_idx += 1


class Field_db_info(_ImportDb):
    def __init__(self, parent: Fields_db_info, item: dict):
        self.parent: Fields_db_info = parent
        self.parent_tbale: Table_db_info | None = None
        self.table_mes: str | None = None
        self.field_mes: str | None = None
        self.description: str | None = None
        self.sys_hide: bool | None = None
        self.usr_hide: bool | None = None
        self.usr_idx: int | None = None
        self.tbl_idx: int | None = None
        self.base: bool | None = None
        self.hand_editable: bool | None = None
        self.is_system: bool | None = None
        self.s_num: int | None = None
        self.freeze: int | None = None
        self.table_alias: str | None = None
        self.table_descr: str | None = None
        self.field_alias: str | None = None
        self.table_color: str | Color | None = None
        self.select_db: str | None = None
        self.users_rule: list | str | None = None
        self.rule_off: bool | None = None
        self.accessed: bool | None = None
        self.auto_load: bool | None = None
        self.enable: bool | None = None
        self.for_insert: bool | None = None
        self.for_edit: bool | None = None
        self.synthetic: bool | None = None
        self.table_order: int | None = None
        self.table_primary_name: str | None = None
        self.is_linklike: bool | None = None
        self.is_bool: int | None = None
        self.is_state: bool | None = None
        self._addit_poki: int | None = None
        self.insert_order: int | None = None
        self.edit_rules_type_data: type | None = None

        self.parce_row_dict(item)

        self.usr_idx = self.s_num

        self.tuple_rules: tuple[Check_field_rule] = tuple()
        self._post_parse_users_rule()
        self._post_parse_color()
        self._calc_access()
        self._calc_edit_rules_type_data()
        if self._addit_poki is not None and self._addit_poki != CFG.Config.place.poki:
            self.enable = False

    def __lt__(self, other: Field_db_info):
        if self.name_mes > other.name_mes:
            return True

    @property
    def select_db_tbl_name(self) -> str:
        return self.select_db.split('.')[0]

    @property
    def is_id_like(self) -> bool:
        return self.parent_tbale.table_primary_name == self.field_mes

    @property
    def name_mes(self):
        return f'{self.table_mes}.{self.field_mes}'

    @property
    def name_alias(self):
        if self.table_alias:
            return f'{self.table_alias}\n{self.field_alias}'
        else:
            return f'{self.field_alias}'

    def __repr__(self):
        type_data = self.type_db_field or ''

        return (f'{self.usr_idx}.({type_data}) {self.name_mes} = "{self.select_db}" AS "{self.name_alias}",'
                f' h={"True" if self.is_hidden else "False"}, load={"True" if self.is_loaded else "False"}')

    @property
    def type_db_field(self) -> str | None:
        if self.parent_tbale.dict_types_data and self.field_mes in self.parent_tbale.dict_types_data:
            return self.parent_tbale.dict_types_data[self.field_mes]
        return

    @property
    def is_freeze(self) -> bool:
        if self.freeze is None:
            return False
        return True

    @property
    def is_hidden(self) -> bool:
        if self.parent.force_view:
            return False
        if self.sys_hide:
            return True
        if self.parent.first_load:
            if self.base:
                return False
            return True
        if not self.usr_hide:
            return False
        return True

    @property
    def is_loaded(self) -> bool:
        if not self.enable:
            return False
        if not self.auto_load:
            return False
        if self.parent.force_view:
            return True
        if self.is_system:
            return True
        if not self.is_hidden:
            return True
        return False

    def _post_parse_color(self):
        if isinstance(self.table_color, str):
            self.table_color = Color(self.table_color)

    def _post_parse_users_rule(self):
        res = set()
        if self.users_rule:
            if isinstance(self.users_rule, str):
                res = set(self.users_rule.split(';'))
        self.users_rule = res

    def _calc_edit_rules_type_data(self):
        DICT_TYPE_DATA_TO_RULE_NAME = {
            'str': str,
            'date': datetime.datetime,
            'digit': float,
            'int': int,
        }
        self.edit_rules_type_data = DICT_TYPE_DATA_TO_RULE_NAME.get(self.edit_rules_type_data, None)

    def _calc_access(self):
        if not self.users_rule:
            self.accessed = True
            return
        user_has_rule = F.user_name() in self.users_rule or CFG.Config.user_config.is_developer
        if user_has_rule:
            self.accessed = not self.rule_off
            return
        self.accessed = self.rule_off


class Type_day_gant():
    def __init__(self, name, text, emoj, full_text):
        self.name: str = name
        self.text: str = text
        self.emoj: str = emoj
        self.full_text: str = full_text

    @property
    def emoj_and_text(self):
        text = self.text + " " * (3 - len(self.text))
        return f'{self.emoj} {text}'

    def __eq__(self, other):
        return self.name == other.name

    def __hash__(self):
        return hash(self.name)

    def __repr__(self):
        return f"Type_day_gant(name='{self.name}', text='{self.text}', emoj='{self.emoj}')"


class Types_day_gant():
    plan: Type_day_gant = Type_day_gant('plan', 'Пл.', CEMOJ.ДокументыДанные.plan, 'План')
    fact: Type_day_gant = Type_day_gant('fact', 'Ф.', CEMOJ.ДокументыДанные.fact, 'Факт')

    @classmethod
    def find(cls, name) -> Type_day_gant:
        for attr_name, attr in F.get_all_attrs_with_properties(cls).items():
            if attr.name == name:
                return attr

    @classmethod
    def list(cls) -> list[Type_day_gant]:
        return [cls.plan, cls.fact]


class Cell_etap_gant():
    def __init__(self, etap: Etap_gant, type_day_gant: Type_day_gant, norm: int | float | None = None,
                 is_replaced: bool = False):
        self.type: Type_day_gant = type_day_gant
        self.etap: Etap_gant = etap
        self.norm: int | float | None = norm  # minutes
        self.is_replaced: bool = is_replaced

    def get_hours(self, digits: int = 2) -> float | None:
        if self.norm is None:
            return None
        return round(self.norm / 60, digits)

    def get_minutes(self, digits: int = 2) -> float | None:
        if self.norm is None:
            return None
        return round(self.norm, digits)

    def for_tbl(self) -> str | int | float:
        if self.norm is None:
            return ''
        val_hours = self.norm / 60
        rounded_hours = round(val_hours, 1)
        return int(rounded_hours) if rounded_hours.is_integer() else rounded_hours

    def __repr__(self):
        norm_str = f", norm={self.norm}" if self.norm is not None else ""
        return f"Cell_etap_gant(etap={repr(self.etap)}, type={self.type}{norm_str})"


class Etap_gant():
    def __init__(self, day_gant: Day_gant, tbl_db: Table_db_info):
        self.day_gant_p: Day_gant = day_gant
        self.tbl_db: str | None = tbl_db.name
        self._cell_plan: Cell_etap_gant | None = None
        self._cell_fact: Cell_etap_gant | None = None

    def __repr__(self):
        tbl_str = f"{self.tbl_db}" if self.tbl_db else "tbl_db=None"
        plan_inf = f'  {self._cell_plan.norm}  ' if self._cell_plan else '❌'
        fact_inf = f'  {self._cell_fact.norm}  ' if self._cell_fact else '❌'
        return f"Etap_gant({tbl_str}) plan:{plan_inf}, fact:{fact_inf}"

    def is_replaced(self, type_day: Type_day_gant) -> bool:
        cell = self.get_cell(type_day)
        if cell is None:
            return False
        return cell.is_replaced

    def get_cell(self, type_day: Type_day_gant) -> Cell_etap_gant:
        if type_day == Types_day_gant.plan:
            return self._cell_plan
        else:
            return self._cell_fact

    def __add_agregate_etap_element(self, new_cell: Cell_etap_gant):
        if self.tbl_db not in self.day_gant_p.poz.dict_agregate_etaps:
            self.day_gant_p.poz.dict_agregate_etaps[self.tbl_db] = dict()
        date = self.day_gant_p.date
        new_min_date = date
        new_max_date = date
        if new_cell.type in self.day_gant_p.poz.dict_agregate_etaps[self.tbl_db]:
            old_min_date, old_max_date = self.day_gant_p.poz.dict_agregate_etaps[self.tbl_db][new_cell.type]
            new_min_date = old_min_date
            if date < old_min_date:
                new_min_date = date

            new_max_date = old_max_date
            if date > old_max_date:
                new_max_date = date

        self.day_gant_p.poz.dict_agregate_etaps[self.tbl_db][new_cell.type] = (new_min_date,
                                                                               new_max_date)  # Метка для быстрой прорисовки строк локальный

    def add_cell(self, type_day_gant: Type_day_gant, norm: int | float | None = None,
                 is_replaced: bool = False) -> Cell_etap_gant:
        new_cell = Cell_etap_gant(self, type_day_gant, norm, is_replaced)
        if type_day_gant == Types_day_gant.plan:
            self._cell_plan = new_cell
        else:
            self._cell_fact = new_cell

        self.__add_agregate_etap_element(new_cell)  # добавляем метку

        return new_cell


class Day_gant():
    def __init__(self, poz: Poz_gant, date: datetime.datetime, day_cld: Month_cld_day, custom_weekend: bool = False):
        self.poz: Poz_gant = poz
        self.dict_etaps: dict[str, Etap_gant] = dict()
        self.day_cld: Month_cld_day = day_cld
        self.date: datetime.datetime = date
        self.custom_weekend: bool = custom_weekend

    def __repr__(self):
        date_str = self.date.strftime("%Y-%m-%d") if self.date else "None"
        return f"Day_gant(poz_id={self.poz.poz_id}, date={date_str}, etaps_count={len(self.dict_etaps)})"

    def is_replaced(self, name_etap: str, type_day: Type_day_gant) -> bool:
        etap = self.dict_etaps[name_etap]
        return etap.is_replaced(type_day)

    def add_etap(self, tbl_db: Table_db_info) -> Etap_gant:
        new_etap = Etap_gant(self, tbl_db)
        self.dict_etaps[tbl_db.name] = new_etap
        return new_etap


class Tmp_gr_tbl():
    def __init__(self, sm_hours):
        self.start: datetime.datetime | None = None
        self.end: datetime.datetime | None = None
        self.s_time_hours: float | int = 0
        self.s_time_smen: int = 0
        self._sm_hours = sm_hours

    def __repr__(self):
        start_str = self.start.strftime("%Y-%m-%d") if self.start else "None"
        end_str = self.end.strftime("%Y-%m-%d") if self.end else "None"
        return f"Tmp_gr_tbl(start={start_str}, end={end_str}, h={self.s_time_hours}, sm={self.s_time_smen})"

    def calc_end(self, start: datetime.datetime, dict_cld: dict[datetime.datetime, Month_cld_day],
                 dict_cust_wends: dict[datetime.datetime, bool]):
        def calc_work_day(date: datetime.datetime, smen: int) -> datetime.datetime:
            cnter = 0
            for date_dt, cld_day in dict_cld.items():
                if date_dt < date:
                    continue
                if cld_day.is_holyday or date_dt in dict_cust_wends:
                    pass
                else:
                    cnter += 1
                if cnter == smen:
                    return date_dt

        self.start = calc_work_day(start, 1)
        self.end = calc_work_day(start, self.s_time_smen)


class Tmp_gr():
    def __init__(self):
        self.start: datetime.datetime | None = None
        self.end: datetime.datetime | None = None
        self.dict_tbls: dict[str, Tmp_gr_tbl] = dict()

    def __repr__(self):
        start_str = self.start.strftime("%Y-%m-%d") if self.start else "None"
        end_str = self.end.strftime("%Y-%m-%d") if self.end else "None"

        max_tbl = None
        max_smen = 0
        if self.dict_tbls:
            max_tbl = self.get_max_gr_tbl()
            max_smen = max_tbl.s_time_smen

        return (f"Tmp_gr({'; '.join([_ for _ in self.dict_tbls.keys()])}, start={start_str}, end={end_str},"
                f" tables={len(self.dict_tbls)},"
                f" max_smen={max_smen},"
                f" filled={self.is_filled})")

    @property
    def is_filled(self) -> bool:
        for it in self.dict_tbls.values():
            if it.s_time_smen:
                return True
        return False

    def get_max_gr_tbl(self) -> Tmp_gr_tbl | None:
        sorted_gr = sorted([_ for _ in self.dict_tbls.values()], key=lambda x: x.s_time_smen)
        if not sorted_gr:
            return
        return sorted_gr[-1]

    def upd_h(self, k_compress: int | float):
        for tbl_name, gr_tbl_o in self.dict_tbls.items():
            gr_tbl_o._sm_hours = gr_tbl_o._sm_hours / k_compress
            gr_tbl_o.s_time_smen = F.round_up(gr_tbl_o.s_time_hours / gr_tbl_o._sm_hours)

    def add_h(self, tbl_name: str, h: int | float, sm_hours: int):
        if tbl_name not in self.dict_tbls:
            self.dict_tbls[tbl_name] = Tmp_gr_tbl(sm_hours)

        gr_tbl_o = self.dict_tbls[tbl_name]
        gr_tbl_o.s_time_hours += h
        gr_tbl_o.s_time_smen = F.round_up(gr_tbl_o.s_time_hours / gr_tbl_o._sm_hours)

    def calc_start_end(self, start: datetime.datetime, dict_cld: dict[datetime.datetime, Month_cld_day],
                       dict_cust_wends: dict[datetime.datetime, bool]):

        [_.calc_end(start, dict_cld, dict_cust_wends) for _ in self.dict_tbls.values()]
        max_tbl = self.get_max_gr_tbl()
        if max_tbl is None:
            return
        self.start = max_tbl.start
        self.end = max_tbl.end


class Gant_agregator():
    def __init__(self):
        self.db = CFG.Config.project.db_kplan

    def update(self, data: list[dict], id_poz: int):
        self.clear(id_poz=id_poz)
        CSQ.custom_request_c(self.db, f"""INSERT INTO gant_poz_val_by_day (id_poz, 
            etap_podrazdel, 
            day_dt, 
            val_minutes)   VALUES (?, ?, ?, ?); """, list_of_lists_c=data)
        pass

    def clear(self, id_poz: int):
        rez = CSQ.custom_request_c(self.db, f"""DELETE FROM gant_poz_val_by_day WHERE id_poz == {id_poz}; """)

    def load(self, date_start: datetime.datetime,
             date_end: datetime.datetime,
             list_id_poz: list[int] | None = None,
             id_etap: list[int] | None = None) -> list[dict]:
        where_id_poz = ''
        where_id_etap = ''
        if list_id_poz:
            where_id_poz = f'AND id_poz in ({CSQ.prepare_list_to_tuple(list_id_poz)}) '
        if id_etap:
            where_id_etap = f'AND etap_podrazdel IN ({CSQ.prepare_list_to_tuple(id_etap)}) '
        rez = CSQ.custom_request_c(
            self.db,
            f"""SELECT 
            gant_poz_val_by_day.*,
            status_poz.Имя as "state", 
            napravl_deyat.Имя as "napr_d", 
            plan.Позиция as "poz", 
            пл_оуп.Количество as "count",
            пл_оуп."№проекта" as "np", 
            пл_оуп."№ERP" as "zp" 
        FROM gant_poz_val_by_day
        INNER JOIN plan on plan.Пномер = gant_poz_val_by_day.id_poz
        INNER JOIN status_poz on status_poz.Пномер = plan.Статус
        INNER JOIN napravl_deyat on napravl_deyat.Пномер = plan.Направление_деятельности
        INNER JOIN пл_оуп on пл_оуп.НомПл = plan.Пномер 
        WHERE Date(day_dt) BETWEEN "{date_start.date()}" 
            AND "{date_end.date()}" {where_id_poz} {where_id_etap}; -- {F.now()}""",
            rez_dict=True)
        return rez


class Poz_gant():
    def __init__(self, poz_id: int):
        self.poz_id: int = poz_id
        self.dict_days: dict[datetime.datetime, Day_gant] = dict()
        self.min_date_month: datetime.datetime | None = None
        self.max_date_month: datetime.datetime | None = None
        self.dict_agregate_etaps: dict[str, dict[Type_day_gant, tuple]] | None = dict()
        self.err_recalc: list[str] = []

    def __getstate__(self):
        state = self.__dict__.copy()

        # если есть Qt или тяжёлые объекты
        for k, v in list(state.items()):
            if 'Qt' in str(type(v)):
                del state[k]

        return state

    def __setstate__(self, state):
        # сначала дефолты (критично!)
        # self.name = None
        # self.parent = None

        # потом реальные данные
        self.__dict__.update(state)

    def min_day_agr(self) -> datetime.datetime:
        plan = Types_day_gant.plan
        return min([_[plan][0] for _ in self.dict_agregate_etaps.values() if plan in _])

    def max_day_agr(self) -> datetime.datetime:
        plan = Types_day_gant.plan
        return max([_[plan][1] for _ in self.dict_agregate_etaps.values() if plan in _])

    def __repr__(self):
        return f"Poz_gant(poz_id={self.poz_id}, days_count={len(self.dict_days)})"

    def _clear(self):
        self.dict_agregate_etaps = dict()
        self.dict_days = dict()
        self.min_date_month: datetime.datetime | None = None
        self.max_date_month: datetime.datetime | None = None

    def get_etap_gant_summ_minutes(self, tbl_db: Table_db_info, type_day: Type_day_gant) -> int | float:
        summ = 0
        for dt_day, day_gant in self.dict_days.items():
            for name, etap_gant in day_gant.dict_etaps.items():
                if etap_gant.tbl_db == tbl_db.name:
                    cell_gant = etap_gant.get_cell(type_day)
                    if cell_gant:
                        summ += cell_gant.norm

        return summ

    def add_day(self, date: datetime.datetime, day_cld: Month_cld_day, custom_weekend: bool = False) -> Day_gant:
        day = Day_gant(self, date, day_cld, custom_weekend)
        self.dict_days[day.date] = day
        return day

    def _check_repair_unfilled_dates(self, dict_fields_db_info: dict[str, Field_db_info],
                                     DICT_CLD: dict[datetime.datetime, Month_cld_day],
                                     dates_etap_plan: dict,
                                     row_time_etap: dict) -> dict:
        def calc_start_end(current_tbl, time_h) -> tuple[str, str]:
            start = None
            end = None
            prev_tbl: Table_db_info = current_tbl.get_previous()
            if prev_tbl is not None:
                if (prev_tbl.end_plan_name_field_full_name in dates_etap_plan and
                        dates_etap_plan[prev_tbl.end_plan_name_field_full_name]):
                    start = dates_etap_plan[prev_tbl.end_plan_name_field_full_name]
            if start is None or start == '':
                if self.min_date_month:
                    start = F.datetostr(self.min_date_month, "%Y-%m-%d")
                else:
                    self.err_recalc.append(f'Не удается определить дату в КПЛ {self.poz_id} для'
                                           f' {current_tbl.norm_full_name}.')
                    return '', ''
            count_days = F.round_up(time_h / 8)
            if start is not None and F.is_date(start, "%Y-%m-%d"):
                end = F.date_add_days(start, count_days, "%Y-%m-%d", "%Y-%m-%d")
            return start, end

        for name, time_h in row_time_etap.items():
            if not time_h:
                continue
            if not 'нчас_' in name.lower():
                continue
            if name in dict_fields_db_info:
                field = dict_fields_db_info[name]
                tbl = field.parent_tbale
                start_name = tbl.start_plan_name_field_full_name
                end_name = tbl.end_plan_name_field_full_name
                fl_calc = False
                if start_name in dates_etap_plan and dates_etap_plan[start_name] == '':
                    fl_calc = True
                if end_name in dates_etap_plan and dates_etap_plan[end_name] == '':
                    fl_calc = True
                if fl_calc:
                    start_str_date, end_str_date = calc_start_end(tbl, time_h)
                    if start_name in dates_etap_plan and dates_etap_plan[start_name] == '':
                        print(f'{start_name} new date {start_str_date}')
                        dates_etap_plan[start_name] = start_str_date
                    if end_name in dates_etap_plan and dates_etap_plan[end_name] == '':
                        print(f'{end_name} new date {end_str_date}')
                        dates_etap_plan[end_name] = end_str_date
        return dates_etap_plan

    def _fix_holiday_starts_ends(self, DICT_CLD: dict[datetime.datetime, Month_cld_day], dict_dates: dict) -> dict:
        clear_dict = {k: F.strtodate(v, "%Y-%m-%d") for k, v in dict_dates.items() if F.is_date(v, "%Y-%m-%d")}
        for name, date in clear_dict.items():
            days_add = 0
            tmp_date = copy.deepcopy(date)
            while True:
                if tmp_date not in DICT_CLD:
                    print(f'ERR Поз.{self.poz_id} etap {name} - date out of range {tmp_date}')
                    return dict_dates  #
                day: Month_cld_day = DICT_CLD[tmp_date]
                if day.is_holyday:
                    days_add += 1
                    tmp_date += datetime.timedelta(days=1)
                else:
                    break
            if days_add:
                print(f'    {name} adds {days_add} days')
                dict_dates[name] = F.datetostr(tmp_date, "%Y-%m-%d")
        return dict_dates

    def _calc_min_max_dates_month(self, dict_dates):
        min_date = None
        max_date = None
        for tbl, etap in dict_dates.items():
            for type_row, item in etap.items():
                if item is None:
                    continue
                tmp_min = None
                tmp_max = None
                if item['dict_days']:
                    tmp_min = min(list(item['dict_days'].keys()))
                    tmp_max = max(list(item['dict_days'].keys()))
                if tmp_min is not None and (min_date is None or min_date > tmp_min):
                    min_date = tmp_min
                if tmp_max is not None and (max_date is None or max_date < tmp_max):
                    max_date = tmp_max
        if min_date is None:
            return None, None
        if max_date is None:
            return None, None
        self.min_date_month = F.start_end_dates_c(min_date, '', 'm', '')[0]
        self.max_date_month = F.start_of_day(F.start_end_dates_c(max_date, '', 'm', '')[1])
        return

    def recalc_etap_by_cust_limit(self, row_dates_etap_plan: dict, row_time_etap: dict,
                                  dict_template_cld: dict[datetime.datetime, Month_cld_day],
                                  dict_fields_db_info: dict[str, Field_db_info],
                                  fields_db_info: Fields_db_info,
                                  dict_cust_wends: dict[datetime.datetime, bool],
                                  dict_cust_limits: dict[str, float]
                                  ) -> dict:

        def calc_date_by_limit(tbl_db, val_limit) -> datetime.datetime | None:

            name_start = tbl_db.start_plan_name_field_full_name
            name_end = tbl_db.end_plan_name_field_full_name
            if not val_limit:
                return
            if name_start not in row_dates_etap_plan:
                return
            if not row_dates_etap_plan[name_start]:
                return

            start_date = F.strtodate(row_dates_etap_plan[name_start], "%Y-%m-%d")

            norm_h = 0
            if tbl_db.is_composite:
                for field in tbl_db.get_composite_fields(False):
                    if field.name_mes in row_time_etap:
                        norm_h += row_time_etap[field.name_mes]
            else:
                if tbl_db.norm_full_name in row_time_etap:
                    norm_h += row_time_etap[tbl_db.norm_full_name]

            count_d = F.round_up(norm_h / val_limit)
            cnter = 0
            for dt_day, cld_day in dict_template_cld.items():
                if dt_day < start_date:
                    continue
                if  cld_day.is_holyday or dt_day in dict_cust_wends:
                    pass
                else:
                    cnter += 1
                if cnter == count_d:
                    break
            return dt_day

        for name_tbl_db, val_limit in dict_cust_limits.items():
            tbl_db = fields_db_info.tables_db.get_table(name_tbl_db)
            date_end_dt = calc_date_by_limit(tbl_db, val_limit)
            if date_end_dt is None:
                self.err_recalc.append(f'Неудачно пересчитан этап {tbl_db.alias}')
                continue
            date_end = F.datetostr(date_end_dt, "%Y-%m-%d")
            name_field_end = tbl_db.end_plan_name_field_full_name
            if name_field_end in row_dates_etap_plan:
                print(f'{name_field_end}: было {row_dates_etap_plan[name_field_end]} стало {date_end} ')
                row_dates_etap_plan[name_field_end] = date_end
        return row_dates_etap_plan

    def recalc_days(self, row_dates_etap_plan: dict, row_time_etap: dict,
                    dict_template_cld: dict[datetime.datetime, Month_cld_day],
                    dict_fields_db_info: dict[str, Field_db_info],
                    fields_db_info: Fields_db_info,
                    dict_cust_wends: dict[datetime.datetime, bool],
                    recalc_days: datetime.datetime | None = None,
                    recalc_days_end: datetime.datetime | None = None
                    ) -> dict:

        def count_holidays(dt_start, dt_end):
            cnt = 0
            for dt, month_o in dict_template_cld.items():
                if dt_end >= dt >= dt_start:
                    if month_o.is_holyday or dt in dict_cust_wends:
                        cnt += 1
            return cnt

        start_day = recalc_days
        end_day = recalc_days_end

        tmp_dict_grps: dict[int, Tmp_gr] = {gr: Tmp_gr() for gr in fields_db_info.tables_db.dict_groups_gant.keys()}

        for gr_id, list_tbl_db in fields_db_info.tables_db.dict_groups_gant.items():
            for tbl in list_tbl_db:
                if tbl.is_composite:
                    for field in tbl.get_composite_fields(False):
                        if field.name_mes in row_time_etap:
                            tmp_dict_grps[gr_id].add_h(tbl.name, row_time_etap[field.name_mes],
                                                       tbl.default_hours_day_gant)
                else:
                    if tbl.norm_full_name in row_time_etap:
                        tmp_dict_grps[gr_id].add_h(tbl.name, row_time_etap[tbl.norm_full_name],
                                                   tbl.default_hours_day_gant)

        def recalc_groups(tmp_dict_grps: dict,
                          tmp_day_dt: datetime.datetime) -> tuple[dict, datetime.datetime, datetime.datetime]:
            pre_max_date = None
            pre_min_date = None
            for gr in tmp_dict_grps.values():
                gr.calc_start_end(tmp_day_dt, dict_template_cld, dict_cust_wends)
                if gr.is_filled:
                    if gr.end:
                        tmp_day_dt = F.date_add_days(gr.end, 1, '', '')
                    if gr.end and (pre_max_date is None or gr.end > pre_max_date):
                        pre_max_date = gr.end
                    if gr.start and (pre_min_date is None or gr.start < pre_min_date):
                        pre_min_date = gr.start
            return tmp_dict_grps, pre_min_date, pre_max_date

        first_day_gr = start_day if start_day else end_day

        pre_tmp_dict_grps = copy.deepcopy(tmp_dict_grps)
        _, pre_min_date, pre_max_date = recalc_groups(pre_tmp_dict_grps, copy.copy(first_day_gr))
        if pre_min_date is None or pre_max_date is None:
            print(f'ERROR recalc_days: pre_min_date is None or pre_max_date is None')
            return row_dates_etap_plan

        dict_grps = None
        if start_day and not end_day:
            dict_grps = _
        if start_day and end_day:
            if pre_max_date <= end_day:
                dict_grps = _
            else:
                koef_compress = (end_day - start_day).days / (pre_max_date - pre_min_date).days
                for gr in tmp_dict_grps.values():
                    gr.upd_h(koef_compress)
                dict_grps, pre_min_date, pre_max_date = recalc_groups(tmp_dict_grps, copy.copy(start_day))

        if not start_day and end_day:
            delta_days = (pre_max_date - pre_min_date).days - count_holidays(pre_min_date, pre_max_date)
            cnter = 0
            cnter_dt = copy.deepcopy(pre_min_date)
            while cnter <= delta_days:
                if cnter_dt not in dict_template_cld:
                    break
                if not dict_template_cld[cnter_dt].is_holyday and cnter_dt not in dict_cust_wends:
                    cnter += 1
                cnter_dt = F.date_add_days(cnter_dt, -1, '', '')

            start_day = F.date_add_days(pre_min_date, -cnter, '', '')
            dict_grps, pre_min_date, pre_max_date = recalc_groups(tmp_dict_grps, start_day)

        if dict_grps is None:
            print(f'ERROR recalc_days: dict_grps is None')
            return row_dates_etap_plan

        for gr, list_tbl_db in fields_db_info.tables_db.dict_groups_gant.items():
            gr_it = dict_grps[gr]
            for name_tbl_db, tmp_dict_grp in gr_it.dict_tbls.items():
                if not tmp_dict_grp.s_time_smen:
                    continue
                tbl_db = fields_db_info.tables_db.get_table(name_tbl_db)
                date_start = F.datetostr(tmp_dict_grp.start, "%Y-%m-%d")
                date_end = F.datetostr(tmp_dict_grp.end, "%Y-%m-%d")
                name_field_start = tbl_db.start_plan_name_field_full_name
                name_field_end = tbl_db.end_plan_name_field_full_name
                if name_field_start in row_dates_etap_plan:
                    print(f'{name_field_start}: было {row_dates_etap_plan[name_field_start]} стало {date_start} ')
                    row_dates_etap_plan[name_field_start] = date_start
                if name_field_end in row_dates_etap_plan:
                    print(f'{name_field_end}: было {row_dates_etap_plan[name_field_end]} стало {date_end} ')
                    row_dates_etap_plan[name_field_end] = date_end
        return row_dates_etap_plan

    def clear_dates(self, poz: Pozition) -> bool:
        row_dates_etap_plan = copy.deepcopy(poz.row_dates_etap_plan)
        new_row_dates_etap_plan = dict()
        for field, data in row_dates_etap_plan.items():
            new_row_dates_etap_plan[field] = ''
        fl = poz.update_row_etaps(new_row_dates_etap_plan)
        return fl

    def recalc(self, poz: Pozition, dict_template_cld: dict[datetime.datetime, Month_cld_day],
               dict_fields_db_info: dict[str, Field_db_info], fields_db_info: Fields_db_info,
               plan_custom_weekends: Plan_custom_weekends,
               recalc_days: datetime.datetime | None = None,
               recalc_days_end: datetime.datetime | None = None,
               dict_cust_limits: dict | None = None
               ) -> bool:
        

        
        self._clear()
        dict_cust_wends: dict[datetime.datetime, bool] = plan_custom_weekends.current_dict_weekends
        
        def is_holyday_or_cust_wend(dt_day)->bool:
            cld_day = dict_template_cld[dt_day]
            if cld_day.is_holyday or dt_day in dict_cust_wends:
                return True
            return False
        
        def calc_united_dates(dict_dates, dict_replace_dates, dict_norms,
                              dict_template_cld: dict[datetime.datetime, Month_cld_day],
                              dict_cust_wends: dict[datetime.datetime, bool]) -> dict[Table_db_info, dict]:

            base_dates = dict()
            dict_cleared_dates = {k: v for k, v in dict_dates.items() if F.is_date(v, "%Y-%m-%d") and '.' in k}
            # =======================================
            # fill base_dates - plan(start,end,norma)
            # =======================================
            for name, date in dict_cleared_dates.items():
                if name in dict_fields_db_info:
                    field = dict_fields_db_info[name]
                    tbl = field.parent_tbale

                    if tbl.synthetic:
                        continue
                    if field.field_mes not in (tbl.start_plan_name_field, tbl.end_plan_name_field):
                        continue

                    if tbl not in base_dates:
                        base_dates[tbl] = {'plan': None, 'fact': None}
                        base_dates[tbl]['plan'] = {
                            'start': None,
                            'end': None,
                            'norma': None,
                            'dict_days': dict()
                        }
                    item = base_dates[tbl]['plan']
                    if item['norma'] is None:
                        norma = 0

                        if tbl.is_composite:
                            norma = 0
                            for field_comp in tbl.get_composite_fields(True):
                                if field_comp.name_mes in dict_norms:
                                    norma += dict_norms[field_comp.name_mes]
                        else:
                            if tbl.norm_full_name in dict_norms:
                                norma = dict_norms[tbl.norm_full_name]
                        item['norma'] = norma

                    dt_date = F.strtodate(date, "%Y-%m-%d")
                    if field.field_mes == tbl.start_plan_name_field and (item['start'] is None
                                                                         or dt_date < item['start']):
                        item['start'] = dt_date
                    if field.field_mes == tbl.end_plan_name_field and (item['end'] is None
                                                                       or dt_date > item['end']):
                        item['end'] = dt_date

            # =======================================
            # fill base_dates  - dict_days for dict_replace_dates
            # =======================================
            if dict_replace_dates:
                for podr, dict_dates in dict_replace_dates.items():
                    clear_name_tbl = podr.replace("факт_", '').replace("план_", "")
                    type_row = None
                    if "факт_" in podr:
                        type_row = Types_day_gant.fact
                    if "план_" in podr:
                        type_row = Types_day_gant.plan
                    if type_row is None:
                        continue
                    tbl = fields_db_info.tables_db.get_table(clear_name_tbl)
                    if tbl is None:
                        continue
                    for date_str, norm in dict_dates.items():
                        if not F.is_date(date_str, "%d\n%m\n%y"):
                            continue
                        dt_date = F.strtodate(date_str, "%d\n%m\n%y")
                        if tbl not in base_dates:
                            base_dates[tbl] = {'plan': None, 'fact': None}
                        if base_dates[tbl][type_row.name] is None:
                            base_dates[tbl][type_row.name] = {
                                'start': None,
                                'end': None,
                                'norma': None,
                                'dict_days': dict()
                            }

                        item = base_dates[tbl][type_row.name]
                        item['dict_days'][dt_date] = norm
                        item['start'] = None
                        item['end'] = None
                        item['norma'] = None

            # =======================================
            # fill base_dates  - dict_days calc for plan
            # =======================================
            for tbl, etap in base_dates.items():
                for type_row, item in etap.items():
                    if item is None:
                        continue
                    if item['start'] is None or item['end'] is None or item['norma'] is None or item['dict_days']:
                        if item['dict_days']:
                            item['dict_days'] = F.sort_dict_by_key(item['dict_days'], None)
                        continue

                    # расчет рабочих дней и уплотнение нормы в день
                    list_w_days = []
                    while True:
                        for dt_day, cld_day in dict_template_cld.items():
                            if dt_day >= item["start"] and dt_day <= item["end"]:
                                if not is_holyday_or_cust_wend(dt_day):
                                    list_w_days.append(dt_day)

                        if list_w_days or item["end"] not in dict_template_cld:
                            break
                        item["end"] = F.add_days(item["end"], datetime.timedelta(days=1))

                    count_rab_days = len(list_w_days)
                    part_norm = 0
                    if count_rab_days:
                        part_norm = round(item['norma'] * 60 / count_rab_days, 2)  # перевод часов в минуты

                    for dt_day in list_w_days:
                        item['dict_days'][dt_day] = part_norm

                    item['dict_days'] = F.sort_dict_by_key(item['dict_days'], None)

            base_dates = F.sort_dict_by_key(base_dates, lambda x: x.order)
            return base_dates

        row_dates_etap_plan = copy.deepcopy(poz.row_dates_etap_plan)

        if recalc_days or recalc_days_end:
            if not sum(poz.row_time_etap.values()):
                self.err_recalc.append(f'В позиции {poz.Пномер} нет норм, гант не доступен')
                return False
            row_dates_etap_plan = self.recalc_days(row_dates_etap_plan,
                                                   poz.row_time_etap,
                                                   dict_template_cld, dict_fields_db_info,
                                                   fields_db_info, dict_cust_wends,
                                                   recalc_days,
                                                   recalc_days_end
                                                   )
        if dict_cust_limits:
            if not sum(poz.row_time_etap.values()):
                self.err_recalc.append(f'В позиции {poz.Пномер} нет норм, гант не доступен')
                return False
            row_dates_etap_plan = self.recalc_etap_by_cust_limit(row_dates_etap_plan,
                                                                 poz.row_time_etap,
                                                                 dict_template_cld, dict_fields_db_info,
                                                                 fields_db_info, dict_cust_wends,
                                                                 dict_cust_limits
                                                                 )

        def fix_dates(row_dates_etap_plan, DICT_CLD: dict[datetime.datetime, Month_cld_day]) -> dict:
            if not DICT_CLD:
                raise Exception('Нет данных по DICT_CLD')
            rez = {}
            list_dt = []
            for etap, val_date in row_dates_etap_plan.items():
                val_fixed = ''
                if val_date:
                    if not F.is_date(val_date, "%Y-%m-%d"):
                        val_date = F.dateStrToStr(val_fixed, onerror='')
                if val_date:
                    val_dt = F.strtodate(val_date, "%Y-%m-%d")
                    if val_dt in DICT_CLD:
                        val_fixed = val_date
                        list_dt.append(val_dt)
                    else:
                        pass
                rez[etap] = val_fixed

            if list_dt:
                self.min_date_month = min(list_dt)
            return rez

        fixed_row_dates_etap_plan = fix_dates(row_dates_etap_plan, dict_template_cld)
        checked_repair_fixed_row_dates_etap_plan = self._check_repair_unfilled_dates(
            dict_fields_db_info, dict_template_cld,
            fixed_row_dates_etap_plan,
            poz.row_time_etap)

        new_row_dates_etap_plan = self._fix_holiday_starts_ends(dict_template_cld,
                                                                checked_repair_fixed_row_dates_etap_plan)

        poz.update_row_etaps(new_row_dates_etap_plan)
        poz.row_dates_etap_plan = new_row_dates_etap_plan
        dict_dates = poz.row_dates_etap_plan | poz.row_dates_etap_fact
        dict_dates = dict_dates | poz.row_dates_etap
        dict_dates = dict_dates | poz.row_dates_supply
        dict_norms = poz.row_time_etap | poz.row_time_add_etap
        dict_replace_dates = None
        if poz.fact_jurnal_blolb_data:
            dict_replace_dates = F.from_binary_pickle(poz.fact_jurnal_blolb_data)

        dict_dates = calc_united_dates(dict_dates, dict_replace_dates, dict_norms,
                                       dict_template_cld, dict_cust_wends)
        if not dict_dates:
            self.err_recalc.append(f'В позиции {poz.Пномер} нет норм, гант не доступен')
            return False

        self._calc_min_max_dates_month(dict_dates)

        if self.min_date_month is None or self.max_date_month is None:
            cropped_dict_dates = {}
        else:
            cropped_dict_dates = {k: v for k, v in dict_template_cld.items() if
                                  k >= self.min_date_month and k <= self.max_date_month}
        self.dict_agregate_etaps = {_.name: dict() for _ in dict_dates.keys()}
        for day, day_cld in cropped_dict_dates.items():
            day_o = self.add_day(day, day_cld, day in dict_cust_wends)
            for tbl, etap in dict_dates.items():
                etap_o = day_o.add_etap(tbl)
                for type_row_str, item in etap.items():
                    type_row = None
                    if type_row_str == 'plan':
                        type_row = Types_day_gant.plan
                    if type_row_str == 'fact':
                        type_row = Types_day_gant.fact
                    if item is None:
                        continue
                    for day_dt, norm in item['dict_days'].items():
                        if day_dt == day_o.date:
                            etap_o.add_cell(type_row, norm, item['start'] is None)

        return True

    def generate_agregate(self, dict_tbls_db_info: dict[str, Table_db_info]) -> list[dict]:
        rez = []
        for day_dt, day_gant_o in self.dict_days.items():  # по всем календарным дням месяца
            for name_etap, etap_o in day_gant_o.dict_etaps.items():
                norm = 0
                cell_o = etap_o.get_cell(Types_day_gant.plan)
                if cell_o:
                    norm = cell_o.norm
                if norm:
                    tbl_db_o = dict_tbls_db_info[etap_o.tbl_db]
                    rez.append({
                        'id_poz': self.poz_id,
                        'etap_podrazdel': tbl_db_o.id,
                        'day_dt': day_dt.date(),
                        'val_minutes': norm,
                    })
        return rez

    def delete(self):
        agr = Gant_agregator()
        agr.clear(self.poz_id)
        rez = CSQ.custom_request_c(CFG.Config.project.db_kplan,
                                   f"""
                        DELETE FROM gant_poz WHERE
                        id_poz = {self.poz_id};"""
                                   )
        return

    def save(self, dict_tbls_db_info: dict[str, Table_db_info]):
        pikle_data = F.to_binary_pickle(self)
        compress_data = F.pack_byte_file(pikle_data)

        rez = CSQ.custom_request_c(CFG.Config.project.db_kplan,
                                   f"""
                INSERT INTO gant_poz (id_poz, data_gant, dt_upd )
            VALUES (?, ?, ?)
            ON CONFLICT(id_poz) DO UPDATE SET
                id_poz = excluded.id_poz,
                data_gant = excluded.data_gant,
                dt_upd = excluded.dt_upd
                ;""",
                                   list_of_lists_c=[[self.poz_id, compress_data, F.now()]]
                                   )
        if not rez:
            CQT.msgbox(f'Ошибка сохранения данных по позиции')
            return
        print(f'Обновлен гант позиции {self.poz_id}')
        data_agr = self.generate_agregate(dict_tbls_db_info)
        agr = Gant_agregator()
        if data_agr:
            agr.update(self.generate_agregate(dict_tbls_db_info), self.poz_id)
            print(f'Обновлен агрегат позиции {self.poz_id}')
        else:
            agr.clear(self.poz_id)
        return

    def generate_customer_vert_header(self, tbl_db: Table_db_info, type_day: Type_day_gant):
        return f'{type_day.emoj_and_text}{tbl_db.alias}'

    def grenerete_template(self, filtered_days: dict[datetime.datetime, Month_cld_day] | None,
                           dict_tabels_db_info: dict[str, Table_db_info]) -> list[
        dict]:
        template = []

        clear_empty_rows = False
        if filtered_days is None:
            filtered_days = [
                (dt, cld.day_cld) for dt, cld in self.dict_days.items()
            ]
        else:
            clear_empty_rows = True

        for tbl_db_name, dict_type_cell in self.dict_agregate_etaps.items():
            tbl_db = dict_tabels_db_info[tbl_db_name]
            for type_day in Types_day_gant.list():
                if type_day not in dict_type_cell:
                    continue
                fl_add = True
                fl_empty = True
                tmp_row = {
                    '_v_header': self.generate_customer_vert_header(tbl_db, type_day),
                    '_id_poz': self.poz_id,
                    '_tbl_name': tbl_db.name,
                    '_type_day': type_day.name,
                    'КПЛ': self.poz_id,
                    'Этап': tbl_db.alias,
                    'Тип': type_day.full_text,
                }
                # add addtional data
                for dt_day, cld_day in filtered_days:
                    day_gant_o = self.dict_days.get(dt_day, None)

                    if day_gant_o is None:
                        tmp_row[cld_day] = ''
                    else:

                        etap_gant_o = day_gant_o.dict_etaps[tbl_db.name]

                        cell_data = etap_gant_o.get_cell(type_day)
                        val = '' if cell_data is None else cell_data.for_tbl()
                        tmp_row[day_gant_o.day_cld] = val
                        if val:
                            fl_empty = False

                if clear_empty_rows:
                    if fl_empty:
                        fl_add = False
                if fl_add:
                    template.append(tmp_row)

        return template


class Gant():
    def __init__(self, dict_template_cld: dict[datetime.datetime, Month_cld_day], fields_db_info: Fields_db_info,
                 min_day: datetime.datetime | None = None, max_day: datetime.datetime | None = None):
        self.dict_template_cld: dict[datetime.datetime, Month_cld_day] = dict_template_cld
        self.dict_fields_db_info: dict[str, Field_db_info] = fields_db_info.dict_fields
        self.fields_db_info: Fields_db_info = fields_db_info
        self.dict_pozitions: dict[int, Poz_gant] = dict()
        self.min_day: datetime.datetime = min_day
        self.max_day: datetime.datetime = max_day
        self.db_kplan = CFG.Config.project.db_kplan
        self.db_naryad = CFG.Config.project.db_naryad
        self.db_resxml = CFG.Config.project.db_resxml
        self.db_users = CFG.Config.project.db_users
        self.dict_agregate_etaps: dict[Table_db_info, dict[Type_day_gant, bool]] | None = dict()
        self.err_recalc: list[str] = []
        self.err_clear: list[str] = []
        self.recalced_naprs_id: dict = dict()
        self.__fix_min_max()

    def __repr__(self):
        return f"<Gant {len(self.dict_pozitions)} poz>"

    def __fix_min_max(self):
        list_dates = list(self.dict_template_cld.keys())
        if self.min_day is None or self.min_day < list_dates[0]:
            self.min_day = list_dates[0]
        if self.max_day is None or self.max_day > list_dates[-1]:
            self.max_day = list_dates[-1]

    def recalc_dict_agregate_etaps(self):
        self.dict_agregate_etaps = dict()
        for poz in self.dict_pozitions.values():
            for tbl_db_name, dict_types in poz.dict_agregate_etaps.items():
                if isinstance(tbl_db_name, str):
                    tbl_db = self.fields_db_info.tables_db.dict_tables[tbl_db_name]
                else:
                    tbl_db = tbl_db_name
                for day_type in dict_types.keys():
                    if tbl_db not in self.dict_agregate_etaps:
                        self.dict_agregate_etaps[tbl_db] = dict()
                    self.dict_agregate_etaps[tbl_db][day_type] = True  # Метка для быстрой прорисовки строк контекстный

    def generate_poz_gants(self, ids: list[int]) -> list[Poz_gant]:
        list_poz_o = []
        for id in ids:
            new_poz_gant_o = Poz_gant(id)
            self.dict_pozitions[id] = new_poz_gant_o
        self.recalc(ids)
        return

    def recalc(self, ids: list | None,
               recalc_days: datetime.datetime | None = None,
               recalc_days_end: datetime.datetime | None = None,
               dict_cust_limits: dict | None = None
               ) -> bool:

        fl_suc = True
        if ids is None:
            ids = list(self.dict_pozitions.keys())
        pozs = Pozitions(ids, self.db_kplan, self.db_naryad, self.db_resxml, self.db_users, load_day_plan=True)
        cust_wends_o = Plans_custom_weekends(ids)
        print(f'Обновление ГАНТа позиций...')
        count = len(ids)
        iter_id = 1
        for id, poz_gant in self.dict_pozitions.items():
            print(f'{iter_id}/{count}')
            iter_id += 1
            if id not in ids:
                continue
            plan_custom_weekends = cust_wends_o.dict_plans[id]
            poz = pozs.dict_pozs[id]
            if not getattr(poz_gant, 'err_recalc', False):
                poz_gant.err_recalc = []
            if poz_gant.recalc(poz,
                               self.dict_template_cld,
                               self.dict_fields_db_info,
                               self.fields_db_info,
                               plan_custom_weekends,
                               recalc_days=recalc_days,
                               recalc_days_end=recalc_days_end,
                               dict_cust_limits=dict_cust_limits
                               ):
                poz_gant.save(self.fields_db_info.tables_db.dict_tables)
                if poz.Направление_деятельности not in self.recalced_naprs_id:
                    self.recalced_naprs_id[poz.Направление_деятельности] = set()
                self.recalced_naprs_id[poz.Направление_деятельности].add(poz.Пномер)
            else:
                self.err_recalc.extend(poz_gant.err_recalc)
                fl_suc = False

        return fl_suc

    @staticmethod
    def convert_data(data) -> Poz_gant | None:
        try:
            poz_gant = F.from_binary_pickle(F.unpack_byte_file(data))

        except Exception as ex:
            CQT.msgbox(f'Ошибка загрузки данных по позиции #{id}: \n{ex}')
            return
        return poz_gant

    def load(self, list_id_poz: list[int], forced_recalc: bool = False):

        if forced_recalc:
            id_to_gen = [_ for _ in list_id_poz]
        else:
            data = CSQ.custom_request_c(self.db_kplan, f"""SELECT id_poz, data_gant FROM 
            gant_poz WHERE id_poz 
                IN ({CSQ.prepare_list_to_tuple(list_id_poz)}) --{F.now('')}""", rez_dict=True)
            dict_data = F.deploy_dict_c(data, 'id_poz')
            id_to_gen = []
            for id in list_id_poz:
                fl_recalc = False

                if id in dict_data:
                    poz_gant = Gant.convert_data(dict_data[id])
                    if poz_gant is not None:
                        self.dict_pozitions[id] = poz_gant
                    else:
                        fl_recalc = True
                else:
                    fl_recalc = True

                if fl_recalc:
                    id_to_gen.append(id)

        if id_to_gen:
            self.generate_poz_gants(id_to_gen)

        self.recalc_dict_agregate_etaps()

    def clear_dates(self, list_id_kpls: list[int]):
        pozs = Pozitions(list_id_kpls, self.db_kplan, self.db_naryad, self.db_resxml, self.db_users, load_day_plan=True)
        iter_id = 1
        count = len(list_id_kpls)
        for id, poz_gant in self.dict_pozitions.items():
            print(f'{iter_id}/{count}')
            iter_id += 1
            if id not in list_id_kpls:
                continue

            poz = pozs.dict_pozs[id]
            if not getattr(poz_gant, 'err_clear', False):
                poz_gant.err_clear = []
            if not poz_gant.clear_dates(poz):
                poz_gant.err_clear.append(f'Позиция# {id}, ошибка очистки дат')
            poz_gant.delete()
        return

    def generate_template_gant(self) -> tuple(list[dict], list):
        template = []
        dict_header_aliases = None

        filtered_days = None

        if len(self.dict_pozitions) > 1:
            filtered_days = [
                (dt, cld) for dt, cld in self.dict_template_cld.items()
                if self.min_day <= dt <= self.max_day
            ]

            dict_header_aliases = {_: _.to_str() for dt, _ in
                                   filtered_days}
        else:
            for poz in self.dict_pozitions.values():
                dict_base_val_cld = poz.dict_days.values()
                break

            dict_header_aliases = {_.day_cld: _.day_cld.to_str(custom_weekend=_.custom_weekend) for _ in
                                   dict_base_val_cld}

        for poz in self.dict_pozitions.values():
            templ_poz = poz.grenerete_template(filtered_days, self.fields_db_info.tables_db.dict_tables)
            template.extend(templ_poz)

        return template, dict_header_aliases

    def get_value(self, id_poz: int | Poz_gant, dt_day: datetime.datetime | Month_cld_day,
                  name_etap: str | Table_db_info,
                  type_day: Type_day_gant,
                  round_val: int = 2,
                  for_table=False,
                  as_cell_o=False) -> int | float | Cell_etap_gant | None:
        if isinstance(id_poz, Poz_gant):
            poz_o = id_poz
        else:
            if id_poz not in self.dict_pozitions:
                return
            poz_o = self.dict_pozitions[id_poz]

        if isinstance(dt_day, Month_cld_day):
            dt_day = dt_day.dt_datetime
        if dt_day not in poz_o.dict_days:
            return
        day_o = poz_o.dict_days[dt_day]

        if isinstance(name_etap, Table_db_info):
            name_etap = name_etap.name
        if name_etap not in day_o.dict_etaps:
            return
        etap_o = day_o.dict_etaps[name_etap]

        data = etap_o.get_cell(type_day)
        if data is None:
            return
        if as_cell_o:
            return data
        if for_table:
            return data.for_tbl()
        norm = data.norm
        if isinstance(norm, int):
            return norm
        return round(norm, round_val)

    def oforml_table(self, app_self: mywindow, tbl, tbl_filtr: QtWidgets.QTableWidget = '',
                     restore_selected_cell: bool = False) -> bool:
        # блокировка повторного входа
        print(f'start lock ..')
        if getattr(app_self, '_oforml_table_running', False):
            app_self._oforml_table_pending = True  # запомнили что был клик
            return False
        app_self._oforml_table_running = True

        try:
            print(f'oformating table..')
            self.oforml_table_inner(app_self=app_self, tbl=tbl, tbl_filtr=tbl_filtr,
                                    restore_selected_cell=restore_selected_cell)
            return True
        except Exception as e:
            print(f'error:{e}\t{e.args!a}')
            import traceback
            traceback.print_exc()  # файл и строк

        finally:
            app_self._oforml_table_running = False
            if getattr(app_self, '_oforml_table_pending', False):
                app_self._oforml_table_pending = False
                QtCore.QTimer.singleShot(0,
                                         lambda: self.oforml_table(app_self=app_self, tbl=tbl, tbl_filtr=tbl_filtr,
                                                                   restore_selected_cell=restore_selected_cell))

    def oforml_table_inner(self, app_self: mywindow, tbl, tbl_filtr: QtWidgets.QTableWidget = '',
                           restore_selected_cell: bool = False) -> bool:

        def oform_local_limit_table(t_gant: CQT.TableContext, data_table: list[dict]):
            ll_tbl = app_self.ui.tbl_limit_gant
            set_fields = {'_v_header', '_id_poz', '_tbl_name', '_type_day'}
            template = [
                {k: v for k, v in _.items() if k in set_fields} for _ in data_table
            ]
            TBLS_DB: Tables_db_info = app_self.Data_plan.FIELDS_DB_INFO.tables_db
            key_btn = CEMOJ.EmojiMain.ДокументыДанные.refresh.symbol
            key_btn_val = CEMOJ.EmojiMain.ДокументыДанные.refresh.symbol
            for it in template:
                tbl_db = TBLS_DB.get_table(it['_tbl_name'])
                it['Н-ч'] = tbl_db.default_hours_day_gant
                it[key_btn] = ''

            CQT.fill_wtabl(template, ll_tbl, min_width_col=int(4 * 0.8),
                           height_row=app_self.val_masht * 2.2, colorful_edit=False, auto_type=False,
                           hide_head_rows=True,
                           set_editeble_col_nomera={'Н-ч'}, hide_head_column=False, styleSheet=CQT.MES_EDIT_CSS,
                           )

            t = CQT.TableContext(ll_tbl)

            def fnc_dbl_clck(t: CQT.TableContext, i: int, clmn_name: str, *args):
                app_self.Data_plan.fnc_recalc_gant_by_local_limit_table(i)

            t.h_header.set_size(t_gant.h_header.size())
            t.hide_startsunderscore()
            t.set_vertical_scroll_visible(False)
            for row in t.rows():
                type_d = Types_day_gant.find(row.value('_type_day'))
                if type_d is Types_day_gant.fact:
                    row.set_editable('Н-ч', False)
                    row.set_value('Н-ч', '')
                else:
                    row.set_value(key_btn, key_btn_val)
            t.add_column_events(key_btn, on_double_click=fnc_dbl_clck)

            pass

        def increase_columns_width(t: CQT.TableContext, step=1, start_date_clmn: int = 0):
            koef = F.round_up((app_self.val_masht - 5) * 0.75) + step
            for clmn, j in t.nf.items():
                if j < start_date_clmn:
                    continue
                current_width = t.width(clmn)
                t.set_width(clmn, current_width + koef)

        if restore_selected_cell:
            t = CQT.TableContext(tbl)
            t.save_coord()
        first_day_gant: list | None = None
        VERT_HEAD_COLUMN = 0
        data_table, dict_header_aliases = self.generate_template_gant()

        CQT.fill_wtabl(data_table, tbl, min_width_col=int(4 * 0.8),
                       height_row=app_self.val_masht * 2.2, colorful_edit=False, auto_type=False,
                       head_column=VERT_HEAD_COLUMN,
                       set_editeble_col_nomera={}, hide_head_column=False, styleSheet=CQT.MES_EDIT_CSS,
                       aliases_header=dict_header_aliases)
        CQT.clear_tbl(app_self.ui.tbl_limit_gant)
        if not data_table:
            return

        with (CQT.table_updating(tbl)):
            t = CQT.TableContext(tbl)
            if t.tbl is None:
                return
            start_date_clmn = [i for d, i in t.nf.items() if isinstance(d, Month_cld_day)][0]

            for day_clnd, j in t.nf.items():
                if j < start_date_clmn:
                    continue
                day_clnd: Month_cld_day

                if day_clnd.is_holyday:
                    CQT.set_color_text_header_wtab_horisontal_c(tbl, j, 200, 11, 11,
                                                                F.round_up(app_self.val_masht - 2), True)
                else:
                    CQT.set_color_text_header_wtab_horisontal_c(tbl, j, 11, 11, 11,
                                                                F.round_up(app_self.val_masht - 2), True)

            for row in t.rows():
                id_poz = int(row.value('_id_poz'))
                poz_gant = self.dict_pozitions[id_poz]
                row.set_font_format(app_self.val_masht)
                type_day = Types_day_gant.find(row.value('_type_day'))
                fact = type_day.name == 'fact'
                tbl_db: Table_db_info = app_self.Data_plan.FIELDS_DB_INFO.tables_db.get_table(
                    row.value("_tbl_name"))
                min_date, max_date = poz_gant.dict_agregate_etaps[tbl_db.name][type_day]

                r = r_t = 233
                g = g_t = 233
                b = b_t = 233

                r, g, b = tbl_db.color.align_colors(level_percent=-5,
                                                    saturation_percent=-10, copy=True).rgb
                r_t, g_t, b_t = tbl_db.color.align_colors(level_percent=15,
                                                          saturation_percent=-30, copy=True).rgb
                weight_f = 99 if fact else 75
                CQT.set_color_text_header_wtab_vertical_c(tbl, row.i, r, g, b,
                                                          app_self.val_masht * 0.8 + 1,
                                                          font_name='Bahnschrift', stretch=110, weight=weight_f)

                if fact:
                    row.set_color_background(245, 245, 245)

                for day_clnd, j in t.nf.items():
                    if j < start_date_clmn:
                        continue
                    if day_clnd.dt_datetime >= min_date and day_clnd.dt_datetime <= max_date:
                        row.set_color_background(r_t, g_t, b_t, col_name=day_clnd)

                        cell_val = self.get_value(id_poz, day_clnd.dt_datetime, tbl_db.name, type_day)

                        if cell_val is not None:
                            if cell_val:
                                row.set_color_background(r, g, b, col_name=day_clnd)
                                if first_day_gant is None or day_clnd.dt_datetime < first_day_gant[0]:
                                    first_day_gant = [day_clnd.dt_datetime, j]
                            row.set_font_format(app_self.val_masht, fact, col_name=day_clnd)

            t.tbl.resizeColumnsToContents()
            increase_columns_width(t, 0, start_date_clmn)
            load_column_widths(app_self, tbl, {_ for _ in range(start_date_clmn)})
            t.hide_if_not_dev(CFG)

            if app_self.is_main_mode():
                hide_free_columns(t, start_date_clmn)

            if tbl_filtr != '':
                fill_filtr_c(app_self, tbl_filtr, tbl, hidden_scroll=True, show_header=False,
                             combo_dict={'Тип': None}, check_box_dict={'Этап': None})
                tbl_filtr.setVerticalHeaderLabels([''])

            # ===================gant_borders===========================
            app_self.ui.tbl_preview.setItemDelegate(app_self.Data_plan.tbl_gant_local_border)
            app_self.ui.tbl_pl_gaf.setItemDelegate(app_self.Data_plan.tbl_gant_context_border)
            # ==========================================================
        if app_self.is_main_mode():
            oform_local_limit_table(t, data_table)

            if first_day_gant:
                cnt_outset = 0
                for name in t.nf.keys():
                    if t.is_hidden(name):
                        cnt_outset += 1
                    if isinstance(name, Month_cld_day) and name.dt_datetime == first_day_gant[0]:
                        break
                coord = first_day_gant[-1] - cnt_outset - 1
                if coord > 0:
                    t.move_horizontalScroll_to_clmn(coord)

        if restore_selected_cell:
            t.restore_selected_cell()

        return True


def hide_free_columns(t: CQT.Table_context, start_date_clmn: int):
    for clmn, j in t.nf.items():
        if j < start_date_clmn:
            t.hide(clmn, True)


def add_only_work_days(date1: datetime.datetime, time_delta: timedelta, self):
    db = CFG.Config.project.db_kplan
    if 'CMS_add_only_work_days_dict_month' not in self.__dict__:
        self.CMS_add_only_work_days_dict_month = dict()
    dict_month = self.CMS_add_only_work_days_dict_month

    def month_from_date(date: datetime.datetime):
        return F.datetostr(date, "m_cld_%Y_%m_01")

    def get_prod_cal(month: datetime.datetime):
        calendar = ProdCalendar(locale='ru')
        calendar_dict = calendar.month(month)
        calendar.close()
        return calendar_dict

    def get_month_cal(month: str):
        if CSQ.existence_table_c(db, month):
            return CSQ.custom_request_c(db, f"""SELECT * FROM {month} WHERE Пномер = 1""", one=True, rez_dict=True)
        else:
            calendar_dict = get_prod_cal(F.strtodate(month, "m_cld_%Y_%m_01"))
            return {F.datetostr(F.strtodate(k, "%Y.%m.%d"), 'd_%Y_%m_%d'): int(v) for k, v in calendar_dict.items()}

    def is_holy_or_week(date: datetime.datetime):
        date_str = F.datetostr(date, 'd_%Y_%m_%d')
        month = month_from_date(date)
        if month not in dict_month:
            dict_month[month] = get_month_cal(month)
        return dict_month[month][date_str]

    days = 0
    new_date = copy.deepcopy(date1)
    while True:
        if days == time_delta.days:
            break
        new_date = new_date + timedelta(1)
        if is_holy_or_week(new_date):
            continue
        days += 1
    return new_date


@CQT.onerror
def add_action_config_save_tbl_filtrs(self, self_ui):
    if not hasattr(self, 'NAME_MODULE_BASE'):
        raise ValueError("Не задан self.NAME_MODULE_BASE")
        quit()
    self_ui.action_user_config = QtWidgets.QAction('Пользовательские настройки', self)
    if not hasattr(self_ui, 'menu'):
        print(f'Err add_action_config_save_tbl_filtrs no menu attr')
        quit()

    self_ui.menu.addSeparator()
    self_ui.menu.addAction(self_ui.action_user_config)
    self_ui.action_user_config.triggered.connect(lambda _: CFG.Config.user_config.gui_load(self))
    self_ui.menu.addSeparator()
    self.USER_CONFIG = CFG.Config.user_config


@CQT.onerror
def access_kpl_tbl(DICT_INFO_FIELDS_KPL: dict, full_name_field: str) -> bool:
    fl_access = True
    if CFG.Config.user_config.is_developer:
        return fl_access
    if DICT_INFO_FIELDS_KPL[full_name_field]['users_rule'] != "":
        if F.user_name() in DICT_INFO_FIELDS_KPL[full_name_field]['users_rule'].split(';'):
            if DICT_INFO_FIELDS_KPL[full_name_field]['rule_mode_1_disabled'] == 0:
                fl_access = True
            else:
                fl_access = False
        else:
            if DICT_INFO_FIELDS_KPL[full_name_field]['rule_mode_1_disabled'] == 0:
                fl_access = False
            else:
                fl_access = True
    return fl_access


def calc_num_etap_from_name_etap(etap_name, s_num_kpl, Пномер_нар, ref_current_etap: str | None = None,
                                 foreced_ref: bool = False) -> tuple[bool, err]:
    if foreced_ref and ref_current_etap:
        result, data = APIERP.Etaps_erp.get_etap_by_ref_etap(ref_current_etap)
        if not result:
            return False, data
        return True, {'Number': data['Номер'], 'НаименованиеЭтапа': data['НаименованиеЭтапа'],
                      'Чек': data['ref'], 'Спецификация_ref': data['Спецификация_ref']}

    fl = False
    try:
        stages = APIERP.Etaps_erp.get_znpr_etaps_by_kpl(s_num_kpl)
    except APIERP.NotFoundNomenclature as e:
        msg = f"""Номенклатура привязанная к КПЛ занесена некорректно, необходимо: 
            1. Зайти в приложение МКарты. 
            2. Выбрать позицию {s_num_kpl}
            3. Зайти в режим редактирования (карандаш)
            4. В разделе пл_оуп перезанести номенклатуру_ерп
            5. Попробовать выгрузку снова 
            """
        return False, msg
    for stage in stages:
        if etap_name.strip() == stage.НаименованиеЭтапа:  # 12.12.25
            if ref_current_etap and stage.ref == ref_current_etap or ref_current_etap is None:
                fl = True
                return True, {'Number': stage.Номер, 'НаименованиеЭтапа': stage.НаименованиеЭтапа,
                              'Чек': stage.ref, 'Спецификация_ref': stage.Спецификация_ref}
    if not fl:
        list_etaps_str = '\n'.join(f" {stage.Номер} | {stage.НаименованиеЭтапа}" for stage in stages)
        return False, f'''
        В МЕС не найден этап для КПЛ {s_num_kpl}\n этап: `{etap_name}`\nнаряд: {Пномер_нар}\n 
        Нужно обратиться в ПДО для корректировки\n\nТекущий список этапов:\n {list_etaps_str}
    '''


def gen_tbl_new_vnepl_for_b24(vnepl_o_id: int) -> list[dict]:
    def get_code(ref) -> str:
        if not ref:
            return ''

        text = f"""ВЫБРАТЬ
                                Номенклатура.Код КАК Код
                            ИЗ
                                Справочник.Номенклатура КАК Номенклатура
                            ГДЕ
                                Номенклатура.Ссылка = &Ссылка
                                                            """

        refs = APIERP.Refs_wet(text)
        ref_obj = APIERP.Ref_wet('Ссылка', 'Справочники.Номенклатура', ref)
        refs.add_ref(ref_obj)
        key, res = APIERP.get_wet_request(text=text, refs=refs)
        if key == 200:
            data = res['data'][0]
            return data['Код']
        return ''

    query = f"""SELECT 
    знпр."№ERP" as "номер заказа (КЭ)", 
    jur_vnepl.МК as "номер маршрутной карты", 
    пл_оуп.Номенклатура_ЕРП as "номенклатура (наименование и код изделия)", 
    пл_оуп.Номенклатура_ЕРП_ref as "_Номенклатура_ЕРП_ref", 
    mk.НомКплан as "строчка КПЛ", 
    jur_vnepl.ФИО as "ФИО сотрудника, открывшего внеплан", 
    пл_топ.Отв_технолог as "ФИО ответственного технолога", 
    jur_vnepl.Запрос as "текст запроса", 
    jur_vnepl.Примечание_цех_техн as "комментарий цехового технолога при его добавлении."
        FROM jur_vnepl 
    INNER JOIN mk ON mk.Пномер = jur_vnepl.МК
    INNER JOIN пл_оуп ON пл_оуп.НомПл = mk.НомКплан
    INNER JOIN пл_топ ON пл_топ.НомПл = mk.НомКплан
    INNER JOIN знпр ON знпр.s_num = пл_оуп.Пномер_ЗП
    WHERE jur_vnepl.Пномер = {vnepl_o_id}"""
    rez = CSQ.custom_request_c(CFG.Config.project.db_naryad, query, rez_dict=True,
                               attach_dbs=(CFG.Config.project.db_kplan))  # 11.11.25
    for it in rez:
        code = ''
        try:
            code = get_code(it["_Номенклатура_ЕРП_ref"])
        except:
            pass
        if code:
            it[
                "номенклатура (наименование и код изделия)"] = f"{it['номенклатура (наименование и код изделия)']} ({code})"
        it.pop("_Номенклатура_ЕРП_ref")

    return '\n'.join([f'{k}: {v}' for k, v in rez[0].items()])


def send_tbl_new_vnepl_into_b24(base_msg, table: list[dict] | str):
    if not table:
        return
    template = CB24.MessageBuilder(base_msg)  # Инициализация (базовое сообщение)
    fl_send = False
    if isinstance(table, str):
        template.add_message(table)
        fl_send = True
    elif isinstance(table, list):
        template.add_table(table)  # Добавить табличную часть
        fl_send = True
    if fl_send:
        template.send_by_chat_id('chat105539')  # Итоговая отправка #'chat105539' - prod (chat103927-test)


def create_nar_prosoy(fio: str, primech, koef, dop_prim_prost='', num_bad_bar='',
                      pk_mk: int = None,
                      code_category: int = None,
                      pk_remark: int = None
                      ):
    """Создать простойный наряд

        @pk_mk Пномер маршрутной карты          (Naryad.mk.Пномер)
        @code_category код категории внеплана   (Naryad.kategor_vnepl.kod)
        @pk_remark Пномер журнала замечаний     (Naryad.zamech.Пномер)
    """
    profile = CFG.Config.user_config.User
    db_naryd = CFG.Config.project.db_naryad
    glob_login = f'{profile.ФИО} {profile.Должность}'
    date_nar = F.now()

    stroka = [date_nar,
              name_by_empl_c(glob_login),
              0,
              CFG.Config.place.КодыНарядов.Простой,
              'ПРОСТОЙ',
              name_by_empl_c(fio),
              date_nar,
              '-',
              '-',
              name_by_empl_c(fio),
              '',
              '',
              '',
              1,
              '',
              '',
              '$',
              1,
              '',
              primech,
              koef, 0, str(code_category), '', '']
    custom_request_c = f'''INSERT INTO naryad (Дата,	Автор,Номер_мк,Внеплан,Задание,Компл_ФИО,Компл_Дата,Компл_номер_тара,
                   Компл_адрес,ФИО,Фвремя,ФИО2,Фвремя2,Твремя,ДСЕ,ДСЕ_ID,Операции,Опер_время,Опер_колво,Примечание,Коэфф_сложности,
                   Подтвержд_вып,Категория_внепл,Виды_работ,Номер_замечания_журнал) VALUES ({", ".join(("?" * len(stroka)))}) RETURNING *;'''

    rez = CSQ.custom_request_c(db_naryd, custom_request_c, list_of_lists_c=stroka, rez_dict=True, one=True)
    if rez == False:
        return False
    nom_new_nar = int(rez['Пномер'])

    dict_status_out = DICT_STATUS_OUT
    dict_id_new_vnepl = dict()
    if primech == "Ошибка нормирования и технологии":
        nar = Naryads(int(num_bad_bar), db_naryd)
        nar.get_mk()
        kplan = nar.mk.НомКплан
        line = [kplan, nar.Номер_мк, F.now(), glob_login,
                f'Ошибка нормирования и технологии ({dop_prim_prost.strip()}) по наряду {num_bad_bar}', int(0),
                dict_status_out[4], int(num_bad_bar), nom_new_nar,
                code_category]
        dict_id_new_vnepl: dict[str] = CSQ.custom_request_c(CFG.Config.project.db_naryad, f"""INSERT INTO jur_vnepl (Кплан_номер, МК, Дата, ФИО,
                 Запрос, Кплан_номер, Статус, Номер_наряда_с_ошибкой, Номер_внепланового_наряда, code_category)
                                              VALUES ({CSQ.questions_for_mask(line)}) RETURNING Пномер;""",
                                                            list_of_lists_c=[line], rez_dict=True, one=True)

    if code_category == 18:  # 18/03/2026
        pk_kpl = CSQ.custom_request_c(CFG.Config.project.db_naryad,
                                      f'SELECT НомКплан FROM mk WHERE Пномер = {pk_mk}',
                                      one=True, one_column=True, hat_c=False)
        comment = f"({dop_prim_prost.strip()})" if dop_prim_prost.strip() else ""
        line = [pk_kpl, pk_mk, F.now(), glob_login,
                f'Финишный ОТК {comment} по мк {pk_mk}', int(0), dict_status_out[2], int(num_bad_bar), nom_new_nar,
                code_category, pk_mk, pk_remark]
        dict_id_new_vnepl: dict[str] = CSQ.custom_request_c(CFG.Config.project.db_naryad, f"""INSERT INTO jur_vnepl (Кплан_номер, МК, Дата, ФИО,
         Запрос, Кплан_номер, Статус, Номер_наряда_с_ошибкой, Номер_внепланового_наряда, code_category, Номер_нов_мк, Журнал_замеч_номер)
                                      VALUES ({CSQ.questions_for_mask(line)}) RETURNING Пномер;""",
                                                            list_of_lists_c=[line], rez_dict=True, one=True)
    if dict_id_new_vnepl:
        if CFG.Config.place.poki == 1:
            tbl = gen_tbl_new_vnepl_for_b24(dict_id_new_vnepl['Пномер'])
            send_tbl_new_vnepl_into_b24('Открытие внеплана', tbl)
    return nom_new_nar


@CQT.onerror
def DICT_PRICE_BRAK(db_naryd):
    return F.deploy_dict_c(CSQ.custom_request_c(db_naryd, f"""SELECT * FROM brak_price""", rez_dict=True), "Имя")


@CQT.onerror
def load_tree(self, spis_xml: list, tree):
    # tree.setColumnCount(10)
    list_user = ["Наименование"
        , "Обозначение полное"
        , "Количество"
        , "Ед.изм."
        , "Масса/М1,М2,М3"
        , "Ссылка на объект DOCs"
        , "ID"
        , "Количество на изделие"
        , "Примечание"
        , 'Покупное изделие'
        , "Классификатор изделия"
        , "Код ERP"
        , 'Раздел'
                 ]
    set_hat_c = set()
    for item in spis_xml:
        for name in item['data'].keys():
            set_hat_c.add(name)
    list_hat_c = sorted(list(set_hat_c))

    for item in list_hat_c:
        if item not in list_user:
            list_user.append(item)
    list_user.append('Уровень')
    iter = 0
    tree.clear()
    self.ui.tree_base_tree.setColumnCount(len(list_user))
    for item in list_user:
        tree.headerItem().setText(iter, QtCore.QCoreApplication.translate("MainW", item))
        iter += 1

    for _ in range(0, len(list_user)):
        tree.resizeColumnToContents(_)

    tree.setSelectionBehavior(1)
    CQT.set_color_sort_cell_table_c(tree)
    tree.setSelectionMode(1)

    # tree.setColumnWidth(1, int(tree.width() * 0.1))
    # tree.setColumnWidth(0, int(tree.width() - tree.columnWidth(1) - 81) - 5)
    tree.setStyleSheet(
        "QTreeView {background-color: rgb(212, 212, 212);} QTreeView::item:hover {background: qlineargradient(x1: 0, y1: 0, x2: 0, y2: 1, stop:"
        " 0 #e7effd, stop: 1 #cbdaf1);border: 1px solid #bfcde4;} ")
    tree.setFocusPolicy(15)
    return list_user


@CQT.onerror
def check_cad_xml(lst_xml: list[dict]):
    pattern = r'^0x[0-9a-fA-F_]'
    for item in lst_xml:
        item_id = item['ID']
        if re.match(pattern, item_id):
            return True


@CQT.onerror
def prepare_lst_from_cad(lst_xml: list[dict]):
    form_for_material = '{mat1} {mat2} / {mat3}'
    val_or_empty_str = lambda key, elem: (elem.get(key, '') or '').strip()
    mat1_and_mat2_is_empty = lambda item: not val_or_empty_str('Материал2', item) and not val_or_empty_str('Материал3',
                                                                                                           item)
    new_result = []
    for item in lst_xml:
        type_element = item['data'].get('Раздел')
        cp_item = copy.deepcopy(item)
        code = ''
        if type_element in ('Спецификации\Детали',):
            data = item['data']
            if mat1_and_mat2_is_empty(data):
                full_name = val_or_empty_str('Материал', data)
            else:
                full_name = form_for_material.format(
                    mat1=val_or_empty_str('Материал', data),
                    mat2=val_or_empty_str('Материал2', data),
                    mat3=val_or_empty_str('Материал3', data)
                )
            with CDOCS.TFlexMaterialFinderClient() as client:
                status_code, code = client.get_kod_erp_by_mat(full_name)
                if status_code != 200:
                    CQT.msgbox(code)
                    return
        if type_element in ('Спецификации\Стандартные изделия', 'Спецификации\Материалы',
                            'Спецификации\Прочие изделия'):  # 02.06.2025
            with CDOCS.TFlexMaterialFinderClient() as client:
                code = client.get_kod_erp_by_standard_izd(item['data']['Наименование'])
        cp_item['data']['Код ERP'] = code
        new_result.append(cp_item)
    return new_result


@CQT.onerror
def check_code_erp_for_pki_dse(self, lst_xml):
    def oform_correct_table(tbl: QtWidgets.QTableWidget):
        nk_btn = CQT.num_col_by_name_c(tbl, 'Подобрать')
        nk_code = CQT.num_col_by_name_c(tbl, 'Код ERP')

        def on_clicked_wrap_tbl(row: int, col: int):
            item = CQT.msgboxg_get_table(
                tbl.parentWidget(),
                'Выбор номенклатуры',
                response,
                ExtendedSelection=False
            )
            if isinstance(item, dict) and 'Код' in item:
                tbl.item(row, nk_code).setText(item['Код'])

        response = CSQ.custom_request_c(
            F.scfg('nomenklatura_erp'),
            'SELECT Наименование, Вид, Код FROM nomen WHERE На_удаление = 0',
            rez_dict=True
        )
        for row in range(tbl.rowCount()):
            CQT.add_btn(tbl, row, nk_btn, 'Подобрать', conn_func_checked_row_col=on_clicked_wrap_tbl)

    msg_lst = [['ID', 'Наименование', 'Обозначение', 'Покупное', 'Подобрать', 'Код ERP']]
    for idx, item in enumerate(lst_xml):
        code_erp = item['data'].get('Код ERP')
        is_pki = item['data']['Покупное изделие'] == '1'
        nn = item['data']['Обозначение полное']
        name = item['data']['Наименование']
        if is_pki and str(code_erp).strip() == '':
            msg_lst.append([idx, name, nn, is_pki, '', ''])
    if len(msg_lst) <= 1:
        return lst_xml  # 25.04.25
    result = CQT.msgboxg_get_table(
        self,
        'Отсутсвует Код ERP у покупных деталей',
        msg_lst,
        func_oform_tbl=oform_correct_table,
        func_validate=lambda res: res,
        btn0_name='Подтвердить',
        btn1_name='Отменить'
    )
    if result:
        for res in result:
            idx_lst = res['ID']
            code_erp = res['Код ERP']
            if code_erp == '':
                return
            lst_xml[int(idx_lst)]['data']['Код ERP'] = code_erp
        return lst_xml
    return


# ++12.11.25
@CQT.onerror
def XML_check_root_on_project_product_type(putt_xml):
    data = XML.spisok_iz_xml(putt_xml)
    for idx, first_item in enumerate(data):
        return first_item['data']['Тип'] == 'Изделие проекта'
    return False


# def XML_validate_type_element(xml_head: int, element: dict, logical_index: int) -> bool:
def XML_get_unavailable_xml_types(xml_head: int):
    poki = CFG.Config.place.poki
    db_nomen = CFG.Config.project.db_nomen
    where = ''
    if xml_head == 1:
        where = ' and resxml_head_state != 1'
    return CSQ.custom_request_c(
        db_nomen,
        f'SELECT Имя FROM ТипДсе WHERE poki = {poki} AND Вкл = 0{where}',
        hat_c=False,
        one_column=True
    )


# --12.11.25

@CQT.onerror
def podgotovka_xml(self, spis_xml: list, xml_head='', show_negruz=False, correct_code_erp_tbl: bool = False):
    if spis_xml == None:
        return
    rez = []
    exclude_types = XML_get_unavailable_xml_types(xml_head)  # ++ 12.11.25
    # if xml_head == '':
    #     self.xml_head = 0
    # else:
    #     self.xml_head = xml_head
    if check_cad_xml(spis_xml):  # 10.04.25 убрал именованые аргументы
        spis_xml = prepare_lst_from_cad(spis_xml)
        if spis_xml == None:
            return
    for i in range(len(spis_xml)):
        if spis_xml[i]['data']['Покупное изделие'] == '1':
            if spis_xml[i]['data']['Обозначение полное'].strip() == '':
                spis_xml[i]['data']['Обозначение полное'] = F.shifr(spis_xml[i]['data']['Наименование'])[:13]
        else:
            if spis_xml[i]['data']['Обозначение полное'].strip() == '' and spis_xml[i]['data'][
                'Тип'] not in self.TIP_NEGRUZ_DSE:
                if CQT.msgboxgYN(
                        f"{spis_xml[i]['data']['Наименование']} не имеет 'Обозначение' и отмечена как 'не покупная' отметить как 'покупная'?"):
                    spis_xml[i]['data']['Обозначение полное'] = F.shifr(spis_xml[i]['data']['Наименование'])[:13]
                    spis_xml[i]['data']['Покупное изделие'] = '1'
                else:
                    CQT.msgbox(
                        f"Ошибка {spis_xml[i]['data']['Наименование']} {spis_xml[i]['data']['Обозначение полное']} не имеет Обозначение/не покупная")
                    return
        if 'Классификатор изделия' in spis_xml[i]['data']:
            if spis_xml[i]['data']['Классификатор изделия'] == None:
                spis_xml[i]['data']['Классификатор изделия'] = ''

        if 'Код_ERP' in spis_xml[i]['data'].keys() and 'Код ERP' not in spis_xml[i]['data'].keys():
            spis_xml[i]['data']['Код ERP'] = spis_xml[i]['data']['Код_ERP'].strip()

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
                if spis_xml[i]['data']['Тип'] not in exclude_types:  # 12.11.25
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
    if correct_code_erp_tbl:
        rez = check_code_erp_for_pki_dse(self, rez)
        if not rez:
            return
    return rez


@CQT.onerror
def check_id_peresil(self, nom_nar: int, parol_from_user, kod_oper=1):
    def check_parol(self, nom_nar: int, parol_from_user: str):
        query = f"""SELECT * FROM log_peresiln WHERE num_nar = {nom_nar}"""
        rez = CSQ.custom_request_c(self.db_naryd, query, rez_dict=True)
        if rez == False or rez == None:
            CQT.blink_obj_c(self, 2, self.ui.le_id_peresil, f'Ошибка доступа к базе пересыльных')
            return False
        if rez == []:
            CQT.blink_obj_c(self, 2, self.ui.le_id_peresil, f'Пересыльный на наряд {nom_nar} не распечатан диспетчером')
            return False
        rez = rez[0]
        if F.computer_name() == rez['pc'] or F.user_name() == rez['account_win'] or self.glob_fio == rez['user_name']:
            CQT.blink_obj_c(self, 2, self.ui.le_id_peresil,
                            f'Работу с пересыльными выполняют диспетчер и комплектовщик честно и самостоятельно')
            return False
        db_parol = rez['password']
        if str(db_parol) != parol_from_user:
            CQT.blink_obj_c(self, 2, self.ui.le_id_peresil,
                            f'Не корректный ID пересыльного листа на наряд {nom_nar} (предоставляется на бумаге диспетчером)')
            return False
        return True

    nar_info = CSQ.custom_request_c(self.db_naryd, f'''SELECT naryad.Операции, mk.check_execute_opers FROM naryad 
     INNER JOIN mk ON naryad.Номер_мк = mk.Пномер WHERE naryad.Пномер == {nom_nar}''', rez_dict=True)
    if nar_info == False or nar_info == None:
        CQT.msgbox(f'ОШибка загрузки наряда')
        return False
    nar_info = nar_info[0]
    if nar_info['check_execute_opers'] == 0:
        print(f'{nom_nar} check_execute_opers = 0 не проверяется на выполенние предыдущего')
        return True

    fl_necessary_check = False
    list_opers = nar_info['Операции'].split('|')
    for oper in list_opers:
        nomoper, opername = oper.split('$')
        kod = ''
        for key in self.DICT_OPER.keys():
            if self.DICT_OPER[key]['name'] == opername:
                kod = key
                break
        if kod == '':
            continue
        if self.DICT_OPER[kod]['necessary_check_execute'] == kod_oper:
            fl_necessary_check = True
            break
    if not fl_necessary_check:
        return True
    if parol_from_user.strip() == '' or F.is_numeric(parol_from_user) == False:
        CQT.blink_obj_c(self, 2, self.ui.le_id_peresil,
                        f'Не заполнен ID пересыльного листа на наряд {nom_nar} (предоставляется диспетчером с комплектом ДСЕ)')
        return False
    if not check_parol(self, nom_nar, parol_from_user):
        return False
    return True


def get_list_fio_otk( row_fio_or_nars, ):
    if '|' in row_fio_or_nars:
        return row_fio_or_nars
    else:
        list_fio_otk = CSQ.custom_request_c(CFG_prj.db_naryad,
                                            f"""SELECT naryad.ФИО , naryad.ФИО2 FROM naryad WHERE naryad.Пномер in ({row_fio_or_nars})""",
                                            rez_dict=True)
        if list_fio_otk == None or len(list_fio_otk) == 0:
            return ''
        else:
            set_users = set()
            for item in list_fio_otk:
                set_users.add(item['ФИО'])
                set_users.add(item['ФИО2'])
            set_users.discard('')

            return '|'.join(list(set_users))




def check_existence_peresil(self, nom_nar: int):
    query = f"""SELECT * FROM log_peresiln WHERE num_nar = {nom_nar}"""
    rez = CSQ.custom_request_c(self.db_naryd, query, rez_dict=True)
    if rez == False or rez == None:
        CQT.blink_obj_c(self, 2, self.ui.le_id_peresil, f'Ошибка доступа к базе пересыльных')
        return False
    if rez == []:
        # CQT.blink_obj_c(self, 2, self.ui.le_id_peresil, f'Пересыльный на наряд {nom_nar} не распечатан диспетчером')
        return
    return rez[0]


@CQT.onerror
def get_parent_dse(self, res, dse, list_predv_opers):
    list_dse = []
    ur = dse['Уровень']
    for i in range(dse['Номерпп'], len(res)):
        if res[i]['Уровень'] <= ur:
            break
        if res[i]['Уровень'] == ur + 1:
            print(f"Родитель {res[i]['Наименование']} {res[i]['Номенклатурный_номер']} учтен")
            if res[i]['Операции']:
                oper = res[i]['Операции'][-1]
                if self.DICT_OPER[oper['Опер_код']]['kontrol_opers']:
                    continue
                prev_osv = oper.get('Освоено,шт.', 0)
                prev_zav = oper.get('Закрыто,шт.', 0)
                prev_oper_nom = oper['Опер_номер']
                prev_oper_name = oper['Опер_наименование']
                prev_oper_rc = oper['Опер_РЦ_код']
                prev_oper_kod = oper['Опер_код']
                koef = res[i]['Количество_ед']
                prev_kol = res[i]['Количество']
                list_predv_opers.append(
                    {'dse_id': res[i]['Номерпп'], 'dse': f"{res[i]['Наименование']} {res[i]['Номенклатурный_номер']}",
                     'prev_kol': prev_kol / koef, 'prev_osv': prev_osv / koef,
                     'prev_zav': prev_zav / koef, 'prev_oper_nom': prev_oper_nom,
                     'prev_oper_name': prev_oper_name,
                     'prev_oper_rc': prev_oper_rc, 'prev_oper_kod': prev_oper_kod})

    return list_predv_opers


@CQT.onerror
def check_execution_previous_operations(self, nom_nar, lvl_check=1, check_by_vip=True):
    # check_by_vip выполнение чекает иначе создание
    list_notes = []

    def check_oper(self, oper, lvl_check):
        def get_previous_oper(res, dse_id, oper_nom, list_predv_opers):

            prev_osv = ''
            prev_zav = ''
            prev_oper_nom = ''
            prev_oper_name = ''
            prev_oper_rc = ''
            dse = ''
            prev_oper_kod = ''
            for dse_i in res:
                if dse_i['Номерпп'] == dse_id:
                    dse = dse_i
                    break
            if dse == '':
                print(f'{nom_nar} не найдена операция {dse_id}')
                return False
            prev_kol = dse['Количество']
            fl = False
            for i in range(len(dse['Операции'])):
                if dse['Операции'][i]['Опер_номер'] == oper_nom:
                    if i == 0:
                        # print(f'{nom_nar} первая операция не проверяется на выполенние предыдущей')
                        list_predv_opers = get_parent_dse(self, res, dse, list_predv_opers)
                        return list_predv_opers
                    oper = dse['Операции'][i - 1]
                    prev_osv = oper.get('Освоено,шт.', 0)
                    prev_zav = oper.get('Закрыто,шт.', 0)
                    prev_oper_nom = oper['Опер_номер']
                    prev_oper_name = oper['Опер_наименование']
                    prev_oper_rc = oper['Опер_РЦ_код']
                    prev_oper_kod = oper['Опер_код']

                    fl = True
                    break
            if fl == False:
                return fl
            list_predv_opers.append(
                {'dse_id': dse['Номерпп'], 'dse': f"{dse['Наименование']} {dse['Номенклатурный_номер']}",
                 'prev_kol': prev_kol, 'prev_osv': prev_osv,
                 'prev_zav': prev_zav, 'prev_oper_nom': prev_oper_nom, 'prev_oper_name': prev_oper_name,
                 'prev_oper_rc': prev_oper_rc, 'prev_oper_kod': prev_oper_kod, 'dse_id': dse_id})
            return list_predv_opers

        def get_oper_kod(prev_oper_name):
            oper_kod = ''
            for key in self.DICT_OPER.keys():
                if self.DICT_OPER[key]['name'] == prev_oper_name:
                    oper_kod = key
                    break
            if oper_kod == '':
                return False
            return oper_kod

        list_predv_opers = []
        list_predv_opers = get_previous_oper(res, oper['ДСЕ_ID'], oper['Операции_номер'], list_predv_opers)
        if list_predv_opers == True:
            return True
        if list_predv_opers == False:
            list_notes.append(
                f'Ошибка при обработке предыдущих операций,  {oper["ДСЕ"]} операция {oper["Операции_номер"]}')
            return False

        for pred_oper in list_predv_opers:
            if pred_oper['prev_oper_kod'] == '':
                pred_oper['prev_oper_kod'] = get_oper_kod(pred_oper['prev_oper_name'])
            if pred_oper['prev_oper_kod'] == False or pred_oper['prev_oper_kod'] == '':
                list_notes.append(f"Для операции {pred_oper['prev_oper_name']} не найден код в БД")
                return False
            if self.DICT_OPER[pred_oper['prev_oper_kod']]['necessary_check_execute'] != 0:
                if self.DICT_OPER[pred_oper['prev_oper_kod']]['necessary_check_execute'] == lvl_check:

                    comparable = pred_oper['prev_osv']
                    postfix = 'не РАСПРЕДЕЛЕНЫ(не созданы наряды) работы!'
                    if check_by_vip:
                        comparable = pred_oper['prev_zav']
                        postfix = f'не ЗАВЕРШЕНЫ работы! не выполнен наряд №: '
                    if oper['Опер_колво'] > comparable:
                        if check_by_vip:
                            list_naryads = CSQ.custom_request_c(self.db_naryd, f"""SELECT naryad.Пномер FROM naryad 
                            WHERE naryad.Номер_мк in (SELECT naryad.Номер_мк FROM naryad WHERE naryad.Пномер = {nom_nar}) 
                            AND naryad.Задание LIKE '%{f"{pred_oper['prev_oper_nom']}${pred_oper['prev_oper_name']}"}%'""",
                                                                hat_c=False, one_column=True)
                            postfix += f" {','.join([str(_) for _ in list_naryads])}"
                        msg = f"""Для ДСЕ "{oper['ДСЕ']}", операция "{oper['Операции_номер']}  {oper['Операции_имя']} " не выполнено условие: \n
                        на предыдущей операции в ДСЕ 
                        "{pred_oper['dse']}", операция "{pred_oper['prev_oper_nom']} {pred_oper['prev_oper_name']}"  
                        РЦ "{pred_oper['prev_oper_rc']}", \n
                        {postfix} \n
                        Нужно всего {oper["Опер_колво"]} шт.,    но на {F.now()} завершено {comparable} шт."""
                        list_notes.append(msg)

        if len(list_notes) > 0:
            return False
        return True

    def nar_to_dict(nar: dict):
        rez_list = []
        list_dse_id = nar['ДСЕ_ID'].split('|')
        list_dse = nar['ДСЕ'].split('|')
        list_opers = nar['Операции'].split('|')
        list_kolvo = nar['Опер_колво'].split('|')
        for i in range(len(list_dse_id)):
            dse_id = int(list_dse_id[i])
            oper_nom, oper_name = list_opers[i].split('$')
            kolvo = int(list_kolvo[i])
            dse = list_dse[i]
            rez_list.append({'ДСЕ': dse, 'ДСЕ_ID': dse_id, 'Операции_номер': oper_nom, 'Операции_имя': oper_name,
                             'Опер_колво': kolvo})
        return rez_list

    query = f"""SELECT naryad.ДСЕ_ID, naryad.Операции, naryad.Опер_колво, naryad.Номер_мк, 
    naryad.ДСЕ, naryad.Внеплан, mk.check_execute_opers FROM naryad  INNER JOIN mk 
    ON mk.Пномер = naryad.Номер_мк WHERE naryad.Пномер = {nom_nar}"""
    nar = CSQ.custom_request_c(self.db_naryd, query, rez_dict=True, one=True)

    if nar['Внеплан'] != 0:
        print(f'{nom_nar} Внеплан не проверяется на выполенние предыдущего')
        return True
    if nar['check_execute_opers'] == 0:
        print(f'Наряд {nom_nar} check_execute_opers = 0 не проверяется на выполенние предыдущего')
        return True
    res = load_res(nar['Номер_мк'])
    list_opers = nar_to_dict(nar)
    for oper in list_opers:
        rez_check_oper = check_oper(self, oper, lvl_check)
    if len(list_notes) > 0:
        CQT.msgbox('\n\n'.join(list_notes))
        return False
    return True


def edit_key_winreg_hkey_current_user(REG_PATH, name, type_reg, val):
    """winreg.REG_BINARY
Binary data in any form.

winreg.REG_DWORD
32-bit number.

winreg.REG_DWORD_LITTLE_ENDIAN
A 32-bit number in little-endian format. Equivalent to REG_DWORD.

winreg.REG_DWORD_BIG_ENDIAN
A 32-bit number in big-endian format.

winreg.REG_EXPAND_SZ
Null-terminated string containing references to environment variables (%PATH%).

winreg.REG_LINK
A Unicode symbolic link.

winreg.REG_MULTI_SZ
A sequence of null-terminated strings, terminated by two null characters. (Python handles this termination automatically.)

winreg.REG_NONE
No defined value type.

winreg.REG_QWORD
A 64-bit number."""
    dict_type = {"REG_BINARY": winreg.REG_BINARY,
                 "REG_DWORD": winreg.REG_DWORD,
                 "REG_DWORD_LITTLE_ENDIAN": winreg.REG_DWORD_LITTLE_ENDIAN,
                 "REG_DWORD_BIG_ENDIAN": winreg.REG_DWORD_BIG_ENDIAN,
                 "REG_EXPAND_SZ": winreg.REG_EXPAND_SZ,
                 "REG_LINK": winreg.REG_LINK,
                 "REG_MULTI_SZ": winreg.REG_MULTI_SZ,
                 "REG_NONE": winreg.REG_NONE,
                 "REG_QWORD": winreg.REG_QWORD,
                 "REG_QWORD_LITTLE_ENDIAN": winreg.REG_QWORD_LITTLE_ENDIAN,
                 "REG_RESOURCE_LIST": winreg.REG_RESOURCE_LIST,
                 "REG_FULL_RESOURCE_DESCRIPTOR": winreg.REG_FULL_RESOURCE_DESCRIPTOR,
                 "REG_RESOURCE_REQUIREMENTS_LIST": winreg.REG_RESOURCE_REQUIREMENTS_LIST,
                 "REG_SZ": winreg.REG_SZ,
                 }
    if type_reg not in dict_type:
        return False
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, REG_PATH, 0, winreg.KEY_READ) as key:
            value, regtype = winreg.QueryValueEx(key, name)
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, REG_PATH, 0, winreg.KEY_WRITE) as key:
            winreg.SetValueEx(key, name, 0, dict_type[type_reg], val)
    except WindowsError:
        return False
    return True


def route_allocation_c(list_rc):
    """ПРинимает список маршрутов с РЦ и распределеяет их в единиый маршрут"""
    set_all_mr = set()
    for mr in list_rc:
        for rc in mr:
            set_all_mr.add(rc)
    list_sorted_rc = list(set_all_mr)
    list_sorted_rc = sorted(list_sorted_rc, key=lambda x: F.valm(x))

    for mr in list_rc:
        poz = 0
        for rc in mr:
            fl = False
            for i in range(poz, len(list_sorted_rc)):
                if rc == list_sorted_rc[i]:
                    fl = True
                    poz = i + 1
                    break
            if not fl:
                list_sorted_rc.insert(poz, rc)
                poz += 1
    rez = []
    for mr in list_rc:
        tmp_row = []
        for j, rc in enumerate(mr):
            while len(tmp_row) < len(list_sorted_rc):
                if list_sorted_rc[len(tmp_row)] == rc:
                    tmp_row.append(rc)
                    break
                else:
                    tmp_row.append('')
        while len(tmp_row) < len(list_sorted_rc):
            tmp_row.append('')
        rez.append(tmp_row)
    rez.insert(0, copy.deepcopy(list_sorted_rc))
    list_del_columns = []
    for j in range(len(rez[0])):
        fl = True
        for i in range(1, len(rez)):
            if rez[i][j] != '':
                fl = False
                break
        if fl:
            list_del_columns.insert(0, j)
    rez = F.delete_column(rez, numbers_del=list_del_columns)
    return rez

    # old_calc=====================
    def fix_len_lines_to_same(list_rc):
        max_len = 0
        for item in list_rc:
            if len(item) > max_len:
                max_len = len(item)
        for i in range(len(list_rc)):
            for _ in range(max_len - len(list_rc[i])):
                list_rc[i].append('')
        return list_rc

    def check_table(list_rc):
        def val_rc(rc):
            return F.valm(rc)

        hat_c = []
        j = 0
        while True:
            if j == len(list_rc[0]):
                break
            list_rc = fix_len_lines_to_same(list_rc)
            ceil = list_rc[0][j]
            for i in range(len(list_rc)):
                rc = list_rc[i][j]
                if ceil == '':
                    ceil = rc
                if rc == '':
                    continue
                if rc != ceil:
                    if val_rc(rc) > val_rc(ceil):  # все что до нее добавить в конец пусто, все что полсле нее вправо
                        list_rc[i].insert(j, '')
                    else:  # все что до нее вправо, все что полсле нее добавить в конец пусто
                        for k in range(i):
                            list_rc[k].insert(j, '')
                        ceil = rc

            hat_c.append(ceil)
            if ceil == '':
                break
            j += 1

        list_rc.insert(0, hat_c)
        return list_rc

    list_rc = check_table(list_rc)
    return list_rc


def load_ip_srv(self):
    self.ip_srv = ''
    paths = [r'Z:\MES_setup\ip_srv_mes.txt', r'Z:\ProdSoft\MES_setup\ip_srv_mes.txt']
    IP = ""
    for path in paths:
        path = os.path.normpath(path)
        if os.path.exists(path):
            try:
                self.ip_srv = F.open_file_c(path)[0]
            except:
                pass


@CQT.onerror
def load_tkp_list(self, db_dse, dict_alias, tbl_list_tkp, tbl_list_tkp_filtr, set_editeble_col_nomera={}, date_res=None,
                  include_deleted=False):
    def print_hdr(tag):
        print(tag, id(self.ui.tbl_red_tree.horizontalHeader()))

    prefix = ''
    if not include_deleted:
        prefix = "status != 'На удаление' and "
    form = prefix + "(date_res == '' or {postfix})"  # 07.04.25
    start_str_date = F.datetostr(F.add_months(F.now(''), -6))
    stop_str_date = F.datetostr(F.now(''))
    if isinstance(date_res, int):
        form = "{postfix}"
        start_str_date = F.datetostr(datetime.datetime(year=date_res, month=1, day=1))
        stop_str_date = F.datetostr(datetime.datetime(year=date_res + 1, month=1, day=1))
    postfix_sqlite = f"""(datetime(date_res) >= datetime('{start_str_date}') and datetime(date_res) <= datetime('{stop_str_date}'))"""
    postfix_pg = f"""
        (CAST(date_res AS TIMESTAMP) >= CAST('{start_str_date}' AS TIMESTAMP) 
        AND CAST(date_res AS TIMESTAMP) <= CAST('{stop_str_date}' AS TIMESTAMP))"""
    query = CSQ.SqlQuery(
        sqlite=f"""SELECT s_nom, 
        date_create, 
        vid_tkp.name as type_tkp, 
        user_create, 
        name_tkp,
        nnom_izd,  
        nnom_tkp, 
        dir_rkd, 
        '' as "ВО",
        status, 
        name_prices.name AS "Проверка цены",
        resp_technolog, 
        date_res,
        name_res,
        вид_по_напр,
         weight_wh_pki,
         predv_res."Имя" as "Выгружено в 1С"
         FROM tkp 
            INNER JOIN vid_tkp ON vid_tkp.Pnom = tkp.type_tkp
           INNER JOIN name_prices ON name_prices.s_num = tkp.check_prices
           LEFT JOIN predv_res ON predv_res.Имя = tkp.name_res
        WHERE {form.format(postfix=postfix_sqlite)};
        """,
        postgres=f"""SELECT s_nom, 
            date_create, 
            vid_tkp.name as type_tkp, 
            user_create, 
            name_tkp,
            nnom_izd,  
            nnom_tkp, 
            dir_rkd, 
            '' as "ВО",
            status, 
            name_prices.name AS "Проверка цены",
            resp_technolog, 
            date_res,
            name_res,
            вид_по_напр,
             weight_wh_pki,
             predv_res."Имя" as "Выгружено в 1С"
             FROM tkp 
                INNER JOIN vid_tkp ON "vid_tkp"."Pnom" = "tkp"."type_tkp"
               INNER JOIN name_prices ON "name_prices"."s_num" = "tkp"."check_prices"
               LEFT JOIN predv_res ON "predv_res"."Имя" = "tkp"."name_res"
            WHERE {form.format(postfix=postfix_pg)};
        """
    )
    list_tkp = CSQ.custom_request_c(db_dse, query, rez_dict=True, attach_dbs=CFG.Config.project.db_resxml)
    dict_loaded_res_erp = dict()
    # dict_loaded_res_erp = F.deploy_dict_c(CSQ.custom_request_c(CFG.Config.project.db_resxml, f"""SELECT Пномер,
    #   Имя
    #    FROM predv_res;
    #    """,rez_dict=True), 'Имя')
    dir_emo = CEMOJ.ДокументыДанные.folder.symbol
    docs_emo = CEMOJ.ДокументыДанные.receiving.symbol

    for i in range(len(list_tkp)):
        rkd = list_tkp[i]['dir_rkd']
        if rkd:
            if rkd.startswith('docs'):
                list_tkp[i]["ВО"] = docs_emo
            else:
                list_tkp[i]["ВО"] = dir_emo

        if int(list_tkp[i]['вид_по_напр']) in self.Data_plan.DICT_VID_PO_NAPR:
            list_tkp[i]['вид_по_напр'] = self.Data_plan.DICT_VID_PO_NAPR[int(list_tkp[i]['вид_по_напр'])]['Имя']
        if not list_tkp[i]["Выгружено в 1С"]:
            continue
            compares_indirect = [_ for _ in dict_loaded_res_erp.keys() if f'ТКПА_{list_tkp[i]["s_nom"]}_' in _]
            if compares_indirect:
                list_tkp[i]["Выгружено в 1С"] = '; '.join(compares_indirect)
                CSQ.custom_request_c(self.db_dse, f"""UPDATE tkp SET (name_res) = (?) WHERE s_nom = ?""",
                                     list_of_lists_c=[[compares_indirect[-1], list_tkp[i]["s_nom"]]])
                print(f'поправлено {compares_indirect[-1]} для ТКПА_{list_tkp[i]["s_nom"]}')

            else:
                print(f'Не найден predv_res для ТКПА_{list_tkp[i]["s_nom"]}')

    def fnc_dbl_clc(t: CQT.TableContext, i: int, col_name: str, app_self):
        row = t.get_row(i)
        link = row.value('Путь до ВО')
        if not link:
            return
        CQT.lbl_linkActivated(link)
        pass

    list_tkp = F.list_of_dicts_to_list_of_lists(list_tkp)
    list_tkp = CSQ.apply_alias_list(list_tkp, dict_alias)
    with CQT.table_updating(tbl_list_tkp):

        CQT.fill_wtabl(list_tkp, tbl_list_tkp, set_editeble_col_nomera=set_editeble_col_nomera, select_last_row=True)

        t = CQT.TableContext(tbl_list_tkp)

        t.hide('Путь до ВО')
        t.add_column_events('ВО', on_double_click=fnc_dbl_clc, parent_self=self)
        fill_filtr_c(self, tbl_list_tkp_filtr, tbl_list_tkp, hidden_scroll=True)

        update_width_filtr(tbl_list_tkp, tbl_list_tkp_filtr)


def kontrol_ver(ver, ima):
    print('===== Контроль версий =====')
    rez = check_ver(ver, ima)
    if rez == False:
        CQT.msgbox("    Ошибка проверки обновления")
        print(f'    Ошибка проверки обновления')
        print('===== Неудачно =====')
        return False
    else:
        if rez != True:
            CQT.msgbox(rez)
            print('===== Неудачно =====')
            setup_puth = r'Z:\Setup\Setup.exe'
            if F.existence_file_c(setup_puth):
                os.startfile(r'Z:\Setup\run.bat')
            else:
                print(f'Err kontrol_ver {setup_puth} not found')
            # subprocess.Popen([r'Z:\\Setup\\py\\python.exe', r'Z:\\Setup\Setup.py'], shell=True)
            return False
    return True


def right_global_path():
    path = F.scfg('setup') + r'\list.txt'
    if F.existence_file_c(path) == False:
        print(f"     {path} не найден (CMS.right_global_path)")
        return False
    return F.sep().join(F.scfg('setup').split(F.sep())[:-1]) + F.sep()


def wrong_global_path():
    return 'Z:\\ProdSoft\\'


def fix_path_mes_setup(put):
    goal = wrong_global_path()
    new_path = right_global_path()
    if right_global_path() == False:
        return False
    return put.replace(goal, new_path)


KEY_LAST_ENTRY = 'LAST_ENTRY_IN_APP'


def get_last_entry_time() -> datetime.datetime | bool | None:
    format_date = '%Y-%m-%d %H:%M'

    current_application = QtWidgets.QApplication.instance()  # 18.06.2026
    if not current_application:
        return
    date = current_application.property(KEY_LAST_ENTRY)
    if date is None:
        return False
    return F.strtodate(date, format_date)


def check_last_entry(last_date_update: str):
    format_date = '%Y-%m-%d %H:%M'

    now = datetime.datetime.now()

    dt_last_entry = get_last_entry_time()
    if dt_last_entry is None:
        return
    if not dt_last_entry:
        current_application = QtWidgets.QApplication.instance()  # 18.06.2026
        if not current_application:
            return
        now_str = now.strftime(format_date)
        current_application.setProperty(KEY_LAST_ENTRY, now_str)
        return

    if F.is_date(last_date_update, format_date) and dt_last_entry < datetime.datetime.strptime(last_date_update,
                                                                                               format_date):
        CQT.msgbox('Версия устарела, просим Вас перезапустить клиент')
        return sys.exit(-1)
    if (now - dt_last_entry).total_seconds() / 3600 >= 15:
        msg = '''Клиент запущен более 15 часов, просим Вас перезапускать приложение хотя бы в начале рабочего дня 
                            т.к. за длительный период могло произойти множество обновлений и срочных поправок.'''
        CQT.msgbox(msg, time_life=40, fontsize=18)
        return sys.exit(-1)


def user_have_pg():
    try:
        import psycopg
        return 1
    except:
        return 0


def save_user_credentials():
    KEY_USER_SAVED = 'KEY_USER_CREDENTIALS_IS_SAVED'
    if os.environ.get(KEY_USER_SAVED):
        return
    os.environ[KEY_USER_SAVED] = '1'
    db_users = CFG.Config.project.db_users
    fio = F.user_full_namre()
    data = CSQ.custom_request_c(db_users, f'SELECT login, computer_name, have_pg FROM employee WHERE "ФИО" = {fio!r}',
                                rez_dict=True, one=True)
    if isinstance(data, dict) and 'login' in data and 'computer_name' in data:
        computer_name = F.computer_name()
        login = F.user_name()
        if data['login'] != login or data['computer_name'] != computer_name or not data['have_pg'] or data[
            'have_pg'] is None:
            result = CSQ.custom_request_c(db_users,
                                          f'UPDATE employee SET login = {login!r}, computer_name = {computer_name!r}, have_pg = {user_have_pg()} WHERE "ФИО" = {fio!r}')
            result and print('Пользователь успешно сохранен')


def check_ver(ver, ima):
    try:
        F.write_file_c('ver.txt', [[ver]], '|', False, True)
        Config = CFG.Config
        check_last_entry(Config.app.last_update)
        save_user_credentials()
        if Config.app.version == ver:
            print(f"     {ver} актуальна")
            return True
        else:
            print(f"     {ver} не актуальна")
            if Config.user_config.is_developer:  # 18.07.25
                Config.app.set(version=ver)
                F.open_dir_c(Config.app.path)
                F.open_dir_c(F.path_to_execut_file_c())
                F.open_dir_c(
                    r"C:\Users\{user}\AppData\Local\Programs\Python\Python312".format(user=F.user_name())
                )
            return f"Необходимо обновить {ima}"
    except Exception as e:
        print(e)
        return False


def percent_of_completion_c(res, filtr_rc=''):
    summ = 0
    fact = 0
    for dse in res:
        kolvo = dse['Количество']
        for oper in dse['Операции']:
            if oper['Опер_РЦ_код'].startswith(filtr_rc) or filtr_rc == '':
                vrem_summ = (kolvo * oper['Опер_Тшт']) / oper['Опер_КОИД']
                zaversh_det = 0
                if 'Закрыто,шт.' in oper:
                    zaversh_det = oper['Закрыто,шт.']
                vrem_fact = (zaversh_det * oper['Опер_Тшт']) / oper['Опер_КОИД']
                summ += vrem_summ
                fact += vrem_fact
    return str(round(summ / 60)) + '|' + str(round(fact / 60))


@CQT.onerror
def resource_from_xml_c(self, spis_xml, kol_vo_izdeliy, nom_mk=None, conn='', cur=''):
    def count_in_knot_xml_c(xml, j):
        koef = 1
        koef_ur = int(xml[j]['level_c'])
        for k in range(j - 1, 0, -1):
            ur_tmp = int(xml[k]['level_c'])
            if ur_tmp < koef_ur:
                koef *= int(xml[k]['data']['Количество'])
                koef_ur = ur_tmp
            if koef_ur == 0:
                break
        return koef

    spis_xml = align_tree_code_c(self, spis_xml)
    rez_spis = []
    nach = 0
    npp = 0
    poki = CFG.Config.place.poki
    custom_request_c = f'''SELECT "Номенклатурный_номер","Наименование", "Номер_техкарты" FROM dse WHERE poki = {poki}'''

    rez = CSQ.custom_request_c(self.db_dse, custom_request_c, hat_c=True, rez_dict=True)

    DICT_NN_NTK = F.deploy_dict_c(rez, 'Номенклатурный_номер')
    list_msg = []
    self.cr_mk_xml_koef_norm_mat = 1
    for i in range(nach, len(spis_xml)):
        npp += 1
        nn = spis_xml[i]['data']['Обозначение полное']
        naim = spis_xml[i]['data']['Наименование']
        pki = spis_xml[i]['data']['Покупное изделие']
        mat = spis_xml[i]['data']['Масса/М1,М2,М3'].strip()
        ssil = spis_xml[i]['data']['Ссылка на объект DOCs']
        prim = spis_xml[i]['data']['Примечание'].strip()
        level_c_dse = spis_xml[i]['level_c']
        kolvo_koef = count_in_knot_xml_c(spis_xml, i)
        dreva_kod = spis_xml[i]['dreva_kod']
        if 'Код ERP' in spis_xml[i]['data']:
            erp_kod = spis_xml[i]['data']['Код ERP'].strip()
        else:
            erp_kod = spis_xml[i]['data']['Код_ERP'].strip()
        Способы_получения_материала = 'Произвести по основной спецификации'
        if pki == '1' or pki == 1:
            Способы_получения_материала = 'Обеспечивать'
        # nom_tk = CSQ.custom_request_c('',
        #    f'SELECT Номер_техкарты FROM dse WHERE Номенклатурный_номер == "{nn}" and Наименование == "{naim}"',
        #                    conn=conn1,hat_c=False,one=True)
        if nn not in DICT_NN_NTK:
            CQT.msgbox(f'{nn} не найден в БД dse')
            return
        nom_tk = DICT_NN_NTK[nn]['Номер_техкарты']
        if nom_tk == None or nom_tk == False or nom_tk == '' or nom_tk[0] == '' or nom_tk[0][0] == '':
            CQT.msgbox(f'Номер техкарты для {nn} {naim} не может быть пустым')
            return
        if nom_mk != None:
            putf = F.scfg('mk_data') + os.sep + str(nom_mk) + os.sep + nom_tk + '_' + nn + '.pickle'
        else:
            putf = F.scfg('add_docs') + os.sep + nom_tk + "_" + nn + '.pickle'
        summ_kolvo = kolvo_koef * int(spis_xml[i]['data']['Количество']) * kol_vo_izdeliy

        if F.existence_file_c(putf):
            rez_tmp = dse_for_res(self, putf, summ_kolvo, npp, naim, nn, level_c_dse, pki, mat, ssil, prim, dreva_kod,
                                  Способы_получения_материала, int(spis_xml[i]['data']['Количество']), erp_kod, '', '',
                                  naim, nn, primech=prim, list_msg=list_msg)
        else:
            CQT.msgbox(f'Не найден файл {putf}')
            return
        rez_spis.append(rez_tmp)
    rez_spis = add_to_res_detail_counts(rez_spis)
    if len(list_msg) > 0:
        # CQT.msgbox(f'Результаты скоприрвоаны в буфер')
        # F.copy_bufer(pprint.pformat(list_msg))
        msg_list = list_msg  # pprint.pformat(list_msg).split('\n')
        msg_list.insert(0, 'Изменения')
        CQT.msgboxg_get_table(self, 'Результаты применения коэффициентов', msg_list, 'OK', disable_btn1=True)
    return rez_spis


@CQT.onerror
def resursnaya_from_cust_struktura(self, spis_dse, kol_vo_izdeliy=None, ruchnoi=False, list_msg=[]):
    def calc_koef_knot(self, item):
        if item['К_узла'] == '':
            return 1
        if F.is_numeric(item['К_узла']):
            return F.valm(item['К_узла'])
        return 1

    def calc_koef_tolsh(self, item):
        koef_tolsh = 1

        kod_anal = self.DICT_DSE_save_mk[item['Обозначение_аналог']]['Код_ЕРП']
        kod_celevoy = item['Код ERP']
        if kod_anal == '':
            # CQT.msgbox(f'Код ERP аналога не распознан К_толщины = 1')
            return 1
        if kod_celevoy == '':
            # CQT.msgbox(f'Код ERP целевой не распознан К_толщины = 1')
            return 1
        if kod_anal not in self.DICT_NOMEN:
            list_msg.append(
                f"Код ERP аналога  {item['Обозначение']} {item['Наименование']} не найден в номенклатуре К_толщины = 1")
            return 1
        if kod_celevoy not in self.DICT_NOMEN:
            list_msg.append(
                f"Код ERP целевой  {item['Обозначение']} {item['Наименование']} не найден в номенклатуре К_толщины = 1")
            return 1
        if self.DICT_NOMEN[kod_anal]['П5'] != self.DICT_NOMEN[kod_celevoy]['П5']:
            list_msg.append(
                f"Номенклатуры {item['Обозначение']} {item['Наименование']} не равнозначны по параметру П5. К_толщины = 1")
            return 1
        if self.DICT_NOMEN[kod_anal]['П5'] != 1:
            return 1
        tol_anal = self.DICT_NOMEN[kod_anal]['П1']
        tol_celevoy = self.DICT_NOMEN[kod_celevoy]['П1']
        if tol_anal <= 5 and tol_celevoy > 5:
            koef_tolsh = 1.3
        if tol_anal > 6 and tol_celevoy <= 5:
            koef_tolsh = 1 / 1.3
        return koef_tolsh

    def calc_koef_gabar(self, item):
        if item['Уд_количество_аналог'] == '':
            return 1
        if F.is_numeric(item['Уд_количество_аналог']):
            return F.valm(item['Уд_количество_аналог'])
        return 1

    def calc_koef_mass(self, item):
        koef_mass = 1
        try:
            mass_celev = F.valm(item['Масса/М1,М2,М3'].split('/')[0])
            mass_anal = F.valm(item['Мат_аналог_кд'].split('/')[0])
            if mass_anal == 0 or mass_celev == 0:
                return koef_mass
            return mass_celev / mass_anal
        except:
            CQT.msgbox(f"Не расчитан коэффициент масс {item['Обозначение']} {item['Наименование']}")
            return koef_mass

    def calc_koef_svar(self, item):
        if item['Коэфф_длины_швов'] == '':
            return 1
        if F.is_numeric(item['Коэфф_длины_швов']):
            return F.valm(item['Коэфф_длины_швов'])
        return 1

    def calc_koef_n_m(self, item):
        if item['Коэф_н_м'] == '':
            return 1.3
        if F.is_numeric(item['Коэф_н_м']):
            return F.valm(item['Коэф_н_м'])
        return 1.3

    def calc_okras(self, item):
        if item['Окрашивание'] == '':
            return 0
        if F.is_numeric(item['Окрашивание']):
            return F.valm(item['Окрашивание'])
        return 0

    rez_spis = []
    spis_dse = align_tree_code_handly_c(self, spis_dse)
    nk_naim = F.num_col_by_name_in_hat_c(spis_dse, 'Наименование')
    nk_nn = F.num_col_by_name_in_hat_c(spis_dse, 'Обозначение')
    nk_kol = F.num_col_by_name_in_hat_c(spis_dse, 'Количество')
    nk_sumkol = F.num_col_by_name_in_hat_c(spis_dse, 'Сумм.Количество')
    nk_pki = F.num_col_by_name_in_hat_c(spis_dse, 'ПКИ')
    nk_mat = F.num_col_by_name_in_hat_c(spis_dse, 'Масса/М1,М2,М3')
    nk_ssil = F.num_col_by_name_in_hat_c(spis_dse, 'Ссылка')
    nk_prim = F.num_col_by_name_in_hat_c(spis_dse, 'Примечание')
    nk_urov = F.num_col_by_name_in_hat_c(spis_dse, 'Уровень')
    nk_dreva_kod = F.num_col_by_name_in_hat_c(spis_dse, 'dreva_kod')
    nk_erp_kod_new = F.num_col_by_name_in_hat_c(spis_dse, 'Код ERP')
    nf_etap = F.num_col_by_name_in_hat_c(spis_dse, 'Опер_потребл')
    if nk_erp_kod_new == None:
        nk_erp_kod_new = F.num_col_by_name_in_hat_c(spis_dse, 'Код_ERP')

    if nk_dreva_kod == None:
        nk_dreva_kod = 18
    nach = 1
    npp = 0
    STATISTIC_CALC = False
    # if "tkp_current_schema" in self.__dict__ and self.tkp_current_schema is not None:
    #     if 'type_tkp' in self.tkp_current_schema and self.tkp_current_schema['type_tkp'] == 4:
    if self.tkp_current_schema.is_statistic:  # 09.04.25
        STATISTIC_CALC = True

    dict_dse = dict()
    if not STATISTIC_CALC:
        conn1, cur1 = CSQ.connect_bd(self.db_dse)
        dict_dse = CSQ.custom_request_c(self.db_dse, f"""SELECT "Номенклатурный_номер", "Номер_техкарты" 
            FROM dse WHERE poki = {self.place.poki};""",
                                        rez_dict=True, conn=conn1, cur=cur1)
        CSQ.close_bd(conn1, cur1)

        if dict_dse == False:
            CQT.msgbox(f'База занята, пробуй позже')
        dict_dse = F.deploy_dict_c(dict_dse, 'Номенклатурный_номер')

    list_msg_okrash = []
    for i in range(nach, len(spis_dse)):
        nn = spis_dse[i][nk_nn].strip()
        pseudo_nn = copy.copy(nn)
        naim = spis_dse[i][nk_naim].strip()
        pseudo_naim = copy.copy(naim)
        pki = spis_dse[i][nk_pki].strip()

        new_mat = ""
        num_name_add_oper = ""
        koef_knot = 1
        koef_tolsh = 1
        koef_gabar = 1
        koef_mass = 1
        koef_svar = 1
        fl_okras = 1
        self.cr_mk_xml_koef_norm_mat = 1
        # if "tkp_current_schema" in self.__dict__ and self.tkp_current_schema is not None:
        if self.tkp_current_schema.is_tkp:  # 09.04.25
            dict_item = F.list_of_lists_to_list_of_dicts([spis_dse[0], spis_dse[i]])[0]
            # if  'type_tkp' in self.tkp_current_schema and  self.tkp_current_schema['type_tkp'] == 3:
            if self.tkp_current_schema.is_analogue:

                naim = dict_item['Наименование_аналог'].strip()
                nn = dict_item['Обозначение_аналог'].strip()

                if pki == '0':
                    new_mat = spis_dse[i][F.num_col_by_name_in_hat_c(spis_dse, 'Масса/М1,М2,М3')].strip()
                    num_name_add_oper = spis_dse[i][F.num_col_by_name_in_hat_c(spis_dse, 'Опер_потребл')].strip()
                    koef_knot = calc_koef_knot(self, dict_item)
                    koef_tolsh = calc_koef_tolsh(self, dict_item)
                    koef_gabar = calc_koef_gabar(self, dict_item)
                    koef_mass = calc_koef_mass(self, dict_item)
                    koef_svar = calc_koef_svar(self, dict_item)
                    self.cr_mk_xml_koef_norm_mat = calc_koef_n_m(self, dict_item)

                    fl_okras = calc_okras(self, dict_item)

                    list_msg.append({f'{naim} {nn}': {'koef_knot(К_узла)': koef_knot,
                                                      'koef_tolsh(по параметру П5)': koef_tolsh,
                                                      'koef_gabar(Уд_количество_аналог)': koef_gabar,
                                                      'koef_mass(К осн. мат. кд)': koef_mass,
                                                      'koef_svar(Коэфф_длины_швов)': koef_svar,
                                                      'koef_n_m(Коэф_н_м)': self.cr_mk_xml_koef_norm_mat,
                                                      'okras': fl_okras
                                                      }})
            # if 'type_tkp' in self.tkp_current_schema and self.tkp_current_schema is not None and self.tkp_current_schema['type_tkp'] == 4:
            if self.tkp_current_schema.is_statistic:  # 09.04.25
                if pki == '0':
                    self.cr_mk_xml_koef_norm_mat = calc_koef_n_m(self, dict_item)
        npp += 1

        mat = spis_dse[i][nk_mat].strip()
        ssil = spis_dse[i][nk_ssil].strip()
        prim = spis_dse[i][nk_prim].strip()
        dreva_kod = spis_dse[i][nk_dreva_kod]
        erp_kod_new = spis_dse[i][nk_erp_kod_new]
        Способы_получения_материала = 'Произвести по основной спецификации'
        if pki == '1':
            Способы_получения_материала = 'Обеспечивать'

        level_c_dse = int(spis_dse[i][nk_urov])
        kolvo_koef = self.kol_v_uzel(spis_dse, i, nk_naim, nk_kol, nk_urov)
        kolvo_summ = kolvo_koef * int(spis_dse[i][nk_kol]) * kol_vo_izdeliy
        kol_ed = int(spis_dse[i][nk_kol])
        if STATISTIC_CALC and prim != 'Комплексы':
            etap = spis_dse[i][nf_etap]
            if not spis_dse[i][nk_erp_kod_new] == '':
                if etap == '':
                    if CFG.Config.user_config.is_developer:
                        etap = 'Сборка+сварка'
                    else:
                        CQT.msgbox(f'Этап для {nn} {naim} не выбран')
                        return

            add_time = False
            if i == nach:
                add_time = True
            new_mat = spis_dse[i][F.num_col_by_name_in_hat_c(spis_dse, 'Масса/М1,М2,М3')].strip()
            weight = self.tkp_current_schema['weight']

            rez_tmp = dse_for_res_statistic(self, kolvo_summ, npp, naim, nn, level_c_dse, pki, mat, ssil, prim,
                                            dreva_kod,
                                            Способы_получения_материала, kol_ed, erp_kod_new, new_mat, etap, weight,
                                            prim, add_time=add_time)

            if rez_tmp == False:
                return
        else:
            if not dict_dse:
                data_nom_tk = CSQ.custom_request_c(self.db_dse, f"""SELECT  
                "Номер_техкарты" FROM dse WHERE "Номенклатурный_номер" = ? AND poki = {self.place.poki};""", one=True,
                                                   list_of_lists_c=[nn],
                                                   rez_dict=True)
                if data_nom_tk == False:
                    CQT.msgbox(f'Номер техкарты для {nn} {naim} не найден')
                nom_tk = data_nom_tk['Номер_техкарты']
            else:
                if nn not in dict_dse:
                    CQT.msgbox(f'Номер техкарты для {nn} {naim} не найден')
                    return
                nom_tk = dict_dse[nn]
            if nom_tk == None or nom_tk == '' or nom_tk[0] == '':
                CQT.msgbox(f'Номер техкарты для {nn} {naim} не найден')
                return
            putf = F.scfg('add_docs') + os.sep + nom_tk + "_" + nn + '.pickle'
            putf = Techkards.resolve_path(putf)
            if F.existence_file_c(putf):
                rez_tmp = dse_for_res(self, putf, kolvo_summ, npp, naim, nn, level_c_dse, pki, mat, ssil, prim,
                                      dreva_kod,
                                      Способы_получения_материала, kol_ed, erp_kod_new,
                                      new_mat, num_name_add_oper, pseudo_naim, pseudo_nn,
                                      koef_knot,
                                      koef_tolsh,
                                      koef_gabar,
                                      koef_mass,
                                      koef_svar,
                                      fl_okras,
                                      primech=prim,
                                      list_msg=list_msg,
                                      list_msg_okrash=list_msg_okrash
                                      )
                pprint.pprint(rez_tmp)
                if rez_tmp == None:
                    return
            else:
                CQT.msgbox(f'Не найден файл {putf}')
                return
        rez_spis.append(rez_tmp)
    rez_spis = add_to_res_detail_counts(rez_spis)
    # if "tkp_current_schema" in self.__dict__ and self.tkp_current_schema is not None:
    #     if 'type_tkp' in self.tkp_current_schema and self.tkp_current_schema['type_tkp'] in (3,4):
    if self.tkp_current_schema.is_tkp:  # 09.04.25
        if list_msg_okrash:
            CQT.msgboxg_get_table(self, 'Результаты применения коэффициентов', list_msg_okrash, 'OK', disable_btn1=True)
        if len(list_msg) > 0:
            # CQT.msgbox(f'Результаты скоприрвоаны в буфер')
            # F.copy_bufer(pprint.pformat(list_msg))
            msg_list = pprint.pformat(list_msg).split('\n')
            msg_list.insert(0, 'Изменения')
            CQT.msgboxg_get_table(self, 'Результаты применения коэффициентов', msg_list, 'OK', disable_btn1=True)
    return rez_spis


@CQT.onerror
def check_possibility_statistic_calc_tkp(vid_izd: str | int):
    VID_PO_NAPR = CSQ.custom_request_c(CFG.Config.project.db_kplan,
                                       f"""SELECT "Имя","Пномер","Выборка","Утверждены_нормы"  FROM виды_по_направлению""",
                                       rez_dict=True)  # 18.07.25
    if isinstance(vid_izd, str):
        DICT_VID_PO_NAPR = F.deploy_dict_c(VID_PO_NAPR, 'Имя')
    if isinstance(vid_izd, int):
        DICT_VID_PO_NAPR = F.deploy_dict_c(VID_PO_NAPR, 'Пномер')
    if vid_izd not in DICT_VID_PO_NAPR:
        return
    if DICT_VID_PO_NAPR[vid_izd]['Выборка'] >= 20 and DICT_VID_PO_NAPR[vid_izd]['Утверждены_нормы']:
        return True
    return False


def add_mat_into_rez_spis(self, mat_cod, mat_naim, mat_edizm, mat_val, kolvo_summ, name_oper=None, oper_koef_svar=1,
                          oper_koef_gabar=1,
                          cr_mk_xml_koef_norm_mat=1):
    fl_add = False
    if mat_cod in self.DICT_NOMEN:
        if name_oper == None:
            fl_add = True
        else:
            filtr = ''
            for item in self.DICT_FILTR_NOMEN:
                if item['kod_oper'] == self.DICT_OP_NAME[name_oper]['kod'] \
                        and mat_cod == item['kod']:
                    filtr = item['filtr']
                    break
            if filtr == '' or filtr == 0:
                fl_add = True

    if fl_add:
        dict_Материалы = self.DICT_NOMEN[mat_cod]
        Материалы_Статья_калькуляции = 'Сырье'
        if dict_Материалы['Вид'] == 'Упаковочные материалы для складского хоз-ва 10.09':
            Материалы_Статья_калькуляции = 'Упаковка'

        mat_val_ed = F.valm(mat_val)
        mat_val_ed_koeff = mat_val_ed * cr_mk_xml_koef_norm_mat * oper_koef_svar * oper_koef_gabar
        return {'Мат_код': mat_cod, "Мат_наименование": mat_naim,
                "Мат_ед_изм": mat_edizm,
                "Мат_норма": round(
                    kolvo_summ * mat_val_ed_koeff, 6),
                "Мат_норма_ед": round(mat_val_ed_koeff, 6),
                'Мат_параметрика': dict(),
                'Материалы_Статья_калькуляции': Материалы_Статья_калькуляции,
                "Способы_получения_материала": 'Обеспечивать'
                }


@CQT.onerror
def dse_for_res_statistic(self, kolvo_summ, npp, naim, nn, level_c_dse, pki, mat, ssil, prim, dreva_kod,
                          Способы_получения_материала, kol_ed, erp_kod_new, new_mat, etap, weight, primech,
                          add_time=False, list_msg=[]):
    def prof_rc_cods(etap):
        etap_data = self.Data_plan.DICT_ETAPS_NAME[etap]
        prof_cod = etap_data['Опер_профессия_код_для_ткп_стат']
        prof_name = self.DICT_PROFESSIONS[prof_cod]['имя']
        rc_cod = etap_data['Опер_код_рц_для_ткп_стат']
        podr_name = self.DICT_RC[rc_cod]['Наим_ЕРП']
        oper_cod = etap_data['Опер_код_для_ткп_стат']
        return prof_cod, rc_cod, podr_name, prof_name, oper_cod

    def make_oper(rez_spis_op, etap, prof_cod, rc_cod, t_sht_ed, kolvo_summ, podr_name, prof_name, oper_cod,
                  rez_spis_mat=[]):
        oper_name = ''
        if oper_cod in self.DICT_OP:
            oper_name = self.DICT_OP[oper_cod]['name']
        rez_spis_op.append({"Этап": etap,
                            "Опер_наименование": oper_name,
                            "Опер_код": oper_cod,
                            "Опер_вспомогательная": "",
                            "Опер_номер": "",
                            "Опер_РЦ_наименование": '',
                            "Опер_РЦ_код": rc_cod,
                            'Опер_наименование_подразделения': podr_name,
                            "Опер_оборудование_наименование": "",
                            "Опер_оборудование_код": "",
                            "Опер_Тпз": 0,
                            "Опер_Тшт": round(t_sht_ed * kolvo_summ, 6),
                            "Опер_Тшт_ед": round(t_sht_ed, 6),
                            "Опер_профессия_наименование": prof_name,
                            "Опер_профессия_код": prof_cod,
                            "Опер_КР": "",
                            "Опер_КОИД": "", "Опер_документы": [],
                            "Опер_инстумент": [], "Опер_оснастка": [],
                            "Материалы": rez_spis_mat, "Переходы": []})
        return rez_spis_op

    def add_mat_into_rez_spis(self, rez_spis_mat, mat_cod, mat_naim, mat_edizm, mat_val, kolvo_summ, pki):
        SET_SHT_EDIZM = {'Штука',
                         'Шт',
                         'штУДАЛИТЬ',
                         'шт.штУДАЛИТЬ',
                         'штука',
                         'штштУДАЛИТЬ',
                         'шт',
                         }
        dict_Материалы = self.DICT_NOMEN[mat_cod]
        Материалы_Статья_калькуляции = 'Сырье'
        if dict_Материалы['Вид'] == 'Упаковочные материалы для складского хоз-ва 10.09':
            Материалы_Статья_калькуляции = 'Упаковка'
        ЕдиницаИзмерения = dict_Материалы['ЕдиницаИзмерения']
        if pki:
            if ЕдиницаИзмерения in SET_SHT_EDIZM:
                mat_val_ed = 1
            else:
                mat_val_ed = F.valm(mat_val)
        else:
            mat_val_ed = F.valm(mat_val)
        mat_val_ed_koeff = mat_val_ed * self.cr_mk_xml_koef_norm_mat

        rez_spis_mat.append({'Мат_код': mat_cod, "Мат_наименование": mat_naim,
                             "Мат_ед_изм": mat_edizm,
                             "Мат_норма": round(
                                 kolvo_summ * mat_val_ed_koeff, 6),
                             "Мат_норма_ед": round(mat_val_ed_koeff, 6),
                             'Мат_параметрика': dict(),
                             'Материалы_Статья_калькуляции': Материалы_Статья_калькуляции,
                             "Способы_получения_материала": 'Обеспечивать'
                             })
        return rez_spis_mat

    additional_mat_val = F.valm(new_mat.split('/')[0])

    rez_spis_op = []
    vid_izd = self.tkp_current_schema['вид_по_напр']
    dev_analisis = []
    if add_time:
        for name, min_per_kg in self.Data_plan.DICT_VID_PO_NAPR[vid_izd].items():
            t_sht_ed = 0

            if name in self.Data_plan.DICT_ETAPS_VID_NAME:
                if self.Data_plan.DICT_ETAPS_VID_NAME[name]['ДляЕРП'] == 0:
                    continue
                etap = self.Data_plan.DICT_ETAPS_VID_NAME[name]['name']
                prof_cod, rc_cod, podr_name, prof_name, oper_cod = prof_rc_cods(etap)

                t_sht_ed = min_per_kg * weight / kolvo_summ
                dev_analisis.append({
                    'rc_cod': rc_cod,
                    'min_per_kg': min_per_kg,
                    'weight': weight,
                    'kolvo_summ': kolvo_summ,
                    't_sht_ed': t_sht_ed,
                    'etap': etap
                })
                print(f'{rc_cod}:{t_sht_ed}')
                rez_spis_op = make_oper(rez_spis_op,etap,prof_cod, rc_cod, t_sht_ed, kolvo_summ,podr_name,prof_name,oper_cod,[])


    if erp_kod_new != '':

        if erp_kod_new not in self.DICT_NOMEN:
            CQT.msgbox(f'Код {erp_kod_new} отсутсвет в номенклатуре')
            return False
        naimen = self.DICT_NOMEN[erp_kod_new]['Наименование']
        ed_izm = self.DICT_NOMEN[erp_kod_new]['ЕдиницаИзмерения']

        rez_spis_mat = []
        rez_spis_mat = add_mat_into_rez_spis(self, rez_spis_mat, erp_kod_new, naimen, ed_izm, additional_mat_val,
                                             kolvo_summ, pki)
        prof_cod, rc_cod, podr_name, prof_name, oper_cod = prof_rc_cods(etap)
        t_sht_ed = 0
        rez_spis_op = make_oper(rez_spis_op, etap, prof_cod, rc_cod, t_sht_ed, kolvo_summ, podr_name, prof_name,
                                oper_cod, rez_spis_mat)

    rez_tmp = {'Номерпп': npp, 'Наименование': naim, 'Номенклатурный_номер': nn, 'Код_ERP': erp_kod_new,
               'Код ERP': erp_kod_new, 'Количество': kolvo_summ,
               'Количество_ед': kol_ed,
               'Уровень': level_c_dse, "Операции": rez_spis_op, 'Параметрика': dict(), 'Документы': [],
               'ПКИ': pki, 'Мат_кд': mat, 'Ссылка': ssil, 'Прим': prim,
               "dreva_kod": dreva_kod, "Способы_получения_материала": Способы_получения_материала}

    return rez_tmp
    CQT.msgboxg_get_table_ok_inf(self, 'Проверка', dev_analisis, load_summ=True)


@CQT.onerror
def dse_for_res(self, putf, kolvo_summ, npp, naim, nn, level_c_dse, pki, mat, ssil, prim, dreva_kod,
                Способы_получения_материала, kol_ed, erp_kod_new, new_mat, num_name_add_oper,
                pseudo_naim, pseudo_nn,
                koef_knot=1,
                koef_tolsh=1,
                koef_gabar=1,
                koef_mass=1,
                koef_svar=1,
                fl_okras=1,
                primech=None,
                list_msg=[],
                list_msg_okrash=[]):
    tkpa = False
    # if "tkp_current_schema" in self.__dict__ and self.tkp_current_schema is not None:
    #     if 'type_tkp' in self.tkp_current_schema and self.tkp_current_schema['type_tkp'] == 3:
    if self.tkp_current_schema.is_analogue:  # 09.04.25
        tkpa = True

    def add_mat_into_rez_spis(self, mat_cod, mat_naim, mat_edizm, mat_val, name_oper=None, oper_koef_svar=1,
                              oper_koef_gabar=1):

        fl_add = False
        if mat_cod in self.DICT_NOMEN:
            if name_oper == None:
                fl_add = True
            else:
                filtr = ''
                for item in self.DICT_FILTR_NOMEN:
                    if item['kod_oper'] == self.DICT_OP_NAME[name_oper]['kod'] \
                            and mat_cod == item['kod']:
                        filtr = item['filtr']
                        break
                if filtr == '' or filtr == 0:
                    fl_add = True

        if fl_add:
            dict_Материалы = self.DICT_NOMEN[mat_cod]
            Материалы_Статья_калькуляции = 'Сырье'
            if dict_Материалы['Вид'] == 'Упаковочные материалы для складского хоз-ва 10.09':
                Материалы_Статья_калькуляции = 'Упаковка'

            mat_val_ed = F.valm(mat_val)
            mat_val_ed_koeff = mat_val_ed * self.cr_mk_xml_koef_norm_mat * oper_koef_svar * oper_koef_gabar
            rez_spis_mat.append({'Мат_код': mat_cod, "Мат_наименование": mat_naim,
                                 "Мат_ед_изм": mat_edizm,
                                 "Мат_норма": round(
                                     kolvo_summ * mat_val_ed_koeff, 6),
                                 "Мат_норма_ед": round(mat_val_ed_koeff, 6),
                                 'Мат_параметрика': dict(),
                                 'Материалы_Статья_калькуляции': Материалы_Статья_калькуляции,
                                 "Способы_получения_материала": 'Обеспечивать'
                                 })
            list_msg.append(
                f"{nn} {naim} операция {oper['s_name']} {oper['name_ver']}, Мат {mat_cod} {mat_naim}:  было {round(mat_val_ed, 2)}  стало  {round(mat_val_ed_koeff, 2)}")
        else:
            list_msg.append(
                f"{nn} {naim} операция {oper['s_name']} {oper['name_ver']}, Мат {mat_cod} {mat_naim}:  не прошел фильтр")

    num_oper_replace_mat = ""
    additional_mat_val = 0
    if num_name_add_oper != "":
        num_oper_replace_mat = num_name_add_oper.split('$')[0]
        additional_mat_val = F.valm(new_mat.split('/')[0])

    rez_spis_op = []
    nk_rc_tk = 4
    nk_ur_tk = 20
    nk_op_tk = 2
    nk_mat_tk = 10
    nk_doc_tk = 15
    nk_textper = 0

    # sp_tk = F.open_file_c(putf, False, "|", pickl=True)
    tk_obj = Techkards(nn, self.db_dse, db_nomen=self.bd_nomen, fix_mat=True, DICT_OP_NAME=self.DICT_OP_NAME)
    try:
        tk_docs = tk_obj.sp_tk[10][nk_doc_tk].split('$')
    except Exception as e:
        CQT.msgbox(f'Что-то не так в тк {putf.split(F.sep())[-1]} проверь ее!')
        return
    # ====================================================UPDATE NORM TIME========================================
    print(f'\nПересчет норм начало {nn}')
    tk_obj._update_params_oper(self.DICT_OP_NAME)
    list_oper_names = [_ for _ in self.DICT_OP_NAME.keys() if self.DICT_OP_NAME[_]['auto_recalc_pred_tkp']]
    if primech != 'Комплексы':
        err, log = tk_obj.recalc_opers(DICT_OPERS=self.DICT_OP_NAME, list_opers_name=list_oper_names)
        if len(log):
            # CQT.msgbox(pprint.pformat(log))
            for item_log in log:
                list_msg.append(item_log.replace('\n', ' '))
            pass
        if err != None:
            CQT.msgbox(f'Ошибка ошибка пересчета норм времени. Нужно править теккарту {nn}\n\n  {err} ')
            return
        print(f'Пересчет норм конец \n\n')
    if self.tkp_current_schema.is_tkp:
        messages = tk_obj.recalc_materials()  # 24.11.25
        list_msg.extend(messages)
    # ==================================================================================================================

    fl_replace_analog_mat = True
    if num_name_add_oper != '':
        fl_replace_analog_mat = False
    for oper in tk_obj.tk['bodys'][0]['opers']:
        if oper['rab_centr'] not in self.DICT_RC:
            CQT.msgbox(f'В ТК {nn} {naim}, операция {oper["s_name"]}\n РЦ {oper["rab_centr"]} не опознан.')
            return
        kod_oper = oper['cod']

        if kod_oper == '':
            CQT.msgbox(f"Ошибка kod_oper {nn} {naim} операция {oper['s_name']} {oper['name_ver']}")
            return
        oper_koef_knot = 1
        if self.DICT_OP[kod_oper]['calc_analog_use_k_mat'] != 0:
            oper_koef_knot = copy.deepcopy(koef_knot)
        oper_koef_tolsh = 1
        if self.DICT_OP[kod_oper]['calc_analog_use_k_tolsh'] != 0:
            oper_koef_tolsh = copy.deepcopy(koef_tolsh)
        oper_koef_gabar = 1
        if self.DICT_OP[kod_oper]['calc_analog_use_k_gabar'] != 0:
            oper_koef_gabar = copy.deepcopy(koef_gabar)
        oper_koef_mass = 1
        if self.DICT_OP[kod_oper]['calc_analog_use_k_mass'] != 0:
            oper_koef_mass = copy.deepcopy(koef_mass)
        oper_koef_svar = 1
        if self.DICT_OP[kod_oper]['calc_analog_use_k_shva'] != 0:
            oper_koef_svar = copy.deepcopy(koef_svar)

        rez_spis_mat = []
        if self.list_vars_vo != []:
            # sp_tk[j] = CVO.update_parametrs(self, sp_tk, j, nn)
            CQT.msgbox(f'Расчет по параметрам не доработан')
            return
        # ====== add mats=============================:

        for mater in oper['materials']:
            fl_add = True
            if tkpa:
                if mater['cod'] in self.DICT_NOMEN:
                    if self.DICT_NOMEN[mater['cod']]['Вид'] in self.Data_plan.DICT_VID_NOMEN:
                        if self.Data_plan.DICT_VID_NOMEN[self.DICT_NOMEN[mater['cod']]['Вид']]['ЕстьПараметры'] == 1:
                            fl_add = False
            if fl_add:
                add_mat_into_rez_spis(self, mater['cod'], mater['naimen'], mater['ed_izm'], mater['norma'],
                                      oper['name_ver'], oper_koef_svar, oper_koef_gabar)
            else:
                list_msg.append(
                    f"{nn} {naim} операция {oper['s_name']} {oper['name_ver']}, Мат {mater['cod']} {mater['naimen']}: убран как основной из аналога")

        if fl_replace_analog_mat == False and num_oper_replace_mat == oper['s_name']:
            if erp_kod_new not in self.DICT_NOMEN:
                CQT.msgbox(f'Код {erp_kod_new} отсутсвет в номенклатуре')
                return
            naimen = self.DICT_NOMEN[erp_kod_new]['Наименование']
            ed_izm = self.DICT_NOMEN[erp_kod_new]['ЕдиницаИзмерения']
            fl_replace_analog_mat = True
            list_msg.append(
                f"{nn} {naim} операция {oper['s_name']} {oper['name_ver']}, Мат {erp_kod_new} {naimen}: добавлен как новый:")
            add_mat_into_rez_spis(self, erp_kod_new, naimen, ed_izm, additional_mat_val)

        # ====== add mats=============================end

        rez_spis_instr = []
        rez_spis_osn = []
        rez_spis_doc = oper['doc_card']
        rez_spis_doc = F.clear_free_items(rez_spis_doc)
        spis_per = [_['name_ver'] for _ in oper['perehs']]
        for pereh in oper['perehs']:
            for item in pereh['instrums']:
                rez_spis_instr.append(item)
            for item in pereh['prisposobs']:
                rez_spis_osn.append(item)
            for item in pereh['doc_card']:
                rez_spis_doc.append(item)

        if name_RC_by_number_c(self.SPIS_RC, oper['rab_centr']) == None:
            CQT.msgbox(f"{nn} {naim} операция {oper['s_name']} {oper['name_ver']} не найден РЦ")
        if kod_oper not in self.DICT_OP:
            CQT.msgbox(
                f"{nn} {naim} операция {oper['s_name']} {oper['name_ver']} не найден ""Этап"" в БД, обратиться к технологам.")
            etap = 'Неопознан'
        else:
            etap = self.DICT_RC[oper['rab_centr']]['etaps_name']
        #
        # if oper['name_ver'] not in self.DICT_ETAPI:
        #    CQT.msgbox(
        #        f"{nn} {naim} операция {oper['s_name']} {oper['name_ver']} не найден ""Этап"" в БД, обратиться к технологам.")
        #    etap = 'Неопознан'
        # else:
        #    #etap = self.DICT_ETAPI[oper['name_ver']]  15.01.2025 по замечанию МОренко
        #    if oper['profession'] not in self.DICT_PROFESSIONS:
        #        return CQT.msgbox(f"{nn} {naim} операция {oper['s_name']} код профессии: {oper['profession']} некорректный или устарел")
        #    etap = self.DICT_PROFESSIONS[oper['profession']]['этап']
        tpz = oper['t_pz']
        if primech == 'Комплексы':
            t_sht_ed = 0
            tpz = 0
            if self.tkp_current_schema.is_analogue:
                t_sht_ed = oper['t_sht'] * self.cr_mk_xml_koef_norm_mat  # 19.11.2025 по Задача № 100063161
                tpz = 0
        else:
            t_sht_ed = oper['t_sht'] * self.cr_mk_xml_koef_norm_time * \
                       oper_koef_mass * oper_koef_tolsh * oper_koef_gabar * oper_koef_knot * oper_koef_svar
        try:
            list_msg.append(
                f"{nn} {naim} операция {oper['s_name']} {oper['name_ver']}, t_sht:  было {oper['t_sht']}  стало  {round(t_sht_ed, 2)}")
        except:
            pass

        # 21.11.25 Учитывать галку окрашена в сборках
        print(f'  Окрашивание {kod_oper}  -   {fl_okras}')
        if fl_okras == 0 and primech != 'Комплексы':
            if self.DICT_OP[kod_oper]['okras_tkp_res'] == 1:
                # CQT.msgbox(
                #    f"{pseudo_nn}\nОперация {oper['s_name']} {oper['name_ver']} пропущена , т.к. окрашивание {fl_okras}")
                #
                list_msg_okrash.append({'НН': pseudo_nn, 'Операция': f'{oper['s_name']} {oper['name_ver']}',
                                        'Статус': 'пропущена', 'Причина': f'окрашивание {fl_okras}'})
                continue
        rez_spis_op.append({"Этап": etap,
                            "Опер_наименование": oper['name_ver'],
                            "Опер_код": kod_oper,
                            "Опер_вспомогательная": self.DICT_OP[kod_oper]['Вспомогат'],
                            "Опер_номер": oper['s_name'],
                            "Опер_РЦ_наименование": name_RC_by_number_c(self.SPIS_RC, oper['rab_centr']),
                            "Опер_РЦ_код": oper['rab_centr'],
                            'Опер_наименование_подразделения': self.DICT_RC[oper['rab_centr']]['Наим_ЕРП'],
                            "Опер_оборудование_наименование": oper['oborudovanie'],
                            "Опер_оборудование_код": code_of_mashine_by_name_c(self.SPIS_OB,
                                                                               oper['oborudovanie']),
                            "Опер_Тпз": round(tpz, 6),
                            "Опер_Тшт": round(t_sht_ed * kolvo_summ, 6),
                            "Опер_Тшт_ед": round(t_sht_ed, 6),
                            "Опер_профессия_наименование": ima_prof_by_code_c(self.SPIS_PROF,
                                                                              oper['profession']),
                            "Опер_профессия_код": oper['profession'],
                            "Опер_КР": oper['kr'],
                            "Опер_КОИД": oper['koid'], "Опер_документы": rez_spis_doc,
                            "Опер_инстумент": rez_spis_instr, "Опер_оснастка": rez_spis_osn,
                            "Материалы": rez_spis_mat, "Переходы": spis_per})

    rez_tmp = {'Номерпп': npp, 'Наименование': pseudo_naim, 'Номенклатурный_номер': pseudo_nn, 'Код_ERP': erp_kod_new,
               'Код ERP': erp_kod_new, 'Количество': kolvo_summ,
               'Количество_ед': kol_ed,
               'Уровень': level_c_dse, "Операции": rez_spis_op, 'Параметрика': dict(), 'Документы': tk_docs,
               'ПКИ': pki, 'Мат_кд': mat, 'Ссылка': ssil, 'Прим': prim,
               "dreva_kod": dreva_kod, "Способы_получения_материала": Способы_получения_материала}
    return rez_tmp


@CQT.onerror
def resursnaya_from_mk(self, nom_mk):
    return load_res(int(nom_mk), self.db_resxml, self=self, from_xml=True)


@CQT.onerror
def save_xml(self):
    if self.ui.tabWidget.tabText(self.ui.tabWidget.currentIndex()) != 'Маршрутные карты':
        CQT.msgbox('Не выбрана вкладка Маршрутные карты')
        return
    nk_pnomer = CQT.num_col_by_name_c(self.ui.table_spis_MK, 'Пномер')
    nk_nomenk = CQT.num_col_by_name_c(self.ui.table_spis_MK, 'Номенклатура')
    nk_kolich = CQT.num_col_by_name_c(self.ui.table_spis_MK, 'Количество')
    nk_sort_c = CQT.num_col_by_name_c(self.ui.table_spis_MK, 'Вид')
    nom_mk = self.ui.table_spis_MK.item(self.ui.table_spis_MK.currentRow(), nk_pnomer).text()

    path = CQT.f_dialog_save(self, 'Файл', tmp_dir(), '*.xml')
    if path == '.':
        return
    if nom_mk == None:
        CQT.msgbox(f'Номер мк не указан')
    query = f'''SELECT "data", "Head" FROM xml 
        WHERE "Номер_мк" = {int(nom_mk)};'''
    rez_xml = CSQ.custom_request_c(self.db_resxml, query)
    xml = rez_xml[-1][0]
    F.save_file(path, F.convert_binary_to_data(xml))
    F.open_dir_c(F.sep().join(path.split(F.sep())[:-1]))


def align_tree_code_c(self, spis_xml):
    level_c_dse = 0
    npp_ur = 1
    max_ur = 0
    for i in range(len(spis_xml)):
        ur = spis_xml[i]['level_c']
        if ur > max_ur:
            max_ur = ur
    shema = [0 for _ in range(max_ur + 2)]
    for i in range(len(spis_xml)):
        shema[spis_xml[i]['level_c']] += 1
        for j in range(spis_xml[i]['level_c'] + 1, len(shema)):
            shema[j] = 0
        spis_xml[i]['dreva_kod'] = copy.deepcopy(shema)
    for i in range(len(spis_xml)):
        text = [str(_) for _ in spis_xml[i]['dreva_kod']]
        spis_xml[i]['dreva_kod'] = '.'.join(text[:-1])
    return spis_xml


def align_tree_code_handly_c(self, spis_dse):
    level_c_dse = 0
    npp_ur = 1
    max_ur = 0
    nk_level_c = F.num_col_by_name_in_hat_c(spis_dse, 'Уровень')
    nk_dreva_kod = F.num_col_by_name_in_hat_c(spis_dse, 'dreva_kod')
    if nk_dreva_kod == None:
        nk_dreva_kod = 18
    for i in range(1, len(spis_dse)):
        spis_dse[i][nk_level_c] = int(spis_dse[i][nk_level_c])
        ur = spis_dse[i][nk_level_c]
        if ur > max_ur:
            max_ur = ur
    shema = [0 for _ in range(max_ur + 2)]
    for i in range(1, len(spis_dse)):
        shema[spis_dse[i][nk_level_c]] += 1
        shema[spis_dse[i][nk_level_c] + 1] = 0
        spis_dse[i][nk_dreva_kod] = copy.deepcopy(shema)
    for i in range(1, len(spis_dse)):
        text = [str(_) for _ in spis_dse[i][nk_dreva_kod]]
        spis_dse[i][nk_dreva_kod] = '.'.join(text[:-1])
    return spis_dse


def add_to_res_detail_counts(res):
    def count_by_struct(res, j):
        koef = 1
        koef_ur = int(res[j]['Уровень'])
        for k in range(j - 1, -1, -1):
            ur_tmp = int(res[k]['Уровень'])
            if ur_tmp < koef_ur:
                koef *= int(res[k]['Количество_ед'])
                koef_ur = ur_tmp
            if koef_ur == 0:
                break
        return koef * res[j]['Количество_ед']

    def count_all(res, j):
        nn = res[j]['Номенклатурный_номер']
        naim = res[j]['Наименование']
        count_entrys = 0
        for j, dse in enumerate(res):
            if dse['Номенклатурный_номер'] == nn and dse['Наименование'] == naim:
                count_entrys += count_by_struct(res, j)
        return count_entrys

    COUNT_DICT_TEMPL = {
        'кол_во_заказ_в_сборку': 0,
        'кол_во_заказ_по_структуре': 0,
        'кол_во_заказ_все_вхождения': 0,
        'кол_во_1_изд_в_сборку': 0,
        'кол_во_1_изд_по_структуре': 0,
        'кол_во_1_изд_все_вхождения': 0,
        'кол_во_сегментов': 0
    }

    if len(res) < 1:
        return res
    if 'Количество_ед' in res[0]:
        count_izd = res[0]['Количество'] / res[0]['Количество_ед']
    else:
        count_izd = res[0]['Количество']

    for dse_i, dse in enumerate(res):
        if 'Количество_ед' not in dse:
            res[dse_i]['Количество_ед'] = res[dse_i]['Количество'] / count_izd
        for oper_i, oper in enumerate(res[dse_i]['Операции']):
            if 'Опер_РЦ_наименовние' in oper and 'Опер_РЦ_наименование' not in oper:
                res[dse_i]['Операции'][oper_i]['Опер_РЦ_наименование'] = res[dse_i]['Операции'][oper_i][
                    'Опер_РЦ_наименовние']
            if 'Опер_наименовние' in oper and 'Опер_наименование' not in oper:
                res[dse_i]['Операции'][oper_i]['Опер_наименование'] = res[dse_i]['Операции'][oper_i]['Опер_наименовние']
            if 'Опер_оборудование_наименовние' in oper and 'Опер_оборудование_наименование' not in oper:
                res[dse_i]['Операции'][oper_i]['Опер_оборудование_наименование'] = res[dse_i]['Операции'][oper_i][
                    'Опер_оборудование_наименовние']

    for dse_i, dse in enumerate(res):
        if 'кол_во_инф' in dse:
            continue

        count_segm = 1
        tmp_dict_count = copy.deepcopy(COUNT_DICT_TEMPL)
        tmp_dict_count['кол_во_1_изд_в_сборку'] = dse['Количество_ед']
        tmp_dict_count['кол_во_1_изд_по_структуре'] = count_by_struct(res, dse_i)
        tmp_dict_count['кол_во_1_изд_все_вхождения'] = count_all(res, dse_i)
        tmp_dict_count['кол_во_заказ_в_сборку'] = tmp_dict_count['кол_во_1_изд_в_сборку'] * count_izd
        tmp_dict_count['кол_во_заказ_по_структуре'] = tmp_dict_count['кол_во_1_изд_по_структуре'] * count_izd
        tmp_dict_count['кол_во_заказ_все_вхождения'] = tmp_dict_count['кол_во_1_изд_все_вхождения'] * count_izd
        for oper in dse['Операции']:
            for perehod in oper['Переходы']:
                count_segm = segment_count(perehod, 1)
                break
            break
        tmp_dict_count['кол_во_сегментов'] = count_segm
        res[dse_i]['кол_во_инф'] = tmp_dict_count
    return res


def fix_mastered_count(res: list, s_num_mk: int, list_nars: list[dict] = None):
    db_nar = CFG.Config.project.db_naryad

    def clc_count_fio():
        count = 0
        if item['ФИО'] != '':
            count += 1
        if item['ФИО2'] != '':
            count += 1
        return count

    def clc_count_ftime():
        count = 0
        if item['Фвремя'] != '':
            count += 1
        if item['Фвремя2'] != '':
            count += 1
        return count

    if list_nars is None:
        list_nars = CSQ.custom_request_c(db_nar, f"""SELECT "ФИО", "ФИО2", "Фвремя", "Фвремя2", 
       "ДСЕ_ID", "Операции", "Опер_колво"
            FROM naryad WHERE "Номер_мк" = {s_num_mk} and "Внеплан" = {CFG.Config.place.КодыНарядов.Плановая};""",
                                         rez_dict=True)  # 05.09.25
    dict_cr = dict()
    dict_zav = dict()
    for item in list_nars:  # создан

        fl_zav = False
        count_fio = clc_count_fio()
        if count_fio:  # распределен
            if count_fio == clc_count_ftime():  # завершен
                fl_zav = True
        if item['ДСЕ_ID'] == '':
            continue
        list_ids = item['ДСЕ_ID'].split('|')
        list_counts = item['Опер_колво'].split('|')
        list_opers = [_.split('$')[0] for _ in item['Операции'].split('|')]

        for i, id in enumerate(list_ids):
            count = int(list_counts[i])
            id = int(id)
            oper_num = list_opers[i]
            if id not in dict_cr:
                dict_cr[id] = dict()
            if oper_num not in dict_cr[id]:
                dict_cr[id][oper_num] = 0

            dict_cr[id][oper_num] += count

            if fl_zav:
                if id not in dict_zav:
                    dict_zav[id] = dict()
                if oper_num not in dict_zav[id]:
                    dict_zav[id][oper_num] = 0

                dict_zav[id][oper_num] += count

    for dse in res:
        id = dse['Номерпп']
        for oper in dse['Операции']:
            oper_num = oper['Опер_номер']
            oper['Освоено,шт.'] = 0
            oper['Закрыто,шт.'] = 0
            if id in dict_cr:
                if oper_num in dict_cr[id]:
                    oper['Освоено,шт.'] = dict_cr[id][oper_num]
            if id in dict_zav:
                if oper_num in dict_zav[id]:
                    oper['Закрыто,шт.'] = dict_zav[id][oper_num]
    return res

def _update_name_rc_and_etaps(res, dict_etaps: dict = None):
    db_users = CFG.Config.project.db_users
    db_naryad = CFG.Config.project.db_naryad
    poki = CFG.Config.place.poki
    if dict_etaps is None:
        etaps = CSQ.custom_request_c(db_users,
                                     f"""SELECT etaps.name as etaps_name, rab_c."Код" , rab_c."Имя" FROM rab_c 
                INNER JOIN etaps ON 
                etaps.s_num = rab_c.etaps_num 
                WHERE rab_c.poki = {poki}""",
                                     attach_dbs=db_naryad, rez_dict=True)
        dict_etaps = F.deploy_dict_c(etaps, 'Код')

    for dse_i, dse in enumerate(res):
        for oper_i, oper in enumerate(res[dse_i]['Операции']):
            rc = oper['Опер_РЦ_код']
            if rc in dict_etaps:
                oper['Этап'] = dict_etaps[rc]['etaps_name']
                oper['Опер_РЦ_наименование'] = dict_etaps[rc]['Имя']
    return res


def load_res(nom_mk: int, conn='', cur='', db_resxml='', self=None,
             from_xml=False, tkp=False, db_users=None, poki=None, db_naryad=None,
             list_nars: list[dict] = None,
             dict_etaps: dict = None)->list[dict]:

    if db_users is None:
        db_users = CFG.Config.project.db_users
    if poki is None:
        poki = CFG.Config.place.poki
    if db_naryad is None:
        db_naryad = CFG.Config.project.db_naryad
    if db_resxml == '':
        db_resxml = CFG.Config.project.db_resxml
    # query = f'''SELECT data FROM res WHERE Номер_мк == {nom_mk}'''
    # res = CSQ.custom_request_c(db_resxml, query, conn=conn, cur = cur)
    if self == None:
        from_xml = False
    
    if dict_etaps is None:
        if DPACKS.DATA_RS_PACK is not None:
            dict_etaps = DPACKS.DATA_RS_PACK.DICT_ETAPS_RC_BY_CODE
    
    
    def fix_old_custom_res(rez_spis):

        for i in range(len(rez_spis)):
            if rez_spis[i]['ПКИ'] == '':
                rez_spis[i]['ПКИ'] = '0'
            for j, oper in enumerate(rez_spis[i]['Операции']):
                if "Опер_РЦ_код" not in oper:
                    CQT.msgbox(f'в ресурсной отсутвует "Опер_РЦ_код"')
                    rez_spis[i]['Операции'][j]['Опер_наименование_подразделения'] = 'err'
                    continue
                rc_kod = oper["Опер_РЦ_код"]
                if rc_kod not in self.DICT_RC:
                    CQT.msgbox(f'в бд отсутвует {rc_kod}')
                    rez_spis[i]['Операции'][j]['Опер_наименование_подразделения'] = 'err'
                    continue
                podr = self.DICT_RC[rc_kod]['Наим_ЕРП']
                rez_spis[i]['Операции'][j]['Опер_наименование_подразделения'] = podr

        return rez_spis

    if nom_mk == None:
        CQT.msgbox(f'Номер мк не указан')
    if tkp and not isinstance(nom_mk, list):  # 30.05.2025 Ошибка при вызове для predv_res
        if self == '':
            raise Exception('Val err self')
        rez_xml = CSQ.custom_request_c(db_resxml,
                                       f"""SELECT data 
                                       FROM predv_res WHERE "Пномер" = {int(nom_mk)};"""
                                       )
        rez_spis = F.from_binary_pickle(rez_xml[1][0])

        rez_spis = fix_old_custom_res(rez_spis)

    else:
        if from_xml:
            query = f'''SELECT data, "Head" FROM xml 
                WHERE "Номер_мк" = {int(nom_mk)}
                            '''
            rez_xml = CSQ.custom_request_c(db_resxml, query)
            xml = rez_xml[-1][0]
            xml_head = rez_xml[-1][1]
            if xml == '':
                from_xml = False

        if not from_xml:
            if isinstance(nom_mk, list):
                rez_spis = F.from_binary_pickle(nom_mk[1][0])
            else:
                bin_data = CSQ.custom_request_c(db_resxml,
                                                f"""SELECT data FROM res 
                                                WHERE "Номер_мк" = {int(nom_mk)}""",
                                                rez_dict=True,
                                                one=True)
                if isinstance(bin_data, dict) and len(bin_data) == 0:
                    CQT.msgbox(f'МК №{nom_mk} не содержит данных, необходимо ее исправить или удалить. Не учтена')
                    return []
                rez_spis = F.from_binary_pickle(bin_data
                                                ['data'])
            if self:
                rez_spis = fix_old_custom_res(rez_spis)
        else:
            query = f'''SELECT "Количество" FROM mk
                    WHERE "Пномер" = {int(nom_mk)}
                                '''
            kol_vo_izdeliy = CSQ.custom_request_c(db_naryad, query)[-1][0]
            spis_xml = podgotovka_xml(self, XML.spisok_iz_xml(str_f=xml), xml_head, correct_code_erp_tbl=True)
            if not spis_xml:
                return
            rez_spis = resource_from_xml_c(self, spis_xml, kol_vo_izdeliy, nom_mk)

    res = add_to_res_detail_counts(rez_spis)
    

    
    res = _update_name_rc_and_etaps(res, dict_etaps=dict_etaps)
    if isinstance(nom_mk, list):
        s_nom_mk = nom_mk[0]
    else:
        s_nom_mk = nom_mk
    if not tkp:  # 30.05.2025 Ошибка при вызове для predv_res
        res = fix_mastered_count(res, int(s_nom_mk),
                                 list_nars=list_nars)  # починка количества освоенных дсе(создан наряд в Sozdanie -> create_naryd(self, *args):)
    return res


def save_res(db, nom_mk, res, conn='', cur=''):
    # CSQ.update_bd_sql(db, 'res', {'data': F.to_binary_pickle(res)},
    #                  {'Номер_мк': int(nom_mk)},conn=conn, cur = cur)
    blob1 = F.to_binary_pickle(res)
    blob = CSQ.for_blob(blob1)
    print(blob == blob1)
    CSQ.custom_request_c(db, f'''UPDATE res SET data = ? WHERE "Номер_мк" = ?;''', list_of_lists_c=[blob1, int(nom_mk)])


def load_order_outsourcing_c(self, tbl_nar, tbl_viev):
    tbl = tbl_nar
    tblv = tbl_viev
    if tbl.currentRow() == -1:
        CQT.msgbox('Не выбран наряд')
        return
    nk_nom_nar = CQT.num_col_by_name_c(tbl, 'Пномер')
    nom_nar = tbl.item(tbl.currentRow(), nk_nom_nar).text()
    nk_nom_mk = CQT.num_col_by_name_c(tbl, 'Номер_мк')
    nom_nom_mk = tbl.item(tbl.currentRow(), nk_nom_mk).text()
    nk_primech = CQT.num_col_by_name_c(tbl, 'Примечание')
    primech = tbl.item(tbl.currentRow(), nk_primech).text()
    data = F.now("%d.%m.%Y %H:%M")
    custom_request_c = f'''SELECT "Номенклатура","Номер_заказа" FROM mk WHERE "Пномер" = {int(nom_nom_mk)}'''
    query = CSQ.custom_request_c(CFG.Config.project.db_naryad, custom_request_c)
    poz = query[-1][0]
    py = query[-1][1]
    rez = [['№ документа', '', 'Дата(дд.мм.гггг)', 'ВЕДОМОСТЬ АУТСОРСИНГ', f'№{nom_nar}', 'Заказ', "", ""],
           [nom_nar, '', data, poz, '', py, "", ""],
           ['Составил', 'ФИО', '', '', '', 'К маршрутной карте', "", ""],
           [job_post_by_empl_c(self.glob_login), name_by_empl_c(self.glob_login), '', '', '', nom_nom_mk, "", ""],
           ['№', 'Обозначение ДСЕ', 'Операция/Вид', 'Количество', 'Отметки', 'Норма времени, мин./код', "КД", "ТД"]
           ]
    spis = CQT.list_from_wtabl_c(tblv, hat_c=True)
    nk_kol = F.num_col_by_name_in_hat_c(spis, 'Количество')
    nk_dse = F.num_col_by_name_in_hat_c(spis, 'ДСЕ')
    nk_mar = F.num_col_by_name_in_hat_c(spis, 'Маршрут')
    nk_oper = F.num_col_by_name_in_hat_c(spis, 'Операция')
    nk_vrem = F.num_col_by_name_in_hat_c(spis, 'Время')
    nk_kd = F.num_col_by_name_in_hat_c(spis, 'КД')
    nk_td = F.num_col_by_name_in_hat_c(spis, 'ТД')
    schet = 0
    for i in range(1, len(spis)):
        if '->' in spis[i][nk_mar]:
            schet += 1
            rez.append([schet, spis[i][nk_dse], spis[i][nk_oper], spis[i][nk_kol], '', spis[i][nk_vrem], spis[i][nk_kd],
                        spis[i][nk_td]])
        else:
            rez.append(["", spis[i][nk_dse], spis[i][nk_oper], spis[i][nk_kol], '', spis[i][nk_mar], "", ""])
    rez.append(["-----", "-----", '------', "-----", "-----", "-----", "-----", "-----"])
    rez.append(['Примечание:', primech, '', "", "", "", "", ""])
    rez.append(["-----", "-----", '------', "-----", "-----", "-----", "-----", "-----"])
    rez.append(["Специалист   ", '_____', 'Сдал', '_____', "", "", "", ""])
    rez.append(["             ", '_____', 'Принял', '_____', "", "", "", ""])
    put = tmp_dir() + F.sep() + 'dir_kompl_ved.txt'
    if F.existence_file_c(put) == False:
        F.save_file(put, [[F.put_po_umolch()]])
    dir = F.load_file(put)
    dir_user = CQT.getDirectory(self, dir)
    if dir_user == ['.']:
        return
    else:
        F.save_file(put, [[dir_user]])
    rez = CEX.zap_spis(rez, dir_user, f'{nom_nar}_Ведомость_аутсорсинг.xlsx', '1', 0, 0, orient_g_v='g')
    if rez == False:
        CQT.msgbox('Файл_занят')
        return
    F.open_dir_c(dir_user)


def list_emploee_full_with_del(bd_users, org_name: str = None):
    org_fix = ''
    if org_name:
        org_fix = f''' WHERE "Компания" = '{org_name}' OR "Компания" = '' '''
    query = f"""SELECT * FROM employee WHERE "Пномер" IN( SELECT "Пномер" FROM (SELECT
    	MAX("Пномер") as "Пномер",
    	"ФИО"
    FROM
    	employee
    {org_fix}	
    GROUP BY
    	"ФИО"
    HAVING COUNT(*) >= 1 )) order by "ФИО";"""
    list_emploee_with_del = CSQ.custom_request_c(bd_users, query, rez_dict=True, lazy_method_hours=0.01)
    return list_emploee_with_del


def dict_emploee(bd_users, conn='')->dict:
    query = f"""SELECT * FROM employee WHERE "Статус" != 'Увольнение' AND "Должность" not in ('-','+','') """
    DICT_EMPLOEE = dict()
    list_emploee = CSQ.custom_request_c(bd_users, query, rez_dict=True, conn=conn)
    if not list_emploee:
        return DICT_EMPLOEE
    for emploee in list_emploee:
        DICT_EMPLOEE[emploee['ФИО']] = emploee['Должность']
    return DICT_EMPLOEE


def dict_emploee_full(bd_users, conn='', self=None, org_name: str = None):
    list_emploee_with_del = list_emploee_full_with_del(bd_users, org_name=org_name)
    list_emploee = [_ for _ in list_emploee_with_del if _['Статус'] != 'Увольнение']
    if list_emploee == False:
        return False
    if self:
        self.DICT_EMPLOEE_FULL = F.deploy_dict_c(list_emploee, 'ФИО')
        self.DICT_EMPLOEE_FULL_BY_SNUM = F.deploy_dict_c(list_emploee_with_del, 'Пномер')
        self.DICT_EMPLOEE_FULL_WITH_DEL = F.deploy_dict_c(list_emploee_with_del, 'ФИО')
        self.DICT_EMPLOEE_FULL_WITH_DEL_ref = F.deploy_dict_c(list_emploee_with_del, 'ID_ФизЛица')
    return F.deploy_dict_c(list_emploee, 'ФИО')
    'Ларионов Артур Сергеевич' in self.DICT_EMPLOEE_FULL_WITH_DEL


def dict_emploee_full_with_del(bd_users, conn='', deploy_column_name: str = 'ФИО'):
    list_emploee = list_emploee_full_with_del(bd_users)
    if list_emploee == False:
        return False
    return F.deploy_dict_c(list_emploee, deploy_column_name)


def agregate_m_cld():
    db_kplan = CFG.Config.project.db_kplan
    list_tables = CSQ.get_list_of_tables_c(db_kplan)
    idxr_date = 0
    idxr_hday = 1
    idxr_wday = 2
    idxc_podr = 1
    idxc_start_dates = 3
    idxr_start_podrs = 2

    kplan_max_mosh: dict[datetime.datetime, Month_cld_day] = dict()

    for tbl in list_tables:
        if not F.is_date(tbl, "m_cld_%Y_%m_%d"):
            continue

        data = CSQ.custom_request_c(
            db_kplan,
            f"SELECT * FROM {tbl}",
            rez_dict=False
        )

        if not data or len(data) <= idxr_start_podrs:
            continue

        header = data[idxr_date]

        for col_idx in range(idxc_start_dates, len(header)):
            col_name = header[col_idx]

            if not F.is_date(col_name, "d_%Y_%m_%d"):
                continue

            date_key = F.strtodate(col_name, "d_%Y_%m_%d")

            dict_day_o = Month_cld_day(data[idxr_hday][col_idx], data[idxr_wday][col_idx], date_key)

            for row in data[idxr_start_podrs:]:
                dict_day_o.add_podr(row[idxc_podr], row[col_idx])

            kplan_max_mosh[date_key] = dict_day_o
    save_tmp_stukt_db(kplan_max_mosh, 'kplan_max_mosh')


def DICT_CLD_KPLAN(bd_kplan) -> dict[datetime.datetime, Month_cld_day]:
    # agregate_m_cld()
    data = load_tmp_stukt_db('kplan_max_mosh', None)
    if data is None:
        raise ValueError(f'DICT_CLD_KPLAN err load')
    return data

class CalendarMngr():
    def __init__(self,dict_cldr:dict[datetime.datetime, Month_cld_day]):
        self._dict_cldr:dict[datetime.datetime, Month_cld_day] = dict_cldr

    def get_delta_days(self,date1:datetime.datetime,date2:datetime.datetime,work_days:bool)->list[Month_cld_day]:
        days = [v for k,v in self._dict_cldr.items() if date1 <= k <= date2]
        if work_days:
            return  [_ for _ in days if not _.is_holyday]
        return days

    def get_month_template(self,date:datetime.datetime)->dict[dict]:
        rezult = dict()
        start = date.replace(day=1)
        end = F.add_months(start,1)
        for date_key,dict_day_o in  self._dict_cldr.items():
            if date_key >= start and date_key < end:
                rezult[date_key] = {'_dict_day_o':dict_day_o}
        return rezult



def DICT_PLACES(self, bd_users):
    query = f"""SELECT * FROM places_capacity"""

    PLACES = CSQ.custom_request_c(bd_users, query, rez_dict=True)
    if PLACES == False:
        return False
    self.DICT_PLACES = F.deploy_dict_c(PLACES, 'adress')
    return


def dict_projects(self, file):
    spis = F.open_file_c(file, False, '|', False, False)
    rez = []
    tmp_list = []
    tmp_row = spis[0]
    tmp_row.insert(0, f'{spis[0][0]}${spis[0][1]}')
    tmp_row.pop(2)
    tmp_row.pop(1)
    tmp_list.append(tmp_row)
    for i in range(10, len(spis)):
        if len(spis[i]) >= 21:
            if spis[i][3] == 'к производству' or spis[i][3] == 'подготовка':
                tmp_row = spis[i]
                tmp_row.insert(0, f'{spis[i][0]}${spis[i][1]}')
                tmp_row.pop(2)
                tmp_row.pop(1)
                tmp_list.append(tmp_row)
    self.DICT_PROJECTS = F.list_to_dict(tmp_list, tmp_list[0][0])


def dict_emploee_rc(self, conn_inp=''):
    if conn_inp == '':
        conn, cur = CSQ.connect_bd(F.bdcfg("BD_users"))
    else:
        conn = conn_inp
    custom_request_c = '''
    SELECT rab_mesta."Код_РЦ", 
    s1."ФИО"  || ' ' || s1."Должность" as "ФИО_1см",
      s2."ФИО" || ' ' || s2."Должность" as "ФИО_2см", 
      s3."ФИО" || ' ' || s3."Должность" as "ФИО_3см", 
      rab_mesta."Пномер", 
      rab_mesta."Прозвище" 
       FROM rab_mesta
       INNER JOIN employee s1 ON s1."Пномер" = "rab_mesta"."ФИО_1"
       INNER JOIN employee s2 ON s2."Пномер" = "rab_mesta"."ФИО_2"
     INNER JOIN employee s3 ON s3."Пномер" = "rab_mesta"."ФИО_3"
    '''

    # custom_request_c2 = '''SELECT * FROM user_rc'''
    # rez2 = CSQ.custom_request_c(F.bdcfg("BD_users"), custom_request_c2,conn=conn)
    # if rez2 == False:
    #    return False
    self.DICT_EMPLOEE_RC = dict()
    self.DICT_EMPLOEE_RM = dict()
    try:
        rez = CSQ.custom_request_c(F.bdcfg("BD_users"), custom_request_c, conn=conn)
        self.DICT_RC_FULL = F.list_of_lists_to_dict_of_dicts(rez, 'Пномер')
        if rez == False:
            return False
        for i in range(1, len(rez)):
            if rez[i][1] not in self.DICT_EMPLOEE_RC:
                self.DICT_EMPLOEE_RC[rez[i][1]] = rez[i][0]
            if rez[i][2] not in self.DICT_EMPLOEE_RC:
                self.DICT_EMPLOEE_RC[rez[i][2]] = rez[i][0]
            if rez[i][3] not in self.DICT_EMPLOEE_RC:
                self.DICT_EMPLOEE_RC[rez[i][3]] = rez[i][0]

            if rez[i][1] not in self.DICT_EMPLOEE_RM:
                self.DICT_EMPLOEE_RM[rez[i][1]] = {'Пномер': rez[i][4], 'Прозвище': rez[i][5], 'Смена': 1}
            if rez[i][2] not in self.DICT_EMPLOEE_RM:
                self.DICT_EMPLOEE_RM[rez[i][2]] = {'Пномер': rez[i][4], 'Прозвище': rez[i][5], 'Смена': 2}
            if rez[i][3] not in self.DICT_EMPLOEE_RM:
                self.DICT_EMPLOEE_RM[rez[i][3]] = {'Пномер': rez[i][4], 'Прозвище': rez[i][5], 'Смена': 3}
        # for i in range(1, len(rez2)):
        #    if rez2[i][0] not in self.DICT_EMPLOEE_RC:
        #        self.DICT_EMPLOEE_RC[rez2[i][0]] = rez2[i][1]
    except:
        pass
    if conn_inp == '':
        CSQ.close_bd(conn, cur)
    # for key in self.DICT_EMPLOEE_RC.keys():
    #    if self.DICT_EMPLOEE_RC[key][:4] == '0103':
    #        print(key)
    return


def load_ved_komplekt(self, tbl_nar, tbl_viev):
    tbl = tbl_nar
    tblv = tbl_viev
    if tbl.currentRow() == -1:
        CQT.msgbox('Не выбран наряд')
        return
    nk_nom_nar = CQT.num_col_by_name_c(tbl, 'Пномер')
    nom_nar = tbl.item(tbl.currentRow(), nk_nom_nar).text()
    nk_nom_mk = CQT.num_col_by_name_c(tbl, 'Номер_мк')
    nom_nom_mk = tbl.item(tbl.currentRow(), nk_nom_mk).text()
    data = F.now("%d.%m.%Y %H:%M")
    custom_request_c = f'''SELECT "Номенклатура","Номер_заказа" FROM mk WHERE "Пномер" = {int(nom_nom_mk)}'''
    query = CSQ.custom_request_c(CFG.Config.project.db_naryad, custom_request_c)
    poz = query[-1][0]
    py = query[-1][1]
    rez = [['№ документа', '', 'Дата(дд.мм.гггг)', 'ВЕДОМОСТЬ КОМПЛЕКТАЦИИ НАРЯДА', f'№{nom_nar}', 'Заказ'],
           [nom_nar, '', data, poz, '', py],
           ['Составил', 'ФИО', '', '', '', 'К маршрутной карте'],
           [job_post_by_empl_c(self.glob_login), name_by_empl_c(self.glob_login), '', '', '', nom_nom_mk],
           ['№', 'Обозначение ДСЕ', 'Операция/Вид', 'Количество', 'Отметки', 'Маршрут/Код']
           ]
    spis = CQT.list_from_wtabl_c(tblv, hat_c=True)
    nk_kol = F.num_col_by_name_in_hat_c(spis, 'Количество')
    nk_dse = F.num_col_by_name_in_hat_c(spis, 'ДСЕ')
    nk_mar = F.num_col_by_name_in_hat_c(spis, 'Маршрут')
    nk_oper = F.num_col_by_name_in_hat_c(spis, 'Операция')
    schet = 0
    for i in range(1, len(spis)):
        if '->' in spis[i][nk_mar]:
            schet += 1
            rez.append([schet, spis[i][nk_dse], spis[i][nk_oper], spis[i][nk_kol], '', spis[i][nk_mar]])
        else:
            rez.append(["", spis[i][nk_dse], spis[i][nk_oper], spis[i][nk_kol], '', spis[i][nk_mar]])
    rez.append(["---", "-----", '------', "-----", "----", "-----"])
    rez.append(["Комплектовщик", '_____', 'Сдал', '_____', "", ""])
    rez.append(["             ", '_____', 'Принял', '_____', "", ""])
    put = tmp_dir() + F.sep() + 'dir_kompl_ved.txt'
    if F.existence_file_c(put) == False:
        F.save_file(put, [[F.put_po_umolch()]])
    dir = F.load_file(put)
    dir_user = CQT.getDirectory(self, dir)
    if dir_user == ['.']:
        return
    else:
        F.save_file(put, [[dir_user]])
    rez = CEX.zap_spis(rez, dir_user, f'{nom_nar}_Ведомость_комплектации.xlsx', '1', 0, 0, orient_g_v='g')
    if rez == False:
        CQT.msgbox('Файл_занят')
        return
    F.open_dir_c(dir_user)


def load_tmp_folder(self, name_txt_file_without_rashir):
    put = tmp_dir() + F.sep() + name_txt_file_without_rashir + '.txt'
    if F.existence_file_c(put) == False:
        F.save_file(put, [[F.put_po_umolch()]])
    dir = F.load_file(put)
    dir_user = CQT.getDirectory(self, dir)
    if dir_user == ['.'] or dir_user == '.':
        return
    else:
        F.save_file(put, [[dir_user]])
    return dir_user


@CQT.onerror
def send_info_mk_b24(self, msg, id):
    conn = CB24.B24Sender()
    if not conn.send_msg_by_chat_id(id, msg):
        CQT.msgbox(f'Ошибка отправки запроса в Б24')


def b24_notation_user_fio(str_fio: str = F.user_full_namre()):
    str_fio_rez = str_fio
    wet_req_text = f"""ВЫБРАТЬ ПЕРВЫЕ 1  Пользователи.ПБ24_id_bitrix КАК ПБ24_id_bitrix
                                    ИЗ
                                        Справочник.Пользователи КАК Пользователи
                                    ГДЕ
                                        (Пользователи.Наименование = "{str_fio}"
                                        ИЛИ Пользователи.ФизическоеЛицо.ФИО = "{str_fio}")
                                    УПОРЯДОЧИТЬ ПО
                                        ПБ24_id_bitrix УБЫВ
                                        ;"""
    key, data_rez = APIERP.get_wet_request(wet_req_text)
    if key != 200:
        print(f'b24_notation_user_fio Ошибка получения данных код ({key}) из ERP')
    else:
        if data_rez['data']:
            id_user = data_rez['data'][0]['ПБ24_id_bitrix']
            str_fio_rez = f"[USER={id_user}]{str_fio}[/USER]"
    return str_fio_rez


@CQT.onerror
def send_info_mk_b24_by_action(msg, action: str, form_dict: dict = None, msg_bold: bool = False,
                               basement_msg: str = None, poki: int | None = None):
    sender = CB24.B24Sender()
    if not sender.send_msg_by_action(action, msg, form_dict=form_dict, msg_bold=msg_bold,
                                     basement_msg=basement_msg, poki=poki):
        CQT.msgbox(f'Ошибка отправки запроса в Б24')


@CQT.onerror
def send_tbl_b24_by_action(title, action: str, tbl: list[dict], chat_id: str | None = None, poki: int | None = None):
    sender = CB24.B24Sender()
    if not sender.send_msg_table_by_action(action, title, tbl, chat_id, poki=poki):
        CQT.msgbox(f'Ошибка отправки запроса в Б24')


def load_peresilniy(self, tbl_nar, tbl_viev):
    debug_mode = False
    if self.superuser:
        debug_mode = True

    def register_peresil(self, num: int, num_nar: int, password: int, list_for_b24_msg: list):
        s_num = num
        num_nar
        user_name = self.glob_ima
        account_win = F.user_name()
        pc = F.computer_name()
        date = F.now()

        list_vals = [s_num, num_nar, user_name, account_win, pc, date, password]
        query = f'''INSERT INTO log_peresiln (s_num,num_nar,user_name,account_win,pc,date,password) VALUES
         ({CSQ.questions_for_mask(list_vals)})'''
        CSQ.custom_request_c(self.db_naryd, query, list_of_lists_c=[list_vals])
        try:
            query = f"""SELECT mk."Номер_проекта", mk."Номер_заказа", mk."Номенклатура", mk."Пномер" as "Номер_МК",
                naryad."Пномер" as "Номер_нар", 
                log_peresiln.s_num, log_peresiln.user_name FROM naryad
                INNER JOIN mk on mk."Пномер" = naryad."Номер_мк",
                log_peresiln on log_peresiln.num_nar = naryad."Пномер"
                WHERE naryad."Пномер" = {num_nar};"""
            rez = CSQ.custom_request_c(self.db_naryd, query, rez_dict=True)
            if rez == None or rez == False:
                CQT.msgbox(f'Ошибка доступа к БД')
                return
            rez = rez[0]
            msg = f"{rez['user_name']} выгрузил пересыльный на {rez['Номер_проекта']} {rez['Номер_заказа']}\n" \
                  f"(МК{rez['Номер_МК']} {rez['Номенклатура']}) наряд № {rez['Номер_нар']}"
            # tbl_str = F.list_txt_table_c(list_for_b24_msg)
            # line_tbl = '\n'.join(tbl_str)
            # send_info_mk_b24_by_action(msg, 'Управление пересыльными')
            send_tbl_b24_by_action(msg, 'Управление пересыльными', list_for_b24_msg)
            # send_info_mk_b24(self, msg, 'chat53443')
        except:
            print('Ошибка отправки в Б24')

    tbl = tbl_nar
    tblv = tbl_viev
    if tbl.currentRow() == -1:
        CQT.msgbox('Не выбран наряд')
        return
    nk_nom_nar = CQT.num_col_by_name_c(tbl, 'Пномер')
    nom_nar = tbl.item(tbl.currentRow(), nk_nom_nar).text()
    existence_peresil = None
    if not debug_mode:
        existence_peresil = check_existence_peresil(self, nom_nar)
    if existence_peresil == False:
        return
    if existence_peresil:
        CQT.msgbox(
            f'Пересыльный на наряд {nom_nar} распечатан {existence_peresil["date"]} {existence_peresil["user_name"]}')
        return

    nk_nom_mk = CQT.num_col_by_name_c(tbl, 'Номер_мк')
    nom_nom_mk = tbl.item(tbl.currentRow(), nk_nom_mk).text()
    data = F.now("%d.%m.%Y %H:%M")
    custom_request_c = f'''SELECT mk."Номенклатура",знпр."№ERP",mk."Количество" FROM mk
                        INNER JOIN пл_оуп ON пл_оуп."НомПл" == mk."НомКплан"
                        INNER JOIN "знпр" ON "знпр".s_num == "пл_оуп"."Пномер_ЗП"
                        WHERE mk."Пномер" = {int(nom_nom_mk)}'''
    query = CSQ.custom_request_c(self.db_naryd, custom_request_c, attach_dbs=(CFG_prj.db_kplan))
    poz = query[-1][0]
    py = query[-1][1]
    count_izd = query[-1][2]
    last_num = CSQ.custom_request_c(self.db_naryd, CSQ.SqlQuery(
        sqlite=f"""SELECT s_num FROM log_peresiln order by ROWID DESC limit 1""",
        postgres=f"""SELECT s_num
FROM log_peresiln
ORDER BY s_num DESC
LIMIT 1"""
    ), hat_c=False, one_column=True)
    if last_num == False or last_num == None:
        CQT.msgbox(f'Ошибка загрузки из БД')
        return

    nom_peres = int(last_num[0]) + 1
    password = str(F.get_time_shtamp_c()).replace('.', '')[-1:-5:-1]

    roof_tbl_part = ['№', 'Обозначение ДСЕ', 'Кол-во по нар.', 'Кол-во в сб. 1 изд.', 'Материал', 'Получение',
                     'Потребление', 'Отправка']
    rez = [['№ документа:', 'Наряд №', 'Дата(дд.мм.гггг):', 'ID', 'ПЕРЕСЫЛЬНЫЙ ЛИСТ НА ПРОЕКТ', '', 'Заказ:',
            'К маршрутной карте:'],
           [nom_peres, nom_nar, data, password, poz, '', py, f'{nom_nom_mk} ({count_izd} изд.)'],
           ['Отправитель', 'ФИО', 'Получатель', '', 'ФИО', '', '', ''],
           [job_post_by_empl_c(self.glob_login), name_by_empl_c(self.glob_login), '', '', '', '', '', ''],
           roof_tbl_part
           ]
    list_for_b24_msg = [copy.deepcopy(roof_tbl_part)]
    spis = CQT.list_from_wtabl_c(tblv, hat_c=True, rez_dict=True)

    def sign_osn_rc(rc):
        sign = ''
        if rc in self.DICT_RC_FULL:
            if self.DICT_RC_FULL[rc]['Вспомогательный'] == 0:
                sign = '*'
        return sign

    schet = 0
    for i in range(len(spis)):
        kolich = F.valm(spis[i]['Количество'])
        count_by_izd = spis[i]['Кол. *сегм. на заказ(вхожд)/1_изд(вхожд)/1_изд_по_структ./1_изд_в_сб']
        if len(spis[i]):
            segm_count = spis[i]['Число сегментов']
            if F.is_numeric(spis[i]['Число сегментов']):
                segm_count = F.valm(spis[i]['Число сегментов'])
                if segm_count > 1:
                    kolich = f'({segm_count} сегментов) {kolich}'
        if '->' in spis[i]['Маршрут']:
            schet += 1
            list_mar = spis[i]['Маршрут'].split('->')
            poluch = list_mar[0]
            potr = list_mar[1]
            otpr = ''
            if len(list_mar) == 3:
                otpr = list_mar[2]
            list_mat = []
            for j in range(i + 1, len(spis)):
                if '->' in spis[j]['Маршрут']:
                    break
                list_mat.append(spis[j]['ДСЕ'].strip())
            mat_txt = ';'.join(list_mat)
            list_kol = count_by_izd.split(' / ')
            if len(list_kol) > 1:
                kol_by_sb = list_kol[3]

            tmp_list_for_exel = [schet, spis[i]['ДСЕ'], f'{kolich}', kol_by_sb, mat_txt,
                                 "'" + poluch + sign_osn_rc(poluch), "'" + potr + sign_osn_rc(potr),
                                 "'" + otpr + sign_osn_rc(otpr)]
            poluch_b24 = poluch + sign_osn_rc(poluch) if poluch else "-"
            potr_b24 = potr + sign_osn_rc(potr) if potr else "-"
            otpr_b24 = otpr + sign_osn_rc(otpr) if otpr else "-"
            tmp_list_for_b24 = [schet, spis[i]['ДСЕ'], f'{kolich}', kol_by_sb, f"№{schet}) {mat_txt}",
                                f"№{schet}) {poluch_b24}",
                                f"№{schet}) {potr_b24}",
                                f"№{schet}) {otpr_b24}"]
            rez.append(tmp_list_for_exel)
            list_for_b24_msg.append([str(_) for _ in tmp_list_for_b24])

    # rez.append(["-------------------", "-------------------", '-------------------',  "-----------","-"*106, "-----------", "-----------", "-----------"])
    rez.append(["ОТК", '___________', 'Принял', '_________', '', "Сдал", "___________", ""])

    def fcn_oform(tbl: QtWidgets.QTableWidget):
        headers = (5, 6, 7)
        for header_i in headers:
            for i in range(tbl.rowCount()):
                if '*' in tbl.item(i, header_i).text():
                    tbl.item(i, header_i).setText(tbl.item(i, header_i).text().replace('*', ''))
                    CQT.font_cell_size_format(tbl, i, header_i, 0, True)
        headers = (0, 4)
        for header_i in headers:
            for i in range(tbl.columnCount()):
                CQT.font_cell_size_format(tbl, header_i, i, 0, True)
            tbl.setRowHeight(header_i, round(tbl.rowHeight(header_i) * 2.1))
        font = tbl.horizontalHeaderItem(i).font()
        tbl.setColumnWidth(0, int(12 * font.pointSize()))
        tbl.setColumnWidth(1, int(28 * font.pointSize()))
        tbl.setColumnWidth(2, int(14 * font.pointSize()))
        tbl.setColumnWidth(3, int(8 * font.pointSize()))
        tbl.setColumnWidth(4, int(70 * font.pointSize()))
        tbl.setColumnWidth(5, int(10 * font.pointSize()))
        tbl.setColumnWidth(6, int(12 * font.pointSize()))
        tbl.setColumnWidth(7, int(10 * font.pointSize()))

        # CQT.tbl_encircle(tbl,0,0,tbl.rowCount()-1,tbl.columnCount()-1)
        border = CQT.tbl_encircle(tbl, 0, 0, 0, tbl.columnCount() - 1, thick_in=1, thick_out=2)
        # CQT.tbl_encircle(tbl, tbl.rowCount()-1, 0, tbl.rowCount()-1, tbl.columnCount() - 1)
        try:
            border.add_corner_inside((1, 0), (3, tbl.columnCount() - 1), thick=2)
            border.add_corner_inside((4, 0), (4, tbl.columnCount() - 1), thick=2)
            border.add_corner_inside((5, 0), (tbl.rowCount() - 2, tbl.columnCount() - 1), thick=2,
                                     horizontal_inline=True, )
            border.add_corner_inside((tbl.rowCount() - 1, 0), (tbl.rowCount() - 1, tbl.columnCount() - 1), thick=2)
        # tbl.resizeColumnToContents()
        except:
            CQT.msgbox('Ошибка обводки таблицы')

        tbl.custBorderInfo = border

    self.tmp_printout = False
    rez = CQT.msgboxg_get_table(self, 'Сохранение пересыльного', rez, '', 'Выход', disable_btn0=True, show_filtr=False,
                                func_oform_tbl=fcn_oform, use_first_row_as_header=False,
                                WindowTitle=f'Пересыльный№_{nom_peres}', print_hat=False)

    # dir_user = load_tmp_folder(self, "dir_kompl_ved")
    # rez = CEX.zap_spis(rez,dir_user,f'{nom_nar}_пересыльный.xlsx','1',0,0,orient_g_v='g')

    if self.tmp_printout == True:
        if not debug_mode:
            register_peresil(self, nom_peres, nom_nar, password, list_for_b24_msg)
        F.open_dir_c(self.tmp_printout_dir)


def dict_rc(self, db_users, conn=''):
    self.DICT_RC = dict()  # 20.05.2026
    custom_request_c = f'''SELECT 
        "rab_c"."Код",
        "rab_c"."Имя",
        "rab_c"."Примечание",
        "rab_c"."Подмена_рц_для_плана",
        "rab_c"."Цвет",
        "Подразделения"."Наименование" AS "empl_Подразделение",
        "Подразделения"."Подразделение_Key",
        "rab_c"."Отв_мастер_тдз",
        "rab_c"."Наим_СТО",
        "rab_c"."Сокр_наим_СТО",
        "rab_c"."ref_СтруктураПредприятия", 
        "СтруктураПредприятия"."Наименование" as "Наим_ЕРП", 
        "rab_c"."СКУД_id",
        "rab_c"."Вспомогательный",
        "rab_c"."poki", 
        "etaps"."name" as "etaps_name",
        "use_in_estimate_plan" as "use_in_estimate_plan" 
     FROM rab_c 
     INNER JOIN etaps ON etaps.s_num = rab_c.etaps_num 
     INNER JOIN "Подразделения" ON "Подразделения"."Подразделение_Key" =  "rab_c"."ref_Подразделения" 
     INNER JOIN "СтруктураПредприятия" ON "СтруктураПредприятия"."Ref" =  "rab_c"."ref_СтруктураПредприятия" 
     WHERE rab_c.poki = {CFG.Config.place.poki};'''
    self.SPIS_RC = CSQ.custom_request_c(CFG.Config.project.db_users, """SELECT * FROM rab_c""")
    SPIS_RC = CSQ.custom_request_c(db_users, custom_request_c, hat_c=False, rez_dict=True,
                                   attach_dbs=CFG.Config.project.db_naryad)
    self.DICT_RC = F.deploy_dict_c(SPIS_RC, 'Код')
    self.DICT_PODR_RC = F.deploy_dict_c(SPIS_RC, 'empl_Подразделение')


def dict_rab_mesta(self=None, db_users: str = None, conn_users=None):  # 26.01.2026
    q = """SELECT rm."Пномер",
                    rm."Прозвище",
                    rm."coord",
                    rm."Расположение",
                    COALESCE(sw1.employee_id, 1) AS "ФИО_1",
                    COALESCE(sw2.employee_id, 1) AS "ФИО_2",
                    COALESCE(sw3.employee_id, 1) AS "ФИО_3"
             FROM rab_mesta rm
             LEFT JOIN "schedule_work_places" sw1 ON "sw1"."workplace_id" = "rm"."Пномер" AND "sw1"."shift_no" = 1
             LEFT JOIN "schedule_work_places" sw2 ON "sw2"."workplace_id" = "rm"."Пномер" AND "sw2"."shift_no" = 2
             LEFT JOIN "schedule_work_places" sw3 ON "sw3"."workplace_id" = "rm"."Пномер" AND "sw3"."shift_no" = 3
          """
    rows = CSQ.custom_request_c(db_users, q, rez_dict=True, hat_c=False)
    DICT_RM = {}  # 27.01.2026
    if rows:
        for r in rows:
            pnom = int(r.get('Пномер'))
            DICT_RM[pnom] = {
                'Прозвище': r.get('Прозвище') or '',
                'coord': r.get('coord') or '',
                'Расположение': r.get('Расположение') if r.get('Расположение') is not None else 0,
                'ФИО_1': r.get('ФИО_1') if r.get('ФИО_1') is not None else 1,
                'ФИО_2': r.get('ФИО_2') if r.get('ФИО_2') is not None else 1,
                'ФИО_3': r.get('ФИО_3') if r.get('ФИО_3') is not None else 1,
            }
    if self is None:
        return DICT_RM
    self.DICT_RM = DICT_RM


def dict_napravl(self, db_kplan):
    self.DICT_NAPRAVL = dict()
    custom_request_c = f'''SELECT * FROM napravlenie'''
    SPIS_napr = CSQ.custom_request_c(db_kplan, custom_request_c, hat_c=False, rez_dict=True)
    self.DICT_NAPRAVL = F.deploy_dict_c(SPIS_napr, 'name')
    return self.DICT_NAPRAVL


def dict_professions(self, db_users, conn=''):
    self.DICT_PROFESSIONS = dict()
    custom_request_c = f'''SELECT * FROM professions 
    LEFT JOIN vid_rab_po_dolg ON vid_rab_po_dolg."Вид_работ" = professions.вид_работ
    LEFT JOIN group_vid_rab_for_plan ON group_vid_rab_for_plan.name=vid_rab_po_dolg.group_for_plan
    WHERE professions.poki = {CFG.Config.place.poki} AND professions.Вкл = 1 and group_vid_rab_for_plan.composite = 0'''
    SPIS_prof = CSQ.custom_request_c(db_users, custom_request_c, hat_c=False, rez_dict=True, conn=conn)
    if SPIS_prof == False:
        return False
    self.LIST_PROFESSIONS = SPIS_prof
    self.DICT_PROFESSIONS = F.deploy_dict_c(SPIS_prof, 'код')
    self.DICT_PROFESSIONS_NAME = F.deploy_dict_c(SPIS_prof, 'имя')
    self.DICT_PROFESSIONS_PSEUDONAME = F.deploy_dict_c(SPIS_prof, 'Псевдоним')
    self.DICT_VID_RABOT = F.deploy_dict_c(SPIS_prof, 'вид_работ')
    self.DICT_PROFESSIONS_NICKNAME = F.deploy_dict_c(CSQ.custom_request_c(db_users, f"""SELECT 
    * FROM group_vid_rab_for_plan;""", rez_dict=True), 'nick_name')
    return


def dict_etapi(self, db_naryd, conn='', cur=''):
    """ не удалять!!!!!
    ---стадия МК(ресурсной)
    этап        с 24.03.2025    по РЦ до этого по имени операции (operacii)/
    вид работ   - по профессии

    ----стадия выгрузки трудов
    этап        по должности исполнителя (dolgn_etap)
    вид работ   по должности исполнителя (professions)

        не удалять!!!!!
    """
    self.DICT_ETAPI = dict()
    custom_request_c = f'''SELECT * FROM operacii WHERE poki = {CFG.Config.place.poki}'''
    SPIS_OP = CSQ.custom_request_c(db_naryd, custom_request_c, hat_c=False, conn=conn, cur=cur, rez_dict=True)
    if SPIS_OP == False:
        return False
    for i in range(len(SPIS_OP)):
        self.DICT_ETAPI[SPIS_OP[i]['name']] = SPIS_OP[i]['etap']


def dict_opers(self, db_naryd):
    self.DICT_OPER_FULL = dict()
    custom_request_c = f'''SELECT * FROM operacii WHERE poki = {CFG.Config.place.poki}'''
    SPIS_OP = CSQ.custom_request_c(db_naryd, custom_request_c, hat_c=False, rez_dict=True)
    self.DICT_OPER_FULL = F.deploy_dict_c(SPIS_OP, 'name')


def dict_rc_po_oper(self, db_naryd):
    self.DICT_RC_PO_OPER = dict()
    custom_request_c = f'''SELECT * FROM operacii WHERE poki = {CFG.Config.place.poki}'''
    SPIS_OP = CSQ.custom_request_c(db_naryd, custom_request_c, hat_c=False)
    for i in range(len(SPIS_OP)):
        self.DICT_RC_PO_OPER[SPIS_OP[i][1]] = SPIS_OP[i][3]


def dict_kod_oper(self, db_naryad):
    query = f"""SELECT kod, name FROM operacii WHERE poki = {CFG.Config.place.poki}"""
    self.DICT_KOD_OPER = F.deploy_dict_c(
        CSQ.custom_request_c(self.db_naryad, query, rez_dict=True), 'name')


def segment_count(text_per: str, by_default=1):
    segment_count = by_default
    text_per = text_per.strip()
    if 'част' in text_per.lower() or \
            'егмент' in text_per.lower() or \
            'сектор' in text_per.lower():
        list_text_per = text_per.split()
        if len(list_text_per) == 2:
            if F.is_numeric(list_text_per[-1]):
                segment_count = int(list_text_per[-1])
            else:
                if F.is_numeric(list_text_per[0]):
                    segment_count = int(list_text_per[0])
            return segment_count
        if len(list_text_per) == 3:
            if F.is_numeric(list_text_per[1]):
                segment_count = int(list_text_per[1])
            return segment_count
    return segment_count


def specification_task_c(self, tblk, tblv, conn='', cur=''):
    r = tblk.currentRow()
    if r == -1:
        return
    nk_nom_nar = CQT.num_col_by_name_c(tblk, 'Пномер')
    nk_vnepl = CQT.num_col_by_name_c(tblk, 'Внеплан')
    nom_nar = int(tblk.item(r, nk_nom_nar).text())
    vnepl = int(tblk.item(r, nk_vnepl).text())
    if vnepl == 1:
        return
    custom_request_c = f'''SELECT "ДСЕ", "Операции", "Опер_колво", "Номер_мк", "Опер_время","ДСЕ_ID" FROM naryad WHERE "Пномер" = {nom_nar}'''

    query = CSQ.custom_request_c(self.db_naryd, custom_request_c, rez_dict=True)
    if query == False:
        CSQ.close_bd(conn, cur)
        CQT.msgbox(f'БД занята пробуй позже')
        return

    rez = [['ДСЕ', "Операция", "Количество", "Маршрут", "Операции", "Время", 'КД', "ТД", 'Число сегментов',
            'Кол. *сегм. на заказ(вхожд)/1_изд(вхожд)/1_изд_по_структ./1_изд_в_сб']]
    dse = query[-1]['ДСЕ'].split('|')
    dse_id = query[-1]['ДСЕ_ID'].split('|')
    oper = query[-1]['Операции'].split('|')
    kol = query[-1]['Опер_колво'].split('|')
    vrema = query[-1]['Опер_время'].split('|')
    mk = query[-1]['Номер_мк']
    res = load_res(int(mk))
    kd = ''
    if dse == [''] and oper == [''] and kol == ['']:
        return
    count_izd = res[0]['Количество']
    for i in range(len(dse)):
        dse_name = dse[i].split('$')[0]
        dse_nn = dse[i].split('$')[1]
        oper_nom = oper[i].split('$')[0]
        oper_naim = oper[i].split('$')[1]
        id = dse_id[i]
        spis_mar = []
        spis_oper = []
        rez_vhodyash_tmp = []
        rez_vhodyash_mat_tmp = []
        flag_dse_naid = False

        for i_dse, dse_res in enumerate(res):
            if dse_res['Номерпп'] == int(id):
                segment_count_dse = 1
                flag_dse_naid = True
                kd = dse_res['Ссылка']
                # ------ расчет входящих деталей======
                level_c = dse_res['Уровень']
                if int(kol[i]) == 0:
                    koef_kolich = 0
                else:
                    koef_kolich = dse_res['Количество'] / int(kol[i])
                if i_dse + 1 < len(res) and res[i_dse + 1]['Уровень'] == level_c + 1:
                    for j in range(i_dse + 1, len(res)):
                        if res[j]['Уровень'] != level_c + 1:
                            break
                        if koef_kolich == 0:
                            res_kolich = 0
                        else:
                            res_kolich = res[j]['Количество'] / koef_kolich
                        rez_vhodyash_tmp.append([f'    {res[j]["Наименование"]} {res[j]["Номенклатурный_номер"]}',
                                                 f'{"-входящая-"}', res_kolich, '',
                                                 '', '', "", "", "", ""])
                # =============================================================
                flag = False
                last_oper = {'Опер_РЦ_код': 'xxxx', "Опер_наименование": 'xxxx', 'Опер_РЦ_наименование': 'xxxx'}
                first_nom_oper = ''
                flag_oper_naid = False
                osn_mat_dse = []
                for i_oper, oper_res in enumerate(dse_res['Операции']):
                    if i_oper == 0:
                        first_nom_oper = oper_res['Опер_номер']
                    segment_count_dse = dse_res['кол_во_инф']['кол_во_сегментов']

                    # ------ подбор основного материала ======
                    for mat in oper_res['Материалы']:
                        if mat['Мат_код'] not in self.DICT_NOMEN:
                            CQT.msgbox(f'Материал код {mat["Мат_код"]} отсутствует в БД, обратиться в ТО')
                            return
                        vid = self.DICT_NOMEN[mat['Мат_код']]['Вид']
                        vid_ref = self.DICT_NOMEN[mat['Мат_код']]['Вид_Ref_Key']  # 22.10.25 100061930
                        if vid_ref not in self.DICT_VIDS_NOMEN_BY_REF:
                            CQT.msgbox(
                                f'В {dse_res["Номенклатурный_номер"]}, для Мат_код "{mat["Мат_код"]}" Вид номенклатуры "{vid}" отсутствует в БД ВидыНоменклатуры, обратиться в ТО')
                            return
                        if self.DICT_VIDS_NOMEN_BY_REF[vid_ref]['Основной_мат_для_пересыльных']:
                            if koef_kolich == 0:
                                res_kolich = 0
                            else:
                                res_kolich = mat["Мат_норма"] / koef_kolich
                            osn_mat_dse.append(
                                [f'    Справочно {round(res_kolich, 2)} {mat["Мат_ед_изм"]} {mat["Мат_наименование"]}',
                                 f'{"-материал-"}',
                                 0, mat["Мат_код"], "", '', "", "", "", ""])
                    if oper_res['Опер_номер'] == oper_nom:
                        flag_oper_naid = True
                        td = '$'.join(oper_res['Опер_документы'])
                        spis_mar.append(last_oper['Опер_РЦ_код'])
                        spis_oper.append(f'{last_oper["Опер_наименование"]} ({last_oper["Опер_РЦ_наименование"]})')
                        # ------ добавление основных матриалов======
                        for osn_mat in osn_mat_dse:
                            rez_vhodyash_mat_tmp.append(osn_mat)
                        # ------ расчет входящих материалов======
                        for mat in oper_res['Материалы']:
                            if mat['Мат_норма'] >= 0.001:
                                if koef_kolich == 0:
                                    res_kolich = 0
                                else:
                                    res_kolich = mat["Мат_норма"] / koef_kolich
                                rez_vhodyash_mat_tmp.append(
                                    [f'    {mat["Мат_наименование"]}, {mat["Мат_ед_изм"]}', f'{"-материал-"}',
                                     round(res_kolich, 2), mat["Мат_код"], "", '', "", "", "", ""])
                        # =========================================
                        flag = True
                    if flag == True:
                        spis_mar.append(oper_res['Опер_РЦ_код'])
                        if i_oper + 1 < len(dse_res['Операции']):
                            spis_mar.append(dse_res['Операции'][i_oper + 1]['Опер_РЦ_код'])
                        spis_oper.append(f'{oper_res["Опер_наименование"]} ({oper_res["Опер_РЦ_наименование"]})')
                        break
                    last_oper = oper_res

                break
        if flag_dse_naid == False:
            CQT.msgbox(f'Не найдена в ресурсной ДСЕ, {dse_name}, {dse_nn}')
            return
        if flag_oper_naid == False:
            CQT.msgbox(f'Не найдена Операция, {oper_nom}')
            return
        oper1 = spis_oper[0]
        oper2 = spis_oper[1]

        rez.append([f'{dse_nn} {dse_name}', f'{oper_nom} {oper_naim}', kol[i], '->'.join(spis_mar),
                    f'Взять ДСЕ из операции {oper1}, и укомплектовать в операцию {oper2}', vrema[i], kd, td,
                    segment_count_dse,
                    f"{dse_res['кол_во_инф']['кол_во_заказ_все_вхождения'] * segment_count_dse} / {dse_res['кол_во_инф']['кол_во_1_изд_все_вхождения'] * segment_count_dse} "
                    f"/ {dse_res['кол_во_инф']['кол_во_1_изд_по_структуре'] * segment_count_dse} / {dse_res['кол_во_инф']['кол_во_1_изд_в_сборку'] * segment_count_dse}"])
        if oper_nom == first_nom_oper:
            for item in rez_vhodyash_tmp:
                rez.append(item)
        for item in rez_vhodyash_mat_tmp:
            rez.append(item)
    CQT.fill_wtabl(rez, tblv, {}, 700, 20, 24, True, False)
    tblv.setColumnHidden(F.num_col_by_name_in_hat_c(rez, 'Операции'), True)
    tblv.setColumnHidden(F.num_col_by_name_in_hat_c(rez, 'Время'), True)
    tblv.setColumnHidden(F.num_col_by_name_in_hat_c(rez, 'КД'), True)
    tblv.setColumnHidden(F.num_col_by_name_in_hat_c(rez, 'ТД'), True)


def list_of_mats_erp_c(self, nom_mk, spis_filtr_mat, po_tk=False, spis_dse=''):
    if spis_dse == '':
        if po_tk == False:
            spis_dse = load_res(int(nom_mk))
        else:
            query = f'''SELECT xml.data as xml, mk."Количество", res.data as "Ресурсная", xml."Head" as xml_head FROM mk 
                        INNER JOIN xml ON mk."Пномер" = xml."Номер_мк"
                        INNER JOIN res ON mk."Пномер" = res."Номер_мк"
                        WHERE "Пномер" = {int(nom_mk)}
                                    '''
            rez_xml = CSQ.custom_request_c(self.bd_naryad, query)
            xml = rez_xml[-1][0]
            xml_head = rez_xml[-1][3]
            if xml == '':
                CQT.msgbox('Нет хмл файла')
                return
            spis_dse = resource_from_xml_c(self, self.podgotovka_xml(XML.spisok_iz_xml(str_f=xml), xml_head),
                                           kol_vo_izdeliy=rez_xml[-1][1])
            # spis_dse = load_res_po_tk(self.resource_from_xml_c(sp_xml_tmp, self.kol_izdeliy))
        if spis_dse == False:
            CQT.msgbox('Не создана МК')
            return
    rez = list_of_mats_by_MK_c(spis_dse, spis_filtr_mat)
    return rez


def list_of_mats_by_MK_c(spis_dse, spis_filtr_mat):
    rez = [
        ['Код', "Наименование", "Ед.изм.", "Норма на кол_во", "Норма на кол_во по КД", 'Тпз_мин.', 'Тшт_мин. на кол_во',
         'РЦ',
         'Оборудование', 'Профессия', 'Этап', 'N_Операция', 'Операция', 'Номенклатурный_номер', 'Наименование',
         'Количество на мк', 'Уровень древа']]
    err_arr = []
    for i in range(1, len(spis_dse)):
        nn = spis_dse[i]['Номенклатурный_номер']
        naim = spis_dse[i]['Наименование']
        kolvo = spis_dse[i]['Количество']
        ves_kd = 0
        list_mat = spis_dse[i]['Мат_кд'].split('/')
        if list_mat[1] != '' and list_mat[1] != '':
            ves_kd = F.valm(list_mat[0])
        level_c = spis_dse[i]['Уровень']
        for oper in spis_dse[i]['Операции']:
            rc = oper['Опер_РЦ_код']
            oper_nom = oper['Опер_номер']
            oper_name = oper['Опер_наименование']
            tpz = oper['Опер_Тпз']
            tsht = oper['Опер_Тшт']
            oborud = oper['Опер_оборудование_наименование']
            professia = oper['Опер_профессия_наименование']
            etap = oper['Этап']
            """rez.append(
               ['', '', '', '', tpz, tsht, rc, oborud, professia, oper_nom, oper_name, nn, naim,
                 kolvo])"""
            for mat in oper['Материалы']:
                kod = mat['Мат_код']
                fl_add = True
                for f_kod, f_filtr in spis_filtr_mat:
                    if f_kod == kod:
                        if f_filtr == 1:
                            fl_add = False
                        break
                if fl_add == True:
                    mat_naim = mat['Мат_наименование']
                    ed_izm = mat['Мат_ед_изм']
                    mat_norma = mat['Мат_норма']
                    rez.append(
                        [kod, mat_naim, ed_izm, mat_norma, round(ves_kd * kolvo, 2), tpz, tsht, rc, oborud, professia,
                         etap, oper_nom, oper_name, nn,
                         naim, kolvo, level_c])
                    tpz = 0
                    tsht = 0
                    kolvo = 0
                    ves_kd = 0
                    level_c = ''
    return rez


def add_mats_into_list_c(spis: list, list_mat, kolvo):
    if list_mat == '':
        return spis
    list_mat = list_mat.split('$')
    if len(list_mat) == 5:
        return spis
    list_mat[3] = F.valm(list_mat[3]) * int(kolvo)
    flag = False
    for i in range(len(spis)):
        if spis[i][0] == list_mat[0] and spis[i][4] == list_mat[4] \
                and spis[i][5] == list_mat[5] and spis[i][6] == list_mat[6] and spis[i][7] == list_mat[7]:
            spis[i][3] += list_mat[3]
            flag = True
            break
    if flag == False:
        spis.append(list_mat)
    return spis


def load_tmp_path(ima) -> str:
    if F.existence_file_c(tmp_dir() + os.sep + ima + '.txt') == True:
        tmp_putt = F.open_file_c(tmp_dir() + os.sep + ima + '.txt', False, '')[0]
    else:
        tmp_putt = F.put_po_umolch()
    return tmp_putt


def load_tmp_val(ima, default_val=None, autotype=False, db_kplan=None):
    fl = False
    if db_kplan:
        val = CSQ.custom_request_c(db_kplan, f"""SELECT val FROM general_settings WHERE name = '{ima}';""",
                                   one_column=True, hat_c=False)  # 11.11.25
        if val == None or val == "":
            return default_val
        fl = True
    else:
        if F.existence_file_c(tmp_dir() + os.sep + ima + '.txt') == True:
            val = F.open_file_c(tmp_dir() + os.sep + ima + '.txt', False, '')
            if val == []:
                return default_val
            fl = True
    if fl:
        val = val[0]
        if autotype:
            if F.is_numeric(val):
                return F.valm(val)
            if F.is_bool(val):
                return F.boolm(val)
        return val
    return default_val


def load_tmp_stukt(ima, default_val=None):
    puth_name = tmp_dir() + os.sep + ima + '.pickle'
    if F.existence_file_c(puth_name) == True:
        try:
            val = F.load_file_pickle(puth_name)
            return val
        except:
            print(f'Err load_tmp_stukt')
            return default_val
    return default_val


def update_width_filtr(tbl, tblf):
    for i in range(tbl.columnCount()):
        w = tbl.columnWidth(i)
        tblf.setColumnWidth(i, w)
        if tbl.isColumnHidden(i):
            tblf.hideColumn(i)
        else:
            tblf.showColumn(i)
    tblf.verticalHeader().setFixedWidth(tbl.verticalHeader().width())


def save_tmp_path(ima, put, ubrat_filename=False):
    if ubrat_filename:
        arr_tmp_putt = put.split(os.sep)
        arr_tmp_putt.pop()
        put = F.sep().join(arr_tmp_putt)
    F.write_file_c(tmp_dir() + os.sep + ima + '.txt', [put], '')
    return put


def save_tmp_val(name, val, db_kplan=None):
    if db_kplan:
        CSQ.custom_request_c(db_kplan, f"""UPDATE general_settings SET val = ? WHERE name = ?;""",
                             list_of_lists_c=[str(val), name])
        return
    F.write_file_c(tmp_dir() + os.sep + name + '.txt', [str(val)], '')


def save_tmp_stukt(data, name):
    puth_name = tmp_dir() + os.sep + name + '.pickle'
    F.save_file_pickle(puth_name, data)


def save_tmp_stukt_db(data, name):
    db = CFG.Config.project.db_files
    MAGIC_ZLIB = b'ZB1'
    data_blob = F.to_binary_pickle(data)
    if len(data_blob) > 5000:
        compressed = MAGIC_ZLIB + F.pack_byte_file(data_blob)
    else:
        compressed = data

    query = CSQ.SqlQuery(
        sqlite=f"""INSERT INTO notes_blob (name, data, date)
                        VALUES (?, ?, datetime('now', 'localtime'))
                        ON CONFLICT(name) DO UPDATE SET
                            data = excluded.data,
                            date = excluded.date;""",
        postgres=f"""INSERT INTO notes_blob (name, data, date)
                        VALUES (%s, %s, CURRENT_TIMESTAMP)
                        ON CONFLICT(name) DO UPDATE SET
                            data = excluded.data,
                            date = excluded.date;"""
    )
    CSQ.custom_request_c(db, query, list_of_lists_c=[[name, compressed]])


def load_tmp_stukt_db(name, default_value=None):
    db = CFG.Config.project.db_files
    MAGIC_ZLIB = b'ZB1'
    rez = CSQ.custom_request_c(db,
                               f"""SELECT data FROM notes_blob WHERE name = '{name}';"""
                               , one_column=True, one=True, hat_c=False)
    if rez is None:
        raise SyntaxError(f"Ошибка запроса load_tmp_stukt_db")
    if not rez:
        return default_value
    blob = rez
    if blob.startswith(MAGIC_ZLIB):
        blob = F.unpack_byte_file(blob[len(MAGIC_ZLIB):])
    return F.from_binary_pickle(blob)


def values_of_filter_c(self, tblf):
    spis_znach = CQT.list_from_wtabl_c(tblf, '', False)
    return spis_znach


def fill_summ_tbl(self, tbls: QtWidgets.QTableWidget, tbl: QtWidgets.QTableWidget,
                  set_name_calc: (set | None) = None, hidden_scroll: bool = True,
                  calc_hidden_rows: bool = False, round_summ_digit: int = 2, average: bool = False):
    CQT.fill_summ_tbl(self, tbls, tbl,
                      set_name_calc=set_name_calc, hidden_scroll=hidden_scroll,
                      calc_hidden_rows=calc_hidden_rows, round_summ_digit=round_summ_digit, average=average)


def fill_filtr_c(self, tblf: QtWidgets.QTableWidget, tbl: QtWidgets.QTableWidget, spis_znach='', hidden_scroll=True,
                 combo_dict: dict | None = None,
                 check_box_dict: dict | None = None, show_header: bool = True,save_data:bool=True):
    CQT.fill_filtr_c(self, tblf, tbl, spis_znach=spis_znach,
                     hidden_scroll=hidden_scroll, combo_dict=combo_dict, check_box_dict=check_box_dict,
                     show_header=show_header,save_data=save_data)


def set_val_filtr_c(tblf: QtWidgets.QTableWidget, val, name_column):
    col = CQT.num_col_by_name_c(tblf, name_column)
    if col:
        tblf.item(0, col).setText(val)


def apply_summ_с(self, tbl, sredn=False):
    CQT.apply_summ_с(tbl, sredn=sredn)


def apply_filtr_c(self, tblf, tbl, save_data=True, get_dict_by_fild: None | str = None) -> dict:
    return CQT.apply_filtr_c(self, tblf, tbl, save_data=save_data, get_dict_by_fild=get_dict_by_fild)


def note_OGK_c(strok: str):
    try:
        tmp = strok.split('(ОГК: ')
        tmp2 = tmp[-1].split(')')
        return tmp2[0]
    except:
        return ''


def load_csv(self, db_nomen, db_kplan, list_mk: list | None = None):
    if list_mk is None:
        if self.glob_nom_mk == "":
            CQT.msgbox('Невыбрана мк')
            return False
        nom_mk = str(self.glob_nom_mk)
        list_mk = [nom_mk]
    else:
        if not CQT.msgboxgYN(f'Будут выгружены задания по МК№№: {", ".join([str(_) for _ in list_mk])}'):
            return False

    list_errs = []

    try:
        test_dse = F.from_binary_pickle(CSQ.custom_request_c(CFG.Config.project.db_resxml,
                                                             f"""SELECT data FROM res WHERE "Номер_мк" = 902""",
                                                             rez_dict=True, one=True)['data'])
        test_dse = test_dse[0]
    except:
        CQT.msgbox(f'Не удалось загрузить тестовую деталь по МК902')
        return False

    nomenklatura = CSQ.custom_request_c(db_nomen,
                                        """SELECT "Код", "П5", "П6", "П1" FROM nomen WHERE "На_удаление" = 0""",
                                        rez_dict=True)
    nomenklatura = F.deploy_dict_c(nomenklatura, 'Код')

    poki = CFG.Config.place.poki
    custom_request_c = f'''SELECT "Номенклатурный_номер", "Номер_техкарты", "Примечание" FROM dse WHERE poki = {poki}'''  # 18.04.25
    rez = CSQ.custom_request_c(self.db_dse, custom_request_c, hat_c=True, rez_dict=True)
    DICT_NN_NTK = F.deploy_dict_c(rez, 'Номенклатурный_номер')

    tmp_putt = load_tmp_path("tmp_put_csv")
    put = CQT.getDirectory(self, tmp_putt)
    if put == None or put == '.':
        return False
    save_tmp_path("tmp_put_csv", put, False)
    rc = '010101'  # 010101

    for nom_mk in list_mk:
        otv_technolog_query = CSQ.custom_request_c(self.db_naryd, f'''SELECT  пл_топ."Отв_технолог" FROM mk
        INNER JOIN  пл_топ ON пл_топ."НомПл" = mk."НомКплан"
         WHERE "Пномер" = {int(nom_mk)}''',
                                                   one_column=True, one=True, hat_c=False, attach_dbs=(self.db_kplan))
        if otv_technolog_query == None or otv_technolog_query == False:
            otv_technolog = ''
        else:
            otv_technolog = otv_technolog_query  # 11.11.25
        if user_access(self.db_naryd, 'создание_задание_на_резку',
                       name_by_empl_c(self.glob_login)) == False and self.glob_ima != otv_technolog:
            list_errs.append({'МК': nom_mk, 'Содержимое': 'Нет доступа'})
            continue
        squery = f"""SELECT CASE WHEN знпр."№проекта" IS NOT NULL 
           THEN знпр."№проекта" 
           ELSE mk."Номер_проекта" 
           END AS "Номер_проекта", 


            CASE WHEN знпр."№ERP" IS NOT NULL 
           THEN "знпр"."№ERP" 
           ELSE "mk"."Номер_заказа" 
           END AS "Номер_заказа", 

            CASE WHEN plan."Приоритет" IS NOT NULL 
           THEN plan."Приоритет" 
           ELSE mk."Приоритет" 
           END AS "Приоритет" 

             FROM mk 
             LEFT JOIN plan ON "plan"."Пномер" = "mk"."НомКплан"  
           LEFT JOIN пл_оуп ON "пл_оуп"."НомПл" = "mk"."НомКплан" 
            LEFT JOIN знпр ON "знпр"."s_num" = "пл_оуп"."Пномер_ЗП" 

                   WHERE mk.Пномер = {int(nom_mk)}"""
        query = CSQ.custom_request_c(self.db_naryd, squery, rez_dict=True, one=True, attach_dbs=(self.db_kplan))

        np = query['Номер_проекта'][-3:]
        py = query['Номер_заказа'][-4:]
        if py in ("*"):
            list_errs.append({'МК': nom_mk, 'Содержимое': f'Выгрузить CSV без заказа на производство нельзя.'})
            continue

        prioritet = str(query['Приоритет'])
        nppy = np + "-" + py  # +"-" + nom_mk
        put_nppy_mk = put + os.sep + nppy + '-' + nom_mk
        if F.existence_file_c(put_nppy_mk) == False:
            F.create_dir_c(put_nppy_mk)
        spis_dse = F.from_binary_pickle(CSQ.custom_request_c(CFG.Config.project.db_resxml,
                                                             f"""SELECT data FROM res WHERE "Номер_мк" = {int(nom_mk)}""",
                                                             rez_dict=True, one=True)['data'])

        spis_dse.insert(0, test_dse)
        set_mat_tolsh = set()

        rez_csv = [["путь и дет. -", "название дет. -", "кол-во -", "код из номенклатуры технолога ",
                    "толщина из номенклауры технолога -", "3проект_4ПУ_Нмк -", "заменяем на номерМК -",
                    "Приоритет -", "Технолог -", "Гравировка -"]]

        fl_err_mk = False
        # найти колонку с лазерной резкой 010101 и найти операцию там

        for dse in spis_dse:
            for oper in dse['Операции']:
                if oper['Опер_РЦ_код'] == rc:
                    gravir = ''
                    op = oper['Опер_номер']
                    nn = dse['Номенклатурный_номер']
                    naim = dse['Наименование']
                    kolvo = dse['Количество']
                    nom_tk = DICT_NN_NTK[nn]['Номер_техкарты']
                    primech = DICT_NN_NTK[nn]['Примечание']
                    if 'грав.' in primech:
                        gravir = '1'
                    if nn == 'ТОП.ПР.008' and naim == 'ETALON':
                        putf = F.scfg('add_docs') + os.sep + nom_tk + '_' + nn + '.pickle'
                    else:
                        putf = F.scfg('bd_mk') + os.sep + nom_mk + os.sep + nom_tk + '_' + nn + '.pickle'

                    if F.existence_file_c(putf):
                        nk_rc_tk = 4
                        nk_ur_tk = 20
                        nk_op_tk = 2
                        nk_mat_tk = 10
                        nk_doc_tk = 15
                        nk_textper = 0
                        set_segment = {"част", "сегм", "сект"}
                        sp_tk = F.open_file_c(putf, False, "|", pickl=True)
                        if sp_tk == None:
                            F.copy_file_c(F.scfg('add_docs') + os.sep + nom_tk + '_' + nn + '.pickle', putf)
                            sp_tk = F.open_file_c(putf, False, "|", pickl=True)
                            if sp_tk == None:
                                list_errs.append({'МК': nom_mk,
                                                  'Содержимое': f'Ошибка чтения ТК {putf}'})
                                fl_err_mk = True
                                continue
                        try:
                            ima_tehnolog = sp_tk[3][0]
                        except:

                            list_errs.append({'МК': nom_mk,
                                              'Содержимое': f'ошибка в ТК {putf} '})
                            fl_err_mk = True
                            continue

                        print(f'{nn}:')
                        for j in range(11, len(sp_tk)):
                            if sp_tk[j][nk_ur_tk] == '1':
                                print(f'    {sp_tk[j][2]} {sp_tk[j][0]} {";".join(sp_tk[j][14].split("$"))}')
                            if sp_tk[j][nk_ur_tk] == '0':
                                break
                            if sp_tk[j][nk_rc_tk] == '010101' and sp_tk[j][nk_op_tk] == op:
                                kod_mat = ''
                                if sp_tk[j][nk_mat_tk] == '':
                                    list_errs.append({'МК': nom_mk,
                                                      'Содержимое': f'Не найден материал на {nom_tk + "_" + nn + " операция " + sp_tk[j][nk_op_tk]}'})
                                    fl_err_mk = True
                                else:
                                    mat = sp_tk[j][nk_mat_tk].split('{')
                                    for material in mat:
                                        if kod_mat != '':
                                            break
                                        nn_mat = material.split('$')[0]
                                        name_mat = material.split('$')[1]
                                        if nn_mat in nomenklatura:
                                            if nomenklatura[nn_mat]['П5'] == '1':
                                                kod_mat = str(nomenklatura[nn_mat]['П6'])
                                                tolsh = str(nomenklatura[nn_mat]['П1'])
                                                break
                                        else:
                                            fl_err_mk = True
                                            list_errs.append({'МК': nom_mk,
                                                              'Содержимое': f'Не найден в номенклатуре материал {nn_mat} {name_mat} на'
                                                                            f' {nom_tk + "_" + nn + "_" + naim + " операция " + sp_tk[j][nk_op_tk]}'})
                                if kod_mat == '' and not sp_tk[j][nk_mat_tk] == '':  # 24.11.25
                                    fl_err_mk = True
                                    list_errs.append({'МК': nom_mk,
                                                      'Содержимое': f'Не найден матерал для резки (П5, П6, П1) на'
                                                                    f' {nom_tk + "_" + nn + "_" + naim + " операция " + sp_tk[j][nk_op_tk]}'})
                                kolvo_seg = 1  # 27.11.25
                                if j + 1 < len(sp_tk) and sp_tk[j + 1][nk_ur_tk] == '2':
                                    flag_naid = False
                                    text = sp_tk[j + 1][nk_textper]
                                    for slovo in set_segment:
                                        if slovo.lower() in text.lower():
                                            flag_naid = True
                                            break
                                    if flag_naid == True:
                                        kolvo_seg = text.split(' ')[-1]
                                        if F.is_numeric(kolvo_seg) == False or len(text.split(' ')) != 2:
                                            fl_err_mk = True
                                            list_errs.append({'МК': nom_mk,
                                                              'Содержимое': f'Число сегментов не распознано на {nom_tk + "_" + nn} принят 1'})
                                        else:
                                            kolvo_seg = int(kolvo_seg)

                                ima_dxf = sp_tk[j][15]  # 10.11.25
                                storage = CSTORE.FileStorage(CFG.Config.project.tk_storage_reestr)
                                new_name_dxf = f'{nom_mk}_{nn}.dxf'
                                abs_path_dxf = storage.get_dxf(ima_dxf, nn, put_nppy_mk, new_name_dxf)
                                if abs_path_dxf is None:
                                    print()
                                    abs_path_dxf = storage.get_dxf(ima_dxf, nn, put_nppy_mk, new_name_dxf)

                                if abs_path_dxf is None:
                                    F.copy_bufer(ima_dxf)
                                    fl_err_mk = True
                                    list_errs.append({'МК': nom_mk,
                                                      'Содержимое':
                                                          f'Отсутвует в бд файл {F.scfg("add_docs") + os.sep + ima_dxf} из текарты '
                                                          f' {nom_tk + "_" + nn + ".pickle"}'})
                                if not fl_err_mk:
                                    rez_csv.append([abs_path_dxf, new_name_dxf, str(int(kolvo) * kolvo_seg), kod_mat,
                                                    tolsh, nppy, nom_mk, prioritet, ima_tehnolog, gravir])
                                    if nn != 'ТОП.ПР.008':
                                        set_mat_tolsh.add((tolsh, kod_mat))
                    else:
                        list_errs.append({'МК': nom_mk,
                                          'Содержимое': f'Не найдена техкарта {nom_tk + "_" + nn} в {F.scfg("mk_data") + os.sep + nom_mk}'})

        if not fl_err_mk:
            сsv_sp = ['-'.join(rez_csv[0])]
            if '_ТОП.ПР.008.dxf' in rez_csv[1][1]:
                for set_ in set_mat_tolsh:
                    tmp_test_obr = copy.deepcopy(rez_csv[1])
                    tmp_test_obr[3] = set_[1]
                    tmp_test_obr[4] = set_[0]
                    сsv_sp.append(';'.join(tmp_test_obr))

                for i in range(2, len(rez_csv)):
                    сsv_sp.append(';'.join(rez_csv[i]))
            else:
                for i in range(1, len(rez_csv)):
                    сsv_sp.append(';'.join(rez_csv[i]))
            try:
                path_csv = put_nppy_mk + os.sep + nom_mk + '.csv'
                F.write_file_c(put_nppy_mk + os.sep + nom_mk + '.csv', сsv_sp, separ='')
            except PermissionError as e:
                list_errs.append(
                    {'МК': nom_mk, 'Содержимое': f'Файл {path_csv!r} открыт или используется другой программой'})
                continue

            otmetka = "_".join([F.user_name(), F.now(), put_nppy_mk])
            if not CFG.Config.user_config.is_developer:
                custom_request_c = f'''UPDATE mk SET "Статус_ЧПУ" = ? WHERE "Пномер" = ?'''
            # spis = CSQ.list_from_db_sql_c(F.bdcfg('Naryad'), 'mk', False, True)
            perem = [otmetka, nom_mk]
            CSQ.custom_request_c(self.db_naryd, custom_request_c, hat_c=True, list_of_lists_c=perem)

        else:
            try:
                F.delete_dir_c(put_nppy_mk)  # 25.11.25
            except PermissionError as e:
                CQT.msgbox(f'Файл в {put_nppy_mk!r} открыт или используется другой программой')
                list_errs.append(
                    {'МК': nom_mk, 'Содержимое': f'Файл в {put_nppy_mk!r} открыт или используется другой программой'})
                continue

    if list_errs:
        correct_width = lambda tbl: [tbl.setRowHeight(row, 46) for row in
                                     range(tbl.rowCount())]  # type: QtWidgets.QTableWidget
        CQT.msgboxg_get_table_ok_inf(self, 'Ошибки при выгрузке dxf', dict_or_list=list_errs,
                                     func_oform_tbl=correct_width, show_filtr=False)
    F.open_dir_c(put)
    return True


def add_menu(self, *args):
    self.ui.action_style = QtWidgets.QMenu('Выбор темы', self.ui.menu)
    font = QtGui.QFont()
    font.setPointSize(16)
    self.ui.action_style.setFont(font)
    self.ui.action_dark = QtWidgets.QAction('Темная', self)
    self.ui.action_dark.triggered.connect(action_dark)
    self.ui.action_dark.setFont(font)
    self.ui.action_lite = QtWidgets.QAction('Светлая', self)
    self.ui.action_lite.triggered.connect(action_lite)
    self.ui.action_lite.setFont(font)
    self.ui.action_style.addAction(self.ui.action_dark)
    self.ui.action_style.addAction(self.ui.action_lite)
    self.ui.menu.addAction(self.ui.action_style.menuAction())


def load_dict_dse(db_dse, conn=''):
    poki = CFG.Config.place.poki
    custom_request_c = f'''SELECT "Номенклатурный_номер", "Наименование", "Номер_техкарты", "Код_ЕРП" FROM dse WHERE poki = {poki}'''
    if conn == '':
        conn_dse, cur_dse = CSQ.connect_bd(db_dse)
    rez = CSQ.custom_request_c(db_dse, custom_request_c, conn=conn_dse, hat_c=True, rez_dict=True, cur=cur_dse)
    if conn == '':
        CSQ.close_bd(conn_dse, cur_dse)
    DICT_NN_NTK = F.deploy_dict_c(rez, 'Номенклатурный_номер')
    return DICT_NN_NTK


def load_column_widths(self, tbl, only_nums: set[int] = None):
    return CQT.load_column_widths(self, tbl, tmp_dir(), only_nums=only_nums)


def _del_on_section_resized(self, *args):
    CQT.on_section_resized(self, tmp_dir(), *args)


def get_shablon_vidov(DICT_PROFESSIONS, name_key='nick_name'):
    dict_vid_rab = {
        DICT_PROFESSIONS[_][name_key]: {'sort': DICT_PROFESSIONS[_]['sort']} for
        _ in DICT_PROFESSIONS.keys()}

    dict_vid_rab = dict(sorted(dict_vid_rab.items(), key=lambda item: item[1]['sort']))
    list_vid_rab = list(dict_vid_rab.keys())
    return list_vid_rab

def load_tabel_workforce(db_kplan,DICT_PROFESSIONS,DICT_VID_RABOT, name_key = 'nick_name', poki = None):
    if poki is None:
        poki = CFG.Config.place.poki
    rez_tabel_workforce = CSQ.custom_request_c(db_kplan, f"""SELECT * FROM plan_tabel_workforce WHERE poki = {poki} """,rez_dict=True)
    dict_rez = dict()
    list_vid_rab = get_shablon_vidov(DICT_PROFESSIONS, name_key)
    dict_vid_rab = {k: 0 for k in list_vid_rab}
    for item in rez_tabel_workforce:
        if item['month'] not in dict_rez:
            dict_rez[item['month']] = copy.deepcopy(dict_vid_rab)
        vid_rab_nick = DICT_VID_RABOT[item['vid_rabot']][name_key]
        if vid_rab_nick in dict_rez[item['month']]:
            dict_rez[item['month']][vid_rab_nick] += item['normo_smen'] * 480

    return dict_rez


def tmp_dir():
    ima_module = F.name_of_executable_file_c().split('.')[0]
    if F.existence_file_c(os.sep.join([F.put_po_umolch(), 'mes_tmp'])) == False:
        F.create_dir_c(os.sep.join([F.put_po_umolch(), 'mes_tmp']))
    if F.existence_file_c(os.sep.join([F.put_po_umolch(), 'mes_tmp', ima_module])) == False:
        F.create_dir_c(os.sep.join([F.put_po_umolch(), 'mes_tmp', ima_module]))
    return os.sep.join([F.put_po_umolch(), 'mes_tmp', ima_module])


def tmp_mes_dir():
    if F.existence_file_c(os.sep.join([F.put_po_umolch(), 'mes_tmp'])) == False:
        F.create_dir_c(os.sep.join([F.put_po_umolch(), 'mes_tmp']))
    return os.sep.join([F.put_po_umolch(), 'mes_tmp'])


def load_theme(self):
    if F.existence_file_c(tmp_dir() + F.sep() + 'style.qss'):
        spis_korr = CQT.use_CSS_c(F.open_file_c(tmp_dir() + F.sep() + 'style.qss'))
        if spis_korr == '':
            return
        self.setStyleSheet("".join(spis_korr))


def action_dark(self):
    if F.existence_file_c("Config\\dark.qss"):
        F.copy_file_c("Config\\dark.qss", tmp_dir() + os.sep + 'style.qss')
        CQT.msgbox('Успешно, необходимо перезайти')


def action_lite(self):
    if F.existence_file_c("Config\\lite.qss"):
        F.copy_file_c("Config\\lite.qss", tmp_dir() + os.sep + 'style.qss')
        CQT.msgbox('Успешно, необходимо перезайти')


def accounting_work_rates_by_MK_c(self, spis_mk, nom_mk):  # где используется?
    nom_kol_nn = F.num_col_by_name_in_hat_c(spis_mk, 'Обозначение')
    nom_kol_naim = F.num_col_by_name_in_hat_c(spis_mk, 'Наименование')
    nom_kol_kol_det = F.num_col_by_name_in_hat_c(spis_mk, 'Сумм.Количество')
    spis_mk2 = spis_mk[:]

    conn1, cur1 = CSQ.connect_bd(F.bdcfg('db_dse'))

    for i in range(1, len(spis_mk)):

        """nom_tk = CSQ.find_in_db_c(F.bdcfg('db_dse'), 'dse', {'Номенклатурный_номер': spis_mk[i][nom_kol_nn].strip(),
                                                           'Наименование': spis_mk[i][nom_kol_naim].strip()},
                                ['Номер_техкарты'],all=False, conn=conn1, cur=cur1 )"""
        nom_tk = CSQ.custom_request_c(F.bdcfg('db_dse'), f"""SELECT "Номер_техкарты" FROM dse WHERE 
        "Номенклатурный_номер" = ? AND "Наименование" = ?;""",
                                      conn=conn1, cur=cur1, one=True, hat_c=True,
                                      list_of_lists_c=[spis_mk[i][nom_kol_nn].strip(),
                                                       spis_mk[i][nom_kol_naim].strip()])
        if nom_tk == None or nom_tk == False or len(nom_tk) == 1:
            CQT.msgbox(f'по МК{nom_mk}, {spis_mk[i][nom_kol_nn].strip()} '
                       f'{spis_mk[i][nom_kol_naim].strip()} отсутсвует в БД, необходимо обратиться к технологам')
            CSQ.close_bd(conn1, cur1)
            return
        nom_tk = nom_tk[0]
        putf = F.scfg('mk_data') + os.sep + nom_mk + os.sep + nom_tk + '_' + spis_mk[i][nom_kol_nn] + '.pickle'
        if F.existence_file_c(putf):
            sp_tk = F.open_file_c(putf, False, "|", pickl=True)
            grup = grouping_TK_by_work_centres_c(self, sp_tk, spis_mk[i][nom_kol_kol_det])
            metka = nom_kol_kol_det + 1
            for k in range(len(grup)):
                flag_rashod = False
                for j in range(metka, len(spis_mk[0]), 4):
                    spis_mk[i][j] = ""
                    if spis_mk[0][j] == grup[k][0]:
                        metka = j + 4
                        spis_mk[i][j] = 'Время: ' + str(grup[k][1]) + ' мин.' + '$' + 'Операции:' + '$' + str(
                            grup[k][2])
                        flag_rashod = True
                        break
                if flag_rashod == False:
                    CQT.msgbox('Не совпадают маршутры')
                    CSQ.close_bd(conn1, cur1)
                    return
    CSQ.close_bd(conn1, cur1)


def level_c(strok):
    n = 0
    for i in range(0, len(strok)):
        if strok[i] == " ":
            n += 1
        else:
            break
    return int(n / 4)


def level_decor_c(strok: str, ur: int, koef=4):
    return ' ' * ur * koef + strok.strip()


def formalize_MK_c(self, tabl_mk):
    shag = 15
    sp = CQT.list_from_wtabl_c(tabl_mk, "", True)
    nom_kol_kolich = F.num_col_by_name_in_hat_c(sp, "Количество")
    maxs = set()
    for i in range(1, len(sp)):
        maxs.add(level_c(sp[i][0]))
    maxc = max(maxs)
    for i in range(1, len(sp)):
        level_c_det = level_c(sp[i][0])
        for j in range(0, len(sp[i])):
            CQT.add_color_wtab_c(tabl_mk, i - 1, j, 0, 0, shag * maxc - shag * level_c_det)
    for i in range(1, len(sp)):
        for j in range(11, len(sp[i]), 4):
            CQT.add_color_wtab_c(tabl_mk, i - 1, j, 10, 10, 10)
            if sp[i][j] == '':
                for k in range(1, 4):
                    CQT.add_color_wtab_c(tabl_mk, i - 1, j + k, 10, 10, 10)
    tabl_mk.setColumnHidden(6, True)
    # komplekt
    for i in range(1, len(sp)):
        flag_gotova = True
        flag_brak = False
        for j in range(12, len(sp[i]), 4):
            if tabl_mk.item(i - 1, j).text() != '':
                if '(полный' in tabl_mk.item(i - 1, j).text():
                    CQT.add_color_wtab_c(tabl_mk, i - 1, j, 0, 127, 0)
                else:
                    CQT.add_color_wtab_c(tabl_mk, i - 1, j, 37, 17, 0)
            if tabl_mk.item(i - 1, j - 1).text() != "" and 'олный' not in tabl_mk.item(i - 1, j + 1).text():
                flag_gotova = False

            if tabl_mk.item(i - 1, j + 1).text() != '':
                arr = tabl_mk.item(i - 1, j + 1).text().strip().split('\n')
                set_sost = set()
                for k in range(len(arr)):
                    arr2 = arr[k].split(' ')
                    if len(arr2) < 2:
                        set_sost.add(1)
                    else:
                        set_sost.add(arr2[1])
                if 'компл.' in set_sost:
                    CQT.add_color_wtab_c(tabl_mk, i - 1, j + 1, 0, 127, 0)  # зеленый
                elif len(set_sost) == 1 and 'Выдан' in set_sost:
                    pass
                elif len(set_sost) == 1 and 'Создан' in set_sost:
                    pass
                else:
                    CQT.add_color_wtab_c(tabl_mk, i - 1, j + 1, 37, 17, 0)  # оранж

            if tabl_mk.item(i - 1, j + 2).text() != '':
                arr = tabl_mk.item(i - 1, j + 2).text().strip().split('\n')
                set_sost = set()
                CQT.add_color_wtab_c(tabl_mk, i - 1, j + 2, 0, 127, 0)  # зеленый
                for k in range(len(arr)):
                    arr2 = arr[k].split(' ')
                    if len(arr2) == 1:
                        set_sost.add('Исправимый')
                    else:
                        set_sost.add(arr2[1])
                if 'Неисп-мый' in set_sost:
                    CQT.add_color_wtab_c(tabl_mk, i - 1, j + 2, 200, 10, 10)  # красный
                    CQT.add_color_wtab_c(tabl_mk, i - 1, nom_kol_kolich, 200, 10, 10)  # красный
                    flag_brak = True
                if 'Исправимый' in set_sost:
                    CQT.add_color_wtab_c(tabl_mk, i - 1, j + 2, 37, 17, 0)  # оранж
                    CQT.add_color_wtab_c(tabl_mk, i - 1, nom_kol_kolich, 37, 17, 0)  # оранж
                    flag_brak = True
                '''
                if len(set_sost) == 1 and 'Исправлен' in set_sost:
                    CQT.add_color_wtab_c(tabl_mk, i - 1, j + 2, 0, 127, 0)  # зеленый
                if len(set_sost) == 1 and 'Изгот.вновь' in set_sost:
                    CQT.add_color_wtab_c(tabl_mk, i - 1, j + 2, 0, 127, 0)  # зеленый
                if len(set_sost) == 2 and 'Изгот.вновь' in set_sost and 'Исправлен' in set_sost:
                    CQT.add_color_wtab_c(tabl_mk, i - 1, j + 2, 0, 127, 0)  # зеленый
                if 'Неисп-мый' in set_sost:
                    CQT.add_color_wtab_c(tabl_mk, i - 1, j + 2, 200, 10, 10)  # красный
                    CQT.add_color_wtab_c(tabl_mk, i - 1, nom_kol_kolich, 200, 10, 10)  # красный
                    flag_brak = True
                else:
                    CQT.add_color_wtab_c(tabl_mk, i - 1, j+2, 37, 17, 0)# оранж
                    CQT.add_color_wtab_c(tabl_mk, i - 1, nom_kol_kolich, 37, 17, 0)  # оранж
'''
        if flag_brak == False:
            if flag_gotova == True:
                CQT.add_color_wtab_c(tabl_mk, i - 1, nom_kol_kolich, 0, 127, 0)  # зеленый


def list_of_tasks_by_ID_oper_c(mk, id, spis_op, nar, sp_jur, max_kol_vo, poln_kompl):
    sp = []
    fakt_kol = 0
    flag_kol = True
    slov = {}
    kol_nom_oper = F.num_col_by_name_in_hat_c(nar, 'N_операции')
    kol_nom_id = F.num_col_by_name_in_hat_c(nar, 'ID')
    kol_nom_chislo = F.num_col_by_name_in_hat_c(nar, 'Кол_во')
    kol_nom_zadanie_nar = F.num_col_by_name_in_hat_c(nar, 'Задание')
    kol_nom_status_nar = F.num_col_by_name_in_hat_c(nar, 'Стасус_наряда')
    kol_nom_ispr_act = F.num_col_by_name_in_hat_c(nar, 'Исправление_акт')
    for i in range(1, len(nar)):
        operac = nar[i][kol_nom_oper].strip()
        if str(nar[i][1]) == str(mk) and nar[i][kol_nom_id].strip() == str(id) and operac in spis_op:
            sost = 'Создан'
            if nar[i][17].strip() != '' or nar[i][18].strip() != '':
                sost = 'Выдан'
                # sp_jur = F.open_file_c(F.tcfg('BDzhurnal'),False,'|')
                fam = set()
                for j in range(len(sp_jur)):
                    if sp_jur[j][3] == nar[i][0]:
                        fam.add(sp_jur[j][4])
                fam = list(fam)
                if len(fam) != 0:
                    sost = 'Начат'
                    for j in range(len(sp_jur)):
                        if sp_jur[j][3] == nar[i][0] and sp_jur[j][8] == 'Завершен':
                            if nar[i][kol_nom_ispr_act] == "" and nar[i][kol_nom_status_nar] != 'Внеплана':
                                if operac in slov:
                                    slov[operac] += int(nar[i][kol_nom_chislo])
                                else:
                                    slov[operac] = int(nar[i][kol_nom_chislo])

                            fam.remove(sp_jur[j][4])
                            if len(fam) == 0:
                                sost = 'Завершен'
                                break
            sp.append(str(nar[i][0]) + ' ' + sost)
    for k in slov.keys():
        if slov[k] != max_kol_vo:
            flag_kol = False
    if len(slov) == 0:
        flag_kol = False
    if flag_kol == True and poln_kompl == True:
        sp.insert(0, 'Полный компл.')
    return sp


@CQT.onerror
def zapoln_tree_spiskom(self, spisok: list, list_user, tree, xml_head=None):  # 12.11.25
    tree.clear()
    n = 0
    max_ur = 0
    for i in range(0, len(spisok)):
        if spisok[i]['level_c'] > max_ur:
            max_ur = spisok[i]['level_c']

    list_obj_lvls = ["" for _ in range(max_ur + 1)]
    nk_naim = list_user.index('Наименование')
    nk_tip = list_user.index('Тип')

    for i in range(0, len(spisok)):
        ur = spisok[i]['level_c']
        print(i)
        if ur == 0:
            list_obj_lvls[ur] = QtWidgets.QTreeWidgetItem(tree)
        else:
            list_obj_lvls[ur] = QtWidgets.QTreeWidgetItem(list_obj_lvls[ur - 1])
        root = list_obj_lvls[ur]

        for pole in range(0, len(list_user)):
            if list_user[pole] in spisok[i]['data'].keys():
                root.setText(pole, str(spisok[i]['data'][list_user[pole]]))
                # if list_user[pole] == 'Тип':
                #    if str(spisok[i]['data'][list_user[pole]]) in self.TIP_NEGRUZ_DSE:
                #        root.setTextColor(nk_naim, QtGui.QColor(222,111,111))

            else:
                if list_user[pole] == 'Уровень':
                    root.setText(pole, str(ur))
                else:
                    root.setText(pole, '')

        tree.addTopLevelItem(root)
        tree.expandItem(root)
        tree.setCurrentItem(root)
        n += 1
    available_types = XML_get_unavailable_xml_types(xml_head)  # 12.11.25
    CQT.colors_into_tree_c(tree, available_types, nk_tip, 222, 111, 111, 255)


def grouping_TK_by_work_centres_c(self, tk, nn, ima):
    def get_norm_from_res(nn, ima, n_op):
        rez = 0
        for dse in self.res:
            if dse['Номенклатурный_номер'] == nn and dse['Наименование'] == ima:
                for oper in dse['Операции']:
                    if oper['Опер_номер'] == n_op:
                        return oper['Опер_Тшт']
        return 0

    spis = []
    flag = 0
    for itk in tk:
        if len(itk) == 21:
            if itk[20] == '0' and flag == 1:
                return spis
            if itk[20] == '0' and flag == 0:
                flag = 1
            if itk[20] == '1':
                rc = itk[4]
                n_op = itk[2]
                try:
                    vrem = get_norm_from_res(nn, ima,
                                             n_op)  # F.valm(itk[6]) + int(kol_det_vseg) * F.valm(itk[7]) * self.cr_mk_xml_koef_norm_time
                except:
                    CQT.msgbox('Не корректные данные')
                    return
                vrem = round(vrem, 1)

                if len(spis) > 0:
                    if spis[-1][0] == rc:
                        spis[-1][1] = round(spis[-1][1] + vrem)
                        spis[-1][2] += ';' + n_op
                    else:
                        spis.append([rc, vrem, n_op])
                else:
                    spis.append([rc, vrem, n_op])
    return spis


# ++ 30.06.2026

def __parse_registry_path(path: str):
    ROOTS = {
        "HKEY_LOCAL_MACHINE": winreg.HKEY_LOCAL_MACHINE,
        "HKLM": winreg.HKEY_LOCAL_MACHINE,
        "HKEY_CURRENT_USER": winreg.HKEY_CURRENT_USER,
        "HKCU": winreg.HKEY_CURRENT_USER,
        "HKEY_CLASSES_ROOT": winreg.HKEY_CLASSES_ROOT,
        "HKCR": winreg.HKEY_CLASSES_ROOT,
    }
    path = path.strip().strip('"').replace("/", "\\")
    root_name, subkey = path.split("\\", 1)
    root_name = root_name.upper()
    if root_name not in ROOTS:
        print(f"Неизвестный корень реестра: {root_name}")
        return None, None
    return ROOTS[root_name], subkey


def __run_docs_protocol_url(docs_url: str) -> str:
    """
        Принимает ссылку типа: docs:// и пытается запустить
        в случае успеха возвращает команду запуска
    """
    REG_PATH = r"HKEY_LOCAL_MACHINE\SOFTWARE\Classes\docs\shell\open\command"

    root, subkey = __parse_registry_path(REG_PATH)
    if root is None:
        return ''

    access_variants = [
        winreg.KEY_READ | winreg.KEY_WOW64_64KEY,
        winreg.KEY_READ | winreg.KEY_WOW64_32KEY,
        winreg.KEY_READ,
    ]

    for access in access_variants:
        try:
            with winreg.OpenKey(root, subkey, 0, access) as key:
                value, value_type = winreg.QueryValueEx(key, "")

                if value_type == winreg.REG_EXPAND_SZ:
                    value = os.path.expandvars(value)

                if value_type not in (winreg.REG_SZ, winreg.REG_EXPAND_SZ):
                    print(f"[read_default_registry_value] Ожидался REG_SZ, получен тип: {value_type}")
                command = value.replace('%1', docs_url)
                subprocess.Popen(command)
                return command

        except FileNotFoundError as e:
            print(e)
    return ''


# -- 30.06.2026

def run_link_DOCs_c(nn_det, naim, db_dse, link=''):
    """adres = \
    CSQ.find_in_db_c(F.bdcfg('db_dse'), 'dse', {'Номенклатурный_номер': nn_det, 'Наименование': naim}, ['Путь_docs'])[0][
        0]"""
    if link == '':
        adres = CSQ.custom_request_c(db_dse, f"""SELECT "Путь_docs" FROM dse WHERE 
                "Номенклатурный_номер" = '{nn_det}' and "Наименование" = '{naim}';""",
                                     one=True, hat_c=True)
        if adres == None or adres == False or len(adres) == 1:
            CQT.msgbox('Нет ссылки на ДСЕ в docs')
            return
        link = adres[-1][0]
    try:
        srv = link.split('/')[2]
        edit_key_winreg_hkey_current_user(r'SOFTWARE\Top Systems\T-FLEX DOCs 17\Rus\Connections', 'AutoConnect',
                                          'REG_DWORD', 0x00000001)
        edit_key_winreg_hkey_current_user(r'SOFTWARE\Top Systems\T-FLEX DOCs 17\Rus\Connections', 'LastServerAddress',
                                          'REG_SZ', srv)
    except:
        pass
    __run_docs_protocol_url(str(link))
    try:
        edit_key_winreg_hkey_current_user(r'SOFTWARE\Top Systems\T-FLEX DOCs 17\Rus\Connections', 'AutoConnect',
                                          'REG_DWORD', 0x00000000)
    except:
        pass
    return


def brak(text):
    if text == '':
        return False
    sp = text.split('\n')
    for i in range(len(sp)):
        if len(sp[i].split(' ')) > 1:
            sost = sp[i].split(' ')[1]
            if sost == 'Исправлен' or sost == 'Изгот.вновь':
                pass
            else:
                return True
        else:
            return True
    return False


def sost_vipolnenia(nom):
    if F.existence_file_c(F.scfg('mk_data') + os.sep + nom + '.txt') == False:
        CQT.msgbox('Не обнаружен файл ' + F.scfg('mk_data') + os.sep + nom + '.txt')
        return ""
    sp_det = F.open_file_c(F.scfg('mk_data') + os.sep + nom + '.txt', False, '|')
    nom_kol_summ = F.num_col_by_name_in_hat_c(sp_det, 'Сумм.Количество')
    if nom_kol_summ == None:
        CQT.msgbox('Не найдена колонка Сумм.Количество')
        return
    summ = 0
    summ_got = 0
    for i in range(1, len(sp_det)):
        for j in range(nom_kol_summ + 1, len(sp_det[i]), 4):
            if sp_det[i][j] != '':
                summ += float(sp_det[i][j].split(' ')[1])
                if 'Полный компл.' in sp_det[i][j + 2]:
                    if brak(sp_det[i][j + 3]) == False:
                        summ_got += float(sp_det[i][j].split(' ')[1])
    return str(round(summ, 1)), str(round(summ_got, 1))


def name_RC_by_code_c(sp, kod):
    for i in range(len(sp)):
        if sp[i][0] == kod:
            return sp[i][1]
    return 'None'


def set_state_of_MK_c(nom_mk, status):  # DELETE??????
    # rez = CSQ.update_bd_sql(F.bdcfg('Naryad'), 'mk',{'Прогресс':status},{'Пномер':int(nom_mk)})
    rez = CSQ.custom_request_c(F.bdcfg('Naryad'),
                               f"""UPDATE mk SET "Прогресс" = {status} WHERE "Пномер" = {int(nom_mk)}""")
    if rez == False:
        CQT.msgbox('Запрос на изменение Прогресса не выполнен')


def get_path_to_proj_NPPY_c(NP, PU, year_py: int = None, projects_localnet_path=None):
    if projects_localnet_path == None or projects_localnet_path == '':
        projects_localnet_path = CFG.Config.place.projects_localnet_path

    Proekt = NP.strip()
    PU = PU.strip()
    year_py_str = ''
    if year_py:
        year_py_str = str(year_py) + F.sep()
    if f'{CFG.Config.place.doc_prefix}0' not in PU and PU != "":
        return F.sep().join((CFG.Config.place.prefix_projects_localnet_path, PU))
    return F.sep().join((CFG.Config.place.prefix_projects_localnet_path,
                         projects_localnet_path + Proekt[:2],
                         Proekt, PU, str(year_py)
                         ))


def path_to_proj_NPPY_c(NP, PU, msg_gui=False, year_py: int = None, projects_localnet_path=None):
    if projects_localnet_path == None or projects_localnet_path == '':
        projects_localnet_path = CFG.Config.place.projects_localnet_path
    Proekt = NP.strip()
    PU = PU.strip()
    year_py_str = ''
    if year_py:
        year_py_str = str(year_py) + "\\"
    if f'{CFG.Config.place.doc_prefix}0' not in PU and PU != "":
        Put_k_pap = F.sep().join([CFG.Config.place.prefix_projects_localnet_path, PU])
        if os.path.exists(Put_k_pap) == True:
            return Put_k_pap

    def trying_exist(projects_localnet, Proekt):
        def trying_exist_year(projects_localnet_year):
            Put_k_pap = F.sep().join(
                [CFG.Config.place.prefix_projects_localnet_path, projects_localnet_year, Proekt, PU, year_py_str])
            if os.path.exists(Put_k_pap) == True:
                return Put_k_pap
            Put_k_pap = F.sep().join(
                [CFG.Config.place.prefix_projects_localnet_path, projects_localnet_year, Proekt, PU])
            if os.path.exists(Put_k_pap) == True:
                return Put_k_pap
            Put_k_pap = F.sep().join([CFG.Config.place.prefix_projects_localnet_path, PU])
            if os.path.exists(Put_k_pap) == True:
                return Put_k_pap
            Put_k_pap = F.sep().join([CFG.Config.place.prefix_projects_localnet_path, projects_localnet_year, Proekt])
            if os.path.exists(Put_k_pap) == True:
                return Put_k_pap
            return

        projects_localnet_year = projects_localnet + Proekt[:2]
        Put_k_pap = trying_exist_year(projects_localnet_year)
        if Put_k_pap:
            return Put_k_pap

        return

    Put_k_pap = trying_exist(projects_localnet_path, Proekt)
    if Put_k_pap == None and projects_localnet_path != CFG.Config.place.projects_localnet_path:
        Put_k_pap = trying_exist(CFG.Config.place.projects_localnet_path)
    if Put_k_pap:
        return Put_k_pap
    print('Не найдена папка для проекта ' + Proekt + ' ' + PU)
    if msg_gui:
        CQT.msgbox('Не найдена папка для проекта ' + Proekt + ' ' + PU, 'Ясно', time_life=3)


def upload_task_c(self, r, k, table_det):  # DELTE?????
    tabl_mk = table_det
    if tabl_mk.item(r, k).text() == "":
        return
    # tabl_sp_mk = self.ui.tableWidget_vibor_mk
    spis_nar = []
    text = tabl_mk.item(r, k).text().strip().split('\n')
    for item in text:
        arr = item.split(' ')
        if F.is_numeric(arr[0]) == True:
            spis_nar.append(arr[0])
    spisok_vivod = []
    # stroki_Zhur = F.open_file_c(F.tcfg('BDzhurnal'), False, "|", False, False)
    # stroki_Zhur = CSQ.list_from_db_sql_c(F.bdcfg('BDzhurnal'), 'users',hat_c=True)
    stroki_Zhur = CSQ.custom_request_c(F.bdcfg('BDzhurnal'), """SELECT * FROM users;""", hat_c=True)
    nom_kol_nom_nar = F.num_col_by_name_in_hat_c(stroki_Zhur, 'Номер_наряда')
    nom_kol_nom_Дата = F.num_col_by_name_in_hat_c(stroki_Zhur, 'Дата')
    nom_kol_nom_ФИО = F.num_col_by_name_in_hat_c(stroki_Zhur, 'ФИО')
    nom_kol_nom_Статус = F.num_col_by_name_in_hat_c(stroki_Zhur, 'Статус')
    for narad in spis_nar:
        for i in range(len(stroki_Zhur)):
            if stroki_Zhur[i][nom_kol_nom_nar] == int(narad):
                spisok_vivod.append(stroki_Zhur[i][nom_kol_nom_Дата] + " "
                                    + stroki_Zhur[i][nom_kol_nom_ФИО] + " " + stroki_Zhur[i][nom_kol_nom_Статус])
    CQT.msgbox('\n'.join(spisok_vivod))
    return


def name_RC_by_number_c(SPIS_RC, rc: str):
    # SPIS_RC = F.open_file_c(F.tcfg('bd_rab_c'), separ='|')
    if rc == '':
        return
    if SPIS_RC == ['']:
        return
    SLOV_RC = {}
    for i in SPIS_RC:
        if i[2] == "":
            SLOV_RC[i[0]] = f'{i[1]}'
        else:
            SLOV_RC[i[0]] = f'{i[1]}({i[2]})'
    if rc not in SLOV_RC.keys():
        return
    return SLOV_RC[rc]


def code_of_oper_by_name_c(SPIS_OP, ima: str):
    # SPIS_OP = F.open_file_c(F.scfg('bd_rab_c') + F.sep() + 'kod_oper.txt', separ='|')
    rez = ''
    for i in range(len(SPIS_OP)):
        if SPIS_OP[i][1] == ima:
            rez = SPIS_OP[i][0]
            break
    return rez


def code_of_mashine_by_name_c(SPIS_OB, ima: str):
    # SPIS_OB = F.open_file_c(F.scfg('bd_rab_c') + F.sep() + 'bd_oborud.txt', separ='|')
    rez = ''
    for i in range(len(SPIS_OB)):
        if SPIS_OB[i][1] == ima:
            rez = SPIS_OB[i][0]
            break
    return rez


def ima_prof_by_code_c(SPIS_PROF, kod: str):
    # SPIS_PROF = F.open_file_c(F.scfg('bd_rab_c') + F.sep() + 'bd_prof.txt', separ='|')
    rez = ''
    for i in range(len(SPIS_PROF)):
        if SPIS_PROF[i][0] == str(kod):
            rez = SPIS_PROF[i][1]
            break
    return rez


def emploee_from_username(dict_empl: dict, username: str) -> str:
    '''fio from username'''
    first_letter_name, second_name = username.split('.')
    first_letter_name_rus = F.to_cirillic(first_letter_name)
    second_name_rus = F.to_cirillic(second_name)
    for user in dict_empl.keys():
        if len(user.split(' ')) != 3:
            continue
        name_user, second_name_user, third_name_user = user.split(' ')
        if name[0] == first_letter_name_rus and second_name_rus == second_name:
            return user
    return


def weight_MK_c(nom_mk: int):
    ceha = {}
    spis_sod_mk = F.open_file_c(F.scfg('mk_data') + os.sep + str(nom_mk) + '.txt', separ='|')
    n_k_sumkol = F.num_col_by_name_in_hat_c(spis_sod_mk, 'Сумм.Количество')
    for i in range(1, len(spis_sod_mk)):
        for j in range(n_k_sumkol + 1, len(spis_sod_mk[0]), 4):
            if spis_sod_mk[i][j] != '':
                tme = spis_sod_mk[i][j].split()[1]
                if spis_sod_mk[0][j] not in ceha:
                    ceha[spis_sod_mk[0][j]] = [0, 0]
                ceha[spis_sod_mk[0][j]][1] += F.valm(tme)
                if 'Полный компл.' not in spis_sod_mk[i][j + 2] or \
                        brak(spis_sod_mk[i][j + 3]) == True:
                    ceha[spis_sod_mk[0][j]][0] += F.valm(tme)
    return ceha


def prof_by_code_c(kod, sp_bd_prof):
    for i in range(len(sp_bd_prof)):
        if sp_bd_prof[i][0] == kod:
            return sp_bd_prof[i][1]


def code_by_prof_c(prof, sp_bd_prof):
    if sp_bd_prof == ['']:
        CQT.msgbox('Не найден sp_bd_prof')
        return
    for i in range(len(sp_bd_prof)):
        if sp_bd_prof[i][1] == prof:
            return sp_bd_prof[i][0]


def material_supply_c(self, nom_mk):
    tbl = self.ui.tbl_mat_komp
    CQT.clear_tbl(tbl)
    spis = [['РЦ', "Этап", "Материал", "Норма", "Срок обеспечения"]]
    CQT.fill_wtabl_old_c(self, spis, tbl, separ='', isp_hat_c=True)


def name_by_empl_c(emp: str):
    emp = emp.replace(',', ' ')
    return ' '.join(emp.split()[:3])


def job_post_by_empl_c(emp: str):
    emp = emp.replace(',', ' ')
    return emp.split()[3]


def empol_by_name_c(self, ima: str):
    if type(self) is type([]):
        spis = self
    else:
        spis = self.SPIS_EMPLOEE
    for item in spis:
        if ima == ' '.join(item[:3]):
            return ','.join(item[:4])


def check_actual_parol(fio):
    if fio == '':
        return True
    if F.existence_file_c(F.pcfg('Riba')) == False:
        CQT.msgbox('Не найден файл паролей')
        return
    spis = F.load_file_pickle(F.pcfg('Riba'))
    for i in range(len(spis)):
        if shifr(fio.strip()) in spis[i][0].strip():
            if len(spis[i]) == 2:
                return False
            try:
                if F.add_months(spis[i][2], 1) < F.now(''):
                    return False
            except:
                return False
            return True
    return True


def confirm_private_parol_c(FIO, Pred_parol):
    parol = None
    if F.existence_file_c(F.pcfg('Riba')) == False:
        CQT.msgbox('Не найден файл паролей')
        return None
    spis = F.load_file_pickle(F.pcfg('Riba'))
    for i in range(len(spis)):
        log = spis[i][0]
        par = spis[i][1]
        if shifr(FIO.strip()) in log.strip():
            parol = par
            break
    if parol == None:
        return None
    if parol == shifr(Pred_parol):
        return True
    else:
        return False


def shifr(password):
    pass_hash = hashlib.md5(password.encode('utf-8')).hexdigest()
    return pass_hash


def calc_productivity_cabotki(data, db_users, db_naryad, db_act, spis_empolee):
    # test 25.08.2022 po pologeniy
    KOEF_SVERHNORMI = 1.5
    try:
        metka = ''
        metka = 'расчет дат'
        # print(F.now())
        nach = VIR.start_of_period_c(data)
        konec = VIR.end_of_period_c(data)
        metka = 'загрузка табеля'
        table_name = nach.split()[0].replace('-', '_')
        custom_request_c = F'''SELECT * FROM "mtdz_{table_name}";'''
        tabel = CSQ.custom_request_c(db_users, custom_request_c)
        if tabel == '':
            print('Не найден табель')
            raise ValueError('Err')
        metka = 'список работ за месяц'
        conn, cur = CSQ.connect_bd(db_naryad)
        list_of_completed_task_per_month_c = VIR.list_of_completed_task_per_month_c(db_naryad, nach, konec, conn)
        CSQ.close_bd(conn, cur)
        metka = 'список работников за месяц'
        nk_fio = F.num_col_by_name_in_hat_c(list_of_completed_task_per_month_c, 'ФИО')
        spis_rab_za_mes = list(set(x[nk_fio] for x in list_of_completed_task_per_month_c[1:]))
        metka = 'расчет часов'
        itog = [['ФИО', "Должность", "Итог", 'Брак', 'Наряды', "Сумма_теор_часов", 'Вычет', "сумма_часов_по_табелю"]]
        for i in range(len(spis_rab_za_mes)):
            itog = VIR.add_emploee_into_list_c(list_of_completed_task_per_month_c, spis_rab_za_mes[i], itog, tabel,
                                               spis_empolee, KOEF_SVERHNORMI)
            if itog == None:
                raise ValueError('')
        metka = 'учет брака'
        list_of_defects_per_months_c = VIR.list_of_defects_per_months_new_c(db_act, nach, konec)
        metka = 'вычет табеля'
        nk_pnom = F.num_col_by_name_in_hat_c(list_of_defects_per_months_c, 'Пномер')
        nk_nomnar = F.num_col_by_name_in_hat_c(list_of_defects_per_months_c, 'Номер_наряда')
        nk_katbr = F.num_col_by_name_in_hat_c(list_of_defects_per_months_c, 'Категория_брака')
        nk_vichet_itog = F.num_col_by_name_in_hat_c(itog, 'Вычет')
        nk_itog_itog = F.num_col_by_name_in_hat_c(itog, 'Итог')
        nk_fio_itog = F.num_col_by_name_in_hat_c(itog, 'ФИО')
        conn, cur = CSQ.connect_bd(db_naryad)
        for i in range(1, len(list_of_defects_per_months_c)):
            itog = VIR.apply_defects_on_list_emploee_new_c(str(list_of_defects_per_months_c[i][nk_pnom]),
                                                           list_of_defects_per_months_c[i][nk_nomnar],
                                                           list_of_defects_per_months_c[i][nk_katbr], itog, conn)
        CSQ.close_bd(conn, cur)
        metka = 'фильтр'
        for i in range(1, len(itog)):
            if itog[i][nk_vichet_itog] != "":
                itog[i][nk_vichet_itog] = itog[i][nk_vichet_itog][:-1]
        metka = 'сортировка'
        itog.pop(0)
        itog.sort(key=lambda x: x[nk_itog_itog], reverse=True)
        itog.insert(0, ['fio', 'dol', 'prc', 'e_prc', 'sp_nar', 'summ_chas', 'sp_act', 'stavka_tab_chas'])
        metka = 'формировка сообщения'
        return itog, metka
    except:
        return '', metka


def move_del_journals(del_pks: tuple[int], action: str):  # 28.04.2026
    tuple_del = ",".join(tuple(str(_) for _ in del_pks))
    attrs = (
        'base_ERP',
        'Минут_выгружено_ЕРП',
        'Файл_выгрузки_ЕРП',
        'ФИО_выгрузки_ЕРП',
        'Дата_выгрузки_ЕРП',
        'Ном_заверш',
        'Примечание',
        'Статус',
        'Подытог_нормы',
        'Подытог',
        'ФИО',
        'Номер_наряда',
        'Штамп',
        'Дата',
        'Пномер'
    )
    str_attrs = ','.join(attrs)
    CSQ.custom_request_c(CFG.Config.project.db_naryad,
                         f'INSERT INTO journal_del({str_attrs}) SELECT {str_attrs} FROM jurnal WHERE "Пномер" IN ({tuple_del})')
    CSQ.custom_request_c(CFG.Config.project.db_naryad,
                         f'UPDATE journal_del SET "СобытиеУдаления" = {action!r} WHERE "Пномер" in ({tuple_del})')
    CSQ.custom_request_c(CFG.Config.project.db_naryad, f"""DELETE FROM jurnal WHERE "Пномер" in ({tuple_del})""")


def check_and_fix_double_narayds(db_naryad, conn, cur):
    last_month = F.now("") - relativedelta(months=1)
    data_nach = F.start_end_dates_c(last_month, '', 'm', "%Y-%m-%d %H:%M:%S")[1]
    query = f"""
        SELECT Номер_наряда || " " || ФИО as ФИО, Статус, Пномер 
        FROM jurnal WHERE datetime(jurnal.Дата) > datetime("{data_nach}") ORDER BY datetime(Дата);"""  # 02.02.2026
    list_for_check = CSQ.custom_request_c(db_naryad, query, conn=conn, cur=cur, rez_dict=True)
    list_for_del = []
    for i, line in enumerate(list_for_check):
        if line['Статус'] == "Начат":
            fio = line['ФИО']
            for j in range(i + 1, len(list_for_check)):
                if list_for_check[j]['ФИО'] == fio:
                    if list_for_check[j]['Статус'] == "Начат":
                        list_for_del.append(list_for_check[j]['Пномер'])
                    else:
                        break
    if len(list_for_del):
        tuple_del = ",".join(tuple(str(_) for _ in list_for_del))
        move_del_journals(list_for_del,
                          f'[{F.name_of_executable_file_c()}] - [Cust_mes.check_and_fix_double_narayds]')  # 28.04.2026
        # CSQ.custom_request_c(db_naryad, f"""DELETE FROM jurnal WHERE Пномер in ({tuple_del})""")
        print()
        print(f'{F.now()} УДАЛЕНИЕ НАРЯДОВ {tuple_del} ЗАДВОЕНЫ НАЧАЛА')
        print()  # 02.02.2026
    query = f"""
        SELECT Дата, Номер_наряда || " " || ФИО, Пномер, COUNT(*) AS CNT
        FROM (
            SELECT * FROM jurnal 
            WHERE jurnal.Статус = "Завершен" 
                and datetime(jurnal.Дата) > datetime("{data_nach}")
                ORDER BY datetime(jurnal.Дата) DESC) 
            GROUP BY Номер_наряда || " " || ФИО 
            HAVING COUNT(*) > 1 
            ORDER BY datetime(Дата) DESC"""
    list_for_check = CSQ.custom_request_c(db_naryad, query, conn=conn, cur=cur, rez_dict=True)
    for line in list_for_check:
        CSQ.custom_request_c(db_naryad,
                             f"""UPDATE jurnal SET Статус = 'Приостановлен' WHERE Пномер = {line['Пномер']};""")


def check_and_fix_confirm_execute_dates_c(db_naryad, conn, cur):
    query = f"""SELECT * FROM jurnal WHERE jurnal.Номер_наряда in (
SELECT naryad.Пномер FROM naryad WHERE naryad.Подтвержд_вып = 1 and naryad.Подтвержд_вып_дата = "") and jurnal.Статус = "Завершен";"""
    list_for_check = CSQ.custom_request_c(db_naryad, query, rez_dict=True)
    set_nar = list({_['Номер_наряда'] for _ in list_for_check})

    for nnar in set_nar:
        max_date = '2000-10-24 14:16:32'

        for item in list_for_check:
            if item['Номер_наряда'] == nnar:
                if F.strtodate(item['Дата']) > F.strtodate(max_date):
                    max_date = item['Дата']
        CSQ.custom_request_c(db_naryad,
                             f"""UPDATE naryad SET "Подтвержд_вып_дата" = '{max_date}' WHERE Пномер = {nnar}""")


def check_and_fix_broken_narayds(db_naryad, conn, cur):
    print(f'+++++++ контроль плохих нарядов')

    last_month = F.now("") - relativedelta(months=1)
    data_nach = F.start_end_dates_c(last_month, '', 'm', "%Y-%m-%d %H:%M:%S")[1]

    def add_rec_task_c(db_naryad, conn, cur):
        # ищет в журнал сроки где начат и 0 и если далее есть пауза или завершен то ставит  сумму и дописывает в наряд если завершен
        print(f'Дозапись нарядов где по журналу завершено или пауза:')
        query = f"""
            SELECT Пномер, Штамп, Номер_наряда, ФИО, Подытог, Статус 
            FROM jurnal 
            WHERE Номер_наряда in (
                SELECT Номер_наряда 
                FROM jurnal 
                WHERE Подытог = 0 
                    AND Статус = "Начат" 
                    AND datetime(jurnal.Дата) > datetime("{data_nach}")) ORDER BY datetime(Дата)"""  # 08.02.2026
        list_for_check = CSQ.custom_request_c(db_naryad, query, conn=conn, cur=cur, rez_dict=True)
        if list_for_check == False:
            return
        for i, item in enumerate(list_for_check):
            if item['Подытог'] == 0 and item['Статус'] == 'Начат':
                nnar = item['Номер_наряда']
                fio = item['ФИО']
                tsht1 = F.fromdateshtamp(item['Штамп'], '')

                fl_find = False
                if i == len(list_for_check) - 1:
                    break
                for j in range(i + 1, len(list_for_check)):
                    if list_for_check[j]['Номер_наряда'] == nnar and list_for_check[j]['ФИО'] == fio and \
                            list_for_check[j]['Статус'] != 'Начат':
                        # ==========precalc_time==========
                        date_diff = F.fromdateshtamp(list_for_check[j]['Штамп'], '') - tsht1
                        poditog = round(date_diff.total_seconds() / 60)
                        poditog = 1 if poditog < 1 else poditog
                        CSQ.custom_request_c(db_naryad,
                                             f'''UPDATE jurnal SET "Подытог" = {poditog} WHERE "Пномер" = {item['Пномер']}''',
                                             conn=conn, cur=cur)
                        print(f'Обновлен подытог {poditog} для {fio} Наряд№ {nnar}')
                        list_for_check[i]['Подытог'] = poditog
                        if list_for_check[j]['Статус'] == 'Завершен':
                            summ = 0
                            for item_3 in list_for_check:
                                if item_3['Номер_наряда'] == nnar and item_3['ФИО'] == fio:
                                    summ += item_3['Подытог']
                            CSQ.custom_request_c(db_naryad,
                                                 f'''UPDATE naryad SET "Фвремя" = {summ} WHERE "Пномер" = {nnar} AND "ФИО" = '{fio}' ''',
                                                 conn=conn, cur=cur)
                            CSQ.custom_request_c(db_naryad,
                                                 f'''UPDATE naryad SET "Фвремя2" = {summ} WHERE "Пномер" = {nnar} AND "ФИО2" = '{fio}' ''',
                                                 conn=conn, cur=cur)
                            print(f'    Обновлен наряд {nnar} для {fio} под завершение суммой {summ}')
                        break
        print(f'====================')

    def fix_not_matched_pauz_and_ends(db_naryad, conn, cur):
        print(f'Правка начал на 0 не завершенных и не пауз:')
        query = f"""SELECT Пномер, Штамп, Номер_наряда, ФИО, Подытог, Статус FROM jurnal WHERE 
        Номер_наряда not in (
            SELECT DISTINCT Номер_наряда 
            FROM jurnal 
            WHERE Статус = 'Завершен' and datetime(jurnal.Дата) >= datetime("{data_nach}")) and datetime(Дата) >= datetime("{data_nach}") ORDER BY DATETIME(Дата)"""
        list_for_check = CSQ.custom_request_c(db_naryad, query, conn=conn, cur=cur, rez_dict=True)
        for i, item in enumerate(list_for_check):
            if item['Подытог'] != 0 and item['Статус'] == 'Начат':
                fl = False
                for j in range(i, len(list_for_check)):
                    if item['ФИО'] == list_for_check[j]['ФИО'] and item['Номер_наряда'] == list_for_check[j][
                        'Номер_наряда'] and list_for_check[j]['Статус'] != 'Начат':
                        fl = True
                if fl == False:
                    fact = ''
                    query = f"""SELECT "ФИО", "Фвремя", "ФИО2", "Фвремя2" FROM naryad WHERE "Пномер" = {item['Номер_наряда']}"""
                    fact_query = CSQ.custom_request_c(db_naryad, query, rez_dict=True, one=True)
                    if fact_query['ФИО'] == item['ФИО']:
                        fact = fact_query['Фвремя']
                    if fact_query['ФИО2'] == item['ФИО']:
                        fact = fact_query['Фвремя2']
                    if fact != '':
                        query = f"""SELECT SUM("Подытог") FROM jurnal WHERE "Номер_наряда" = {item['Номер_наряда']} and "ФИО" = '{item['ФИО']}';"""
                        rez = CSQ.custom_request_c(db_naryad, query, rez_dict=True, one=True)
                        summa = rez['SUM(Подытог)']
                        if summa != fact:
                            CSQ.custom_request_c(db_naryad,
                                                 f'''UPDATE naryad SET "Фвремя" = {summa} WHERE "Пномер" = {item['Номер_наряда']} AND "ФИО" = '{item['ФИО']}'; ''')
                            CSQ.custom_request_c(db_naryad,
                                                 f'''UPDATE naryad SET "Фвремя2" = {summa} WHERE "Пномер" = {item['Номер_наряда']} AND "ФИО2" = '{item['ФИО']}'; ''')
                            print(
                                f"      Обновлена сумма {summa} для {item['ФИО']} Наряд№ {item['Номер_наряда']}")
                        status = 'Завершен'
                    else:
                        status = 'Приостановлен'
                    date = F.fromdateshtamp(item['Штамп'], '')
                    date_end = F.datetostr(F.date_add_time(date, '', "", minutes=item['Подытог']))
                    shtamp = F.shtamp_from_date(date_end)
                    stroka = [date_end, shtamp, item['Номер_наряда'], item['ФИО'], 0,
                              'Завершен', 'Исправлено автоматически', '']
                    # CSQ.add_line_into_db_sql_c(self.db_naryd, 'jurnal', [stroka],conn=conn)
                    CSQ.custom_request_c(db_naryad, f"INSERT INTO jurnal "
                                                    '("Дата", "Штамп", "Номер_наряда","ФИО","Подытог","Статус","Примечание","Ном_заверш")'
                                                    f" VALUES  (?,?,?,?,?,?,?,?)", list_of_lists_c=[stroka],
                                         conn=conn, cur=cur)
                    print(f"   для {item['ФИО']} Наряд№ {item['Номер_наряда']} проставлено {status}")

        print(f'====================')

    def fix_broken_nar(db_naryad, conn, cur, fio_, time_):
        # ищет в нарядах те где фио не пусто а время факт пусто, если в журнале есть завершенные то суммирует подытоги и ставит в наряд
        print(f'Простановка времени в наряды в завершенных по журналу:')
        query = f"""SELECT Пномер, {fio_} FROM naryad WHERE {fio_} != '' and {time_} = '' AND Пномер in
                 (SELECT Номер_наряда FROM jurnal WHERE datetime(jurnal.Дата) > datetime("{data_nach}"))"""
        list_nar1 = CSQ.custom_request_c(db_naryad, query, conn=conn, cur=cur, rez_dict=True)
        list_nar_clear = []
        for i in range(len(list_nar1)):
            list_nar_clear.append(list_nar1[i]['Пномер'])
        list_nar_clear = ', '.join(str(nar) for nar in list_nar_clear)
        list_jurnal = CSQ.custom_request_c(db_naryad, f"""SELECT Номер_наряда, ФИО, Подытог, Статус from jurnal 
            WHERE Номер_наряда in ({list_nar_clear})  and datetime(jurnal.Дата) > datetime("{data_nach}") ORDER BY Дата ASC;""",
                                           conn=conn, cur=cur, rez_dict=True)
        for i in range(len(list_nar1)):
            fio = list_nar1[i][f'{fio_}']
            nnar = list_nar1[i]['Пномер']
            summ_pditog = 0
            for j in range(len(list_jurnal)):
                if list_jurnal[j]['Номер_наряда'] == nnar and list_jurnal[j]['ФИО'] == fio and list_jurnal[j][
                    'Статус'] == 'Завершен':
                    for k in range(j - 1, -1, -1):
                        if list_jurnal[k]['Статус'] == 'Начат' and list_jurnal[k]['Номер_наряда'] == nnar and \
                                list_jurnal[k]['ФИО'] == fio:
                            summ_pditog += list_jurnal[k]['Подытог']
            if summ_pditog > 0:
                CSQ.custom_request_c(db_naryad,
                                     f"""UPDATE naryad SET {time_} = {summ_pditog} WHERE "Пномер" = {nnar} AND  "{fio_}" = '{fio}'""",
                                     conn=conn, cur=cur)
        print(f'====================')

    add_rec_task_c(db_naryad, conn, cur)
    fix_broken_nar(db_naryad, conn, cur, 'ФИО', 'Фвремя')
    fix_broken_nar(db_naryad, conn, cur, 'ФИО2', 'Фвремя2')
    # fix_not_matched_pauz_and_ends(db_naryad,conn,cur)

    print(f'===========================')


def calc_and_fill_weight_by_xml_and_res(self, db_resxml, bd_naryad, bd_mat, nom_mk, kol_vo_izd, DICT_FILTR='',
                                        DICT_MAT=''):
    def calc_and_fill_weight_by_xml(self, db_resxml, nom_mk, kol_vo_izd, bd_naryad):
        ves_xml = 0
        query = f'''SELECT data, Head FROM xml
                                           WHERE "Номер_мк" = {int(nom_mk)}
                                                       '''
        rez_xml = CSQ.custom_request_c(db_resxml, query)
        xml = rez_xml[-1][0]
        xml_head = rez_xml[-1][1]
        if xml == '':
            if not CQT.msgboxgYN(f'{nom_mk} нет ХМЛ, Была ли создана вручную?'):
                return False
            ves_list = CSQ.custom_request_c(self.bd_naryad,
                                            f"""SELECT "Пномер","Вес" FROM mk WHERE "Пномер" = {nom_mk}""",
                                            rez_dict=True)
            CSQ.custom_request_c(bd_naryad,
                                 f"""UPDATE mk SET xml = {round(ves_list[0]['Вес'], 2)} WHERE "Пномер" = {nom_mk}""")
            return True
        else:
            res_new = podgotovka_xml(self, XML.spisok_iz_xml(str_f=xml))
            for item_xml in res_new:
                mat = item_xml['data']['Масса/М1,М2,М3'].split('/')
                if 'Тип' in item_xml['data']:
                    if mat[1] != '' and item_xml['data']['Тип'] == 'Деталь':
                        ves_xml += F.valm(mat[0]) * F.valm(item_xml['data']['Количество на изделие']) * kol_vo_izd
                else:
                    pass
                    if mat[1] != '' and item_xml['data']['Покупное изделие'] != '1':
                        ves_xml += F.valm(mat[0]) * F.valm(
                            item_xml['data']['Количество на изделие']) * kol_vo_izd
            CSQ.custom_request_c(bd_naryad, f"""UPDATE mk SET xml = {round(ves_xml, 2)} WHERE "Пномер" = {nom_mk}""")
            return True
            # list_tmp = [[_['ID'],_['data']['Тип'],_['data']['Наименование'], "         Вес: " + str(F.valm(_['data']['Масса'])*F.valm(_['data']['Количество на изделие'])*kol_vo_izd)] for _ in res_new if _['data']['Тип'] not in  ('Сборочная единица','Деталь')]
            # sum([_[3] for _ in list_tmp])

    def calc_and_fill_weight_by_res(self, db_resxml, nom_mk, DICT_FILTR, list_hz_mat, DICT_MAT):
        ves_res = 0
        ves_res_list = 0
        LIST_ED_IZM_MAT = ['Килограмм', 'кг']
        # month = F.datetostr(F.strtodate(item['Дата_завершения']),"%Y-%m")

        res = CSQ.custom_request_c(db_resxml, f'''SELECT data FROM res WHERE "Номер_мк" = {nom_mk};''', hat_c=False,
                                   one=True)
        if res == False:
            CQT.msgbox(f'ОШибка')
            return
        try:
            res = F.from_binary_pickle(res[-1][0])
            for dse in res:
                kol = dse['Количество']
                for oper in dse['Операции']:
                    for mat in oper['Материалы']:
                        if mat['Мат_ед_изм'] not in LIST_ED_IZM_MAT and mat['Мат_код'] not in DICT_FILTR:
                            list_hz_mat.append(f"{F.valm(mat['Мат_норма'])} {mat['Мат_ед_изм']} "
                                               f"{mat['Мат_наименование']} {mat['Мат_код']}     "
                                               f"опер: {oper['Опер_наименование']}     "
                                               f"дет: {dse['Наименование']} {dse['Номенклатурный_номер']}")

                        if mat['Мат_ед_изм'] in LIST_ED_IZM_MAT:
                            ves_res += F.valm(mat['Мат_норма'])
                            # print(f"{F.valm(mat['Мат_норма'])} опер {oper['Опер_наименование']} дет {dse['Наименование']}")
                            if mat['Мат_код'] in DICT_MAT and DICT_MAT[mat['Мат_код']]['П5'] == '1':
                                if DICT_MAT[mat['Мат_код']]['П6'] != '':
                                    ves_res_list += F.valm(mat['Мат_норма'])
            CSQ.custom_request_c(self.bd_naryad,
                                 f"""UPDATE zagot SET "Вес_по_рес" = {round(ves_res_list, 2)} WHERE "Ном_МК" = {nom_mk}""")
            # CSQ.custom_request_c(self.bd_naryad, f"""UPDATE mk SET Ресурсная = "" WHERE Пномер = {nom_mk}""")
            CSQ.custom_request_c(self.bd_naryad,
                                 f"""UPDATE mk SET "Вес" = {round(ves_res, 2)} WHERE "Пномер" = {nom_mk}""")
        except:
            print(f'Некорректные данные рес {nom_mk}')
        return list_hz_mat

    try:
        if DICT_FILTR == "":
            DICT_FILTR =  F.deploy_dict_c(
            CSQ.custom_request_c(bd_mat, f"""SELECT s_num, kod FROM complex_filtr""", rez_dict=True), 'kod')
        if DICT_MAT == "":
            DICT_MAT = F.deploy_dict_c(
            CSQ.custom_request_c(bd_mat, f"""SELECT Код, П5, П6 FROM nomen""", rez_dict=True),
            'Код')
        list_hz_mat = []
        if not calc_and_fill_weight_by_xml(self, db_resxml, nom_mk, kol_vo_izd, bd_naryad):
            pass
        list_hz_mat = calc_and_fill_weight_by_res(self, db_resxml, nom_mk, DICT_FILTR, list_hz_mat, DICT_MAT)
    except:
        return False
    return True


def calc_productivity_c(data, db_users, db_naryad, db_act, db_kplan, DICT_EMPLOEE, DICT_PRICE_BRAK, konec=None,
                        CALC_BASE_ONLY_PREM=True, additional_fix=True, podrazdelenie=None, organization=None):
    def get_dict_masters(spis_rc: list, podrazdelenie):
        DICT_MASTERS = dict()
        LIST_EXCLUDE = ('', '-', '+')
        for item in spis_rc:
            if 'мастер' in item['Прозвище'].lower():
                list_sm = item['Примечание'].split("$")
                count_sm = len(list_sm)
                if count_sm >= 1 and item['ФИО_1см'] != '' and item['ФИО_1см'] in DICT_EMPLOEE and \
                        DICT_EMPLOEE[item['ФИО_1см']]['Подразделение'] == podrazdelenie:
                    if item['ФИО_1см'] not in LIST_EXCLUDE:
                        if item['ФИО_1см'] not in DICT_MASTERS:
                            DICT_MASTERS[item['ФИО_1см']] = {'Смены': [list_sm[0]],
                                                             'Подразделение':
                                                                 DICT_EMPLOEE[item['ФИО_1см']]['Подразделение'],
                                                             'Вычет': 0, 'Число_браков': 0, 'Выработка_смены': 0,
                                                             'Число_сотрудников': 0, 'Вес': 0, 'Ставка_таб': 0}
                        else:
                            DICT_MASTERS[item['ФИО_1см']]['Смены'].append(list_sm[0])
                if count_sm >= 2 and item['ФИО_2см'] != '' and item['ФИО_2см'] in DICT_EMPLOEE and \
                        DICT_EMPLOEE[item['ФИО_2см']]['Подразделение'] == podrazdelenie:
                    if item['ФИО_2см'] not in LIST_EXCLUDE:
                        if item['ФИО_2см'] not in DICT_MASTERS:
                            DICT_MASTERS[item['ФИО_2см']] = {'Смены': [list_sm[1]],
                                                             'Подразделение': DICT_EMPLOEE[item['ФИО_2см']][
                                                                 'Подразделение'],
                                                             'Вычет': 0, 'Число_браков': 0, 'Выработка_смены': 0,
                                                             'Число_сотрудников': 0, 'Вес': 0, 'Ставка_таб': 0}
                        else:
                            DICT_MASTERS[item['ФИО_2см']]['Смены'].append(list_sm[1])
                if count_sm >= 3 and item['ФИО_3см'] != '' and item['ФИО_3см'] in DICT_EMPLOEE and \
                        DICT_EMPLOEE[item['ФИО_3см']]['Подразделение'] == podrazdelenie:
                    if item['ФИО_3см'] not in LIST_EXCLUDE:
                        if item['ФИО_3см'] not in DICT_MASTERS:
                            DICT_MASTERS[item['ФИО_3см']] = {'Смены': [list_sm[2]],
                                                             'Подразделение': DICT_EMPLOEE[item['ФИО_3см']][
                                                                 'Подразделение'],
                                                             'Вычет': 0, 'Число_браков': 0, 'Выработка_смены': 0,
                                                             'Число_сотрудников': 0, 'Вес': 0, 'Ставка_таб': 0}
                        else:
                            DICT_MASTERS[item['ФИО_3см']]['Смены'].append(list_sm[2])
        return DICT_MASTERS

    double_pay_holydays = True

    metka = 'расчет дат'
    nach = VIR.start_of_period_c(data)
    if konec == None:
        konec = VIR.end_of_period_c(data)
    metka = 'загрузка табеля'
    table_name = nach.split()[0].replace('-', '_')
    custom_request_c = F'''SELECT * FROM mtdz_{table_name}'''
    tabel = CSQ.custom_request_c(db_users, custom_request_c)
    if not tabel:
        print('Не найден табель ')
        raise ValueError('Err')
    metka = 'список работ за месяц'
    # 19.05.2026
    spis_jur_full, dict_per_month_all_state_from_jur = VIR.list_per_month_new_c(db_naryad, nach, konec, db_kplan,
                                                                                db_users,
                                                                                podrazdelenie, organization,
                                                                                tabel_m=tabel)
    metka = 'список работников за месяц'
    spis_rab_za_mes = list({_['ФИО'] for _ in spis_jur_full})
    spis_rab_za_mes = sorted(spis_rab_za_mes)

    list_of_defects_per_months_c = report_ci.get_jur_brak(db_naryad, nach, konec)

    spis_rc = DICT_RC_TBL(db_users)
    DICT_MASTERS = get_dict_masters(spis_rc, podrazdelenie)

    metka = 'расчет часов'
    itog = []
    for i in range(len(spis_rab_za_mes)):
        if spis_rab_za_mes[i] in DICT_MASTERS:
            continue
        itog = VIR.add_emploee_into_list_new_c(spis_rab_za_mes[i], itog, tabel, DICT_EMPLOEE,
                                               spis_jur_full, double_pay_holydays, DICT_MASTERS, CALC_BASE_ONLY_PREM,
                                               dict_per_month_all_state_from_jur)
        if itog == None:
            raise ValueError('')
    metka = 'учет брака'
    # VIR.list_of_defects_per_months_new_c(db_act, nach, konec)

    metka = 'вычет табеля'

    for i, item in enumerate(itog):  # [_ for _ in itog if 'Гримбер' in _['ФИО']]
        # print(itog[i])
        fio = item["ФИО"]
        smena = DICT_EMPLOEE[fio]['Режим']
        podrazd = DICT_EMPLOEE[fio]['Подразделение']

        dict_vichet = report_ci.get_summ_brak_fio(DICT_PRICE_BRAK, fio, list_of_defects_per_months_c)
        if dict_vichet['Сумма'] > 0:
            # print(fio + " " + smena + ' ' + podrazd)
            # print(fio)
            # print(pprint.pformat(dict_vichet))
            for master in DICT_MASTERS.keys():
                if DICT_MASTERS[master]['Подразделение'] == podrazd:
                    if smena in DICT_MASTERS[master]['Смены']:
                        # vichet =( dict_vichet['Неиспр_число'] * 2 + dict_vichet['Испр_число'] * 0.1 )
                        vichet = dict_vichet['Сумма']
                        DICT_MASTERS[master]['Вычет'] += vichet
                        DICT_MASTERS[master]['Число_браков'] += 1
                        if DICT_MASTERS[master]['Вычет'] > 100:
                            DICT_MASTERS[master]['Вычет'] = 100

        itog[i]['Брак'] = str(0 - round(dict_vichet['Сумма'], 1))
        proc_prem_with_brak = itog[i]["Итог"] - dict_vichet['Сумма']
        # print(f'Премия {fio} с вычетом {proc_prem_with_brak} (было {itog[i][nk_itog_itog]}) ')
        # if proc_prem_with_brak < 100:
        #    itog[i]["Итог"] = 100
        # else:
        #    itog[i]["Итог"] = round(proc_prem_with_brak,1)
        itog[i]["Итог"] = round(proc_prem_with_brak, 1)
    for master in DICT_MASTERS.keys():
        DICT_MASTERS[master]['Вычет'] = DICT_MASTERS[master]['Вычет'] / (DICT_MASTERS[master]['Число_браков'] + 1)
    # pprint.pprint(DICT_MASTERS)

    metka = 'сортировка'

    itog.sort(key=lambda x: x["Итог"], reverse=True)
    # itog.insert(0, ['fio', 'dol', 'prc', 'e_prc', 'sp_nar', 'summ_chas','summ_chas_wo_koef', 'sp_act', 'stavka_tab_chas','ves','tek_prc'])
    for master in DICT_MASTERS.keys():
        prc = 0
        if DICT_MASTERS[master]['Число_сотрудников'] > 0:
            prc = round(DICT_MASTERS[master]['Выработка_смены'] / DICT_MASTERS[master]['Число_сотрудников'])
            tab = round(DICT_MASTERS[master]['Ставка_таб'] / DICT_MASTERS[master]['Число_сотрудников'])
        itog.insert(1, {
            "ФИО": master,
            "Должность": 'Мастер',
            "Итог": prc - DICT_MASTERS[master]['Вычет'],
            'Брак': -DICT_MASTERS[master]['Вычет'],
            'Наряды': '',
            "Сумма_теор_часов_с_коэфф": 0,
            "Сумма_теор_часов_без_коэфф": 0,
            'Режим': ';'.join(DICT_MASTERS[master]['Смены']),
            'Норма времени(Астр)': 0,
            "сумма_часов_по_табелю": 0,
            "кг.": DICT_MASTERS[master]['Вес'],
            "текущий_процент": prc - DICT_MASTERS[master]['Вычет'],
            'Подытог_по_нормам': 0,
            'Сет_нарядов': {}
        })
    metka = 'формировка сообщения'
    return itog, metka, DICT_MASTERS


def btn_oyp_add_project(self, stroka=''):
    if stroka == '':
        spis = CQT.list_from_wtabl_c(self.ui.tbl_podr_tkp_add, '')
    else:
        spis = stroka
    if CSQ.add_line_into_db_sql_c(self.BD, 'project', spis, s_pervoi=False):
        CSQ.add_line_into_db_sql_c(self.BD, 'ogk', prepare_empty_line_c(self, 'ogk'), True)
        CSQ.add_line_into_db_sql_c(self.BD, 'ogt', prepare_empty_line_c(self, 'ogt'), True)
        CSQ.add_line_into_db_sql_c(self.BD, 'pdo', prepare_empty_line_c(self, 'pdo'), True)
        CSQ.add_line_into_db_sql_c(self.BD, 'proizv', prepare_empty_line_c(self, 'proizv'), True)
        CSQ.add_line_into_db_sql_c(self.BD, 'sklad', prepare_empty_line_c(self, 'sklad'), True)
        CSQ.add_line_into_db_sql_c(self.BD, 'snab', prepare_empty_line_c(self, 'snab'), True)
        CQT.msgbox('Успешно')
    else:
        CQT.msgbox('Ошибка')


def prepare_empty_line_c(self, table):
    ID = CSQ.last_row_db_c(self.BD, 'project', 'ID', ['ID'])[0]
    spis_ogk = CSQ.list_of_columns_c(self.BD, table)
    for i in range(len(spis_ogk)):
        if spis_ogk[i] == 'Поз':
            spis_ogk[i] = ID
        else:
            spis_ogk[i] = ''
    return [spis_ogk]


def user_access_ext(rule: str = None, msg: bool = True) -> bool:
    dolgn_ref = CFG.Config.user_config.User.current_Должность_Key
    dolgn_name = CFG.Config.user_config.User.Должность
    # poki = CFG.Config.place.poki
    poki = CFG.Config.user_config.User.current_Организация_poki
    rez = CSQ.custom_request_c(CFG_prj.db_naryad, f'''SELECT * FROM permissions_ext 
    WHERE poki = {poki} and ref_dolgn = '{dolgn_ref}' and rule_name == '{rule}'
                ;''', rez_dict=True, one=True)
    if not rez:
        if msg:
            tbl_err = [
                {'Парметр': 'Пользователь', '': f"{poki}-{dolgn_name}"},
                {'Парметр': 'Правило', '': rule},
                {'Парметр': 'Органицация app', '': CFG.Config.place.poki},
            ]

            CQT.msgboxg_get_table_ok_inf(None, f'{CEMOJ.Эмоции.confused.symbol} Нет доступа', tbl_err,
                                         styleSheet=CQT.MES_CSS)

        return False
    return True


def user_access(db: str = None, rule: str = None, fio: str = None, msg: bool = True, rez='') -> bool:
    # if CFG.Config.user_config.is_developer:
    #    return True
    return user_access_ext(rule, msg)  # TECT новой таблицы по должностям

    if db is None:
        db = CFG.Config.project.db_naryad
    if fio is None:
        fio = F.user_full_namre()
    if rez == '':
        rez = CSQ.custom_request_c(db, f'''SELECT * FROM permissions WHERE action = '{rule}' 
                    ;''', rez_dict=True, one=True)
    if rez == [] or rez == False or rez == {}:
        CQT.msgbox(f'Не найдено правило {rule}')
        return False

    poki = CFG.Config.place.poki
    if rez['poki'] == poki or rez['poki'] == None:
        pass
    else:
        return True
    try:

        fl_invert = rez['value'] != 1

        def inv(val: bool) -> bool:
            rez = val
            if fl_invert:
                rez = not val
            if not rez:
                return False
            return True

        if rez['users'] is None and rez['подразделения'] is None:
            msg_text = 'Не определено правило'
            if msg:
                CQT.msgbox(msg_text)
            return False

        if rez['подразделения'] is not None:
            msg_text = 'Нет доступа для подразделения'

            list_ids_podrs = [int(_) for _ in rez['подразделения'].strip().split(';')]
            if list_ids_podrs:
                spread = Emploee_spread_db()
                select = Employee_spread_select()
                select.Подразделения = {'Наименование': 'Подразделениe', 'id': 'id_Подразделениe'}
                select.ФизическиеЛица = {'Наименование': 'ФИО'}
                list_active_users = spread.get_list_active_users(select)
                list_permissible_users = [_['ФИО'] for _ in list_active_users if
                                          _['id_Подразделениe'] in list_ids_podrs]
                if inv(fio in list_permissible_users):
                    return True

        if rez['users'] is not None:
            msg_text = 'Нет доступа для пользователя'
            if inv(fio.lower() in rez['users'].lower()):
                return True

        if msg:
            CQT.msgbox(msg_text)
        return False

    except:
        print('ошибка user_access')
        return False


def extra_time_unworked_between_task_c(self, fio, data_nach, data_kon):
    if F.strtodate('2023-02-01 00:00:00') < F.strtodate(data_kon):
        return 0
    conn, cur = CSQ.connect_bd(self.bd_users)
    fiod = CSQ.custom_request_c(self.bd_users, f"""SELECT ФИО || ' ' || Должность FROM employee WHERE ФИО = '{fio}' """,
                                conn=conn, cur=cur, hat_c=False, one=True)[0][0]
    dney = time_by_repo_card_c(fiod, data_nach) / 60 / 8
    custom_request_c = f"""SELECT "employee"."ФИО", rab_mesta."Нераб_мин1", rab_mesta."Между_нар_мин1" FROM rab_mesta INNER JOIN 
        employee ON "employee"."Пномер" = "rab_mesta"."ФИО_1" WHERE employee."ФИО" = '{fio}'; """
    rez = CSQ.custom_request_c(self.bd_users, custom_request_c, conn=conn, cur=cur, hat_c=False, one=True)
    if rez == []:
        custom_request_c = f"""SELECT "employee"."ФИО", rab_mesta."Нераб_мин1", rab_mesta."Между_нар_мин1" FROM rab_mesta INNER JOIN 
        employee ON "employee"."Пномер" = "rab_mesta"."ФИО_1" WHERE employee."ФИО" = '{fio}'; """
        rez = CSQ.custom_request_c(self.bd_users, custom_request_c, conn=conn, cur=cur, hat_c=False, one=True)
        if rez == []:
            custom_request_c = f"""SELECT "employee"."ФИО", rab_mesta."Нераб_мин1", rab_mesta."Между_нар_мин1" FROM rab_mesta INNER JOIN 
               employee ON "employee"."Пномер" = "rab_mesta"."ФИО_1" WHERE employee."ФИО" = '{fio}'; """
            rez = CSQ.custom_request_c(self.bd_users, custom_request_c, conn=conn, cur=cur, hat_c=False, one=True)
    CSQ.close_bd(conn, cur)
    if rez == []:
        return 0
    else:
        query = CSQ.SqlQuery(
            sqlite=f"""SELECT DISTINCT "Номер_наряда"
                 FROM jurnal WHERE "Статус" = 'Завершен' and "ФИО" = '{fio}'
            and datetime(Дата) > datetime("{data_nach}") and datetime(Дата) < datetime("{data_kon}") """,
            postgres=f"""SELECT DISTINCT "Номер_наряда"
                 FROM jurnal WHERE "Статус" = 'Завершен' and "ФИО" = '{fio}'
            and CAST("Дата" AS TIMESTAMP) > CAST('{data_nach}' AS TIMESTAMP) and CAST("Дата" AS TIMESTAMP) < CAST('{data_kon}' AS TIMESTAMP) """
        )
        rez2 = CSQ.custom_request_c(self.bd_naryad, query, hat_c=False)
        chislo_naryadov = len(rez2)

        if rez[0][1] - 60 <= 0:
            min_per_day = 0
        else:
            min_per_day = (rez[0][1] - 60) * dney
        return min_per_day + rez[0][2] * chislo_naryadov


def time_by_repo_card_c(fiod, data):
    name_table = F.datetostr(F.strtodate(data), 'mtdz_%Y_%m_01')
    custom_request_c = f'''SELECT * FROM {name_table} WHERE "ФИО" = ? '''
    rez = CSQ.custom_request_c(F.bdcfg("BD_users"), custom_request_c, list_of_lists_c=[fiod])
    if len(rez) == 1:
        CQT.msgbox(f'{fiod} не найден в {name_table} нужно проверить рабочие центра в Мкарт')
        return None
    nk_prim = F.num_col_by_name_in_hat_c(rez, 'Примечание')
    summ = 0
    for j in range(nk_prim + 1, len(rez[0])):
        if isinstance(rez[-1][j], int) or isinstance(rez[-1][j], float):
            summ += rez[-1][j]
        else:
            CQT.msgbox(f'Ошибка в БД {name_table} у {fiod} день {rez[0][j]} {rez[-1][j]}')
            return 0
    return summ * 60


def time_by_repo_card(fio: str, data_tabel: list):
    rez = data_tabel
    fl = False
    summ = 0
    for row in data_tabel:
        if row['ФИО'].startswith(fio):
            fl = True
            for k, v in row.items():
                if F.is_date(k, "d_%Y_%m_%d"):
                    if isinstance(v, int) or isinstance(v, float):
                        summ += v
    if not fl:
        CQT.msgbox(f'{fio} не найден в data_tabel нужно проверить рабочие центра в Мкарт')
        return None
    return summ * 60


def VID_RABOT_PO_EMPL(bd_users):
    first_tbl = CSQ.custom_request_c(bd_users, f"""
    SELECT 
        employee."ФИО", 
        employee."Должность", 
        employee."Подразделение",employee."Статус", 
        vid_rab_po_dolg."Вид_работ", 
        vid_rab_po_dolg."Руб_мин", 
        professions.этап, 
        professions.этап as "Этап" 
    FROM employee
    INNER JOIN professions ON professions."имя" = employee."Должность"
    INNER JOIN vid_rab_po_dolg on vid_rab_po_dolg."Вид_работ" = professions."вид_работ" 
        order by employee."Статус" DESC;""",
                                     hat_c=False, rez_dict=True)

    VID_RABOT_PO_EMPL = F.deploy_dict_c(first_tbl, 'ФИО')

    return VID_RABOT_PO_EMPL


def ETAP_BY_FIO(bd_users, bd_naryad)->dict[str,dict]:
    first_tbl = CSQ.custom_request_c(bd_users, f"""SELECT employee."ФИО", employee."Должность", employee."Компания", 
        employee."Подразделение", employee."Статус", 
        etaps.name as этап, etaps."ДляЕРП" 
         FROM employee 
        LEFT JOIN  dolgn_etap ON dolgn_etap."Должность" = employee."Должность" AND dolgn_etap."Подразделение" = employee."Подразделение" 
        LEFT JOIN etaps ON etaps.name = dolgn_etap.этап 
        WHERE employee."Подразделение" != '' and employee."Подразделение" not in ('+', '-') 
        ;""", rez_dict=True, attach_dbs=bd_naryad)
    # second_tbl = CSQ.custom_request_c(bd_naryad,f"""SELECT dolgn_etap.Должность, dolgn_etap.Подразделение,
    # etaps.name as этап, etaps.ДляЕРП FROM dolgn_etap INNER JOIN etaps ON etaps.name == dolgn_etap.этап""",  rez_dict=True)
    # list_rez = []
    # for user in first_tbl:
    #    etap = None
    #    for_erp = 1
    #    for item in second_tbl:
    #        if user['Должность'] == item['Должность'] and user['Подразделение'] == item['Подразделение'] :
    #            etap  = item['этап']
    #            for_erp = item['ДляЕРП']
    #            break
    #    user['этап'] = etap
    #    user['ДляЕРП'] = for_erp
    return F.deploy_dict_c(first_tbl, 'ФИО')


# +++07.07.25
@F.cache_result(minutes=3)
def list_dolgn_etap(date_str: str, date_maska: str = '%y-%m-%d'):
    replace_null_date = """
    CASE 
        WHEN ДействуетДо IS NULL OR ДействуетДо = ""
        THEN datetime(CURRENT_TIMESTAMP) 
        ELSE datetime(ДействуетДо) 
    END
    """
    date_obj = F.strtodate(date_str, date_maska)
    query = CSQ.SqlQuery(
        sqlite=f"""
        SELECT "employee"."ФИО", "employee"."Пномер", "employee"."Должность", "employee"."Подразделение", "dolgn_etap"."этап", "dolgn_etap"."ДействуетДо"
        from employee
        LEFT JOIN (
            SELECT *,
                ROW_NUMBER() OVER (
                    PARTITION BY "Должность", "Подразделение", "Производство" 
                    ORDER BY ({replace_null_date}) 
                    ) as rowNumber
            FROM dolgn_etap
            where ({replace_null_date}) > datetime({date_obj.isoformat()!r}) 
        ) as dolgn_etap ON employee.Должность = dolgn_etap.Должность AND employee.Подразделение = dolgn_etap.Подразделение AND 
                   employee.Компания = dolgn_etap.Производство AND rowNumber = 1
        WHERE employee.Пномер IN (SELECT Пномер FROM (SELECT
            MAX(Пномер) as Пномер,
            ФИО
        FROM
            employee
        GROUP BY
            ФИО
        HAVING COUNT(*) >= 1 ))
    """,
        postgres=f"""
        SELECT "employee"."ФИО", "employee"."Пномер", "employee"."Должность", "employee"."Подразделение", "dolgn_etap"."этап", "dolgn_etap"."ДействуетДо"
        from employee
        LEFT JOIN (
            SELECT *,
                ROW_NUMBER() OVER (
                    PARTITION BY "Должность", "Подразделение", "Производство" 
                    ORDER BY (
                        CASE 
                            WHEN "ДействуетДо" IS NULL OR "ДействуетДо" = ''
                            THEN CAST(CURRENT_TIMESTAMP AS TIMESTAMP)  
                            ELSE CAST("ДействуетДо" AS TIMESTAMP) 
                        END
                    ) 
                    ) as rowNumber
            FROM dolgn_etap
            where (
                CASE 
                    WHEN "ДействуетДо" IS NULL OR ДействуетДо = ''
                    THEN CAST(CURRENT_TIMESTAMP AS TIMESTAMP) 
                    ELSE CAST("ДействуетДо" AS TIMESTAMP) 
                END
            ) > CAST({date_obj.isoformat()!r} AS TIMESTAMP) 
        ) as "dolgn_etap" ON "employee"."Должность" = "dolgn_etap"."Должность" AND "employee"."Подразделение" = "dolgn_etap"."Подразделение" AND 
                   employee."Компания" = dolgn_etap."Производство" AND rowNumber = 1
        WHERE employee."Пномер" IN (SELECT "Пномер" FROM (SELECT
            MAX("Пномер") as "Пномер",
            "ФИО"
        FROM
            employee 
        GROUP BY
            "ФИО"
        HAVING COUNT(*) >= 1 ))
        """
    )
    etaps = CSQ.custom_request_c(
        CFG.Config.project.db_naryad,
        query,
        attach_dbs=(CFG.Config.project.db_users,),
        rez_dict=True
    )
    return etaps


def etap_by_employee(date_str: str, key_employee: str, date_maska: str = '%y-%m-%d'):
    patterns = {
        r'^[0-9]+$': 'Пномер',
        r'^[А-ЯЁа-яё]+\s[А-ЯЁа-яё]+\s[А-ЯЁа-яё_]+$': 'ФИО',
        r'^[a-f0-9\-]{36}$': 'ID_ФизЛица'
    }
    value_str = str(key_employee)
    key = None
    for pattern, description in patterns.items():
        if re.match(pattern, value_str.strip()):
            key = description
            break
    if key is None:
        return
    etaps = list_dolgn_etap(date_str, date_maska)
    cur_employee = []
    for employee in etaps:
        if employee[key] == key_employee:
            cur_employee.append(employee)
    target_obj = None
    try:
        date_mk = datetime.datetime.strptime(date_str, date_maska)
    except Exception as e:
        print(e)
    for empl in cur_employee:
        end_etap = empl['ДействуетДо']
        if not target_obj and not end_etap:
            target_obj = empl
        elif end_etap and date_mk < datetime.datetime.strptime(end_etap, '%Y-%m-%d'):
            target_obj = empl
    return target_obj['этап']


# ---07.07.25


def NAPRAVL_DEYAT(DB_kplan):
    PLACE = CFG.Config.place
    NAPRAVL_DEYAT_tbl = CSQ.custom_request_c(DB_kplan, f"""SELECT * FROM napravl_deyat WHERE poki = {PLACE.poki};""",
                                             hat_c=False, rez_dict=True)

    NAPRAVL_DEYAT = F.deploy_dict_c(NAPRAVL_DEYAT_tbl, 'Имя')

    return NAPRAVL_DEYAT


def VID_RABOT_PO_DOLGN(bd_users):
    second_tbl = CSQ.custom_request_c(bd_users, f"""SELECT * FROM vid_rab_po_dolg;""", hat_c=False, rez_dict=True)

    VID_RABOT_PO_DOLGN = F.deploy_dict_c(second_tbl, 'Должность')
    return VID_RABOT_PO_DOLGN


def PRICES_BY_VID_RABOT(bd_users):
    second_tbl = CSQ.custom_request_c(bd_users, f"""SELECT * FROM vid_rab_po_dolg;""", hat_c=False, rez_dict=True)

    PRICES_BY_VID_RABOT = F.deploy_dict_c(second_tbl, 'Вид_работ')
    return PRICES_BY_VID_RABOT


# @CQT.onerror

def upload_work_productivity_3(self, data_nach, data_kon, list_users, podr_filtr=None, mk=None, by_norm=False):
    suffix = 'jurnal.Подытог'
    if by_norm:
        suffix = 'jurnal.Подытог_нормы AS Подытог'
    LIST_ZAMEN_FIO = ['Работник Заготовительного Цеха', 'Работник Заготовительного Цеха2']
    dict_rez = dict()
    spis_rez = []
    # if F.strtodate(F.now()) - timedelta(days=70) > F.strtodate('2022-11-01 00:00:01'):
    # data_nach = F.datetostr(F.strtodate(F.now()) - timedelta(days=40))
    # else:
    #    data_nach = '2022-11-01 00:00:01'
    mk_condition = ""
    if mk != None:
        mk_condition = f" AND mk.Пномер = {mk} "
    custom_request_c = f'SELECT jurnal.Пномер as jurnal_Пномер, jurnal.Дата, ' \
                       f'jurnal.Штамп, ' \
                       f'jurnal.Номер_наряда, ' \
                       f'jurnal.ФИО, ' \
                       f' CASE WHEN знпр."№проекта" IS NOT NULL ' \
                       f'THEN знпр."№проекта" ' \
                       f'ELSE mk.Номер_проекта ' \
                       f'END ' \
                       f' || "$" || ' \
                       f'        CASE WHEN знпр."№ERP" IS NOT NULL ' \
                       f'   THEN знпр."№ERP" ' \
                       f'   ELSE mk.Номер_заказа ' \
                       f'   END AS "НП$ПУ",' \
                       f'naryad.Внеплан, ' \
                       f'naryad.Операции, ' \
                       f'naryad.Номер_мк, ' \
                       f'naryad.Виды_работ, ' \
                       f'jurnal.Статус, ' \
                       f'naryad.Твремя, ' \
                       f'{suffix}, ' \
                       f'jurnal.Примечание, ' \
                       f'naryad.Опер_время,' \
                       f'naryad.ДСЕ,' \
                       f'naryad.Виды_работ' \
                       f' FROM jurnal INNER JOIN naryad' \
                       f' ON jurnal.Номер_наряда = naryad.Пномер' \
                       f' INNER JOIN mk' \
                       f' ON naryad.Номер_мк = mk.Пномер' \
                       f'   LEFT JOIN пл_оуп ON пл_оуп.НомПл = mk.НомКплан ' \
                       f'  LEFT JOIN знпр ON знпр.s_num = пл_оуп.Пномер_ЗП ' \
                       f' WHERE jurnal.Статус = "Начат" AND jurnal.Подытог > 0' \
                       f' and datetime(jurnal.Дата) > datetime("{data_nach}")' \
                       f' and datetime(jurnal.Дата) <= datetime("{data_kon}")'
    # f' and mk.ТипВыгрузкиТрЗт == 3 {mk_condition}' \

    rez = CSQ.custom_request_c(self.bd_naryad, custom_request_c, rez_dict=True, attach_dbs=(self.db_kplan))
    if rez == False or rez == None:
        return

    def add_block(self, row, datetime_nach, dict_rez, etap, nom_nar, dse, vid_rabot_empl, dolya_time, postfix_shtamp='',
                  ref_key_etap='00000000-0000-0000-0000-000000000000'):
        fiod = f"{row['ФИО']} {self.DICT_EMPLOEE_FULL_WITH_DEL[row['ФИО']]['Должность']}"

        dict_rez[etap].append([datetime_nach, postfix_shtamp + "_0", nom_nar, fiod, row['НП$ПУ'],
                               etap, dse, row['Статус'],
                               "", "", F.clear_row_for_file_name_c(row['Примечание']),
                               self.DICT_EMPLOEE_FULL_WITH_DEL[row['ФИО']]['Подразделение'], vid_rabot_empl,
                               ref_key_etap])

        time_sec = dolya_time * 60

        data_end = F.datetostr(F.strtodate(datetime_nach) + timedelta(seconds=time_sec))

        dict_rez[etap].append(
            [data_end, postfix_shtamp + "_1", nom_nar, fiod, row['НП$ПУ'], etap, dse, "Завершен",
             round(dolya_time, 2), "Основной ФОТ",
             F.clear_row_for_file_name_c(row['Примечание'])
                , self.DICT_EMPLOEE_FULL_WITH_DEL[row['ФИО']]['Подразделение'], vid_rabot_empl, ref_key_etap])
        return dict_rez

    for i in range(len(rez)):
        if rez[i]['НП$ПУ'] == 'ПРОСТОЙ$ПРОСТОЙ':
            continue

        if rez[i]['ФИО'] in LIST_ZAMEN_FIO:
            if not rez[i]['Примечание'].strip():
                msg = f'''По {rez[i]['НП$ПУ']} в наряде №{rez[i]['Номер_наряда']} от {rez[i]['Дата']}
                отсутствует ФИО в поле "Примечание"
                Отчет не будет выгружен, пока ошибка не будет исправлена
                (Исполнители {LIST_ZAMEN_FIO} 
                должны ставить свое ФИО в примечание)'''
                CQT.msgbox(msg)
                return
            rez[i]['ФИО'] = rez[i]['Примечание']
        if rez[i]['ФИО'] not in self.Data.VID_RABOT_PO_EMPL:
            CQT.msgbox(f"Для {rez[i]['ФИО']} не найден вид работ см. db emploee")
            return
        vid_rabot_empl = self.Data.VID_RABOT_PO_EMPL[rez[i]['ФИО']]['Вид_работ']

        if rez[i]['ФИО'] not in self.Data.ETAP_BY_FIO:
            CQT.msgbox(f'В наряде {rez[i]["Номер_наряда"]} пользователь {rez[i]["ФИО"]} не обнаружен в БД')
            return
        etap = self.Data.ETAP_BY_FIO[rez[i]['ФИО']]['этап']  # этап берёшь из должности по факту,
        if etap not in list_etaps_erp:
            print(
                f"По наряду {rez[i]['Номер_наряда']} для {rez[i]['ФИО']} {self.Data.ETAP_BY_FIO[rez[i]['ФИО']]['Должность']} нет подходящего этапа в ЕРП `{etap}`\n труды не учтены")
            continue
        ref_key_etap = list_etaps_erp[etap]['Ref_Key']
        if ref_key_etap == '00000000-0000-0000-0000-000000000000':
            print(
                f"По наряду {rez[i]['Номер_наряда']} для {rez[i]['ФИО']} {self.Data.ETAP_BY_FIO[rez[i]['ФИО']]['Должность']} пустая ссылка на этап `{etap}`\n труды не учтены")
            continue
        podr = self.Data.ETAP_BY_FIO[rez[i]['ФИО']]['Подразделение']
        if podr == podr_filtr:
            if etap not in dict_rez:
                dict_rez[etap] = []
            spis_oper = rez[i]['Операции'].split('|')
            spis_time = rez[i]['Опер_время'].split('|')
            spis_doley = []
            spis_dse = rez[i]['ДСЕ'].split('|')
            summ = 0
            for t in spis_time:
                summ += F.valm(t)
            for t in spis_time:
                if summ == 0:
                    spis_doley.append(0)
                else:
                    spis_doley.append(round(F.valm(t) / summ, 6))
            spis_sort_c = rez[i]['Виды_работ'].split('|')
            npp = 0
            time = F.valm(int(rez[i]['Подытог']))
            for j in range(len(spis_oper)):
                # vid_rabot = spis_sort_c[j]
                npp += 1
                nom_nar = str(rez[i]['Номер_наряда']) + str(npp)
                if etap == 'Вспомогательная' and rez[i]['Внеплан'] == 0:
                    continue

                time_min = spis_doley[j] * time

                recoded_min = 0
                p_i = 0
                while recoded_min < time_min:
                    postfix_shtamp = f"{rez[i]['jurnal_Пномер']}_{j}_{p_i}"
                    if recoded_min + 1000 >= time_min:
                        time_min_part = time_min - recoded_min
                    else:
                        time_min_part = 1000
                    recoded_min += time_min_part
                    p_i += 1
                    datetime_nach = F.datetostr(F.strtodate(rez[i]['Дата']), "%Y-%m-%d 06:54:32")
                    dict_rez = add_block(self, rez[i], datetime_nach, dict_rez, etap, nom_nar, spis_dse[j],
                                         vid_rabot_empl,
                                         time_min_part, postfix_shtamp, ref_key_etap)

    tmp = []
    tmp_lazer = []
    for etap in dict_rez.keys():
        if etap != 'Лазерная резка':
            for item in dict_rez[etap]:
                tmp.append(item)
    dir_tdz_user_rc = None
    if len(tmp) > 0:
        dir_tdz_user_rc = save_tdz_txt(tmp, data_nach, 'Обработка', podr_filtr, self.ui.le_path_save.text())
    if 'Лазерная резка' in dict_rez:
        if len(dict_rez['Лазерная резка']) > 0:
            dir_tdz_user_rc = save_tdz_txt(dict_rez['Лазерная резка'], data_nach, 'Заготовительный', podr_filtr,
                                           self.ui.le_path_save.text())

    return dir_tdz_user_rc

    # F.write_file_c(F.scfg('employee') + F.sep() + 'Trudozatrati.txt', spis_rez,separ='|',utf8=False)


def save_tdz_json(dict_rez, data_nach, data_kon, path_save, rab_centr):
    data_str = F.datetostr(F.strtodate(data_nach), '%d%m%Y') + "_" + F.datetostr(F.strtodate(data_kon), '%d%m%Y')
    dir_tdz = path_save + F.sep() + 'Трудозатраты'
    if not F.existence_file_c(dir_tdz):
        F.create_dir_c(dir_tdz)
    dir_tdz_user = dir_tdz + F.sep() + F.user_name()
    if not F.existence_file_c(dir_tdz_user):
        F.create_dir_c(dir_tdz_user)
    dir_tdz_user_rc = dir_tdz_user + F.sep() + rab_centr
    if not F.existence_file_c(dir_tdz_user_rc):
        F.create_dir_c(dir_tdz_user_rc)
    F.write_json_c(dict_rez, dir_tdz_user_rc + F.sep() + f'{data_str}_Trudozatrati_4.json', lines=False)
    return dir_tdz_user_rc


def save_tdz_txt(tmp, data_nach, etap, rab_centr, path):
    data_str = F.datetostr(F.strtodate(data_nach), '%Y-%m-%d')
    dir_tdz = path + F.sep() + 'Трудозатраты'
    if not F.existence_file_c(dir_tdz):
        F.create_dir_c(dir_tdz)
    dir_tdz_user = dir_tdz + F.sep() + F.user_name()
    if not F.existence_file_c(dir_tdz_user):
        F.create_dir_c(dir_tdz_user)
    dir_tdz_user_rc = dir_tdz_user + F.sep() + rab_centr
    if not F.existence_file_c(dir_tdz_user_rc):
        F.create_dir_c(dir_tdz_user_rc)
    F.save_file(dir_tdz_user_rc + F.sep() + f'{data_str}_{etap}_Trudozatrati_3.txt', tmp, utf=False)
    return dir_tdz_user_rc


# @CQT.onerror
def upload_work_productivity_2(self, data_nach, data_kon, list_users, rab_centr, conn='', cur=''):
    LIST_ZAMEN_FIO = ['Работник Заготовительного Цеха', 'Работник Заготовительного Цеха2']
    spis_rez = []
    # if F.strtodate(F.now()) - timedelta(days=70) > F.strtodate('2022-11-01 00:00:01'):
    # data_nach = F.datetostr(F.strtodate(F.now()) - timedelta(days=40))
    # else:
    #    data_nach = '2022-11-01 00:00:01'
    custom_request_c = f'SELECT jurnal.Дата, ' \
                       f'jurnal.Штамп, ' \
                       f'jurnal.Номер_наряда, ' \
                       f'jurnal.ФИО, ' \
                       f'mk.Номер_проекта || "$" || ' \
                       f'mk.Номер_заказа AS "НП$ПУ", ' \
                       f'naryad.Внеплан, ' \
                       f'naryad.Операции, ' \
                       f'naryad.Номер_мк, ' \
                       f'naryad.Виды_работ, ' \
                       f'jurnal.Статус, ' \
                       f'naryad.Твремя, ' \
                       f'jurnal.Подытог, ' \
                       f'jurnal.Примечание, ' \
                       f'naryad.Опер_время,' \
                       f'naryad.ДСЕ,' \
                       f'naryad.Виды_работ' \
                       f' FROM jurnal INNER JOIN naryad' \
                       f' ON jurnal.Номер_наряда = naryad.Пномер' \
                       f' INNER JOIN mk' \
                       f' ON naryad.Номер_мк = mk.Пномер' \
                       f' WHERE jurnal.Статус = "Начат" AND jurnal.Подытог > 0' \
                       f' and datetime(jurnal.Дата) > datetime("{data_nach}")' \
                       f' and datetime(jurnal.Дата) <= datetime("{data_kon}")'
    rez = CSQ.custom_request_c(self.bd_naryad, custom_request_c, rez_dict=True, conn=conn, cur=cur)
    if rez == False or rez == None:
        return
    set_etapov = set()
    for i in range(1, len(rez)):
        if rez[i]['ФИО'] in LIST_ZAMEN_FIO:
            rez[i]['ФИО'] = rez[i]['Примечание']
        spis_oper = rez[i]['Операции'].split('|')
        spis_time = rez[i]['Опер_время'].split('|')
        spis_doley = []
        spis_dse = rez[i]['ДСЕ'].split('|')
        summ = 0
        for t in spis_time:
            summ += F.valm(t)
        for t in spis_time:
            if summ == 0:
                spis_doley.append(0)
            else:
                spis_doley.append(round(F.valm(t) / summ, 3))
        spis_sort_c = rez[i]['Виды_работ'].split('|')
        npp = 0
        time = F.valm(int(rez[i]['Подытог']))
        for j in range(len(spis_oper)):
            oper_name = spis_oper[j].split('$')[1]
            vid_rabot = spis_sort_c[j]
            if oper_name in self.DICT_ETAPI:
                npp += 1
                nom_nar = str(rez[i]['Номер_наряда']) + str(npp)
                if rez[i]['Внеплан'] == 0:
                    etap = self.DICT_ETAPI[oper_name]
                else:
                    if vid_rabot not in self.DICT_VID_RABOT:
                        CQT.msgbox(f"наряд {rez[i]['Номер_наряда']} вид работ {vid_rabot} не найден в справочнике")
                        return
                    etap = self.DICT_VID_RABOT[rez[i]['Виды_работ']]['этап']
                if etap == 'Вспомогательная' and rez[i]['Внеплан'] == 0:
                    pass
                else:
                    if rez[i]['ФИО'] in list_users:
                        fiod = f"{rez[i]['ФИО']} {self.DICT_EMPLOEE_FULL[rez[i]['ФИО']]['Должность']}"
                        spis_rez.append([rez[i]['Дата'], rez[i]['Штамп'], nom_nar, fiod, rez[i]['НП$ПУ'],
                                         etap, spis_dse[j], rez[i]['Статус'],
                                         "", "", F.clear_row_for_file_name_c(rez[i]['Примечание']),
                                         self.DICT_EMPLOEE_FULL[rez[i]['ФИО']]['Подразделение']])
                        time_sec = spis_doley[j] * time * 60
                        data_end = F.datetostr(F.strtodate(rez[i]['Дата']) + timedelta(seconds=time_sec))
                        shtamp = F.shtamp_from_date(data_end)
                        spis_rez.append(
                            [data_end, shtamp, nom_nar, fiod, rez[i]['НП$ПУ'], etap, spis_dse[j], "Завершен",
                             round(spis_doley[j] * time), "Основной ФОТ",
                             F.clear_row_for_file_name_c(rez[i]['Примечание'])
                                , self.DICT_EMPLOEE_FULL[rez[i]['ФИО']]['Подразделение']])
                        set_etapov.add(etap)
    tmp = []
    tmp_lazer = []
    for etap in set_etapov:
        if etap != 'Лазерная резка':
            for item in spis_rez:
                if etap == item[5]:
                    tmp.append(item)
        else:
            for item in spis_rez:
                if etap == item[5]:
                    tmp_lazer.append(item)
    save_tdz_txt(tmp, data_nach, 'Обработка', rab_centr, self.ui.le_path_save.text())
    dir_tdz_user_rc = save_tdz_txt(tmp_lazer, data_nach, 'Заготовительный', rab_centr, self.ui.le_path_save.text())
    if CQT.msgboxgYN('Успешно выгружено!\nОткрыть папку?'):
        F.open_dir_c(dir_tdz_user_rc)

    # F.write_file_c(F.scfg('employee') + F.sep() + 'Trudozatrati.txt', spis_rez,separ='|',utf8=False)


@CQT.onerror
def save_tdz_txt(tmp, data_nach, etap, rab_centr, path):
    data_str = F.datetostr(F.strtodate(data_nach), '%Y-%m-%d')
    dir_tdz = path + F.sep() + 'Трудозатраты'
    if not F.existence_file_c(dir_tdz):
        F.create_dir_c(dir_tdz)
    dir_tdz_user = dir_tdz + F.sep() + F.user_name()
    if not F.existence_file_c(dir_tdz_user):
        F.create_dir_c(dir_tdz_user)
    dir_tdz_user_rc = dir_tdz_user + F.sep() + rab_centr
    if not F.existence_file_c(dir_tdz_user_rc):
        F.create_dir_c(dir_tdz_user_rc)
    F.save_file(dir_tdz_user_rc + F.sep() + f'{data_str}_{etap}_Trudozatrati_2.txt', tmp, utf=False)
    return dir_tdz_user_rc


@CQT.onerror
def upload_work_productivity_old(self, conn=''):  # off
    spis_rez = []
    data_nach = F.datetostr(F.strtodate(F.now()) - timedelta(days=70))

    query = f"""
    SELECT "jurnal"."Дата", 
             "jurnal"."Штамп", 
             "jurnal"."Номер_наряда", 
             "jurnal"."ФИО", 
             "mk"."Номер_проекта", 
             "mk"."Номер_заказа", 
             "naryad"."Операции", 
             "naryad"."Номер_мк", 
             "jurnal"."Статус", 
             "naryad"."Твремя", 
             "jurnal"."Подытог", 
             "jurnal"."Примечание", 
             "naryad"."Опер_время"
    FROM jurnal 
    INNER JOIN naryad ON jurnal."Номер_наряда" = naryad."Пномер"
    INNER JOIN mk ON naryad."Номер_мк" = mk."Пномер"
    WHERE jurnal."Статус" = 'Начат' AND naryad."Операции" NOT LIKE '%Резка(ЧПУ)%' AND jurnal."Подытог" > 0 and date(jurnal."Дата") > date('{data_nach}')
    """

    rez = CSQ.custom_request_c(self.db_naryd, query)
    rez[0][4] = "НП$ПУ"
    rez[0][6] = "Этап"
    rez[0][7] = "Ном_мк"

    for i in range(1, len(rez)):
        rez[i][4] = rez[i][4] + '$' + rez[i][5]
        # rez[i][8] = f'Теор={rez[i][8]}'
        # rez[i][9] = f'Факт={0}'
        spis_oper = rez[i][6].split('|')
        spis_time = rez[i][12].split('|')
        npp = 0
        time = round((int(rez[i][10])) * 60 + 1)
        time_h = round(int(rez[i][10]) / 60, 2)
        for j in range(len(spis_oper)):
            oper_name = spis_oper[j].split('$')[1]
            # time = round((int(spis_time[j]))*60 + 1)
            if oper_name in self.DICT_ETAPI:
                npp += 1
                nom_nar = str(rez[i][2]) + str(npp)
                rez[i][6] = self.DICT_ETAPI[oper_name]
                if rez[i][6] == 'Вспомогательная':
                    pass
                else:
                    fiod = self.fiod(rez[i][3])
                    spis_rez.append([rez[i][0], rez[i][1], nom_nar, fiod, rez[i][4], rez[i][6], "", rez[i][8],
                                     "", "", F.clear_row_for_file_name_c(rez[i][11])])
                    data_end = F.datetostr(F.strtodate(rez[i][0]) + timedelta(seconds=time))
                    shtamp = F.shtamp_from_date(data_end)
                    spis_rez.append(
                        [data_end, shtamp, nom_nar, fiod, rez[i][4], rez[i][6], "", "Завершен",
                         f'Теор={time_h}', f'Факт={time_h}', F.clear_row_for_file_name_c(rez[i][11])])
                    break
    # F.save_file(F.scfg('employee') + F.sep() + 'Trudozatrati.txt', spis_rez)
    F.write_file_c(F.scfg('employee') + F.sep() + 'Trudozatrati.txt', spis_rez, separ='|', utf8=False)


"""srv_kl = r'docs://srv-docs-pkb.powerz.ru:21321/OpenReferenceWindow/?refId=404&objId=8539'
srv_kt = r'docs://srv-docs.powerz.ru:21321/OpenReferenceWindow/?refId=403&objId=15560'
srv_shg = r'docs://srv-docs.powerz.ru:21361/OpenReferenceWindow/?refId=404&objId=5184'
run_link_DOCs_c('','',srv_kl)"""


def list_calc_tehnologs(bd_naryad, bd_users, db_resxml, db_dse):
    # print(f'=====Выгрузка рейтинга технологов=======')
    nach, konec = F.start_end_dates_c(vid='m')
    nach_date = F.date_add_days(nach, -1)
    nach = F.start_end_dates_c(date=nach_date, vid='m')[0]
    dict_users, dict_napr = report_ci.calc_tehpodgotovka_per_month(bd_naryad, bd_users, db_resxml, db_dse, nach, konec,
                                                                   'По сотрудникам')
    F.save_file_pickle(r"Z:\Data\dict_users_reit_tk.pickle", dict_users)
    # print(f'=====Выгрузка рейтинга технологов Успешно=======')
    return


def add_cust_drevo(self, put_ima, old_list, row, count_izd=1, modifiers=''):
    spis = F.open_file_c(put_ima, False, separ='', pickl=True)
    nk_kolvo = F.num_col_by_name_in_hat_c(spis, 'Количество')
    length_headers = len(self.hat_c)  # 09.04.25
    for i in range(1, len(spis)):
        if len(spis[i]) != length_headers:
            CQT.msgbox('Файл некоррктный')
            return
        if 'f' not in spis[i][nk_kolvo]:
            if not F.is_numeric(spis[i][nk_kolvo]):
                spis[i][nk_kolvo] = 1
            spis[i][nk_kolvo] = int(F.valm(spis[i][nk_kolvo])) * count_izd
    if modifiers == '':
        modifiers = CQT.get_key_modifiers(self)
    else:
        modifiers = [modifiers]
    if modifiers == ['shift']:
        if len(old_list) == 0:
            row = -1
        nk_level_c = F.num_col_by_name_in_hat_c(spis, 'Уровень')
        if row == -1:
            level_c = 0
            row = 0
        else:
            level_c = int(old_list[row][nk_level_c]) + 1
            # level_c = int(CQT.value_of_selection_row_by_column_c(self.ui.table_razr_MK, 'Уровень')) + 1
        koef = 1
        nach = 1
        if old_list == []:
            old_list = copy.deepcopy([spis[0]])
        for i in range(1, len(spis)):
            spis[i][nk_level_c] = str(int(spis[i][nk_level_c]) + level_c)
            old_list.insert(row + koef + 1, spis[i])
            koef += 1
        spis = old_list

    return spis


@CQT.onerror
def path_kd_dbl_clk(tbl, row, column):
    if column == CQT.num_col_by_name_c(tbl, 'Путь до ВО'):
        path = tbl.item(row, column).text()
        if 'docs://' in path:
            path = path.strip().replace('\n', '').replace('\r', '')
            try:
                os.startfile(f"{path}")
            except:
                CQT.msgbox(f'ОШибка')
            return
        if not F.existence_file_c(path):
            CQT.msgbox(f'Путь {path} не доступен')
            return
        F.open_dir_c(path)


@CQT.onerror
def apply_gui_groups(self: mywindow):
    if not self.ui.chk_kpl_groups.isChecked():
        return
    tbl: QtWidgets.QTableWidget = self.ui.tbl_kal_pl

    dict_filtr = apply_filtr_c(self, self.ui.tbl_filtr_kal_pl, self.ui.tbl_kal_pl, False,
                               get_dict_by_fild='plan.Пномер')
    dict_info = dict()
    dict_grs = dict()

    t = CQT.TableContext(tbl)
    with CQT.table_updating(tbl):
        for row in t.rows():
            gr = row.value('plan.Группа').strip()
            if not gr:
                continue
            np = row.value('plan.Пномер')
            is_fold = row.value('plan.Статус') == 'Группа'
            is_hidden = True
            is_collapsed = False
            if np in dict_filtr and dict_filtr[np]:  # видна строка
                is_hidden = False
                if row.is_hidden():
                    is_collapsed = True

            dict_info[np] = {'gr': gr, 'is_fold': is_fold, 'is_hidden': is_hidden, 'is_collapsed': is_collapsed}
            if not is_fold:
                if gr not in dict_grs:
                    dict_grs[gr] = {'open': False, 'hidden': True, 'list_np': []}
                if not dict_grs[gr]['open'] and not is_collapsed:
                    dict_grs[gr]['open'] = True
                if dict_grs[gr]['hidden'] and not is_hidden:
                    dict_grs[gr]['hidden'] = False

        for row in t.rows():
            np = row.value('plan.Пномер')
            if np not in dict_info:
                continue
            it = dict_info[np]
            if np == '-1':
                gr = row.value('plan.Группа').strip()
                is_fold = True
            else:
                gr = it['gr']
                is_fold = it['is_fold']
            is_hidden = it['is_hidden']
            is_collapsed = it['is_collapsed']

            if is_fold:
                if dict_grs[gr]['hidden']:
                    row.hide()
                else:
                    row.hide(False)
                    if dict_grs[gr]['open']:
                        row.set_value('plan.ТипГр', FOLDER_OPEN)
                    else:
                        row.set_value('plan.ТипГр', FOLDER_CLOSED)
            else:
                if dict_grs[gr]['hidden']:
                    pass
                else:
                    if dict_grs[gr]['open']:
                        row.hide(False)
                    else:
                        row.hide(True)


# ===========vipoln===========================================================================
def ____________VIPOLN___________________________________():
    pass


def is_otk_nar(str_operations: str, DICT_OPER_NAME: dict = None):
    if DICT_OPER_NAME is None:
        DICT_OPER_NAME = F.deploy_dict_c(CSQ.custom_request_c(CFG.Config.project.db_naryad,
                                                              f"""SELECT * FROM operacii""", rez_dict=True),
                                         'name')
    fl_open_fr_otk = False
    list_opers = str_operations.split('|')
    for oper in list_opers:
        name = oper.split('$')[-1]
        if name in DICT_OPER_NAME and DICT_OPER_NAME[name]['kontrol_opers']:
            fl_open_fr_otk = True
            break
    return fl_open_fr_otk


def processing_fix_of_brak(jur_obj, zadanie, nom_nar):#не актуально
    try:
        if "Исправление" in zadanie and 'Акт №' in zadanie:
            fact_vr = jur_obj.get_summ_poditog()
            tmp = zadanie.split('Акт №')
            act = tmp[-1].split()[0]
            if F.is_numeric(act):
                custom_request_c = f'''UPDATE act SET "Наряд_исправления" = {nom_nar}, 
                "Время_исправления" = {fact_vr} WHERE "Пномер" = {int(act)}'''
                CSQ.custom_request_c(CFG.Config.project.db_act, custom_request_c)
    except:
        CQT.msgbox('Ошибка занесения отметки в акты о браке')
        return


def auto_podtv(glob_fio, nar_obj: Naryads):
    nar_obj.refresh()  # 14.04.2026 Проверка по актуальному объекту
    if nar_obj.count_users() == 2:
        if nar_obj.Фвремя != '' and nar_obj.Фвремя2 != '':
            custom_request_c = (f'UPDATE naryad SET "Подтвержд_вып" = 1, "Подтвержд_вып_дата" = {F.now()!r},'
                                f' "Подтвержд_вып_фио" = {glob_fio!r} WHERE "Пномер" = {nar_obj.Пномер}')
            CSQ.custom_request_c(CFG.Config.project.db_naryad, custom_request_c)
    else:
        custom_request_c = (f'UPDATE naryad SET "Подтвержд_вып" = 1, "Подтвержд_вып_дата" = {F.now()!r},'
                            f' "Подтвержд_вып_фио" = {glob_fio!r} WHERE "Пномер" = {nar_obj.Пномер}')
        CSQ.custom_request_c(CFG.Config.project.db_naryad, custom_request_c)


def get_plan_otk_alias_by_poki(poki):
    return CSQ.custom_request_c(
        CFG.Config.project.db_kplan,
        f'SELECT "Имя" FROM podrazdel WHERE is_control = 1 AND poki = {poki} LIMIT 1',
        hat_c=False,
        one=True,
        one_column=True
    )

class FinishOtkInfo:
    def __init__(self):
        self.finish_exists:bool|None = False
        self.coating_exists:bool|None = False
        self.finish_done:bool|None = False
        self.coating_done:bool|None = False
        self.msg_coating:list[str] = []
        self.msg_finish:list[str] = []

    @property
    def is_сhecked(self)->bool:
        if not self.is_any_exists:#если нет ни финиша ни покрытия пропускаем проверку
            return True
        if self.is_any_done:# если есть выполненные то пропускаем проверку
            return True
        return False

    @property
    def is_any_done(self)->bool:
        if self.coating_done or self.finish_done:
            return True
        return False

    @property
    def is_any_exists(self)->bool:
        if self.finish_exists or self.coating_exists:
            return True
        return False

def check_otk_after_proizv(nom_mk: int,
                           res_o:ResSpec|None=None,
                           )->FinishOtkInfo|None:
    class SimpClsList_opers_otk(F._SimpMeta):
        dse_id: int
        dse_name: str
        count_dse: int
        close_dse: int
        nom_op: str
        name_op: str
        is_finish_otk: int


    if res_o is None:
        res_o = ResSpec(nom_mk)

    oper_by_code, oper_by_name = calc_dicts_opers(CFG.Config.place.poki)

    def get_list_opers_proizv_otk(res:ResSpec, *args)->list[dict]:
        rez = []
        for dse in res.data:
            if len(dse.Операции) <= 1:
                continue
            for i, oper in enumerate(dse.Операции):
                if i == 0:
                    continue
                pev_oper = dse.Операции[i - 1]
                
                current_oper_credentials = oper_by_code.get(oper.Опер_код) or {}
                previous_oper_credentials = oper_by_code.get(pev_oper.Опер_код) or {}

                curr_oper_is_otk = current_oper_credentials.get('kontrol_opers')
                curr_oper_is_finish_otk = current_oper_credentials.get('is_finish_otk')

                if curr_oper_is_otk and (previous_oper_credentials.get('is_coating') or curr_oper_is_finish_otk):#29.10.2026 добавлено поле is_finish_otk для келаста
                    tmp_dict = {'dse_id': dse.Номерпп,
                                'dse_name': f"{dse.Наименование} {dse.Номенклатурный_номер}",
                                'count_dse': dse.Количество,
                                'close_dse': 0,
                                'nom_op': oper.Опер_номер,
                                'name_op': oper.Опер_наименование,
                                'is_finish_otk': curr_oper_is_finish_otk
                                }
                    rez.append(tmp_dict)
        return rez

    list_opers_otk = get_list_opers_proizv_otk(res = res_o)
    finish_otk_info_o = FinishOtkInfo()

    if not list_opers_otk:
        return finish_otk_info_o

    list_opers_otk = [SimpClsList_opers_otk._from_dict(_) for _ in list_opers_otk]


    nars_o= Naryad_list(mk_num=nom_mk)
    for nar in nars_o.dict_naryads.values():
        if not nar.is_confirmed():
            continue
        for elem_o in nar.params_o:
            for i, line_o in enumerate(list_opers_otk):
                if elem_o.ДСЕ_ID == line_o.dse_id and elem_o.Операции_номер == line_o.nom_op:
                    list_opers_otk[i].close_dse += elem_o.Опер_колво


    for item in list_opers_otk:
        if item.is_finish_otk:
            finish_otk_info_o.finish_exists = True
            if item.count_dse == item.close_dse:
                finish_otk_info_o.finish_done = True
        else:
            finish_otk_info_o.coating_exists_exists = True
            if item.count_dse == item.close_dse:
                finish_otk_info_o.coating_done = True

    for item in list_opers_otk:
        if item.count_dse > item.close_dse:
            msg = f"""{item.dse_name}: осталось {item.count_dse - item.close_dse} из {item.count_dse} шт., операция {item.nom_op} {item.name_op}"""
            if item.is_finish_otk:
                finish_otk_info_o.finish_done = False
                finish_otk_info_o.msg_finish.append(msg)
            else:
                finish_otk_info_o.coating_done = False
                finish_otk_info_o.msg_coating.append(msg)
    return finish_otk_info_o

def processing_finish_sign_otk(glob_fio, nom_mk, nom_kpl, nom_nar, nar_obj, poki,jurnal_id:int):
    alias = get_plan_otk_alias_by_poki(poki)  # 08.04.2026
    finish_otk_info_o = None
    if nar_obj.Категория_внепл == 18:  # финишный ОТК20.03.2026
        finish_otk_info_o = FinishOtkInfo()
        messages = []
        is_done = CSQ.custom_request_c(
            CFG.Config.project.db_naryad,
            'UPDATE jur_vnepl SET "Утверждено" = ? WHERE "Номер_внепланового_наряда" = ?',
            list_of_lists_c=[[F.now(), nom_nar]]
        )
        if not is_done:
            messages.append('Не удалось утвердить журнал внеплана')
            return
        query = f"""
            SELECT "mk"."Пномер", mk."НомКплан",
                CASE WHEN "знпр"."№ERP" IS NOT NULL 
                THEN "знпр"."№ERP" 
                ELSE "пл_оуп"."№ERP"
            END AS "Номер_заказа",  
            CASE WHEN "знпр"."№проекта" IS NOT NULL 
                THEN "знпр"."№проекта" 
                ELSE "пл_оуп"."№проекта" 
            END AS "Номер_проекта"
            FROM jur_vnepl 
            INNER JOIN "mk" ON "mk"."Пномер" = "jur_vnepl"."МК" 
            INNER JOIN "пл_оуп" ON "mk"."НомКплан" = "пл_оуп"."НомПл"
            INNER JOIN "знпр" ON "знпр"."s_num" = "пл_оуп"."Пномер_ЗП"
            WHERE "jur_vnepl"."Номер_внепланового_наряда" = {nom_nar}
            LIMIT 1
        """
        kpl_info = CSQ.custom_request_c(
            CFG.Config.project.db_naryad,
            query,
            one=True,
            rez_dict=True,
            attach_dbs=CFG.Config.project.db_kplan
        )
        order_num = kpl_info['Номер_заказа']
        project_num = kpl_info['Номер_проекта']
        num_mk = kpl_info['Пномер']
        nom_kpl = kpl_info['НомКплан']
        if not nom_kpl:
            messages.append('Не удалось загрузить номер плана')
            return

        if not messages:
            finish_otk_info_o.finish_exists = True
            finish_otk_info_o.finish_done = True
        finish_otk_info_o.msg_finish = messages

    else:
        finish_otk_info_o = check_otk_after_proizv(nom_mk)  # Пассивирование Окрашивание Дробеструйная
        order_num = nar_obj.mk.Номер_заказа
        project_num = nar_obj.mk.Номер_проекта
        num_mk = nar_obj.mk.Пномер

    if finish_otk_info_o is None:
        return
    if not finish_otk_info_o.is_any_exists:#если не заложено ни одного ОТК
        return

    if finish_otk_info_o.coating_done:
        custom_request_c = f'''UPDATE "{alias}"  SET ("Контр_покрытие_ФИО", "Контр_покрытие_дата") = (?,?) 
                    WHERE "НомПл" = ?;'''
        param = [glob_fio, F.now(), nom_kpl]  # 15.07.25
        CSQ.custom_request_c(CFG.Config.project.db_kplan, custom_request_c, list_of_lists_c=param)

        try:
            sender = CB24.B24Sender()
            notify_message = f'По {order_num} {project_num} MK №{num_mk} контроль покрытий\n ' \
                             f' успешно пройден {glob_fio} по наряду {nom_nar}'
            sender.send_msg_by_action('Отгрузка на склад', notify_message, poki=poki)
        except:
            pass

    if finish_otk_info_o.finish_done:
        custom_request_c = f'''UPDATE "{alias}"  SET ("Контр_покрытие_ФИО", "Контр_покрытие_дата","Контр_покрытие_журнал") = (?,?,?) 
                    WHERE "НомПл" = ?;'''
        date = CSQ.custom_request_c(CFG.Config.project.db_naryad,
                                    f"""SELECT Дата FROM jurnal where Пномер = {jurnal_id}""",
                                    one=True,one_column=True,hat_c=False)
        param = [glob_fio, date if date else F.now(), jurnal_id ,nom_kpl]  # 15.07.25
        CSQ.custom_request_c(CFG.Config.project.db_kplan, custom_request_c, list_of_lists_c=param)

        try:
            sender = CB24.B24Sender()
            notify_message = f'По {order_num} {project_num} MK №{num_mk} финишный контроль\n ' \
                             f' успешно пройден {glob_fio} по наряду {nom_nar}'
            sender.send_msg_by_action('Отгрузка на склад', notify_message, poki=poki)
        except:
            pass


def ending_oform_zav_nar(nar_obj, glob_otk_kontrol: bool, glob_fio,jurnal_id:int):

    if not CFG.Config.user_config.is_developer:
        if nar_obj.АвтоПодтвержд or glob_otk_kontrol:
            auto_podtv(glob_fio, nar_obj)

    if glob_otk_kontrol:
        nar_obj.get_mk()
        nom_kpl = nar_obj.mk.НомКплан
        type_mk = nar_obj.mk.Тип
        nom_mk = nar_obj.Номер_мк
        nom_nar = nar_obj.Пномер
        zadanie = nar_obj.Задание
        poki = nar_obj.mk.calc_poki()
        if type_mk == 1:  # Тип Плановая
            processing_finish_sign_otk(glob_fio, nom_mk, nom_kpl, nom_nar, nar_obj, poki,jurnal_id)


        #processing_fix_of_brak(jur_obj, zadanie, nom_nar)

def ____________VIPOLN_END__________________________________():
    pass


# ===============================================
# ++ 19.06.2026
class ErpStagesSyncStatus(IntEnum):
    NEED_REFRESH = 1  # Требуется загрузка или повторная сверка
    SYNCED = 2  # Валидный непустой снимок успешно записан

    ORDER_NOT_FOUND = 3  # Заказ на производство не найден в ERP
    ERP_UNAVAILABLE = 4  # Нет связи с 1С, timeout, HTTP/авторизационная ошибка
    STAGES_NOT_CREATED = 5  # ЗП существует, но этапы производства ещё не созданы

    SPECIFICATION_NOT_FOUND = 6  # Этап найден, но его ресурсная спецификация не найдена
    INVALID_RESPONSE = 7  # Некорректный тип или структура ответа ERP
    INTERNAL_ERROR = 8  # Исключение внутри MES при разборе/обработке
    REF_KEY_MISSING = 9  # В MES отсутствует либо некорректен Ref_Key_py


@dataclasses.dataclass(frozen=True, slots=True)
class ErpStagesLoadResult:
    status: ErpStagesSyncStatus
    data: dict[str, dict] | None = None
    detail: str = ""
    http_code: int | None = None

    AUTO_RETRY_STATUSES = (
        ErpStagesSyncStatus.NEED_REFRESH,
        ErpStagesSyncStatus.ORDER_NOT_FOUND,
        ErpStagesSyncStatus.ERP_UNAVAILABLE,
        ErpStagesSyncStatus.STAGES_NOT_CREATED,
        ErpStagesSyncStatus.SPECIFICATION_NOT_FOUND,
    )

    @property
    def success(self) -> bool:
        return self.status == ErpStagesSyncStatus.SYNCED


# -- 19.06.2026


class TkpSchema:
    def __init__(self) -> None:
        self.file_name: str = None  # 'ТКПА_4148_КТ.2503167.01.00_Компенсатор тканевый'
        self.nnom_tkp: str = None  # 'ТКПА_4148_КТ.2503167.01.00'
        self.name_tkp: str = None  # 'Компенсатор тканевый'
        self.s_nom: int = None  # 4148
        self.Структура: list[dict] = None
        self.расчет_по_статистике: bool = None
        self.type_tkp = None
        self.weight: float = None
        self.Параметры: dict = {}
        self.XML_start_from_project_product_type: bool = False  # 12.11.25

    def __contains__(self, item):
        return self.__dict__.get(item) is not None

    def __getitem__(self, item):
        return self.__dict__.get(item)

    def __setitem__(self, key, value):
        setattr(self, key, value)

    def update(self, new_schema_data: dict):
        self.__dict__.update(new_schema_data)

    @property
    def is_tkp(self):
        return self.type_tkp in (2, 3, 4)

    @property
    def is_statistic(self):
        return self.type_tkp == 4

    @property
    def is_analogue(self):
        return self.type_tkp == 3

    @property
    def is_parametric(self):
        return self.type_tkp == 2

    def clear(self):
        self.__init__()


# +++29.08.25
class DATATypesNomenclature:
    def check_ref(self, label_info: QtWidgets.QLabel, ref_key: str):
        _select = '?$select=Description,Parent_Key'
        doc_name = f'Catalog_ВидыНоменклатуры(guid{ref_key!r})'
        code, resp = ODAT.OrdersComposit().get_response(doc_name, wet_filtr=_select, with_cod=True)
        if code != 200 or not resp:
            return
        desc = resp['Description']
        parent_key = resp['Parent_Key']
        label_info.setText(f'Найден вид: {desc!r}')
        return {
            'Ref_Key': ref_key,
            'Наименование': desc,
            'Родитель_Ref_Key': parent_key,
        }

    def insert_type_nomen(self, ref_key: str, name: str, parent_ref_key: str, returning: bool = False):
        poki = CFG.Config.place.poki
        resp = CSQ.custom_request_c(
            CFG.Config.project.db_nomen,
            '''INSERT INTO "ВидыНоменклатуры"("Ref_Key", "name", "Родитель", "poki") VALUES (?, ?, ?, ?) RETURNING s_num''',
            list_of_lists_c=[ref_key, name, parent_ref_key, poki],
            rez_dict=True
        )
        if returning:
            match resp:
                case [{'s_num': s_num}]:
                    return s_num
                case _:
                    return
        return resp

    def get_all_nomen_types_mes(self, attrs=('*',), error_alert: bool = False):
        sql_select = ','.join(attrs)
        nomen_types_MES = CSQ.custom_request_c(
            CFG.Config.project.db_nomen,
            f"""SELECT {sql_select} FROM "ВидыНоменклатуры" WHERE comment != 'Не найден в 1С'""",
            rez_dict=True
        )
        if not nomen_types_MES:
            error_alert and CQT.msgbox('Не удалось запросить ВидыНоменклатуры в БД МЕС')
            return
        return nomen_types_MES

    def get_nomen_type_from_mes_by_uuid(self, attrs: tuple[str]('*', ), ref_key: str) -> list[dict]:
        attrs = ','.join(attrs)
        return CSQ.custom_request_c(
            CFG.Config.project.db_nomen,
            f'SELECT {attrs} FROM "ВидыНоменклатуры" WHERE "Ref_Key" = {ref_key!r}',
            rez_dict=True
        )

    def mark_delete_nomens_by_ref(self, ref_key: str):
        query = f'UPDATE nomen SET "На_удаление" = 1 WHERE "Вид_Ref_Key" = {ref_key!r}'
        return CSQ.custom_request_c(CFG.Config.project.db_nomen, query)

    def get_types_nomen_from_1c(self, alert_error_msg: bool = False):
        addit_names = ''
        if CFG.Config.place.poki == 1:
            addit_names = f"""
                    ОБЪЕДИНИТЬ ВСЕ

                    ВЫБРАТЬ
                        ВидыНоменклатуры.Наименование,
                        УНИКАЛЬНЫЙИДЕНТИФИКАТОР(ВидыНоменклатуры.Ссылка),
                        ВидыНоменклатуры.Родитель.Наименование,
                        УНИКАЛЬНЫЙИДЕНТИФИКАТОР(ВидыНоменклатуры.Родитель.Ссылка)
                    ИЗ
                        Справочник.ВидыНоменклатуры КАК ВидыНоменклатуры
                    ГДЕ
                        ВидыНоменклатуры.Наименование В ("Арматура литейная") 
                    """

        text = f"""ВЫБРАТЬ 
                ВидыНоменклатуры.Наименование КАК Наименование,
                УНИКАЛЬНЫЙИДЕНТИФИКАТОР(ВидыНоменклатуры.Ссылка) КАК Ref_Key,
                ВидыНоменклатуры.Родитель.Наименование КАК Родитель,
                УНИКАЛЬНЫЙИДЕНТИФИКАТОР(ВидыНоменклатуры.Родитель.Ссылка) КАК Родитель_Ref_Key
            ИЗ
                Справочник.ВидыНоменклатуры КАК ВидыНоменклатуры
            ГДЕ
                ВидыНоменклатуры.Ссылка В ИЕРАРХИИ
                        (ВЫБРАТЬ ПЕРВЫЕ 1
                            ВидыНоменклатуры.Ссылка КАК Ссылка
                        ИЗ
                            Справочник.ВидыНоменклатуры КАК ВидыНоменклатуры
                        ГДЕ
                            ВидыНоменклатуры.Наименование = "{CFG.Config.place.Имя}"
                            И ВидыНоменклатуры.ЭтоГруппа = ИСТИНА) 
                И ВидыНоменклатуры.ЭтоГруппа = ЛОЖЬ
                И ВидыНоменклатуры.ПометкаУдаления = ЛОЖЬ

                ОБЪЕДИНИТЬ ВСЕ

                ВЫБРАТЬ 
                ВидыНоменклатуры.Наименование ,
                УНИКАЛЬНЫЙИДЕНТИФИКАТОР(ВидыНоменклатуры.Ссылка) ,
                ВидыНоменклатуры.Родитель.Наименование ,
                УНИКАЛЬНЫЙИДЕНТИФИКАТОР(ВидыНоменклатуры.Родитель.Ссылка) 
            ИЗ
                Справочник.ВидыНоменклатуры КАК ВидыНоменклатуры
            ГДЕ
                ВидыНоменклатуры.Ссылка В ИЕРАРХИИ
                        (ВЫБРАТЬ ПЕРВЫЕ 1
                            ВидыНоменклатуры.Ссылка КАК Ссылка
                        ИЗ
                            Справочник.ВидыНоменклатуры КАК ВидыНоменклатуры
                        ГДЕ
                            ВидыНоменклатуры.Наименование = "Услуги"
                            И ВидыНоменклатуры.ЭтоГруппа = ИСТИНА) 
                И ВидыНоменклатуры.ЭтоГруппа = ЛОЖЬ
                И ВидыНоменклатуры.ПометкаУдаления = ЛОЖЬ

                {addit_names}

            УПОРЯДОЧИТЬ ПО
                Родитель, Наименование """
        code, data = APIERP.get_wet_request(text=text)
        if code != 200 or data is None:
            alert_error_msg and CQT.msgbox('Не удалось запросить виды номенклатуры из ERP')
            return
        return data['data']


class GUITypesNomenclature(DATATypesNomenclature):
    def add_by_ref(self, dialog, window):
        ref_dialog = CQT.LinkDialog(window, validate_ref_func=self.check_ref)
        if ref_dialog.exec() == QtWidgets.QDialog.Accepted and ref_dialog.data:
            print("Подтверждён ref:", ref_dialog.data)
            match ref_dialog.data:
                case {'Ref_Key': ref_key, 'Наименование': name, 'Родитель_Ref_Key': parent_ref}:
                    if self.get_nomen_type_from_mes_by_uuid(attrs=('Ref_Key',), ref_key=ref_key):
                        return CQT.msgbox(f'{name} Уже занесен в БД МЕС')
                    resp = self.insert_type_nomen(ref_key, name, parent_ref)
                    self.fill_nomen_by_nomen_type(nomen_type_ref_key=ref_key, window=window)  # 22.09.25
                    resp and CQT.msgbox('Успешно')
            dialog.reject()

    def prepare_dialog_from_select_nomen_types(self, data_for_table: list[dict], window):
        dialog = CQT.Dialog_tbl(
            window,
            msg=f'Выбор вида номенклатуры по папке: {CFG.Config.place.Имя!r}.\n Чтобы прикрепить вид по ссылке из 1С нажмите "🔗"',
            dict_or_list=data_for_table,
            ExtendedSelection=False
        )
        dialog.btn3 = QtWidgets.QPushButton("🔗")
        dialog.btn3.clicked.connect(lambda *args: self.add_by_ref(dialog, window))
        dialog.ui.buttonBox.addButton(dialog.btn3, QtWidgets.QDialogButtonBox.ActionRole)
        style = dialog.ui.btn_ok.style()
        stylesheets = dialog.ui.btn_ok.styleSheet()
        size = dialog.ui.btn_ok.size()
        font = dialog.ui.btn_ok.font()
        dialog.btn3.setStyle(style)
        dialog.btn3.setStyleSheet(stylesheets)
        dialog.btn3.setFixedSize(QtCore.QSize(size.height(), size.height()))
        dialog.btn3.setFont(font)
        dialog.btn3.setToolTip('Добавить по ссылке из 1С')
        return dialog

    def get_table_choicer_for_insert_nomen_type(self, window, *args):
        data = self.get_types_nomen_from_1c(alert_error_msg=True)
        nomen_types_mes = self.get_all_nomen_types_mes(attrs=('s_num', 'name', 'Ref_Key'))
        if not nomen_types_mes:
            return
        nomen_by_ref = F.deploy_dict_c(nomen_types_mes, 'Ref_Key')
        data_for_table = []
        for nomen in data:
            ref_key = nomen['Ref_Key']
            if ref_key in nomen_by_ref:
                continue
            data_for_table.append({
                'Наименование': nomen['Наименование'],
                'Родитель': nomen['Родитель'],
                'Родитель_Ref_Key': nomen['Родитель_Ref_Key'],
                'Ref_Key': nomen['Ref_Key'],
            })
        dialog = self.prepare_dialog_from_select_nomen_types(data_for_table, window)
        if dialog.exec():
            result = CQT.get_dict_line_form_tbl(dialog.ui.tbl)
            match result:
                case {'Ref_Key': ref_key, 'Наименование': name, 'Родитель_Ref_Key': parent_ref}:
                    resp = self.insert_type_nomen(ref_key, name, parent_ref)
                    self.fill_nomen_by_nomen_type(nomen_type_ref_key=ref_key, window=window)  # 22.09.25
                    resp and CQT.msgbox('Успешно')

    @CPB.progress_decorator  # ++22.09.25
    def fill_nomen_by_nomen_type(
            self,
            nomen_type_ref_key: str,
            window=None,
            ref_key_np: str = '0135f909-5b65-11ee-84bf-00d861dd2b4a',  # Catalog_ВидыЦен Закупочная цена
            hook_prog_bar=None
    ):
        hook_prog_bar.text('Запрос номенклатуры из 1С')
        query = """
        ВЫБРАТЬ
            ЦеныНоменклатуры25СрезПоследних.Цена КАК Цена,
            ЦеныНоменклатуры25СрезПоследних.Номенклатура.Ссылка КАК НоменклатураСсылка
        ПОМЕСТИТЬ ВТ_Цены
        ИЗ
            РегистрСведений.ЦеныНоменклатуры25.СрезПоследних(, ВидЦены.Ссылка = &ВидЦеныСсылка) КАК ЦеныНоменклатуры25СрезПоследних
        ;

        ////////////////////////////////////////////////////////////////////////////////
        ВЫБРАТЬ
            ПРЕДСТАВЛЕНИЕ(УНИКАЛЬНЫЙИДЕНТИФИКАТОР(Номенклатура.Ссылка)) КАК Ref_Key,
            ПРЕДСТАВЛЕНИЕ(УНИКАЛЬНЫЙИДЕНТИФИКАТОР(Номенклатура.ВидНоменклатуры.Ссылка)) КАК Вид_Ref_Key,
            Номенклатура.ЕдиницаИзмерения.Наименование КАК ЕдиницаИзмерения,
            Номенклатура.Код КАК Код,
            Номенклатура.Наименование КАК Наименование,
            Номенклатура.Артикул КАК Артикул,
            Номенклатура.ПометкаУдаления КАК На_удаление,
            ЕСТЬNULL(ПРЕДСТАВЛЕНИЕ(УНИКАЛЬНЫЙИДЕНТИФИКАТОР(Номенклатура.СхемаОбеспечения.Ссылка)), НЕОПРЕДЕЛЕНО) КАК СхемаОбеспечения,
            Номенклатура.ВидНоменклатуры.Наименование КАК Вид,
            ЕСТЬNULL(ВТ_Цены.Цена, 0) КАК Закупочная_цена
        ИЗ
            Справочник.Номенклатура КАК Номенклатура
                ЛЕВОЕ СОЕДИНЕНИЕ ВТ_Цены КАК ВТ_Цены
                ПО (ВТ_Цены.НоменклатураСсылка = Номенклатура.Ссылка)
        ГДЕ
            Номенклатура.ВидНоменклатуры = &ВидНоменклатуры
            и Номенклатура.ПометкаУдаления = ЛОЖЬ
        """
        refs = APIERP.Refs_wet(query)

        ref_price_type = APIERP.Ref_wet('ВидЦеныСсылка', 'Справочники.ВидыЦен', ref_key_np)
        ref_nomen_type = APIERP.Ref_wet('ВидНоменклатуры', 'Справочники.ВидыНоменклатуры', nomen_type_ref_key)
        refs.add_ref(ref_price_type)
        refs.add_ref(ref_nomen_type)
        code, data = APIERP.get_wet_request(
            text=query,
            refs=refs
        )
        nomens_from_1c = data['data']
        if not nomens_from_1c:
            return CQT.msgbox('Сервис не смог связаться с 1С')
        hook_prog_bar.set(30)

        hook_prog_bar.text('Поиск связанной номенклатуры в БД МЕС')

        all_nomens = CSQ.custom_request_c(
            CFG.Config.project.db_nomen,
            'SELECT "Ref_Key", "Вид_Ref_Key" FROM nomen WHERE "На_удаление" != 1',
            rez_dict=True
        )
        if not all_nomens:
            return CQT.msgbox('Бд мес недоступна')
        nomen_by_ref = F.deploy_dict_c(all_nomens, 'Ref_Key')
        hook_prog_bar.set(60)

        hook_prog_bar.text('Запись изменений в БД МЕС')

        logs = []
        unique_key = 'Ref_Key'
        for nomen_1c in nomens_from_1c:
            ref = nomen_1c[unique_key]
            if ref in nomen_by_ref:
                update_template = ','.join(f'"{key}" = ?' for key in nomen_1c if key != unique_key)
                body = [val for key, val in nomen_1c.items() if key != unique_key]
                query_update = f"""
                    UPDATE nomen SET {update_template} WHERE "{unique_key}" = {ref!r}
                """
                response = CSQ.custom_request_c(
                    CFG.Config.project.db_nomen,
                    query_update,
                    list_of_lists_c=[body]
                )
                status = 'Обновлено' if response else 'Ошибка обновления'
            else:
                insert_template_keys = ','.join(nomen_1c)
                insert_template_vals = ','.join('?' for _ in nomen_1c)
                query_insert = f"""
                    INSERT INTO nomen({insert_template_keys})VALUES({insert_template_vals})
                """
                response = CSQ.custom_request_c(
                    CFG.Config.project.db_nomen,
                    query_insert,
                    list_of_lists_c=[list(nomen_1c.values())])
                status = 'Создано' if response else 'Ошибка создания'

            logs.append({'Статус': status, **nomen_1c})
        hook_prog_bar.set(90)

        hook_prog_bar.text('Формирование отчета записи')
        hook_prog_bar.close()
        if window is not None:
            CQT.msgboxg_get_table_ok_inf(window, 'Добавлено', logs)


# ---22.09.25


# 18.07.25++
class TypesWorkingByDirections:
    """
    Представление таблицы: DB_kplan.виды_по_направлениям
    """
    PK_KEY_FOR_GROUP = 'Пномер'

    # Объемно-календарное-планирование->редактирование позиции->пл_топ.Вид
    # ключ для вызова таблицы подбора наименования по характеристикам
    COMBOBOX_KEY_FOR_NAME_COMPOSE = '...Подобрать наименование...'

    # Настройки редуцирования группы
    COLUMN_KEY_FOR_GROUP_UNPACK = 'etaps.имя_в_виды_по_напр'  # Ключ, значение которого будет введено как имя колонки
    COLUMN_VAL_FOR_GROUP_UNPACK = 'коэфф.ratio'  # Ключ, значение которого будет введено как значение колонки

    data_for_name_composite = {  # ++ 25.07.25
        'КТ': {
            'Тип оборуд.': ['К', 'КВ', 'КИ', 'КВИ', 'КИБ', 'КВБ', 'КВИБ'],
            'Тип поставки': ['ТТ', 'Ч', 'М', 'МЧ'],
            'Исполнение': ['000', '010', '020', '001', '011', '021', '101', '111', '121', '202', '212', '222', '203',
                           '213', '223', '303', '313', '323', '404', '414', 'Прокл', 'Полотно', 'Шнур', 'Уник'],
            'Геометрия': ['Кр', 'Пр', 'КП', 'Бг']
        },
        'БСИ': {
            'Тип оборуд.': ['Трмчх', 'Трмчх нф', 'Трмчх сост', 'Гофра', 'Паллет', 'КЗХ', 'Односл', 'Вышивка'],
            'Тип поставки': ['М', 'бМ'],
            'Исполнение': ['О', 'бО'],
            'Геометрия': []
        },
        'ПДШ': {
            'Тип оборуд.': ['Подушка'],
            'Тип поставки': [],
            'Исполнение': [],
            'Геометрия': []
        },
        'ВГ': {
            'Тип оборуд.': ['Вставка', 'Лента'],
            'Тип поставки': [],
            'Исполнение': [],
            'Геометрия': []
        },
        'ДО': {
            'Тип оборуд.': ['Поддон', 'Ящик', 'Оснастка', 'Модельная оснастка'],
            'Тип поставки': ['М', 'бМ'],
            'Исполнение': ['Обычный', 'Усиленный', 'Простая', 'Сложная'],
            'Геометрия': ['Кр', 'Пр', 'КП']
        },
        'РФ': {
            'Тип оборуд.': ['Сшивной', 'Сварной'],
            'Тип поставки': ['М', 'бМ'],
            'Исполнение': [],
            'Геометрия': ['Плоский', 'Круглый']
        },
        'ПрП': {  # 04.02.2026
            'Тип оборуд.': ['Прочие'],
            'Тип поставки': [],
            'Исполнение': [],
            'Геометрия': []
        },
    }

    def __init__(self):
        self.NAPR_DEYAT = CSQ.custom_request_c(CFG.Config.project.db_kplan,
                                               f"""SELECT "Псевдоним", "Пномер" FROM napravl_deyat WHERE state_on_off = 1 and poki = {CFG.Config.place.poki} OR poki is NULL""",
                                               rez_dict=True)
        self.DICT_NAPR_DEYAT_PSDNAME = F.deploy_dict_c(self.NAPR_DEYAT, 'Псевдоним')
        self.list_vid_po_napr = self.get_old_view_response()
        self.dict_vid_po_napr_by_pk = F.deploy_dict_c(self.list_vid_po_napr, 'Пномер')
        self.dict_vid_po_napr_by_name = F.deploy_dict_c(self.list_vid_po_napr, 'Имя')

    def on_checked(self, tbl, new_status, row: int, column: int, *args):
        tbl.item(row, column).setText(str(int(new_status)))

    @CQT.onerror
    def oform_table_attach(self, nomen_types, tbl, *args):
        column_select = CQT.num_col_by_name_c(tbl, 'Выбрать')
        column_pk = CQT.num_col_by_name_c(tbl, 's_num')
        column_ref = CQT.num_col_by_name_c(tbl, 'Ref_Key')  # 26.08.25
        column_parent_ref = CQT.num_col_by_name_c(tbl, 'Родитель_Ref_Key')
        nomen_types_split = {nom_type for nom_type in nomen_types.split(';') if nom_type}
        for row_idx in range(tbl.rowCount()):
            s_num = tbl.item(row_idx, column_pk).text()
            checked = s_num in nomen_types_split
            CQT.add_check_box(tbl, row_idx, column_select,
                              conn_func_checked_row_col=self.on_checked,
                              self=tbl,
                              val=checked)
            tbl.item(row_idx, column_select).setText(str(int(checked)))
        if None not in (column_pk, column_ref, column_parent_ref):
            tbl.hideColumn(column_pk)
            tbl.hideColumn(column_ref)
            tbl.hideColumn(column_parent_ref)

    @CQT.onerror
    def get_marked_nomen_types(self, values):
        pks = []
        nomen_types_instance = GUITypesNomenclature()
        for item in values:
            if item['Выбрать'] == '1':
                if not item['s_num']:  # 26.08.25
                    name = item['Наименование']
                    ref_key = item['Ref_Key']
                    parent_ref = item['Родитель_Ref_Key']
                    s_num = nomen_types_instance.insert_type_nomen(ref_key, name, parent_ref)
                    if s_num is None or s_num == False:
                        return CQT.msgbox(f'Не удалось создать ВидНоменклатуры {name!r} в МЕС')
                    nomen_types_instance.fill_nomen_by_nomen_type(ref_key)  # 22.09.25
                    pks.append(str(s_num))
                else:
                    pks.append(str(item['s_num']))
        return ';'.join(pks)

    @CQT.onerror
    def on_attach(self, window, row, col, tbl, *args):  # 26.08.25
        data_nomen_instance = DATATypesNomenclature()
        data_1c = data_nomen_instance.get_types_nomen_from_1c(alert_error_msg=True)
        if not data_1c:
            return
        nomen_types_mes = data_nomen_instance.get_all_nomen_types_mes(attrs=('s_num',  # 27.10.25 по задаче 100062109
                                                                             'poki',
                                                                             'name',
                                                                             'Ref_Key',
                                                                             'Родитель'), error_alert=True)
        if not nomen_types_mes:
            return
        nomen_by_ref = F.deploy_dict_c(nomen_types_mes, 'Ref_Key')  # 29.08.25
        selected_nomen_types = ''
        column_types = CQT.num_col_by_name_c(tbl, 'ВидыНоменклатуры')
        if column_types is not None:
            item = tbl.item(row, column_types)
            if item is not None:
                selected_nomen_types = item.text()
        data_for_table = []
        for nomen in data_1c:  # 27.10.25 по задаче 100062109
            ref_key = nomen['Ref_Key']
            s_num = ''
            if ref_key in nomen_by_ref:
                nomen_mes = nomen_by_ref.pop(ref_key)
                s_num = nomen_mes['s_num']
            data_for_table.append({
                'Выбрать': '',
                's_num': s_num,
                'Наименование': nomen['Наименование'],
                'Родитель': nomen['Родитель'],
                'Ref_Key': nomen['Ref_Key'],
                'Родитель_Ref_Key': nomen['Родитель_Ref_Key'],
            })
        for key, nomen_mes in nomen_by_ref.items():  # 27.10.25 по задаче 100062109
            if CFG.Config.place.poki == F.valm(nomen_mes['poki']):
                data_for_table.append({
                    'Выбрать': '',
                    's_num': nomen_mes['s_num'],
                    'Наименование': nomen_mes['name'],
                    'Родитель': '',
                    'Ref_Key': key,
                    'Родитель_Ref_Key': nomen_mes['Родитель'],
                })
        selected_nomen_types = ''
        column_types = CQT.num_col_by_name_c(tbl, 'ВидыНоменклатуры')
        if column_types is not None:
            item = tbl.item(row, column_types)
            if item is not None:
                selected_nomen_types = item.text()
        result = CQT.msgboxg_get_table(
            self=window,
            msg='Выбор видов номенклатуры',
            dict_or_list=data_for_table,
            func_oform_tbl=lambda table: self.oform_table_attach(selected_nomen_types, table),
            func_validate=self.get_marked_nomen_types
        )
        if isinstance(result, str) and len(result.split(';')) > 0:
            column_types = CQT.num_col_by_name_c(tbl, 'ВидыНоменклатуры')
            if column_types is not None:
                item = tbl.item(row, column_types)
                if item is not None:
                    item.setText(result)
                    return True
        return False

    def compose_vals(self, tbl, *args):
        napr = self.combo_root.currentText()
        if napr not in self.DICT_NAPR_DEYAT_PSDNAME:
            return CQT.msgbox(f'Не найдено направление {napr!r}')
        val = '-'.join(combo.currentText() for combo in self.combo_others if combo.currentText())
        col_compose = CQT.num_col_by_name_c(tbl, 'compose')
        if col_compose is not None:
            tbl.item(0, col_compose).setText(val)

    @CQT.onerror
    def oform_table_for_name_composite(self, tbl: QtWidgets.QTableWidget, window):
        dynamic_fields = []
        for key, val in self.data_for_name_composite.items():
            dynamic_fields.extend(val.keys())
            break
        column_direction = CQT.num_col_by_name_c(tbl, 'Направление')
        self.combo_root = CQT.add_combobox(table=tbl, j=column_direction, list=self.data_for_name_composite.keys(),
                                           conn_func=self.compose_vals, self=tbl)
        self.combo_root.currentTextChanged.connect(self.update_other_combos)

        self.combo_others = [
            CQT.add_combobox(table=tbl, j=CQT.num_col_by_name_c(tbl, field), conn_func=self.compose_vals, self=tbl)
            for field in dynamic_fields
            if CQT.num_col_by_name_c(tbl, field) is not None
        ]
        self.tbl_types = QtWidgets.QTableWidget()
        CQT.add_btn(
            item=tbl,
            i=0,
            j=CQT.num_col_by_name_c(tbl, 'Подобрать виды номенклатур'),
            text='Подобрать виды номенклатур',
            conn_func_checked_row_col=self.on_attach,
            self=window,
            cell_val=tbl
        )
        column_types = CQT.num_col_by_name_c(tbl, 'ВидыНоменклатуры')  # 26.08.25
        column_compose = CQT.num_col_by_name_c(tbl, 'compose')
        if column_types is not None:
            tbl.setColumnHidden(column_types, True)
        if column_compose is not None:
            tbl.setColumnHidden(column_compose, True)

    def blink_existing_type(self, val, tbl, column_check, msg: str = 'Вид уже существует!'):
        QtWidgets.QApplication.processEvents()
        for row_idx in range(tbl.rowCount()):
            item = tbl.item(row_idx, column_check)
            txt = item.text()
            if txt == val:
                tbl.scrollToItem(item)
                return CQT.blink_obj_c(tbl.parentWidget(), 4, item, msg)
        return

    def check_fill_nomen_types(self, parent_tbl, btn, dialog, tbl, *args):
        if dialog.ui.buttonBox.buttonRole(btn) == QtWidgets.QDialogButtonBox.NoRole:
            return dialog.reject()
        column_nomen_types_btn = CQT.num_col_by_name_c(tbl, 'Подобрать виды номенклатур')
        column_nomen_types = CQT.num_col_by_name_c(tbl, 'ВидыНоменклатуры')  # 26.08.25
        text = tbl.item(0, column_nomen_types).text()
        nomen_types = [nomen_type for nomen_type in text.split(';') if nomen_type != '']
        row = CQT.get_dict_line_form_tbl(tbl, 0)
        if row['compose'] in self.dict_vid_po_napr_by_name:
            return dialog.accept()
        if len(nomen_types) < 1:
            btn_cell = tbl.cellWidget(0, column_nomen_types_btn)
            return CQT.blink_obj_c(dialog, 2, btn_cell, msg='Для создания необходимо привязать вид номенклкатуры')
        return dialog.accept()

    def insert_technological_type(self, type_name: str, napr_pk='', nomen_types: str = ''):
        result = CSQ.custom_request_c(
            CFG.Config.project.db_kplan,
            'INSERT INTO "виды_по_направлению"("Направл", "Имя", "Выборка") VALUES(?, ?, ?) RETURNING "Пномер"',
            list_of_lists_c=[napr_pk, type_name, 0],
            rez_dict=True,
        )
        new_pk = None
        match result:
            case [{'Пномер': result}]:
                new_pk = result
        if new_pk is None:
            return CQT.msgbox(f'Не удалось сохранить вид: {nomen_types!r}')
        result_nomen = CSQ.custom_request_c(
            CFG.Config.project.db_nomen,
            'INSERT INTO "ТехнологическиеВиды"("Пномер", "ВидыНоменклатуры") VALUES(?, ?)',
            list_of_lists_c=[[new_pk, nomen_types]])
        if not result_nomen:
            CSQ.custom_request_c(CFG.Config.project.db_kplan,
                                 f'DELETE FROM "виды_по_направлению" WHERE "Пномер" = {new_pk}')
            CSQ.custom_request_c(CFG.Config.project.db_nomen,
                                 f'DELETE FROM "ТехнологическиеВиды" WHERE "Пномер" = {new_pk}')
            return False
        return True

    @CQT.onerror
    def get_table_for_name_composite(self, window, parent_tbl) -> tuple[str | None, bool]:
        dynamic_fields = []
        for key, val in self.data_for_name_composite.items():
            dynamic_fields.extend(val.keys())
            break
        headers = ["Направление", *dynamic_fields, 'Подобрать виды номенклатур', 'ВидыНоменклатуры',
                   'compose']  # 26.08.25
        row = [''] * len(headers)
        value = CQT.msgboxg_get_table(
            self=window,
            msg='Составление имени',
            dict_or_list=[headers, row],
            btn0_name='Подтвердить',
            func_oform_tbl=lambda tbl: self.oform_table_for_name_composite(tbl, window),
            func_btn0=lambda *args: self.check_fill_nomen_types(parent_tbl, *args),
            show_filtr=False,
            not_standart_close=True,
            ExtendedSelection=False
        )
        if not value:
            return
        napr = self.combo_root.currentText()
        if napr not in window.Data_plan.DICT_NAPR_DEYAT_PSDNAME:
            return CQT.msgbox(f'Не найдено направление {napr!r}')
        napr_pk = self.DICT_NAPR_DEYAT_PSDNAME[napr]
        val = value['compose']
        nomen_types = value['ВидыНоменклатуры']  # 26.08.25
        exists = True
        if val not in window.Data_plan.DICT_VID_PO_NAPR_NAME:
            result = CSQ.custom_request_c(
                CFG.Config.project.db_kplan,
                'INSERT INTO "виды_по_направлению"("Направл", "Имя", "Выборка") VALUES(?, ?, ?) RETURNING "Пномер"',
                list_of_lists_c=[napr_pk, val, 0],
                rez_dict=True,
            )
            new_pk = None
            match result:
                case [{'Пномер': result}]:
                    new_pk = result
            if new_pk is None:
                return CQT.msgbox(f'Не удалось сохранить вид: {val!r} По направлению: {napr}')
            result_nomen = CSQ.custom_request_c(
                CFG.Config.project.db_nomen,
                'INSERT INTO "ТехнологическиеВиды"("Пномер", "ВидыНоменклатуры") VALUES(?, ?)',
                list_of_lists_c=[[new_pk, nomen_types]])
            if not result_nomen:
                CSQ.custom_request_c(CFG.Config.project.db_kplan,
                                     f'DELETE FROM "виды_по_направлению" WHERE "Пномер" = {new_pk}')
                CSQ.custom_request_c(CFG.Config.project.db_nomen,
                                     f'DELETE FROM "ТехнологическиеВиды" WHERE "Пномер" = {new_pk}')
                result = None
            if not result:
                return CQT.msgbox(f'Не удалось сохранить вид: {val!r} По направлению: {napr}')
            exists = False
        window.Data_plan.VID_PO_NAPR = self.get_old_view_response()
        window.Data_plan.DICT_VID_PO_NAPR = F.deploy_dict_c(window.Data_plan.VID_PO_NAPR, 'Пномер')
        window.Data_plan.DICT_VID_PO_NAPR_NAME = F.deploy_dict_c(window.Data_plan.VID_PO_NAPR, 'Имя')
        return val, exists

    def check_ratio_exists(self, type_id: int, etaps_id: int):
        return CSQ.custom_request_c(
            CFG.Config.project.db_kplan,
            'SELECT ratio, Пномер FROM "коэфф_норм_этапов_по_видам_направлений" WHERE виды_по_напр_id = ? AND etaps_id = ?',
            rez_dict=True,
            one=True,
            list_of_lists_c=[[type_id, etaps_id]]
        )

    def update_ratio_by_etap_pk(self, etap_id: int, type_id: int, ratio: float):
        resp_obj = self.check_ratio_exists(type_id, etap_id)
        log = f"Неудалось применить значение значение: {ratio}"
        if resp_obj and 'ratio' in resp_obj:
            previous_ratio = resp_obj['ratio']
            pk = resp_obj['Пномер']
            if str(previous_ratio) == str(ratio):
                return 'Данные не изменились'
            query = f"""
                UPDATE "коэфф_норм_этапов_по_видам_направлений" 
                SET ratio = {ratio}
                WHERE "Пномер" = {pk}
            """
            if CSQ.custom_request_c(CFG.Config.project.db_kplan, query):
                log = f"Значение обновлено было: {previous_ratio} Стало: {ratio}"
        else:
            query = """
                INSERT INTO коэфф_норм_этапов_по_видам_направлений(etaps_id, виды_по_напр_id, ratio)
                VALUES(?, ?, ?)
            """
            if CSQ.custom_request_c(CFG.Config.project.db_kplan, query, list_of_lists_c=[[etap_id, type_id, ratio]]):
                log = f"Применено новое значение: {ratio}"
        return log

    def on_click_create_type(self, parent, tbl, *args):
        result = self.get_table_for_name_composite(parent, parent_tbl=tbl)
        if not isinstance(result, tuple) or not len(result) == 2:
            return
        val, exists = result
        column_name = CQT.num_col_by_name_c(tbl, 'Имя')
        if not exists:
            list_types = self._get_list_types_data_for_on_table()
            CQT.fill_wtabl(list_types, tbl)
            self.decor_change_working_type_table(parent, tbl)
            self.blink_existing_type(val, tbl, column_name, msg='Вид успешно создан!')
            return val
        for row_idx in range(tbl.rowCount()):
            item = tbl.item(row_idx, column_name)
            txt = item.text()
            if txt == val:
                tbl.scrollToItem(item)
                return CQT.blink_obj_c(tbl.parentWidget(), 4, item, 'Вид уже существует!')
        return

    def get_dict_working_types_by_pk(self):
        list_vid_po_napr = self.get_old_view_response()
        dict_vid_po_napr = F.deploy_dict_c(list_vid_po_napr, 'Пномер')
        return dict_vid_po_napr

    # ---- Изменить вид по направлению в указанной таблице -----
    def change_vid_po_napr(self, window, target_table: QtWidgets.QTableWidget, row: int,
                           column: int) -> InteractiveLabelInstance:
        dict_vid_po_napr = self.get_dict_working_types_by_pk()
        current_type = target_table.item(row, column).text()
        current_type_text = ''
        if F.is_numeric(current_type) and int(current_type) in dict_vid_po_napr:
            current_type_text = dict_vid_po_napr[int(current_type)]['Имя']

        widget = CQT.add_interactive_label(target_table, row=row, column=column,
                                           text=current_type_text, txt_cut=14, mark_not_changed_item=False)
        widget.add_button(
            txt_button='Редактировать',
            on_clicked=self.on_click_change_working_type_btn,
            img_path='btn_pl_edit_poz',
            cell_val=window
        )
        return widget

    def decor_change_working_type_table(self, parent, tbl: QtWidgets.QTableWidget, *args):
        add_new_type_column = CQT.num_col_by_name_c(tbl, 'Имя')
        nomen_types_column = CQT.num_col_by_name_c(tbl, 'ВидыНоменклатуры')
        if tbl.item(0, add_new_type_column).text() == '<add_new>':
            CQT.add_btn(tbl, 0, add_new_type_column, text='Создать вид',
                        conn_func_checked_row_col=lambda *args: self.on_click_create_type(parent, tbl, *args))
        # if nomen_types_column is not None: #26.08.25
        #     tbl.hideColumn(nomen_types_column)
        tbl.setSelectionBehavior(QtWidgets.QTableWidget.SelectionBehavior.SelectRows)
        tbl.setSelectionMode(QtWidgets.QTableWidget.SelectionMode.SingleSelection)

    def _get_list_types_data_for_on_table(self):
        list_types = []

        if CFG.Config.place.poki == 1:
            list_types.append({'Пномер': '-', 'Имя': '<add_new>', 'ВидыНоменклатуры': ''})
        dict_vid_po_napr = self.get_dict_working_types_by_pk()
        for key in dict_vid_po_napr.keys():
            if key != 1:
                list_types.append({
                    'Пномер': key,
                    'Имя': dict_vid_po_napr[key]['Имя'],
                    'ВидыНоменклатуры': dict_vid_po_napr[key]['НомерВидаНоменДляСозданияРесЕРП'],
                })
        return list_types

    def check_selected_type(self, window, btn: QtWidgets.QPushButton, dialog: CQT.Dialog_tbl, tbl, *args):
        if dialog.ui.buttonBox.buttonRole(btn) == QtWidgets.QDialogButtonBox.NoRole:
            return dialog.reject()
        current_row = tbl.currentRow()
        row = CQT.get_dict_line_form_tbl(tbl, tbl.currentRow())
        if not row or not isinstance(row, dict):  # 12.08.2026
            return dialog.accept()
        if row['ВидыНоменклатуры']:
            return dialog.accept()
        if not CQT.msgboxgYN('У данного вида по направлению не заполнены виды номенклатур. Заполнить?'):
            return dialog.reject()
        column_types = CQT.num_col_by_name_c(tbl, 'ВидыНоменклатуры')
        column_pk = CQT.num_col_by_name_c(tbl, 'Пномер')
        if None in (column_types, column_pk):
            return dialog.reject()
        if not self.on_attach(window, current_row, column_types, tbl):
            return dialog.reject()
        nomen_types = tbl.item(current_row, column_types).text()
        pk_types = tbl.item(current_row, column_pk).text()
        if not F.is_numeric(pk_types) or int(pk_types) not in self.dict_vid_po_napr_by_pk:
            return dialog.reject()
        if isinstance(nomen_types, str) and nomen_types.strip() != '':
            resp = CSQ.custom_request_c(
                CFG.Config.project.db_nomen,
                'UPDATE "ТехнологическиеВиды" SET "ВидыНоменклатуры" = ? WHERE "Пномер" = ?',
                list_of_lists_c=[[nomen_types, pk_types]]
            )
            if resp:
                CQT.msgbox('Виды успешно привязаны')
                return dialog.accept
        return dialog.reject()

    def on_click_change_working_type_btn(self, widget, row, column, parent, *args):
        dict_vid_po_napr = self.get_dict_working_types_by_pk()
        list_types = self._get_list_types_data_for_on_table()
        result = CQT.msgboxg_get_table(parent, 'Выберите вид по направлению', list_types,
                                       func_oform_tbl=lambda *args: self.decor_change_working_type_table(parent, *args),
                                       func_btn0=lambda *args: self.check_selected_type(parent, *args),
                                       not_standart_close=True,
                                       ExtendedSelection=False)
        if not result or not isinstance(result, dict):
            return
        new_pk = result['Пномер']
        new_name = result['Имя']
        widget.table.item(row, column).setText(new_pk)
        widget.label.setText(new_name)
        if not F.is_numeric(new_pk) or int(new_pk) not in dict_vid_po_napr:
            return
        widget.label.setText(new_name)

    def update_other_combos(self, root_key):
        if root_key in self.data_for_name_composite:
            for i, key in enumerate(self.data_for_name_composite[root_key].keys()):
                combo = self.combo_others[i]
                combo.setEnabled(True)
                combo.clear()
                combo.addItem("")
                combo.addItems(self.data_for_name_composite[root_key][key])
        else:
            for combo in self.combo_others:
                combo.clear()
                combo.addItem("")
                combo.setEnabled(False)

    # -- 25.07.25
    def get_table_for_select_type(self, poz: Pozition, window, *args, **kwargs):  # ++ 21.07.25
        types = self.get_old_view_response()
        result = []
        for item in types:
            type_pk = item['Пномер']
            type_name = item['Имя']
            if not type_name:
                continue
            napr_nickname = item['napravl_deyat.Псевдоним']
            napr_name = item['napravl_deyat.Имя']
            result.append({
                'Пномер': type_pk,
                'Вид': type_name,
                'Наименование направления': napr_name,
                'Псевдоним направления': napr_nickname
            })
        if CQT.msgboxgYN(
                f'Для КПЛ: {poz.Пномер} не заполнен "пл_топ.Вид"',
                btn0_name='Продолжить без вида',
                btn1_name='Заполнить вид'
        ):
            return True
        answer = CQT.msgboxg_get_table(
            window,
            btn0_name='Записать',
            msg=f'Выберите вид по направлению',
            dict_or_list=result,
            ExtendedSelection=False,
            selectRows=True
        )
        if not answer:
            return
        new_type_pk = answer.get('Пномер')
        new_type = answer.get('Вид')
        if not new_type_pk:
            return
        if not CQT.msgboxgYN(f'Вид: {new_type!r} будет записан в "пл_топ.Вид" КПЛ: {poz.Пномер}. Продолжить?'):
            return
        poz.set_new_type_by_direction(new_type_pk)
        confirm_change_type = poz.dict_tables['пл_топ']['Вид']
        if confirm_change_type == 1:
            return
        msg_b24_by_poz_action = Msg_b24(CFG.Config.project.db_kplan,
                                        CFG.Config.project.db_naryad,
                                        db_resxml=CFG.Config.project.db_resxml,
                                        db_users=CFG.Config.project.db_users,
                                        nom_kpl=poz.Пномер)
        msg_b24_by_poz_action.send_msg(type_msg='recalc_time_technolog')
        return True  # -- 21.07.25

    def get_old_view_response(self):
        poki = CFG.Config.place.poki
        query = f"""
                    SELECT
                        "виды_по_направлению"."Пномер" as "{self.PK_KEY_FOR_GROUP}",
                        "виды_по_направлению"."Имя" as "Имя",
                        "виды_по_направлению"."Выборка" as "Выборка",
                        "виды_по_направлению"."кг_на_пост_см" as "кг_на_пост_см",
                        "виды_по_направлению"."vneplan_percent" as "vneplan_percent",
                        "виды_по_направлению"."Утверждены_нормы" as "Утверждены_нормы",
                        "виды_по_направлению"."Направл" as "Направл",
                        "виды_по_направлению"."ВозможностьСозданияНоменМеталоармДляСозданияРесЕРП" as "ВозможностьСозданияНоменМеталоармДляСозданияРесЕРП",
                        "ТехнологическиеВиды"."Примечание" as "Примечание",
                        "ТехнологическиеВиды"."ВидыНоменклатуры" as "НомерВидаНоменДляСозданияРесЕРП",
                        коэфф.ratio as "коэфф.ratio",
                        etaps.имя_в_виды_по_напр as "etaps.имя_в_виды_по_напр",
                        napravl_deyat."Имя" as "napravl_deyat.Имя",
                        napravl_deyat."Псевдоним" as "napravl_deyat.Псевдоним"
                    FROM виды_по_направлению
                     LEFT JOIN коэфф_норм_этапов_по_видам_направлений коэфф ON коэфф.виды_по_напр_id = виды_по_направлению."Пномер"
                     LEFT JOIN etaps ON etaps.s_num = коэфф.etaps_id
                    INNER JOIN napravl_deyat ON виды_по_направлению."Направл" = napravl_deyat."Пномер"
                    LEFT JOIN "ТехнологическиеВиды" ON "ТехнологическиеВиды"."Пномер" = виды_по_направлению."Пномер"
                    WHERE napravl_deyat.poki = {poki} OR napravl_deyat.poki IS NULL
            """
        db_result = CSQ.custom_request_c(
            CFG.Config.project.db_kplan,
            query,
            rez_dict=True,
            attach_dbs=(CFG.Config.project.db_naryad, CFG.Config.project.db_nomen)
        )
        if not db_result:
            return
        grouped_data = self.__group_by(db_result, 'Пномер')
        return self.__unpack_groups_on_column(
            grouped_data,
            self.COLUMN_KEY_FOR_GROUP_UNPACK,
            self.COLUMN_VAL_FOR_GROUP_UNPACK
        )

    def __group_by(self, collection, key: str):
        """Формирование структуры {unique_key: [groups...]}"""
        groups = {}
        for item in collection:
            groups.setdefault(item[key], []).append(item)
        return groups

    def __unpack_groups_on_column(self, grouped_collection: dict[int, list], column_key: str, value_key: str):
        """
        Редуцирование горизонтальных значений группы по
        Из каждого элемента группы берется:
        * значение по ключу @column_key, которое будет выступать колонкой для агрегата.
        * значение по ключу @value_key, которое будет выступать значением колонки для агрегата.
        """
        result = []
        for group_key, group in grouped_collection.items():
            item = {self.PK_KEY_FOR_GROUP: group_key}
            for el in group:
                if column_key in el and value_key in el:
                    key_for_result = el.pop(column_key)
                    val_for_result = el.pop(value_key)
                    if key_for_result is not None and val_for_result is not None:
                        item[key_for_result] = val_for_result
                for key, val in el.items():
                    if key != column_key and key != value_key:
                        item[key] = val
            result.append(item)
        return result


class DtoNotClosedGroups(typing.NamedTuple):
    naryad_pk: int  # noqa
    journa_pk: int  # noqa
    fio: str


def find_not_close_groups() -> list[DtoNotClosedGroups] | None:
    """
    Возвращает объекты журналов, принадлежащие группам нарядов, которые ещё не завершены.
    """
    query = CSQ.SqlQuery(
        sqlite="""
WITH "RankedJournal" AS (
    SELECT
        sub_j.*,
        ROW_NUMBER() OVER (
            PARTITION BY "sub_j"."ФИО", "sub_j"."Номер_наряда"
            ORDER BY DATETIME(sub_j."Дата") DESC
        ) as rn
    FROM jurnal sub_j
    WHERE sub_j.Номер_наряда NOT IN (SELECT Номер_наряда FROM jurnal WHERE Статус = 'Завершен')
)
SELECT "mx_j"."Номер_наряда" AS "Номер_наряда", "mx_j"."Пномер" AS "Номер_журнала", "mx_j"."ФИО" AS "ФИО"
FROM naryad_groups ng
INNER JOIN (
    SELECT "rj"."Статус", "rj"."ФИО", "rj"."Номер_наряда", "rj"."Пномер"
    FROM "RankedJournal" rj
    WHERE rj.rn = 1
) mx_j ON "mx_j"."ФИО" = ng.fio AND ng.id_nar = "mx_j"."Номер_наряда"
WHERE mx_j."Статус" NOT IN ('Завершен', 'Приостановлен')
    """,
        postgres="""
WITH "RankedJournal" AS (
    SELECT
        sub_j.*,
        ROW_NUMBER() OVER (
            PARTITION BY "sub_j"."ФИО", "sub_j"."Номер_наряда"
            ORDER BY CAST(sub_j."Дата" AS TIMESTAMP) DESC
        ) as rn
    FROM jurnal sub_j
    WHERE sub_j."Номер_наряда" NOT IN (SELECT "Номер_наряда" FROM jurnal WHERE "Статус" = 'Завершен')
)
SELECT "mx_j"."Номер_наряда" AS "Номер_наряда", "mx_j"."Пномер" AS "Номер_журнала", "mx_j"."ФИО" AS "ФИО"
FROM naryad_groups ng
INNER JOIN (
    SELECT "rj"."Статус", "rj"."ФИО", "rj"."Номер_наряда", "rj"."Пномер"
    FROM "RankedJournal" rj
    WHERE rj.rn = 1
) mx_j ON "mx_j"."ФИО" = ng.fio AND ng.id_nar = "mx_j"."Номер_наряда"
WHERE mx_j."Статус" NOT IN ('Завершен', 'Приостановлен')
    """)
    result = CSQ.custom_request_c(
        CSQ.DB_NAMES.db_naryad,
        query,
        rez_dict=True,
    )
    if not isinstance(result, list):
        return None
    return [
        DtoNotClosedGroups(naryad_pk=item['Номер_наряда'], journa_pk=item['Номер_журнала'], fio=item['ФИО'])
        for item in result
    ]


# +++ 25.01.2026
def get_start_stop_journal_pairs(
        ex_fio: str | list[str] = None,
        num_naryad: int | list[int] = None,
        between_start_datetime: str = None,
        between_stop_datetime: str = None,
):
    """Выдает выборку записей журнала в разрезе старта + ближайшего финиша/паузы,
         где одна строка состоит из:
            - Старт наряда (запись со статусом Начат)
            - Ближайший финиш/пауза наряда (запись со статусом Приостановлен/Завершен, текущего "отрезка")
        С полями:
            - Номер наряда
            - ФИО исполнителя
            - Пномер старта
            - Пномер паузы/финиша
            - Дата старта
            - Дата паузы/финиша
            - Статус паузы/финиша

    get_start_stop_journal_pairs(between_start_datetime='2025-12-05', between_stop_datetime='2025-12-06')
    """
    where_pg, where_sqlite = "", ""
    journal_where = ""
    if between_start_datetime is not None:
        where_pg += f" AND (CAST(f.start_dt AS TIMESTAMP) >= CAST({between_start_datetime!r} AS TIMESTAMP) OR CAST(f.end_dt AS TIMESTAMP) >= CAST({between_start_datetime!r} AS TIMESTAMP))"
        where_sqlite += f" AND (datetime(f.start_dt) >= datetime({between_start_datetime!r}) OR datetime(f.end_dt) >= datetime({between_start_datetime!r}))"
    if between_stop_datetime is not None:
        where_pg += f" AND (CAST(f.start_dt AS TIMESTAMP) <= CAST({between_stop_datetime!r} AS TIMESTAMP) OR CAST(f.end_dt AS TIMESTAMP) <= CAST({between_stop_datetime!r} AS TIMESTAMP))"
        where_sqlite += f" AND (datetime(f.start_dt) <= datetime({between_stop_datetime!r}) OR datetime(f.end_dt) <= datetime({between_stop_datetime!r}))"
    if ex_fio or num_naryad:
        lst = []
        if num_naryad is not None:
            if isinstance(num_naryad, (int, str)):
                lst.append(f' j."Номер_наряда" = {num_naryad}')
            else:
                pk_joined = ','.join(str(num) for num in num_naryad)
                lst.append(f' j."Номер_наряда" IN ({pk_joined})')
        if ex_fio is not None:
            if isinstance(ex_fio, str):
                lst.append(f' j."ФИО" = {ex_fio!r}')
            else:
                fio_joined = ','.join(repr(fio) for fio in ex_fio)
                lst.append(f' j."ФИО" IN ({fio_joined})')
        journal_where = 'WHERE ' + ' AND '.join(lst)
    query = CSQ.SqlQuery(
        sqlite=f"""
    WITH ordered AS (
              SELECT
                j.*,
                SUM(CASE WHEN j.Статус = 'Начат' THEN 1 ELSE 0 END)
                  OVER (PARTITION BY j.ФИО, j.Номер_наряда ORDER BY j.Дата, j.Пномер) AS frag_id
              FROM jurnal j
              {journal_where}
            ),
            frag AS (
              SELECT
                ФИО,
                Номер_наряда,
                frag_id,
                MIN(CASE WHEN Статус = 'Начат' THEN Пномер END) AS start_pnomer,
                MIN(CASE WHEN Статус = 'Начат' THEN Дата END)   AS start_dt,
                MIN(CASE WHEN Статус IN ('Приостановлен', 'Завершен') THEN Пномер END) AS end_pnomer,
                MIN(CASE WHEN Статус IN ('Приостановлен', 'Завершен') THEN Дата END)   AS end_dt,
                MIN(CASE WHEN Статус = 'Начат' THEN Минут_выгружено_ЕРП END)   AS Минут_выгружено_ЕРП
              FROM ordered
              WHERE frag_id > 0
              GROUP BY ФИО, Номер_наряда, frag_id
            )
            SELECT
              f.start_pnomer,
              f.end_pnomer,
              f.start_dt,
              f.end_dt,
              e.Статус AS end_status,
                e.ФИО as ФИО,
                f."Номер_наряда" AS "Номер_наряда",
              ROUND((JULIANDAY(f.end_dt) - JULIANDAY(f.start_dt)) * 24 * 60, 2) AS duration_min,
              f.Минут_выгружено_ЕРП as Минут_выгружено_ЕРП
            FROM frag f
                JOIN jurnal e ON e.Пномер = f.end_pnomer
            WHERE f.start_pnomer IS NOT NULL
              AND f.end_pnomer IS NOT NULL
        {where_sqlite}
            ORDER BY f.start_dt;
    """,
        postgres=f"""
    WITH ordered AS (
              SELECT
                j.*,
                SUM(CASE WHEN j."Статус" = 'Начат' THEN 1 ELSE 0 END)
                  OVER (PARTITION BY j."ФИО", j."Номер_наряда" ORDER BY j."Дата", j."Пномер") AS frag_id
              FROM jurnal j
              {journal_where}
            ),
            frag AS (
              SELECT
                "ФИО",
                "Номер_наряда",
                frag_id,
                MIN(CASE WHEN "Статус" = 'Начат' THEN "Пномер" END) AS start_pnomer,
                MIN(CASE WHEN "Статус" = 'Начат' THEN "Дата" END)   AS start_dt,
                MIN(CASE WHEN "Статус" IN ('Приостановлен', 'Завершен') THEN "Пномер" END) AS end_pnomer,
                MIN(CASE WHEN "Статус" IN ('Приостановлен', 'Завершен') THEN "Дата" END) AS end_dt,
                MIN(CASE WHEN "Статус" = 'Начат' THEN "Минут_выгружено_ЕРП" END) AS "Минут_выгружено_ЕРП"
              FROM ordered
              WHERE frag_id > 0
              GROUP BY "ФИО", "Номер_наряда", frag_id
            )
            SELECT
              f.start_pnomer,
              f.end_pnomer,
              f.start_dt,
              f.end_dt,
              e."Статус" AS end_status,
                e."ФИО" as "ФИО",
                f."Номер_наряда" AS "Номер_наряда",
              ROUND(
                    (
                        EXTRACT(
                            EPOCH FROM (
                                CAST(f.end_dt AS timestamp) -
                                CAST(f.start_dt AS timestamp)
                            )
                        ) / 60
                    )::numeric,
                    2
                ) AS duration_min,
              f.Минут_выгружено_ЕРП as Минут_выгружено_ЕРП
            FROM frag f
                JOIN jurnal e ON e.Пномер = f.end_pnomer
            WHERE f.start_pnomer IS NOT NULL
              AND f.end_pnomer IS NOT NULL
        {where_pg}
            ORDER BY f.start_dt
    """
    )
    return CSQ.custom_request_c(CFG.Config.project.db_naryad,
                                query, rez_dict=True, attach_dbs=CFG.Config.project.db_users)


def permission_change(app_self, *args):
    window = ACCSSMNGR.CentralWindow(app_self)
    window.showMaximized()


def _add_custom_manual_button(self, tabs: QtWidgets.QTabWidget, index, list_manuals: list[list[str]]):
    def add_tab_into_dict(tabs: QtWidgets.QTabWidget, index: int, button: QtWidgets.QToolButton):
        name_tabs = tabs.objectName()
        if name_tabs not in self._dict_manuals:
            self._dict_manuals[name_tabs] = dict()
        self._dict_manuals[name_tabs][index] = button

    def on_custom_button_clicked(tabs: QtWidgets.QTabWidget, tab: QtWidgets.QWidget, index: int):
        name_point = ''
        if CFG.Config.window_manager.active:
            name_point = CFG.Config.window_manager.active.cfg.app
            if hasattr(CFG.Config.window_manager.active.window, 'NAME_MODULE_BASE'):
                name_point = f" ({CFG.Config.window_manager.active.window.NAME_MODULE_BASE})"
        manual_ui = MNL.start_sub_app(self, tabs, index, name_point)

    tab = tabs.widget(index)
    emo = CEMOJ.ДокументыДанные.open_book.symbol
    ttip = 'Новая документация'
    if CFG.Config.window_manager.active is None:
        raise ValueError(f'Не найден активный класс в window_manager нужно подвязать через CFG.BaseSubWindow.window_binding')
    if [CFG.Config.window_manager.active.cfg.app, tabs.objectName(), tab.objectName()] in list_manuals:
        emo = CEMOJ.ДокументыДанные.archive.symbol
        ttip = 'Документация к ознакомлению'
    # Создаем кнопку
    button = QtWidgets.QToolButton()
    button.setText(emo)
    button.setToolTip(ttip)
    button.setAutoRaise(True)  # Делает кнопку плоской
    button.setFixedSize(QtCore.QSize(18, 18))

    button.clicked.connect(lambda checked, idx=index: on_custom_button_clicked(tabs, tab, index))

    # Размещаем кнопку на вкладке справа
    tabs.tabBar().setTabButton(index, QtWidgets.QTabBar.RightSide, button)
    button.setVisible(False)
    add_tab_into_dict(tabs, index, button)


@CQT.onerror
def connect_manuals(self):
    self._dict_manuals = dict()

    def set_tab_btns_visible(tabs, index, visible: bool):
        btn: QtWidgets.QToolButton = self._dict_manuals[tabs.objectName()][index]
        btn.setVisible(visible)

    def _set_current_visible(tabs: QtWidgets.QTabWidget):
        current_idx = tabs.currentIndex()
        set_tab_btns_visible(tabs, tabs.currentIndex(), True)

    def on_tab_changed(tabs: QtWidgets.QTabWidget, index: int, *args):
        for i in range(tabs.count()):
            set_tab_btns_visible(tabs, i, False)
        set_tab_btns_visible(tabs, index, True)

    list_manuals = CSQ.custom_request_c(CFG_prj.db_files, f"""SELECT 
             name_app,
            name_tabs,
            name_tab
                 FROM manuals group by name_app,
            name_tabs,
            name_tab""", hat_c=False)

    for ui_name, ui in list(self.__dict__.items()):
        if len(ui_name) < 4 and 'ui' in ui_name:
            for item, obj in list(ui.__dict__.items()):
                if isinstance(obj, QtWidgets.QTabWidget):

                    # Подключаем сигнал смены вкладки
                    obj.currentChanged.connect(partial(on_tab_changed, obj))
                    print(f'{obj.objectName()} connected')
                    # Добавляем кнопки на каждую вкладку
                    for i in range(obj.count()):
                        _add_custom_manual_button(self, obj, i, list_manuals)
                    _set_current_visible(obj)

def register_floating_btn_threads(discuss_anchor_field_name:str,
                                  title_ui:str,
                                  discuss_user_field_name:list[str])->CQT.FloatingButtonManager:
    def _make_float_btn_qss(alpha=88):
        """
        alpha: 0..255. 88 ≈ 30% непрозрачности.
        QSS не поддерживает отдельную 'прозрачность' — задаём через rgba.
        """
        r, g, b = 71, 85, 105  # slate-600 — нейтральный серо-синий
        border = "rgba(148, 163, 184, 90)"  # тонкая светлая рамка
        return f"""
            QPushButton {{
                background: rgba({r}, {g}, {b}, {alpha});
                color: #e2e8f0;
                border: 1px solid {border};
                border-radius: 2px;
                padding: 0;

                font-weight: 500;
            }}
            QPushButton:hover {{
                background: rgba(51, 65, 85, {min(alpha + 40, 255)});
                border-color: rgba(148, 163, 184, 150);
            }}
            QPushButton:pressed {{
                background: rgba(30, 41, 59, {min(alpha + 60, 255)});
                border-color: rgba(148, 163, 184, 200);
            }}
            QPushButton:focus {{
                border-color: rgba(96, 165, 250, 200);      /* синий акцент только по фокусу */
                outline: none;
            }}
            QPushButton:disabled {{
                background: rgba({r}, {g}, {b}, 90);
                color: rgba(226, 232, 240, 110);
                border-color: rgba(148, 163, 184, 40);
            }}
        """

    def fnc_oform(tbl:QtWidgets.QtableWidget,i:int,btn:QtWidgets.QPushButton,discuss_anchor_field_name:str,addit_data,*args):
        btn.setText(CEMOJ.ДокументыДанные.new_thread.symbol)
        btn.setToolTip('Создать тему')
        btn.setStyleSheet(_make_float_btn_qss())

    def fnc_on_selection_changed(tbl:QtWidgets.QtableWidget,i:int,btn:QtWidgets.QPushButton,discuss_anchor_field_name:str,addit_data,*args):
        LIM_H = 20
        t = CQT.TableContext(tbl)
        row = t.get_row(i)
        old_size = btn.height()
        row_h = tbl.rowHeight(i) if tbl.rowHeight(i) > LIM_H else LIM_H
        h = row_h-6
        btn.setFixedHeight(h)
        btn.setFixedWidth(h)
        f = btn.font()
        f.setPixelSize(int(btn.height() * 0.6))
        btn.setFont(f)
        delta_y = round((old_size - btn.height())/2)
        if delta_y:
            btn.move(btn.x() + 2* delta_y, btn.y() + delta_y)
        val = row.value(discuss_anchor_field_name)
        tread_row = DISCUSS.CLSS.Discussion.has_discussion(CFG.Config.window_manager.active.cfg.app,
                                        tbl.objectName(),id_row=val)
        if tread_row:
            if DISCUSS.CLSS.Discussion.is_unread_msges(tread_row['id'],tread_row['last_message_at']):
                btn.setText(CEMOJ.ОперацииПроизводства.action.symbol)
                btn.setToolTip('Имеются непрочитанные сообщения')
            else:
                btn.setText(CEMOJ.ДокументыДанные.join_thread.symbol)
                btn.setToolTip('Написать сообщение') #btn.text

        else:
            btn.setText(CEMOJ.ДокументыДанные.new_thread.symbol)
            btn.setToolTip('Создать тему')

    def fnc_on_click(tbl:QtWidgets.QtableWidget,i:int,btn:QtWidgets.QPushButton,discuss_anchor_field_name:str,
                     title_ui:str,discuss_user_field_name:list[str],addit_data,*args):
        print(f'fnc_on_click {i}')
        t = CQT.TableContext(tbl)
        row = t.get_row(i)
        val = row.value(discuss_anchor_field_name)
        list_pairs = []
        for field in discuss_user_field_name:
            if field not in t.nf:
                raise Exception(f'Field {field} not found in table fields')
            field_text =F.sanitize_text(t.text_by_name(field),multiline=False)
            user_val = F.sanitize_text(row.value(field),multiline=False)
            pair_str = f'{field_text}: {user_val}'
            list_pairs.append(pair_str)
        str_list_pairs = ', '.join(list_pairs)
        sub_app = DISCUSS.CentralWindow(CFG.Config.window_manager.active.window,
                                        CFG.Config.window_manager.active.cfg.app,
                                        tbl.objectName(),id_row=val,title_ui=title_ui,user_row=str_list_pairs)
        sub_app.show()

    return CQT.FloatingButtonManager(discuss_anchor_field_name,title_ui,discuss_user_field_name,
                                     fnc_on_click,fnc_on_selection_changed,fnc_oform)


def action_del_msg_b24(self, *args):

    def _parse_b24_msg_link(s: str) -> tuple[int | None, int | None]:
        """Разбирает ссылку/строку запроса B24:
            https://.../online/?IM_DIALOG=chat77068&IM_MESSAGE=12674908
            IM_DIALOG=chat77068&IM_MESSAGE=12674908
        Возвращает (chat_id, message_id) как int, или (None, None).
        """
        if not s or 'IM_DIALOG' not in s:
            return None, None
        m_chat = re.search(r'IM_DIALOG=(?:chat)?(\d+)', s, re.IGNORECASE)
        m_msg = re.search(r'IM_MESSAGE=(\d+)', s, re.IGNORECASE)
        if m_chat and m_msg:
            return int(m_chat.group(1)), int(m_msg.group(1))
        return None, None

    succ, chat_id_str = CQT.get_dialog_choose_text(self, 'chat_id')
    if not succ:
        return

    # 1) Пробуем как ссылку B24 — сразу получаем оба id
    chat_id, message_id = _parse_b24_msg_link(chat_id_str)

    # 2) Не ссылка — значит ожидаем числовой chat_id и спросим message_id
    if chat_id is None:
        if not F.is_numeric(chat_id_str):
            CQT.msgbox(
                'Вставьте ссылку на сообщение B24 '
                '(IM_DIALOG=chat...&IM_MESSAGE=...) или числовой chat_id'
            )
            return
        chat_id = int(chat_id_str)

        succ, message_id_str = CQT.get_dialog_choose_text(self, 'message_id')
        if not succ:
            return
        if not F.is_numeric(message_id_str):
            CQT.msgbox('message_id должен быть числом')
            return
        message_id = int(message_id_str)

    sender = CB24.B24Sender()
    ok = sender.delete_msg_by_chat_id(chat_id, message_id)
    if ok:
        CQT.msgbox(f'Сообщение {message_id} в чате {chat_id} удалено')
    else:
        CQT.msgbox(f'Не удалось удалить сообщение {message_id} в чате {chat_id}')