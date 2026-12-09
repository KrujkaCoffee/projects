from project_cust_38 import Cust_emoji as CEMOJ
from project_cust_38 import Cust_Functions as F
from project_cust_38 import Cust_Qt as CQT
from project_cust_38 import Cust_SQLite as CSQ
from project_cust_38 import Cust_config as CFG
from project_cust_38.user_cache import UserCache as USR_CACHE
import project_cust_38.Cust_docs as CDCS
from datetime import datetime as DT
from enum import Enum
from typing import Iterable
from dataclasses  import dataclass
import project_cust_38.api_erp_commands as APIERP
import project_cust_38.Cust_resource_creator as RESMNGR
import project_cust_38.Cust_mes as CMS
from project_cust_38.Cust_mes import _ImportDb
CFGo = CFG.Config()

def _______service_____():pass


@dataclass(frozen=True)
class ModeOpenStructCard:
    name: str
    text: str
    emo: str


class ModeOpenStructCard_s(F.Registry[ModeOpenStructCard]):
    _value_type = ModeOpenStructCard
    read_only = ModeOpenStructCard('read_only', 'Просмотр', CEMOJ.ПоказателиМетрики.eye.symbol)
    create = ModeOpenStructCard('create', 'Созание', CEMOJ.ОперацииПроизводства.maintenance.symbol)


class CardRevDocs(_ImportDb):
    DICT_ALIASES = {
        'uuid_card': '_uuid_card',
        'rev': '№ рев.',
        'data_calc': '_data',
        'date': 'Дата',
        'ref_user': '_ref_user',
        'user': 'ФИO',
        'comment': 'Примечание',
    }

    def __init__(self,item:dict):
        self.uuid_card:str = None
        self.rev:int = None
        self.data_calc:str = None
        self.date:str = None
        self.ref_user:str = None
        self.user:str = None
        self.comment:str = None

        self.parce_row_dict(item,  False, True)


    def template(self)->dict:
        return {k: getattr(self, k,"") for k in self.DICT_ALIASES}

    def __repr__(self):
        return f"CardRevDocs(rev_file={self.rev}, date='{self.date}', ref_user='{self.ref_user}', comment='{self.comment}')"




@dataclass(frozen=True)
class TypeCardStructAttr:
    name: str
    emo: str

    def __str__(self):
        return self.emo

    def __repr__(self):
        return f'{self.name}-{self.emo}'

class TypeCardStructAttr_s(F.Registry[TypeCardStructAttr]):
    _value_type = TypeCardStructAttr

    calculate = TypeCardStructAttr(name='calculate', emo=CEMOJ.ОперацииПроизводства.calculated.symbol)
    const = TypeCardStructAttr(name='const', emo=CEMOJ.ОборудованиеИнструменты.lock.symbol)
    link = TypeCardStructAttr(name='link', emo=CEMOJ.ОборудованиеИнструменты.link.symbol)
    tip = TypeCardStructAttr(name='tip', emo=CEMOJ.ДокументыДанные.archive.symbol)
    var = TypeCardStructAttr(name='var', emo=CEMOJ.ДокументыДанные.receiving.symbol)



class NewRs(CQT.TableConnectMngr, F._SimpMeta):
    DICT_ALIASES = {
        'name':'Наименование ресурсной ',
        'start':'Начало действия ресурсной',
        'end':'Конец действия ресурсной',
    }
    def __init__(self,
                 name:str|None = None
                 ):
        super().__init__()
        self.name:str=name
        self.start:DT=F.now('')
        self.name_checked:bool = False
        self.link:str = None
        self.ref:str = None
        self.code:str = None


    @property
    def start_erp(self):
        return F.datetostr(self.start,"%Y-%m-%d")

    @property
    def end_erp(self):
        return F.datetostr(F.add_months(self.start, 3),"%Y-%m-%d")

    @property
    def end(self)->DT:
        return  F.add_months(self.start, 3)

    def is_exist(self)->None|list:
        tmp_name = "Линзовый компенсатор ЛК.2008044.32"
        tmp_name = self.name
        try:
            data_info = RESMNGR.ResourceSpecification.is_exist_by_name(tmp_name)
        except Exception as e:
            CQT.msgbox(f'Ошибка {e}')
            return []
        def convert_date(date_str):
            if F.is_date(date_str, "%Y-%m-%dT%H:%M:%S"):
                return F.dateStrToStr(date_str, "%Y-%m-%dT%H:%M:%S", "%d.%m.%Y")
            return date_str

        if data_info:
            data_template = [SimpClsCheckNomen._from_dict(_) for _ in data_info]
            for it in data_template:
                it.ПометкаУдаления = CEMOJ.СтатусыПроизводства.error.symbol if it.ПометкаУдаления else ""
                it.НачалоДействия =convert_date(it.НачалоДействия)
                it.КонецДействия =convert_date(it.КонецДействия)
            return [_.to_dict() for _ in data_template]
        else:
            self.name_checked = True

class CSNomen():
    def __init__(self,name,ref_key):
        self.name:str = name
        self.ref_key:str = ref_key

    def __str__(self):
        return f'{self.name}'

    def __repr__(self):
        return f'{self.name}-{self.ref_key}'

