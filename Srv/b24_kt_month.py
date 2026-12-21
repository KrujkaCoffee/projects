from __future__ import annotations

import argparse
from contextlib import closing, contextmanager, suppress
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
import errno
import gzip
import hashlib
import hmac
import json
import math
import os
from pathlib import Path
import posixpath
import re
import sys
import tempfile
import time
from xml.etree import ElementTree
from zipfile import BadZipFile, ZipFile
from zlib import error as ZlibError

import requests
from urllib3.exceptions import HTTPError as Urllib3Error


MOSCOW = timezone(timedelta(hours=3), "MSK")
B24_KT_MONTH_TOKEN = ""
B24_KT_MONTH_URL = "https://bitrix24.kelast.ru/local/kt-monthly/report.php"

XLSX_MIME = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
RAW_MIME = "application/gzip"
RAW_FORMAT = "crm-kt-ndjson-v1"
JSON_MIME = "application/json"
JSON_FORMAT = "crm-kt-json-v1"
JSON_FIELDS = (
    "regNumber", "regDateTime", "source", "identifier", "numberAndDate", "nameAndType",
    "owner", "accessSubjects", "basis", "actionType", "mediaType", "ktMark", "clauseNumber",
    "confidentialityPeriod", "fileHash", "status", "enteredBy", "verificationMark", "comment",
)
MAX_DOWNLOAD_BYTES = 32 * 1024 * 1024
MAX_WORKBOOK_BYTES = 256 * 1024 * 1024
MAX_RAW_BYTES = 256 * 1024 * 1024
MAX_JSON_BYTES = 384 * 1024 * 1024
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
    pass


class _Busy(ReportError):
    pass


@dataclass(frozen=True)
class ExportResult:
    status: str
    path: Path
    through: date | None = None
    bytes_written: int = 0
    rows: int | None = None


@dataclass(frozen=True)
class _Snapshot:
    through: date
    size: int
    digest: str
    mime: str
    rows: int | None


class __NoRedirect(requests.Session):
    def get_redirect_target(self, response):
        return None


def __current_month() -> str:
    return datetime.now(MOSCOW).strftime("%Y-%m")


@contextmanager
def __local_lock(path: Path):
    with path.open("a+b") as handle:
        if os.name == "nt":
            import msvcrt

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


def __header(headers, name: str) -> str:
    values = headers.getlist(name)
    if len(values) != 1:
        raise ReportError(f"В ответе Б24 требуется один заголовок {name}.")
    return values[0]


def __response_metadata(response, month: str, format_name: str) -> _Snapshot:
    headers = response.raw.headers
    mime = __header(headers, "Content-Type").split(";", 1)[0].strip().lower()
    rows = None
    if format_name == "json":
        if mime != JSON_MIME:
            raise ReportError("Битрикс24 не вернул запрошенный JSON.")
        if (
            __header(headers, "Content-Encoding").strip().lower() != "gzip"
            or __header(headers, "X-KT-Format") != JSON_FORMAT
            or __header(headers, "X-KT-Month") != month
        ):
            raise ReportError("Неверное сжатие, версия формата или месяц в ответе JSON.")
        count = __header(headers, "X-KT-Rows")
        if re.fullmatch(r"[0-9]{1,6}", count) is None or int(count) > MAX_ROWS:
            raise ReportError("Недопустимое число строк в заголовке JSON.")
        rows = int(count)
    elif mime not in {RAW_MIME, XLSX_MIME}:
        raise ReportError("Битрикс24 не вернул NDJSON или XLSX.")
    through_value = __header(headers, "X-KT-Through")
    if re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", through_value) is None:
        raise ReportError("Некорректная дата среза Битрикс24.")
    try:
        through = date.fromisoformat(through_value)
    except ValueError:
        raise ReportError("Некорректная дата среза Битрикс24.") from None
    if through.strftime("%Y-%m") != month or through > datetime.now(MOSCOW).date():
        raise ReportError("Дата среза Битрикс24 вне допустимого периода.")
    size_value = __header(headers, "Content-Length")
    if re.fullmatch(r"[1-9][0-9]{0,8}", size_value) is None or int(size_value) > MAX_DOWNLOAD_BYTES:
        raise ReportError(f"Размер ответа должен быть от 1 до {MAX_DOWNLOAD_BYTES} байт.")
    etag = __header(headers, "ETag")
    if re.fullmatch(r'"[a-f0-9]{64}"', etag) is None:
        raise ReportError("Битрикс24 вернул некорректный ETag.")
    return _Snapshot(through, int(size_value), etag[1:-1], mime, rows)


