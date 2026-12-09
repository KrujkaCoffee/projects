from __future__ import annotations

import json

if __name__ == "__main__":
    from Cust_pre_config import reg_env_db_users
    reg_env_db_users()

import sys
import os
import copy
import project_cust_38.api_erp_commands as APIERP
import project_cust_38.Cust_SQLite as CSQ
import project_cust_38.Cust_config as CFG
import project_cust_38.Cust_Qt as CQT
import project_cust_38.Cust_Functions as F
import project_cust_38.Cust_mes as CMS
import project_cust_38.Cust_emoji as CEMOJ

from project_cust_38.sub_mes.rs_by_wooden_boxes.dataClasses import data_app as DTCLS
from project_cust_38.sub_mes.rs_by_wooden_boxes.dataClasses import ReferenceStore as STORE_C
import project_cust_38.sub_mes.rs_by_wooden_boxes.sub_ui as sub_ui
import project_cust_38.sub_mes.rs_by_wooden_boxes.sub_classes as CLSS

if DTCLS.CONFIG.user_config.is_developer:
    if CQT.convert_UI_into_PY_c(str(F.Cust_path(sub_ui)) + F.sep()):
        import importlib
        importlib.reload(sub_ui)

import project_cust_38.sub_mes.rs_by_wooden_boxes.connects as _con


from typing import  TYPE_CHECKING

if TYPE_CHECKING:
    pass

STORE = STORE_C()
STORE.load_data_reference()