class SimpClsResult_created_rs(CQT.TableConnectMngr, F._SimpMeta):
    Код: str
    RefKey: str
    ЕстьОшибки: bool
    Ошибки: list
    Ссылка: str
    name: str

    DICT_ALIASES = {
        "name" : "Наименование",
        "Код" : "Код",
        "Ссылка" : "Ссылка",

        }

    def link_ui(self,data:str,row:CQT.TableRow,field_name:str):
        name = row.data(self.connect_manager_o.template_mngr.TRANSPONE_NAME)
        if name == 'Ссылка':
            row.set_color_font(*CMS.Colors.link_blue.rgb, col_name='value')
            row.set_font_format(underline=True, col_name='value')

    def template_transpose_adjust(self,data:list[dict],aliases:dict[str,str]) ->list[dict]:
        self.connect_manager_o.register_ui_format(self.link_ui,self.connect_manager_o.template_mngr.TRANSPONE_VALUE_NAME)
        return data,aliases



class CardStruct(CQT.TableConnectMngr, F._SimpMeta):

    DICT_ALIASES = {
        'nomen':'Номенклатура',
        'mass_clear':'Масса чистого\nизделия, кг',
        'count_product':'Количество изделий\nв оснастке, шт',
        'koef_output':'Коэффициент выхода\nгодного (Квг)',
        'koef_difficulty':'Коэффициент\nсложности геометрии',
        'analogue_rs':'Маркировка аналога\nиз базы',
        'mass_new_form_ui':'Расчетная масса брутто\nновой формы, кг',
        'koef_for_rs_ui':'Коэффициент для\nрасчета РС',
        'link_out_rs':'Ссылка на ресурсную\nв ЕРП',
        'code_out_rs':'Код РС',
        'name_out_rs':'Наименование\nресурсной',


    }
    DICT_TYPE_ATTR = {
        'nomen': TypeCardStructAttr_s.var,
        'mass_clear': TypeCardStructAttr_s.var,
        'count_product': TypeCardStructAttr_s.var,
        'koef_output': TypeCardStructAttr_s.const,
        'koef_difficulty': TypeCardStructAttr_s.calculate,
        'analogue_rs': TypeCardStructAttr_s.var,
        'mass_new_form_ui': TypeCardStructAttr_s.calculate,
        'koef_for_rs_ui': TypeCardStructAttr_s.calculate,
        'link_out_rs': TypeCardStructAttr_s.link,
        'code_out_rs': TypeCardStructAttr_s.tip,
        'name_out_rs': TypeCardStructAttr_s.tip,

    }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.nomen:CSNomen = None
        self.mass_clear = 0
        self.count_product = 0
        self.koef_output = 0.5
        self.koef_difficulty:KoefDifficulty = KoefsDifficulty.base
        self.analogue_rs:AnalogueRS|None = None
        self.new_rs:NewRs = None

    @property
    def link_out_rs(self):
        if self.new_rs:
            if self.new_rs.ref:
                return self.new_rs.link


    @property
    def code_out_rs(self):
        if self.new_rs:
            if self.new_rs.ref:
                return self.new_rs.code

    @property
    def name_out_rs(self):
        if self.new_rs:
            if self.new_rs.ref:
                return self.new_rs.name

    @property
    def mass_new_form(self)->float:
        if self.mass_clear == 0:
            return 0
        rez = self.mass_clear * self.count_product/self.koef_output
        return rez

    @property
    def mass_new_form_ui(self)->str:
        return str(round(self.mass_new_form,2))

    @property
    def koef_for_rs(self)->float:
        if self.analogue_rs is None:
            return 0
        if self.analogue_rs.weight == 0:
            return 0
        rez = self.mass_new_form/self.analogue_rs.weight*self.koef_difficulty.val
        return rez
    @property
    def koef_for_rs_ui(self)->str:
        return str(round(self.koef_for_rs,2))

    def val_tch(self,nomen_vid_ref:str)->int|float|None:
        if self.analogue_rs is None:
            return None

        elem = self.analogue_rs.get_elem(nomen_vid_ref)
        if elem.use_k:
            if elem.ЭтоПКИ:
                return F.round_up(elem.КоличествоУпаковок_base * self.koef_for_rs)
            return round(elem.КоличествоУпаковок_base * self.koef_for_rs,2)
        return elem.КоличествоУпаковок_base

    def load_new_rs(self)->bool|NewRs:
        if self.nomen is None:
            print('Не выбрана номенклатура')
            return False
        self.new_rs = NewRs(f'{self.nomen.name}(ТКП)')
        return self.new_rs

    def formatter_emo(self,data,t_row_o:CQT.TableRow,field_name:str,*args):
        name = t_row_o.data(self.connect_manager_o.template_mngr.TRANSPONE_NAME)
        return self.DICT_TYPE_ATTR[name]

    def template_transpose_adjust(self,data: list[dict],aliases:dict)->tuple[list[dict],dict]:
        data = F.insert_key_to_dicts(data, 1, 'emo', '')
        aliases['emo'] = ''
        self.connect_manager_o.register_ui_text(self.formatter_emo,'emo')
        return data, aliases

    @property
    def ready_create(self):

        if self.ready_gen and self.new_rs and self.new_rs.name_checked:
                return True
        return False

    @property
    def ready_gen(self):
        if self.koef_for_rs > 0 and self.mass_new_form > 0:
            if self.analogue_rs is not None:
                return True
        return False


    def set_nomen(self,name,ref_key)->CSNomen:
        self.nomen = CSNomen(name,ref_key)
        return self.nomen

    def create_new_rs(self)->SimpClsResult_created_rs|None:
        ПодразделениеДиспетчер = RESMNGR.SubdivisionsData._hnt_планово_диспетчерский_отдел_производства_келаст_производственные_подразделения_келаст_00_000112
        РодительКод = RESMNGR.GroupResData._hnt_модельная_оснастка_таткуз_ткп_келаст_00_059339
        # ВариантПодбораВДокументы = VariationsrespecificationdocumentsData._hnt_вручную_1
        СпособРаспределенияЗатратНаВыходныеИзделия = RESMNGR.TheMethodOfAllocatingTheCostOfTheOutputProductsData._hnt_по_долям_стоимости_0
        # Шапка
        hat = RESMNGR.ResourceHeader(
            ОсновноеИзделиеКод=RESMNGR.MainProduct.find_by_ref(self.nomen.ref_key),
            Наименование=self.new_rs.name,
            ТекущийПользователь=RESMNGR.CurrentUser(F.user_full_namre()),
            ДатаНачала=self.new_rs.start_erp,
            ДатаОкончания=self.new_rs.end_erp,
            ПодразделениеДиспетчер=ПодразделениеДиспетчер,
            РодительКод=РодительКод,
            # ВариантПодбораВДокументы=ВариантПодбораВДокументы,
            Описание=f'Создано автоматически через {CFGo.window_manager.active.window.NAME_MODULE_BASE}',
            СпособРаспределенияЗатратНаВыходныеИзделия=СпособРаспределенияЗатратНаВыходныеИзделия,
            ИмяБазы = 'ERP'
        )

        # Этап
        Подразделение = RESMNGR.SubdivisionsData._hnt_столярный_цех_производства_келаст_цеха_келаст_00_000074
        stage_data = RESMNGR.StageData(
            Подразделение=Подразделение,
            ДлительностьМинут='0'
        )

        for elem in self.analogue_rs.tch:
            if elem.to_delete:
                continue
            count_mat = self.val_tch(elem.nomen_vid_ref)
            if elem.Тип == 'М':
                СтатьяКалькуляции = RESMNGR.ArticulationArticlesData.find_by_ref( elem.СтатьяКалькуляции_ref)
                СпособПолучения = RESMNGR.MethodOfObtainingMaterialspecificationsData.find_by_ref( elem.СпособПолученияМатериала_ref)
                ИсточникПолученияПолуфабриката = None
                if elem.ИсточникПолученияПолуфабриката_ref:
                    ИсточникПолученияПолуфабриката = RESMNGR.SourceOfTheHalffactoryReceipt.find_by_ref(elem.ИсточникПолученияПолуфабриката_ref)

                # Материалы
                mat = RESMNGR.Material(elem.Код, count_mat, СтатьяКалькуляции, СпособПолучения,
                                ИсточникПолученияПолуфабриката)
                stage_data.add_material(mat)
            else:

                ВидРабот = RESMNGR.TypeOfWorkData.find_by_code(elem.Код)
                # Трудозатраты
                labor = RESMNGR.LaborCost(ВидРабот, count_mat)
                stage_data.add_labor(labor)

        stage = RESMNGR.Stage("Изготовление тары и форм", stage_data)

        # Итог
        spec = RESMNGR.ResourceSpecification(hat)
        spec.add_stage(stage)

        print(spec.to_json())
        succ,rez_data = spec.send(False, return_err=True)
        if not succ:
            CQT.msg_box(f'Ошибка создания РС: {rez_data}')
            return
        result_o = SimpClsResult_created_rs._from_dict(rez_data)
        self.new_rs.code = result_o.Код
        self.new_rs.ref = result_o.RefKey
        self.new_rs.link = result_o.Ссылка
        result_o.name = self.new_rs.name
        return result_o



