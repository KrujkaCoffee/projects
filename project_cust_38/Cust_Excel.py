import codecs
import copy
import json
import math
import os
import re
import tempfile
from builtins import range
from contextlib import suppress
from datetime import datetime
from functools import cache, wraps
from io import BytesIO
from itertools import chain
from pathlib import Path
from shutil import copyfileobj
from typing import Generator, Iterable, Any
from xml.etree import ElementTree as ET
from xml.parsers import expat
from xml.sax.saxutils import escape, quoteattr
from zipfile import BadZipFile, ZIP64_LIMIT, ZIP_DEFLATED, ZipFile

import openpyxl as xlo
from openpyxl import Workbook, load_workbook
from openpyxl.cell import WriteOnlyCell
from openpyxl.utils import get_column_letter
from openpyxl.styles import Alignment, Font, Border, Side
import sys, time, traceback

#https://programmersought.com/article/81673784973/

BORDER_DICT = {'xlEdgeLeftAll': 1,  # Left edge of each cell in range, not in enumeration docs
                       'xlEdgeRightAll': 2,  # Right edge of each cell in range, not in enumeration docs
                       'xlEdgeTopAll': 3,  # Top edge of each cell in range, not in enumeration docs
                       'xlEdgeBottomAll': 4,  # Bottom edge of each cell in range, not in enumeration docs
                       'xlDiagonalDown': 5,
                       # Border running from the upper-left corner to the lower-right of each cell in the range.
                       'xlDiagonalUp': 6,
                       # Border running from the lower-left corner to the upper-right of each cell in the range.
                       'xlEdgeLeft': 7,  # Border at the left edge of the range.
                       'xlEdgeTop': 8,  # Border at the top of the range.
                       'xlEdgeBottom': 9,  # Border at the bottom of the range.
                       'xlEdgeRight': 10,  # Border at the right edge of the range.
                       'xlInsideVertical': 11,
                       # Vertical borders for all the cells in the range except borders on the outside of the range.
                       'xlInsideHorizontal': 12}  # Horizontal borders for all cells in the range except borders on the outside of the range.



def spis_listov(wb):
    rez = []
    for i in range(0,wb.sheets.count):
        rez.append(wb.sheets[i].name)
    return rez

def read_file(book,list_name:str|None=None,r1=1,r2='*',c1=1,c2='*'):
    def lastRC_xlo(ws):
        return [ws.max_row, ws.max_column]

    def RangeValue(sheet, startRow, endRow, startCol, endCol ):
        rangeSelected = []
        # Loops through selected Rows
        for i in range(startRow, endRow + 1, 1):
            # Appends the row to a RowSelected list
            rowSelected = []
            for j in range(startCol, endCol + 1, 1):
                rowSelected.append(sheet.cell(row=i, column=j).value)
            # Adds the RowSelected List and nests inside the rangeSelected
            rangeSelected.append(rowSelected)
        return rangeSelected
    
    workbook = xlo.load_workbook(book)
    if list_name is None:
        names = workbook.sheetnames
        list_name = names[0]
    worksheet = workbook.get_sheet_by_name(list_name)


    r,c = lastRC_xlo(worksheet)
    if r2 == '*':
        r2 = r 
    if c2 == '*':
        c2 = c 
    rez = RangeValue(worksheet, r1,r2,c1,c2)
    #XL.App().visible = True
    return rez





def lastRow(sheet, col=1):
    """ Find the last row in the worksheet that contains data.

    idx: Specifies the worksheet to select. Starts counting from zero.

    workbook: Specifies the workbook

    col: The column in which to look for the last cell containing data.
    """

    lwr_r_cell = sheet.cells.last_cell      # lower right cell
    lwr_row = lwr_r_cell.row             # row of the lower right cell
    lwr_cell = sheet.range((lwr_row, col))  # change to your specified column

    if lwr_cell.value is None:
        lwr_cell = lwr_cell.end('up')    # go up untill you hit a non-empty cell

    return lwr_cell.row

def ogran(spis):
    if spis == [[]]:
        return ['']
    for i in range(len(spis)):
        for j in range(len(spis[i])):
            if type(spis[i][j]) != type('1') and type(spis[i][j]) != type(1) : 
                spis[i][j] = str(spis[i][j])
            if type(spis[i][j]) == type("1"):
                if spis[i][j].count('\n') > 200:
                    spis[i][j] = spis[i][j].replace('\n', ' ')
                if len(spis[i][j]) > 320:
                    spis[i][j] = spis[i][j][:320]
                if spis[i][j] != '':
                    if spis[i][j][0] == '=':
                        spis[i][j] = "'" + spis[i][j]
    return spis

def zap_spis(spisok,putf,wb_name,ws_name,row,column,autofit=True, zag_bold=True,orient_g_v = 'v',return_putf=False):
    import xlwings as XL
    import project_cust_38.Cust_Functions as F

    spisok = ogran(spisok)
    if '.xlsx' not in wb_name:
        raise ValueError
    if not F.existence_file_c(putf):
        F.create_dir_c(putf)
    file_path = putf + F.sep() + F.clear_row_for_file_name_c(wb_name)
    if F.existence_file_c(file_path):
        try:
            F.delete_file_c(file_path)
        except:
            print('Файл занят')
            return False
    try:

        app = XL.App(visible=False, add_book=True)
        #if F.existence_file_c(file_path) == False:
        #    #wb = app.books.add()
        #    #wb.save(path=file_path)
        #    #wb.close()
        wb = app.books.add()
        if ws_name not in spis_listov(wb):
           wb.sheets.add(name=ws_name)
        sheet = wb.sheets[ws_name]
        sheet[row, column].options(expand='table').value = spisok
        rng = sheet[row:row + len(spisok), column:column + len(spisok[0])]
        rng.api.Borders.LineStyle = 1
        if zag_bold:
           rng2 = sheet[row:row +1, column:column+len(spisok[0])]
           rng2.api.Font.Bold = True
    
        if autofit:
           for ws in wb.sheets:
               ws.autofit(axis="columns")
        if orient_g_v == 'v':
           sheet.page_setup.api._inner.Orientation = 1.0
        else:
           sheet.page_setup.api._inner.Orientation = 2.0
        wb.save(path=file_path)
        wb.close()
        app.kill()
        rez = True

    except:
        print('Ошибка экспорта в ексель')
        rez = False
    finally:
        try:
            wb.close()
        except:
            pass
        try:
            app.kill()
        except:
            pass
    if return_putf and rez == True:# для версии 3.14.7 питона
        return file_path
    return rez
    
def pechat_table(spisok,row,column, orient_g_v = 'v', zag_bold = True, otstup_l=5.0, otstup_r=5.0,otstup_v=5.0,otstup_n=5.0,zoom=100,copies=1):
    import xlwings as XL

    #file_path = F.put_po_umolch() + F.sep() + "wb_tmp"
    app = XL.App(visible=False, add_book=False)
    wb = app.books.add()
    wb.sheets.add(name='ws_name')
    sheet = wb.sheets['ws_name']
    sheet[row, column].options(expand='table').value = spisok
    sheet[row:row+ len(spisok), column:column+len(spisok[0])].columns.autofit()
    rng = sheet[row:row+ len(spisok), column:column+len(spisok[0])]
    rng.api.Borders.LineStyle = 1

    if zag_bold:
        rng2 = sheet[row:row +1, column:column+len(spisok[0])]
        rng2.api.Font.Bold = True

    if orient_g_v == 'v':
        sheet.page_setup.api._inner.Orientation = 1.0
    else:
        sheet.page_setup.api._inner.Orientation = 2.0

    sheet.page_setup.api._inner.LeftMargin = otstup_l
    sheet.page_setup.api._inner.TopMargin = otstup_v
    sheet.page_setup.api._inner.RightMargin = otstup_r
    sheet.page_setup.api._inner.BottomMargin=otstup_n
    sheet.page_setup.api._inner.Zoom = zoom

    rng.api.PrintOut(Copies=copies)

    #wb.save()
    wb.close()
    app.quit()

_EXCEL_ILLEGAL_CHARS_RE = re.compile(r'[\x00-\x08\x0B-\x0C\x0E-\x1F]')


def clean_text_for_excel(value, *, replacement: str = " "):
    """ подготовка значения для записи в Excel/openpyxl."""
    if value is None:
        return None

    if not isinstance(value, str):
        return value

    text = value.replace('\r\n', '\n').replace('\r', '\n')
    text = _EXCEL_ILLEGAL_CHARS_RE.sub(replacement, text)

    text = text.replace('\ufeff', '')      # BOM
    text = text.replace('\u00A0', ' ')     # неразрывный пробел

    return text


def _with_progress(function):
    @cache
    def decorated():
        from project_cust_38.Cust_progressBar import progress_decorator

        return progress_decorator(function)

    @wraps(function)
    def call(*args, **kwargs):
        return decorated()(*args, **kwargs)

    return call


