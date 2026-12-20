import datetime
import sys
import typing
import logging
import copy
import os
import dataclasses
import weakref
from typing import Optional
import config
import project_cust_38.Cust_emoji as CEMOJ

try:
    from PyQt5 import QtCore, QtWidgets
except:
    QtCore = None
    print(f'Cust_config err import QtWidgets')
import project_cust_38.Cust_Functions as F
import project_cust_38.Cust_SQLite as CSQ
import project_cust_38.Constants as APP_CONSTS
try:
    from project_cust_38 import Cust_Qt as CQT
except:
    print(f'Cust_config err import Cust_Qt')

LAZY_LOAD_TIME = 0


class AttrLifespan(dict):
    def __setitem__(self, key, value):
        from types import SimpleNamespace
        if key[:2] != '__' and '__qualname__' in self:
            cls_name = self['__qualname__']
            if cls_name not in globals():
                globals()[self['__qualname__']] = SimpleNamespace()
            instance = globals()[self['__qualname__']]
            setattr(instance, key, value)
        return super().__setitem__(key, value)


class SingletonMeta(type):
    __instances = {}

    def __call__(cls, *args, **kwargs):

        if getattr(cls, "_singleton", True) is False: # если помечен _singleton = False  то не синглтон)
            return super().__call__(*args, **kwargs)
        if cls not in cls.__instances:
            instance = super().__call__(*args, **kwargs)
            cls.__instances[cls] = instance
        return cls.__instances[cls]

    @classmethod
    def __prepare__(mcls, name, bases, **kwargs):
        return AttrLifespan()

    @classmethod
    def clear_instance(mcs, cls):
        """Удаляет сохранённый экземпляр класса"""
        if cls in mcs.__instances:
            del mcs.__instances[cls]


class ConfigMeta(SingletonMeta):  # 18.08.25
    def __init__(cls, name, bases, attrs, **kwargs):
        super().__init__(name, bases, attrs)
        cls.post_init_settings(cls)

    @classmethod
    def post_init_settings(cls, config):
        if hasattr(CSQ.custom_request_c, 'config'):
            setattr(CSQ.custom_request_c, 'config', config)


class Desc:
    def __init__(self, *, is_dynamic: bool = False, sep: str = '|', default=None) -> None:
        self.is_dynamic = is_dynamic
        self.default = default
        self.sep = sep

    def __set_name__(self, owner, name) -> None:
        self.name = name

    def __get__(self, instance, owner):
        expected_item = instance.__dict__.get(self.name)
        if self.is_dynamic or not expected_item:
            if instance.horizontal:
                instance._get_horizontal(self.name)
            else:
                instance._get_vertical(self.name)
            expected_item = instance.__dict__.get(self.name)
        return self.get_clean(instance, expected_item)

    def __set__(self, instance, value):
        attr_type = instance.hints.get(self.name)
        if hasattr(instance, f'clean_{self.name}'):
            return self.__dict__.update({self.name: getattr(instance, f'clean_{self.name}')(value)})
        if attr_type is None or attr_type is False:
            instance.__dict__[self.name] = self.default
        elif isinstance(value, str) and (attr_type is list or attr_type is set or attr_type is tuple):
            instance.__dict__[self.name] = attr_type(value.split(self.sep))
        elif attr_type is bool:
            instance.__dict__[self.name] = bool(int(value))
        elif value is None:
            instance.__dict__[self.name] = self.default
        else:
            instance.__dict__[self.name] = attr_type(value)

    def get_clean(self, instance, value):
        if hasattr(instance, f'clean_{self.name}'):
            return getattr(instance, f'clean_{self.name}')(value)
        return value


class BaseConfig(metaclass=SingletonMeta):
    _CONFIG_DB = F.scfg('BD_users')
    if _CONFIG_DB == '':
        print(f'BD_users not defined')
        F.win_msgbox(message='[Cust_config] База данных конфигураций недоступна')  # 21.11.25
        quit(1)
    __table__ = 'app_config'
    _key_col = 'name'
    _val_col = 'value'
    _description_col = None

    horizontal = False

    def __init__(self, **kwargs):
        self.is_disabled = False
        for key, val in kwargs.items():
            self._key_col = key
            self._val_col = val
        self.hints = typing.get_type_hints(self.__class__)
        if self.horizontal:
            self._get_horizontal()
        else:
            self._get_vertical()

    def _get_horizontal(self, name=None):
        select = name if name else '*'
        where = f" WHERE {self._key_col} = ?"
        count_articles = CSQ.custom_request_c(
            self._CONFIG_DB,
            f'SELECT COUNT(*) as cnt FROM {self.__table__} {where}',
            rez_dict=True, one=True,
            list_of_lists_c=[self._val_col]
        )
        if not isinstance(count_articles, dict) or count_articles['cnt'] == 0:
            print(f'Приложение "{self._val_col}" не найдено в таблице "{self.__table__}"')
            self.is_disabled = True
            return
        result = CSQ.custom_request_c(
            self._CONFIG_DB,
            f'SELECT {select} FROM {self.__table__} {where}',
            rez_dict=True,
            one=True,
            list_of_lists_c=[self._val_col]
        )
        if result == False or not isinstance(result, dict):
            postfix = f'.{name}' if name else ''
            logging.error(f'Не удалось инициализировать конфигурацию {self.__class__.__name__}{postfix}')
            self.is_disabled = True
            return
        for key, value in result.items():
            setattr(self, key, value)

    def _get_vertical(self, name=None):
        where, params = '', [[]]
        if name:
            where = f'WHERE {self._key_col} = ?'
            params = [name]
        query = f'SELECT * FROM {self.__table__} {where}'
        result = CSQ.custom_request_c(
            self._CONFIG_DB,
            query,
            rez_dict=True,
            list_of_lists_c=params
        )
        if result == False or not isinstance(result, list):
            logging.error(f'Не удалось инициализировать конфигурации в {self.__class__.__name__}')
            self.is_disabled = True
            return
        for item in result:
            name = item.get(self._key_col)
            if name is None:
                logging.warning(f'Не найдена конфигурация {self.__class__.__name__}.{self._key_col}')
                break
            value = item.get(self._val_col)
            self.__dict__[f'info_{name}'] = item.get(self._description_col)
            setattr(self, name, value)

    def _set(self, query, **kwargs):
        if CSQ.custom_request_c(self._CONFIG_DB, query):
            fields = ', '.join(f'{key} {value}' for key, value in kwargs.items())
            logging.info(f'В "{self.__class__.__name__}" успешно обновил конфигурации "{fields}"')
            self.__dict__.update(kwargs)

    def __getitem__(self, key):
        return self.__dict__.get(key)


