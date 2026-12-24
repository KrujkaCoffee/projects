from __future__ import annotations
import copy
import enum
import pathlib
import typing
import  json
import requests
import subprocess
from collections import namedtuple, defaultdict, deque
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from itertools import count
from contextlib import contextmanager
import inspect
from PyQt5 import QtWidgets, QtCore, QtGui, uic, QtWebEngineWidgets, QtWinExtras
from PyQt5.QtWidgets import (QStyledItemDelegate, QMainWindow, QTableWidget, QHeaderView,
                             QApplication, QTabWidget, QTableWidgetItem,QMenu)
from PyQt5.QtGui import QPixmap, QPen, QColor
from PyQt5.QtCore import Qt ,QObject, QEvent, QSignalBlocker
import project_cust_38.border_painter as CBPAINT
import project_cust_38.Cust_Functions as F
import os
import time
import sys
import linecache
import traceback
import re
import logging
import operator
import project_cust_38.Cust_Excel as CEX
import urllib
import project_cust_38.Cust_emoji as CEMOJ
import sip
from typing import TYPE_CHECKING

try:
    from qt_material import apply_stylesheet
except:
    ImportError(f'Не найден модуль qt_material')

if TYPE_CHECKING:
    import project_cust_38.Cust_config as CFG
else:
    CFG = F.LazyModule("project_cust_38.Cust_config", namespace=globals(), global_name="CFG")
if TYPE_CHECKING:
    import plotly.graph_objects as go


logger = logging.getLogger('Cust_Qt')
logger.setLevel(logging.INFO)
handler = logging.StreamHandler(sys.stdout)
handler.setLevel(logging.DEBUG)

formatter = logging.Formatter(
    fmt="%(asctime)s | %(levelname)-8s | %(filename)s:%(lineno)d | %(funcName)s() | %(message)s",
    datefmt="%H:%M:%S"
)

handler.setFormatter(formatter)
logger.addHandler(handler)

ITEM_BUTTON_META_ROLE = Qt.UserRole + 7101
ITEM_BUTTON_HANDLE_ROLE = Qt.UserRole + 7102
ITEM_BUTTON_PAYLOAD_ROLE = Qt.UserRole + 7103

_DELEGATE_BUTTON_REGISTRY_ATTR = '_delegate_button_handles'
_DELEGATE_BUTTON_COUNTER = count(1)

if __name__ == '__main__':
    exit()

from typing import Iterable, Any, Callable, NamedTuple
import ast
from datetime import datetime, timedelta
from dateutil import parser
from functools import partial, wraps

try:
    from project_cust_38.Cust_RichTextEditor import (
        RichTextEditorWidget,
        RichTextEditorConfig,
        RichTextViewMode,
    )
except:
    print(f'Ошибка импортирования project_cust_38.Cust_RichTextEditor')

class ThemeManager:

    @staticmethod
    def apply(app):
        try:
            apply_stylesheet(
                app,
                theme="dark_teal.xml",
            )
        except:
            print("Error applying theme, qt_material is not installed")


    @staticmethod
    def editable_cell(palette=None):
        if palette is None:
            palette = ThemeManager.app_palette()
        return palette.color(QtGui.QPalette.Base).getRgb()

    @staticmethod
    def readonly_cell(palette=None):
        if palette is None:
            palette = ThemeManager.app_palette()
        return palette.color(QtGui.QPalette.Base).darker(105).getRgb()

    @staticmethod
    def placeholder(palette=None):
        if palette is None:
            palette = ThemeManager.app_palette()
        return palette.color(QtGui.QPalette.Mid)

    @staticmethod
    def app_palette():
        return QApplication.instance().palette()

ERP_EDIT_CSS = """
        QTableWidget {
            border: none; /* Убираем общий бордер */
            gridline-color: transparent;
            font-family: Arial, sans-serif; /* Устанавливаем шрифт Arial для всей таблицы */
            font-size: 10pt; /* Размер шрифта */
        }
        
        QTableWidget::item {

        }

        QTableWidget::item:selected {
            background-color: rgb(254,242,199); /* Цвет выделенной ячейки */
            border: 0px solid rgb(250,204,31); /* Темный контур для выделенной ячейки */
            color: rgb(40,40,40);
        }

        QTableWidget::item:selected:focus {
            background-color: rgb(243,230,143); /* Светло-желтый цвет для выделенной строки */
             border: 1px solid rgb(250,204,31); /* Темный контур для выделенной ячейки */
             color: rgb(40,40,40);
        }
        
        QHeaderView::section {
            background-color: rgb(242,242,242); /* Цвет фона заголовков */
            color: rgb(77,77,77); /* Цвет текста заголовков */
            font-family: Arial, sans-serif; /* Устанавливаем шрифт Arial для всей таблицы */
            font-size: 10pt; /* Размер шрифта */
            border: 1px solid rgb(204,204,204);
            outline: 1px solid white; /* Белый контур вокруг ячеек */
            font-weight: normal; /* Отключаем жирное начертание */
        }

        QHeaderView::section:focus {
            font-weight: normal !important; /* Убедитесь, что шрифт не станет жирным при фокусировке */
        }
    
        QHeaderView::section:selected {
            font-weight: normal !important; /* Убедитесь, что шрифт не станет жирным при выделении */
        }
                    """
ERP_CSS = """
        QTableWidget {
            border: none; /* Убираем общий бордер */
            gridline-color: transparent;
            font-family: Arial, sans-serif; /* Устанавливаем шрифт Arial для всей таблицы */
            font-size: 10pt; /* Размер шрифта */
        }
        
        QTableWidget::item {
            border-right: 0px solid rgb(254,254,254); /* Вертикальные границы ячеек белые */
            border-bottom: 1px solid rgb(230,230,230); /* Горизонтальные границы ячеек серые */
        }


        QTableWidget::item {
            background-color: rgb(254,254,254); /* Цвет выделенной ячейки */
           
        }
                    QTableWidget::item:selected {
            background-color: rgb(254,242,199); /* Цвет выделенной ячейки */
            border: 0px solid rgb(250,204,31); /* Темный контур для выделенной ячейки */
            color: rgb(40,40,40);
        }

        QTableWidget::item:selected:focus {
            background-color: rgb(243,230,143); /* Светло-желтый цвет для выделенной строки */
             border: 1px solid rgb(250,204,31); /* Темный контур для выделенной ячейки */
             color: rgb(40,40,40);
        }
        
        QHeaderView::section {
        background-color: rgb(242,242,242); /* Цвет фона заголовков */
        color: rgb(77,77,77); /* Цвет текста заголовков */
        font-family: Arial, sans-serif; /* Устанавливаем шрифт Arial для всей таблицы */
        font-size: 10pt; /* Размер шрифта */
        border: 1px solid rgb(204,204,204);
        outline: 1px solid white; /* Белый контур вокруг ячеек */
        font-weight: normal; /* Отключаем жирное начертание */
        }

        QHeaderView::section:focus {
            font-weight: normal !important; /* Убедитесь, что шрифт не станет жирным при фокусировке */
        }
    
        QHeaderView::section:selected {
            font-weight: normal !important; /* Убедитесь, что шрифт не станет жирным при выделении */
        }
                    """
WHATS_NEW_CSS = """
    QTableWidget {
    border: none;
    gridline-color: transparent;
    background-color: rgb(255,255,255);
    }
    
    QTableWidget::item {
    padding: 6px 8px;
    border-bottom: 1px solid rgb(235,235,235);
    background-color: rgb(255,255,255);
    color: rgb(40,40,40);
    }
    
    QTableWidget::item:hover {
    background-color: rgb(248,248,248);
    }
    
    QTableWidget::item:selected {
    background-color: rgb(255,245,215);
    color: rgb(40,40,40);
    border-bottom: 1px solid rgb(235,200,120);
    }
    
    QTableWidget::item:selected:focus {
    background-color: rgb(250,235,180);
    color: rgb(40,40,40);
    border-bottom: 1px solid rgb(235,200,120);
    }
    
    QHeaderView::section {
    background-color: rgb(245,245,245);
    color: rgb(80,80,80);
    padding: 6px 8px;
    border: none;
    border-bottom: 2px solid rgb(220,220,220);
    font-weight: bold;
    }
    """
MES_CSS = """
    /* MES_CSS */
    QTableWidget {
    border: none;
    background-color: rgb(&EDITABLE_CLR);
    color: rgb(40,40,40);
    selection-background-color: transparent;
    }
    
    /* Ячейки */
    QTableWidget::item {
    border-bottom: 1px solid rgb(225,225,225);
    }
    
    /* Зебра */
    QTableWidget::item:!selected:alternate {
    background-color: rgb(244,246,248);
    }
    
    /* Hover по строке */
    QTableWidget::item:hover {
    background-color: rgb(238,244,232);
    }
    
    /* Выделение без фокуса */
    QTableWidget::item:selected {
    background-color: rgb(225,240,220);
    color: rgb(35,35,35);
    }
    
    /* Выделение с фокусом */
    QTableWidget::item:selected:focus {
    background-color: rgb(205,225,195);
    border: 1px solid rgb(170,205,160);
    color: rgb(30,30,30);
    }   
    
    /* Заголовки */
    QHeaderView::section {
    background-color: rgb(235,237,239);
    color: rgb(30,30,30);
    padding: 2px 2px;
    border: none;
    border-right: 1px solid rgb(200,200,200);
    border-bottom: 2px solid rgb(180,180,180);
    font-weight: bold;
    }
    
    /* Hover заголовка */
    QHeaderView::section:hover {
    background-color: rgb(220,225,230);
    }
    
    /* Вертикальный хедер */
    QHeaderView::section:vertical {
    border-right: none;
    border-bottom: 1px solid rgb(200,200,200);
    }
    
    /* Disabled */
    QTableWidget:disabled {
    background-color: rgb(235,235,235);
    color: rgb(140,140,140);
    }
    
    QTableWidget::item:disabled {
    color: rgb(140,140,140);
    }
    """
MES_CSS = MES_CSS.replace("&EDITABLE_CLR", 'rgb(250,250,250)')
MES_EDIT_CSS = """
    /* MES_EDIT_CSS */
    QTableWidget {
    border: none;
    gridline-color: rgb(230,230,230);
    selection-background-color: rgb(255,255,255);
    }
    
    /* Выделение без фокуса */
    QTableWidget::item:selected {
    background-color: rgb(225,240,220);
    color: rgb(35,35,35);
    }
    
    /* Выделение с фокусом */
    QTableWidget::item:selected:focus {
    background-color: rgb(205,225,195);
    border: 1px solid rgb(170,205,160);
    color: rgb(30,30,30);
    }   
    
    /* Заголовки */
    QHeaderView::section {
    background-color: rgb(235,237,239);
    padding: 2px 2px;
    border: none;
    border-right: 1px solid rgb(200,200,200);
    border-bottom: 2px solid rgb(180,180,180);
    
    }
    
    /* Hover заголовка */
    QHeaderView::section:hover {
    background-color: rgb(220,225,230);
    }
    
    /* Вертикальный хедер */
    QHeaderView::section:vertical {
    border-right: none;
    border-bottom: 1px solid rgb(200,200,200);
    }
    
    /* Disabled */
    QTableWidget:disabled {
    background-color: rgb(235,235,235);
    color: rgb(140,140,140);
    }
    
    QTableWidget::item:disabled {
    color: rgb(140,140,140);
    }
    """
_MES_TREE_CSS = """QTreeWidget {
    border: none;
    background-color: rgb(250,250,250);
    color: rgb(40,40,40);
    selection-background-color: transparent;
    outline: none;
}
/* Чекбокс/галка */
QTreeWidget::indicator {
    width: 14px;
    height: 14px;
    border: 1px solid rgb(180,180,180);
    background-color: rgb(255,255,255);
    border-radius: 2px;
}

QTreeWidget::indicator:hover {
    border: 1px solid rgb(150,180,140);
}

QTreeWidget::indicator:unchecked {
    background-color: rgb(255,255,255);
}

QTreeWidget::indicator:unchecked:disabled {
    background-color: rgb(235,235,235);
    border: 1px solid rgb(200,200,200);
}

QTreeWidget::indicator:checked {
    background-color: rgb(120,170,90);
    border: 1px solid rgb(90,140,70);
    /* вот эта строка и рисует саму "птичку": */
    image: url(__path_indicator_check);
}

QTreeWidget::indicator:checked:disabled {
    background-color: rgb(200,210,195);
    border: 1px solid rgb(170,180,165);
}

QTreeWidget::indicator:indeterminate {
    background-color: rgb(120,170,90);
    border: 1px solid rgb(90,140,70);
    image: url(__path_indicator_partial);
}
/* Элементы */
QTreeWidget::item {
    border-bottom: 1px solid rgb(225,225,225);
    padding: 2px 2px;
    min-height: 18px;
}

/* Зебра */
QTreeWidget::item:!selected:alternate {
    background-color: rgb(244,246,248);
}

/* Hover по строке */
QTreeWidget::item:hover {
    background-color: rgb(238,244,232);
}

/* Выделение без фокуса */
QTreeWidget::item:selected {
    background-color: rgb(225,240,220);
    color: rgb(35,35,35);
}

/* Выделение с фокусом */
QTreeWidget::item:selected:focus {
    background-color: rgb(205,225,195);
    border: 1px solid rgb(170,205,160);
    color: rgb(30,30,30);
}

/* Заголовки */
QTreeWidget QHeaderView::section {
    background-color: rgb(235,237,239);
    color: rgb(30,30,30);
    padding: 2px 2px;
    border: none;
    border-right: 1px solid rgb(200,200,200);
    border-bottom: 2px solid rgb(180,180,180);
    font-weight: bold;
}

/* Hover заголовка */
QTreeWidget QHeaderView::section:hover {
    background-color: rgb(220,225,230);
}

/* Вертикальный хедер (если есть) */
QTreeWidget QHeaderView::section:vertical {
    border-right: none;
    border-bottom: 1px solid rgb(200,200,200);
}

/* Индикатор раскрытия ветки (стрелка) */
QTreeWidget::branch {
    background: transparent;
}

QTreeWidget::branch:has-children:!has-siblings:closed,
QTreeWidget::branch:closed:has-children:has-siblings {
    border-image: none;
    image: url(__branch_closed);
}

QTreeWidget::branch:open:has-children:!has-siblings,
QTreeWidget::branch:open:has-children:has-siblings {
    border-image: none;
    image: url(__branch_open);
}

/* Disabled */
QTreeWidget:disabled {
    background-color: rgb(235,235,235);
    color: rgb(140,140,140);
}

QTreeWidget::item:disabled {
    color: rgb(140,140,140);
}"""


def MES_TREE_CSS(
        branch_closed:str='',
        branch_open:str='',
        path_check: str = '',
        path_partial :str = ''

                )-> str:
    MES_TREE_CSS = copy.copy(_MES_TREE_CSS)

    def gen_path(name_icon):
        path_icon = f'{F.path_to_caller_file_c()}{"icons"}{F.sep()}{name_icon}'
        sl = chr(92)
        return  f'"{path_icon.replace(sl, r'/')}"'

    dict_replace = {
          '__path_check':path_check,
          '__path_partial':path_partial,
          '__branch_closed':branch_closed,
          '__branch_open':branch_open,

        }

    for key, name_icon in dict_replace.items():

        path_icon = gen_path(name_icon)
        MES_TREE_CSS = MES_TREE_CSS.replace(key, path_icon)
    return MES_TREE_CSS


MES_TREE_EDIT_CSS = """QTreeWidget {
    border: none;
    background-color: rgb(250,250,250);
    color: rgb(40,40,40);
    selection-background-color: transparent;
    outline: none;
}


/* Заголовки */
QTreeWidget QHeaderView::section {
    background-color: rgb(235,237,239);
    color: rgb(30,30,30);
    padding: 2px 2px;
    border: none;
    border-right: 1px solid rgb(200,200,200);
    border-bottom: 2px solid rgb(180,180,180);
    font-weight: bold;
}

/* Hover заголовка */
QTreeWidget QHeaderView::section:hover {
    background-color: rgb(220,225,230);
}

/* Вертикальный хедер (если есть) */
QTreeWidget QHeaderView::section:vertical {
    border-right: none;
    border-bottom: 1px solid rgb(200,200,200);
}

/* Индикатор раскрытия ветки (стрелка) */
QTreeWidget::branch {
    background: transparent;
}

QTreeWidget::branch:has-children:!has-siblings:closed,
QTreeWidget::branch:closed:has-children:has-siblings {
    border-image: none;
    image: url(:/icons/branch-closed.png); /* при необходимости подставь свои иконки */
}

QTreeWidget::branch:open:has-children:!has-siblings,
QTreeWidget::branch:open:has-children:has-siblings {
    border-image: none;
    image: url(:/icons/branch-open.png);
}

/* Disabled */
QTreeWidget:disabled {
    background-color: rgb(235,235,235);
    color: rgb(140,140,140);
}

QTreeWidget::item:disabled {
    color: rgb(140,140,140);
}"""

TREE_CSS = """
QTreeWidget, QTreeView {
    background: #ffffff;
    border: 1px solid #e3e6ea;
    border-radius: 6px;
    outline: 0;
    padding: 4px;
    font: 13px "Segoe UI", "Inter", sans-serif;
    color: #1f2328;
}

QTreeWidget::item, QTreeView::item {
    padding: 6px 8px;
    margin: 2px 0;
    border-radius: 4px;
    color: #1f2328;
}

QTreeWidget::item:hover, QTreeView::item:hover {
    background: #f3f6fb;
}

QTreeWidget::item:selected, QTreeView::item:selected {
    background: #e8f0fe;
    color: #1a3d8f;
}
"""
PLAINTEXT_CSS = """
QPlainTextEdit {
    background: #ffffff;
    border: 1px solid #e3e6ea;
    border-radius: 6px;
    padding: 8px 10px;
    font: 13px "Segoe UI", "Inter", sans-serif;
    color: #1f2328;
    selection-background-color: #e8f0fe;
    selection-color: #1a3d8f;
}

QPlainTextEdit:focus {
    border: 1px solid #b9cdf5;
    outline: 0;
}

QPlainTextEdit:disabled {
    background: #f6f7f9;
    color: #9aa4b2;
}

QPlainTextEdit[readOnly="true"] {
    background: #fafbfc;
    color: #4a5460;
}
"""

FILTR_TOOLTIP = f"""фильтр по вхождению: \n* - любой символ\n! - не\n= - полное совпадение\n| - ИЛИ\n& - И
                        \n'... - RegEx \nдаты: <24-11-11 & >24-11-01 или >сегодня(-5) & <now()\n
                            числа: <100 или >=31.72"""





@dataclass(frozen=True)
class AlignText:
    name: str
    value: Any

class ColorPickReturn(enum.IntEnum):
    rgb = 1     # (255, 255, 255)
    hex = 2     # '#ff9df2'
    q_color = 3 # QColor

class SelectionModes(enum.Enum):
    """
                Число	Константа (SelectionMode)	Описание
            0	    NoSelection	                Выделение запрещено
            1	    SingleSelection	            Только один элемент (по умолчанию)
            2	    MultiSelection	            Множественный выбор (Ctrl+ЛКМ, но без Shift)
            3	    ExtendedSelection	        Расширенный выбор (как в проводнике — работает Shift и Ctrl)
            4	    ContiguousSelection	        Только смежные элементы (работает Shift, но не Ctrl)
    """
    SingleSelection = ('SingleSelection',QTableWidget.SelectionMode.SingleSelection)
    ExtendedSelection = ('ExtendedSelection',QTableWidget.SelectionMode.ExtendedSelection)
    MultiSelection = ('MultiSelection',QTableWidget.SelectionMode.MultiSelection)
    ContiguousSelection = ('ContiguousSelection',QTableWidget.SelectionMode.ContiguousSelection)
    NoSelection = ('NoSelection',QTableWidget.SelectionMode.NoSelection)

    def __init__(self, label: str, qt_enum):
        self.label = label
        self.obj = qt_enum

    def __str__(self):
        return self.label

class SelectionBehaviors(enum.Enum):
    SelectRows    = ('SelectRows',    QTableWidget.SelectionBehavior.SelectRows)
    SelectItems   = ('SelectItems',   QTableWidget.SelectionBehavior.SelectItems)
    SelectColumns = ('SelectColumns', QTableWidget.SelectionBehavior.SelectColumns)

    def __init__(self, label: str, qt_enum):
        self.label = label
        self.obj = qt_enum

    def __str__(self):
        return self.label



class TblFieldOrderMngr:
    def __init__(self, tbl: QtWidgets.QTableWidget):
        """
        управление кешированием порядка колонок с фильтром и динамическим наполнением таблицы разными заголовками,
            при подключении через TableContext
        """
        self.tbl:QtWidgets.QTableWidget = tbl
        self.path_file = f'{qt_tmp_dir(end_sep=True)}{self.tbl.objectName()}_column_orders_'
        marker_prop =tbl.property('_column_widths_name')
        self.marker_id = '' if marker_prop is None else marker_prop

    def _gather_order_fields(self):
        debounce_qt(
            self,
            self.tbl.objectName(),
            partial(self._save_cache_file,

                    self.tbl.horizontalHeader().saveState()),
            500,
        )

    def save_order_fields(self,):
        self._gather_order_fields()
        pass

    def _save_cache_file(self,  order_data):
        putf = self.path_file + self.marker_id + ".pickle"
        try:
            F.delete_file_c(putf)
        except:
            pass

        F.save_file_pickle(putf, order_data)
        print(f'{F.now()} save_order_fields записано {putf} {self.marker_id} | {str(order_data)[:20]}...')

    def load_order_fields(self):
        putf = self.path_file + self.marker_id + ".pickle"
        if not F.existence_file_c(putf):
            return
        wet_data = F.load_file_pickle(putf)
        if wet_data and isinstance(wet_data,QtCore.QByteArray):
            self._apply_order(wet_data)

    def _apply_order(self,order_state:QtCore.QByteArray):
        #self.tbl.horizontalHeader().restoreState(order_state)
        self.sync_visual_order_headers(self.tbl, order_state)

    @staticmethod
    def sync_visual_order_headers(tbl: QTableWidget, state: QByteArray) -> None:
        """Копирует визуальный порядок столбцов src -> dst через moveSection.
        Ширины, флаги (sectionsMovable/dragEnabled) и содержимое dst не трогает.
        Идемпотентна: если порядок уже совпадает — ничего не делает.
        """

        def visual_order_from_state(state: QByteArray, column_count: int) -> list:
            model = QtGui.QStandardItemModel()
            model.setColumnCount(column_count)
            scratch = QHeaderView(Qt.Horizontal)
            scratch.setModel(model)
            scratch.restoreState(state)
            order = [scratch.logicalIndex(v) for v in range(column_count)]
            scratch.deleteLater()
            model.deleteLater()
            return order

        order = visual_order_from_state(state, tbl.columnCount())

        n = tbl.columnCount()
        if len(order) != n:
            return
        h = tbl.horizontalHeader()
        h.blockSignals(True)
        try:
            for v in range(n):
                logical = order[v]
                if h.logicalIndex(v) == logical:
                    continue
                cur = next(i for i in range(n) if h.logicalIndex(i) == logical)
                h.moveSection(cur, v)
        finally:
            h.blockSignals(False)
        tbl.viewport().update()

def color_dialog_c(
        parent=None,
        initial_color=None,
        title='Выбор цвета',
        return_color_type: ColorPickReturn = ColorPickReturn.rgb,
) -> bool | tuple[int, int, int] | str | QtGui.QColor:
    """
    Открывает диалог выбора цвета.

    :return: False, если пользователь отменил выбор.
    :return QtGui.QColor при return_color_type=ColorPickReturn.hex
    :return (int, int, int) при return_color_type=ColorPickReturn.rgb
    :return '#ff9df2' при return_color_type=ColorPickReturn.hex
    """
    if initial_color is None:
        initial_color = QtGui.QColor(255, 255, 255)

    color = QtWidgets.QColorDialog.getColor(
        initial=initial_color,
        parent=parent,
        title=title
    )
    if not color.isValid():
        return False
    if return_color_type == ColorPickReturn.rgb:
        return color.getRgb()[:3]
    if return_color_type == ColorPickReturn.hex:
        return color.name()
    return color


class DataTypes:
    class BaseType:
        alias: str = ''
        params: list = []
        default: str = ''
        rgba: tuple[int] = (255, 255, 255, 0)

    class IntType:
        alias: str = 'int'
        params: list = ['Мин', 'Макс', 'Сумма', 'Количество']
        default: str = 'Сумма'
        rgba: tuple[int] = (173, 216, 230, int(255 / 6))

    class FloatType(IntType):
        alias: str = 'float'
        rgba: tuple[int] = (144, 238, 144, int(255 / 6))

    class StrType:
        alias: str = 'str'
        params: list = ['Первое', 'Последнее', 'Количество']
        default: str = 'Сумма'
        rgba: tuple[int] = (155, 216, 155, int(255 / 6))

    class DateType:
        alias: str = 'date'
        params: list = ['Мин', 'Макс', 'Мин/Макс']
        default: str = 'Мин/Макс'
        rgba: tuple[int] = (255, 255, 0, int(255 / 6))

    class DateTimeType(DateType):
        alias: str = 'datetime'
        rgba: tuple[int] = (240, 248, 255, int(255 / 6))

    types_params = {
        'int': IntType,
        'float': FloatType,
        'str': StrType,
        'date': DateType,
        'datetime': DateTimeType
    }

    BASE_DATE_FORMATS = ( # 11.03.2026
        '%y-%m-%d', # Формат маршруток
        '%d.%m.%Y %H:%M:%S',
        '%d.%m.%Y %H:%M:%S.%f',
        '%d.%m.%Y %H:%M',
        '%d.%m.%Y %H:00',
        '%d.%m.%Y',
        '%Y-%m-%d %H:%M:%S',
        '%Y-%m-%d %H:%M',
        '%Y-%m-%dT%H:%M:%S',
        '%H:%M:%S',
        '%H:%M',
        '%Y/%m/%d',
        '%Y/%m/%d %H:%M:%S',
        '%d-%m-%Y',
        '%m/%d/%Y',
        '%m-%d-%Y',
        '%B %d, %Y',
        '%b %d, %Y',
        '%d %B %Y',
        '%d %b %Y',
    )

    def __getitem__(self, item):
        return self.types_params.get(item, self.BaseType)

    def is_date(self, value: Any) -> datetime | None:
        for date_format in self.BASE_DATE_FORMATS:
            try:
                converted_date = datetime.strptime(value, date_format)
                return converted_date
            except ValueError:
                continue
        try:
            date = parser.parse(value)
            if date.year > 1900 and date.year < 2100:
                return date
        except (Exception, parser.ParserError, ValueError) as e:
            return

    def extract_dates(self, date_time_str, date_format) -> tuple[datetime, datetime] | tuple[None, None]:
        date_time_pattern = r"""^(?P<start>\d{4}-\d{2}-\d{2}( \d{2}:\d{2}:\d{2})?)/(?P<stop>\d{4}-\d{2}-\d{2}( \d{2}:\d{2}:\d{2})?)$"""
        match = re.match(date_time_pattern, date_time_str)
        if match:
            start = match.group('start')
            stop = match.group('stop')
            return datetime.strptime(start, date_format), datetime.strptime(stop, date_format)
        return None, None

def grp_period_key(field: str) -> str:
    GROUP_PERIOD_PREFIX = '__grp_period__'
    return f'{GROUP_PERIOD_PREFIX}{field}'


def out_format_key(field: str) -> str:
    OUT_FORMAT_PREFIX = '__out_fmt__'
    return f'{OUT_FORMAT_PREFIX}{field}'


class Grouper:
    def __init__(self, data: list[dict], group_columns: list[str], sum_columns: list[str], header_types: dict[str, DataTypes.BaseType],
                 additional_params) -> None:
        self.data = data
        self.groups = {}
        self.data_types = DataTypes()
        self.group_columns = group_columns
        self.sum_columns = sum_columns
        self.header_types = header_types
        self.additional_params = additional_params
        self.parse(data, group_columns, sum_columns, header_types)

    def parse(self, data, group_columns, sum_columns, header_types):
        """Группировка."""
        for row in data:
            prepared_row = self._prepare_group_row(row, group_columns)
            unique_key = tuple(prepared_row.get(key) for key in group_columns)
            if unique_key in self.groups:
                self.groups[unique_key].aggregate_row(prepared_row)
            else:
                self.groups[unique_key] = Group(prepared_row, group_columns, sum_columns, header_types, self.additional_params)

    def _prepare_group_row(self, row: dict, group_columns: list[str]) -> dict:
        """Подготовка значений для групповых колонок и разбиение дат по периоду."""
        if not group_columns:
            return row
        row = row.copy()
        for field in group_columns:
            if field not in row:
                continue
            data_type = self.header_types.get(field)
            if not data_type or data_type.alias not in ('date', 'datetime'):
                continue

            raw_val = row.get(field)
            if raw_val is None or str(raw_val).strip() == '':
                continue

            period = None
            fmt = ''
            if isinstance(self.additional_params, dict):
                period = self.additional_params.get(grp_period_key(field))
                fmt = self.additional_params.get(out_format_key(field)) or ''

            if period == 'По полной дате':
                period = None

            if period is None and not str(fmt).strip():
                continue

            dt = self.data_types.is_date(raw_val)
            if not dt:
                continue

            # нормализация даты под период
            default_fmt = Group.FORMATS.get(data_type.alias, '%d.%m.%Y')
            if period == 'Год':
                dt = dt.replace(month=1, day=1, hour=0, minute=0, second=0, microsecond=0)
                default_fmt = '%Y'
            elif period == 'Месяц':
                dt = dt.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
                default_fmt = '%m.%Y'
            elif period == 'День':
                dt = dt.replace(hour=0, minute=0, second=0, microsecond=0)
                default_fmt = '%d.%m.%Y'
            elif period == 'Час':
                dt = dt.replace(minute=0, second=0, microsecond=0)
                default_fmt = '%d.%m.%Y %H:00'

            fmt_to_use = str(fmt).strip() if str(fmt).strip() else default_fmt
            try:
                row[field] = dt.strftime(fmt_to_use)
            except Exception:
                row[field] = dt.strftime(default_fmt)

        return row

    def prepare_item(self, item: dict):
        result_item = {}
        retype_cols = set()
        for key, value in item.items():
            if key in self.additional_params and self.additional_params[key] == 'Мин/Макс':
                if '/' in value:
                    min_val, max_val = value.split('/')
                else:
                    min_val = max_val = value
                result_item.update({f'{key}(Мин)': min_val, f'{key}(Макс)': max_val})
                retype_cols.add(key)
            else:
                result_item[key] = value
        for column in retype_cols:
            if column in self.header_types:
                data_type = self.header_types.pop(column)
                self.header_types[f'{column}(Мин)'] = data_type
                self.header_types[f'{column}(Макс)'] = data_type
        return result_item

    def to_list(self):
        return [self.prepare_item(group.item) for key, group in self.groups.items()]


class Group:
    FORMATS = {
        'date': '%Y-%m-%d',
        'datetime': '%Y-%m-%d %H:%M:%S',
    }

    def __init__(self, row: dict, group_columns: list[str], sum_columns: list[str], header_types: dict[str, DataTypes.BaseType],
                 additional_params):
        self.data_types = DataTypes()
        self.group_columns = set(row.keys()).intersection(group_columns)
        self.sum_columns = set(row.keys()).intersection(sum_columns)
        self.header_types = header_types
        self.additional_params = additional_params
        self.item = {key: self.prepare_value(key, value) for key, value in row.items()}
        self.state_mutable = {key: False for key in self.item}

    def aggregate_row(self, row):
        cp_item = self.item.copy()
        for key in self.item:
            if key in self.sum_columns:
                param_key = self.additional_params.get(key)
                cp_item[key] = self.sum_values(cp_item[key], self.prepare_value(key, row[key]), self.header_types[key],
                                               param_key)
                self.state_mutable[key] = True
            elif row[key] != self.item[key]:
                self.state_mutable[key] = True
        self.item = cp_item

    def prepare_value(self, key, val):
        column_for_sum = self.sum_columns
        data_type = self.header_types[key]

        if key in column_for_sum:
            if key == '':
                return 0
            if data_type.alias in ('date', 'datetime'):
                if date_obj := self.data_types.is_date(val):
                    return date_obj.strftime('%Y-%m-%d %H:%M:%S')
                return ''
            if data_type.alias == 'str':
                if self.additional_params.get(key) == 'Количество':
                    return 0 if str(val).strip() == '' else 1
                return str(val)
            if data_type.alias in ('int', 'float'):
                try:
                    return float(val)
                except ValueError:
                    return 0
        return val

    def sum_values(self, val1, val2, data_type: DataTypes.BaseType, param_key: dict):
        try:
            if data_type.alias in ('datetime', 'date'):
                return self.sum_date(val1, val2, param_key, date_format=self.FORMATS.get(data_type.alias))
            if data_type.alias in ('str',):
                return self.sum_string(val1, val2, param_key)
            if data_type.alias in ('int', 'float'):
                return self.sum_numeric(val1, val2, param_key)
        except Exception as e:
            print(e)
        return 0

    def sum_numeric(self, val1, val2, params_key: str):
        prev_val_is_num = F.is_numeric(val1)
        target_val_is_num = F.is_numeric(val2)
        if not target_val_is_num:
            return val1
        if not prev_val_is_num:
            if target_val_is_num:
                return float(val2)
            return float()
        if params_key == 'Мин' :
            if float(val1) > float(val2):
                return float(val2)
        elif params_key == 'Макс' :
            if float(val1) < float(val2):
                return float(val2)
        elif params_key == 'Сумма':
            return float(val1) + float(val2)
        return 0

    def sum_string(self, val1, val2, params_key: dict):
        cleaned_prev_val = str(val1).strip()
        cleaned_target_val = str(val2).strip()
        if params_key == 'Первое':
            if cleaned_prev_val != '':
                return cleaned_prev_val
            else:
                return cleaned_target_val
        elif params_key == 'Последнее':
            if cleaned_target_val != '':
                return cleaned_target_val
        elif params_key == 'Количество':
            if not F.is_numeric(cleaned_prev_val):
                return 0 if cleaned_target_val == '' else 1
            return int(cleaned_prev_val) + 1
        return ''


    def sum_date(self, val1, val2, params_key: dict, date_format: str = '%Y-%m-%d'):
        old_date_obj = self.data_types.is_date(val1)
        current_date_obj = new_state = self.data_types.is_date(val2)
        if not current_date_obj:
            return val1
        if params_key == 'Мин/Макс':
            start, stop = self.data_types.extract_dates(val1, date_format)
            if start and stop:
                start = current_date_obj if start > current_date_obj else start
                stop = current_date_obj if stop < current_date_obj else stop
            else:
                if old_date_obj and current_date_obj:
                    start = current_date_obj if old_date_obj > current_date_obj else old_date_obj
                    stop = current_date_obj if old_date_obj < current_date_obj else old_date_obj
                else:
                    start = stop = current_date_obj
            return '/'.join((
                start.strftime(date_format),
                stop.strftime(date_format)
            ))
        if params_key == 'Мин':
            if old_date_obj:
                old_date_obj = datetime.strptime(val1, date_format)
                new_state = current_date_obj if old_date_obj > current_date_obj else old_date_obj
            return new_state.strftime(date_format)
        if params_key == 'Макс':
            if old_date_obj:
                old_date_obj = datetime.strptime(val1, date_format)
                new_state = current_date_obj if old_date_obj < current_date_obj else old_date_obj
            return new_state.strftime(date_format)
        return ''

    def __eq__(self, other):
        unique_key = tuple(self.item[key] for key in self.group_columns)
        return unique_key == other

    def __hash__(self):
        return hash(tuple(self.item[key] for key in self.group_columns))


class DataParser:
    def __init__(self, data: list[dict], add_params = None):
        self.data_types = DataTypes()
        self.add_params = add_params
        hat = self.unpack_header(data)
        self.header_types = self.get_hat_data_types(hat, data)
        self.header = hat
        self.body = self.clear_data(data)
        self.current_groups = None
        self.dump_groups = None

    def make_fields_data_for_table(self, exclude_aggregated: bool = False, sum_cols = None, group_cols = None):
        if sum_cols is None or group_cols is None:
            sum_cols = self.dump_groups.sum_columns
            group_cols = self.dump_groups.group_columns
        return [
            {
                'Поля': head,
                'Тип': data_type.alias,
                'ВидСуммы': 'Первое',
                'Формат вывода': '',
                'Видимость': ''
            }
            for head, data_type in self.header_types.items()
            if exclude_aggregated
               and head not in sum_cols
               and head not in group_cols
        ]

    def clear_data(self, data: list[dict]):
        return [row for row in data if any(row.values())]

    def unpack_header(self, data: list[dict]):
        if len(data) >= 1:
            return list(data[0].keys())

    def get_hat_data_types(self, header: list[str], body: list[list[str]]):
        data_types = {}
        types_factory = DataTypes()
        for idx, head in enumerate(header):
            types = defaultdict(int)
            for elem in body:
                value = elem[head]
                if str(value).strip():
                    data_type = self.calc_data_type(elem[head])
                    types[data_type] += 1
            if types:
                data_types[head] = types_factory[max(types, key=types.get)]
            else:
                data_types[head] = types_factory.BaseType
        return self.transform_types(data_types)

    def transform_types(self, types):
        transform = {'Количество': 'str'}
        if not isinstance(self.add_params, dict):
            return types
        cp_types = types.copy()
        for key, data_type in types.items():
            if key in self.add_params and self.add_params[key] in transform:
                new_type_key = transform[self.add_params[key]]
                cp_types[key] = self.data_types[new_type_key]
        return cp_types

    def calc_data_type(self, value: Any) -> str:
        value_type = '' if str(value).strip() == '' else 'str'
        try:
            converted_value = ast.literal_eval(str(value))
            return type(converted_value).__name__
        except (ValueError, SyntaxError) as e: ...
        if date_obj := self.data_types.is_date(value):
            type_object = 'datetime' if date_obj.hour or date_obj.minute or date_obj.second else 'date'
            return type_object
        return value_type

    def group_by_columns(self, group_by: list[str], sum_columns: list[str],
                         additional_params: dict[str, bool]) -> Grouper:
        header = self.header
        group_by = [col for col in group_by if col in header]
        sum_columns = [col for col in sum_columns if col in header]
        self.dump_groups = Grouper(self.body, group_by, sum_columns, self.header_types, additional_params)
        return self.dump_groups

    def reorder_dict(self, data: list[dict], keys: list[str]) -> list[dict]:
        result = []
        for item in data:
            item = item.copy()
            new_dict = {key: item[key] for key in keys if key in item}
            new_dict.update({key: item[key] for key in item if key not in keys})
            result.append(new_dict)
        return result

class HistoryStack:
    class StackElement(NamedTuple):
        data: list[dict]
        header_types: dict[str, DataTypes.BaseType]
        sum_elems: list[str]
        group_elems: list[str]
        fields_data: list[dict]
        grouper: Grouper | None
        visible_columns: list[str]

    def __init__(
            self,
            window: QtWidgets.QWidget,
            init_data: list[dict],
            fields_data: [list[dict]],
            header_types: dict[str, DataTypes.BaseType],
            visible_columns: list[str],
            stack_table: QtWidgets.QTableWidget,
            group_table: QtWidgets.QTableWidget,
            field_table: QtWidgets.QTableWidget,
            sum_table: QtWidgets.QTableWidget,
            data_table: QtWidgets.QTableWidget,
            name_edit_input: QtWidgets.QTableWidget,
            data_filter_table: QtWidgets.QTableWidget,
            data_sum_table: QtWidgets.QTableWidget,
            input_for_stack_name: QtWidgets.QLineEdit = None,
            decor_field_tbl: callable = None,
            decor_grouped_data: callable = None,
            fill_tbl_fields: callable = None,
            init_data_name: str = 'Заполнение',
    ) -> None:
        self.window = window
        self.__stack: dict[str, StackElement] = {}
        self.data_types = DataTypes()
        self.stack_table = stack_table
        self.stack_table.doubleClicked.connect(self.on_stack_elem_changed)
        self.input_for_stack_name = input_for_stack_name
        self.data_table = data_table
        self.data_filter_table = data_filter_table
        self.data_sum_table = data_sum_table
        self.field_table = field_table
        self.name_edit_input = name_edit_input
        self.init_data_name = init_data_name
        self.current_element_key = self.stack_name
        self.group_table = group_table
        self.sum_table = sum_table
        self.decor_field_tbl = decor_field_tbl
        self.decor_grouped_data = decor_grouped_data
        self.fill_tbl_fields = fill_tbl_fields
        self.stack_column_key = 'Название заполнения'
        self.add_block(init_data, header_types, [], [], fields_data, visible_columns)
        self.fill_stack_tbl()

    def clear_stack(self):
        self.sum_table.setRowCount(0)
        self.group_table.setRowCount(0)
        if len(self.__stack) > 1:
            first_key, first_value = next(iter(self.__stack.items())) # type: str, HistoryStack.StackElement
            self.__stack.clear()
            self.name_edit_input.setText('')
            self.add_block(
                data=first_value.data,
                header_types=first_value.header_types,
                sum_elems=first_value.sum_elems,
                group_elems=first_value.group_elems,
                fields_data=first_value.fields_data,
                visible_columns=first_value.visible_columns,
                grouper=first_value.grouper,
            )

    @property
    def stack_name(self):
        return f'{self.init_data_name} #{len(self.__stack) + 1}'

    def add_block(
            self,
            data: list[dict],
            header_types: dict[str, DataTypes.BaseType],
            sum_elems: list[str],
            group_elems: list[str],
            fields_data: list[dict],
            visible_columns: list[str],
            grouper: Grouper = None,
    ):
        stack_name = self.input_for_stack_name.text()
        if stack_name.strip() == '':
            stack_name = self.stack_name
        if stack_name in self.__stack and not msgboxgYN(f'Имя: {stack_name!r} уже содержится в списке групп перезаписать'):
            return

        self.__stack[stack_name] = self.StackElement(data, header_types, sum_elems, group_elems, fields_data, grouper, visible_columns)
        self.name_edit_input.setPlaceholderText(self.stack_name)
        self.fill_stack_tbl()
        last_index = len(self.__stack) - 1
        if last_index != -1:
            self.stack_table.clearSelection()
            self.stack_table.setCurrentCell(last_index, 0)
            self.on_stack_elem_changed()
            self.current_element_key = stack_name


    def drop_block(self, key: str):
        if bool(self.__stack.pop(key, None)):
            self.fill_stack_tbl()

    def list_elements(self):
        return list(self.__stack.keys())

    @property
    def current_data(self) -> StackElement:
        return self.__stack[self.current_element_key]

    def __getitem__(self, item) -> StackElement:
        return self.__stack.get(item)

    def __iter__(self):
        return iter(self.__stack.values())

    def on_stack_elem_changed(self, *args):
        col_num = num_col_by_name_c(self.stack_table, self.stack_column_key)
        cur_row = self.stack_table.currentRow()
        if cur_row != -1 and col_num is not None:
            cur_element = self.stack_table.item(cur_row, col_num).text()
            if self.current_element_key != cur_element:
                self.current_element_key = cur_element
                stack_element = self[cur_element]
                fill_wtabl(stack_element.data, self.data_table)
                fill_summ_tbl(self, self.data_sum_table, self.data_table, hidden_scroll=True)
                fill_filtr_c(self.window, self.data_filter_table, self.data_table)
                self.fill_tbl_fields(stack_element.fields_data, stack_element.visible_columns)
                if stack_element.group_elems:
                    processed_groups = []
                    for group in stack_element.group_elems:
                        period = getattr(self.window, '_group_periods', {}).get(group, 'По полной дате')
                        fmt_pat = getattr(self.window, '_out_formats', {}).get(group, '')
                        type_alias = ''
                        try:
                            type_alias = self.window.data_parser.header_types.get(group).alias
                        except Exception:
                            pass
                        fmt_label = ''
                        if fmt_pat and hasattr(self.window, '_label_for_pattern'):
                            fmt_label = self.window._label_for_pattern(type_alias, fmt_pat)
                        processed_groups.append({'Поля': group, 'Период': period, 'Формат вывода': fmt_label})
                    fill_wtabl(processed_groups, self.group_table)
                    try:
                        col_field = num_col_by_name_c(self.group_table, 'Поля')
                        if col_field is not None:
                            for r in range(self.group_table.rowCount()):
                                f = self.group_table.item(r, col_field).text()
                                t = ''
                                try:
                                    t = self.window.data_parser.header_types.get(f).alias
                                except Exception:
                                    pass
                                if hasattr(self.window, '_ensure_group_period_widget'):
                                    self.window._ensure_group_period_widget(self.group_table, r, f, t)
                                if hasattr(self.window, '_ensure_out_format_widget'):
                                    self.window._ensure_out_format_widget(self.group_table, r, f, t)
                    except Exception:
                        pass
                else:
                    self.group_table.setRowCount(0)
                if stack_element.sum_elems:
                    processed_sum = stack_element.sum_elems
                    fill_wtabl(processed_sum, self.sum_table)
                    if self.decor_field_tbl:
                        self.decor_field_tbl(self.sum_table)
                    try:
                        col_field = num_col_by_name_c(self.sum_table, 'Поля')
                        if col_field is not None and hasattr(self.window, '_ensure_out_format_widget'):
                            for r in range(self.sum_table.rowCount()):
                                f = self.sum_table.item(r, col_field).text()
                                t = ''
                                try:
                                    t = self.window.data_parser.header_types.get(f).alias
                                except Exception:
                                    pass
                                self.window._ensure_out_format_widget(self.sum_table, r, f, t)
                    except Exception:
                        pass
                else:
                    self.sum_table.setRowCount(0)
                if isinstance(stack_element.grouper, Grouper):
                    self.decor_grouped_data(stack_element.grouper)

    def fill_stack_tbl(self):
        tbl = self.stack_table
        elements = self.list_elements()
        data = [{self.stack_column_key: elem} for elem in elements]
        fill_wtabl(data, tbl)


class Ui_Dialog(object):
    def setupUi(self, Dialog,msg):
        Dialog.setObjectName("Dialog")
        Dialog.resize(400, 300)
        self.verticalLayout = QtWidgets.QVBoxLayout(Dialog)
        self.verticalLayout.setObjectName("verticalLayout")
        self.horizontalLayout = QtWidgets.QHBoxLayout()
        self.horizontalLayout.setObjectName("horizontalLayout")
        self.label_2 = QtWidgets.QLabel(Dialog)
        font = QtGui.QFont()
        font.setPointSize(14)
        self.label_2.setFont(font)
        self.label_2.setPixmap(
            QtGui.QIcon(QtWidgets.QApplication.style().standardIcon(QtWidgets.QStyle.SP_ComputerIcon)).pixmap(24,
                                                                                                              24))
        self.label_2.setObjectName("label_2")
        self.horizontalLayout.addWidget(self.label_2)
        self.lbl_img = QtWidgets.QLabel(Dialog)
        font = QtGui.QFont()
        font.setPointSize(14)
        self.lbl_img.setFont(font)
        self.lbl_img.setObjectName("lbl_img")
        self.horizontalLayout.addWidget(self.lbl_img)
        self.verticalLayout.addLayout(self.horizontalLayout)
        self.tbl = QtWidgets.QTableWidget(Dialog)
        self.tbl.setObjectName("tbl")
        self.tbl.setColumnCount(0)
        self.tbl.setRowCount(0)
        self.verticalLayout.addWidget(self.tbl)
        self.buttonBox = QtWidgets.QDialogButtonBox(Dialog)
        self.buttonBox.setOrientation(QtCore.Qt.Horizontal)
        self.buttonBox.setStandardButtons(QtWidgets.QDialogButtonBox.Cancel | QtWidgets.QDialogButtonBox.Ok)
        self.buttonBox.setObjectName("buttonBox")
        self.verticalLayout.addWidget(self.buttonBox)

        self.retranslateUi(Dialog,msg)
        self.buttonBox.accepted.connect(Dialog.accept)  # type: ignore
        self.buttonBox.rejected.connect(Dialog.reject)  # type: ignore
        QtCore.QMetaObject.connectSlotsByName(Dialog)

    def retranslateUi(self, Dialog,msg):
        _translate = QtCore.QCoreApplication.translate
        Dialog.setWindowTitle(_translate("Dialog", "Dialog"))
        # self.label_2.setText(_translate("Dialog", "IMG"))
        self.lbl_img.setText(_translate("Dialog", msg))



class msgboxg_актуальноИлиНет(QtWidgets.QDialog):  # диалоговое окно
    def __init__(self, parent, msg):
        self.myparent = parent
        super(msgboxg_актуальноИлиНет, self).__init__()
        self.ui3 = Ui_Dialog()
        self.ui3.setupUi(self, msg)
        self.setWindowFlag(QtCore.Qt.FramelessWindowHint)
        self.setWindowModality(QtCore.Qt.ApplicationModal)
        self.setWindowTitle("Заголовок")
        self.ui3.buttonBox.accepted.connect(self.Yes)
        self.ui3.buttonBox.rejected.connect(self.No)
        # self.app_icons()
        returnValue = self.show()
        self.dragPos = QtCore.QPoint()
        load_css(self)
        load_icons(self, 24)
        return returnValue

    def closeEvent(self, event):
        print("X is clicked")
    def Yes(self):
        print('Yes')
    def No(self):
        print('No')


class LoadingBar(QtWidgets.QDialog):
    def __init__(self, stylesheets = None):
        super().__init__()
        self.setWindowTitle('Загрузка...')
        self.setFocusPolicy(QtCore.Qt.StrongFocus)
        self.ui = self
        self.progress_bar = QtWidgets.QProgressBar()
        self.progress_bar.setAlignment(QtCore.Qt.AlignCenter)
        self.setFixedSize(800, 150)

        self.label = QtWidgets.QLabel()
        self.label.setWordWrap(True)
        self.label.setFixedWidth(self.progress_bar.width())
        self.label.setFrameShape(QtWidgets.QFrame.Shape.NoFrame)
        font = self.label.font()
        font.setPointSize(12)
        font.setItalic(True)
        self.label.setFont(font)
        
        self.layout = QtWidgets.QVBoxLayout()
        self.layout.addWidget(self.progress_bar, 1, QtCore.Qt.AlignVCenter)
        self.layout.addWidget(self.label, 1, QtCore.Qt.AlignLeft | QtCore.Qt.AlignTop)
        self.layout.setContentsMargins(10, 10, 10, 10)
        self.setLayout(self.layout)
        QtWidgets.QApplication.processEvents()
        if stylesheets:
            self.setStyleSheet(stylesheets)
        self.setStyleSheet(self.styleSheet() + """
            QLabel {
                    border-width: 0px;
            }""")


class ContextMenuBuilder:
    """Простая версия без сложного управления памятью"""

    def __init__(self, parent=None):
        self.parent = parent
        self._root = parent
        self._stack = [self._root] if self._root else []
        self._has_items = False

    def add_menu(self, name: str, fnc=None):
        if not self._root:
            return self

        current_menu = self._stack[-1]

        if callable(fnc):
            # Оборачиваем функцию, чтобы временно блокировать контекстное меню
            def wrapped_fnc():
                # Получаем таблицу из меню
                table_widget = None
                widget = current_menu
                while widget:
                    if isinstance(widget, QtWidgets.QTableWidget):
                        table_widget = widget
                        break
                    widget = widget.parent()

                # Временно отключаем контекстное меню
                if table_widget:
                    table_widget.setContextMenuPolicy(QtCore.Qt.NoContextMenu)

                try:
                    # Выполняем оригинальную функцию
                    fnc()
                finally:
                    # Восстанавливаем контекстное меню через 200 мс
                    if table_widget:
                        QtCore.QTimer.singleShot(200,
                                                 lambda: table_widget.setContextMenuPolicy(QtCore.Qt.CustomContextMenu))

            act = current_menu.addAction(name)
            act.triggered.connect(wrapped_fnc)
        else:
            current_menu.addAction(name)

        self._has_items = True
        return self

    def add_submenu(self, name: str):
        if not self._root:
            return self

        current_menu = self._stack[-1]
        sub = current_menu.addMenu(f'{name}  ')
        self._stack.append(sub)
        self._has_items = True
        return self

    def end_submenu(self):
        if len(self._stack) > 1:
            self._stack.pop()
        return self

    def has_items(self):
        return self._has_items


class FontDelegate(QtWidgets.QStyledItemDelegate):
    def createEditor(self, parent, option, index):
        editor = super().createEditor(parent, option, index)

        # получаем шрифт из item
        font = index.data(QtCore.Qt.FontRole)
        if font:
            editor.setFont(font)
        return editor

class _HeaderEventFilter(QtCore.QObject):
    def __init__(self, context: TableContext, header: QtWidgets.QHeaderView):
        super().__init__()
        self.context = context
        self.header = header

    def eventFilter(self, obj, event):
        if obj is not self.header:
            return False

        if event.type() == QtCore.QEvent.ContextMenu:
            col = self.header.logicalIndexAt(event.pos())

            conf = self.context._header_events.get(col)

            if not conf:
                conf = self.context._header_events_all

            if not conf or not conf.get("context"):
                return False

            handler = conf.get("on_context")
            parent_self = conf.get("parent_self")

            if handler:
                self.context._open_header_context_menu_event(
                    event,
                    handler,
                    parent_self,
                    col
                )
                return True

        return False

class _TableEventFilter(QtCore.QObject):
    def __init__(self, context, parent=None):
        super().__init__(parent)
        self._context = context

    def eventFilter(self, obj, event):
        return self._context._handle_event(obj, event)

class Cursor():
    def __init__(self,path_objQt=None):
        self.path:str|None = None
        self.objQt = None
        self._cache: QtGui.QCursor | None = None
        if isinstance(path_objQt,str):
            full_path = os.path.join(F.path_to_caller_file_c(), 'cur', path_objQt)
            if F.existence_file_c(full_path):
                self.path = full_path
            else:
                self.objQt = QtCore.Qt.ArrowCursor
        else:
            self.objQt = path_objQt

    def get(self)-> QtGui.QCursor:
        if self._cache:
            return self._cache

        if self.path:
            pix = QtGui.QPixmap(self.path)
            if not pix.isNull():
                self._cache = QtGui.QCursor(pix)
                return self._cache

        if self.objQt:
            if isinstance(self.objQt, QtGui.QCursor):
                self._cache = self.objQt
            else:
                self._cache = QtGui.QCursor(self.objQt)
            return self._cache

        # fallback
        self._cache = QtGui.QCursor(QtCore.Qt.ArrowCursor)
        return self._cache


class Cursors():

    simple:Cursor = Cursor(QtCore.Qt.ArrowCursor)
    pointinghand:Cursor = Cursor(QtCore.Qt.PointingHandCursor)
    openhand:Cursor = Cursor(QtCore.Qt.OpenHandCursor)
    dragcopy:Cursor = Cursor(QtCore.Qt.DragCopyCursor)
    closedhand: Cursor = Cursor(QtCore.Qt.ClosedHandCursor)
    sizehorcursor: Cursor = Cursor(QtCore.Qt.SizeHorCursor)
    ibeam: Cursor = Cursor(QtCore.Qt.IBeamCursor)
    double_click: Cursor = Cursor("dbl_clc")
    right_click: Cursor = Cursor("pkm")
    double_and_context: Cursor = Cursor("dbl_and_pkm")
    print(f'Cursors imported')

class Font():
    def __init__(self,name:str):
        self.name:str = name
        self._cache = None
        self._cache_path = None
        self.load()

    def load(self):
        if self._cache:
            return self._cache

        # 1. Загружаем шрифт из файла
        pathf = F.sep().join([F.path_to_caller_file_c(False), "fonts", self.name])
        if F.existence_file_c(pathf):
            self._cache_path = pathf


    def get(self)->list[str]:
        if self._cache:
            return self._cache# ["Arial"]
        families = ["Arial"]

        if self._cache_path:
            # Загружаем шрифт из файла
            fnt_db = QtGui.QFontDatabase
            font_id = fnt_db.addApplicationFont(self._cache_path)
            if font_id == -1:
                print(f"Не удалось загрузить шрифт {self._cache_path}")
            else:
                #  Получаем имя семейства шрифтов
                families = fnt_db.applicationFontFamilies(font_id)
        #  Устанавливаем шрифт
        if not families:
            raise ValueError(f"Не удалось загрузить шрифт {self._cache_path}")
        self._cache = families
        return self._cache

class Fonts():
    fritz_quadrata_cyri_regular:Font = Font("Fritz Quadrata Cyri Regular")

    @classmethod
    def set_cust_font(cls,obj, font_o: CQT.Font = None,
                      bold: bool = True, italic: bool = False, size: int = 10,
                      letter_spacing: float | int = 0.5):
        if not font_o:
            font_o = cls.fritz_quadrata_cyri_regular
        families = font_o.get()

        if not families:
            return
        font = QtGui.QFont(families[0], size)  # семейство, размер
        font.setBold(bold)
        font.setItalic(italic)
        font.setLetterSpacing(QtGui.QFont.AbsoluteSpacing, letter_spacing)
        obj.setFont(font)


class HeaderTypeTableContext():
    def __init__(self,name:str)->None:
        self.name:str|None = None

class HeaderTypesTableContext():
    name: HeaderTypeTableContext = HeaderTypeTableContext('name')
    alias: HeaderTypeTableContext = HeaderTypeTableContext('alias')

class TableContext:

    def __new__(cls, tbl: QtWidgets.QTableWidget):
        old_ctx = getattr(tbl, "_table_context", None)

        if old_ctx is not None and not getattr(old_ctx, "_destroyed", False):
            return old_ctx

        obj = super().__new__(cls)
        tbl._table_context = obj
        return obj


    def __init__(self, tbl:QtWidgets.QTableWidget):
        # защита от повторного __init__
        if getattr(self, "_initialized", False):
            return
        if isinstance(tbl, TableContext):
            tbl = tbl.tbl

        self._initialized = True #если new вернул старый объект, Python всё равно вызовет init повторно.
        self._destroyed = False

        self.tbl:QtWidgets.QTableWidget = tbl
        self.tbl._table_context = self
        self.tbl.currentCellChanged.connect(self._on_current_cell_changed)
        self.h_header: TableHeader = TableHeader(self, QtCore.Qt.Horizontal)
        self.v_header: TableHeader = TableHeader(self, QtCore.Qt.Vertical)
        self._selected_column:int = self.tbl.currentColumn()
        self._selected_row:int = self.tbl.currentRow()
        self.fnc_oform_cur = None
        self.my_tbl_filtr: QtWidgets.QTableWidget | None = None
        self._load()

    def _load_filter_tbl(self,tbl_f:QtWidgets.QTableWidget|None=None)->bool:

        if self.my_tbl_filtr is None:
            if tbl_f is not None:
                self.my_tbl_filtr = tbl_f
                return True
            tbl_filtr_str = getCustData(self.tbl,modifier='filtr')
            if tbl_filtr_str is not None:
                self.my_tbl_filtr = restore_widget_by_path(tbl_filtr_str)
                return  True
            return False
        else:
            return True

    def __repr__(self):
        if not self.tbl:
            return "TableContext(destroyed)"

        rows = self.tbl.rowCount()
        cols = self.tbl.columnCount()
        name = self.tbl.objectName() or "unnamed"

        # События колонок
        col_events = len(getattr(self, '_column_events', {})) if hasattr(self, '_column_events') else 0

        # События заголовка
        header_events = len(getattr(self, '_header_events', {})) if hasattr(self, '_header_events') else 0
        has_all_header = hasattr(self, '_header_events_all') and self._header_events_all is not None

        # Drag & drop
        has_drdrop = hasattr(self, '_header_drdrop_conf') and self._header_drdrop_conf

        # Геометрия
        has_geom = hasattr(self, '_geometry_events') and self._geometry_events

        # Текущая позиция
        current_row = getattr(self, '_selected_row', -1)
        current_col = getattr(self, '_selected_column', -1)

        return (f"TableContext(name='{name}', size={rows}x{cols}, "
                f"current=({current_row},{current_col}), "
                f"col_events={col_events}, header_events={header_events}, "
                f"header_all={has_all_header}, drdrop={has_drdrop}, geom={has_geom})")
    def _init_events(self):
        """
        Инициализация runtime event-инфраструктуры.
        Защищено от повторного двойного install.
        """
        if hasattr(self, "_event_filter"):
            return

        # ----------------------------
        # загрузка курсора безопасно
        # ----------------------------
        def _load_cursor(path: str):
            if os.path.exists(path):
                pix = QtGui.QPixmap(path)
                if not pix.isNull():
                    return QtGui.QCursor(pix)
            return QtGui.QCursor(QtCore.Qt.ArrowCursor)

        base_path = F.path_to_caller_file_c()
        cur_dir = os.path.join(base_path, "cur")

        self.double_click_cursor = _load_cursor(os.path.join(cur_dir, "dbl_clc"))
        self.right_click_cursor = _load_cursor(os.path.join(cur_dir, "pkm"))
        self.double_and_context_cursor = _load_cursor(os.path.join(cur_dir, "dbl_and_pkm"))

        # runtime registries
        self._column_events: dict[int, dict] = {}
        self._header_events = {}
        self._header_events_all = None

        # viewport filter
        self.tbl.setMouseTracking(True)
        self._event_filter = _TableEventFilter(self, self.tbl)
        self.tbl.viewport().installEventFilter(self._event_filter)

        # header filter
        header = self.tbl.horizontalHeader()
        # Защита от повторной установки
        if not header.property('_header_event_filter_set'):
            self._header_event_filter = _HeaderEventFilter(self, header)
            header.installEventFilter(self._header_event_filter)
            header.setContextMenuPolicy(QtCore.Qt.DefaultContextMenu)
            header.setProperty('_header_event_filter_set', True)




    def _clear_column_events(self):
        """
        Очищает только динамические runtime события.
        Можно вызывать многократно перед reload().
        currentCellChanged НЕ отключается.
        """
        if getattr(self, '_clearing_in_progress', False):
            return
        self._clearing_in_progress = True
        try:
            if self.tbl is None:
                return

            try:
                header = self.tbl.horizontalHeader()
            except RuntimeError:
                return

            # --------------------------------------------------
            # dragdrop signal disconnect
            # --------------------------------------------------
            if getattr(self, "_header_drdrop_connected", False):
                try:
                    header.sectionMoved.disconnect(self._on_header_moved)
                except (TypeError, RuntimeError):
                    pass
                self._header_drdrop_connected = False

            # --------------------------------------------------
            # dragdrop config
            # --------------------------------------------------
            drdrop_conf = getattr(self, "_header_drdrop_conf", None)
            if drdrop_conf is not None:
                drdrop_conf.clear()
                del self._header_drdrop_conf

            try:
                header.setSectionsMovable(False)
            except RuntimeError:
                pass

            # --------------------------------------------------
            # dragdrop timer
            # --------------------------------------------------
            drdrop_timer = getattr(self, "_drdrop_timer", None)
            if drdrop_timer is not None:
                try:
                    if drdrop_timer.isActive():
                        drdrop_timer.stop()
                except RuntimeError:
                    pass

                try:
                    drdrop_timer.timeout.disconnect()
                except (TypeError, RuntimeError):
                    pass

                drdrop_timer.deleteLater()
                if getattr(self, "_drdrop_timer", None) is not None:
                    del self._drdrop_timer

            # --------------------------------------------------
            # geometry events
            # --------------------------------------------------
            geometry_events = getattr(self, "_geometry_events", None)
            if geometry_events is not None:
                geometry_events.clear()
                if getattr(self, "_geometry_events", None) is not None:
                    del self._geometry_events

            geometry_event_filter = getattr(self, "_geometry_event_filter", None)
            if geometry_event_filter is not None:
                try:
                    self.tbl.removeEventFilter(geometry_event_filter)
                except RuntimeError:
                    pass
                geometry_event_filter.deleteLater()
                if getattr(self, "_geometry_event_filter", None) is not None:
                    del self._geometry_event_filter

            # --------------------------------------------------
            # viewport filter
            # --------------------------------------------------
            event_filter = getattr(self, "_event_filter", None)
            if event_filter is not None:
                try:
                    QtCore.QCoreApplication.removePostedEvents(
                        event_filter,
                        QtCore.QEvent.DeferredDelete
                    )
                    self.tbl.viewport().removeEventFilter(event_filter)
                except RuntimeError:
                    pass
                event_filter.deleteLater()
                if getattr(self, "_event_filter", None) is not None:
                    del self._event_filter

            # --------------------------------------------------
            # header filter
            # --------------------------------------------------
            header_event_filter = getattr(self, "_header_event_filter", None)
            if header_event_filter is not None:
                try:
                    header.removeEventFilter(header_event_filter)
                    header.setProperty('_header_event_filter_set', False)
                except RuntimeError:
                    pass
                header_event_filter.deleteLater()
                if getattr(self, "_header_event_filter", None) is not None:
                    del self._header_event_filter

            # --------------------------------------------------
            # reset runtime registries completely
            # важно: удаляем атрибуты, а не clear()
            # чтобы lazy-init снова сработал
            # --------------------------------------------------
            if getattr(self, "_column_events", None) is not None:
                del self._column_events

            if getattr(self, "_header_events", None) is not None:
                del self._header_events

            if hasattr(self, "_header_events_all"):
                del self._header_events_all

            # --------------------------------------------------
            # reset cursors
            # --------------------------------------------------
            try:
                self.tbl.unsetCursor()
                self.tbl.viewport().unsetCursor()
            except RuntimeError:
                pass

            for attr in (
                    "double_click_cursor",
                    "right_click_cursor",
                    "double_and_context_cursor",
            ):
                if hasattr(self, attr):
                    delattr(self, attr)

            # --------------------------------------------------
            # file drop
            # --------------------------------------------------
            file_drop_conf = getattr(self, '_file_drop_conf', None)
            if file_drop_conf is not None:
                file_drop_conf.clear()
                del self._file_drop_conf
                try:
                    self.tbl.setAcceptDrops(False)
                    self.tbl.viewport().setAcceptDrops(False)
                except RuntimeError:
                    pass

        finally:
            self._clearing_in_progress = False

    def destroy(self):
        """
        Полное уничтожение TableContext.
        Вызывать при окончательном удалении объекта.
        """

        if getattr(self, "_destroyed", False):
            return

        self._destroyed = True

        # очищаем runtime события
        self._clear_column_events()

        # --------------------------------------------------
        # disconnect persistent signal
        # --------------------------------------------------
        try:
            self.tbl.currentCellChanged.disconnect(self._on_current_cell_changed)
        except (TypeError, RuntimeError):
            pass

        # --------------------------------------------------
        # cleanup references
        # --------------------------------------------------
        if getattr(self.tbl, "_table_context", None) is self:
            del self.tbl._table_context
        self.tbl = None

    def name_by_idx(self, column_index : int ) -> str|Any| None :
        for k, i in self.nf.items():
            if i == column_index:
                return k

    def text_by_idx(self, column_index : int ) -> str| None :
        for k, i in self.nft.items():
            if i == column_index:
                return k

    def text_by_name(self,name:str|Any)-> str| None :
        idx = self.nf.get(name,None)
        if idx is None:
            return
        return self.text_by_idx(idx)

    def upd_text_from_data(self,name_field:str=None,display_formatter:_TCDisplayFormatter|None = None):
        for row in self.rows():
            row.upd_text_from_data(name_field,display_formatter=display_formatter)

    def set_color_font(self,r:int,g:int,b:int,a:int = 255,col_name = ""):
        for row in self.rows():
            row.set_color_font(r, g, b,a,col_name)

    def set_color_background(self,r:int,g:int,b:int,a:int=255,col_name=None):
        for row in self.rows():
            row.set_color_background(r, g, b, a,col_name)

    def set_font_format(self, col_name, size: int = None, bold: bool = None,underline: bool = None,italic: bool = None,):
        for row in self.rows():
            row.set_font_format(size =size,bold=bold,underline=underline,italic=italic,col_name=col_name)

    def remove(self,idx:int):
        self.tbl.removeRow(idx)
        
    def move_horizontalScroll_to_clmn(self,j):
        if self.tbl:
            self.tbl.horizontalHeader().setOffsetToSectionPosition(j)
        
    def resizeHeigtToContents(self):
        table = self.tbl
        table.resizeRowsToContents()
        height = 0
        # форсируем обновление layout
        table.viewport().update()
        QtWidgets.QApplication.processEvents()

        # заголовок
        if not table.horizontalHeader().isHidden():
            height += table.horizontalHeader().height()

        # строки
        for row in range(table.rowCount()):
            height += table.rowHeight(row)

        # рамки
        height += 2 * table.frameWidth()

        # горизонтальный скролл
        h_scroll = table.horizontalScrollBar()
        if h_scroll and h_scroll.isVisible():
            height += h_scroll.height()

        table.setMinimumHeight(height)
        table.setMaximumHeight(height)

    def _load(self):
        self.nf:dict[Any, int] = nums_col_by_name_dict(self.tbl)
        self.nft:dict[str, int] = nums_col_by_name_dict(self.tbl,forced_text=True)
        self._row_count:int = self.tbl.rowCount()
        self._previous_row:int|None = None
        self._previous_column:int|None = None
        self._load_filter_tbl()





    @property
    def count(self)->int:
        return self._row_count

    def fill(self,list_data:list[dict[str,Any]],aliases:dict[str,str]=None):
        with table_updating(self.tbl):
            fill_wtabl(None,self.tbl,auto_type=False,styleSheet=MES_CSS,aliases_header=aliases,
                   dict_or_list_user_data=list_data)

    def set_selection_behavior(self,behavior:SelectionBehavior):
        self.tbl.setSelectionBehavior(eval(f'QtWidgets.QTableWidget.SelectionBehavior.{str(behavior)}'))

    def set_selection_mode(self,behavior:SelectionBehavior):
        self.tbl.setSelectionMode(eval(f'QtWidgets.QTableWidget.SelectionMode.{str(behavior)}'))

    def set_cursor(self,cur:Cursor):
        self.tbl.setCursor(cur)

    
    def set_editable(self,name:str,val:bool=True):
        for row in self.rows():
            row.set_editable(name,val)

    def _on_section_moved(self,*args):
        if self._destroyed:
            return
        mngr = TblFieldOrderMngr(self.tbl)
        mngr.save_order_fields()
        mngr.sync_visual_order_headers(self.my_tbl_filtr,self.tbl.horizontalHeader().saveState())


    def set_fields_movable(self,enable:bool=True,func_section_moved=None,tbl_f:QtWidgets.QTableWidget|None = None):
        """
        tbl_f: передать для использования до fill_filtr_c иначе, можно не передавать
        """

        if not self._load_filter_tbl(tbl_f):
            print("set_fields_movable err: Не удалось загрузить my_tbl_filtr")
            return
        def _on_section_moved_wrap(*args):
            if func_section_moved is not None:
                func_section_moved(self,*args)
            self._on_section_moved(*args)


            self.my_tbl_filtr.setSortingEnabled(False)

        self.my_tbl_filtr.horizontalHeader().setDragEnabled(False)
        self.my_tbl_filtr.horizontalHeader().setSectionsMovable(False)
        self.my_tbl_filtr.setSortingEnabled(False)
        header = self.tbl.horizontalHeader()
        header.setSectionsMovable(enable)  # разрешить перемещение
        header.setDragEnabled(enable)  # тащить мышью
        header.sectionMoved.connect(_on_section_moved_wrap)

    def connect_cell_edit(self,fnc_bool: Callable=None,add_data=None,fnc_replace_edit_data: Callable=None,fnc_on_edit_text: Callable=None):

        """
        :param fnc_bool: def fnc_edit(t:CQT.TableContext,row_o:CQT.TableRow,name_field:str,new_val:str,old_val:str,addit_data,*args)->bool:
        :param fnc_on_cell_edit: def fnc_on_cell_edit(t:CQT.TableContext,row:CQT.TableRow,name_field:str,value_new:str,value_old:str,le:CQT.QtWidgets.QLineEdit,addit_data,*args)->bool:
        """

        def fnc_bool_wrap(tbl, item:QtWidgets.QTableWidgetItem, add_data, old):
            row_o = self.get_row(item.row())
            name_field = self.name_by_idx(item.column())
            new_val = row_o.value(name_field)
            return fnc_bool(self,row_o,name_field,new_val,old,add_data)

        def fnc_on_edit_text_wrap(tbl, item:QtWidgets.QTableWidgetItem,le:QtWidgets.QLineEdit, add_data, old):
            row_o = self.get_row(item.row())
            name_field = self.name_by_idx(item.column())
            new_val = le.text()
            return fnc_on_edit_text(self,row_o,name_field,new_val,old,le,add_data)


        connect_cell_edit(self.tbl, fnc_bool_wrap if fnc_bool else None, add_data=add_data,check_old_val=True,
                          fnc_replace_edit_data=fnc_replace_edit_data,
                          fnc_on_edit_text= fnc_on_edit_text_wrap if fnc_on_edit_text else None)

    def hide_if_not_dev(self,CFG:bool|Any,forced_text:bool=False):
        is_dev = None
        try:
            if isinstance(CFG,bool):
                is_dev = CFG
            elif str(type(CFG)) == "<class 'project_cust_38.Cust_config.ConfigMeta'>":
                is_dev = CFG.user_config.is_developer
            elif F.is_module(CFG):
                is_dev = CFG.Config.user_config.is_developer

            else:
                raise ValueError(f'hide_if_not_dev Unknown config type: {type(CFG)}')

            if not is_dev:
                self.hide_startsunderscore(forced_text= forced_text)
            else:
                self.dusk_startsunderscore(forced_text=forced_text)
        except:
            self.hide_startsunderscore(forced_text=forced_text)


    def dusk_startsunderscore(self,forced_text=False):
        for ind in range(self.tbl.columnCount()):
            column = self.tbl.horizontalHeaderItem(ind)
            name = column.data(QtCore.Qt.UserRole)
            nf = self.nf
            if not name or forced_text:
                name = column.text()
                nf = self.nft
            if isinstance(name,str) and name.startswith('_'):
                for i in range(self.tbl.rowCount()):
                    set_font_color_wtab_c(self.tbl,i,nf[name],188,188,188)
                set_color_text_header_wtab_horisontal_c(self.tbl,nf[name],188,188,188)

    def hide_startsunderscore(self,forced_text=False):
        for ind in range(self.tbl.columnCount()):
            column = self.tbl.horizontalHeaderItem(ind)
            name = column.data(QtCore.Qt.UserRole)
            nf = self.nf
            if not name or forced_text:
                name = column.text()
                nf = self.nft
            if isinstance(name,str) and name.startswith('_'):
                self.tbl.setColumnHidden(nf[name],True)

    def set_vertical_scroll_visible(self, val: bool):
        """
        Управление вертикальным скроллом без потери ширины таблицы
        """
        if val:
            self.tbl.setVerticalScrollBarPolicy(QtCore.Qt.ScrollBarAsNeeded)
        else:
            self.tbl.setVerticalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOff)

    def set_horizontal_scroll_visible(self, val: bool):
        """
        Управление горизонтальным скроллом без потери высоты таблицы
        """
        if val:
            self.tbl.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarAsNeeded)
        else:
            self.tbl.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOff)

    def width(self,name:str)->int:
        return self.tbl.columnWidth(self.nf[name])

    def set_style_sheet(self,style_sheet:str):
        self.tbl.setStyleSheet(style_sheet)#

    def set_rows_height_multiply(self,val:int|float):
        for r in self.rows():

            # базовая высота строки
            base = r.heigt
            text_height = getCustData(r.tbl, modifier='font_size')
            if not text_height:
                for n in self.nf.keys():
                    text_height = r.font(n).pointSize()
                    break

            extra = (val - 1) * (text_height*1.3)

            new_height = base + extra
            r.set_height(int(F.round_up(new_height)))

    def set_rows_height(self,height:int):
        for r in self.rows():
            r.set_height(height)

    def set_width(self,name:str,width:int):
        if name in self.nf:
            self.tbl.setColumnWidth(self.nf[name],width)

    def reload(self):
        self._load() 
    
    def save_coord(self):
        self.tbl.setProperty(f'_selected_column', self._selected_column)
        self.tbl.setProperty(f'_selected_row', self._selected_row)

    
    def _on_current_cell_changed(self, current_row: int, current_column: int, previous_row: int, previous_column: int):
        if is_table_updating(self.tbl):
            return
        self._selected_column = self.tbl.currentColumn()
        self._selected_row = self.tbl.currentRow()
        self._previous_row: int | None = previous_row
        self._previous_column: int | None = previous_column
        
    def rows(self)->Iterable[TableRow]:
        for i in range(self._row_count):
            yield TableRow(self, i)

    def _load_coords(self):
        _selected_row = self.tbl.property(f'_selected_row')
        if _selected_row is not None :
            self._selected_row = _selected_row
        _selected_column = self.tbl.property(f'_selected_column')
        if _selected_column is not None : 
            self._selected_column = _selected_column

    def set_selected_cell(self,row_o:TableRow,clmn_name):
        row = row_o.i
        if clmn_name not in row_o.nf:
            return
        col = row_o.nf[clmn_name]
        item = self.tbl.item(row, col)
        if item is None:
            item = QtWidgets.QTableWidgetItem()
            self.tbl.setItem(row, col, item)
        header = self.tbl.horizontalHeader()

        self.tbl.setFocus(QtCore.Qt.OtherFocusReason)
        self.tbl.setCurrentCell(row, col)
        if self.tbl.selectionModel():
            index = self.tbl.model().index(row, col)
            self.tbl.selectionModel().setCurrentIndex(
                index,
                QtCore.QItemSelectionModel.ClearAndSelect
            )
        self.tbl.scrollTo(self.tbl.model().index(row, col), QtWidgets.QAbstractItemView.PositionAtCenter)

    def restore_selected_cell(self):
        # Двойной таймер необходим из-за множественных отложенных операций
        def safe_restore():
            if not self._destroyed and self.tbl:
                QtCore.QTimer.singleShot(0, self._restore_selected_cell)
        QtCore.QTimer.singleShot(50, safe_restore)


    def _restore_selected_cell(self):
        if self._destroyed or self.tbl is None:
            return
        self._load_coords()

        if self._selected_row is None or self._selected_column is None:
            return

        row = min(self._selected_row, self.tbl.rowCount() - 1)
        col = min(self._selected_column, self.tbl.columnCount() - 1)

        if row < 0 or col < 0:
            return

        item = self.tbl.item(row, col)
        if item is None:
            item = QtWidgets.QTableWidgetItem()
            self.tbl.setItem(row, col, item)
        header = self.tbl.horizontalHeader()

        self.tbl.setFocus(QtCore.Qt.OtherFocusReason)
        self.tbl.setCurrentCell(row, col)
        if self.tbl.selectionModel():
            index = self.tbl.model().index(row, col)
            self.tbl.selectionModel().setCurrentIndex(
                index,
                QtCore.QItemSelectionModel.ClearAndSelect
            )
        self.tbl.scrollTo(self.tbl.model().index(row, col), QtWidgets.QAbstractItemView.PositionAtCenter)


    def set_value(self,i:int,name_field:str,new_val):

        item = self.tbl.item(i,self.nf[name_field])

        old_val = item.data(QtCore.Qt.DisplayRole)

        # если раньше была строка (или пусто)
        if isinstance(old_val, str) or old_val is None:
            if new_val is None:
                item.setData(QtCore.Qt.DisplayRole, '')
            else:
                item.setData(QtCore.Qt.DisplayRole, str(new_val))
        else:
            # раньше было число или другой нестроковый тип
            if new_val is None:
                item.setData(QtCore.Qt.DisplayRole, 0)
            else:
                item.setData(QtCore.Qt.DisplayRole, new_val)
    
    def current_row(self)->TableRow:
        return TableRow(self,self.tbl.currentRow())
    
    def current_column_name(self)->Any:
        c = self.tbl.currentColumn()
        return name_col_by_num(self.tbl,c)

    def selected_rows(self)->list[TableRow]:

        idxs = set([index.row() for index in self.tbl.selectedIndexes()])
        if not idxs:
            return []
        return [self.get_row(_) for _ in idxs]


    def find_row(self,rules:dict[str,Any],first=False,by_data=False)->list[TableRow]|TableRow:
        checks = [(k, v) for k, v in rules.items() if k in self.nf]
        if not checks:
            return None if first else []

        list_res = []
        for row in self.rows():
            for k, v in checks:
                if row.value(k,get_cust_content=by_data) == v:
                    if first:
                        return row
                    list_res.append(row)
                    break

        return None if first else list_res

    def get_row(self, i)->TableRow:
        return TableRow(self, i)

    def get_selected_columns(self) -> list:
        columns = {item.column() for item in self.tbl.selectedItems()}  # множество уникальных индексов
        return [self.name_by_idx(item) for item in sorted(columns)]

    def get_selected_rows(self) -> list[TableRow]:
        rows = {item.row() for item in self.tbl.selectedItems()}
        return [TableRow(self,item) for item in sorted(rows)]


    def get_current_row(self) -> TableRow:
        return TableRow(self, self.tbl.currentRow())
    
    
    def hide(self,name:str, val:bool=True):
        h = self.tbl.horizontalHeader()
        try:
            if self.tbl.columnCount():
                if not val == self.is_hidden(name):
                    self.tbl.setColumnHidden(self.nf[name],val)
        except:
            print(f'Еrror в функции t.hide setColumnHidden {(self.nf[name],val)}')
        

    def is_hidden(self,name:str) -> bool:
        if self.tbl:
            return self.tbl.isColumnHidden(self.nf[name])
        return False
    # ----------------------------------------------------------
    # регистрация событий для заголовка
    # ----------------------------------------------------------
    def add_file_drop(
            self,
            fnc_drop,
            *,
            column_name: str | None = None,
            parent_self=None,
    ):
        """
        Регистрирует drag-and-drop файлов на ячейки таблицы.

        :param fnc_drop: def handler(t: TableContext, row: int, col: int, file_path: str)
                         или с parent_self: handler(t, row, col, file_path, parent_self)
        :param column_name: если задан — дроп принимается только в эту колонку
        :param parent_self: передаётся последним аргументом в handler
        пример использования:
        def on_file_dropped(t: TableContext, row: int, col: int, file_path: str):
            t.tbl.item(row, col).setText(file_path)   # или что нужно

        t = TableContext(my_table)
        t.add_file_drop(on_file_dropped, column_name="Путь к файлу")

        """
        if not hasattr(self, '_column_events'):
            self._init_events()
        if column_name not in self.nf:
            return
        col = self.nf[column_name] if column_name is not None else None

        # инициализируем список если нет
        if not hasattr(self, '_file_drop_conf'):
            self._file_drop_conf = []

        self._file_drop_conf.append({
            'handler': fnc_drop,
            'parent_self': parent_self,
            'column': col,
        })

        self.tbl.setAcceptDrops(True)
        self.tbl.viewport().setAcceptDrops(True)


    def add_header_events(
            self,
            on_context_menu,
            *,
            column_name: str | None = None,
            parent_self=None,
    ):
        """

        :param on_context_menu: fncContextMenuHeader(t:CQT.TableContext,i:int,j:int,menu_builder:CQT.ContextMenuBuilder)
        :param column_name:
        :param parent_self:
        :return:
        """

        if not hasattr(self, '_header_events'):
            self._init_events()

        conf = {
            "context": on_context_menu is not None,
            "on_context": on_context_menu,
            "parent_self": parent_self
        }

        # если не указана колонка
        if column_name is None:
            self._header_events_all = conf
            return

        col = self.nf[column_name]
        self._header_events[col] = conf

    # ----------------------------------------------------------
    # регистрация событий для колонки
    # ----------------------------------------------------------
    def add_column_events(
            self,
            column_name: str,
            *,
            
            on_double_click=None,
            on_context_menu=None,
            parent_self=None,
            oform_ui:bool=False,
            fnc_oform_cur=None
    ):
        """

        :param column_name:
        :param double_click:
        :param context_menu:
        :param on_double_click: def tbl_cellDoubleClicked(t:CQT.TableContext,i:int,clmn_name:str):
        :param on_context_menu: fncContextMenu(self: mywindow, tbl: QtWidgets.QTableWidget, row: int, col: int,
                                                                    menu_builder: CQT.ContextMenuBuilder):
                                    menu_builder.add_submenu(f"{emoji.symbol} График")
                                    menu_builder.add_menu(f'{emoji.symbol} По персоналу', fnc)
        :return:
        """
        double_click: bool = False
        context_menu: bool = False
        if on_context_menu is not None:
            context_menu = True
        if on_double_click is not None:
            double_click = True
        if column_name not in self.nf:
            return
        col = self.nf[column_name]
        if not hasattr(self,'_column_events'):
            self._init_events()
        self._column_events[col] = {
            "double": double_click,
            "context": context_menu,
            "on_double": on_double_click,
            "on_context": on_context_menu,
            'parent_self':parent_self
        }
        if oform_ui:
            if on_double_click is not None:
                self.set_color_font(*(0, 0, 153), col_name=column_name)
                self.set_font_format(column_name, underline=True)
        self.fnc_oform_cur = fnc_oform_cur
    # ----------------------------------------------------------
    # event filter header
    # ----------------------------------------------------------
    def _open_header_context_menu_event(
            self,
            event: QtGui.QContextMenuEvent,
            handler,
            parent_self,
            col: int
    ):
        if not hasattr(self.tbl, "_context_menu_enabled"):
            self.tbl._context_menu_enabled = True

        if not self.tbl._context_menu_enabled:
            return

        menu = QtWidgets.QMenu(self.tbl)
        menu.setAttribute(QtCore.Qt.WA_DeleteOnClose)

        builder = ContextMenuBuilder(menu)

        handler(
            parent_self if parent_self else self,
            self.tbl,
            col,
            builder
        )

        if builder.has_items():
            self.tbl._context_menu_enabled = False

            def on_menu_destroyed():
                QtCore.QTimer.singleShot(
                    300,
                    lambda: setattr(self.tbl, "_context_menu_enabled", True) if self.tbl else None
                )

            menu.destroyed.connect(on_menu_destroyed)
            menu.exec_(event.globalPos())
        else:
            menu.deleteLater()
    # ----------------------------------------------------------
    # event filter
    # ----------------------------------------------------------
    def _open_context_menu_event(
            self,
            event: QtGui.QContextMenuEvent,
            handler,
            parent_self,
    ):
        # флаг защиты
        if not hasattr(self.tbl, "_context_menu_enabled"):
            self.tbl._context_menu_enabled = True

        if not self.tbl._context_menu_enabled:
            return

        # получаем элемент под курсором
        item = self.tbl.itemAt(event.pos())
        if not item:
            return

        row = item.row()
        col = item.column()

        # создаём меню
        menu = QtWidgets.QMenu(self.tbl)
        menu.setAttribute(QtCore.Qt.WA_DeleteOnClose)

        builder = ContextMenuBuilder(menu)

        # вызываем зарегистрированный обработчик
        if parent_self:
            handler(
                self,
                row,
                col,
                builder,
                parent_self
            )
        else:
            handler(
                self,
                row,
                col,
                builder
            )

        if builder.has_items():
            # блокируем повторный вызов
            self.tbl._context_menu_enabled = False
            tbl = self.tbl # 18.06.2026 в замыкание
            def on_menu_destroyed():
                QtCore.QTimer.singleShot(
                    300,
                    lambda: setattr(tbl, "_context_menu_enabled", True)
                )

            menu.destroyed.connect(on_menu_destroyed)

            # показываем меню
            menu.exec_(event.globalPos())
        else:
            menu.deleteLater()

    def _handle_event(self, obj, event):
        def update_cursor(self):
            fl_drdr = F.boolm(self.tbl.property('_drdr'))
            if fl_drdr:
                self.tbl.setCursor(Cursors.openhand.objQt)
            else:
                self.tbl.unsetCursor()

        try:
            viewport = self.tbl.viewport()
        except:
            return False
        if obj is not viewport:
            return False

        if event.type() == QtCore.QEvent.MouseMove:
            index = self.tbl.indexAt(event.pos())
            if not index.isValid():
                update_cursor(self)

                return False

            col = index.column()
            row_i = index.row()
            conf = self._column_events.get(col)

            confs = getattr(self, '_file_drop_conf', None)
            if confs:
                for fc in confs:
                    target_col = fc.get('column')
                    if target_col is None or target_col == col:
                        self.tbl.setCursor(Cursors.dragcopy.objQt)
                        item = self.tbl.cellWidget(index.row(),index.column())
                        if item:
                            if isinstance(item,QtWidgets.QWidget):
                                item.setCursor(Cursors.dragcopy.objQt)
                                item.setStyleSheet("border: 1px dashed gray;")
                        return False

            if not conf:
                update_cursor(self)
                return False
            fl_use_cur = True
            if self.fnc_oform_cur:
                fl_use_cur = self.fnc_oform_cur(self,row_i,col)
            if conf["double"] and conf["context"] and fl_use_cur:
                self.tbl.setCursor(self.double_and_context_cursor)
            elif conf["double"] and fl_use_cur:
                self.tbl.setCursor(self.double_click_cursor)
            elif conf["context"] and fl_use_cur:
                self.tbl.setCursor(self.right_click_cursor)
            else:
                update_cursor(self)

            return False

        elif event.type() == QtCore.QEvent.Leave:
            update_cursor(self)
            return False

        elif event.type() == QtCore.QEvent.MouseButtonDblClick:
            index = self.tbl.indexAt(event.pos())
            if index.isValid():
                conf = self._column_events.get(index.column())
                if conf and conf["double"]:
                    parent_self = conf['parent_self']
                    handler = conf.get("on_double")
                    if handler:
                        if parent_self:
                            handler(self, index.row(), name_col_by_num(self.tbl,index.column()),parent_self)
                        else:
                            handler(self, index.row(), name_col_by_num(self.tbl,index.column()))
                    return True
            return False

        elif event.type() == QtCore.QEvent.ContextMenu:
            index = self.tbl.indexAt(event.pos())
            if index.isValid():
                conf = self._column_events.get(index.column())
                if conf and conf["context"]:
                    parent_self = conf['parent_self']
                    handler = conf.get("on_context")
                    if handler:
                        self._open_context_menu_event(
                            event,
                            handler,
                            parent_self
                        )
                    return True
            return False


        elif event.type() == QtCore.QEvent.DragEnter:

            confs = getattr(self, '_file_drop_conf', None)

            if confs and event.mimeData().hasUrls():
                event.acceptProposedAction()

                return True

            return False


        elif event.type() == QtCore.QEvent.DragMove:

            confs = getattr(self, '_file_drop_conf', None)

            if confs and event.mimeData().hasUrls():

                index = self.tbl.indexAt(event.pos())

                # принимаем если хоть один conf подходит под колонку

                for conf in confs:

                    target_col = conf.get('column')

                    if index.isValid() and (target_col is None or index.column() == target_col):
                        event.acceptProposedAction()

                        return True

                event.ignore()

                return True

            return False


        elif event.type() == QtCore.QEvent.Drop:

            confs = getattr(self, '_file_drop_conf', None)

            if confs and event.mimeData().hasUrls():

                index = self.tbl.indexAt(event.pos())

                if not index.isValid():
                    event.ignore()

                    return True

                # ищем подходящий conf для этой колонки

                matched = None

                for conf in confs:

                    target_col = conf.get('column')

                    if target_col is None or index.column() == target_col:
                        matched = conf

                        break

                if matched is None:
                    event.ignore()

                    return True

                for url in event.mimeData().urls():

                    file_path = url.toLocalFile()

                    if not file_path:
                        continue

                    handler = matched['handler']

                    parent_self = matched['parent_self']

                    if parent_self:

                        handler(self, index.row(), index.column(), file_path, parent_self)

                    else:

                        handler(self, index.row(), index.column(), file_path)

                event.acceptProposedAction()

                return True

        return False

    # ----------------------------------------------------------
    # регистрация событий на изменение ячеек таблицы
    # ----------------------------------------------------------
    def add_cell_edit_events(self,fnc_adjust,add_data=None):
        """
        :param fnc_adjust: def fnc_adjust(t:CQT.TableContext,name_field:str,row:CQT.TableRow,new_val,old_val,add_data=None)->bool:
        :param add_data: any
        :return:
        """

        def fnc_bool(tbl:QtWidgets.QTableWidget,item:QtWidgets.QTableWidgetItem ,add_data=None,old_val=None)->bool:
            name_field = self.name_by_idx(item.column())
            new_row = self.get_row(item.row())
            new_val = new_row.value(name_field)
            return fnc_adjust(self,name_field,new_row,new_val,old_val,add_data)

        connect_cell_edit(self.tbl,fnc_bool=fnc_bool,add_data=add_data,check_old_val=True)
    # ----------------------------------------------------------
    # регистрация событий на изменение размера таблицы
    # ----------------------------------------------------------
    def add_geometry_events(
            self,
            on_resize=None,
            on_width_change=None,
            on_height_change=None,
    ):
        """
        Позволяет привязать обработчики к изменению размеров таблицы.

        :param on_resize: вызывается при любом изменении геометрии таблицы (QResizeEvent)
                          def on_resize(context: TableContext, width:int, height:int)
        :param on_width_change: вызывается только при изменении ширины
                          def on_width_change(context: TableContext, new_width:int)
        :param on_height_change: вызывается только при изменении высоты
                          def on_height_change(context: TableContext, new_height:int)
        """
        if not hasattr(self, '_geometry_events'):
            self._geometry_events = {
                "on_resize": None,
                "on_width_change": None,
                "on_height_change": None,
                "_last_size": self.tbl.size()
            }

        self._geometry_events["on_resize"] = on_resize
        self._geometry_events["on_width_change"] = on_width_change
        self._geometry_events["on_height_change"] = on_height_change

        # Устанавливаем фильтр событий, если ещё не установлен
        if not hasattr(self, '_geometry_event_filter'):
            class _GeomEventFilter(QtCore.QObject):
                def __init__(self, context: TableContext):
                    super().__init__()
                    self.context = context

                def eventFilter(self, obj, event):
                    if event.type() == QtCore.QEvent.Resize:
                        old_size = self.context._geometry_events.get("_last_size", QtCore.QSize(0, 0))
                        new_size = event.size()
                        self.context._geometry_events["_last_size"] = new_size

                        w_changed = new_size.width() != old_size.width()
                        h_changed = new_size.height() != old_size.height()

                        if self.context._geometry_events["on_resize"]:
                            self.context._geometry_events["on_resize"](self.context, new_size.width(),
                                                                       new_size.height())
                        if w_changed and self.context._geometry_events["on_width_change"]:
                            self.context._geometry_events["on_width_change"](self.context, new_size.width())
                        if h_changed and self.context._geometry_events["on_height_change"]:
                            self.context._geometry_events["on_height_change"](self.context, new_size.height())
                    return False

            self._geometry_event_filter = _GeomEventFilter(self)
            self.tbl.installEventFilter(self._geometry_event_filter)

    # ----------------------------------------------------------
    # drag колонок
    # ----------------------------------------------------------

    def _emit_header_drdrop(self):
        if self._destroyed or self.tbl is None:
            return
        conf = self._header_drdrop_conf
        handler = conf.get('handler')
        parent_self = conf.get('parent_self')

        header = self.tbl.horizontalHeader()
        col_count = self.tbl.columnCount()

        new_nf = {}

        # visualIndex → порядок слева направо
        for visual_index in range(col_count):
            logical_index = header.logicalIndex(visual_index)
            name = name_col_by_num(self.tbl, logical_index)
            new_nf[name] = visual_index

        if handler:
            if parent_self:
                handler(
                    self,
                    new_nf,
                    parent_self
                )
            else:
                handler(
                    self,
                    new_nf
                )


    #Обработчик перемещения
    def _on_header_moved(self, logical, old_visual, new_visual):
        if not hasattr(self, '_header_drdrop_conf'):
            return

        # анти-спам (важно)
        if hasattr(self, '_drdrop_timer') and self._drdrop_timer.isActive():
            self._drdrop_timer.stop()

        self._drdrop_timer = QtCore.QTimer()
        self._drdrop_timer.setSingleShot(True)
        self._drdrop_timer.timeout.connect(self._emit_header_drdrop)
        self._drdrop_timer.start(50)

    #добавление drag& drop
    def add_header_drdrop(
            self,
            fnc_drdrop,
            parent_self=None
    ):
        header = self.tbl.horizontalHeader()
        header.setSectionsMovable(True)

        if not hasattr(self, '_header_drdrop_conf'):
            self._header_drdrop_conf = {}

        self._header_drdrop_conf = {
            'handler': fnc_drdrop,
            'parent_self': parent_self
        }

        if not hasattr(self, '_header_drdrop_connected'):
            header.sectionMoved.connect(self._on_header_moved)
            self._header_drdrop_connected = True

    def sync_horizontal_scroll(self, sub_t: TableContext):
        sync_horizontal_scroll(self.tbl, sub_t.tbl)

    def sync_vertical_scroll(self, sub_t: TableContext):
        sync_vertical_scroll(self.tbl, sub_t.tbl)

    class AlignsText(F.Registry[AlignText]):
        left = AlignText('left', QtCore.Qt.AlignLeft | QtCore.Qt.AlignVCenter)
        right = AlignText('left', QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
        center = AlignText('left', QtCore.Qt.AlignCenter | QtCore.Qt.AlignVCenter)


    def set_text_align(self,name_field:str,align:AlignText=AlignsText.left):
        for row in self.rows():
            item = row.item(name_field)
            if item is not None:
                item.setTextAlignment(align.value)


class CustUserRoles():
    table = 1


class TCComboBoxItem:
    def __init__(self,data_val,text_val:str='',tooltip_val:str=''):
        self.data = data_val
        self.text = text_val
        self.tooltip = tooltip_val

class TCComboBoxData:
    def __init__(self,first_void=False):
        self._list_itmes:list[TCComboBoxItem] = []
        self.first_void:bool = first_void
        if self.first_void:
            self._list_itmes.append(TCComboBoxItem(None,'','Не выбрано'))
        self.current_item_idx = 0

    def set_current_item(self,idx:int|None=None):
        if idx is None:
            idx = len(self._list_itmes)-1
        self.current_item_idx = idx

    def get_current_item(self):
        return self._list_itmes[self.current_item_idx].data

    def add_item(self,data_val,text_val:str='',tooltip_val:str='',current:bool = False):
        self._list_itmes.append(TCComboBoxItem(data_val,text_val,tooltip_val))
        if current:
            self.set_current_item()

    def get_list_text(self)->list[str]:
        return [x.text for x in self._list_itmes]

    def get_list_data(self)->list:
        return [x.data for x in self._list_itmes]

    def get_list_tooltips(self)->list:
        return [x.tooltip for x in self._list_itmes]

class _TCDisplayFormatter():



    def __init__(self):
        self.DICT_BY_NAME: dict[str, str] = {}
        self.DICT_BY_TYPE: dict[type, str] = {}

        self.DICT_FORMAT_BY_NAME: dict[str, str] = {}
        self.DICT_OFORM_BY_TYPE: dict[type, str] = {}

        self.DICT_BY_TYPE[bool] = self.bool_ui
        self.DICT_BY_TYPE[type(None)] = self.none_ui
        self.DICT_BY_TYPE[datetime] = self.datetime_ui

    def __repr__(self) -> str:
        return (
            f"{type(self).__name__}("
            f"DICT_BY_TYPE={len(self.DICT_BY_TYPE)}, "
            f"DICT_BY_NAME={len(self.DICT_BY_NAME)}, "
            f"DICT_OFORM_BY_TYPE={len(self.DICT_OFORM_BY_TYPE)}, "
            f"DICT_FORMAT_BY_NAME={len(self.DICT_FORMAT_BY_NAME)})"
        )
    def __________________BASE_FUNCS______________________________________(self):pass

    def bool_ui(self, val:bool,row:TableRow,*args)->str:
        if val:
            return CEMOJ.СтатусыПроизводства.success_tin.symbol
        return ""

    def none_ui(self, val,row:TableRow,*args)->str:
        return ''

    def datetime_ui(self,dt:datetime.datetime,row:TableRow,*args)->str:
        return F.datetostr(dt,"%Y-%m-%d")

    def ______________________________________________________________________________(self):pass

    def get_fnc_text_output(self,name_field:str,val:Any)->Callable|None:
        if name_field in self.DICT_BY_NAME:
            return self.DICT_BY_NAME[name_field]
        if type(val) in self.DICT_BY_TYPE:
            return self.DICT_BY_TYPE[type(val)]
        return lambda x,*args:str(x)#fallback

    def get_fnc_format_output(self,name_field:str,val:Any)->Callable|None:
        if name_field in self.DICT_FORMAT_BY_NAME:
            return self.DICT_FORMAT_BY_NAME[name_field]
        if type(val) in self.DICT_OFORM_BY_TYPE:
            return self.DICT_OFORM_BY_TYPE[type(val)]
        def dummy(*args,**kwargs):
            return
        return dummy#fallback

    def add_type_text_output(self,type:type,fnc:Callable):
        self.DICT_BY_TYPE[type] = fnc

    def add_name_text_output(self,name:str,fnc:Callable):
        self.DICT_BY_NAME[name] = fnc

    def add_type_format(self,type:type,fnc:Callable):
        self.DICT_OFORM_BY_TYPE[type] = fnc

    def add_name_format(self,name:str,fnc:Callable):
        self.DICT_FORMAT_BY_NAME[name] = fnc

class TableConnectMngr():#миксин-обёртка:
    def __init__(self,*args, **kwargs):
        super().__init__(*args, **kwargs)

        self.connect_manager_o = _ConnectTblMngr()
        self.connect_manager_o.parent = self
        self.connect_manager_o.calc_aliases()
        self._conn_adjust()
        #self.connect_manager_o._display_formatter

    def template_transpose_adjust(self,data:list[dict],aliases:dict[str,str])->list[dict]:
        return data, aliases

    def template_adjust(self,data:list[dict])->list[dict]:
        return data

    def _conn_adjust(self):
        if not self.connect_manager_o.is_object_space:
            self.connect_manager_o.template_mngr.fnc_adjust = self.template_adjust
            self.connect_manager_o.template_mngr.fnc_transpose_adjust = self.template_transpose_adjust

class _ConnectTblMngr():# менеджер подключения таблицы:



    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.template_mngr = F._SimpTemplate(self)
        self._display_formatter = _TCDisplayFormatter()
        self.parent:F._SimpMeta|F.ObjectSpace = None
        self._t: TableContext | None = None
        self._t_path = None

    @property
    def is_object_space(self)->bool|None:
        if getattr(self, 'parent',None) is not None:
            return self.parent.is_object_space

    @property
    def formatter_o(self):
        if hasattr(self, '_display_formatter'):
            return self._display_formatter
        return None

    def calc_aliases(self):
        if getattr(self, 'parent',None) is not None:
            if self.parent.is_object_space:
                self.template_mngr.dict_aliases = self.parent.obj_cls.ALIASES()
            else:
                self.template_mngr.dict_aliases = self.parent.ALIASES()
    @property
    def uid_name(self)->None|str:
        if getattr(self, 'parent',None) is not None:
            return self.parent.uid_name

    def register_ui_text(self,fnc:Callable[[Any],str],name_field:str|None,type_var:type|None=None):
        if type_var is None and name_field is None:
            raise Exception('Не указан тип или имя поля')
        if type_var is not None:
            self._display_formatter.add_type_text_output(type_var,fnc)
        if name_field is not None:
            self._display_formatter.add_name_text_output(name_field,fnc)

    def register_ui_format(self,fnc:Callable,name_field:str|None,type_var:type|None=None):
        if type_var is None and name_field is None:
            raise Exception('Не указан тип или имя поля')
        if type_var is not None:
            self._display_formatter.add_type_format(type_var,fnc)
        if name_field is not None:
            self._display_formatter.add_name_format(name_field,fnc)


    def _get_dict_elems(self)->None|dict[str|int,F.ObjectSpace,F._SimpMeta]:
        if getattr(self, 'parent',None) is not None:
            if hasattr(self.parent, '_dict_elems') and self.parent._dict_elems:
                return self.parent._dict_elems

    def connect_tbl(self, t: TableContext):
        self._t = t
        self._t_path = dumps_widget_path(t.tbl)
        if not self.is_object_space:
            self.parent.subscribe(self.on_row_changed)

    def reconnect_tbl(self):
        _ConnectTblMngr._resstruct_all_tbl_connects(self.parent)

    def disconnect_tbl(self):
        _ConnectTblMngr._destruct_all_tbl_connects(self.parent)

    @property
    def is_connected_tbl(self) -> bool:
        return self._t is not None

    @staticmethod
    def _resstruct_all_tbl_connects(root:object):
        def restore_attrs(objects: dict[int, object], attr_path: str = "_t_path", attr_t: str = "_t") -> None:
            """Второй проход: чистит атрибут у всех собранных объектов."""
            for obj in objects.values():
                if not hasattr(obj, attr_path):
                    continue
                try:
                    path = getattr(obj, attr_path)
                    widget = restore_widget_by_path(path)
                    if widget and isinstance(widget, QTableWidget):

                        object.__setattr__(obj, attr_t, TableContext(widget))
                except (AttributeError, TypeError):
                    try:
                        setattr(obj, attr_t, None)
                    except (AttributeError, TypeError):
                        pass

        objects = _ConnectTblMngr._collect_all_tbl_connects(root)
        restore_attrs(objects)

    @staticmethod
    def _destruct_all_tbl_connects(root:object):
        def clear_attrs(objects: dict[int, object], attr: str = "_t") -> None:
            """Второй проход: чистит атрибут у всех собранных объектов."""
            for obj in objects.values():

                if not _qobject_alive(obj):
                    continue
                if not hasattr(obj, attr):
                    continue
                try:
                    object.__setattr__(obj, attr, None)
                except (AttributeError, TypeError):
                    try:
                        setattr(obj, attr, None)
                    except (AttributeError, TypeError):
                        pass

        objects = _ConnectTblMngr._collect_all_tbl_connects(root)
        clear_attrs(objects)

    @staticmethod
    def _collect_all_tbl_connects(root:object):
        _SIMPLE: tuple[type, ...] = (str, bytes, int, float, bool, complex, type(None))

        def collect_objects(root: object) -> dict[int, object]:
            """Собирает все достижимые объекты (не простейшие) в id -> obj."""
            seen: dict[int, object] = {}

            def walk(value: object) -> None:
                if isinstance(value, _SIMPLE):
                    return
                oid = id(value)
                if oid in seen:
                    return
                seen[oid] = value
                for child in _children(value):
                    walk(child)

            walk(root)
            return seen

        def _children(obj: object) -> Iterable[object]:
            if isinstance(obj, dict):
                for k, v in obj.items():
                    yield k
                    yield v
                return
            if isinstance(obj, (list, tuple, set, frozenset)):
                yield from obj
                return
            # __dict__
            d = getattr(obj, "__dict__", None)
            if isinstance(d, dict):
                yield from d.values()
            # __slots__ по MRO
            for cls in type(obj).__mro__:
                slots = getattr(cls, "__slots__", None)
                if not slots:
                    continue
                if isinstance(slots, str):
                    slots = (slots,)
                for name in slots:
                    if name in ("__dict__", "__weakref__"):
                        continue
                    try:
                        yield getattr(obj, name)
                    except AttributeError:
                        continue

        return collect_objects(root)


    def _______TBL____________(self):
        pass

    def _data_for_filling(self)->tuple[list,dict]:

        if self.is_object_space:
            dict_elems = self._get_dict_elems()
            if dict_elems:
                data = [elem.connect_manager_o.template_mngr._template()  for elem in dict_elems.values()]
                return data, self.template_mngr.dict_aliases
            return [], self.template_mngr.dict_aliases
        else:
            return self.template_mngr._template_transpose()

    def _update_text_tbl(self):
        if self.is_object_space:
            dict_elems = self._get_dict_elems()
            for elem in dict_elems.values():
                row = self.get_table_row(elem.uid)
                if row:
                    row.upd_text_from_data(display_formatter=elem.connect_manager_o._display_formatter)
        else:
            self._t.upd_text_from_data(display_formatter=self._display_formatter)

    def fill_tbl(self):
        if not self.is_connected_tbl:
            raise ValueError(f'self._t is not connected')
        tbl = self._t.tbl
        self._t.fill(*self._data_for_filling())
        self._t.tbl = tbl
        self._t.reload()
        self._update_text_tbl()



    def dialog_tbl(self,app_self, msg:str='',func_oform_tbl_t=None,styleSheet=MES_CSS,selection_from_tbl=False,
                   SelectionMode:SelectionModes|None= SelectionModes.SingleSelection,
                   selectionBehavior:SelectionBehaviors|None= SelectionBehaviors.SelectItems,
                   fnc_check_select=None,addit_attr_check_select=None, fnc_post_processing=None,
                   btn0_name="✔ Ввод", btn1_name="❌ Отмена", *args,
                      disable_btn0=False,disable_btn1=False,load_summ=False,show_filtr=True,WindowTitle='Выбор варианта',
                      style_icon='SP_MessageBoxInformation',
                      print_hat=True,
                      func_oform_filtr=None,load_links=False, conn_func_label_link=None,
                      sortingEnabled=False,yesNoMode=False,
                      save_column_sort_hh: bool = False,
                      showFullScreen=False,
                      showMaximized=False,fnc_drag_drop=None,property_in_rez=False,max_width_clms=200,fnc_dbl_clck=None,
                      fnc_currentItemChanged=None,auto_type=False,
                      page_manager:PageManager=None,
                      decorate_dialog: typing.Callable[["Dialog_tbl"], None] = None,
                      floating_btn_mngr:FloatingButtonManager=None,):

        dict_or_list_user_data , aliases_header = self._data_for_filling()

        not_standart_close = True if fnc_check_select else False

        def func_oform_tbl(tbl):
            t = TableContext(tbl)
            self.connect_tbl(t)
            self._update_text_tbl()
            if func_oform_tbl_t:
                func_oform_tbl_t(t)


        rez =msgboxg_get_table(app_self,msg,None,btn0_name=btn0_name,btn1_name=btn1_name,
                               func_validate = None,disable_btn0=disable_btn0,disable_btn1=disable_btn1,
                               load_summ=load_summ,show_filtr=show_filtr,WindowTitle=WindowTitle,style_icon=style_icon,
                               func_oform_tbl=func_oform_tbl,
                               use_first_row_as_header=True,
                               print_hat=print_hat,
                                func_btn0 = fnc_check_select,
                                selection_from_tbl = selection_from_tbl,
                                ExtendedSelection = None,
                                selectRows = None,
                                func_oform_filtr = func_oform_filtr,
                                load_links = load_links,
                                conn_func_label_link = conn_func_label_link,
                                styleSheet = styleSheet,
                                parent_self = addit_attr_check_select,
                                sortingEnabled = sortingEnabled,
                                yesNoMode = yesNoMode,
                                not_standart_close = not_standart_close,
                                save_column_sort_hh = save_column_sort_hh,
                                aliases_header = aliases_header,
                                SelectionMode = SelectionMode,
                                showFullScreen = showFullScreen,
                                showMaximized = showMaximized,
                                fnc_drag_drop = fnc_drag_drop,
                                property_in_rez = property_in_rez,
                                max_width_clms = max_width_clms,
                                fnc_dbl_clck = fnc_dbl_clck,
                                fnc_currentItemChanged = fnc_currentItemChanged,
                                auto_type = auto_type,
                                dict_or_list_user_data = dict_or_list_user_data,
                                func_validate_t = fnc_post_processing,
                                page_manager = page_manager,
                                decorate_dialog = decorate_dialog,
                                floating_btn_mngr = floating_btn_mngr,
                                selectionBehavior = selectionBehavior,
                               )


        return rez
        pass

    def on_row_changed(self, elem: TS, name_field: str):
        if self.is_object_space:
            row_o = self.get_table_row(elem.uid)
        else:
            row_o = self.get_table_row(name_field)
        if row_o is None:
            return
        tbl_field = name_field if self.is_object_space else self.template_mngr.TRANSPONE_VALUE_NAME
        row_o.set_data(tbl_field, getattr(elem, name_field, None), display_formatter=elem.connect_manager_o._display_formatter)


    def get_table_row(self,uid_or_name:str|int)->TableRow|None:
        if not self.is_connected_tbl:
            return
        if self.uid_name is None:
            return
        if self.is_object_space:
            return self._t.find_row({self.uid_name:uid_or_name},True,True)
        else:
            return self._t.find_row({self.template_mngr.TRANSPONE_NAME: uid_or_name}, True, True)

class TableRow:
    UserRole = CustUserRoles.table
    def __init__(self, ctx: TableContext, row_index: int):
        self.ctx:TableContext = ctx
        self.tbl:QtWidgets.QTableWidget = ctx.tbl
        self.nf:dict[object,int] = ctx.nf
        self.nft:dict[str,int] = ctx.nft
        self.i:int = row_index

    @property
    def v_header(self, num:int=1)->str:
        v_item =self.tbl.verticalHeaderItem(self.i)
        data = getCustData(v_item, modifier=100 + num)
        if data is not None:
            return data
        return self.tbl.verticalHeaderItem(self.i).text()

    @property
    def heigt(self)->int:
        return self.tbl.rowHeight(self.i)

    @property
    def count(self)->int:
        return self.tbl.columnCount()


    def __repr__(self):
        
        values = {name: self.value(name) for name in self.nf}
        return f"<TableRow {self.row_number}: {values}>"

    def __str__(self):
        
        first_cols = list(self.nf.keys())[:3]  
        vals = [f"{col}={self.value(col)}" for col in first_cols]
        return f"Row {self.row_number}: " + ", ".join(vals)

    def gen_instance(self,cls:F._SimpMeta)->cls:
        return cls._from_dict(self.get_dict_vals(False))

    @property
    def no_selection(self)->bool:
        return self.i == -1

    def to_dict(self,aliases=False)->dict:
       return self.get_dict_vals(aliases=aliases)

    def get_dict_vals(self,aliases=True)->dict:
        if not aliases:
            return {k: self.value(k) for k in self.nf.keys()}
        else:
            rez = dict()
            list_dh_alias = list(self.ctx.nft.keys())
            list_dh = list(self.nf.keys())
            for i, k in enumerate(list_dh):
                alias = list_dh_alias[i]
                rez[alias] = self.value(k)
            return rez


    def get_list_dict_vals(self,name_key:str='Параметр',name_val:str='Значение',aliases=True)->list(dict):
        dict = self.get_dict_vals(aliases=aliases)
        return [{name_key:k,name_val:v} for k,v in dict.items()]


    def set_current(self,name:str)->bool:
        item = self.item(name)
        if item:
            self.tbl.setCurrentCell(self.i, self.nf[name])
            self.tbl.selectRow(self.i)
            return True
        return False

    def is_selected(self)->bool:
        selected_rows = self.tbl.selectionModel().selectedRows()
        return any(index.row() == self.i for index in selected_rows)

    def is_hidden(self)->bool:
        return self.tbl.isRowHidden(self.i)

    def add_combobox(self,name_field:str,data:TCComboBoxData,fnc_select_cmb,addit_data=None):
        """

        :param name_field:
        :param data:
        :param fnc_select_cmb:  def fnc_select_cmb(row_o:CQT.TableRow,name_field:str,tc_item:CQT.TCComboBoxItem,addit_data,*args):
        :param addit_data:
        :return:
        """
        def fnc_wrap(tc_item, i,j,addit_data):
            name_field = self.ctx.name_by_idx(j)
            fnc_select_cmb(self,name_field,tc_item,addit_data)

        cmb =add_combobox('',
                     self.tbl,
                     self.i,
                     self.nf[name_field],
                     data.get_list_text(),
                     data.first_void,
                     fnc_wrap,
                     False,
                     None,
                     data.get_list_tooltips(),
                     data._list_itmes,
                     True,
                     None,
                     addit_data,
                     True)

        cmb.blockSignals(True)
        cmb.setCurrentIndex(data.current_item_idx)
        cmb.blockSignals(False)


    def add_check_box(self,name_field:str, val=False, conn_func_checked_row_col='',  text:str= '', addit_data=None, enabled=True,
                  trisate=False,
                  **kwargs):
        """

        :param name_field:
        :param val:
        :param conn_func_checked_row_col: def fnc_check(val:bool,row:CQT.TableRow,name_field:str,addit_data,*args):
        :param text:
        :param addit_data:
        :param enabled:
        :param trisate:
        :param kwargs:
        :return:
        """
        def fnc_wrap(self,val,i,j):
            name_field = self.ctx.name_by_idx(j)
            conn_func_checked_row_col(val,self,name_field,addit_data)

        add_check_box(self.tbl,self.i,self.nf[name_field],trisate=trisate,val=val,
                      conn_func_checked_row_col= fnc_wrap if conn_func_checked_row_col else '',
                      self_obj=self,
                      enabled=enabled,
                      text=text,
                      )

    def add_check_box_switcher(self,name_field:str,val=False,conn_func_switch='',addit_data=None,enabled=True):
        """

        :param name_field:
        :param val:
        :param conn_func_switch: def fnc_switch(val:bool,row:CQT.TableRow,name_field:str,addit_data,*args):
        :param addit_data:
        :param enabled:
        :return:
        """
        def fnc_wrap(tbl,val,i,j):
            name_field = self.ctx.name_by_idx(j)
            conn_func_switch(val,self,name_field,addit_data)

        add_check_box_switcher(self.tbl,self.i,self.nf[name_field],val,fnc_wrap if conn_func_switch else '',None,enabled)

    def set_color_background(self,r:int,g:int,b:int,a:int=255,col_name=None):
        if col_name is None:
            for k, j in self.nf.items():
                set_color_wtab_c(self.tbl,self.i,j,r,g,b,a)
        else:
            set_color_wtab_c(self.tbl, self.i, self.nf[col_name], r, g, b, a)


    def font(self,col_name=None)->QtGui.QFont:
        item = self.item(col_name)
        return item.font()

    def set_font_format(self, size: int = None, bold: bool = None,underline: bool = None,italic: bool = None,
                        col_name=None,
                        strike_out:bool=None):
        if col_name is None:
            with QSignalBlocker(self.tbl):
                for k, j in self.nf.items():
                    item = self.item(k)
                    font = item.font()
                    if size is not None and size:
                        font.setPointSize(int(size))
                    if bold is not None:
                        font.setBold(bold)
                    if underline is not None:
                        font.setUnderline(underline)
                    if italic is not None:
                        font.setItalic(italic)
                    if strike_out is not None:
                        font.setStrikeOut(strike_out)
                    item.setFont(font)
            #self.tbl.setItemDelegate(FontDelegate(self.tbl))# 24.11.2026 ломает цвет фона
        else:
            font_cell_size_format(self.tbl,self.i,self.nf[col_name],size,bold,underline, italic,strike_out)


    def set_color_font(self,r:int,g:int,b:int,a:int=255,col_name=None):
        if col_name is None:
            for k, j in self.nf.items():
                set_font_color_wtab_c(self.tbl,self.i,j,r,g,b,a)
        else:
            set_font_color_wtab_c(self.tbl, self.i, self.nf[col_name], r, g, b,a)

    def hide(self,val:bool=True):
        self.tbl.setRowHidden(self.i,val)
        
    def _col_index(self, col_name: str) -> int:
        if col_name not in self.nf:
            raise ValueError(f'Поле {col_name} не найдено в {str(self.tbl)}')
        return self.nf[col_name]

    def item(self, col_name: str) -> QtWidgets.QTableWidgetItem | None:
        j = self._col_index(col_name)
        return self.tbl.item(self.i, j)

    def widget(self, col_name: object,type_w=None):
        j = self._col_index(col_name)
        widg = get_btn(self.tbl, self.i, j)
        if type_w is None or widg is None:
            return widg
        if isinstance(widg,type_w):
            return widg
        for child in widg.children():
            if isinstance(child, type_w):
                return child
        return



    def value(self, col_name: str|Any,sub_table = False, as_table_context = False,get_cust_content=False,
              num:int|CustUserRoles=CustUserRoles.table)->TableContext|object|str|int|float|None:
        item = self.item(col_name)

        if item is None:
            return None
        if sub_table:
            wid = self.get_sub_table(col_name)
            if wid:
                if as_table_context:
                    return TableContext(wid)
                return wid
            else:
                return
        if get_cust_content:
            return getCustData(item,modifier=100 + num)
        return item.text()

    def get_sub_table(self, col_name: str)->QtWidgets.QTableWidget|bool:
        wid = self.widget(col_name)
        if  isinstance(wid,QTableWidget):
            return wid
        return  False

    def set_height(self, px:int):
        self.tbl.setRowHeight(self.i,px)


    def set_editable(self, col_name: str|None=None, value:bool=True):
        if col_name:
            set_cell_editable(self.tbl,self.i,self.nf[col_name],value)
        else:
            for k in self.nf:
                set_cell_editable(self.tbl, self.i, self.nf[k], value)

    def apply_bool_emo(self, col_name: str):
        self.set_value(col_name, CEMOJ.EmojiMain.СтатусыПроизводства.running if F.boolm(self.value(col_name))
        else CEMOJ.EmojiMain.СтатусыПроизводства.selected)

    def set_value(self, col_name: str, value, set_cust_content=False, num_user_data:CustUserRoles|int=CustUserRoles.table):
        j = self._col_index(col_name)
        item = self.tbl.item(self.i, j)
        if item is None:
            item = QtWidgets.QTableWidgetItem()
            self.tbl.setItem(self.i, j, item)
        if set_cust_content:
            setCustData(item,value,False,100+num_user_data)
            return
        item.setText(str(value))

    def set_data(self, col_name: str, value:Any, num_user_data:CustUserRoles|int=CustUserRoles.table, upd:bool=True,
                 display_formatter:_TCDisplayFormatter|None = None):
        self.set_value(col_name,value,True,num_user_data)
        if upd:
            self.upd_text_from_data(col_name,display_formatter=display_formatter)

    def set_value_into_cust_content(self,col_name: str,num_user_data:CustUserRoles|int=CustUserRoles.table):
        val = self.value(col_name)
        self.set_value(col_name,val,True,num_user_data)


    def upd_text_from_data(self,col_name: str=None,display_formatter:_TCDisplayFormatter|None = None):
        if col_name is None:
            columns = self.nf.keys()
        else:
            columns = [col_name]
        for col in columns:
            data = self.value(col,get_cust_content=True)
            if display_formatter is not None:
                fnc_str = display_formatter.get_fnc_text_output(col,data)
                val = fnc_str(data,self,col)
                #print(f'tbl {id(self.tbl)} row:{self.i}, col:{col} - "{val}"')
                fnc_oform = display_formatter.get_fnc_format_output(col,data)
                fnc_oform(data,self,col)
            else:
                val = str(data)
            self.set_value(col,val)

    def setToolTip(self, col_name: str, value):
        j = self._col_index(col_name)
        item = self.tbl.item(self.i, j)
        item.setToolTip(value)

    def data(self, col_name: str, num:int=1):
        j = self._col_index(col_name)
        item = self.tbl.item(self.i, j)
        data = getCustData(item,modifier=100+num)
        return data
    
    def is_numeric(self, col_name: str) -> bool:
        return F.is_numeric(self.value(col_name))

    @property
    def row_number(self) -> int:
        return self.i + 1


class TableHeader:
    def __init__(self, ctx: "TableContext", orientation: QtCore.Qt.Orientation):
        self.ctx = ctx
        self.tbl = ctx.tbl
        self.orientation = orientation

        if orientation == QtCore.Qt.Horizontal:
            self.header: QtWidgets.QHeaderView = self.tbl.horizontalHeader()
        else:
            self.header: QtWidgets.QHeaderView = self.tbl.verticalHeader()

    # ----------------------------
    # visibility
    # ----------------------------
    def show(self):
        self.header.show()

    def hide(self):
        self.header.hide()

    def set_visible(self, val: bool):
        self.header.setVisible(val)

    def is_visible(self) -> bool:
        return not self.header.isHidden()

    # ----------------------------
    # resize (global)
    # ----------------------------
    def set_size(self, px: int):
        """
        Размер самого header:
        horizontal -> высота
        vertical -> ширина
        """
        if self.orientation == QtCore.Qt.Horizontal:
            self.header.setFixedHeight(px)
        else:
            self.header.setFixedWidth(px)

    def size(self) -> int:
        if self.orientation == QtCore.Qt.Horizontal:
            return self.header.height()
        return self.header.width()



class Check_box_switcher(QtWidgets.QCheckBox):
    def __init__(self, parent=None, checked=False):
        super().__init__(parent)
        self.setFixedSize(36, 18)
        self.setCursor(QtCore.Qt.PointingHandCursor)

        self.setChecked(checked)
        self._handle_pos = 19 if self.isChecked() else 1
        self._bg_color = QtGui.QColor(170, 205, 160) if self.isChecked() else QtGui.QColor(244, 246, 248)

        # анимации
        self.anim_handle = QtCore.QPropertyAnimation(self, b"handle_pos", self)
        self.anim_color = QtCore.QVariantAnimation(self)
        self.anim_color.valueChanged.connect(self._set_bg_color)

        # анимация при любом изменении состояния
        self.toggled.connect(self._start_animation)

    def paintEvent(self, event):
        painter = QtGui.QPainter(self)
        painter.setRenderHint(QtGui.QPainter.Antialiasing)

        # фон
        pen = QtGui.QPen(QtGui.QColor(180, 180, 180))
        pen.setWidth(1)
        painter.setPen(pen)
        painter.setBrush(self._bg_color)
        painter.drawRoundedRect(0, 0, self.width(), self.height(), 9, 9)

        # бегунок
        handle_rect = QtCore.QRectF(self._handle_pos, 1, 16, 16)
        painter.setBrush(QtGui.QColor(255, 255, 255))
        painter.setPen(QtGui.QColor(140, 140, 140))
        painter.drawEllipse(handle_rect)

    def mousePressEvent(self, event):
        # Один клик – одно переключение. Не вызываем super(),
        # чтобы избежать двойного срабатывания.
        self.toggle()

    def _start_animation(self):
        # анимация бегунка
        start_pos = self._handle_pos
        end_pos = 19 if self.isChecked() else 1
        self.anim_handle.stop()
        self.anim_handle.setStartValue(start_pos)
        self.anim_handle.setEndValue(end_pos)
        self.anim_handle.setDuration(120)
        self.anim_handle.start()

        # анимация фона
        start_color = self._bg_color
        end_color = QtGui.QColor(170, 205, 160) if self.isChecked() else QtGui.QColor(244, 246, 248)
        self.anim_color.stop()
        self.anim_color.setStartValue(start_color)
        self.anim_color.setEndValue(end_color)
        self.anim_color.setDuration(120)
        self.anim_color.start()

    def _set_bg_color(self, color):
        if isinstance(color, QtGui.QColor):
            self._bg_color = color
            self.update()

    # свойство для анимации бегунка
    def get_handle_pos(self):
        return self._handle_pos

    def set_handle_pos(self, pos):
        self._handle_pos = pos
        self.update()

    handle_pos = QtCore.pyqtProperty(float, fget=get_handle_pos, fset=set_handle_pos)

class Cust_plane_edit():
    """
    pline = CMS.Cust_plane_edit(ui.pte_start)
    text = GEN.load_plane_text()
    pline.set_text(text)
    pline.event_text_edit(GEN.save_plane_text)
    """
    def __init__(self, ple:QtWidgets.QPlainTextEdit):
        self._fnc_on_lost_focus:object|None = None
        self.ple:QtWidgets.QPlainTextEdit = ple

    def set_text(self,text:str):
        self.ple.setPlainText(text)

    def event_text_edit(self, fnc_text_changed, interval_sec:float|int=3):
        self.timer_save = QtCore.QTimer(self.ple)
        self.timer_save.setSingleShot(True)
        self.timer_save.setInterval(interval_sec * 1000)
        self.ple.textChanged.connect(self._on_text_changed)
        self.timer_save.timeout.connect(self._text_changed)
        self._fnc_on_lost_focus = fnc_text_changed

    def _text_changed(self):
        self._fnc_on_lost_focus()
        self.ple.document().setModified(False)

    def _on_text_changed(self):
        self.timer_save.start()

class Cust_progress_bar:
    """
    pbar = CMS.Cust_progress_bar(ui.progressBar)

    pbar.set_value(35)
    pbar.set_color(0, 170, 0)
    pbar.set_format()                 # по умолчанию %p%
    pbar.set_format("%v из %m")       # свой формат
    """

    def __init__(self, pbar: QtWidgets.QProgressBar):
        self.pbar: QtWidgets.QProgressBar = pbar
        self._rgb: tuple[int, int, int] = (0, 170, 255)

        self.pbar.setTextVisible(True)
        self.set_format()
        self._apply_style()

    def set_value(self, value: int):
        """
        Устанавливает значение прогресса
        """
        self.pbar.setValue(int(value))

    def set_text_style(self, size: int, bold: bool):
        """
        Устанавливает размер текста и жирность
        size — размер шрифта в pt
        bold — True / False
        """
        font = self.pbar.font()
        font.setPointSize(int(size))
        font.setBold(bool(bold))
        self.pbar.setFont(font)


    def _invert_color(self) -> tuple[int, int, int]:
        r, g, b = self._rgb
        return 255 - r, 255 - g, 255 - b

    def set_color(self, r: int, g: int, b: int):
        """
        Устанавливает цвет прогресса (RGB)
        """
        self._rgb = (int(r), int(g), int(b))
        self._apply_style()

    def set_format(self, text_format: str = "%p%"):
        """
        Устанавливает текстовую маску
        %p% — процент
        %v — текущее значение
        %m — максимум
        """
        self.pbar.setFormat(text_format)

    def set_range(self, minimum: int, maximum: int):
        """
        Установка диапазона
        """
        self.pbar.setRange(int(minimum), int(maximum))

    def _apply_style(self):
        r, g, b = self._rgb
        tr, tg, tb = self._invert_color()

        self.pbar.setStyleSheet(f"""
            QProgressBar {{
                border: 1px solid #999;
                border-radius: 4px;
                text-align: center;
                color: rgb({tr}, {tg}, {tb});
            }}
            QProgressBar::chunk {{
                background-color: rgb({r}, {g}, {b});
                border-radius: 3px;
            }}
        """)


class CustLabel():
    """
    QLabel с пользовательскими данными через setProperty().
    """
    def __init__(self, lbl:QtWidgets.QLabel):
        self.lbl = lbl

    @property
    def text(self)-> str:
        return self.lbl.text()

    def set_multiline(self, enabled: bool = True):
        """
        Включить или выключить многострочность.

        Args:
            enabled: True - многострочный, False - одна строка
        """
        self.lbl.setWordWrap(enabled)

        if enabled:
            self.lbl.setAlignment(Qt.AlignLeft | Qt.AlignTop)
            self.lbl.setMinimumHeight(0)
            self.lbl.setMaximumHeight(16777215)
        else:
            font_metrics = self.lbl.fontMetrics()
            line_height = font_metrics.height()
            self.lbl.setMaximumHeight(line_height + 4)
            self.lbl.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)

    def set_data(self, text:str='', user_data= None,tooltip:str = ''):
        self.lbl.setText(text)
        self.set_user_data(user_data,'user_data')
        self.lbl.setToolTip(tooltip)

    def set_user_data(self, value, key: str = "user_data"):
        """Сохранить данные."""
        self.lbl.setProperty(key, value)

    def get_user_data(self, default=None, key: str = "user_data"):
        """Получить данные."""
        value = self.lbl.property(key)
        return value if value is not None else default

    def set_font(self, size: int = None, bold: bool = False, italic: bool = False,
                 family: str = None, underline: bool = False):
        """
        Установить шрифт для лейбла.

        Args:
            size: Размер шрифта (например, 14, 20)
            bold: Жирный (True/False)
            italic: Курсив (True/False)
            family: Название шрифта (например, "Arial", "Times New Roman")
            underline: Подчёркнутый (True/False)
        """
        font = self.lbl.font()

        if family:
            font.setFamily(family)

        if size:
            font.setPointSize(size)

        font.setBold(bold)
        font.setItalic(italic)
        font.setUnderline(underline)

        self.lbl.setFont(font)

    def set_text_color(self, r: int, g: int, b: int, a: int = 255):
        """
        Установить цвет текста.

        Args:
            r: Красный (0-255)
            g: Зелёный (0-255)
            b: Синий (0-255)
            a: Альфа-прозрачность (0-255), по умолчанию 255 (непрозрачный)
        """
        self.lbl.setStyleSheet(f"color: rgba({r}, {g}, {b}, {a});")

def progress_decorator(fn):
    """
    При старте обернутой функции появляется окно загрузки
    Функции передается в аргумент объект hook_prog_bar с тремя методами
    * open открыть окно
    * close закрыть окно
    * set назначить новое состояние загрузки
    * text назначить сообщение под шкалой загрузки
    """
    Hook = namedtuple('Hook', 'open,close,set,text')
    parent: QtWidgets.QMainWindow | None = None
    loading_bar: LoadingBar | None = None
    stylesheets = None
    hook_prog_bar: Hook | None = None

    def run_func(*args, **kwargs):
        if parent:
            parent.hide()
        try:
            result = fn(*args, **kwargs, hook_prog_bar=hook_prog_bar)
        except TypeError as e:
            if e.args and "got an unexpected keyword argument 'hook_prog_bar'" in e.args[0]:
                result = fn(*args, **kwargs)
            else:
                raise e
        if parent:
            parent.setHidden(False)
        return result

    def ui_loader(fn):
        def wrap(*args, **kwargs):
            fn(*args, **kwargs)
            #QtWidgets.QApplication.processEvents() 10.06.2026
        return wrap

    def ui_loader_with_events(fn):
        def wrap(*args, **kwargs):
            fn(*args, **kwargs)
            QtWidgets.QApplication.processEvents()

        return wrap

    def startLoading(*args, **kwargs):
        nonlocal loading_bar, hook_prog_bar, parent, stylesheets
        if args:
            if args[0] and isinstance(args[0], QtWidgets.QMainWindow):
                parent = args[0]
                stylesheets = parent.styleSheet()

        loading_bar = LoadingBar(stylesheets)
        loading_bar.show()
        hook_prog_bar = Hook(
            ui_loader_with_events(loading_bar.show),
            ui_loader_with_events(loading_bar.hide),
            ui_loader(loading_bar.progress_bar.setValue),
            ui_loader(loading_bar.label.setText)
        )
        result = run_func(*args, **kwargs)
        loading_bar.hide()
        return result

    def wrap(*args, **kwargs):
        return startLoading(*args, **kwargs)

    return wrap

def freeze_mouse_wheel(obj:QtWidgets.QComboBox):
    def wheel_event(event):
        event.ignore()


    obj.wheelEvent = wheel_event
    obj.setFocusPolicy(QtCore.Qt.FocusPolicy.NoFocus)


def connect_cell_edit(tbl:QtWidgets.QTableWidget,fnc_bool=None,add_data=None,
                      check_old_val:bool=False,fnc_replace_edit_data:Callable=None,
                      fnc_on_edit_text: Callable = None):
    """
    :param tbl: QtWidgets.QTableWidget
    :param fnc_bool: def corr_mk(tbl:QtWidgets.QTableWidget,item:QtWidgets.QTableWidgetItem ,add_data=None)->bool:
    :param add_data: any
    :return:
    """
    mod = 100
    if fnc_bool is None:
        fnc_bool = lambda *args, **kwargs: True

    def fnc_on_edit_text_wrapper(item, le):
        if is_table_updating(tbl):
            return
        if item is None or not is_cell_editable(item):
            return
        old_text = item.text()  # во время редактирования = значение до правки
        _set_updating(tbl, True)
        try:
            result = fnc_on_edit_text(tbl, item, le, add_data, old_text)
        finally:
            _set_updating(tbl, False)
        if result is False:
            le.blockSignals(True)
            try:
                le.setText(old_text)
                le.setCursorPosition(len(old_text))
            finally:
                le.blockSignals(False)

    def _set_updating(tbl, state: bool):
        token_attr = '_cell_edit_update_tokens'
        if state:
            token = _begin_table_state(tbl, CFG.TableRuntimeState.EDIT_SYNC, 'connect_cell_edit')
            stack = getattr(tbl, token_attr, None)
            if stack is None:
                stack = []
                setattr(tbl, token_attr, stack)
            stack.append(token)
            return

        stack = getattr(tbl, token_attr, None)
        token = stack.pop() if stack else None
        _end_table_state(token)

    def is_filled_and_data(item)->tuple[bool,any]:
        data =  getCustData(item,modifier=mod)
        if isinstance(data,tuple):
            return data
        return False,None

    def save_old_val(tbl, item: QtWidgets.QTableWidgetItem,if_none_only:bool=False):
        if item and is_cell_editable(item):
            if if_none_only:
                filled, data = is_filled_and_data(item)
                if filled:
                    return
            _set_updating(tbl, True)
            try:
                new_data = (True, item.text())
                item.setData(Qt.UserRole + mod, new_data)

            except Exception as e:
                print(f'fnc connect_cell_edit err: save_old_val -> setCustData(item,(True, item.text())) {e}')
            finally:
                _set_updating(tbl, False)
        else:
            pass
        
    def restore_old_val(item: QtWidgets.QTableWidgetItem):
        if item:

            filled, data = is_filled_and_data(item)
            val = data if filled else ''
            _set_updating(tbl, True)
            try:
                item.setText(val)
            except Exception as e:
                print(f'fnc connect_cell_edit err: restore_old_val -> item.setText(val) {e}')
            finally:
                _set_updating(tbl, False)

    def tbl_current_elem_itemChanged(tbl:QtWidgets.QTableWidget, item: QtWidgets.QTableWidgetItem, fnc,add_data):
        if is_table_updating(tbl):
            return
        if item is None:
            return
        if not is_cell_editable(item):
            return
        filled, old = is_filled_and_data(item)
        if filled and old == item.text():
            return
        #print(f"before fnc: item={item}")
        _set_updating(tbl, True)  # ← до вызова fnc
        try:
            if check_old_val:
                result = fnc(tbl, item, add_data, old)
            else:
                result = fnc(tbl, item, add_data)
        finally:
            _set_updating(tbl, False)  # ← гарантированно снимаем
        if result:
            save_old_val(tbl, item)
        else:
            restore_old_val(item)

    def fnc_replace_edit_data_wrapper(le:QtWidgets.QLineEdit):
        if is_table_updating(tbl):
            return
        item = tbl.currentItem()
        if item is None:
            return
        if not is_cell_editable(item):
            return
        filled, old = is_filled_and_data(item)
        fnc_replace_edit_data(tbl, item, le ,add_data,old)


    if fnc_replace_edit_data:
        cell_delegator = TableHandCellEditDelegator(tbl)

        cell_delegator.fnc_replace_text_edit = fnc_replace_edit_data_wrapper

        tbl.setItemDelegate(cell_delegator)

    if fnc_on_edit_text:
        _install_on_edit_text_hook(tbl, fnc_on_edit_text_wrapper)
    # --- защита от двойного подключения ---

    prev = getattr(tbl, '_cell_edit_slots', None)
    if prev:
        for signal_name, slot in prev.items():
            try:
                getattr(tbl, signal_name).disconnect(slot)
            except (RuntimeError, TypeError):
                pass  # уже отключено или объект мёртв

    # создаём именованные ссылки (лямбды без имени нельзя отключить)
    slot_current = lambda item_new, item_old: save_old_val(tbl, item_new, True)
    slot_activated = lambda item: save_old_val(tbl, item)
    slot_changed = lambda item: tbl_current_elem_itemChanged(tbl, item, fnc_bool, add_data)

    # сохраняем на объекте таблицы
    tbl._cell_edit_slots = {
        'currentItemChanged': slot_current,
        'itemActivated': slot_activated,
        'itemChanged': slot_changed,
    }

    tbl.currentItemChanged.connect(slot_current)
    tbl.itemActivated.connect(slot_activated)
    tbl.itemChanged.connect(slot_changed)





def add_sub_action_menu(self,ui:object,name_menu:str,name_action:str,fnc:object):
    pep_name = F.to_pep8_name(f'auto_sub_action_{name_action}')
    action = QtWidgets.QAction(f"{name_action}", self)
    action.setCheckable(False)
    action.setEnabled(True)
    action.triggered.connect(lambda: fnc(self))
    ui.__setattr__(pep_name, action)
    menu = ui.__getattribute__(name_menu)
    menu.addAction(ui.__getattribute__(pep_name))

def select_cmb_by_data(cmb:QtWidgets.QComboBox,data):
    def find_index_by_user_data(combo_box, search_data):
        """
        Поиск индекса элемента в QComboBox по данным UserRole
        """
        for i in range(combo_box.count()):
            # Получаем данные для роли UserRole
            item_data = combo_box.itemData(i, QtCore.Qt.UserRole)
            if item_data == search_data:
                return i
        return -1  # не найдено

    index = find_index_by_user_data(cmb, data)
    if index >= 0:
        cmb.blockSignals(True)
        cmb.setCurrentIndex(index)
        cmb.blockSignals(False)
        
def fill_list_combobx(self,cmb:QtWidgets.QComboBox,list_rows,list_colors=[],list_tooltip=[], sep_col = ';',
                      first_void = False,list_bold=[],list_data=[],current_text=None,list_user_hidden:list[bool]=[]):
    with block_signals_keep_state(cmb):
        cmb.clear()
        model = cmb.model()
        lv = cmb.view()
        
        for i in range(len(list_rows)):
            entry = QtGui.QStandardItem(list_rows[i])
            if list_colors:
                if i < len(list_colors):
                    r = g= b = "254"
                    if list_colors[i]:
                        if sep_col in list_colors[i]:
                            r, g, b = list_colors[i].split(sep_col)
                    color = QtGui.QColor.fromRgb(int(r), int(g), int(b))
                    entry.setForeground(color)
            if i < len(list_bold):
                font = entry.font()
                font.setBold(list_bold[i])
                entry.setFont(font)
                if list_colors:
                    entry.setForeground(color)
            
            model.appendRow(entry)
            if list_user_hidden and len(list_user_hidden) == len(list_rows):
                lv.setRowHidden(i, list_user_hidden[i])
            
        for i in range(cmb.count()):
            if len(list_tooltip) == len(list_rows):
                cmb.setItemData(i, list_tooltip[i], QtCore.Qt.ToolTipRole)
            if list_data and len(list_data) == len(list_rows):
                cmb.setItemData(i, list_data[i], QtCore.Qt.UserRole)
        if first_void:
            model.insertRow(0,QtGui.QStandardItem(""))
            cmb.setCurrentIndex(0)
        if current_text:
            if isinstance(current_text, int):
                cmb.setCurrentIndex(current_text)
            elif isinstance(current_text, str):
                cmb.setCurrentText(current_text)
            else:
                print("Error in current_text")

        cmb.setMaxVisibleItems(len(list_rows))

# def set_cell_editable(tbl:QtWidgets.QTableWidget, r:int, c:int, val:bool): 03.07.2026 Дубликат
#     if val:
#         tbl.item(r,c).setFlags(Qt.ItemIsSelectable | Qt.ItemIsEnabled | Qt.ItemIsEditable)
#         if tbl.cellWidget(r,c) != None:
#             tbl.cellWidget(r,c).setEnabled(True)
#     else:
#         tbl.item(r, c).setFlags(Qt.ItemIsSelectable | Qt.ItemIsEnabled)
#         if tbl.cellWidget(r, c) != None:
#             tbl.cellWidget(r, c).setEnabled(False)


def get_cmb_current_data(cmb:QtWidgets.QComboBox):
    return cmb.currentData(QtCore.Qt.UserRole)


def is_cell_editable(table: QTableWidget|QTableWidgetItem, row: int=None, column: int=None) -> bool:
    """
    Проверяет, является ли ячейка QTableWidget редактируемой.

    Args:
        table (QTableWidget): Таблица, в которой проверяется ячейка
        row (int): Номер строки
        column (int): Номер столбца

    Returns:
        bool: True если ячейка редактируема, False если нет или ячейка не существует
    """
    if isinstance(table,QTableWidgetItem):
        item = table
    else:
        item = table.item(row, column)
    if item is None:
        return False
    return item.flags() & Qt.ItemIsEditable == Qt.ItemIsEditable


def valt(obj:object,name_col:str,row:int):
    nk = num_col_by_name_c(obj,name_col)
    return obj.item(row,nk).text()


def object_name_by_index_tab(obj: QTabWidget, index: int):
    if 0 <= index < obj.count():
        page = obj.widget(index)
        if page:
            return page.objectName()
    return None

def number_tab_by_object_name(obj: QTabWidget, name: str):
    for i in range(obj.count()):
        page = obj.widget(i)
        if page and page.objectName() == name:
            return i
    return -1


def number_table_by_name_c(obj:QTabWidget,ima:str):
    for i in range(obj.count()):
        if obj.tabText(i) == ima:
            return i

def current_tab_name(obj):
    return obj.tabText(obj.currentIndex())


def get_selected_cells_coordinates(table: QTableWidget) -> list[tuple[int, int]]:
    """
    Возвращает координаты всех выбранных ячеек в QTableWidget.
    Учитывает множественное выделение с помощью Ctrl и Shift.

    Args:
        table: Экземпляр QTableWidget

    Returns:
        Список кортежей (row, column) выбранных ячеек
    """
    selected_cells = []

    # Получаем все диапазоны выделения
    selection_ranges = table.selectedRanges()

    for selection_range in selection_ranges:
        # Перебираем все ячейки в текущем диапазоне выделения
        for row in range(selection_range.topRow(), selection_range.bottomRow() + 1):
            for col in range(selection_range.leftColumn(), selection_range.rightColumn() + 1):
                selected_cells.append((row, col))

    return selected_cells


def number_selection_cell_by_row_and_column_c(tblw):
    for idx in tblw.selectionModel().selectedIndexes():
        row_number = idx.row()
        column_number = idx.column()
    return row_number,column_number

def convert_UI_into_PY_c(put:str|None = None)->bool:
    if F.is_frozen():
        print('Фрозен')
        return

    if put is None:
        put = F.path_to_execut_file_c()

    directory, _, filenames = F.list_of_files_c(put)[0]

    for filename in filenames:
        if not filename.endswith('.ui'):
            continue

        ui_path = directory  + filename
        py_path = directory  + F.throw_out_extention_c(filename) + '.py'

        ui_mtime = os.path.getmtime(ui_path)

        # Пропускаем если .py существует и не устарел
        if os.path.exists(py_path) and os.path.getmtime(py_path) >= ui_mtime:
            continue

        F.delete_file_c(py_path)
        with open(py_path, 'w', encoding='utf-8') as fp:
            uic.compileUi(ui_path, fp, from_imports=True)

        # Проставляем .py дату изменения как у .ui
        os.utime(py_path, (ui_mtime, ui_mtime))
        return True


def clear_properties(widget: QtWidgets.QWidget, *, repolish: bool = True, recursive: bool = False) -> None:
    """Удаляет все property у виджета.

    @widget: целевой QWidget
    @repolish: переприменить стиль после очистки property
    @recursive: очистить также все дочерние QWidget
    """
    if widget is None:
        return

    def _clear_one(w: QtWidgets.QWidget) -> None:
        for name in w.dynamicPropertyNames():
            try:
                prop_name = bytes(name).decode("utf-8", errors="ignore")
            except Exception:
                prop_name = str(name, errors="ignore") if isinstance(name, bytes) else str(name)

            w.setProperty(prop_name, None)
        if repolish:
            style = w.style()
            if style is not None:
                style.unpolish(w)
                style.polish(w)
            w.update()

    _clear_one(widget)

    if recursive:
        for child in widget.findChildren(QtWidgets.QWidget):
            _clear_one(child)

def install_sort_guard(tbl: QtWidgets.QTableWidget): # 03.04.2026
    try:
        model = tbl.model()
        tbl.setProperty('_sorting_in_progress', False)

        def start_sort(*_):
            tbl.setProperty('_sorting_in_progress', True)

        def start_header_sort(*_):
            if tbl.isSortingEnabled():
                start_sort()

        def stop_sort(*_):
            QtCore.QTimer.singleShot(
                0,
                lambda: tbl.setProperty('_sorting_in_progress', False)
            )

        tbl.horizontalHeader().sortIndicatorChanged.connect(start_header_sort)

        model.layoutAboutToBeChanged.connect(start_sort)
        model.layoutChanged.connect(stop_sort)
    except Exception as e:
        print('[install_sort_guard] ошибка установки')

def is_table_sorting(obj) -> bool:
    if isinstance(obj, QtWidgets.QHeaderView):
        obj = obj.parentWidget()
    if not isinstance(obj, QtWidgets.QTableWidget):
        return False
    return bool(obj.property('_sorting_in_progress') or False)


class PriorityTableSort(QtCore.QObject):
    _date_pattern = re.compile(r'[^\w./:+-]*(\d{1,4}[-./]\d{1,2}[-./]\d{1,4}'
                               r'(?:[ T]\d{2}:\d{2}(?::\d{2}(?:\.\d{1,6})?)?)?)[^\w./:+-]*')
    _date_formats = ('%Y-%m-%d', '%d.%m.%Y', '%d-%m-%Y', '%Y/%m/%d', '%d/%m/%Y', '%y-%m-%d')
    _number_pattern = re.compile(r'[+-]?(?:(?:\d{1,3}(?:[ \xa0\u202f]\d{3})+|\d+)(?:[.,]\d+)?|'
                                 r'[.,]\d+)(?:[eE][+-]?\d+)?')
    _number_spaces = str.maketrans('', '', ' \xa0\u202f')

    def __init__(self, table: QtWidgets.QTableWidget):
        super().__init__(table)
        self.table = table
        self.criteria = {}
        self.enabled = False
        self._headers = {}
        self._restore_column_selection = set()
        self._ctrl_mouse_header = None
        self._arrow_icons = {}
        self._marked_header_items = {}
        self._bind_table(table)

    @classmethod
    def set_enabled(cls, table: QtWidgets.QTableWidget, enabled: bool,
                    filter_table: QtWidgets.QTableWidget | None = None):
        sorter = getattr(table, '_priority_table_sort', None)
        if sorter is None and not enabled:
            return
        if sorter is None:
            sorter = table._priority_table_sort = cls(table)
        table.setSortingEnabled(False)
        if filter_table is not None:
            sorter._bind_table(filter_table)
        if sorter.enabled != enabled:
            sorter.enabled = enabled
            sorter._ctrl_mouse_header = None
            for header in sorter._headers:
                sorter._toggle_header(header)
        if enabled:
            sorter._sort()
        else:
            sorter._update_header_arrows()

    def _bind_table(self, table):
        header = table.horizontalHeader()
        if header not in self._headers:
            self._headers[header] = table
            header.viewport().installEventFilter(self)
            header.sectionClicked.connect(self._on_click)
            if self.enabled:
                self._toggle_header(header)

    def _toggle_header(self, header):
        table = self._headers[header]
        if self.enabled:
            header.setSectionsClickable(True)
            try:
                header.sectionPressed.disconnect(table.selectColumn)
            except TypeError:
                pass
            else:
                self._restore_column_selection.add(header)
        else:
            if header in self._restore_column_selection:
                header.sectionPressed.connect(table.selectColumn)
                self._restore_column_selection.remove(header)

    @staticmethod
    def _field_name(table, column):
        item = table.horizontalHeaderItem(column)
        if item is not None:
            return item.data(Qt.UserRole) or item.text()

    def _arrow_icon(self, order):
        if order not in self._arrow_icons:
            icon = QtGui.QIcon()
            tip_y, tail_y = (3, 11) if order == Qt.AscendingOrder else (11, 3)
            path = QtGui.QPainterPath()
            path.moveTo(7, tail_y)
            path.lineTo(7, tip_y)
            path.moveTo(3, 7)
            path.lineTo(7, tip_y)
            path.lineTo(11, 7)
            for scale in (1, 2):
                pixmap = QtGui.QPixmap(14 * scale, 14 * scale)
                pixmap.setDevicePixelRatio(scale)
                pixmap.fill(Qt.transparent)
                painter = QtGui.QPainter(pixmap)
                painter.setRenderHint(QtGui.QPainter.Antialiasing)
                for color, width in ((QtGui.QColor('#f6f7f8'), 4), (QtGui.QColor('#23313f'), 2)):
                    painter.setPen(QtGui.QPen(color, width, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
                    painter.drawPath(path)
                painter.end()
                icon.addPixmap(pixmap)
            self._arrow_icons[order] = icon
        return self._arrow_icons[order]

    def _update_header_arrows(self):
        criteria = self.criteria if self.enabled else {}
        primary = next(iter(criteria), None)
        marked = {}
        for header, table in self._headers.items():
            header.setSortIndicatorShown(False)
            for column in range(table.columnCount()):
                item = table.horizontalHeaderItem(column)
                if item is None:
                    continue
                item_id = id(item)
                old = self._marked_header_items.get(item_id)
                name = self._field_name(table, column)
                order = criteria.get(name)
                if order is None:
                    if old is not None:
                        item.setData(Qt.DecorationRole, old[2])
                    continue
                if old is None or old[1] != order:
                    original = old[2] if old is not None else item.data(Qt.DecorationRole)
                    item.setIcon(self._arrow_icon(order))
                    marked[item_id] = (item, order, original)
                else:
                    marked[item_id] = old
                if name == primary:
                    header.setSortIndicator(column, order)
        self._marked_header_items = marked

    def eventFilter(self, viewport, event):
        if not self.enabled:
            return False
        header = viewport.parentWidget()
        event_type = event.type()
        if event_type in (QEvent.MouseButtonPress, QEvent.MouseButtonDblClick):
            self._ctrl_mouse_header = (
                header if event.button() == Qt.LeftButton and event.modifiers() & Qt.ControlModifier else None
            )
        elif event_type == QEvent.MouseButtonRelease and event.button() == Qt.LeftButton:
            if event.modifiers() & Qt.ControlModifier:
                self._ctrl_mouse_header = header
        elif event_type == QEvent.ToolTip:
            table = self._headers[header]
            column = header.logicalIndexAt(event.pos())
            item = table.horizontalHeaderItem(column) if column >= 0 else None
            if item is not None:
                tips = [item.toolTip()] if item.toolTip() else []
                tips.append('Ctrl+клик добавляет столбец в сортировку')
                columns = {self._field_name(self.table, i): i for i in range(self.table.columnCount())}
                for priority, (name, order) in enumerate(self.criteria.items(), 1):
                    if name in columns:
                        title = ' '.join(self.table.horizontalHeaderItem(columns[name]).text().split())
                        arrow = '↑' if order == Qt.AscendingOrder else '↓'
                        tips.append(f'{priority}. {title} {arrow}')
                rect = QtCore.QRect(header.sectionViewportPosition(column), 0,
                                    header.sectionSize(column), viewport.height())
                QtWidgets.QToolTip.showText(event.globalPos(), '\n'.join(tips), viewport, rect)
                return True
        return False

    def _on_click(self, column):
        header = self.sender()
        extend = header is self._ctrl_mouse_header
        self._ctrl_mouse_header = None
        if not self.enabled or is_table_updating(self.table):
            return
        name = self._field_name(self._headers[header], column)
        if name is None:
            return
        current = self.criteria.get(name) if extend or name == next(iter(self.criteria), None) else None
        if not extend:
            self.criteria.clear()
        self.criteria[name] = Qt.DescendingOrder if current == Qt.AscendingOrder else Qt.AscendingOrder
        self._sort()

    @classmethod
    def _sort_key(cls, text):
        text = text.strip()
        if not text:
            return 3, ''
        match = cls._date_pattern.fullmatch(text)
        if match:
            value = match[1].replace('T', ' ')
            try:
                return 0, datetime.fromisoformat(value)
            except ValueError:
                time = value.partition(' ')[2]
                time_format = ''
                if time:
                    time_format = ' %H:%M'
                    if time.count(':') == 2:
                        time_format += ':%S'
                    if '.' in time:
                        time_format += '.%f'
                for date_format in cls._date_formats:
                    try:
                        return 0, datetime.strptime(value, date_format + time_format)
                    except ValueError:
                        continue
        if cls._number_pattern.fullmatch(text):
            try:
                return 1, Decimal(text.translate(cls._number_spaces).replace(',', '.'))
            except InvalidOperation:
                pass
        return 2, text.casefold()

    def _sort(self):
        table = self.table
        columns = {self._field_name(table, column): column for column in range(table.columnCount())}
        self.criteria = {name: order for name, order in self.criteria.items() if name in columns}
        if not self.criteria:
            self._update_header_arrows()
            return

        rows = list(range(table.rowCount()))
        for name, order in reversed(self.criteria.items()):
            column = columns[name]
            cache = {}
            keys = []
            for row in range(table.rowCount()):
                item = table.item(row, column)
                text = item.text() if item is not None else ''
                if text not in cache:
                    cache[text] = self._sort_key(text)
                keys.append(cache[text])
            rows.sort(key=keys.__getitem__, reverse=order == Qt.DescendingOrder)
            if order == Qt.DescendingOrder:
                rows.sort(key=lambda row: keys[row][0])

        with block_signals_keep_state(table, *self._headers), updates_enabled_keep_state(table):
            if any(row != index for index, row in enumerate(rows)):
                rank_column = table.columnCount()
                table.insertColumn(rank_column)
                try:
                    table.setColumnHidden(rank_column, True)
                    for rank, row in enumerate(rows):
                        item = QtWidgets.QTableWidgetItem()
                        item.setData(Qt.DisplayRole, rank)
                        table.setItem(row, rank_column, item)
                    table.model().sort(rank_column, Qt.AscendingOrder)
                finally:
                    table.removeColumn(rank_column)
            self._update_header_arrows()


@dataclass
class _TableRuntimeInfo:
    depth: int = 0
    counts: dict = field(default_factory=lambda: defaultdict(int))
    stack: list = field(default_factory=list)


def _as_table(obj) -> QtWidgets.QTableWidget | None:
    if isinstance(obj, TableContext):
        obj = obj.tbl
    if isinstance(obj, QtWidgets.QHeaderView):
        obj = obj.parentWidget()
    if isinstance(obj, QtWidgets.QTableWidget):
        return obj
    return None


def _get_table_runtime(tbl: QtWidgets.QTableWidget) -> _TableRuntimeInfo:
    info = getattr(tbl, '_cqt_table_runtime', None)
    if not isinstance(info, _TableRuntimeInfo):
        info = _TableRuntimeInfo()
        setattr(tbl, '_cqt_table_runtime', info)
    return info


def _refresh_table_runtime_properties(tbl: QtWidgets.QTableWidget, info: _TableRuntimeInfo) -> None:
    active = tuple(state for state, count in info.counts.items() if count > 0)
    tbl.setProperty('_table_runtime_depth', info.depth)
    tbl.setProperty('_table_runtime_states', active)
    tbl.setProperty('_table_runtime_stack', tuple(info.stack))
    tbl.setProperty('_updating_table', info.depth > 0)


def _begin_table_state(tbl, state: str, reason: str = ''):
    tbl = _as_table(tbl)
    if tbl is None:
        return None
    info = _get_table_runtime(tbl)
    info.depth += 1
    info.counts[state] += 1
    info.stack.append((state, reason))
    _refresh_table_runtime_properties(tbl, info)
    policy = CFG.Config.table_runtime
    logger.debug(f'[CQT table-state +] {tbl.objectName()} depth={info.depth} state={state} reason={reason}')
    return tbl, state, reason


def _end_table_state(token) -> None:
    if token is None:
        return
    tbl, state, reason = token
    tbl = _as_table(tbl)
    if tbl is None:
        return
    info = _get_table_runtime(tbl)

    if info.counts.get(state, 0) > 0:
        info.counts[state] -= 1
        if info.counts[state] <= 0:
            info.counts.pop(state, None)

    # Удаляем последний соответствующий элемент из стека, не ломая вложенность
    # других состояний, если cleanup вызвался не в идеальном LIFO-порядке.
    for idx in range(len(info.stack) - 1, -1, -1):
        if info.stack[idx] == (state, reason):
            info.stack.pop(idx)
            break

    info.depth = max(0, info.depth - 1)
    if info.depth == 0:
        info.counts.clear()
        info.stack.clear()
    _refresh_table_runtime_properties(tbl, info)

    policy = CFG.Config.table_runtime
    if getattr(policy, 'debug', False):
        print(f'[CQT table-state -] {tbl.objectName()} depth={info.depth} state={state} reason={reason}')


@contextmanager
def table_runtime_state(tbl, state: str, reason: str = ''):
    """
    Вложенное runtime-состояние таблицы.
    """
    token = _begin_table_state(tbl, state, reason)
    try:
        yield _as_table(tbl)
    finally:
        _end_table_state(token)


def table_runtime_depth(tbl) -> int:
    tbl = _as_table(tbl)
    if tbl is None:
        return 0
    info = getattr(tbl, '_cqt_table_runtime', None)
    if isinstance(info, _TableRuntimeInfo):
        return info.depth
    try:
        return int(tbl.property('_table_runtime_depth') or 0)
    except Exception:
        return 0


def table_has_runtime_state(tbl, *states: str) -> bool:
    tbl = _as_table(tbl)
    if tbl is None:
        return False
    info = getattr(tbl, '_cqt_table_runtime', None)
    if isinstance(info, _TableRuntimeInfo):
        if not states:
            return info.depth > 0
        return any(info.counts.get(state, 0) > 0 for state in states)
    active = tbl.property('_table_runtime_states') or ()
    if not states:
        return bool(active)
    return any(state in active for state in states)


def _qobject_alive(obj) -> bool:
    if obj is None:
        return False
    try:
        return not sip.isdeleted(obj)
    except Exception:
        return True


@contextmanager
def block_signals_keep_state(*objects):
    """
    Блокировка сигналов у виджетов
    По выходу из контекста восстанавливает прежнее состояние каждого QObject с проверкой sip.isdeleted
    """
    states = []
    for obj in objects:
        if obj is None:
            continue
        try:
            if not _qobject_alive(obj):
                continue
            prev = obj.blockSignals(True)
            states.append((obj, prev))
        except (RuntimeError, TypeError):
            pass
        except Exception:
            pass

    try:
        yield
    finally:
        for obj, prev in reversed(states):
            try:
                if _qobject_alive(obj):
                    obj.blockSignals(prev)
            except (RuntimeError, TypeError):
                pass
            except Exception:
                pass
@contextmanager
def updates_enabled_keep_state(*objects):
    """setUpdatesEnabled(False) с восстановлением прежнего состояния."""
    states = []

    for obj in objects:
        if obj is None:
            continue

        try:
            if not _qobject_alive(obj):
                continue

            if hasattr(obj, 'updatesEnabled') and hasattr(obj, 'setUpdatesEnabled'):
                prev = obj.updatesEnabled()
                obj.setUpdatesEnabled(False)
                states.append((obj, prev))

        except (RuntimeError, TypeError):
            pass
        except Exception:
            pass

    try:
        yield

    finally:
        for obj, prev in reversed(states):
            try:
                if _qobject_alive(obj):
                    obj.setUpdatesEnabled(prev)
            except (RuntimeError, TypeError):
                pass
            except Exception:
                pass

# ======================= /TABLE RUNTIME STATES =========================

def soft_clear_tbl(tbl:QtWidgets.QTableWidget):
    tbl.setRowCount(0)
    tbl.setColumnCount(0)


def clear_tbl(tbl:QtWidgets.QTableWidget):
    clear_delegate_buttons = globals().get('_clear_delegate_button_handles')
    if callable(clear_delegate_buttons):
        clear_delegate_buttons(tbl)
    policy = CFG.Config.table_runtime
    with table_runtime_state(tbl, CFG.TableRuntimeState.CLEARING, 'clear_tbl'):
        ctx = getattr(tbl, "_table_context", None)
        if ctx is not None and policy.dispose_table_context_on_clear:
            ctx.destroy()

        with block_signals_keep_state(tbl, tbl.horizontalHeader(), tbl.verticalHeader()):
            tbl.clear()
            tbl.setRowCount(0)
            tbl.setColumnCount(0)

def blink_widget_border(widget: QtWidgets.QWidget, blinks=3, delay=0.3,msg=None,clr:tuple|None=None):
    old_style = widget.styleSheet()
    if clr:
        r,g,b = clr
    else:
        r,g,b = (125,29,29)
    if msg:
        msgbox(msg)
    for _ in range(blinks):
        widget.setStyleSheet(f"border: 2px solid rgb({r},{g},{b});")
        QtWidgets.QApplication.processEvents()
        time.sleep(delay)
        widget.setStyleSheet(old_style)
        QtWidgets.QApplication.processEvents()
        time.sleep(delay)

def blink_obj_c(self, chislo_mig, obj, msg, koef=0.3,icon = QtWidgets.QMessageBox.Information):
    """icon = NoIcon, Question, Information, Warning, Critical """
    msgbox(msg)
    if  isinstance(obj,QtWidgets.QTableWidgetItem) :
        old_col = obj.background()
        font = obj.font()

        # msgBox.setFont(font) #25.08.25
        for _ in range(0, chislo_mig):
            obj.setBackground(QtGui.QColor(255, 144, 144))
            time.sleep(koef)
            self.repaint()
            obj.setBackground(old_col)
            time.sleep(koef)
            self.repaint()
        obj.setFont(font)
        return 
    if obj is None:
        print('Cust_Qt.blink_obj_c аргумент obj is None')
        return
    tepm = obj.styleSheet()
    font = obj.font()
    for _ in range(0, chislo_mig):
        obj.setStyleSheet("background-color: rgb(255, 144, 144);")
        time.sleep(koef)
        
        self.repaint()
        obj.setStyleSheet(tepm)
        time.sleep(koef)
        self.repaint()
    obj.setFont(font)
    return

def migat(self, obj, i: int, j: int, n: int = 2,msg=None,clr:tuple|None=None):
    if msg:
        msgbox(msg,time_life=2)
    delegate = FillTableDelegator.get_delegate(obj)
    idx = obj.model().index(i, j)
    rect = obj.visualRect(idx)
    if clr:
        r,g,b = clr
    else:
        r,g,b = (125,29,29)
    if delegate:
        for _ in range(n):
            delegate.temp_colors[(i, j)] = (r,g,b)
            obj.viewport().update(rect)
            self.repaint()
            time.sleep(0.5)
            delegate.temp_colors.pop((i, j), None)
            obj.viewport().update(rect)
            self.repaint()
            time.sleep(0.5)
    else:
        old_clr = obj.item(i, j).background().color()
        for _ in range(n):
            add_color_wtab_c(obj, i, j, r,g,b)
            self.repaint()
            time.sleep(0.5)
            obj.item(i, j).background().setColor(old_clr)
            self.repaint()
            time.sleep(0.5)
        obj.item(i, j).background().setColor(old_clr)

def migat_headers(self, obj: QTableWidget, columns: list[int], r: int, g: int, b: int, duration: int = 0.6, count: int = 2):
    def set_colors():
        old_bc = {}
        for col in columns:
            h_item = obj.horizontalHeaderItem(col)
            old_bc[col] = (h_item, h_item.background())
            h_item.setBackground(QtGui.QColor(r, g, b))
        return old_bc

    def reset_colors(headers):
        for col, (item, prev_background) in headers.items():
            item.setBackground(prev_background)
    for _ in range(count):
        headers = set_colors()
        self.repaint()
        time.sleep(duration)
        reset_colors(headers)
        self.repaint()
        time.sleep(duration)


def color_cell_wtable_c(wtabl, ima='', sod_text="", raven_text="", r=220, g=220, b=220, inventir=False):
    r = int(r)
    g = int(g)
    b = int(b)
    with QSignalBlocker(wtabl):
        try:
            if inventir == False:
                if ima != '':
                    for j in range(wtabl.columnCount()):
                        if wtabl.horizontalHeaderItem(j).text() == ima:
                            for i in range(wtabl.rowCount()):
                                if sod_text == "" and raven_text == "":
                                    if wtabl.item(i, j).text() == "":
                                        set_color_wtab_c(wtabl, i, j, r, g, b)
                                if sod_text != "":
                                    if sod_text in wtabl.item(i, j).text():
                                        set_color_wtab_c(wtabl, i, j, r, g, b)
                                if raven_text != "":
                                    if raven_text == wtabl.item(i, j).text():
                                        set_color_wtab_c(wtabl, i, j, r, g, b)
                                if sod_text == "*":
                                    set_color_wtab_c(wtabl, i, j, r, g, b)
                else:
                    for j in range(wtabl.columnCount()):
                        for i in range(wtabl.rowCount()):
                            if sod_text == "" and raven_text == "":
                                if wtabl.item(i, j).text() == "":
                                    set_color_wtab_c(wtabl, i, j, r, g, b)
                            if sod_text != "":
                                if sod_text in wtabl.item(i, j).text():
                                    set_color_wtab_c(wtabl, i, j, r, g, b)
                            if raven_text != "":
                                if raven_text == wtabl.item(i, j).text():
                                    set_color_wtab_c(wtabl, i, j, r, g, b)
                            if sod_text == "*":
                                set_color_wtab_c(wtabl, i, j, r, g, b)
            else:
                for j in range(wtabl.columnCount()):
                    for i in range(wtabl.rowCount()):
                        set_color_wtab_c(wtabl, i, j, r, g, b)
                r = 255
                g = 255
                b = 255
                if ima != '':
                    for j in range(wtabl.columnCount()):
                        if wtabl.horizontalHeaderItem(j).text() == ima:
                            for i in range(wtabl.rowCount()):
                                if sod_text == "" and raven_text == "":
                                    if wtabl.item(i, j).text() == "":
                                        set_color_wtab_c(wtabl, i, j, r, g, b)
                                if sod_text != "":
                                    if sod_text in wtabl.item(i, j).text():
                                        set_color_wtab_c(wtabl, i, j, r, g, b)
                                if raven_text != "":
                                    if raven_text == wtabl.item(i, j).text():
                                        set_color_wtab_c(wtabl, i, j, r, g, b)
                                if sod_text == "*":
                                    set_color_wtab_c(wtabl, i, j, r, g, b)
                else:
                    for j in range(wtabl.columnCount()):
                        for i in range(wtabl.rowCount()):
                            if sod_text == "" and raven_text == "":
                                if wtabl.item(i, j).text() == "":
                                    set_color_wtab_c(wtabl, i, j, r, g, b)
                            if sod_text != "":
                                if sod_text in wtabl.item(i, j).text():
                                    set_color_wtab_c(wtabl, i, j, r, g, b)
                            if raven_text != "":
                                if raven_text == wtabl.item(i, j).text():
                                    set_color_wtab_c(wtabl, i, j, r, g, b)
                            if sod_text == "*":
                                set_color_wtab_c(wtabl, i, j, r, g, b)
        except:
            print('Ошибка color_cell_wtable_c')

def value_of_selection_row_by_column_c(wtabl, ima):
    if wtabl.currentRow() == -1:
        return False
    for i in range(wtabl.columnCount()):
        if wtabl.horizontalHeaderItem(i).text() == ima:
            return wtabl.item(wtabl.currentRow(), i).text()
    msgbox(f'Не найдена колонка {ima}')
    return False


def write_value_selection_row_by_column_c(wtabl, ima, text):
    if wtabl.currentRow() == -1:
        return False
    for i in range(wtabl.columnCount()):
        if wtabl.horizontalHeaderItem(i).text() == ima:
            wtabl.item(wtabl.currentRow(), i).setText(text)
            return
    return False

def select_range(tbl,i,j,i2='',j2=''):
    if i2 == '':
        i2 = i
    if j2 == '':
        j2 = j
    tbl.setStyleSheet(
        'selection-color: rgb(4, 4, 4);selection-background-color: rgb(' + str(100) + ', ' + str(100) + ', ' + str(100) + ')')
    tbl.setCurrentCell(i,j)
    tbl.setRangeSelected(QtWidgets.QTableWidgetSelectionRange(i,j,i2,j2), True)
    positionCell = tbl.item(i, j)
    tbl.scrollToItem(positionCell)

def select_cell(tbl,i,j):
    #set_color_sort_cell_table_c(tbl)
    try:
        positionCell = tbl.item(i, j)
        tbl.scrollToItem(positionCell)
        tbl.setCurrentCell(i, j)
    except:
        pass

def nums_col_by_name_dict(table: QtWidgets.QTableWidget,
    forced_text: bool = False) -> dict[str, int]:#,data = False
    """
    Возвращает словарь {имя_колонки: её индекс} для QTableWidget.
    """

    def _to_plain_text(value) -> str:
        if value is None:
            return ""

        if isinstance(value, QtCore.QDate):
            return value.toString("yyyy-MM-dd")

        if isinstance(value, QtCore.QDateTime):
            return value.toString("yyyy-MM-dd HH:mm:ss")

        if isinstance(value, QtCore.QTime):
            return value.toString("HH:mm:ss")

        return str(value)

    """
        Возвращает словарь {имя_колонки: индекс}.

        forced_text:
            True  — использовать только визуальный текст заголовка
            False — сначала UserRole, потом text()
        """
    columns = {}

    for col in range(table.columnCount()):
        item = table.horizontalHeaderItem(col)

        if item is None:
            columns[f"col_{col}"] = col
            continue

        if forced_text:
            name = item.text()
        else:
            name = item.data(QtCore.Qt.UserRole)
            if name is None:
                name = item.text()
        #if not data:
        #    name = _to_plain_text(name)
        columns[name] = col
    return columns


def name_col_by_num(obj, num, not_found_val=None):
    if obj.metaObject().className() == 'QTableWidget':
        if obj.horizontalHeaderItem(num) != None:
            name = obj.horizontalHeaderItem(num).data(QtCore.Qt.UserRole)
            if name is None:
                name = obj.horizontalHeaderItem(num).text()
            return name

def num_col_by_name_c(obj, ima, not_found_val=None)->int|None:
    if obj.metaObject().className() == 'QTreeWidget':
        for i in range(obj.columnCount()):
            if obj.headerItem().text(i) == ima:
                return i

    if obj.metaObject().className() == 'QTableWidget':
        for i in range(obj.columnCount()):
            if obj.horizontalHeaderItem(i) != None:
                if obj.horizontalHeaderItem(i).text() == ima or obj.horizontalHeaderItem(i).data(QtCore.Qt.UserRole) == ima:
                    return i

        # QTreeView: доступ через модель и headerData()
    if obj.metaObject().className() == 'QTreeView' or obj.metaObject().className() == 'ExtTreeWidget':
        model = obj.model()
        if model is not None:
            for i in range(model.columnCount()):
                header_text = model.headerData(i, Qt.Horizontal)
                if header_text == ima:
                    return i

    return not_found_val

def set_val_tbl_by_name(tabl,row:int='',column_name:str='',val:str=''):
    if row == '':
        row = tabl.currentRow()
    for j in range(0, tabl.columnCount()):
        if tabl.horizontalHeaderItem(j) != None:
            name = tabl.horizontalHeaderItem(j).data(0)
            if name == column_name:
                tabl.item(row,j).setText(str(val))
                
def set_dict_line_form_tbl(tabl_bd:QTableWidget,row_data:dict,row:int =''):
    if row == '':
        row = tabl_bd.currentRow()
    for j in range(0, tabl_bd.columnCount()):
        if not tabl_bd.item(row, j) == None:
            if tabl_bd.horizontalHeaderItem(j) != None:
                nameHeader = tabl_bd.horizontalHeaderItem(j).data(0)
                if nameHeader in row_data:
                    tabl_bd.item(row, j).setText(row_data[nameHeader])
                    


def get_list_line_form_tbl(tabl_bd:QTableWidget) -> list:
    if tabl_bd.selectionMode() in (QTableWidget.SelectionMode.ExtendedSelection,
                                   QTableWidget.SelectionMode.ContiguousSelection,
                                   QTableWidget.SelectionMode.MultiSelection):
        # Получаем текущий стек вызовов
        stack_frames = inspect.stack()
        try:
            list_ich= [_.code_context for _ in stack_frames if 'currentItemChanged' in _.code_context[0]]
        except:
            list_ich = []
            print(f"unexpected error list_ich= [_.code_context for _ in stack_frames if 'currentItemChanged' in _.code_context[0]]")

        if len(list_ich):
            msgbox(f'Не применимо currentItemChanged и SelectionMode {tabl_bd.selectionMode()} в такой комбинации\nОбратиться к специалисту')
            list_rows = [tabl_bd.currentRow()]
        else:
            # Получаем все выбранные элементы
            selected_items = tabl_bd.selectedItems()
            # Получаем уникальные строки
            selected_rows = set()
            for item in selected_items:
                selected_rows.add(item.row())
            tabl_bd.currentRow()
            list_rows = sorted(selected_rows)
    else:
        list_rows = [tabl_bd.currentRow()]

    list_rez = []
    for num_row in list_rows:
        rez_dict= dict()
        for j in range(0, tabl_bd.columnCount()):
            text = ""
            if not tabl_bd.item(num_row,j) == None:
                text = tabl_bd.item(num_row, j).text()
            if tabl_bd.horizontalHeaderItem(j) != None:
                name = tabl_bd.horizontalHeaderItem(j).data(QtCore.Qt.UserRole)
                if not name:
                    name = tabl_bd.horizontalHeaderItem(j).text()
                if name in rez_dict:
                    name = name + "_" +str(j)
                rez_dict[name] = text
            else:
                rez_dict[str(j)] = text
        list_rez.append(rez_dict)
    return list_rez

def get_tree_current_row_dict(tree: QtWidgets.QTreeWidget) -> dict:
    item = tree.currentItem()
    if not item:
        return {}

    result = {}
    column_count = tree.columnCount()
    header = tree.headerItem()
    for col in range(column_count):
        # ключ из header
        key = header.data(col, QtCore.Qt.UserRole)
        if key is None:
            key = header.text(col) or col  # fallback
        value = item.text(col)              # значение в строке
        result[key] = value
    return result


def get_dict_line_form_tbl(tabl_bd:QTableWidget,row='') -> dict:
    if row == '':
        row = tabl_bd.currentRow()
    if row == -1:
        return dict()
    rez_dict = dict()
    for j in range(0, tabl_bd.columnCount()):
        text = ""
        if not tabl_bd.item(row, j) == None:
            text = tabl_bd.item(row, j).text()
        if tabl_bd.horizontalHeaderItem(j) != None:
            name = tabl_bd.horizontalHeaderItem(j).data(QtCore.Qt.UserRole)
            if not name:
                name = tabl_bd.horizontalHeaderItem(j).text()
            if name in rez_dict:
                name = name + "_" + str(j)
            rez_dict[name] = text
        else:
            rez_dict[str(j)] = text
    return rez_dict

def set_color_sort_cell_table_c(obj, r=100, g=240, b=100, SelectionRow=True):
    obj.setSelectionBehavior(SelectionRow)
    obj.setStyleSheet(
        'selection-color: rgb(4, 4, 4);selection-background-color: rgb(' + str(r) + ', ' + str(g) + ', ' + str(b) + ')')


def set_color_of_obj_c(obj, r=240, g=240, b=240):
    obj.setStyleSheet('background: rgb(' + str(r) + ', ' + str(g) + ', ' + str(b) + ');')

    
    
def set_color_text_of_object_c(obj, r=240, g=240, b=240):
    obj.setStyleSheet('color: rgb(' + str(r) + ', ' + str(g) + ', ' + str(b) + ');')

def statusbar_text(self, text = '', font_size = 20, otstup = 8, text_color = 'black', bold = True,text_align="right",timer:int|None=None):
    bar:QtWidgets.QStatusBar = self.statusBar()
    if text_color is None:
        bar.ensurePolished()
        background = bar.palette().color(bar.backgroundRole())
        if background.alpha() == 0:
            background = get_mainwindow_background_color(self)
        r, g, b, _ = background.getRgb()
        luminance = 0.299 * r + 0.587 * g + 0.114 * b
        text_color = 'white' if luminance < 128 else 'black'
    font_tip = 'normal'
    if bold:
        font_tip = 'bold'
    style = f"QStatusBar {{padding: {otstup}px;color: {text_color};font-weight: {font_tip};text-align: {text_align};}}"
    if bar.styleSheet() != style:
        bar.setStyleSheet(style)
    if timer:
        bar.showMessage(text,msecs=timer)
    else:
        bar.showMessage(text)
    
def list_from_cmb_c(obj):
    rez = []
    for i in range(obj.count()):
        rez.append(obj.itemText(i))
    return   rez
            
            
def list_from_wtabl_c(obj, sep='', hat_c=False, only_visible=False, rez_dict=False, only_visible_columns = False,
                      only_current_row=False,get_user_data=True):
    spisok = []
    if obj == None:
        return []
    if rez_dict:
        hat_c = True
    if hat_c == True:
        s = []
        for j in range(0, obj.columnCount()):
            fl_column = True
            if only_visible_columns:
                if obj.isColumnHidden(j):
                    fl_column = False
            if fl_column:
                if obj.horizontalHeaderItem(j) != None:
                    header_name = obj.horizontalHeaderItem(j).data(QtCore.Qt.UserRole)
                    if not  header_name or not get_user_data:
                        header_name = obj.horizontalHeaderItem(j).text()
                    s.append(header_name)
                else:
                    s.append('')
        if sep == '':
            spisok.append(s)
        else:
            spisok.append(sep.join(s))
    current_row = obj.currentRow()
    for i in range(0, obj.rowCount()):
        fl_write = True
        if only_visible:
            if obj.isRowHidden(i):
                fl_write = False
        if only_current_row:
            fl_write = False
            if i == current_row:
                fl_write = True
        if fl_write:
            s = []
            for j in range(0, obj.columnCount()):
                fl_column = True
                if only_visible_columns:
                    if obj.isColumnHidden(j):
                        fl_column = False
                if fl_column:
                    cell = obj.cellWidget(i, j) # 19.06.2025 (Извлечения вложенных таблиц)
                    if isinstance(cell, QtWidgets.QTableWidget):
                        s.append(list_from_wtabl_c(cell, sep, hat_c, only_visible, rez_dict, only_visible_columns, only_current_row))
                    elif obj.item(i, j) != None:
                        s.append(obj.item(i, j).data(0))
                    else:
                        s.append("")
            if sep == '':
                spisok.append(s)
            else:
                spisok.append(sep.join(s))
                
    if rez_dict:
        spisok = F.list_to_dict(spisok)
    return spisok


def font_size(obj, kol: int, size: int):
    font = QtGui.QFont()
    font.setPointSize(int(size))
    for i in range(0, obj.rowCount()):
        obj.item(i, kol).setFont(font)
    obj.setItemDelegate(FontDelegate(obj))

def font_cell_size_format(obj, i: int, j: int, size: int = None, bold: bool = None,underline: bool = None,
                          italic: bool = None,strike_out: bool = None):

    font = obj.item(i, j).font()
    if size is not None and size:
        font.setPointSize(int(size))
    if bold is not None:
        font.setBold(bold)
    if underline is not None:
        font.setUnderline(underline)
    if italic is not None:
        font.setItalic(italic)
    if strike_out is not None:
        font.setStrikeOut(strike_out)
    obj.item(i, j).setFont(font)

    #obj.setItemDelegate(FontDelegate(obj)) 23.03.2026 ломает цвет фона

def add_color_wtab(obj, i, j, r:int, g:int, b:int):
    if obj.item(i, j) == None:
        return
    izr = obj.item(i, j).background().color().red()
    izg = obj.item(i, j).background().color().green()
    izb = obj.item(i, j).background().color().blue()
    
    izr -=g
    izr -=b
    
    izg -=r
    izg -=b
    
    izb -=r
    izb -=g
    
    if izr < 0:
        izr = 255 - g
    if izg < 0:
        izg = 255 - g
    if izb < 0:
        izb = 255 - b
    obj.item(i, j).setBackground(QtGui.QColor(izr, izg, izb))

def add_color_wtab_c(obj, i, j, r, g, b):
    if obj.item(i, j) == None:
        return
    r = int(r)
    g = int(g)
    b = int(b)
    """    max_col = 0
    max_col = r if r > max_col else max_col
    max_col = g if g > max_col else max_col
    max_col = b if b > max_col else max_col
    
    r = max_col - r
    g = max_col - g
    b  =max_col - b"""
    
    izr = obj.item(i, j).background().color().red()
    izg = obj.item(i, j).background().color().green()
    izb = obj.item(i, j).background().color().blue()
    if izr == 0:
        izr = 255
    if izg == 0:
        izg = 255
    if izb == 0:
        izb = 255

    nr = izr - r
    if nr < 0:
        nr = 0
    if nr > 255:
        nr = 255
    ng = izg -g
    if ng < 0:
        ng = 0
    if ng > 255:
        ng = 255
    nb = izb - b
    if nb < 0:
        nb = 0
    if nb > 255:
        nb = 255
    obj.item(i, j).setBackground(QtGui.QColor(nr, ng, nb))

def get_all_cust_properties(tbl:QtWidgets.QTableWidget|QtWidgets.QTableWidgetItem|TableContext)->dict[str,str]:
    if isinstance(tbl,TableContext):
        obj = tbl.tbl
    else:
        obj = tbl
    props = {}
    for name in obj.dynamicPropertyNames():
        name = bytes(name).decode()  # QByteArray -> str
        props[name] = obj.property(name)
    return props

def getCustData(obj:QtWidgets.QTableWidget|QtWidgets.QTableWidgetItem, row: int = None, column: int = None,
                modifier:int|str=100):
    """
    Возвращает данные из Qt.UserRole.
    - Если obj — QTableWidgetItem, читает из него.
    - Если obj — QTableWidget, читает из item(row, column).
    - Если obj — verticalHeaderItem или horizontalHeaderItem, читает из него.
    """
    # если это сам item

    if isinstance(obj, QTableWidgetItem):
        role = Qt.UserRole
        if modifier:
            role = Qt.UserRole + modifier
        return obj.data(role )

    # если это таблица
    if isinstance(obj, QTableWidget):
        if row is None or column is None:
            if obj.property(f'_custData_{modifier}') is not None:
                return obj.property(f'_custData_{modifier}')
            else:
                return None
        item = obj.item(row, column)
        if item is None:
            return None
        return item.data(role)
    raise TypeError(f"Недопустимый тип: {type(obj).__name__}")


def save_selection(tbl: QtWidgets.QTableWidget):
    ranges = tbl.selectedRanges()
    if ranges:
        val = [(r.topRow(), r.leftColumn(), r.bottomRow(), r.rightColumn()) for r in ranges]
        tbl.setProperty(
            '_saved_selected_ranges',
            val)
        #print(f'_saved_selected_ranges {val}')
        tbl.setProperty('_saved_current_cell', None)
    else:
        row = tbl.currentRow()
        col = tbl.currentColumn()
        if row >= 0 and col >= 0:
            tbl.setProperty('_saved_current_cell', (row, col))
            #print(f'_saved_selected_ranges {(row, col)}')
        else:
            tbl.setProperty('_saved_current_cell', None)
        tbl.setProperty('_saved_selected_ranges', None)


def restore_selection(tbl: QtWidgets.QTableWidget):
    with table_runtime_state(tbl, CFG.TableRuntimeState.RESTORING_SELECTION, 'restore_selection'):
        with block_signals_keep_state(tbl):
            ranges = tbl.property('_saved_selected_ranges')
            if ranges: # 20.04.2026
                if tbl.selectionBehavior() == QtWidgets.QAbstractItemView.SelectionBehavior.SelectRows:
                    for top, left, bottom, right in ranges:
                        if bottom < tbl.rowCount() and right < tbl.columnCount():
                            tbl.setRangeSelected(
                                QtWidgets.QTableWidgetSelectionRange(
                                    top, left, bottom, right
                                ),
                                True
                            )
                else:
                    for top, left, bottom, right in ranges:
                        if bottom < tbl.rowCount() and right < tbl.columnCount():
                            tbl.setRangeSelected(
                                QtWidgets.QTableWidgetSelectionRange(
                                    top, left-1, bottom, right-1
                                ),
                                True
                            )
                    # current — верхняя левая ячейка первого диапазона
                    top, left, _, _ = ranges[0]
                    tbl.setCurrentCell(top, left-1)
                    #print(f'restore_selection {(top, left)}')
            else:
                saved = tbl.property('_saved_current_cell')
                if saved:
                    row, col = saved
                    if row < tbl.rowCount() and col < tbl.columnCount():
                        tbl.setCurrentCell(row, col-1)




@contextmanager
def block_all_obj_resize(app_self):
    try:
        app_self._fl_block_all_obj_resize = True
        yield app_self
    finally:
        app_self._fl_block_all_obj_resize = False
        
    
    
@contextmanager
def table_updating(tbl_inn: QtWidgets.QTableWidget | TableContext, hide_table: bool = True):
    """
    Контекст для безопасного обновления таблицы:
    - блокирует сигналы таблицы и виджетов в ячейках
    - опционально скрывает таблицу, чтобы избежать мерцания
    - сохраняет и восстанавливает выделение
    - сохраняет позицию скролла
    Поддержка TableContext: если передан объект TableContext, используется tbl.tbl
    """
    tbl = _as_table(tbl_inn)
    if tbl is None:
        yield tbl_inn
        return

    policy = CFG.Config.table_runtime
    scrollbar_v, scrollbar_h = tbl.verticalScrollBar(), tbl.horizontalScrollBar()
    scroll_pos_v = scrollbar_v.value() if scrollbar_v else 0
    scroll_pos_h = scrollbar_h.value() if scrollbar_h else 0

    # Сохраняем состояние сортировки
    was_sorting = tbl.isSortingEnabled()

    was_visible = tbl.isVisible()
    widgets_to_block = []

    # Проверяем, не стоит ли уже внешний freeze
    is_outer_freeze = is_table_updating(tbl)
    token = _begin_table_state(tbl, CFG.TableRuntimeState.UPDATING, 'table_updating')
    signal_cm = None

    try:
        if not is_outer_freeze:
            signal_objects = []
            if policy.block_table_signals:
                signal_objects.append(tbl)
            if policy.block_header_signals:
                signal_objects.extend([tbl.horizontalHeader(), tbl.verticalHeader()])

            if hide_table and policy.block_cell_widget_signals:
                for row in range(tbl.rowCount()):
                    for col in range(tbl.columnCount()):
                        widget = tbl.cellWidget(row, col)
                        if widget and widget.isVisible():
                            signal_objects.append(widget)

            signal_cm = block_signals_keep_state(*signal_objects)
            signal_cm.__enter__()

            tbl.setSortingEnabled(False)
            tbl.setUpdatesEnabled(False)
            if hide_table:
                tbl.setVisible(False)
            if policy.restore_selection:
                save_selection(tbl)

        yield tbl

    finally:
        try:
            if not is_outer_freeze:
                if policy.restore_selection:
                    restore_selection(tbl)

                tbl.setUpdatesEnabled(True)
                tbl.setSortingEnabled(was_sorting)
                if hide_table:
                    tbl.setVisible(True)

                if policy.force_viewport_update:
                    tbl.updateGeometries()
                    tbl.viewport().update()

                if policy.repaint_on_exit:
                    tbl.repaint()

                if policy.restore_scroll:
                    if scroll_pos_v:
                        QtCore.QTimer.singleShot(0, lambda: scrollbar_v.setValue(scroll_pos_v))
                    if scrollbar_h:
                        QtCore.QTimer.singleShot(0, lambda: scrollbar_h.setValue(scroll_pos_h))

                if policy.process_events_on_exit:
                    QtWidgets.QApplication.processEvents()
        finally:
            if signal_cm is not None:
                signal_cm.__exit__(None, None, None)
            _end_table_state(token)

def set_table_colorful_edit(tbl: QtWidgets.QTableWidget,val:bool=True):
    tbl.setProperty('_colorful_edit', val)

def is_table_colorful_edit(tbl: QtWidgets.QTableWidget) -> bool:
    """возвращает True, если таблица автоподкрашивается при редактировании"""
    return bool(tbl.property('_colorful_edit'))

def is_table_not_active(tbl: QtWidgets.QTableWidget|QtWidgets.QHeaderView) -> bool:
    if isinstance(tbl, QtWidgets.QHeaderView):
        tbl = tbl.parent()
    if not isinstance(tbl, QtWidgets.QTableWidget):
        return False
    # Проверяем, что мышь над таблицей
    under =  tbl.underMouse()
    if under:
        #print(f'Левая кнопка нажата И курсор над таблицей {tbl.objectName()}')
        pass
    return not under

def is_table_updating(tbl: QtWidgets.QTableWidget|QtWidgets.QHeaderView) -> bool:
    """возвращает True, если таблица сейчас находится в runtime-состоянии перестройки"""
    tbl = _as_table(tbl)
    if tbl is None:
        return False
    return table_runtime_depth(tbl) > 0 or bool(tbl.property('_updating_table') or False)

def setCustData(item:QTableWidgetItem|QTableWidget,data,replace_text=True,modifier:int|str=100):

    if isinstance(item, QTableWidget):
        item.setProperty(f'_custData_{modifier}', data)

    if isinstance(item, QTableWidgetItem):
        role = Qt.UserRole
        if modifier:
            role = Qt.UserRole + modifier
        item.setData(role, data)
        basic_types = (int, float, str, bool, bytes, tuple, list, dict, set)
        if isinstance(data, basic_types):
            if replace_text:
                item.setText(str(data))
        else:
            candidates = ["tooltip", "toolTip", "hint", "description", "help",'comment']

            tooltip_attr = next((name for name in candidates if hasattr(data, name)), None)

            if tooltip_attr:
                value = getattr(data, tooltip_attr)
                item.setToolTip(value)

            if replace_text:
                candidates = ["name"]

                name_attr = next((name for name in candidates if hasattr(data, name)), None)

                if name_attr:
                    value = getattr(data, name_attr)
                    item.setText(value)
                else:
                    item.setText(str(data))


def set_color_wtab_c(obj, i, j, r, g, b,a=255):
    with QSignalBlocker(obj):
        r = int(r)
        g = int(g)
        b = int(b)
        if obj.item(i, j):
            obj.item(i, j).setBackground(QtGui.QColor(r, g, b, a))

def set_color_header_wtab_horisontal_c(obj, j, r, g, b):
    with QSignalBlocker(obj.horizontalHeader()):
        r = int(r)
        g = int(g)
        b = int(b)
        #obj.horizontalHeaderItem(j).setBackgroundColor(QtGui.QColor(r, g, b))
        item = obj.horizontalHeaderItem(j)
        if item == None:
            return
        item.setBackground(QtGui.QColor(r, g, b))
        obj.setHorizontalHeaderItem(j, item)

def set_color_header_wtab_vertical_c(obj, j, r, g, b):
    r = int(r)
    g = int(g)
    b = int(b)
    #obj.horizontalHeaderItem(j).setBackgroundColor(QtGui.QColor(r, g, b))
    item = obj.verticalHeaderItem(j)
    item.setBackground(QtGui.QColor(r, g, b))
    obj.setVerticalHeaderItem(j, item)

def set_color_text_header_wtab_horisontal_c(obj, j, r, g, b, size= 10, blod=False,):
    with QSignalBlocker(obj.horizontalHeader()):
        header = obj.horizontalHeader()
        item = obj.horizontalHeaderItem(j)
        if not item:
            return

        fnt = item.font()
        fnt.setPointSize(size)
        fnt.setBold(blod)

        item.setFont(fnt)
        item.setForeground(QtGui.QColor(r, g, b))

        obj.setHorizontalHeaderItem(j, item)

def set_color_text_header_wtab_vertical_c(obj, j, r, g, b, size= 10, blod=False,italic: bool = False,
                                          underLine : bool =False, stretch:int = 100, weight:int|None = None ,
                                          font_name:str|None = None):
    """

    :param obj:
    :param j:
    :param r:
    :param g:
    :param b:
    :param size:
    :param blod:
    :param italic:
    :param underLine:
    :param stretch: setStretch() - растяжение/сжатие шрифта
            Значения от 0 до 100 (проценты):

        50 = UltraCondensed (ультра-сжатый)
        62 = ExtraCondensed (экстра-сжатый)
        75 = Condensed (сжатый)
        87 = SemiCondensed (полусжатый)
        100 = Normal (обычный, значение по умолчанию)
        112 = SemiExpanded (полурасширенный)
        125 = Expanded (расширенный)
        150 = ExtraExpanded (экстра-расширенный)
        200 = UltraExpanded (ультра-расширенный)
    :param weidth:
        font.setWeight(0)   # Thin - самый тонкий
        font.setWeight(50)  # Normal - обычный
        font.setWeight(75)  # Bold - жирный
        font.setWeight(99)  # Black - максимальный
    :param font_name:
    :return:
    """
    r = int(r)
    g = int(g)
    b = int(b)
    with QSignalBlocker(obj.verticalHeader()):
        fnt:QtGui.QFont = obj.verticalHeader().font()
        fnt.setPointSize(int(size))
        fnt.setBold(blod)
        fnt.setItalic(italic)
        fnt.setUnderline(underLine)
        fnt.setStretch(stretch)
        if font_name:
            fnt.setStyleName(font_name)
        if weight:
            fnt.setWeight(weight)
        #obj.horizontalHeaderItem(j).setBackgroundColor(QtGui.QColor(r, g, b))
        item = obj.verticalHeaderItem(j)
        item.setForeground(QtGui.QColor(r, g, b))
        item.setFont(fnt)
        obj.setVerticalHeaderItem(j, item)

def set_font_color_wtab_c(obj, i, j, r='', g='', b='',a = 255):
    with QSignalBlocker(obj):
        if r == '' or g == '' or b == '':
            pass
        else:
            r = int(r)
            g = int(g)
            b = int(b)
            a = int(a)
            obj.item(i, j).setForeground(QtGui.QColor(r, g, b,a))

def set_color_row_wtab_c(obj, i, r, g, b,a=255):
    for j in range(obj.columnCount()):
        obj.item(i, j).setBackground(QtGui.QColor(r, g, b,a))

def highlight_tree_values_c(obj, kol, text, korr=0):
    flag_naid = False
    it = QtWidgets.QTreeWidgetItemIterator(obj)
    buf = None
    while it.value():
        if it.value().text(kol) == text or flag_naid == True:
            flag_naid = True
            if korr == -1:
                if buf == None:
                    obj.setCurrentItem(it.value())
                else:
                    obj.setCurrentItem(buf)
                return
            if korr == 0:
                obj.setCurrentItem(it.value())
                return
        if flag_naid == True:
            korr = korr - 1
        buf = it.value()
        it += 1

    return False


def highlight_tree_number_c(obj, nom):
    it = QtWidgets.QTreeWidgetItemIterator(obj)
    while it.value():
        nom -= 1
        if nom == 0:
            currentItem = it.value()
            obj.setCurrentItem(currentItem)
            return
        it += 1
    return False


def cells(x, y, obj):
    nom_dse = obj.model().index(x, y).data()
    return nom_dse


def fill_progress_c(self, wtabl, nom_kol_prog, hat_c=True, isp_summ=True, isp_poc=True,margin=0):
    """ if isp_summ == True , nom_kol_prog must have  max_summ|summ"""
    nach = 1 if hat_c == True else 0
    sp_rez = list_from_wtabl_c(wtabl, hat_c=True)
    if isp_summ == False:
        max = 0
        for i in range(nach, len(sp_rez)):
            if max < F.valm(sp_rez[i][nom_kol_prog]):
                max = F.valm(sp_rez[i][nom_kol_prog])
        for i in range(nach, len(sp_rez)):
            sp_rez[i][nom_kol_prog] = str(max) + "|" + str(sp_rez[i][nom_kol_prog])
        max+=1
        
    for i in range(nach, len(sp_rez)):
        # Создаем QProgressBar
        if nom_kol_prog < len(sp_rez[i]) and "|" in sp_rez[i][nom_kol_prog]:
            max_summ, summ = sp_rez[i][nom_kol_prog].split('|')
            max_summ = F.valm(max_summ)
            summ = F.valm(summ)
            progress = QtWidgets.QProgressBar()
            if max_summ == 0:
                proc = 0
            else:
                proc = round(summ / max_summ * 100,2)
            # Формат вывода: 10.50%
            if isp_poc == True:
                if proc > 100:
                    proc = 100
                progress.setMaximum(100)
                progress.setValue(int(proc))
                progress.setFormat(f'{proc}%')
                progress.setMinimum(0)
                
                r = 253 - proc * 2.5
                g = 0 + proc * 2.5
                progress.setStyleSheet("""QProgressBar {
                                        border: 2px solid grey;
                                        border-radius: 5px;
                                        text-align: center;
                                            }\n"""  
                                       
                                       "QProgressBar::chunk "
                                       "{"
                                       f"background-color: rgb({r}, {g}, 30);"
                                       "width: 20px;"
                                       f"margin: {margin}px;"
                                       "}")
            else:
                progress.setValue(int(proc))
                progress.setMinimum(0)
                progress.setMaximum(100)
                progress.setFormat(str(summ) + '/' + str(max_summ))
                r = 253 - proc * 2.5
                g = 0 + proc * 2.5
                progress.setStyleSheet("QProgressBar::chunk "
                                       "{"
                                       f"background-color: rgb({r}, {g}, 30);"
                                       "width: 10px;"
                                       f"margin: {margin}px;"
                                       "}")
            progress.setGeometry(200, 100, 200, 30)
            progress.setTextVisible(True)

            progress.setFont(QtGui.QFont('MS Shell Dlg 2', 16))
            progress.setAlignment(QtCore.Qt.AlignCenter)
            # cellinfo2 = QtWidgets.QTableWidgetItem(spisok_chasov[item])
            # self.ui.tableWidget_vibor_imeni_sla_nar.setItem(item, 0, cellinfo2)
            # Добавляем виджет в ячейку.
            wtabl.setCellWidget(i - 1, nom_kol_prog, progress)
            chislo = str(proc)
            cellinfo = QtWidgets.QTableWidgetItem(chislo)
            wtabl.setItem(i - 1, nom_kol_prog, cellinfo)
            wtabl.item(i - 1, nom_kol_prog).setText(sp_rez[i][nom_kol_prog])
            #print(sp_rez[i][nom_kol_prog])


def f_dialog_name(obj, text, putt, filtr, one=True):
    if putt == "":
        putt = os.path.expanduser('~')
    if one == True:
        ima = QtWidgets.QFileDialog.getOpenFileName(obj, text, putt, filtr)[0]
        ima = os.path.normpath(ima)
    else:
        ima = QtWidgets.QFileDialog.getOpenFileNames(obj, text, putt, filtr)[0]
        for i in range(len(ima)):
            ima[i] = os.path.normpath(ima[i])
    return ima


def f_dialog_save(obj, text, putt, filtr):
    """filtr = Images (*.png *.xpm *.jpg);;Text files (*.txt);;XML files (*.xml)"""
    ima = QtWidgets.QFileDialog.getSaveFileName(obj, text, putt, filtr)[0]
    ima = os.path.normpath(ima)
    return ima


def getDirectory(self, path):  # <-----
    path = os.path.normpath(path)
    dirlist = QtWidgets.QFileDialog.getExistingDirectory(self, "Выбрать папку", path)
    dirlist = os.path.normpath(dirlist)
    return dirlist

def tbl_set_val_wo_signal(tbl:QTableWidget,i:int,j:int,val):
    # Получаем указатель на данные элемента
    item = tbl.item(i, j)
    with QSignalBlocker(tbl):  # Контекстный менеджер
        item.setText(val)

def use_CSS_c(spis):
    tmp_dict = dict()
    rez = []
    try:
        for i in range(len(spis)):
            if spis[i] == '' or '{' in spis[i]:
                nach = i
                break
            if spis[i][0] == '$':
                tmp_dict[spis[i].split(' = ')[0]] = spis[i].split(' = ')[1].split(';')[0]

        for key in tmp_dict.keys():
            if '#' in tmp_dict[key]:
                tmp_dict[key] = f'rgb{F.hex_to_rgb(tmp_dict[key][1:])}'

        for i in range(nach,len(spis)):
            for key in tmp_dict.keys():
                spis[i] = spis[i].replace(key, tmp_dict[key])
            rez.append(spis[i])
    except:
        return ''
    return rez




def addline_w(item, i, j, slov):
    line = QtWidgets.QLineEdit()
    line.setStyle(item.style())
    # Создаём QCompleter, в который устанавливаем список, а также указатель на родителя
    completer = QtWidgets.QCompleter(slov, line)
    line.setCompleter(completer)
    item.setCellWidget(i, j, line)
    return

class ComboItemDelegate(QStyledItemDelegate):
    def sizeHint(self, option, index):
        size = super().sizeHint(option, index)
        size.setHeight(32)  # высота каждой строки
        return size


def add_table(item, i, j, spis_spiskov, set_editeble_col_nomera={}, visota = 10, show_horizontalHeader=True, show_verticalHeader=True):
    table = QtWidgets.QTableWidget()
    # table.setStyle(item.style())
    # Создаём QCompleter, в который устанавливаем список, а также указатель на родителя
    # completer = QtWidgets.QCompleter(spis_spiskov, table)
    # table.setCompleter(completer)
    table.setColumnCount(len(spis_spiskov[0]))
    table.setRowCount(len(spis_spiskov))
    for row in range(0, len(spis_spiskov)):
        for kol in range(0, len(spis_spiskov[row])):
            cellinfo = QtWidgets.QTableWidgetItem(str(spis_spiskov[row][kol]))
            if set_editeble_col_nomera != {'*'}:
                if kol not in set_editeble_col_nomera:
                    # Только для чтения
                    cellinfo.setFlags(QtCore.Qt.ItemIsSelectable | QtCore.Qt.ItemIsEnabled)
            table.setItem(row, kol, cellinfo)
            table.horizontalHeader().setStretchLastSection(True)
            table.verticalHeader().setStretchLastSection(True)
            table.setRowHeight(row, visota)
            table.verticalHeader().setVisible(show_verticalHeader)
            table.horizontalHeader().setVisible(show_horizontalHeader)
    item.setCellWidget(i, j, table)
    return

def add_combobox(self = '', table = '', i=0, j=0, list=[], first_void=True,  conn_func = '', editable = False,
                 name_flag = None,list_tooltips=[], list_data=[],return_data=False,current_text=None,addit_data='_None',
                 enabled:bool = True):
    if current_text is None:
        current_text = table.item(i,j).text()
    combo = QtWidgets.QComboBox()
    combo.wheelEvent = lambda event: None
    fl = False


    combo.setItemDelegate(ComboItemDelegate(combo))

    font = combo.font()
    font.setPointSize(10)
    combo.setFont(font)
    combo.view().setFont(font)

    if conn_func != '':
        signal = combo.activated[str]
        get_value = lambda text: text
        if return_data:
            if len(list) != len(list_data):
                raise ValueError(f'add_combobox len(list) != len(list_data)')
            signal = combo.activated[int]
            get_value = lambda i: combo.itemData(i)

        def make_handler(self=self, row=i, col=j, flag=name_flag):
            def handler(arg):
                value = get_value(arg)
                if self == '':
                    if flag is not None:
                        if addit_data == '_None':
                            conn_func(value, row, col, flag)
                        else:
                            conn_func(value, row, col, flag, addit_data)
                    else:
                        if addit_data == '_None':
                            conn_func(value, row, col)
                        else:
                            conn_func(value, row, col, addit_data)
                else:
                    if flag is not None:
                        if addit_data == '_None':
                            conn_func(self, value, row, col, flag)
                        else:
                            conn_func(self, value, row, col, flag, addit_data)
                    else:
                        if addit_data == '_None':
                            conn_func(self, value, row, col)
                        else:
                            conn_func(self, value, row, col, addit_data)

            return handler

        signal.connect(make_handler())

    if first_void:
        combo.addItem("")
    if type(list) == type(dict()):
        _ = 0
        koef = 0
        if first_void:
            koef = 1
        for iter_combo, key in enumerate(list):
            combo.addItem(key)

            if return_data:
                combo.setItemData(_ + koef, list_data[iter_combo], QtCore.Qt.UserRole)

            if len(list_tooltips) == len(list):
                index = combo.count() - 1
                combo.setItemData(index, list_tooltips[iter_combo], QtCore.Qt.ToolTipRole)
            else:
                if isinstance(list[key], str):
                    combo.setItemData(_ + koef, list[key], QtCore.Qt.ToolTipRole)

            if key == current_text:
                fl = True
            _+=1
    else:
        for iter_combo, item in enumerate(list):
            combo.addItem(item)
            if len(list_tooltips) == len(list):
                index = combo.count() - 1
                combo.setItemData(index, list_tooltips[iter_combo], QtCore.Qt.ToolTipRole)
            if return_data:
                index = combo.count() - 1
                combo.setItemData(index, list_data[iter_combo], QtCore.Qt.UserRole)
            if item == current_text:
                fl = True
    old_widget = table.cellWidget(i, j)
    if old_widget:
        old_widget.deleteLater()
    table.setCellWidget(i, j, combo)
    if first_void:
        combo.setCurrentIndex(0)
    if fl:
        combo.setCurrentText(current_text)

    combo.setEditable(editable)
    combo.setEnabled(enabled)
    return combo #22.08.25

def add_plaintext(self='', table='', i=0, j=0, conn_func='',
                  name_flag=None, addit_data='_None',
                  current_text=None, placeholder='', read_only=False):

    if current_text is None:
        item = table.item(i, j)
        current_text = item.text() if item else ''

    edit = QtWidgets.QPlainTextEdit()
    edit.setPlainText(current_text)

    if placeholder:
        edit.setPlaceholderText(placeholder)

    if read_only:
        edit.setReadOnly(True)

    if conn_func != '':
        def make_handler(self=self, row=i, col=j, flag=name_flag):
            def handler(text):
                if self == '':
                    if flag is not None:
                        if addit_data == '_None':
                            conn_func(text, row, col, flag)
                        else:
                            conn_func(text, row, col, flag, addit_data)
                    else:
                        if addit_data == '_None':
                            conn_func(text, row, col)
                        else:
                            conn_func(text, row, col, addit_data)
                else:
                    if flag is not None:
                        if addit_data == '_None':
                            conn_func(self, text, row, col, flag)
                        else:
                            conn_func(self, text, row, col, flag, addit_data)
                    else:
                        if addit_data == '_None':
                            conn_func(self, text, row, col)
                        else:
                            conn_func(self, text, row, col, addit_data)
            return handler

        _handler = make_handler()
        _orig_focus_out = edit.focusOutEvent

        def on_focus_out(event):
            _handler(edit.toPlainText())
            _orig_focus_out(event)

        edit.focusOutEvent = on_focus_out

    old_widget = table.cellWidget(i, j)
    if old_widget:
        old_widget.deleteLater()

    table.setCellWidget(i, j, edit)
    return edit

def add_check_box_switcher(table, i, j, val=False, conn_func_checked_row_col=None, self_obj=None, enabled=True):
    switch = Check_box_switcher(checked=val)
    switch.setEnabled(enabled)

    if conn_func_checked_row_col:
        def callback(checked, row=i, col=j):
            if self_obj is None:
                conn_func_checked_row_col(table,checked, row, col)
            else:
                conn_func_checked_row_col(self_obj,table, checked, row, col)
        switch.stateChanged.connect(lambda state: callback(state == QtCore.Qt.Checked))

    # контейнер для центрирования
    row_height = table.rowHeight(i)
    margin_top = max(0, ((row_height - 4 - switch.height()) // 2))

    cell_widget = QtWidgets.QWidget()
    layout = QtWidgets.QHBoxLayout(cell_widget)
    layout.addWidget(switch)
    layout.setContentsMargins(0, margin_top, 0, 0)
    layout.setAlignment(QtCore.Qt.AlignLeft | QtCore.Qt.AlignTop)
    cell_widget.setLayout(layout)

    table.setCellWidget(i, j, cell_widget)


def add_check_box(table, i, j, trisate=False, val=False, conn_func_checked_row_col='', self_obj=None, enabled=True,
                  text:str= '',
                  **kwargs
                  ):
    if 'self' in kwargs:# 12.02.2026 Обратная совместимость / self=self_obj переименование
        self_obj = kwargs['self']
    check = QtWidgets.QCheckBox()
    check.setTristate(trisate)
    check.setChecked(val)
    check.setEnabled(enabled)
    if text:
        check.setText(text)
    if conn_func_checked_row_col:
        if self_obj is None:
            check.clicked.connect(lambda checked, row=i, col=j: conn_func_checked_row_col(checked,row,col))
        else:
            check.clicked.connect(lambda checked, row=i, col=j: conn_func_checked_row_col(self_obj,checked,row,col))

    table.setCellWidget(i, j, check)


    
def add_label_link(object_tbl, i,j, file, name,conn_func_label_link=None,parent_self=None):
    lbl = QtWidgets.QLabel()

    lbl.setOpenExternalLinks(True)
    lnk = urllib.parse.quote(f'{file}')
    linkTemplate = rf'<a href={lnk}>{name}</a>'
    lbl.setText(linkTemplate)
    lbl.setOpenExternalLinks(False)
    #alignment = object_tbl.item(i, j).textAlignment()
    lbl.setAlignment(Qt.AlignLeft | Qt.AlignVCenter) 
    lbl.setAutoFillBackground(True)

    object_tbl.setCellWidget(i, j, lbl)
    if conn_func_label_link:
        if parent_self:
            lbl.linkActivated.connect(lambda: conn_func_label_link(lnk, i, j, name, file,parent_self))
        else:
            lbl.linkActivated.connect(lambda : conn_func_label_link(lnk, i,j,name,file))


def _button_qcolor(value):
    if value in (None, ''):
        return None
    if isinstance(value, QtGui.QColor):
        color = QtGui.QColor(value)
    elif isinstance(value, (tuple, list)):
        color = QtGui.QColor(*value)
    else:
        color = QtGui.QColor(str(value))
    return color if color.isValid() else None


def _delegate_button_registry(table: QtWidgets.QTableWidget, create: bool = False) -> dict:
    registry = getattr(table, _DELEGATE_BUTTON_REGISTRY_ATTR, None)
    if registry is None and create:
        registry = {}
        setattr(table, _DELEGATE_BUTTON_REGISTRY_ATTR, registry)
    return registry if registry is not None else {}


def _delegate_button_from_item(item: QtWidgets.QTableWidgetItem | None):
    if item is None:
        return None
    table = item.tableWidget()
    if table is None:
        return None
    key = item.data(ITEM_BUTTON_HANDLE_ROLE)
    if key is None:
        return None
    return _delegate_button_registry(table).get(key)


def _delegate_button_from_index(index: QtCore.QModelIndex, table: QtWidgets.QTableWidget):
    if not index.isValid():
        return None
    key = index.data(ITEM_BUTTON_HANDLE_ROLE)
    if key is None:
        return None
    return _delegate_button_registry(table).get(key)


def _clear_delegate_button_handles(table: QtWidgets.QTableWidget):
    registry = getattr(table, _DELEGATE_BUTTON_REGISTRY_ATTR, None)
    if not registry:
        return
    for handle in tuple(registry.values()):
        try:
            handle.deleteLater()
        except RuntimeError:
            pass
    registry.clear()


class DelegateButtonHandle(QtCore.QObject):
    """
    Объект повторяет имитирует QAbstractButton
    """
    clicked = QtCore.pyqtSignal(bool)
    pressed = QtCore.pyqtSignal()
    released = QtCore.pyqtSignal()
    toggled = QtCore.pyqtSignal(bool)

    def __init__(self, table: QtWidgets.QTableWidget,
                 item: QtWidgets.QTableWidgetItem, key: int):
        super().__init__(table)
        self._table = table
        self._item = item
        self._key = key
        self._text = ''
        self._tool_tip = ''
        self._enabled = True
        self._visible = True
        self._checkable = False
        self._checked = False
        self._down = False
        self._flat = False
        self._icon = QtGui.QIcon()
        self._icon_path = ''
        self._icon_size = QtCore.QSize()
        self._font = QtGui.QFont(table.font())
        self._fixed_height = None
        self._minimum_size = QtCore.QSize()
        self._contents_margins = QtCore.QMargins(0, 0, 0, 0)
        self._alignment = int(Qt.AlignLeft | Qt.AlignVCenter)
        self._style_sheet = ''
        self._style_background = None
        self._style_border = None
        self._style_border_width = 0
        self._background = None
        self._hover_background = None
        self._border = None
        self._foreground = None
        self._border_radius = 4
        self._detached = False
        self._old_tool_tip = item.data(Qt.ToolTipRole)
        self._sync_meta()

    @property
    def key(self) -> int:
        return self._key

    def tableWidget(self):
        return self._table

    def item(self):
        return self._item

    def row(self) -> int:
        try:
            return self._item.row()
        except RuntimeError:
            return -1

    def column(self) -> int:
        try:
            return self._item.column()
        except RuntimeError:
            return -1

    def index(self) -> QtCore.QModelIndex:
        row, column = self.row(), self.column()
        if row < 0 or column < 0:
            return QtCore.QModelIndex()
        return self._table.model().index(row, column)

    def geometry(self) -> QtCore.QRect:
        index = self.index()
        if not index.isValid():
            return QtCore.QRect()
        return self._table.visualRect(index)

    def width(self) -> int:
        column = self.column()
        return self._table.columnWidth(column) if column >= 0 else 0

    def height(self) -> int:
        if self._fixed_height is not None:
            return self._fixed_height
        row = self.row()
        return self._table.rowHeight(row) if row >= 0 else 0

    def _sync_meta(self):
        if self._detached:
            return
        try:
            with QSignalBlocker(self._table):
                self._item.setData(ITEM_BUTTON_META_ROLE, {
                    'text': self._text,
                    'tool_tip': self._tool_tip,
                    'enabled': self._enabled,
                    'visible': self._visible,
                    'checkable': self._checkable,
                    'checked': self._checked,
                    'down': self._down,
                    'icon_path': self._icon_path,
                    'fixed_height': self._fixed_height,
                    'alignment': self._alignment,
                })
        except RuntimeError:
            self._detached = True

    def update(self):
        if self._detached:
            return
        try:
            index = self.index()
            if index.isValid():
                self._table.viewport().update(self._table.visualRect(index))
            else:
                self._table.viewport().update()
        except RuntimeError:
            self._detached = True

    repaint = update

    def setEnabled(self, value: bool):
        self._enabled = bool(value)
        if not self._enabled:
            self._down = False
        self._sync_meta()
        self.update()

    def isEnabled(self) -> bool:
        return self._enabled

    def setDisabled(self, value: bool):
        self.setEnabled(not value)

    def setVisible(self, value: bool):
        self._visible = bool(value)
        if not self._visible:
            self._down = False
        self._sync_meta()
        self.update()

    def isVisible(self) -> bool:
        return self._visible

    def show(self):
        self.setVisible(True)

    def hide(self):
        self.setVisible(False)

    def setCheckable(self, value: bool):
        value = bool(value)
        if self._checkable == value:
            return
        self._checkable = value
        if not value and self._checked:
            self._checked = False
            self.toggled.emit(False)
        self._sync_meta()
        self.update()

    def isCheckable(self) -> bool:
        return self._checkable

    def setChecked(self, value: bool):
        if not self._checkable:
            return
        value = bool(value)
        if self._checked == value:
            return
        self._checked = value
        self._sync_meta()
        self.update()
        self.toggled.emit(value)

    def isChecked(self) -> bool:
        return self._checked

    def toggle(self):
        if self._checkable:
            self.setChecked(not self._checked)

    def setDown(self, value: bool):
        value = bool(value) and self._enabled and self._visible
        if self._down == value:
            return
        self._down = value
        self._sync_meta()
        self.update()

    def isDown(self) -> bool:
        return self._down

    def setText(self, value):
        self._text = '' if value is None else str(value)
        self._sync_meta()
        self.update()

    def text(self) -> str:
        return self._text

    def setToolTip(self, value):
        self._tool_tip = '' if value is None else str(value)
        try:
            with QSignalBlocker(self._table):
                self._item.setData(Qt.ToolTipRole, self._tool_tip)
        except RuntimeError:
            self._detached = True
        self._sync_meta()

    def toolTip(self) -> str:
        return self._tool_tip

    def setIcon(self, icon):
        self._icon_path = ''
        if isinstance(icon, QtGui.QIcon):
            self._icon = QtGui.QIcon(icon)
        elif isinstance(icon, QtGui.QPixmap):
            self._icon = QtGui.QIcon(icon)
        else:
            self._icon_path = str(icon or '')
            self._icon = QtGui.QIcon(self._icon_path)
        self._sync_meta()
        self.update()

    def setIconPath(self, path):
        self._icon_path = str(path or '')
        self._icon = QtGui.QIcon(self._icon_path)
        self._sync_meta()
        self.update()

    def icon(self) -> QtGui.QIcon:
        return QtGui.QIcon(self._icon)

    def setIconSize(self, size):
        self._icon_size = QtCore.QSize(size)
        self.update()

    def iconSize(self) -> QtCore.QSize:
        return QtCore.QSize(self._icon_size)

    def setFont(self, font: QtGui.QFont):
        self._font = QtGui.QFont(font)
        self.update()

    def font(self) -> QtGui.QFont:
        return QtGui.QFont(self._font)

    def setFixedHeight(self, value):
        try:
            value = max(1, int(value))
        except (TypeError, ValueError):
            return
        self._fixed_height = value
        row = self.row()
        if row >= 0 and self._table.rowHeight(row) < value:
            self._table.setRowHeight(row, value)
        self._sync_meta()
        self.update()

    def setMinimumSize(self, *args):
        if len(args) == 1:
            self._minimum_size = QtCore.QSize(args[0])
        elif len(args) == 2:
            self._minimum_size = QtCore.QSize(int(args[0]), int(args[1]))
        row, column = self.row(), self.column()
        if row >= 0 and self._minimum_size.height() > self._table.rowHeight(row):
            self._table.setRowHeight(row, self._minimum_size.height())
        if column >= 0 and self._minimum_size.width() > self._table.columnWidth(column):
            self._table.setColumnWidth(column, self._minimum_size.width())
        self.update()

    def minimumSize(self) -> QtCore.QSize:
        return QtCore.QSize(self._minimum_size)

    def setContentsMargins(self, left, top, right, bottom):
        self._contents_margins = QtCore.QMargins(int(left), int(top), int(right), int(bottom))
        self.update()

    def contentsMargins(self) -> QtCore.QMargins:
        return QtCore.QMargins(self._contents_margins)

    def setAlignment(self, alignment):
        self._alignment = int(alignment)
        self._sync_meta()
        self.update()

    def alignment(self) -> int:
        return self._alignment

    def setFlat(self, value: bool):
        self._flat = bool(value)
        self.update()

    def isFlat(self) -> bool:
        return self._flat

    def setSizePolicy(self, *args):
        return None # Делегат заполняет прямоугольник ячейки, отдельная size policy ему не нужна.

    def setGeometry(self, *args):
        return None # Геометрию задаёт item view через option.rect.

    @staticmethod
    def _extract_css_color(style: str, property_name: str):
        match = re.search(rf'{re.escape(property_name)}\s*:\s*([^;]+)', style, flags=re.I)
        if not match:
            return None
        raw = match.group(1).strip()
        rgb_match = re.search(r'rgba?\s*\(([^)]+)\)', raw, flags=re.I)
        if rgb_match:
            values = [part.strip() for part in rgb_match.group(1).split(',')]
            try:
                nums = [int(float(value)) for value in values]
                if len(nums) == 3:
                    return QtGui.QColor(*nums)
                if len(nums) >= 4:
                    return QtGui.QColor(nums[0], nums[1], nums[2], nums[3])
            except (TypeError, ValueError):
                return None
        return _button_qcolor(raw)

    def setStyleSheet(self, style: str):
        # Нужная совместимость с blink_obj_c: распознаём фон и простую рамку.
        self._style_sheet = str(style or '')
        self._style_background = self._extract_css_color(self._style_sheet, 'background-color')
        border_match = re.search(
            r'border\s*:\s*(\d+)px\s+[^;]*?((?:rgba?\([^)]*\))|#[0-9a-fA-F]{3,8}|[A-Za-z]+)',
            self._style_sheet,
            flags=re.I,
        )
        self._style_border = None
        self._style_border_width = 0
        if border_match:
            self._style_border_width = int(border_match.group(1))
            self._style_border = self._extract_css_color(
                f'border-color:{border_match.group(2)};', 'border-color'
            )
        self.update()

    def styleSheet(self) -> str:
        return self._style_sheet

    def setCellStyle(self, *, background=None, hover_background=None,
                     border=None, foreground=None, border_radius: int | None = None):
        """Опциональные локальные цвета. None означает: взять текущую тему."""
        self._background = _button_qcolor(background)
        self._hover_background = _button_qcolor(hover_background)
        self._border = _button_qcolor(border)
        self._foreground = _button_qcolor(foreground)
        if border_radius is not None:
            self._border_radius = max(0, int(border_radius))
        self.update()

    def _activate(self):
        if not self._enabled or not self._visible:
            return
        if self._checkable:
            self.setChecked(not self._checked)
        self.clicked.emit(self._checked if self._checkable else False)

    def click(self):
        if not self._enabled or not self._visible:
            return
        self.setDown(True)
        self.pressed.emit()
        self.setDown(False)
        self.released.emit()
        self._activate()

    def animateClick(self, msec: int = 100):
        if not self._enabled or not self._visible:
            return
        self.setDown(True)
        self.pressed.emit()

        def release_button():
            if self._detached:
                return
            self.setDown(False)
            self.released.emit()
            self._activate()

        QtCore.QTimer.singleShot(max(0, int(msec)), release_button)

    def _detach_from_item(self):
        if self._detached:
            return
        self._detached = True
        try:
            with QSignalBlocker(self._table):
                if self._item.data(ITEM_BUTTON_HANDLE_ROLE) == self._key:
                    self._item.setData(ITEM_BUTTON_HANDLE_ROLE, None)
                    self._item.setData(ITEM_BUTTON_META_ROLE, None)
                    self._item.setData(Qt.ToolTipRole, self._old_tool_tip)
        except RuntimeError:
            pass
        registry = getattr(self._table, _DELEGATE_BUTTON_REGISTRY_ATTR, None)
        if registry is not None:
            registry.pop(self._key, None)
        try:
            self._table.viewport().update()
        except RuntimeError:
            pass

    def deleteLater(self):
        self._detach_from_item()
        return super().deleteLater()


def get_btn(table: QtWidgets.QTableWidget, row: int, column: int):
    """Возвращает обычную кнопку ячейки либо её делегатную обёртку."""
    widget = table.cellWidget(row, column)
    if widget is not None:
        return widget
    return _delegate_button_from_item(table.item(row, column))


def is_btn_item(item_or_index) -> bool:
    if isinstance(item_or_index, DelegateButtonHandle):
        return True
    if isinstance(item_or_index, QtCore.QModelIndex):
        return item_or_index.data(ITEM_BUTTON_HANDLE_ROLE) is not None
    if isinstance(item_or_index, QtWidgets.QTableWidgetItem):
        return item_or_index.data(ITEM_BUTTON_HANDLE_ROLE) is not None
    return False

def add_btn_push_btn(item:QTableWidget, i, j, text='', val=True, conn_func_checked_row_col = '', self = '',img_path='',
                     height = '',fontsize='',
            cell_val=None,checkable:bool= False,initial_state:bool=False):
    __MUTABLE_CELLS_KEY = '__MUTABLE_CELLS_KEY'
    __MUTABLE_RESIZE_EVENT = '__MUTABLE_RESIZE_EVENT'

    cells = item.property(__MUTABLE_CELLS_KEY) or set()
    cells.add((i, j))
    item.setProperty(__MUTABLE_CELLS_KEY, cells)

    btn = QtWidgets.QPushButton()
    btn.setEnabled(val)
    btn.setText(text)
    btn.setCheckable(checkable)
    if checkable:
        btn.setChecked(initial_state)
    if height != '':
        btn.setFixedHeight(height)


    btn.setFont(item.font())
    if fontsize != '':
        font = btn.font()
        font.setPointSize(int(fontsize))
        btn.setFont(font)
    if conn_func_checked_row_col != '':
        if self == '':
            if cell_val:
                btn.clicked.connect(lambda checked, row=i, col=j: conn_func_checked_row_col(row,col,cell_val))
            else:
                btn.clicked.connect(lambda checked, row=i, col=j: conn_func_checked_row_col(row, col))
        else:
            if cell_val:
                btn.clicked.connect(lambda checked, row=i, col=j: conn_func_checked_row_col(self,row,col,cell_val))
            else:
                btn.clicked.connect(lambda checked, row=i, col=j: conn_func_checked_row_col(self, row, col))
    # Убираем отступы
    btn.setStyleSheet("text-align: left; margin:0px; padding:0px; padding-left: 3px; ")
    btn.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Expanding)

    rect = item.visualItemRect(item.item(i, j))
    btn.setGeometry(rect)
    btn.setMinimumSize(item.columnWidth(j), item.rowHeight(i))
    btn.setContentsMargins(0, 0, 0, 0) # 26.03.2026
    item.setCellWidget(i, j, btn)
    if img_path != '':
        if F.existence_file_c(img_path):
            icon1 = QtGui.QIcon()
            icon1.addPixmap(QtGui.QPixmap(img_path), QtGui.QIcon.Normal, QtGui.QIcon.Off)
            btn.setIcon(icon1)
            btn.setIconSize(QtCore.QSize(btn.height(), btn.height()))
            btn.setToolTip(btn.text())
            btn.setText('')

    def resize_btn(*args):
        if is_table_updating(item) or is_table_sorting(item): #03.04.2026
            return
        mutable_cells = item.property(__MUTABLE_CELLS_KEY) or set()

        for row, col in mutable_cells:
            w = item.cellWidget(row, col)
            if w:
                w.setMinimumSize(item.columnWidth(col), item.rowHeight(row))
                rect = item.visualItemRect(item.item(row, col))
                w.setGeometry(rect)


    if item.property(__MUTABLE_RESIZE_EVENT) is None:
        item.horizontalHeader().sectionResized.connect(lambda *args: resize_btn())
        item.verticalHeader().sectionResized.connect(lambda *args: resize_btn())
        item.setProperty(__MUTABLE_RESIZE_EVENT, __MUTABLE_RESIZE_EVENT)
    resize_btn()
    return btn


def add_btn(item:QTableWidget, i, j, text='', val=True, conn_func_checked_row_col = '', self = '',img_path='',height = '',fontsize='',
            cell_val=None,checkable:bool= False,initial_state:bool=False):
    if not isinstance(item, QtWidgets.QTableWidget):
        raise TypeError(f'add_btn ожидает QTableWidget, получено: {type(item).__name__}')

    if i < 0 or j < 0:
        raise IndexError(f'Некорректная ячейка кнопки: row={i}, column={j}')

    if i >= item.rowCount():
        item.setRowCount(i + 1)
    if j >= item.columnCount():
        item.setColumnCount(j + 1)

    old_widget = item.cellWidget(i, j)
    if old_widget is not None:
        item.removeCellWidget(i, j)
        old_widget.deleteLater()

    cell_item = item.item(i, j)
    if cell_item is None:
        cell_item = QtWidgets.QTableWidgetItem()
        item.setItem(i, j, cell_item)

    old_handle = _delegate_button_from_item(cell_item)
    if old_handle is not None:
        old_handle.deleteLater()

    flags = cell_item.flags()
    flags |= Qt.ItemIsEnabled | Qt.ItemIsSelectable
    flags &= ~Qt.ItemIsEditable
    with QSignalBlocker(item):
        cell_item.setFlags(flags)

    registry = _delegate_button_registry(item, create=True)
    key = next(_DELEGATE_BUTTON_COUNTER)
    handle = DelegateButtonHandle(item, cell_item, key)
    registry[key] = handle
    with QSignalBlocker(item):
        cell_item.setData(ITEM_BUTTON_HANDLE_ROLE, key)

    handle.setEnabled(val)
    handle.setCheckable(checkable)
    if checkable:
        handle.setChecked(initial_state)

    button_font = QtGui.QFont(item.font())
    if fontsize != '':
        try:
            button_font.setPointSize(int(fontsize))
        except (TypeError, ValueError):
            pass
    handle.setFont(button_font)

    if height != '':
        handle.setFixedHeight(height)

    icon = QtGui.QIcon()
    icon_path = ''
    if isinstance(img_path, QtGui.QIcon):
        icon = QtGui.QIcon(img_path)
    elif isinstance(img_path, QtGui.QPixmap):
        icon = QtGui.QIcon(img_path)
    elif img_path not in ('', None):
        icon_path = str(img_path)
        if not F.existence_file_c(icon_path):
            icon_path = F.sep().join(('icons', icon_path))

        icon = QtGui.QIcon(icon_path)
        if icon.isNull():
            icon = QtGui.QIcon.fromTheme(icon_path)

    if not icon.isNull():
        handle.setIcon(icon)
        handle._icon_path = icon_path
        handle.setToolTip(text)
        handle.setText('')
    else:
        handle.setText(text)

    if conn_func_checked_row_col != '' and callable(conn_func_checked_row_col):
        def call_old_contract(checked=False, btn_handle=handle,
                              callback=conn_func_checked_row_col,
                              parent_self=self, payload=cell_val):
            row = btn_handle.row()
            column = btn_handle.column()
            if row < 0 or column < 0:
                return
            has_payload = payload is not None
            if parent_self == '':
                if has_payload:
                    callback(row, column, payload)
                else:
                    callback(row, column)
            else:
                if has_payload:
                    callback(parent_self, row, column, payload)
                else:
                    callback(parent_self, row, column)

        handle.clicked.connect(call_old_contract)

    delegate_cls = globals().get('FillTableDelegator')
    if delegate_cls is None:
        raise RuntimeError('FillTableDelegator ещё не инициализирован')
    active_delegate = item.itemDelegate()
    if not isinstance(active_delegate, delegate_cls):
        stored_delegate = delegate_cls.get_delegate(item)
        if stored_delegate is not None:
            delegate_cls.ensure_fill_table_delegate(
                item,
                stored_delegate.editable_col_nomera,
                stored_delegate.load_links,
            )
        else:
            delegate_cls.ensure_fill_table_delegate(item)

    item.setMouseTracking(True)
    item.viewport().setMouseTracking(True)
    handle._sync_meta()
    handle.update()
    return handle


def add_btn_item(
        tbl: QtWidgets.QTableWidget,
        i: int,
        j: int,
        text: str = '',
        payload=None,
        *,
        align=Qt.AlignCenter | Qt.AlignVCenter,
        bg=None,
        bg_hover=None,
        border=None,
        fg=None,
        radius: int = 4,
        bold: bool = False,
):
    handle = add_btn(tbl, i, j, text=text, cell_val=payload)
    handle.setAlignment(align)
    font = handle.font()
    font.setBold(bool(bold))
    handle.setFont(font)
    handle.setCellStyle(
        background=bg,
        hover_background=bg_hover,
        border=border,
        foreground=fg,
        border_radius=radius,
    )
    cell_item = tbl.item(i, j)
    with QSignalBlocker(tbl):
        cell_item.setData(ITEM_BUTTON_PAYLOAD_ROLE, payload)
    return cell_item


class ClickedLabel(QtWidgets.QLabel):
    clicked = QtCore.pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._pixmap = None

    def setImage(self, pixmap: QtGui.QPixmap):
        self._pixmap = pixmap
        self._updatePixmap()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._updatePixmap()

    def _updatePixmap(self):
        if self._pixmap and not self._pixmap.isNull():
            self.setPixmap(
                self._pixmap.scaled(
                    self.contentsRect().size(),
                    QtCore.Qt.KeepAspectRatio,
                    QtCore.Qt.SmoothTransformation
                )
            )

    def mouseReleaseEvent(self, event):
        super().mouseReleaseEvent(event)
        if event.button() == QtCore.Qt.LeftButton:
            self.clicked.emit()

def get_img_size(path):
    return  QPixmap(path).width() , QPixmap(path).height()

def add_image(item, i, j, path='', self = '',w = None, h = None,conn_func_click = None,tooltip = '',addit_data=None,stylesheet=None):
    lbl = ClickedLabel()
    lbl.setImage(QtGui.QPixmap(path))

    lbl.setCursor(QtGui.QCursor(Qt.PointingHandCursor))

    if conn_func_click:
        if addit_data:
            lbl.clicked.connect(lambda: conn_func_click(path, i, j, addit_data))
        else:
            lbl.clicked.connect(lambda: conn_func_click( path,i, j))
    if stylesheet:
        dummy_btn = QtWidgets.QPushButton()
        dummy_btn.setStyleSheet(stylesheet)
        style = dummy_btn.styleSheet().replace("QPushButton", "QLabel")
        lbl.setStyleSheet(style)

    item.setCellWidget(i, j, lbl)
    lbl.setToolTip(tooltip)

def add_label(item:QtWidgets.QTableWidget, i:int, j:int, text='', self = '',w = 16, h = 16):
    lbl = QtWidgets.QLabel()
    lbl.setFixedWidth(w)
    lbl.setFixedHeight(h)
    lbl.setText(text)
    item.setCellWidget(i, j, lbl)

class Delegate(QStyledItemDelegate):
    def paint(self, painter, option, index):
        super().paint(painter, option, index)
        if ((1+index.row()) % 3 == 0): # Every third row
            painter.setPen(QPen(Qt.red, 3))
            painter.drawLine(option.rect.bottomLeft(), option.rect.bottomRight())

        if ((1+index.column()) % 3 == 0): # Every third column
            painter.setPen(QPen(Qt.red, 3))
            painter.drawLine(option.rect.topRight(), option.rect.bottomRight())


def setRowDisabled(tbl, row_id, val=True):
    """
    Блокирует или разблокирует строку в QTableWidget.

    :param tbl: QTableWidget, таблица, в которой нужно заблокировать строку.
    :param row_id: int, индекс строки, которую нужно заблокировать/разблокировать.
    :param val: bool, если True - заблокировать строку, если False - разблокировать.
    """
    for col in range(tbl.columnCount()):
        item = tbl.item(row_id, col)
        if item:
            if val:
                # Блокируем строку (запрещаем выделение и редактирование)
                item.setFlags(item.flags() & ~Qt.ItemIsSelectable & ~Qt.ItemIsEditable)
            else:
                # Разблокируем строку (восстанавливаем возможность выделения и редактирования)
                item.setFlags(item.flags() | Qt.ItemIsSelectable | Qt.ItemIsEditable)

def set_cell_editable(tbl, i, j, val:bool=True):
    """
        Устанавливает возможность редактирования ячейки в таблице.

        :param tbl: QTableWidget, таблица.
        :param i: int, индекс строки.
        :param j: int, индекс столбца.
        :param val: bool, если True, ячейка редактируемая, если False, ячейка неизменяемая.
        """
    # Блокируем сигналы, чтобы избежать ненужных обновлений интерфейса
    with QSignalBlocker(tbl):
        # Проверяем, существует ли ячейка
        cellinfo = tbl.item(i, j)
        if cellinfo is not None:
            # Если редактируемая ячейка
            if val:
                # Устанавливаем флаги для редактируемости
                cellinfo.setFlags(Qt.ItemIsSelectable | Qt.ItemIsEnabled | Qt.ItemIsEditable)
                set_color_wtab_c(tbl, i, j, *ThemeManager.editable_cell(tbl.palette()))  # Настроить цвет для редактируемой ячейки

            else:
                # Убираем флаг редактирования, оставляя возможность выделения
                cellinfo.setFlags(Qt.ItemIsSelectable | Qt.ItemIsEnabled)
                set_color_wtab_c(tbl, i, j, *ThemeManager.readonly_cell(tbl.palette()))  # Настроить цвет для неизменяемой ячейки

        # Разблокируем сигналы после выполнения всех изменений

def lbl_linkActivated(link, *args):
    try:
        link = urllib.parse.unquote(link) 
        if F.is_link_dir(link):
            if 'e1c://server' in link:
                prefix = fr'"%programfiles%\1cv8\common\1cestart.exe" '
                line = prefix + fr'/url "{link}"'
                try:
                    subprocess.call(line, shell=True)
                except:
                    F.copy_bufer(line)
                    msgbox(f'Скопировано в буфер\n{line}')
            else:
                F.run_file_os_c(link,normalize=False)
            return 
        if F.is_link_file(link):
            F.run_file_os_c(link)
    except:
        msgbox(f'Ошибка открытия пути')
        

class FillTableDelegator(QtWidgets.QStyledItemDelegate): # 26.03.2026
    __KEY_BASE_ITEM_DELEGATE = "__KEY_BASE_ITEM_DELEGATE"
    __KEY_FILL_TABLE_ITEM_DELEGATE = "__KEY_FILL_TABLE_ITEM_DELEGATE"

    def __init__(self, parent: QtWidgets.QTableWidget, editable_col_nomera=set(), load_links=False):
        super().__init__(parent)
        self.parent = parent
        self.prev_delegator = self.parent.itemDelegate()
        self.editable_col_nomera = editable_col_nomera
        self.colorful_edit = is_table_colorful_edit(self.parent)
        self.load_links = load_links
        self.temp_colors = {}  # (row, col) -> (r,g,b)
        self._pressed_button_key = None
        self._keyboard_button_key = None

        self._button_style_proxy = QtWidgets.QPushButton(parent)
        self._button_style_proxy.setAttribute(Qt.WA_DontShowOnScreen, True)
        self._button_style_proxy.hide()

    def configure(self, editable_col_nomera=set(), load_links=False):
        self.editable_col_nomera = editable_col_nomera
        self.colorful_edit = is_table_colorful_edit(self.parent)
        self.load_links = load_links

    @classmethod # 26.03.2026
    def ensure_fill_table_delegate(self, tbl: QtWidgets.QTableWidget,
                                   editable_col_nomera=set(),
                                   load_links: bool = False) -> FillTableDelegator:
        active = tbl.itemDelegate()
        current = getattr(tbl, self.__KEY_FILL_TABLE_ITEM_DELEGATE, None)
        if isinstance(current, FillTableDelegator) and active is current:
            current.configure(editable_col_nomera, load_links)
            return current

        if isinstance(active, FillTableDelegator):
            active.configure(editable_col_nomera, load_links)
            setattr(tbl, self.__KEY_FILL_TABLE_ITEM_DELEGATE, active)
            return active

        # Если после fill_wtabl был установлен иной делегат, оборачиваем именно
        # текущий объект. Так кнопка не отключает валидатор/отрисовщик границ.
        base_delegate = active
        setattr(tbl, self.__KEY_BASE_ITEM_DELEGATE, base_delegate)

        delegate = FillTableDelegator(tbl, editable_col_nomera, load_links)
        delegate.prev_delegator = base_delegate

        setattr(tbl, self.__KEY_FILL_TABLE_ITEM_DELEGATE, delegate)
        tbl.setItemDelegate(delegate)
        return delegate

    @classmethod
    def get_delegate(cls, tbl) -> FillTableDelegator | None:
        active = tbl.itemDelegate()
        if isinstance(active, cls):
            return active
        stored = getattr(tbl, cls.__KEY_FILL_TABLE_ITEM_DELEGATE, None)
        return stored if isinstance(stored, cls) else None

    def _button_handle(self, index: QtCore.QModelIndex):
        return _delegate_button_from_index(index, self.parent)

    def _button_handle_by_key(self, key):
        if key is None:
            return None
        return _delegate_button_registry(self.parent).get(key)

    @staticmethod
    def _button_rect(option_rect: QtCore.QRect, handle: DelegateButtonHandle) -> QtCore.QRect:
        rect = option_rect.adjusted(2, 2, -2, -2)
        fixed_height = handle._fixed_height
        if fixed_height is not None and fixed_height < rect.height():
            top = rect.top() + max(0, (rect.height() - fixed_height) // 2)
            rect.setTop(top)
            rect.setHeight(fixed_height)
        return rect

    def _paint_empty_cell(self, painter: QtGui.QPainter,
                          option: QtWidgets.QStyleOptionViewItem,
                          index: QtCore.QModelIndex):
        cell_option = QtWidgets.QStyleOptionViewItem(option)
        self.initStyleOption(cell_option, index)
        cell_option.text = ''
        cell_option.icon = QtGui.QIcon()
        try:
            cell_option.features &= ~QtWidgets.QStyleOptionViewItem.HasDisplay
            cell_option.features &= ~QtWidgets.QStyleOptionViewItem.HasDecoration
        except Exception:
            pass
        style = self.parent.style()
        style.drawControl(QtWidgets.QStyle.CE_ItemViewItem, cell_option, painter, self.parent)

    def _paint_button(self, painter: QtGui.QPainter,
                      option: QtWidgets.QStyleOptionViewItem,
                      index: QtCore.QModelIndex,
                      handle: DelegateButtonHandle):
        painter.save()
        try:
            self._paint_empty_cell(painter, option, index)
            rect = self._button_rect(option.rect, handle)
            if not rect.isValid():
                return

            proxy = self._button_style_proxy
            proxy.setFont(handle.font())
            proxy.setEnabled(handle.isEnabled())
            proxy.setCheckable(handle.isCheckable())
            proxy.setChecked(handle.isChecked())
            proxy.setDown(handle.isDown())
            proxy.setFlat(handle.isFlat())

            button_option = QtWidgets.QStyleOptionButton()
            button_option.initFrom(proxy)
            button_option.rect = rect
            button_option.palette = QtGui.QPalette(proxy.palette())
            button_option.text = handle.text()
            button_option.icon = handle.icon()
            if handle.isFlat():
                button_option.features |= QtWidgets.QStyleOptionButton.Flat

            state = QtWidgets.QStyle.State_Active
            if handle.isEnabled():
                state |= QtWidgets.QStyle.State_Enabled
            if option.state & QtWidgets.QStyle.State_MouseOver:
                state |= QtWidgets.QStyle.State_MouseOver
            if handle.isDown():
                state |= QtWidgets.QStyle.State_Sunken
            elif not handle.isFlat():
                state |= QtWidgets.QStyle.State_Raised
            if handle.isCheckable() and handle.isChecked():
                state |= QtWidgets.QStyle.State_On
            else:
                state |= QtWidgets.QStyle.State_Off
            if option.state & QtWidgets.QStyle.State_HasFocus:
                state |= QtWidgets.QStyle.State_HasFocus
            button_option.state = state

            icon_size = handle.iconSize()
            if not icon_size.isValid() or icon_size.isEmpty():
                side = max(8, min(24, rect.height() - 6, rect.width() - 6))
                icon_size = QtCore.QSize(side, side)
            button_option.iconSize = icon_size

            hover = bool(option.state & QtWidgets.QStyle.State_MouseOver)
            custom_background = _button_qcolor(
                self.temp_colors.get((index.row(), index.column()))
            )
            if custom_background is None:
                custom_background = handle._style_background
            if custom_background is None:
                custom_background = handle._hover_background if hover and handle._hover_background else handle._background

            style = proxy.style()
            if custom_background is None and handle._border is None and handle._style_border is None:
                style.drawControl(QtWidgets.QStyle.CE_PushButtonBevel,
                                  button_option, painter, proxy)
            else:
                background = custom_background
                if background is None:
                    group = QtGui.QPalette.Active if handle.isEnabled() else QtGui.QPalette.Disabled
                    background = button_option.palette.color(group, QtGui.QPalette.Button)
                border = handle._style_border or handle._border
                if border is None:
                    border = button_option.palette.color(QtGui.QPalette.Mid)
                border_width = handle._style_border_width or 1
                painter.setRenderHint(QtGui.QPainter.Antialiasing, True)
                painter.setPen(QtGui.QPen(border, border_width))
                painter.setBrush(background)
                painter.drawRoundedRect(rect, handle._border_radius, handle._border_radius)

            contents = style.subElementRect(
                QtWidgets.QStyle.SE_PushButtonContents,
                button_option,
                proxy,
            )
            if not contents.isValid():
                contents = rect.adjusted(4, 2, -4, -2)
            margins = handle.contentsMargins()
            contents = contents.adjusted(
                margins.left(), margins.top(), -margins.right(), -margins.bottom()
            )

            icon = handle.icon()
            text = handle.text()
            has_icon = not icon.isNull()
            painter.setFont(handle.font())

            group = QtGui.QPalette.Active if handle.isEnabled() else QtGui.QPalette.Disabled
            foreground = handle._foreground or button_option.palette.color(
                group, QtGui.QPalette.ButtonText
            )
            painter.setPen(foreground)

            text_rect = QtCore.QRect(contents)
            if has_icon:
                mode = QtGui.QIcon.Disabled if not handle.isEnabled() else (
                    QtGui.QIcon.Active if hover else QtGui.QIcon.Normal
                )
                icon_state = QtGui.QIcon.On if handle.isChecked() else QtGui.QIcon.Off
                if text:
                    icon_rect = QtCore.QRect(
                        contents.left(),
                        contents.top() + max(0, (contents.height() - icon_size.height()) // 2),
                        icon_size.width(),
                        icon_size.height(),
                    )
                    icon.paint(painter, icon_rect, Qt.AlignCenter, mode, icon_state)
                    text_rect.setLeft(icon_rect.right() + 5)
                else:
                    icon_rect = QtCore.QRect(
                        contents.center().x() - icon_size.width() // 2,
                        contents.center().y() - icon_size.height() // 2,
                        icon_size.width(),
                        icon_size.height(),
                    )
                    icon.paint(painter, icon_rect, Qt.AlignCenter, mode, icon_state)

            if text:
                font_metrics = QtGui.QFontMetrics(handle.font())
                elided = font_metrics.elidedText(
                    text,
                    Qt.ElideRight,
                    max(0, text_rect.width() - 3),
                )
                painter.drawText(text_rect.adjusted(3, 0, -2, 0), handle.alignment(), elided)

            if state & QtWidgets.QStyle.State_HasFocus:
                focus_option = QtWidgets.QStyleOptionFocusRect()
                focus_option.initFrom(proxy)
                focus_option.rect = rect.adjusted(3, 3, -3, -3)
                focus_option.state = state
                focus_option.backgroundColor = button_option.palette.color(QtGui.QPalette.Button)
                style.drawPrimitive(QtWidgets.QStyle.PE_FrameFocusRect,
                                    focus_option, painter, proxy)
        finally:
            painter.restore()

    def paint(self, painter: QtGui.QPainter, option, index: QtCore.QModelIndex):
        handle = self._button_handle(index)
        if handle is not None and handle.isVisible():
            self._paint_button(painter, option, index, handle)
            return

        col = index.column()
        row = index.row()
        value = index.data()
        placeholder_text = '...'
        override = self.temp_colors.get((row, col))

        if self.colorful_edit:
            if override:
                rgb = override
            elif col not in self.editable_col_nomera:
                rgb = ThemeManager.readonly_cell(option.palette)
            else:
                rgb = ThemeManager.editable_cell(option.palette)
            if self.load_links and is_link_like(value):
                cell = self.parent.cellWidget(index.row(), col)
                if isinstance(cell, QtWidgets.QLabel):
                    cell.setStyleSheet(f'background-color:rgba{*rgb, 255};')
            option.backgroundBrush = QtGui.QBrush(QtGui.QColor(*rgb))
            painter.fillRect(option.rect, option.backgroundBrush)
            if not value and placeholder_text and is_cell_editable(self.parent,index.row(),col):
                painter.save()
                font = painter.font()
                new_size = max(6, font.pointSize() - 4)
                font.setPointSize(new_size)
                painter.setFont(font)
                painter.setPen(ThemeManager.placeholder(option.palette))
                painter.drawText(option.rect, Qt.AlignCenter, placeholder_text)
                painter.restore()

        self.prev_delegator.paint(painter, option, index)

    def editorEvent(self, event, model, option, index):
        event_type = event.type()
        handle = self._button_handle(index)

        # Mouse release обязан снять состояние и у кнопки, над которой мышь уже
        # не находится, поэтому обрабатывается до проверки текущего index.
        if event_type == QtCore.QEvent.MouseButtonRelease and self._pressed_button_key is not None:
            pressed_key = self._pressed_button_key
            pressed_handle = self._button_handle_by_key(pressed_key)
            self._pressed_button_key = None
            if pressed_handle is not None:
                pressed_handle.setDown(False)
                pressed_handle.released.emit()
            same_button = handle is not None and handle.key == pressed_key
            inside = same_button and option.rect.contains(event.pos())
            if same_button and inside and handle.isEnabled() and handle.isVisible():
                handle._activate()
            return pressed_handle is not None

        if handle is None or not handle.isVisible():
            return self.prev_delegator.editorEvent(event, model, option, index)

        if event_type in (QtCore.QEvent.MouseButtonPress, QtCore.QEvent.MouseButtonDblClick):
            if event.button() != Qt.LeftButton or not option.rect.contains(event.pos()):
                return False
            if not handle.isEnabled():
                return True
            self.parent.setCurrentIndex(index)
            self._pressed_button_key = handle.key
            handle.setDown(True)
            handle.pressed.emit()
            return True

        if event_type == QtCore.QEvent.MouseMove and self._pressed_button_key is not None:
            pressed_handle = self._button_handle_by_key(self._pressed_button_key)
            if pressed_handle is not None:
                pressed_handle.setDown(
                    pressed_handle.key == handle.key and option.rect.contains(event.pos())
                )
                return True

        if event_type == QtCore.QEvent.KeyPress and event.key() in (
                Qt.Key_Space, Qt.Key_Return, Qt.Key_Enter):
            if not handle.isEnabled() or event.isAutoRepeat():
                return True
            self._keyboard_button_key = handle.key
            handle.setDown(True)
            handle.pressed.emit()
            return True

        if event_type == QtCore.QEvent.KeyRelease and event.key() in (
                Qt.Key_Space, Qt.Key_Return, Qt.Key_Enter):
            if event.isAutoRepeat():
                return True
            key = self._keyboard_button_key
            self._keyboard_button_key = None
            keyboard_handle = self._button_handle_by_key(key)
            if keyboard_handle is not None:
                keyboard_handle.setDown(False)
                keyboard_handle.released.emit()
                if keyboard_handle.key == handle.key:
                    keyboard_handle._activate()
            return key is not None

        return False

    def sizeHint(self, option, index):
        handle = self._button_handle(index)
        if handle is None or not handle.isVisible():
            return self.prev_delegator.sizeHint(option, index)

        base = self.prev_delegator.sizeHint(option, index)
        font_metrics = QtGui.QFontMetrics(handle.font())
        width = 8
        if handle.text():
            width += font_metrics.horizontalAdvance(handle.text()) + 8
        if not handle.icon().isNull():
            icon_size = handle.iconSize()
            if not icon_size.isValid() or icon_size.isEmpty():
                icon_size = QtCore.QSize(20, 20)
            width += icon_size.width() + (5 if handle.text() else 4)
        height = handle._fixed_height or max(base.height(), font_metrics.height() + 8)
        minimum = handle.minimumSize()
        return QtCore.QSize(
            max(base.width(), width, minimum.width()),
            max(base.height(), height, minimum.height()),
        )

    def createEditor(self, parent, option, index):
        if self._button_handle(index) is not None:
            return None
        return self.prev_delegator.createEditor(parent, option, index)

    def setEditorData(self, editor, index):
        return self.prev_delegator.setEditorData(editor, index)

    def setModelData(self, editor, model, index):
        return self.prev_delegator.setModelData(editor, model, index)

def is_link_like(text: str):
    return F.is_link_like(text)

# todo deprecated
def fill_wtree_unique(tree: QtWidgets.QTreeWidget, list_dicts: list, expand: bool = True,
                      min_width=10):
    """
    list_of_dict.append({'Поле': k, 'Примечание': nick, '_lvl':0,'_Поле_tooltip':nick, '_Поле_gui':
            {'color_background':color_background, 'color_font':color_font, 'bold_font':bold_font, 'italic_font':italic_font,'size_font':size_font}
                             })
    :param tree:
    :param list_dicts:
    :param expand:
    :param min_width:
    :return:
    """
    with QSignalBlocker(tree):
        dict_epand = save_tree_state(tree)

        def calc_row(item: dict) -> list:
            clear_item = clear_dict(item)
            row = [_ for _ in clear_item.values()]

            tmp_dict_tooltip = dict()
            for key in item.keys():
                if key.startswith('_') and '_tooltip' in key:
                    name_field = key.split('_')[1]
                    tmp_dict_tooltip[name_field] = item[key]

            dict_tooltip = dict()
            for i, field in enumerate(clear_item.keys()):
                if field in tmp_dict_tooltip:
                    dict_tooltip[i] = tmp_dict_tooltip[field]

            tmp_dict_gui = dict()
            for key in item.keys():
                if key.startswith('_') and '_gui' in key:
                    name_field = key.split('_')[1]
                    tmp_dict_gui[name_field] = item[key]

            dict_gui = dict()
            for i, field in enumerate(clear_item.keys()):
                if field in tmp_dict_gui:
                    dict_gui[i] = tmp_dict_gui[field]

            return row, dict_tooltip, dict_gui

        def clear_dict(dict_cust):
            return {k: v for k, v in dict_cust.items() if not k.startswith('_')}

        tree.setColumnCount(len(clear_dict(list_dicts[0])))
        iter = 0
        for name in clear_dict(list_dicts[0]).keys():
            tree.headerItem().setText(iter, name)
            iter += 1

        tree.clear()

        def add_item(tree, data: dict, parent=None):
            row, tooltip_row, gui_row = calc_row(data)
            if parent:
                item_obj = QtWidgets.QTreeWidgetItem(parent, row)
            else:
                item_obj = QtWidgets.QTreeWidgetItem(tree, row)

            for i, tooltip in tooltip_row.items():
                if tooltip != '':
                    item_obj.setToolTip(i, tooltip)

            for i, gui in gui_row.items():
                for key, val in gui.items():
                    if val == None:
                        continue
                    if key == 'color_font':
                        r, g, b = val.split(';')
                        color = QtGui.QColor.fromRgb(int(r), int(g), int(b))
                        item_obj.setForeground(i, color)
                    if key == 'color_background':
                        r, g, b = val.split(';')
                        color = QtGui.QColor.fromRgb(int(r), int(g), int(b))
                        item_obj.setBackground(i, color)

                    font = item_obj.font(i)
                    if key == 'bold_font':
                        font.setBold(val)
                    if key == 'italic_font':
                        font.setItalic(val)
                    if key == 'size_font':
                        font.setPointSize(int(val))
                    item_obj.setFont(i, font)
            if parent:
                parent.addChild(item_obj)
            else:
                tree.addTopLevelItem(item_obj)
            return item_obj

        dict_levels = dict()

        if isinstance(list_dicts, list):
            base_lvl = list_dicts[0]['_lvl']
            for item_data in list_dicts:
                lvl = item_data['_lvl']
                if lvl == base_lvl:
                    current_item_tree = add_item(tree, item_data)
                    dict_levels[lvl] = current_item_tree
                if lvl > base_lvl:
                    current_item_tree = add_item(tree, item_data, dict_levels[lvl - 1])
                    dict_levels[lvl] = current_item_tree

        else:
            return
        if expand:
            tree.expandAll()
        else:
            restore_tree_state(tree, dict_epand)
        if not load_column_widths('', tree, tmp_dir=qt_tmp_dir()):
            for i in range(len(clear_dict(list_dicts[0]))):
                tree.resizeColumnToContents(i)
                if tree.columnWidth(i) < min_width:
                    tree.setColumnWidth(i, min_width)



class FloatingButtonManager:
    def __init__(self, discuss_anchor_field_name:str,title_ui:str,discuss_user_field_name:str,
                 fnc_on_click:callable,fnc_on_selection_changed:callable,
                 fnc_oform:callable,addit_data=None):
        self.discuss_anchor_field_name:str = discuss_anchor_field_name
        self.title_ui:str = title_ui
        self.discuss_user_field_name:str = discuss_user_field_name
        self.fnc_on_click:callable = fnc_on_click
        self.fnc_on_selection_changed:callable = fnc_on_selection_changed
        self.fnc_oform:callable = fnc_oform
        self.addit_data = addit_data


def _attach_floating_button(
    table,
    floating_btn_mngr:FloatingButtonManager,
    text="⋯",
    tooltip:str|None = None,
    size:tuple[int, int] =(26, 22),
    right_margin:int=6,

    style=None,
):
    # ── если уже привязана — снести старую ──
    old = getattr(table, "_float_btn", None)
    if old is not None:
        # отключаем сигналы, чтобы _reposition не прилетел на удалённый виджет
        try:
            old.clicked.disconnect()
        except TypeError:
            pass
        old.setParent(None)
        old.deleteLater()
        table._float_btn = None

    """
    Прикрепляет плавающую кнопку к правому видимому краю выбранной строки.

    :param table: QTableWidget (или QTableView)
    :param text: надпись на кнопке
    :param size: (width, height) кнопки
    :param right_margin: отступ от правого края viewport
    :param on_click: callable(row_index) или callable() — вызывается при клике
    :param style: QSS строка для кнопки
    :return: созданный QPushButton
    """


    # --- создаём кнопку как ребёнка viewport ---
    btn = QtWidgets.QPushButton('', table.viewport())
    if tooltip:
        btn.setToolTip(tooltip)
    btn.setFixedSize(*size)
    btn.setCursor(Qt.PointingHandCursor)
    btn.setStyleSheet(style or """
        QPushButton {
            background: #4a90e2;
            color: white;
            border: none;
            border-radius: 4px;
            font-weight: bold;
        }
        QPushButton:hover { background: #357ab8; }
    """)
    # --- сохраняем параметры на самой таблице ---
    table._float_btn = btn
    table._float_btn_margin = right_margin
    table._discuss_anchor_field_name = floating_btn_mngr.discuss_anchor_field_name
    table._title_ui = floating_btn_mngr.title_ui
    table._discuss_user_field_name = floating_btn_mngr.discuss_user_field_name
    table._float_btn_on_click = floating_btn_mngr.fnc_on_click
    table._float_selection_changed = floating_btn_mngr.fnc_on_selection_changed
    table._addit_data = floating_btn_mngr.addit_data
    table._last_reposition_row = None

    if floating_btn_mngr.fnc_oform:
        floating_btn_mngr.fnc_oform(table, table.currentRow(),btn,table._discuss_anchor_field_name,table._addit_data)

    btn.hide()




    def _selection_changed():
        row = table.currentRow()
        if row < 0:
            return

        try:
            btn.width()
        except RuntimeError:
            # виджет удалён — считаем, что нас больше нет
            return

        if table._last_reposition_row != row and table._float_selection_changed:
            table._float_selection_changed(table, row, btn, table._discuss_anchor_field_name, table._addit_data)
            btn.update()
        table._last_reposition_row = row


    # --- функция пересчёта позиции ---
    def _reposition():

        try:
            row = table.currentRow()
            ...
        except RuntimeError:
            # виджет удалён — считаем, что нас больше нет
            return

        try:
            btn.width()
        except RuntimeError:
            # виджет удалён — считаем, что нас больше нет
            return


        if row < 0:
            btn.hide()
            return

        # y-координата строки в viewport (учитывает вертикальный скролл,
        # никак не зависит от горизонтального)
        y_top = table.rowViewportPosition(row)
        h = table.rowHeight(row)

        # если строка целиком выше или ниже видимой области — прячем
        if y_top + h <= 0 or y_top >= table.viewport().height():
            btn.hide()
            return

        # x всегда от правого края видимой области
        x = table.viewport().width() - btn.width() - table._float_btn_margin
        # центрируем по вертикали строки
        y = y_top + h // 2 - btn.height() // 2

        btn.move(x, y)
        btn.raise_()
        btn.show()





    # --- обработчик клика ---
    def _clicked():
        cb = table._float_btn_on_click
        if cb is None:
            return
        # пытаемся передать номер строки, если функция его принимает
        try:
            cb(table, table.currentRow(), btn,table._discuss_anchor_field_name,table._title_ui,
               table._discuss_user_field_name, table._addit_data)
        except TypeError:
            cb()

    btn.clicked.connect(_clicked)

    # --- подписки на события ---
    table.itemSelectionChanged.connect(_reposition)
    if table._float_selection_changed:
        table.itemSelectionChanged.connect(_selection_changed)
    table.verticalScrollBar().valueChanged.connect(_reposition)
    table.horizontalScrollBar().valueChanged.connect(_reposition)

    # resizeEvent у QTableWidget переопределяем через eventFilter на viewport
    # (проще и надёжнее, чем monkey-patching класса)
    original_resize = table.resizeEvent
    def resizeEvent(event, _orig=original_resize):
        if _orig:
            _orig(event)
        _reposition()
    table.resizeEvent = resizeEvent

    # первичная отрисовка
    _reposition()

    return btn


def fill_wtabl(dict_or_list:list|None=None, object=None, set_editeble_col_nomera:set={}, ogr_maxshir_kol=200,
                 min_width_col=20, height_row=30, colorful_edit = True, auto_type=True,head_column:int = None,
               hide_head_column:bool=False,hide_head_rows:bool=False,StretchLastSection=True,select_last_row=False,
               list_column_widths:list=[],save_column_sort_hh: bool = False, StretchLastRow=False,
               tbl_vidget:tuple|None=None,count_unhide_rows=5,
               selectionBehavior="SelectItems",count_rows_cell_max=1, load_links=False, conn_func_label_link=None,
               styleSheet=None,parent_self=None,sortingEnabled=False,selectionMode="ExtendedSelection",
               fncContextMenu=None,aliases_header:dict=None,dict_or_list_user_data=None,font_size:int|None=None,
               aliases_vert_header:dict=None,modifier_user_data:int=101, lite_threshold: int = 50000,
               order_fields:list[str]|None = None, floating_btn_mngr:FloatingButtonManager|None = None):


    if floating_btn_mngr:

        _attach_floating_button(object,floating_btn_mngr)

#16.07.25
    """
    
    :param dict_or_list: 
    :param object: 
    :param set_editeble_col_nomera: 
    :param ogr_maxshir_kol: 
    :param min_width_col: 
    :param height_row: 
    :param colorful_edit: 
    :param auto_type: 
    :param head_column: 
    :param hide_head_column: 
    :param hide_head_rows: 
    :param StretchLastSection: 
    :param select_last_row: 
    :param list_column_widths: 
    :param StretchLastRow: 
    :param tbl_vidget: 
    :param count_unhide_rows: 
    :param selectionBehavior: SelectItems|SelectRows|SelectColumns
    :param selectionMode:
            Число	Константа (SelectionMode)	Описание
            0	    NoSelection	                Выделение запрещено
            1	    SingleSelection	            Только один элемент (по умолчанию)
            2	    MultiSelection	            Множественный выбор (Ctrl+ЛКМ, но без Shift)
            3	    ExtendedSelection	        Расширенный выбор (как в проводнике — работает Shift и Ctrl)
            4	    ContiguousSelection	        Только смежные элементы (работает Shift, но не Ctrl)
    :param fncContextMenu: 
        fncContextMenu(self:mywindow,tbl:QtWidgets.QTableWidget,row:int,col:int,menu_builder:CQT.ContextMenuBuilder)
    aliases_header :
            Названия для пользователя
    dict_or_list_user_data: data for user_role (CQT.setCustData)
    :return:
    """
    UNICUE_NONE = '_None'

    if isinstance(tbl_vidget,tuple):
        object_tbl = QtWidgets.QTableWidget()
        paret_item = object
    else:
        object_tbl = object
        paret_item = None
    clear_tbl(object_tbl) # 30.05.2025 по задаче (100054932 )
    object_tbl.reset()

    if font_size is None:
        ui_font_size = getattr(CFG.Config.user_config,'ui_font_size', None)
        if ui_font_size:
            size = ui_font_size.get('Значение')
            if size != ui_font_size.get('Default_val') and size in ui_font_size.get('list', ()):
                font_size = int(size)
    setCustData(object_tbl, font_size, modifier='font_size')

    #print(object_tbl.property('horizontal_header_section_moved_saver'))

    if dict_or_list == None or len(dict_or_list) == 0:
        if dict_or_list_user_data is None or len(dict_or_list_user_data) == 0:
            return
        # ======================работа через дата ==========================================
        if isinstance(dict_or_list_user_data[0],dict):
            dict_or_list = [{k: '' for k in _} for _ in dict_or_list_user_data]
        if isinstance(dict_or_list_user_data[0],list):
            dict_or_list = ['' for _ in dict_or_list_user_data[1:]]
            dict_or_list.insert(0,dict_or_list_user_data[0][:])
        # ============================================================================

    is_lite = (len(dict_or_list) - 1) > lite_threshold  # авто-режим

    with QSignalBlocker(object_tbl):
        with QSignalBlocker(object_tbl.horizontalHeader()):
        # if isinstance(object_tbl, QtWidgets.QTableWidget):
        #     object_tbl.blockSignals(True)
            object_tbl.setUpdatesEnabled(False)
            # object_tbl.horizontalHeader().blockSignals(True)
            object_tbl.horizontalHeader().setUpdatesEnabled(False)
            object_tbl.clear()
            object_tbl.setSelectionBehavior(eval(f'QtWidgets.QTableWidget.SelectionBehavior.{str(selectionBehavior)}'))
            object_tbl.setSelectionMode(eval(f'QtWidgets.QTableWidget.SelectionMode.{str(selectionMode)}'))
            tbl_object_name = object_tbl.objectName()

            list_user_data = None
            if isinstance(dict_or_list,dict):
                list_of_data = F.dict_of_dicts_to_list_of_lists(dict_or_list)
                if dict_or_list_user_data:
                    list_user_data = F.dict_of_dicts_to_list_of_lists(dict_or_list_user_data)
            if isinstance(dict_or_list,list):
                if isinstance(dict_or_list[0],dict):
                    list_of_data = F.list_of_dicts_to_list_of_lists(dict_or_list)
                    if dict_or_list_user_data:
                        if len(dict_or_list[0]) != len(dict_or_list_user_data[0]):
                            list_user_data = F.list_of_dicts_to_list_of_lists(
                                [{k:UNICUE_NONE  if k not in row else row[k]
                                        for k in dict_or_list[0].keys()}
                                                for row in dict_or_list_user_data])
                        else:
                            list_user_data = F.list_of_dicts_to_list_of_lists(dict_or_list_user_data)
                else:
                    if not isinstance(dict_or_list[0],list):
                        dict_or_list = [[_] for _ in dict_or_list]
                        if dict_or_list_user_data:
                            dict_or_list_user_data = [[_] for _ in dict_or_list_user_data]
                    list_of_data = dict_or_list
                    list_user_data = dict_or_list_user_data

            if order_fields:
                new_idx_fields = [list_of_data[0].index(_) for _ in order_fields if _ in list_of_data[0]]
                if list_of_data:
                    list_of_data = F.reorder_table(list_of_data,new_idx_fields)
                if list_user_data:
                    list_user_data = F.reorder_table(list_user_data,new_idx_fields)

            if set_editeble_col_nomera != '*':
                for _ in set_editeble_col_nomera:
                    if type(_) != int:
                        set_editeble_col_nomera = {F.num_col_by_name_in_hat_c(list_of_data, _) for _ in set_editeble_col_nomera}
                        break
            else:
                set_editeble_col_nomera = set(range(len(list_of_data[0])))

            if styleSheet:
                object_tbl.setStyleSheet(styleSheet)


            object_tbl.setSortingEnabled(sortingEnabled) # 26.03.2026
            set_table_colorful_edit(object_tbl, colorful_edit)
            FillTableDelegator.ensure_fill_table_delegate(object_tbl, set_editeble_col_nomera, load_links)
            object_tbl.setColumnCount(len(list_of_data[0]))
            start_fill = 1
            if not hide_head_column:
                object_tbl.setRowCount(len(list_of_data) - 1)

                # Настраиваем заголовки
                for i_head, name_head in enumerate(list_of_data[0]):

                    if aliases_header:
                        name_head_alias = name_head
                        if name_head in aliases_header:
                            name_head_alias = aliases_header[name_head]
                        item = QtWidgets.QTableWidgetItem(name_head_alias)
                        # Сохраняем внутреннее имя в UserRole
                        item.setData(QtCore.Qt.UserRole, name_head)
                    else:
                        item = QtWidgets.QTableWidgetItem(name_head)
                    object_tbl.setHorizontalHeaderItem(i_head, item)
                #object_tbl.setHorizontalHeaderLabels(list_of_data[0])
            else:
                object_tbl.setHorizontalHeaderLabels([str(it) for it, _ in enumerate(list_of_data[0])])
                object_tbl.setRowCount(len(list_of_data))
                start_fill = 0

            if head_column != None:
                names_header = [_[head_column] for _ in list_of_data[start_fill:]]
                object_tbl.setVerticalHeaderLabels(names_header)

            if aliases_vert_header:
                for i_head in range(object_tbl.verticalHeader().count()):
                    name_head = object_tbl.verticalHeaderItem(i_head).text()
                    name_head_alias = name_head
                    if name_head in aliases_vert_header:
                        name_head_alias = str(aliases_vert_header[name_head])
                    item = QtWidgets.QTableWidgetItem(name_head_alias)
                    # Сохраняем внутреннее имя в UserRole
                    item.setData(QtCore.Qt.UserRole, name_head)
                    object_tbl.setVerticalHeaderItem(i_head, item)

            #==========================хешируем имена заголовков для уникализации таблицы по содержимому для восстановления ширин и порядка
            headers_hash = F.hash_data({'headers': get_headers(object_tbl,aliases_header)})
            set_title_for_resize_event(object_tbl, headers_hash)
            # ============================================================================================


            for i in range(start_fill, len(list_of_data)):
                for j in range(len(list_of_data[i])):
                    cellinfo = QtWidgets.QTableWidgetItem()
                    text = list_of_data[i][j]
                    if isinstance(text, (list, dict)):
                        text = str(text)

                    if is_lite:
                        # Минимум операций — только setText, без auto_type, без font
                        cellinfo.setText('' if text is None else str(text))
                    else:
                        if auto_type:
                            if F.is_numeric(list_of_data[i][j]):
                                if text == None:
                                    cellinfo.setData(QtCore.Qt.DisplayRole,0)
                                else:
                                    cellinfo.setData(QtCore.Qt.DisplayRole,F.valm(text))
                            else:
                                if text == None:
                                    cellinfo.setData(QtCore.Qt.DisplayRole,'')
                                else:
                                    cellinfo.setText(str(text))
                        else:
                            if text == None:
                                cellinfo.setData(QtCore.Qt.DisplayRole, '')
                            else:
                                cellinfo.setText(str(text))




                        if font_size:
                            font = cellinfo.font()
                            font.setPointSize(font_size)
                            cellinfo.setFont(font)

                        if load_links:
                            if not conn_func_label_link:
                                conn_func_label_link = lbl_linkActivated
                        # =================================links/files==============
                            if is_link_like(text):
                                files = text.split(";")
                                if len(files) == 1:
                                    file_str = files[0].lstrip('\n')

                                    if '|' in file_str:
                                        file = file_str.split('|')[0]
                                        name = '|'.join(file_str.split('|')[1:])
                                    else:
                                        file = file_str
                                        name = file
                                    if F.is_link_dir(file):

                                        add_label_link(object_tbl,i - start_fill,j,file,name, conn_func_label_link=conn_func_label_link,parent_self=parent_self)

                                    if F.is_link_file(file):
                                        if not name:
                                            name = F.get_name_file_from_path(file,extention=False)
                                        text = file
                                        if F.keep_extention_c(file) in ('.jpg', '.jpeg', '.bmp', '.png'):
                                            size_w, size_h =get_img_size(file)
                                            k = size_w/size_h
                                            size_h_k = size_h//5
                                            if size_h_k < height_row:
                                                size_h_k = height_row
                                            if size_h_k > 240:
                                                size_h_k = 240
                                            size_w_k = size_h_k*k
                                            add_image(object_tbl,i - start_fill, j,file,"",F.round_up(size_w_k),F.round_up(size_h_k), conn_func_click=conn_func_label_link)

                                            font_cell_size_format(object_tbl,i - start_fill, j,1)
                                        else:
                                            if not name: # add giperlink
                                                name = F.get_name_file_from_path(file)

                                            add_label_link(object_tbl, i - start_fill, j, file, name, conn_func_label_link=conn_func_label_link)


                                else:
                                    if not hide_head_column:
                                        files.insert(0,'Файлы')
                                    text = files
                                    list_of_data[i][j]= text
                    # =================================links/files==============
                    if j not in set_editeble_col_nomera:
                        cellinfo.setFlags(QtCore.Qt.ItemIsSelectable | QtCore.Qt.ItemIsEnabled)
                    object_tbl.setItem(i - start_fill, j, cellinfo)

                    if isinstance(list_of_data[i][j],list) or isinstance(list_of_data[i][j],dict):
                        fill_wtabl(list_of_data[i][j], object_tbl, set_editeble_col_nomera={}, ogr_maxshir_kol=ogr_maxshir_kol,
                                       min_width_col=min_width_col, height_row=height_row, colorful_edit=colorful_edit, auto_type=auto_type,
                                       head_column = head_column,
                                       hide_head_column = hide_head_column, hide_head_rows = hide_head_rows, StretchLastSection=StretchLastSection,
                                       select_last_row=select_last_row, list_column_widths = list_column_widths,
                                   StretchLastRow=StretchLastRow,tbl_vidget=(i-1,j),count_unhide_rows=count_unhide_rows,
                                   selectionBehavior=selectionBehavior,count_rows_cell_max=count_rows_cell_max,
                                   load_links=load_links,aliases_header=aliases_header)

                    if dict_or_list_user_data is not None:
                        if not list_user_data[i][j] == UNICUE_NONE:
                            setCustData(cellinfo,list_user_data[i][j],replace_text=False,modifier= modifier_user_data)

            object_tbl.horizontalHeader().setMinimumSectionSize(1)
            object_tbl.horizontalHeader().setDefaultSectionSize(20)
            object_tbl._mes_profile_fill_table = True
            __apply_profile_table_minimum(object_tbl)
            object_tbl.verticalHeader().setDefaultSectionSize(20)

            #object_tbl.resizeColumnsToContents()

            object_tbl.horizontalHeader().setStretchLastSection(StretchLastSection)
            object_tbl.horizontalHeader().setSectionResizeMode(QtWidgets.QHeaderView.Interactive)
            object_tbl.verticalHeader().setStretchLastSection(StretchLastRow)
            # --- ШИРИНЫ КОЛОНОК ---
            if is_lite:
                # Вместо resizeColumnToContents (дорого!)
                pass
            else:
                for i in range(0, object_tbl.columnCount() + 1):
                    object_tbl.resizeColumnToContents(i)
                    object_tbl.setColumnWidth(i, int(round(object_tbl.columnWidth(i)*1.15)))
                    if object_tbl.columnWidth(i) > ogr_maxshir_kol:
                        object_tbl.setColumnWidth(i, int(ogr_maxshir_kol))
                    if object_tbl.columnWidth(i) < min_width_col:
                        object_tbl.setColumnWidth(i, int(min_width_col))
                    #object_tbl.setColumnHidden(i, False)

            if object_tbl.rowCount() > 0:
                # --- ВЫСОТЫ СТРОК ---
                if is_lite:
                    # Одним вызовом через verticalHeader вместо цикла
                    object_tbl.verticalHeader().setDefaultSectionSize(height_row)
                    object_tbl.verticalHeader().setSectionResizeMode(
                        QtWidgets.QHeaderView.Fixed  # блокирует пересчёт
                    )
                else:
                    for i in range(0, object_tbl.rowCount()):
                        tbl_height = height_row
                        for j in range(0, object_tbl.columnCount() + 1):
                            crnt_tbl_height = height_row
                            if object_tbl.cellWidget(i,j) != None:
                                if isinstance(object_tbl.cellWidget(i,j),QtWidgets.QTableWidget):
                                    count_rows_child =   object_tbl.cellWidget(i,j).rowCount()
                                    scroll_height = 2
                                    if  object_tbl.cellWidget(i,j).horizontalScrollBar().isVisible() or True:
                                        scroll_height = object_tbl.cellWidget(i,j).horizontalScrollBar().height()
                                    if count_rows_child > count_unhide_rows:
                                        count_rows_child = count_unhide_rows
                                    height_summ_childs = 0
                                    for child_i in range(object_tbl.cellWidget(i,j).rowCount()):
                                        height_summ_childs += (1+ object_tbl.cellWidget(i,j).rowHeight(child_i))
                                    crnt_tbl_height = 2 + height_summ_childs   +  object_tbl.cellWidget(i,j).horizontalHeader().height()  + scroll_height
                                if isinstance(object_tbl.cellWidget(i,j),QtWidgets.QLabel):
                                    crnt_tbl_height = object_tbl.cellWidget(i,j).height()
                            if object_tbl.item(i,j) != None:
                                if '\n' in object_tbl.item(i,j).text():
                                    count_rows = object_tbl.item(i,j).text().count('\n')+1
                                    if count_rows_cell_max != -1 and count_rows > count_rows_cell_max:
                                        count_rows = count_rows_cell_max
                                    crnt_tbl_height = 2 + round(( object_tbl.item(i, j).font().pointSizeF() *2)) * (count_rows + 1 )
                            if crnt_tbl_height > tbl_height:
                                tbl_height = crnt_tbl_height

                        object_tbl.setRowHeight(i, int(tbl_height))

            if head_column != None:
                object_tbl.setColumnHidden(head_column,True)

            # if isinstance(object_tbl,QtWidgets.QTableWidget):
            #     object_tbl.blockSignals(False)
            object_tbl.setUpdatesEnabled(True)

        # object_tbl.horizontalHeader().blockSignals(False)
        object_tbl.horizontalHeader().setUpdatesEnabled(True)
    if select_last_row:
        lastIndex = object_tbl.rowCount() - 1
        item = object_tbl.item(lastIndex, 0)
        object_tbl.scrollToItem(item, QtWidgets.QAbstractItemView.PositionAtTop)
        object_tbl.selectRow(lastIndex)
    if list_column_widths:
        if len(list_column_widths) == object_tbl.columnCount():
            with QSignalBlocker(object_tbl.horizontalHeader()):
                for i in range(object_tbl.columnCount()):
                    object_tbl.setColumnWidth(i,int(list_column_widths[i]))
    else:
        have_saved_sizes = load_column_widths(tbl=object_tbl, tmp_dir=qt_tmp_dir()) #25.06.2026
        if not have_saved_sizes:
            object_tbl.resizeColumnsToContents()# 25.06.2026
    object_tbl.objectName()

    if save_column_sort_hh and tbl_object_name:#16.07.25
        FillHorizontalHeaderSort(object_tbl)

    mngr_order = TblFieldOrderMngr(object_tbl)
    mngr_order.load_order_fields()


    if fncContextMenu is not None:
        add_context_menu(object_tbl, parent_self, fncContextMenu)
    if hide_head_column:
        object_tbl.horizontalHeader().setHidden(True)
    if hide_head_rows:
        object_tbl.verticalHeader().setHidden(True)
    if paret_item == None:
        return object_tbl
    paret_item.setCellWidget(tbl_vidget[0], tbl_vidget[1], object_tbl)



def add_context_menu(object_tbl:QtWidgets.QTableWidget,parent_self,fncContextMenu,num_col:int|None=None):
    """

    :param object_tbl:
    :param parent_self:
    :param fncContextMenu:
                def fnc_context(self: mywindow, tbl: QtWidgets.QTableWidget, row: int, col: int,
                       menu_builder: CQT.ContextMenuBuilder):
                    def fnc_select_all(*args):
                        ...
                    def fnc_revers_all(*args):
                        ...
                    menu_builder.add_submenu(f"{emoji.symbol} График")
                    menu_builder.add_menu(f'{CEMOJ.EmojiMain.СтатусыПроизводства.success_tin.symbol*2}\tВыбрать все', fnc_select_all)
                    menu_builder.add_menu(f'{CEMOJ.EmojiMain.ДокументыДанные.revers.symbol}\tРеверс', fnc_revers_all)
    :param num_col:
    :return:
    """



    object_tbl.setContextMenuPolicy(QtCore.Qt.CustomContextMenu)

    # Флаг для предотвращения повторного вызова меню
    if not hasattr(object_tbl, '_context_menu_enabled'):
        object_tbl._context_menu_enabled = True

    def open_menu(pos: QtCore.QPoint):
        # Проверяем, разрешено ли контекстное меню
        if not object_tbl._context_menu_enabled:
            return

        item = object_tbl.itemAt(pos)
        if not item:
            return

        row, col = item.row(), item.column()
        if num_col:
            if not col == num_col:
                return
        # Создаем меню
        menu = QMenu(object_tbl)
        menu.setAttribute(QtCore.Qt.WA_DeleteOnClose)

        # Создаем билдер
        builder = ContextMenuBuilder(menu)

        # Заполняем меню
        fncContextMenu(parent_self if parent_self else object, object_tbl, row, col, builder)

        if builder.has_items():
            # Временно отключаем контекстное меню для таблицы
            object_tbl._context_menu_enabled = False

            def on_menu_destroyed():
                # Восстанавливаем контекстное меню через 300 мс
                QtCore.QTimer.singleShot(300,
                                         lambda: setattr(object_tbl, '_context_menu_enabled', True))

            menu.destroyed.connect(on_menu_destroyed)

            # Показываем меню
            menu.exec_(object_tbl.viewport().mapToGlobal(pos))
        else:
            menu.deleteLater()

    object_tbl.customContextMenuRequested.connect(open_menu)
        

def fill_combobox_in_table_c(tbl):
    for i in range(tbl.rowCount()):
        for j in range(tbl.columnCount()):
            if tbl.item(i, j).text() != '':
                if str(type(tbl.cellWidget(i, j))) == "<class 'PyQt5.QtWidgets.QComboBox'>":
                    tbl.cellWidget(i, j).setCurrentText(tbl.item(i, j).text())

def fill_wtabl_old_c(self, spisok, object, set_isp_nomera_col=0, set_editeble_col_nomera=0, spis_filtr_row_soder_item=(),
                 slovar_nkol_simv_iskl_row_pzf=(), ogr_maxshir_kol=200, isp_hat_c=False, separ='|', min_vis_row=30,
                 min_shir_col=30, max_vis_row=40,colorful_edit = True,select_last_row = False):
    with QSignalBlocker(object):
        try:
            if spisok == False or len(spisok)==0:
                return

            if type(spisok[0]) == type(dict()):
                hat_c = list(spisok[0].keys())
                if type(set_editeble_col_nomera) == type(set()):
                    set_editeble_col_nomera = {hat_c.index(item) for item in set_editeble_col_nomera}
                if type(set_isp_nomera_col) == type(set()):
                    set_isp_nomera_col = {hat_c.index(item) for item in set_isp_nomera_col}
                rez = [hat_c]
                for item in spisok:
                    tmp = []
                    for zagolovok in hat_c:
                        if zagolovok in item:
                            tmp.append(item[zagolovok])
                        else:
                            tmp.append('')
                    rez.append(tmp)
                spisok = rez


            if set_isp_nomera_col == 0:
                if separ == '':
                    set_isp_nomera_col = set(list(range(0, len(spisok[0]))))
                else:
                    set_isp_nomera_col = set(list(range(0, len(spisok[0].split(separ)))))
            if set_editeble_col_nomera == 0:
                set_editeble_col_nomera = {}

            object.clear()
            Stroki_filt = list()
            if isp_hat_c == True:
                nach = 1
                Stroki_filt.append(spisok[0])
            else:
                nach = 0
            for line in range(nach, len(spisok)):
                if len(spis_filtr_row_soder_item) > 0:
                    for item in spis_filtr_row_soder_item:
                        if item in spisok[line]:
                            Stroki_filt.append(spisok[line])
                            break
                else:
                    Stroki_filt.append(spisok[line])
            if len(slovar_nkol_simv_iskl_row_pzf) > 0:
                nach_l = nach - 1
                for line in range(nach, len(Stroki_filt)):
                    nach_l += 1
                    if separ == '':
                        arr_line = Stroki_filt[nach_l]
                    else:
                        arr_line = [x for x in Stroki_filt[nach_l].split(separ)]
                    for item in slovar_nkol_simv_iskl_row_pzf.keys():
                        if slovar_nkol_simv_iskl_row_pzf[item] == '':
                            if len(arr_line[item]) == 0:
                                del Stroki_filt[nach_l]
                                nach_l -= 1
                                break
                        if slovar_nkol_simv_iskl_row_pzf[item] == '*':
                            if len(arr_line[item]) > 0:
                                del Stroki_filt[nach_l]
                                nach_l -= 1
                                break

                        if slovar_nkol_simv_iskl_row_pzf[item] != "" and slovar_nkol_simv_iskl_row_pzf[item] != "*" and \
                                slovar_nkol_simv_iskl_row_pzf[item] in arr_line[item]:
                            del Stroki_filt[nach_l]
                            nach_l -= 1
                            break

            isp_kol = set_isp_nomera_col
            hat_c = []
            # object.setColumnCount(FCN.max_kol(Stroki_filt))
            object.setColumnCount(len(isp_kol))
            if isp_hat_c == True:
                object.setRowCount(len(Stroki_filt) - 1)
            else:
                object.setRowCount(len(Stroki_filt))
            koef_hat_c = 0
            for line in range(0, len(Stroki_filt)):
                if len(hat_c) == 0 and isp_hat_c == True:
                    koef_hat_c = 1
                    if separ == "":
                        arr_hat_c = Stroki_filt[line]
                    else:
                        arr_hat_c = [x.strip() for x in Stroki_filt[line].split(separ)]
                    for i in range(0, len(arr_hat_c)):
                        if i in isp_kol:
                            hat_c.append(arr_hat_c[i])
                    object.setHorizontalHeaderLabels(hat_c)
                else:
                    if separ == "":
                        arr_line_temp = Stroki_filt[line]
                    else:
                        arr_line_temp = [x.strip() for x in Stroki_filt[line].split(separ)]
                    line_temp = []
                    for i in range(0, len(arr_line_temp)):
                        if i in isp_kol:
                            line_temp.append(arr_line_temp[i])
                    for kol in range(0, len(line_temp)):
                        cellinfo = QtWidgets.QTableWidgetItem(str(line_temp[kol]))
                        if set_editeble_col_nomera != {'*'}:
                            if kol not in set_editeble_col_nomera:
                                # Только для чтения
                                cellinfo.setFlags(QtCore.Qt.ItemIsSelectable | QtCore.Qt.ItemIsEnabled)
                        object.setItem(line - koef_hat_c, kol, cellinfo)
                        if kol not in set_editeble_col_nomera:
                            if colorful_edit:
                                add_color_wtab_c(object, line - koef_hat_c, kol, 20, 20, 20)
                            else:
                                add_color_wtab_c(object, line - koef_hat_c, kol, 5, 5, 5)

            with table_updating(object):
                object.horizontalHeader().setMinimumSectionSize(10)
                object.horizontalHeader().setDefaultSectionSize(20)
                object.verticalHeader().setMinimumSectionSize(10)
                object.verticalHeader().setDefaultSectionSize(20)
                object.resizeColumnsToContents()
                object.horizontalHeader().setStretchLastSection(True)
                object.horizontalHeader().setSectionResizeMode(QtWidgets.QHeaderView.Interactive)
                for i in range(0, object.columnCount() + 1):
                    if object.columnWidth(i) > ogr_maxshir_kol:
                        object.setColumnWidth(i, ogr_maxshir_kol)
                    if object.columnWidth(i) < min_shir_col:
                        object.setColumnWidth(i, min_shir_col)
            if object.rowCount() > 0:
                height_shap = object.horizontalHeader().height() + 2 * object.rowCount()
                for i in range(0, object.rowCount()):
                    height = (object.height() - height_shap) / (object.rowCount())
                    if height > min_vis_row and height < max_vis_row:
                        object.setRowHeight(int(i), int(height))
                    else:
                        if height < min_vis_row:
                            object.setRowHeight(i, min_vis_row)
                            height = min_vis_row
                        if height > max_vis_row:
                            object.setRowHeight(i, max_vis_row)
            if select_last_row:
                lastIndex = object.rowCount() - 1
                item = object.item(lastIndex, 0)
                object.scrollToItem(item, QtWidgets.QAbstractItemView.PositionAtTop)
                object.selectRow(lastIndex)

        except:
            print('ОШибка заполнения таблицы')


def get_key_modifiers(self)->list[str]:
    QModifiers = QtWidgets.QApplication.keyboardModifiers()
    modifiers = []
    if (QModifiers & QtCore.Qt.ShiftModifier) == QtCore.Qt.ShiftModifier:
        modifiers.append('shift')
    if (QModifiers & QtCore.Qt.ControlModifier) == QtCore.Qt.ControlModifier:
        modifiers.append('control')
    if (QModifiers & QtCore.Qt.AltModifier) == QtCore.Qt.AltModifier:
        modifiers.append('alt')
    return modifiers

def focus_is_QTableWidget():
    if str(type(QtWidgets.QApplication.focusWidget())) == '<class \'PyQt5.QtWidgets.QTableWidget\'>':
        return True
    return False

def copy_bufer_table(tbl):
    spis = list_from_wtabl_c(tbl, sep='',hat_c=True,only_visible=True,only_visible_columns = True,get_user_data=False)
    F.copy_bufer_list(spis)

def refill_tbl_into_msgbox_get_table(self,tbl:QtWidgets.QTableWidget,msg='Информация'):
    msgboxg_get_table(self,msg=msg,dict_or_list =tbl,btn0_name='ОК',disable_btn1=True,load_summ=True,sortingEnabled=True)





def focus_obj_name():
    fwidget = QtWidgets.QApplication.focusWidget()
    if fwidget is not None:
        return QtWidgets.QApplication.focusWidget().objectName()
    else:
        if QtWidgets.QApplication.focusObject() is not None:
            return QtWidgets.QApplication.focusObject().objectName()
        else:
            None


def fill_vtable_c(window, obj, spisok, separ='|', isp_hat_c=False, ogr_maxshir_kol=200):
    sti = QtGui.QStandardItemModel(parent=window)

    if isp_hat_c == True:
        if separ == '':
            sti.setHorizontalHeaderLabels(spisok[0])
            for i in range(1, len(spisok)):
                sti.appendRow([QtGui.QStandardItem(x) for x in spisok[i]])
        else:
            sti.setHorizontalHeaderLabels(spisok[0].split(separ))
            for i in range(1, len(spisok)):
                sti.appendRow([QtGui.QStandardItem(x) for x in spisok[i].split(separ)])
    else:
        if separ == '':
            for i in range(0, len(spisok)):
                sti.appendRow([QtGui.QStandardItem(x) for x in spisok[i]])
        else:
            for i in range(0, len(spisok)):
                sti.appendRow([QtGui.QStandardItem(x) for x in spisok[i].split(separ)])

    obj.setModel(sti)
    obj.resizeColumnsToContents()
    if separ == '':
        for i in range(0, len(spisok[0]) + 1):
            if obj.columnWidth(i) > ogr_maxshir_kol:
                obj.setColumnWidth(i, ogr_maxshir_kol)
    else:
        for i in range(0, len(spisok[0].split(separ)) + 1):
            if obj.columnWidth(i) > ogr_maxshir_kol:
                obj.setColumnWidth(i, ogr_maxshir_kol)
                
def colors_into_tree_c(tree, text:list,nom_kol_find:int=0, r:int=11, g:int=11, b:int=11, a:int=255, nom_kol_colour = '*'):
    it = QtWidgets.QTreeWidgetItemIterator(tree)
    while it.value():
        currentItem = it.value()
        if currentItem.text(nom_kol_find) in text:
            if nom_kol_colour == "*":
                for _ in range(0, currentItem.columnCount()):
                    currentItem.setBackground(_, QtGui.QColor(r, g, b, a))
            else:
                currentItem.setBackground(nom_kol_colour, QtGui.QColor(r, g, b, a))
        it += 1

def list_from_tree_c(obj, hat_c = False):
    spisok_tree = []
    if hat_c:
        spis_hat_c = []
        for i in range(obj.columnCount()):
            spis_hat_c.append(obj.headerItem().text(i))
        spisok_tree.append(spis_hat_c)
    it = QtWidgets.QTreeWidgetItemIterator(obj)
    while it.value():
        currentItem = it.value()
        si = []
        for i in range(0, currentItem.columnCount()):
            si.append(currentItem.text(i))
        spisok_tree.append(si)
        it += 1
    return spisok_tree


def save_tree_state(tree_widget:QtWidgets.QTreeWidget):
    state_dict = {}

    def traverse(item):
        state_dict[item.text(0)] = item.isExpanded()
        for i in range(item.childCount()):
            traverse(item.child(i))

    for i in range(tree_widget.topLevelItemCount()):
        traverse(tree_widget.topLevelItem(i))

    return state_dict


def restore_tree_state(tree_widget:QtWidgets.QTreeWidget, state_dict:dict):
    def set_expanded(item):
        if item.text(0) in state_dict:
            if state_dict[item.text(0)]:
                item.setExpanded(True)
            else:
                item.setExpanded(False)
        for i in range(item.childCount()):
            set_expanded(item.child(i))

    for i in range(tree_widget.topLevelItemCount()):
        set_expanded(tree_widget.topLevelItem(i))

def set_btn_icon(btn:QtWidgets.QPushButton ,pathf:str):
    icon1 = QtGui.QIcon()
    icon1.addPixmap(QtGui.QPixmap(pathf), QtGui.QIcon.Normal, QtGui.QIcon.Off)
    btn.setIcon(icon1)

def load_icons(self:object,size:int=32,dir:str|None=None):
    
    def calc_name_img(item:str)->None|str:
        if F.existence_file_c(dir + F.sep() + item):
            name_img = dir + F.sep() + item
            return name_img
        if F.existence_file_c(dir + F.sep() + item + '.png'):
            name_img = dir + F.sep() + item + '.png'
            return name_img
        if F.existence_file_c(dir + F.sep() + item + '.ico'):
            name_img = dir + F.sep() + item + '.ico'
            return name_img
        if F.existence_file_c(dir + F.sep() + item + '.svg'):
            name_img = dir + F.sep() + item + '.svg'
            return name_img
    if dir is None:
        dir = F.sep().join([F.path_to_execut_file_c(), 'icons'])
    if not F.existence_file_c(dir):
        return

    # Загружаем все файлы из папки icons в словарь {имя_без_расширения: полный_путь}
    available_icons = dict()
    data_dir = F.list_of_files_c(dir)[0]
    for file in data_dir[2]:  # функция для списка файлов
        name_without_ext = file.split('.')[0] # убираем расширение
        full_path = dir + F.sep() + file
        available_icons[name_without_ext] = full_path

    if not available_icons:
        return

    set_ui = set()
    for attr in self.__dict__.keys():
        if attr.startswith('ui'):
            if len(attr) == 2 or (len(attr) == 3 and F.is_numeric(attr[-1])):
                ui = getattr(self, attr)
                set_ui.add(ui)
    if not set_ui:
        return 
    for ui in set_ui:
        for item, item_o in ui.__dict__.items():
            if isinstance(item_o,QtWidgets.QLabel):
                if item in available_icons:
                    name_img = available_icons[item]
                    icon1 = QtGui.QPixmap(name_img)
                    item_o.setPixmap(icon1)
                    item_o.setScaledContents(True)
                    item_o.setFixedSize(size, size)
                    item_o.setToolTip(item_o.text())
                    item_o.setText("")

                
            elif isinstance(item_o,QtWidgets.QPushButton):
                if item in available_icons:
                    name_img = available_icons[item]
                    set_btn_icon(item_o,name_img)
                    size_h = item_o.maximumHeight() if size > item_o.maximumHeight() else size
                    size_w = item_o.maximumWidth() if size > item_o.maximumWidth() else size
                    item_o.setIconSize(QtCore.QSize(size_h, size_w))
                    tooltip = item_o.toolTip().strip()
                    if tooltip:
                        item_o.setToolTip(tooltip)
                    else:
                        item_o.setToolTip(item_o.text())
                    item_o.setText("")
    
            elif isinstance(item_o,QtWidgets.QTabWidget):
                for child_name,  child in ui.__dict__.items():
                    if isinstance(child,QtWidgets.QWidget):
                        if item_o.isAncestorOf(child):
                            i = item_o.indexOf(child)
                            if child_name in available_icons:
                                name_img = available_icons[child_name]
                                icon1 = QtGui.QIcon()
                                icon1.addPixmap(QtGui.QPixmap(name_img), QtGui.QIcon.Normal, QtGui.QIcon.Off)
                                item_o.setTabIcon(i, icon1)
            # === Для QAction (например, кнопки меню и тулбара) ===
            elif isinstance(item_o,QtWidgets.QAction):
                if item in available_icons:
                    name_img = available_icons[item]
                    icon1 = QtGui.QIcon()
                    icon1.addPixmap(QtGui.QPixmap(name_img), QtGui.QIcon.Normal, QtGui.QIcon.Off)
                    item_o.setIcon(icon1)
                    item_o.setIconVisibleInMenu(True)
                    tooltip = item_o.toolTip().strip()
                    if tooltip:
                        tooltip = f'({tooltip})'
                    item_o.setToolTip(item_o.text()+tooltip)
                    
            elif isinstance(item_o,QtWidgets.QToolBox):  # toolbox
                for child_name,  child in ui.__dict__.items():
                    if isinstance(child,QtWidgets.QWidget):
                        if item_o.isAncestorOf(child):
                            i = item_o.indexOf(child)
                            if child_name in available_icons:
                                name_img = available_icons[child_name]
                                icon1 = QtGui.QIcon()
                                icon1.addPixmap(QtGui.QPixmap(name_img), QtGui.QIcon.Normal, QtGui.QIcon.Off)
                                item_o.setItemIcon(i, icon1)


def read_err(exc_traceback):
    if exc_traceback.tb_next == None:
        filename = exc_traceback.tb_frame.f_code.co_filename
        linecache.checkcache(filename)
        line = linecache.getline(filename, exc_traceback.tb_lineno, exc_traceback.tb_frame.f_globals).strip()
        return filename, exc_traceback.tb_lineno, line
    else:
        return read_err(exc_traceback.tb_next)

def get_mainwindow_background_color(self)->QtGui.QColor:
    """Получает цвет фона MainWindow"""
    palette = self.palette()
    bg_color = palette.color(QtGui.QPalette.Window)
    return bg_color

def install_qt_russian_locale(app: QtWidgets.QApplication): #01.07.2026
    """
    Русифицирует стандартные Qt-диалоги: QColorDialog, QFileDialog,
    QMessageBox, QDialogButtonBox и т.п.
    """
    if app is None:
        return
    TRANSLATE_IS_INSTALL = 'TRANSLATE_INSTALLED'
    translations_path = QtCore.QLibraryInfo.location(
        QtCore.QLibraryInfo.TranslationsPath
    )
    if app.property(TRANSLATE_IS_INSTALL):
        return
    app.setProperty(TRANSLATE_IS_INSTALL, True)

    translators = []

    for name in ("qtbase_ru", "qt_ru"):
        translator = QtCore.QTranslator(app)
        if translator.load(name, translations_path):
            app.installTranslator(translator)
            translators.append(translator)

    app._qt_ru_translators = translators

def __apply_profile_table_minimum(table):
    app = QtWidgets.QApplication.instance()
    minimum = 1
    if getattr(app, '_mes_font_size_rule', ''):
        table.ensurePolished()
        minimum = table.fontMetrics().height() + 4
    table.verticalHeader().setMinimumSectionSize(minimum)


def apply_app_font_size(size: int | None):
    app = QtWidgets.QApplication.instance()
    if not isinstance(app, QtWidgets.QApplication):
        return
    old_rule = getattr(app, '_mes_font_size_rule', '')
    rule = f'\nQWidget {{ font-size: {size}pt; }}\n' if size is not None else ''
    old_css = app.styleSheet()
    css = old_css.replace(old_rule, '', 1) if old_rule else old_css
    app._mes_font_size_rule = rule
    font_changed = old_css != css + rule
    if font_changed:
        app.setStyleSheet(css + rule)
    for widget in app.allWidgets():
        if not isinstance(widget, QtWidgets.QTableWidget):
            continue
        if font_changed and getattr(widget, '_mes_profile_fill_table', False):
            __apply_profile_table_minimum(widget)
        band = getattr(widget, '_mes_table_band', None)
        if band is not None:
            __fit_table_band_height(widget, *band)

def load_css(self, add_menu: bool = True):
    try:
        theme_path =  F.sep().join([F.path_to_caller_file_c(), 'css'])
        config_theme_path = theme_path + F.sep() + 'current_theme_name.txt'
        if 'css_theme' in self.USER_CONFIG.__dict__:
            theme = self.USER_CONFIG.css_theme['Значение']
            apply_css_theme(self, theme_path + F.sep() + theme + '.qss')
        else:
            
            if F.existence_file_c(config_theme_path):
                theme = F.load_file(config_theme_path)
                apply_css_theme(self,theme)
            else:
                self.setStyleSheet(None)
    except:
        pass

def apply_css_theme(self,file_path_name):
    try:
        spis_korr = use_CSS_c(F.open_file_c(file_path_name))
        if spis_korr == '':
            self.setStyleSheet(None)
            return True
        self.setStyleSheet("".join(spis_korr))
        return True
    except:
        self.setStyleSheet(None)
        return False

def select_theme(*args):
    self = args[0][0]
    path_file_name = args[0][1]
    path = F.sep().join([F.path_to_caller_file_c(), 'css','current_theme_name.txt'])
    F.save_file(path,path_file_name)
    print(f'CSS:{path} сохранен путь темы {path_file_name}')
    rez  = apply_css_theme(self,path_file_name)
    if rez == False:
        try:
            F.delete_file_c(F.sep().join([F.path_to_caller_file_c(), 'css','current_theme_name.txt']))
        except:
            pass


def get_hover_row_col(self, tbl: QtWidgets.QTableWidget, event):
    """
    tbl.setMouseTracking(True)
    tbl.mouseMoveEvent = ...
    """

    pos = event.pos()

    row = tbl.rowAt(pos.y())
    column = tbl.columnAt(pos.x())

    # если курсор вне ячеек
    if row < 0 or column < 0:
        return None, None

    fl = False

    if not hasattr(self, 'hover_row'):
        self.hover_row = row
        fl = True
    elif self.hover_row != row:
        self.hover_row = row
        fl = True

    if not hasattr(self, 'hover_column'):
        self.hover_column = column
        fl = True
    elif self.hover_column != column:
        self.hover_column = column
        fl = True

    if fl:
        return row, column
    else:
        return None, None



def summ_selct_tbl(self,tbl, *, show_row_count=False, text_color='black'):
    summ = 0
    sch = 0
    rows = set() if show_row_count else None
    for ix in tbl.selectedIndexes():
        if rows is not None:
            rows.add(ix.row())
        try:
            value = ix.data()
            if F.is_numeric(value):
                summ += F.valm(value)
                sch += 1
        except Exception:
            pass

    text = []
    if rows:
        text.append(f'Строк: {len(rows)}')
    if sch:
        text.append(f'Сумма: {round(summ,3)},  Среднее: {round(summ / sch,3)}')
    self.glob_kpl_summ_selct_tbl = '                                         ' + '    '.join(text)
    statusbar_text(self,self.glob_kpl_summ_selct_tbl,text_color=text_color)


def onerror(funcd: typing.Callable = None, *, response_after_error: typing.Any = None): # 19.06.2026
    def decorator(funcd):
        sig = inspect.signature(funcd) #?funcd.__name__
        params = list(sig.parameters.values())
        has_var_positional = any(p.kind == p.VAR_POSITIONAL for p in params)
        has_var_keyword = any(p.kind == p.VAR_KEYWORD for p in params)
        max_pos = sum(1 for p in params if p.kind in (
            p.POSITIONAL_ONLY, p.POSITIONAL_OR_KEYWORD
        ))
        allowed_kw_names = {
            p.name for p in params
            if p.kind in (p.POSITIONAL_OR_KEYWORD, p.KEYWORD_ONLY)
        }

        @wraps(funcd)
        def wrapper( *args, **kwargs):
            ver = '-'
            app_self = None

            # --- обрезаем лишние аргументы под реальную сигнатуру funcd ---
            call_args = args
            call_kwargs = kwargs
            if not has_var_positional and len(args) > max_pos:
                call_args = args[:max_pos]
            if not has_var_keyword:
                call_kwargs = {k: v for k, v in kwargs.items() if k in allowed_kw_names}

            try:
                params_names = list(sig.parameters.keys())
                if params_names and params_names[0] == "self":
                    if args and hasattr(args[0], "__dict__"):
                        app_self = args[0]
                        try:
                            ver = app_self.versia
                        except:
                            pass

                rez = funcd(*call_args, **call_kwargs)
                return rez
            except Exception as ex:
                exc_type, exc_instance, exc_traceback = sys.exc_info()


                list_trace = repr(traceback.extract_tb(exc_traceback)).split(',')
                # list_trace.reverse()
                counetr = 0
                root_err_fnc_name = ''
                root_err_fnc_line = ''
                root_err_fnc_file = ''
                new_list_trace = []
                new_list_trace_msg = []
                BLUE = '\033[94m'
                RESET = '\033[0m'
                for i in range(len(list_trace)):
                    list_trace[i] = list_trace[i].replace('<FrameSummary', '') + ":"
                    if i % 2 == 0:
                        root_err_fnc_file = list_trace[i].split(F.sep())[-1]
                        wet_path = list_trace[i].replace('file ', '').replace('[ ', '').replace(' ]', '')[:-1].strip()
                        list_trace[i] = f'Step {counetr}: ' + list_trace[i]

                        abs_path = pathlib.Path(wet_path).absolute()
                        counetr += 1
                    else:

                        sub_list_trace = list_trace[i].split()
                        root_err_fnc_name = sub_list_trace[3].replace('>', '').replace(']', '')
                        root_err_fnc_line = sub_list_trace[1]
                        new_list_trace.append(
                            f'Step {counetr}: fnc {root_err_fnc_name}\n' + f' {BLUE}File "{abs_path.as_posix()}", line {root_err_fnc_line}{RESET}')
                        new_list_trace_msg.append(
                            f'Step {counetr}: fnc {root_err_fnc_name}\n' + f'   File "{abs_path.as_posix()}", line {root_err_fnc_line}')

                        list_trace[i] = f'''   fnc {root_err_fnc_name}\n        line {root_err_fnc_line}\n'''

                tarcer = '\n'.join(new_list_trace)
                tarcer_msg = '\n'.join(new_list_trace_msg)

                filename, lineno, line = read_err(exc_traceback)

                abs_path = pathlib.Path(filename).absolute()
                txt = (
                       f'\n\n===============FRAMES TRACEBACK START===================\n'
                       f'{tarcer}\n'
                       f'   {'\n'.join([f'{_}' for _ in line.split('\n')])}\n'
                       f'   unexpected error:\n         "{exc_instance}"\n'
                       f'===============FRAMES TRACEBACK END===================\n\n'
                       )
                txt_msg = (

                       f'{tarcer_msg}\n\n'
                       f'   {'\n'.join([f'{_}' for _ in line.split('\n')])}\n'
                       f'   unexpected error:\n         "{exc_instance}"\n'

                       )
                print(txt)
                arguments = '({pos}, {named})'.format(
                    pos=', '.join(str(arg) for arg in args),
                    named=', '.join(f'{key}={val}' for key, val in kwargs.items())
                )
                line = [
                    F.name_of_executable_file_c(),
                    F.now(),
                    ver,
                    F.user_name(),
                    F.computer_name(),
                    filename,
                    funcd.__name__,
                    arguments,
                    lineno,
                    line,
                    exc_instance,
                    str(traceback.extract_tb(exc_traceback))
                ]
                add_error_line_in_debug_reestr(line)
                QtCore.QTimer.singleShot(0, lambda:
                    msgbox(txt_msg, time_life=10, icon=QtWidgets.QMessageBox.Critical,app_self=app_self,fontsize=8))
                return response_after_error # 19.06.2026
        return wrapper
    if funcd is None:
        return decorator
    return decorator(funcd)

def add_error_line_in_debug_reestr(line: list):
    if not F.is_debug():
        filename = F.now('%Y-%m.txt') # 24.12.2025
        path = fr'Z:\MES_setup\errors\debug\{filename}'

        with open(path, 'a+', encoding='utf8') as f:
            f.write('|'.join(str(column).replace('|', '%7C') for column in line) + '\n')
        try:
            app_name = F.name_of_executable_file_c().strip('.py')
            user = str(F.user_name()).replace('.', '-')
            finger = '-'.join((user, F.now('%Y-%m-%d-%H%M%S'), app_name))
            srv_report_path = fr'Z:\MES_setup\errors\http_client_errors\{finger}.json'
            from project_cust_38.Cust_client_socket import HttpSessionTelemetry as tcp_telemetry
            tcp_telemetry.dump_jsonl(srv_report_path)
        except Exception as e:
            print()

def add_err_to_debug(list, path):
    if F.existence_file_c(path) == False:
        F.save_file(path, [list])
    else:
        file_debug = F.open_file_c(path, utf8=True, separ='|')
        file_debug.append(list)
        F.save_file(path, file_debug)



def msgboxgYN(msg, btn0_name="Да", btn1_name="Нет", func_theme = '', icon = QtWidgets.QMessageBox.Question,fontsize=14,icon_str=None,
              title: str = "Внимание!",app_self=None): # 24.12.2025
    """icon = NoIcon, Question, Information, Warning, Critical """
    if icon_str != None:
        icon = eval(f'QtWidgets.QMessageBox.{icon_str}')
    msgBox = QtWidgets.QMessageBox(app_self)
    # self.modal = 1
    msgBox.setIcon(icon)
    font = msgBox.font()
    font.setPointSize(int(fontsize))
    msgBox.setFont(font)
    msgBox.setText(msg)
    msgBox.setWindowTitle(title)
    btn_A_width = 95
    btn_A_width_calced = len(btn0_name) * fontsize
    if btn_A_width_calced > btn_A_width:
        btn_A_width = btn_A_width_calced
    btn_B_width = 95
    btn_B_width_calced = len(btn1_name) * fontsize
    if btn_B_width_calced > btn_B_width:
        btn_B_width = btn_B_width_calced
    btn_width = max([btn_A_width, btn_B_width])
    # msgBox.setStandardButtons(QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.Cancel)
    buttonoptionA = msgBox.addButton(btn0_name, QtWidgets.QMessageBox.YesRole)
    buttonoptionA.setFixedSize(btn_width, 30)
    buttonoptionA.setFont(font)

    buttonoptionB = msgBox.addButton(btn1_name, QtWidgets.QMessageBox.AcceptRole)
    buttonoptionB.setFixedSize(btn_width, 30)
    buttonoptionB.setFont(font)

    msgBox.setWindowModality(QtCore.Qt.ApplicationModal)
    # msgBox.setWindowFlags(QtCore.Qt.WindowStaysOnTopHint)
    # msgBox.setFocus()
    if func_theme != '':
        func_theme(msgBox)
    else:
        try:
            msgBox.setStyleSheet(CFG.Config.window_manager.active.window.styleSheet())
        except:
            config_theme_path = F.sep().join([F.path_to_execut_file_c(), 'css', 'current_theme_name.txt'])
            if F.existence_file_c(config_theme_path):
                theme = F.load_file(config_theme_path)
                apply_css_theme(msgBox, theme)
            else:
                msgBox.setStyleSheet(None)

    returnValue = msgBox.exec()

    # msgBox.buttonClicked.connect(msgButtonClick)
    if returnValue == 0:
        return True
    return False

#def msg_dialog_box_get_table(self, msg, btn0_name="Да", btn1_name="Нет", func_theme = '', icon = QtWidgets.QMessageBox.Question):
#    self.msgboxg_get_table = None
#
#   self.w3 = msgboxg(self,msg)
#   
#    return 

def msgboxgYN_delay(
        msg: str,
        btn0_name: str = "Да",
        btn1_name: str = "Отмена",
        func_theme='',
        icon=QtWidgets.QMessageBox.Question,
        fontsize=14,
        icon_str=None,
        title: str = "Внимание!",
        app_self=None,
        delay_sec: int = 5,
        lock_btn0: bool = True,
        lock_btn1: bool = False,
        wait_text: str = '',
        success_text: str = '',
) -> bool:
    """Диалог вопроса ДА/НЕТ с временной блокировкой подтверждения

    @delay_sec Длительность блокировки
    @lock_btn0 Заблокировать кнопку принять
    @lock_btn1 Заблокировать кнопку Отмены
    @wait_text Текст демнстрируемый во время ожидания таймера
    @success_text Текст демонстрируемый после ожидания таймера
    """

    if icon_str is not None:
        icon = getattr(QtWidgets.QMessageBox, icon_str, QtWidgets.QMessageBox.Question)

    msgBox = QtWidgets.QMessageBox(app_self)
    msgBox.setIcon(icon)

    font = msgBox.font()
    font.setPointSize(int(fontsize))
    msgBox.setFont(font)

    msgBox.setText(msg)
    msgBox.setWindowTitle(title)
    msgBox.setWindowModality(QtCore.Qt.ApplicationModal)

    buttonoptionA = msgBox.addButton(btn0_name, QtWidgets.QMessageBox.YesRole)
    buttonoptionA.setFixedSize(110, 32)
    buttonoptionA.setFont(font)

    buttonoptionB = msgBox.addButton(btn1_name, QtWidgets.QMessageBox.AcceptRole)
    buttonoptionB.setFixedSize(110, 32)
    buttonoptionB.setFont(font)

    if func_theme != '':
        func_theme(msgBox)

    config_theme_path = F.sep().join([F.path_to_execut_file_c(), 'css', 'current_theme_name.txt'])
    if F.existence_file_c(config_theme_path):
        theme = F.load_file(config_theme_path)
        apply_css_theme(msgBox, theme)
    else:
        msgBox.setStyleSheet(None)

    lock_btns = []
    if lock_btn0:
        lock_btns.append((buttonoptionA, btn0_name))
    if lock_btn1:
        lock_btns.append((buttonoptionB, btn1_name))



    if delay_sec and delay_sec > 0:
        for (btn, text) in lock_btns:
            btn.setEnabled(False)
        if wait_text:
            msgBox.setInformativeText(wait_text)

        remaining = {"sec": int(delay_sec)}

        def update_countdown():
            sec = remaining["sec"]
            for (btn, btn_text) in lock_btns:

                if sec > 0:
                    btn.setText(f"{btn_text} ({sec})")
                    msgBox.setInformativeText('')
                    remaining["sec"] -= 1
                else:
                    btn.setText(btn_text)
                    btn.setEnabled(True)
                    if success_text:
                        msgBox.setInformativeText(success_text)
                    timer.stop()

        timer = QtCore.QTimer(msgBox)
        timer.timeout.connect(update_countdown)
        update_countdown()
        timer.start(1000)

    msgBox.exec()

    clicked = msgBox.clickedButton()
    if clicked == buttonoptionA:
        return True
    return False


def msgbox(msg, btn0_name="OK", func_theme = '', time_life = 0, icon = QtWidgets.QMessageBox.Information,fontsize=14,
           icon_str=None,stylesheet=None,app_self=None):
    """icon = NoIcon, Question, Information, Warning, Critical """
    if icon_str != None:
        icon = eval(f'QtWidgets.QMessageBox.{icon_str}')
    try:
        msgBox = QtWidgets.QMessageBox(app_self)
        msgBox.setIcon(icon)
        msgBox.setText(msg)
        font = msgBox.font()
        font.setPointSize(int(fontsize))
        msgBox.setFont(font)
        msgBox.setWindowTitle("Внимание!")
        # msgBox.setStandardButtons(QtWidgets.QMessageBox.Ok)  # | QtWidgets.QMessageBox.Cancel)
        msgBox.setWindowFlags(QtCore.Qt.WindowStaysOnTopHint)
        msgBox.setWindowModality(QtCore.Qt.ApplicationModal)

        buttonoptionA = msgBox.addButton(btn0_name, QtWidgets.QMessageBox.YesRole)

        buttonoptionA.setFixedSize(90,30)
        buttonoptionA.setFont(font)
        if time_life>0:
            QtCore.QTimer.singleShot(round(time_life*1000), lambda: msgBox.done(0))

        if stylesheet:
            msgBox.setStyleSheet(stylesheet)
        else:
            try:
                msgBox.setStyleSheet(CFG.Config.window_manager.active.window.styleSheet())
            except:
                config_theme_path = F.sep().join([F.path_to_execut_file_c(), 'css', 'current_theme_name.txt'])
                if F.existence_file_c(config_theme_path):
                    theme = F.load_file(config_theme_path)
                    apply_css_theme(msgBox, theme)
                else:
                    msgBox.setStyleSheet(None)

        returnValue = msgBox.exec()

        #msgBox.exec_()
        if func_theme != '':
            func_theme(msgBox)
    except:
        print(f'Ошибка вывода в  gui {msg}')

def _take_clmn_width_into_filtr(tblf,tbl):

    for i in range(tblf.columnCount()):
        tblf.setColumnWidth(i, tbl.columnWidth(i))
        tblf.horizontalHeaderItem(i).setForeground(tbl.horizontalHeaderItem(i).foreground())
        if tbl.isColumnHidden(i):
            tblf.hideColumn(i)
        else:
            tblf.showColumn(i)
    tblf.horizontalScrollBar().setValue(tbl.horizontalScrollBar().value())
    sync_v_scrollbar_policy(tblf, tbl)

def sync_v_scrollbar_policy(tblf, tbl):
    def _do():
        if tbl.verticalScrollBar().isVisible():
            tblf.setVerticalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOn)
        else:
            tblf.setVerticalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOff)
    QtCore.QTimer.singleShot(0, _do)

def sync_vertical_scroll(tbl,tblf):
    # отключаем старые подключения через сохранённые ссылки
    old_vscroll_conn = getattr(tblf, '_vscroll_conn', None)
    if old_vscroll_conn:
        try:
            tbl.verticalScrollBar().valueChanged.disconnect(old_vscroll_conn)
        except (TypeError, RuntimeError):
            pass
    def mod_vscroll(tbl, tblf, val):
        tblf.verticalScrollBar().setValue(val)
    # сохраняем ссылки на слоты
    tblf._vscroll_conn = tblf.verticalScrollBar().setValue

    tbl.verticalScrollBar().valueChanged.connect(
        partial(mod_vscroll, tbl, tblf))
    tblf.setVerticalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOff)

def sync_horizontal_scroll(tbl,tblf):
    # отключаем старые подключения через сохранённые ссылки
    old_scroll_conn = getattr(tblf, '_scroll_conn', None)
    if old_scroll_conn:
        try:
            tbl.horizontalScrollBar().valueChanged.disconnect(old_scroll_conn)
        except (TypeError, RuntimeError):
            pass
    def mod_scroll(tbl, tblf, val):
        tblf.horizontalScrollBar().setValue(val)
    # сохраняем ссылки на слоты
    tblf._scroll_conn = tblf.horizontalScrollBar().setValue

    tbl.horizontalScrollBar().valueChanged.connect(
        partial(mod_scroll, tbl, tblf))
    tblf.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOff)



def __fit_table_band_height(tblf, row_height, count_rows, editable):
    if not tblf.rowCount():
        return
    tblf.ensurePolished()
    header = tblf.horizontalHeader()
    header.ensurePolished()
    header_height = 0
    if not header.isHidden():
        header_height = min(header.maximumHeight(), max(header.minimumHeight(), header.sizeHint().height()))

    if editable:
        editor = QtWidgets.QLineEdit(tblf.viewport())
        editor.hide()
        grid_height = int(tblf.showGrid())
        row_height = max(row_height, editor.sizeHint().height() + grid_height)
        editor.deleteLater()

    height = header_height + 2 * tblf.frameWidth()
    for row in range(min(count_rows, tblf.rowCount())):
        if tblf.isRowHidden(row):
            continue
        if editable:
            widgets = [tblf.cellWidget(row, col) for col in range(tblf.columnCount())
                       if not tblf.isColumnHidden(col)]
            combo_height = max((max(widget.sizeHint().height(), widget.minimumHeight()) + grid_height
                               for widget in widgets if isinstance(widget, QtWidgets.QComboBox)), default=0)
            tblf.setRowHeight(row, max(row_height, combo_height))
            for widget in widgets:
                label = getattr(widget, 'instance', None)
                if isinstance(label, InteractiveLabelInstance):
                    label._update_button_sizes()
        else:
            tblf.setRowHeight(row, max(row_height, tblf.sizeHintForRow(row)))
        height += tblf.rowHeight(row)

    scrollbar = tblf.horizontalScrollBar()
    scroll_policy = tblf.horizontalScrollBarPolicy()
    if scroll_policy == Qt.ScrollBarAlwaysOn or (
            scroll_policy == Qt.ScrollBarAsNeeded and scrollbar.maximum() > scrollbar.minimum()):
        height += scrollbar.sizeHint().height()
    tblf.setFixedHeight(height)


def _load_tbl(tbl:QtWidgets.QTableWidget,tblf:QtWidgets.QTableWidget,hidden_scrol=False,count_rows=1,*,editable=False):
    h_tbl = tbl.horizontalHeader()
    #print(f"_load_tbl START: {h_tbl.receivers(h_tbl.sectionResized)}")
    QtWidgets.QApplication.processEvents()
    #print(f"_load_tbl после processEvents: {h_tbl.receivers(h_tbl.sectionResized)}")
    font = QtGui.QFont()
    font.setPointSize(8)
    tblf.verticalHeader().setFont(font)
    tblf.horizontalHeader().setFont(font)
    #print(f"_load_tbl после цикла колонок: {h_tbl.receivers(h_tbl.sectionResized)}")
    _take_clmn_width_into_filtr(tblf,tbl)
    non_zero_height = 0

    def find_heigt_row_sub_tbl(tbl:QtWidgets.QTableWidget):
        t = TableContext(tbl)
        for row in t.rows():
            for clmn in t.nf.keys():
                sub_t = row.get_sub_table(clmn)
                if sub_t:
                    return find_heigt_row_sub_tbl(sub_t)
            return row.heigt
        return 0
    if editable:
        tblf.setWordWrap(False)
    else:
        for i in range(tbl.rowCount()):
            if tbl.rowHeight(i)>0:
                non_zero_height = find_heigt_row_sub_tbl(tbl)
                break
    if non_zero_height == 0:
        non_zero_height = 24
    #print(f"_load_tbl после find_height: {h_tbl.receivers(h_tbl.sectionResized)}")
    if hidden_scrol:
        tblf.verticalHeader().setSectionResizeMode(QtWidgets.QHeaderView.ResizeMode.Stretch)
        sync_horizontal_scroll(tbl, tblf)

        old_resize_conn = getattr(tblf, '_resize_conn', None)
        if old_resize_conn:
            try:
                tbl.horizontalHeader().sectionResized.disconnect(old_resize_conn)
            except (TypeError, RuntimeError):
                pass

        def sync_columns(tblf, logicalIndex, oldSize, newSize):
            tblf.setColumnWidth(logicalIndex, newSize)



        tblf._resize_conn = partial(sync_columns, tblf)
        tbl.horizontalHeader().sectionResized.connect(tblf._resize_conn)#изменения ширины столбца в фильтр

        setCustData(tbl,dumps_widget_path(tblf),modifier='filtr')#для подключения в TableContext

        TblFieldOrderMngr.sync_visual_order_headers(tblf, tbl.horizontalHeader().saveState())#чтобы это увидел рендер  только порядок

        tblf.horizontalHeader().setSectionResizeMode(QtWidgets.QHeaderView.Fixed)
        sync_v_scrollbar_policy(tblf,tbl)
        
        #print(f"_load_tbl после hidden_scrol: {h_tbl.receivers(h_tbl.sectionResized)}")


    tblf.verticalHeader().setSectionResizeMode(QtWidgets.QHeaderView.Fixed)
    tblf._mes_table_band = (non_zero_height, count_rows, editable)
    __fit_table_band_height(tblf, *tblf._mes_table_band)
    sync_vheader_width(tblf,tbl)

# ---------------------------------------------------------------------------
# Дамп
# ---------------------------------------------------------------------------

def dump_widget_path(target: QObject) -> list[dict[str, Any]]:
    """
    Построить сериализуемый путь от top-level предка до `target`.

    Каждый уровень — словарь:
        {
            "class": str,   # metaObject().className()
            "name":  str,   # objectName() (может быть "")
            "index": int,   # позиция среди соседей с тем же (class, name)
        }

    Индекс считается среди детей того же родителя, совпадающих по
    *и по классу, и по objectName*. Именно этот же фильтр применяется
    при восстановлении, поэтому индексы согласованы.

    Первый элемент — top-level виджет (`parent() is None`),
    последний — сам `target`.
    """
    # 1) поднимаемся от target к корню, запоминая объекты
    chain: list[QObject] = []
    node: QObject | None = target
    while node is not None:
        chain.append(node)
        node = node.parent()
    chain.reverse()

    # 2) для каждого уровня фиксируем (class, name, index)
    path: list[dict[str, Any]] = []
    for node in chain:
        parent = node.parent()
        class_name = node.metaObject().className()
        name = node.objectName()

        if parent is None:
            index = 0
        else:
            same_kind = [
                child for child in parent.children()
                if child.metaObject().className() == class_name
                and child.objectName() == name
            ]
            index = same_kind.index(node)

        path.append({"class": class_name, "name": name, "index": index})

    return path


def dumps_widget_path(target: QObject, **json_kwargs: Any) -> str:
    """То же, что dump_widget_path, но сразу JSON-строка (удобно класть в файл/QSettings)."""
    json_kwargs.setdefault("ensure_ascii", False)
    return json.dumps(dump_widget_path(target), **json_kwargs)


# ---------------------------------------------------------------------------
# Восстановление
# ---------------------------------------------------------------------------

def restore_widget_by_path(
    path: list[dict[str, Any]] | str,
    root: QObject | None = None,
) -> QObject | None:
    """
    Найти виджет по пути, построенному dump_widget_path / dumps_widget_path.

    `root` — виджет-корень (обычно главное окно). Если None, корень первого
    уровня ищется среди QApplication.topLevelWidgets() по (class, name, index).

    Возвращает найденный QObject либо None, если текущее дерево не совпало.
    """

    def _resolve_top_level_root(level: dict[str, Any]) -> QObject | None:
        """Найти top-level виджет приложения, соответствующий описанию уровня."""
        app = QApplication.instance()
        if app is None:
            return None

        candidates = [
            w for w in app.topLevelWidgets()
            if w.metaObject().className() == level["class"]
               and (not level["name"] or w.objectName() == level["name"])
        ]
        index = level["index"]
        return candidates[index] if index < len(candidates) else None

    def _find_matching_child(parent: QObject, level: dict[str, Any]) -> QObject | None:
        """
        Найти прямого ребёнка `parent`, совпадающего с уровнем пути
        по (class, name, index). Фильтр идентичен тому, что в dump_widget_path,
        поэтому индексы согласованы.
        """
        candidates = [
            child for child in parent.children()
            if child.metaObject().className() == level["class"]
               and (not level["name"] or child.objectName() == level["name"])
        ]
        index = level["index"]
        return candidates[index] if index < len(candidates) else None

    if isinstance(path, str):
        path = json.loads(path)
    if not path:
        return None

    # 1) определить корень
    if root is None:
        root = _resolve_top_level_root(path[0])
        if root is None:
            return None

    # 2) спуск по уровням, начиная со второго
    node: QObject = root
    for level in path[1:]:
        node = _find_matching_child(node, level)
        if node is None:
            return None
    return node



@progress_decorator
def get_answ_ai(promt,hook_prog_bar=None):
    return get_answ_ai_orcarouter(prompt=promt,hook_prog_bar=hook_prog_bar)


def get_answ_ai_orcarouter(prompt, hook_prog_bar=None):#https://www.orcarouter.ai/console/token?tab=connect&client=deepseek-harness
    api_key = 'sk-orca-xzFj4XWLpL3L4eycvxMt0cRIQMEEAdzvl8R7Yr3KN8C'
    api_key = 'sk-orca-garVT7LGKao3VmCACo1ljkjljXUcLYhwChOnYuSVvyW'
    from openai import OpenAI, APIError, APITimeoutError
    import httpx
    client = OpenAI(
        base_url="https://api.orcarouter.ai/v1",
        api_key=api_key,
        http_client=httpx.Client(),  # без прокси
        timeout = 30.0,
    )

    try:
        response = client.chat.completions.create(
            #model="deepseek/deepseek-v4-flash-free",
            #model="tencent/hy3-free",
            #model="deepseek/deepseek-v4.1-flash-1214-free",
            model="z-ai/glm-5.3-flash-free",
            messages=[{"role": "user", "content": prompt}],
        )
        # успех
        return 200, response.choices[0].message.content
    except APITimeoutError as e:
        # Таймаут 
        return 408, f"Timeout error: {str(e)}"
    except APIError as e:
        # Ошибка 
        return e.status_code, f"API error: {e.message}"
    except Exception as e:
        # другая ошибка (сеть, таймаут и т.п.)
        return 500, f"Unexpected error: {str(e)}"


def get_answ_ai_openrouter(promt,
                    hook_prog_bar=None):  # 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


    hook_prog_bar.set(1)
    hook_prog_bar.text('Построение запроса')
    # Replace with your OpenRouter API key https://openrouter.ai/settings/keys
    API_KEY = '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'#get_answ_ai_pz
    #API_KEY = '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'#get_answ_ai_pz2
    API_URL = 'https://openrouter.ai/api/v1/chat/completions'
    # Define the headers for the API request
    headers = {
        'Authorization': f'Bearer {API_KEY}',
        'Content-Type': 'application/json'
    }
    len(promt) / 1011  
    # Define the request payload (data)
    #data = {
    #    "model": "deepseek/deepseek-chat:free",
    #    "messages": [{"role": "user", "content": promt}]
    #}
    data = {
        "model": "deepseek/deepseek-chat-v3-0324",
        "messages": [{"role": "user", "content": promt}]
    }

    # Send the POST request to the DeepSeek API
    hook_prog_bar.set(5)
    hook_prog_bar.text('Анализ данных подождите...')
    response = requests.post(API_URL, json=data, headers=headers,verify=False)
    hook_prog_bar.set(99)
    hook_prog_bar.text('Компоновка результата')
    # Check if the request was successful
    if response.status_code == 200:
        #print("API Response:", response.json())
        return response.status_code, response.json()['choices'][0]['message']['content']
    else:
        return response.status_code, f"Failed to fetch data from API. Status Code:{response.status_code}"


class PageManager:
    """Менеджер постраничного просмотра в таблице"""

    """
    Пример использования:
    test_data = [
        ['№', 'Наименование'],
        [1, 'Первая строка'],
        [2, 'Вторая строка'],
    ]
    
    pm = CQT.PageManager(page_size=20)
    
    data = [
        {
            '№': i + 1,
            'Наименование': f'Строка {i + 1}',
        }
        for i in range(235)
    ]
    
    CQT.msgboxg_get_table(
        window,
        'длинное сообщение' * 666,
        data,
        page_manager=pm
    )
    """

    def __init__(self, page_size: int = 100) -> None:
        page_size = F.valm(page_size)
        if page_size <= 0:
            raise ValueError("некорректно значение page_Size")

        self.page_size = page_size
        self.current_page = 1
        self.total_count = 0

        self.__data = []
        self.__user_data = None
        self.__list_has_head = False

    @property
    def count_pages(self) -> int:
        if self.total_count == 0: return 0
        return (
            self.total_count + self.page_size - 1
        ) // self.page_size

    @property
    def shown_page(self):
        if self.total_count == 0: return 0
        return self.current_page

    @property
    def can_go_back(self):
        return (
            self.total_count > 0
            and self.current_page > 1
        )

    @property
    def can_go_forward(self):
        return self.current_page < self.count_pages

    @property
    def logical_current_page(self):
        return self.current_page - 1

    def set_data(self, data, user_data: typing.Any = None):
        if isinstance(data, QtWidgets.QTableWidget):
            data = list_from_wtabl_c(data, rez_dict=True)
        if data is None:
            data = []
        if not isinstance(data, (list, dict)):
            raise TypeError("Некорректные входные данные")
        self.__data = data
        self.__user_data = user_data

        self.__list_has_head = bool(
            isinstance(data, list)
            and data
            and isinstance(data[0], list)
        )

        if self.__list_has_head:
            self.total_count = len(data) - 1
        else:
            self.total_count = len(data)

        self.total_count = max(0, self.total_count)
        self.current_page = 1

        self.__validate_user_data()

    def __validate_user_data(self):
        if not self.__user_data: return

        is_data_list = isinstance(self.__data, list)
        is_data_dict = isinstance(self.__data, dict)
        is_user_data_list = isinstance(self.__user_data, list)
        is_user_data_dict = isinstance(self.__user_data, dict)
        if is_data_list:
            if (
                not is_user_data_list
                or len(self.__user_data) != len(self.__data)
            ):
                logger.warning('len(__user_data) != len(self.__data)')
                return
        if is_data_dict:
            if not is_user_data_dict:
                logger.warning('type(__user_data) != type(self.__data)')
                return

            if any(
                key not in self.__user_data
                for key in self.__data
            ):
                logger.warning('__user_data.keys() != self.keys()')
                return

    def __bounds(self) -> tuple[int, int]:
        start = self.logical_current_page * self.page_size
        return start, start + self.page_size

    def __slice_data(self, data: typing.Any):
        start, end = self.__bounds()
        if isinstance(data, dict): # todo
            keys = list(self.__data.keys())[start:end]
            return {
            key: data[key]
                for key in keys
                if key in data
            }
        if self.__list_has_head:
            return [
                data[0],
                *data[start + 1: end + 1]
            ]
        return data[start: end]

    def page_data(self) -> tuple[typing.Any, typing.Any]:
        data = self.__slice_data(self.__data)
        user_data = None

        if self.__user_data:
            user_data = self.__slice_data(self.__user_data)
        return data, user_data

    def first(self):
        """Назначить первую страницу"""
        return self.__set_current_page(1)

    def previous(self):
        """Назначить предыдущую страницу"""
        return self.__set_current_page(self.logical_current_page)

    def next(self):
        """Назначить следующую страницу"""
        return self.__set_current_page(self.current_page + 1)

    def last(self):
        """Назначить последнюю страницу"""
        return self.__set_current_page(self.count_pages)

    def __set_current_page(self, page: int):
        old_page = self.current_page

        if self.count_pages == 0:
            self.current_page = 1
        else:
            self.current_page = max(
                1, min(F.valm(page), self.count_pages)
            )
        return old_page != self.current_page

def get_headers(table: QtWidgets.QTableWidget,aliases_header:bool=False):

    use_aliases = True if aliases_header else False
    result = []
    for i in range(table.columnCount()):
        item = table.horizontalHeaderItem(i)
        if item is None:
            result.append(None)
            continue
        internal_name = item.data(QtCore.Qt.UserRole)
        if use_aliases and internal_name is not None:
            try:
                json.dumps(internal_name, sort_keys=True)
            except (TypeError, ValueError):
                internal_name = item.text()
            result.append(internal_name)
        else:
            result.append(item.text())
    return result


class Dialog_tbl(QtWidgets.QDialog):  # диалоговое окно
    def __init__(self, parent, msg:str, dict_or_list, btn0_name:str="Ввод",
                 btn1_name:str="Отмена", func_validate=None,
                 disable_btn0=False, disable_btn1=False, load_summ=False,
                 show_filtr=True, WindowTitle='Выбор варианта',
                 style_icon='SP_MessageBoxInformation', func_oform_tbl=None,
                 use_first_row_as_header=True, print_hat=True,
                 func_btn0=None, selection_from_tbl=False, ExtendedSelection=True, selectRows=False,
                 func_oform_filtr=None, load_links=False, conn_func_label_link=None, styleSheet=None, parent_self=None,
                 sortingEnabled=False, not_standart_close=False, save_column_sort_hh: bool = False,
                 aliases_header:dict=None,SelectionMode:SelectionModes|None=None,show_mode=None,fnc_drag_drop=None,max_width_clms=200,
                 fnc_dbl_clck=None,fnc_currentItemChanged=None,auto_type=False,dict_or_list_user_data=None,
                 page_manager: PageManager = None,
                 decorate_dialog: typing.Callable[["Dialog_tbl"], None] = None,
                 floating_btn_mngr:FloatingButtonManager=None,selectionBehavior:SelectionBehaviors|None=None
        ):
        """        #SP_MessageBoxCritical
        #SP_MessageBoxInformation
        #SP_MessageBoxQuestion
        #SP_MessageBoxWarning"""

        from project_cust_38.dialog import Ui_Dialog
        super(Dialog_tbl, self).__init__()
        self.print_hat = print_hat
        self.parent_self = parent_self
        self.glob_selection_from_tbl = selection_from_tbl
        space = 10
        y_space = 15
        x_space = 55
        label_x_start = x_space
        label_y_start = space
        btn_height = 30
        self.show_mode = show_mode
        self.ui = Ui_Dialog()
        self.ui.setupUi(self)
        self.hide_widgets()
        #======drdr===========
        self.fnc_drag_drop = fnc_drag_drop
        self._drag_start = None
        #--------------------
        #=======fr_sheets=======
        self.page_manager = page_manager
        self.ui.fr_sheets.setVisible(self.page_manager is not None)

        ## === Поля fill_wtabl
        self.auto_type = auto_type
        self.load_links = load_links
        self.conn_func_label_link = conn_func_label_link
        self.tbl_style_sheets = styleSheet
        self.tbl_sorting_enabled = sortingEnabled if self.page_manager is None else False
        self.ogr_maxshir_kol = max_width_clms
        self.save_column_sort_hh = save_column_sort_hh
        self.aliases_header = aliases_header
        self.selection_mode = SelectionMode
        self.select_rows = selectRows
        self.extended_selection = ExtendedSelection
        self.floating_btn_mngr = floating_btn_mngr
        self.selection_behavior = selectionBehavior
        self.headers_hash = None
        if page_manager is not None:
            load_icons(
                self,
                26,
                dir=str(F.Cust_path(F.path_to_caller_file_c(False))) + F.sep() + 'icons' + F.sep()
            )


        #======================

        self._out_formats: dict[str, str] = {}
        self._group_periods: dict[str, str] = {}
        self.ui.btn_add_res_field.clicked.connect(self.on_click_add_sum_fields)
        self.ui.btn_add_gr_field.clicked.connect(self.on_click_add_group_field)
        self.ui.btn_del_gr_field.clicked.connect(lambda *_: self.on_click_drop_field(self.ui.tbl_add_gr_field))
        self.ui.btn_del_res_field.clicked.connect(lambda *_: self.on_click_drop_field(self.ui.tbl_add_res_field))
        self.ui.btn_ok.clicked.connect(self.on_click_group_by)
        self.ui.btn_reset.clicked.connect(self.clear_add_field_tables)
        self.ui.cmb_action.addItems(['Файл',
                                     'Сохранить Exel как...',
                                     'Сохранить выдел. область Exel как...',
                                     'Компоновка',
                                     'Анализ таблицы'])
        self.ui.cmb_action.activated[int].connect(self.select_action)

        tbl = self.ui.tbl
        tblf = self.ui.tbl_filtr
        tbl.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.myparent = parent

        self.ui.tbl.doubleClicked.connect(self.select_row)

        try:
            icon = QtGui.QIcon(QtWidgets.QApplication.style().standardIcon(eval(f'QtWidgets.QStyle.{style_icon}')))
            self.ui.lbl_icon.setPixmap(icon.pixmap(24, 24))
        except:
            self.ui.lbl_icon.setText(style_icon)
            ft = self.ui.lbl_icon.font()
            ft.setPixelSize(18)
            self.ui.lbl_icon.setFont(ft)

        self.msgboxg_get_table = None
        
        self.ui.lbl_text.setText(msg)
        ft = self.ui.lbl_text.font()
        ft.setPixelSize(18)
        self.ui.lbl_text.setFont(ft)
        self.ui.lbl_text.setWordWrap(True)

        self.colorful_edit = True



        if isinstance(dict_or_list, QtWidgets.QTableWidget):
            list_usefull_rows = [_ for _ in range(dict_or_list.rowCount()) if not dict_or_list.isRowHidden(_)]
            tbl.setSortingEnabled(sortingEnabled)
            tbl.setRowCount(len(list_usefull_rows))

            if dict_or_list.verticalHeaderItem(0):
                tbl.setVerticalHeaderLabels(
                    [dict_or_list.verticalHeaderItem(_).text() for _ in range(dict_or_list.rowCount()) if
                     _ in list_usefull_rows])
                for i, row in enumerate(list_usefull_rows):
                    tbl.verticalHeaderItem(i).setFont(dict_or_list.verticalHeaderItem(row).font())

            list_usefull_cols = [_ for _ in range(dict_or_list.columnCount()) if
                                 not dict_or_list.isColumnHidden(_) and dict_or_list.columnWidth(_) > 3]

            tbl.setColumnCount(len(list_usefull_cols))
            for i, column in enumerate(list_usefull_cols):
                tbl.setColumnWidth(i, dict_or_list.columnWidth(column))

            tbl.horizontalHeader().setStretchLastSection(True)
            tbl.horizontalHeader().setSectionResizeMode(QtWidgets.QHeaderView.Interactive)
            if dict_or_list.horizontalHeaderItem(0):
                tbl.setHorizontalHeaderLabels([dict_or_list.horizontalHeaderItem(_).text() for _ in list_usefull_cols])
                for i, column in enumerate(list_usefull_cols):
                    tbl.horizontalHeaderItem(i).setFont(dict_or_list.horizontalHeaderItem(column).font())

            for i, row in enumerate(list_usefull_rows):

                tbl.setRowHeight(i, dict_or_list.rowHeight(row))

                for j, column in enumerate(list_usefull_cols):

                    item = dict_or_list.item(row, column)
                    if item is not None:
                        new_item = QtWidgets.QTableWidgetItem(item.text())
                        new_item.setFont(item.font())
                        new_item.setBackground(item.background())  # Копируем стиль
                        new_item.setForeground(item.foreground())
                        new_item.setFlags(item.flags())
                        tbl.setItem(i, j, new_item)
            if FillHorizontalHeaderSort.is_mutable(dict_or_list): # 16.07.25
                FillHorizontalHeaderSort(tbl)
        else:
            if dict_or_list == None or len(dict_or_list) == 0:
                if dict_or_list_user_data is None or len(dict_or_list_user_data) == 0:
                    return
                # ======================работа через дата ==========================================
                if isinstance(dict_or_list_user_data[0], dict):
                    dict_or_list = [{k: '' for k in _} for _ in dict_or_list_user_data]
                if isinstance(dict_or_list_user_data[0], list):
                    dict_or_list = ['' for _ in dict_or_list_user_data[1:]]
                    dict_or_list.insert(0, dict_or_list_user_data[0][:])
                # ============================================================================
            if not use_first_row_as_header and dict_or_list:
                self.colorful_edit = False
                if isinstance(dict_or_list[0], dict):
                    #dict_or_list.insert(0, {k: str(i) for i, k in enumerate(dict_or_list[0].keys())})
                    pass
                else:
                    dict_or_list.insert(0, [str(i) for i, v in enumerate(dict_or_list[0])])

            if self.page_manager is not None:
                self.page_manager.set_data(
                    dict_or_list,
                    dict_or_list_user_data
                )
                # dict_or_list, dict_or_list_user_data = self.page_manager.page_data()
                # set_page(
                #     self.page_manager.shown_page,
                #     self.page_manager.count_pages
                # )

                def change_page(change_func):
                    if not change_func():
                        return
                    self.fill_current_page()

                self.fill_current_page()

                self.ui.btn_skip_back.clicked.connect(
                    lambda: change_page(self.page_manager.first)
                )
                self.ui.btn_back.clicked.connect(
                    lambda: change_page(self.page_manager.previous)
                )
                self.ui.btn_skip_forward.clicked.connect(
                    lambda: change_page(self.page_manager.last)
                )
                self.ui.btn_forward.clicked.connect(
                    lambda: change_page(self.page_manager.next)
                )
            else:
                self.fill_dialog_tbl(
                    dict_or_list,
                    dict_or_list_user_data
                )
            # fill_wtabl(dict_or_list, tbl, height_row=25, auto_type=auto_type, colorful_edit=self.colorful_edit,
            #            load_links=load_links, conn_func_label_link=conn_func_label_link,styleSheet=styleSheet,
            #            parent_self=parent_self,sortingEnabled=sortingEnabled, ogr_maxshir_kol=max_width_clms,
            #            save_column_sort_hh=save_column_sort_hh,aliases_header=aliases_header,
            #            dict_or_list_user_data=dict_or_list_user_data)


        #===============================resize==================================
        self.headers_hash = F.hash_data({'headers':get_headers(self.ui.tbl,self.aliases_header)})
        set_title_for_resize_event(tbl,self.headers_hash)
        if parent is not None:
            connect_to_resize_tablew(parent, tbl, qt_tmp_dir())
        #===============================resize==================================

        if selectRows:
            tbl.setSelectionBehavior(QtWidgets.QTableWidget.SelectionBehavior.SelectRows)
        else:
            tbl.setSelectionBehavior(QtWidgets.QTableWidget.SelectionBehavior.SelectItems)

        if ExtendedSelection:
            tbl.setSelectionMode(QtWidgets.QTableWidget.SelectionMode.ExtendedSelection)
        else:
            tbl.setSelectionMode(QtWidgets.QTableWidget.SelectionMode.SingleSelection)

        if SelectionMode:
            tbl.setSelectionMode(eval(f'QtWidgets.QTableWidget.SelectionMode.{SelectionMode}'))

        if selectionBehavior:
            tbl.setSelectionBehavior(eval(f'QtWidgets.QTableWidget.SelectionBehavior.{self.selection_behavior}'))

        tbl.setProperty('_drdr', 'False')
        #==============drdr===========
        if self.fnc_drag_drop:
            tbl.setProperty('_drdr','True')
            self.scroll_drag_speed = 200 # миллисекунды между шагами прокрутки
            self.scroll_drag_step  = 5 # пиксели за один вызов таймера
            self.scroll_margin = 30 # пиксели от верхнего/нижнего края viewport

            def _update_auto_scroll():
                if not self._drag_line or self._drag_start_row is None:
                    return

                viewport_rect = tbl.viewport().rect()
                cursor_pos = tbl.viewport().mapFromGlobal(QtGui.QCursor.pos()).y()

                direction = 0

                if cursor_pos < viewport_rect.top() + self.scroll_margin:
                    direction = -1  # вверх
                elif cursor_pos > viewport_rect.bottom() - self.scroll_margin:
                    direction = 1  # вниз

                if direction != 0:
                    # Скролл
                    bar = tbl.verticalScrollBar()
                    bar.setValue(bar.value() + direction * self.scroll_drag_step)

                    # Обновляем линию и hover row
                    index = tbl.indexAt(QtCore.QPoint(tbl.viewport().width() // 2, cursor_pos))
                    if index.isValid():
                        row_height = tbl.rowHeight(index.row())
                        rect = tbl.visualRect(index)
                        y_pos = rect.y()
                        if cursor_pos - rect.y() > row_height / 2:
                            y_pos = rect.y() + row_height

                        self._drag_line.setGeometry(0, y_pos - 1, tbl.viewport().width(), 3)
                        self._drag_line.show()

                        if self._current_hover_row != index.row():
                            # Снять фон с предыдущей строки
                            if self._current_hover_row >= 0:
                                for col in range(tbl.columnCount()):
                                    item = tbl.item(self._current_hover_row, col)
                                    if item:
                                        item.setBackground(QtGui.QColor(255, 255, 255))
                            # Выделить новую строку
                            self._current_hover_row = index.row()
                            for col in range(tbl.columnCount()):
                                item = tbl.item(self._current_hover_row, col)
                                if item:
                                    item.setBackground(QtGui.QColor(230, 245, 255))

            def _stop_auto_scroll():
                if self._scroll_timer.isActive():
                    self._scroll_timer.stop()

            def splitter_line_color() -> QtGui.QColor:
                """Возвращает цвет, используемый QSplitter для линии разделителя"""
                splitter = QtWidgets.QSplitter()  # временный виджет
                palette = splitter.palette()
                return palette.color(QtGui.QPalette.Dark)  # обычно QSplitter использует Dark

            def create_drag_line():
                line = QtWidgets.QWidget(tbl.viewport())
                color = splitter_line_color()
                line.setStyleSheet(f"""
                    background-color: {color.name()};
                    border: none;
                    border-radius: 1px;
                """)
                line.setFixedHeight(3)
                line.hide()
                line.raise_()
                return line

            tbl.setDragEnabled(False)
            tbl.setAcceptDrops(False)
            tbl.setCursor(QtCore.Qt.OpenHandCursor)  # всегда открытая рука
            self._drag_start_row = None
            self._drag_start_col = None
            self._drag_line = None
            self._current_hover_row = -1
            self._scroll_timer = QtCore.QTimer()
            self._scroll_timer.setInterval(self.scroll_drag_speed)
            self._scroll_timer.timeout.connect(_update_auto_scroll)  # подключаем один раз



            def drdr(tbl: QtWidgets.QTableWidget, row_from: int, row_to: int):
                """Перемещает строку в таблице без восстановления виджетов"""

                if row_from == row_to:
                    return
                with table_updating(tbl, hide_table=False):
                    tbl.setSortingEnabled(False)
                    col_count = tbl.columnCount()
                    row_items = []

                    # 1. забираем все элементы строки
                    for c in range(col_count):
                        item = tbl.takeItem(row_from, c)
                        row_items.append(item)


                    # 2. удаляем строку
                    tbl.removeRow(row_from)


                    # 3. корректируем позицию
                    if row_from < row_to:
                        row_to -= 1


                    # 4. вставляем новую строку
                    tbl.insertRow(row_to)


                    # 5. возвращаем элементы строки
                    for c in range(col_count):
                        item = row_items[c]
                        if item:
                            tbl.setItem(row_to, c, item)

                    tbl.setRowHeight(row_to,tbl.rowHeight(row_from))


            original_mouse_press = tbl.mousePressEvent
            original_mouse_move = tbl.mouseMoveEvent
            original_mouse_release = tbl.mouseReleaseEvent
            original_leave_event = tbl.leaveEvent

            def custom_mouse_press_event(event):

                if event.button() == QtCore.Qt.LeftButton:
                    index = tbl.indexAt(event.pos())

                    if index.isValid():
                        self._drag_start_row = index.row()
                        self._drag_start_col = index.column()  # сохраняем колонку
                        tbl.selectRow(self._drag_start_row)  # если нужно выделение всей строки
                        # курсор — кулак во время перемещения
                        tbl.setCursor(QtCore.Qt.ClosedHandCursor)
                        event.accept()
                        return
                original_mouse_press(event)

            def custom_mouse_move_event(event):

                if self._drag_start_row is not None and (event.buttons() & QtCore.Qt.LeftButton):
                    if self._drag_line is None:
                        self._drag_line = create_drag_line()

                    # Запускаем таймер автоскролла, если он ещё не запущен
                    if not self._scroll_timer.isActive():
                        self._scroll_timer.start(self.scroll_drag_speed)  # частота обновления в мс

                    index = tbl.indexAt(event.pos())

                    if index.isValid():
                        row_height = tbl.rowHeight(index.row())
                        rect = tbl.visualRect(index)
                        y_pos = rect.y()
                        mouse_y = event.pos().y()

                        if mouse_y - rect.y() > row_height / 2:
                            y_pos = rect.y() + row_height
                            end_row = index.row() + 1
                        else:
                            end_row = index.row()

                        self._drag_line.setGeometry(0, y_pos - 1, tbl.viewport().width(), 3)
                        self._drag_line.show()


                        if not self._scroll_timer.isActive():
                            self._scroll_timer.start()

                        if self._current_hover_row != index.row():
                            if self._current_hover_row >= 0:
                                for col in range(tbl.columnCount()):
                                    item = tbl.item(self._current_hover_row, col)
                                    if item:
                                        item.setBackground(QtGui.QColor(255, 255, 255))
                            self._current_hover_row = index.row()
                            for col in range(tbl.columnCount()):
                                item = tbl.item(self._current_hover_row, col)
                                if item:
                                    item.setBackground(QtGui.QColor(230, 245, 255))

                        event.accept()
                        return
                    else:
                        if self._drag_line:
                            self._drag_line.hide()
                        if self._current_hover_row >= 0:
                            for col in range(tbl.columnCount()):
                                item = tbl.item(self._current_hover_row, col)
                                if item:
                                    item.setBackground(QtGui.QColor(255, 255, 255))
                            self._current_hover_row = -1


                    event.accept()
                    return
                #tbl.setCursor(QtCore.Qt.OpenHandCursor)  # если движемся без drag
                original_mouse_move(event)

            def custom_mouse_release_event(event):

                if self._drag_start_row is not None:
                    if self._drag_line:
                        self._drag_line.hide()

                    self._scroll_timer.stop()  # останавливаем автоскролл
                    _stop_auto_scroll()

                    # вернуть курсор в открытую руку
                    tbl.setCursor(QtCore.Qt.OpenHandCursor)

                    for col in range(tbl.columnCount()):
                        item = tbl.item(self._drag_start_row, col)
                        if item:
                            item.setBackground(QtGui.QColor(255, 255, 255))

                    if self._current_hover_row >= 0:
                        for col in range(tbl.columnCount()):
                            item = tbl.item(self._current_hover_row, col)
                            if item:
                                item.setBackground(QtGui.QColor(255, 255, 255))
                        self._current_hover_row = -1

                    index = tbl.indexAt(event.pos())

                    if self._drag_start_row == index.row():
                        return

                    if index.isValid() and event.button() == QtCore.Qt.LeftButton:
                        row_height = tbl.rowHeight(index.row())
                        rect = tbl.visualRect(index)

                        if event.pos().y() - rect.y() > row_height / 2:
                            end_row = index.row() + 1
                        else:
                            end_row = index.row()



                        end_row = max(0, min(end_row, tbl.rowCount()))
                        if self._drag_start_row != end_row:
                            start_row = self._drag_start_row

                            if tbl.selectionBehavior() == QtWidgets.QAbstractItemView.SelectRows:
                                # Сначала перемещаем строку без виджетов
                                drdr(tbl, start_row, end_row)
                                # 2. Корректируем end_row после физического перемещения
                                # Если перетащили вниз, строка была удалена выше, поэтому end_row -=1 уже учтено внутри drdr
                                # Нужно просто убедиться, что end_row не выходит за пределы
                                end_row = max(0, min(end_row, tbl.rowCount() - 1))
                                if end_row > self._drag_start_row:
                                    pass
                                    end_row -= 1
                                # Затем кастомная функция восстановления виджетов
                                if self.fnc_drag_drop:
                                    QtCore.QTimer.singleShot(0, lambda: self.fnc_drag_drop(tbl, start_row, end_row))
                            else:
                                if self.fnc_drag_drop and self._drag_start_row is not None and self._drag_start_col is not None:
                                    # Конечная ячейка
                                    end_row = index.row()
                                    end_col = index.column()
                                    QtCore.QTimer.singleShot(0, lambda: self.fnc_drag_drop(
                                        tbl,
                                        (self._drag_start_row, self._drag_start_col),  # координаты исходной ячейки
                                        (end_row, end_col)  # координаты конечной ячейки
                                    ))

                    self._drag_start_row = None

                original_mouse_release(event)

            def custom_leave_event(event):

                if self._drag_line:
                    self._drag_line.hide()
                _stop_auto_scroll()
                if self._current_hover_row >= 0:
                    for col in range(tbl.columnCount()):
                        item = tbl.item(self._current_hover_row, col)
                        if item:
                            item.setBackground(QtGui.QColor(255, 255, 255))
                    self._current_hover_row = -1
                original_leave_event(event)

            tbl.mousePressEvent = custom_mouse_press_event
            tbl.mouseMoveEvent = custom_mouse_move_event
            tbl.mouseReleaseEvent = custom_mouse_release_event
            tbl.leaveEvent = custom_leave_event

            def cleanup_drag_line():

                if self._drag_line:
                    self._drag_line.deleteLater()
                    self._drag_line = None

            self.destroyed.connect(cleanup_drag_line)
        #=========================
        summ_width = 0
        for clmn in range(tbl.columnCount()):
            summ_width += (tbl.columnWidth(clmn) + 1)
        limit = 1920
        min_limit = 640
        width_dialog = summ_width + x_space + space
        if width_dialog > limit:
            width_dialog = limit
        if width_dialog < min_limit:
            width_dialog = min_limit
        self.setMinimumWidth(width_dialog)
        tbl.setToolTip(
            'F11 - полный экран')


        self.ui.tbl_summ.setHidden(True)
        if load_summ:
            self.ui.tbl_summ.setHidden(False)
            fill_summ_tbl(self, self.ui.tbl_summ, tbl, hidden_scroll=True)
            _load_tbl(tbl, self.ui.tbl_summ, True)

        summ_tbl_height = 0
        for i in range(tbl.rowCount()):
            summ_tbl_height += tbl.rowHeight(i)
        if summ_tbl_height > 500:
            summ_tbl_height = 500

        self.setMinimumHeight(300 + summ_tbl_height)
        self.resize(width_dialog, 300 + summ_tbl_height)
        btn_width = int(round((self.width() / 2 - space * 2) / 2))
        # Устанавливаем политику размера
        size_policy = QtWidgets.QSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Preferred)
        self.ui.lbl_text.setSizePolicy(size_policy)
        self.yes_btn = None
        if not disable_btn0:
            if not_standart_close:
                buttonoptionA = self.ui.buttonBox.addButton(btn0_name, QtWidgets.QDialogButtonBox.ButtonRole.ActionRole)
            else:
                buttonoptionA = self.ui.buttonBox.addButton(btn0_name, QtWidgets.QDialogButtonBox.ButtonRole.YesRole)
            buttonoptionA.setFixedHeight(30)
            buttonoptionA.setFixedWidth(btn_width)
            buttonoptionA.setAutoDefault(False)
            font = buttonoptionA.font()
            font.setPixelSize(14)
            buttonoptionA.setFont(font)
            self.yes_btn = buttonoptionA
            if func_btn0:
                # For ActionRole buttons, prevent dialog closing
                if not_standart_close:
                    #=============example===========
                    #if btn.text() == 'smth':
                    #    ...
                    #    dialog.accept()
                    #else:
                    #    dialog.reject()
                    #
                    # =============example===========

                    # Disconnect standard signals
                    self.ui.buttonBox.accepted.disconnect()
                    self.ui.buttonBox.rejected.disconnect()

                    # Connect custom handler
                    if parent_self:
                        self.ui.buttonBox.clicked.connect(lambda btn, dialog=self, t=tbl, p=parent_self: func_btn0(btn, dialog, t, p))# Dialog won't close unless you call accept()/reject()
                    else:
                        self.ui.buttonBox.clicked.connect(lambda btn, dialog=self, t=tbl: func_btn0(btn, dialog, t))# Dialog won't close unless you call accept()/reject()

                else:
                    if parent_self:
                        buttonoptionA.clicked.connect(lambda: func_btn0(tbl,parent_self))
                    else:
                        buttonoptionA.clicked.connect(lambda: func_btn0(tbl))
        if not disable_btn1:
            buttonoptionB = self.ui.buttonBox.addButton(btn1_name, QtWidgets.QDialogButtonBox.ButtonRole.NoRole)
            buttonoptionB.setFixedHeight(30)
            buttonoptionB.setFixedWidth(btn_width)
            buttonoptionB.setAutoDefault(False)
            font = buttonoptionB.font()
            font.setPixelSize(14)
            buttonoptionB.setFont(font)


        if fnc_dbl_clck:
            tbl.doubleClicked.connect(lambda :fnc_dbl_clck(tbl))

        if fnc_currentItemChanged:
            tbl.currentItemChanged.connect(lambda: fnc_currentItemChanged(tbl))

        self.setWindowTitle(WindowTitle)
        # msgBox.setStandardButtons(QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.Cancel)

        self.setWindowModality(QtCore.Qt.ApplicationModal)
        # msgBox.setWindowFlags(QtCore.Qt.WindowStaysOnTopHint)
        # msgBox.setFocus()
        # load_css(self,add_menu=False)
        if parent:
            self.setStyleSheet(parent.styleSheet())
        load_icons(self, 24)
        self.oform_action()
        self.decor_label()
        if func_oform_tbl:
            if parent_self:
                func_oform_tbl(tbl, parent_self)
            else:
                func_oform_tbl(tbl)
        load_column_widths(parent, tbl, qt_tmp_dir())
        if show_filtr:
            hat_c = {tbl.horizontalHeaderItem(col).text(): "" for col in range(tbl.columnCount())}
            fill_wtabl([hat_c], tblf, height_row=25, auto_type=False,
                       set_editeble_col_nomera={_ for _ in range(tbl.columnCount())})
            _load_tbl(tbl, tblf, True, editable=True)
            tblf.setToolTip(
                FILTR_TOOLTIP)
            if func_oform_filtr:
                if parent_self:
                    func_oform_filtr(tbl, tblf, parent_self)
                else:
                    func_oform_filtr(tbl, tblf)
        else:
            tblf.setHidden(True)
        self._setup_selection_status_bar()
        if decorate_dialog is not None and callable(decorate_dialog):
            decorate_dialog(self)

        return

    def decor_label(self):
        label_metrics = self.ui.lbl_text.fontMetrics()
        label_margincs = self.ui.lbl_text.contentsMargins()
        available_height = self.ui.lbl_text.height() - label_margincs.top() - label_margincs.bottom()
        max_width = 2000
        width = self.ui.lbl_text.width()
        while width < max_width:
            text_width = width - label_margincs.left() - label_margincs.right()

            rect = label_metrics.boundingRect(
                0,
                0,
                max(1, text_width),
                4000,
                Qt.TextWordWrap,
                self.ui.lbl_text.text()
            )

            if rect.height() <= available_height:
                break

            width += 10

        self.ui.lbl_text.setFixedWidth(width)

    def set_page(self):
        current_page = self.page_manager.shown_page
        count_pages = self.page_manager.count_pages

        self.ui.lbl_page.setText(
            f'{CEMOJ.ДокументыДанные.document.symbol} {current_page}/{count_pages} ')
        self.ui.lbl_page.setToolTip(f'Страница {current_page} из {count_pages}')
        self.ui.btn_skip_back.setEnabled(self.page_manager.can_go_back)
        self.ui.btn_back.setEnabled(self.page_manager.can_go_back)
        self.ui.btn_forward.setEnabled(self.page_manager.can_go_forward)
        self.ui.btn_skip_forward.setEnabled(self.page_manager.can_go_forward)


    def fill_dialog_tbl(self, data: typing.Any, user_data: typing.Any = None):
        fill_wtabl(
            data,
            self.ui.tbl,
            height_row=25,
            auto_type=self.auto_type,
            colorful_edit=self.colorful_edit,
            load_links=self.load_links,
            conn_func_label_link=self.conn_func_label_link,
            styleSheet=self.tbl_style_sheets,
            parent_self=self.parent_self,
            sortingEnabled=self.tbl_sorting_enabled,
            ogr_maxshir_kol=self.ogr_maxshir_kol,
            save_column_sort_hh=self.save_column_sort_hh,
            aliases_header=self.aliases_header,
            dict_or_list_user_data=user_data,
            floating_btn_mngr=self.floating_btn_mngr
        )

    def fill_current_page(self):
        table_widget = self.ui.tbl
        column_count = table_widget.columnCount()
        column_widths = [
            table_widget.columnWidth(column)
            for column in range(column_count)
        ]
        hidden_columns = [
            table_widget.isColumnHidden(column)
            for column in range(column_count)
        ]

        page_data, page_user_data = self.page_manager.page_data()
        self.fill_dialog_tbl(
            page_data,
            page_user_data
        )
        for column, width in enumerate(column_widths):
            if column < column_count:
                table_widget.setColumnWidth(column, width)

        for column, hidden in enumerate(hidden_columns):
            if column < column_count:
                table_widget.setColumnHidden(column, hidden)

        if self.select_rows:
            table_widget.setSelectionBehavior(QtWidgets.QTableWidget.SelectionBehavior.SelectRows)
        else:
            table_widget.setSelectionBehavior(QtWidgets.QTableWidget.SelectionBehavior.SelectItems)

        if self.extended_selection:
            table_widget.setSelectionMode(QtWidgets.QTableWidget.SelectionMode.ExtendedSelection)
        else:
            table_widget.setSelectionMode(QtWidgets.QTableWidget.SelectionMode.SingleSelection)

        if self.selection_mode:
            table_widget.setSelectionMode(getattr(QtWidgets.QTableWidget.SelectionMode, self.selection_mode))

        if self.selection_behavior:
            table_widget.setSelectionBehavior(getattr(QtWidgets.QTableWidget.SelectionBehavior, self.selection_behavior))

        self.set_page()



    def is_btn_yes_role(self,btn:QtWidgets.QPushButton)->bool:
        if btn.parent().buttonRole(btn) in (QtWidgets.QDialogButtonBox.ButtonRole.YesRole,
                    QtWidgets.QDialogButtonBox.ButtonRole.ActionRole):
            return True
        return False

    def showEvent(self, event):
        super().showEvent(event)
        if self.show_mode:
            if self.show_mode == 'WindowFullScreen':
                QtCore.QTimer.singleShot(0, self.showFullScreen)   
            if self.show_mode == 'WindowMaximized':
                def apply_max():
                    rect = self.screen().availableGeometry()
                    self.setGeometry(rect)
               
                QtCore.QTimer.singleShot(0, apply_max)



    def disabled_btn0(self,val:bool=True):
        bbox = self.ui.buttonBox
        for btn in bbox.buttons():
            if bbox.buttonRole(btn) in (QtWidgets.QDialogButtonBox.ButtonRole.ActionRole,
                                        QtWidgets.QDialogButtonBox.ButtonRole.YesRole):
                btn.setEnabled(not val)
                break

    def disabled_btn1(self,val:bool=True):
        bbox = self.ui.buttonBox
        for btn in bbox.buttons():
            if bbox.buttonRole(btn) == QtWidgets.QDialogButtonBox.ButtonRole.NoRole:
                btn.setEnabled(not val)
                break

    def hide_widgets(self):
        self.ui.fr_figures.setHidden(True)
        self.ui.fr_groups.setHidden(True)

    def unpack_additional_params(self):
        tbl = self.ui.tbl_add_res_field
        params = {}
        nk_field = num_col_by_name_c(tbl, 'Поля')
        nk_type_sum = num_col_by_name_c(tbl, 'ВидСуммы')
        for row in range(tbl.rowCount()):
            field_item = tbl.item(row, nk_field)
            cmb_cell: QtWidgets.QComboBox = tbl.cellWidget(row, nk_type_sum)
            if isinstance(cmb_cell, QtWidgets.QComboBox) and field_item:
                type_sum = cmb_cell.currentText()
                field_name = field_item.text()
                params[field_name] = type_sum
        return params

    def unpack_visible_fields(self):
        tbl = self.ui.tbl_fields
        tbl_gr = self.ui.tbl_add_gr_field
        tbl_sum = self.ui.tbl_add_res_field
        col_visible = num_col_by_name_c(tbl, 'Видимость')
        col_field = num_col_by_name_c(tbl, 'Поля')
        result = [*self.unpack_fields(tbl_gr), *self.unpack_fields(tbl_sum)]
        if col_visible is not None and col_field is not None:
            for row in range(tbl.rowCount()):
                cell = tbl.cellWidget(row, col_visible)
                item = tbl.item(row, col_field)
                if isinstance(cell, QtWidgets.QCheckBox) and cell.isChecked():
                    result.append(item.text())
        return result

    def unpack_fields(self, tbl: QtWidgets.QTableWidget):
        result = []
        col_field = num_col_by_name_c(tbl, 'Поля')
        if col_field is not None:
            for row in range(tbl.rowCount()):
                result.append(tbl.item(row, col_field).text())
        return result

    _DATE_FORMATS = [
        ('Стандарт', ''),
        ('ДД.ММ.ГГГГ', '%d.%m.%Y'),
        ('ГГГГ-ММ-ДД', '%Y-%m-%d'),
        ('ДД/ММ/ГГГГ', '%d/%m/%Y'),
        ('ДД-ММ-ГГГГ', '%d-%m-%Y'),
        ('ГГГГ.MM.DD', '%Y.%m.%d'),
        ('ММ.ГГГГ', '%m.%Y'),
        ('ГГГГ-ММ', '%Y-%m'),
        ('ГГГГ', '%Y'),
    ]
    _DATETIME_FORMATS = [
        ('Стандарт', ''),
        ('ДД.ММ.ГГГГ ЧЧ:ММ:СС', '%d.%m.%Y %H:%M:%S'),
        ('ДД.ММ.ГГГГ ЧЧ:ММ:СС.мкс', '%d.%m.%Y %H:%M:%S.%f'),
        ('ДД.ММ.ГГГГ ЧЧ:ММ', '%d.%m.%Y %H:%M'),
        ('ДД.ММ.ГГГГ ЧЧ:00', '%d.%m.%Y %H:00'),
        ('ДД.ММ.ГГГГ', '%d.%m.%Y'),
        ('ММ.ГГГГ', '%m.%Y'),
        ('ГГГГ-ММ', '%Y-%m'),
        ('ГГГГ', '%Y'),
        ('ГГГГ-ММ-ДД ЧЧ:ММ:СС', '%Y-%m-%d %H:%M:%S'),
        ('ГГГГ-ММ-ДД ЧЧ:ММ', '%Y-%m-%d %H:%M'),
        ('ISO 8601', '%Y-%m-%dT%H:%M:%S'),
        ('ЧЧ:ММ:СС', '%H:%M:%S'),
        ('ЧЧ:ММ', '%H:%M'),
    ]
    _GROUP_PERIODS = ['По полной дате', 'Год', 'Месяц', 'День', 'Час']

    def _default_group_format_pattern(self, type_alias: str, period: str | None) -> str:
        """Форматы дат по человекочитаемому алиасу"""
        if period == 'Год':
            return '%Y'
        if period == 'Месяц':
            return '%m.%Y'
        if period == 'День':
            return '%d.%m.%Y'
        if period == 'Час':
            return '%d.%m.%Y %H:00'
        if type_alias == 'datetime':
            return self._default_format_pattern('datetime')
        return self._default_format_pattern('date')

    def _get_group_period_from_tbl(self, tbl: QtWidgets.QTableWidget, row: int) -> str | None:
        col_period = num_col_by_name_c(tbl, 'Период')
        if col_period is None:
            return None
        cmb: QtWidgets.QComboBox = tbl.cellWidget(row, col_period)
        if isinstance(cmb, QtWidgets.QComboBox):
            return cmb.currentText()
        item = tbl.item(row, col_period)
        return item.text() if item else None

    def _any_custom_output_formats(self) -> bool:
        """Есть ли хотя бы один пользовательский (не дефолтный) формат."""
        return bool(self._out_formats)

    def _update_output_format_column_visibility(self, force_show: bool | None = None):
        """Автоскрытие колонки 'Формат вывода' в tbl_fields, если она не используется."""
        tbl = self.ui.tbl_fields
        col_fmt = num_col_by_name_c(tbl, 'Формат вывода')
        if col_fmt is None:
            return
        if force_show is True:
            tbl.setColumnHidden(col_fmt, False)
            return
        if force_show is False:
            tbl.setColumnHidden(col_fmt, True)
            return

        if self._any_custom_output_formats():
            tbl.setColumnHidden(col_fmt, False)
            return

        cur_row = tbl.currentRow()
        col_field = num_col_by_name_c(tbl, 'Поля')
        col_type = num_col_by_name_c(tbl, 'Тип')
        if cur_row != -1 and col_field is not None:
            field_item = tbl.item(cur_row, col_field)
            type_item = tbl.item(cur_row, col_type) if col_type is not None else None
            type_alias = (type_item.text() if type_item else (self._field_type_alias(field_item.text()) if field_item else '')) if field_item else ''
            if type_alias in ('date', 'datetime'):
                tbl.setColumnHidden(col_fmt, False)
                return

        tbl.setColumnHidden(col_fmt, True)

    def _on_tbl_fields_current_cell_changed(self, row: int, col: int, prev_row: int, prev_col: int):
        self._update_output_format_column_visibility()

    def _format_variants(self, type_alias: str):
        if type_alias == 'date':
            return self._DATE_FORMATS
        if type_alias == 'datetime':
            return self._DATETIME_FORMATS
        return []

    def _default_format_pattern(self, type_alias: str) -> str:
        variants = self._format_variants(type_alias)
        return variants[0][1] if variants else ''

    def _label_for_pattern(self, type_alias: str, pattern: str) -> str:
        for label, pat in self._format_variants(type_alias):
            if pat == pattern:
                return label
        return pattern or ''

    def _pattern_for_label(self, type_alias: str, label: str) -> str:
        for lb, pat in self._format_variants(type_alias):
            if lb == label:
                return pat
        # если пользователь ввёл сам strftime-строку
        if isinstance(label, str) and '%' in label:
            return label
        return ''

    def _field_type_alias(self, field: str) -> str:
        try:
            return self.data_parser.header_types.get(field).alias
        except Exception:
            return ''

    def on_cmb_out_format_changed(self, cur_tbl, pattern, row, col, *args):
        """pattern приходит из combo.itemData (UserRole)."""
        if pattern is None:
            pattern = ''
        col_field = num_col_by_name_c(cur_tbl, 'Поля')
        if col_field is None:
            return
        item_field = cur_tbl.item(row, col_field)
        if not item_field:
            return
        field = item_field.text()
        type_alias = self._field_type_alias(field)
        if type_alias not in ('date', 'datetime'):
            return

        default_pat = self._default_format_pattern(type_alias)
        if cur_tbl is self.ui.tbl_add_gr_field:
            period = self._get_group_period_from_tbl(cur_tbl, row)
            default_pat = self._default_group_format_pattern(type_alias, period)

        pat = str(pattern).strip()
        if not pat or pat == default_pat:
            self._out_formats.pop(field, None)
        else:
            self._out_formats[field] = pat

    def on_cmb_group_period_changed(self, cur_tbl, text, row, col, *args):
        col_field = num_col_by_name_c(cur_tbl, 'Поля')
        if col_field is None:
            return
        item_field = cur_tbl.item(row, col_field)
        if not item_field:
            return
        field = item_field.text()
        type_alias = self._field_type_alias(field)

        if text in ('Год', 'Месяц', 'День', 'Час'):
            self._group_periods[field] = text
        else:
            self._group_periods.pop(field, None)

        if cur_tbl is self.ui.tbl_add_gr_field and type_alias in ('date', 'datetime') and field not in self._out_formats:
            col_fmt = num_col_by_name_c(cur_tbl, 'Формат вывода')
            if col_fmt is None:
                return
            default_pat = self._default_group_format_pattern(type_alias, text)
            label = self._label_for_pattern(type_alias, default_pat)
            cmb: QtWidgets.QComboBox = cur_tbl.cellWidget(row, col_fmt)
            if isinstance(cmb, QtWidgets.QComboBox):
                idx = cmb.findData(default_pat)
                if idx != -1:
                    cmb.setCurrentIndex(idx)
                elif label:
                    cmb.setCurrentText(label)
            item = cur_tbl.item(row, col_fmt)
            if item is not None and label:
                item.setText(label)

    def _ensure_out_format_widget(self, tbl: QtWidgets.QTableWidget, row: int, field: str, type_alias: str):
        col_fmt = num_col_by_name_c(tbl, 'Формат вывода')
        if col_fmt is None:
            return
        variants = self._format_variants(type_alias)
        if not variants:
            return
        pattern = self._out_formats.get(field, self._default_format_pattern(type_alias))
        label = self._label_for_pattern(type_alias, pattern)
        item = tbl.item(row, col_fmt)
        if item is not None:
            item.setText(label)
        labels = [lb for lb, _ in variants]
        pats = [pat for _, pat in variants]
        add_combobox(
            self=tbl,
            table=tbl,
            i=row,
            j=col_fmt,
            list=labels,
            list_tooltips=pats,
            list_data=pats,
            return_data=True,
            first_void=False,
            conn_func=self.on_cmb_out_format_changed,
            current_text=None
        )
        # восстановим выбранное
        cmb: QtWidgets.QComboBox = tbl.cellWidget(row, col_fmt)
        if isinstance(cmb, QtWidgets.QComboBox):
            if label:
                cmb.setCurrentText(label)

    def _ensure_group_period_widget(self, tbl: QtWidgets.QTableWidget, row: int, field: str, type_alias: str):
        col_period = num_col_by_name_c(tbl, 'Период')
        if col_period is None:
            return
        if type_alias not in ('date', 'datetime'):
            return
        current = self._group_periods.get(field, 'По полной дате')
        item = tbl.item(row, col_period)
        if item is not None:
            item.setText(current)
        add_combobox(
            self=tbl,
            table=tbl,
            i=row,
            j=col_period,
            list=self._GROUP_PERIODS,
            first_void=False,
            conn_func=self.on_cmb_group_period_changed,
            current_text=None
        )
        cmb: QtWidgets.QComboBox = tbl.cellWidget(row, col_period)
        if isinstance(cmb, QtWidgets.QComboBox):
            cmb.setCurrentText(current)

    def unpack_group_period_params(self) -> dict[str, str]:
        tbl = self.ui.tbl_add_gr_field
        params: dict[str, str] = {}
        col_field = num_col_by_name_c(tbl, 'Поля')
        col_period = num_col_by_name_c(tbl, 'Период')
        if col_field is None or col_period is None:
            return params
        for row in range(tbl.rowCount()):
            item_field = tbl.item(row, col_field)
            if not item_field:
                continue
            field = item_field.text()
            cmb: QtWidgets.QComboBox = tbl.cellWidget(row, col_period)
            val = None
            if isinstance(cmb, QtWidgets.QComboBox):
                val = cmb.currentText()
            else:
                item = tbl.item(row, col_period)
                val = item.text() if item else ''
            if val in ('Год', 'Месяц', 'День', 'Час'):
                params[grp_period_key(field)] = val
        return params

    def unpack_output_format_params(self) -> dict[str, str]:
        """Собирает форматы вывода из tbl_fields, tbl_add_gr_field, tbl_add_res_field."""
        params: dict[str, str] = {}

        def take_from(tbl: QtWidgets.QTableWidget):
            col_field = num_col_by_name_c(tbl, 'Поля')
            col_fmt = num_col_by_name_c(tbl, 'Формат вывода')
            if col_field is None or col_fmt is None:
                return
            for row in range(tbl.rowCount()):
                item_field = tbl.item(row, col_field)
                if not item_field:
                    continue
                field = item_field.text()
                type_alias = self._field_type_alias(field)
                if type_alias not in ('date', 'datetime'):
                    continue
                cmb: QtWidgets.QComboBox = tbl.cellWidget(row, col_fmt)
                if isinstance(cmb, QtWidgets.QComboBox):
                    pattern = cmb.currentData()
                    if pattern is None:
                        pattern = ''
                else:
                    item = tbl.item(row, col_fmt)
                    pattern = self._pattern_for_label(type_alias, item.text() if item else '')
                pattern = str(pattern).strip()
                if not pattern:
                    # пусто — значит используем дефолт
                    continue

                default_pat = self._default_format_pattern(type_alias)
                if tbl is self.ui.tbl_add_gr_field:
                    period = self._get_group_period_from_tbl(tbl, row)
                    default_pat = self._default_group_format_pattern(type_alias, period)

                # сохраняем только если это не дефолт для данного контекста
                if pattern != default_pat:
                    params[out_format_key(field)] = pattern
                    self._out_formats[field] = pattern
                else:
                    # сброс на дефолт
                    self._out_formats.pop(field, None)
        take_from(self.ui.tbl_fields)
        take_from(self.ui.tbl_add_gr_field)
        take_from(self.ui.tbl_add_res_field)
        return params

    @onerror
    def on_click_group_by(self, *args):
        row_groups = self.unpack_fields(self.ui.tbl_add_gr_field)
        row_sums = self.unpack_fields(self.ui.tbl_add_res_field)
        if not row_groups and not row_sums:
            self.fill_main_tbl(self.stack.current_data.data)
        else:
            additional_fields_params = self.unpack_additional_params()
            additional_fields_params.update(self.unpack_group_period_params())
            additional_fields_params.update(self.unpack_output_format_params())
            actual_data = list_from_wtabl_c(self.ui.tbl, only_visible=True, rez_dict=True)
            self.data_parser = DataParser(actual_data, additional_fields_params)
            groups = self.data_parser.group_by_columns(row_groups, row_sums, additional_fields_params)
            result = groups.to_list()
            self.fill_main_tbl(result)
            self.decor_group_by_tbl(groups)
            msg = """
                Ячейки участвующие в суммировании/группировки помечены КУРСИВОМ И ПОДЧЕРКИВАНИЕМ
                Ячейки измененные путем группировки помечены ЖИРНЫМ ШРИФТОМ
            """
            self.ui.tbl.setToolTip(msg)

    def decor_group_by_tbl(self, groups: Grouper):
        tbl = self.ui.tbl
        sum_cols = list(groups.sum_columns)
        group_cols = list(groups.group_columns)
        header = [tbl.horizontalHeaderItem(col).text() for col in range(tbl.columnCount())]
        cleaning_gr_cols = [col for col in group_cols if col in header]
        cleaning_sum_cols = [col for col in sum_cols if col in header]
        cleaning_gr_set = set(cleaning_gr_cols)
        cleaning_sum_set = set(cleaning_sum_cols)
        for row_idx in range(tbl.rowCount()):
            unique_key = tuple(tbl.item(row_idx, num_col_by_name_c(tbl, col)).text() for col in cleaning_gr_cols)
            is_mutable_row = False
            if unique_key in groups.groups:
                group_object = groups.groups[unique_key]
                is_mutable_row = any(group_object.state_mutable.values())
            for col_idx in range(tbl.columnCount()):
                header_name = tbl.horizontalHeaderItem(col_idx).text()
                item = tbl.item(row_idx, col_idx)
                font = item.font()
                if header_name in cleaning_gr_set or header_name in cleaning_sum_set:
                    font.setItalic(True)
                    font.setUnderline(True)
                font.setBold(is_mutable_row)
                item.setFont(font)

    def clear_add_field_tables(self, *args):
        self.stack.clear_stack()

    def fill_main_tbl(self, data: list[dict]):
        tbl = self.ui.tbl
        new_columns = [key for key, val in self.data_parser.header_types.items()
                       if key not in self.data_parser.header
                       and key not in self.data_parser.dump_groups.sum_columns
                       and key not in self.data_parser.dump_groups.group_columns
                       ]
        self.data_parser.header = list(self.data_parser.header_types.keys())
        visible_columns = self.unpack_visible_fields() + new_columns
        filtered_data = [{key: val for key, val in row.items() if key in visible_columns} for row in data]
        lst_sums = list_from_wtabl_c(self.ui.tbl_add_res_field, rez_dict=True, only_visible=True)
        lst_groups = self.data_parser.dump_groups.group_columns
        data_types = self.data_parser.dump_groups.header_types
        fields_data = self.data_parser.make_fields_data_for_table(exclude_aggregated=True)
        self.fill_tbl_fields(fields_data, visible_columns)
        self.stack.add_block(
            data=filtered_data,
            header_types=data_types,
            sum_elems=lst_sums,
            group_elems=lst_groups,
            fields_data=fields_data,
            visible_columns=visible_columns,
            grouper=self.data_parser.dump_groups
        )
        fill_wtabl(filtered_data, tbl)
        fill_summ_tbl(self, self.ui.tbl_summ, tbl, hidden_scroll=True)
        fill_filtr_c(self, self.ui.tbl_filtr, tbl)

    def on_click_add_group_field(self, *args):
        """Обработка клика добавления поля-группы"""
        cur_tbl = self.ui.tbl_add_gr_field
        tbl_fields = self.ui.tbl_fields
        cur_row = tbl_fields.currentRow()
        if cur_row == -1:
            return
        self.unpack_output_format_params()
        prev_tbl_items = list_from_wtabl_c(cur_tbl, rez_dict=True)
        cur_item = get_dict_line_form_tbl(tbl_fields, cur_row)

        field = cur_item.get('Поля')
        type_alias = cur_item.get('Тип') or self._field_type_alias(field)
        default_alias = ''
        if type_alias in ('date', 'datetime'):
            default_alias = 'По полной дате'
        period = self._group_periods.get(field, default_alias)
        fmt_pattern = self._out_formats.get(field, '')
        fmt_label = self._label_for_pattern(type_alias, fmt_pattern)

        prev_tbl_items.append({'Поля': field, 'Период': period, 'Формат вывода': fmt_label})
        tbl_fields.removeRow(cur_row)
        fill_wtabl(prev_tbl_items, cur_tbl, min_width_col=62)

        col_field = num_col_by_name_c(cur_tbl, 'Поля')
        if col_field is not None:
            for r in range(cur_tbl.rowCount()):
                f = cur_tbl.item(r, col_field).text()
                t = self._field_type_alias(f)
                self._ensure_group_period_widget(cur_tbl, r, f, t)
                self._ensure_out_format_widget(cur_tbl, r, f, t)

    @onerror
    def on_click_drop_field(self, cur_tbl):
        tbl_field = self.ui.tbl_fields
        cur_row = cur_tbl.currentRow()
        if cur_row == -1:
            return

        try:
            field_name = valt(cur_tbl, 'Поля', cur_row)
            col_period = num_col_by_name_c(cur_tbl, 'Период')
            if col_period is not None:
                cmb: QtWidgets.QComboBox = cur_tbl.cellWidget(cur_row, col_period)
                txt = cmb.currentText() if isinstance(cmb, QtWidgets.QComboBox) else (cur_tbl.item(cur_row, col_period).text() if cur_tbl.item(cur_row, col_period) else '')
                if txt in ('Год', 'Месяц', 'День', 'Час'):
                    self._group_periods[field_name] = txt
                else:
                    self._group_periods.pop(field_name, None)
            col_fmt = num_col_by_name_c(cur_tbl, 'Формат вывода')
            if col_fmt is not None:
                cmbf: QtWidgets.QComboBox = cur_tbl.cellWidget(cur_row, col_fmt)
                pat = cmbf.currentData() if isinstance(cmbf, QtWidgets.QComboBox) else None
                if not pat:
                    type_alias = self._field_type_alias(field_name)
                    it = cur_tbl.item(cur_row, col_fmt)
                    pat = self._pattern_for_label(type_alias, it.text() if it else '')
                if pat:
                    self._out_formats[field_name] = str(pat)
        except Exception:
            pass
        col_field = num_col_by_name_c(tbl_field, 'Поля')
        if col_field is not None:
            new_field = valt(cur_tbl, 'Поля', cur_row)
            prev_lst = [tbl_field.item(row, col_field).text() for row in range(tbl_field.rowCount())] + [new_field]
            cur_tbl.removeRow(cur_row)
            sum_fields = [item.get('Поля') for item in list_from_wtabl_c(self.ui.tbl_add_res_field, rez_dict=True)]
            gr_fields = [item.get('Поля') for item in  list_from_wtabl_c(self.ui.tbl_add_gr_field, rez_dict=True)]
            fields = self.data_parser.make_fields_data_for_table(sum_cols=sum_fields, group_cols=gr_fields, exclude_aggregated=True)
            visible = self.unpack_visible_fields() + [new_field]
            self.fill_tbl_fields(fields, visible)

    @onerror
    def on_click_add_sum_fields(self, *args):
        cur_tbl = self.ui.tbl_add_res_field
        tbl_fields = self.ui.tbl_fields
        cur_row = tbl_fields.currentRow()
        if cur_row == -1:
            return
        self.unpack_output_format_params()
        lst_prev_values = list_from_wtabl_c(cur_tbl, rez_dict=True)
        col_field = num_col_by_name_c(tbl_fields, 'Поля')
        col_cur_sum = num_col_by_name_c(tbl_fields, 'ВидСуммы')
        col_cur_type = num_col_by_name_c(tbl_fields, 'Тип')
        col_fmt = num_col_by_name_c(tbl_fields, 'Формат вывода')
        if col_field is not None and col_cur_sum is not None and col_cur_type is not None:
            field = tbl_fields.item(cur_row, col_field).text()
            data_type_alias = tbl_fields.item(cur_row, col_cur_type).text()
            cur_sum = tbl_fields.item(cur_row, col_cur_sum).text()
            fmt_pattern = self._out_formats.get(field, self._default_format_pattern(data_type_alias))
            fmt_label = self._label_for_pattern(data_type_alias, fmt_pattern)
            if col_fmt is not None:
                cmb: QtWidgets.QComboBox = tbl_fields.cellWidget(cur_row, col_fmt)
                if isinstance(cmb, QtWidgets.QComboBox):
                    p = cmb.currentData()
                    if p:
                        fmt_pattern = str(p)
                        self._out_formats[field] = fmt_pattern
                        fmt_label = self._label_for_pattern(data_type_alias, fmt_pattern)

            lst_prev_values.append({'Поля': field, 'Тип': data_type_alias, 'ВидСуммы': cur_sum, 'Формат вывода': fmt_label})
            fill_wtabl(lst_prev_values, cur_tbl)
            self.decor_field_tbl(cur_tbl)
            col_field_sum = num_col_by_name_c(cur_tbl, 'Поля')
            if col_field_sum is not None:
                for r in range(cur_tbl.rowCount()):
                    f = cur_tbl.item(r, col_field_sum).text()
                    t = self._field_type_alias(f)
                    self._ensure_out_format_widget(cur_tbl, r, f, t)
            tbl_fields.removeRow(cur_row)

    def decor_field_tbl(self, cur_tbl: QtWidgets.QTableWidget):
        col_cur_sum = num_col_by_name_c(cur_tbl, 'ВидСуммы')
        col_type = num_col_by_name_c(cur_tbl, 'Тип')
        for row in range(cur_tbl.rowCount()):
            data_type_alias = cur_tbl.item(row, col_type).text()
            data_type = DataTypes()[data_type_alias]
            if data_type.alias:
                cur_sum = cur_tbl.item(row, col_cur_sum).text()
                if not cur_sum or cur_sum not in data_type.params:
                    cur_tbl.item(row, col_cur_sum).setText(data_type.default)
                if col_cur_sum:
                    add_combobox(self=cur_tbl, table=cur_tbl, i=row, j=col_cur_sum, list=data_type.params,
                                 first_void=not bool(data_type.default), conn_func=self.on_cmb_sum_changed)
                rgb = data_type.rgba
                for col in range(cur_tbl.columnCount()):
                    set_color_wtab_c(cur_tbl, row, col, *rgb)

    def on_cmb_sum_changed(self, cur_tbl, text, row, col, *args):
        cur_tbl.item(row, col).setText(text)



    @onerror
    def select_action(self, i, *args): #03.09.25
        text = self.ui.cmb_action.itemText(i)
        with QSignalBlocker(self.ui.cmb_action):
            self.ui.cmb_action.setCurrentIndex(0)
        if text == 'Сохранить Exel как...':
            # rez = self.save_as_excel(self.ui.tbl)
            rez = self.save_as_excel_test(self.ui.tbl)
        if text == 'Сохранить выдел. область Exel как...':
            list_rows = [_.row() for _ in self.ui.tbl.selectionModel().selectedIndexes()]
            list_columns = [_.column() for _ in self.ui.tbl.selectionModel().selectedIndexes()]
            if not len(list_rows) or not len(list_columns):
                msgbox(f'Диапазон не выбран')
                return
            # rez = self.save_as_excel(self.ui.tbl, r1=min(list_rows), c1=min(list_columns), r2=max(list_rows),
            #                          c2=max(list_columns))
            rez = self.save_as_excel_test(self.ui.tbl, r1=min(list_rows), c1=min(list_columns), r2=max(list_rows),
                                     c2=max(list_columns))

        if text == 'Компоновка':
            tbl = self.ui.tbl
            data = list_from_wtabl_c(tbl, rez_dict=True)
            self.data_parser = DataParser(data)
            self.data_parser.group_by_columns([], [], {})
            self.ui.fr_groups.setVisible(True)
            fields = [
                {
                    'Поля': head,
                    'Тип': data_type.alias,
                    'ВидСуммы': 'Первое',
                    'Формат вывода': '',
                    'Видимость': ''
                }
                for head, data_type in self.data_parser.header_types.items()
            ]
            self.fill_tbl_fields(fields, self.data_parser.header_types.keys())
            visible_columns = self.unpack_visible_fields()
            self.stack = HistoryStack(
                # data
                window=self,
                init_data=self.data_parser.body,
                fields_data=fields,
                header_types=self.data_parser.header_types,
                visible_columns=visible_columns,
                # table_widgets
                stack_table=self.ui.tbl_stack_groups,
                data_table=self.ui.tbl,
                data_filter_table=self.ui.tbl_filtr,
                data_sum_table=self.ui.tbl_summ,
                field_table=self.ui.tbl_fields,
                sum_table=self.ui.tbl_add_res_field,
                decor_field_tbl=self.decor_field_tbl,
                name_edit_input=self.ui.le_name_group,
                # functions,
                group_table=self.ui.tbl_add_gr_field,
                input_for_stack_name=self.ui.le_name_group,
                fill_tbl_fields=self.fill_tbl_fields,
                decor_grouped_data=self.decor_group_by_tbl
            )
            for row in range(tbl.rowCount()):
                for col in range(tbl.columnCount()):
                    if item := tbl.item(row, col):
                        item.setBackground(QtGui.QColor(240, 240, 240))
                        item.setForeground(QtGui.QColor(15, 15, 15))
                        item.setFlags(item.flags() & ~Qt.ItemIsEditable)
            self.ui.tbl_fields.setSelectionMode(QTableWidget.SingleSelection)

        if text == 'Анализ таблицы':

            promt = f"""
            Можешь проверить таблицу на Сезонность и периодичность, Аномалии и выбросы, если это достоверно дать Прогнозирование и при необходимости примечание - на что обратить внимание.. 
            Результат представь в виде сухих данных без вступлений, описаний, размышелний, предложений.
            пример ответа (используй эмоджи где нужно акцентировать внимание):
            1. Сезонность и периодичность:
                Факт, уд.т.: Значения сильно варьируются, но можно заметить, что в некоторые месяцы (например, апрель и декабрь) значения выше. 
                ...
                Внеплан, %: Значения варьируются, но нет явной сезонности.
            
            2. Аномалии и выбросы
                Факт, уд.т.: Высокие значения в апреле (125,65) и декабре (108,55).
                ...
                Освоено плановых, н-см.: Низкие значения в сентябре (581,25) и январе 2025 (600,93).
            3. Прогнозирование
                Факт, уд.т.: Возможен рост в конце года (на основе данных за декабрь).
                ...
            
              по следующей таблице: 
            """ + F.generate_exel_copy_notation_text(list_from_wtabl_c(self.ui.tbl,hat_c=True,only_visible=True,only_visible_columns=True))
            if len(promt) > (128000-1000)*2:
                msgbox(f'Размер таблицы слишком большой')
                return
            code, resp = get_answ_ai(promt)
            resp = [_.split('    ') for _ in resp.split('\n')]
            max_len = max([len(_) for _ in resp])
            for item in resp:
                for i in range(max_len - len(item)):
                    item.append('')
            
            if code == 200:
                msgboxg_get_table_ok_inf(self.myparent,"Анализ таблицы",resp,use_first_row_as_header=False)
            else:
                msgbox(f'Ошибка\n{resp}')

    def fill_tbl_fields(self, fields: list[dict], visible: list[str]):
        tbl_fields = self.ui.tbl_fields
        fill_wtabl(fields, tbl_fields, min_width_col=120, sortingEnabled=True) # 17.09.25
        col_type, col_visible = num_col_by_name_c(tbl_fields, 'Тип'), num_col_by_name_c(tbl_fields, 'Видимость')
        col_field = num_col_by_name_c(tbl_fields, 'Поля')
        col_fmt = num_col_by_name_c(tbl_fields, 'Формат вывода')
        if col_type is not None and col_visible is not None and col_field is not None:
            for row in range(tbl_fields.rowCount()):
                cur_field = tbl_fields.item(row, col_field).text()
                value = cur_field in visible
                add_check_box(table=tbl_fields, i=row, j=col_visible, val=value)
                item_type = tbl_fields.item(row, col_type)
                cur_data_type = self.data_parser.data_types[item_type.text()]
                tbl_fields.item(row, col_type).setBackground(QColor(*cur_data_type.rgba))

                if col_fmt is not None:
                    type_alias = item_type.text()
                    if type_alias in ('date', 'datetime'):
                        self._ensure_out_format_widget(tbl_fields, row, cur_field, type_alias)

    @onerror
    def save_as_excel(self, tbl, dir=None, file_name=None, r1=0, c1=0, r2=None, c2=None):

        if r2 == None:
            r2 = tbl.rowCount() - 1
        if c2 == None:
            c2 = tbl.columnCount() - 1

        if file_name == None:
            file_name = self.windowTitle() + ' от ' + F.now('%Y_%m_%d_%H%M')

        if dir == None:
            dir = F.dir_workdesc_c()

        ws_name = '1'
        putf = F.sep().join([dir, file_name])
        dirf = f_dialog_save(self, 'Выбрать файл', putf, '*.xlsx')
        if dirf == '.':
            return

        list_rows_height = [tbl.isRowHidden(_) for _ in range(tbl.rowCount())]
        list_col_weight = [tbl.isColumnHidden(_) for _ in range(tbl.columnCount())]

        for i in range(tbl.rowCount()):
            if i < r1 or i > r2:
                tbl.setRowHidden(i, True)
        for i in range(tbl.columnCount()):
            if i < c1 or i > c2:
                tbl.setColumnHidden(i, True)

        dir = F.sep().join(dirf.split(F.sep())[:-1])
        # self.setHidden(True)
        start_time = F.get_time_shtamp_c()
        count_rinted_cells = len([_ for _ in range(tbl.rowCount()) if not tbl.isRowHidden(_)]) * len(
            [_ for _ in range(tbl.columnCount()) if not tbl.isColumnHidden(_)])
        calced_time = 0.01 * count_rinted_cells
        if calced_time > 10:
            if not msgboxgYN(f'Выгрузка займет примерно {F.miutes_to_time(calced_time / 60)}\n Продолжить?'):
                return
        file_path = CEX.save_table_colour(tbl, dir, file_name, ws_name, print_hat_tbl=self.print_hat,
                                          wo_hide_rows_cols=True)
        delta = F.get_time_shtamp_c() - start_time
        print(delta)
        print(round(delta / count_rinted_cells, 4))
        self.setHidden(False)

        for i, v in enumerate(list_rows_height):
            tbl.setRowHidden(i, v)

        for i, v in enumerate(list_col_weight):
            tbl.setColumnHidden(i, v)
            if self.ui.tbl_filtr.columnCount() > i:
                self.ui.tbl_filtr.setColumnHidden(i, v)
                self.ui.tbl_filtr.setColumnWidth(i, tbl.columnWidth(i))
            if self.ui.tbl_summ.columnCount() > i:
                self.ui.tbl_summ.setColumnHidden(i, v)
                self.ui.tbl_summ.setColumnWidth(i, tbl.columnWidth(i))
        # .QApplication.processEvents()
        self.myparent.tmp_printout = False
        self.myparent.tmp_printout_dir = None
        if file_path:
            self.myparent.tmp_printout = True
            self.myparent.tmp_printout_dir = file_path
            F.run_file_os_c(file_path)
            return True
        return False

    @onerror
    def save_as_excel_test(self, tbl, dir=None, file_name=None, r1=0, c1=0, r2=None, c2=None):

        if r2 == None:
            r2 = tbl.rowCount() - 1
        if c2 == None:
            c2 = tbl.columnCount() - 1

        if file_name == None:
            file_name = self.windowTitle() + ' от ' + F.now('%Y_%m_%d_%H%M')

        if dir == None:
            dir = F.dir_workdesc_c()

        ws_name = '1'
        putf = F.sep().join([dir, file_name])
        dirf = f_dialog_save(self, 'Выбрать файл', putf, '*.xlsx')
        if dirf == '.':
            return

        list_rows_height = [tbl.isRowHidden(_) for _ in range(tbl.rowCount())]
        list_col_weight = [tbl.isColumnHidden(_) for _ in range(tbl.columnCount())]

        for i in range(tbl.rowCount()):
            if i < r1 or i > r2:
                tbl.setRowHidden(i, True)
        for i in range(tbl.columnCount()):
            if i < c1 or i > c2:
                tbl.setColumnHidden(i, True)

        dir = F.sep().join(dirf.split(F.sep())[:-1])
        # self.setHidden(True)
        start_time = F.get_time_shtamp_c()
        count_rinted_cells = len([_ for _ in range(tbl.rowCount()) if not tbl.isRowHidden(_)]) * len(
            [_ for _ in range(tbl.columnCount()) if not tbl.isColumnHidden(_)])
        file_path = CEX.save_table_colour_openpyxl(tbl, dir, file_name, ws_name, print_hat_tbl=self.print_hat,
                                          wo_hide_rows_cols=True)
        delta = F.get_time_shtamp_c() - start_time
        print(delta)
        print(round(delta / count_rinted_cells, 4))
        self.setHidden(False)

        for i, v in enumerate(list_rows_height):
            tbl.setRowHidden(i, v)

        for i, v in enumerate(list_col_weight):
            tbl.setColumnHidden(i, v)
            if self.ui.tbl_filtr.columnCount() > i:
                self.ui.tbl_filtr.setColumnHidden(i, v)
                self.ui.tbl_filtr.setColumnWidth(i, tbl.columnWidth(i))
            if self.ui.tbl_summ.columnCount() > i:
                self.ui.tbl_summ.setColumnHidden(i, v)
                self.ui.tbl_summ.setColumnWidth(i, tbl.columnWidth(i))
        # .QApplication.processEvents()
        self.myparent.tmp_printout = False
        self.myparent.tmp_printout_dir = None
        if file_path:
            self.myparent.tmp_printout = True
            self.myparent.tmp_printout_dir = file_path
            F.run_file_os_c(file_path)
            return True
        return False

    def select_row(self):
        if self.yes_btn != None and self.glob_selection_from_tbl:
            self.yes_btn.click()

    @onerror
    def oform_action(self):
        QtWidgets.QApplication.processEvents()
        back_dialog = ''
        back_dialog_2 = ''
        back_dialog_3 = ''
        if self.myparent and 'QMenu ' in self.myparent.styleSheet():
            back_dialog_color = ""
            list_attr = self.myparent.styleSheet().replace('\t', '').split('QMenu ')[-1].split('}')[0].split('{')[
                -1].split(';')
            for attr in list_attr:
                atr_fix = attr.strip()
                if atr_fix.startswith('background-color:'):
                    if '#' in atr_fix:
                        back_dialog_color = atr_fix.split('background-color:')[-1].split(')')[0]
                    else:
                        back_dialog_color = atr_fix.split('background-color:')[-1].split(')')[0] + ")"
                    break
            back_dialog = """background-color: """ + back_dialog_color + """;  /* Цвет фона */"""
            back_dialog_2 = """background: """ + back_dialog_color + """;"""
            back_dialog_3 = """selection-background-color: """ + back_dialog_color + """;"""
        else:
            palette = self.palette()
            back_dialog_color = palette.color(self.backgroundRole()).name()
            back_dialog = """background-color: """ + back_dialog_color + """;  /* Цвет фона */"""
            back_dialog_2 = """background: """ + back_dialog_color + """;"""
            back_dialog_3 = """selection-background-color: """ + back_dialog_color + """;"""
        font_dialog = ''
        if self.myparent and 'QMenuBar::item' in self.myparent.styleSheet():
            font_dialog_color = ''
            list_attr = \
                self.myparent.styleSheet().replace('\t', '').split('QMenuBar::item')[1].split('}')[0].split('{')[
                    -1].split(
                    ';')
            for attr in list_attr:
                atr_fix = attr.strip()
                if atr_fix.startswith('color:'):
                    if '#' in atr_fix:
                        font_dialog_color = atr_fix.split('color:')[-1].split(')')[0]
                    else:
                        font_dialog_color = atr_fix.split('color:')[-1].split(')')[0] + ")"
                    break
            if font_dialog_color != '':
                font_dialog = """color: """ + font_dialog_color + """;  /* Цвет текста */"""
        else:
            font_color = palette.color(self.foregroundRole()).name()
            font_dialog = """color: """ + font_color + """;  /* Цвет текста */""" + '\n'
        css_cmb = """
                    QComboBox {""" + font_dialog + """
                        border: none;  /* Убираем контур */
                        padding: 4px;  /* Добавляем отступ для улучшения внешнего вида */
                        """ + back_dialog + """
                    }
                    QComboBox::drop-down {
                        width: 0px;  /* Убираем стрелку */
                        border: none;  /* Убираем контур у стрелки */
                    }
                    QComboBox QAbstractItemView {

                          """ + back_dialog_2 + """
                          """ + back_dialog_3 + """
                        }
                """
        self.ui.cmb_action.setStyleSheet(css_cmb)
        if not self.print_hat:
            self.ui.tbl.horizontalHeader().setHidden(True)

    def keyReleaseEvent(self, e):
        if self.ui.tbl_filtr.hasFocus():
            if e.key() == 16777220:
                apply_filtr_c(self, self.ui.tbl_filtr, self.ui.tbl)
                if not self.ui.tbl_summ.isHidden():
                    fill_summ_tbl(self, self.ui.tbl_summ, self.ui.tbl, hidden_scroll=True)
        if e.key() == 67 and e.modifiers() == (QtCore.Qt.ControlModifier | QtCore.Qt.ShiftModifier):
            if focus_is_QTableWidget():
                copy_bufer_table(QtWidgets.QApplication.focusWidget())
        if e.key() == QtCore.Qt.Key_F11:
            if self.isFullScreen():
                self.showNormal()
            else:
                self.showFullScreen()

    def _setup_selection_status_bar(
            self,
            mood = QtCore.Qt.AlignRight, # QtCore.Qt.AlignLeft
            bold = True
    ):
        label_alignment = mood | QtCore.Qt.AlignVCenter if mood else QtCore.Qt.AlignVCenter

        self.selection_status_bar = QtWidgets.QStatusBar(self)
        self.selection_status_bar.setObjectName('selection_status_bar')
        self.selection_status_bar.setSizeGripEnabled(False)

        self.selection_status_label = QtWidgets.QLabel(self.selection_status_bar)
        self.selection_status_label.setObjectName('selection_status_label')
        self.selection_status_label.setAlignment(label_alignment)
        self.selection_status_label.setContentsMargins(8, 0, 8, 0)
        self.selection_status_bar.addPermanentWidget(self.selection_status_label, 1)
        if bold:
            label_font = self.selection_status_label.font()
            label_font.setBold(bold)
            self.selection_status_label.setFont(label_font)

        dialog_layout = self.layout()
        if isinstance(dialog_layout, QtWidgets.QGridLayout):
            dialog_layout.addWidget(
                self.selection_status_bar,
                dialog_layout.rowCount(),
                0,
                1,
                max(1, dialog_layout.columnCount())
            )
        elif isinstance(dialog_layout, QtWidgets.QFormLayout):
            dialog_layout.addRow(self.selection_status_bar)
        elif dialog_layout is not None:
            dialog_layout.addWidget(self.selection_status_bar)

        tbl = self.ui.tbl
        tbl.selectionModel().selectionChanged.connect(self._update_selection_status_bar)
        tbl.model().dataChanged.connect(self._update_selection_status_bar)
        tbl.model().modelReset.connect(self._update_selection_status_bar)
        self._update_selection_status_bar()

    @staticmethod
    def _selection_numeric_value(value):
        if isinstance(value, bool):
            return None
        try:
            after_check = float(str(value).replace(',', '.'))
        except Exception as e:
            after_check = None
        numeric_value = None
        if isinstance(value, (int, float)):
            numeric_value = value
        elif isinstance(after_check, (int, float)):
            numeric_value = after_check
        if isinstance(numeric_value, float):
            if numeric_value != numeric_value:
                return None
        if isinstance(numeric_value, float):
            return round(numeric_value, 3)
        return numeric_value

    def _get_selection_statistics(self):
        selection_model = self.ui.tbl.selectionModel()
        indexes = selection_model.selectedIndexes() if selection_model is not None else []
        values = []
        numeric_values = []
        is_row_selection = (
            self.ui.tbl.SelectionBehavior.SelectRows
            == self.ui.tbl.selectionBehavior()
        )
        rows = set()

        for index in indexes:
            rows.add(index.row())
            value = index.data(QtCore.Qt.EditRole)
            if value is None:
                value = index.data(QtCore.Qt.DisplayRole)
            values.append(value)
            numeric_value = self._selection_numeric_value(value)
            if numeric_value is not None:
                numeric_values.append(numeric_value)

        selection_sum = sum(numeric_values) if numeric_values else None
        selection_average = selection_sum / len(numeric_values) if numeric_values else None
        if is_row_selection:
            indexes = rows
            selection_average = selection_sum = None

        return {
            'count': len(indexes),
            'numeric_count': len(numeric_values),
            'sum': selection_sum,
            'average': round(selection_average, 3) if isinstance(selection_average, float) else selection_average ,
            'values': tuple(values),
            'numeric_values': tuple(numeric_values),
        }

    @staticmethod
    def _format_selection_number(value):
        if value is None:
            return '—'
        if isinstance(value, float):
            return f'{value:.3g}'.replace('.', ',')
        return str(value)

    def _update_selection_status_bar(self, *args):
        statistics = self._get_selection_statistics()
        self.selection_status_label.setText(
            f"Количество: {statistics['count']}    "
            f"Сумма: {self._format_selection_number(statistics['sum'])}    "
            f"Среднее: {self._format_selection_number(statistics['average'])}"
        )

    @property
    def selection_statistics(self):
        return self._get_selection_statistics()

    @property
    def selected_cells_count(self):
        return self.selection_statistics['count']

    @property
    def selected_cells_sum(self):
        return self.selection_statistics['sum']

    @property
    def selected_cells_average(self):
        return self.selection_statistics['average']


def show_fullscreen(app, self, val:bool=1):
    if val:
        self.showFullScreen()
    else:
        self.showMaximized()
        title_h = self.frameSize().height() - self.geometry().height()
        sys_h = app.primaryScreen().availableGeometry().height() - title_h  # QtWidgets.QDesktopWidget().screenGeometry().height()-75
        if self.height() > sys_h:
            self.setFixedHeight(sys_h)
                
def msgboxg_get_table(self, msg, dict_or_list, btn0_name="✔ Ввод", btn1_name="❌ Отмена", func_validate=None,*args,
                      disable_btn0=False,disable_btn1=False,load_summ=False,show_filtr=True,WindowTitle='Выбор варианта',
                      style_icon='SP_MessageBoxInformation',func_oform_tbl=None,use_first_row_as_header=True,
                      print_hat=True,func_btn0=None,selection_from_tbl=False,ExtendedSelection=True,
                      selectRows=False,func_oform_filtr=None,load_links=False, conn_func_label_link=None,
                      styleSheet=None,parent_self=None,sortingEnabled=False,yesNoMode=False,not_standart_close=False,
                      save_column_sort_hh: bool = False,aliases_header=None,SelectionMode:SelectionModes|None=None,
                      showFullScreen=False,
                      showMaximized=False,fnc_drag_drop=None,property_in_rez=False,max_width_clms=200,fnc_dbl_clck=None,
                      fnc_currentItemChanged=None,auto_type=False,dict_or_list_user_data=None,func_validate_t=None,
                      page_manager:PageManager=None,
                      decorate_dialog: typing.Callable[["Dialog_tbl"], None] = None,
                      floating_btn_mngr:FloatingButtonManager=None,selectionBehavior:SelectionBehaviors|None=None,
                      )->(
        list[dict]|tuple[list[dict],dict[str,str]]|dict[str,str]):
    """
    :param selectionBehavior: SelectItems|SelectRows|SelectColumns
    :param selectionMode:
            Число	Константа (SelectionMode)	Описание
            0	    NoSelection	                Выделение запрещено
            1	    SingleSelection	            Только один элемент (по умолчанию)
            2	    MultiSelection	            Множественный выбор (Ctrl+ЛКМ, но без Shift)
            3	    ExtendedSelection	        Расширенный выбор (как в проводнике — работает Shift и Ctrl)
            4	    ContiguousSelection	        Только смежные элементы (работает Shift, но не Ctrl)
    :param  not_standart_close
          func_btn0 = def fnc_check_select(btn: QtWidgets.QPushButton, dialog:CQT.Dialog_tbl, tbl: QtWidgets.QTableWidget, parent_self):
                if dialog.is_btn_yes_role(btn):
                        ...
                        dialog.accept()
                    else:
                        dialog.reject()
                        
    :param                    
        fnc_drdr(tbl: QtWidgets.QTableWidget, row_from: int, row_to: int):
            pass
    """
    self.__ansver_Dialog_tbl = None
    show_mode = None
    if showFullScreen:
        show_mode = 'WindowFullScreen'
    else:
        if showMaximized:
            show_mode = 'WindowMaximized'
    
    dialog_tbl = Dialog_tbl(self,msg, dict_or_list, btn0_name, btn1_name, 'func_validate',
                            disable_btn0=disable_btn0,disable_btn1=disable_btn1,load_summ=load_summ,
                            show_filtr=show_filtr,WindowTitle=WindowTitle,style_icon=style_icon,
                            func_oform_tbl=func_oform_tbl,use_first_row_as_header=use_first_row_as_header,
                            print_hat=print_hat,func_btn0=func_btn0,selection_from_tbl=selection_from_tbl,
                            ExtendedSelection=ExtendedSelection,selectRows=selectRows,
                            func_oform_filtr=func_oform_filtr,load_links=load_links,
                            conn_func_label_link=conn_func_label_link,styleSheet=styleSheet,parent_self=parent_self,
                            sortingEnabled=sortingEnabled,not_standart_close=not_standart_close,
                            save_column_sort_hh=save_column_sort_hh,aliases_header=aliases_header,
                            SelectionMode=SelectionMode,show_mode=show_mode,fnc_drag_drop=fnc_drag_drop,
                            max_width_clms=max_width_clms,fnc_dbl_clck=fnc_dbl_clck,fnc_currentItemChanged=fnc_currentItemChanged,
                            auto_type= auto_type,dict_or_list_user_data=dict_or_list_user_data,page_manager=page_manager,
                            decorate_dialog=decorate_dialog,floating_btn_mngr=floating_btn_mngr,selectionBehavior=selectionBehavior
                            )

    def ret(val):
        if property_in_rez:
            props = get_all_cust_properties(dialog_tbl.ui.tbl)
            return val, props
        dialog_tbl.deleteLater()  # гарантирует, что после close() объект уйдёт из иерархии
        return val

    returnValue = dialog_tbl.exec()


    if yesNoMode:
        return  ret(returnValue)
    if returnValue == QtWidgets.QDialog.Accepted:

        if func_validate is not None:
            dict_tbl = list_from_wtabl_c(dialog_tbl.ui.tbl, rez_dict=True)
            rez = func_validate(dict_tbl)
            return ret(rez)
        if func_validate_t is not None:

            rez = func_validate_t(TableContext(dialog_tbl.ui.tbl))
            return ret(rez)

        if ExtendedSelection:
            data_form_tbl = get_list_line_form_tbl(dialog_tbl.ui.tbl)
        else:
            data_form_tbl = get_dict_line_form_tbl(dialog_tbl.ui.tbl)
        return ret(data_form_tbl)

    return ret(False)

def msgboxg_get_table_ok_inf(self, msg, dict_or_list, btn0_name="OK", btn1_name="None", func_validate=None,*args, 
                             disable_btn0=False,disable_btn1=True,load_summ=False,show_filtr=True,WindowTitle='Информация',
                             style_icon='SP_MessageBoxInformation',func_oform_tbl=None,use_first_row_as_header=True,
                             print_hat=True,func_btn0=None,selection_from_tbl=False,ExtendedSelection=True,
                             selectRows=False,func_oform_filtr=None,load_links=False, conn_func_label_link=None,
                             styleSheet=None,parent_self=None,sortingEnabled=False, save_column_sort_hh: bool = False,
                             aliases_header:dict=None,showFullScreen=False,showMaximized=False,page_manager:PageManager=None,
                             decorate_dialog: typing.Callable[["Dialog_tbl"], None] = None,
                            floating_btn_mngr: FloatingButtonManager=None,dict_or_list_user_data=None
                             ):
    if self:
        self.__ansver_Dialog_tbl = None

    show_mode = None
    if showFullScreen:
        show_mode = 'WindowFullScreen'
    else:
        if showMaximized:
            show_mode = 'WindowMaximized'
    dialog_tbl = Dialog_tbl(self,msg, dict_or_list, btn0_name, btn1_name, func_validate,disable_btn0=disable_btn0,
                            disable_btn1=disable_btn1,load_summ=load_summ,show_filtr=show_filtr,WindowTitle=WindowTitle,
                            style_icon=style_icon,
                            func_oform_tbl=func_oform_tbl,use_first_row_as_header=use_first_row_as_header,
                            print_hat=print_hat,func_btn0=func_btn0,selection_from_tbl=selection_from_tbl,
                            ExtendedSelection=ExtendedSelection,selectRows=selectRows,func_oform_filtr=func_oform_filtr,
                            load_links=load_links, conn_func_label_link=conn_func_label_link,styleSheet=styleSheet,parent_self=parent_self,
                            sortingEnabled=sortingEnabled, save_column_sort_hh=save_column_sort_hh,
                            aliases_header=aliases_header,show_mode=show_mode,dict_or_list_user_data=dict_or_list_user_data,
                            page_manager=page_manager,
                            decorate_dialog=decorate_dialog,floating_btn_mngr=floating_btn_mngr)
    returnValue = dialog_tbl.exec()
    dialog_tbl.deleteLater()
    return


def get_data_dialog_choose(parent,
                           msg: str,
                           btn0_name: str = f"{CEMOJ.EmojiMain.СтатусыПроизводства.success.symbol} Ввод",
                           btn1_name: str = f"{CEMOJ.EmojiMain.СтатусыПроизводства.error.symbol} Отмена",
                           func_validate=None,
                           disable_btn0=False,
                           disable_btn1=False,
                           WindowTitle='Выбор даты',
                           start_date=None,
                           end_date=None,
                           range_dates: bool = False,
                           format_dates: str | None = None,
                           info_point_size: int = 12,
                           on_confirm: callable = None)->tuple[bool,dict]:

    dialog = QtWidgets.QDialog(parent)
    dialog.setWindowTitle(WindowTitle)
    dialog.setModal(True)

    main_layout = QtWidgets.QVBoxLayout(dialog)
    main_layout.setSpacing(10)

    # ---- сообщение ----
    label = QtWidgets.QLabel(msg)
    font = label.font()
    font.setPointSize(info_point_size)
    label.setFont(font)
    label.setWordWrap(True)
    main_layout.addWidget(label)

    # ---- вспомогательная функция для QDate ----
    def to_qdate(d):
        if d is None:
            return QtCore.QDate.currentDate()
        if isinstance(d, QtCore.QDate):
            return d
        if isinstance(d, datetime.date):
            return QtCore.QDate(d.year, d.month, d.day)
        raise TypeError(f"Unsupported date type: {type(d)}")

    start_qdate = to_qdate(start_date)
    end_qdate = to_qdate(end_date)

    # ---- вспомогательная функция построения левой панели ----
    def build_left_panel(get_calendar, on_date_changed=None):
        month_widget = QtWidgets.QWidget()
        month_layout = QtWidgets.QGridLayout(month_widget)
        month_layout.setSpacing(3)
        month_layout.setContentsMargins(0, 0, 0, 0)

        months_short = ["Янв", "Фев", "Мар", "Апр", "Май", "Июн",
                        "Июл", "Авг", "Сен", "Окт", "Ноя", "Дек"]

        month_buttons = []

        def change_month(month_number):
            cal = get_calendar()
            year = cal.yearShown()
            cal.setCurrentPage(year, month_number)
            # Сохраняем день, корректируя под длину месяца (предсказуемый UX)
            current_day = cal.selectedDate().day()
            day = min(current_day, QtCore.QDate(year, month_number, 1).daysInMonth())
            cal.setSelectedDate(QtCore.QDate(year, month_number, day))
            if on_date_changed:
                on_date_changed()

        for i, mname in enumerate(months_short):
            btn = QtWidgets.QPushButton(mname)
            btn.setCheckable(True)
            btn.setAutoExclusive(True)
            btn.month_number = i + 1  # <--- добавить это
            f = btn.font()
            f.setPointSize(info_point_size)
            btn.setFont(f)
            row = i % 6
            col = i // 6
            month_layout.addWidget(btn, row, col)
            btn.clicked.connect(partial(change_month, i + 1))
            month_buttons.append(btn)

        year_spin = QtWidgets.QSpinBox()
        year_spin.setRange(1970, 2100)
        year_spin.setAlignment(QtCore.Qt.AlignCenter)
        f = year_spin.font()
        f.setPointSize(info_point_size)
        year_spin.setFont(f)

        year_spin.valueChanged.connect(lambda val: get_calendar().setCurrentPage(val, get_calendar().monthShown()))

        btn_today = QtWidgets.QPushButton("Сегодня")
        f = btn_today.font()
        f.setPointSize(info_point_size)
        btn_today.setFont(f)

        def set_today():
            cal = get_calendar()
            today = QtCore.QDate.currentDate()
            cal.setSelectedDate(today)
            cal.setCurrentPage(today.year(), today.month())
            if on_date_changed:
                on_date_changed()

        btn_today.clicked.connect(set_today)

        left_panel_layout = QtWidgets.QVBoxLayout()
        left_panel_layout.setSpacing(8)
        left_panel_layout.addWidget(year_spin)
        left_panel_layout.addWidget(month_widget)
        left_panel_layout.addWidget(btn_today)
        left_panel_layout.addStretch()

        def sync_left_panel():
            cal = get_calendar()
            with QSignalBlocker(year_spin):
                year_spin.setValue(cal.yearShown())
            current_month = cal.monthShown()
            for btn in month_buttons:
                btn.setChecked(btn.month_number == current_month)

        sync_left_panel()
        return left_panel_layout, sync_left_panel

    result_data = None

    # ---- SINGLE DATE ----
    if not range_dates:
        calendar = QtWidgets.QCalendarWidget()
        f = calendar.font()
        f.setPointSize(info_point_size)
        calendar.setFont(f)
        calendar.setSelectionMode(QtWidgets.QCalendarWidget.SingleSelection)
        calendar.setSelectedDate(start_qdate)
        calendar.setCurrentPage(start_qdate.year(), start_qdate.month())

        left_panel, _ = build_left_panel(lambda: calendar)
        layout = QtWidgets.QHBoxLayout()
        layout.setSpacing(10)
        layout.addLayout(left_panel)
        layout.addWidget(calendar)
        main_layout.addLayout(layout)

        def build_range():
            s = calendar.selectedDate().toPyDate()
            if format_dates:
                s = s.strftime(format_dates)
            return {"date_from": s, "date_to": s}

        calendar.activated.connect(lambda date: accept_dialog())
    # ---- RANGE MODE ----
    else:
        cal_from = QtWidgets.QCalendarWidget()
        cal_to = QtWidgets.QCalendarWidget()
        for cal in (cal_from, cal_to):
            f = cal.font()
            f.setPointSize(info_point_size)
            cal.setFont(f)
            cal.setSelectionMode(QtWidgets.QCalendarWidget.SingleSelection)

        cal_from.setSelectedDate(start_qdate)
        cal_to.setSelectedDate(end_qdate)
        active_calendar = cal_from

        # Заголовки
        header_from = QtWidgets.QLabel("Начальная дата")
        header_from.setAlignment(QtCore.Qt.AlignCenter)
        f = header_from.font()
        f.setPointSize(info_point_size)
        f.setBold(True)
        header_from.setFont(f)

        header_to = QtWidgets.QLabel("Конечная дата")
        header_to.setAlignment(QtCore.Qt.AlignCenter)
        header_to.setFont(f)

        def update_headers():
            active_style = "QLabel {color:#2c3e50;font-weight:bold;background-color:#e8f0fe;padding:4px;border-radius:3px;}"
            inactive_style = "QLabel {color:#7f8c8d;font-weight:normal;background-color:#f5f5f5;padding:4px;border-radius:3px;}"
            header_from.setStyleSheet(active_style if active_calendar == cal_from else inactive_style)
            header_to.setStyleSheet(active_style if active_calendar == cal_to else inactive_style)

        def set_active(cal):
            nonlocal active_calendar
            active_calendar = cal
            update_headers()
            sync_left_panel()

        def on_from_selection_changed():
            set_active(cal_from)
            d1 = cal_from.selectedDate()
            d2 = cal_to.selectedDate()
            if d2 < d1:
                # Это вызовет on_to_selection_changed и синхронизацию
                cal_to.setSelectedDate(d1)
                cal_to.setCurrentPage(d1.year(), d1.month())

        def on_to_selection_changed():
            set_active(cal_to)
            d1 = cal_from.selectedDate()
            d2 = cal_to.selectedDate()
            if d2 < d1:
                # Если конечная дата меньше начальной, сбрасываем начальную до конечной
                cal_from.setSelectedDate(d2)
                cal_from.setCurrentPage(d2.year(), d2.month())


        cal_from.selectionChanged.connect(on_from_selection_changed)
        cal_to.selectionChanged.connect(on_to_selection_changed)

        left_panel, sync_left_panel = build_left_panel(lambda: active_calendar, on_date_changed=None)

        def on_page_changed(sender_cal, year, month):
            if sender_cal == active_calendar:
                sync_left_panel()

        for cal in (cal_from, cal_to):
            cal.currentPageChanged.connect(partial(on_page_changed, cal))

        # Layout
        from_container = QtWidgets.QVBoxLayout()
        from_container.addWidget(header_from)
        from_container.addWidget(cal_from)

        to_container = QtWidgets.QVBoxLayout()
        to_container.addWidget(header_to)
        to_container.addWidget(cal_to)

        h_layout = QtWidgets.QHBoxLayout()
        h_layout.setSpacing(10)
        h_layout.addLayout(left_panel)
        h_layout.addLayout(from_container)
        h_layout.addLayout(to_container)
        main_layout.addLayout(h_layout)
        update_headers()

        def build_range():
            d1 = cal_from.selectedDate().toPyDate()
            d2 = cal_to.selectedDate().toPyDate()
            if d2 < d1:
                d1, d2 = d2, d1
            if format_dates:
                d1 = d1.strftime(format_dates)
                d2 = d2.strftime(format_dates)
            return {"date_from": d1, "date_to": d2}

        cal_from.activated.connect(lambda date: accept_dialog())
        cal_to.activated.connect(lambda date: accept_dialog())

    # ---- КНОПКИ ----
    btn_ok = QtWidgets.QPushButton(btn0_name)
    btn_ok.setEnabled(not disable_btn0)
    btn_cancel = QtWidgets.QPushButton(btn1_name)
    btn_cancel.setEnabled(not disable_btn1)

    font_btn = QtGui.QFont()
    font_btn.setPointSize(12)
    btn_ok.setFont(font_btn)
    btn_cancel.setFont(font_btn)
    btn_ok.setFixedSize(95, 33)
    btn_cancel.setFixedSize(95, 33)
    hbox = QtWidgets.QHBoxLayout()
    hbox.addStretch(1)
    hbox.addWidget(btn_ok)
    hbox.addWidget(btn_cancel)
    main_layout.addLayout(hbox)

    # ---- Функция подтверждения ----
    def accept_dialog():
        nonlocal result_data
        data = build_range()
        if on_confirm and not on_confirm("", data):
            return
        if func_validate:
            rez, validated_data = func_validate(True, data)
            if rez:
                result_data = validated_data
                dialog.done(1)
            else:
                return
        else:
            result_data = data
            dialog.done(1)

    def key_release_event(e: QtGui.QKeyEvent):
        if e.key() == QtCore.Qt.Key_Return:
            accept_dialog()

    dialog.keyReleaseEvent = key_release_event
    btn_ok.clicked.connect(accept_dialog)
    btn_cancel.clicked.connect(lambda: dialog.done(0))

    dialog.adjustSize()
    ret = dialog.exec()

    if ret != 1:
        return False, False
    return True, result_data

def get_dialog_choose_text(parent,
                                msg: str,
                               btn0_name: str = f"{CEMOJ.EmojiMain.СтатусыПроизводства.success.symbol} Ввод",
                               btn1_name: str = f"{CEMOJ.EmojiMain.СтатусыПроизводства.error.symbol} Отмена",
                                func_validate=None,
                                disable_btn0=False,
                                disable_btn1=False,
                                WindowTitle='Ввод текста',
                                style_icon='SP_MessageBoxInformation',
                                start_text: str | None = None,
                                placeholderText: str | None = None,
                                input_mask: str | None = None,
                                not_standart_close=False,
                                info_point_size: int = 12,
                                on_confirm: callable = None,
                                dialog_width: int = 400
                                )->tuple[bool, str]:
    """

    :param parent:
    :param msg:
    :param btn0_name:
    :param btn1_name:
    :param func_validate:
                    def fnc_confirm(text)-> bool:
                        if not ...:
                            return False
                        return True
    :param disable_btn0:
    :param disable_btn1:
    :param WindowTitle:
    :param style_icon:
    :param start_text:
    :param placeholderText:
    :param input_mask:
    :param not_standart_close:
    :param info_point_size:
    :param on_confirm:
    :return:
    """
    BTN_FONT_SIZE = 12
    dialog = QtWidgets.QDialog(parent)
    dialog.setWindowTitle(WindowTitle)
    dialog.setModal(True)
    dialog.setMinimumWidth(dialog_width)

    layout = QtWidgets.QVBoxLayout(dialog)

    label = QtWidgets.QLabel(msg)
    font = label.font()
    font.setPointSize(info_point_size)
    label.setFont(font)
    label.setWordWrap(True)
    layout.addWidget(label)

    line_edit = QtWidgets.QLineEdit()
    font = line_edit.font()
    font.setPointSize(info_point_size)
    line_edit.setFont(font)

    if start_text is not None:
        line_edit.setText(str(start_text))
    if placeholderText is not None:
        line_edit.setPlaceholderText(str(placeholderText))

    if input_mask:
        line_edit.setInputMask(input_mask)

    layout.addWidget(line_edit)
    line_edit.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Fixed)
    font_btn = QtGui.QFont()
    font_btn.setPointSize(BTN_FONT_SIZE)

    hbox = QtWidgets.QHBoxLayout()
    hbox.addStretch(1)

    btn_ok_width = 95
    btn_ok_width_calced = len(btn0_name) * BTN_FONT_SIZE
    if btn_ok_width_calced > btn_ok_width:
        btn_ok_width = btn_ok_width_calced
    btn_cancel_width = 95
    btn_cancel_width_calced = len(btn1_name) * BTN_FONT_SIZE
    if btn_cancel_width_calced > btn_cancel_width:
        btn_cancel_width = btn_cancel_width_calced
    btn_width = max([btn_ok_width, btn_cancel_width])

    btn_ok = QtWidgets.QPushButton(btn0_name)
    btn_ok.setFont(font_btn)
    btn_ok.setEnabled(not disable_btn0)

    btn_cancel = QtWidgets.QPushButton(btn1_name)
    btn_cancel.setFont(font_btn)
    btn_cancel.setEnabled(not disable_btn1)
    btn_ok.setFixedSize(btn_width, 33)
    btn_cancel.setFixedSize(btn_width, 33)
    hbox.addWidget(btn_ok)
    hbox.addWidget(btn_cancel)
    layout.addLayout(hbox)

    def build_data():
        return {"text": line_edit.text(),'rez':True}
    def upd_data(data):
        data["text"] = line_edit.text()
        

    data = build_data()

    def accept_dialog():
        upd_data(data)
        if on_confirm:
            if not on_confirm(data["text"]):
                return
        if func_validate:
            rezult, data_val = func_validate(data["text"])
            data["text"] = data_val
            data["rez"] = rezult
            dialog.done(1)
            return 

        dialog.done(1)

    def keyReleaseEvent(e: QtGui.QKeyEvent):
        if e.key() == QtCore.Qt.Key_Return:
            accept_dialog()

    dialog.keyReleaseEvent = keyReleaseEvent

    btn_ok.clicked.connect(accept_dialog)
    btn_cancel.clicked.connect(lambda: dialog.done(0))

    ret = dialog.exec()
    if ret == 0:
        return False, None
    return data["rez"], data["text"]


def get_dialog_choose_rich_text(parent,
                                msg: str,
                                btn0_name: str = f"{CEMOJ.EmojiMain.СтатусыПроизводства.success.symbol} Ввод",
                                btn1_name: str = f"{CEMOJ.EmojiMain.СтатусыПроизводства.error.symbol} Отмена",
                                func_validate=None,
                                disable_btn0=False,
                                disable_btn1=False,
                                WindowTitle='Ввод текста',
                                style_icon='SP_MessageBoxInformation',
                                start_html: str | None = None,
                                placeholder_text: str | None = None,
                                not_standart_close=False,
                                info_point_size: int = 12,
                                on_confirm: callable = None,
                                editor_config: RichTextEditorConfig | None = None,
                                initial_view: RichTextViewMode | str = RichTextViewMode.EDIT,
                                dialog_min_width: int = 760,
                                dialog_min_height: int = 420,
                                showFullScreen: bool = False,
                                showMaximized: bool = False,
                                auto_maximize_chars: int | None = 900,
                                ):
    """
    Аналог get_dialog_choose_text, но с RichTextEditorWidget вместо QLineEdit.
    Возвращает html вместо plain text.

    :param parent:
    :param msg:
    :param btn0_name:
    :param btn1_name:
    :param func_validate:
                    def fnc_confirm(html, plain_text) -> (bool, html):
                        if not ...:
                            return False, html
                        return True, html
    :param disable_btn0:
    :param disable_btn1:
    :param WindowTitle:
    :param style_icon:
    :param start_html: исходная html-разметка для заполнения редактора
    :param placeholder_text: текст-подсказка (применяется через editor_config,
                    если свой editor_config не передан)
    :param not_standart_close:
    :param info_point_size:
    :param on_confirm: def on_confirm(html) -> bool
    :param editor_config: своя RichTextEditorConfig (тулбар/шрифты/режимы).
                    Если не передана - создаётся базовая на основе placeholder_text.
    :param initial_view: RichTextViewMode для стартового состояния редактора
    :param dialog_min_width:
    :param dialog_min_height:
    :param showFullScreen: открыть диалог сразу в полноэкранном режиме
    :param showMaximized: открыть диалог развёрнутым на весь доступный экран
                    (имеет смысл только если showFullScreen=False)
    :param auto_maximize_chars: если showFullScreen/showMaximized явно не заданы,
                    а длина plain-text из start_html превышает это значение -
                    диалог сам решит открыться в showMaximized=True.
                    None - отключить автоопределение.
    :return: (rez: bool, html: str | None)
    """
    dialog = QtWidgets.QDialog(parent)
    dialog.setWindowTitle(WindowTitle)
    dialog.setModal(True)
    dialog.setMinimumSize(dialog_min_width, dialog_min_height)

    layout = QtWidgets.QVBoxLayout(dialog)

    label = QtWidgets.QLabel(msg)
    font = label.font()
    font.setPointSize(info_point_size)
    label.setFont(font)
    label.setWordWrap(True)
    layout.addWidget(label)

    if editor_config is None:
        editor_config = RichTextEditorConfig(
            initial_view=RichTextViewMode.coerce(initial_view),
            placeholder_text=placeholder_text or "",
        )

    editor = RichTextEditorWidget(
        dialog,
        initial_view=initial_view,
        html=start_html or "",
        config=editor_config,
        expanding=True,
    )


    def _can_close_rejected() -> bool:
        """
        Вернуть True  — закрытие разрешено.
        Вернуть False — закрытие блокируется.
        """

        if not dirty["value"]:
            return True
        if not msgboxgYN(f'Имеются несохраненные изменения.\nВы действительно хотите закрыть окно?',
                             title=f'{CEMOJ.EmojiMain.Эмоции.grinning.symbol} Внимание!'):
            return False
        # ===================== TODO: своя проверка =====================
        # res = QtWidgets.QMessageBox.question(
        #     dialog, "Несохранённые изменения",
        #     "В редакторе есть несохранённые изменения. Закрыть без сохранения?",
        #     QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.No,
        #     QtWidgets.QMessageBox.No,
        # )
        # if res != QtWidgets.QMessageBox.Yes:
        #     return False
        # ===============================================================

        return True  # заглушка



    dirty = {"value": False}

    def _mark_dirty(*_a, **_kw):
        dirty["value"] = True

    # Подписываемся на сигнал изменения текста.
    _sig = getattr(editor, "htmlChanged", None)
    if _sig is not None and hasattr(_sig, "connect"):
        try:
            _sig.connect(_mark_dirty)

        except Exception:
            raise SyntaxError("Не удалось подписаться на сигнал изменения текста")



    layout.addWidget(editor, stretch=1)

    if auto_maximize_chars is not None and not showFullScreen and not showMaximized:
        if len(editor.to_plain_text()) > auto_maximize_chars:
            showMaximized = True

    if initial_view is RichTextViewMode.EDIT:
        hint = QtWidgets.QLabel("Ctrl+Enter — подтвердить")
    else:
        hint = QtWidgets.QLabel("Только просмотр")
    hint_font = hint.font()
    hint_font.setPointSize(max(8, info_point_size - 3))
    hint.setFont(hint_font)
    hint.setStyleSheet("color: rgb(140, 140, 140);")
    layout.addWidget(hint)

    font_btn = QtGui.QFont()
    font_btn.setPointSize(12)

    hbox = QtWidgets.QHBoxLayout()
    hbox.addStretch(1)

    btn_ok = QtWidgets.QPushButton(btn0_name)
    btn_ok.setFont(font_btn)
    btn_ok.setEnabled(not disable_btn0)

    btn_cancel = QtWidgets.QPushButton(btn1_name)
    btn_cancel.setFont(font_btn)
    btn_cancel.setEnabled(not disable_btn1)
    btn_ok.setFixedSize(95, 33)
    btn_cancel.setFixedSize(95, 33)
    hbox.addWidget(btn_ok)
    hbox.addWidget(btn_cancel)
    layout.addLayout(hbox)

    def build_data():
        return {"text": editor.to_html(), "rez": True}

    def upd_data(data):
        data["text"] = editor.to_html()

    data = build_data()

    def accept_dialog():
        upd_data(data)
        if on_confirm:
            if not on_confirm(data["text"]):
                return
        if func_validate:
            rezult, data_val = func_validate(data["text"], editor.to_plain_text())
            data["text"] = data_val
            data["rez"] = rezult
            dialog.done(1)
            return

        dialog.done(1)

    def keyPressEvent(e: QtGui.QKeyEvent):
        if e.key() in (QtCore.Qt.Key_Return, QtCore.Qt.Key_Enter) \
                and e.modifiers() & QtCore.Qt.ControlModifier:
            accept_dialog()
            return
        if e.key() == QtCore.Qt.Key_Escape:
            reject_handler()
            return
        QtWidgets.QDialog.keyPressEvent(dialog, e)

    dialog.keyPressEvent = keyPressEvent


    def closeEvent(e: QtGui.QCloseEvent):
        if not _can_close_rejected():
            e.ignore()
            return
        QtWidgets.QDialog.closeEvent(dialog, e)

    dialog.closeEvent = closeEvent

    show_mode = None
    if showFullScreen:
        show_mode = 'WindowFullScreen'
    elif showMaximized:
        show_mode = 'WindowMaximized'

    def showEvent(e: QtGui.QShowEvent):
        QtWidgets.QDialog.showEvent(dialog, e)
        if show_mode == 'WindowFullScreen':
            QtCore.QTimer.singleShot(0, dialog.showFullScreen)
        elif show_mode == 'WindowMaximized':
            def apply_max():
                # setGeometry() после показа окна задаёт клиентскую область,
                # а рамку/тайтлбар Qt пристраивает СВЕРХУ неё - из-за этого
                # тайтлбар уезжает выше rect.y() (за пределы экрана), и верх
                # выглядит как fullscreen. Поэтому считаем реальные отступы
                # рамки и подгоняем геометрию так, чтобы именно РАМКА (а не
                # клиентская область) совпадала с availableGeometry().
                rect = dialog.screen().availableGeometry()
                frame = dialog.frameGeometry()
                geo = dialog.geometry()
                left_margin = geo.left() - frame.left()
                top_margin = geo.top() - frame.top()
                right_margin = frame.right() - geo.right()
                bottom_margin = frame.bottom() - geo.bottom()
                dialog.setGeometry(
                    rect.x() + left_margin,
                    rect.y() + top_margin,
                    rect.width() - left_margin - right_margin,
                    rect.height() - top_margin - bottom_margin,
                )

            QtCore.QTimer.singleShot(0, lambda: QtCore.QTimer.singleShot(0, apply_max))

    if show_mode:
        dialog.showEvent = showEvent


    def reject_handler():
        if not _can_close_rejected():
            return
        QtWidgets.QDialog.reject(dialog)   # вызываем базовый reject явно

    btn_ok.clicked.connect(accept_dialog)
    btn_cancel.clicked.connect(reject_handler )

    ret = dialog.exec()
    if ret == 0:
        return False, None
    return data["rez"], data["text"]

    #==========================================================


    def reject():
        if not _can_close_rejected():
            return
        QtWidgets.QDialog.reject(dialog)

    dialog.reject = reject



# 26.01.2026
def get_time_dialog_choose(parent,
    msg: str,
    btn0_name: str = "Ввод",
    btn1_name: str = "Отмена",
    func_validate=None,
    disable_btn0: bool = False,
    disable_btn1: bool = False,
    WindowTitle: str = 'Выбор времени',
    style_icon: str = 'SP_MessageBoxInformation',
    start_time=None,
    finish_time=None,
    range_times: bool = False,
    format_time: str | None = None,
    swap_if_inverted: bool = True,
    not_standart_close: bool = False,
    info_point_size: int = 12,
    on_confirm: callable = None):
    """
    Диалог выбора времени (HH:MM) / промежутка времени {'time_from': 'HH:MM', 'time_to': 'HH:MM'}

    Возвращает:
        (False, False)                  | если отмена
        (True, {'time_from': t, 'time_to': t})
        (True, rez)                     | если задан func_validate

    start_time:
        - QtCore.QTime / QtCore.QDateTime
        - datetime
        - str формата: 'HH:MM'
        - int любой объект с hour/minute/(second)
    """
    dialog = QtWidgets.QDialog(parent)
    dialog.setWindowTitle(WindowTitle)
    dialog.setModal(True)

    layout = QtWidgets.QVBoxLayout(dialog)

    label = QtWidgets.QLabel(msg)
    font = label.font()
    font.setPointSize(info_point_size)
    label.setFont(font)
    label.setWordWrap(True)
    layout.addWidget(label)

    def to_qtime(val):
        if val is None:
            return QtCore.QTime.currentTime()
        try:
            if isinstance(val, QtCore.QTime):
                return val
        except Exception:
            pass
        try:
            if isinstance(val, QtCore.QDateTime):
                return val.time()
        except Exception:
            pass
        try:
            if isinstance(val, datetime):
                return QtCore.QTime(val.hour, val.minute, getattr(val, 'second', 0))
        except Exception:
            pass
        try:
            if hasattr(val, 'hour') and hasattr(val, 'minute'):
                sec = int(getattr(val, 'second', 0) or 0)
                return QtCore.QTime(int(val.hour), int(val.minute), sec)
        except Exception:
            pass
        if isinstance(val, str):
            s = val.strip()
            if s:
                try:
                    dt = parser.parse(s)
                    return QtCore.QTime(dt.hour, dt.minute, dt.second)
                except Exception:
                    pass
        return QtCore.QTime.currentTime()

    def _qtime_to_value(t: QtCore.QTime):
        h, m, s = t.hour(), t.minute(), t.second()
        if format_time:
            return datetime(2000, 1, 1, h, m, s).strftime(format_time)
        return datetime(2000, 1, 1, h, m, s).time()

    font = QtGui.QFont()
    font.setPointSize(info_point_size)

    time_from = QtWidgets.QTimeEdit()
    time_from.setDisplayFormat("HH:mm")
    time_from.setFont(font)
    time_from.setTimeRange(QtCore.QTime(0, 0), QtCore.QTime(23, 59))

    time_to = QtWidgets.QTimeEdit()
    time_to.setDisplayFormat("HH:mm")
    time_to.setFont(font)
    time_to.setTimeRange(QtCore.QTime(0, 0), QtCore.QTime(23, 59))

    t0 = to_qtime(start_time)
    t1 = to_qtime(finish_time) if finish_time is not None else t0

    if range_times:
        time_from.setTime(t0)
        time_to.setTime(t1)

        row = QtWidgets.QHBoxLayout()
        row.addWidget(QtWidgets.QLabel("С"))
        row.addWidget(time_from)
        row.addSpacing(10)
        row.addWidget(QtWidgets.QLabel("По"))
        row.addWidget(time_to)
        row.addStretch(1)

        w = QtWidgets.QWidget()
        w.setLayout(row)
        layout.addWidget(w)
    else:
        time_from.setTime(t0)
        layout.addWidget(time_from)

    font_btn = QtGui.QFont()
    font_btn.setPointSize(12)

    hbox = QtWidgets.QHBoxLayout()
    hbox.addStretch(1)

    btn_ok = QtWidgets.QPushButton(btn0_name)
    btn_ok.setFont(font_btn)
    btn_ok.setEnabled(not disable_btn0)

    btn_cancel = QtWidgets.QPushButton(btn1_name)
    btn_cancel.setFont(font_btn)
    btn_cancel.setEnabled(not disable_btn1)

    hbox.addWidget(btn_ok)
    hbox.addWidget(btn_cancel)
    layout.addLayout(hbox)

    def build_range():
        t1 = time_from.time()
        t2 = time_to.time() if range_times else t1

        if range_times and swap_if_inverted and t2 < t1:
            t1, t2 = t2, t1

        return {"time_from": _qtime_to_value(t1), "time_to": _qtime_to_value(t2)}

    def accept_dialog():
        data = build_range()

        if on_confirm:
            if not on_confirm("", data):
                return

        if func_validate:
            rez, data = func_validate(data)
            dialog.done(int(bool(data)))
            return rez, data

        dialog.done(1)

    def keyReleaseEvent(e: QtGui.QKeyEvent):
        if e.key() == QtCore.Qt.Key_Return:
            data = build_range()
            if on_confirm:
                if on_confirm("", data):
                    dialog.done(1)
            else:
                dialog.done(1)

    dialog.keyReleaseEvent = keyReleaseEvent

    btn_ok.clicked.connect(accept_dialog)
    btn_cancel.clicked.connect(lambda: dialog.done(0))

    ret = dialog.exec()

    if ret != 1:
        return False, False
    data = build_range()

    if func_validate:
        rez, data = func_validate(data)
        return True, rez
    return True, data


#++20.05.25
def get_answer_dialog_table(parent, msg:str, dict_or_list, btn0_name:str="Ввод",
             btn1_name:str="Отмена", func_validate=None,
             disable_btn0=False, disable_btn1=False, load_summ=False,
             show_filtr=True, WindowTitle='Выбор варианта',
             style_icon='SP_MessageBoxInformation', func_oform_tbl=None,
             use_first_row_as_header=True, print_hat=True,
             func_btn0=None, selection_from_tbl=False, ExtendedSelection=True, selectRows=False,
             func_oform_filtr=None, load_links=False, conn_func_label_link=None, styleSheet=None, parent_self=None,
             sortingEnabled=False, not_standart_close=False,
             line_edit_default_value: str = '',
             on_confirm: callable = None,
             return_entire: bool = False,
             info_point_size: int = 15,
             save_column_sort_hh: bool = False,
             decorate_dialog: typing.Callable[["Dialog_tbl"], None] = None,
             confirm_enter_in_field_only: bool = False,

    ):
    """
    Поля дополняющие Dialog_tbl
        line_edit_default_value: str    | Стандартное значение в поле line_edit
        on_confirm: callable            | Функция исполняемая при попытке подтвердить значение клавишей <Enter>
        return_entire: bool             | Флаг вернуть все данные из таблицы
    Пример:

    Если on_confirm вернул True диалоговое окно закрывается
    def on_confirm(text, data):
        if text == 'Да' and len(data) > 2:
            return True
        if text == 'Нет':
            msgbox('А может всё-таки да?')
        return False
    text = get_answer_dialog_table(
        window,
        'Введите значение',
        data,
        on_confirm=on_confirm,
        line_edit_default_value='Нет'
    )
    2 Если определена on_validate, то результирующий текст из поля и данные из таблицы
        будут переданы в виде on_validate(text, data_table)
    """
    dialog = Dialog_tbl(
        parent, msg, dict_or_list, btn0_name,
        btn1_name, func_validate ,
        disable_btn0, disable_btn1, load_summ ,
        show_filtr , WindowTitle,
        style_icon, func_oform_tbl,
        use_first_row_as_header, print_hat,
        func_btn0, selection_from_tbl, ExtendedSelection, selectRows,
        func_oform_filtr, load_links, conn_func_label_link, styleSheet, parent_self,
        sortingEnabled, not_standart_close, save_column_sort_hh,
        decorate_dialog=decorate_dialog
    )
    dialog.ui.buttonBox.setHidden(True)
    font = QtGui.QFont()
    font.setPointSize(info_point_size)
    line_edit = QtWidgets.QLineEdit(line_edit_default_value)
    line_edit.setFont(font)
    dialog.ui.horizontalLayout.addWidget(line_edit)
    dialog.ui.horizontalLayout.setStretch(1, 1)
    dialog.ui.lbl_text.setWordWrap(True)

    def on_click_enter(*args):
        text = line_edit.text()
        data = list_from_wtabl_c(dialog.ui.tbl, rez_dict=True)  # 23.06.25
        if not on_confirm or on_confirm(text, data): #24.05.25
            return dialog.accept()

    def keyReleaseEvent(e: QtGui.QKeyEvent):
        if e.key() == QtCore.Qt.Key_Return:
            if on_confirm:
                text = line_edit.text()
                data = list_from_wtabl_c(dialog.ui.tbl, rez_dict=True) # 23.06.25
                if on_confirm(text, data):
                    dialog.accept()
            else:
                dialog.accept()
    button_enter = QtWidgets.QPushButton(btn0_name)
    button_enter.setFont(font)
    button_enter.clicked.connect(on_click_enter)
    if confirm_enter_in_field_only:
        button_enter.setAutoDefault(False)
        line_edit.returnPressed.connect(on_click_enter)
    else:
        dialog.keyReleaseEvent = keyReleaseEvent
    dialog.ui.horizontalLayout.addWidget(button_enter)
    returnValue = dialog.exec()
    if returnValue == 1:
        text = line_edit.text()
        if func_validate != None:
            dict_tbl = list_from_wtabl_c(dialog.ui.tbl, rez_dict=True)# 23.06.25
            rez = func_validate(text, dict_tbl)
            return text, rez
        if ExtendedSelection:
            data_form_tbl = get_list_line_form_tbl(dialog.ui.tbl)
        elif return_entire:
            data_form_tbl = list_from_wtabl_c(dialog.ui.tbl, rez_dict=True)# 23.06.25
        else:
            data_form_tbl = get_dict_line_form_tbl(dialog.ui.tbl)
        return text, data_form_tbl
    return False, False
#--20.05.25

@onerror
def apply_summ_с(tbl, sredn=False):
    rez_jur = list_from_wtabl_c(tbl)
    if not rez_jur:
        return 
    rez_summ = ['' for _ in rez_jur[0]]
    rez_sr = ['' for _ in rez_jur[0]]
    if len(rez_jur) > 1:
        for i in range(len(rez_jur[0])):
            summ = 0
            count = 0
            for j in range(len(rez_jur) - 1):
                if rez_jur[j][i] == '':
                    rez_jur[j][i] = 0
                if F.is_numeric(rez_jur[j][i]):
                    if tbl.isRowHidden(j) == False:
                        summ += F.valm(rez_jur[j][i])
                        count += 1
            if summ != 0:
                tbl.item(tbl.rowCount() - 1, i).setText(str(round(summ, 3)))
                if sredn:
                    try:
                        tbl.item(tbl.rowCount() - 2, i).setText(str(round(summ / (count - 1), 3)))
                    except:
                        print(f'Ошибка apply_c')
                        pass
            else:
                if sredn:
                    tbl.item(tbl.rowCount() - 2, i).setText('=AVERAGE=')

                tbl.item(tbl.rowCount() - 1, i).setText('=SUMM=')
    if sredn:
        tbl.setRowHidden(tbl.rowCount() - 2, False)
    tbl.setRowHidden(tbl.rowCount() - 1, False)

@onerror
def apply_filtr_c(self, tblf, tbl,save_data=True,get_dict_by_fild:None|str=None)->dict:
    def apply_filtr_logic(self, tblf, tbl,save_data=True,get_dict_by_fild:None|str=None)->dict:
        dict_get_dict_by_fild = dict()
        nf_fild =None
        if get_dict_by_fild:
            nf_fild = num_col_by_name_c(tblf,get_dict_by_fild)
        with QSignalBlocker(tbl):
            def easy_filtr(filtr_word, val_word):
                if tbl.item(i, j) == None:
                    return True

                if len(filtr_word) == 2 and filtr_word == '!*':  # ПУСТО
                    if val_word == '' or val_word.lower() == 'none' or val_word == '0':
                        pass
                    else:
                        return False

                else:
                    if len(filtr_word) == 1 and filtr_word == '*':
                        if val_word == '' or val_word.lower() == 'none' or val_word == '0':
                            return False

                    else:
                        try:
                            len(filtr[0][j]) > 1 and filtr_word[0] == '='
                        except:
                            pass
                        if len(filtr[0][j]) > 1 and filtr_word[0] == '=':
                            filtr_word = filtr_word[1:]
                            if filtr_word.lower() != val_word:
                                return False

                        else:
                            if '&' in filtr_word: #24.12.25
                                spis = filtr_word.split('&')
                                return all(easy_filtr(usl, val_word) for usl in spis)
                            if '|' in filtr_word:
                                spis = filtr_word.split('|')
                                return any(easy_filtr(usl, val_word) for usl in spis)
                            if len(filtr[0][j]) > 1 and filtr_word[0] == '!':
                                if len(filtr[0][j]) > 2 and filtr_word[1] == '=':
                                    filtr_word = filtr_word[2:]
                                    if filtr_word.lower() == val_word:
                                        return False

                                else:
                                    filtr_word = filtr_word[1:]
                                    if filtr_word.lower() in val_word:
                                        return False

                            else:
                                if '|' in filtr_word:
                                    spis = filtr_word.split('|')
                                    for usl in spis:

                                        if usl in val_word:
                                            return True
                                    return False
                                else:
                                    if '&' in filtr_word:
                                        spis = filtr_word.split('&')
                                        for usl in spis:
                                            if usl not in val_word:
                                                return False

                                    else:
                                        if filtr_word.lower() not in val_word:
                                            return False
                return True

                # ====================================================
            KEYWORD_DATE_COMPARE = 'dt:'
            SET_SIGNS_FOR_DATE_COMPARE = {'>','<','=','&'}
            SIGNS_FOR_NUMERIC_COMPARE = ('>','<','<=','>=')
            list_date_masks=["%Y-%m-%d %H:%M:%S",
                             "%Y-%m-%d",
                             "%d.%m.%Y",
                             "%d.%m.%Y %H:%M:%S",
                             "%y-%m-%d %H:%M:%S",
                             "%y-%m-%d",
                             "%Y-%m-%dT%H:%M:%S",
                             ]
            dinamyc_keys = ('now','сегодня')
            struck_save = dict()
            filtr = list_from_wtabl_c(tblf)
            if not filtr or not filtr[0]:
                return
            for j in range(len(filtr[0])):
                filtr_word = filtr[0][j].strip()
                fl_date_compare = False
                if filtr_word == '':
                    continue
                if filtr_word != '' and filtr_word[0] in SET_SIGNS_FOR_DATE_COMPARE:
                    fl_date_compare = True
                    filtr_word_for_date = copy.copy(filtr_word)
                    clear_filtr_word = copy.copy(filtr_word)
                    for sign in SET_SIGNS_FOR_DATE_COMPARE:
                        clear_filtr_word = clear_filtr_word.replace(sign, ' ')
                    set_dates = set(clear_filtr_word.split())
                    if '' in set_dates:
                        set_dates.pop('')
                    for date in set_dates:
                        fl_date = False
                        for d_key in dinamyc_keys:
                            if date.lower().startswith(f"{d_key}(") and date.endswith((")")):
                                old_date = copy.copy(date)
                                date_pref = F.now("%Y-%m-%d")
                                add_days = 0
                                add_days_str = date.split(')')[0].split('(')[-1]
                                if F.is_numeric(add_days_str):
                                    add_days = int(add_days_str)
                                if add_days:
                                    date_o = F.add_days(F.now(''), timedelta(days=add_days))
                                    date_pref = F.datetostr(date_o, "%Y-%m-%d")
                                date = date_pref
                                filtr_word_for_date = filtr_word_for_date.replace(old_date,date)
                                break
                        for mask in list_date_masks:
                            if F.is_date(date, mask):
                                filtr_word_for_date = filtr_word_for_date.replace(date, f'F.strtodate("{date}","{mask}")',1)
                                fl_date = True
                                break
                        if not fl_date:
                            fl_date_compare = False
                            break
                    if fl_date_compare:
                        filtr[0][j] = KEYWORD_DATE_COMPARE + filtr_word_for_date

            for i in range(tbl.rowCount()):  # по строкам
                flag_ost = True
                for j in range(len(filtr[0])):  # по полям фильтра

                    fl_easy_filtr = True

                    filtr_word = filtr[0][j].strip()
                    if filtr_word == '':
                        continue
                    if filtr_word != '':
                        struck_save[tblf.horizontalHeaderItem(j).text()] = filtr[0][j].strip()
                    val_word = ''
                    if tbl.item(i, j) != None:
                        val_word = tbl.item(i, j).text().strip().lower()

                    if len(filtr_word) > 1 and "'" == filtr_word[0]:#ругулярки
                        filtr_word = filtr_word[1:]
                        flag_ost = re.match(fr'{filtr_word}', fr'{val_word}')
                        if flag_ost == None:
                            flag_ost = False
                        fl_easy_filtr = False
                    elif filtr_word.startswith(KEYWORD_DATE_COMPARE):#dt

                        fl_val_date = False
                        for mask in list_date_masks:
                            if F.is_date(val_word, mask):
                                val_date_word = f'F.strtodate("{val_word}","{mask}")'
                                fl_val_date=True
                                break
                        if not fl_val_date:
                            flag_ost = False
                        else:
                            flag_ost = True
                            list_filtr_dates = filtr_word.replace("=","==").replace(KEYWORD_DATE_COMPARE,'').split('&')
                            for filtr_date in list_filtr_dates:
                                if not eval(f'{val_date_word}{filtr_date}'):
                                    flag_ost= False
                                    break
                        fl_easy_filtr = False

                    elif filtr_word.startswith(SIGNS_FOR_NUMERIC_COMPARE):#NUMERIC
                        clear_filtr_word_str = copy.copy(filtr_word)
                        for sign in SIGNS_FOR_NUMERIC_COMPARE:
                            if filtr_word.startswith(sign):
                                clear_filtr_word_str = clear_filtr_word_str.replace(sign,'').strip()

                                if F.is_numeric(clear_filtr_word_str) and F.is_numeric(val_word):
                                    clear_filtr_word = F.valm(clear_filtr_word_str)
                                    clear_val_word = F.valm(val_word)

                                    fl_easy_filtr = False
                                    if not eval(f'{clear_val_word}{sign}{clear_filtr_word}'):
                                        flag_ost = False
                                        break

                    else:
                        pass

                    if fl_easy_filtr:
                        filtr_word = filtr_word.lower()
                        flag_ost = easy_filtr(filtr_word, val_word)#текстовый

                    if flag_ost == False:
                        break
                if flag_ost:
                    if get_dict_by_fild:
                        dict_get_dict_by_fild[tbl.item(i,nf_fild).text()] = True
                    else:
                        tbl.showRow(i)
                else:
                    if get_dict_by_fild:
                        dict_get_dict_by_fild[tbl.item(i,nf_fild).text()] = False
                    else:
                        tbl.hideRow(i)


        def _save_tmp_stukt(data,name):
            puth_name = qt_tmp_dir() + os.sep + name + '.pickle'
            F.save_file_pickle(puth_name, data)
        if save_data: # saved_filter_
            put_value_in_filtr(struck_save, tblf, tbl)
            # _save_tmp_stukt(struck_save, "saved_filter_" + tblf.objectName())
        return dict_get_dict_by_fild

    with table_updating(tbl,False):
         dict_rez = apply_filtr_logic(self, tblf, tbl, save_data, get_dict_by_fild)
    sync_vheader_width(tblf,tbl)
    with QSignalBlocker(tblf.horizontalHeader()):
        _take_clmn_width_into_filtr(tblf, tbl)
    return dict_rez 

def save_scroll(self,tbl:QtWidgets.QTableWidget):
    if not hasattr(self,'_scroll_dict'):
        self._scroll_dict = dict()
    if tbl not in self._scroll_dict:
        self._scroll_dict[tbl] = dict()
    self._scroll_dict[tbl]['v_pos'] = tbl.verticalScrollBar().value()
    self._scroll_dict[tbl]['h_pos'] = tbl.horizontalScrollBar().value()

def load_scoll(self,tbl:QtWidgets,v_pos=True,h_pos=True):
    if not v_pos and not h_pos:
        return 
    if not hasattr(self, '_scroll_dict'):
        return
    if tbl not in self._scroll_dict:
        return
    QtWidgets.QApplication.processEvents()
    if v_pos:
        v = self._scroll_dict[tbl]['v_pos']
        tbl.verticalScrollBar().setValue(v)
    if h_pos:
        h = self._scroll_dict[tbl]['h_pos']
        tbl.horizontalScrollBar().setValue(h)
    

@onerror
def fill_summ_tbl(self, tbls:QtWidgets.QTableWidget, tbl:QtWidgets.QTableWidget,
                  set_name_calc:(set|None) = None, hidden_scroll:bool = True,
                  calc_hidden_rows:bool= False,round_summ_digit:int = 2, average:bool=False):
    with QSignalBlocker(tbls):
        clear_tbl(tbls)
        if set_name_calc == None:
            set_name_calc = set()
            for i in range(tbl.columnCount()):
                if tbl.horizontalHeaderItem(i) != None:
                    set_name_calc.add(tbl.horizontalHeaderItem(i).text())
                else:
                    set_name_calc.add(str(i))

        base_dict_fields = dict()
        for i in range(tbl.columnCount()):
            summ_val = ''
            name = str(i)
            if tbl.horizontalHeaderItem(i) != None:
                name = tbl.horizontalHeaderItem(i).text()
            if name in set_name_calc:
                summ_val = 0
                val = 0
                for j in range(tbl.rowCount()):
                    if not calc_hidden_rows:
                        if tbl.isRowHidden(j):
                            continue
                    if tbl.item(j, i) != None and F.is_numeric(tbl.item(j, i).text()):
                        val = F.valm(tbl.item(j, i).text())
                        summ_val += val
                summ_val = str(round(summ_val, round_summ_digit))
            if tbl.horizontalHeaderItem(i) != None:
                base_dict_fields[tbl.horizontalHeaderItem(i).text()] = summ_val
            else:
                base_dict_fields[str(i)] = summ_val

        rez_data = [base_dict_fields]
        if average:
            count_row = 0
            for j in range(tbl.rowCount()):
                if not calc_hidden_rows:
                    if tbl.isHidden():
                        continue
                    count_row += 1
            base_dict_fields_aver = copy.deepcopy(base_dict_fields)
            for i in range(tbl.columnCount()):
                name = str(i)
                if tbl.horizontalHeaderItem(i) != None:
                    name = tbl.horizontalHeaderItem(i).text()
                if name in set_name_calc:
                    base_dict_fields_aver[name] = str(
                        round(F.valm(base_dict_fields_aver[name]) / count_row, round_summ_digit))
            rez_data.append(base_dict_fields_aver)

        fill_wtabl(rez_data, tbls, height_row=24)
        tbls.setVerticalHeaderLabels(['Сумма'])
        tbls.setToolTip(
            "СУММА")
        count_rows = 1
        if average:
            tbls.setVerticalHeaderLabels(['Сумма', 'Средн.'])
            tbls.setToolTip(
                "СУММА/СРЕДНЕЕ")
            tbls.setFixedHeight(
                round(tbl.rowHeight(0) * tbls.rowCount() + tbls.rowCount()))
            count_rows=2
        _load_tbl(tbl, tbls, hidden_scroll,count_rows)


@onerror
def fill_filtr_c(self, tblf:QtWidgets.QTableWidget, tbl:QtWidgets.QTableWidget, spis_znach:list|dict='', hidden_scroll=False,
                 USER_CONFIG_reset_tbl_filtrs_forsed_off = False,combo_dict:dict|None = None,
                 check_box_dict:dict|None = None,show_header:bool=True,save_data:bool=False):
    with QSignalBlocker(tblf):
        col_count = tbl.columnCount()

        hat_c = {
            tbl.horizontalHeaderItem(col).text() : ""
            for col in range(col_count)
        }
        if len(hat_c) != col_count:
            print('ERROR: fill_filtr_c Текстовые заголовки не уникальны')
            return

        dict_user_role = dict()

        for j in range(tbl.columnCount()):
            user_role_data = tbl.horizontalHeaderItem(j).data(QtCore.Qt.UserRole)
            if user_role_data:
                dict_user_role[user_role_data] =  tbl.horizontalHeaderItem(j).text()


        fl_auto_apply_filtr = False

        # --- если переданы значения ---
        if spis_znach and len(spis_znach) > 0:

            hat_len = len(hat_c)

            if isinstance(spis_znach, list):
                first_row = spis_znach[0]

                if len(first_row) != hat_len:
                    print('fill_filtr_c не совпадение длин')
                    return

                for key, value in zip(hat_c.keys(), first_row):
                    hat_c[key] = value

            elif isinstance(spis_znach, dict):
                for key in spis_znach.keys():
                    if key in hat_c:
                        hat_c[key] = spis_znach[key]
                    else:
                        if key in dict_user_role:
                            hat_c[dict_user_role[key]] = spis_znach[key]


        # --- если значения НЕ переданы ---
        if  spis_znach == '':
            if (
                    'USER_CONFIG' in self.__dict__
                    and self.USER_CONFIG.reset_tbl_filtrs['Значение'] == '0'
                    and not USER_CONFIG_reset_tbl_filtrs_forsed_off
            ):
                hat_c = get_spis_znach_for_filtr(self, tblf, tbl)
            else:
                for j in range(tblf.columnCount()):
                    item = tblf.item(0, j)
                    if item:
                        item.setText('')

            fl_auto_apply_filtr = True

        ed = set(range(len(hat_c)))
        combobox_columns = {}


        fill_wtabl(
            [hat_c],
            tblf,
            set_editeble_col_nomera=ed,
            auto_type=False
        )

        for j in range(tbl.columnCount()):
            user_role_data = tbl.horizontalHeaderItem(j).data(QtCore.Qt.UserRole)
            if user_role_data:
                tblf.horizontalHeaderItem(j).setData(QtCore.Qt.UserRole, user_role_data)


        ConnectFilterKeyEvents(self, tbl, tblf)


        def fnc_check_box_select(lbl:InteractiveLabelInstance,row:int,clmn:int,add_data:dict):
            list_data: list[str] = add_data['list_data']
            list_text: list[str] = add_data['list_text']
            list_count: list[str] = add_data['list_count']
            col_index: int = add_data['col_index']
            tbl_data = []
            for i, _ in enumerate(list_text):
                tbl_data.append({"Выбор":"",'Количество':list_count[i],'Значение':_,'_data':list_data[i]})
            def fnc_select_rows(btn, dialog, tbl_select):
                result_list = []
                if dialog.is_btn_yes_role(btn):
                    t = TableContext(tbl_select)
                    fl_all = True
                    for row in t.rows():
                        chk:QtWidgets.QCheckBox = row.widget('Выбор')
                        if chk.isChecked():
                            result_list.append(row.value('_data'))
                        else:
                            fl_all = False
                    if fl_all:
                        result = ''
                    else:
                        if result_list:
                            result =  '|'.join([str(_) for _ in result_list])
                        else:
                            result = ''
                    tblf.item(0, col_index).setText(result)
                    lbl.set_text(result)
                    apply_filtr_c(self, tblf, tbl, save_data)
                    dialog.accept()
                else:
                    dialog.reject()

            def fnc_select_all(t:TableContext,*args):

                for row in t.rows():
                    chk: QtWidgets.QCheckBox = row.widget('Выбор')
                    chk.setChecked(True)

            def fnc_revers_all(t:TableContext,*args):

                for row in t.rows():
                    chk: QtWidgets.QCheckBox = row.widget('Выбор')
                    chk.setChecked(not chk.isChecked())

            def fnc_select_only(t:TableContext,i: int, *args):

                row_o = t.get_row(i)
                for row in t.rows():
                    chk: QtWidgets.QCheckBox = row.widget('Выбор')
                    chk.setChecked(False)
                row_o.widget("Выбор").setChecked(True)

            def func_oform_tbl(tbl_select):
                def fnc_context( t: TableContext, row: int, col: int,
                                menu_builder: ContextMenuBuilder,*args):


                    # menu_builder.add_submenu(f"{emoji.symbol} График")
                    menu_builder.add_menu(f'{CEMOJ.EmojiMain.СтатусыПроизводства.success_tin.symbol}\tТолько',
                                          partial(fnc_select_only, t, row))

                    menu_builder.add_menu(f'{CEMOJ.EmojiMain.ДокументыДанные.revers.symbol}\tРеверс', partial(fnc_revers_all,t))
                    menu_builder.add_menu(f'{CEMOJ.EmojiMain.СтатусыПроизводства.success_tin.symbol * 2}\tВыбрать все',
                                          partial(fnc_select_all,t))

                t = TableContext(tbl_select)
                list_selected_data =[]
                if tblf.item(0,col_index).text():
                    list_selected_data = tblf.item(0,col_index).text().split('|')
                for row in t.rows():
                    val = row.value('_data') in list_selected_data or not list_selected_data
                    add_check_box(t.tbl,row.i,row.nf['Выбор'],val=val)
                t.hide('_data')
                t.add_column_events('Выбор',on_context_menu=fnc_context)
                t.add_column_events('Количество',on_context_menu=fnc_context)
                t.add_column_events('Значение',on_context_menu=fnc_context)

            def fnc_currentItemChanged(tbl:QtWidgets.QTableWidget):
                tbl.setProperty('_counter_for_doubleclick','0')

            def fnc_dbl_clck(tbl:QtWidgets.QTableWidget):
                t: TableContext = TableContext(tbl)
                i = tbl.currentRow()

                cnter = int(tbl.property('_counter_for_doubleclick'))
                if cnter == 0:
                    fnc_select_only(t,i)
                    cnter += 1
                    tbl.setProperty('_counter_for_doubleclick', str(cnter))
                    return
                if cnter == 1:
                    fnc_select_all(t)
                    cnter += 1
                    tbl.setProperty('_counter_for_doubleclick', str(cnter))
                    return
                if cnter == 2:
                    fnc_revers_all(t)
                    cnter = 0
                    tbl.setProperty('_counter_for_doubleclick', str(cnter))
                    return

            selected_vals = msgboxg_get_table(self,'Выбор фильтра',tbl_data,'✔️ Применить',print_hat=True,
                                              styleSheet=MES_CSS,
                                              not_standart_close=True,func_btn0=fnc_select_rows,
                                              func_oform_tbl=func_oform_tbl,
                                              fnc_dbl_clck=fnc_dbl_clck,
                                              fnc_currentItemChanged=fnc_currentItemChanged)

        def fnc_combo_select(app_self, text:str,row:int,column:int):
            tblf.item(row,column).setText(text)
            apply_filtr_c(app_self,tblf,tbl,save_data)

        if check_box_dict is not None:

            for col_name, list_text in check_box_dict.items():
                dict_count = dict()
                col_index = num_col_by_name_c(tblf,col_name)
                if col_index is None:
                    continue
                if list_text is None :
                    set_tmp = set()
                    t = TableContext(tbl)
                    for row in t.rows():
                        value =row.value(col_name)
                        set_tmp.add(value)
                        if value not in dict_count:
                            dict_count[value]=0
                        dict_count[value]+=1
                    list_text = sorted(list(set_tmp))
                    list_data = []
                    for _ in list_text:
                        val = _
                        if _ == '':
                            val = '!*'
                        list_data.append(val)
                else:
                    if isinstance(list_text[0],dict):
                        list_data = [_['data'] for _ in list_text]
                        list_text = [_['text'] for _ in list_text]
                    dict_count = {_:'' for _ in list_text}


                widget = add_interactive_label(tblf, row=0, column=col_index,
                                                   text=tblf.item(0,col_index).text(),
                                               mark_not_changed_item=False,
                                               grab_style_from_cell=True,
                                               autoupdate_column_size=False)
                btn = widget.add_button(
                    txt_button=CEMOJ.ДокументыДанные.select_from_list.symbol,
                    on_clicked=fnc_check_box_select,
                    cell_val={'list_data':list_data, 'list_text':list_text, 'col_index':col_index ,
                              'list_count':[str(dict_count[_]) for _ in list_text]},
                    tooltip='Выбор из списка'
                )

        if combo_dict is not None:
            for col_name, list_text in combo_dict.items():
                col_index = num_col_by_name_c(tblf,col_name)
                if col_index is None:
                    continue
                if list_text is None:
                    set_tmp = set()
                    t = TableContext(tbl)
                    for row in t.rows():
                        val = row.value(col_name)
                        set_tmp.add(val)
                    list_text = sorted(list(set_tmp))
                    list_text.insert(0,'Сброс')
                list_data = []
                for _ in list_text:
                    
                    if _ == '':
                        val = '!*'
                    elif _ == 'Сброс':
                        val = ''
                    else:
                        val = f'={_}'
                    list_data.append(val)
                combo =add_combobox(self,tblf,0,col_index, list_data=list_data, first_void=False,
                             conn_func= fnc_combo_select,list = list_text,return_data=True)
                current_val = tblf.item(0,col_index).text().replace('=','')
                combo.blockSignals(True)
                combo.setCurrentText(current_val)
                combo.blockSignals(False)


        key_shortcut_msg = (
            f'\n{"-" * 26}\n'
            '↑(Стрелка вверх) ↓(Стрелка вниз) — Вернуть прдыдущий фильтр\n'
            'Комбинация Shift + Delete — Отчистить фильтр'
        )

        tblf.setToolTip(
            FILTR_TOOLTIP
            + key_shortcut_msg
        )



        tblf.horizontalHeader().setVisible(show_header)

        with QSignalBlocker(tblf.horizontalHeader()):
            tblf.setStyleSheet(tbl.styleSheet())
            with QSignalBlocker(tbl.horizontalHeader()):
                _load_tbl(tbl, tblf, hidden_scroll, editable=True)
            sorter = getattr(tbl, '_priority_table_sort', None)
            if sorter is not None and sorter.enabled:
                sorter._update_header_arrows()

    if fl_auto_apply_filtr:
        apply_filtr_c(self,tblf,tbl)


def sync_vheader_width(tblf, tbl):
    def apply_scroll(tbl, tblf):
        is_visible = tbl.verticalScrollBar().isVisible()
        tblf.verticalScrollBar().setVisible(is_visible)
        
    def _force_via_real_resize():
        sz = tblf.size()
        tblf.resize(sz.width() + 1, sz.height())
        tblf.resize(sz)

    def _apply():
        tblf.verticalHeader().setMinimumWidth(tbl.verticalHeader().width())
        tblf.verticalHeader().setMaximumWidth(tbl.verticalHeader().width())
        apply_scroll(tbl, tblf)
        QtCore.QTimer.singleShot(0, _force_via_real_resize)

    QtCore.QTimer.singleShot(0, _apply)
    tblf.setVerticalHeaderLabels([''])

class ConnectFilterKeyEvents:
    FILTER_TABLE_EVENTS_INITIALIZED_PROPERTY = 'FILTER_TABLE_EVENTS_INITIALIZED'
    TABLE_RELATION_PROPERTY = 'TABLE_RELATION_MARK'

    def __init__(self, window, tbl: QtWidgets.QTableWidget, tblf: QtWidgets.QTableWidget):
        self.window = window
        self.tbl: QtWidgets.QTableWidget = tbl
        self.tblf: QtWidgets.QTableWidget = tblf
        init_property = tblf.property(self.FILTER_TABLE_EVENTS_INITIALIZED_PROPERTY)
        if not init_property:
            tblf.keyReleaseEvent = self.keyReleaseEvent #17.07.25
            tblf.setProperty(self.FILTER_TABLE_EVENTS_INITIALIZED_PROPERTY, True)
            tbl.setProperty(self.TABLE_RELATION_PROPERTY, tblf.objectName())
        if FillHorizontalHeaderSort.is_mutable(tbl):
            # Проверяем нет ли уже установленного экземпляра для этой пары
            existing = getattr(tbl, '_fill_hhs_instance', None)
            if existing is None or getattr(existing, 'filter_tbl', None) is not tblf:
                instance = FillHorizontalHeaderSort(table=tbl, filter_tbl=tblf)
                tbl._fill_hhs_instance = instance

    def apply_filter_state(self, new_state):
        self.tblf.clearSelection()
        cols = []
        if self.tblf.rowCount() == 1:
            for col in range(self.tblf.columnCount()):
                current_head = self.tblf.horizontalHeaderItem(col).text()
                new_value = str(new_state[current_head])
                self.tblf.item(0, col).setText(new_value)
                new_value.strip() and cols.append(col)
        migat_headers(self.window, self.tblf, cols, 255, 124, 115, count=1)

    def keyReleaseEvent(self, event):
        key = event.key()
        if key in (Qt.Key_Return, Qt.Key_Enter):
            apply_filtr_c(self.window, self.tblf, self.tbl)
            return

        if key in (Qt.Key_Up, Qt.Key_Down):
            new_state = change_filter_state(event.key(), self.tblf, self.tbl)
            self.apply_filter_state(new_state)
        if key == Qt.Key_Delete and event.modifiers() == (QtCore.Qt.ShiftModifier):
            for j in range(self.tblf.columnCount()):
                self.tblf.item(0, j).setText('')
            apply_filtr_c(self.window, self.tblf, self.tbl)
            return
        if hasattr(self.window, 'keyReleaseEvent'):
            return self.window.keyReleaseEvent(event)
        print(f'[ConnectFilterKeyEvents] Окно {self.window} не содержит метода keyReleaseEvent '
            f'чтобы делегировать эвент родительскому окну')

    @classmethod
    def get_filter_object_by_main_table(cls, table: QTableWidget):
        filter_table_name = table.property(cls.TABLE_RELATION_PROPERTY)
        active_window = QApplication.activeWindow()
        if not filter_table_name or not active_window:
            return
        return active_window.findChild(QtWidgets.QTableWidget, filter_table_name)

def qt_tmp_dir(end_sep:bool=False):
    ima_module = F.name_of_executable_file_c().split('.')[0]
    if F.existence_file_c(os.sep.join([F.put_po_umolch() ,'mes_tmp'])) == False:
        F.create_dir_c(os.sep.join([F.put_po_umolch() ,'mes_tmp']))
    if F.existence_file_c(os.sep.join([F.put_po_umolch() ,'mes_tmp' , ima_module])) == False:
        F.create_dir_c(os.sep.join([F.put_po_umolch() ,'mes_tmp' , ima_module]))

    sep = os.sep if end_sep else ""
    return os.sep.join([F.put_po_umolch() ,'mes_tmp' , ima_module]) + sep

StackState = namedtuple('StackState', 'data,current_num')

class FilterStack:
    def __init__(self, name_tbl_filtr: str, headers: list[str]):
        self.headers = headers
        self.name_tbl_filtr = name_tbl_filtr
        self.stack_data = []
        self.current_num = 0
        self.load_stack_sturct()

    def add_stack_element(self, new_elem: dict):
        last_row = self._unprepared_current_row()
        if new_elem != last_row:
            self.stack_data = [new_elem, *self.stack_data[self.current_num:10]]
            self.current_num = 0
            self._save_tmp_stukt()

    @classmethod
    def _load_tmp_stukt(cls, name_tbl_filtr, default_val=None):
        puth_name = qt_tmp_dir() + os.sep + name_tbl_filtr + '.pickle'
        if F.existence_file_c(puth_name) == True and os.path.getsize(puth_name) > 0:
            val = F.load_file_pickle(puth_name)
            return val
        return default_val

    def _save_tmp_stukt(self):
        puth_name = qt_tmp_dir() + os.sep + self.name_tbl_filtr + '.pickle'
        F.save_file_pickle(puth_name, StackState(data=self.stack_data, current_num=self.current_num))

    @property
    def template(self):
        return dict.fromkeys(self.headers, '')

    def load_stack_sturct(self):
        dumped_filters: StackState = self._load_tmp_stukt(self.name_tbl_filtr)
        if isinstance(dumped_filters, StackState):
            self.stack_data = dumped_filters.data
            self.current_num = dumped_filters.current_num

    def _unprepared_current_row(self):
        length_stack = len(self.stack_data)
        if length_stack <= self.current_num or self.current_num < 0:
            return self.template
        return self.stack_data[self.current_num]

    @property
    def current(self):
        filter_row = self._unprepared_current_row()
        prepared_row = self.template
        for head in self.headers:
            if head in filter_row:
                prepared_row[head] = filter_row[head]
        return prepared_row

    def _change_stack_level(self, operator_sub_add):
        new_state = operator_sub_add(self.current_num, 1)
        if len(self.stack_data) == 0:
            return self.template
        if new_state < len(self.stack_data) and new_state >= 0:
            self.current_num = new_state
            self._save_tmp_stukt()
            return self.current
        return self.current

    def up(self):
        return self._change_stack_level(operator.add)

    def down(self):
        return self._change_stack_level(operator.sub)


def _path_filter_cache(tblf:QtWidgets.QTableWidget,table_headers:QtWidgets.QTableWidget|None = None)->str:
    if table_headers:
        headers_hash = F.hash_data({'headers': get_headers(table_headers)})
    else:
        headers_hash = F.hash_data({'headers': get_headers(tblf)})
    name_tbl_filtr = '_'.join(['saved_filter', tblf.objectName(), headers_hash])
    return name_tbl_filtr

def change_filter_state(key: QtGui.QKeyEvent, tblf: QtWidgets.QTableWidget, tbl: QtWidgets.QTableWidget = None):
    name_tbl_filtr = _path_filter_cache(tblf,tbl)
    if tbl is None:
        tbl = tblf
    headers = [tbl.horizontalHeaderItem(i).text() for i in range(tbl.columnCount())]
    stack_instance = FilterStack(name_tbl_filtr, headers)
    if key == Qt.Key_Up:
        return stack_instance.up()
    if key == Qt.Key_Down:
        return stack_instance.down()


@onerror
def get_spis_znach_for_filtr(self,tblf:QtWidgets.QTableWidget,tbl:QtWidgets.QTableWidget=None, stack_num: int = None):
    name_tbl_filtr = _path_filter_cache(tblf,tbl)
    if tbl is None:
        tbl = tblf
    headers = [
        item.text()
        for i in range(tbl.columnCount())
        if (item := tbl.horizontalHeaderItem(i))
    ]
    stack_instance = FilterStack(name_tbl_filtr, headers)
    return stack_instance.current


@onerror
def put_value_in_filtr(new_elem, tblf:QtWidgets.QTableWidget,tbl:QtWidgets.QTableWidget=None):
    name_tbl_filtr = _path_filter_cache(tblf,tbl)
    headers = [tbl.horizontalHeaderItem(i).text() for i in range(tbl.columnCount())]
    stack_instance = FilterStack(name_tbl_filtr, headers)
    stack_instance.add_stack_element(new_elem)


@onerror
def save_fig_as(self, fig:go.Figure,  *args):
    dir = F.dir_workdesc_c()
    pathf = f_dialog_save(self,'Сохранить график как...',dir, '*.html')
    if pathf == '.':
        return
    html = _generate_html(fig)
    with open(pathf, 'w', encoding='utf-8') as f:
        f.write(html)
    msgbox('График сохранен',time_life=0.5,app_self=self)
    

def _generate_html(fig:go.Figure):
    html_plot = fig.to_html(
        full_html=False,
        include_plotlyjs='cdn',

        config={'responsive': True}
    )

    html = f"""<!DOCTYPE html>
       <html lang="ru">
       <head>
       <meta charset="utf-8">
       <style>
       html, body {{
           margin: 0;
           padding: 0;
           width: 100%;
           height: 100%;
           overflow: hidden;
       }}

       #plot {{
           width: 100%;
           height: 100%;
       }}
       </style>
       </head>
       <body>
       <div id="plot">
       {html_plot}
       </div>

       <script>
       function resizePlot() {{
           const plot = document.querySelector('.js-plotly-plot');
           if (!plot) return;

           const h = window.innerHeight;
           plot.style.height = h + 'px';
           Plotly.Plots.resize(plot);
       }}

       window.addEventListener('load', resizePlot);
       window.addEventListener('resize', resizePlot);
       </script>
       </body>
       </html>
       """
    return html

@onerror
def output_gant(self, fig:go.Figure, obj_browser:QtWebEngineWidgets.QWebEngineView, name_f='text', dir=None, *args):
    if dir is None:
        dir = F.sep().join((F.scfg('files_tmp'), 'charts'))

    html = _generate_html(fig)
    putf = F.sep().join((dir, f'{name_f}.html'))
    print(len(html.encode('utf-8')))
    with open(putf, 'w', encoding='utf-8') as f:
        f.write(html)
    safe_name = str(int(F.shtamp_from_date(F.now())))
    safe_pathf = F.sep().join((F.tmp_dir_win(), f'{safe_name}.html'))
    with open(safe_pathf, 'w', encoding='utf-8') as f:
        f.write(html)

    obj_browser.setUrl(
        QtCore.QUrl.fromLocalFile(safe_pathf)
    )

    pass
    #obj_browser.page().javaScriptConsoleMessage = (
    #    lambda level, msg, line, src:
    #    print(f"[JS {level}] {src}:{line} — {msg}")
    #)

@onerror
def load_tab_idx(tab:QtWidgets.QTabWidget,tmp_dir,fnc_upd=None):
    putf = tmp_dir + F.sep() + tab.objectName() + "_current_tab_idx"
    if F.existence_file_c(putf):
        data_idx = F.load_file_pickle(putf)
        with QSignalBlocker(tab):
            tab.setCurrentIndex(data_idx['current_tab_idx'])
            if fnc_upd:
                fnc_upd(data_idx['current_tab_idx'])

@onerror
def on_tab_current_changed(tab:QtWidgets.QTabWidget,tmp_dir):
    if tab.signalsBlocked():
        return
    current_tab_idx = tab.currentIndex()
    putf = tmp_dir + F.sep() + tab.objectName() + "_current_tab_idx"
    F.save_file_pickle(putf,{'current_tab_idx':current_tab_idx})





def set_splitter_item_size(splitter, target_index=-1, target_size=200):
    count = splitter.count()
    if count == 0:
        return

    # нормализуем индекс (поддержка -1, -2 и т.д.)
    if target_index < 0:
        target_index = count + target_index

    if not (0 <= target_index < count):
        return

    # текущие размеры
    sizes = splitter.sizes()
    total = sum(sizes)

    if total == 0:
        # fallback если ещё не отрендерилось
        total = splitter.height() if splitter.orientation() == QtCore.Qt.Vertical else splitter.width()
        sizes = [total // count] * count

    # ограничим target_size, чтобы не сломать всё
    target_size = max(0, min(target_size, total))

    # сколько остаётся другим
    remaining = total - target_size

    # сумма старых размеров остальных
    other_total = total - sizes[target_index]

    new_sizes = []

    for i in range(count):
        if i == target_index:
            new_sizes.append(target_size)
        else:
            if other_total == 0:
                # если остальные были нулевые — делим поровну
                new_sizes.append(remaining // (count - 1))
            else:
                # пропорционально сохраняем распределение
                ratio = sizes[i] / other_total
                new_sizes.append(int(remaining * ratio))

    splitter.setSizes(new_sizes)

@onerror
def load_resize_splitters(self,tmp_dir):
    """
    Qt ещё НЕ построил объект DockArea
    CQT.QtCore.QTimer.singleShot(50, lambda: CQT.load_resize_splitters(self, CMS.tmp_dir()))

    :param self:
    :param tmp_dir:
    :return:
    """
    for ui_name, ui in self.__dict__.items():
        if len(ui_name) < 4 and 'ui' in ui_name:
            for item in ui.__dict__:
                if isinstance(ui.__dict__[item],QtWidgets.QSplitter):
                    splitter = ui.__dict__[item]
                    load_column_widths(self,splitter, tmp_dir)
                if isinstance(ui.__dict__[item], QtWidgets.QDockWidget):
                    dock = ui.__dict__[item]
                    print(dock.objectName(), dock.isFloating(), dock.isVisible())
                    load_dock_size(self, dock, tmp_dir)

@onerror
def load_dock_size(self, dock, tmp_dir):
    obj_name = dock.objectName()
    putf = tmp_dir + F.sep() + obj_name + "_column_widths.pickle"

    if not F.existence_file_c(putf):
        putf = tmp_dir + F.sep() + obj_name + "_column_widths.txt"
        if not F.existence_file_c(putf):
            return
        ratio = F.load_file(putf)
    else:
        ratio = F.load_file_pickle(putf)

    if ratio is None:
        return

    if isinstance(ratio, list):
        ratio = ratio[0]

    ratio = float(ratio)
    ratio = max(0.05, min(ratio, 0.95))
    central = self.centralWidget()
    if central is None:
        return

    orient = dock_resize_orientation(self, dock)

    def _restore():
        if orient == Qt.Horizontal:
            total = dock.width() + central.width()
        else:
            total = dock.height() + central.height()

        size = int(total * ratio)
        self.resizeDocks([dock], [size], orient)

    QtCore.QTimer.singleShot(150, _restore)

def dock_resize_orientation(self, dock):
    area = self.dockWidgetArea(dock)
    if area in (Qt.LeftDockWidgetArea, Qt.RightDockWidgetArea):
        return Qt.Horizontal
    elif area in (Qt.TopDockWidgetArea, Qt.BottomDockWidgetArea):
        return Qt.Vertical
    return Qt.Horizontal  # по умолчанию


def debounce_qt(
        self,
        key: str,
        func,
        timeout_ms: int = 200,
):
    """
    Универсальность — один метод для всех debounce-нужд (сохранение ширин, перезагрузка данных, автосохранение форм).
    Автоматическое создание таймеров — не нужно вручную проверять существование.
    Привязка таймера к self — таймер удалится вместе с объектом.

    self.debounce_qt(
        key='save_table_widths',
        func=lambda: self._save_resized_sections(key),
        timeout_ms=200
    )

    Или:

    self.debounce_qt(
        key=f'reload_filter_{table.objectName()}',
        func=reload_data,
        timeout_ms=500
    )
    """
    if not hasattr(self, '_debounce_timers'):
        self._debounce_timers = {}

    # timer create
    if key not in self._debounce_timers:
        if isinstance(self, QObject):
            timer = QtCore.QTimer(self)
        else:
            timer = QtCore.QTimer()

        timer.setSingleShot(True)

        self._debounce_timers[key] = {
            'timer': timer,
            'func': func,
        }

        timer.timeout.connect(
            lambda k=key: self._debounce_timers[k]['func']()
        )

        # всегда обновляем последнюю функцию
    self._debounce_timers[key]['func'] = func

    timer = self._debounce_timers[key]['timer']

    self._debounce_timers[key]['timer'].start(timeout_ms)


@dataclass
class ResizeTarget:
    widget:    оbject          # сам объект (QTableWidget / QSplitter / QDockWidget)
    obj_name:  str          # objectName — зафиксирован сразу
    type_name: str          # тип — зафиксирован сразу
    key:       str          # уникальный ключ для debounce
    save_path: str          # полный путь к файлу сохранения


def connect_to_resize_treew(self, tree_o:QtWidgets.QTreeWidget,tmp_dir)->ResizeTarget:
    header = tree_o.header()
    target = ResizeTarget(
        widget=tree_o,
        obj_name=tree_o.objectName(),
        type_name='QTreeWidget',
        key=f'QTreeWidget:{tree_o.objectName()}',
        save_path=f'{tmp_dir}{F.sep()}{tree_o.objectName()}_column_widths',
    )
    header.sectionResized.connect(
        lambda idx, old, new, t=target: _on_resize_event(self, t)
    )
    return target


def connect_to_resize_tablew(self, table:QtWidgets.QTableWidget,tmp_dir)->ResizeTarget:

    table.setToolTip('Ctrl+Shift+C - Копировать таблицу\nCtrl+Shift+P - Вывод доп.табличной формы')
    header = table.horizontalHeader()
    obj_name = table.objectName()
    # print(f'[TABLE] Найдена таблица: {obj_name}')

    target = ResizeTarget(
        widget=table,
        obj_name=obj_name,
        type_name='QTableWidget',
        key=f'QTableWidget:{obj_name}',
        save_path=f'{tmp_dir}{F.sep()}{obj_name}_column_widths',
    )

    receivers_before = header.receivers(header.sectionResized)

    def make_handler(self, tgt):
        def handler(*args):
            # print(f'[HANDLER] Вызван с args={args}')
            return _on_resize_event(self, tgt)

        return handler

    # _resize_slots существует только для удержания ссылки.
    slot = make_handler(self, target)

    if not hasattr(self, '_resize_slots'):
        self._resize_slots = []
    self._resize_slots.append(slot)

    header.sectionResized.connect(slot)

    install_sort_guard(table)  # 03.04.2026
    return target

@onerror
def connect_to_resize(self,tmp_dir)->ResizeTarget:

    if getattr(self,'_connected_to_resize',False):
        return
    setattr(self,'_connected_to_resize',True)

    for ui_name, ui in list(self.__dict__.items()):
        if len(ui_name) < 4 and 'ui' in ui_name:
            for name, obj in list(ui.__dict__.items()):
                if isinstance(ui.__dict__[name],QtWidgets.QTableWidget):
                    if 'filtr' in name:
                        continue
                    target = connect_to_resize_tablew(self,obj,tmp_dir)
                    # ── QTreeWidget ────────────────────────────────────────────────
                elif isinstance(obj, QtWidgets.QTreeWidget):
                    target = connect_to_resize_treew(self,obj,tmp_dir)
                    #def make_handler(header):
                    #    return lambda idx, old, new, h=header: on_section_resized_tree(self, tmp_dir,  h, idx, old, new)

                    # ── QSplitter ──────────────────────────────────────────────────
                elif isinstance(obj, QtWidgets.QSplitter):
                    target = ResizeTarget(
                        widget=obj,
                        obj_name=obj.objectName(),
                        type_name='QSplitter',
                        key=f'QSplitter:{obj.objectName()}',
                        save_path=f'{tmp_dir}{F.sep()}{obj.objectName()}_column_widths',
                    )
                    obj.splitterMoved.connect(
                        lambda pos, idx, t=target: _on_resize_event(self, t)
                    )

                    # ── QDockWidget ────────────────────────────────────────────────
                elif isinstance(obj, QtWidgets.QDockWidget):
                    obj.installEventFilter(self)
                    # DockWidget вызывает on_section_resized через eventFilter,
                    # поэтому тоже сохраняем target в реестр
                    target = ResizeTarget(
                        widget=obj,
                        obj_name=obj.objectName(),
                        type_name='QDockWidget',
                        key=f'QDockWidget:{obj.objectName()}',
                        save_path=f'{tmp_dir}{F.sep()}{obj.objectName()}_column_widths',
                    )

                else:
                    continue  # не нужен target — не регистрируем

                # Складываем в реестр (инициализируем при первом обращении)
                if not hasattr(self, '_resize_targets'):
                    self._resize_targets: dict[str, ResizeTarget] = {}
                self._resize_targets[target.key] = target


_ALLOWED_SECTION_RESIZED_TYPES = (
    QtWidgets.QTableWidget,
    QtWidgets.QTreeWidget,
    QtWidgets.QHeaderView,
    QtWidgets.QSplitter,
    QtWidgets.QDockWidget,
)

def set_title_for_resize_event(tbl:QtWidgets.QTableWidget|QtWidgets.QTreeWidget,title_txt=""):
    tbl.setProperty('_column_widths_name',title_txt)
    
    
def _on_resize_event(self, target: ResizeTarget):

    """
    Единая точка сохранения геометрии.
    Весь контекст уже в target — никакого sender() и focus_obj_name().
    """

    def _collect_sizes(self, target: ResizeTarget) -> list:
        """Собирает список размеров в зависимости от типа виджета."""
        widget = target.widget

        if target.type_name == 'QSplitter':
            return widget.sizes()

        if target.type_name == 'QDockWidget':
            area = self.dockWidgetArea(widget)
            if not area:  # виджет откреплён — игнорируем
                return []

            central = self.centralWidget()
            if central is None:
                return []

            if area in (Qt.LeftDockWidgetArea, Qt.RightDockWidgetArea):
                total = widget.width() + central.width()
                return [widget.width() / total if total else 0.0]

            total = widget.height() + central.height()
            return [widget.height() / total if total else 0.0]

        # QTableWidget / QTreeWidget
        return [widget.columnWidth(i) for i in range(widget.columnCount())]
        #{widget.horizontalHeaderItem(i).text(): widget.columnWidth(i) for i in range(widget.columnCount())}
    _MOUSE_LEFT = QtCore.Qt.LeftButton

    # защита от дребезга сигналов в конце секунды
    try:
        if QtCore.QTime.currentTime().msec() > 950:
            return
    except Exception:
        pass
    
    # ── охранные проверки ──────────────────────────────────────────────────
    
    if getattr(self, '_fl_block_all_obj_resize', False):
        return
    # только ручной ресайз мышью
    mouse_buttons = QtWidgets.QApplication.mouseButtons()

    if not (mouse_buttons & _MOUSE_LEFT):
        return

    with block_all_obj_resize(self):
        widget = target.widget
        
        # виджет мог быть удалён — проверяем через sip
        try:
            if sip.isdeleted(widget):
                return
        except Exception:
            pass
        if target.type_name in ('QTableWidget', 'QTreeWidget','QSplitter'):
            cursor_pos = QtGui.QCursor.pos()
            global_rect = QtCore.QRect(
                widget.mapToGlobal(QtCore.QPoint(0, 0)),
                widget.size()
            )
            if not global_rect.contains(cursor_pos):
                return
        
        
        if not isinstance(widget, _ALLOWED_SECTION_RESIZED_TYPES):
            return

        title_str = ''

        # специфичные проверки для таблиц
        if target.type_name in ('QTableWidget', 'QTreeWidget'):
            try:
                if is_table_not_active(widget):
                    return
                if is_table_updating(widget):
                    return
                if is_table_sorting(widget):
                    return

                prop = widget.property('_column_widths_name')
                if prop:
                    title_str = prop
            except RuntimeError:
                return


        # ── сбор размеров ─────────────────────────────────────────────────────
        try:
            spis_width = _collect_sizes(self, target)
        except Exception as e:
            print(f'_on_resize_event: не удалось собрать размеры — {e}')
            return

        if not spis_width:
            return

        # ── дебаунс → сохранение ──────────────────────────────────────────────
        #print(f'{F.now()}  on_section_resized {target.obj_name} Заряжено')

        debounce_qt(
            self,
            target.key,
            partial(save_width_obj, target.save_path,  spis_width, title_str),
            500,
        )
        


@onerror
def on_section_resized_tree(self, header, idx, old, new,*args):
    #print(f"resize: {header.objectName()}  col={idx} {old}->{new}")
    key = f'QDockWidget:{header.objectName()}'
    target = getattr(self, '_resize_targets', {}).get(key)
    if target is not None:
        _on_resize_event(self, target)
    #on_section_resized('', qt_tmp_dir(), header)

def save_width_obj(putf: str, spis_width: list,title_str:str=''):
    try:
        F.delete_file_c(putf + ".pickle")
    except:
        pass
    F.save_file_pickle(putf + title_str + ".pickle", spis_width)

    print(f'{F.now()} on_section_resized записано {putf} {title_str} | {spis_width}')





#
# @onerror
# def on_section_resized_del(self, tmp_dir: str, widget_obj=None, *args):#del
#     if isinstance(self, str):
#         msgbox(f'on_section_resized error: self->str = {self}')
#         return
#
#     def is_objects_blocked_resize(self):
#         if not hasattr(self, "_fl_block_all_obj_resize"):
#             return False
#         return self._fl_block_all_obj_resize
#
#     def allowed_to_post(obj):
#         return isinstance(obj, _ALLOWED_SECTION_RESIZED_TYPES)
#
#     # Если левая кнопка мыши не нажата — это не пользовательский ресайз
#     if not (QtWidgets.QApplication.mouseButtons() & QtCore.Qt.LeftButton):
#         return
#
#     if is_objects_blocked_resize(self):
#         return
#     with block_all_obj_resize(self):
#         try:
#             ms = QtCore.QTime.currentTime().msec()
#             # разрешаем срабатывать только если миллисекунды в первой трети секунды
#             if ms > 950:
#                 return
#         except:
#             pass
#
#         if widget_obj is None:
#             try:
#                 widget_obj = self.sender()
#             except RuntimeError:
#                 return
#         if widget_obj is None:
#             return
#
#         if not allowed_to_post(widget_obj):
#             return
#
#         try:
#             if is_table_not_active(widget_obj):
#                 return
#             if is_table_updating(widget_obj):
#                 return
#             if is_table_sorting(widget_obj):
#                 return
#
#
#         except RuntimeError:  # 03.04.2026
#             return
#
#         if isinstance(widget_obj, QtWidgets.QDockWidget):
#             widget_obj: QtWidgets.QDockWidget
#             if not self.dockWidgetArea(widget_obj):
#                 return
#             obj_name = widget_obj.objectName()
#             tbl = widget_obj
#         elif isinstance(widget_obj, QtWidgets.QHeaderView):
#             # Получаем родительский виджет (сам QTableWidget)
#             tbl = widget_obj.parentWidget()
#             obj_name = tbl.objectName()
#             if 'filtr' in obj_name:
#                 return
#         else:
#             tbl = widget_obj
#             obj_name = focus_obj_name()
#
#         try:
#             if tbl == None:
#                 print('Ошибка on_section_resized obj == None')
#                 return
#
#             spis_width = []
#             if isinstance(widget_obj, QtWidgets.QSplitter):
#                 spis_width = tbl.sizes()
#                 obj_name = tbl.objectName()
#             elif isinstance(widget_obj, QtWidgets.QDockWidget) and obj_name is not None:
#                 area = self.dockWidgetArea(widget_obj)
#                 if area in (Qt.LeftDockWidgetArea, Qt.RightDockWidgetArea):
#                     value = widget_obj.width()
#                 else:
#                     value = widget_obj.height()
#                 spis_width.append(value)
#
#             else:
#                 for i in range(tbl.columnCount()):
#                     spis_width.append(tbl.columnWidth(i))
#
#             if isinstance(obj_name, str):
#                 key = f'{type(widget_obj).__name__}:{obj_name}'
#                 #print(f'{F.now()}  on_section_resized {obj_name} Заряжено')
#                 debounce_qt(self, key,
#                             partial(save_width_obj, tmp_dir + F.sep() + obj_name + "_column_widths", spis_width), 500)
#
#                 # tbl.viewport().update()
#                 # print(f'{obj_name} save {spis_width}')
#             else:
#                 print('Ошибка on_section_resized типа фокуса')
#         except:
#             print('on_section_resized Не сохранить параметры столбцов')#


@onerror
def adjust_last_column_width(table: QtWidgets.QTableWidget, *args):
    header = table.horizontalHeader()
    col_count = header.count()
    if col_count == 0:
        return

    # видимые и реально существующие по ширине колонки
    visible_cols = [
        i for i in range(col_count)
        if not header.isSectionHidden(i) and header.sectionSize(i) > 0
    ]
    if not visible_cols:
        return

    last_col = visible_cols[-1]

    # ширина доступной области таблицы
    table_width = table.viewport().width()

    # корректировка на вертикальный скроллбар
    v_scroll = table.verticalScrollBar()
    if v_scroll.isVisible():
        table_width -= v_scroll.width()

    # суммарная ширина всех видимых колонок кроме последней
    used = 0
    for col in visible_cols[:-1]:
        w = header.sectionSize(col)
        if w > 0:
            used += w
    last_col_width = header.sectionSize(visible_cols[-1])
    free_width = table_width - used
    if free_width < 0:
        free_width_cutted = 0
    else:
        free_width_cutted = free_width

    if free_width_cutted > last_col_width:
        # растягиваем последнюю видимую колонку
        with QSignalBlocker(header):
            header.resizeSection(last_col, free_width_cutted)
    else:
        if last_col_width < 11:
            return
        #print(f'{table.objectName()} free_width {free_width} < last_col_width  {last_col_width}')
        free_wth_last = free_width+last_col_width
        if free_wth_last < 0:
            pass
        else:#не хватает места для последней колонки
            limit_last_col = round(last_col_width * 0.1)
            if abs(free_wth_last) > limit_last_col:
                with QSignalBlocker(header):
                    header.resizeSection(last_col, limit_last_col)
@onerror
def load_column_widths(self='',
                       tbl: QtWidgets.QTableWidget | QtWidgets.QSplitter | QtWidgets.QTreeWidget = None,
                       tmp_dir='', adjust_last_column:bool=True,only_nums:set[int]=None)->list:
    
    
    LIMIT_WIDTH = 3
    
    if tbl is None:
        return
    work_objects = [tbl]

    is_table_widget = isinstance(tbl, QtWidgets.QTableWidget)

    if is_table_widget:
        work_objects.append(tbl.horizontalHeader())
    with block_signals_keep_state(*work_objects):
        tbl.setUpdatesEnabled(False)
        title = ''
        if is_table_widget or isinstance(tbl, QtWidgets.QTreeWidget):
            prop = tbl.property('_column_widths_name')
            if prop:
                title = prop

        try:
            spis_width = None
            putf = None
            if putf is None:
                putf_tmp = tmp_dir + F.sep() + tbl.objectName() + "_column_widths"+ title +".pickle"
                if F.existence_file_c(putf_tmp):
                    putf = putf_tmp
            if putf is None:
                putf_tmp = tmp_dir + F.sep() + tbl.objectName() + "_column_widths.pickle"
                if F.existence_file_c(putf_tmp):
                    putf = putf_tmp
            if putf is None:
                putf_tmp = tmp_dir + F.sep() + tbl.objectName() + "_column_widths.txt"
                if F.existence_file_c(putf_tmp):
                    putf = putf_tmp
                    spis_width = F.load_file(putf)
            if putf is None :
                return []

            if putf:
                if spis_width is None:
                    spis_width = F.load_file_pickle(putf)

            if spis_width is None:
                return []

            # Ограничение от ширины разрешения монитора (85)
            screen_width = None
            try:
                screen = tbl.screen() if hasattr(tbl, 'screen') else None
                if screen is None:
                    screen = QtWidgets.QApplication.primaryScreen()
                if screen is not None:
                    screen_width = screen.availableGeometry().width()
            except Exception:
                screen_width = None
            if screen_width is None:
                screen_width = 1920
            max_allowed_width = int(screen_width * 0.85) if screen_width else None

            if isinstance(tbl, QtWidgets.QSplitter):
                tbl.setSizes([int(_) for _ in spis_width])

            else:
                if tbl.columnCount() == len(spis_width):
                    for i in range(tbl.columnCount()):
                        fl_do = True
                        if only_nums:
                            if i not in only_nums:
                                fl_do = False
                        if fl_do:
                            if not tbl.isColumnHidden(i):
                                width = int(spis_width[i])
                                if width < LIMIT_WIDTH:
                                    width = LIMIT_WIDTH
                                if max_allowed_width is not None and width > max_allowed_width:
                                    width = max_allowed_width
                                    print(f'Ширина столбца {tbl.horizontalHeaderItem(i).text()} ограничена {width}')
                                tbl.setColumnWidth(i,width )
                            else:
                                if isinstance(tbl, QtWidgets.QTableWidget):
                                    print(f'{tbl.horizontalHeaderItem(i).text()} скрыта')
                                if isinstance(tbl, QtWidgets.QTreeWidget):
                                    print(f'{tbl.headerItem().text(i)} скрыта')

                if is_table_widget and adjust_last_column:
                    adjust_last_column_width(tbl)

            return spis_width

        finally:
            tbl.setUpdatesEnabled(True)
            tbl.repaint()
        #16.06.2026


def tbl_encircle(tbl:QtWidgets.QTableWidget,r1=0,c1=0,r2=None,c2=None, thick_out: int = 4,
            thick_in: int = 1,
            horizontal_inline: bool = False,
            vertical_inline: bool = False,rgb='0;0;0',
                 rgb_in='5;5;5',line_style_in=Qt.SolidLine,line_style_out=Qt.SolidLine,):
    if r2 == None:
        r2 = tbl.rowCount()-1
    if c2 == None:
        c2 = tbl.columnCount()-1
    
    r,g,b =[int(_) for _ in rgb.split(';')]
    ri, gi, bi=[int(_) for _ in rgb_in.split(';')]
    border = CBPAINT.BorderPainter((r1,c1), (r2,c2), rgb_out=(r,g,b),thick_out=thick_out,
                                   thick_in=thick_in,
                                  rgb_in=(ri,gi,bi), line_style_in=line_style_in,line_style_out=line_style_out,
                                   horizontal_inline=horizontal_inline,vertical_inline=vertical_inline)
    tbl.setItemDelegate(border)
    return border

    
def is_tbl_cell_encircle(tbl):
    pass

def delete_cellWidget(table:QtWidgets.QTableWidget,row:int, column:int):
    widget = table.cellWidget(row, column)
    if widget is not None:
        table.removeCellWidget(row, column)
        widget.deleteLater()  # освобождает объект корректно
        return
    button = _delegate_button_from_item(table.item(row, column))
    if button is not None:
        button.deleteLater()
    
def delete_obj(obj):
    try:
        obj.deleteLater()
        obj = None
    except:
        print(f'delete_obj err')


def _install_on_edit_text_hook(tbl, wrapper):
    inner = tbl.itemDelegate()

    # защита от повторной обёртки
    if isinstance(inner, _HookedBase) if '_HookedBase' in globals() else False:
        inner._wrapper = wrapper
        return

    if inner is None:
        inner = QtWidgets.QStyledItemDelegate(tbl)
    Base = type(inner)

    class _Hooked(Base):
        def createEditor(self, parent, option, index):
            editor = super().createEditor(parent, option, index)
            if isinstance(editor, QtWidgets.QLineEdit):
                editor.textEdited.connect(
                    lambda _t, e=editor, i=index:
                        wrapper(tbl.item(i.row(), i.column()), e)
                )
            return editor

    hooked = _Hooked(tbl)
    for k, v in inner.__dict__.items():
        if k not in hooked.__dict__:
            setattr(hooked, k, v)
    hooked._inner = inner          # для возможного «отката»
    tbl.setItemDelegate(hooked)
    # ничего не возвращаем — set уже сделан


class TableHandCellEditDelegator(QStyledItemDelegate):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.fnc_replace_text_edit = None  # каст  функцию


    def setEditorData(self, editor, index):
        super().setEditorData(editor, index)
        if isinstance(editor,QtWidgets.QLineEdit) and self.fnc_replace_text_edit:
            self.fnc_replace_text_edit(editor)
            editor.selectAll()

class TableValidator(QStyledItemDelegate):
    """
    Класс проверки допустимости значений в редактируемых ячейках
    Пример использования:
    validator = TableValidator(fn_validator, self.table_widget)
    self.table_widget.setItemDelegate(validator)

    @param fn_validator функция, которой будет передано два аргумента
        str: шапка таблицы
        str: value
        на выходе функция должна вернуть bool значение (допускается/нет)
        если функция возвращает значение == False, то в ячейке таблицы остается старое значение
        если функция возвращает значения == True, то значение ячейки меняется
    """
    VALIDATOR_IS_UNPACKED_KEY = 'VALIDATOR_IS_UNPACKED_KEY'

    def __init__(self, fn_validator: Callable[[str, str, QtWidgets.QMainWindow], bool], parent: QtWidgets.QTableWidget, window: QtWidgets.QMainWindow) -> None:
        super().__init__(parent)
        self.parent = parent
        self.previous_value = None
        self.fn_validator = fn_validator
        self.window = window

    def updateEditorGeometry(self, QWidget, QStyleOptionViewItem, QModelIndex):#обход ячеек с виджетами
        if isinstance(QWidget, QtWidgets.QComboBox) and not hasattr(QWidget, self.VALIDATOR_IS_UNPACKED_KEY):
            setattr(QWidget, self.VALIDATOR_IS_UNPACKED_KEY, True)
            QWidget.currentIndexChanged.connect(lambda new_index: self.on_change_combo(new_index, QModelIndex.row(), QModelIndex.column()))
            QWidget.previous_value = QWidget.currentText()
        super().updateEditorGeometry(QWidget, QStyleOptionViewItem, QModelIndex)

    def on_change_combo(self, new_index, row, col, *args):#После выбора строки комбобока
        head_item = self.parent.horizontalHeaderItem(col)
        cell = self.parent.cellWidget(row, col)
        prev = cell.__dict__.get('previous_value')
        if head_item and isinstance(cell, QtWidgets.QComboBox) and prev != cell.currentText():
            header_text = head_item.text()
            if not self.fn_validator(header_text, cell.currentText(), self.window):
                cell.setCurrentText(prev)

    def setEditorData(self, editor, index):#После клика и До внесения данных
        self.previous_value = index.data()
        editor.setText(self.previous_value)

    @onerror
    def setModelData(self, editor, model, index):#После изменения содержимого ячейки
        value = editor.text()
        clmn_header = self.find_clmn(model,'_Name')
        if clmn_header == -1:
            model.setData(index, self.previous_value)
            return
        clmn_alias = self.find_clmn(model, 'Параметр')
        header = model.data(model.index(index.row(), clmn_header), Qt.DisplayRole)
        alias = model.data(model.index(index.row(), clmn_alias), Qt.DisplayRole)
        if self.fn_validator(header, alias, self.window):
            model.setData(index, value)
        else:
            model.setData(index, self.previous_value)

    @onerror
    def find_clmn(self,model, name_or_data)->int:
        column_count = model.columnCount()
        for col in range(column_count):

            # Qt.Horizontal означает горизонтальный заголовок (колонки)
            # Qt.DisplayRole - роль для отображения текста
            current_header_text = model.headerData(col, Qt.Horizontal, Qt.DisplayRole)
            current_header_data = model.headerData(col, Qt.Horizontal, Qt.UserRole)
            if current_header_data == name_or_data:
                return col

            if str(name_or_data) == current_header_text:
                return col
        return -1

class RollBackUserChangesDelegator(QStyledItemDelegate):
    """
    Откат пользовательских изменений в таблице по нажатию клавиши Ctrl + Z
    Использование
    delegator = RollBackUserChangesDelegate(table_widget, window)
    table_widget.setItemDelegate(delegator)
    Где:
       table_widget = Объект QTableWidget
       window = Объект основного окна QMainWindow
    """
    def __init__(self, table_widget: QtWidgets.QTableWidget, window):
        self.table_widget = table_widget
        self.window = window
        self.prev_key_listener_func = None
        self.stack = []
        name = self.table_widget.objectName()
        mutable_mark = f'MUTABLE_KEY_RELEASES_MARK_{name}'
        if mutable_mark not in self.table_widget.__dict__:
            self.prev_key_listener_func = self.window.keyReleaseEvent
            self.window.keyReleaseEvent = self.keyReleaseEvent
            setattr(self.window, mutable_mark, True)
        super().__init__()

    def createEditor(self, parent, option, index):
        editor = QtWidgets.QLineEdit(parent)
        return editor

    def setEditorData(self, editor, index):
        value = index.data(Qt.EditRole)
        editor.setText(value)

    def setModelData(self, editor, model, index):
        value = editor.text()
        prev_val  = model.data(index)
        vertical = self.table_widget.horizontalScrollBar().value()
        horizontal = self.table_widget.verticalScrollBar().value()
        self.stack.append({
            'vertical': vertical,
            'horizontal': horizontal,
            'value': prev_val,
            'row': index.row(),
            'column': index.column()
        })
        model.setData(index, value, Qt.EditRole)

    def undo_red_tree(self) -> None:
        try:
            prev_state = self.stack.pop()
            vertical = prev_state['vertical']
            horizontal = prev_state['horizontal']
            value = prev_state['value']
            row = prev_state['row']
            column = prev_state['column']
            item = self.table_widget.item(row, column)
            if item is not None:
                item.setText(value)
            if vertical and horizontal:
                self.table_widget.setVerticalScrollBar(QtWidgets.QScrollBar(vertical))
                self.table_widget.setHorizontalScrollBar(QtWidgets.QScrollBar(horizontal))
        except Exception as e:
            print(e)

    def keyReleaseEvent(self, e):
        if e.key() == 90 and e.modifiers() == QtCore.Qt.ControlModifier:
            self.undo_red_tree()
        return self.prev_key_listener_func(e)


# 24.12.25 ++
class DirtyState(QtCore.QObject):
    """
    Отслеживание "измененного" состояния (несохранённые изменения) с автозвёздочкой в заголовке окна.

    @mark_dirty() / mark_clean() Пометить состояние как измененное / снять отметку
    @suspended(): контекст-менеджер для пакетных правок, когда сигналы изменений нужно игнорировать
    @watch_*(): регистрация контролов (таблицы/поля/комбобоксы и т.п.)
    """
    dirtyChanged = QtCore.pyqtSignal(bool)

    def __init__(
        self,
        window: QtWidgets.QWidget,
        *,
        star_in_title: bool = True,
        star_token: str = " *",
    ):
        super().__init__(window)
        self.window = window
        self.star_in_title = star_in_title
        self.star_token = star_token

        self._dirty: bool = False
        self._suspend_counter: int = 0
        self._in_title_update: bool = False

        try:
            self.window.installEventFilter(self)
        except Exception:
            pass

    def is_dirty(self) -> bool:
        """Узнать изменена ли вкладка True/False"""
        return bool(self._dirty)

    def mark_dirty(self) -> None:
        """Пометить вкладку как 'измененная' """
        if self._suspend_counter > 0:
            return
        if not self._dirty:
            self._dirty = True
            self._refresh_title()
            self.dirtyChanged.emit(True)

    def mark_clean(self) -> None:
        """Отчистка состояния"""
        if self._dirty:
            self._dirty = False
            self._refresh_title()
            self.dirtyChanged.emit(False)
        else:
            self._refresh_title()

    @contextmanager
    def suspended(self):
        """Игнорировать сигналы изменений внутри блока."""
        self._suspend_counter += 1
        try:
            yield
        finally:
            self._suspend_counter = max(0, self._suspend_counter - 1)

    def watch_table_widget(self, table: QtWidgets.QTableWidget) -> None:
        """Регистрация наблюдателя за QtWidgets.QTableWidget"""
        if not isinstance(table, QtWidgets.QTableWidget):
            return

        def _on_change(*_):
            self.mark_dirty()

        try:
            table.cellChanged.connect(_on_change)
        except Exception:
            pass
        try:
            table.itemChanged.connect(_on_change)
        except Exception:
            pass
        try:
            model = table.model()
            model.dataChanged.connect(lambda *_: self.mark_dirty())
        except Exception:
            pass

    def watch_line_edit(self, le: QtWidgets.QLineEdit) -> None:
        """Регистрация наблюдателя за QtWidgets.QLineEdit"""
        if not isinstance(le, QtWidgets.QLineEdit):
            return
        try:
            le.textEdited.connect(lambda *_: self.mark_dirty())
        except Exception:
            pass

    def watch_plain_text(self, te: QtWidgets.QPlainTextEdit) -> None:
        """Регистрация наблюдателя за QtWidgets.QPlainTextEdit"""
        if not isinstance(te, QtWidgets.QPlainTextEdit):
            return
        try:
            te.textChanged.connect(lambda *_: self.mark_dirty())
        except Exception:
            pass

    def watch_combo_box(self, cb: QtWidgets.QComboBox, *, user_only: bool = True) -> None:
        """Регистрация наблюдателя за QtWidgets.QComboBox"""
        if not isinstance(cb, QtWidgets.QComboBox):
            return
        try:
            if user_only:
                cb.activated.connect(lambda *_: self.mark_dirty())
            else:
                cb.currentIndexChanged.connect(lambda *_: self.mark_dirty())
        except Exception:
            pass

    def watch_check_box(self, chk: QtWidgets.QCheckBox, *, user_only: bool = True) -> None:
        """Регистрация наблюдателя за QtWidgets.QCheckBox"""
        if not isinstance(chk, QtWidgets.QCheckBox):
            return
        try:
            if user_only:
                chk.clicked.connect(lambda *_: self.mark_dirty())
            else:
                chk.stateChanged.connect(lambda *_: self.mark_dirty())
        except Exception:
            pass

    def _strip_star(self, title: str) -> str:
        t = (title or "").rstrip()
        if t.endswith("*"):
            t = t[:-1].rstrip()
        return t

    def _compose_title(self, base: str) -> str:
        if not self.star_in_title:
            return base
        if self._dirty:
            return f"{base}{self.star_token}"
        return base

    def _refresh_title(self) -> None:
        if not self.star_in_title:
            return
        if self._in_title_update:
            return
        try:
            self._in_title_update = True
            base = self._strip_star(self.window.windowTitle())
            new_title = self._compose_title(base)
            if self.window.windowTitle() != new_title:
                self.window.setWindowTitle(new_title)
        finally:
            self._in_title_update = False

    def eventFilter(self, obj, event):
        try:
            if obj is self.window and event.type() == QtCore.QEvent.WindowTitleChange:
                if self._dirty:
                    self._refresh_title()
        except Exception:
            pass
        return False




class TabLeaveGuard(QtCore.QObject):
    """
    Окно предупреждения при выходе во вкладку, если имеются незафиксированные данные в текущей

    Работает через eventFilter на tabBar() (MouseButtonPress / KeyPress), чтобы:
      - показать Всплывающее окно да/нет;
      - если Принять: вызывать discard() = разрешить переход;
      - если Отмена: остаться на вкладке;
    """
    def __init__(
        self,
        tab_widget: QtWidgets.QTabWidget,
        *,
        is_dirty: typing.Callable[[], bool],
        discard: typing.Callable[[], None] | None = None,
        from_tabs: set = None,
        allowed_tabs: set = None,
        message: str = "У вас есть несохраненные изменения. Покинуть вкладку?",
        title: str = "",
        icon=QtWidgets.QMessageBox.Warning,
        fontsize: int = 14,
        icon_str: str | None = None,
        sub_tubs: list[QtWidgets.QTabWidget] = None,
        forbidden_sub_tubs: list[str] = None
    ):
        super().__init__(tab_widget)
        self.tab_widget = tab_widget
        self.tab_bar = tab_widget.tabBar()
        self.is_dirty = is_dirty
        self.discard = discard
        self.from_tabs = from_tabs or set()
        self.allowed_tabs = allowed_tabs or set()
        self.message = message
        self.title = title
        self.icon = icon
        self.fontsize = fontsize
        self.icon_str = icon_str
        self.sub_tubs = sub_tubs
        self.forbidden_sub_tubs = forbidden_sub_tubs
        try:
            self.tab_bar.installEventFilter(self)
        except Exception:
            pass
        try:
            self.tab_widget.installEventFilter(self)
        except Exception:
            pass
        if sub_tubs is not None:
            try:
                for sub_tub in sub_tubs:
                    TabValidator(sub_tub, validate_func=self._on_subtub_changed)
            except Exception as e:
                print(e)


    def _on_subtub_changed(self, tab_bar: QtWidgets.QTabBar, from_index: int, to_index: int):
        name = tab_bar.tabText(to_index)
        if name in self.forbidden_sub_tubs and self.is_dirty():
            return  self._ask_user()
        return True

    def _tab_is_visible_enabled(self, idx: int) -> bool:
        try:
            if idx < 0 or idx >= self.tab_widget.count():
                return False
            if not self.tab_widget.isTabEnabled(idx):
                return False
            try:
                if hasattr(self.tab_bar, "isTabVisible") and not self.tab_bar.isTabVisible(idx):
                    return False
            except Exception:
                pass
            return True
        except Exception:
            return False

    def _tab_text(self, idx: int) -> str:
        try:
            return str(self.tab_widget.tabText(idx))
        except Exception:
            return ""

    def _set_has_any(self, st: set, val: str) -> bool:
        return ("*" in st) or (val in st)

    def _is_from_protected(self, from_idx: int) -> bool:
        if not self.from_tabs:
            return True
        if from_idx in self.from_tabs:
            return True
        txt = self._tab_text(from_idx)
        return self._set_has_any(self.from_tabs, txt)

    def _is_to_allowed(self, to_idx: int) -> bool:
        if not self.allowed_tabs:
            return False
        if to_idx in self.allowed_tabs:
            return True
        txt = self._tab_text(to_idx)
        return self._set_has_any(self.allowed_tabs, txt)

    def _ask_user(self) -> bool:
        try:
            return bool(
                msgboxgYN(
                    self.message,
                    title=self.title,
                    icon=self.icon,
                    fontsize=self.fontsize,
                    icon_str=self.icon_str,
                )
            )
        except Exception as e:
            print(e)
            return True

    def _next_index_by_step(self, cur: int, step: int) -> int:
        n = self.tab_widget.count()
        if n <= 0:
            return -1
        for k in range(1, n + 1):
            idx = (cur + step * k) % n
            if self._tab_is_visible_enabled(idx):
                return idx
        return -1

    def _should_block_switch(self, from_idx: int, to_idx: int) -> bool:
        if to_idx < 0 or to_idx == from_idx:
            return False
        if not self._tab_is_visible_enabled(to_idx):
            return False
        if not self._is_from_protected(from_idx):
            return False
        if not self.is_dirty():
            return False
        if self._is_to_allowed(to_idx):
            return False
        return True

    def _handle_attempt(self, to_idx: int) -> bool:
        """
        True -> блокируем переключение (eventFilter возвращает True)
        False -> разрешаем (eventFilter возвращает False)
        """
        from_idx = self.tab_widget.currentIndex()
        if not self._should_block_switch(from_idx, to_idx):
            return False

        if self._ask_user():
            try:
                if callable(self.discard):
                    self.discard()
            except Exception:
                pass
            return False

        return True

    def eventFilter(self, obj, event):
        try:
            et = event.type()
            if obj is self.tab_bar and et == QtCore.QEvent.MouseButtonPress: # Мышь
                if event.button() == QtCore.Qt.LeftButton:
                    to_idx = self.tab_bar.tabAt(event.pos())
                    if to_idx >= 0:
                        if self._handle_attempt(to_idx):
                            return True
            if obj in (self.tab_bar, self.tab_widget) and et == QtCore.QEvent.KeyPress: # Клавиатура (Ctrl+Tab / Ctrl+Shift+Tab + стрелки
                key = event.key()
                mods = event.modifiers()

                if key == QtCore.Qt.Key_Tab and (mods & QtCore.Qt.ControlModifier): # Ctrl+Tab / Ctrl+Shift+Tab
                    step = -1 if (mods & QtCore.Qt.ShiftModifier) else 1
                    to_idx = self._next_index_by_step(self.tab_widget.currentIndex(), step)
                    if to_idx >= 0 and self._handle_attempt(to_idx):
                        return True
                if obj is self.tab_bar and key in (QtCore.Qt.Key_Left, QtCore.Qt.Key_Right): # Стрелки по табам
                    step = -1 if key == QtCore.Qt.Key_Left else 1
                    to_idx = self._next_index_by_step(self.tab_widget.currentIndex(), step)
                    if to_idx >= 0 and self._handle_attempt(to_idx):
                        return True
        except Exception:
            pass

        return False


class TabValidator(QtCore.QObject):
    """
    Принимает tab_widget и callable функцию, которая вызывается при переходе на вкладку
    и в зависимости от её ответа True/False, переход на вкладку одобряется или откатывается
    TabValidator(tab_widget, validate_func)

    где:
        @tab_widget: QtWidgets.QTabWidget
        @validate_func функция принимающая 3 аргумента
            @tab_bar: QtWidgets.QTabBar
            @from_index: int Индекс предыдущей вкладки
            @to_index: int Индекс новой вкладки
    """

    def __init__(
        self,
        tab_widget: QtWidgets.QTabWidget,
        *,
        validate_func: callable,
    ):
        super().__init__(tab_widget)
        self.tabw = tab_widget
        self.validate_func = validate_func
        self.tabw.tabBar().installEventFilter(self)

    def eventFilter(self, obj, event):
        try:
            if obj is self.tabw.tabBar() and event.type() == QtCore.QEvent.MouseButtonPress:
                to_idx = obj.tabAt(event.pos())
                from_idx = self.tabw.currentIndex()
                if bool(self.validate_func(obj, from_idx, to_idx)):
                    return False
                else:
                    return True
        except Exception as e:
            print(e)
        return super().eventFilter(obj, event)
# 24.12.25 --


# 16.07.25 ++
class FillHorizontalHeaderSort(QtCore.QObject):
    """
    Сохранение позиции секций QTableWidget.HorizontalHeaderItem
    События:
        По событию фактического перемещения drag on drop колонки происходит сохранение состояния колонок в путь указанный
            в аргументе tmp_dir/имя объекта таблицы_sort_horizontal_header_columns.pickle
            если tmp_dir не задан формируется путь ${USER}/mes_tmp/{APP}/имя объекта таблицы_sort_horizontal_header_columns.pickle

    FillHorizontalHeaderSort(table_widget)
    """
    # Марки мутации объекта QTableWidget
    SIGNAL_PROPERTY = 'horizontal_header_section_moved_saver'

    # Курсоры
    hover_cursor: int = Qt.OpenHandCursor # Qt.PointingHandCursor # Курсор при наведении
    press_cursor: int = Qt.ClosedHandCursor                       # Курсор при клике

    def __init__(self,
                 table: QtWidgets.QTableWidget | QtWidgets.QTreeWidget,
                 filter_tbl: QtWidgets.QTableWidget = None,
                 tmp_dir: str = None) -> None:
        super().__init__()
        self.table = table
        self.filter_tbl = filter_tbl
        self.tmp_dir = tmp_dir
        self.__mutable_table()
        self.fill_horizontal_header_sort()
        self.timer = QtCore.QTimer(self.table)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.check_mouse_state)
        self.is_focus = False

    @classmethod
    def is_mutable(cls, tbl: QtWidgets.QTableWidget):
        return tbl.property(cls.SIGNAL_PROPERTY)

    @property
    def tmp_path(self) -> pathlib.Path:
        if self.tmp_dir is None:
            executor, _ = F.name_of_executable_file_c().split('.')
            base_path = pathlib.Path().home() / 'mes_tmp' / executor
        else:
            base_path = pathlib.Path(self.tmp_dir)
        base_path.mkdir(parents=True, exist_ok=True)
        filename = self.table.objectName() + "_sort_horizontal_header_columns.pickle"
        return base_path / filename

    def fill_horizontal_header_sort(self):
        data = self.__load_column_data()
        if data is None:
            return
        current_sections = self.get_horizontal_header_sections(self.table)
        filter_sections = self.get_horizontal_header_sections(self.filter_tbl)
        if not isinstance(current_sections, list) or len(current_sections) == 0:
            return
        tables_for_replace = []
        if set(current_sections) == set(data) and len(data) == len(current_sections):
            tables_for_replace.append(self.table)
        if isinstance(filter_sections, list) and set(filter_sections) == set(data) and len(data) == len(filter_sections):
            tables_for_replace.append(self.filter_tbl)
        for table in tables_for_replace:
            for target_index, column in enumerate(data):
                current_index = self.__current_logical_position(table, column)
                header_instance = self.__get_header_instance(table)
                with QSignalBlocker(header_instance):
                    header_instance.moveSection(current_index, target_index)
                    header_instance.repaint()

    def __current_logical_position(self, tbl: QtWidgets.QTableWidget, column_text: str) -> int:
        return next(
            col
            for col in range(tbl.columnCount())
            if self.text_by_ui_index(tbl, col) == column_text
        )
    @property #28.10.25
    def header_instance(self):
        return self.__get_header_instance(self.table)

    def __get_header_instance(self, tbl: QtWidgets.QTableWidget | QtWidgets.QTreeWidget):
        if isinstance(tbl, QtWidgets.QTableWidget):
            return tbl.horizontalHeader()
        if isinstance(tbl, QtWidgets.QTreeWidget):
            return tbl.header()
        return None

    def text_by_ui_index(self, tbl: QtWidgets.QTableWidget | QtWidgets.QTreeWidget, ui_index: int):
        logical_index = self.__get_header_instance(tbl).logicalIndex(ui_index)
        return self.text_by_logical_index(tbl, logical_index)

    def text_by_logical_index(self, tbl: QtWidgets.QTableWidget | QtWidgets.QTreeWidget, logical_index: int):
        if isinstance(tbl, QtWidgets.QTableWidget):
            return tbl.horizontalHeaderItem(logical_index).text()
        if isinstance(tbl, QtWidgets.QTreeWidget):
            return tbl.headerItem().text(logical_index)

    def __mutable_table(self):
        #is_mutable = self.table.property(self.SIGNAL_PROPERTY) 09.06.2026
        if self.header_instance.property(self.SIGNAL_PROPERTY):
            return

        if not self.is_mutable(self.table):
            self.table.setDragEnabled(True)
            self.table.setAcceptDrops(True)
            self.table.setDropIndicatorShown(True)
            self.table.setMouseTracking(True)
            self.table.setFocusPolicy(Qt.StrongFocus)
            self.header_instance.setSectionsMovable(True)
            self.header_instance.setFocusPolicy(Qt.StrongFocus)
            self.header_instance.setSectionsClickable(True)
            self.header_instance.setMouseTracking(True)
            if not self.header_instance.property('_fhhs_event_filter_set'):
                self.header_instance.installEventFilter(self)
                self.header_instance.setProperty('_fhhs_event_filter_set', True)

            self.header_instance.sectionMoved.connect(
                lambda struct_ind, old_ind, new_ind: self.__save_column_order(struct_ind, old_ind, new_ind)
            )
            self.header_instance.sectionPressed.connect(self.__pressed_header)
            #self.table.setProperty(self.SIGNAL_PROPERTY, True) 09.06.2026
            self.header_instance.setProperty(self.SIGNAL_PROPERTY, True)

    def __save_column_order(self, logic_ind, old_ind, new_ind):
        headers = [
            self.text_by_ui_index(self.table, i)
            # self.table.horizontalHeaderItem(self.table.horizontalHeader().logicalIndex(i)).text()
            for i in range(self.table.columnCount())
        ]
        self.tmp_path.write_bytes(F.to_binary_pickle(headers))
        filter_table = ConnectFilterKeyEvents.get_filter_object_by_main_table(self.table)
        if filter_table:
            self.filter_tbl = filter_table
            filter_table.horizontalHeader().setUpdatesEnabled(False)
            filter_table.setUpdatesEnabled(False)

            for idx, column in enumerate(headers):
                current_index = self.__current_logical_position(filter_table, column)
                with QSignalBlocker(filter_table.horizontalHeader()):
                    filter_table.horizontalHeader().moveSection(current_index, idx)
            filter_table.horizontalHeader().setUpdatesEnabled(True)
            filter_table.setUpdatesEnabled(True)

    def check_mouse_state(self, *args):
        buttons = QApplication.mouseButtons()
        if buttons & Qt.LeftButton:
            QApplication.setOverrideCursor(self.press_cursor)
            self.timer.start(200)
        else:
            QApplication.setOverrideCursor(self.hover_cursor)

    def __pressed_header(self, *args, **kwargs):
        QApplication.setOverrideCursor(self.press_cursor)
        self.timer.start(200)

    def __load_column_data(self):
        try:
            if self.tmp_path.exists():
                return F.from_binary_pickle(self.tmp_path.read_bytes())
        except (FileNotFoundError, EOFError):
            return

    def get_horizontal_header_sections(self, table: QtWidgets.QTableWidget):
        if table is None: return
        if table.columnCount() == 0:
            return
        places = [None] * table.columnCount()
        for col in range(table.columnCount()):
            places[self.header_instance.logicalIndex(col)] = self.text_by_logical_index(table, col)
        return places

    def eventFilter(self, obj, event: QEvent):
        available_events = (QEvent.Enter, QEvent.HoverEnter, QEvent.HoverMove, QEvent.CursorChange, QEvent.HoverLeave, QEvent.Leave)
        event_type = event.type()
        if event_type not in available_events:
            return False
        obj_cursor = obj.cursor().shape()
        if event_type == QEvent.CursorChange:
            QApplication.setOverrideCursor(obj_cursor)
        if event_type in (QEvent.Enter, QEvent.HoverEnter, QEvent.HoverMove) and obj_cursor == 0:
            if not QApplication.mouseButtons() & Qt.LeftButton:
                QApplication.setOverrideCursor(self.hover_cursor)
        if event_type in (QEvent.HoverLeave, QEvent.Leave):
            self.timer.stop()
            QApplication.setOverrideCursor(Qt.ArrowCursor)
        return super().eventFilter(obj, event)

#01.07.26 ++

CommitCallback = typing.Callable[[Any, int, int, str, str], Any]
SimpleCallback = typing.Callable[[Any, int, int], Any]


@dataclass
class InteractiveLabelEditorConfig:
    editor: QtWidgets.QLineEdit | QtWidgets.QTextEdit | QtWidgets.QPlainTextEdit = QtWidgets.QLineEdit  # Виджет редактора

    start_on_double_click: bool = True  # Старт редактирования двойным кликом
    start_on_f2: bool = True  # Старт редактирования по кнопке F2
    commit_on_focus_out: bool = True  # Выход из режима редактора при смене фокуса
    select_all_on_start: bool = True  # Выделить текст при старте редактирования

    update_item: bool = False  # Обновлять текст QTableWidgetItem
    emit_item_changed: bool = True  # Блокировать сигналы ячейки таблицы при редактировании
    seed_connect_cell_edit_old_value: bool = True  # Совместимость с меткой _updating_table (назначение user role + 100 cтарого значения)

    use_item_text_on_start: bool = True  # Использовать значение из QTableWIdgetItem на старте редактирования
    trim_text: bool = False  # Тримить пробелы для финального значения после редактирования
    hide_buttons_during_edit: bool = True  # Скрывать кнопки при начале редактирования
    auto_update_size_after_edit: bool = False  # Обновить ширину колонки после редактирования
    add_pen_button: bool = True  # Добавить кнопку перехода в режим редактирования

    editor_border_css: str = 'border: 1px solid rgb(170, 205, 160); padding: 2px 4px;'  # qss для назначенного редактора

    on_begin: typing.Optional[SimpleCallback] = None  # call перед началом редактирования (self, row, column)
    on_cancel: typing.Optional[SimpleCallback] = None  # сall при отмене редактирования (self, row, column)
    on_after_commit: typing.Optional[CommitCallback] = None  # call после успешной записи в ячейку
    on_commit: typing.Optional[
        CommitCallback] = None  # call после редактирования  (self, row, column, new_value, old_Value)
    # Если вернуть False возвращает содержимое ячейки к исходному (до редактирования) значение
    # Если вернуть True валидация пройдена


@contextmanager
def _maybe_block_signals(obj: QtCore.QObject, block: bool):
    blocker = None
    if block and obj is not None:
        blocker = QtCore.QSignalBlocker(obj)
    try:
        yield
    finally:
        del blocker


class InteractiveLabelInstance(QtCore.QObject):
    AVAILABLE_EDITORS = (QtWidgets.QLineEdit, QtWidgets.QTextEdit, QtWidgets.QPlainTextEdit)

    def __init__(self, table: QtWidgets.QTableWidget, row: int,
                 column: int,
                 text: str,
                 txt_cut: int = 15,
                 min_label_px: int = 40,
                 btn_width=20,
                 mark_not_changed_item: bool = True,
                 make_label_opacity: bool = True,
                 parent_self: typing.Any = None,
                 autoupdate_column_size: bool = True,
                 grab_style_from_cell: bool = False,
                 editor_config: InteractiveLabelEditorConfig = InteractiveLabelEditorConfig()
                 ) -> None:
        super().__init__()
        if not isinstance(editor_config, InteractiveLabelEditorConfig):
            editor_config = InteractiveLabelEditorConfig()
        self.autoupdate_column_size = autoupdate_column_size
        self.mark_not_changed_item = mark_not_changed_item
        self.parent_self = parent_self
        self.table = table
        self.row = row
        self.column = column
        if not text:
            text = self.item_text  # 01.10.25
        self.full_text = text
        self.txt_cut = txt_cut
        self.min_label_px = min_label_px
        self.padding = 4
        self.btn_width = btn_width
        self.grab_style_from_cell = grab_style_from_cell

        self.container = QtWidgets.QWidget(self.table)
        self.container.instance = self
        self.container.setObjectName(self.__unique_label_key(self.table, row, column))
        self.container.setAutoFillBackground(True)

        self.hlayout = QtWidgets.QHBoxLayout(self.container)
        self.hlayout.setContentsMargins(0, 0, 0, 0)
        self.hlayout.setSpacing(0)

        self.label = QtWidgets.QLabel(text)
        # self.label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.label.setAlignment(QtCore.Qt.AlignVCenter | QtCore.Qt.AlignLeft)  # 01.10.25
        self.label.setContentsMargins(5, 0, 5, 0)
        self.hlayout.addWidget(self.label, 1)

        self.buttons_widget = QtWidgets.QWidget()
        self.buttons_layout = QtWidgets.QHBoxLayout(self.buttons_widget)
        self.buttons_layout.setContentsMargins(0, 0, 0, 0)
        self.buttons_layout.setSpacing(0)
        self.hlayout.addWidget(self.buttons_widget, 0)

        self.buttons = []
        item = self.cell_item  # 01.10.25
        self.set_cell_widget(item)
        self._update_label_text()
        self._update_sizes()
        self.destroyed_tasks = []
        self.destroyed_tasks_table = []
        if autoupdate_column_size:  # 26.02.2026
            if isinstance(table, QtWidgets.QTableWidget):  # 01.10.25
                vh = self.table.verticalHeader()
                hh = self.table.horizontalHeader()
                try:
                    vh.sectionResized.connect(self._on_row_section_resized)
                    self.destroyed_tasks.append((vh.sectionResized, self._on_row_section_resized))
                except Exception:
                    pass
                try:
                    hh.sectionResized.connect(self._on_column_section_resized)
                    self.destroyed_tasks.append((hh.sectionResized, self._on_column_section_resized))
                except Exception:
                    pass
        palette = self.container.palette()
        qcolor = palette.color(self.container.backgroundRole())
        self._apply_label_bg_style(qcolor)
        self._init_label_color_state()
        self.label.destroyed.connect(self.deleteLater)
        self.table.destroyed.connect(self.deleteLater)
        self.container.destroyed.connect(self.deleteLater)
        self.make_label_opacity = make_label_opacity

        self.container.setProperty("_interactive_label_instance", self)

        # Параметры редактора
        self.config = editor_config
        self.editor: QtWidgets.QWidget | None = None
        self.stack: QtWidgets.QStackedWidget | None = None
        self._editing = False
        self._old_text = ''
        self._prepared = False
        self._signals_connected = False

        self._prepare_editor()
        self._bind_to_instance()
        self._install_event_filters()
        self._connect_table_sync()
        self._validate_editor_config()

        self._last_bg_color = None
        self._last_text_color = None
        if grab_style_from_cell:
            self.label.setFont(item.font())
            index = self.table.model().index(item.row(), item.column())
            rect = self.table.visualRect(index)
            self.table.viewport().repaint(rect)

    @classmethod
    def __unique_label_key(cls, table: QTableWidget, row: int, column: int):
        return f'{cls.__class__.__name__}-{table.objectName()}-{row}-{column}'

    @classmethod
    def get_label_instance(cls,
                           table: QTableWidget,
                           row: int, column: int
        ) -> InteractiveLabelInstance | None:
        f = table.findChild(QtWidgets.QWidget, cls.__unique_label_key(table, row, column))
        if not f:
            return None
        return getattr(f, 'instance', None)

    def _table_current_cell_is_this(self) -> bool:
        table = self.table
        try:
            if isinstance(table, QtWidgets.QTableWidget):
                return table.currentRow() == self.row and table.currentColumn() == self.column
            if isinstance(table, QtWidgets.QTreeWidget):
                return table.currentItem() is self.cell_item and table.currentColumn() == self.column
        except Exception:
            pass
        return False

    def _editor_text(self) -> str:
        if self.editor is None:
            return ''
        if isinstance(self.editor, QtWidgets.QLineEdit):
            return self.editor.text()
        if isinstance(self.editor, QtWidgets.QTextEdit):
            return self.editor.toPlainText()
        if isinstance(self.editor, QtWidgets.QPlainTextEdit):
            return self.editor.toPlainText()
        return ''

    def _seed_connect_cell_edit_old_value(self, text: str) -> None:
        item = self.cell_item
        table = self.table
        if item is None or not isinstance(table, QtWidgets.QTableWidget):
            return
        role = QtCore.Qt.UserRole + 100
        try:
            current = item.data(role)
            if isinstance(current, tuple) and len(current) == 2 and current[0] is True:
                return
            prev_state = table.property('_updating_table')
            table.setProperty('_updating_table', True)
            try:
                item.setData(role, (True, '' if text is None else str(text)))
            finally:
                table.setProperty('_updating_table', bool(prev_state))
        except Exception:
            pass

    def _set_editor_text(self, text: str) -> None:
        if self.editor is None:
            return
        text = '' if text is None else str(text)
        if isinstance(self.editor, QtWidgets.QLineEdit):
            self.editor.setText(text)
        elif isinstance(self.editor, QtWidgets.QTextEdit):
            self.editor.setPlainText(text)
        elif isinstance(self.editor, QtWidgets.QPlainTextEdit):
            self.editor.setPlainText(text)

    def _set_buttons_visible(self, visible: bool) -> None:
        buttons_widget = self.buttons_widget
        if isinstance(buttons_widget, QtWidgets.QWidget):
            buttons_widget.setVisible(visible)

    def _finish_edit(self) -> None:
        self._editing = False
        if self.editor is not None:
            self.editor.clearFocus()

        if self.stack is not None:
            self.stack.setCurrentWidget(self.label)

        if self.config.hide_buttons_during_edit:
            self._set_buttons_visible(True)
        self._update_sizes()

    def _item_text(self) -> str:
        item = self.cell_item
        try:
            if isinstance(self.table, QtWidgets.QTreeWidget):
                return item.text(self.column)
            return item.text()
        except Exception:
            return ''

    def _current_text_for_start(self) -> str:
        if self.config.use_item_text_on_start:
            item_text = self._item_text()
            if item_text != '':
                return item_text
        return '' if self.full_text is None else str(self.full_text)

    def _focus_editor(self, *, select_all: bool | None = None) -> None:
        if self.editor is None:
            return
        self.editor.setFocus(QtCore.Qt.OtherFocusReason)
        if select_all:
            if isinstance(self.editor, QtWidgets.QLineEdit):
                self.editor.selectAll()
            elif isinstance(self.editor, QtWidgets.QTextEdit):
                cursor = self.editor.textCursor()
                cursor.select(QtGui.QTextCursor.Document)
                self.editor.setTextCursor(cursor)
            elif isinstance(self.editor, QtWidgets.QPlainTextEdit):
                cursor = self.editor.textCursor()
                cursor.select(QtGui.QTextCursor.Document)
                self.editor.setTextCursor(cursor)

    def _set_item_text(self, text: str, *, emit_item_changed: bool) -> None:
        item = self.cell_item
        if item is None:
            return
        text = '' if text is None else str(text)
        block = not bool(emit_item_changed)
        with _maybe_block_signals(self.table, block):
            try:
                if isinstance(self.table, QtWidgets.QTreeWidget):
                    if item.text(self.column) != text:
                        item.setText(self.column, text)
                else:
                    if item.text() != text:
                        item.setText(text)
            except Exception:
                raise

    def deleteLater(self) -> None:
        self.on_destroyed_table()
        self.on_destroyed()
        super().deleteLater()

    def eventFilter(self, obj: QtCore.QObject, event: QtCore.QEvent) -> bool:
        event_type = event.type()
        get_self_attr = lambda attr: getattr(self, attr, None)

        if obj is get_self_attr('table') and event.type() == QEvent.Paint and self.grab_style_from_cell and self.cell_item:

            item: QtWidgets.QTableWidgetItem = self.cell_item

            back_color, font_color = item.background().color(), item.foreground().color()

            is_base_render = item.background().style() == QtCore.Qt.NoBrush and item.foreground().style() == QtCore.Qt.NoBrush
            if (back_color != self._last_bg_color or font_color != self._last_text_color) and not is_base_render:
                self._last_bg_color, self._last_text_color = back_color, font_color
                self.label.setStyleSheet(f'background-color: {back_color.name()}; color: {font_color.name()}')

        if obj is get_self_attr('editor'):
            if event_type == QtCore.QEvent.KeyPress:
                key_event: QtGui.QKeyEvent = event
                key = key_event.key()
                # mods = key_event.modifiers()

                if key == QtCore.Qt.Key_Escape:
                    self.cancel_edit()
                    return True

                if key in (QtCore.Qt.Key_Return, QtCore.Qt.Key_Enter):
                    self.commit_edit()
                    return True
                    # if mods & QtCore.Qt.ControlModifier:
                    #     self.commit_edit()
                    #     return True
                    # return False

            if event_type == QtCore.QEvent.FocusOut and self.config.commit_on_focus_out:
                # singleShot нужен, чтобы дать Qt корректно завершить смену фокуса.
                QtCore.QTimer.singleShot(0, self.commit_edit)
                return False

        if obj in (get_self_attr('label'), get_self_attr('container')):
            if (
                    event_type == QtCore.QEvent.MouseButtonDblClick
                    and self.config.start_on_double_click
            ):
                mouse_event: QtGui.QMouseEvent = event
                if mouse_event.button() == QtCore.Qt.LeftButton:
                    return self.start_edit()

        if get_self_attr('config') and self.config.start_on_f2 and event_type == QtCore.QEvent.KeyPress:
            key_event: QtGui.QKeyEvent = event
            if key_event.key() == QtCore.Qt.Key_F2 and self._table_current_cell_is_this():
                return self.start_edit()
        return super().eventFilter(obj, event)

    @property
    def is_editing_now(self) -> bool:
        return bool(self._editing)

    def is_editing(self) -> bool:
        return self.is_editing_now

    def commit_edit(self, *args) -> bool:
        """Сохранить текст из editor-а в item и вернуть label в режим просмотра."""
        if not self._editing:
            return False

        old_text = self._old_text
        new_text = self._editor_text()
        if self.config.trim_text:
            new_text = new_text.strip()

        if callable(self.config.on_commit):
            result = self.config.on_commit(self, self.row, self.column, new_text, old_text)
            if result is False:
                self.cancel_edit()
                return False
            if isinstance(result, str):
                new_text = result

        if self.config.update_item:
            self._set_item_text(new_text, emit_item_changed=self.config.emit_item_changed)
            actual_text = self._item_text()
        else:
            actual_text = new_text

        self.set_text(actual_text, update_sizes=self.config.auto_update_size_after_edit)
        self._finish_edit()

        if callable(self.config.on_after_commit):
            self.config.on_after_commit(self, self.row, self.column, actual_text, old_text)
        return True

    def cancel_edit(self, *args) -> bool:
        """Отменить редактирование и вернуть прежний вид."""
        if not self._editing:
            return False

        self._set_editor_text(self._old_text)
        self._finish_edit()

        if callable(self.config.on_cancel):
            self.config.on_cancel(self, self.row, self.column)
        return True

    def start_edit(self, *args, select_all: bool | None = None, text: str | None = None) -> bool:
        """Начать редактирование."""
        if self._editing:
            self._focus_editor(select_all=select_all)
            return True

        if not self._is_edit_allowed():
            return False

        if callable(self.config.on_begin):
            result = self.config.on_begin(self, self.row, self.column)
            if result is False:
                return False

        self._prepare_editor()
        self._old_text = self._current_text_for_start() if text is None else str(text)

        if self.config.seed_connect_cell_edit_old_value:
            self._seed_connect_cell_edit_old_value(self._old_text)

        self._set_editor_text(self._old_text)
        self._editing = True

        if self.config.hide_buttons_during_edit:
            self._set_buttons_visible(False)

        self._show_editor()
        QtCore.QTimer.singleShot(
            0,
            lambda: self._focus_editor(select_all=self.config.select_all_on_start if select_all is None else select_all)
        )
        return True

    def _is_edit_allowed(self) -> bool:
        item = self.cell_item
        if item is None:
            return False
        try:
            return bool(item.flags() & QtCore.Qt.ItemIsEditable)
        except Exception:
            return False

    def _on_table_item_changed(self, item: QtWidgets.QTableWidgetItem) -> None:
        if item is None or item is not self.cell_item:
            return
        if self._editing:
            return
        self.set_text(item.text(), update_sizes=self.config.auto_update_size_after_edit)

    def _connect_table_sync(self) -> None:
        if self._signals_connected:
            return
        table = self.table
        try:
            if isinstance(table, QtWidgets.QTableWidget):
                table.itemChanged.connect(self._on_table_item_changed)
                self._signals_connected = True
                self.destroyed_tasks_table.append((table.itemChanged, self._on_table_item_changed))
            elif isinstance(table, QtWidgets.QTreeWidget):
                table.itemChanged.connect(self._on_tree_item_changed)
                self.destroyed_tasks_table.append((table.itemChanged, self._on_tree_item_changed))
                self._signals_connected = True
        except Exception:
            self._signals_connected = False

    def _on_tree_item_changed(self, item: QtWidgets.QTreeWidgetItem, column: int) -> None:
        if item is None or item is not self.cell_item or column != self.column:
            return
        if self._editing:
            return
        self.set_text(item.text(column), update_sizes=self.config.auto_update_size_after_edit)

    def _validate_editor_config(self) -> None:
        if self.config.editor not in self.AVAILABLE_EDITORS:
            raise ValueError(f"editor должен быть одним из: {self.AVAILABLE_EDITORS}")

    def _install_event_filters(self) -> None:
        self.label.installEventFilter(self)
        self.container.installEventFilter(self)
        table = self.table
        if isinstance(table, (QtWidgets.QTableWidget, QtWidgets.QTreeWidget)):
            table.installEventFilter(self)
            if table.viewport() is not None:
                table.viewport().installEventFilter(self)

    def _bind_to_instance(self) -> None:
        self._editable_label_controller = self  # todo
        self.container.setProperty('_editable_label_controller', self)
        self.container.setProperty('_interactive_label_editable', True)
        self.edit_controller = lambda: self

    def _create_editor(self) -> QtWidgets.QWidget:
        if self.config.editor == QtWidgets.QLineEdit:
            editor = QtWidgets.QLineEdit()
            editor.setFrame(False)
            editor.setClearButtonEnabled(True)
            editor.returnPressed.connect(self.commit_edit)
            editor.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Expanding)
            return editor

        if self.config.editor == QtWidgets.QTextEdit:
            editor = QtWidgets.QTextEdit()
            editor.setAcceptRichText(False)
        else:
            editor = QtWidgets.QPlainTextEdit()
            editor.setWordWrapMode(QtGui.QTextOption.WrapAtWordBoundaryOrAnywhere)

        editor.setFrameShape(QtWidgets.QFrame.NoFrame)
        editor.setTabChangesFocus(True)
        editor.setVerticalScrollBarPolicy(QtCore.Qt.ScrollBarAsNeeded)
        editor.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOff)
        editor.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Expanding)
        return editor

    def _apply_editor_look(self) -> None:
        if self.editor is None:
            return
        self.editor.setFont(self.label.font())
        self.editor.setCursor(QtCore.Qt.IBeamCursor)
        self.editor.setToolTip(self.label.toolTip())

        base_css = self.label.styleSheet() or ''
        extra_css = self.config.editor_border_css or ''
        if extra_css:
            base_css = f'{base_css}\n{extra_css}'
        self.editor.setStyleSheet(base_css)

    def _show_editor(self) -> None:
        if self.editor is None:
            return
        assert self.stack is not None
        self.editor.show()
        self.stack.setCurrentWidget(self.editor)

    def _prepare_swap(self) -> None:
        assert self.editor is not None
        layout = self.hlayout

        idx = layout.indexOf(self.label)
        if idx < 0:  # label уже мог быть упакован другим контроллером.
            existing_stack = self.label.parentWidget()
            if isinstance(existing_stack, QtWidgets.QStackedWidget):
                self.stack = existing_stack
                self.stack.addWidget(self.editor)
                return
        layout.removeWidget(self.label)

        self.stack = QtWidgets.QStackedWidget(self.container)
        self.stack.setContentsMargins(0, 0, 0, 0)
        self.stack.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Expanding)
        self.stack.addWidget(self.label)
        self.stack.addWidget(self.editor)
        layout.insertWidget(idx, self.stack, 1)
        self.stack.setCurrentWidget(self.label)

    def _prepare_editor(self) -> None:
        if self._prepared:
            return
        self.editor = self._create_editor()
        self._apply_editor_look()

        self._prepare_swap()

        self.editor.installEventFilter(self)
        self.editor.hide()
        self._prepared = True

    # ++01.10.25
    @property
    def cell_item(self):
        if isinstance(self.table, QtWidgets.QTreeWidget):
            return self.table.iter_rows()[self.row]
        else:
            return self.table.item(self.row, self.column)

    def make_editable(self, **kwargs):
        """Сделать объект ячейки редактируемым"""
        self.cell_item.setFlags(self.cell_item.flags() | Qt.ItemIsEditable)
        alpha = 255 if self.make_label_opacity else 0

        rgb = (250, 250, 250, alpha)
        if 'background-color' in self.label.styleSheet():
            self.label.setStyleSheet(f"background-color: rgb({rgb[0]}, {rgb[1]}, {rgb[2]}, {rgb[3]});")
        else:
            palette = self.label.palette()
            palette.setColor(QtGui.QPalette.ColorRole.Window, QtGui.QColor(*rgb))
            self.label.setPalette(palette)
            self.label.setAutoFillBackground(True)
            self.label.repaint()
        if self.config.add_pen_button:
            pass#TODO: проверить 25.11.2026
            self.add_button(
                txt_button='✏️',
                tooltip='Редактировать',
                on_clicked=lambda inst, row, col: inst.start_edit(),
            )
        self._validate_editor_config()

    def remove(self):
        brush = QtGui.QBrush(QtGui.QColor(0, 0, 0, 255))
        brush_b = QtGui.QBrush(QtGui.QColor(0, 0, 0, 0))
        if isinstance(self.table, QtWidgets.QTreeWidget):
            self.cell_item.setForeground(self.column, brush)
            self.cell_item.setBackground(self.column, brush_b)
            self.table.setItemWidget(self.cell_item, self.column, self.container)

        if isinstance(self.table, QtWidgets.QTableWidget):
            self.cell_item.setForeground(brush)
            self.cell_item.setBackground(brush_b)
            self.table.setCellWidget(self.row, self.column, self.container)
        self.table.removeCellWidget(self.row, self.column)

    def set_cell_widget(self, item):
        invisible_brush = QtGui.QBrush(QtGui.QColor(0, 0, 0, 0))
        if is_table_colorful_edit(self.table):
            if is_cell_editable(self.table, item.row(), item.column()):
                invisible_brush = QtGui.QBrush(QtGui.QColor(*ThemeManager.editable_cell(item.tableWidget().palette())))
            else:
                invisible_brush = QtGui.QBrush(QtGui.QColor(*ThemeManager.readonly_cell(item.tableWidget().palette())))
        if isinstance(self.table, QtWidgets.QTreeWidget):
            invisible_brush = QtGui.QBrush(QtGui.QColor(0, 0, 0, 0))
            item.setForeground(self.column, invisible_brush)
            item.setBackground(self.column, invisible_brush)
            self.table.setItemWidget(item, self.column, self.container)
        if isinstance(self.table, QtWidgets.QTableWidget):
            if not self.grab_style_from_cell:
                item.setForeground(invisible_brush)
                item.setBackground(invisible_brush)
            self.table.setCellWidget(self.row, self.column, self.container)

    @property
    def item_text(self) -> str:
        current_item = self.cell_item
        if current_item:
            return current_item.text()
        return ''

    # --01.10.25

    def on_destroyed(self, *args):
        while self.destroyed_tasks:
            task, func = self.destroyed_tasks.pop(0)
            try:
                task.disconnect(func)
            except Exception as e: ...

    def on_destroyed_table(self, *args):
        try:
            self.table.removeEventFilter(self)
        except Exception as e: ...
        try:
            if self.table.viewport() is not None:
                self.table.viewport().removeEventFilter(self)
        except Exception as e: ...

        while self.destroyed_tasks_table:
            task, func = self.destroyed_tasks_table.pop(0)
            try:
                task.disconnect(func)
            except Exception as e: ...

    def _init_label_color_state(self):
        if self.mark_not_changed_item:
            self.label.setStyleSheet("color: gray;")
            prev_method = self.label.setText
            self.label.setText = lambda text: self._on_label_text_edit(text, prev_method)

    def _on_label_text_edit(self, text, prev, *args):
        try:
            if self.full_text != text:
                self.label.setStyleSheet(f"color: {self.text_color}")
            prev(text)
        except Exception as e:
            ...

    def _apply_label_bg_style(self, qc: QtGui.QColor):
        r, g, b, _ = qc.getRgb()
        luminance = 0.299 * r + 0.587 * g + 0.114 * b
        text_color = '#ffffff' if luminance < 128 else '#000000'
        self.text_color = text_color
        bg_hex = qc.name()
        style = f"background-color: {bg_hex}; color: {text_color};"
        self.label.setStyleSheet(style)
        p = self.container.palette()
        p.setColor(self.container.backgroundRole(), qc)
        self.container.setPalette(p)

    def _approx_label_width_px_by_chars(self):
        fm = QtGui.QFontMetrics(self.label.font())
        if self.txt_cut <= 0:
            return self.min_label_px
        avg = fm.averageCharWidth()
        return int(avg * self.txt_cut + fm.horizontalAdvance('..'))

    def _sum_buttons_width(self):
        if not self.buttons:
            return 0
        size = self._button_size_for_current_row()
        total = 0
        total += size * len(self.buttons)
        return total

    def _button_size_for_current_row(self):
        row_h = self.table.rowHeight(self.row)
        size = max(16, max(1, row_h))
        return size

    def _update_button_sizes(self):
        try:
            size = self._button_size_for_current_row()
            for btn in self.buttons:  # type: QtWidgets.QPushButton
                btn.setFixedSize(QtCore.QSize(size, size))
                h = self._button_size_for_current_row()
                btn.setFixedSize(QtCore.QSize(self.btn_width, h))
                btn.setFlat(True)
        except Exception as e:
            ...

    def _update_label_text(self):
        fm = QtGui.QFontMetrics(self.label.font())
        buttons_px = self._sum_buttons_width()
        col_width = self.table.columnWidth(self.column)
        available_px = max(self.min_label_px, col_width - buttons_px - self.padding)
        if available_px <= 0:
            available_px = self._approx_label_width_px_by_chars()
        elided = fm.elidedText(self.full_text, QtCore.Qt.ElideRight, available_px)
        # self.label.setText(elided)

    def _update_column_width_if_needed(self):
        fm = QtGui.QFontMetrics(self.label.font())
        desired_label_px = max(self.min_label_px, self._approx_label_width_px_by_chars())
        desired_total = desired_label_px + self._sum_buttons_width() + self.padding
        current = self.table.columnWidth(self.column)
        if current < desired_total:
            self.table.setColumnWidth(self.column, desired_total)

    def _update_sizes(self):
        self._update_button_sizes()
        if self.autoupdate_column_size:  # 26.02.2026
            self._update_label_text()
            self._update_column_width_if_needed()

    def _on_row_section_resized(self, logicalIndex, oldSize, newSize):
        if logicalIndex == self.row:
            self._update_sizes()

    def _on_column_section_resized(self, logicalIndex, oldSize, newSize):
        if logicalIndex == self.column:
            self._update_label_text()

    def _update_img(self, img_path: str, btn: QtWidgets.QPushButton):
        dir = F.sep().join([F.path_to_execut_file_c(), 'icons'])
        path_obj = pathlib.Path(img_path)
        if not path_obj.drive:
            path_obj = pathlib.Path(dir) / path_obj
        if path_obj.exists():
            icon1 = QtGui.QIcon()
            icon1.addPixmap(QtGui.QPixmap(str(path_obj.absolute())), QtGui.QIcon.Normal, QtGui.QIcon.Off)
            btn.setIcon(icon1)
            tooltip = btn.toolTip() or btn.text()
            btn.setToolTip(tooltip)
            btn.setText('')
            h = self._button_size_for_current_row()
            inset_w = max(1, self.btn_width - 4)
            inset_h = max(1, h - 4)
            btn.setIconSize(QtCore.QSize(inset_w, inset_h))

    def add_button(self, txt_button: str = '', tooltip: str = '',
                   on_clicked=None,
                   img_path: str = '',
                   cell_val: typing.Any = None,
                   ):
        """
        on_clicked (lblself:CQT.InteractiveLabelInstance,self, row, col)
        * Если передано on_clicked(
            current_object: InteractiveLabelInstance # Для взаимодействия с виджетами table,label,buttons
            row: int,
            column: int,
            cell_val: Any Дополнительный объект (по совместимости с CQT.add_btn,
        img_path=  F.sep().join([F.path_to_execut_file_c(),'icons','btn_select'])
        )
        """

        btn = QtWidgets.QPushButton(txt_button)
        btn.setFocusPolicy(QtCore.Qt.NoFocus)  # 01.10.25
        btn.setToolTip(tooltip)
        btn.setFlat(True)
        if on_clicked is not None:  # 29.08.25
            if not self.parent_self:
                if cell_val:
                    btn.clicked.connect(lambda *args: on_clicked(self, self.row, self.column, cell_val))
                else:
                    btn.clicked.connect(lambda *args: on_clicked(self, self.row, self.column))
            else:
                if cell_val:
                    btn.clicked.connect(
                        lambda *args: on_clicked(self, self.parent_self, self.row, self.column, cell_val))
                else:
                    btn.clicked.connect(lambda *args: on_clicked(self, self.parent_self, self.row, self.column))
        self.buttons_layout.addWidget(btn)
        self.buttons.append(btn)
        if isinstance(self.table, QtWidgets.QTableWidget):  # 01.10.25
            self._update_sizes()
        if img_path != '':
            self._update_img(img_path, btn)
        return btn

    def set_text(self, lbl_text: str, update_sizes=False, update_item: bool = None, emit_item_changed: bool = True):
        lbl_text = '' if lbl_text is None else str(lbl_text)
        if update_item is None:
            update_item = self.config.update_item
        self.label.setText(lbl_text)
        self.full_text = lbl_text
        if update_item:
            self._set_item_text(lbl_text, emit_item_changed=emit_item_changed)
            text = self._item_text()
        if update_sizes:
            self._update_sizes()
        if self._editing:
            self._set_editor_text(lbl_text)

    @staticmethod
    def get_interactive_label_from_cell(
            table: QtWidgets.QTableWidget,
            row: int,
            column: int
    ) -> QtWidgets.QLabel | None:
        """
        Возвращает QLabel из ячейки (row, column), если там InteractiveLabelInstance.
        Обхода таблицы нет, только прямой доступ к cellWidget.
        """

        # 1. Берем виджет ячейки
        container = table.cellWidget(row, column)
        if container is None:
            return None

        # 2. Пытаемся получить InteractiveLabelInstance через property
        inst = container.property("_interactive_label_instance")
        if inst is not None:
            lbl = getattr(inst, "label", None)
            if isinstance(lbl, QtWidgets.QLabel):
                return lbl

        # 3. Fallback: ищем QLabel в дереве container
        lbl = container.findChild(QtWidgets.QLabel)
        if isinstance(lbl, QtWidgets.QLabel):
            return lbl

        return None


# 16.07.25 ++

def add_interactive_label(
        table: QtWidgets.QTableWidget,
        row: int,
        column: int,
        text: str = '',
        txt_cut: int = 15,
        min_label_px: int = 40,
        btn_width: int = 20,
        mark_not_changed_item: bool = True,
        parent_self: typing.Any = None,
        grab_style_from_cell: bool = False,
        autoupdate_column_size: bool = True,
        make_label_opacity: bool = False,
        editable: bool = False,
        editor_config: InteractiveLabelEditorConfig = InteractiveLabelEditorConfig()
) -> InteractiveLabelInstance:
    """
    Пример использования
    widget = CQT.add_interactive_label(
        table=self.ui.tbl_pl_add_poz,               # Таблица для размещения label
        row=0,                                      # Строка таблицы
        column=nk_sort_c,                           # Колонка таблицы
        text=current_type_text,                     # Текст для label (Если не задан берется из ячейки QTableWidgetItem)
        txt_cut=14,                                 # До какого символа обрезать текст(Если не задан задается textWrapped)
        btn_width=25,                               # Ширина кнопок
        editable=True,                              # Сделать ячейку редактируемой
        editor_config=CQT.InteractiveLabelEditorConfig(                                 # Заполнить конфигурацию редактора (см. докстринг Cust_Qt.InteractiveLabelEditorConfig)
                on_begin=lambda instance, i_row, i_col: print(f'BEGIN: {i_row}'),       # Функция перед редактированием (self, row, col)
                on_commit=lambda instance, i_row, i_col, new_value, old_value: False,   # Функция валидатор значения (отклонить return False)
                on_cancel=lambda instance, i_row, i_col: print(f'CANCEL: {i_row}'),     # Функция при отмене редактирования
                on_after_commit=lambda instance, i_row, i_col, new_value, old_value: print(f'AFTER COMMIT: {i_row}'))) # Функция при успешном редактировании
    )

    widget.add_button(
        txt_button='✏️',                            # Текст кнопки
        on_clicked=on_clicked,                      # Обработчик клика по кнопк
        tooltip='Редактировать',                    # tooltip кнопки
        img_path='btn_add_zamech'                   # Ссылка на изображение (Если задано без префикса диска C://,
                                                       то базовой папкой задается ./icons
    )

    widget.make_editable()                          # Сделать ячейку редактируемой
    widget.start_edit()                             # Перейти в режим редактора

    widget.add_button(txt_button='x', on_clicked=print, tooltip='Удалить')
    widget.add_button(txt_button='...', on_clicked=print, tooltip='...', img_path='btn_add_zamech')
    """

    inst = InteractiveLabelInstance(table, row, column, text,
                                    txt_cut=txt_cut,
                                    min_label_px=min_label_px,
                                    btn_width=btn_width,
                                    mark_not_changed_item=mark_not_changed_item,
                                    parent_self=parent_self, autoupdate_column_size=autoupdate_column_size,
                                    editor_config=editor_config, make_label_opacity=make_label_opacity,
                                    grab_style_from_cell=grab_style_from_cell)
    if editable:
        inst.make_editable()
    return inst
#01.07.26 --

#+++29.08.25
class LinkDialog(QtWidgets.QDialog):
    def __init__(self, parent=None,
                 placeholder="http://srv-1c:8088/ERP/#e1cib/data/.../?ref=846800d861dd2b4a11ed131c12a92ef4",
                 validate_ref_func=None):
        super().__init__(parent)
        self.validate_ref_func = validate_ref_func
        self.setWindowTitle("Вставьте ссылку")
        self.setMinimumWidth(520)
        self.ref_value = None
        self._current_reply = None
        self.hint_label = QtWidgets.QLabel("Введите URL вида номенклатуры.\n"
                                 "Для этого необходимо:\n"
                                 "1. В 1С кликнуть правой кнопкой мыши по виду номенклатуры\n"
                                 "2. В контекстном меню выбрать пункт 'Получить ссылку'\n"
                                 "3. Данную ссылку вставить в поле ввода МЕС")
        self.hint_label.setWordWrap(True)

        self.url_edit = QtWidgets.QLineEdit()
        self.url_edit.setPlaceholderText(placeholder)
        self.url_edit.setClearButtonEnabled(True)
        self.url_edit.setMinimumHeight(28)
        self.url_edit.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Fixed)

        self.info_label = QtWidgets.QLabel("")
        self.info_label.setWordWrap(True)
        self.info_label.setStyleSheet("color: #333;")
        self.info_label.setMinimumHeight(36)

        self.cancel_btn = QtWidgets.QPushButton("Отмена")
        self.confirm_btn = QtWidgets.QPushButton("Подтвердить")
        self.confirm_btn.setEnabled(False)

        btn_layout = QtWidgets.QHBoxLayout()
        btn_layout.addSpacerItem(QtWidgets.QSpacerItem(10, 10, QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Minimum))
        btn_layout.addWidget(self.cancel_btn)
        btn_layout.addWidget(self.confirm_btn)

        main_layout = QtWidgets.QVBoxLayout()
        main_layout.addWidget(self.hint_label)
        main_layout.addWidget(self.url_edit)
        main_layout.addWidget(self.info_label)
        main_layout.addLayout(btn_layout)
        self.setLayout(main_layout)

        self.url_edit.textEdited.connect(self.on_text_edited)
        self.url_edit.returnPressed.connect(self.on_return_pressed)
        self.cancel_btn.clicked.connect(self.reject)
        self.confirm_btn.clicked.connect(self.on_confirm)

        self.url_edit.setFocus()
        self.data = None

    def on_text_edited(self, text: str):
        text = text.strip()
        self.confirm_btn.setEnabled(False)
        self.info_label.setText("")
        self.ref_value = None

        if self._current_reply is not None:
            try:
                self._current_reply.abort()
            except Exception:
                pass
            self._current_reply = None

        if not text:
            return
        parsed = urllib.parse.urlparse(text)
        if parsed.scheme.lower() not in ("http", "https"):
            text = f"http://{text}"
            parsed = urllib.parse.urlparse(text)
        qs = urllib.parse.parse_qs(parsed.query, keep_blank_values=True)
        ref_list = qs.get("ref")
        if not ref_list:
            frag = parsed.fragment or ""
            if "?" in frag:
                frag_query = frag.split("?", 1)[1]
                qs2 = urllib.parse.parse_qs(frag_query, keep_blank_values=True)
                ref_list = qs2.get("ref")
            else:
                qs2 = urllib.parse.parse_qs(frag, keep_blank_values=True)
                ref_list = qs2.get("ref")

        if not ref_list or not ref_list[0].strip():
            self.info_label.setText("Вставлен некорректный url")
            return
        ref_value = ref_list[0].strip()
        ref_key = F.restore_uuid_from_client_1C_reference(ref_value)
        if not ref_key:
            return
        if self.validate_ref_func is not None:
            self.data = self.validate_ref_func(self.info_label, ref_key)
            self.confirm_btn.setEnabled(bool(self.data))

    def on_return_pressed(self):
        if self.confirm_btn.isEnabled():
            self.on_confirm()

    def on_confirm(self):
        if self.data is None:
            return
        self.accept()
#----29.08.25



def inspect_clipboard() -> str:
    """Возвращает тип содержимого буфера: 'files' | 'image' | 'text' | 'empty'."""
    mime = QtWidgets.QApplication.clipboard().mimeData()
    if mime.hasUrls():
        return 'files'
    if mime.hasImage():
        return 'image'
    if mime.hasHtml() or mime.hasText():
        return 'text'
    return 'empty'


def get_clipboard_files() -> list[str]:
    """Список путей, если в буфере файлы (CF_HDROP)."""
    mime = QtWidgets.QApplication.clipboard().mimeData()
    if mime.hasUrls():
        return [url.toLocalFile() for url in mime.urls() if url.toLocalFile()]
    return []


def get_clipboard_image() -> QtGui.QImage | None:
    """QImage, если в буфере картинка (скриншот, CF_DIB и т.п.)."""
    mime = QtWidgets.QApplication.clipboard().mimeData()
    if mime.hasImage():
        image = QtWidgets.QApplication.clipboard().image()
        if not image.isNull():
            return image
    return None


def get_clipboard_text() -> dict:
    """html/text, если в буфере текстовый контент (из Word, браузера и т.п.)."""
    mime = QtWidgets.QApplication.clipboard().mimeData()
    result = {}
    if mime.hasHtml():
        result['html'] = mime.html()
    if mime.hasText():
        result['text'] = mime.text()
    return result


# --------------------------------------------------
# диспетчер
# --------------------------------------------------

_CLIPBOARD_GETTERS = {
    'files': get_clipboard_files,
    'image': get_clipboard_image,
    'text':  get_clipboard_text,
}


def get_clipboard_data() -> tuple[str, typing.Any]:
    """
    Единая точка входа.
    Возвращает (kind, data), где data зависит от kind:
        'files' -> list[str]
        'image' -> QImage
        'text'  -> dict {'html':..., 'text':...}
        'empty' -> None
    """
    kind = inspect_clipboard()
    getter = _CLIPBOARD_GETTERS.get(kind)
    return kind, getter() if getter else None

def qimage_to_binary(image: QtGui.QImage, fmt: str = 'PNG', output_b64_string: bool = False)->bytes:
    """
    Конвертирует QImage в бинарные данные без сохранения на диск.

    :param image: QImage из буфера обмена
    :param fmt: 'PNG' (без потерь, рекомендуется для скриншотов) или 'JPG'/'BMP'
    :param output_b64_string: если True — вернёт base64 строку (как в load_file_convert_to_binary)
    """
    buffer = QtCore.QBuffer()
    buffer.open(QtCore.QIODevice.WriteOnly)
    image.save(buffer, fmt)
    blob = bytes(buffer.data())
    buffer.close()

    if output_b64_string:
        return F.base64.b64encode(blob).decode('utf-8')
    return blob

_OVERLAY_DATA = {}

def apply_frame_overlay(frame: QtWidgets.QFrame,
                        rgba=(0, 0, 0, 100)):
    if frame not in _OVERLAY_DATA:
        _OVERLAY_DATA[frame] = (
            frame.palette(),
            frame.autoFillBackground(),
        )

    parent = frame.parentWidget()
    if parent is None:
        return

    pixmap = parent.grab(frame.geometry())

    painter = QtGui.QPainter(pixmap)
    painter.fillRect(pixmap.rect(), QtGui.QColor(*rgba))
    painter.end()

    palette = QtGui.QPalette(frame.palette())
    palette.setBrush(QtGui.QPalette.Window, QtGui.QBrush(pixmap))
    frame.setPalette(palette)
    frame.setAutoFillBackground(True)
    frame.update()


def clear_frame_overlay(frame: QtWidgets.QFrame):
    old = _OVERLAY_DATA.pop(frame, None)
    if old is None:
        return

    palette, autofill = old
    frame.setPalette(palette)
    frame.setAutoFillBackground(autofill)
    frame.update()