@_with_progress
def save_table_colour(tbl,putf:str,wb_name_wout_exe:str,ws_name:str,row:int=1,column:int=1,hat:list=None,wo_hide_rows_cols=False,print_hat_tbl=True,hook_prog_bar=None):
    import xlwings as XL
    import project_cust_38.Cust_Functions as F

    wb_name = wb_name_wout_exe + ".xlsx"
    file_path = putf + F.sep() + F.clear_row_for_file_name_c(wb_name)
    if F.existence_file_c(file_path):
        try:
            F.delete_file_c(file_path)
        except:
            print('Файл занят')
            return False
    
    app = XL.App(visible=False, add_book=True)
    #if F.existence_file_c(file_path) == False:
    #    #wb = app.books.add()
    #    #wb.save(path=file_path)
    #    #wb.close()
    wb = app.books.add()
    if ws_name not in spis_listov(wb):
       wb.sheets.add(name=ws_name)
    sheet = wb.sheets[ws_name]
    hook_prog_bar.set(0)
    hook_prog_bar.text('Обработка Заголовков')
    if isinstance(hat,list):
        row_tmp = copy.deepcopy(row)
        column_tmp = copy.deepcopy(column)
        for j in range(len(hat[0])):
            for i in range(len(hat)):
                font = sheet.range((row_tmp + i, column_tmp + j)).font
                font.size = 10
                font.bold = True
                val = hat[i][j]
                sheet.range((row_tmp + i, column_tmp + j)).value = clean_text_for_excel(val)
                sheet.range((row_tmp + i, column_tmp + j)).api.WrapText = True
        row+=len(hat)+2

    row_tmp = copy.deepcopy(row)+1
    column_tmp = copy.deepcopy(column)
    if print_hat_tbl == False:
        row_tmp -= 1
    koef_hide = 0
    for i in range(tbl.rowCount()):
        hook_prog_bar.set(5 + round(i/tbl.rowCount()*20))
        hook_prog_bar.text('Обработка Горизонтальнго заголовка')
        rowHeight =int(tbl.rowHeight(i)*0.768)
        if rowHeight > 255:
            rowHeight = 255
        if wo_hide_rows_cols:  
            if tbl.isRowHidden(i) or tbl.rowHeight(i) <= 1:
                #sheet.range((row_tmp, column_tmp + j)).column_width = 0
                koef_hide +=1
                continue
        
        sheet.range((row_tmp + i-koef_hide, column_tmp)).row_height = rowHeight
        if tbl.verticalHeaderItem(i) == None:
            sheet.range((row_tmp + i-koef_hide, column_tmp)).value = ''

        else:
            name_head_row = tbl.verticalHeaderItem(i).text()
            item = tbl.verticalHeaderItem(i)
            font = item.font()
            col_obj = item.foreground()
            r, g, b, a = col_obj.color().getRgb()
            size = font.pointSize()
            bold = font.bold()

            sheet.range((row_tmp + i - koef_hide, column_tmp)).value = clean_text_for_excel(name_head_row)
            sheet.range((row_tmp + i - koef_hide, column_tmp)).api.WrapText = True
            #sheet.Range((row_tmp + i, column_tmp)).color = (r, g, b)

            font = sheet.range((row_tmp + i-koef_hide, column_tmp)).font
            font.color = (r, g, b)
            font.size = size
            font.bold = bold

    row_tmp = copy.deepcopy(row)
    column_tmp = copy.deepcopy(column) + 1
    if tbl.verticalHeaderItem(0) == None:
        column_tmp -=1
    koef_hide = 0
    for j in range(tbl.columnCount()):
        hook_prog_bar.set(25 + round(j/tbl.columnCount()*20))
        hook_prog_bar.text('Обработка Вертиклаьного заголовка')
        if wo_hide_rows_cols:
            if tbl.isColumnHidden(j) or tbl.columnWidth(j) <= 1:
                #sheet.range((row_tmp, column_tmp + j)).column_width = 0
                koef_hide+=1
                continue

        column_width = px2ch(tbl.columnWidth(j))
        if column_width > 255:
            column_width = 255
        if column_width < 2:
            column_width = 2
        sheet.range((row_tmp, column_tmp + j-koef_hide)).column_width = column_width

        if tbl.horizontalHeaderItem(j) == None or print_hat_tbl==False:
            sheet.range((row_tmp, column_tmp + j-koef_hide)).value = ''


        else:
            name_head_col = tbl.horizontalHeaderItem(j).text()
            item = tbl.horizontalHeaderItem(j)
            font = item.font()
            col_obj = item.foreground()
            r, g, b, a = col_obj.color().getRgb()
            size = font.pointSize()
            bold = font.bold()
            sheet.range((row_tmp,column_tmp+j-koef_hide)).value = clean_text_for_excel(name_head_col)
            sheet.range((row_tmp,column_tmp+j-koef_hide)).api.WrapText = True
            #sheet.Range((row_tmp + i, column_tmp)).color = (r, g, b)

            font = sheet.range((row_tmp, column_tmp+j-koef_hide)).font
            font.color = (r, g, b)
            font.size = size
            font.bold = bold

    row_tmp = copy.deepcopy(row) +1
    column_tmp = copy.deepcopy(column) + 1

    if print_hat_tbl == False:
        row_tmp -= 1
    if tbl.verticalHeaderItem(0) == None:
        column_tmp -=1
    column_counter = 0
    koef_hide_c =0
    for j in range(tbl.columnCount()):

        if wo_hide_rows_cols:
            if tbl.isColumnHidden(j) or tbl.columnWidth(j) <= 1:
                koef_hide_c+=1
                continue
        column_counter += 1
        row_counter = 0
        koef_hide = 0
        for i in range(tbl.rowCount()):
            hook_prog_bar.set(45 + round((tbl.rowCount()*j+i) / (tbl.columnCount()*tbl.rowCount()) * 50))
            hook_prog_bar.text('Обработка таблицы')
            if wo_hide_rows_cols:
                if tbl.isRowHidden(i) or tbl.rowHeight(i) <= 1:
                    koef_hide +=1
                    continue
            row_counter+=1
            if tbl.item(i, j) == None:
                #sheet.range((row_tmp+i-koef_hide, column_tmp + j)).value = ''
                pass
            else:
                item = tbl.item(i, j)
                font = item.font()
                col_obj = item.foreground()
                r, g, b, a = col_obj.color().getRgb()
                size = font.pointSize()
                bold = font.bold()
                font = sheet.range((row_tmp+i-koef_hide, column_tmp + j -koef_hide_c)).font
                font.color = (r, g, b)
                font.size = size
                font.bold = bold

                val = tbl.item(i, j).text()
                r, g, b, a =item.background().color().getRgb()
                if F.is_numeric(val):
                    if isinstance(F.valm(val) ,int):
                        try:
                            sheet.range((row_tmp+i-koef_hide, column_tmp + j)).number_format = '0'
                        except:
                            pass
                    else:
                        try:
                            sheet.range((row_tmp+i-koef_hide, column_tmp + j)).number_format = '0.00'
                        except:
                            pass
                else:
                    sheet.range((row_tmp+i-koef_hide, column_tmp + j)).number_format = "@"
                sheet.range((row_tmp+i-koef_hide, column_tmp + j-koef_hide_c)).value = clean_text_for_excel(val)
                sheet.range((row_tmp+i-koef_hide, column_tmp + j-koef_hide_c)).api.WrapText = True
                if r==g==b==0:
                    pass
                else:
                    sheet.range((row_tmp+i-koef_hide, column_tmp + j-koef_hide_c)).color = (r, g, b)
                # sheet.Range((row_tmp + i, column_tmp)).color = (r, g, b)
    hook_prog_bar.set(100)
    hook_prog_bar.text('сохранение')
    row_tmp = copy.deepcopy(row) + 1
    column_tmp = copy.deepcopy(column) + 1
    if print_hat_tbl == False:
        row_tmp -= 1
    if tbl.verticalHeaderItem(0) == None:
        column_tmp -=1


    

    def set_border(rng,type,weigth,color):
        rng.api.Borders(type).Weight = weigth+1
        rng.api.Borders(type).Color = color


    rng = sheet.range((row_tmp, column_tmp), (row_tmp + row_counter - 1, column_tmp + column_counter - 1))


    if 'custBorderInfo' in tbl.__dict__:
        custBorderInfo = tbl.custBorderInfo
        for i in range(row_tmp-1, row_tmp + row_counter-1):
            for j in range(column_tmp-1, column_tmp + column_counter-1):
                rng = sheet.range((i+1, j+1))
                if custBorderInfo.thick_out > 0:
                    if (i,j) in custBorderInfo.filled_bottom:
                        set_border(rng, 9, custBorderInfo.thick_out, custBorderInfo.color_out.rgb())
                    if (i,j) in custBorderInfo.filled_left:
                        set_border(rng, 7, custBorderInfo.thick_out, custBorderInfo.color_out.rgb())
                    if (i,j) in custBorderInfo.filled_right:
                        set_border(rng, 10, custBorderInfo.thick_out, custBorderInfo.color_out.rgb())
                    if (i,j) in custBorderInfo.filled_top:
                        set_border(rng, 8, custBorderInfo.thick_out, custBorderInfo.color_out.rgb())
                if custBorderInfo.thick_in > 0:
                    if (i,j) in custBorderInfo.inside_right:
                        set_border(rng, 10, custBorderInfo.thick_in, custBorderInfo.color_in.rgb())
                    if (i,j) in custBorderInfo.inside_top:
                        set_border(rng, 8, custBorderInfo.thick_in, custBorderInfo.color_in.rgb())
    else:
        format_borders(rng, 2, color_str='133,133,133')

    wb.save(path=file_path)
    wb.close()
    app.kill()
    rez = file_path
    #except:
    #    print('Ошибка экспорта в ексель')
    #    rez = False
    #finally:
    #    try:
    #        wb.close()
    #    except:
    #        pass
    #    try:
    #        app.kill()
    #    except:
    #        pass
    #    return rez
    return rez