def __download(url: str, token: str, month: str, stream, format_name: str) -> _Snapshot:
    def bearer_auth(request):
        request.headers["Authorization"] = f"Bearer {token}"
        return request

    headers = (
        {"Accept": JSON_MIME, "Accept-Encoding": "gzip"} if format_name == "json"
        else {"Accept": RAW_MIME, "Accept-Encoding": "identity"}
    )
    deadline = time.monotonic() + DOWNLOAD_TIMEOUT
    try:
        with __NoRedirect() as session, session.get(
            url, params={"month": month}, headers=headers, auth=bearer_auth,
            stream=True, allow_redirects=False, timeout=REQUEST_TIMEOUT,
        ) as response:
            if response.status_code != 200:
                raise ReportError(f"Битрикс24 отказал в выгрузке, HTTP {response.status_code}.")
            snapshot = __response_metadata(response, month, format_name)
            digest = hashlib.sha256()
            written = 0
            read_chunk = getattr(response.raw, "read1", response.raw.read)
            while written < snapshot.size:
                if time.monotonic() >= deadline:
                    raise ReportError("Истекло время скачивания отчёта Битрикс24.")
                chunk = read_chunk(min(64 * 1024, snapshot.size - written), decode_content=False)
                if not chunk:
                    break
                written += len(chunk)
                stream.write(chunk)
                digest.update(chunk)
            if time.monotonic() >= deadline:
                raise ReportError("Истекло время скачивания отчёта Битрикс24.")
    except (requests.RequestException, Urllib3Error):
        raise ReportError("Не удалось получить выгрузку Битрикс24 за один HTTPS-запрос.") from None
    if written != snapshot.size:
        raise ReportError("Получен неполный файл выгрузки.")
    if not hmac.compare_digest(digest.hexdigest(), snapshot.digest):
        raise ReportError("Не совпала контрольная сумма выгрузки.")
    return snapshot


def _metadata_part(book: ZipFile, name: str):
    if book.getinfo(name).file_size > MAX_METADATA_BYTES:
        raise ReportError("Слишком большой служебный XML в XLSX.")
    return ElementTree.fromstring(book.read(name))


def __sheet_path(book: ZipFile) -> str:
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
            if _read_headers(book, __sheet_path(book)) != HEADERS:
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


def _ndjson_rows(path: Path, month: str, through: date):
    acl: dict[int, str] = {}
    acl_bytes = row_count = 0
    eof = object()
    with closing(_read_raw_records(path)) as records:
        if next(records, None) != {"format": RAW_FORMAT, "month": month, "headers": list(HEADERS)}:
            raise ReportError("Месяц или 19 заголовков в данных отличаются от ожидаемых.")
        for record in records:
            if isinstance(record, dict) and record.keys() == {"acl", "value"}:
                index, value = record["acl"], record["value"]
                if type(index) is not int or index != len(acl) + 1 or index > MAX_ROWS or not isinstance(value, str):
                    raise ReportError("Некорректная запись справочника субъектов доступа.")
                acl_bytes += _cell_text_size(value)[0]
                if acl_bytes > MAX_ACL_BYTES:
                    raise ReportError("Справочник субъектов доступа превышает лимит.")
                acl[index] = value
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
            row_count += 1
            subjects = record[7]
            if isinstance(subjects, dict) and subjects.keys() == {"acl"}:
                ref = subjects["acl"]
                if type(ref) is not int or ref not in acl:
                    raise ReportError("Не найдена ссылка на субъектов доступа в справочнике.")
                record[7] = acl[ref]
            yield record
    raise ReportError("В выгрузке отсутствует итоговая строка.")


