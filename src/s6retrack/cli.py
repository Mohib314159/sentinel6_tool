"""Command line. Exit codes: 0 ok, 1 expected failure, 2 bad usage or not implemented."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from . import __version__
from .download import (
    MAX_WORKERS,
    Downloaded,
    DownloadError,
    Request,
    download_many,
)
from .provenance import ProvenanceError, build_manifest, write_manifest
from .schema import dump_schema, to_json, to_markdown

NOT_IMPLEMENTED = ("study", "site-data")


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

    for name in NOT_IMPLEMENTED:
        commands.add_parser(name, help="not implemented yet", add_help=False)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args, extra = parser.parse_known_args(argv)
    if args.command in NOT_IMPLEMENTED:
        print(f"error: '{args.command}' is not implemented yet", file=sys.stderr)
        return 2
    if extra:
        parser.error(f"unrecognized arguments: {' '.join(extra)}")
    try:
        return args.run(args)
    except (DownloadError, ProvenanceError, OSError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("interrupted", file=sys.stderr)
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
