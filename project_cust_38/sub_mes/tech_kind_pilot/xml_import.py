import re
from dataclasses import dataclass
from pathlib import Path
from xml.etree import ElementTree as ET


_PROJECT_PRODUCT = 'Изделие проекта'
_EXCLUDED_KINDS = frozenset({'Материал', 'Монтажный чертёж', 'Сборочный чертёж'})
_DN_PATTERN = re.compile(
    r'(?<!\w)(?:DN|ДУ)\s*[-–—]?\s*([0-9]+)(?![0-9]|[.,][0-9]|\s*[xх×]\s*[0-9])',
    re.IGNORECASE,
)


@dataclass(frozen=True)
class Part:
    designation: str
    name: str
    kind: str


@dataclass(frozen=True)
class Structure:
    title: str
    dn: int | None
    parts: tuple[Part, ...]


class _DocsTreeBuilder(ET.TreeBuilder):
    def doctype(self, name, pubid, system):
        raise ValueError('XML с объявлением DTD не поддерживается.')


def _parameters(element: ET.Element) -> dict[str, str]:
    return {
        parameter.attrib['Name']: parameter.get('Value', '')
        for parameter in element.findall('./Parameters/Parameter')
        if 'Name' in parameter.attrib
    }


def read_structure(path: Path) -> Structure:
    try:
        parser = ET.XMLParser(target=_DocsTreeBuilder())
        xml_root = ET.parse(path, parser=parser).getroot()
    except ET.ParseError as error:
        raise ValueError(f'Некорректный XML «{path.name}» ({error}).') from error
    except OSError as error:
        raise ValueError(f'Не удалось открыть «{path.name}» ({error.strerror or error}).') from error

    if xml_root.tag != 'Root' or xml_root.find('./Elements') is None:
        raise ValueError('Ожидается XML-выгрузка структуры T-FLEX DOCs с разделом Root/Elements.')
    roots = xml_root.findall('./Elements/Element')
    if len(roots) != 1:
        raise ValueError('В XML должно быть одно корневое изделие.')

    root = roots[0]
    root_parameters = _parameters(root)
    root_name = root_parameters.get('Наименование', '').strip()
    title = root_name or root_parameters.get('Обозначение полное', '').strip()
    if not title:
        raise ValueError('У корневого изделия отсутствуют наименование и полное обозначение.')

    diameters = {int(value) for value in _DN_PATTERN.findall(root_name)} - {0}
    dn = diameters.pop() if len(diameters) == 1 else None

    parts: dict[str, Part] = {}
    pending = [root]
    while pending:
        element = pending.pop()
        children = element.findall('./Children/Element')
        pending.extend(reversed(children))
        parameters = _parameters(element)
        kind = parameters.get('Тип', '').strip()
        if kind in _EXCLUDED_KINDS or (kind == _PROJECT_PRODUCT and children):
            continue

        designation = parameters.get('Обозначение полное', '').strip()
        if designation and designation not in parts:
            parts[designation] = Part(designation, parameters.get('Наименование', '').strip(), kind)

    return Structure(title=title, dn=dn, parts=tuple(parts.values()))
