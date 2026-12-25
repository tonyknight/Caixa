"""A box served as Caixa serves it, and asked for its files: `serve(box, read_only)`."""

from __future__ import annotations

import http.client
from pathlib import Path
from typing import Iterator

from caixa import web
from caixa.service import Service


class Browser:
    def __init__(self, port: int) -> None:
        self.port = port

    def ask(
        self, method: str, path: str, body: bytes | None = None, headers: dict[str, str] | None = None
    ) -> tuple[int, dict[str, str], bytes]:
        connection = http.client.HTTPConnection("127.0.0.1", self.port, timeout=20)
        sent = {"Host": f"127.0.0.1:{self.port}", **(headers or {})}
        connection.request(method, path, body=body, headers=sent)
        reply = connection.getresponse()
        data = reply.read()
        connection.close()
        return reply.status, {name.lower(): value for name, value in reply.getheaders()}, data


def serve(box: Path, read_only: bool) -> Iterator[Browser]:
    service = Service(roots=[box.parent], read_only=read_only)
    service.box_open(str(box))
    server = web.CaixaServer(service, 0, inbox_poll=0.5)
    server.start()
    yield Browser(server.port)
    server.stop()
    service.close()
