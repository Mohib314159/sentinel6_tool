"""Offline download tests against a server on the loopback interface."""

import hashlib
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

import pytest

from s6retrack import download as dl

BODY = b"\x89HDF\r\n\x1a\n" + bytes(range(256)) * 40
TOKEN = "fixture-token-not-real"


class Server:
    def __init__(self):
        self.routes = {}
        self.seen = []  # (path, headers)
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_GET(self):
                outer.seen.append((self.path, dict(self.headers)))
                status, headers, body = outer.routes[self.path](self.headers)
                self.send_response(status)
                headers = {"Content-Length": str(len(body)), **headers}
                for name, value in headers.items():
                    self.send_header(name, value)
                self.end_headers()
                self.wfile.write(body)

        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=self.httpd.serve_forever, args=(0.02,), daemon=True).start()

    def url(self, path, host="127.0.0.1"):
        return f"http://{host}:{self.httpd.server_port}{path}"


@pytest.fixture
def server():
    instance = Server()
    yield instance
    instance.httpd.shutdown()
    instance.httpd.server_close()


@pytest.fixture(autouse=True)
def isolated(monkeypatch, tmp_path):
    for name in (
        "http_proxy",
        "https_proxy",
        "HTTP_PROXY",
        "HTTPS_PROXY",
        "ALL_PROXY",
        "all_proxy",
        "EARTHDATA_TOKEN",
    ):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("no_proxy", "*")
    monkeypatch.setenv("HOME", str(tmp_path / "home"))


def trusted(url):
    return urlsplit(url).hostname == "127.0.0.1"


OPTIONS = dl.Options(timeout_s=5, attempts=3, backoff_s=0, token_allowed=trusted)


def ok(_headers):
    return 200, {"Content-Type": "application/octet-stream"}, BODY


def fetch(server, tmp_path, path="/fixture.nc", options=OPTIONS, **kwargs):
    request = dl.Request(server.url(path), "FIXTURE", **kwargs)
    return dl.download(request, tmp_path / "raw", options, sleep=lambda _: None)


def files(tmp_path):
    return sorted(p.name for p in (tmp_path / "raw").rglob("*") if p.is_file())


def test_success_layout_hash_and_skip(server, tmp_path):
    server.routes["/fixture.nc"] = ok
    checksum = "md5:" + hashlib.md5(BODY).hexdigest()
    result = fetch(server, tmp_path, checksum=checksum, size=len(BODY))
    assert result.path == tmp_path / "raw/FIXTURE/fixture/fixture.nc"
    assert result.sha256 == hashlib.sha256(BODY).hexdigest()
    assert files(tmp_path) == ["fixture.nc", "fixture.nc.download.json"]
    assert server.seen[0][1]["User-Agent"] == "s6retrack/0.1"
    assert fetch(server, tmp_path, checksum=checksum).skipped
    assert len(server.seen) == 1


@pytest.mark.parametrize("kind", ["html", "redirect"])
def test_login_page_detected(server, tmp_path, kind):
    if kind == "html":
        page = b"<!DOCTYPE html><title>fixture login</title>"
        server.routes["/fixture.nc"] = lambda h: (200, {"Content-Type": "text/html"}, page)
    else:
        server.routes["/fixture.nc"] = lambda h: (302, {"Location": "/oauth/authorize?x=1"}, b"")
    with pytest.raises(dl.AuthError, match="urs.earthdata.nasa.gov"):
        fetch(server, tmp_path)
    assert files(tmp_path) == []


def test_token_tried_second_and_never_sent_to_another_host(server, tmp_path, monkeypatch):
    monkeypatch.setenv("EARTHDATA_TOKEN", TOKEN)

    def gate(headers):
        if headers.get("Authorization") != f"Bearer {TOKEN}":
            return 401, {}, b""
        return 302, {"Location": server.url("/signed?sig=secret", host="localhost")}, b""

    server.routes["/fixture.nc"] = gate
    server.routes["/signed?sig=secret"] = ok
    result = fetch(server, tmp_path)
    sent = [(path, "Authorization" in headers) for path, headers in server.seen]
    assert sent == [("/fixture.nc", False), ("/fixture.nc", True), ("/signed?sig=secret", False)]
    assert "secret" not in result.url