T = typing.TypeVar('T')


class VerticalConfig(BaseConfig, typing.Generic[T]):
    _key_col = 'name'
    _val_col = 'value'
    _description_col = 'comment'

    def set(self, key, new_value):
        query = f"""UPDATE {self.__table__} SET {self._val_col} = '{new_value}' WHERE {self._key_col} = '{key}'"""
        return self._set(query, **{key: new_value})

    @property
    def info(self) -> T:
        return self.Meta(self)

    class Meta:
        def __init__(self, obj):
            self.object = obj

        def __getattr__(self, item):
            obj = self.__dict__.get('object')
            if obj:
                return obj.__dict__.get(f'info_{item}')


class HorizontalConfig(BaseConfig):
    horizontal = True

    def __init__(self,module = None):
        if module is None:
            module = F.name_of_executable_file_c()
        super().__init__(module=module)

    def set(self, **kwargs):
        set_sql = ', '.join(f'{key} = ("{value}")' for key, value in kwargs.items())
        query = f"""UPDATE {self.__table__} SET {set_sql} WHERE {self._key_col} = '{self._val_col}'"""
        return self._set(query, **kwargs)


class ProjectConfig(VerticalConfig['ProjectConfig']):
    """
    config = ProjectConfig()
    config.info.check_vnesenie_trudozatrat # Вывод: В создании проверка на выгрузку турдоазтрат перед распределением

    для внесения своего валидатора можно назначить на метод "clean_ИмяАтрибута" (например def clean_developers(self, text):
    который принимает значение из БД и возвращает измененную версию
    """
    __table__ = 'config'

    developers: str = Desc()
    check_vnesenie_trudozatrat: bool = Desc(is_dynamic=True)
    db_naryad: str = Desc()
    db_files: str = Desc()
    db_kplan: str = Desc()
    db_users: str = Desc()
    db_resxml: str = Desc()
    db_nomen: str = Desc()  # 10.11.25
    db_dse: str = Desc()
    db_flet: str = Desc()
    db_act: str = Desc()
    ERB_BASE_URL: str = Desc()
    tk_temp_folder: str = Desc()
    mk_temp_folder: str = Desc()
    tk_storage_reestr: str = Desc()  # 10.11.25


class AppConfig(HorizontalConfig):
    __table__ = 'app_config'
    app:str = Desc()
    version: str = Desc(is_dynamic=True)
    last_update: str = Desc(is_dynamic=True, default='')
    module: str = Desc()  # 18,08.25
    params: list = Desc(sep='|')
    path: str = Desc()
    is_ui: bool = Desc()  # 11.11.25 Для функций с ветвлением графического/консольного вывода

    def __repr__(self):
        return f"AppConfig(module='{self.module}', version='{self.version}')"



class WindowConfig(HorizontalConfig):
    """Конфиг одного под-окна. Загружается из БД по module. Не синглтон."""
    _singleton = False

    app:str = Desc()
    version: str = Desc(is_dynamic=True)
    last_update: str = Desc(is_dynamic=True, default='')
    module: str = Desc()  # 18,08.25
    params: list = Desc(sep='|')
    path: str = Desc()
    is_ui: bool = Desc()  # 11.11.25 Для функций с ветвлением графического/консольного вывода

    def __init__(self, module: str):
        # module обязателен — иначе HorizontalConfig подставит имя текущего exe
        super().__init__(module=module)

    def __repr__(self):
        return f"WindowConfig(module={getattr(self, 'module', '?')!r})"

class TableRuntimeState:
    """
    Runtime-состояния QTableWidget.
    """
    UPDATING = 'updating'  # общий bulk-update/fill
    CLEARING = 'clearing'  # clear()/setRowCount(0)
    FILLING = 'filling'  # заполнение таблицы данными
    RESTORING_SELECTION = 'restoring_selection'  # возврат current/selection
    EDIT_SYNC = 'edit_sync'  # внутренняя синхронизация itemChanged
    DISPOSING = 'disposing'  # явная очистка runtime-контроллеров
    SORTING = 'sorting'  # сортировка/layout model
    REPAINTING = 'repainting'  # запланированное обновление viewport


@dataclasses.dataclass(frozen=True)
class TableRuntimePolicy:
    """Политика runtime-поведения таблиц."""
    hide_table_default: bool = True
    block_table_signals: bool = True
    block_header_signals: bool = True

    block_cell_widget_signals: bool = False

    restore_selection: bool = True
    restore_scroll: bool = True
    force_viewport_update: bool = True

    repaint_on_exit: bool = False
    process_events_on_exit: bool = False

    dispose_table_context_on_clear: bool = True
    debug: bool = False


