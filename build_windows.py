"""Build and smoke-test a portable Windows x64 desktop bundle; no public upload."""
import hashlib
import json
import platform
import re
import shutil
import subprocess
import sys
from argparse import ArgumentParser
from importlib.metadata import distributions
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from posture_ai import __version__

ROOT = Path(__file__).resolve().parent


def build_command(root, python):
    return [str(python), "-m", "PyInstaller", "--noconfirm", "--clean", "--onedir", "--windowed",
            "--name", "PostureAI", "--distpath", str(root / "dist"), "--workpath", str(root / "build"),
            "--specpath", str(root / "build"),
            "--collect-all", "customtkinter", "--collect-all", "mediapipe",
            "--hidden-import", "matplotlib.backends.backend_tkagg",
            str(root / "posture_detector.py")]


def require_windows():
    if (sys.platform != "win32" or platform.machine().lower() not in ("amd64", "x86_64")
            or sys.version_info[:2] != (3, 11)):
        raise RuntimeError("Build using 64-bit Windows and Python 3.11.")


def collect_notices(app_dir):
    """Collect available installed-package notices; inventory is a build-env superset."""
    root = Path(app_dir) / "third-party-notices"
    root.mkdir(parents=True, exist_ok=True)
    inventory = ["Installed build-environment packages (may include packages not bundled).",
                 "Available wheel notice files are copied below; review before distribution.", ""]
    for dist in sorted(distributions(), key=lambda d: (d.metadata.get("Name") or "").lower()):
        name = dist.metadata.get("Name") or "unknown-package"
        inventory.append(f"{name}=={dist.version}")
        package = root / re.sub(r"[^A-Za-z0-9_.-]", "_", name)
        for entry in dist.files or ():
            parts = entry.parts
            if len(parts) < 2 or not parts[0].endswith(".dist-info") or ".." in parts:
                continue
            relative = parts[1:]
            if not (relative[0].lower() == "licenses" or
                    relative[-1].lower().startswith(("license", "copying", "notice", "copyright"))):
                continue
            source = Path(dist.locate_file(entry))
            if source.is_file():
                destination = package.joinpath(*relative)
                destination.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(source, destination)
    (root / "installed-packages.txt").write_text("\n".join(inventory) + "\n", encoding="utf-8")


def package_bundle(app_dir, output_dir):
    """Keep the entire one-directory distribution together; no source user data."""
    app_dir, output_dir = Path(app_dir), Path(output_dir)
    if not (app_dir / "PostureAI.exe").is_file() or not (app_dir / "_internal").is_dir():
        raise ValueError("Expected a complete PyInstaller one-directory build.")
    output_dir.mkdir(parents=True, exist_ok=True)
    target = output_dir / f"PostureAI-{__version__}-windows-x64.zip"
    temporary = target.with_suffix(".tmp")
    try:
        with ZipFile(temporary, "w", ZIP_DEFLATED, compresslevel=5) as archive:
            for path in sorted(app_dir.rglob("*")):
                if path.is_file():
                    archive.write(path, "PostureAI/" + path.relative_to(app_dir).as_posix())
        temporary.replace(target)
    finally:
        temporary.unlink(missing_ok=True)
    digest = hashlib.sha256()
    with target.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    checksum = output_dir / (target.name + ".sha256")
    checksum.write_text(f"{digest.hexdigest()}  {target.name}\n", encoding="ascii")
    return target, checksum


def main():
    parser = ArgumentParser(description=__doc__)
    parser.parse_args()
    try:
        require_windows()
        subprocess.run(build_command(ROOT, sys.executable), cwd=ROOT, check=True)
        app_dir = ROOT / "dist" / "PostureAI"
        output = ROOT / "release"
        output.mkdir(exist_ok=True)
        # Test the frozen binary, not the source interpreter; no webcam accessed.
        report = output / "desktop-smoke.json"
        report.unlink(missing_ok=True)
        subprocess.run([str(app_dir / "PostureAI.exe"), "--self-test-report", str(report)],
                       cwd=ROOT, check=True, timeout=180)
        result = json.loads(report.read_text(encoding="utf-8"))
        if result.get("status") != "ok" or result.get("version") != __version__ or not result.get("desktop_requested"):
            raise RuntimeError("Frozen desktop diagnostics did not pass.")
        if result.get("camera_used") is not False:
            raise RuntimeError("Unexpected camera-use flag in diagnostic report.")
        shutil.copy2(ROOT / "docs" / "WINDOWS_README.md", app_dir / "README.md")
        if (ROOT / "LICENSE").is_file():
            shutil.copy2(ROOT / "LICENSE", app_dir / "LICENSE")
        collect_notices(app_dir)
        target, checksum = package_bundle(app_dir, output)
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
        print(f"Windows build not completed: {exc}", file=sys.stderr)
        return 1
    print(f"Bundle: {target}\nSHA-256: {checksum}\nFrozen diagnostics: {report}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