def test_default_rules_keep_credentials_on_earthdata(server, tmp_path, monkeypatch):
    monkeypatch.setenv("EARTHDATA_TOKEN", TOKEN)
    server.routes["/fixture.nc"] = lambda h: (401, {}, b"")
    with pytest.raises(dl.AuthError) as error:
        fetch(server, tmp_path, options=dl.Options(backoff_s=0))
    assert TOKEN not in str(error.value)
    assert all("Authorization" not in headers for _, headers in server.seen)
    assert dl._is_earthdata("https://archive.podaac.earthdata.nasa.gov/x")
    for url in (
        "http://urs.earthdata.nasa.gov/",
        "https://earthdata.nasa.gov.example.com/",
        "https://notearthdata.nasa.gov/",
    ):
        assert not dl._is_earthdata(url)


def test_netrc_signs_in_at_login_service(server, tmp_path, monkeypatch):
    home = tmp_path / "home"
    home.mkdir()
    (home / ".netrc").write_text("machine urs.earthdata.nasa.gov login fixture password fixture\n")
    (home / ".netrc").chmod(0o600)

    def data(headers):
        if "session=1" in headers.get("Cookie", ""):
            return ok(headers)
        return 302, {"Location": server.url("/oauth/authorize", host="localhost")}, b""

    def login(headers):
        if not headers.get("Authorization", "").startswith("Basic "):
            return 401, {}, b""
        return 302, {"Location": server.url("/back")}, b""

    def back(headers):
        return 302, {"Location": "/fixture.nc", "Set-Cookie": "session=1; Path=/"}, b""

    server.routes.update({"/fixture.nc": data, "/oauth/authorize": login, "/back": back})
    options = dl.Options(
        backoff_s=0, basic_allowed=lambda url: urlsplit(url).hostname == "localhost"
    )
    assert fetch(server, tmp_path, options=options).size == len(BODY)


def test_bad_checksum_leaves_nothing(server, tmp_path):
    server.routes["/fixture.nc"] = ok
    with pytest.raises(dl.VerificationError, match="checksum"):
        fetch(server, tmp_path, checksum="sha256:" + "0" * 64)
    assert files(tmp_path) == []


def test_wrong_magic_rejected(server, tmp_path):
    server.routes["/fixture.nc"] = lambda h: (200, {}, b"not a netcdf file")
    with pytest.raises(dl.VerificationError, match="magic"):
        fetch(server, tmp_path)
    assert files(tmp_path) == []


def test_truncated_rejected_and_retries_bounded(server, tmp_path):
    server.routes["/fixture.nc"] = lambda h: (200, {"Content-Length": str(len(BODY))}, BODY[:100])
    with pytest.raises(dl.DownloadError, match="gave up after 3"):
        fetch(server, tmp_path)
    assert len(server.seen) == 3
    assert "fixture.nc" not in files(tmp_path)


def test_resume(server, tmp_path):
    def ranged(headers):
        if "Range" not in headers:
            return 200, {"Content-Length": str(len(BODY)), "ETag": '"v1"'}, BODY[:1000]
        start = int(headers["Range"][6:-1])
        content_range = f"bytes {start}-{len(BODY) - 1}/{len(BODY)}"
        return 206, {"Content-Range": content_range}, BODY[start:]

    server.routes["/fixture.nc"] = ranged
    result = fetch(server, tmp_path)
    assert result.path.read_bytes() == BODY
    assert server.seen[1][1]["Range"] == "bytes=1000-"
    assert server.seen[1][1]["If-Range"] == '"v1"'


def test_transient_status_retried(server, tmp_path):
    server.routes["/fixture.nc"] = lambda h: (503, {}, b"") if len(server.seen) == 1 else ok(h)
    assert fetch(server, tmp_path).size == len(BODY)


def test_parallel_and_unsafe_names(server, tmp_path):
    requests = []
    for index in range(6):
        server.routes[f"/fixture{index}.nc"] = ok
        requests.append(dl.Request(server.url(f"/fixture{index}.nc"), "FIXTURE"))
    results = dl.download_many(requests, tmp_path / "raw", OPTIONS, workers=99)
    assert [r.path.name for r in results] == [f"fixture{i}.nc" for i in range(6)]
    for bad in (dl.Request(server.url("/fixture.nc"), ".."), dl.Request("file:///x.nc", "F")):
        with pytest.raises(dl.DownloadError):
            dl.destination(bad, tmp_path)