class CardDocs():
    _db = CFGo.project.db_dse
    def __init__(self,
                 шифрИзделия_card:str,
                 iD_card:str,
                 датаСоздания_card:str,
                 наименование_card:str,
                 номерПозиции_card:str,
                 названиеВарианта_card:str,
                 ссылкаДокс_card:str,
                 uuiD_card:str
                 ):
        self.шифрИзделия_card:str = шифрИзделия_card
        self.iD_card:str = iD_card
        self.датаСоздания_card:str = датаСоздания_card
        self.наименование_card:str = наименование_card
        self.номерПозиции_card:str = номерПозиции_card
        self.названиеВарианта_card:str = названиеВарианта_card
        self.ссылкаДокс_card:str = ссылкаДокс_card
        self.uuiD_card:str = uuiD_card
        self._current_rev:CardRevDocs = None
        self._dict_revs:dict[int,CardRevDocs] = None

    @property
    def current_rev(self)->CardRevDocs:
        return self._current_rev

    @property
    def count_revs(self)->int:
        return len(self._dict_revs)

    @property
    def last_rev(self)->CardRevDocs:
        for rev in self._dict_revs.values():
            return rev

    def set_current_rev(self,id_rev:int):
        self._current_rev  = self._dict_revs[id_rev]

    def get_template_versions(self)->tuple[list[str],dict]:
        return [_.template() for _ in self._dict_revs.values()], CardRevDocs.DICT_ALIASES

    def get_list_versions(self):
        list_files = CSQ.custom_request_c(self._db, f"""SELECT 
                uuid_card,
                 rev, 
                    date, 
                    ref_user, 
                    ФизическиеЛица.Наименование as user,
                    comment 
                 FROM constr_rs_by_wooden_boxes
                  INNER JOIN ФизическиеЛица ON ФизическиеЛица.ФизическоеЛицо_Key = constr_rs_by_wooden_boxes.ref_user
                  WHERE 
                            uuid_card = '{self.uuiD_card}';""", rez_dict=True,attach_dbs=CFGo.project.db_users)
        self._dict_revs = dict()
        for it in list_files:
            rev_o = CardRevDocs(it)
            self._dict_revs[rev_o.rev] = rev_o

    def new_rev_id(self):
        if self._dict_revs is None:
            raise ValueError(f"Не загружены ревизии")
        max_id = max(self._dict_revs.keys()) if self._dict_revs else -1
        return max_id + 1

    def save_structure(self, data: dict, ref_user: str, comment: str = "") -> bool:
        uuid_card = self.uuiD_card

        new_id_rev = self.new_rev_id()
        tmp_data = [uuid_card,  new_id_rev, F.to_binary_pickle(data), F.now(), ref_user, comment]
        rez = CSQ.custom_request_c(self._db, f"""INSERT INTO constr_rs_by_wooden_boxes 
         (uuid_card,rev,data_calc,date,ref_user,comment) VALUES ({CSQ.questions_for_mask(tmp_data)});""",
                                   list_of_lists_c=[tmp_data])
        if rez:
            self.get_list_versions()
            self.set_current_rev(new_id_rev)
        return rez

    def get_structure(self) -> tuple[bool, str|CardStruct]:
        uuid_card = self.uuiD_card
        if self._current_rev is None:
            raise Exception("Не задан номер ревизии")
        rez = CSQ.custom_request_c(self._db, f"""SELECT data_calc FROM constr_rs_by_wooden_boxes 
          WHERE  uuid_card = ? and rev = ?;""", list_of_lists_c=[[uuid_card, self._current_rev.rev]], rez_dict=True, one=True)
        if not rez:
            return rez
        try:
            return True, F.from_binary_pickle(rez['data_calc'])
        except:
            return False, 'Данные повреждены'




    def __repr__(self):
        return (f"CardDocs(шифр='{self.шифрИзделия_card}', "
                f"ID='{self.iD_card}', "
                f"наименование='{self.наименование_card}', "
                f"позиция='{self.номерПозиции_card}', "
                f"вариант='{self.названиеВарианта_card}')")

    def __str__(self):
        rev_str = ''
        if self._current_rev:
            rev_str = f"- рев. {self._current_rev.rev}"
        return (f"№{self.iD_card} {self.наименование_card} поз. {self.номерПозиции_card}{rev_str}")

