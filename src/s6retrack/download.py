"""Download NASA Earthdata files over HTTPS (standard library only).

Credentials are tried in this order: none (a network proxy may add the header), the
EARTHDATA_TOKEN environment variable, then the ~/.netrc entry for urs.earthdata.nasa.gov.
Redirects are followed by hand so that the Authorization header is decided afresh for
every hop and never leaves *.earthdata.nasa.gov. No header value is ever logged or raised.
"""

from __future__ import annotations

import base64
import hashlib
import http.client
import http.cookiejar
import json
import netrc
import os
import re
import time
import urllib.error
import urllib.request
from collections.abc import Callable, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import unquote, urljoin, urlsplit, urlunsplit

USER_AGENT = "s6retrack/0.1"
URS_HOST = "urs.earthdata.nasa.gov"
MAX_WORKERS = 4
MAX_REDIRECTS = 10
CHUNK = 1 << 20
RETRY_STATUS = {408, 429, 500, 502, 503, 504}
REDIRECT_STATUS = {301, 302, 303, 307, 308}
MAGIC = (b"\x89HDF\r\n\x1a\n", b"CDF\x01", b"CDF\x02", b"CDF\x05")
RECORD_SUFFIX = ".download.json"

MANUAL_STEPS = """To download by hand:
  1. Sign in (or register) at https://urs.earthdata.nasa.gov
  2. Either set EARTHDATA_TOKEN to a token generated on your Earthdata profile page,
     or add to ~/.netrc:  machine urs.earthdata.nasa.gov login <user> password <password>
  3. Or open the file URL in a signed-in browser and save it to:
     {dest}"""


class DownloadError(Exception):
    """An expected download failure. The message never contains a credential."""


class AuthError(DownloadError):
    """Every available credential was refused or led to the login page."""


class VerificationError(DownloadError):
    """The bytes received are not the file that was asked for."""


class _Transient(Exception):
    """Worth retrying."""


class _NeedAuth(Exception):
    """This credential did not work; try the next one."""


def _is_earthdata(url: str) -> bool:
    parts = urlsplit(url)
    host = parts.hostname or ""
    return parts.scheme == "https" and (
        host == "earthdata.nasa.gov" or host.endswith(".earthdata.nasa.gov")
    )


def _is_urs(url: str) -> bool:
    parts = urlsplit(url)
    return parts.scheme == "https" and parts.hostname == URS_HOST


@dataclass(frozen=True)
class Options:
    """Network behaviour. The two predicates are replaced only by tests."""

    timeout_s: float = 60.0
    attempts: int = 4
    backoff_s: float = 1.0
    token_allowed: Callable[[str], bool] = _is_earthdata
    basic_allowed: Callable[[str], bool] = _is_urs


@dataclass(frozen=True)
class Request:
    url: str
    collection: str
    granule: str | None = None
    checksum: str | None = None  # "md5:<hex>" or bare hex
    size: int | None = None


@dataclass(frozen=True)
class Downloaded:
    path: Path
    url: str
    sha256: str
    size: int
    downloaded_utc: str | None
    skipped: bool = False


def public_url(url: str) -> str:
    """URL without user info, query or fragment (signed URLs carry secrets there)."""
    parts = urlsplit(url)
    netloc = parts.netloc.rsplit("@", 1)[-1]
    return urlunsplit((parts.scheme, netloc, parts.path, "", ""))


def _safe_name(name: str, what: str) -> str:
    if name in ("", ".", "..") or not re.fullmatch(r"[A-Za-z0-9._+-]+", name):
        raise DownloadError(f"unsafe or empty {what}: {name!r}")
    return name


def destination(request: Request, root: Path) -> Path:
    """data/raw/<collection>/<granule>/<file name>."""
    parts = urlsplit(request.url)
    if parts.scheme not in ("http", "https") or not parts.hostname:
        raise DownloadError("only http(s) URLs can be downloaded")
    if parts.username or parts.password:
        raise DownloadError("do not put credentials in the URL")
    name = _safe_name(unquote(parts.path.rsplit("/", 1)[-1]), "file name")
    granule = _safe_name(request.granule or Path(name).stem, "granule ID")
    return Path(root) / _safe_name(request.collection, "collection") / granule / name


def parse_checksum(value: str) -> tuple[str, str]:
    algorithm, _, digest = value.strip().rpartition(":")
    digest = digest.lower()
    algorithm = algorithm.lower().replace("-", "")
    if not algorithm:
        algorithm = {32: "md5", 40: "sha1", 64: "sha256", 128: "sha512"}.get(len(digest), "")
    if algorithm not in ("md5", "sha1", "sha256", "sha384", "sha512") or not re.fullmatch(
        r"[0-9a-f]+", digest
    ):
        raise DownloadError("checksum must be <algorithm>:<hex digest> (md5, sha1, sha256, sha512)")
    if len(digest) != hashlib.new(algorithm).digest_size * 2:
        raise DownloadError(f"checksum has the wrong length for {algorithm}")
    return algorithm, digest