def save_table_colour_openpyxl(tbl, putf: str, wb_name_wout_exe: str, ws_name: str, row: int = 1, column: int = 1,
                               hat: list = None, wo_hide_rows_cols=False, print_hat_tbl=True, hook_prog_bar=None):
    import openpyxl
    from openpyxl.styles import Alignment, Font, PatternFill, Border, Side
    import project_cust_38.Cust_Functions as F

    wb_name = wb_name_wout_exe + ".xlsx"
    file_path = putf + F.sep() + F.clear_row_for_file_name_c(wb_name)
    print(file_path)
    if F.existence_file_c(file_path):
        try:
            F.delete_file_c(file_path)
        except:
            print('Файл занят')
            return False
    workbook = openpyxl.Workbook()
    sheet = workbook.active

    if isinstance(hat, list):
        row_tmp = copy.deepcopy(row)
        column_tmp = copy.deepcopy(column)
        for j in range(len(hat[0])):
            for i in range(len(hat)):
                font = sheet.range((row_tmp + i, column_tmp + j)).font
                val = hat[i][j]

                cell = sheet.cell(row=row_tmp + i, column=column_tmp + j)
                cell.font = Font(
                    size=10,
                    bold=True,
                    name='Arial'
                )
                cell.value = clean_text_for_excel(val)
                cell.alignment = Alignment(wrap_text=True, horizontal='center')
                # font.size = 10
                # font.bold = True
                # sheet.range((row_tmp + i, column_tmp + j)).value = val
                # sheet.range((row_tmp + i, column_tmp + j)).api.WrapText = True
        row += len(hat) + 2

    row_tmp = copy.deepcopy(row) + 1
    column_tmp = copy.deepcopy(column)
    if print_hat_tbl == False:
        row_tmp -= 1
    koef_hide = 0
    for i in range(tbl.rowCount()):
        rowHeight = int(tbl.rowHeight(i) * 0.768)
        if rowHeight > 255:
            rowHeight = 255
        if wo_hide_rows_cols:
            if tbl.isRowHidden(i) or tbl.rowHeight(i) <= 1:
                # sheet.range((row_tmp, column_tmp + j)).column_width = 0
                koef_hide += 1
                continue
        row_index = row_tmp + i - koef_hide
        sheet.row_dimensions[row_index].height = rowHeight
        # sheet.range((row_tmp + i - koef_hide, column_tmp)).row_height = rowHeight
        if tbl.verticalHeaderItem(i) == None:
            row_index = row_tmp + i - koef_hide
            sheet.cell(row=row_index, column=column_tmp, value='')
        else:
            name_head_row = tbl.verticalHeaderItem(i).text()
            item = tbl.verticalHeaderItem(i)
            font = item.font()
            col_obj = item.foreground()
            r, g, b, a = col_obj.color().getRgb()
            size = font.pointSize()
            bold = font.bold()
            cell = sheet.cell(row=row_tmp + i - koef_hide, column=column_tmp)
            cell.value = clean_text_for_excel(name_head_row)
            cell.alignment = Alignment(wrap_text=True)
            font_color = f"{r:02X}{g:02X}{b:02X}"
            cell.font = Font(size=size, bold=bold, color=font_color, name='Arial')

    row_tmp = copy.deepcopy(row)
    column_tmp = copy.deepcopy(column) + 1
    if tbl.verticalHeaderItem(0) == None:
        column_tmp -= 1
    koef_hide = 0
    for j in range(tbl.columnCount()):
        if wo_hide_rows_cols:
            if tbl.isColumnHidden(j) or tbl.columnWidth(j) <= 1:
                # sheet.range((row_tmp, column_tmp + j)).column_width = 0
                koef_hide += 1
                continue

        column_width = px2ch(tbl.columnWidth(j))
        if column_width > 255:
            column_width = 255
        if column_width < 2:
            column_width = 2
        # sheet.range((row_tmp, column_tmp + j - koef_hide)).column_width = column_width

        column_index = column_tmp + j - koef_hide
        sheet.column_dimensions[sheet.cell(row=1, column=column_index).column_letter].width = column_width
        if tbl.horizontalHeaderItem(j) == None or print_hat_tbl == False:
            sheet.cell(row=row_tmp, column=column_tmp + j - koef_hide, value='')
        else:
            name_head_col = tbl.horizontalHeaderItem(j).text()
            item = tbl.horizontalHeaderItem(j)
            font = item.font()
            col_obj = item.foreground()
            r, g, b, a = col_obj.color().getRgb()
            size = font.pointSize()
            bold = font.bold()
            row_index = row_tmp
            column_index = column_tmp + j - koef_hide
            cell = sheet.cell(row=row_index, column=column_index)
            cell.value = clean_text_for_excel(name_head_col)
            cell.alignment = Alignment(wrap_text=True)
            font_color = f"{r:02X}{g:02X}{b:02X}"
            cell.font = Font(color=font_color, size=size, bold=bold, name='Arial')

    row_tmp = copy.deepcopy(row) + 1
    column_tmp = copy.deepcopy(column) + 1

    if print_hat_tbl == False:
        row_tmp -= 1
    if tbl.verticalHeaderItem(0) == None:
        column_tmp -= 1
    column_counter = 0
    koef_hide_c = 0
    for j in range(tbl.columnCount()):

        if wo_hide_rows_cols:
            if tbl.isColumnHidden(j) or tbl.columnWidth(j) <= 1:
                koef_hide_c += 1
                continue
        column_counter += 1
        row_counter = 0
        koef_hide = 0
        for i in range(tbl.rowCount()):
            if wo_hide_rows_cols:
                if tbl.isRowHidden(i) or tbl.rowHeight(i) <= 1:
                    koef_hide += 1
                    continue
            row_counter += 1
            if tbl.item(i, j) == None:
                # sheet.range((row_tmp+i-koef_hide, column_tmp + j)).value = ''
                pass
            else:
                item = tbl.item(i, j)
                font = item.font()
                col_obj = item.foreground()
                r, g, b, a = col_obj.color().getRgb()
                size = font.pointSize()
                bold = font.bold()
                row_index = row_tmp + i - koef_hide
                column_index = column_tmp + j - koef_hide_c
                cell = sheet.cell(row=row_index, column=column_index)
                font_color = f"{r:02X}{g:02X}{b:02X}"
                cell.font = Font(color=font_color, size=size, bold=bold, name='Arial')
                val = tbl.item(i, j).text()
                r, g, b, a = item.background().color().getRgb()
                if F.is_numeric(val):
                    if isinstance(F.valm(val), int):
                        try:
                            sheet.cell(row=row_index, column=column_index).number_format = '0'
                        except:
                            pass
                    else:
                        try:
                            sheet.cell(row=row_index, column=column_index).number_format = '0.00'
                        except:
                            pass
                else:
                    sheet.cell(row=row_index, column=column_index).number_format = '@'
                cell.value = clean_text_for_excel(val)
                cell.font = Font(color=font_color, size=size, bold=bold, name='Arial')
                cell.alignment = Alignment(wrap_text=True)
                if r == g == b == 0:
                    pass
                else:
                    fill_color = f"{r:02X}{g:02X}{b:02X}"
                    sheet.cell(row=row_index, column=column_index).fill = PatternFill(start_color=fill_color, end_color=fill_color, fill_type="solid")
    row_tmp = copy.deepcopy(row) + 1
    column_tmp = copy.deepcopy(column) + 1
    if print_hat_tbl == False:
        row_tmp -= 1
    if tbl.verticalHeaderItem(0) == None:
        column_tmp -= 1

    def set_border(rng, type, weigth, color):
        rng.api.Borders(type).Weight = weigth + 1
        rng.api.Borders(type).Color = color

    # rng = sheet.range((row_tmp, column_tmp), (row_tmp + row_counter - 1, column_tmp + column_counter - 1))

    if 'custBorderInfo' in tbl.__dict__:
        custBorderInfo = tbl.custBorderInfo
        for i in range(row_tmp - 1, row_tmp + row_counter - 1):
            for j in range(column_tmp - 1, column_tmp + column_counter - 1):
                cell = sheet.cell(row=i + 1, column=j + 1)
                border = Border()
                out_ = "{:02X}{:02X}{:02X}{:02X}".format(
                    custBorderInfo.color_out.alpha(), custBorderInfo.color_out.red(), custBorderInfo.color_out.green(), custBorderInfo.color_out.blue()
                )
                in_ = "{:02X}{:02X}{:02X}{:02X}".format(
                    custBorderInfo.color_in.alpha(), custBorderInfo.color_in.red(), custBorderInfo.color_in.green(), custBorderInfo.color_in.blue()
                )

                if custBorderInfo.thick_out > 0:
                    if (i, j) in custBorderInfo.filled_bottom:
                        border.bottom = Side(style='thick', color=out_)
                    if (i, j) in custBorderInfo.filled_left:
                        border.left = Side(style='thick', color=out_)
                    if (i, j) in custBorderInfo.filled_right:
                        border.right = Side(style='thick', color=out_)
                    if (i, j) in custBorderInfo.filled_top:
                        border.top = Side(style='thick', color=out_)

                if custBorderInfo.thick_in > 0:
                    if (i, j) in custBorderInfo.inside_right:
                        border.right = Side(style='thin', color=in_)
                    if (i, j) in custBorderInfo.inside_top:
                        border.top = Side(style='thin', color=in_)
                cell.border = border

    else:
        rng = sheet.iter_rows(min_row=row_tmp, max_row=row_tmp + row_counter - 1,
                              min_col=column_tmp, max_col=column_tmp + column_counter - 1)

        def format_borders(rng, weight, XlBordersIndex='All', color_str: str = '0,0,0'):
            r, g, b = [int(_) for _ in color_str.split(',')]
            color = f"{r:02X}{g:02X}{b:02X}"  # Преобразуем RGB в HEX

            border_style = Side(style='thin' if weight == 1 else 'thick', color=color)

            try:
                for row in rng:
                    for cell in row:
                        if XlBordersIndex == 'xlCrossoutAll':
                            # Применяем границы ко всем сторонам
                            cell.border = Border(left=border_style, right=border_style, top=border_style,
                                                 bottom=border_style)
                        elif XlBordersIndex == 'xlBottomRightAll':
                            # Применяем границы только к нижней и правой сторонам
                            cell.border = Border(right=border_style, bottom=border_style)
                        else:
                            # Применяем границы в зависимости от XlBordersIndex
                            if XlBordersIndex == 'All':
                                cell.border = Border(left=border_style, right=border_style, top=border_style,
                                                     bottom=border_style)
                            else:
                                # Здесь можно добавить обработку других границ, если нужно
                                return f'XlBordersIndex = "{XlBordersIndex}" not found. Formatted all edges.'
            except Exception as e:
                return f'Exception = {e}'

        format_borders(rng, 1, color_str='133,133,133')
    workbook.save(file_path)

    rez = file_path
    return rez



