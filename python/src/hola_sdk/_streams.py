"""Chunked transfers over the same authenticated site transport as the bytes API."""

from collections.abc import Callable, Iterator
from http.client import HTTPResponse
from typing import BinaryIO

from ._transport import HolaCancelledError, HolaTransportError, _remaining

_CHUNK_SIZE = 64 * 1024
_IMAGE_BYTES = 2 * 1024 * 1024


class _Transfer:
    def __init__(self, stream: BinaryIO, progress: Callable[[int], None] | None,
                 cancelled: Callable[[], bool] | None, *, image_upload: bool = False):
        self.stream = stream
        self.progress = progress
        self.cancelled = cancelled
        self.image_upload = image_upload

    def check(self) -> None:
        _remaining()
        if self.cancelled is not None and self.cancelled():
            raise HolaCancelledError("已停止传输，请先核对原操作结果")

    def remaining_bytes(self) -> int | None:
        if not self.stream.seekable():
            return None
        start = self.stream.tell()
        end = self.stream.seek(0, 2)
        self.stream.seek(start)
        if end <= start:
            raise ValueError("上传内容不能为空")
        if self.image_upload and end - start > _IMAGE_BYTES:
            raise ValueError("请选择 2 MiB 以内的图片")
        return end - start

    def chunks(self, length: int | None) -> Iterator[bytes]:
        # http.client sends one block at a time. A non-seekable source uses
        # chunked encoding, while a file gets an exact Content-Length.
        sent = 0
        while length is None or sent < length:
            self.check()
            size = _CHUNK_SIZE if length is None else min(length - sent, _CHUNK_SIZE)
            block = self.stream.read(size)
            if not isinstance(block, bytes) or len(block) > size:
                raise TypeError("上传流必须按指定大小读取 bytes")
            if not block:
                if length is not None or not sent:
                    raise HolaTransportError("上传流为空或提前结束")
                return
            self.check()
            if self.image_upload and sent + len(block) > _IMAGE_BYTES:
                raise HolaTransportError("上传的图片超过 2 MiB，请核对原上传")
            yield block
            sent += len(block)
            if self.progress is not None:
                self.progress(sent)
            self.check()

    def copy_from(self, response: HTTPResponse, request_id: str | None, limit: int) -> int:
        length = response.length
        if length is not None and length > limit:
            raise HolaTransportError("下载内容超过响应上限", request_id=request_id)
        total = 0
        while True:
            self.check()
            block = response.read(_CHUNK_SIZE)
            if not block:
                break
            self.check()
            if total + len(block) > limit:
                raise HolaTransportError("下载内容超过响应上限", request_id=request_id)
            if self.stream.write(block) != len(block):
                raise HolaTransportError("下载目标未写入完整数据", request_id=request_id)
            total += len(block)
            if self.progress is not None:
                self.progress(total)
        if not total or length is not None and total != length:
            raise HolaTransportError("下载内容为空或不完整", request_id=request_id)
        return total
