"""Download the current Bitrix24 KT register and save its workbook on MES."""

from __future__ import annotations

import argparse
from contextlib import closing, contextmanager, suppress
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
import errno
import gzip
import hashlib
import hmac
from http.client import HTTPException
import json
import math
import os
from pathlib import Path
import posixpath
import re
import ssl
import sys
import tempfile
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, HTTPSHandler, Request, build_opener
from xml.etree import ElementTree
from zipfile import BadZipFile, ZipFile
from zlib import error as ZlibError


MOSCOW = timezone(timedelta(hours=3), "MSK")
ENDPOINT_PATH = "/local/kt-monthly/report.php"
XLSX_MIME = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
RAW_MIME = "application/gzip"
RAW_FORMAT = "crm-kt-ndjson-v1"
MAX_DOWNLOAD_BYTES = 32 * 1024 * 1024
MAX_WORKBOOK_BYTES = 256 * 1024 * 1024
MAX_RAW_BYTES = 256 * 1024 * 1024
MAX_RAW_LINE = 4 * 1024 * 1024
MAX_ACL_BYTES = 64 * 1024 * 1024
MAX_ROWS = 200_000
MAX_LOCAL_XML_BYTES = 1024 * 1024 * 1024
MAX_METADATA_BYTES = 1024 * 1024
REQUEST_TIMEOUT = 15
DOWNLOAD_TIMEOUT = 120
COOLDOWN_SECONDS = 15 * 60
SHEET_NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
REL_NS = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
PACKAGE_REL_NS = "{http://schemas.openxmlformats.org/package/2006/relationships}"
HEADERS = (
    "Сквозной регномер",
    "Дата и время регистрации",
    "Источник",
    "Идентификатор в источнике",
    "Номер и дата документа",
    "Наименование и тип документа",
    "Владелец (ответственное лицо)",
    "Субъекты доступа",
    "Основание доступа",
    "Вид действия",
    "Тип носителя",
    "Гриф КТ",
    "Пункт перечня сведений КТ",
    "Срок конфиденциальности",
    "Хеш файла SHA-256",
    "Статус доступа",
    "Кто внёс",
    "Отметка сверки",
    "Комментарий",
)
EVENT_DATE = re.compile(r"Дата выгрузки ([0-9]{2}\.[0-9]{2}\.[0-9]{4} [0-9]{2}:[0-9]{2}:[0-9]{2})(?=\s|[.;]|$)")
INVALID_XML = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]")
MONTH_NAMES = (
    "Январь", "Февраль", "Март", "Апрель", "Май", "Июнь",
    "Июль", "Август", "Сентябрь", "Октябрь", "Ноябрь", "Декабрь",
)


class ReportError(RuntimeError):
    """The request or workbook cannot be used."""


class _Busy(ReportError):
    """A download already owns the local lock."""


@dataclass(frozen=True)
class ExportResult:
    status: str
    path: Path
    through: date | None = None
    bytes_written: int = 0


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def _current_month() -> str:
    return datetime.now(MOSCOW).strftime("%Y-%m")


def _request_config() -> tuple[str, str]:
    if os.environ.get("B24_KT_MONTH_ENABLED") != "1":
        raise ReportError("Выгрузка выключена. Требуется B24_KT_MONTH_ENABLED=1.")
    url = os.environ.get("B24_KT_MONTH_URL", "")
    try:
        parts = urlsplit(url)
        port = parts.port
    except ValueError:
        raise ReportError("Некорректный адрес B24_KT_MONTH_URL.") from None
    if (
        not url.startswith("https://")
        or parts.scheme != "https"
        or not parts.hostname
        or parts.username is not None
        or parts.password is not None
        or parts.path != ENDPOINT_PATH
        or port == 0
        or any(char in url for char in "?#\\")
        or any(char.isspace() or ord(char) < 33 or ord(char) == 127 for char in url)
    ):
        raise ReportError(f"B24_KT_MONTH_URL должен быть HTTPS-адресом {ENDPOINT_PATH} без параметров.")
    token = os.environ.get("B24_KT_MONTH_TOKEN", "")
    if re.fullmatch(r"[a-f0-9]{64}", token) is None:
        raise ReportError("Требуется B24_KT_MONTH_TOKEN из 64 строчных шестнадцатеричных символов.")
    return url, token