class User_emploee():
    def __init__(self, fio: str, user_db: str):
        params = [[fio, fio]]

        if F.is_unique_identifier(fio):
            where = f"""WHERE "employee"."ID_ФизЛица" = ? """
            where_slice = f"""WHERE "КадроваяИстория"."ФизическоеЛицо_Key" = ? """

        else:
            where = f"""WHERE "employee"."ФИО" = ? """
            where_slice = f"""WHERE "ФизическиеЛица"."Наименование" = ? """


        slice = f"""
        WITH slice AS (
            SELECT *
              FROM (
                       SELECT "КадроваяИстория"."ФизическоеЛицо_Key",
                                "КадроваяИстория"."Должность_Key",
                                "Должности"."Наименование" as "Должность_Наименование",
                                "КадроваяИстория"."Подразделение_Key",
                                "КадроваяИстория"."Организация_Key",
                                "КадроваяИстория"."Сотрудник_Key",
                                "КадроваяИстория"."Период",
                                "КадроваяИстория".id,
                                "Подразделения"."Организация_poki",
                              ROW_NUMBER() OVER (PARTITION BY "КадроваяИстория"."ФизическоеЛицо_Key" ORDER BY "КадроваяИстория"."Период" DESC) AS rn
                         FROM "КадроваяИстория"
                         inner join "ФизическиеЛица" ON "ФизическиеЛица"."ФизическоеЛицо_Key" = "КадроваяИстория"."ФизическоеЛицо_Key"
                         inner join "Должности" ON "Должности"."Ref_Key" = "КадроваяИстория"."Должность_Key"
                         inner join "Подразделения" ON "Подразделения"."Подразделение_Key" = "КадроваяИстория"."Подразделение_Key"
                        {where_slice} 
                   )
                   AS ranked
             WHERE rn = 1
             ORDER BY id
)
"""

        fields = f"""
        "employee"."ФИО" as "ФИО",
        "employee"."Пномер" as "Пномер",
        "employee"."Должность" as "Должность",
        "employee"."Статус" as "Статус",
        "employee"."Подразделение" as "Подразделение",
        "employee"."Режим" as "Режим",
        "employee"."Компания" as "Компания",
        "employee"."ID_ФизЛица" as "ID_ФизЛица",
        "employee"."ВидЗанятости" as "ВидЗанятости",
        "employee"."ДатаИзмененияДолжности" as "ДатаИзмененияДолжности",
        "ФизическиеЛица"."Фамилия" as "Фамилия",
        "ФизическиеЛица"."Имя" as "Имя",
        "ФизическиеЛица"."Отчество" as "Отчество",
        "ФизическиеЛица"."Пол" as "Пол",
        "ФизическиеЛица".login as login,
        "ФизическиеЛица".id_bitrix as id_bitrix,
        "slice"."Должность_Key" as "current_Должность_Key",
        "slice"."Должность_Наименование" as "current_Должность",
        "slice"."Подразделение_Key" as "current_Подразделение_Key",
        "slice"."Организация_Key" as "current_Организация_Key",
        "slice"."Сотрудник_Key" as "current_Сотрудник_Key",
        "slice"."Организация_poki" as "current_Организация_poki"
        """

        data = CSQ.custom_request_c(user_db, f""" {slice} SELECT {fields} FROM employee 
         LEFT JOIN "ФизическиеЛица" ON "ФизическиеЛица"."ФизическоеЛицо_Key" = "employee"."ID_ФизЛица"
         LEFT JOIN "slice" on "slice"."ФизическоеЛицо_Key" = "ФизическиеЛица"."ФизическоеЛицо_Key"
        {where};""", rez_dict=True, list_of_lists_c=params)

        if len(data) == 0:
            raise Exception('не найден ФИО в БД')
        self.user_db = user_db
        self.ФИО: str | None = None
        self.ФИОк: str | None = None
        self.Пномер: int | None = None
        self.Должность: str | None = None
        self.Статус: str | None = None
        self.Подразделение: str | None = None
        self.Режим: str | None = None
        self.Компания: str | None = None
        self.ID_ФизЛица: str | None = None
        self.ВидЗанятости: str | None = None
        self.Фамилия: str | None = None
        self.Имя: str | None = None
        self.Отчество: str | None = None
        self.ДатаИзмененияДолжности: str | None = None
        self.Пол: str | None = None
        self.login: str | None = None
        self.id_bitrix: int | None = None
        self.current_Должность_Key: str | None = None
        self.current_Подразделение_Key: str | None = None
        self.current_Организация_Key: str | None = None
        self.current_Сотрудник_Key: str | None = None
        self.current_Организация_poki: int | None = None
        self.history = []

        truth_record = None
        for record in data:
            if record['Статус'] == 'Работа' or record['Должность'] == record['current_Должность']:
                truth_record = record
                break
        if not truth_record:
            truth_record = data[-1]

        for key in truth_record.keys():
            exec(f'self.{key.replace(".", "_")} = record[key]')
        # fix=============
        if self.login:
            self.login = self.login.split(F.sep())[-1]
        postfix = f'.{self.Отчество[0]}' if self.Отчество else ''
        self.ФИОк = f'{self.Фамилия} {self.Имя[0]}{postfix}' if self.Фамилия else '' # 22.06.2026
        # ================
        for item in data:
            self.history.append(item)

    def is_dismissed_now(self, dolgn, date=None):
        user_frame = dict()
        for item in self.history[-1:-1:-1]:
            if item['Должность'] == dolgn:
                user_frame = item
                break
        if len(user_frame) == 0:
            raise Exception('не найдена должность для ФИО в БД')

        if item['Статус'] == 'Увольнение':
            list_states = CSQ.custom_request_c(self.user_db, f"""SELECT s_num, user_id, state, date FROM 
             employee_registr WHERE user_id = "{item['ID_ФизЛица']}" AND state = 10;""", rez_dict=True)
            if date != None:
                if F.strtodate(date) >= list_states[-1]['date']:
                    list_states[-1]['date']
                else:
                    False
            else:
                return list_states[-1]['date']
        else:
            return False

    def __str__(self):
        return f'{self.ФИО} {self.Должность} {self.ID_ФизЛица}'

class WindowNode:
    __slots__ = (
        "cfg", "_window_ref", "_parent_ref", "_children",
        "_manager_ref", "__weakref__",
    )

    def __init__(self, cfg: WindowConfig, manager: "WindowManager",
                 window=None, parent: Optional["WindowNode"] = None):
        self.cfg = cfg
        self._window_ref: Optional[weakref.ref] = None
        self._parent_ref: Optional[weakref.ref] = None
        self._children: list["WindowNode"] = []
        self._manager_ref = weakref.ref(manager)
        if window is not None:
            self.attach_window(window)
        if parent is not None:
            parent.add_child(self)

    def attach_window(self, window) -> None:
        self._window_ref = weakref.ref(window)

    @property
    def window(self):
        return self._window_ref() if self._window_ref else None

    @property
    def is_window_alive(self) -> bool:
        return self.window is not None

    @property
    def parent(self) -> Optional["WindowNode"]:
        return self._parent_ref() if self._parent_ref else None

    @property
    def children(self) -> tuple["WindowNode", ...]:
        return tuple(self._children)

    def add_child(self, node: "WindowNode") -> "WindowNode":
        if node.parent is not None:
            node.parent.remove_child(node)
        node._parent_ref = weakref.ref(self)
        self._children.append(node)
        return node

    def remove_child(self, node: "WindowNode") -> None:
        try:
            self._children.remove(node)
        except ValueError:
            return
        node._parent_ref = None

    def detach(self) -> None:
        p = self.parent
        if p is not None:
            p.remove_child(self)

    def destroy(self) -> None:
        for child in list(self._children):
            child.destroy()
        self._children.clear()
        self.detach()

        w = self.window
        if w is not None:
            mgr = self._manager_ref()
            if mgr is not None:
                mgr._closing.add(id(self))
            try:
                w.close()
            except RuntimeError:
                pass  # C++ объект уже удалён Qt-ом
            finally:
                if mgr is not None:
                    mgr._closing.discard(id(self))
        self._window_ref = None

    def walk(self):
        yield self
        for c in self._children:
            yield from c.walk()

    def find(self, predicate):
        for n in self.walk():
            if predicate(n.cfg):
                return n
        return None

    def __repr__(self):
        return f"WindowNode(cfg={self.cfg!r}, children={len(self._children)})"


