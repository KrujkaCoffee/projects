import copy
import datetime
import pathlib
import time
from datetime import datetime as DT, timedelta
import shutil
import os
import subprocess
import sys
import win32net
import win32api
import pickle
import traceback
import zlib
import colorsys
import re
import unicodedata
import html
import base64
import tempfile
import pythoncom
import threading
from time import sleep as time_sleep
import ctypes
import json  # 18.08.25
import hashlib
import inspect
import importlib
from functools import wraps
from typing import Any, Generic, TypeVar, overload, ClassVar, Iterable,Iterator, TYPE_CHECKING, Type
import uuid
import win32com  # 27.02.2026
import winreg
from collections.abc import MutableMapping
from types import ModuleType
import keyword
import unicodedata
from operator import itemgetter
from types import SimpleNamespace
from dataclasses import dataclass, replace
try:
    print(f'import config try...')
    import config

    print(f'import config success')
except:
    print(f'import config err')

try:
    import pyperclip
    import json as js
    from jsonlines import open as jslopen
    import calendar

    from win32com.client import Dispatch
    from win32com.shell import shell, shellcon  # 30.07.25
    from dateutil.relativedelta import relativedelta
    from decimal import Decimal, getcontext
except:
    pass
# HINTS

F = TypeVar('F')
T = TypeVar("T")

if TYPE_CHECKING:
    from project_cust_38.Cust_config import Config
    from project_cust_38.Cust_Qt import TableContext, _ConnectTblMngr


if __name__ == '__main__':
    exit()

# ++27.02.2026

_NOT_LOADED = object()
_MODIFIED_CFG:dict|None = os.environ.get('MODIFIED_CFG', None)
class LazyModule:
    """
    Ленивый import proxy для безопасного импорта

    Пример:
        CFG = LazyModule("project_cust_38.Cust_config")
        CFG.Config
    """

    __slots__ = (
        "_module_name",
        "_module",
        "_lock",
        "_namespace",
        "_global_name",
    )

    def __init__(
        self,
        module_name: str,
        *,
        namespace: MutableMapping[str, Any] | None = None,
        global_name: str | None = None,
    ) -> None:
        if not module_name:
            raise ValueError("module_name не может быть пустым")

        object.__setattr__(self, "_module_name", module_name)
        object.__setattr__(self, "_module", _NOT_LOADED)
        object.__setattr__(self, "_lock", threading.RLock())
        object.__setattr__(self, "_namespace", namespace)
        object.__setattr__(self, "_global_name", global_name)

    @property
    def __name__(self) -> str:
        return object.__getattribute__(self, "_module_name")

    def _load(self) -> ModuleType:
        module = object.__getattribute__(self, "_module")

        if module is not _NOT_LOADED:
            return module

        lock = object.__getattribute__(self, "_lock")

        with lock:
            module = object.__getattribute__(self, "_module")

            if module is not _NOT_LOADED:
                return module

            module_name = object.__getattribute__(self, "_module_name")
            module = importlib.import_module(module_name)

            object.__setattr__(self, "_module", module)

            namespace = object.__getattribute__(self, "_namespace")
            global_name = object.__getattribute__(self, "_global_name")

            if namespace is not None and global_name is not None:
                # Аккуратно заменяем F на настоящий модуль,
                # но только если F всё ещё указывает на этот proxy.
                if namespace.get(global_name) is self:
                    namespace[global_name] = module

            return module

    def resolve(self) -> ModuleType:
        """
        Явно получить настоящий модуль.
        """
        return self._load()

    def __getattr__(self, name: str) -> Any:
        return getattr(self._load(), name)

    def __setattr__(self, name: str, value: Any) -> None:
        if name.startswith("_"):
            object.__setattr__(self, name, value)
            return

        setattr(self._load(), name, value)

    def __delattr__(self, name: str) -> None:
        if name.startswith("_"):
            object.__delattr__(self, name)
            return

        delattr(self._load(), name)

    def __dir__(self) -> list[str]:
        return sorted(set(dir(self._load())))

    def __repr__(self) -> str:
        module_name = object.__getattribute__(self, "_module_name")
        module = object.__getattribute__(self, "_module")

        if module is _NOT_LOADED:
            return f"<LazyModule {module_name!r}, not loaded>"

        return repr(module)



def reorder_table(data, order):
    """
    Переупорядочивает столбцы таблицы (первая строка — заголовки).

    data  : list[list] — таблица, где data[0] это заголовки
    order : list[int]  — индексы столбцов в желаемом порядке

    Возвращает НОВЫЙ список списков:
    сначала столбцы в порядке `order`,
    затем все оставшиеся индексы в исходном порядке.
    """
    if not data:
        return []

    n_cols = len(data[0])
    order = list(order)

    # --- валидация ---
    if len(set(order)) != len(order):
        raise ValueError("order содержит дубликаты")
    for i in order:
        if not isinstance(i, int) or not (0 <= i < n_cols):
            raise ValueError(f"Недопустимый индекс: {i!r} (столбцов: {n_cols})")

    # --- добиваем order остальными индексами в исходном порядке ---
    used = set(order)
    remaining = [i for i in range(n_cols) if i not in used]
    full_order = order + remaining

    # --- быстрая перестановка ---
    if len(full_order) == 1:
        i = full_order[0]
        return [[row[i]] for row in data]

    getter = itemgetter(*full_order)          # работает в C
    return [list(getter(row)) for row in data]

#02.07.2026
def find_via_exe_name(app_name: str, roots: tuple[str, ...] | None = None):
    if roots is None:
        roots = (
            os.path.join(os.environ.get("PROGRAMDATA", ""), r"Microsoft\Windows\Start Menu\Programs"),
            os.path.join(os.environ.get("APPDATA", ""), r"Microsoft\Windows\Start Menu\Programs"),
        )
    shell = win32com.client.Dispatch("WScript.Shell")

    def resolve_lnk(lnk_path: pathlib.Path):
        s = shell.CreateShortcut(str(lnk_path))
        return s.TargetPath, s.Arguments, s.WorkingDirectory

    for root in roots:
        p = pathlib.Path(root)
        if not p.exists():
            continue
        for lnk in p.rglob("*.lnk"):
            target, args, workdir = resolve_lnk(lnk)
            if target and target.endswith(app_name):
                return target
    return None