def format_borders(xl_range_obj, weight, XlBordersIndex='All', color_str:str = '0,0,0'):
    import xlwings as XL

    color = XL.utils.rgb_to_int([int(_) for _ in color_str.split(',')])
    # documentation for borders object:
    #   https://learn.microsoft.com/en-us/office/vba/api/excel.borders
    # documentation for border object:
    #   https://learn.microsoft.com/en-us/office/vba/api/excel.border(object)
    # enumeration for xlbordersindex object:
    #   https://learn.microsoft.com/en-us/office/vba/api/excel.xlbordersindex
    # enumeration for xlborderweight object
    # https://learn.microsoft.com/en-us/office/vba/api/excel.xlborderweight

    try:


        # Custom function to "cross out" all cells in the range
        if XlBordersIndex == 'xlCrossoutAll':
            xl_range_obj.api.Borders(5).Weight = weight
            xl_range_obj.api.Borders(5).Color = color
            xl_range_obj.api.Borders(6).Weight = weight
            xl_range_obj.api.Borders(6).Color = color
            return ''

        # Custom function to format the bottom and right edges for all cells in the range
        elif XlBordersIndex == 'xlBottomRightAll':
            xl_range_obj.api.Borders(2).Weight = weight
            xl_range_obj.api.Borders(2).Color = color
            xl_range_obj.api.Borders(4).Weight = weight
            xl_range_obj.api.Borders(4).Color = color
            return ''

        else:
            edge = BORDER_DICT.get(XlBordersIndex, 0)
            if edge:
                xl_range_obj.api.Borders(edge).Weight = weight
                xl_range_obj.api.Borders(edge).Color = color
                return ''
            else:
                xl_range_obj.api.Borders.Weight = weight
                xl_range_obj.api.Borders.Color = color
                if XlBordersIndex != 'All':
                    return f'XlBordersIndex = "{XlBordersIndex}" not found.  Formatted all edges.'
                else:
                    return ''

    except Exception as e:
        return f'Exception = {e}'


def px2ch(px):
    
    """there are two magic
    numbers: 1 / 12 and 1 / 7 that
    found experimentally // convertion
    assumes that Normal style has
    default font of "Calibri 11pt" // and display is 96
    ppi // !!!note: px  must be integer"""
    px = int(px * 0.876)
    if px == 0:
        return 0
    elif px < 12:
        return round(px / 12 * 100) / 100

    else:
        return round((1 + (px - 12) / 7) * 100) / 100


class ExcelParser:
    def __init__(self, file_path: str):
        self.work_book = xlo.load_workbook(filename=file_path, data_only=True)

    @property
    def worksheets(self) -> list[str]:
        """Список названий листов инициализированной книги"""
        return [obj.title for obj in self.work_book.worksheets]

    def make_row_generator(
            self,
            sheet_name: str,
            min_row: int = None,
            max_col: int = None
    ) -> Generator[tuple[str], None, None]:
        """
            Возвращает генератор строчек excel
        """
        if sheet_name not in self.worksheets:
            return
        sheet = self.work_book[sheet_name]
        for row in sheet.iter_rows(values_only=True, min_row=min_row, max_row=max_col):
            yield row

    def find_widest_row(self, data_list):
        widest_row = []
        row_idx = None
        max_width = 0
        for idx, row in enumerate(data_list):
            current_width = len([cell for cell in row if cell is not None])
            if current_width > max_width:
                max_width = current_width
                widest_row = row
                row_idx = idx
        return widest_row, row_idx

    def data_by_worksheet(self, cur_sheet: str):
        row_data = self.make_row_generator(cur_sheet)
        row_idx = None
        max_width = 0
        result = []
        for idx, row in enumerate(row_data):
            result.append([self.transform_value(col) for col in row])
            current_width = len([cell for cell in row if cell is not None])
            if current_width > max_width:
                max_width = current_width
                row_idx = idx
        if row_idx is not None:
            header = result[row_idx]

            return [dict(zip(header, row)) for row in result[row_idx + 1:]]
        return result

    def transform_value(self, val: Any):
        if val is None:
            return ''
        if isinstance(val, datetime):
            return val.strftime('%Y-%m-%d %H:%M:%S')
        return str(val)


def prepare_docx_data(data, bold_header: bool):
    from docxtpl import DocxTemplate, RichText
    import project_cust_38.Cust_Functions as F

    if len(data) == 0:
        return
    if isinstance(data[0], dict):
        list_of_lists = F.list_of_dicts_to_list_of_lists(data)
    list_of_lists[0] = [
        RichText(head, bold=bold_header)
        for head in data[0]
    ]
    return list_of_lists


def make_docx_report(
        # Данные
        report_name: str,
        input_rows: list[dict],
        output_rows: list[dict],
        input_capture: str = 'Исходные данные',
        output_capture: str = 'Расчётные данные',
        # Настройки оформления
        bold_input_headers: bool = True,
        bold_input_capture: bool = True,
        bold_output_headers: bool = True,
        bold_output_capture: bool = True,
        # Пути используемых файлов
        template_name: str = "report.docx",
        output_docx_path: str = "output.docx"
):
    from docxtpl import DocxTemplate, RichText
    doc = DocxTemplate(template_name)
    output_data = prepare_docx_data(output_rows, bold_output_headers)
    input_data = prepare_docx_data(input_rows, bold_input_headers)
    data = {
        'report_name': report_name,
        'input': input_data,
        'i_capture': RichText(input_capture, bold=bold_input_capture),
        'i_len': len(input_data[0]),
        'output': output_data,
        'o_capture': RichText(output_capture, bold=bold_output_capture),
        'o_len': len(output_data[0]),
    }
    doc.render(data)
    doc.save(output_docx_path)
    return output_docx_path

def write_report_sheet(
    sheet, headers, rows, widths, *, streaming=False, literal_text=False, date_column=None,
):
    header_font = Font(bold=True, size=10, name="Arial")
    data_font = Font(size=10, name="Arial")
    header_alignment = Alignment(wrap_text=True, horizontal="center", vertical="center")
    data_alignment = Alignment(wrap_text=True, vertical="top")
    thin = Side(style="thin", color="858585")
    border = Border(left=thin, top=thin, right=thin, bottom=thin)

    def format_cell(cell, column, is_header):
        cell.border = border
        if is_header:
            cell.font = header_font
            cell.alignment = header_alignment
        else:
            cell.font = data_font
            cell.alignment = data_alignment
            if column == date_column and type(cell.value) in (int, float):
                cell.number_format = "dd.mm.yyyy hh:mm:ss"
            else:
                cell.number_format = "@"
        if literal_text and isinstance(cell.value, str):
            cell.data_type = "s"
        return cell

    for column, width in enumerate(widths, 1):
        if width:
            sheet.column_dimensions[get_column_letter(column)].width = width
    sheet.freeze_panes = "A2"

    if streaming:
        style_samples = [(None, 1, True), (None, 1, False)]
        if date_column is not None:
            style_samples.append((1, date_column, False))
        for value, column, is_header in style_samples:
            sample = format_cell(WriteOnlyCell(sheet, value=value), column, is_header)
            sheet.parent._cell_styles.add(sample._style)

    def write_row(row_number, values, is_header=False):
        if streaming:
            sheet.append(
                format_cell(WriteOnlyCell(sheet, value=value), column, is_header)
                for column, value in enumerate(values, 1)
            )
        else:
            for column, value in enumerate(values, 1):
                format_cell(sheet.cell(row=row_number, column=column, value=value), column, is_header)

    write_row(1, headers, is_header=True)
    last_row = 1
    for last_row, row in enumerate(rows, 2):
        write_row(last_row, row)
    if headers:
        sheet.auto_filter.ref = f"A1:{get_column_letter(len(headers))}{last_row}"


_STREAM_SHEET_XML_LIMIT = 1024 * 1024 * 1024


def _validated_stream_rows(rows, column_count):
    remaining = _STREAM_SHEET_XML_LIMIT
    for row in rows:
        remaining -= 160 * (column_count + 1)
        for value in row:
            if isinstance(value, str):
                try:
                    if (
                        len(value.encode("utf-16-le")) > 2 * 32767
                        or _EXCEL_ILLEGAL_CHARS_RE.search(value)
                        or "\ufffe" in value
                        or "\uffff" in value
                    ):
                        raise ValueError("Выгрузка содержит текст вне допустимых пределов Excel.")
                    remaining -= len(value.encode("utf-8"))
                except UnicodeError:
                    raise ValueError("Выгрузка содержит неподдерживаемые символы Unicode.") from None
                remaining -= 4 * (value.count("&") + value.count("\r"))
                remaining -= 3 * (value.count("<") + value.count(">"))
            elif value is not None:
                try:
                    valid = type(value) in (int, float) and math.isfinite(value)
                except OverflowError:
                    valid = False
                if not valid:
                    raise ValueError("В строке реестра есть недопустимое значение.")
        if remaining < 0:
            raise ValueError("Месячный лист превышает локальный лимит размера Excel.")
        yield row

def diag():
    import os, sys, time, traceback

    UNC = r"\\srv-fs\Disk_O\Common\Обмен\Реестр сведений КТ"
    test = os.path.join(UNC, f"_test_{os.getpid()}.txt")

    print("cwd:", os.getcwd())
    print("exists(UNC):", os.path.exists(UNC))
    print("isdir(UNC):", os.path.isdir(UNC))

    try:
        os.makedirs(UNC, exist_ok=True)
        print("makedirs UNC OK")
    except Exception:
        traceback.print_exc()

    try:
        t0 = time.time()
        with open(test, "w", encoding="utf-8") as f:
            f.write(f"hello {time.ctime()}")
            f.flush()
            os.fsync(f.fileno())
        print(f"write OK за {time.time()-t0:.2f}s, size={os.path.getsize(test)}")
    except Exception:
        traceback.print_exc()

    try:
        print("read back:", open(test, encoding="utf-8").read())
    except Exception:
        traceback.print_exc()

    try:
        os.remove(test)
        print("remove OK")
    except Exception:
        traceback.print_exc()