class WindowManager:
    _instance = None

    def __new__(cls, *a, **kw):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance.root: Optional[WindowNode] = None
            cls._instance.active: Optional[WindowNode] = None  # для фокуса
            cls._instance._closing: set[int] = set()
        return cls._instance

    def open_window(self, cfg: WindowConfig, window=None,
                    parent_node: Optional[WindowNode] = None) -> WindowNode:
        node = WindowNode(cfg, self, window=window, parent=parent_node)
        if self.root is None:
            self.root = node
        elif parent_node is None:
            self.root.add_child(node)
        self.active = node
        return node

    def close(self, node: WindowNode) -> None:
        if node is None:
            return
        if node is self.root:
            node.destroy()
            self.root = None
            self.active = None
        else:
            node.destroy()
        if self.active is node:
            self.active = self.root

    def is_closing(self, node: WindowNode) -> bool:
        return id(node) in self._closing

    def find(self, predicate):
        return self.root.find(predicate) if self.root else None

    def find_by_module(self, module: str):
        return self.find(lambda c: getattr(c, "module", None) == module)

class BaseSubWindow():

    @staticmethod
    def set_as_root(sub_app):
        module_name = F.name_of_executable_file_c()
        """
        Назначить окно корневым. Если root уже есть — переиспользовать его,
        а окно подвесить как ребёнка. Если root нет — создать.
        Если окно уже привязано (_node есть) — ничего не делаем.
        """
        if hasattr(sub_app, "_node") and sub_app._node is not None:
            return sub_app._node

        mgr = Config.window_manager

        if mgr.root is None:
            cfg = WindowConfig(module=module_name)
            sub_app._node = mgr.open_window(cfg, window=sub_app, parent_node=None)

        return sub_app._node


    @staticmethod
    def window_binding(sub_app, module_name: str, parent_app):
        if hasattr(parent_app, "_node") and parent_app._node is not None:
            parent_node = parent_app._node
        else:
            raise ValueError(f'Не назначен window_binding на parent_app')
        cfg = WindowConfig(module=module_name)
        sub_app._node = Config.window_manager.open_window(
            cfg, window=sub_app, parent_node=parent_node
        )
    """
    @property
    def node(self) -> WindowNode:
        return self._node

    @property
    def cfg(self) -> WindowConfig:
        return self._node.cfg"""

    @staticmethod
    def close_in_event(sub_app):
        if not hasattr(sub_app,'_node'):
            return
        mgr = Config.window_manager
        if mgr.is_closing(sub_app._node):
            # нас сносит родитель — не мешаем, дерево уже чистится

            return
        mgr.close(sub_app._node)



def tmp_dir():
    ima_module = F.name_of_executable_file_c().split('.')[0]
    if F.existence_file_c(os.sep.join([F.put_po_umolch(), 'mes_tmp'])) == False:
        F.create_dir_c(os.sep.join([F.put_po_umolch(), 'mes_tmp']))
    if F.existence_file_c(os.sep.join([F.put_po_umolch(), 'mes_tmp', ima_module])) == False:
        F.create_dir_c(os.sep.join([F.put_po_umolch(), 'mes_tmp', ima_module]))
    return os.sep.join([F.put_po_umolch(), 'mes_tmp', ima_module])


class Erp_base():
    def __init__(self, name: str, db_users: str):
        self.s_num: int | None = None
        self.name: str | None = None
        self.КластерСерверов: str | None = None

        data = CSQ.custom_request_c(db_users, f"""
    SELECT "s_num",
       "name",
       "КластерСерверов"
  FROM "bases_ERP" WHERE name = ?;
""", rez_dict=True, one=True, list_of_lists_c=[name])
        if data:
            for key in data.keys():
                exec(f'self.{key.replace(".", "_")} = data[key]')


def save_tmp_stukt(data, name):
    puth_name = tmp_dir() + os.sep + name + '.pickle'
    F.save_file_pickle(puth_name, data)


def load_tmp_stukt(ima, default_val=None):
    puth_name = tmp_dir() + os.sep + ima + '.pickle'
    if F.existence_file_c(puth_name) == True:
        val = F.load_file_pickle(puth_name)
        return val
    return default_val


def load_place():
    User_config.load_config(Config.user_config)
    SingletonMeta.clear_instance(Place)
    Config.place = Place(Config.user_config.Organization['Значение'])

def tmp_dir():
    ima_module = F.name_of_executable_file_c().split('.')[0]
    if F.existence_file_c(os.sep.join([F.put_po_umolch() ,'mes_tmp'])) == False:
        F.create_dir_c(os.sep.join([F.put_po_umolch() ,'mes_tmp']))
    if F.existence_file_c(os.sep.join([F.put_po_umolch() ,'mes_tmp' , ima_module])) == False:
        F.create_dir_c(os.sep.join([F.put_po_umolch() ,'mes_tmp' , ima_module]))
    return os.sep.join([F.put_po_umolch() ,'mes_tmp' , ima_module])


