"""Check release checksums, packaged source consistency and excluded private files."""

import argparse
import hashlib
import tomllib
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FORBIDDEN_PARTS = frozenset({
    ".venv", ".release-check", ".osint-state", ".local-runtime", ".tools", "personal-tests",
    "workspaces", ".osint-backups", ".pytest_cache", "reports", "validation-reports", "__pycache__",
})
PRIVATE_SUFFIXES = frozenset({".key", ".pem", ".sqlite3", ".enc"})


def release_version(root=ROOT):
    return tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]


def verify_checksums(dist):
    verified = []
    for line in (dist / "SHA256SUMS.txt").read_text(encoding="utf-8").splitlines():
        digest, name = line.split("  ", 1)
        if Path(name).name != name:
            raise ValueError(f"invalid artifact name in SHA256SUMS.txt: {name}")
        if hashlib.sha256((dist / name).read_bytes()).hexdigest() != digest:
            raise ValueError(f"checksum mismatch for {name}")
        verified.append(name)
    return verified


def collect_sources(root=ROOT):
    return {
        str(path.relative_to(root / "src")).replace("\\", "/"): path
        for path in (root / "src" / "osint_framework").rglob("*")
        if path.is_file() and path.suffix in {".py", ".json"}
    }


def verify_wheel(wheel_path, sources, installed_root=None):
    with zipfile.ZipFile(wheel_path) as wheel:
        if wheel.testzip() is not None:
            raise ValueError(f"{wheel_path.name} failed ZIP integrity check")
        packaged = {name for name in wheel.namelist() if name.endswith((".py", ".json"))}
        if packaged != sources.keys():
            missing = sorted(sources.keys() - packaged)
            unexpected = sorted(packaged - sources.keys())
            raise ValueError(
                f"{wheel_path.name} does not match the source tree: "
                f"missing={missing} unexpected={unexpected}"
            )
        for name, path in sources.items():
            if wheel.read(name) != path.read_bytes():
                raise ValueError(f"{wheel_path.name} content differs from source: {name}")
            if installed_root is not None:
                installed = Path(installed_root) / Path(name).relative_to("osint_framework")
                if not installed.is_file():
                    raise ValueError(f"installed file is missing: {installed}")
                if installed.read_bytes() != path.read_bytes():
                    raise ValueError(f"installed file differs from source: {installed}")


def verify_source_archive(archive_path, sources):
    with zipfile.ZipFile(archive_path) as archive:
        if archive.testzip() is not None:
            raise ValueError(f"{archive_path.name} failed ZIP integrity check")
        for name in archive.namelist():
            path = Path(name)
            if path.parts[0] != "osint-framework" or ".." in path.parts:
                raise ValueError(f"{archive_path.name} contains an unsafe path: {name}")
            if FORBIDDEN_PARTS.intersection(path.parts):
                raise ValueError(f"{archive_path.name} contains a forbidden path: {name}")
            if path.suffix in PRIVATE_SUFFIXES or path.name == ".env":
                raise ValueError(f"{archive_path.name} contains a private file: {name}")
        for name, path in sources.items():
            member = "osint-framework/src/" + name
            try:
                packaged = archive.read(member)
            except KeyError:
                raise ValueError(f"{archive_path.name} is missing source: {member}") from None
            if packaged != path.read_bytes():
                raise ValueError(f"{archive_path.name} content differs from source: {member}")


def verify_release(root=ROOT, installed_root=None):
    root = Path(root)
    dist = root / "dist"
    version = release_version(root)
    verify_checksums(dist)
    sources = collect_sources(root)
    verify_wheel(
        dist / f"osint_correlation_framework-{version}-py3-none-any.whl",
        sources,
        installed_root=installed_root,
    )
    verify_source_archive(dist / f"osint-framework-{version}-source.zip", sources)
    return version, len(sources)


def main(argv=None, root=ROOT):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--installed-root", type=Path)
    args = parser.parse_args(argv)
    version, source_count = verify_release(root, installed_root=args.installed_root)
    print(f"Version {version}: checksums, ZIP integrity, exclusions and {source_count} source files verified"
          + (" against the clean installation" if args.installed_root else ""))


if __name__ == "__main__":
    main()
