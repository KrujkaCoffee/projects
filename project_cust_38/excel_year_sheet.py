"""Update one worksheet in a generated annual XLSX without loading its cells."""

from copy import deepcopy
from pathlib import Path
import re
from shutil import copyfileobj
from xml.etree import ElementTree as ET
from zipfile import BadZipFile, ZIP64_LIMIT, ZIP_DEFLATED, ZipFile


WORKBOOK = "xl/workbook.xml"
RELATIONSHIPS = "xl/_rels/workbook.xml.rels"
CONTENT_TYPES = "[Content_Types].xml"
STYLES = "xl/styles.xml"
WORKBOOK_NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
OFFICE_REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
PACKAGE_REL = "{http://schemas.openxmlformats.org/package/2006/relationships}"
CONTENT_NS = "{http://schemas.openxmlformats.org/package/2006/content-types}"
REL_ID = "{" + OFFICE_REL + "}id"
WORKSHEET_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"
FILTER_NAME = "_xlnm._FilterDatabase"
METADATA_LIMIT = 4 * 1024 * 1024
COPY_BUFFER = 1024 * 1024


def _read_metadata(book: ZipFile, path: str) -> bytes:
    if book.getinfo(path).file_size > METADATA_LIMIT:
        raise ValueError(f"Служебная часть XLSX слишком велика: {path}.")
    return book.read(path)


def _xml_metadata(book: ZipFile, path: str) -> ET.Element:
    return ET.fromstring(_read_metadata(book, path))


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


def _update_filter(workbook: ET.Element, incoming: ET.Element, sheet_index: int) -> None:
    incoming_filters = incoming.findall(
        f"{WORKBOOK_NS}definedNames/{WORKBOOK_NS}definedName[@name='{FILTER_NAME}']"
    )
    if len(incoming_filters) > 1 or any(entry.get("localSheetId") != "0" for entry in incoming_filters):
        raise ValueError("В месячной книге обнаружено неоднозначное описание автофильтра.")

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
        entry = deepcopy(incoming_filters[0])
        entry.set("localSheetId", str(sheet_index))
        defined.append(entry)


def _copy_part(source: ZipFile, source_part: str, target: ZipFile, target_part: str) -> None:
    with source.open(source_part) as src, target.open(
        target_part, "w", force_zip64=source.getinfo(source_part).file_size >= ZIP64_LIMIT
    ) as dst:
        copyfileobj(src, dst, length=COPY_BUFFER)


def merge_year_sheet(current: Path, incoming: Path, output: Path, sheet_name: str) -> None:
    """Merge a generated one-sheet XLSX into a compatible year workbook at a staging path."""
    for source in (current, incoming):
        if output.resolve() == source.resolve() or (output.exists() and output.samefile(source)):
            raise ValueError("Для сборки годовой книги необходим отдельный временный файл.")

    try:
        with ZipFile(current) as annual, ZipFile(incoming) as monthly:
            annual_names = set(annual.namelist())
            monthly_names = set(monthly.namelist())
            if len(annual_names) != len(annual.infolist()) or len(monthly_names) != len(monthly.infolist()):
                raise ValueError("В XLSX обнаружены повторяющиеся части.")
            if _read_metadata(annual, STYLES) != _read_metadata(monthly, STYLES):
                raise ValueError("Оформление годовой книги отличается от оформления месячного листа.")
            if "xl/sharedStrings.xml" in monthly_names:
                raise ValueError("Месячный лист должен содержать встроенные значения строк.")

            workbook = _xml_metadata(annual, WORKBOOK)
            monthly_workbook = _xml_metadata(monthly, WORKBOOK)
            sheets = _sheets(workbook)
            monthly_sheets = _sheets(monthly_workbook)
            if len(monthly_sheets) != 1 or monthly_sheets[0].get("name") != sheet_name:
                raise ValueError("Месячная книга должна содержать один лист с ожидаемым именем.")
            monthly_part = _worksheet_path(monthly, monthly_sheets[0], _xml_metadata(monthly, RELATIONSHIPS))

            relations = _xml_metadata(annual, RELATIONSHIPS)
            matched = [(index, sheet) for index, sheet in enumerate(sheets) if sheet.get("name", "").casefold() == sheet_name.casefold()]
            updated = {}
            if matched:
                if len(matched) != 1 or matched[0][1].get("name") != sheet_name:
                    raise ValueError("Имя месячного листа неоднозначно в годовой книге.")
                sheet_index, sheet = matched[0]
                target_part = _worksheet_path(annual, sheet, relations)
            else:
                sheet_index = len(sheets)
                types = _xml_metadata(annual, CONTENT_TYPES)
                target_part = _add_sheet(sheets, relations, types, annual_names, sheet_name)
                updated[RELATIONSHIPS] = relations
                updated[CONTENT_TYPES] = types

            _update_filter(workbook, monthly_workbook, sheet_index)
            updated[WORKBOOK] = workbook
            with ZipFile(output, "w", compression=ZIP_DEFLATED, compresslevel=1) as result:
                for part in annual.namelist():
                    if part != target_part and part not in updated:
                        _copy_part(annual, part, result, part)
                for part, element in updated.items():
                    result.writestr(part, ET.tostring(element, encoding="utf-8", xml_declaration=True))
                _copy_part(monthly, monthly_part, result, target_part)
    except (BadZipFile, ET.ParseError, KeyError) as error:
        raise ValueError("Не удалось прочитать структуру книги XLSX.") from error