def write_sheet_to_book_diag(rows, file_path, sheet_name, aliases=None, widths=None,
                        *, streaming=False, date_column=None):
    def log(msg):
        print(f"[WSB {time.strftime('%H:%M:%S')}] {msg}", file=sys.stderr, flush=True)

    # ---------- 0. Кто мы и что за путь ----------
    log(f"=== START ===")
    log(f"type(file_path) = {type(file_path).__name__!r}")
    log(f"file_path repr   = {file_path!r}")
    log(f"file_path str    = {str(file_path)!r}")
    try:
        p = Path(file_path)
        log(f"Path resolved    = {p.resolve()!r}")
        log(f"Path absolute    = {p.absolute()!r}")
        log(f"Path exists      = {p.exists()}")
        log(f"Path is_file     = {p.is_file()}")
        log(f"Path is_dir      = {p.is_dir()}")
    except Exception as e:
        log(f"Path checks FAILED: {e!r}")
        p = Path(str(file_path))

    log(f"os.getcwd()      = {os.getcwd()!r}")
    log(f"sheet_name       = {sheet_name!r} (len={len(sheet_name)})")
    log(f"sheet_name[:31]  = {sheet_name[:31]!r}")
    log(f"streaming        = {streaming}")

    # Проверка доступа: read / write / exists
    try:
        log(f"os.access R_OK   = {os.access(file_path, os.R_OK)}")
        log(f"os.access W_OK   = {os.access(file_path, os.W_OK)}")
        log(f"os.access X_OK   = {os.access(file_path, os.X_OK)}")
    except Exception as e:
        log(f"os.access FAILED: {e!r}")

    # Статистика файла ДО
    try:
        if os.path.exists(file_path):
            st = os.stat(file_path)
            log(f"STAT before: size={st.st_size} mtime={time.ctime(st.st_mtime)}")
        else:
            log(f"STAT before: файла нет")
    except Exception as e:
        log(f"STAT before FAILED: {e!r}")

    # ---------- 1. Алиасы ----------
    if aliases is None:
        row_iterator = iter(rows)
        try:
            first = next(row_iterator)
        except StopIteration:
            aliases = {}
        else:
            aliases = {key: key for key in first}
            rows = chain((first,), row_iterator)
    log(f"aliases keys = {list(aliases.keys()) if aliases else aliases}")

    visible_keys = [k for k, a in aliases.items() if not str(a).startswith("_")]
    headers = [aliases[k] for k in visible_keys]
    report_rows = (tuple(row.get(key, "") for key in visible_keys) for row in rows)
    report_widths = ((widths or {}).get(key) for key in visible_keys)
    log(f"visible_keys = {visible_keys}")

    # ---------- 2. Streaming ----------
    if streaming:
        if os.path.exists(file_path):
            raise ValueError("Для потоковой записи укажите новый файл XLSX.")
        log("branch: streaming")
        book = Workbook(write_only=True)
        sheet = book.create_sheet(title=sheet_name[:31])
        ...
        try:
            write_report_sheet(...)
            log("write_report_sheet OK")
            os.makedirs(os.path.dirname(file_path) or ".", exist_ok=True)
            log("makedirs OK")
            book.save(file_path)
            log("book.save OK")
        except Exception:
            log("STREAMING SAVE FAILED:\n" + traceback.format_exc())
            raise
        finally:
            ...
        return file_path

    # ---------- 3. Открыть/создать ----------
    exists = os.path.exists(file_path)
    log(f"branch: exists={exists}")
    if exists:
        try:
            wb = load_workbook(file_path)
            log(f"load_workbook OK, sheets={wb.sheetnames}")
        except Exception:
            log("load_workbook FAILED:\n" + traceback.format_exc())
            raise
    else:
        log("файл не найден — создаём новый Workbook")
        wb = Workbook()
        wb.active.title = "__tmp__"
        log(f"new wb sheets={wb.sheetnames}")

    # ---------- 4. Лист ----------
    log(f"sheet_name in wb.sheetnames? {sheet_name in wb.sheetnames}")
    if sheet_name in wb.sheetnames:
        ws = wb[sheet_name]
        log(f"ws найден, max_row={ws.max_row}, max_col={ws.max_column}")
        if ws.max_row > 0:
            ws.delete_rows(1, ws.max_row)
            log(f"delete_rows OK, now max_row={ws.max_row}")
    else:
        ws = wb.create_sheet(title=sheet_name[:31])
        log(f"создан новый лист {ws.title!r}")

    # ---------- 5. Запись ----------
    try:
        write_report_sheet(ws, headers, report_rows, report_widths)
        log(f"write_report_sheet OK, rows={ws.max_row}, cols={ws.max_column}")
    except Exception:
        log("write_report_sheet FAILED:\n" + traceback.format_exc())
        raise

    if "__tmp__" in wb.sheetnames:
        del wb["__tmp__"]
        log("удалён __tmp__")

    if not wb.sheetnames:
        wb.create_sheet("Sheet1")
        log("создан Sheet1 (пустая книга)")

    log(f"wb.sheetnames перед save = {wb.sheetnames}")

    # ---------- 6. Сохранение ----------
    try:
        d = os.path.dirname(file_path) or "."
        log(f"makedirs {d!r}")
        os.makedirs(d, exist_ok=True)
        log(f"makedirs OK")
    except Exception:
        log("makedirs FAILED:\n" + traceback.format_exc())
        raise

    # Смотрим, что в каталоге до save (temp-файлы openpyxl)
    try:
        d = os.path.dirname(file_path) or "."
        log(f"листинг {d!r} ДО save: {os.listdir(d)}")
    except Exception as e:
        log(f"listdir ДО save FAILED: {e!r}")

    try:
        log(f"вызываю wb.save({file_path!r}) ...")
        t0 = time.time()
        wb.save(file_path)
        log(f"wb.save OK за {time.time()-t0:.2f}s")
    except Exception:
        log("wb.save FAILED:\n" + traceback.format_exc())
        raise

    # Статистика ПОСЛЕ
    try:
        if os.path.exists(file_path):
            st = os.stat(file_path)
            log(f"STAT after: size={st.st_size} mtime={time.ctime(st.st_mtime)}")
        else:
            log("STAT after: ФАЙЛА НЕТ (!!)")
    except Exception as e:
        log(f"STAT after FAILED: {e!r}")

    log("=== END ===")
    return file_path

def write_sheet_to_book(
    rows: Iterable[dict],
    file_path: str | Path,
    sheet_name: str,
    aliases: dict[str, str] | None = None,
    widths: dict[str, int] | None = None,
    *,
    streaming: bool = False,
    date_column: str | None = None,
) -> str | Path:
    """
    Записывает строки в лист Excel-книги через openpyxl.

    rows       — список словарей с одинаковыми ключами
    file_path  — полный путь к .xlsx (если нет — создаст)
    sheet_name — имя листа (например, "01. Январь")
    aliases    — {имя_из_данных: заголовок_в_excel}. Порядок колонок = порядок ключей.
                 Алиас, начинающийся с "_", выводится НЕ будет (колонка пропускается).
                 Если None — строится из первой строки (имя:имя), все колонки выводим.
    widths     — {имя_из_данных: ширина_в_символах}. Ключи — те же, что в aliases
                 (реальные имена полей). Ширина применяется только к видимым колонкам;
                 для скрытых (алиас с "_") игнорируется. Опционально.

    Поведение:
      - файла нет → создаёт книгу и лист
      - книга есть, листа нет → добавляет лист
      - лист есть → очищает и пишет заново

    Возвращает путь к файлу.
    """
    # --- Алиасы и порядок колонок ---
    if aliases is None:
        row_iterator = iter(rows)
        try:
            first = next(row_iterator)
        except StopIteration:
            aliases = {}
        else:
            aliases = {key: key for key in first}
            rows = chain((first,), row_iterator)

    visible_keys = [k for k, a in aliases.items() if not str(a).startswith("_")]
    headers = [aliases[k] for k in visible_keys]
    report_rows = (tuple(row.get(key, "") for key in visible_keys) for row in rows)
    report_widths = ((widths or {}).get(key) for key in visible_keys)

    if streaming:
        if os.path.exists(file_path):
            raise ValueError("Для потоковой записи укажите новый файл XLSX.")
        book = Workbook(write_only=True)
        sheet = book.create_sheet(title=sheet_name[:31])
        date_index = visible_keys.index(date_column) + 1 if date_column in visible_keys else None
        try:
            write_report_sheet(
                sheet, headers, _validated_stream_rows(report_rows, len(headers)), report_widths,
                streaming=True, literal_text=True, date_column=date_index,
            )
            os.makedirs(os.path.dirname(file_path) or ".", exist_ok=True)
            book.save(file_path)
        finally:
            writer = sheet._writer
            if writer is not None and Path(writer.out).exists():
                if not sheet.closed:
                    with suppress(Exception):
                        sheet.close()
                writer.cleanup()
        return file_path

    # --- Открыть или создать книгу ---
    if os.path.exists(file_path):
        wb = load_workbook(file_path)
    else:
        wb = Workbook()
        wb.active.title = "__tmp__"

    # --- Получить / создать / очистить лист ---
    target = sheet_name[:31]
    existing = [s for s in wb.sheetnames if s.lower() == target.lower()]

    if existing:
        ws = wb[existing[0]]
        if len(existing) > 1:
            print(f"Несколько листов различаются только регистром: {existing}")
        if ws.max_row > 0:
            ws.delete_rows(1, ws.max_row)
    else:
        ws = wb.create_sheet(title=target)


    write_report_sheet(ws, headers, report_rows, report_widths)

    # --- Убрать временный лист ---
    if "__tmp__" in wb.sheetnames:
        del wb["__tmp__"]

    # --- Гарантия хотя бы одного листа ---
    if not wb.sheetnames:
        wb.create_sheet("Sheet1")

    # --- Сохранить ---
    os.makedirs(os.path.dirname(file_path) or ".", exist_ok=True)
    try:
        wb.save(file_path)
    except PermissionError as e:
        print( f"Не удалось сохранить файл: {file_path} файл занят другим процессом")
        raise PermissionError(
            f"Не удалось сохранить файл: {file_path} файл занят другим процессом"
        ) from e
    return file_path