def _json_rows(path: Path, month: str, snapshot: _Snapshot):
    from Srv.kt_json_stream import JsonSnapshot

    fields = set(JSON_FIELDS)
    count = 0
    try:
        with gzip.open(path, "rb") as stream:
            data = JsonSnapshot(stream, max_bytes=MAX_JSON_BYTES, max_value_bytes=MAX_RAW_LINE)
            for count, record in enumerate(data.rows(), 1):
                if snapshot.rows is None or count > snapshot.rows:
                    raise ReportError("Число строк JSON превышает заявленное в ответе.")
                if not isinstance(record, dict) or record.keys() != fields:
                    raise ReportError("Запись JSON должна содержать 19 ожидаемых полей реестра.")
                yield [record[name] for name in JSON_FIELDS]
    except (gzip.BadGzipFile, EOFError, ZlibError):
        raise ReportError("Повреждён gzip-файл реестра.") from None
    except (ValueError, RecursionError):
        raise ReportError("Некорректный JSON или превышен лимит размера среза.") from None
    expected = {
        "format": JSON_FORMAT, "month": month, "headers": dict(zip(JSON_FIELDS, HEADERS)),
        "rows": count, "through": snapshot.through.isoformat(),
    }
    if snapshot.rows != count or type(data.metadata.get("rows")) is not int or data.metadata != expected:
        raise ReportError("Месяц, дата среза, 19 заголовков или число строк JSON не совпали с ожиданием.")


def _validated_rows(rows, month: str, through: date):
    remaining_xml = MAX_LOCAL_XML_BYTES
    for row_number, row in enumerate(rows, 1):
        if row_number > MAX_ROWS:
            raise ReportError("Превышен лимит строк в месячном реестре.")
        remaining_xml -= 160 * (len(HEADERS) + 1)
        for value in row:
            if isinstance(value, str):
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
        note = row[18]
        stamp = EVENT_DATE.search(note) if isinstance(note, str) else None
        try:
            event_day = datetime.strptime(stamp[1], "%d.%m.%Y %H:%M:%S").date() if stamp else None
        except ValueError:
            event_day = None
        if event_day is None or event_day.strftime("%Y-%m") != month or event_day > through:
            raise ReportError("Дата выгрузки в строке вне периода месячного среза.")
        yield row


def _build_local_workbook(raw: Path, output: Path, month: str, snapshot: _Snapshot, sheet_name: str) -> None:
    try:
        from openpyxl import Workbook
    except ImportError:
        raise ReportError("Для сборки XLSX на MES требуется openpyxl.") from None
    from project_cust_38.excel_report_sheet import write_report_sheet

    book = Workbook(write_only=True)
    sheet = book.create_sheet(sheet_name)
    widths = (20, 23, 16, 48, 32, 54, 28, 64, 46, 22, 18, 38, 22, 24, 45, 22, 22, 24, 48)
    rows = (_json_rows(raw, month, snapshot) if snapshot.mime == JSON_MIME
            else _ndjson_rows(raw, month, snapshot.through))
    try:
        with closing(rows):
            write_report_sheet(
                sheet, HEADERS, _validated_rows(rows, month, snapshot.through), widths,
                streaming=True, literal_text=True, date_column=2,
            )
        book.save(output)
    finally:
        writer = sheet._writer
        if writer is not None and Path(writer.out).exists():
            if not sheet.closed:
                with suppress(Exception):
                    sheet.close()
            writer.cleanup()


