from __future__ import annotations

from contextlib import closing, contextmanager
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
import errno
import gzip
import hashlib
import hmac
import os
from pathlib import Path
import re
import shutil
import tempfile
import time
from zlib import error as ZlibError

import requests
from urllib3.exceptions import HTTPError as Urllib3Error

from project_cust_38 import Cust_Excel


MOSCOW = timezone(timedelta(hours=3), "MSK")
B24_KT_MONTH_URL = "https://bitrix24.kelast.ru/local/kt-monthly/report.php"
JSON_MIME = "application/json"
JSON_FORMAT = "crm-kt-json-v1"
MAX_DOWNLOAD_BYTES = 32 * 1024 * 1024
MAX_JSON_BYTES = 384 * 1024 * 1024
MAX_JSON_VALUE_BYTES = 4 * 1024 * 1024
MAX_ROWS = 200_000
REQUEST_TIMEOUT = 15
DOWNLOAD_TIMEOUT = 120
COOLDOWN_SECONDS = 15 * 60
COLUMNS = {
    "regNumber": ("Сквозной регномер", 20),
    "regDateTime": ("Дата и время регистрации", 23),
    "source": ("Источник", 16),
    "identifier": ("Идентификатор в источнике", 48),
    "numberAndDate": ("Номер и дата документа", 32),
    "nameAndType": ("Наименование и тип документа", 54),
    "owner": ("Владелец (ответственное лицо)", 28),
    "accessSubjects": ("Субъекты доступа", 64),
    "basis": ("Основание доступа", 46),
    "actionType": ("Вид действия", 22),
    "mediaType": ("Тип носителя", 18),
    "ktMark": ("Гриф КТ", 38),
    "clauseNumber": ("Пункт перечня сведений КТ", 22),
    "confidentialityPeriod": ("Срок конфиденциальности", 24),
    "fileHash": ("Хеш файла SHA-256", 45),
    "status": ("Статус доступа", 22),
    "enteredBy": ("Кто внёс", 22),
    "verificationMark": ("Отметка сверки", 24),
    "comment": ("Комментарий", 48),
}
EVENT_DATE = re.compile(r"Дата выгрузки ([0-9]{2}\.[0-9]{2}\.[0-9]{4} [0-9]{2}:[0-9]{2}:[0-9]{2})(?=\s|[.;]|$)")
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
    rows: int | None = None


@dataclass(frozen=True)
class _Snapshot:
    through: date
    size: int
    digest: str
    rows: int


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


def __response_metadata(response, month: str) -> _Snapshot:
    headers = response.raw.headers
    mime = __header(headers, "Content-Type").split(";", 1)[0].strip().lower()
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
    return _Snapshot(through, int(size_value), etag[1:-1], int(count))


def __download(token: str, month: str, stream) -> _Snapshot:
    def bearer_auth(request):
        request.headers["Authorization"] = f"Bearer {token}"
        return request

    headers = {"Accept": JSON_MIME, "Accept-Encoding": "gzip"}
    deadline = time.monotonic() + DOWNLOAD_TIMEOUT
    try:
        with __NoRedirect() as session, session.get(
            B24_KT_MONTH_URL, params={"month": month}, headers=headers, auth=bearer_auth,
            stream=True, allow_redirects=False, timeout=REQUEST_TIMEOUT,
        ) as response:
            if response.status_code != 200:
                raise ReportError(f"Битрикс24 отказал в выгрузке, HTTP {response.status_code}.")
            snapshot = __response_metadata(response, month)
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