@contextmanager
def _local_lock(path: Path):
    with path.open("a+b") as handle:
        if os.name == "nt":
            import msvcrt

            # Lock one byte on Windows. The lock file remains between runs.
            if handle.tell() == 0:
                handle.write(b"\0")
                handle.flush()
            handle.seek(0)
            try:
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            except OSError as error:
                if error.errno in {errno.EACCES, errno.EAGAIN, errno.EDEADLK}:
                    raise _Busy("Выгрузка уже запущена.") from None
                raise
            try:
                yield
            finally:
                handle.seek(0)
                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            import fcntl

            try:
                fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise _Busy("Выгрузка уже запущена.") from None
            try:
                yield
            finally:
                fcntl.flock(handle.fileno(), fcntl.LOCK_UN)


def _header(headers, name: str) -> str:
    values = headers.get_all(name, [])
    if len(values) != 1:
        raise ReportError(f"В ответе Битрикс24 требуется один заголовок {name}.")
    return values[0]


def _response_metadata(response, month: str) -> tuple[date, int, str, str]:
    headers = response.headers
    mime = _header(headers, "Content-Type")
    if response.status != 200 or mime not in (RAW_MIME, XLSX_MIME):
        raise ReportError("Битрикс24 вернул ответ другого формата.")
    if mime == RAW_MIME and _header(headers, "X-KT-Format") != RAW_FORMAT:
        raise ReportError("Битрикс24 вернул ответ другого формата.")
    if _header(headers, "X-KT-Month") != month:
        raise ReportError("Месяц в ответе Битрикс24 отличается от запрошенного.")
    if headers.get_all("Content-Encoding", []) not in ([], ["identity"]):
        raise ReportError("Битрикс24 вернул неподдерживаемое кодирование ответа.")
    through_value = _header(headers, "X-KT-Through")
    if re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", through_value) is None:
        raise ReportError("Некорректная дата среза Битрикс24.")
    try:
        through = date.fromisoformat(through_value)
    except ValueError:
        raise ReportError("Некорректная дата среза Битрикс24.") from None
    if through.strftime("%Y-%m") != month or through > datetime.now(MOSCOW).date():
        raise ReportError("Дата среза Битрикс24 вне допустимого периода.")
    size_value = _header(headers, "Content-Length")
    if re.fullmatch(r"[1-9][0-9]{0,8}", size_value) is None or int(size_value) > MAX_DOWNLOAD_BYTES:
        raise ReportError(f"Размер ответа должен быть от 1 до {MAX_DOWNLOAD_BYTES} байт.")
    etag = _header(headers, "ETag")
    if re.fullmatch(r'"[a-f0-9]{64}"', etag) is None:
        raise ReportError("Битрикс24 вернул некорректный ETag.")
    return through, int(size_value), etag[1:-1], mime


def _download(url: str, token: str, month: str, stream) -> tuple[date, int, str]:
    opener = build_opener(_NoRedirect(), HTTPSHandler(context=ssl.create_default_context()))
    req = Request(
        f"{url}?month={month}",
        headers={
            "Accept": RAW_MIME,
            "Accept-Encoding": "identity",
            "Authorization": f"Bearer {token}",
        },
        method="GET",
    )
    try:
        deadline = time.monotonic() + DOWNLOAD_TIMEOUT
        with opener.open(req, timeout=REQUEST_TIMEOUT) as response:
            through, expected_size, expected_digest, mime = _response_metadata(response, month)
            digest = hashlib.sha256()
            written = 0
            while written < expected_size:
                if time.monotonic() >= deadline:
                    raise ReportError("Истекло время скачивания отчёта Битрикс24.")
                chunk = response.read1(min(64 * 1024, expected_size - written))
                if not chunk:
                    break
                written += len(chunk)
                stream.write(chunk)
                digest.update(chunk)
            if time.monotonic() >= deadline:
                raise ReportError("Истекло время скачивания отчёта Битрикс24.")
    except HTTPError as error:
        error.close()
        raise ReportError(f"Битрикс24 отказал в выгрузке, HTTP {error.code}.") from None
    except (TimeoutError, URLError, ssl.SSLError, HTTPException):
        raise ReportError("Не удалось получить выгрузку Битрикс24 за один HTTPS-запрос.") from None
    if written != expected_size:
        raise ReportError("Получен неполный файл выгрузки.")
    if not hmac.compare_digest(digest.hexdigest(), expected_digest):
        raise ReportError("Не совпала контрольная сумма выгрузки.")
    return through, written, mime


def _metadata_part(book: ZipFile, name: str):
    if book.getinfo(name).file_size > MAX_METADATA_BYTES:
        raise ReportError("Слишком большой служебный XML в XLSX.")
    return ElementTree.fromstring(book.read(name))