WORKBOOK = "xl/workbook.xml"
RELATIONSHIPS = "xl/_rels/workbook.xml.rels"
CONTENT_TYPES = "[Content_Types].xml"
STYLES = "xl/styles.xml"
SHARED_STRINGS = "xl/sharedStrings.xml"
WORKBOOK_NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
OFFICE_REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
PACKAGE_REL = "{http://schemas.openxmlformats.org/package/2006/relationships}"
CONTENT_NS = "{http://schemas.openxmlformats.org/package/2006/content-types}"
REL_ID = "{" + OFFICE_REL + "}id"
WORKSHEET_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"
FILTER_NAME = "_xlnm._FilterDatabase"
METADATA_LIMIT = 4 * 1024 * 1024
SHARED_STRINGS_LIMIT = 32 * 1024 * 1024
COPY_BUFFER = 1024 * 1024


def _read_metadata(book: ZipFile, path: str) -> bytes:
    if book.getinfo(path).file_size > METADATA_LIMIT:
        raise ValueError(f"Служебная часть XLSX слишком велика: {path}.")
    return book.read(path)


def _xml_metadata(book: ZipFile, path: str) -> ET.Element:
    return ET.fromstring(_read_metadata(book, path))


def _metadata_xml(book: ZipFile, part: str, element: ET.Element) -> bytes:
    data = ET.tostring(element, encoding="utf-8")
    declared = dict(value for _, value in ET.iterparse(BytesIO(data), events=("start-ns",)))
    original = _read_metadata(book, part)
    prefixes = {}
    for _, (prefix, uri) in ET.iterparse(BytesIO(original), events=("start-ns",)):
        if not prefix:
            continue
        if prefix in prefixes and prefixes[prefix] != uri:
            raise ValueError(f"В части XLSX переопределён префикс XML {prefix}.")
        prefixes[prefix] = uri
    attributes = []
    for prefix, uri in prefixes.items():
        if prefix not in declared:
            attributes.append(f" xmlns:{prefix}={quoteattr(uri)}")
        elif declared[prefix] != uri:
            raise ValueError(f"Не удалось сохранить префикс XML {prefix} в части XLSX.")
    if attributes:
        end = re.match(rb"<[^ />]+", data).end()
        data = data[:end] + "".join(attributes).encode("utf-8") + data[end:]
    if len(data) > METADATA_LIMIT:
        raise ValueError(f"Служебная часть результата XLSX слишком велика: {part}.")
    return data


def _worksheet_path(book: ZipFile, sheet: ET.Element, relations: ET.Element) -> str:
    matches = [
        item for item in relations.findall(PACKAGE_REL + "Relationship")
        if item.get("Id") == sheet.get(REL_ID)
    ]
    if len(matches) != 1:
        raise ValueError("Лист XLSX не связан с единственной частью книги.")
    relation = matches[0]
    if relation.get("Type") != OFFICE_REL + "/worksheet" or relation.get("TargetMode", "Internal") != "Internal":
        raise ValueError("В XLSX указан неподдерживаемый тип листа.")
    target = relation.get("Target", "")
    target = target[1:] if target.startswith("/") else "xl/" + target
    if not re.fullmatch(r"xl/worksheets/[A-Za-z0-9_-]+\.xml", target):
        raise ValueError("В XLSX указан неподдерживаемый путь к листу.")
    book.getinfo(target)
    path = Path(target)
    sheet_rels = (path.parent / "_rels" / (path.name + ".rels")).as_posix()
    if sheet_rels in book.namelist():
        raise ValueError("Замена листа XLSX с дополнительными связями не поддерживается.")
    return target


def _sheets(workbook: ET.Element) -> ET.Element:
    sheets = workbook.find(WORKBOOK_NS + "sheets")
    if sheets is None or len(sheets) == 0:
        raise ValueError("В XLSX не найдено листов.")
    return sheets


def _add_sheet(
    sheets: ET.Element,
    relations: ET.Element,
    types: ET.Element,
    names: set[str],
    sheet_name: str,
) -> str:
    sheet_id = max(int(sheet.attrib["sheetId"]) for sheet in sheets) + 1
    relation_ids = {item.get("Id") for item in relations}
    next_id = 1
    while f"rId{next_id}" in relation_ids:
        next_id += 1
    relation_id = f"rId{next_id}"

    part_names = {item.get("PartName") for item in types}
    part_index = sheet_id
    part = f"xl/worksheets/sheet{part_index}.xml"
    while part in names or "/" + part in part_names:
        part_index += 1
        part = f"xl/worksheets/sheet{part_index}.xml"

    ET.SubElement(sheets, WORKBOOK_NS + "sheet", {"name": sheet_name, "sheetId": str(sheet_id), REL_ID: relation_id})
    ET.SubElement(relations, PACKAGE_REL + "Relationship", Id=relation_id, Type=OFFICE_REL + "/worksheet", Target="/" + part)
    ET.SubElement(types, CONTENT_NS + "Override", PartName="/" + part, ContentType=WORKSHEET_TYPE)
    return part


def _update_filter(workbook, incoming, source_index, sheet_index, source_name, target_name):
    incoming_filters = [
        entry for entry in incoming.findall(
            f"{WORKBOOK_NS}definedNames/{WORKBOOK_NS}definedName[@name='{FILTER_NAME}']"
        ) if entry.get("localSheetId") == str(source_index)
    ]
    if len(incoming_filters) > 1:
        raise ValueError("В исходной книге обнаружено неоднозначное описание автофильтра.")

    defined = workbook.find(WORKBOOK_NS + "definedNames")
    if defined is None:
        if not incoming_filters:
            return
        defined = ET.Element(WORKBOOK_NS + "definedNames")
        following = workbook.find(WORKBOOK_NS + "calcPr")
        position = list(workbook).index(following) if following is not None else len(workbook)
        workbook.insert(position, defined)

    for entry in list(defined):
        if entry.get("name") == FILTER_NAME and entry.get("localSheetId") == str(sheet_index):
            defined.remove(entry)
    if incoming_filters:
        entry = copy.deepcopy(incoming_filters[0])
        entry.set("localSheetId", str(sheet_index))
        qualifier, separator, area = (entry.text or "").rpartition("!")
        quoted_source = "'" + source_name.replace("'", "''") + "'"
        if not separator or qualifier not in {source_name, quoted_source} or not area:
            raise ValueError("Некорректная ссылка на автофильтр исходного листа.")
        entry.text = "'" + target_name.replace("'", "''") + "'!" + area
        defined.append(entry)


def _copy_part(source: ZipFile, source_part: str, target: ZipFile, target_part: str) -> None:
    with source.open(source_part) as src, target.open(
        target_part, "w", force_zip64=source.getinfo(source_part).file_size >= ZIP64_LIMIT
    ) as dst:
        copyfileobj(src, dst, length=COPY_BUFFER)


def _find_sheet(sheets, names):
    wanted = {name.casefold() for name in names}
    matches = [
        (index, sheet) for index, sheet in enumerate(sheets)
        if sheet.get("name", "").casefold() in wanted
    ]
    if len(matches) > 1:
        raise ValueError("В книге найдено несколько подходящих листов.")
    return matches[0] if matches else (len(sheets), None)


def _shared_strings(book: ZipFile) -> tuple[ET.Element, ...]:
    if SHARED_STRINGS not in book.namelist():
        return ()
    if book.getinfo(SHARED_STRINGS).file_size > SHARED_STRINGS_LIMIT:
        raise ValueError("Таблица общих строк исходной книги слишком велика.")
    table = ET.fromstring(book.read(SHARED_STRINGS))
    if table.tag != WORKBOOK_NS + "sst":
        raise ValueError("Некорректная таблица общих строк исходной книги.")
    return tuple(table.findall(WORKBOOK_NS + "si"))


_STYLE_SECTION_ORDER = (
    "numFmts", "fonts", "fills", "borders", "cellStyleXfs", "cellXfs",
    "cellStyles", "dxfs", "tableStyles", "colors", "extLst",
)


def _sheet_style_key(node):
    return (
        node.tag, tuple(sorted(node.attrib.items())), node.text if (node.text or "").strip() else "",
        tuple(_sheet_style_key(child) for child in node),
    )


def _sheet_style_section(styles, section, item):
    sections = styles.findall(WORKBOOK_NS + section)
    if len(sections) > 1:
        raise ValueError(f"В таблице стилей XLSX повторяется раздел {section}.")
    if not sections:
        return None, []
    parent = sections[0]
    entries = list(parent)
    if any(entry.tag != WORKBOOK_NS + item for entry in entries):
        raise ValueError(f"В таблице стилей XLSX не распознан элемент раздела {section}.")
    return parent, entries


def _append_sheet_styles(styles, section, parent, entries, added):
    if not added:
        return
    if parent is None:
        parent = ET.Element(WORKBOOK_NS + section)
        following = {WORKBOOK_NS + name for name in _STYLE_SECTION_ORDER[_STYLE_SECTION_ORDER.index(section) + 1:]}
        index = next((index for index, child in enumerate(styles) if child.tag in following), len(styles))
        styles.insert(index, parent)
    parent.extend(added)
    parent.set("count", str(len(entries) + len(added)))