def file_digest(path: Path, algorithm: str = "sha256") -> str:
    with open(path, "rb") as handle:
        return hashlib.file_digest(handle, algorithm).hexdigest()


def _verify(path: Path, size: int | None, checksum: str | None) -> None:
    actual = path.stat().st_size
    if size is not None and actual != size:
        raise VerificationError(f"size is {actual} bytes, expected {size}")
    with open(path, "rb") as handle:
        head = handle.read(8)
    if not head.startswith(MAGIC):
        raise VerificationError("not a NetCDF/HDF5 file (wrong magic bytes)")
    if checksum:
        algorithm, expected = parse_checksum(checksum)
        if file_digest(path, algorithm) != expected:
            raise VerificationError(f"{algorithm} checksum does not match")


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def _environment_token() -> str | None:
    token = os.environ.get("EARTHDATA_TOKEN", "").strip()
    if not token:
        return None
    if not re.fullmatch(r"[\x21-\x7e]+", token):
        raise AuthError("EARTHDATA_TOKEN contains spaces or non-ASCII characters")
    return token


def _netrc_basic() -> str | None:
    try:
        entry = netrc.netrc().hosts.get(URS_HOST)
    except FileNotFoundError:
        return None
    except (OSError, netrc.NetrcParseError):
        # the parser's message can quote file contents, so it is not passed on
        raise AuthError("~/.netrc could not be used (check its syntax; chmod 600)") from None
    if not entry:
        return None
    login, _, password = entry
    return base64.b64encode(f"{login}:{password}".encode()).decode("ascii")


def _strategies():
    """(name, Authorization value, which-URLs predicate name), built lazily."""
    yield "no credentials", None, None
    token = _environment_token()
    if token:
        yield "EARTHDATA_TOKEN", f"Bearer {token}", "token_allowed"
    basic = _netrc_basic()
    if basic:
        yield "~/.netrc", f"Basic {basic}", "basic_allowed"


def _open(url: str, authorization: str | None, rule: str | None, headers: dict, options: Options):
    """Follow redirects by hand and return the final successful response."""
    opener = urllib.request.build_opener(
        _NoRedirect, urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())
    )
    current = url
    for _ in range(MAX_REDIRECTS + 1):
        request = urllib.request.Request(current, headers={"User-Agent": USER_AGENT, **headers})
        if authorization and getattr(options, rule)(current):
            request.add_unredirected_header("Authorization", authorization)
        try:
            return opener.open(request, timeout=options.timeout_s)
        except urllib.error.HTTPError as error:
            status, location = error.code, error.headers.get("Location")
            error.close()
        except (urllib.error.URLError, http.client.HTTPException, OSError) as error:
            reason = getattr(error, "reason", error)
            raise _Transient(f"network error: {type(reason).__name__}: {reason}") from None
        if status in REDIRECT_STATUS and location:
            following = urljoin(current, location)
            parts = urlsplit(following)
            if parts.scheme not in ("http", "https") or (
                current.startswith("https:") and parts.scheme != "https"
            ):
                raise DownloadError(f"refusing redirect to {public_url(following)}")
            # only the netrc flow signs in at the login service; for others it is a dead end
            if parts.path.endswith("/oauth/authorize") and rule != "basic_allowed":
                raise _NeedAuth("redirected to the Earthdata login page")
            current = following
            continue
        if status in (401, 403):
            raise _NeedAuth(f"HTTP {status}")
        if status in RETRY_STATUS:
            raise _Transient(f"HTTP {status}")
        if status == 416:
            raise _Transient("HTTP 416")
        raise DownloadError(f"HTTP {status} for {public_url(url)}")
    raise DownloadError(f"too many redirects for {public_url(url)}")


