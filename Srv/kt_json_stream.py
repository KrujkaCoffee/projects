"""Read a monthly JSON snapshot without materializing its data array."""

import codecs
import json
import math
import re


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
    """Consume one UTF-8 snapshot and expose its metadata after the last row."""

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

        # raw_decode can accept the prefix of a number split across reads.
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