def _sheet_style_index(value):
    try:
        index = int(value)
    except (TypeError, ValueError):
        raise ValueError("В таблице стилей XLSX неверный индекс.") from None
    if not 0 <= index <= 4_294_967_295:
        raise ValueError("В таблице стилей XLSX неверный индекс.")
    return index


def _merge_sheet_styles(target: ET.Element, source: ET.Element) -> tuple[dict[int, int], dict[int, int]]:
    if any(styles.tag != WORKBOOK_NS + "styleSheet" for styles in (target, source)):
        raise ValueError("Не удалось распознать таблицу стилей XLSX.")

    fmt_parent, target_formats = _sheet_style_section(target, "numFmts", "numFmt")
    formats_by_code, new_formats = {}, []

    def number_formats(entries):
        seen = set()
        for entry in entries:
            index = _sheet_style_index(entry.get("numFmtId"))
            code = entry.get("formatCode")
            if index < 164 or index in seen or code is None:
                raise ValueError("В таблице стилей XLSX неверное описание формата числа.")
            seen.add(index)
            yield index, code

    next_format = 164
    for index, code in number_formats(target_formats):
        formats_by_code.setdefault(code, index)
        next_format = max(next_format, index + 1)

    def format_index(code):
        nonlocal next_format
        if code not in formats_by_code:
            if next_format > 4_294_967_295:
                raise ValueError("В таблице стилей XLSX не осталось индексов формата числа.")
            formats_by_code[code] = next_format
            new_formats.append(ET.Element(WORKBOOK_NS + "numFmt", numFmtId=str(next_format), formatCode=code))
            next_format += 1
        return formats_by_code[code]

    _, source_formats = _sheet_style_section(source, "numFmts", "numFmt")
    format_map = {index: format_index(code) for index, code in number_formats(source_formats)}

    def merge(section, item, transform=copy.deepcopy, *, required=False):
        parent, existing = _sheet_style_section(target, section, item)
        _, incoming = _sheet_style_section(source, section, item)
        if required and (not existing or not incoming):
            raise ValueError(f"В таблице стилей XLSX отсутствуют записи {section}.")
        by_key, added, id_map = {}, [], {}
        for index, record in enumerate(existing):
            by_key.setdefault(_sheet_style_key(record), index)
        for index, record in enumerate(incoming):
            candidate = transform(record)
            key = _sheet_style_key(candidate)
            if key not in by_key:
                by_key[key] = len(existing) + len(added)
                added.append(candidate)
            id_map[index] = by_key[key]
        _append_sheet_styles(target, section, parent, existing, added)
        return id_map

    component_maps = {
        attribute: merge(section, item, required=True)
        for attribute, section, item in (
            ("fontId", "fonts", "font"), ("fillId", "fills", "fill"), ("borderId", "borders", "border")
        )
    }

    def remap(index_map, index):
        try:
            return index_map[index]
        except KeyError:
            raise ValueError("В таблице стилей XLSX нет записи, на которую ссылается формат ячейки.") from None

    def xf(record):
        result = copy.deepcopy(record)
        for field, mapping in component_maps.items():
            value = record.get(field)
            index = remap(mapping, _sheet_style_index(value) if value is not None else 0)
            if value is not None or index != 0:
                result.set(field, str(index))
        index = _sheet_style_index(record.get("numFmtId", "0"))
        if index >= 164:
            result.set("numFmtId", str(remap(format_map, index)))
        return result

    base_map = merge("cellStyleXfs", "xf", xf)

    def cell_xf(record):
        result = xf(record)
        value = record.get("xfId")
        if value is not None:
            result.set("xfId", str(remap(base_map, _sheet_style_index(value))))
        return result

    def dxf(record):
        result = copy.deepcopy(record)
        number_format = result.find(WORKBOOK_NS + "numFmt")
        if number_format is not None:
            index = _sheet_style_index(number_format.get("numFmtId"))
            code = number_format.get("formatCode")
            if code is None:
                raise ValueError("В таблице стилей XLSX не указан формат числа.")
            if index >= 164:
                number_format.set("numFmtId", str(format_index(code)))
        return result

    cell_map = merge("cellXfs", "xf", cell_xf, required=True)
    dxf_map = merge("dxfs", "dxf", dxf)
    _append_sheet_styles(target, "numFmts", fmt_parent, target_formats, new_formats)
    return cell_map, dxf_map


def _remap_sheet_xml(source, output, cell_styles: dict[int, int], dxf_styles: dict[int, int],
                     shared_strings: tuple[ET.Element, ...], *,
                     max_output_bytes: int = _STREAM_SHEET_XML_LIMIT) -> None:
    namespace = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
    separator = "\x1f"
    relationship_prefix = OFFICE_REL + separator
    parser = expat.ParserCreate(namespace_separator=separator)
    parser.namespace_prefixes = True
    parser.buffer_text = True
    buffer = bytearray(b'<?xml version="1.0" encoding="UTF-8"?>')
    output_bytes = len(buffer)
    declarations = []
    depth = 0
    shared_depth = 0
    index_text = None
    string_written = False
    special_characters = {"\r": "&#13;"}

    def write(value):
        nonlocal output_bytes
        data = value if isinstance(value, bytes) else value.encode("utf-8")
        output_bytes += len(data)
        if output_bytes > max_output_bytes:
            raise ValueError("Размер листа XLSX после переноса превышает лимит.")
        buffer.extend(data)
        if len(buffer) >= 64 * 1024:
            output.write(buffer)
            buffer.clear()

    def name_parts(name):
        uri, split, remainder = name.partition(separator)
        if not split:
            return "", name, name
        local, _, prefix = remainder.partition(separator)
        qualified = f"{prefix}:{local}" if prefix else local
        return uri, local, qualified

    def index_number(value, error):
        value = value.strip()
        if not 0 < len(value) <= 10 or not value.isascii() or not value.isdecimal():
            raise ValueError(error)
        return int(value)

    def remap_index(attributes, key, indexes):
        error = "Лист XLSX ссылается на отсутствующий стиль."
        index = index_number(attributes[key], error)
        if index not in indexes:
            raise ValueError(error)
        attributes[key] = str(indexes[index])

    def namespace_start(prefix, uri):
        declarations.append(("xmlns" if prefix is None else f"xmlns:{prefix}", uri or ""))

    def start(name, attributes):
        nonlocal depth, shared_depth, index_text, string_written
        depth += 1
        uri, local, qualified = name_parts(name)
        if depth == 1 and (uri != namespace or local != "worksheet"):
            raise ValueError("В части XLSX ожидался XML листа.")
        if any(key.startswith(relationship_prefix) for key in attributes):
            raise ValueError("Связанные части листа XLSX не поддерживаются.")
        if shared_depth:
            if depth != shared_depth + 1 or uri != namespace or local != "v" or string_written:
                raise ValueError("Ячейка XLSX содержит некорректную ссылку на общую строку.")
            index_text = ""
            declarations.clear()
            return
        if uri == namespace:
            if local == "phoneticPr" and "fontId" in attributes:
                raise ValueError("Ссылки на стили фонетической разметки XLSX не поддерживаются.")
            if local in {"c", "row"} and "s" in attributes:
                remap_index(attributes, "s", cell_styles)
            elif local == "c" and cell_styles.get(0, 0) != 0:
                attributes["s"] = str(cell_styles[0])
            elif local == "col" and "style" in attributes:
                remap_index(attributes, "style", cell_styles)
            if "dxfId" in attributes:
                remap_index(attributes, "dxfId", dxf_styles)
            if local == "c" and attributes.get("t") == "s":
                attributes["t"] = "inlineStr"
                shared_depth = depth
                string_written = False

        attrs = "".join(f" {key}={quoteattr(value)}" for key, value in declarations)
        declarations.clear()
        attrs += "".join(f" {name_parts(key)[2]}={quoteattr(value)}" for key, value in attributes.items())
        write(f"<{qualified}{attrs}>")

    def end(name):
        nonlocal depth, shared_depth, index_text, string_written
        if shared_depth and depth == shared_depth + 1:
            error = "Лист XLSX ссылается на отсутствующую общую строку."
            index = index_number(index_text, error)
            if index >= len(shared_strings):
                raise ValueError(error)
            item = shared_strings[index]
            if item.tag != f"{{{namespace}}}si":
                raise ValueError("Некорректная запись таблицы общих строк XLSX.")
            if item.find(WORKBOOK_NS + "phoneticPr") is not None:
                raise ValueError("Фонетическая разметка общих строк XLSX не поддерживается.")
            if any(key.startswith(f"{{{OFFICE_REL}}}") for child in item.iter() for key in child.attrib):
                raise ValueError("Связи внутри общих строк XLSX не поддерживаются.")
            inline = ET.Element(f"{{{namespace}}}is", item.attrib)
            inline.extend(item)
            write(ET.tostring(inline, encoding="utf-8").replace(b"\r", b"&#13;"))
            string_written = True
            index_text = None
        else:
            if depth == shared_depth:
                if not string_written:
                    raise ValueError("Ячейка XLSX не содержит индекса общей строки.")
                shared_depth = 0
            write(f"</{name_parts(name)[2]}>")
        depth -= 1

    def characters(data):
        nonlocal index_text
        if index_text is not None:
            if len(index_text) + len(data) > 256:
                raise ValueError("Недопустимый индекс общей строки XLSX.")
            index_text += data
        elif shared_depth and data.strip():
            raise ValueError("Некорректное содержимое ячейки с общей строкой XLSX.")
        else:
            write(escape(data, special_characters))

    def comment(value):
        if index_text is None:
            write(f"<!--{value}-->")

    def processing_instruction(target, content):
        if index_text is None:
            suffix = f" {content}" if content else ""
            write(f"<?{target}{suffix}?>")

    def reject_entity(*args):
        raise ValueError("DTD и внешние сущности в XML листа XLSX запрещены.")

    parser.StartElementHandler = start
    parser.EndElementHandler = end
    parser.CharacterDataHandler = characters
    parser.StartNamespaceDeclHandler = namespace_start
    parser.CommentHandler = comment
    parser.ProcessingInstructionHandler = processing_instruction
    parser.StartDoctypeDeclHandler = reject_entity
    parser.EntityDeclHandler = reject_entity
    parser.ExternalEntityRefHandler = reject_entity
    parser.SkippedEntityHandler = reject_entity

    try:
        while block := source.read(64 * 1024):
            parser.Parse(block, False)
        parser.Parse(b"", True)
    except expat.ExpatError as error:
        raise ValueError("Некорректный XML листа XLSX.") from error
    if buffer:
        output.write(buffer)