class SelectionStructCardManager():
    def __init__(self,lbl_curr_file:CQT.QtWidgets.QLabel, data_class):
        self.lbl_curr_file:CQT.QtWidgets.QLabel = lbl_curr_file
        self._data_class = data_class

    @property
    def current_mode(self)->ModeOpenStructCard:
        return self._data_class.current_mode_card_struct

    def update_ui(self,card_docs:CardDocs|None=None):
        text = self._gen_text(card_docs=card_docs)
        self._set_val(text)
        pass

    def _gen_text(self,card_docs:CardDocs|None=None):
        base = 'Просмотр РС:'
        if self.current_mode == ModeOpenStructCard_s.create:
            base = 'Создание РС:'

        emo = self.current_mode.emo

        name = ''
        if card_docs:
            name = str(card_docs)

        return f'{emo} {base} {name}'

    def _set_val(self,val:str):
        self.lbl_curr_file.setText(val)

class CacheProcessDocs():
    def __init__(self, date:DT=None, data:list[dict]|None=None):
        self.date:DT = None
        self.data:list[dict] = []
        self.hash_dirs:str = str


class UserCache(USR_CACHE):
    def __init__(self):
        super().__init__()
        self.process_docs_dict:dict[str, CacheProcessDocs]|None = dict()
        self.load()

    def new_process_docs(self, hash:str='')->CacheProcessDocs:
        new_cache_process_docs = CacheProcessDocs()
        self.process_docs_dict[hash] = new_cache_process_docs
        return new_cache_process_docs

class StuctRowInfo():
    def __init__(self,uuid_card:str,count:int=0):
        self.uuid_card = uuid_card
        self.count = count

    def to_ui(self)->str:
        LIMIT = 5
        count_limited = min(self.count,LIMIT)
        fl_over = self.count > LIMIT
        return  f"""{CEMOJ.ПерсоналРоли.star.symbol*count_limited}{CEMOJ.ДокументыДанные.plus.symbol if fl_over else ''}"""