def find_via_uninstall_registry(display_name_substr: str):
    uninstall_roots = (
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"),
        (winreg.HKEY_CURRENT_USER, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
    )
    for root, subkey in uninstall_roots:
        try:
            with winreg.OpenKey(root, subkey) as k:
                i = 0
                while True:
                    try:
                        child_name = winreg.EnumKey(k, i)
                    except OSError:
                        break
                    i += 1
                    try:
                        with winreg.OpenKey(k, child_name) as ck:
                            try:
                                display_name, _ = winreg.QueryValueEx(ck, "DisplayName")
                            except OSError:
                                continue
                            if display_name_substr.lower() not in display_name.lower():
                                continue
                            for value_name in ("InstallLocation", "DisplayIcon"):
                                try:
                                    val, _ = winreg.QueryValueEx(ck, value_name)
                                    if val:
                                        return val.strip('"')
                                except OSError:
                                    continue
                            try:
                                uninstall_str, _ = winreg.QueryValueEx(ck, "UninstallString")
                                if uninstall_str:
                                    return uninstall_str.strip('"')
                            except OSError:
                                continue
                    except OSError:
                        continue
        except OSError:
            continue
    return None


def get_bitrix24_executor_path():
    raw = find_via_uninstall_registry("Bitrix24")
    if raw:
        candidate = pathlib.Path(raw)
        if candidate.is_file() and candidate.suffix.lower() == ".exe":
            exe_dir = candidate.parent
        elif candidate.is_dir():
            exe_dir = candidate
        else:
            exe_dir = candidate.parent
        found = list(exe_dir.rglob("Bitrix24.exe"))
        if found:
            return str(found[0])

    print('[find_via_uninstall_registry] неудачный поиск Bitrix24.exe')
    return find_via_exe_name("Bitrix24.exe")



# ++27.02.2026

def find_via_exe_name(app_name: str):
    path = os.path.join(os.environ.get("PROGRAMDATA", ""), r"Microsoft\Windows\Start Menu\Programs")
    start_menu_1c = pathlib.Path(path)
    shell = win32com.client.Dispatch("WScript.Shell")

    def resolve_lnk(lnk_path: pathlib.Path):
        s = shell.CreateShortcut(str(lnk_path))
        return s.TargetPath, s.Arguments, s.WorkingDirectory

    for lnk in start_menu_1c.rglob("*.lnk"):
        target, args, workdir = resolve_lnk(lnk)
        if target.endswith(app_name):
            return target

def find_via_format_assoc(formats: tuple[str]):
    def _reg_get(root, subkey):
        try:
            access = winreg.KEY_READ
            with winreg.OpenKey(root, subkey, 0, access) as k:
                val, _ = winreg.QueryValueEx(k, "")
                return val
        except OSError:
            return None

    def _extract_exe(cmd: str | None):
        if not cmd:
            return None
        cmd = cmd.strip()
        if cmd.startswith('"'):
            end = cmd.find('"', 1)
            return cmd[1:end] if end != -1 else None
        return cmd.split(" ", 1)[0]
    try:
        for form in formats:
            progid = _reg_get(winreg.HKEY_CLASSES_ROOT, form)
            cmd = _reg_get(winreg.HKEY_CLASSES_ROOT, fr"{progid}\shell\open\command")
            return _extract_exe(cmd)
    except Exception as e:
        print(e)

def get_1c_executor_path():
    variant_1 = find_via_format_assoc(('.v8l', '.v8i'))
    if variant_1:
        return variant_1
    print('[find_via_format_assoc] неудачный поиск 1cestart.exe')
    return find_via_exe_name("1cestart.exe")

# --27.02.2026

# ++ 11.08.25
def check_network_drive_connection(network_drive: str = 'Z:', network_path: str = r"\\powerz\share\ProdSoft"):
    print(f'==== Проверка подключения диска: {network_drive!r} ====')
    if os.path.exists(network_drive):
        print(f'Диск {network_drive!r} подключен')
        return True
    commands = (
        ["net", "use", f"{network_drive}", network_path],
        ['explorer', 'Z:\\']
    )
    for cmd in commands:
        result = subprocess.run(cmd, capture_output=True, text=True, shell=True, encoding='cp866')
        if os.path.exists(network_path):
            print(f'Диск {network_drive!r} подключен')
            return True
        print(result.stderr)
    print(f'Не удалось подключится к диску {network_drive!r}')
    return False
# -- 11.08.25

def decode_1c_data_version_attribute(base64_string: str):
    """Декодировать атрибут DataVersion 1С в число"""
    decoded_bytes = base64.b64decode(base64_string)
    result_integer = int.from_bytes(decoded_bytes, byteorder='big')
    return result_integer

def file_into_blob(pathf):
    if not existence_file_c(pathf):
        raise FileNotFoundError
    with open(pathf, 'rb') as file:
        return file.read()

def pack_byte_file(data)->bytes:
    compressed_data = zlib.compress(data, zlib.Z_BEST_COMPRESSION)
    print(f"Оригинальный размер: {get_size_of_object(data)}")
    # Оригинальный размер: 
    print(f"Сжатый размер: {get_size_of_object(compressed_data)}")
    # Сжатый размер: 
    return compressed_data

def get_size_of_object(data:bytes)->int:
    return sys.getsizeof(data)

def unpack_byte_file(data):
    decompressed_data = zlib.decompress(data)
    print(f"Сжатый размер: {get_size_of_object(data)}")
    # Сжатый размер: 1024
    print(f"Распакованный размер: {get_size_of_object(decompressed_data)}")
    # Распакованный размер: 1000033
    return decompressed_data


def clear_free_items(spis: list):
    if '' in spis:
        spis.remove('')
    return spis


def name_of_executable_file_c():
    try: #18.08.25 во время запуска через редактор __file__ в интерактиве отсутствует (так же интерактив
        if getattr(sys, 'frozen', False):
            return os.path.basename(sys.executable)
        elif hasattr(sys.modules['__main__'], '__file__'):
            return os.path.basename(sys.modules['__main__'].__file__)
        elif sys.argv[0]:
            return os.path.basename(sys.argv[0])
        else:
            return None
    except Exception as e:
        return None
    # tmp = os.path.abspath(sys.modules['__main__'].__file__).split(os.sep)[-1]
    # return tmp
def name_of_caller_file(depth=1):
    try:
        if getattr(sys, 'frozen', False):
            return os.path.basename(sys.executable)

        frame = sys._getframe(depth)
        caller_file = frame.f_globals.get('__file__', False)

        if caller_file:
            return os.path.basename(caller_file)

        # fallback'и для интерактива / exec / -c
        if sys.argv and sys.argv[0]:
            return os.path.basename(sys.argv[0])

        return None
    except Exception:
        return None

    return None
#++08.07.25
def cache_result(minutes: int, tmp_path: str = None):
    """
    Использование:
        @cache_results(minutes=120)
        def get_many_data():
            return []

    Поведение: Кэширует результат функции на указанное кол-во минут
        Сохранение кэша: Если результат отсутствует запись в файл кэша не будет совершена
        Загрузка кэша: Если кэш каким-либо образом был загружен пустым/повредился/отчистился

    Если ошибка чтение/запись/хэширование аргументов:
        Оповещение ошибки в консоль + функция вызывается без кэширования не нарушая поведение программы

    Директория хранения:
        Кэш(tmp_path) хранится в папке ${TEMP} Windows
    """
    if tmp_path is None:
        tmp_path = tempfile.gettempdir()
    def wrap_fn(func):
        executor = name_of_executable_file_c()
        func_module = func.__module__
        func_name = func.__name__

        error_write = f"Cust_Functions.cache_results | Ошибка кэширования функции: {func_name!r} в путь: {tmp_path!r}"
        error_read = f"Cust_Functions.cache_results | Ошибка чтения кэша функции: {func_name!r} из пути: {tmp_path!r}"
        error_hash = f"Cust_Functions.cache_results | Ошибка хэширования аргументов: %s функции: {func_name!r} из пути: {tmp_path!r}"

        filename = f'{executor}.{func_module}.{func_name}.pickle'
        def wrapper(*args, **kwargs):
            now_stamp = time.time()
            try:
                binary_args = pickle.dumps((args, kwargs))
                hash_args = hashlib.md5(binary_args).hexdigest()
            except Exception as e:
                print(error_hash % f"args: {args} kwargs: {kwargs}")
                return func(*args, **kwargs)
            cache_path = pathlib.Path(tmp_path) / (hash_args + filename)
            if cache_path.exists() and now_stamp - cache_path.stat().st_mtime < minutes * 60:
                try:
                    cache = pickle.loads(cache_path.read_bytes())
                except Exception as e:
                    print(error_read)
                    return func(*args, **kwargs)
                if cache:
                    return cache
            result = func(*args, **kwargs)
            if result:
                try:
                    cache_path.write_bytes(pickle.dumps(result))
                except Exception as e:
                    print(error_write, e)
            return result
        return wrapper
    return wrap_fn
#-- 08.07.25



class Registry(Generic[T]):
    """Namespace of constants of type T. Subclasses declare attributes."""

    _value_type: ClassVar[type]  # задаётся в подклассе

    @classmethod
    def items(cls) -> Iterable[T]:
        for name, value in vars(cls).items():
            if isinstance(value, cls._value_type):
                yield name, value

    @classmethod
    def values(cls) -> Iterable[T]:
        for value in vars(cls).values():
            if isinstance(value, cls._value_type):
                yield value
    @classmethod
    def keys(cls) -> Iterable[T]:
        for key, value in vars(cls).items():
            if isinstance(value, cls._value_type):
                yield key

class _Meta(type):
    """Метакласс — ловит обращения к атрибутам класса."""
    def __getattribute__(cls, name: str):
        # 1) обычный lookup (найдёт property-дескриптор)
        attr = type.__getattribute__(cls, name)

        # 2) если это property и запрошен на классе — вернуть str(name)
        if isinstance(attr, property):
            return str(name)

        # 3) если это обычная функция/дескриптор — можно тоже обработать
        return attr

    def __getattr__(cls, name: str):
        aliases = cls.__dict__.get("DICT_ALIASES",None)
        if aliases is None:
            aliases =  {}
        if name in aliases:
            return str(name)
        raise AttributeError(
            f"type object '{cls.__name__}' has no attribute '{name}'"
        )

@dataclass(frozen=True)
class AttrInfo:
    alias: str
    is_uid: bool = False
    visible: bool = True
    name: str = ""      # автозаполняется в _SimpTemplateAliases из ключа

    @property
    def alias_ui(self) -> str:
        return self.alias if self.visible else f"_{self.alias}"

class _SimpTemplateAliases(dict[str, AttrInfo]):
    """DICT_ALIASES: name -> AttrInfo.

    Принимает либо **kwargs, либо готовый dict (для auto-wrap):
        _SimpTemplateAliases(id=AttrInfo("ID", is_uid=True), name="Наименование")
        _SimpTemplateAliases({"id": AttrInfo("ID", is_uid=True), "name": "Наименование"})
    """

    def __init__(self, mapping: dict | None = None, /, **fields):
        items = dict(mapping or {})
        items.update(fields)
        super().__init__({k: self._coerce(k, v) for k, v in items.items()})

    @staticmethod
    def _coerce(key: str, spec: "str | AttrInfo") -> AttrInfo:
        if isinstance(spec, str):
            return AttrInfo(alias=spec, name=key)
        if isinstance(spec, AttrInfo):
            if spec.name == key:
                return spec  # не копируем
            return replace(spec, name=key)  # frozen → новая копия
        raise TypeError(
            f"_SimpTemplateAliases[{key!r}]: AttrInfo or str expected, got {type(spec).__name__}"
        )

    def _explicit_uid_name(self) -> str | None:
        for name, it in self.items():
            if it.is_uid:
                return name
        return None

    def resolve_uid_name(self, default: str) -> str:
        return self._explicit_uid_name() or default

    def to_alias_map(self) -> dict[str, str]:
        return {name: it.alias for name, it in self.items()}

    def _header(self)->list[str]:
        return list(self.keys())

    def _ui_alias_header(self)->list[str]:
        return [it.alias_ui for name, it in self.items()]

    def to_ui_alias_map(self,hide_invisble:bool=False) -> dict[str, str]:
        """
            Возвращает алиасы с "_"... если visible=False
        """
        return {name: it.alias_ui for name, it in self.items() if (it.visible if hide_invisble else True)}

    @property
    def _is_empty(self) -> bool:
        return len(self) == 0

    def __repr__(self) -> str:
        parts = []
        for name, it in self.items():
            tag = "uid" if it.is_uid else ("hidden" if not it.visible else "")
            parts.append(f"{name}={it.alias!r}" + (f"[{tag}]" if tag else ""))
        return f"_SimpTemplateAliases({', '.join(parts)})"

class _SimpTemplate():#построение данных для таблицы:

    TRANSPONE_NAME = '_name'
    TRANSPONE_VALUE_NAME = 'value'


    def __init__(self,parent:'_ConnectTblMngr'):
        self.parent:_ConnectTblMngr = parent
        self.dict_aliases = dict()
        self.fnc_transpose_adjust = None
        self.fnc_adjust = None

    @property
    def is_fnc_transpose_adjust(self):
        if self.fnc_transpose_adjust:
            return True
        return False

    @property
    def is_fnc_adjust(self):
        if self.fnc_adjust:
            return True
        return False

    def __repr__(self) -> str:
        return (
            f"{type(self).__name__}("
            f"aliases={list(self.dict_aliases)!r}, "
            f"transpose_adjust={'+' if self.fnc_transpose_adjust else '-'}, "
            f"adjust={'+' if self.fnc_adjust else '-'})"
        )
    def _template_transpose_adjust(self,data:list[dict],aliases:dict[str,str])->list[dict]:
        if self.fnc_transpose_adjust:
            rez = self.fnc_transpose_adjust(data, aliases)
            if rez is None or len(rez) != 2:
                raise ValueError(f"fnc_transpose_adjust must return tuple of 2 elements")
            return rez
        return data, aliases

    def _template_adjust(self,data:list[dict]|dict[str])->list[dict]|dict[str]:
        if self.fnc_adjust:
            rez =  self.fnc_adjust(data)
            if rez is None:
                raise ValueError(f"fnc_adjust must return data of 1 elements")
            return rez
        return data

    def _template_transpose(self,
                    transpose_key_name = "Параметр",transpose_val_name = "Значение")->tuple[list,dict]|tuple[dict,dict]:

        result = []
        obj = self.parent.parent
        for k,text in self.dict_aliases.items():
            val = getattr(obj,k,None)
            result.append({self.TRANSPONE_NAME:k,'text':text,self.TRANSPONE_VALUE_NAME:val})

        return self._template_transpose_adjust(result,
                                       {self.TRANSPONE_NAME:self.TRANSPONE_NAME,
                                        'text':transpose_key_name,
                                        self.TRANSPONE_VALUE_NAME:transpose_val_name})

    def _template(self) -> dict:
        rez = dict()
        obj = self.parent.parent
        for name, it in self.dict_aliases.items():
            val = getattr(obj, name, None)
            rez[name] = val
        return self._template_adjust(rez)

class _SubscribeChangeMngr:
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._change_links = []

    def subscribe(self, fn):
        self._change_links.append(fn)

    def unsubscribe(self, fn):
        self._change_links.remove(fn) if fn in self._change_links else None

    def _update_tbl_data_by_attr_value(self, name
                                       , value):
        if not hasattr(self, 'DICT_ALIASES'):
            return

        if name not in self.DICT_ALIASES:
            return
        for fn in self._change_links:
            if fn is not None:
                fn(self, name)

    def update_data_property(self, name_attr: str = None):
        value = getattr(self, name_attr, None)
        self._update_tbl_data_by_attr_value(name_attr, value)

class _SimpMeta(_SubscribeChangeMngr,SimpleNamespace, metaclass=_Meta):#модель/элемент
    DICT_ALIASES:ClassVar[_SimpTemplateAliases] = _SimpTemplateAliases()
    _DEFAULT_UID_ATTR_NAME = '_my_uid'
    connect_manager_o:'_ConnectTblMngr'
    _SYSTEM_ATTRS = {'_change_links'}
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        uid_name = type(self).uid_attr_name()  # всегда str
        if uid_name == self._DEFAULT_UID_ATTR_NAME:
            setattr(self, uid_name, generate_uuid())

    def __init_subclass__(cls, **kwargs):
        super().__init_subclass__(**kwargs)
        raw = cls.__dict__.get("DICT_ALIASES")
        if raw is not None and not isinstance(raw, _SimpTemplateAliases):
            cls.DICT_ALIASES = _SimpTemplateAliases(raw)

    def __setattr__(self, name, value):
        super().__setattr__(name, value)
        self._update_tbl_data_by_attr_value(name, value)


    def __repr__(self) -> str:
        return (
            f"{type(self).__name__}("
            f"uid_name={self.uid_name!r}, "
            f"uid={self.uid!r}, "
            f"attrs={len(vars(self))})"
        )

    @classmethod
    def ALIASES(cls)->dict[str,str]:
        return cls.DICT_ALIASES.to_alias_map()


    @property
    def is_object_space(self)->bool:
        return False

    @property
    def uid_name(self):
        return type(self).uid_attr_name()

    @property
    def uid(self):
        return getattr(self, self.uid_name, None)


    @classmethod
    def uid_attr_name(cls) -> str:
        # 1) явное объявление — своё или унаследованное
        for base in cls.__mro__:
            if base in (object, _SimpMeta):
                continue
            explicit = base.__dict__.get('UID_ATTR_NAME')
            if explicit is not None:
                return explicit
        # 2) из DICT_ALIASES (свой или унаследованный — через обычный lookup)

        uid = cls.DICT_ALIASES.resolve_uid_name(cls._DEFAULT_UID_ATTR_NAME)
        # 3) fallback: гарантируем, что uid есть в DICT_ALIASES (скрытый)
        if uid not in cls.DICT_ALIASES:
            cls.DICT_ALIASES[uid] = AttrInfo(
                alias=uid, name=uid, is_uid=True, visible=False
            )
        return uid
    def _________________INNER_____________(self):pass

    @classmethod
    def _from_dict(cls, it: dict | None):
        return None if it is None else cls(**cls.prepare(it))

    @staticmethod
    def prepare(it:dict)->dict:
        return it

    def to_dict(self,show_invisible:bool=True) -> dict:
        return {k: v for k, v in dict(vars(self)).items() if k not in self._SYSTEM_ATTRS and (True if show_invisible else self.DICT_ALIASES[k].visible)}

TS = TypeVar("TS", bound=_SimpMeta)

class ObjectSpace( Generic[TS]):#контейнер элементов.
    DICT_ALIASES:ClassVar[_SimpTemplateAliases] = _SimpTemplateAliases()
    connect_manager_o:'_ConnectTblMngr'
    _dict_elems: dict[int | str, TS]
    def __init__(self,cls:Type[TS]):
        super().__init__()
        self.obj_cls:Type[TS] = cls
        self.uid_name = self.obj_cls.uid_attr_name()
        if self.uid_name is None:
            raise AttributeError(f'ObjectSpace Не указан UID_ATTR_NAME')
        self._dict_elems:dict[int|str,TS] = dict()
        self._uuid_attr_name = None

    def __iter__(self) -> Iterator[TS]:
        return iter(self._dict_elems.values())

    def __len__(self) -> int:
        return len(self._dict_elems)

    def __getitem__(self, uid: int | str) -> TS:
        return self._dict_elems[uid]

    def __repr__(self) -> str:
        return (
            f"{type(self).__name__}("
            f"obj_cls={self.obj_cls.__name__}, "
            f"uid_name={self.uid_name!r}, "
            f"len={len(self)})"
        )

    @property
    def is_object_space(self)->bool:
        return True

    @property
    def elems(self):
        return [it for it in self._dict_elems.values()]


    def ___________ELEMS______________(self):pass
    def clear_data(self):
        self._dict_elems = dict()

    def add_elem(self,it:TS):
        if self.uid_name is None:
            return
        uid = getattr(it, self.uid_name, None)
        if uid is None:
            raise ValueError(f'add_elems err: elem (it) has not uid')
        if hasattr(self, 'connect_manager_o'):
            it.subscribe(self.connect_manager_o.on_row_changed)
        self._dict_elems[uid] = it
        if self.DICT_ALIASES._is_empty:
            self.DICT_ALIASES = it.DICT_ALIASES

    def add_elems_listdict(self,list_objs: list[dict]):
        for it in list_objs:
            self.add_elem(self.obj_cls._from_dict(it))

    def add_elems(self,list_objs: list[TS]):
        for it in list_objs:
            self.add_elem(it)

    def get_by_idx(self,idx:int=0)->TS:
        name =list(self._dict_elems.keys())[idx]
        return self._dict_elems[name]

    def get_by_uid(self,name:str|int)->TS:
        return self._dict_elems[name]

    def to_list_dict(self,show_invisible:bool=True)->list[dict]:
        return [it.to_dict(show_invisible=show_invisible) for it in self._dict_elems.values()]


#18.08.25
class StatisticDecorator:
    config: "Config" = None

    def __new__(cls, function: F, *args, **kwargs) -> F: #18.08.25
        instance = super().__new__(cls)
        if os.environ.get('MES_IS_SERVER'): #15.09.25
            return function
        instance.function = function
        wraps(function)(instance)
        return instance

    def _encode_struct(self, obj):
        if isinstance(obj, dict):
            return {k: self._encode_struct(v) for k, v in obj.items()}
        elif isinstance(obj, (list, tuple)):
            return [self._encode_struct(v) for v in obj]
        elif isinstance(obj, (set, frozenset)):
            return sorted([self._encode_struct(v) for v in obj], key=lambda x: str(x))
        elif isinstance(obj, bytes):
            return base64.b64encode(obj).decode("ascii")
        else:
            return obj

    def encode_struct(self, struct):
        """Преобразует структуру в сериализуемый вид с base64 для bytes"""
        return self._encode_struct(struct)

    def hash_for_http(self, data) -> str:
        cp_data = copy.deepcopy(data)
        encoded_data = self.encode_struct(cp_data)
        serialized = json.dumps(
            encoded_data,
            sort_keys=True,
            ensure_ascii=False,
            separators=(",", ":"),
        )
        digest = hashlib.sha256(serialized.encode("utf-8")).digest()
        return base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")

    def deep_size(self, obj, seen=None) -> int:
        if seen is None:
            seen = set()
        obj_id = id(obj)
        if obj_id in seen:
            return 0
        seen.add(obj_id)
        size = sys.getsizeof(obj)

        if isinstance(obj, dict):
            size += sum(self.deep_size(k, seen) + self.deep_size(v, seen) for k, v in obj.items())
        elif isinstance(obj, (list, tuple, set, frozenset)):
            size += sum(self.deep_size(i, seen) for i in obj)
        return size

    def unpack_argument(self, key: str, args, kwargs):
        sig = inspect.signature(self.function)
        bound = sig.bind(*args, **kwargs)
        bound.apply_defaults()
        return bound.arguments.get(key)

    def get_used_tables(self, bd, sql, attach_dbs):
        try:
            sql = sql.replace('?', "''")
            result = self.function(bd, f'EXPLAIN QUERY PLAN {sql}', attach_dbs=attach_dbs)
        except Exception as e:
            print(e)
            return []
        if not isinstance(result, (tuple, list, set)):
            return []
        return result

    def task(self, start, result, args, kwargs):
        try:
            end = time.time() - start # 1. Время затраченное на исполнение с учетом кодирования
            length = self.deep_size(result) # 2. Вес результата (в байтах)
            hash_body = self.hash_for_http(result) # 3. Хэш сумма ответа
            hash_args = self.hash_for_http((args, kwargs)) # 4. Хэш сумма аргументов
            query = self.unpack_argument('custom_request_c', args, kwargs) # 5. Запрос
            bd = self.unpack_argument('bd', args, kwargs) # 6. Имя базы данных
            attach_dbs = self.unpack_argument('attach_dbs', args, kwargs) # 6. Имя базы данных
            if self.config.user_config.is_developer or self.config.user_config.user_mode: #18.08.25
                return
            if not bd or not result:
                return
            if self.config.app.is_disabled or not self.config.project.db_files: #18.08.25
                return
            app_name = self.config.app.module
            files = self.config.project.db_files
            used_tables = self.get_used_tables(bd, query, attach_dbs)
            body = {'query': query,
                    'app': app_name,
                    'size': length,
                    'db_name': bd,
                    'hash_body': hash_body,
                    'hash_args':  hash_args,
                    'completion_time': end,
                    'used_tables': ';'.join(used_tables)}
            questions = ','.join('?' for _ in body.values())
            keys = ', '.join(body.keys())
            insert_query = f""" INSERT INTO SqlEvents({keys}) VALUES ({questions})"""
            self.function(files, insert_query, list_of_lists_c=[list(body.values())])
        except Exception as e:
            print('[Ошибка]Сохранение статистики SQL: ', e)

    def __call__(self, *args, **kwargs):
        start = time.time()
        result = self.function(*args, **kwargs)
        bd = self.unpack_argument('bd', args, kwargs) #15.09.25
        if not bd:
            return result
        if self.config is None: # 18.08.25
            return result
        from concurrent.futures import ThreadPoolExecutor
        pool = ThreadPoolExecutor()
        data_for_task = copy.deepcopy(result) #19.08.25
        pool.submit(self.task, start, data_for_task, args, kwargs)
        return result
# --18.08.25

class Cust_path:
    def __init__(self, path: str):
        if not isinstance(path, str):
            try:
                path = str(Cust_path(path.__file__).parent)
            except Exception:
                raise Exception(f'Cant convert to string type "{path}" of class:')

        self.original = path
        self.path = pathlib.Path(self._normalize(path))

    @property
    def path_str(self) -> str:
        """Строковое представление текущего пути (всегда синхронизировано с self.path)."""
        return str(self.path)

    def clean_and_normalize_path_part(self):
        self.path = pathlib.Path(clean_and_normalize_path_part(str(self.path)))

    def as_raw_literal(self) -> str:
        return f'"{str(self.path)}"'

    def rename_file(self, new_name: str) -> None:
        """
        Меняет только имя файла, сохраняя путь.

        Пример:
        C:/temp/test.txt -> C:/temp/new.txt
        """
        self.path = self.path.with_name(new_name)

    @staticmethod
    def _normalize(path: str) -> str:
        if not path:
            return ""

        # 1. Определяем UNC-префикс и отрезаем его
        is_unc = path.startswith("\\\\") or path.startswith("//")
        if is_unc:
            prefix, rest = "\\\\", path[2:]
        else:
            prefix, rest = "", path

        # 2. Экранирование убираем ТОЛЬКО в остатке
        cleaned = rest.replace('\\\\', '\\')

        # 3. Схлопываем повторные слэши
        cleaned = re.sub(r'(?<!^)(?<!:)/{2,}', '/', cleaned)
        cleaned = re.sub(r'\\{2,}', lambda m: '\\', cleaned)

        # 4. Нормализуем под ОС
        cleaned = os.path.normpath(cleaned)

        return prefix + cleaned

    def exists(self) -> bool:
        return self.path.exists()

    def create(self, is_file: bool = False) -> None:
        """
        Создаёт каталог или файл.
        Если is_file=True — создаётся файл.
        Если False — создаётся папка.
        """
        if self.exists():
            return

        if is_file:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.touch(exist_ok=True)
        else:
            self.path.mkdir(parents=True, exist_ok=True)

    @property
    def is_file(self) -> bool:
        return self.path.is_file()

    @property
    def is_dir(self) -> bool:
        return self.path.is_dir()

    @property
    def extension(self) -> str:
        """
        Возвращает расширение с точкой (.exe)
        """
        return self.path.suffix

    @property
    def name(self) -> str:
        """
        Имя с расширением
        """
        return self.path.name

    @property
    def stem(self) -> str:
        """
        Имя без расширения
        """
        return self.path.stem

    @property
    def parent(self) -> pathlib.Path:
        return self.path.parent

    def join(self, *parts: str) -> "Cust_path":
        """
        Добавляет части к пути и возвращает новый Cust_path.
        Если последняя часть выглядит как файл (есть расширение) —
        проверяет, что это не существующая папка.

        Пример:
            Cust_path("C:/temp").join("sub", "file.txt")
            -> C:/temp/sub/file.txt
        """
        if not parts:
            return Cust_path(str(self.path))

        # 1. Нельзя join'ить к файлу
        if self.path.exists() and self.path.is_file():
            raise NotADirectoryError(
                f"Нельзя добавить часть к файлу: {self.path}"
            )

        new_path = self.path.joinpath(*parts)

        # 3. Проверка результата
        if new_path.exists():
            return Cust_path(str(new_path))

        last_ext = pathlib.Path(str(parts[-1])).suffix
        if last_ext:
            # ожидается файл — родитель должен быть директорией
            if new_path.parent.exists() and not new_path.parent.is_dir():
                raise NotADirectoryError(
                    f"Родитель не директория: {new_path.parent}"
                )
        else:
            # ожидается папка — не должна быть занята файлом
            if new_path.exists() and new_path.is_file():
                raise NotADirectoryError(
                    f"Ожидалась директория, найден файл: {new_path}"
                )

        return Cust_path(str(new_path))


    def __truediv__(self, other: str) -> "Cust_path":
        """Позволяет: Cust_path('C:/temp') / 'file.txt'"""
        return self.join(other)

    def __str__(self):
        return str(self.path)

    def __repr__(self):
        return f"Cust_path('{self.path}')"

def path_to_module_file_c(module, end_sep=True)->str:
    base = os.path.dirname(os.path.abspath(module.__file__))
    return base + os.sep if end_sep else base

def path_to_caller_file_c(end_sep=True):
    caller_globals = sys._getframe(1).f_globals
    caller_file = caller_globals.get('__file__', False)

    if getattr(sys, 'frozen', False):
        # в бандле __file__ смотрит внутрь _MEIPASS — берём папку exe
        base = os.path.dirname(sys.executable)
    elif caller_file:
        base = os.path.dirname(os.path.abspath(caller_file))
    else:
        # интерактив / exec / динамический модуль
        base = os.getcwd()

    return base + os.sep if end_sep else base


def path_to_execut_file_c(end_sep = True):
    is_subprocess = not getattr(sys.modules['__main__'], '__file__', False) # 21.11.25
    if is_subprocess:
        if end_sep:
            return os.getcwd() + os.sep
        else:
            return os.getcwd()
    elif getattr(sys, 'frozen', False):
        # If the application is run as a bundle, the pyInstaller bootloader
        # extends the sys module by a flag frozen=True and sets the app
        # path into variable _MEIPASS'.
        # application_path = getattr(sys, '_MEIPASS', os.path.dirname(sys.executable))
        return (os.path.dirname(sys.executable) + os.sep)
        # print(os.getcwd())
    else:
        os.path.abspath(sys.modules['__main__'].__file__)
        tmp = os.path.abspath(sys.modules['__main__'].__file__).split(os.sep)
        tmp.pop()
        if end_sep:
            return os.sep.join(tmp) + os.sep
        else:
            return os.sep.join(tmp)

def get_parent_dir(path: str) -> str:
    """
    Возвращает родительский каталог для указанного пути.

    Параметры:
        path (str): Путь к файлу или директории.

    Возвращает:
        str: Родительский каталог.
    """
    # Нормализуем путь (убираем лишние разделители, заменяем на актуальные для ОС)
    normalized_path = os.path.normpath(path)
    # Разделяем путь на части
    parent_dir = os.path.dirname(normalized_path)
    return parent_dir

def is_frozen():
    if getattr(sys, 'frozen', False):
        return True
    return False


def existence_file_c(putf):
    putf = os.path.normpath(putf)
    return os.path.exists(putf)


def cfg_dict():
    put_conf = path_to_execut_file_c() + 'Config' + os.sep + 'CFG.cfg'
    if not existence_file_c(put_conf):
        put_conf = get_parent_dir(path_to_execut_file_c()) + os.sep + 'Config' + os.sep + 'CFG.cfg'
    if existence_file_c(put_conf) == True:
        try:
            cfg = config.Config(put_conf)
            return cfg.as_dict()
        except:
            return 

def check_server_drive_connection():
    cnt = 0
    while not check_network_drive_connection():
        cnt += 1
        time.sleep(2.5)
        print(f'ДИСК Z: НЕДОСТУПЕН ПОПЫТКА ПОДКЛЮЧЕНИЯ: {cnt}')
    return True

def win_msgbox(title: str='Внимание' , message: str=''): #21.11.25
    """Окно ошибки до иницализации UI"""
    return ctypes.windll.user32.MessageBoxW(
        0,
        message,
        title,
        0x10
    )

def load_cfg(log=True): #21.11.25
    is_server = os.environ.get('MES_IS_SERVER')
    if is_server:
        check_server_drive_connection()
    else:
        if not check_network_drive_connection(): #11.08.25 Проверка для пользователя
            win_msgbox(
                title="Ошибка",
                message="Диск Z: в данный момент недоступен. Обратитесь к системному администратору"
            )
            quit(1)
    try:
        print('======Загрузка настроек ' + path_to_execut_file_c() + '======') if log else None
        put_conf = path_to_execut_file_c() + 'Config' + os.sep + 'CFG.cfg'
        if not existence_file_c(put_conf):
            put_conf = get_parent_dir(path_to_execut_file_c()) + os.sep + 'Config' + os.sep + 'CFG.cfg'
        if not existence_file_c(put_conf):
            if _MODIFIED_CFG:
                return json.loads(_MODIFIED_CFG)

            print(f'    Файл настроек не найден по {put_conf}') if log else None
            msg = f'Файл настроек не найден по {put_conf}'
            return
        else:
            # try:
            #     cfg = config.Config(put_conf)
            #     print(f'    {put_conf}', end='\n') if log else None  # файл конфига, находится п папке конфиг
            # except:
            #     print(f'    Не корректный файл {put_conf} формат должен быть без спецификации') if log else None
            #     msg = f"Ошибка инициализации объекта локальной конфигурации {put_conf}"
            #     win_msgbox(
            #         title="Ошибка",
            #         message=msg
            #     )
            #     quit(1)
            tmp_dict = dict()
            # cfg_dict = cfg.as_dict()
            from project_cust_38.Constants import CFG
            from dataclasses import asdict
            cfg_dict = asdict(CFG)
            for key in cfg_dict.keys():
                list_path = cfg_dict[key].split(';')
                if len(list_path) > 1:
                    fl = False
                    for path in list_path:
                        if existence_file_c(path):
                            tmp_dict[key] = path
                            print(f'        Для {key} принят {path}') if log else None
                            fl = True
                            break
                        else:
                            pass

                    if fl == False:
                        print(f'    Не верный путь для {key}') if log else None
                        msg = "Найдена некорректная строка конфигурации. Обратитесь к администратору МЕС"
                        win_msgbox(
                            title="Ошибка",
                            message=msg
                        )
                        quit(1)
                else:
                    print(f'    {cfg_dict[key]}') if log else None
                    tmp_dict[key] = cfg_dict[key]
            print('=====Успешно=====') if log else None
            return tmp_dict

    except:
        print(f'    Не открыть файл CFG.cfg {path_to_execut_file_c()}') if log else None
        msg = f'Не удалось открыть локальный файл файл конфигураций'
        win_msgbox(
            title="Ошибка",
            message=msg
        )
        quit(1)


cfg = load_cfg()


def tcfg(put_i_ima):
    try:
        return cfg[put_i_ima] + os.sep + put_i_ima + '.txt'
    except:
        print('Не найден ' + put_i_ima + ' в cfg')
        return ''


def pcfg(put_i_ima):
    try:
        return cfg[put_i_ima] + os.sep + put_i_ima + '.picle'
    except:
        print('Не найден ' + put_i_ima + ' в cfg')
        return ''


def bdcfg(imaf):
    try:
        put = os.path.normpath(cfg[imaf] + os.sep + imaf + '.db')
        if "SRV:" in put:
            return put
        if existence_file_c(put):
            return put
        else:
            print('Не найден ' + imaf + ' в cfg')
            return put
    except:
        print('Не найден ' + imaf + ' в cfg')
        return


def alfabet_to_number(letters: str) -> int:
    dictionary = {'a': 1, 'b': 2, 'c': 3, 'd': 4, 'e': 5, 'f': 6, 'g': 7, 'h': 8, 'i': 9, 'j': 10, 'k': 11, 'l': 12,
                  'm': 13, 'n': 14, 'o': 15, 'p': 16, 'q': 17, 'r': 18, 's': 19, 't': 20, 'u': 21, 'v': 22, 'w': 23,
                  'x': 24, 'y': 25, 'z': 26}
    sum = 0
    for letter in letters:
        sum += dictionary[letter.lower()]
    return sum


def scientific_to_decimal_str(number) -> str:
    """
    Преобразует число из научной нотации (1.23e-5) в строку без 'e' (0.0000123).

    Параметры:
        number: число (int, float) или строка в формате "1.23e-5".

    Возвращает:
        Строковое представление числа без экспоненты.

    Пример:
        >>> scientific_to_decimal_str(1.23e-5)
        '0.0000123'
        >>> scientific_to_decimal_str("2.5e-8")
        '0.000000025'
    """
    # Устанавливаем достаточную точность для Decimal
    getcontext().prec = 28  # Стандартная точность Decimal (можно увеличить)

    # Если на входе строка, преобразуем её в Decimal
    if isinstance(number, str):
        try:
            num_decimal = Decimal(number)
        except:
            raise ValueError(f"Некорректный формат числа: '{number}'")
    # Если на входе число (int/float), сначала преобразуем в строку, чтобы избежать потерь точности
    else:
        num_decimal = Decimal(str(number))

    # Преобразуем Decimal в строку и убираем лишние нули
    result = format(num_decimal, 'f').rstrip('0').rstrip('.') if '.' in format(num_decimal, 'f') else format(
        num_decimal, 'f')

    return result

def scfg(put_bez_im):
    try:
        return cfg[put_bez_im]
    except:
        print('Не найден ' + put_bez_im + ' в cfg')
        return ''


def capital_letter_c(stroka):
    return stroka[0].upper() + stroka[1:]

def is_debug():
    gettrace = getattr(sys, 'gettrace', None)
    if gettrace is None:
        print('No sys.gettrace')
        return False
    else:
        v = gettrace()
        if v is None:
            return False
        else:
            return True

def open_dir_c(put):
    try:
        put = os.path.normpath(put)
        os.startfile(put)
    except:
        print('ОШибка Cust_Functions open_dir_c')


def run_file_c(putf, proverka=True):
    putf = os.path.normpath(putf)
    if proverka == True:
        if existence_file_c(putf) == False:
            return
    try:
        os.startfile(f"{putf}")
        print("✅ Файл открыт") #subprocess.Popen(["start", "", f"{putf}"], shell=True)
        return True
    except OSError as e:
        if e.winerror in (22, 1155):
            # Нет ассоциации - показываем диалог
            print("⚠️ Нет программы по умолчанию, показываю диалог...")
            subprocess.run([
                'rundll32.exe',
                'shell32.dll,OpenAs_RunDLL',
                putf
            ], shell=False)

            return True
        else:
            print(f"❌ Ошибка при открытии (код {e.winerror}): {e}")
            return False


def open_in_bitrix24(url: str, dialog_id: str | int = None):
    """открыть чат в Bitrix Desktop по dialog_id"""
    from urllib.parse import urlparse, parse_qs
    parsed = urlparse(url)

    domain = parsed.hostname  # bitrix24.kelast.ru
    query = parse_qs(parsed.query)
    if dialog_id is None:
        dialog_id = query.get("IM_DIALOG", [""])[0]  # chat103961 или id пользователя например 3076
    os.startfile(f'bx://v2/{domain}/botContext/dialogId/{dialog_id}')

def run_file_os_c(putf,normalize=True):
    if normalize:
        putf = os.path.normpath(putf)
    os.startfile(putf)

def is_link_like(text: str):
    if isinstance(text, str) and (os.sep in text or '//' in text):
        return True
    return False

def run_vbs_c(putf):
    # putf = os.path.normpath(putf)
    os.system(putf)

def is_link_dir(put):
    put = os.path.normpath(put)
    if isinstance(put, str) and fr'e1c:\server' in put:
        return True
    if isinstance(put, str) and (os.sep in put or '//' in put or r'\\' in put):
        if os.path.isdir(put) or os.path.islink(put) or put.startswith(r'docs:') or put.startswith(
            'http:') or put.startswith(r'\\') or put.startswith(r'e1c:\server'):
            return True
    return False

def is_link_file(putf):
    put = os.path.normpath(putf)
    if is_link_like(put):
        if os.path.isfile(put):
            return True
    return False

def check_for_russian(string):
    alphabet = ["а", "б", "в", "г", "д", "е", "ё", "ж", "з", "и", "й", "к", "л", "м", "н", "о", "п", "р", "с", "т", "у",
                "ф", "х", "ц", "ч", "ш", "щ", "ъ", "ы", "ь", "э", "ю", "я"]
    for one_char in string:
        if one_char in alphabet:
            return True
    return False


def transliterate(name):
    """
    Не претендую на "хорошесть" словарика. В моем случае и такой пойдет,
    вы всегда сможете добавить свои символы и даже слова. Только
    это нужно делать в обоих списках, иначе будет ошибка.
    """
    # Слоаврь с заменами
    slov = {"а": "a",
            "б": "b",
            "в": "v",
            "г": "g",
            "д": "d",
            "е": "e",
            "ё": "yo",
            "ж": "zh",
            "з": "z",
            "и": "i",
            "й": "j",
            "к": "k",
            "л": "l",
            "м": "m",
            "н": "n",
            "о": "o",
            "п": "p",
            "р": "r",
            "с": "s",
            "т": "t",
            "у": "u",
            "ф": "f",
            "х": "h",
            "ц": "cz",
            "ч": "ch",
            "ш": "sh",
            "щ": "shh",
            "ъ": "``",
            "ы": "y`",
            "ь": "`",
            "э": "e`",
            "ю": "yu",
            "я": "ya"
            }

    # Циклически заменяем все буквы в строке
    for key in slov:
        name = name.replace(key.lower(), slov[key])
        name = name.replace(key.upper(), slov[key])
    return name


def ochist_papky(top):
    if (top == '/' or top == "\\"):
        return
    else:
        try:
            for root, dirs, files in os.walk(top, topdown=False):
                for name in files:
                    os.remove(os.path.join(root, name))
                for name in dirs:
                    os.rmdir(os.path.join(root, name))
        except:
            return


def clean_and_normalize_path_part(name: str,
                    replace_with: str = "_",
                    max_length: int | None = 200) -> str:
    """
    Очистка части пути (имя файла или папки) под Windows.
    """

    if not isinstance(name, str):
        name = str(name)

    # запрещённые символы Windows
    invalid_chars = r'<>:"/\\|?*'

    # заменяем запрещённые символы
    name = ''.join(
        replace_with if ch in invalid_chars else ch
        for ch in name
    )

    # удаляем управляющие ASCII символы (0–31)
    name = re.sub(r'[\x00-\x1f]', '', name)

    # убираем пробелы и точки в конце
    name = name.rstrip(' .')

    # если строка стала пустой
    if not name:
        name = "unnamed"

    # ограничение длины
    if max_length is not None:
        name = name[:max_length]

    return name


def copy_file_c(putf, putf2, diagnostic=False):
    putf2 = os.path.normpath(putf2)
    putf = os.path.normpath(putf)
    if diagnostic:
        print('================ DIAGNOSTIC COPYFILE ================')

        print('putf      =', putf)
        print('putf2     =', putf2)
        print('abs putf  =', os.path.abspath(putf))
        print('abs putf2 =', os.path.abspath(putf2))

        print('----------------------------------------------------')
        print('exists putf      =', os.path.exists(putf))
        print('isfile putf      =', os.path.isfile(putf))
        print('isdir putf       =', os.path.isdir(putf))

        if os.path.exists(putf):
            try:
                print('size putf        =', os.path.getsize(putf))
            except Exception as e:
                print('size error       =', e)

        print('----------------------------------------------------')
        dest_dir = os.path.dirname(putf2)
        print('dest_dir          =', dest_dir)
        print('exists dest_dir   =', os.path.exists(dest_dir))
        print('isdir dest_dir    =', os.path.isdir(dest_dir))

        if dest_dir:
            print('write access dest =', os.access(dest_dir, os.W_OK))

        print('read access putf  =', os.access(putf, os.R_OK))

        print('----------------------------------------------------')
        try:
            same = os.path.abspath(putf) == os.path.abspath(putf2)
            print('samefile          =', same)
        except Exception as e:
            print('samefile check error =', e)

        print('----------------------------------------------------')
        try:
            print('start copy...')
            shutil.copyfile(putf, putf2)
            print('copy done')
        except Exception as e:
            print('ERROR TYPE:', type(e))
            print('ERROR TEXT:', e)
            traceback.print_exc()

        print('================ END DIAGNOSTIC =====================')

        return


    arr = putf2.split(os.sep)
    imaf2 = str(arr[-1])
    fold2 = putf2.replace(imaf2, '')
    if existence_file_c(fold2) == False:
        create_dir_c(fold2)
    if existence_file_c(putf) == True:
        try:
            shutil.copyfile(putf, putf2)
            return True
        except:
            return False
    return False


def copytree(src, dst, symlinks=False, ignore=None):
    """Copy data from src to dst in the most efficient way possible.
        """
    if not os.path.exists(dst):
        os.makedirs(dst)
    for item in os.listdir(src):
        s = os.path.join(src, item)
        d = os.path.join(dst, item)

        if os.path.isdir(s):
            copytree(s, d, symlinks, ignore)
        else:
            if not os.path.exists(d) or os.stat(s).st_mtime - os.stat(d).st_mtime > 1:
                try:
                    shutil.copy2(s, d)
                except:
                    print(f'ошибка копирования {d}')


def delete_file_c(putf):
    putf = os.path.normpath(putf)
    if existence_file_c(putf) == True:
        os.remove(putf)


def delete_dir_c(putp):
    putp = os.path.normpath(putp)
    if existence_file_c(putp) == True:
        shutil.rmtree(putp, ignore_errors=True)


def rename_file_c(putf1, putf2):
    putf1 = os.path.normpath(putf1)
    putf2 = os.path.normpath(putf2)
    if existence_file_c(putf1) == True:
        shutil.move(putf1, putf2)
        return True
    return False


def create_dir_c(putt):
    try:
        os.makedirs(putt)
        return True
    except:
        print(f'PermissionError: [WinError 5] Отказано в доступе: {putt}')
        return False

def read_multiline(putima)->str:
    if putima == '':
        return ''
    if existence_file_c(putima) == False:
        print(f'Не найден файл {putima}')
        return False
    with open(putima, 'r', encoding='utf-8-sig', errors='ignore') as f:
        Stroki = f.readlines()
    return '\n'.join(Stroki)

def load_file(putima, sep='|'):
    if putima == '':
        return ['']
    if existence_file_c(putima) == False:
        print(f'Не найден файл {putima}')
        return False
    with open(putima, 'r', encoding='utf-8-sig', errors='ignore') as f:
        Stroki = f.readlines()
    for i in range(0, len(Stroki)):
        Stroki[i] = Stroki[i].replace('\n', '')
        if sep in Stroki[i]:
            Stroki[i] = Stroki[i].split(sep)
    if len(Stroki) == 0:
        return ''
    if len(Stroki) == 1:
        return Stroki[0]
    return Stroki


def open_file_c(putima, utf8=False, separ='', pickl=False, propuski=False):
    if putima == '':
        return ['']
    flag = 0
    if pickl == True:
        if existence_file_c(putima.replace('.txt', '.pickle')) == True:
            putima = putima.replace('.txt', '.pickle')
            flag = 1
        else:
            if existence_file_c(putima.replace('.pickle', '.txt')) == True:
                putima = putima.replace('.pickle', '.txt')
                flag = 2
            else:
                return ['']
    else:
        if existence_file_c(putima.replace('.pickle', '.txt')) == True:
            putima = putima.replace('.pickle', '.txt')
            flag = 2
        else:
            if existence_file_c(putima.replace('.txt', '.pickle')) == True:
                putima = putima.replace('.txt', '.pickle')
                flag = 1
            else:
                return ['']
    if flag == 0:
        return ['']
    if flag == 1:
        try:
            with open(putima, 'rb') as f:
                Stroki = pickle.load(f)
        except:
            return
        if separ:
            for i in range(0, len(Stroki)):
                Stroki[i] = Stroki[i].split(separ)
        return Stroki
    else:
        if utf8 == True:
            with open(putima, 'r', encoding='utf-8-sig', errors='ignore') as f:
                Stroki = f.readlines()
        else:
            with open(putima, 'r', encoding='cp1251', errors='replace') as f:
                Stroki = f.readlines()
        Stroki2 = []
        if propuski == False:
            if len(Stroki) > 1:
                for i in range(len(Stroki)):
                    if Stroki[i] != '\n':
                        Stroki2.append(Stroki[i])
                Stroki = Stroki2
        for i in range(0, len(Stroki)):
            Stroki[i] = Stroki[i].replace('\n', '')
            if separ:
                Stroki[i] = Stroki[i].split(separ)
        return Stroki


def transpose_c(spis, nom_kol=None, unikaln=False, hat_c=True):
    rez = []
    nach = 1 if hat_c else 0
    for i in range(nach, len(spis)):
        if len(spis[i]) - 1 >= nom_kol:
            rez.append(spis[i][nom_kol])
    if unikaln:
        rez = list(set(rez))
    return rez

def transpose_list_of_lists(list_list:list):
    return [list(i) for i in zip(*list_list)]

def tmp_dir_win()->str:
    return tempfile.gettempdir()

def save_tmp_win_dir_file(file_bytes:bytes,extention:str=None)->str:
    tmpfile = tempfile.NamedTemporaryFile(delete=False, suffix=extention)
    tmpfile.write(file_bytes)
    tmpfile.close()
    temp_file_putf = tmpfile.name
    return temp_file_putf

def dir_workdesc_c():
    if existence_file_c(os.path.join(os.path.join(os.path.expanduser('~')), 'Desktop')):
        return os.path.join(os.path.join(os.path.expanduser('~')), 'Desktop')
    else:
        return os.path.join(os.path.join(os.path.expanduser('~')), f'Work folders{sep()}Desktop')


def create_label_c(file, dir, ima_yar, put_ico=''):
    # os.symlink(file, dir)
    path = dir + sep() + ima_yar + '.lnk'  # Path to be saved (shortcut)
    target = file  # The shortcut target file or folder
    work_dir = sep().join(file.split(sep())[:-1])  # The parent folder of your file

    shell = Dispatch('WScript.Shell')
    shortcut = shell.CreateShortCut(path)
    shortcut.Targetpath = target
    shortcut.WorkingDirectory = work_dir
    if put_ico != '':
        shortcut.IconLocation = f"{put_ico},0"
    shortcut.save()


def save_file_pickle(putima, obj):
    with open(putima, 'wb') as f:
        pickle.dump(obj, f)


def print_badtypes(obj):
    import  dill
    try:
        errs = dill.detect.errors(obj)
        if not errs:
            print("✅ Ошибок сериализации не найдено")
            return []

        if isinstance(errs, list):
            print("❌ Найдены проблемы с объектами:")
            for bad_obj, err in errs:
                print(f"  - {type(bad_obj).__name__}: {err}")
            return errs

        # Если вернулось исключение, а не список
        print("⚠️ detect.errors вернул одиночную ошибку:")
        print(errs)
        return [(obj, errs)]

    except Exception as e:
        print(f"💥 detect.errors вызвал исключение: {e}")
        return [(obj, e)]


def to_binary_pickle(obj):
    return pickle.dumps(obj,pickle.HIGHEST_PROTOCOL)


def from_binary_pickle(blob):
    try:
        rez = pickle.loads(blob)
        return rez
    except Exception as e:
        print('Ошибка pickle:', type(e), e)
        raise

def is_empty_blob(blob):
    return blob in ('', b'', None)

def is_empty_file(putima)->bool:
    return os.path.getsize(putima) == 0


def load_file_pickle(putima)->dict:
    if is_empty_file(putima):
        print(f'Файл пуст: {putima!r}')
        return {}
    try:
        with open(putima, 'rb') as f:
            return pickle.load(f)
    except pickle.UnpicklingError as e:
        print(f'Ошибка десериализации файла: {putima!r}\n {e}')


def round_up(n, digit=0):
    if isinstance(n,str):
        n = valm(n)
    koef = 10 ** (digit)
    n *= koef
    if n % 1 > 0:
        result = (n // 1 + 1) / koef
    else:
        result = n / koef

    return int(result) if digit == 0 else result


def generate_exel_copy_notation_text(spis):
    def process_cell(value):
        """Обрабатывает значение ячейки (может быть списком или словарем)."""
        if isinstance(value, list):
            # Если это список, рекурсивно обрабатываем его элементы
            return 'CHAR(10)'.join([process_cell(v) for v in value])
        elif isinstance(value, dict):
            # Если это словарь, рекурсивно обрабатываем его элементы
            return 'CHAR(10)'.join([f"{key}: {process_cell(val)}" for key, val in value.items()])
        if is_numeric(value):
            value = str(value)
        value = value.replace('\t', '')  # Убираем табуляцию
        value = value.replace('\n', '')  # Заменяем \n на \r\n для Excel
        if is_numeric(value):
            value = value.replace('.', ',')  # Заменяем точку на запятую для чисел
        return value

    rez = []
    for i in range(len(spis)):
        row = []
        for j in range(len(spis[0])):
            row.append(process_cell(spis[i][j]))  # Обрабатываем каждую ячейку
        rez.append('\t'.join(row))  # Разделяем ячейки табуляцией
    return '\n'.join(rez)  # Соединяем строки для буфера обмена

def copy_bufer_list(spis):
    rez = generate_exel_copy_notation_text(spis)
    copy_bufer(rez)

def save_file(putima, obj_str, utf=True,sep='|',copy_bufer=False):
    c_encoding = 'utf-8'
    if utf == False:
        c_encoding = 'cp1251'
    if existence_file_c(os.sep.join(putima.split(os.sep)[:-1])) == False:
        print(f'НЕ НАЙДЕНА ПАПКА {os.sep.join(putima.split(os.sep)[:-1])}')
        return False
    if type(obj_str) is type(''):
        with open(putima, 'w', encoding=c_encoding, errors='ignore') as f:
            f.write(obj_str + "\n")
    else:
        for i in range(2):
            try:
                with open(putima, 'w', encoding=c_encoding, errors='ignore') as f:
                    for item in obj_str:
                        if type(item) is type(''):
                            f.write(str(item) + "\n")
                        elif isinstance(item, int) or isinstance(item, float):
                            f.write(str(item) + "\n")
                        else:
                            for i in range(len(item)):
                                item[i] = str(item[i])
                            f.write(sep.join(item) + "\n")
                if copy_bufer:
                    copy_bufer_list(obj_str)
                return
            except:
                print(f'save_file err')
                #sleep(0.2)


def write_file_c(putima, spisok, separ='', pickl=False, utf8=False):
    if existence_file_c(os.sep.join(putima.split(os.sep)[:-1])) == False:
        print('НЕ НАЙДЕНА ПАПКА')
        return False
    if pickl == False:
        if utf8 == True:
            with open(putima, 'w', encoding='utf-8', errors='ignore') as f:
                for item in spisok:

                    if separ == '':
                        f.write(item + "\n")
                    else:
                        for i in range(len(item)):
                            item[i] = str(item[i])
                        f.write(separ.join(item) + "\n")
        else:
            with open(putima, 'w', errors='ignore') as f:
                for item in spisok:
                    if separ == '':
                        f.write(item + "\n")
                    else:
                        if type(item) == list:
                            for i in range(len(item)):
                                item[i] = str(item[i])
                            f.write(separ.join(item) + "\n")
                        else:
                            f.write(item + "\n")
    else:
        putima = putima.replace('.txt', '.pickle')
        if separ != '':
            spisok2 = []
            for item in spisok:
                if type(item) == list:
                    for i in range(len(item)):
                        item[i] = str(item[i])
                    spisok2.append(separ.join(item))
                else:
                    spisok2.append(item)
            spisok = spisok2
        with open(putima, 'wb') as f:
            pickle.dump(spisok, f)


def user_full_namre():
    try:
        NetGetAnyDCName = win32net.NetGetAnyDCName()
        # NetGetAnyDCName = '\\\\TOMSK'

    except:
        print('user_full_namre error get NetGetAnyDCName')
        return None
    user_info = win32net.NetUserGetInfo(NetGetAnyDCName, win32api.GetUserName(), 2)
    full_name = user_info["full_name"]
    return full_name

def split_text_optimal(text: str, max_lines: int=2) -> str:
    if max_lines <= 1:
        return text

    words = text.split()
    if not words:
        return ""

    total_length = sum(len(w) for w in words) + (len(words) - 1)
    target_length = total_length / max_lines

    lines = []
    current_line = ""
    current_len = 0

    for i, word in enumerate(words):
        word_len = len(word)
        extra_space = 1 if current_line else 0
        new_len = current_len + extra_space + word_len

        remaining_words = len(words) - i
        remaining_lines = max_lines - len(lines)

        if (
            current_line
            and new_len > target_length
            and remaining_lines > 1
        ):
            lines.append(current_line)
            current_line = word
            current_len = word_len
        else:
            if current_line:
                current_line += " " + word
                current_len += 1 + word_len
            else:
                current_line = word
                current_len = word_len

    if current_line:
        lines.append(current_line)

    return "\n".join(lines[:max_lines])

def user_name():
    return os.environ.get("USERNAME")

def computer_name():
    return os.environ.get('COMPUTERNAME')

def now(format="%Y-%m-%d %H:%M:%S")->datetime.datetime|str:
    """ use format = '' for return DT.today()"""
    if format == '':
        return DT.today()
    return DT.today().strftime(format)


def strtodateold(str, format="%d.%m.%Y %H:%M:%S"):
    if len(format) > 11:
        if len(str) < 11:
            str += ' 00:00:00'
    return DT.strptime(str, format)


def get_day_name(day):
    """
    Возвращает название дня недели по номеру.

    Args:
        day: int или str (1-7), где 1 = Понедельник, 7 = Воскресенье

    Returns:
        str: Название дня недели или None если номер некорректен
    """
    dict_dned = {'1': 'Пн', '2': 'Вт', '3': 'Ср', '4': 'Чт',
                 '5': 'Пт', '6': 'Сб', '7': 'Вс'}

    # Преобразуем int в str
    key = str(day)

    # Возвращаем название дня или None
    return dict_dned.get(key)

def strtodate(str, format="%Y-%m-%d %H:%M:%S"):#"%d.%m.%Y"   "%Y-%m-%dT%H:%M:%S"
    if len(format) > 11:
        if len(str) < 11:
            str += ' 00:00:00'
    return DT.strptime(str, format)

def strtotime(str, format="%H:%M:%S")->datetime.time:#"%d.%m.%Y"   "%Y-%m-%dT%H:%M:%S"
    return DT.strptime(str, format).time()


def date_to_datetime(
        dt,
        hour: int = 0,
        minute: int = 0,
        second: int = 0):
    return DT(dt.year, dt.month, dt.day, hour, minute, second)

def miutes_to_time(minutes:float):
    dt =timedelta(minutes=minutes)
    if dt.microseconds > 0:
        dt -= timedelta(microseconds=dt.microseconds)
    return str(dt).replace('day', 'суток')

def datetime_to_date(datetime_dt):
    return datetime_dt.date()

def is_date(string: str, maska: str = "%Y-%m-%d %H:%M:%S"):
    # "%d.%m.%Y"
    try:
        DT.strptime(string, maska).date()
    except:
        return False
    return True

def datetostr(date, format="%Y-%m-%d %H:%M:%S"):#"%d.%m.%Y"   "%Y-%m-%dT%H:%M:%S"
    return date.strftime(format)


def dateStrToStr(date, format=None,format_out="%Y-%m-%d",onerror='None')->str|DT:#"%d.%m.%Y"   "%Y-%m-%dT%H:%M:%S"
    set_formats = {"%Y-%m-%d %H:%M:%S",
                   "%Y-%m-%dT%H:%M:%S",
                   "%d.%m.%Y",
                   "%Y-%m-%d",
                   "%d.%m.%y",
                   "%d.%m.%Y %H:%M:%S",
                   "%d\n%m\n%y",
                   "ДАТАВРЕМЯ(%Y, %m, %d, %H, %M, %S)"
                   "'%Y%m%d%H%M%S'"
                   }
    if date is None:
        raise TypeError(f'{str(date)} format err')
    if format_out == '':
        if isinstance(date, DT):
            return date
        if format:
            return strtodate(date, format)
        for format in set_formats:
            if is_date(date,format):
                return strtodate(date, format)
    else:
        if isinstance(date,DT):
            return datetostr(date, format_out)
        if is_date(date, format_out):
            return date
        if format:
            try:
                rez_dt= datetostr(strtodate(date, format), format_out)
                return rez_dt
            except:
                if onerror == 'None':
                    raise TypeError(f'{str(date)} format {format} err')
                else:
                    return onerror

        for format in set_formats:
            if is_date(date,format):
                return datetostr(strtodate(date, format), format_out)
    if onerror == 'None':
        raise TypeError(f'{str(date)} format err')
    return onerror


def month_rus_from_date(date, format="%Y-%m-%d %H:%M:%S", rodit_padej=True):
    month_list_rod = ['января', 'февраля', 'марта', 'апреля', 'мая', 'июня',
                      'июля', 'августа', 'сентября', 'октября', 'ноября', 'декабря']
    month_list_imen = ['январь', 'февраль', 'март', 'апрель', 'май', 'июнь',
                       'июль', 'август', 'сентябрь', 'октябрь', 'ноябрь', 'декабрь']
    if type(date) == str:
        date = strtodate(date, format=format)
    month = date.month - 1
    if rodit_padej:
        return month_list_rod[month]
    else:
        return month_list_imen[month]
    
def date_from_month_rus(month_str, rodit_padej=True) -> int:
    month_list_rod = ['января', 'февраля', 'марта', 'апреля', 'мая', 'июня',
                      'июля', 'августа', 'сентября', 'октября', 'ноября', 'декабря']
    month_list_imen = ['январь', 'февраль', 'март', 'апрель', 'май', 'июнь',
                       'июль', 'август', 'сентябрь', 'октябрь', 'ноябрь', 'декабрь']
    if rodit_padej:
        num_month = month_list_rod.index(month_str)+1
    else:
        num_month = month_list_imen.index(month_str)+1
    return num_month


def fromdateshtamp(shtamp: float, format="%Y-%m-%d %H:%M:%S"):
    if format == '':
        return DT.fromtimestamp(shtamp)
    return datetostr(DT.fromtimestamp(shtamp), format)


def shtamp_from_date(date: str, format="%Y-%m-%d %H:%M:%S"):
    if format == '':
        return DT.timestamp(date)
    return DT.timestamp(strtodate(date, format))

def date_add_seconds(date:str|datetime.datetime,seconds:int, format="%Y-%m-%d %H:%M:%S"):
    fl_str = False
    if isinstance(date,str):
        date = strtodate(date,format)
        fl_str = True
    d2 = date + timedelta(seconds=int(seconds))
    if fl_str:
        return datetostr(d2,format)
    return d2


def date_add_time(date, time: str = '', format_time="%H:%M", hours: int = 0, minutes: int = 0):
    # date в DT либо time с формато либо hours:int=0,minutes:int=0
    if time != '':
        hours += DT.strptime(time, format_time).hour
        minutes += DT.strptime(time, format_time).minute
    date += timedelta(hours=hours, minutes=minutes)
    return date

def delta_days(date1,date2,only_work_days=False):
    if not only_work_days:
        return date2 - date1
    else:
        daygenerator = (date1 + timedelta(x + 1) for x in range((date2 - date1).days)) # generate all days from d1 to d2
    return timedelta(days= sum(1 for day in daygenerator if day.weekday() < 5)) 

def add_days(date1:datetime.datetime,time_delta:timedelta,only_work_days=False)->datetime.datetime:
    if not only_work_days:
        return date1 + time_delta
    else:
        days = 0
        new_date = copy.deepcopy(date1)
        while True:
            if days == time_delta.days:
                break
            try:
                if time_delta.days <=0:
                    new_date = new_date - timedelta(1)
                else:
                    new_date = new_date + timedelta(1)
            except:
                print(f'err')
                return new_date
            
            if new_date.weekday() >= 5:
                continue
            if time_delta.days <= 0:
                days -= 1
            else:
                days += 1
        return new_date


def add_months(sourcedate:datetime.datetime, months: int):
    month = sourcedate.month - 1 + months
    year = sourcedate.year + month // 12
    month = month % 12 + 1
    day = min(sourcedate.day, calendar.monthrange(year, month)[1])
    return DT(year, month, day)


def date_add_days(date: str|datetime.datetime, days, format="%Y-%m-%d %H:%M:%S", format_out="%Y-%m-%d %H:%M:%S"):
    if isinstance(date,str):
        date = strtodate(date, format=format)
    rez = date + timedelta(days=days)
    if format_out == '':
        return rez
    else:
        return datetostr(rez, format_out)


def date_add_period(date: str = now(), format_in="%Y-%m-%d %H:%M:%S", vid: str = 'y',
                    format_out="%Y-%m-%d %H:%M:%S", count=1):
    """
    Прибавляет или вычитает указанный период к дате

    Параметры:
    - date: исходная дата (строка или datetime)
    - format_in: формат входной даты (если пустая строка, date должен быть datetime)
    - vid: тип периода: 'y'-год, 'm'-месяц, 'q'-квартал, 'n'-неделя, 'd'-день
    - format_out: формат выходной даты (если пустая строка, возвращается datetime)
    - count: количество периодов (может быть отрицательным)

    Возвращает:
    - дату с прибавленным/вычтенным периодом в указанном формате
    """
    # Преобразуем строку в datetime, если нужно
    if format_in == '':
        dt = date
    else:
        dt = strtodate(date, format_in)

    # Прибавляем/вычитаем период в зависимости от vid
    if vid == 'y':
        result = dt + relativedelta(years=count)
    elif vid == 'm':
        result = dt + relativedelta(months=count)
    elif vid == 'q':
        # Для квартала прибавляем 3 месяца * count
        result = dt + relativedelta(months=count * 3)
    elif vid == 'n':
        # Для недели прибавляем 7 дней * count
        result = dt + timedelta(days=count * 7)
    elif vid == 'd':
        result = dt + timedelta(days=count)
    else:
        raise ValueError(f"Неизвестный тип периода: {vid}. Допустимые: 'y', 'm', 'q', 'n', 'd'")

    # Возвращаем результат в нужном формате
    if format_out == '':
        return result
    else:
        return datetostr(result, format_out)

def start_of_day(dt):
    """Приводит datetime к началу дня (00:00:00)"""
    return dt.replace(hour=0, minute=0, second=0, microsecond=0)
    
def start_end_dates_c(date: str = now(), format_in="%Y-%m-%d %H:%M:%S", vid: str = 'y', format_out="%Y-%m-%d %H:%M:%S"):
    """y,m,n,d"""
    if format_in is None or format_in == '':
        today = date
    else:
        today = strtodate(date, format_in)
    if vid == 'y':
        nach = today.replace(month=1, day=1, hour=0, minute=0, second=0, microsecond=0)
        out = nach, nach + relativedelta(years=1) - timedelta(seconds=1)
    if vid == 'm':
        nach = today.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        out = nach, nach + relativedelta(months=1) - timedelta(seconds=1)
    if vid == 'q':
        quarter = (today.month - 1) // 3  # 0 - первый квартал, 1 - второй и т.д.
        start_month = quarter * 3 + 1  # Январь (1), Апрель (4), Июль (7), Октябрь (10)
        nach = today.replace(month=start_month, day=1, hour=0, minute=0, second=0, microsecond=0)
        out = nach, nach + relativedelta(months=3) - timedelta(seconds=1)
    if vid == 'n':
        monday = today - timedelta(DT.weekday(today))
        nach = monday.replace(hour=0, minute=0, second=0, microsecond=0)
        out = nach, nach + timedelta(days=7) - timedelta(seconds=1)
    if vid == 'd':
        nach = today.replace(hour=0, minute=0, second=0, microsecond=0)
        out = nach, nach + timedelta(days=1) - timedelta(seconds=1)
    if format_out is None or format_out == '':
        return out
    else:
        return datetostr(out[0], format_out), datetostr(out[1], format_out)


def date(god=2, vid: str = '', maska: str = "%Y-%m-%d"):
    if vid == 'd':
        return DT.today().strftime("%d")
    if vid == 'm':
        return DT.today().strftime("%m")
    if vid == 'yy':
        return DT.today().strftime("%y")
    if vid == 'yyyy':
        return DT.today().strftime("%Y")
    if god == 4:
        return DT.today().strftime(maska.replace('%y', '%Y'))
    else:
        return DT.today().strftime(maska.replace('%Y', '%y'))


def get_time_shtamp_c():
    return DT.timestamp(DT.today())


def clear_row_for_separ_c(stroka):
    tmp = stroka.replace("$", "&")
    tmp = tmp.replace("|", "L")
    tmp = tmp.replace("{", "[")
    tmp = tmp.replace("}", "]")
    return tmp

def clear_str_ntrs(text:str):
    return text.replace("\n", "").replace("\t", "").replace("\r", "").strip()

def clear_row_for_file_name_c(stroka):
    tmp = stroka.replace("/", "-")
    tmp = tmp.replace("\\", "-")
    tmp = tmp.replace("\n", "-")
    tmp = tmp.replace("\t", "")
    tmp = tmp.replace("\r", "")
    tmp = tmp.replace("/", "-")
    tmp = tmp.replace("$", "-")
    tmp = tmp.replace("*", "-")
    # tmp = tmp.replace("_", "-")
    tmp = tmp.replace(":", "-")
    tmp = tmp.replace("?", "-")
    tmp = tmp.replace("|", "I")
    tmp = tmp.replace("!", "I")
    tmp = tmp.replace('"', "")
    tmp = tmp.replace(">", ")")
    tmp = tmp.replace("<", "(")
    tmp = tmp.replace("~", "-")
    tmp = tmp.replace("`", "-")
    tmp = tmp.replace("'", "-")
    tmp = tmp.replace("×", "x")
    tmp = tmp.strip()
    return tmp


def list_txt_table_c(spis):
    spis_max = []
    for kol in range(len(spis[0])):
        max = 0
        for st in range(len(spis)):
            spis[st][kol] = spis[st][kol].replace('\n', ' ')
            spis[st][kol] = str(spis[st][kol])
            if len(spis[st][kol]) > max:
                max = len(spis[st][kol])+2
        spis_max.append('-' * max)
        for st in range(len(spis)):
            num_space = max - len(spis[st][kol])
            spis[st][kol] = ' ' + spis[st][kol]
            spis[st][kol] += ' ' * (num_space-1)
    rez = []
    sep = "+".join(spis_max)
    for st in range(len(spis)):
        rez.append('|'.join(spis[st]))
        rez.append(sep)
    return rez

def is_module(obj):
    return isinstance(obj, ModuleType)

def is_bool(string: str):
    if string.lower() in {'true','false','0','1'}:
        return True
    return False

def is_numeric_positive_integer(string: any,zero_admit=True)->bool:
    if not is_numeric(string):
        return False

    val = valm(string)
    if val == 0 and not zero_admit:
        return False
    if round(val) != val:
        return False
    if val < 0:
        return False

    return True

def is_numeric(string: any):
    # уже число
    if isinstance(string, (int, float)):
        return True
    # не строка — сразу нет
    if not isinstance(string, str):
        return False
    # нормализация
    val = string.replace(',', '.')
    # попытка преобразования
    try:
        float(val)
        return True
    except ValueError:
        return False


def inscribe_c(slovo, zn, levz=':', prz=':', orient=1):
    if type(slovo) == type([]):
        slovo = ' '.join(slovo)
    if slovo == '':
        slovo = ' ' * (zn - 2)
    if len(slovo) + 2 > zn:
        zn = len(slovo) + 2
    prob = zn - 2 - len(slovo)
    k = 0
    if prob % 2 > 0:
        k = 1
    if orient == 0:
        strok = levz + slovo + (prob // 2 + prob // 2 + k) * ' ' + prz
    if orient == 1:
        strok = levz + (prob // 2) * ' ' + slovo + (prob // 2 + k) * " " + prz
    if orient == 2:
        strok = levz + (prob // 2 + prob // 2 + k) * ' ' + slovo + prz

    return strok


def sort_by_column_c(list_of_lists, name_kol, revers=False, date_time=False, date_format="%Y-%m-%d %H:%M:%S", hat_c=True, type_compare=None):
    """type_compare 'numeric'/'str' """
    if not list_of_lists:
        return list_of_lists
    dict_type =False
    if type(list_of_lists[0]) == type(dict()):
        dict_type = True
        body = list_of_lists
        nk = name_kol
    else:
        if hat_c:
            hat = list_of_lists[0]
            body = list_of_lists[1:]
            nk = num_col_by_name_in_hat_c(list_of_lists, name_kol)
        else:
            body = list_of_lists
            nk = name_kol
    if date_time:
        body = sorted(body, key=lambda x: strtodate(x[nk], date_format) if is_date(x[nk], date_format) else strtodate(
            "20.11.2001", "%d.%m.%Y"), reverse=revers)
    else:
        if len(body) >= 1:
            if isinstance(body[0][nk],int) or isinstance(body[0][nk],float) or type_compare == 'numeric':
                body = sorted(body, key=lambda x: x[nk] if x[nk] != '' else 0, reverse=False)
            else:
                if isinstance(body[0][nk],str) or type_compare == 'str':
                    body = sorted(body, key=lambda x: x[nk] if x[nk] != '' else '', reverse=False)
    if not dict_type:
        if hat_c:
            body.insert(0, hat)
    return body


def find_in_txt_c(putima, chto, ish_kol, vih_kol, separ=''):
    if existence_file_c(putima) == False:
        return
    if type(chto) == type([]):
        chto = chto[0]
    sp = open_file_c(putima, separ=separ)
    for i in range(0, len(sp)):
        if sp[i][ish_kol] == chto:
            return sp[i][vih_kol]
    return


def find_in_list_c(sp, vih_kol='', *chto):
    for i in range(0, len(sp)):
        flag = 1
        for j in chto:
            if j not in sp[i]:
                flag = 0
                break
        if flag == 1:
            if vih_kol == '':
                return i
            else:
                return sp[i][vih_kol]
    return None


def delete_column(spis: list, names_del: list = [], numbers_del: list = []) -> list:
    if names_del != []:
        numbers_del = []
        for name in names_del:
            nk = num_col_by_name_in_hat_c(spis, name)
            if nk == None:
                print(f'не найдена колонка {name}')
            else:
                numbers_del.append(nk)
    numbers_del = sorted(numbers_del, reverse=True)
    for row in spis:
        for col in numbers_del:
            del row[col]
    return spis

    return spis


def dict_key_from_value(dic: dict, val):
    for name, age in dic.items():  # for name, age in dictionary.iteritems():  (for Python 2.x)
        if age == val:
            return name


def list_to_dict(list_of_lists, key_to_dict=''):
    '''Если ключ = пусто то список словарей, если нет то словарь словарей по ключу'''
    if key_to_dict == '':
        rez = []
        hat_c = list_of_lists[0]
        for i in range(1, len(list_of_lists)):
            tmp = dict()
            for j in range(len(hat_c)):
                tmp[hat_c[j]] = list_of_lists[i][j]
            rez.append(tmp)
        return rez
    else:

        rez = dict()
        hat_c = list_of_lists[0]
        for i in range(1, len(list_of_lists)):
            tmp = dict()
            if type(key_to_dict) == str:
                for j in range(len(hat_c)):
                    tmp[hat_c[j]] = list_of_lists[i][j]
                if key_to_dict in tmp:
                    rez[tmp[key_to_dict]] = tmp
                else:
                    print(f'list_to_dict {key_to_dict} не найден в строке')
            else:
                tmp = list_of_lists[i]
                if len(tmp) < key_to_dict:
                    print(f'list_to_dict {key_to_dict} превышает длину')
                else:
                    rez[list_of_lists[i][key_to_dict]] = tmp
        return rez
def dict_to_param_val(data:dict,key_name:str,val_name:str)->list[dict]:
    return [{key_name:k,val_name:v} for k,v in data.items()]


def sort_dict_by_key(d: dict, fnc) -> dict:
    return sort_dict_by_sample(d, sorted(list(d.keys()), key=fnc))

def sort_dict_by_sample(d: dict, sample:list|dict|tuple) -> dict:
    # приводим sample к списку ключей
    if isinstance(sample, dict):
        sample_keys = list(sample.keys())
    else:
        sample_keys = list(sample)

    res = {}

    # сначала ключи в порядке sample
    for k in sample_keys:
        if k in d:
            res[k] = d[k]

    # потом остальные
    for k in d:
        if k not in res:
            res[k] = d[k]

    return res

def reverse_dict(original:dict)->dict:
    reversed_dict = {value: key for key, value in original.items()}
    return  reversed_dict

def dict_to_list(dicton: dict, transponir=False):
    '''словарь в спискок в две колонки'''
    if transponir:
        roof = []
        body = []
        for key in dicton.keys():
            roof.append(key)

        for key in roof:
            body.append(dicton[key])
        rez = [roof, body]

    else:
        rez = [[key, dicton[key]] for key in dicton]
    return rez


def list_of_dicts_to_list_of_lists(list_of_dicts: list):
    list_keys = []
    for item in list_of_dicts:
        if isinstance(item,list):
            return list_of_dicts
        for key in item.keys():
            if key not in list_keys:
                list_keys.append(key)

    rez = [list_keys]
    for item in list_of_dicts:
        tmp = []
        for key in list_keys:
            if key in item:
                tmp.append(item[key])
            else:
                tmp.append('')
        rez.append(tmp)
    return rez


def list_of_lists_to_list_of_dicts(list_of_lists: list):
    rez = []
    for i in range(1, len(list_of_lists)):
        tmp = dict()
        for j in range(len(list_of_lists[0])):
            tmp[list_of_lists[0][j]] = list_of_lists[i][j]
        rez.append(tmp)
    return rez


def list_of_lists_to_dict_of_dicts(list_of_lists: list, field_name: str):
    # НАдо исправить
    rez = dict()
    for i in range(1, len(list_of_lists)):
        tmp = dict()
        for j in range(len(list_of_lists[0])):
            tmp[list_of_lists[0][j]] = list_of_lists[i][j]
        rez[tmp[field_name]] = tmp
    return rez


def dict_of_dicts_to_list_of_lists(dict_of_dicts: dict, name_first_column='Список'):
    list_keys = [name_first_column]
    for key in dict_of_dicts.keys():
        for key2 in dict_of_dicts[key].keys():
            if key2 not in list_keys:
                list_keys.append(key2)

    rez = [list_keys]
    for key in dict_of_dicts.keys():
        tmp = [key]
        for key2 in list_keys:
            if key2 != name_first_column:
                if key2 in dict_of_dicts[key]:
                    tmp.append(dict_of_dicts[key][key2])
                else:
                    tmp.append('')
        rez.append(tmp)
    return rez


def deploy_dict_old(list_dicts: list, name_key_column: str):
    '''список словарей в словарь словарей по ключу. ключ не вкладывается на 2 уровень'''
    if list_dicts == None or list_dicts == False:
        return False
    rez = dict()
    for dic in list_dicts:
        if type(dic) == type(dict()):
            if name_key_column in dic:
                if len(dic.keys()) == 2:
                    val = ''
                    for key in dic.keys():
                        if key != name_key_column:
                            val = dic[key]
                            break
                else:
                    val = dict()
                    for key in dic.keys():
                        if key != name_key_column:
                            val[key] = dic[key]
                rez[dic[name_key_column]] = val
    return rez



def grouping_list_dicts(data: list[dict]|list[_SimpMeta], keys:str|list[str], remove_duplicates: bool = False) -> dict[list[dict|_SimpMeta]]:
    """
    Группирует список словарей по значению(ям) заданных ключей.

    :param data: список словарей для группировки (значения str/int/float/bool/None/bytes)
    :param keys: имя ключа (str) или список ключей (list) для группировки
    :param remove_duplicates: удалять дубликаты словарей внутри каждой группы
    :return: словарь {ключ_группировки: [словари]}
    :raises GroupingKeyError: если ключ группировки отсутствует в словаре
    """

    def _make_hashable(obj):
        """Рекурсивно приводит объект к хэшируемому виду для использования в set/frozenset."""
        if isinstance(obj, dict):
            return frozenset((k, _make_hashable(v)) for k, v in obj.items())
        if isinstance(obj, (list, tuple)):
            return tuple(_make_hashable(x) for x in obj)
        if isinstance(obj, (set, frozenset)):
            return frozenset(_make_hashable(x) for x in obj)
        try:
            hash(obj)
            return obj
        except TypeError:
            return repr(obj)  # fallback для экзотических типов

    is_single = isinstance(keys, str)
    key_list = [keys] if is_single else list(keys)
    
    fl_dict = True
    if data:
        if isinstance(data[0], _SimpMeta):
            fl_dict = False
    
    result: dict = {}
    
    for item in data:
       
        item_tmp = item.to_dict() if not fl_dict else item
       
        try:
            group_key = item_tmp[key_list[0]] if is_single else tuple(item_tmp[k] for k in key_list)
        except KeyError as e:
            raise ValueError(f"grouping_list_dicts error: Количество аргументов должно совпадать со количеством полей."
                             f"\nОшибка при обработке элемента:\n {e.args[0]} {str(item_tmp)}" )

        result.setdefault(group_key, []).append(item)

    if remove_duplicates:
        for group_key, items in result.items():
            seen = set()
            deduped = []
            for it in items:
                it_tmp = it.to_dict() if not fl_dict else it
                fingerprint = _make_hashable(it_tmp)  # все значения хэшируемые
                if fingerprint not in seen:
                    seen.add(fingerprint)
                    deduped.append(it)
            result[group_key] = deduped

    return result

def deploy_dict_c(
        list_dicts: list[dict],
        name_key_column: str | tuple,
        keep_key: bool = False
) -> dict[any,dict]:
    '''список словарей в словарь словарей по ключу. ключ не вкладывается на 2 уровень

    Args:
        list_dicts: список словарей для преобразования
        name_key_column: ключ или кортеж ключей для составного ключа
        keep_key: сохранять ли ключ(и) в результирующих словарях

    Returns:
        словарь словарей с составным ключом
    '''
    if not list_dicts:
        return {}

    result = {}


    for dic in list_dicts:
        fl_is_simp = False
        if not isinstance(dic, dict):
            if isinstance(dic, (_SimpMeta)):
                dic_o = dic
                dic = dic.to_dict()
                fl_is_simp = True
                keep_key = True
            else:
                continue


        # Проверяем наличие всех ключей для составного ключа
        if isinstance(name_key_column, tuple):
            # Для составного ключа проверяем наличие всех ключей
            if not all(key in dic for key in name_key_column):
                continue

            # Создаем составной ключ как кортеж значений
            main_key = tuple(dic[key] for key in name_key_column)

            if keep_key:
                other_items = dic.copy()
            else:
                # Исключаем все ключи, входящие в составной ключ
                other_items = {k: v for k, v in dic.items() if k not in name_key_column}
        else:
            # Обработка простого ключа (без изменений)
            if name_key_column not in dic:
                continue

            main_key = dic[name_key_column]

            if keep_key:
                other_items = dic.copy()
            else:
                other_items = {k: v for k, v in dic.items() if k != name_key_column}

        if not keep_key and len(other_items) == 1:
            result[main_key] = next(iter(other_items.values()))
        else:
            result[main_key] = other_items if not fl_is_simp else dic_o

    return result

def undeploy_dict_c(
        dict_dicts: dict[Any,dict],
        name_key_column: str | tuple,
        value_name: str = 'value'
) -> list[dict]:
    '''словарь словарей в список словарей, ключ переносится внутрь

    Args:
        dict_dicts: исходный словарь
        name_key_column: имя ключа или кортеж имен для составного ключа
        value_name: имя поля для простого значения (если value не dict)

    Returns:
        список словарей
    '''
    if not dict_dicts:
        return []

    result = []

    for main_key, value in dict_dicts.items():

        # составной ключ
        if isinstance(name_key_column, tuple):
            if not isinstance(main_key, tuple) or len(main_key) != len(name_key_column):
                continue

            key_part = dict(zip(name_key_column, main_key))

        # простой ключ
        else:
            key_part = {name_key_column: main_key}

        # если вложенный dict
        if isinstance(value, dict):
            item = key_part | value

        # если простое значение
        else:
            item = key_part | {value_name: value}

        result.append(item)

    return result
def get_key_index_dict(dictionary, target_key):
    """
    Возвращает порядковый номер (индекс) ключа в словаре.

    :param dictionary: Словарь для поиска
    :param target_key: Ключ, индекс которого нужно найти
    :return: Индекс ключа (начиная с 0) или None если ключ не найден
    """
    for index, key in enumerate(dictionary.keys()):
        if key == target_key:
            return index
    return None

def insert_key_to_dict(original_dict, insert_index, new_key, default_value=None)->dict:
    # Создаем новый словарь с элементами вставленными в нужном порядке
    new_dict = {}
    # Добавляем элементы до insert_index
    for i, (key, value) in enumerate(original_dict.items()):
        if i == insert_index:
            new_dict[new_key] = default_value
        new_dict[key] = value
    # Если insert_index находится после всех элементов
    if insert_index >= len(original_dict) or insert_index == -1:
        new_dict[new_key] = default_value
    return new_dict
    

def insert_key_to_dicts(list_of_dicts, insert_index:int=-1, new_key:str='', default_value=None)->list[dict]:
    """
    Вставляет новый ключ в указанную позицию каждого словаря в списке.

    :param list_of_dicts: Список словарей для модификации
    :param insert_index: Позиция, на которую нужно вставить новый ключ (начиная с 0)
    :param new_key: Имя нового ключа
    :param default_value: Значение по умолчанию для нового ключа (None если не указано)
    :return: Новый список словарей с вставленным ключом
    """
    modified_list = []
    for original_dict in list_of_dicts:
        # Создаем новый словарь с элементами вставленными в нужном порядке
        new_dict = {}
        # Добавляем элементы до insert_index
        for i, (key, value) in enumerate(original_dict.items()):
            if i == insert_index:
                new_dict[new_key] = default_value
            new_dict[key] = value
        # Если insert_index находится после всех элементов
        if insert_index >= len(original_dict) or insert_index == -1:
            new_dict[new_key] = default_value
        modified_list.append(new_dict)
    return modified_list

def move_key_in_dicts(list_of_dicts: list[dict], key_name: str, new_index: int) -> list[dict]:
    """
    Перемещает указанный ключ в новую позицию (по индексу) в каждом словаре списка.

    :param list_of_dicts: Список словарей для модификации
    :param key_name: Имя ключа, который нужно переместить
    :param new_index: Индекс новой позиции (начиная с 0)
    :return: Новый список словарей с изменённым порядком ключей
    """
    modified_list = []
    for original_dict in list_of_dicts:
        if key_name not in original_dict:
            modified_list.append(original_dict.copy())
            continue

        items = list(original_dict.items())
        # Извлекаем целевой элемент
        target_item = None
        for i, (k, v) in enumerate(items):
            if k == key_name:
                target_item = items.pop(i)
                break

        # Корректируем индекс (если за пределами)
        if new_index < 0:
            new_index = 0
        elif new_index > len(items):
            new_index = len(items)

        # Вставляем элемент в новую позицию
        items.insert(new_index, target_item)

        modified_list.append(dict(items))

    return modified_list


def num_col_by_name_in_hat_c(sp, ima):
    if type(sp[0]) == list:
        try:
            for i in range(len(sp[0])):
                if ima.upper() == str(sp[0][i]).upper():
                    return i
        except:
            print(f'Ошибка num_col_by_name_in_hat_c по {ima}')
            return
    if type(sp[0]) == dict:
        try:
            i= 0
            for key in sp[0].keys():
                if ima.upper() == str(key).upper():
                    return i
                i+=1
        except:
            print(f'Ошибка num_col_by_name_in_hat_c по {ima}')
            return

def find_in_list_1_1_c(sp, vhod_kol, chto, vih_kol='', soderg=False, s_konca=False):
    if s_konca == False:
        diap = range(0, len(sp))
    else:
        diap = range(len(sp) - 1, -1, -1)
    for i in diap:
        if soderg == False:
            if sp[i][vhod_kol] == chto:
                if vih_kol == '':
                    return i
                else:
                    return sp[i][vih_kol]
                break
        else:
            if chto in sp[i][vhod_kol]:
                if vih_kol == '':
                    return i
                else:
                    return sp[i][vih_kol]
                break
    return None


def write_in_list_1_1_c(sp, vhod_kol, chto, vih_kol='', chem='', append=False, vse=True):
    if vih_kol == '':
        vih_kol = vhod_kol

    for i in range(0, len(sp)):
        if sp[i][vhod_kol] == chto:
            if append == True:
                sp[i][vih_kol] = sp[i][vih_kol] + chem
            else:
                sp[i][vih_kol] = chem
            if vse == False:
                return


def find_in_list_c_2_1(sp, vhod_kol, chto, vhod_kol2, chto2, vih_kol=''):
    for i in range(0, len(sp)):
        if len(sp[i]) > 1:
            if sp[i][vhod_kol] == chto and sp[i][vhod_kol2] == chto2:
                if vih_kol == '':
                    return i
                else:
                    return sp[i][vih_kol]
                break
    return None


def list_of_files_c(path):
    try:
        tree = os.walk(path)
        sp = []
        try:
            for i in tree:
                sp.append(i)
        except:
            pass
        return sp
    except:
        return []

def copy_bufer(text):
    pyperclip.copy(text)


def paste_bufer(text=''):
    return text + pyperclip.paste()


def boolm(str_data)->bool:
    if isinstance(str_data, bool):
        return str_data
    if str_data is None:
        return False
    if isinstance(str_data, str):
        if str_data.lower() in {'false','0',''}:
            return False
        if str_data.lower() in {'true','1'}:
            return True
    elif isinstance(str_data, int):
        if str_data == 0:
            return False
        else:
            return True
    else:
        return True

    raise Exception(f"boolm Не могу распознать '{str_data}'")

def valm(ch):
    if isinstance(ch,bool):
        return int(ch)
    if ch == 'None':
        return 0
    if isinstance(ch,str):
        boolmval = None
        try:
            boolmval  =  boolm(ch)
        except:
            pass
        if boolmval != None:
            return int(boolmval)
        ch = ch.replace(',', '.')
        if 'e'  in ch.lower():
            try:
                return float(ch)
            except:
                return 1
        if ch == '':
            return 0
        try:
            if '.' in ch:
                ch = float(ch.replace(' ', ''))
            else:
                ch = int(ch)
        except:
            return 0
    return ch


def curr_user_c():
    return os.environ.get("USERNAME")


def hex_to_rgb(hex:str):
    rgb = []
    if hex.startswith('#'):
        hex = hex[1:]
    for i in (0, 2, 4):
        decimal = int(hex[i:i + 2], 16)
        rgb.append(decimal)
    return tuple(rgb)


def rgb_to_hex(rgb: list):
    return '#%02x%02x%02x' % tuple(rgb)


def put_po_umolch():
    return os.path.expanduser('~')


def path_up_c(putt, level_c=1):
    glubina = len(putt.split(os.sep)) - 1
    if level_c > glubina: level_c = glubina
    putt = os.path.normpath(putt)
    arr = putt.split(os.sep)
    for i in range(level_c):
        arr.pop()
    arr = os.sep.join(arr)
    return arr


def throw_out_extention_c(file_name):
    arr = file_name.split('.')
    arr.pop()
    return '.'.join(arr)


def keep_extention_c(file_name):
    arr = file_name.split('.')
    ras = arr[-1]
    return "." + ras

def get_name_file_from_path(put,extention=True):
    if extention:
        return  put.split(sep())[-1]
    else:
        return '.'.join(put.split(sep())[-1].split('.')[:-1])

def numeric_to_str_separ(numeric:int|float,separ =' '):
    return '{:,}'.format(numeric).replace(',', separ)

def microseconds_passed(dateTime:datetime.datetime,len_obj:int=None):
    delta = (now('') - dateTime)
    mcsec = delta.seconds * 1000000 + delta.microseconds
    if len_obj:
        print(
        f"Микросекунд: {numeric_to_str_separ(mcsec)} /{len_obj} элементов. ({numeric_to_str_separ(round(mcsec / len_obj))} на элемент)")
    else:
        print(
            f"Микросекунд: {numeric_to_str_separ(mcsec)}")

def time_of_exec_func_c(funcd, *args,**kwargs):
    tmp_time = DT.now()

    def wrapper(*args,**kwargs):
        rez = funcd(*args,**kwargs)
        print(funcd.__name__ + ' ' + str(DT.now() - tmp_time))
        return rez

    return wrapper


def time_of_exec_cls_func_c(funcd):
    tmp_time = DT.now()

    def wrapper(self):
        rez = funcd(self)
        print(funcd.__name__ + ' ' + str(DT.now() - tmp_time))
        return rez

    return wrapper


def time_of_exec_cls_func_args_c(funcd):
    tmp_time = DT.now()

    def wrapper(self, *args):
        rez = funcd(self, *args)
        print(funcd.__name__ + ' ' + str(DT.now() - tmp_time))
        return rez

    return wrapper


def write_json_c(obj, putima, lines=True):
    if lines:
        with jslopen(putima, 'w') as writer:
            writer.write_all(obj)
    else:
        with open(putima, 'w') as f:
            js.dump(obj, f)


def load_json_c(putima, lines=True, encoding="utf-8"):
    loaded = []
    if lines:
        with jslopen(putima, 'r') as reader:
            for obj in reader.iter(type=dict, skip_invalid=True):
                loaded.append(obj)
    with open(putima, 'r', encoding=encoding) as f:
        loaded = js.load(f)
    return loaded


def add_rec_into_file_c(putima, stroka, utf8=False, sep=''):
    if sep != "":
        stroka = sep.join(stroka)
    if utf8 == True:
        with open(putima, 'a', encoding='utf-8') as f:
            f.write(stroka + '\n')
    else:
        with open(putima, 'a') as f:
            f.write(stroka + '\n')


def len_of_lines_file_c(putima):
    return sum(1 for line in open(putima, 'r', errors='ignore'))


def sleep(sec=1):
    time_sleep(sec)


def lock_file(putima):
    with open(putima + '_lock', 'wb'):
        sleep(0.5)
        dlina = len_of_lines_file_c(putima)
        return dlina


def unlock_file(putima):
    if existence_file_c(putima + '_lock'):
        delete_file_c(putima + '_lock')
        sleep(0.5)
        dlina = len_of_lines_file_c(putima)
        return dlina


def obr_lock_file(putima, zaderg: int = 20):
    if existence_file_c(putima + '_lock'):
        data_sozd = DT.fromtimestamp(os.path.getmtime(putima + '_lock'))
        while True:
            try:
                for _ in range(999):
                    if existence_file_c(putima + '_lock') == False:
                        return
                    now_date = DT.now()
                    delt = now_date - data_sozd
                    sec = delt.seconds
                    if sec > zaderg:
                        unlock_file(putima)
                        return
                    sleep(1)
            except:
                pass


def write_file_with_check_lock_c(putima, spisok, putima_err_j="", separ='', pickl=False, utf8=False, repeat: int = 10,
                                 zaderg: int = 10, dozapis=False):
    obr_lock_file(putima, zaderg)
    len_first = lock_file(putima)
    for _ in range(10):
        if dozapis == True:
            add_rec_into_file_c(putima, spisok, utf8, separ)
            len_first_itog = len_first + 1
        else:
            write_file_c(putima, spisok, separ, pickl, utf8)
            len_first_itog = len_first
        len_end = len_of_lines_file_c(putima)
        if len_end < len_first_itog:
            if putima_err_j != "":
                try:
                    err_spis = open_file_c(putima_err_j, False, '')
                    err_spis.append(
                        f"err файл журнал строк было {str(len_first)}, стало {str(len_end)}, время {str(now())}")
                    write_file_c(putima_err_j, err_spis, "", "", False)
                except:
                    pass
        else:
            unlock_file(putima)
            return True
    return False


def shifr(password):
    pass_hash = hashlib.md5(password.encode('utf-8')).hexdigest()
    return pass_hash


def clear_for_filename_c(ima: str):
    spis = [r'#', r'<', r'$', r'+',
            r'%', r'>', r'!', r'`',
            r'&', r'*', r'‘', r'|',
            r'{', r'?', r'“', r'=',
            r'}', r'/', r':', r'\\', r' ', r'@']
    for s in spis:
        ima.replace(s, '')
    return ima


def sanitize_text(
        text: str,
        *,
        multiline: bool = False,
        max_length: int | None = None,
        strip_html: bool = True,
) -> str:
    """
    Очищает текст перед записью в БД.

    :param text:        Входная строка.
    :param multiline:   False (по умолчанию) — сворачивает всё в одну строку,
                        удаляет переносы и лишние пробелы.
                        True — сохраняет логические переносы строк,
                        но нормализует их и чистит внутри каждой строки.
    :param max_length:  Если задано — обрезает итоговую строку до N символов.
    :param strip_html:  True (по умолчанию) — вырезает HTML-теги (защита от XSS).
                        False — экранирует их в HTML-сущности.
    :return:            Очищенная строка.
    """
    if not isinstance(text, str):
        raise TypeError(f"Ожидается str, получен {type(text).__name__!r}")

    # ── 1. Нормализация Unicode: NFC — каноническая форма ─────────────────────
    #   Предотвращает хранение «двойников»: é (U+00E9) vs e + ́ (U+0065 U+0301)
    text = unicodedata.normalize("NFC", text)

    # ── 2. Null-байты и управляющие символы ───────────────────────────────────
    #   \x00 ломает многие драйверы (PostgreSQL, MySQL).
    #   Оставляем: \t (горизонтальная табуляция), \n (LF), \r (CR).
    #   Всё остальное из диапазона C0/C1 (U+0000–U+001F, U+007F–U+009F) — удаляем.
    text = re.sub(r"[\x00-\x08\x0B\x0C\x0E-\x1F\x7F-\x9F]", "", text)

    # ── 3. Нормализация переносов строк: CRLF / CR → LF ───────────────────────
    text = text.replace("\r\n", "\n").replace("\r", "\n")

    # ── 4. Табуляция → пробел ─────────────────────────────────────────────────
    text = text.replace("\t", " ")

    # ── 5. HTML-теги / XSS ────────────────────────────────────────────────────
    if strip_html:
        # Вырезаем теги полностью: <script>alert(1)</script> → alert(1)
        text = re.sub(r"<[^>]+>", "", text)
    else:
        # Экранируем: < → &lt;  > → &gt;  & → &amp;  " → &quot;  ' → &#x27;
        text = html.escape(text, quote=True)

    # ── 6. Защита от SQL-инъекций ─────────────────────────────────────────────
    #   ВАЖНО: параметризованные запросы всегда в приоритете.
    #   Этот шаг — дополнительный рубеж, НЕ замена bind-переменным.
    #
    #   6a. Одиночная кавычка → двойная (стандарт ANSI SQL)
    text = text.replace("'", "''")
    #
    #   6b. Обратный слэш (опасен в MySQL при определённых режимах)
    text = text.replace("\\", "\\\\")
    #
    #   6c. Обнуляем классические инъекционные паттерны:
    #       --   /*…*/  ;   xp_  UNION SELECT  DROP TABLE  и т.д.
    sql_patterns = [
        r"--[^\n]*",  # однострочный SQL-комментарий
        r"/\*[\s\S]*?\*/",  # многострочный SQL-комментарий
        r";\s*(?=\S)",  # точка с запятой внутри выражения
        r"\bxp_\w+",  # extended stored procedures (MSSQL)
        r"\bEXEC(?:UTE)?\s*\(",  # EXEC(...)
        r"\bUNION\s+(?:ALL\s+)?SELECT\b",  # UNION SELECT
        r"\bDROP\s+(?:TABLE|DATABASE|SCHEMA)\b",
        r"\bTRUNCATE\s+TABLE\b",
        r"\bINSERT\s+INTO\b",
        r"\bDELETE\s+FROM\b",
        r"\bUPDATE\s+\w+\s+SET\b",
        r"\bALTER\s+TABLE\b",
        r"\bCREATE\s+(?:TABLE|DATABASE|SCHEMA|PROCEDURE|FUNCTION|TRIGGER)\b",
        r"\bGRANT\s+.+\bTO\b",
        r"\bSLEEP\s*\(",  # Time-based blind SQLi
        r"\bBENCHMARK\s*\(",  # MySQL time-based
        r"\bWAITFOR\s+DELAY\b",  # MSSQL time-based
        r"\bLOAD_FILE\s*\(",  # MySQL file read
        r"\bINTO\s+(?:OUT|DUMP)FILE\b",  # MySQL file write
        r"\bINFORMATION_SCHEMA\b",
        r"\bSYS\.TABLES\b",
    ]
    for pattern in sql_patterns:
        text = re.sub(pattern, " ", text, flags=re.IGNORECASE)

    # ── 7. Пробельная нормализация ─────────────────────────────────────────────
    if multiline:
        # Обрабатываем строки по отдельности
        lines = text.split("\n")
        lines = [re.sub(r" {2,}", " ", line).strip() for line in lines]
        # Схлопываем 3+ пустые строки подряд в одну пустую
        text = re.sub(r"\n{3,}", "\n\n", "\n".join(lines))
    else:
        # Убираем все переносы, схлопываем пробелы
        text = text.replace("\n", " ")
        text = re.sub(r" {2,}", " ", text)

    # ── 8. Финальный trim ─────────────────────────────────────────────────────
    text = text.strip()

    # ── 9. Ограничение длины ──────────────────────────────────────────────────
    if max_length is not None and len(text) > max_length:
        text = text[:max_length].rstrip()

    return text

def load_file_convert_to_binary(put_filename, output_b64_string=False)->bytes|object:
    if output_b64_string:
        blob = _convert_to_binary_data(put_filename)
        return base64.b64encode(blob).decode('utf-8') 
    return _convert_to_binary_data(put_filename)



def save_binary_convert_to_file(data, put_filename):
    return _write_to_file(data, put_filename)


def _convert_to_binary_data(put_filename):
    # Преобразование данных в двоичный формат
    with open(put_filename, 'rb') as file:
        blob_data = file.read()
    return blob_data


def _write_to_file(data, filename):
    # Преобразование двоичных данных в нужный формат
    with open(filename, 'wb') as file:
        file.write(data)
    print("Данный из blob сохранены в: ", filename, "\n")


def convert_binary_to_data(data_bin):
    # Преобразование данных из двоичный формат
    return data_bin.decode()


def convert_data_to_binary(data):
    # Преобразование данных в двоичный формат
    return str.encode(data)

def hash_data(dict_data:dict)->str:
    return  hashlib.md5(json.dumps(dict_data, sort_keys=True, ensure_ascii=False).encode('utf-8')).hexdigest()

def sep():
    return os.sep

def path_sep():
    return os.path


def transliteration(text):
    cyrillic = 'абвгдеёжзийклмнопрстуфхцчшщъыьэюяАБВГДЕЁЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯ'
    latin = 'a|b|v|g|d|e|yo|zh|z|i|j|k|l|m|n|o|p|r|s|t|u|f|h|cz|ch|sh|shh|``|y`|`|e`|yu|ya|A|B|V|G|D|E|Yo|Zh|Z|I|J|K|L|M|N|O|P|R|S|T|U|F|H|Cz|Ch|Sh|Shh|``|Y`|`|E`|Yu|Ya'.split(
        '|')
    return text.translate({ord(k): v for k, v in zip(cyrillic, latin)})


def to_cirillic(text):
    cyrillic = list('абвгдеёжзийклмнопрстуфхцчшщъыьэюяАБВГДЕЁЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯ')
    latin = 'a|b|v|g|d|e|yo|zh|z|i|j|k|l|m|n|o|p|r|s|t|u|f|h|cz|ch|sh|shh|``|y`|`|e`|yu|ya|A|B|V|G|D|E|Yo|Zh|Z|I|J|K|L|M|N|O|P|R|S|T|U|F|H|Cz|Ch|Sh|Shh|``|Y`|`|E`|Yu|Ya'.split(
        '|')
    for i in range(len(cyrillic) - 1, -1, -1):
        text = text.replace(latin[i], cyrillic[i])
    return text


def fix_decode(text):
    obr = list(r'абвгдеёжзийклмнопрстуфхцчшщъыьэюяАБВГДЕЁЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯ /.\,`~!@#$%^&*()_+-=|{}[]:;<>?')
    rez = []
    for item in text:
        if item in obr:
            rez.append(item)
    return ''.join(rez)

def to_pep_var_name(name: str) -> str | None:

    """
    Превращает произвольную строку в PEP 8-совместимое имя
    переменной/атрибута (snake_case), либо возвращает None,
    если имя невозможно построить корректно.

     to_pep_var_name("HelloWorld")
    'hello_world'
     to_pep_var_name("HTTPResponse")
    'http_response'
     to_pep_var_name("my-var name!")
    'my_var_name'
     to_pep_var_name("123abc") is None
    True
     to_pep_var_name("class") is None
    True
     to_pep_var_name("") is None
    True
    """

    def _split_case(s: str) -> str:
        """Вставляет пробелы на границах регистра (camelCase, АКРОНИМЫ)."""
        out = []
        prev = ''
        for i, ch in enumerate(s):
            nxt = s[i + 1] if i + 1 < len(s) else ''
            if prev:
                # lower/digit -> Upper        helloWorld -> hello World
                if (prev.islower() or prev.isdigit()) and ch.isupper():
                    out.append(' ')
                # АКРОНИМ -> Слово          HTTPResponse -> HTTP Response
                elif prev.isupper() and ch.isupper() and nxt.islower():
                    out.append(' ')
            out.append(ch)
            prev = ch
        return ''.join(out)

    if not isinstance(name, str) or not name:
        return None

        # 1. Любой не-буквенно-цифровой Unicode-символ -> разделитель.
        #    isalnum() в Python 3 понимает кириллицу, греческий, CJK и т.п.
    cleaned = ''.join(ch if ch.isalnum() else ' ' for ch in name)

    # 2. Разбиваем по границам регистра
    cleaned = _split_case(cleaned)

    words = cleaned.split()
    if not words:
        return None

    # 3. snake_case
    result = '_'.join(w.lower() for w in words)

    # 4. Валидация
    if not result.isidentifier() or keyword.iskeyword(result):
        return None

    return transliterate(result).replace('`','')



def to_snake_notation(text: str):
    text_tmp = text.replace(' ', '_')
    return transliteration(text)

def camel_to_snake(name):
    # Заменяем каждую заглавную букву на нижний регистр с предшествующим символом подчеркивания
    # Также учитываем, что могут быть русские буквы
    snake = re.sub(r'(?<!^)(?=[A-ZА-Я])', '_', name).lower()
    return snake


def align_colors(str_clrs:str,sep:str =';',level=80, level_percent=0, saturation = None, saturation_percent = None,sep_out= ';') -> str:
    '''стаблилизация цвета к уровню [level] - ментьше темнее; [saturation] - больше- насыщеннее
    level
    Задаёт абсолютную яркость (Lightness = level / 255),
    но используется только если level_percent = 0.

    level_percent
    Изменяет текущую яркость в процентах от исходной.
    Если не равен 0 — параметр level игнорируется.

    saturation_percent
    Изменяет текущую насыщенность в процентах.

    saturation
    Задаёт абсолютную насыщенность (Saturation = saturation / 255).
    Если задан — перезаписывает результат saturation_percent.

    Приоритеты:

    Яркость: либо абсолютный level, либо процент level_percent.

    Насыщенность: сначала процент, потом абсолютное значение (если задано).
    '''
    if isinstance(str_clrs,tuple) or isinstance(str_clrs,list):
        rgb_t = str_clrs
    if isinstance(str_clrs, str):
        rgb_t = str_clrs.split(sep)
    list_clrs = [int(_)/255 for _ in  rgb_t]
    list_hls = [_ for _ in colorsys.rgb_to_hls(*list_clrs)]
    if level_percent:
        list_hls[1] = list_hls[1]* 1+(level_percent)/100
    else:
        list_hls[1] = level/255
        list_hls[1] = list_hls[1] * 1+(level_percent) / 100

    if list_hls[1] > 1:
        list_hls[1] = 1

    if saturation_percent:
        list_hls[2] = list_hls[2] * 1+(saturation_percent) / 100

    if saturation:
        list_hls[2] =saturation/255

    if list_hls[2] > 1:
        list_hls[2] = 1
    
    if sep_out == '':
        return [round(_ * 255) for _ in colorsys.hls_to_rgb(*list_hls)]
    list_rgb = [str(round(_ * 255)) for _ in colorsys.hls_to_rgb(*list_hls)]
    return sep_out.join(list_rgb)


def send_email_c(addr_from, addr_to, password, server, port, Tema, body):
    # Добавляем необходимые подклассы - MIME-типы
    from email.mime.multipart import MIMEMultipart  # Многокомпонентный объект
    from email.mime.text import MIMEText  # Текст/HTML
    # from email.mime.image import MIMEImage              # Изображения

    # addr_from = "from_address@mail.com"                 # Адресат
    # addr_to   = "to_address@mail.com"                   # Получатель
    # password  = "pass"                                  # Пароль

    msg = MIMEMultipart()  # Создаем сообщение
    msg['From'] = addr_from  # Адресат
    msg['To'] = addr_to  # Получатель
    msg['Subject'] = Tema  # Тема сообщения

    # body = "Текст сообщения"
    msg.attach(MIMEText(body, 'plain'))  # Добавляем в сообщение текст

    server = smtplib.SMTP(server, port)  # Создаем объект SMTP
    # server.set_debuglevel(True)                         # Включаем режим отладки - если отчет не нужен, строку можно закомментировать
    server.starttls()  # Начинаем шифрованный обмен по TLS
    server.login(addr_from, password)  # Получаем доступ
    server.send_message(msg)  # Отправляем сообщение
    server.quit()  # Выходим


def test_path():
    print(f'======Проверка путей ======')
    try:
        dict = cfg_dict()
        if dict is None:
            raise TypeError
        for key in dict.keys():
            print(key, dict[key])
            try:
                if os.sep in dict[key] and existence_file_c(dict[key]) == False:
                    msgbox(f'Не найден каталог {dict[key]}')
                    sys.exit()
            except:
                print(f'   ошибка проверки пути для {key} - {dict[key]}')
    except:
        print('Не загружены настройки')
        return False
    print(f'======Проверка путей ======')
    
    
# ++ 05.06.2025
def trim_collection(collection: dict | list | set):
    cp_collection = copy.deepcopy(collection)
    type_collection = type(collection)
    if type_collection in (list, set):
        for idx, item in enumerate(collection):
            if isinstance(item, str):
                cp_collection[idx] = item.strip()
    if type_collection == dict:
        for key, value in collection.items():
            if isinstance(value, str):
                cp_collection[key] = value.strip()
    return cp_collection
# -- 05.06.2025



def round_down(num):
    try:
        return int(num // 1)
    except (TypeError, ValueError):
        return 0  # или raise исключение

class dotdict(dict):
    """dot.notation access to dictionary attributes"""#TODO
    __getattr__ = dict.get
    __setattr__ = dict.__setitem__
    __delattr__ = dict.__delitem__


def inner_join(left_list, right_list, left_key, right_key):
    """
    Выполняет INNER JOIN двух списков словарей по указанным ключам.

    :param left_list: Левый список словарей
    :param right_list: Правый список словарей
    :param left_key: Ключ в словарях левого списка для соединения
    :param right_key: Ключ в словарях правого списка для соединения
    :return: Список объединенных словарей
    """
    # Создаем хеш-таблицу для правого списка по ключу соединения
    right_lookup = {}
    for item in right_list:
        key_value = item.get(right_key)
        if key_value is not None:
            if key_value not in right_lookup:
                right_lookup[key_value] = []
            right_lookup[key_value].append(item)

    # Выполняем соединение
    result = []
    for left_item in left_list:
        key_value = left_item.get(left_key)
        if key_value in right_lookup:
            for right_item in right_lookup[key_value]:
                # Создаем новый словарь, объединяя поля из обоих словарей
                merged = left_item.copy()
                merged.update(right_item)
                result.append(merged)

    return result


def left_join(left_list, right_list, left_key, right_key,delete_key=None):
    """
    Выполняет LEFT JOIN двух списков словарей по указанным ключам.

    :param left_list: Левый список словарей
    :param right_list: Правый список словарей
    :param left_key: Ключ в словарях левого списка для соединения
    :param right_key: Ключ в словарях правого списка для соединения
    :return: Список объединенных словарей (все записи из left_list + совпадения из right_list)
    """
    # Создаем хеш-таблицу для правого списка по ключу соединения
    right_lookup = {}
    for item in right_list:
        key_value = item.get(right_key)
        if key_value is not None:
            if key_value not in right_lookup:
                right_lookup[key_value] = []
            right_lookup[key_value].append(item)

    # Выполняем LEFT JOIN
    result = []
    for left_item in left_list:
        key_value = left_item.get(left_key)
        if key_value in right_lookup:
            # Если есть совпадения, добавляем все комбинации
            for right_item in right_lookup[key_value]:
                merged = left_item.copy()
                merged.update(right_item)
                result.append(merged)
        else:
            # Если нет совпадений, добавляем левый словарь с NULL (None) для правых ключей
            merged = left_item.copy()
            # Добавляем ключи из правого списка с None, если их нет в левом
            for right_item_key in right_list[0].keys() if right_list else []:
                if right_item_key != right_key and right_item_key not in merged:
                    merged[right_item_key] = None
            result.append(merged)
        if delete_key:
            merged.pop(delete_key,None)
    return result

# ++ 30.07.25
def find_file_by_name_without_extension(directory: str, target_name: str):
    """
    Ищет файл в указанной директории по имени без учета расширения.

    :param directory: Путь к директории для поиска
    :param target_name: Имя файла без расширения, которое ищем (например, "ТИ 12-23")
    :return: Полный путь к найденному файлу или None
    """
    for filename in os.listdir(directory):
        name, ext = os.path.splitext(filename)
        if name == target_name:
            return os.path.join(directory, filename)
    return None


def resolve_lnk_target(lnk_path):
    """
    Возвращает путь к файлу, на который указывает .lnk-ярлык.
    """
    pythoncom.CoInitialize()  # Инициализация COM
    shell_link = pythoncom.CoCreateInstance(
        shell.CLSID_ShellLink, None,
        pythoncom.CLSCTX_INPROC_SERVER, shell.IID_IShellLink
    )
    persist_file = shell_link.QueryInterface(pythoncom.IID_IPersistFile)
    try:
        persist_file.Load(lnk_path)
    except: 
        print(f'Error resolve_lnk_target {lnk_path}') 
        return 
    target_path, _ = shell_link.GetPath(shell.SLGP_UNCPRIORITY)
    return target_path
# -- 30.07.25



def is_unique_identifier(identifier: str) -> bool:
    """
    Проверяет, является ли строка уникальным идентификатором (UUID).

    В качестве уникального идентификатора предполагается строка вида
    "XXXXXXXX-XXXX-XXXX-XXXX-XXXXXXXXXXXX", где X = [0..9,a..f].

    Параметры:
        identifier (str): проверяемая строка.

    Возвращаемое значение:
        bool: True, если переданная строка является уникальным идентификатором.
    """
    if not isinstance(identifier, str):
        return False

    # Регулярное выражение для проверки формата UUID
    uuid_pattern = re.compile(
        r'^[0-9a-fA-F]{8}-'
        r'[0-9a-fA-F]{4}-'
        r'[0-9a-fA-F]{4}-'
        r'[0-9a-fA-F]{4}-'
        r'[0-9a-fA-F]{12}$'
    )

    return bool(uuid_pattern.match(identifier))


def replace_forbidden_symbols_for_1c_sql(string: str) -> str: #27.08.25
    symbols = (
        ('"', '\""'),
        ("'", "\''")
    )
    for _from, _to in symbols:
        string = string.replace(_from, _to)
    return string


def generate_uuid(as_string: bool = True) -> str | uuid.UUID:
    """
    Генерирует UUID версии 4 (случайный).

    :param as_string: если True — возвращает str, иначе объект UUID
    :return: новый UUID
    """
    new_uuid = uuid.uuid4()
    return str(new_uuid) if as_string else new_uuid

def uuid_to_1c_ref(guid_str: str) -> str:
    parts = guid_str.lower().split("-")
    p1, p2, p3, p4, p5 = parts
    return p4 + p5 + p3 + p2 + p1

# 29.08.25
def restore_uuid_from_client_1C_reference(client_ref: str) -> str | None:
    """
    Преобразует hash аргумент из ссылки 1С вида '80c04ccc6a67082d11e70f040f1fee33' в формат UUID

    #e1cib/data/Справочник.ВидыНоменклатуры?ref=80c04ccc6a67082d11e70f040f1fee33
    """
    if client_ref is None:
        return
    s = re.sub(r'[^0-9a-fA-F]', '', client_ref)
    if len(s) != 32:
        return
    s = s.lower()
    p3 = s[0:4]
    p4 = s[4:16]
    p2 = s[16:20]
    p1 = s[20:24]
    p0 = s[24:32]
    return f"{p0}-{p1}-{p2}-{p3}-{p4}"



def to_pep8_name(input_string: str) -> str:
    input_string = transliteration(input_string)
    """
    Преобразует любую строку в имя переменной по стандарту PEP 8.

    Правила PEP 8 для имен переменных:
    - Использовать только строчные буквы
    - Слова разделять подчеркиваниями
    - Использовать только буквы, цифры и подчеркивания
    - Не начинать с цифры
    - Избегать зарезервированных слов

    Args:
        input_string: Любая входная строка

    Returns:
        Имя переменной в стиле PEP 8
    """
    if not input_string or not isinstance(input_string, str):
        return ""

    # Приводим к нижнему регистру
    normalized = input_string.lower()

    # Заменяем все не-буквенно-цифровые символы на пробелы
    normalized = re.sub(r'[^a-z0-9]', ' ', normalized)

    # Разделяем на слова (убираем множественные пробелы)
    words = re.split(r'\s+', normalized.strip())

    # Убираем пустые слова
    words = [word for word in words if word]

    # Если нет слов, возвращаем пустую строку
    if not words:
        return ""

    # Объединяем слова через подчеркивания
    pep8_name = '_'.join(words)

    # Если имя начинается с цифры, добавляем префикс
    if pep8_name[0].isdigit():
        pep8_name = 'var_' + pep8_name

    # Проверяем на зарезервированные слова Python
    reserved_words = {
        'False', 'None', 'True', 'and', 'as', 'assert', 'async', 'await',
        'break', 'class', 'continue', 'def', 'del', 'elif', 'else', 'except',
        'finally', 'for', 'from', 'global', 'if', 'import', 'in', 'is',
        'lambda', 'nonlocal', 'not', 'or', 'pass', 'raise', 'return', 'try',
        'while', 'with', 'yield'
    }

    if pep8_name in reserved_words:
        pep8_name = pep8_name + '_'

    return pep8_name


def get_class_properties(cls_or_obj)->dict:
    """
    Возвращает словарь {prop_name: attr_name} для всех property в классе.
    Если property ссылается на приватное поле через self._имя — оно тоже подставляется.
    """
    cls = cls_or_obj if isinstance(cls_or_obj, type) else type(cls_or_obj)
    result = {}

    for name, obj in cls.__dict__.items():
        if isinstance(obj, property):
            # попытка угадать имя приватного атрибута из getter-а
            attr_name = None
            if obj.fget and obj.fget.__code__.co_names:
                # ищем первое упоминание "_имя" в коде геттера
                for var_name in obj.fget.__code__.co_names:
                    if var_name.startswith('_'):
                        attr_name = var_name
                        break
            result[attr_name] = name

    return result

def get_all_attrs_with_properties(obj, include_private=False, prefer_properties=True) -> dict:
    """
    Возвращает словарь ``{attr_name: value}`` для всех атрибутов объекта,
    включая вычисляемые ``property``.

    Parameters
    ----------
    obj : object
        Экземпляр любого класса.
    include_private : bool, optional
        Если ``False`` (по умолчанию) — атрибуты, имена которых начинаются
        с ``_``, игнорируются.
    prefer_properties : bool, optional
        Управляет приоритетом при конфликте имён между ``property`` и
        обычным атрибутом экземпляра (редкий случай, когда в ``__dict__``
        объекта вручную записано значение с тем же именем, что и у property).

        - ``False`` — побеждает значение из ``__dict__``
          (``vars(obj)``). Property используется только как fallback для имён,
          которых нет в ``__dict__``.
        - ``True`` (по умолчанию)  — побеждает результат вызова property (``getattr``).

    Returns
    -------
    dict
        Ключи — имена атрибутов; значения — их текущие значения.
        Если property выбросил исключение, значение будет строкой
        вида ``"<error: ...>"``.

    Examples
    --------
    >>> class Doc:
    ...     def __init__(self, title):
    ...         self._title = title
    ...         self.author = "Иван"
    ...
    ...     @property
    ...     def title(self):
    ...         return self._title.upper()
    ...
    >>> doc = Doc("акт")
    >>> get_all_attrs_with_properties(doc)
    {'author': 'Иван', 'title': 'АКТ'}
    >>> get_all_attrs_with_properties(doc, include_private=True)
    {'_title': 'акт', 'author': 'Иван', 'title': 'АКТ'}
    """
    result = {}

    def allowed(name: str) -> bool:
        return include_private or not name.startswith("_")

    cls = type(obj)

    # Собираем имена всех property из MRO.
    # Итерируем от object к потомку (reversed), чтобы более специфичные классы
    # перекрывали родительские — и в итоге в словаре остаётся "ближайшее" property.
    property_names: set[str] = set()
    for base in reversed(cls.__mro__):
        for name, val in vars(base).items():
            if isinstance(val, property) and allowed(name):
                property_names.add(name)

    def _get_property(name: str):
        try:
            return getattr(obj, name)
        except Exception as e:
            return f"<error: {e}>"

    if prefer_properties:
        # instance-атрибуты как база, property перезаписывают их
        for name, value in vars(obj).items():
            if allowed(name):
                result[name] = value
        for name in property_names:
            result[name] = _get_property(name)
    else:
        # property как fallback, instance-атрибуты перезаписывают всё
        for name in property_names:
            result[name] = _get_property(name)
        for name, value in vars(obj).items():
            if allowed(name):
                result[name] = value  # перекрывает и property-имена

    return result

def get_all_attrs(obj, include_private: bool = False, attr_type: type | tuple[type, ...] | None = None,) -> dict:
    """
    Возвращает словарь ``{attr_name: value}`` для всех обычных атрибутов
    экземпляра (без учета ``property``).

    Parameters
    ----------
    obj : object
        Экземпляр любого класса.
    include_private : bool, optional
        Если ``False`` (по умолчанию) — атрибуты, имена которых начинаются
        с ``_``, игнорируются.

    Returns
    -------
    dict
        Ключи — имена атрибутов экземпляра; значения — их текущие значения.

    Examples
    --------
    # >>> class Doc:
    # ...     def __init__(self, title):
    # ...         self._title = title
    # ...         self.author = "Иван"
    # ...
    # ...     @property
    # ...     def title(self):
    # ...         return self._title.upper()
    # ...
    # >>> doc = Doc("акт")
    # >>> get_all_attrs(doc)
    # {'author': 'Иван'}
    # >>> get_all_attrs(doc, include_private=True)
    {'_title': 'акт', 'author': 'Иван'}
    """
    return {
        name: value
        for name, value in vars(obj).items()
        if (include_private or not name.startswith("_"))
        and (attr_type is None or isinstance(value, attr_type))
    }



def get_all_class_attrs(
    obj_or_cls,
    include_private: bool = False,
    attr_type: type | tuple[type, ...] | None = None,
) -> dict:
    """
    Возвращает {имя: значение} для data-атрибутов, объявленных в классах
    (по всему MRO), видимых через экземпляр или класс.

    - property / методы / classmethod / staticmethod / dunder — пропускаются;
    - значения читаются через экземпляр, чтобы дескрипторы (слоты) вернули
      реальное значение, а не member_descriptor.
    """
    cls = obj_or_cls if isinstance(obj_or_cls, type) else type(obj_or_cls)
    result: dict = {}
    seen: set[str] = set()

    for c in cls.__mro__:
        if c is object:
            continue
        for name, raw in c.__dict__.items():
            if name in seen:
                continue
            seen.add(name)

            if name.startswith("__"):
                continue
            if not include_private and name.startswith("_"):
                continue
            if isinstance(raw, (property, classmethod, staticmethod)):
                continue
            if inspect.isroutine(raw):
                continue

            try:
                value = getattr(obj_or_cls, name)
            except Exception:
                continue

            if callable(value) and not isinstance(value, type):
                continue
            if attr_type is None or isinstance(value, attr_type):
                result[name] = value

    return result

def parse_args(argv:list)->dict:
    result = {}
    i = 0
    while i < len(argv):
        arg = argv[i]

        # пропускаем сам exe
        if i == 0:
            i += 1
            continue

        # варианты с =
        if arg.startswith("-") and "=" in arg:
            key, value = arg.lstrip("-").split("=", 1)
            result[key] = value
            i += 1
            continue

        # ключ без =
        if arg.startswith("-"):
            key = arg.lstrip("-")

            # есть следующий аргумент и он не ключ
            if i + 1 < len(argv) and not argv[i + 1].startswith("-"):
                result[key] = argv[i + 1]
                i += 2
                continue
            else:
                # флаг без значения
                result[key] = True
                i += 1
                continue

        # одиночные аргументы без ключа
        result[arg] = True
        i += 1

    return result


    
    
def gen_class(sample: dict|list[dict], postfix: str = "dict",include_connect_mngr:bool = False) -> str:
    if isinstance(sample, list):
        if sample:
            sample = sample[0]
        else:
            raise ValueError("Empty list")
    mngr_prefix = "" if not include_connect_mngr else "CQT.TableConnectMngr,"
    name = f"SimpCls{postfix[:1].upper() + postfix[1:]}"

    lines_aliases = []
    lines_init_header = []
    lines_init = []

    for k, v in sample.items():
        t = type(v).__name__
        if t == "NoneType":
            t = "None"
        lines_init.append(f"        self.{k}: {t}|None = {k}")
        lines_init_header.append(f"{k}:{t}=None")
        lines_aliases.append(f'        "{k}" : F.AttrInfo(alias="{k}",visible=True,is_uid=False)')

    lines = [
        f"class {name}({mngr_prefix}F._SimpMeta):",

    ]

    lines += [
        "",
        "    UID_ATTR_NAME = #None for gen_default or setup into DICT_ALIASES:dict[str,AttrInfo] ... is_uid = True\n",

    ]
    lines += [
        "    DICT_ALIASES:dict[str,F.AttrInfo] = {\n" +  ",\n".join(lines_aliases) + ",\n        }",
        "",
        "",
    ]

    lines += [
        f"    def __init__(self,{", ".join(lines_init_header)}):",
        f"        super().__init__()",
        "",
    ]
    lines += [
        f"{"\n".join(lines_init)} ",
        "",
        "",
    ]

    return "\n".join(lines)


def gen_object_space(
    inner_cls: _SimpMeta,include_connect_mngr:bool = False
) -> None:
    """Печатает шаблон """
    inner_cls_name = inner_cls.__name__
    registry_name = f"{inner_cls_name}Space"
    mngr_prefix = "" if not include_connect_mngr else "CQT.TableConnectMngr,"
    rez = f"class {registry_name}({mngr_prefix}F.ObjectSpace[{inner_cls_name}]):\n" +\
            f"    def __init__(self):\n" +\
            f"        super().__init__({inner_cls_name})\n"

    return rez

def gen_store_object_space(
    cls_name: str,
    *,
    fields: dict[str, str] | None = None,
) -> None:
    """Печатает шаблон value-object + registry для пары {pair_name} / {pair_name}_s."""
    registry_name = f"{cls_name}_s"

    if fields:
        body = "\n".join(f"    {name}: {typ}" for name, typ in fields.items())
    else:
        body = "    ..."
    rez = f"\n" + \
        f"\n" + \
        f"@dataclass(frozen=True)\n" +\
        f"class {cls_name}:\n" +\
        f"{body}\n" +\
        f"\n" +\
        f"\n" +\
        f"class {registry_name}(F.Registry[{cls_name}]):\n" +\
        f"    _value_type = {cls_name}\n"

    return rez