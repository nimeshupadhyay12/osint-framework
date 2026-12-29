import hashlib
import importlib.util
import zipfile
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "verify_artifacts.py"
VERSION = "9.9.9"
WHEEL = f"osint_correlation_framework-{VERSION}-py3-none-any.whl"
SOURCE = f"osint-framework-{VERSION}-source.zip"
SOURCES = {
    "osint_framework/__init__.py": b'__version__ = "9.9.9"\n',
    "osint_framework/core/sample.py": b"VALUE = 1\n",
    "osint_framework/data/sample.json": b'{"sample": true}\n',
}
FORBIDDEN_ENTRIES = [
    "osint-framework/.venv/lib/python3.11/site-packages/module.py",
    "osint-framework/.release-check/report.md",
    "osint-framework/.osint-state/audit.sqlite3",
    "osint-framework/.local-runtime/state.json",
    "osint-framework/.tools/tool.exe",
    "osint-framework/personal-tests/answers.txt",
    "osint-framework/workspaces/demo/case.json",
    "osint-framework/.osint-backups/backup.zip",
    "osint-framework/.pytest_cache/README.md",
    "osint-framework/reports/export.html",
    "osint-framework/validation-reports/latest.md",
    "osint-framework/src/osint_framework/__pycache__/sample.cpython-311.pyc",
    "osint-framework/src/osint_framework/private.key",
    "osint-framework/src/osint_framework/cert.pem",
    "osint-framework/src/osint_framework/cache.sqlite3",
    "osint-framework/src/osint_framework/archive.enc",
    "osint-framework/.env",
    "osint-framework/src/osint_framework/.env",
]