def _sheet_path(book: ZipFile) -> str:
    workbook = _metadata_part(book, "xl/workbook.xml")
    sheets = workbook.findall(f"{SHEET_NS}sheets/{SHEET_NS}sheet")
    if len(sheets) != 1:
        raise ReportError("В XLSX должен быть один лист текущего месяца.")
    sheet_id = sheets[0].get(REL_NS + "id")
    rels = _metadata_part(book, "xl/_rels/workbook.xml.rels")
    targets = [
        rel.get("Target", "")
        for rel in rels.findall(PACKAGE_REL_NS + "Relationship")
        if rel.get("Id") == sheet_id
        and rel.get("Type") == "http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet"
        and rel.get("TargetMode", "Internal") == "Internal"
    ]
    if len(targets) != 1:
        raise ReportError("В XLSX некорректная ссылка на месячный лист.")
    target = targets[0]
    part = posixpath.normpath(target.lstrip("/") if target.startswith("/") else "xl/" + target)
    if re.fullmatch(r"xl/worksheets/[A-Za-z0-9_.-]+\.xml", part) is None:
        raise ReportError("В XLSX некорректный путь к месячному листу.")
    return part


def _text(cell) -> str:
    if cell is None:
        raise ReportError("В XLSX отсутствует текст заголовка.")
    values = [cell.find(SHEET_NS + "t"), *cell.findall(f"{SHEET_NS}r/{SHEET_NS}t")]
    return "".join(element.text or "" for element in values if element is not None)


def _shared_values(book: ZipFile, indices: set[int]) -> dict[int, str]:
    if not indices:
        return {}
    values = {}
    with book.open("xl/sharedStrings.xml") as stream:
        nodes = ElementTree.iterparse(stream, events=("start", "end"))
        _, root = next(nodes)
        index = 0
        for event, element in nodes:
            if event == "end" and element.tag == SHEET_NS + "si":
                if index in indices:
                    values[index] = _text(element)
                    if len(values) == len(indices):
                        break
                index += 1
                root.remove(element)
    if values.keys() != indices:
        raise ReportError("В XLSX повреждена таблица строк.")
    return values


