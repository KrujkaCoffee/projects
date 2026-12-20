"""Publish the current Bitrix24 KT workbook from the internal report endpoint."""

from __future__ import annotations

import argparse
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
import errno
import hashlib
import hmac
from http.client import HTTPException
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
MAX_DOWNLOAD_BYTES = 32 * 1024 * 1024
MAX_WORKBOOK_BYTES = 256 * 1024 * 1024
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


def _response_metadata(response, month: str) -> tuple[date, int, str]:
    headers = response.headers
    if response.status != 200 or _header(headers, "Content-Type") != XLSX_MIME:
        raise ReportError("Битрикс24 вернул ответ другого формата.")
    if _header(headers, "X-KT-Month") != month:
        raise ReportError("Месяц в ответе Битрикс24 отличается от запрошенного.")
    if headers.get_all("Content-Encoding", []) not in ([], ["identity"]):
        raise ReportError("Битрикс24 вернул неподдерживаемое кодирование XLSX.")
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
        raise ReportError(f"Размер XLSX должен быть от 1 до {MAX_DOWNLOAD_BYTES} байт.")
    etag = _header(headers, "ETag")
    if re.fullmatch(r'"[a-f0-9]{64}"', etag) is None:
        raise ReportError("Битрикс24 вернул некорректный ETag XLSX.")
    return through, int(size_value), etag[1:-1]


def _download(url: str, token: str, month: str, stream) -> tuple[date, int]:
    opener = build_opener(_NoRedirect(), HTTPSHandler(context=ssl.create_default_context()))
    req = Request(
        f"{url}?month={month}",
        headers={
            "Accept": XLSX_MIME,
            "Accept-Encoding": "identity",
            "Authorization": f"Bearer {token}",
        },
        method="GET",
    )
    try:
        deadline = time.monotonic() + DOWNLOAD_TIMEOUT
        with opener.open(req, timeout=REQUEST_TIMEOUT) as response:
            through, expected_size, expected_digest = _response_metadata(response, month)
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
        raise ReportError("Не удалось получить XLSX из Битрикс24 за один HTTPS-запрос.") from None
    if written != expected_size:
        raise ReportError("Получен неполный XLSX.")
    if not hmac.compare_digest(digest.hexdigest(), expected_digest):
        raise ReportError("Не совпала контрольная сумма XLSX.")
    return through, written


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
            temporary = None
            try:
                with tempfile.NamedTemporaryFile(mode="wb", prefix=".b24-kt-", suffix=".tmp",
                                                 dir=folder, delete=False) as stream:
                    temporary = Path(stream.name)
                    through, size = _download(url, token, month, stream)
                _verify_workbook(temporary)
                if month != _current_month():
                    raise ReportError("За время выгрузки начался новый месяц по Москве.")
                os.replace(temporary, target)
            finally:
                if temporary is not None:
                    temporary.unlink(missing_ok=True)
    except _Busy:
        return ExportResult("busy", target)
    return ExportResult("saved", target, through, size)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Скачать XLSX реестра КТ Битрикс24 за текущий месяц по Москве.")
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