class CentralWindow(CQT.QtWidgets.QMainWindow):
    #=============signal====================
    to_parent_ready: CQT.QtCore.pyqtSignal = CQT.QtCore.pyqtSignal(object)            
    #def on_data_from_child(data, *args):
    #    print('Получены данные')
    #sub_window = CentralWindow(None)
    #sub_window.to_parent_ready.connect(on_data_from_child)
    #sub_window.showMaximized()
    #def bnt_close(self):
    #    self.to_parent_ready.emit(self ,self.data_for_parent)
    #=========================================
    
    def __init__(self,app_self=None):
        """
        BD_users -> app_config -> new_sub_app				new_sub_app.py	0
        :param app_self:
        """

        super(CentralWindow, self).__init__()
        self.VER:str= '0.1'
        self.ui = sub_ui.Ui_MainWindow()
        self.ui.setupUi(self)
        self.app_self = app_self
        DTCLS.app_self = app_self
        DTCLS.sub_self = self

        if DTCLS.app_self:
             self.setStyleSheet(DTCLS.app_self.styleSheet())
        else:
             self._load_free_css()

        self.data_for_parent:list[dict]|None = None

        self.setAttribute(CQT.Qt.WA_DeleteOnClose)
        CQT.connect_to_resize(self, CMS.tmp_dir())

        CQT.load_icons(self, 26, dir=str(F.Cust_path(sub_ui)) + F.sep() + 'icons' + F.sep())
        self.setWindowModality(CQT.Qt.ApplicationModal)

        self.apply_subj()

        _con.load_connects(self)

    def _____________service_______________(self):pass

    def keyReleaseEvent(self, e):
        key = e.key()
        mod = e.modifiers()
        _con.key_release_event(self, key, mod)

    def eventFilter(self, obj, event):
        # noinspection PyUnresolvedReferences
        if isinstance(obj, CQT.QtWidgets.QDockWidget) and event.type() == CQT.QtCore.QEvent.MouseButtonDblClick:
            # noinspection PyUnresolvedReferences
            if event.button() == CQT.QtCore.Qt.LeftButton:
                obj.setFloating(True)
                screen = CQT.QtWidgets.QApplication.primaryScreen()
                rect = screen.availableGeometry()
                if obj.geometry() == rect:
                    # Уже развернут — вернуть нормальный размер
                    # self.ui.dockNavigator.showNormal()
                    obj.showMaximized()
                else:
                    # Растянуть ровно по рабочей области (без панели задач)
                    obj.setGeometry(rect)
                    obj.show()
                return True

        if isinstance(obj, CQT.QtWidgets.QDockWidget) and event.type() == CQT.QtCore.QEvent.Resize:
            if CQT.QtWidgets.QApplication.mouseButtons() == CQT.QtCore.Qt.LeftButton:
                key = f'QDockWidget:{obj.objectName()}'
                target = getattr(self, '_resize_targets', {}).get(key)
                if target is not None:
                    CQT._on_resize_event(self, target)
        return super().eventFilter(obj, event)

    def closeEvent(self, event):
        #before_close(self)
        CFG.BaseSubWindow.close_in_event(self)
        event.accept()

    @classmethod
    def start_sub_app(cls,app_self)->'CentralWindow':
        window_manual = CentralWindow(app_self)
        window_manual.showMaximized()
        return window_manual
    
    def _____________sub__________________(self):
        pass

    def init_data(self):
        CQT.load_resize_splitters(self, CQT.qt_tmp_dir())
        DTCLS.init_data()
        DTCLS.orders_docs = CLSS.OrdersDocs()
        DTCLS.user_cache = CLSS.UserCache()
        DTCLS.analogues = CLSS.Analogues()
        DTCLS.selection_structcard_manager = CLSS.SelectionStructCardManager(self.ui.lbl_curr_file,
                                                                             DTCLS)
        CQT.QtCore.QTimer.singleShot(50, lambda: CQT.load_resize_splitters(self, CMS.tmp_dir()))
        self.fill_docs()



    def _load_free_css(self):
        theme_path = F.sep().join([F.path_to_module_file_c(CFG,False), 'css'])
        CQT.apply_css_theme(self, theme_path + F.sep()  + 'metallic.qss')

    def apply_subj(self,subject_mode:str=None):
        if subject_mode is None:
            subject_mode_str = ''
        else:
            subject_mode_str = f' - {subject_mode}'
        self.NAME_MODULE_BASE = f'Создание РС по деревянным ящикам для процесса ХТС v{self.VER}{subject_mode_str}'
        DTCLS.CONFIG.user_config.set_sub_window_title(self)
        # CONNECTS
        _con.prepare_ui(self)
        if self.app_self:
            CFG.BaseSubWindow.window_binding(self, F.name_of_caller_file(), self.app_self)
            print(f'add sub {CFG.Config.window_manager.active} into window_manager')
        else:
            CFG.BaseSubWindow.set_as_root(self)


        self.init_data()


    def ________________ui_________________(self):pass

    def toggle_dock_floating(self) -> None:
        dock: QtWidgets.QDockWidget = self.ui.dockw_cards

        dock.setFloating(not dock.isFloating())

    def toggle_dock_fullscreen(self) -> None:
        """
        Развернуть плавающий QDockWidget на всю рабочую область экрана.
        Повторный вызов — вернуть к обычному размеру плавающего окна.
        """
        dock: QtWidgets.QDockWidget = self.ui.dockw_cards
        if not dock.isFloating():
            return

        # запоминаем «нормальный» размер — чтобы уметь вернуться
        if not hasattr(dock, "_pre_fs_geometry") or dock._pre_fs_geometry is None:
            dock._pre_fs_geometry = dock.geometry()

        screen = CQT.QApplication.screenAt(dock.geometry().center()) \
                 or CQT.QApplication.primaryScreen()
        rect = screen.availableGeometry()  # без панели задач

        if dock.geometry() == rect:
            # уже развёрнут — восстановить
            if dock._pre_fs_geometry is not None:
                dock.setGeometry(dock._pre_fs_geometry)
                dock._pre_fs_geometry = None
        else:
            dock._pre_fs_geometry = dock.geometry()
            dock.setGeometry(rect)
            dock.show()
            dock.raise_()


    def _____________connects_______________(self):pass

    def tbl_cards_currentChanged(self, *args):
        pass

    def fnc_switch(self,switch_val: bool, row: CQT.TableRow, name_field: str, addit_data, *args):
        row.set_font_format(col_name=CLSS.SimpClsAnalogueTch.КоличествоУпаковок, bold=switch_val)
        ref = row.data(CLSS.SimpClsAnalogueTch.nomen_vid_ref)
        elem =DTCLS.current_card_struct.analogue_rs.get_elem(ref)
        if elem is None:
            return
        elem.use_k = switch_val
        elem.КоличествоУпаковок = DTCLS.current_card_struct.val_tch(elem.nomen_vid_ref)

    def recalc_tch(self):
        tch = DTCLS.current_card_struct.analogue_rs.tch
        for elem in tch:
            row = tch.connect_manager_o.get_table_row(elem.nomen_vid_ref)
            if row is None:
                continue
            elem.КоличествоУпаковок = DTCLS.current_card_struct.val_tch(elem.nomen_vid_ref)

    def recalc_tbl(self):
        DTCLS.current_card_struct.update_data_property('mass_new_form_ui')
        DTCLS.current_card_struct.update_data_property('koef_for_rs_ui')
        if DTCLS.current_card_struct.analogue_rs:
            self.recalc_tch()

    def fill_card_struct_table(self):
        is_read_mode = DTCLS.current_mode_card_struct is CLSS.ModeOpenStructCard_s.read_only
        styleSheet = CQT.MES_EDIT_CSS if not is_read_mode else CQT.MES_CSS

        DTCLS.current_card_struct.connect_manager_o.connect_tbl(CQT.TableContext(self.ui.tbl_tch))
        DTCLS.current_card_struct.connect_manager_o.fill_tbl()

        def fnc_oform(t:CQT.TableContext,*args):

            t.set_style_sheet(styleSheet)
            t.set_rows_height_multiply(2)
            t.hide_if_not_dev(CFG, forced_text=True)

            def fnc_select_cmb(row_o:CQT.TableRow,name_field:str,tc_item:CQT.TCComboBoxItem,*args):
                koef_name = tc_item.data
                koef_o =CLSS.KoefsDifficulty.get_by_name(koef_name)
                DTCLS.current_card_struct.koef_difficulty = koef_o
                self.recalc_tbl()

            def fnc_select_rs(lbl_o:CQT.InteractiveLabelInstance,app_self,i,j,row_o:CQT.TableRow,*args):
                def oform_tbl(tbl,*args):
                    t = CQT.TableContext(tbl)

                    def fnc_adjust(t:CQT.TableContext,row_o:CQT.TableRow,name_field:str,new_val:str,old_val:str,addit_data,*args)->bool:
                        if F.is_numeric(new_val):
                            new_val_float = F.valm(new_val)
                            if new_val_float > 0:
                                ref = row_o.value('ref_key')
                                rs_o = DTCLS.analogues.get_by_ref(ref)
                                if rs_o is None:
                                    raise Exception(f'Не найден аналог с ref_key={ref}')
                                rs_o.update_weight(new_val_float)
                                row_o.set_value('weight',new_val_float)
                                return True

                    t.set_editable('weight')
                    t.connect_cell_edit(fnc_adjust)
                    t.hide_if_not_dev(CFG, forced_text=True)
                    pass



                text_data,aliases = DTCLS.analogues.template()
                rez = CQT.msgboxg_get_table(DTCLS.sub_self,'Выбор аналога',text_data,styleSheet=CQT.MES_EDIT_CSS,
                                      ExtendedSelection=False,
                                            func_oform_tbl=oform_tbl,aliases_header=aliases)
                if not rez:
                    return
                ref = rez['ref_key']
                rs_o = DTCLS.analogues.get_by_ref(ref)
                if rs_o is None:
                    raise Exception(f'Не найден аналог с ref_key={ref}')

                DTCLS.current_card_struct.analogue_rs = rs_o
                CQT.clear_tbl(self.ui.tbl_prev_rs)
                lbl_o.set_text(row_o.value('value'))
                self.recalc_tbl()

            def fnc_adjust(t:CQT.TableContext,name_field:str,row:CQT.TableRow,new_val,old_val,add_data=None)->bool:
                name_row = row.value('_name')
                if name_row == 'mass_clear':
                    if not F.is_numeric(new_val):
                        return False
                    fix_val = F.valm(new_val)
                    DTCLS.current_card_struct.mass_clear = fix_val


                if name_row == 'count_product':
                    if not F.is_numeric_positive_integer(new_val):
                        return False
                    fix_val = F.valm(new_val)
                    DTCLS.current_card_struct.count_product = fix_val


                self.recalc_tbl()
                return True

            def fnc_select_nomenclature(lbl_o:CQT.InteractiveLabelInstance,self_app:CentralWindow,i:int,j:int,addit_data,*args):
                row:CQT.TableRow = addit_data[0]
                t:CQT.TableContext = addit_data[1]

                def fnc_oform_nomen(tbl:CQT.QtWidgets.QtableWidget,*args):
                    t = CQT.TableContext(tbl)
                    t.hide_if_not_dev(CFG)
                    pass

                REF_MODEL_EQUIPMENT = '64345613-ffcf-11ef-8625-00d861dd2b4a'

                rez = CQT.msgboxg_get_table(self, 'Выбор номенклатуры', CLSS.Nomenclature({REF_MODEL_EQUIPMENT}).data,
                                            styleSheet=CQT.ERP_CSS,
                                            selection_from_tbl=True, selectRows=True, ExtendedSelection=False,
                                            func_oform_tbl=fnc_oform_nomen)

                if not rez:
                    return
                lbl_o.set_text(rez['Наименование'])
                DTCLS.current_card_struct.set_nomen(rez['Наименование'],rez['_ref'])
                pass #row.value('value')

            def fnc_clear_nomenclature(lbl_o:CQT.InteractiveLabelInstance,self_app:CentralWindow,i:int,j:int,addit_data,*args):
                row:CQT.TableRow = addit_data[0]
                t:CQT.TableContext = addit_data[1]
                lbl_o.set_text('')
                DTCLS.current_card_struct.nomen = None

            if not is_read_mode:
                t.add_cell_edit_events(fnc_adjust)
            if not is_read_mode:
                for row in t.rows():
                    name = row.data('_name')
                    if name == 'nomen':
                        widg = CQT.add_interactive_label(t.tbl, row.i, t.nf['value'], row.value('value'),
                                                         parent_self=self, make_label_opacity=True)

                        widg.add_button('', 'Выбор',
                                        fnc_select_nomenclature,
                                        cell_val=(row, t), img_path=F.sep().join([F.path_to_caller_file_c(),
                                                                                  'icons', 'select_from']))
                        widg.add_button('', 'Очистить',
                                        fnc_clear_nomenclature,
                                        cell_val=(row, t), img_path=F.sep().join([F.path_to_caller_file_c(),
                                                                                  'icons', 'close']))

                    if name == 'mass_clear':
                        row.set_editable('value')

                    if name == 'count_product':
                        row.set_editable('value')

                    if name == 'koef_output':
                        pass

                    if name == 'koef_difficulty':
                        cmb_data = CQT.TCComboBoxData()
                        for it in CLSS.KoefsDifficulty.items():
                            cmb_data.add_item(it.name, it.text, str(it), it == CLSS.KoefsDifficulty.base)

                        row.add_combobox('value',cmb_data,fnc_select_cmb)

                    if name == 'analogue_rs':
                        widg = CQT.add_interactive_label(t.tbl, row.i, t.nf['value'], row.value('value'),
                                                         parent_self=self)
                        widg.add_button('Выбор РС', on_clicked=fnc_select_rs,
                                        cell_val=row, img_path=F.sep().join([F.path_to_execut_file_c(),
                                                                             'icons', 'btn_select']))

                    if name == 'mass_new_form':
                        pass

                    if name == 'koef_for_rs':
                        pass


        t = CQT.TableContext(self.ui.tbl_tch)
        fnc_oform(t)

    def btn_load_card_struct(self):
        t = CQT.TableContext(self.ui.tbl_cards)
        row = t.current_row()
        if row.no_selection:
            return
        DTCLS.current_card_id = row.value('uuiD_card')

        card_o = DTCLS.orders_docs.get_card(DTCLS.current_card_id)
        if not card_o.count_revs:
            return
        if card_o.count_revs == 1:
            rev_id = card_o.last_rev.rev
        else:
            tbl_text, aliases = card_o.get_template_versions()

            def fnc_oform_tbl(tbl):
                t = CQT.TableContext(tbl)
                t.hide_if_not_dev(CFG,True)

            rez =CQT.msgboxg_get_table(self,'Выбор ревизии',tbl_text,styleSheet=CQT.MES_CSS,
                                  selection_from_tbl=True,selectRows=True,ExtendedSelection=False,
                                  aliases_header=aliases, func_oform_tbl=fnc_oform_tbl)
            if not rez:
                return
            rev_id = int(rez['rev'])

        card_o.set_current_rev(rev_id)
        succ ,result =  card_o.get_structure()
        if not succ:
            CQT.msgbox(result)
            return
        DTCLS.current_card_struct = result
        DTCLS.current_mode_card_struct = CLSS.ModeOpenStructCard_s.read_only
        DTCLS.selection_structcard_manager.update_ui(card_o)

        self.fill_card_struct_table()

    def btn_create_card(self):
        t = CQT.TableContext(self.ui.tbl_cards)
        row = t.current_row()
        if row.no_selection:
            return
        DTCLS.current_card_id = row.value('uuiD_card')
        card_o =DTCLS.orders_docs.get_card(DTCLS.current_card_id)
        answ = ''
        if card_o.count_revs:
            succ , answ = CQT.get_dialog_choose_text(self,'Коментарий новой ревизии',
                                       placeholderText='Изменено ... по ... от ...')
            if not succ:
                return

        CQT.clear_tbl(self.ui.tbl_prev_rs)
        CQT.clear_tbl(self.ui.tbl_new_rs)

        DTCLS.new_card_struct_rev_name = answ

        card_struct = None
        #if F.existence_file_c('tmp_dump'):
        #    card_struct = F.load_file_pickle('tmp_dump')

        if not card_struct:
            card_struct = CLSS.CardStruct()
        DTCLS.current_card_struct = card_struct
        DTCLS.current_mode_card_struct = CLSS.ModeOpenStructCard_s.create

        DTCLS.selection_structcard_manager.update_ui(card_o)
        self.fill_card_struct_table()

    def btn_gen_lists_tch(self):

        if DTCLS.current_card_struct is None:
            return
        if not DTCLS.current_card_struct.ready_gen:
            CQT.msgbox(f"Не заполнены данные")
            return



        CQT.clear_tbl(self.ui.tbl_prev_rs)
        CQT.clear_tbl(self.ui.tbl_new_rs)


        rs_o = DTCLS.current_card_struct.analogue_rs
        if rs_o is None:
            return
        rs_o.load_tch()

        t = CQT.TableContext(self.ui.tbl_prev_rs)
        rs_o.tch.connect_manager_o.connect_tbl(t)
        rs_o.tch.connect_manager_o.fill_tbl()


        def fnc_oform(t:CQT.TableContext):
            t.hide_if_not_dev(CFG, True)
            t.set_text_align(CLSS.SimpClsAnalogueTch.to_delete, t.AlignsText.right)

            def fnc_select_to_del(val: bool, row: CQT.TableRow, name_field: str, addit_data, *args):
                row.set_font_format(strike_out=val)
                if val:
                    row.set_color_font(*CMS.Colors.dull_black.rgb)
                else:
                    row.set_color_font(*CMS.Colors.black.rgb)
                ref = row.value(CLSS.SimpClsAnalogueTch.nomen_vid_ref)

                elem = DTCLS.current_card_struct.analogue_rs.get_elem(ref)
                elem.to_delete = val

            for row in t.rows():
                row.add_check_box(CLSS.SimpClsAnalogueTch.to_delete,
                                  row.value(CLSS.SimpClsAnalogueTch.to_delete, get_cust_content=True), fnc_select_to_del
                                  , addit_data=t)
                row.add_check_box_switcher(CLSS.SimpClsAnalogueTch.use_k,
                                           row.value(CLSS.SimpClsAnalogueTch.use_k, get_cust_content=True),
                                           self.fnc_switch)

            self.recalc_tch()



        fnc_oform(t)
        CQT.fill_filtr_c(self, self.ui.tbl_prev_rs_filtr, self.ui.tbl_prev_rs, hidden_scroll=True, show_header=False)


    def btn_apply_rs(self):
        if not DTCLS.current_card_struct:
            CQT.msgbox(f"Не заполнены данные")
            return
        if not DTCLS.current_card_struct.ready_gen:
            CQT.msgbox(f"Не заполнены данные")
            return

        DTCLS.current_card_struct.load_new_rs()

        t = CQT.TableContext(self.ui.tbl_new_rs)
        DTCLS.current_card_struct.new_rs.connect_manager_o.connect_tbl(t)
        DTCLS.current_card_struct.new_rs.connect_manager_o.fill_tbl()

        t.hide_if_not_dev(CFG)

        def fnc_check_existance_rs(lblself:CQT.InteractiveLabelInstance,self, row, col,row_o:CQT.TableRow,*args):
            text = row_o.data('value')
            info = DTCLS.current_card_struct.new_rs.is_exist()

            def fnc_oform(tbl:CQT.QTableWidget):
                t = CQT.TableContext(tbl)
                t.hide_if_not_dev(CFG,True)

            if info is None:
                CQT.msgbox(f"{CEMOJ.СтатусыПроизводства.success.symbol} Дубликаты не найдены")
            else:
                CQT.msgboxg_get_table_ok_inf(DTCLS.sub_self,'Найдено в ЕПР',info,styleSheet=CQT.ERP_CSS,
                                         aliases_header=CLSS.SimpClsCheckNomen.DICT_ALIASES,func_oform_tbl=fnc_oform)
            pass

        for row in t.rows():
            name_row = row.value('_name')
            if name_row == 'name':
                def fnc_on_after_commit(lbl_o:InteractiveLabelInstance, i,j,new_text,old_text,*args):
                    DTCLS.current_card_struct.new_rs.name = new_text


                config_widget = CQT.InteractiveLabelEditorConfig(on_after_commit=fnc_on_after_commit,
                                                                 add_pen_button=False)
                widg = CQT.add_interactive_label(t.tbl, row.i, t.nf['value'], row.value('value'),
                                                 parent_self=self, editable=True,editor_config=config_widget)
                widg.label.setCursor(CQT.Cursors.ibeam.objQt)
                widg.add_button('', 'Проверить наличие',
                                fnc_check_existance_rs,
                                cell_val=row, img_path=F.sep().join([F.path_to_caller_file_c(),
                                                                          'icons', 'select_from']))

    def btn_create_rs(self):
        if DTCLS.current_card_id is None:
            CQT.msgbox('Не выбрана карточка')
            return
        ct_crd_o = DTCLS.current_card_struct
        if ct_crd_o is None:
            return
        if not ct_crd_o.new_rs.name_checked:
            CQT.msgbox(f"{CEMOJ.Эмоции.confused.symbol} Не доступно создание, не проверено имя")
            return

        if not ct_crd_o.ready_create:
            CQT.msgbox(f'Не готовы данные для создания РС')
            return


        crd_stct_c = CLSS.CardStruct
        data_result = None
        if not 'debug':
            if F.existence_file_c('data_result'):
                data_result = F.load_file_pickle('data_result')

        if data_result is None:

            data_result = ct_crd_o.create_new_rs()
            if data_result is None:
                return

            data_result.connect_manager_o.disconnect_tbl()
            F.save_file_pickle('data_result',data_result )

        ct_crd_o.update_data_property(crd_stct_c.link_out_rs)
        ct_crd_o.update_data_property(crd_stct_c.code_out_rs)
        ct_crd_o.update_data_property(crd_stct_c.name_out_rs)


        def fnc_oform(t:CQT.TableContext):

            t.hide_if_not_dev(CFG,True)

            def fnc_dbl_click_link(t:CQT.TableContext,i:int,name_field:str,*args):
                def open_link(ref, doc_name) -> bool:
                    succ, link = APIERP.open_in_1c(ref, doc_name)
                    line, out_link = APIERP._generate_link(ref, doc_name)
                    if not succ:
                        CQT.msgbox(f'Ошибка открытия ссылки, скопирована в буфер обмена')
                    return succ
                if i == 2 and name_field == 'value':
                    open_link(data_result.RefKey,'Справочник.РесурсныеСпецификации')


            def fnc_oform_cur(t:CQT.TableContext,i:int,j:int,*args):
                row = t.get_row(i)
                name = row.data(data_result.connect_manager_o.template_mngr.TRANSPONE_NAME)
                if name == CLSS.SimpClsResult_created_rs.Ссылка:
                    return True
                return False

            t.add_column_events('value', on_double_click=fnc_dbl_click_link,fnc_oform_cur=fnc_oform_cur)

            pass

        self.btn_save_card_struct()
        self.update_table()

        rez =data_result.connect_manager_o.dialog_tbl(DTCLS.sub_self,'Созданная РС',fnc_oform,disable_btn1=True,btn0_name='ОК')
        CQT.clear_tbl(self.ui.tbl_new_rs)
        CQT.clear_tbl(self.ui.tbl_tch)
        CQT.clear_tbl(self.ui.tbl_prev_rs)
        pass


    def btn_save_card_struct(self):
        if DTCLS.current_card_id is None:
            CQT.msgbox('Не выбрана карточка')
            return
        card_st_o = DTCLS.current_card_struct
        card_st_o.connect_manager_o.disconnect_tbl()
        card_o = DTCLS.orders_docs.get_card(DTCLS.current_card_id)
        card_o.save_structure(card_st_o,CFG.Config.user_config.User.ID_ФизЛица,DTCLS.new_card_struct_rev_name)
        DTCLS.current_card_struct = None
        DTCLS.current_card_id = None
        DTCLS.current_mode_card_struct = None


    def update_table(self):
        self.fill_docs()

    def _____________main_______________(self):pass

    def fill_docs(self):

        DTCLS.orders_docs.update(DTCLS.user_cache)
        template = DTCLS.orders_docs.list_orders_docs
        CQT.fill_wtabl(template,self.ui.tbl_cards,styleSheet=CQT.MES_EDIT_CSS ,selectionBehavior=CQT.SelectionBehaviors.SelectRows,
        selectionMode=CQT.SelectionModes.SingleSelection,aliases_header=DTCLS.orders_docs.DICT_ALIASES,sortingEnabled=True)
        t = CQT.TableContext(self.ui.tbl_cards)
        t.set_fields_movable(tbl_f=self.ui.tbl_cards_filtr)
        t.hide_if_not_dev(CFG,forced_text=True)

        for text,i in t.nft.items():
            name = t.name_by_idx(i)
            if 'карточк' in text:
                t.set_color_background(233,244,244,col_name=name)
            elif 'процесс' in text:
                t.set_color_background(244,244,233,col_name=name)

        CQT.fill_filtr_c(self,self.ui.tbl_cards_filtr,self.ui.tbl_cards,show_header=False,hidden_scroll=True,
                         combo_dict={'этап_proc':None,'статус_proc':None},
                         check_box_dict={'ответственный_proc':None})


    def _____________________________(self):pass


if __name__ == "__main__":

    from project_cust_38.Cust_application import install_crash_guard, SafeApplication
    app = SafeApplication(sys.argv)
    CQT.QtWinExtras.QtWin.setCurrentProcessExplicitAppUserModelID(
        f'Powerz.BAG.SustControlWork.0.0.0 {F.name_of_caller_file()}')
    app.setWindowIcon(CQT.QtGui.QIcon(os.path.join(F.path_to_caller_file_c(False), "icons", "icon.png")))
    install_crash_guard(app, app_name='',user_name='', log_qt_warnings=False,log_qt_debug_info=False, enable_native_fault_handler=False)
    sub_window = CentralWindow(None)
    sub_window.showMaximized()
    sys.exit(app.exec())