def _snapshot_rows(payload: Path, month: str, snapshot: _Snapshot, headers: dict[str, str]):
    count = 0
    try:
        with gzip.open(payload, "rb") as stream:
            data = Cust_Excel.JsonSnapshot(stream, max_bytes=MAX_JSON_BYTES, max_value_bytes=MAX_JSON_VALUE_BYTES)
            for count, record in enumerate(data.rows(), 1):
                if count > snapshot.rows:
                    raise ReportError("Число строк JSON превышает заявленное в ответе.")
                if not isinstance(record, dict) or record.keys() != headers.keys():
                    raise ReportError("Запись JSON должна содержать 19 ожидаемых полей реестра.")
                note = record["comment"]
                stamp = EVENT_DATE.search(note) if isinstance(note, str) else None
                if stamp is None:
                    raise ReportError("В строке реестра отсутствует дата выгрузки.")
                try:
                    event_day = datetime.strptime(stamp[1], "%d.%m.%Y %H:%M:%S").date()
                except ValueError:
                    raise ReportError("Некорректная дата выгрузки в строке реестра.") from None
                if event_day.strftime("%Y-%m") != month or event_day > snapshot.through:
                    raise ReportError("Дата выгрузки в строке вне периода месячного среза.")
                yield record
    except (gzip.BadGzipFile, EOFError, ZlibError):
        raise ReportError("Повреждён gzip-файл реестра.") from None
    except (ValueError, RecursionError):
        raise ReportError("Некорректный JSON или превышен лимит размера среза.") from None

    expected = {
        "format": JSON_FORMAT, "month": month, "headers": headers,
        "rows": snapshot.rows, "through": snapshot.through.isoformat(),
    }
    if count != snapshot.rows or type(data.metadata.get("rows")) is not int or data.metadata != expected:
        raise ReportError("Месяц, дата среза, 19 заголовков или число строк JSON не совпали с ожиданием.")


def export_month(output_dir: str | Path) -> ExportResult:
    month = __current_month()
    mark_folder = Path(tempfile.gettempdir())

    token = os.environ.get("B24_KT_MONTH_TOKEN", "")
    if re.fullmatch(r"[a-f0-9]{64}", token) is None:
        raise ReportError("Требуется B24_KT_MONTH_TOKEN из 64 строчных шестнадцатеричных символов.")
    folder = Path(output_dir)
    month_number = month[-2:]
    month_name = MONTH_NAMES[int(month_number) - 1]
    sheet_name = f"{month_number}. {month_name}"
    target = folder / f"crm-{month[:4]}.xlsx"
    last_attempt = mark_folder / f".b24-kt-{month}.last-attempt"
    headers = {key: title for key, (title, _) in COLUMNS.items()}
    widths = {key: width for key, (_, width) in COLUMNS.items()}
    try:
        with __local_lock(mark_folder / ".b24-kt-month.lock"):
            try:
                age = time.time() - last_attempt.stat().st_mtime
            except FileNotFoundError:
                age = COOLDOWN_SECONDS
            if age < COOLDOWN_SECONDS:
                return ExportResult("cooldown", target)
            last_attempt.touch()
            folder.mkdir(parents=True, exist_ok=True)
            with (
                tempfile.TemporaryDirectory(prefix=".b24-kt-", dir=mark_folder) as directory,
                tempfile.TemporaryDirectory(prefix=".b24-kt-", dir=folder) as publish_dir,
            ):
                payload = Path(directory) / "download.json.gz"
                with payload.open("wb") as stream:
                    snapshot = __download(token, month, stream)
                temporary = payload.with_name("month.xlsx")
                try:
                    with closing(_snapshot_rows(payload, month, snapshot, headers)) as rows:
                        Cust_Excel.write_sheet_to_book(
                            rows, temporary, sheet_name, headers, widths,
                            streaming=True, date_column="regDateTime",
                        )
                    if target.exists():
                        updated = temporary.with_name("year.xlsx")
                        Cust_Excel.merge_workbook_sheet(
                            target, temporary, updated, sheet_name,
                            target_aliases=(f"{month_number} {month_name}",),
                        )
                        temporary = updated
                except ValueError as error:
                    raise ReportError(f"Годовая книга не обновлена. {error}") from None
                staged = Path(publish_dir) / target.name
                shutil.copyfile(temporary, staged)
                if month != __current_month():
                    raise ReportError("За время выгрузки начался новый месяц")
                os.replace(staged, target)
    except _Busy:
        return ExportResult("busy", target)
    return ExportResult("saved", target, snapshot.through, snapshot.rows)
