"""Command line. Exit codes: 0 ok, 1 expected failure, 2 bad usage."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from . import __version__
from .bundle import (
    NotRegistered,
    build_bundle,
    calibrate,
    copy_to_site,
    replay,
    write_bundle,
)
from .config import fingerprint, load_config, store_calibration
from .download import (
    MAX_WORKERS,
    Downloaded,
    DownloadError,
    Request,
    download_many,
)
from .provenance import ProvenanceError, build_manifest, write_manifest
from .schema import dump_schema, to_json, to_markdown


def _download(args: argparse.Namespace) -> int:
    if len(args.urls) > 1 and (args.granule or args.checksum or args.size is not None):
        raise DownloadError("--granule, --checksum and --size need exactly one URL")
    requests = [
        Request(url, args.collection, args.granule, args.checksum, args.size) for url in args.urls
    ]
    failed = 0
    for result in download_many(requests, args.dest, workers=args.workers):
        if isinstance(result, Downloaded):
            state = "already present" if result.skipped else "downloaded"
            print(f"{state}: {result.path} ({result.size} bytes, sha256 {result.sha256})")
        else:
            failed += 1
            print(f"error: {result}", file=sys.stderr)
    return 1 if failed else 0


def _schema(args: argparse.Namespace) -> int:
    schema = dump_schema(args.file)
    for target, render in ((args.json, to_json), (args.markdown, to_markdown)):
        if target:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(render(schema), encoding="utf-8")
            print(f"wrote {target}")
    if not (args.json or args.markdown):
        sys.stdout.write(to_markdown(schema))
    return 0


def _manifest(args: argparse.Namespace) -> int:
    manifest = build_manifest(
        args.files,
        collection=args.collection,
        concept_id=args.concept_id,
        doi=args.doi,
        version=args.version,
        citation=args.citation,
        attribution=args.attribution,
        source_url=args.source_url,
        granule_id=args.granule,
        baseline_attribute=args.baseline_attribute,
    )
    write_manifest(manifest, args.out)
    print(f"wrote {args.out}")
    return 0


def _compare(args: argparse.Namespace) -> int:
    config = load_config(args.config)
    folder = write_bundle(build_bundle(config, args.role, args.workers), args.out / args.role)
    print(f"wrote {folder}")
    return 0


def _calibrate(args: argparse.Namespace) -> int:
    for path in args.configs:
        offset = calibrate(load_config(path), args.workers)
        store_calibration(path, offset)
        print(f"{path}: offset {offset:.4f} cm, from development passes")
    return 0


def _replay(args: argparse.Namespace) -> int:
    print("\n".join(replay(args.example)))
    return 0


def _site_data(args: argparse.Namespace) -> int:
    print("copied", ", ".join(copy_to_site(args.bundles, args.out)))
    return 0


def _fingerprint(args: argparse.Namespace) -> int:
    for path in args.configs:
        print(f"{fingerprint(load_config(path))}  {path}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="s6retrack", description="Sentinel-6A echo study tools.")
    parser.add_argument("--version", action="version", version=f"s6retrack {__version__}")
    commands = parser.add_subparsers(dest="command", required=True, metavar="command")

    get = commands.add_parser("download", help="download NASA Earthdata files")
    get.add_argument("urls", nargs="+", metavar="URL")
    get.add_argument("--collection", required=True, help="collection short name")
    get.add_argument("--granule", help="granule ID (default: file name without suffix)")
    get.add_argument("--checksum", help="<algorithm>:<hex>")
    get.add_argument("--size", type=int, help="expected size in bytes")
    get.add_argument("--dest", type=Path, default=Path("data/raw"))
    get.add_argument("--workers", type=int, default=MAX_WORKERS, help=f"at most {MAX_WORKERS}")
    get.set_defaults(run=_download)

    show = commands.add_parser("schema", help="report everything inside a NetCDF file")
    show.add_argument("file", type=Path)
    show.add_argument("--json", type=Path, help="write JSON here")
    show.add_argument("--markdown", type=Path, help="write Markdown here (default: stdout)")
    show.set_defaults(run=_schema)

    note = commands.add_parser("manifest", help="write a provenance manifest")
    note.add_argument("files", nargs="+", type=Path, metavar="FILE")
    for name in ("collection", "concept-id", "doi", "version", "citation", "attribution"):
        note.add_argument(f"--{name}", required=True)
    note.add_argument("--source-url", help="for a file downloaded by hand")
    note.add_argument("--granule", help="granule ID (default: file name without suffix)")
    note.add_argument("--baseline-attribute", help="global attribute holding the baseline")
    note.add_argument("--out", type=Path, required=True)
    note.set_defaults(run=_manifest)

    pair = commands.add_parser("compare", help="run A against B and write the result folder")
    pair.add_argument("config", type=Path, help="for example config/main.toml")
    pair.add_argument("--role", choices=["development", "test"], default="development")
    pair.add_argument("--out", type=Path, default=Path("bundles"))
    pair.add_argument("--workers", type=int, help="processes (default: up to 4)")
    pair.set_defaults(run=_compare)

    fix = commands.add_parser("calibrate", help="fix the offset of B, on development passes")
    fix.add_argument("configs", nargs="+", type=Path)
    fix.add_argument("--workers", type=int, help="processes (default: up to 4)")
    fix.set_defaults(run=_calibrate)

    again = commands.add_parser("replay", help="run one stored example echo again")
    again.add_argument("example", type=Path, help="examples/NAME.json of a result folder")
    again.set_defaults(run=_replay)

    copy = commands.add_parser("site-data", help="copy result folders to the website")
    copy.add_argument("bundles", type=Path, help="for example bundles/test")
    copy.add_argument("--out", type=Path, default=Path("site/data"))
    copy.set_defaults(run=_site_data)

    prints = commands.add_parser("fingerprint", help="SHA-256 of merged settings")
    prints.add_argument("configs", nargs="+", type=Path)
    prints.set_defaults(run=_fingerprint)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.run(args)
    except (DownloadError, ProvenanceError, NotRegistered, OSError, ValueError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("interrupted", file=sys.stderr)
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