class System_changes():
    FILE_CHANGE_NAME = 'mes_changes.pickle'
    DIR = tmp_dir()
    PFILE = DIR + F.sep() + FILE_CHANGE_NAME

    B24_FILE_NAME = 'plan_it_form_b24(gen by reiting).pickle'
    B24_DIR = fr'Z:\Data'
    B24_PFILE = B24_DIR + F.sep() + B24_FILE_NAME
    DICT_APP_COMPARE = {
        'МКарты': {'МКарты', 'Сайт', 'ВебПриложение', 'Рейтинг', 'Установщик', 'Этапы'},
        'Просмотр': {'Просмотр', },
        'Техкарты': {'Техкарты', },
        'Создание2': {'Создание2', 'Установщик'},
        'Выполнение2': {'Выполнение2', },
        'csv': {'csv', },
        'АРМ_оператора': {'АРМ_оператора', },
        'Этапы': {'Этапы', },
        'Аутсорс': {'Аутсорс', },
        'Рейтинг': {'Рейтинг', },
        'Установщик': {'Установщик', },
        'КонструкторРС': {'КонструкторРС', },
        'Сайт': {'Сайт', },
        'ВебПриложение': {'ВебПриложение', },
        'АРМ_складского_работника': {'АРМ_складского_работника', },

    }
    DICT_TYPES = {'Мелкие улучшения': CEMOJ.EmojiMain.ОперацииПроизводства.assembly.symbol,
                  'Развитие процессов': CEMOJ.EmojiMain.ПоказателиМетрики.thrive.symbol

                  }

    def __init__(self, window):
        self.db_users = Config.project.db_users
        self.app_self = window
        self.data_setup: datetime.datetime = None
        self.set_passed_news: set = None
        self.app = Config.app.app
        self.b24_source = False
        # self.clear_cache()
        if F.existence_file_c(self.PFILE):
            data = F.load_file_pickle(self.PFILE)
            self.data_setup = data['data_setup']
        else:
            self.data_setup = self.yesterday_end_day(F.date_add_days(F.now(), -7, format_out=''))

    def show_hot(self):
        self.get_news_b24()
        if self.show_news(no_empty_msg=True):
            self.save_cache()

    @staticmethod
    def show(window):
        obj = System_changes(window)
        obj.get_news_b24(False)
        obj.show_news(no_empty_msg=False)

    @classmethod
    def add_action_config(cls, window, self_ui):
        self_ui.action_system_changes = QtWidgets.QAction('История изменений', window)
        if not hasattr(self_ui, 'menu'):
            print(f'Err add_action_config no menu attr')
            quit()
        self_ui.menu.addSeparator()
        self_ui.menu.addAction(self_ui.action_system_changes)
        self_ui.action_system_changes.triggered.connect(lambda _: cls.show(window))
        self_ui.menu.addSeparator()

    @staticmethod
    def yesterday_end_day(start: datetime.datetime = F.now('')):
        return F.start_end_dates_c(F.date_add_time(start, hours=-28), vid='d', format_in='', format_out='')[1]

    def get_news_b24(self, hot=True) -> list[dict]:
        self.news = []
        if self.data_setup == self.yesterday_end_day() and hot:
            return

        news = []
        self.b24_source = True
        if F.existence_file_c(self.B24_PFILE):
            news = F.load_file_pickle(self.B24_PFILE)

        max_date = self.yesterday_end_day()
        for row in news:
            if row['ПРОЦЕНТ ВЫПОЛНЕНИЯ'] != '1':
                continue
            if row['ПП'] != 'MES':
                continue
            if row['ТИП'] not in self.DICT_TYPES:
                continue
            if row['ПРИЛОЖЕНИЕ'] in self.DICT_APP_COMPARE and row['ПРИЛОЖЕНИЕ'] in self.DICT_APP_COMPARE[self.app]:
                date_end_str = row['ДАТА ОКОНЧАНИЯ']
                if F.is_date(date_end_str):
                    date_end = F.strtodate(date_end_str)
                    if not hot or (date_end > self.data_setup and date_end < max_date):
                        self.news.append({
                            '№': row['НОМЕР'],
                            'Тип': self.DICT_TYPES[row['ТИП']],
                            'Дата': F.dateStrToStr(row['ДАТА ОКОНЧАНИЯ'], format_out="%d.%m.%y"),
                            'Инициатор': row['ПОСТАНВОЩИК'],
                            'Описание': row['НАЗВАНИЕ ЗАДАЧИ'],
                            'Результат': row['ОПИСАНИЕ']
                        }
                        )
        return self.news

    def get_news(self) -> list[dict]:
        query = CSQ.SqlQuery(
            sqlite=f"""SELECT system_change.id as "№",
                                system_change.date_time as "Дата",
                                "ФизическоеЛица"."Фамилия" as "Инициатор",
                                system_change.description as "Описание",
                                system_change.result as "Результат"
                                 FROM system_change 
                                 INNER JOIN "ФизическоеЛица" ON
                                 "ФизическоеЛица".id = system_change.customer 
                                 WHERE system_change.app = ? and 
                                datetime(system_change.date_time) >= datetime(?)""",
            postgres=f"""SELECT "system_change"."id" as "№",
                                "system_change"."date_time" as "Дата",
                                "ФизическоеЛица"."Фамилия" as "Инициатор",
                                "system_change"."description" as "Описание",
                                "system_change"."result" as "Результат"
                                 FROM "system_change" 
                                 INNER JOIN "ФизическоеЛица" ON
                                 "ФизическоеЛица".id = system_change.customer 
                                 WHERE system_change.app = %s and 
                                CAST(system_change.date_time AS TIMESTAMP) >= CAST(%s AS TIMESTAMP)"""
        )
        news = CSQ.custom_request_c(self.db_users, query,
                                    rez_dict=True, list_of_lists_c=[[self.app, F.datetostr(self.data_setup)]])
        for row in news:
            row['Дата'] = F.dateStrToStr(row['Дата'], format_out="%d.%m.%y")
        self.news = news
        return news

    def show_news(self, no_empty_msg: bool = True):
        def func_oform(tbl: QtWidgets.QTableWidget):

            nf = CQT.nums_col_by_name_dict(tbl)
            with CQT.table_updating(tbl):
                for i in range(tbl.rowCount()):
                    tbl.setRowHeight(i, 88)
                    for j in range(tbl.columnCount()):
                        if j in (nf['Описание'], nf['Результат']):
                            CQT.font_cell_size_format(tbl, i, j, 12)
                        else:
                            CQT.font_cell_size_format(tbl, i, j, 14)
                tbl.resizeColumnsToContents()
                dlg = tbl.window()
                dlg.showMaximized()
                tbl.columnWidth(nf['Результат'])
                CQT.select_cell(tbl, tbl.rowCount() - 1, 0)
            tbl.setColumnWidth(nf['Описание'], round(tbl.width() * 0.3))
            tbl.setColumnWidth(nf['Результат'], round(tbl.width() * 0.3))

        if self.news:
            CQT.msgboxg_get_table_ok_inf(self.app_self, f' Что нового',
                                         self.news, func_oform_tbl=func_oform,
                                         style_icon=CEMOJ.EmojiMain.ПерсоналРоли.training.symbol,
                                         styleSheet=CQT.WHATS_NEW_CSS

                                         )
            return True
        if not no_empty_msg:
            CQT.msgbox(f'Изменений пока нет')
        return False

    def save_cache(self):
        if self.b24_source:
            self.data_setup = self.yesterday_end_day()
        else:
            self.data_setup = F.now('')
        data = {'data_setup': self.data_setup}
        F.save_file_pickle(self.PFILE, data)

    def clear_cache(self):
        F.delete_file_c(self.PFILE)


def app_profile_settings():
    if QtCore is None:
        return None
    app_name = os.path.splitext(F.name_of_executable_file_c() or '')[0]
    config_dir = QtCore.QStandardPaths.writableLocation(QtCore.QStandardPaths.GenericConfigLocation)
    if not app_name or not config_dir:
        return None
    path = os.path.join(config_dir, 'MES', app_name, 'user_config.ini')
    return QtCore.QSettings(path, QtCore.QSettings.IniFormat)


