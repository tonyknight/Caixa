"""A program that asks the service, for the tests: it says exactly what it is told to, as no browser would.

(What several tests need stands here and in the other files that are no tests. Caixa runs these together with the
tests of its other tools, which have a `test_serve.py` too, and another one might be taken for this one.)
"""

from __future__ import annotations

import json
import http.client
import threading
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

from qvideo import serve


class Client:
    """A program that says exactly what a test tells it to, as no browser would."""

    def __init__(self, server: serve.Server) -> None:
        self.server = server
        self.port = server.server_address[1]
        self.host = f"127.0.0.1:{self.port}"

    def ask(self, path: str, method: str = "GET", body: bytes | None = None, **headers: str) -> tuple[int, dict[str, str], bytes]:  # fmt: skip
        connection = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        connection.putrequest(method, path, skip_host=True, skip_accept_encoding=True)
        for name, value in ({"Host": self.host} | headers).items():
            connection.putheader(name.replace("_", "-"), value)
        if body is not None and "Content_Length" not in headers:
            connection.putheader("Content-Length", str(len(body)))
        connection.endheaders(body)
        answer = connection.getresponse()
        said = {name.lower(): value for name, value in answer.getheaders()}
        data = answer.read()
        connection.close()
        return answer.status, said, data

    def status(self, path: str, **about: Any) -> int:
        return self.ask(path, **about)[0]


@contextmanager
def serving(root: Path, **options: Any) -> Iterator[Client]:
    server = serve.Server(root, port=0, **options)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield Client(server)
    finally:
        server.shutdown()
        server.server_close()
        thread.join()


def change(client: Client, asked: Any, at: str = "", **headers: str) -> int:
    said = {"Origin": f"http://{client.host}", "Content_Type": "application/json", "Sec_Fetch_Site": "same-origin"} | headers  # fmt: skip
    body = asked if isinstance(asked, bytes) else json.dumps(asked).encode()
    return client.status(f"/{at}.qvideo/changes", method="POST", body=body, **{name: value for name, value in said.items() if value})  # fmt: skip
