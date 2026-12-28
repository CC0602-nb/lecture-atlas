"""Extract small local samples through a byte-limited, TLS-verified HTTP Range reader."""

from __future__ import annotations

import argparse
from collections import OrderedDict
import io
import json
import math
from pathlib import Path
import re
import ssl
import struct
import sys
import urllib.error
import urllib.parse
import urllib.request
import wave
import zlib

ROOT = Path.cwd()


class RangeProtocolError(Exception):
    pass


class ReadBudgetExceeded(Exception):
    pass


class SampleWindowExceeded(Exception):
    pass


class RangeReader(io.RawIOBase):
    """A seekable MP4 input. Never accepts a server's whole-file fallback."""

    def __init__(self, url, content_range=None, budget=64 * 1024 * 1024, proxy=None):
        super().__init__()
        if urllib.parse.urlsplit(url).scheme not in ("http", "https"):
            raise RangeProtocolError("Unsupported source scheme")
        self._url = url
        self.opener = urllib.request.build_opener(
            urllib.request.ProxyHandler({"http": proxy, "https": proxy}) if proxy else urllib.request.ProxyHandler(),
            urllib.request.HTTPSHandler(context=ssl.create_default_context()),
        )
        self.position = 0
        self.bytes_read = 0
        self.requests = 0
        self.budget = budget
        self.block_size = 1024 * 1024
        self.cache = OrderedDict()
        match = re.fullmatch(r"bytes \d+-\d+/(\d+)", content_range or "")
        self.length = int(match.group(1)) if match else None
        self.last_http_status = None
        if self.length is None:
            self._fetch(0, 1023)

    def readable(self):
        return True

    def seekable(self):
        return True

    def tell(self):
        return self.position

    def seek(self, offset, whence=io.SEEK_SET):
        if whence == io.SEEK_SET:
            target = offset
        elif whence == io.SEEK_CUR:
            target = self.position + offset
        elif whence == io.SEEK_END:
            target = self.length + offset
        else:
            raise ValueError("Invalid seek mode")
        if target < 0:
            raise ValueError("Negative seek")
        self.position = target
        return self.position

    def _fetch(self, begin, end):
        if self.bytes_read + end - begin + 1 > self.budget:
            raise ReadBudgetExceeded("Read budget exhausted")
        request = urllib.request.Request(self._url, headers={
            "Range": f"bytes={begin}-{end}", "Accept-Encoding": "identity",
        })
        self.requests += 1
        try:
            response = self.opener.open(request, timeout=20)
        except urllib.error.HTTPError as error:
            self.last_http_status = error.code
            error.close()
            raise
        with response:
            self.last_http_status = response.status
            if response.status != 206:
                raise RangeProtocolError("Server did not honor partial content")
            match = re.fullmatch(r"bytes (\d+)-(\d+)/(\d+)", response.headers.get("Content-Range", ""))
            if not match:
                raise RangeProtocolError("Missing range bounds")
            actual_begin, actual_end, length = map(int, match.groups())
            if actual_begin != begin or actual_end > end or actual_end < begin:
                raise RangeProtocolError("Unexpected range bounds")
            if self.length is not None and self.length != length:
                raise RangeProtocolError("Source length changed")
            self.length = length
            data = response.read(actual_end - actual_begin + 2)
            self.bytes_read += len(data)
            if len(data) != actual_end - actual_begin + 1:
                raise RangeProtocolError("Incomplete or oversized range response")
            return data

    def read(self, size=-1):
        if self.position >= self.length:
            return b""
        if size is None or size < 0:
            size = self.length - self.position
        if size > self.budget:
            raise ReadBudgetExceeded("Decoder requested an oversized read")
        end = min(self.length, self.position + size)
        result = bytearray()
        while self.position < end:
            index = self.position // self.block_size
            if index not in self.cache:
                begin = index * self.block_size
                self.cache[index] = self._fetch(begin, min(begin + self.block_size, self.length) - 1)
                if len(self.cache) > 8:
                    self.cache.popitem(last=False)
            self.cache.move_to_end(index)
            block = self.cache[index]
            offset = self.position - index * self.block_size
            count = min(end - self.position, len(block) - offset)
            if count <= 0:
                raise RangeProtocolError("Unexpected end of source")
            result.extend(block[offset:offset + count])
            self.position += count
        return bytes(result)


def write_png(frame, path):
    rgb = frame.to_ndarray(format="rgb24")
    height, width, _ = rgb.shape
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xffffffff)
    scanlines = b"".join(b"\x00" + row.tobytes() for row in rgb)
    image = b"\x89PNG\r\n\x1a\n"
    image += chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
    image += chunk(b"IDAT", zlib.compress(scanlines, 6)) + chunk(b"IEND", b"")
    path.write_bytes(image)