class OrdersDocs:
    def __init__(self,):
        self.DICT_ALIASES = {
            "structures": "РС",
            "шифрИзделия_card": "Шифр\nкарточки",
            "iD_card": "№\nкарточки",
            "датаСоздания_card": "Дата создания\nкарточки",
            "наименование_card": "Наименование\nкарточки",
            "номерПозиции_card": "Позиция\nкарточки",
            "названиеВарианта_card": "Вариант\nкарточки",
            "ссылкаДокс_card": "Ссылка\nкарточки",


            "наименование_папки_proc": "Папка\nпроцесса",
            "iD_proc": "№\nпроцесса",
            "статус_proc": "Статус\nпроцесса",
            "схема_proc": "Схема\nпроцесса",
            "датаЗапуска_proc": "Дата запуска\nпроцесса",
            "ответственный_proc": "Ответственный\nпроцесса",
            "желаемаяДата_proc": "Желаемая дата\nпроцесса",
            "кодРС_proc": "Код РС\nпроцесса",
            "комментарий_proc": "Комментарий\nпроцесса",
            "наименование_proc": "Наименование\nпроцесса",
            "ссылкаДокс_proc": "Ссылка\nпроцесса",
            "этап_proc": "Этап\nпроцесса",

            "uuiD_card": "_UUID_card",
            "uuiD_proc": "_UUID_proc",
        }
        self.list_orders_docs = []
        self._dict_cards:dict[str,CardDocs] = dict()
        self._list_uuids_folders = ['77b979f7-0adc-4e0d-9c35-4fd79b66e90f']
        self._db = CFG.Config.project.db_dse
        self.LIMIT_SECS = 300

    def set_list_uuids_folders(self,list:list[str]):
        self._list_uuids_folders = list

    def update(self,user_cache_o:UserCache):
        HASH_CURRENT = F.hash_data(self._list_uuids_folders)
        data_cache = user_cache_o.process_docs_dict.get(HASH_CURRENT,None)
        if data_cache is None:
            data_cache = user_cache_o.new_process_docs(HASH_CURRENT)

        fl_load_from_srv = True
        if data_cache.date:
            delta = (F.now('') - data_cache.date).seconds
            if delta < self.LIMIT_SECS:
                fl_load_from_srv = False
        if fl_load_from_srv:  # fl_load_from_srv=True
            with CDCS.TFlexTkpProcessClient() as client:
                # client.get_tkp_folders(CDCS.TFlexHttpClient._GET_ALL_PROCESS_RKD_FOLDERS)
                key, data_process = client.get_process_rkd(
                    folder_uuid_lst=self._list_uuids_folders)  # client.get_tkp_folders()
            if not key == 200:
                CQT.msgbox(f'Ошибка получения данных из DOCs код {key}')
                data_process = data_cache.data
            else:

                data_cache.data = data_process
                data_cache.date = F.now('')
                user_cache_o.save()


        else:
            data_process = data_cache.data


        self.list_orders_docs = []
        #====================data_structures====================
        data_structures = F.deploy_dict_c(CSQ.custom_request_c(self._db, f"""
            SELECT uuid_card, COUNT(uuid_card) as count FROM constr_rs_by_wooden_boxes GROUP BY uuid_card """,rez_dict=True),
                                          'uuid_card',keep_key=True)


        #====================data_structures====================


        for i, item in enumerate(data_process):
            new_item = dict()
            for name, alias in self.DICT_ALIASES.items():
                if name in item._asdict():
                    v = item._asdict()[name]
                    if 'дата' in name.lower():
                        if v:
                            v = F.dateStrToStr(v,"%Y-%m-%dT%H:%M:%S",'%d.%m.%Y %H:%M',v)
                    new_item[name] = v
                else:
                    if name == 'structures':
                        v = item._asdict()['uuiD_card']
                        raw_data = data_structures.get(v, {'count': 0, 'uuid_card': v})
                        stuct_info_o = StuctRowInfo(raw_data['uuid_card'], raw_data['count'])
                        new_item[name] = stuct_info_o.to_ui()

            self.list_orders_docs.append(new_item)
            if new_item['uuiD_card'] not in self._dict_cards:
                card_o = CardDocs(
                    new_item['шифрИзделия_card'],
                    new_item['iD_card'],
                    new_item['датаСоздания_card'],
                    new_item['наименование_card'],
                    new_item['номерПозиции_card'],
                    new_item['названиеВарианта_card'],
                    new_item['ссылкаДокс_card'],
                    new_item['uuiD_card']
                )
                self._dict_cards[card_o.uuiD_card] = card_o
        return

    def get_card(self,uuid_card)->CardDocs:
        card_o = self._dict_cards[uuid_card]
        card_o.get_list_versions()
        return card_o

class SimpClsAnalogueTch(CQT.TableConnectMngr, F._SimpMeta):
    to_delete: bool
    Тип: str
    Код: str
    nomen_vid_ref: str
    НоменклатураНаименование: str
    ХарактеристикаНаименование: None
    КоличествоУпаковок: int|float
    КоличествоУпаковок_base: int|float
    НоменклатураЕдиницаИзмеренияНаименование: str
    ЭтоПКИ: bool
    ЭтапНаименование: str
    СтатьяКалькуляции_ref: str
    СпособПолученияМатериала_ref: str
    ИсточникПолученияПолуфабриката_ref: str
    use_k: bool
    UID_ATTR_NAME = "nomen_vid_ref"
    DICT_ALIASES = {
        "to_delete":"Удалить",
        "Тип" : "Тип",
        "Код": "Код",
        "nomen_vid_ref" : "_nomen_vid_ref",
        "НоменклатураНаименование" : "Номенклатура",
        "ХарактеристикаНаименование" : "Хар-ка",
        "КоличествоУпаковок" : "Кол-во",
        "КоличествоУпаковок_base" : "_Кол-во_base",
        "НоменклатураЕдиницаИзмеренияНаименование" : "Ед.изм.",
        "ЭтоПКИ" : "ПКИ",
        "ЭтапНаименование" : "Этап",
        "use_k" : "Пересчет"
        }

    @property
    def is_mat(self)->bool:
        if self.Тип == 'М':
            return True
        return False

    def type_ui(self,data:str,row:CQT.TableRow,field_name:str)->str:
        if data == 'М':
            return CEMOJ.ОперацииПроизводства.dse.symbol
        return CEMOJ.ОперацииПроизводства.trd.symbol

    def pki_ui(self,data:str,row:CQT.TableRow,field_name:str)->str:
        if data:
            return CEMOJ.ОперацииПроизводства.purchased.symbol
        return ''

    def bold_use_k_ui(self,data:str,row:CQT.TableRow,field_name:str):
        row.set_font_format(col_name=SimpClsAnalogueTch.КоличествоУпаковок, bold=self.use_k)


    def template_adjust(self,data:list[dict]) ->list[dict]:
        self.connect_manager_o.register_ui_text(self.type_ui, "Тип")
        self.connect_manager_o.register_ui_text(self.pki_ui, "ЭтоПКИ")
        self.connect_manager_o.register_ui_format(self.bold_use_k_ui, "КоличествоУпаковок")
        return data

    def set_to_delete(self,val:bool):
        self.to_delete = val

    def set_multiple(self,val:bool):
        self.use_k = val