def export_month(
    month: str | None = None, output_dir: str | Path | None = None, *,
    annual: bool = False, format_name: str | None = None,
) -> ExportResult:
    current = __current_month()
    month = current if month is None else month
    if month != current:
        raise ReportError(f"Разрешён только текущий месяц по Москве ({current}).")
    format_name = format_name or os.environ.get("B24_KT_MONTH_FORMAT") or "json"
    if format_name not in {"json", "ndjson"}:
        raise ReportError("Допустимые форматы Битрикс24: json или ndjson.")
    url = B24_KT_MONTH_URL
    token = os.environ.get("B24_KT_MONTH_TOKEN") or B24_KT_MONTH_TOKEN
    if re.fullmatch(r"[a-f0-9]{64}", token) is None:
        raise ReportError("Требуется B24_KT_MONTH_TOKEN из 64 строчных шестнадцатеричных символов.")
    folder = Path(output_dir or os.environ.get("B24_KT_MONTH_OUTPUT_DIR") or ".").resolve()
    folder.mkdir(parents=True, exist_ok=True)
    month_number = month[-2:]
    month_label = MONTH_NAMES[int(month_number) - 1]
    sheet_name = f"{month_number}. {month_label}" if annual else f"{month_number} {month_label}"
    target = folder / (f"Битрикс24_{month[:4]}.xlsx" if annual else f"crm-kt-{month}.xlsx")
    last_attempt = folder / f".b24-kt-{month}.last-attempt"
    try:
        with __local_lock(folder / ".b24-kt-month.lock"):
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
                    snapshot = __download(url, token, month, stream, format_name)
                if snapshot.mime in {JSON_MIME, RAW_MIME}:
                    temporary = payload.with_suffix(".xlsx")
                    _build_local_workbook(payload, temporary, month, snapshot, sheet_name)
                elif annual:
                    raise ReportError("Для годового реестра требуется месячный срез JSON или NDJSON.")
                else:
                    temporary = payload
                    _verify_workbook(temporary)
                if annual and target.exists():
                    from project_cust_38.excel_year_sheet import merge_year_sheet

                    updated = temporary.with_name("year.xlsx")
                    try:
                        merge_year_sheet(target, temporary, updated, sheet_name)
                    except (ValueError, BadZipFile, ElementTree.ParseError) as error:
                        raise ReportError(f"Годовая книга не обновлена. {error}") from None
                    temporary = updated
                if month != __current_month():
                    raise ReportError("За время выгрузки начался новый месяц по Москве.")
                size = temporary.stat().st_size
                os.replace(temporary, target)
    except _Busy:
        return ExportResult("busy", target)
    return ExportResult("saved", target, snapshot.through, size, snapshot.rows)


def main() -> int:
    parser = argparse.ArgumentParser(description="Выгрузка реестра КТ Битрикс24 за текущий месяц.")
    parser.add_argument("--annual", action="store_true", help="Обновить месячный лист в книге за год.")
    parser.add_argument("--format", choices=("json", "ndjson"), help="Формат ответа Битрикс24 (по умолчанию json).")
    parser.add_argument("--output-dir", type=Path, help="Каталог выгрузки.")
    args = parser.parse_args()
    try:
        result = export_month(output_dir=args.output_dir, annual=args.annual, format_name=args.format)
    except (ReportError, OSError) as error:
        print(f"Выгрузка не выполнена. {error}", file=sys.stderr)
        return 1
    if result.status == "cooldown":
        print("Повторный запрос возможен через 15 минут после предыдущей попытки.")
    elif result.status == "busy":
        print("Выгрузка уже выполняется.")
    else:
        count = f" · Строк {result.rows}" if result.rows is not None else ""
        print(f"Готово. {result.path} · Данные по {result.through:%d.%m.%Y}{count}")
    return 0


if __name__ == "__main__":
    if not __package__:
        sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    raise SystemExit(main())