def merge_workbook_sheet(
    current: str | Path, incoming: str | Path, output: str | Path, sheet_name: str, *,
    source_sheet: str | None = None, target_aliases: Iterable[str] = (),
) -> None:
    current, incoming, output = map(Path, (current, incoming, output))
    for source in (current, incoming):
        if output.resolve() == source.resolve() or (output.exists() and output.samefile(source)):
            raise ValueError("Укажите отдельный путь для результата XLSX.")
    if not sheet_name or len(sheet_name) > 31 or re.search(r"[\\/*?:\[\]]", sheet_name):
        raise ValueError("Недопустимое имя листа XLSX.")

    try:
        with ZipFile(current) as annual, ZipFile(incoming) as monthly:
            annual_names = set(annual.namelist())
            monthly_names = set(monthly.namelist())
            if len(annual_names) != len(annual.infolist()) or len(monthly_names) != len(monthly.infolist()):
                raise ValueError("В XLSX обнаружены повторяющиеся части.")
            workbook = _xml_metadata(annual, WORKBOOK)
            monthly_workbook = _xml_metadata(monthly, WORKBOOK)
            epochs = []
            for book in (workbook, monthly_workbook):
                properties = book.find(WORKBOOK_NS + "workbookPr")
                epochs.append(properties is not None and properties.get("date1904") in {"1", "true"})
            if epochs[0] != epochs[1]:
                raise ValueError("Книги XLSX используют разные системы дат.")
            if monthly_workbook.find(WORKBOOK_NS + "externalReferences") is not None:
                raise ValueError("Перенос из книги с внешними ссылками не поддерживается.")

            sheets = _sheets(workbook)
            source_sheets = _sheets(monthly_workbook)
            if source_sheet is None and len(source_sheets) == 1:
                source_index, source = 0, source_sheets[0]
            else:
                source_index, source = _find_sheet(source_sheets, (source_sheet or sheet_name,))
            if source is None:
                raise ValueError("Лист не найден в исходной книге XLSX.")
            source_name = source.attrib["name"]
            monthly_part = _worksheet_path(monthly, source, _xml_metadata(monthly, RELATIONSHIPS))
            if monthly.getinfo(monthly_part).file_size > _STREAM_SHEET_XML_LIMIT:
                raise ValueError("Исходный лист XLSX слишком велик.")

            sheet_index, target = _find_sheet(sheets, (sheet_name, *target_aliases))
            relations = _xml_metadata(annual, RELATIONSHIPS)
            types = _xml_metadata(annual, CONTENT_TYPES)
            updated = {WORKBOOK: workbook}
            if target is None:
                target_part = _add_sheet(sheets, relations, types, annual_names, sheet_name)
                target_name = sheet_name
                updated[RELATIONSHIPS] = relations
                updated[CONTENT_TYPES] = types
            else:
                target_part = _worksheet_path(annual, target, relations)
                target_name = target.attrib["name"]

            skipped = {target_part}
            for relation in list(relations):
                if relation.get("Type") == OFFICE_REL + "/calcChain":
                    part = relation.get("Target", "")
                    part = part[1:] if part.startswith("/") else "xl/" + part
                    declarations = [
                        entry for entry in types
                        if entry.get("PartName") == "/" + part
                        and entry.get("ContentType") == "application/vnd.openxmlformats-officedocument.spreadsheetml.calcChain+xml"
                    ]
                    if (
                        not re.fullmatch(r"xl/[A-Za-z0-9_-]+\.xml", part)
                        or part not in annual_names or len(declarations) != 1
                    ):
                        raise ValueError("Некорректная цепочка пересчёта XLSX.")
                    skipped.add(part)
                    relations.remove(relation)
                    types.remove(declarations[0])
                    updated[RELATIONSHIPS] = relations
                    updated[CONTENT_TYPES] = types

            _update_filter(workbook, monthly_workbook, source_index, sheet_index, source_name, target_name)
            styles = _xml_metadata(annual, STYLES)
            cell_styles, dxf_styles = _merge_sheet_styles(styles, _xml_metadata(monthly, STYLES))
            updated[STYLES] = styles
            strings = _shared_strings(monthly)
            parts = {name: _metadata_xml(annual, name, element) for name, element in updated.items()}

            output.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory(prefix=".xlsx-", dir=output.parent) as directory:
                staged = Path(directory) / "result.xlsx"
                with ZipFile(staged, "w", compression=ZIP_DEFLATED, compresslevel=1) as result:
                    for part in annual.namelist():
                        if part not in skipped and part not in parts:
                            _copy_part(annual, part, result, part)
                    for part, data in parts.items():
                        result.writestr(part, data)
                    with monthly.open(monthly_part) as src, result.open(target_part, "w") as dst:
                        _remap_sheet_xml(
                            src, dst, cell_styles, dxf_styles, strings, max_output_bytes=_STREAM_SHEET_XML_LIMIT,
                        )
                os.replace(staged, output)
    except (BadZipFile, ET.ParseError, KeyError) as error:
        raise ValueError("Не удалось прочитать структуру книги XLSX.") from error


merge_year_sheet = merge_workbook_sheet


_CHUNK_BYTES = 64 * 1024
_SPACE = re.compile(r"[ \t\r\n]*")
_NUMBER_END = re.compile(r"[ \t\r\n,}\]]")
_METADATA_FIELDS = {"format", "month", "headers", "rows", "through"}


def _object_from_pairs(pairs):
    value = dict(pairs)
    if len(value) != len(pairs):
        raise ValueError("JSON содержит повторяющееся поле")
    return value


def _reject_constant(_value):
    raise ValueError("JSON содержит недопустимое число")


def _finite_float(value):
    number = float(value)
    if not math.isfinite(number):
        _reject_constant(value)
    return number


class JsonSnapshot:

    def __init__(self, stream, *, max_bytes, max_value_bytes):
        self.metadata = {}
        self._stream = stream
        self._remaining = max_bytes
        self._max_value_bytes = max_value_bytes
        self._utf8 = codecs.getincrementaldecoder("utf-8")()
        self._decoder = json.JSONDecoder(
            object_pairs_hook=_object_from_pairs,
            parse_constant=_reject_constant,
            parse_float=_finite_float,
        )
        self._buffer = ""
        self._offset = 0
        self._eof = False

    def _fill(self, size=_CHUNK_BYTES):
        block = self._stream.read(min(size, self._remaining + 1))
        if len(block) > self._remaining:
            raise ValueError("Превышен размер распакованного JSON")
        self._remaining -= len(block)
        self._eof = not block
        self._buffer = self._buffer[self._offset:] + self._utf8.decode(block, final=self._eof)
        self._offset = 0

    def _peek(self):
        while True:
            self._offset = _SPACE.match(self._buffer, self._offset).end()
            if self._offset < len(self._buffer):
                return self._buffer[self._offset]
            if self._eof:
                return ""
            self._fill()

    def _take(self, delimiter):
        if self._peek() != delimiter:
            raise ValueError(f"В JSON ожидался разделитель {delimiter!r}")
        self._offset += 1

    def _check_value_size(self, end):
        characters = end - self._offset
        if characters > self._max_value_bytes or (
            characters > self._max_value_bytes // 4
            and len(self._buffer[self._offset:end].encode("utf-8")) > self._max_value_bytes
        ):
            raise ValueError("Превышен размер отдельного значения JSON")

    def _extend_value(self):
        if self._eof:
            raise ValueError("Некорректное или неполное значение JSON")
        self._check_value_size(len(self._buffer))
        buffered = len(self._buffer) - self._offset
        self._fill(min(max(_CHUNK_BYTES, buffered), self._max_value_bytes - buffered + 1))

    def _value(self):
        start = self._peek()
        if not start:
            raise ValueError("Неожиданный конец JSON")

        if start in "-0123456789":
            while not self._eof and not _NUMBER_END.search(self._buffer, self._offset):
                self._extend_value()

        while True:
            try:
                value, end = self._decoder.raw_decode(self._buffer, self._offset)
            except json.JSONDecodeError:
                self._extend_value()
            except RecursionError:
                raise ValueError("Слишком глубокая вложенность JSON") from None
            else:
                self._check_value_size(end)
                self._offset = end
                return value

    def _rows_array(self):
        self._take("[")
        if self._peek() != "]":
            while True:
                yield self._value()
                if self._peek() != ",":
                    break
                self._offset += 1
        self._take("]")

    def rows(self):
        self._take("{")
        metadata = {}
        has_data = False
        while self._peek() != "}":
            if self._peek() != '"':
                raise ValueError("В JSON ожидалось имя поля")
            key = self._value()
            self._take(":")
            if key == "data" and not has_data:
                has_data = True
                yield from self._rows_array()
            elif key in _METADATA_FIELDS and key not in metadata:
                metadata[key] = self._value()
            else:
                raise ValueError("Неизвестное или повторяющееся поле JSON")
            if self._peek() != ",":
                break
            self._offset += 1
            if self._peek() == "}":
                raise ValueError("Лишняя запятая в JSON")
        self._take("}")
        if not has_data or self._peek():
            raise ValueError("Не найден массив данных или есть лишнее содержимое JSON")
        self.metadata = metadata