class TableMats(CQT.TableConnectMngr,F.ObjectSpace[SimpClsAnalogueTch]):
    def __init__(self,cls:SimpClsAnalogueTch):
        super().__init__(cls)


class AnalogueRS():
    def __init__(self,
                    number:str,
                    code:str,
                    ref_key:str,
                    weight: float | int = 0
                 ):
        self.number:str = number
        self.code:str = code.strip()
        self.weight:float|int =weight
        self.ref_key:str = ref_key
        self.tch:TableMats = TableMats(SimpClsAnalogueTch)
        pass
        #self.tch.connect_manager_o._display_formatter
    def __str__(self):
        return f'{self.number} - {self.weight}кг.'

    def __repr__(self):
        return f'{self.number} ({self.weight}кг.) - {self.self.ref_key}'

    @property
    def weight_gramm(self)->int:
        return self.weight*1000 if self.weight else 0

    def get_elem(self,nomen_vid_ref:str)->SimpClsAnalogueTch|None:
        for elem in self.tch:
            if elem.nomen_vid_ref == nomen_vid_ref:
                return elem

    def update_weight(self,val:float):
        self.weight = val
        data_to_insert = [self.ref_key,self.weight_gramm]
        CSQ.custom_request_c(CFGo.project.db_dse,
                             f"""
                                INSERT INTO constr_rs_by_wooden_boxes_weight_analogues (ref_rs, weight_gramm)
                                        VALUES (?, ?)
                                        ON CONFLICT(ref_rs) DO UPDATE SET
                                            ref_rs = excluded.ref_rs,
                                            weight_gramm = excluded.weight_gramm;
                                """,list_of_lists_c=[data_to_insert]
                             )

    def load_tch(self):
        self.tch.clear_data()
        text = f"""ВЫБРАТЬ
     
    РесурсныеСпецификацииМатериалыИУслуги.Номенклатура.Ссылка КАК Номенклатура,
    РесурсныеСпецификацииМатериалыИУслуги.Характеристика КАК Характеристика,
    РесурсныеСпецификацииМатериалыИУслуги.КоличествоУпаковок КАК КоличествоУпаковок,
    РесурсныеСпецификацииМатериалыИУслуги.Этап КАК Этап,
    РесурсныеСпецификацииМатериалыИУслуги.СтатьяКалькуляции.Ссылка КАК СтатьяКалькуляции,
    РесурсныеСпецификацииМатериалыИУслуги.СпособПолученияМатериала.Ссылка КАК СпособПолученияМатериала,
    РесурсныеСпецификацииМатериалыИУслуги.ИсточникПолученияПолуфабриката.Ссылка КАК ИсточникПолученияПолуфабриката,
    МАКСИМУМ(ВЫБОР
                                        КОГДА СхемыОбеспечения.Склад ЕСТЬ NULL
                                            ТОГДА 0
                                        ИНАЧЕ 1
                                    КОНЕЦ) КАК ЭтоПКИ
ПОМЕСТИТЬ ВТ_с_ПКИ
ИЗ
    Справочник.РесурсныеСпецификации.МатериалыИУслуги КАК РесурсныеСпецификацииМатериалыИУслуги
        ЛЕВОЕ СОЕДИНЕНИЕ РегистрСведений.СхемыОбеспечения КАК СхемыОбеспечения
        ПО (РесурсныеСпецификацииМатериалыИУслуги.Номенклатура.СхемаОбеспечения.Ссылка = СхемыОбеспечения.СхемаОбеспечения)
            И (СхемыОбеспечения.Склад.Ссылка В
                (ВЫБРАТЬ
                    Склады.Ссылка
                ИЗ
                    Справочник.Склады КАК Склады
                ГДЕ
                    Склады.Наименование ПОДОБНО "Склад комплектующих%"))
ГДЕ
    РесурсныеСпецификацииМатериалыИУслуги.Ссылка.Ссылка = &Ссылка
СГРУППИРОВАТЬ ПО
                            
      Номенклатура.Ссылка, Характеристика, КоличествоУпаковок, Этап, СтатьяКалькуляции,  СпособПолученияМатериала, ИсточникПолученияПолуфабриката
  ;                          
////////////////////////////////////////////////////////////////////////////////
    ВЫБРАТЬ
    "М" КАК Тип,
    ПРЕДСТАВЛЕНИЕ(УНИКАЛЬНЫЙИДЕНТИФИКАТОР(ВТ_с_ПКИ.Номенклатура.Ссылка)) КАК nomen_vid_ref,
    ВТ_с_ПКИ.Номенклатура.Код КАК Код,
    ВТ_с_ПКИ.Номенклатура.Наименование КАК НоменклатураНаименование,
    ВТ_с_ПКИ.Характеристика.Наименование КАК ХарактеристикаНаименование,
    ВТ_с_ПКИ.КоличествоУпаковок КАК КоличествоУпаковок,
    ВТ_с_ПКИ.Номенклатура.ЕдиницаИзмерения.Наименование КАК НоменклатураЕдиницаИзмеренияНаименование,
    ВТ_с_ПКИ.Этап.Наименование КАК ЭтапНаименование,
    ПРЕДСТАВЛЕНИЕ(УНИКАЛЬНЫЙИДЕНТИФИКАТОР(ВТ_с_ПКИ.СтатьяКалькуляции.Ссылка)) КАК СтатьяКалькуляции_ref,
    ПРЕДСТАВЛЕНИЕ(УНИКАЛЬНЫЙИДЕНТИФИКАТОР(ВТ_с_ПКИ.СпособПолученияМатериала.Ссылка)) КАК СпособПолученияМатериала_ref,
    ВТ_с_ПКИ.ИсточникПолученияПолуфабриката.Ссылка КАК ИсточникПолученияПолуфабриката_ref,
    ВТ_с_ПКИ.ЭтоПКИ КАК ЭтоПКИ
ИЗ
    ВТ_с_ПКИ КАК ВТ_с_ПКИ

ОБЪЕДИНИТЬ ВСЕ

ВЫБРАТЬ
    "Т",
    ПРЕДСТАВЛЕНИЕ(УНИКАЛЬНЫЙИДЕНТИФИКАТОР(РесурсныеСпецификацииТрудозатраты.ВидРабот.Ссылка)),
    РесурсныеСпецификацииТрудозатраты.ВидРабот.Код,
    РесурсныеСпецификацииТрудозатраты.ВидРабот.Наименование,
    "",
    РесурсныеСпецификацииТрудозатраты.Количество,
    РесурсныеСпецификацииТрудозатраты.ВидРабот.ЕдиницаИзмерения.Наименование,
    РесурсныеСпецификацииТрудозатраты.Этап.Наименование,
    "",
    "",
    NULL,
    0
ИЗ
    Справочник.РесурсныеСпецификации.Трудозатраты КАК РесурсныеСпецификацииТрудозатраты
ГДЕ
    РесурсныеСпецификацииТрудозатраты.Ссылка.Ссылка = &Ссылка

                                """
        refs = APIERP.Refs_wet(text)
        ref_obj_etap = APIERP.Ref_wet('Ссылка', "Справочники.РесурсныеСпецификации", self.ref_key)
        refs.add_ref(ref_obj_etap)
        key, res = APIERP.get_wet_request(text=text, refs=refs)
        if key != 200:
            raise ValueError(f'Ошибка получения данных из ЕРП')
        for it in res['data']:
            row_it = SimpClsAnalogueTch._from_dict(it)
            row_it.КоличествоУпаковок_base = row_it.КоличествоУпаковок
            row_it.to_delete = False
            row_it.use_k = True
            self.tch.add_elem(row_it)

    def template_tch(self,tbl)->tuple[list[dict],list[dict],dict]:
        rez = []
        rez_data = []
        for it in self.tch:
            rez.append(it.template(tbl))
            rez_data.append(it.template(tbl,True))
        return rez, rez_data, SimpClsAnalogueTch.DICT_ALIASES