class User_config(metaclass=SingletonMeta):  # noqa
    UI_FONT_SIZE_DEFAULT_NAME = 'По умолчанию'
    def __init__(self, common_config: ProjectConfig = None):
        self.common_config = common_config  # 18.07.25
        self.window_app = None
        self.cust_windowTitle: str | None = None
        self.user_mode: bool | None = None
        orgnizations = CSQ.custom_request_c(ProjectConfig().db_naryad,
                                            f"""SELECT "Имя" FROM places""",
                                            hat_c=False, one_column=True)
        orgnizations.insert(0, '')
        path_files = F.sep().join([F.path_to_caller_file_c(), 'css'])

        erp_bases = CSQ.custom_request_c(ProjectConfig().db_users,
                                         f"""SELECT name FROM "bases_ERP" where type_base = ?; """,
                                         hat_c=False, one_column=True, list_of_lists_c=['erp'])
        do_bases = CSQ.custom_request_c(ProjectConfig().db_users,
                                         f"""SELECT name FROM "bases_ERP" where type_base = ?; """,
                                         hat_c=False, one_column=True, list_of_lists_c=['do'])

        list_thems = []
        if os.path.exists(path_files):
            list_thems = [_.split('.')[0] for _ in
                          F.list_of_files_c(path_files)[0][2] if _.split('.')[-1] == 'qss']

        data_config_sample = {
            'reset_tbl_filtrs': {'Параметр': 'Сброс фильтров',
                                 'Значение': '',
                                 'Примечание': 'при каждой генерации таблицы, фильтры буду сборшены',
                                 'Default_val': '0',
                                 'type': 'check_box',
                                 'list': None,
                                 'necessary_reload': False,
                                 },
            'ERP_base_name': {
                'Параметр': 'Имя базы ЕРП',
                'Значение': '',
                'Примечание': 'Имя, с которой взаимодействует приложение',
                'Default_val': 'ERP',
                'type': 'combo_box',
                'list': erp_bases,
                'necessary_reload': True,
            },'DO_base_name': {
                'Параметр': 'Имя базы Документооборот',
                'Значение': '',
                'Примечание': 'Имя, с которой взаимодействует приложение',
                'Default_val': 'DMCorp',
                'type': 'combo_box',
                'list': do_bases,
                'necessary_reload': True,
            },
            'Organization': {
                'Параметр': 'Организация',
                'Значение': '',
                'Примечание': '',
                'Default_val': '',
                'type': 'combo_box',
                'list': orgnizations,
                'necessary_reload': True,
            },
            'css_theme': {
                'Параметр': 'Тема',
                'Значение': '',
                'Примечание': 'Оформление',
                'Default_val': 'default',
                'type': 'combo_box',
                'list': list_thems,
                'necessary_reload': False,
            },
            'ui_font_size': {
                'Параметр': 'Базовый размер шрифта',
                'Значение': '',
                'Примечание': 'Размер шрифта в таблицах',
                'Default_val': self.UI_FONT_SIZE_DEFAULT_NAME,
                'type': 'combo_box',
                'list': [self.UI_FONT_SIZE_DEFAULT_NAME] + [str(size) for size in range(8, 17)],
                'necessary_reload': False,
            }
        }

        self.__data_config_sample = data_config_sample
        self.reset_tbl_filtrs = None
        self.ERP_base_name = None
        self.DO_base_name = None
        self.ERP_base: Erp_base | None = None
        self.DO_base: Erp_base | None = None
        self.css_theme = None
        self.ui_font_size = None
        self.Organization = None
        self.User: User_emploee | None = None

        self.load_config()
        try:
            self.User = User_emploee(F.user_full_namre(), self.common_config.db_users)
        except:
            pass

    def __setattr__(self, key, value):
        super().__setattr__(key, value)
        if value is None:
            return
        if key in ('User', 'cust_windowTitle', 'window_app'):
            self.update_window_title()

    @property
    def is_font_size_default(self)-> bool:
        if self.ui_font_size is None:
            return True
        return  self.ui_font_size['Значение'] == self.ui_font_size['Default_val']

    def init_employee(self, fio_or_ref: str) -> bool:

        try:
            new_user = User_emploee(fio_or_ref, self.common_config.db_users)  # 10.03.2026
        except:
            return False
        self.User = new_user
        return True

    def clear_employee(self):
        self.User = None

    @property
    def is_developer(self):  # 18.07.25
        if self.user_mode:
            if F.is_date(self.user_mode, "%Y-%m-%d"):
                if F.now("%Y-%m-%d") == self.user_mode:
                    return False
            else:
                return False
        current_login = F.user_name()
        return current_login in self.common_config.developers.split('|')

    def set_uset_mode(self):
        self.user_mode = F.now("%Y-%m-%d")

    @property
    def _is_developer_by_user(self):  # 18.07.25

        current_login = self.User.login
        return current_login in self.common_config.developers.split('|')

    def set_not_dev(self):
        self.common_config.developers = self.common_config.developers.replace(F.user_name(), '')

    @staticmethod
    def __write_profile_values(settings, values):
        for param, value in values.items():
            settings.setValue(param, value)
        settings.setValue('profile_version', 1)
        settings.sync()
        if settings.status() != QtCore.QSettings.NoError:
            logging.warning('[Cust_config.User_config] Не удалось сохранить профиль: %s', settings.fileName())
            return False
        return True

    def __load_profile_values(self):
        settings = app_profile_settings()
        if settings is not None and settings.contains('profile_version'):
            return {param: settings.value(param, '', type=str) for param in self.__data_config_sample}

        try:
            legacy_data = load_tmp_stukt('user_config', {})
        except (OSError, EOFError):
            logging.warning('[Cust_config.User_config] Не удалось прочитать прежний профиль', exc_info=True)
            legacy_data = {}

        values = {}
        if isinstance(legacy_data, dict):
            for param in self.__data_config_sample:
                row = legacy_data.get(param)
                if isinstance(row, dict) and row.get('Значение') is not None:
                    values[param] = str(row['Значение'])
        if settings is not None:
            self.__write_profile_values(settings, values)
        return values

    def load_config(self=None):
        app_args = F.parse_args(sys.argv)
        if 'UserMode' in app_args:
            self.user_mode = app_args['UserMode']
        values = self.__load_profile_values()
        data_config = copy.deepcopy(self.__data_config_sample)
        for param, dic in data_config.items():
            dic['Значение'] = app_args.get(param, values.get(param, ''))
            if param == 'ui_font_size' and dic['Значение'] not in dic['list']:
                dic['Значение'] = dic['Default_val']
            if dic['Значение'] == '':
                if dic['Default_val'] == '':
                    if isinstance(dic['list'], list):
                        dic['Значение'] = dic['list'][0]
                else:
                    dic['Значение'] = dic['Default_val']
            dic['list'] = str(dic['list'])
            setattr(self, param, dic)
        self._data_config = data_config

        if self.ERP_base_name is not None:
            self.ERP_base = Erp_base(self.ERP_base_name['Значение'], self.common_config.db_users)
        if self.DO_base_name is not None:
            self.DO_base = Erp_base(self.DO_base_name['Значение'], self.common_config.db_users)

    def save_config(self, new_tbl: dict):
        values = {}
        for param in self.__data_config_sample:
            if param in new_tbl:
                value = new_tbl[param]['Значение']
                if value != self._data_config[param]['Значение']:
                    values[param] = value
        settings = app_profile_settings()
        if settings is None and values:
            data_config = copy.deepcopy(self.__data_config_sample)
            values = self.__load_profile_values() | values
            for param, value in values.items():
                data_config[param]['Значение'] = value
            save_tmp_stukt(data_config, 'user_config')
        elif settings is not None and values and not self.__write_profile_values(settings, values):
            return False
        self.load_config()
        return True

    def tbl_config(self):
        tbl = F.dict_of_dicts_to_list_of_lists(self._data_config, 'Nick_name')
        tbl = F.list_of_lists_to_list_of_dicts(tbl)
        return tbl

    def set_sub_window_title(self, sub_self, sub_window_name: str | None = None):
        sub_title = ''
        if self.window_app:
            sub_title = self.window_app.name_module
        if sub_window_name is None:
            sub_window_name = getattr(sub_self, 'NAME_MODULE_BASE', None)
        if sub_window_name:
            sub_title = f'{sub_title} - {sub_window_name}'
        sub_self.setWindowTitle(sub_title)

    def update_window_title(self):
        if self.window_app is None:
            return
        erp_tool_tip = f'База 1С: "{self.ERP_base_name["Значение"]}"'
        login = user_str = ''
        if self.User:  # 10.03.2026
            if self.User.login:
                login = f'/{self.User.login}'
            user_str = f" {self.User.ФИО}{login}"
        cust_windowTitle = ''
        if self.cust_windowTitle:
            cust_windowTitle = f'{50 * ' '}{self.cust_windowTitle}'
        dev_smbl = CEMOJ.EmojiMain.ОборудованиеИнструменты.robot.symbol if self.is_developer else ''
        self.window_app.name_module = (f'{dev_smbl}Приложение "{self.window_app.NAME_MODULE_BASE}":'
                                       f' {user_str}'
                                       f' ({self.Organization["Значение"]})    {erp_tool_tip}{cust_windowTitle}')
        self.set_tooltip(self.window_app)

    def load_user_config(self, window, addit_obj=None):

        self.load_config()
        window.APP_ARGS = Config.app_args
        self.window_app = window

        window.ERP_base_name = f'{self.ERP_base_name["Значение"]}'
        window.USER_CONFIG: User_config = self
        CQT.load_css(window)
        font_size = self.ui_font_size['Значение']
        CQT.apply_app_font_size(None if font_size == self.ui_font_size['Default_val'] else int(font_size))
        CQT.install_qt_russian_locale(QtWidgets.QApplication.instance())

        window.place: Place = Config.place
        window.project: ProjectConfig = Config.project

        self.check_system_change_info(window)
        if addit_obj:
            addit_obj.APP_ARGS: dict = Config.app_args
            addit_obj.USER_CONFIG: User_config = self
            addit_obj.place: Place = Config.place
            addit_obj.project: ProjectConfig = Config.project

    def check_system_change_info(self, window):
        if not Config.app.is_ui:
            return
        if not hasattr(window.ui, 'action_system_changes'):
            System_changes.add_action_config(window, window.ui)
            system_changes = System_changes(window)
            system_changes.show_hot()

    def set_tooltip(self, window):
        window.setWindowTitle(f"{window.name_module}")

    def select_organiztion(self, self_ui):
        self.gui_load(self_ui)

    def gui_load(self, window, *args):
        data_config = self.tbl_config()

        def oforml(tbl: QtWidgets.QTableWidget):
            def set_val_int(val, i, j):
                tbl.item(i, j).setText(str(F.valm(val)))

            def set_val_str(val, i, j):
                tbl.item(i, j).setText(val)

            nf_val = CQT.num_col_by_name_c(tbl, 'Значение')
            nf_type = CQT.num_col_by_name_c(tbl, 'type')
            nf_list = CQT.num_col_by_name_c(tbl, 'list')
            nf_name = CQT.num_col_by_name_c(tbl, 'Nick_name')
            value_width = 90
            for i in range(tbl.rowCount()):
                if tbl.item(i, nf_list).text() == None:
                    continue
                CQT.set_cell_editable(tbl, i, nf_val, True)
                if tbl.item(i, nf_type).text() == 'check_box':
                    val = F.boolm(tbl.item(i, nf_val).text())
                    CQT.add_check_box(tbl, i, nf_val, val=val, conn_func_checked_row_col=set_val_int)
                if tbl.item(i, nf_type).text() == 'combo_box':
                    val = tbl.item(i, nf_val).text()
                    CQT.add_combobox('', tbl, i, nf_val, list=eval(tbl.item(i, nf_list).text()), first_void=False,
                                     conn_func=set_val_str)
                    combo = tbl.cellWidget(i, nf_val)
                    combo.setCurrentText(val)
                    if tbl.item(i, nf_name).text() == 'ui_font_size':
                        size_hint = combo.sizeHint()
                        value_width = max(value_width, size_hint.width() + 4)
                        tbl.setRowHeight(i, max(tbl.rowHeight(i), size_hint.height()))
            tbl.setColumnHidden(nf_name, True)
            tbl.setColumnHidden(CQT.num_col_by_name_c(tbl, 'Default_val'), True)
            tbl.setColumnHidden(CQT.num_col_by_name_c(tbl, 'type'), True)
            tbl.setColumnHidden(CQT.num_col_by_name_c(tbl, 'list'), True)
            tbl.setColumnHidden(CQT.num_col_by_name_c(tbl, 'necessary_reload'), True)
            tbl.setColumnWidth(nf_val, value_width)

        saved = False

        def apply_new_vals(tbl):
            nonlocal saved
            data = F.deploy_dict_c(CQT.list_from_wtabl_c(tbl, rez_dict=True), 'Nick_name')
            saved = self.save_config(data)
            if not saved:
                CQT.msgbox('Не удалось сохранить пользовательские настройки')

        old_config = copy.deepcopy(data_config)
        NAME_MODULE_BASE = ''
        if 'NAME_MODULE_BASE' in window.__dict__:
            NAME_MODULE_BASE = window.NAME_MODULE_BASE
        rez = CQT.msgboxg_get_table(window, 'Настройки', data_config, 'Принять',
                                    WindowTitle=NAME_MODULE_BASE + ' Пользовательские настройки',
                                    style_icon='SP_MessageBoxQuestion', func_oform_tbl=oforml,
                                    func_btn0=apply_new_vals)

        if saved and rez != False:
            data_config = self.tbl_config()
            fl_reload = False
            for elem in data_config:
                for elem_old in old_config:
                    if elem['Nick_name'] == elem_old['Nick_name']:
                        reset_font_size = (elem['Nick_name'] == 'ui_font_size' and
                                           elem['Значение'] == elem['Default_val'])
                        if elem['Значение'] != elem_old['Значение'] and (elem['necessary_reload'] or reset_font_size):
                            fl_reload = True
                            break
                if fl_reload:
                    break
            if fl_reload:
                app = QtWidgets.QApplication.instance()
                top_level = app.topLevelWidgets()
                open_windows = sum(1 for w in top_level if w.isVisible())
                if open_windows == 0:
                    return True
                CQT.msgbox(f'Перезапустить приложение')
                quit()
            self.load_user_config(window)