def load_verifier():
    spec = importlib.util.spec_from_file_location("verify_artifacts", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def verifier():
    return load_verifier()


def write_zip(path, entries, compression=zipfile.ZIP_DEFLATED):
    with zipfile.ZipFile(path, "w", compression=compression) as archive:
        for name, data in entries.items():
            archive.writestr(name, data)


def wheel_entries():
    return {
        "osint_correlation_framework-9.9.9.dist-info/METADATA": b"Name: osint-correlation-framework\n",
        **SOURCES,
    }


def source_entries(extra=None, overrides=None):
    entries = {
        "osint-framework/": b"",
        "osint-framework/pyproject.toml": b"[project]\n",
        "osint-framework/README.md": b"# sample\n",
    }
    for name, data in SOURCES.items():
        entries["osint-framework/src/" + name] = data
    if extra:
        entries.update(extra)
    if overrides:
        entries.update(overrides)
    return entries


def refresh_checksums(dist, names=(WHEEL, SOURCE)):
    (dist / "SHA256SUMS.txt").write_text(
        "".join(
            f"{hashlib.sha256((dist / name).read_bytes()).hexdigest()}  {name}\n" for name in names
        ),
        encoding="ascii",
    )


def corrupt_zip(path, marker):
    raw = bytearray(path.read_bytes())
    raw[raw.index(marker)] ^= 0x01
    path.write_bytes(bytes(raw))


def build_release(root, wheel=None, source=None):
    (root / "src" / "osint_framework").mkdir(parents=True)
    (root / "pyproject.toml").write_text(
        f'[project]\nname = "sample"\nversion = "{VERSION}"\n', encoding="utf-8"
    )
    for name, data in SOURCES.items():
        target = root / "src" / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    installed_root = root / "installed"
    for name, data in SOURCES.items():
        target = installed_root / Path(name).relative_to("osint_framework")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    dist = root / "dist"
    dist.mkdir()
    write_zip(dist / WHEEL, wheel if wheel is not None else wheel_entries())
    write_zip(dist / SOURCE, source if source is not None else source_entries())
    refresh_checksums(dist)
    return {"root": root, "dist": dist, "installed_root": installed_root}


def test_clean_release_passes(verifier, tmp_path, capsys):
    release = build_release(tmp_path)
    assert verifier.verify_release(release["root"]) == (VERSION, len(SOURCES))
    verifier.main([], root=release["root"])
    assert capsys.readouterr().out == (
        f"Version {VERSION}: checksums, ZIP integrity, exclusions and 3 source files verified\n"
    )
    verifier.main(["--installed-root", str(release["installed_root"])], root=release["root"])
    assert capsys.readouterr().out == (
        f"Version {VERSION}: checksums, ZIP integrity, exclusions and 3 source files verified"
        " against the clean installation\n"
    )


def test_checksum_mismatch_fails(verifier, tmp_path):
    release = build_release(tmp_path)
    manifest = release["dist"] / "SHA256SUMS.txt"
    digest = hashlib.sha256((release["dist"] / WHEEL).read_bytes()).hexdigest()
    manifest.write_text(manifest.read_text(encoding="ascii").replace(digest, "0" * 64), encoding="ascii")
    with pytest.raises(ValueError, match=f"checksum mismatch for {WHEEL}"):
        verifier.verify_release(release["root"])


def test_artifact_changed_after_manifest_written_fails(verifier, tmp_path):
    release = build_release(tmp_path)
    write_zip(release["dist"] / WHEEL, wheel_entries(), compression=zipfile.ZIP_STORED)
    with pytest.raises(ValueError, match="checksum mismatch"):
        verifier.verify_release(release["root"])


@pytest.mark.parametrize("name", [f"nested/{WHEEL}", f"../{WHEEL}"])
def test_manifest_with_path_in_artifact_name_fails(verifier, tmp_path, name):
    release = build_release(tmp_path)
    manifest = release["dist"] / "SHA256SUMS.txt"
    manifest.write_text(manifest.read_text(encoding="ascii") + f"{'0' * 64}  {name}\n", encoding="ascii")
    with pytest.raises(ValueError, match="invalid artifact name"):
        verifier.verify_release(release["root"])


def test_wheel_missing_files_fails(verifier, tmp_path):
    wheel = {name: data for name, data in wheel_entries().items() if "__init__.py" in name}
    release = build_release(tmp_path, wheel=wheel)
    with pytest.raises(ValueError) as excinfo:
        verifier.verify_release(release["root"])
    message = str(excinfo.value)
    assert "does not match the source tree" in message
    assert "missing=['osint_framework/core/sample.py', 'osint_framework/data/sample.json']" in message
    assert "unexpected=[]" in message


def test_wheel_unexpected_file_fails(verifier, tmp_path):
    wheel = wheel_entries() | {"osint_framework/extra.py": b"EXTRA = 1\n"}
    release = build_release(tmp_path, wheel=wheel)
    with pytest.raises(ValueError) as excinfo:
        verifier.verify_release(release["root"])
    message = str(excinfo.value)
    assert "missing=[]" in message
    assert "unexpected=['osint_framework/extra.py']" in message


def test_wheel_content_mismatch_fails(verifier, tmp_path):
    wheel = wheel_entries() | {"osint_framework/core/sample.py": b"VALUE = 2\n"}
    release = build_release(tmp_path, wheel=wheel)
    with pytest.raises(ValueError, match="content differs from source: osint_framework/core/sample.py"):
        verifier.verify_release(release["root"])


def test_wheel_bad_zip_integrity_fails(verifier, tmp_path):
    release = build_release(tmp_path)
    path = release["dist"] / WHEEL
    write_zip(path, wheel_entries(), compression=zipfile.ZIP_STORED)
    corrupt_zip(path, b"VALUE = 1")
    refresh_checksums(release["dist"])
    with pytest.raises(ValueError, match="failed ZIP integrity check"):
        verifier.verify_release(release["root"])


def test_installed_root_mismatch_fails(verifier, tmp_path):
    release = build_release(tmp_path)
    (release["installed_root"] / "core" / "sample.py").write_bytes(b"VALUE = 2\n")
    assert verifier.verify_release(release["root"]) == (VERSION, len(SOURCES))
    with pytest.raises(ValueError, match="installed file differs from source"):
        verifier.verify_release(release["root"], installed_root=release["installed_root"])


def test_installed_root_missing_file_fails(verifier, tmp_path):
    release = build_release(tmp_path)
    (release["installed_root"] / "data" / "sample.json").unlink()
    with pytest.raises(ValueError, match="installed file is missing"):
        verifier.verify_release(release["root"], installed_root=release["installed_root"])


@pytest.mark.parametrize("entry", FORBIDDEN_ENTRIES)
def test_source_archive_with_forbidden_entry_fails(verifier, tmp_path, entry):
    release = build_release(tmp_path, source=source_entries(extra={entry: b"synthetic"}))
    with pytest.raises(ValueError, match="contains a forbidden path|contains a private file"):
        verifier.verify_release(release["root"])


@pytest.mark.parametrize(
    "entry",
    [
        "osint-framework/../escape.txt",
        "osint-framework/src/../../escape.txt",
        "osint-framework/src/../reports/export.html",
        "../osint-framework/README.md",
        "other-root/README.md",
        "/etc/passwd",
    ],
)
def test_source_archive_with_unsafe_path_fails(verifier, tmp_path, entry):
    release = build_release(tmp_path, source=source_entries(extra={entry: b"synthetic"}))
    with pytest.raises(ValueError, match="contains an unsafe path"):
        verifier.verify_release(release["root"])


def test_source_archive_missing_source_file_fails(verifier, tmp_path):
    source = source_entries()
    del source["osint-framework/src/osint_framework/core/sample.py"]
    release = build_release(tmp_path, source=source)
    with pytest.raises(ValueError, match="is missing source: osint-framework/src/osint_framework/core/sample.py"):
        verifier.verify_release(release["root"])


def test_source_archive_content_mismatch_fails(verifier, tmp_path):
    overrides = {"osint-framework/src/osint_framework/core/sample.py": b"VALUE = 2\n"}
    release = build_release(tmp_path, source=source_entries(overrides=overrides))
    with pytest.raises(ValueError, match="content differs from source"):
        verifier.verify_release(release["root"])


def test_source_archive_bad_zip_integrity_fails(verifier, tmp_path):
    release = build_release(tmp_path)
    path = release["dist"] / SOURCE
    write_zip(path, source_entries(), compression=zipfile.ZIP_STORED)
    corrupt_zip(path, b"VALUE = 1")
    refresh_checksums(release["dist"])
    with pytest.raises(ValueError, match="failed ZIP integrity check"):
        verifier.verify_release(release["root"])


def test_cli_reports_failed_release(verifier, tmp_path):
    wheel = wheel_entries() | {"osint_framework/core/sample.py": b"VALUE = 2\n"}
    release = build_release(tmp_path, wheel=wheel)
    with pytest.raises(ValueError, match="content differs from source: osint_framework/core/sample.py"):
        verifier.main(["--installed-root", str(release["installed_root"])], root=release["root"])