class Analogues():
    REF_DIR = '64fe4528-a135-11f1-a4b9-30e1716be59e'

    DICT_ALIASES = {
        'code':'Код',
        'name':'Наименование',
        'weight':'Вес',
        'ref_key':'_ref_key',
    }

    def __init__(self):
        self._dict_analogues:dict[str,AnalogueRS] = dict()
        self.load()

    def load(self):
        self._dict_analogues = dict()
        text = f"""ВЫБРАТЬ
                    ПРЕДСТАВЛЕНИЕ(УНИКАЛЬНЫЙИДЕНТИФИКАТОР(РесурсныеСпецификации.Ссылка)) КАК ref_key,
                    РесурсныеСпецификации.Наименование КАК Наименование,
                    РесурсныеСпецификации.Код КАК Код
                ИЗ
                    Справочник.РесурсныеСпецификации КАК РесурсныеСпецификации
                ГДЕ
                    РесурсныеСпецификации.Родитель = &Родитель
                    И РесурсныеСпецификации.ПометкаУдаления = ЛОЖЬ

                        """
        refs = APIERP.Refs_wet(text)
        ref_obj_etap = APIERP.Ref_wet('Родитель', "Справочники.РесурсныеСпецификации", self.REF_DIR)
        refs.add_ref(ref_obj_etap)
        key, res = APIERP.get_wet_request(text=text, refs=refs)
        if key != 200:
            raise ValueError(f'Ошибка получения данных из ЕРП')
        for it in res['data']:

            self._dict_analogues[it['ref_key']] = AnalogueRS(
                it['Наименование'],
                it['Код'],
                it['ref_key']
            )
        self._sync_mes()

    def _sync_mes(self):
        data_weights = CSQ.custom_request_c(CFGo.project.db_dse,
                    f"""
                SELECT ref_rs, weight_gramm from constr_rs_by_wooden_boxes_weight_analogues;
            """,rez_dict=True)
        dict_weights = F.deploy_dict_c(data_weights, 'ref_rs')

        for it in self._dict_analogues.values():
            if it.ref_key in dict_weights:
                it.weight = round(dict_weights[it.ref_key]/1000,2)

    def template(self)->tuple[list[dict],dict]:
        data = []
        for it in self._dict_analogues.values():
            data.append({
                'code':it.code,
                'name':it.number,
                'weight':it.weight,
                'ref_key':it.ref_key
            })
        return data,self.DICT_ALIASES

    def get_by_ref(self,ref_key:str)->AnalogueRS|None:
        return self._dict_analogues.get(ref_key,None)