def _fetch(request: Request, part: Path, auth: tuple, options: Options) -> int:
    """One attempt into the .part file. Returns the size the complete file must have."""
    state_file = part.with_name(part.name + ".json")
    offset, etag = 0, None
    if part.exists():
        try:
            state = json.loads(state_file.read_text())
            if state.get("url") == public_url(request.url):
                offset, etag = part.stat().st_size, state.get("etag")
        except (OSError, ValueError):
            pass
    headers = {"Accept-Encoding": "identity"}
    if offset:
        headers["Range"] = f"bytes={offset}-"
        if etag and not etag.startswith("W/"):
            headers["If-Range"] = etag

    try:
        response = _open(request.url, auth[1], auth[2], headers, options)
    except _Transient as error:
        if str(error) == "HTTP 416":  # the partial file is longer than the remote one
            part.unlink(missing_ok=True)
        raise

    with response:
        kind = response.headers.get("Content-Type", "").lower()
        length = response.headers.get("Content-Length")
        total = request.size
        if response.status == 206:
            match = re.fullmatch(
                r"bytes (\d+)-\d+/(\d+)", response.headers.get("Content-Range", "")
            )
            if not match or int(match[1]) != offset:
                part.unlink(missing_ok=True)
                raise _Transient("server returned an unexpected byte range")
            total = total if total is not None else int(match[2])
            mode = "ab"
        else:
            offset, mode = 0, "wb"
            if total is None and length is not None:
                total = int(length)
        try:
            first = response.read(CHUNK)
            start = first[:256].lstrip().lower()
            if "text/html" in kind or (
                offset == 0 and start.startswith((b"<!doctype html", b"<html"))
            ):
                raise _NeedAuth("received a web page (login page) instead of the file")
            if total is None:
                raise DownloadError("server gave no file size, so completeness cannot be checked")
            state = {"url": public_url(request.url), "etag": response.headers.get("ETag")}
            state_file.write_text(json.dumps(state))
            with open(part, mode) as handle:
                block = first
                while block:
                    handle.write(block)
                    block = response.read(CHUNK)
                handle.flush()
                os.fsync(handle.fileno())
        except http.client.IncompleteRead as error:
            with open(part, "ab") as handle:
                handle.write(error.partial)
            raise _Transient("connection closed early") from None
        except (http.client.HTTPException, OSError) as error:
            raise _Transient(f"transfer failed: {type(error).__name__}") from None

    received = part.stat().st_size
    if received < total:
        raise _Transient(f"truncated: received {received} of {total} bytes")
    return total


def download(
    request: Request,
    root: Path = Path("data/raw"),
    options: Options | None = None,
    sleep: Callable[[float], None] = time.sleep,
) -> Downloaded:
    """Fetch one file, verify it, and only then give it its final name."""
    options = options or Options()
    final = destination(request, root)
    if request.checksum:
        parse_checksum(request.checksum)
    record_file = final.with_name(final.name + RECORD_SUFFIX)
    if final.exists():
        try:
            _verify(final, request.size, request.checksum)
        except VerificationError:
            pass  # fetch a fresh copy; the old one stays until that succeeds
        else:
            record = read_record(final) or {}
            return Downloaded(
                final,
                record.get("source_url", public_url(request.url)),
                file_digest(final),
                final.stat().st_size,
                record.get("downloaded_utc"),
                skipped=True,
            )
    final.parent.mkdir(parents=True, exist_ok=True)
    part = final.with_name(final.name + ".part")
    state_file = part.with_name(part.name + ".json")

    refusals = []
    for auth in _strategies():
        for attempt in range(1, options.attempts + 1):
            try:
                total = _fetch(request, part, auth, options)
                break
            except _NeedAuth as error:
                refusals.append(f"{auth[0]}: {error}")
                total = None
                break
            except _Transient as error:
                if attempt == options.attempts:
                    raise DownloadError(
                        f"{public_url(request.url)}: {error} (gave up after {attempt} attempts)"
                    ) from None
                sleep(options.backoff_s * 2 ** (attempt - 1))
        if total is not None:
            break
    else:
        raise AuthError(
            f"could not sign in for {public_url(request.url)}\n  "
            + "\n  ".join(refusals)
            + "\n"
            + MANUAL_STEPS.format(dest=final)
        )

    try:
        _verify(part, total, request.checksum)
    except VerificationError:
        part.unlink(missing_ok=True)
        state_file.unlink(missing_ok=True)
        raise

    result = Downloaded(
        final,
        public_url(request.url),
        file_digest(part),
        total,
        datetime.now(UTC).isoformat(timespec="seconds"),
    )
    os.replace(part, final)
    state_file.unlink(missing_ok=True)
    record_file.write_text(
        json.dumps(
            {
                "source_url": result.url,
                "sha256": result.sha256,
                "size": result.size,
                "downloaded_utc": result.downloaded_utc,
            },
            indent=2,
        )
        + "\n"
    )
    return result


def read_record(path: Path) -> dict | None:
    """The note written beside a downloaded file, if there is one."""
    record = Path(path).with_name(Path(path).name + RECORD_SUFFIX)
    try:
        return json.loads(record.read_text())
    except (OSError, ValueError):
        return None


def download_many(
    requests: Sequence[Request],
    root: Path = Path("data/raw"),
    options: Options | None = None,
    workers: int = MAX_WORKERS,
) -> list[Downloaded | DownloadError | OSError]:
    """Parallel downloads, at most MAX_WORKERS. One result or error per request, in order."""
    targets = [destination(request, root) for request in requests]
    if len(set(targets)) != len(targets):
        raise DownloadError("two requests would write the same file")

    def one(request: Request):
        try:
            return download(request, root, options)
        except (DownloadError, OSError) as error:
            return error

    with ThreadPoolExecutor(max_workers=max(1, min(workers, MAX_WORKERS))) as pool:
        return list(pool.map(one, requests))