def _read_headers(book: ZipFile, part: str) -> tuple[str, ...]:
    parser = ElementTree.XMLPullParser(events=("end",))
    first_row = None
    with book.open(part) as stream:
        for _ in range(MAX_METADATA_BYTES // 16384):
            chunk = stream.read(16384)
            if not chunk:
                break
            parser.feed(chunk)
            first_row = next((element for _, element in parser.read_events()
                              if element.tag == SHEET_NS + "row"), None)
            if first_row is not None:
                break
    if first_row is None or first_row.get("r") != "1":
        raise ReportError("В XLSX нет заголовков в первой строке.")
    cells = first_row.findall(SHEET_NS + "c")
    if [cell.get("r") for cell in cells] != [f"{chr(ord('A') + i)}1" for i in range(len(HEADERS))]:
        raise ReportError("В XLSX должна быть шапка из 19 колонок от A до S.")
    values: list[str | int] = []
    for cell in cells:
        kind = cell.get("t")
        if kind == "inlineStr":
            values.append(_text(cell.find(SHEET_NS + "is")))
        elif kind == "s":
            v = cell.findtext(SHEET_NS + "v", "")
            if re.fullmatch(r"[0-9]{1,9}", v) is None:
                raise ReportError("В XLSX повреждён индекс заголовка.")
            values.append(int(v))
        elif kind == "str":
            values.append(cell.findtext(SHEET_NS + "v", ""))
        else:
            raise ReportError("В XLSX заголовки должны быть текстовыми.")
    shared = _shared_values(book, {value for value in values if isinstance(value, int)})
    return tuple(shared[value] if isinstance(value, int) else value for value in values)


def _verify_workbook(path: Path) -> None:
    try:
        with ZipFile(path) as book:
            members = book.infolist()
            if (
                len(members) > 1024
                or len({entry.filename for entry in members}) != len(members)
                or sum(entry.file_size for entry in members) > MAX_WORKBOOK_BYTES
                or any(entry.flag_bits & 1 for entry in members)
            ):
                raise ReportError("XLSX выходит за допустимые пределы структуры или размера.")
            _metadata_part(book, "[Content_Types].xml")
            if _read_headers(book, _sheet_path(book)) != HEADERS:
                raise ReportError("Заголовки XLSX отличаются от реестра КТ.")
            if book.testzip() is not None:
                raise ReportError("В XLSX есть повреждённые части.")
    except (BadZipFile, ElementTree.ParseError, KeyError, TypeError, NotImplementedError, StopIteration, ZlibError):
        raise ReportError("Ответ Битрикс24 не является читаемой книгой XLSX.") from None


def _read_raw_records(path: Path):
    remaining = MAX_RAW_BYTES
    try:
        with gzip.open(path, "rb") as stream:
            while line := stream.readline(min(MAX_RAW_LINE, remaining) + 1):
                if len(line) > remaining or len(line) > MAX_RAW_LINE or not line.endswith(b"\n"):
                    raise ReportError("Превышен размер данных или найдена неполная строка выгрузки.")
                remaining -= len(line)
                try:
                    yield json.loads(line.decode("utf-8"))
                except (ValueError, RecursionError):
                    raise ReportError("Битрикс24 вернул некорректную строку JSON.") from None
    except (gzip.BadGzipFile, EOFError, ZlibError):
        raise ReportError("Повреждён gzip-файл реестра.") from None


def _cell_text_size(value: str) -> tuple[int, int]:
    try:
        if len(value.encode("utf-16-le")) > 2 * 32767 or INVALID_XML.search(value):
            raise ReportError("Выгрузка содержит текст вне допустимых пределов Excel.")
        byte_count = len(value.encode("utf-8"))
    except UnicodeError:
        raise ReportError("Выгрузка содержит неподдерживаемые символы Unicode.") from None
    xml_bytes = (byte_count + 4 * (value.count("&") + value.count("\r"))
                 + 3 * (value.count("<") + value.count(">")))
    return byte_count, xml_bytes


def _validated_raw_rows(path: Path, month: str, through: date):
    acl: dict[int, tuple[str, int]] = {}
    acl_bytes = row_count = 0
    remaining_xml = MAX_LOCAL_XML_BYTES
    eof = object()
    with closing(_read_raw_records(path)) as records:
        if next(records, None) != {"format": RAW_FORMAT, "month": month, "headers": list(HEADERS)}:
            raise ReportError("Месяц или 19 заголовков в данных отличаются от ожидаемых.")
        for record in records:
            if isinstance(record, dict) and record.keys() == {"acl", "value"}:
                index, value = record["acl"], record["value"]
                if type(index) is not int or index != len(acl) + 1 or index > MAX_ROWS or not isinstance(value, str):
                    raise ReportError("Некорректная запись справочника субъектов доступа.")
                text_bytes, xml_bytes = _cell_text_size(value)
                acl_bytes += text_bytes
                if acl_bytes > MAX_ACL_BYTES:
                    raise ReportError("Справочник субъектов доступа превышает лимит.")
                acl[index] = value, xml_bytes
                continue
            if isinstance(record, dict) and record.keys() == {"rows", "through"}:
                if (
                    type(record["rows"]) is not int or record["rows"] != row_count
                    or record["through"] != through.isoformat()
                ):
                    raise ReportError("Итоговое число строк или дата среза не совпали с ожиданием.")
                if next(records, eof) is not eof:
                    raise ReportError("После итоговой строки выгрузки есть лишние данные.")
                return
            if not isinstance(record, list) or len(record) != len(HEADERS):
                raise ReportError("Строка реестра должна содержать 19 граф.")
            if row_count == MAX_ROWS:
                raise ReportError("Превышен лимит строк в месячном реестре.")
            row_count += 1
            remaining_xml -= 160 * (len(HEADERS) + 1)
            for index, value in enumerate(record):
                if index == 7 and isinstance(value, dict) and value.keys() == {"acl"}:
                    ref = value["acl"]
                    if type(ref) is not int or ref not in acl:
                        raise ReportError("Не найдена ссылка на субъектов доступа в справочнике.")
                    record[index], xml_bytes = acl[ref]
                    remaining_xml -= xml_bytes
                elif isinstance(value, str):
                    remaining_xml -= _cell_text_size(value)[1]
                elif value is not None:
                    try:
                        valid = type(value) in (int, float) and math.isfinite(value)
                    except OverflowError:
                        valid = False
                    if not valid:
                        raise ReportError("В строке реестра есть недопустимое значение.")
            if remaining_xml < 0:
                raise ReportError("Месячный лист превышает локальный лимит размера Excel.")
            note = record[18]
            stamp = EVENT_DATE.search(note) if isinstance(note, str) else None
            try:
                event_day = datetime.strptime(stamp[1], "%d.%m.%Y %H:%M:%S").date() if stamp else None
            except ValueError:
                event_day = None
            if event_day is None or event_day.strftime("%Y-%m") != month or event_day > through:
                raise ReportError("Дата выгрузки в строке вне периода месячного среза.")
            yield record
    raise ReportError("В выгрузке отсутствует итоговая строка.")


def _build_local_workbook(raw: Path, output: Path, month: str, through: date) -> None:
    try:
        from openpyxl import Workbook
        from openpyxl.cell import WriteOnlyCell
        from openpyxl.cell.cell import ERROR_CODES
        from openpyxl.styles import Font
        from openpyxl.utils import get_column_letter
    except ImportError:
        raise ReportError("Для сборки XLSX на MES требуется openpyxl.") from None

    book = Workbook(write_only=True)
    sheet = book.create_sheet(f"{month[-2:]} {MONTH_NAMES[int(month[-2:]) - 1]}")
    sheet.freeze_panes = "A2"
    widths = (20, 23, 16, 48, 32, 54, 28, 64, 46, 22, 18, 38, 22, 24, 45, 22, 22, 24, 48)
    for index, width in enumerate(widths, 1):
        sheet.column_dimensions[get_column_letter(index)].width = width
    header = [WriteOnlyCell(sheet, value=name) for name in HEADERS]
    for cell in header:
        cell.font = Font(bold=True)
    sheet.append(header)
    count = 0
    try:
        with closing(_validated_raw_rows(raw, month, through)) as rows:
            for row in rows:
                count += 1
                if type(row[1]) in (int, float):
                    cell = WriteOnlyCell(sheet, value=row[1])
                    cell.number_format = "dd.mm.yyyy hh:mm:ss"
                    row[1] = cell
                for index, value in enumerate(row):
                    if isinstance(value, str) and (value.startswith("=") or value in ERROR_CODES):
                        cell = WriteOnlyCell(sheet, value=value)
                        cell.data_type = "s"
                        row[index] = cell
                sheet.append(row)
        sheet.auto_filter.ref = f"A1:S{count + 1}"
        book.save(output)
    finally:
        writer = sheet._writer
        if writer is not None and Path(writer.out).exists():
            # openpyxl removes the temporary worksheet on successful save.
            if not sheet.closed:
                with suppress(Exception):
                    sheet.close()
            writer.cleanup()


def export_month(month: str | None = None, output_dir: str | Path | None = None) -> ExportResult:
    """Download and atomically replace just the report for the current Moscow month."""
    current = _current_month()
    month = current if month is None else month
    if month != current:
        raise ReportError(f"Разрешён только текущий месяц по Москве ({current}).")
    url, token = _request_config()
    folder = Path(output_dir or os.environ.get("B24_KT_MONTH_OUTPUT_DIR") or ".").resolve()
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / f"crm-kt-{month}.xlsx"
    last_attempt = folder / f".b24-kt-{month}.last-attempt"
    try:
        with _local_lock(folder / ".b24-kt-month.lock"):
            try:
                age = time.time() - last_attempt.stat().st_mtime
            except FileNotFoundError:
                age = COOLDOWN_SECONDS
            if age < COOLDOWN_SECONDS:
                return ExportResult("cooldown", target)
            last_attempt.touch()
            with tempfile.TemporaryDirectory(prefix=".b24-kt-", dir=folder) as directory:
                payload = Path(directory) / "download"
                with payload.open("wb") as stream:
                    through, _, mime = _download(url, token, month, stream)
                if mime == RAW_MIME:
                    temporary = payload.with_suffix(".xlsx")
                    _build_local_workbook(payload, temporary, month, through)
                else:
                    temporary = payload
                    _verify_workbook(temporary)
                if month != _current_month():
                    raise ReportError("За время выгрузки начался новый месяц по Москве.")
                size = temporary.stat().st_size
                os.replace(temporary, target)
    except _Busy:
        return ExportResult("busy", target)
    return ExportResult("saved", target, through, size)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Скачать реестр КТ Битрикс24 и собрать XLSX за текущий месяц по Москве.")
    parser.add_argument("--month", help="YYYY-MM, по умолчанию текущий месяц по Москве")
    parser.add_argument("--output-dir", type=Path, help="Каталог для месячного XLSX")
    args = parser.parse_args(argv)
    try:
        result = export_month(args.month, args.output_dir)
    except (ReportError, OSError) as error:
        print(f"Выгрузка не выполнена. {error}", file=sys.stderr)
        return 2
    if result.status == "saved":
        print(f"Сохранён {result.path}. Дата среза {result.through:%d.%m.%Y}.")
    elif result.status == "busy":
        print("Месячная выгрузка уже выполняется.")
    else:
        print("Повторный запрос возможен через 15 минут после предыдущей попытки.")
        if result.path.is_file():
            print(f"Текущий файл {result.path}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