@dataclass(frozen=True)
class KoefDifficulty():
    name:str
    text:str
    val:float|int

    def __str__(self):
        return f'{self.val}-{self.text}'

    def __repr__(self):
        return f'{self.name}-{self.text}-{self.val}'

class KoefsDifficulty():
    easy = KoefDifficulty('easy', 'Простая', 0.8)
    base = KoefDifficulty('base', 'Базовая', 1.0)
    hard_one = KoefDifficulty('hard_one', 'Сложная 1.2', 1.2)
    hard_two = KoefDifficulty('hard_two', 'Сложная 1.3', 1.3)
    hard_three = KoefDifficulty('hard_three', 'Сложная 1.4', 1.4)
    hard_four = KoefDifficulty('hard_four', 'Сложная 1.5', 1.5)

    @classmethod
    def items(cls)->Iterable[KoefDifficulty]:
        for it in F.get_all_class_attrs(cls,attr_type=KoefDifficulty).values():
            yield it

    @classmethod
    def get_by_name(cls,name:str)->KoefDifficulty|None:
        for it in cls.items():
            if it.name == name:
                return it

class Nomenclature:
    EMO_PKI = CEMOJ.ОперацииПроизводства.purchased.symbol

    def __init__(self, refs_types_nomen: set[str]):
        dict_types_nomens = {f'&nomen_{i}': ref for i, ref in enumerate(refs_types_nomen)}
        types_nomens_str = ', '.join(list(dict_types_nomens.keys()))

        wet_req_text = f"""
                                ВЫБРАТЬ
                                Номенклатура.Ссылка КАК Номенклатура,

                                МАКСИМУМ(ВЫБОР
                                        КОГДА СхемыОбеспечения.Склад ЕСТЬ NULL
                                            ТОГДА 0
                                        ИНАЧЕ 1
                                    КОНЕЦ) КАК ЭтоПКИ
                            ПОМЕСТИТЬ ВТ_с_ПКИ
                            ИЗ
                                Справочник.Номенклатура КАК Номенклатура
                                    ЛЕВОЕ СОЕДИНЕНИЕ РегистрСведений.СхемыОбеспечения КАК СхемыОбеспечения
                                    ПО (Номенклатура.СхемаОбеспечения.Ссылка = СхемыОбеспечения.СхемаОбеспечения)
                                        И (СхемыОбеспечения.Склад.Ссылка В
                                            (ВЫБРАТЬ
                                                Склады.Ссылка
                                            ИЗ
                                                Справочник.Склады КАК Склады
                                            ГДЕ
                                                Склады.Наименование ПОДОБНО "Склад комплектующих%"))
                            ГДЕ
                                Номенклатура.ВидНоменклатуры В ({types_nomens_str})

                            СГРУППИРОВАТЬ ПО

                                Номенклатура.Ссылка
                            ;

                            ////////////////////////////////////////////////////////////////////////////////
                            ВЫБРАТЬ
                                ВТ_с_ПКИ.Номенклатура.ПометкаУдаления КАК _ПометкаУдаления,
                                "" КАК X,
                                ПРЕДСТАВЛЕНИЕ(УНИКАЛЬНЫЙИДЕНТИФИКАТОР(ВТ_с_ПКИ.Номенклатура.Ссылка)) _ref,
                                ВТ_с_ПКИ.Номенклатура.Код КАК Код,
                                ВТ_с_ПКИ.Номенклатура.Наименование КАК Наименование,
                                ВТ_с_ПКИ.Номенклатура.Артикул КАК Артикул,
                                ВТ_с_ПКИ.Номенклатура.ВидНоменклатуры.Наименование КАК Вид,
                                ВТ_с_ПКИ.ЭтоПКИ КАК ПКИ
                            ИЗ
                                ВТ_с_ПКИ КАК ВТ_с_ПКИ
                            УПОРЯДОЧИТЬ ПО
                                                            Артикул,
                                                            Наименование,
                                                            Вид

                    """
        refs = APIERP.Refs_wet(wet_req_text)
        for name, ref in dict_types_nomens.items():
            ref_res = APIERP.Ref_wet(name.replace('&', ''), 'Справочники.ВидыНоменклатуры', ref)
            refs.add_ref(ref_res)

        key, data_rez = APIERP.get_wet_request(wet_req_text, refs=refs)

        if key != 200:
            print(f'find_erp_res Ошибка получения данных код ({key}) из ERP')

        data = data_rez['data']
        emo_del = CEMOJ.СтатусыПроизводства.error.symbol

        for it in data:
            if it['_ПометкаУдаления']:
                it['X'] = emo_del
            it['ПКИ'] = self.EMO_PKI if it['ПКИ'] else ''

        self.data: list[dict] = data



class TypeCardStructAttr():
    def __init__(self, name, emo):
        self.name:str = name
        self.emo:str = emo



class SimpClsCheckNomen(F._SimpMeta):
    ПометкаУдаления: bool
    Код: str
    Наименование: str
    НачалоДействия: str
    КонецДействия: str
    ЗП_ТКП: None
    ЗП: str
    Описание: str

    DICT_ALIASES = {
        "ПометкаУдаления" : "Удал.",
        "Код" : "Код",
        "Наименование" : "Наименование",
        "НачалоДействия" : "Начало\nДействия",
        "КонецДействия" : "Конец\nДействия",
        "ЗП_ТКП" : "ЗП(ТКП)",
        "ЗП" : "ЗП",
        "Описание" : "Описание",
        }