class CodeNaryad:
    Плановая: int = None
    НеподтвержденныйВнеплан: int = None
    ПодтвержденныйВнеплан: int = None
    Простой: int = None
    _dev: bool | None = None

    def __init__(self, poki, bd: str, dev: bool | None = None):
        self._dev = dev

        lazy_load_time = LAZY_LOAD_TIME if self._dev else 0
        code_naryads = CSQ.custom_request_c(
            bd,
            f'SELECT name, code FROM коды_веплана_для_наряда WHERE poki = {poki}',
            hat_c=False, lazy_method_hours=lazy_load_time
        )
        if isinstance(code_naryads, list):
            for k, v in code_naryads:
                setattr(self, k, v)
        else:
            logging.info('[Cust_config.CodeNaryad] Не удалось инициализировать коды нарядов из-за недоступности БД')


class Evaluation_department_podrazdel_for_reports:
    Имя: str = None

    def __init__(self, eval_podr, bd_kplan: str, dev: bool | None = None):
        self._dev = dev

        lazy_load_time = LAZY_LOAD_TIME if self._dev else 0
        data = CSQ.custom_request_c(
            bd_kplan,
            f'SELECT "Имя" FROM podrazdel WHERE Пномер = {eval_podr}', one_column=True, one=True,
            hat_c=False, lazy_method_hours=lazy_load_time
        )
        if data != False:
            self.Имя = data  # 11.11.25
        else:
            logging.info(
                '[Cust_config.Evaluation_department_podrazdel_for_reports] Не удалось инициализировать имя оценочного подразделения из-за недоступности БД')


@dataclasses.dataclass
class Place(metaclass=SingletonMeta):
    Код: str = None
    Имя: str = None
    Примечание: str = None
    Организация_Key: str = None
    poki: int = None
    letter: str = None
    doc_prefix: str = None
    ИспПроверкуВнесенияТрудозатрат: int = None
    ИспПроверкуТехартыВнесениеВидаИВесаТО: int = None
    ИспПроверкуНаВнесенныйТипПланаОтделомТО: bool = None  # 09.02.2026
    РодительВидаРабот: str = None
    ИспользоватьФильтрМКПоплану: int = None
    prefix_projects_localnet_path: str = None
    projects_localnet_path: str = None
    УИД_ЕРП_Отдел_снабжения: str = None
    evaluation_department: Evaluation_department_podrazdel_for_reports = None
    КодыНарядов: CodeNaryad = None
    limit_time_on_naryad: int = None  # 15.08.25
    КодГруппыРесурсных: str = None  # 20.08.2025
    use_month_closing_block_for_naryads: int = None  # 10.09.2025  100060031 Сергей Козырьков12:36 необходимо снять блок по периоду на время закрытия предыдущих МК в месе,Тренировка,отработка возможных ошибок сотрудников. на срок до 22.09.
    auto_change_state_kplan: int = None  # 18.09.2025  100060322  Дмитрий Никандров09:43, как только выстроим цепочку работы с конструкторами, технологами мы сопоставим статусы и донесем до вас.
    autoload_fact_kpl_onoff: int = None  # 26.09.2025 100060640  тобы в ганте увидеть, что начались работы
    apply_ratio_on_calc_plan_norm: int = None  # 27.01.2026 100065475 выключение/выключение коэффициентов для подгрузки норм позиции
    ref_top_storage: str = None  # 17.02.2026 основной склад
    _dev: bool | None = None

    def __init__(self, organization_name: str | None = None, dev: bool | None = None) -> None:
        self._dev = dev

        lazy_load_time = LAZY_LOAD_TIME if self._dev else 0

        if not organization_name:
            if AppConfig().is_disabled:
                return
            user_config = User_config()
            if (not isinstance(user_config.Organization, dict) or
                    not user_config.Organization.get('Значение')):
                if QtWidgets.QApplication.instance() is None:
                    app = QtWidgets.QApplication(sys.argv)
                widget = QtWidgets.QMainWindow()
                CQT.msgbox('Не выбрана организация')
                if user_config.gui_load(widget):
                    return self.__init__(organization_name=organization_name, dev=dev)
                return
            organization_name = user_config.Organization.get('Значение')
        # db_naryad = F.scfg('Naryad')
        db_naryad = ProjectConfig().db_naryad
        row = CSQ.custom_request_c(db_naryad,
                                   f"""SELECT * FROM places WHERE "Имя" = ?;""",
                                   one=True,
                                   rez_dict=True,
                                   lazy_method_hours=lazy_load_time,
                                   list_of_lists_c=[organization_name])
        if not row:
            F.win_msgbox(f'Ошибка', f'Организация "{organization_name}" не обнаружена')
            raise ValueError('')
        self.КодыНарядов = CodeNaryad(row['poki'], db_naryad, self._dev)
        self.evaluation_department = Evaluation_department_podrazdel_for_reports(
            row['evaluation_department_podrazdel_for_reports'], ProjectConfig().db_kplan, self._dev)

        for key in row.keys():
            exec(f'self.{str(key).replace(".", "_")} = row[key]')


class Config(metaclass=ConfigMeta):  # 18.08.25
    table_runtime: TableRuntimePolicy = TableRuntimePolicy()
    project: ProjectConfig = ProjectConfig()
    app: AppConfig = AppConfig()
    app_constants: APP_CONSTS.CFG = APP_CONSTS.CFG
    user_config: User_config = User_config(common_config=project)  # 18.07.25
    app_args: dict = F.parse_args(sys.argv)
    place: Place = Place(dev=user_config.is_developer)
    window_manager:WindowManager=WindowManager()