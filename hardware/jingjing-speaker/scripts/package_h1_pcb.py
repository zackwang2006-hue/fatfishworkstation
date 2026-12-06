"""Package the H1 PCB draft, never a fabrication release (Python stdlib only).

Run only AFTER native H1 is saved/closed and synchronized into ecad/.
This script neither invokes EDA nor reads the live app project directory.
Default: python scripts/package_h1_pcb.py
Both the ZIP and Jingjing-PCB-H1-Draft-20261205.package-verification.json are exclusive-create outputs.
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import zipfile


ROOT = Path(__file__).resolve().parents[1]
PACKAGE_NAME = "Jingjing-PCB-H1-Draft-20261205.zip"
PREFIX = "jingjing-speaker/"
SKIP_DIRS = {"__pycache__", ".git", ".venv", "node_modules", "pdf-review"}
DENY_SUFFIXES = {
    ".zip", ".7z", ".rar", ".tar", ".gz", ".pyc", ".pyo",
    ".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp", ".tif",
    ".step", ".stp", ".stl", ".glb", ".gltf", ".obj", ".blend",
    ".exe", ".msi", ".dll", ".tmp", ".bak", ".lock",
}
TEXT = {".json", ".md", ".txt", ".yaml", ".yml", ".toml"}
SCRIPT = {".py", ".js", ".mjs", ".cjs", ".ps1", ".sh", ".md", ".txt"}
SOURCE_CODE = {".c", ".cc", ".cpp", ".h", ".hpp", ".py", ".yml"}


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def json_bytes(value: object) -> bytes:
    return (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def utc_now() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat()


def ensure_regular_path(path: Path) -> None:
    """Refuse symlinks/junctions, including parents, instead of following them."""
    path.relative_to(ROOT)
    for part in [path, *path.parents]:
        if part == ROOT.parent:
            break
        st = part.lstat()
        if part.is_symlink() or getattr(st, "st_file_attributes", 0) & getattr(
            stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400
        ):
            raise RuntimeError(f"Refuse linked/reparse path: {part}")
        if part == ROOT:
            break
    path.resolve().relative_to(ROOT)


def collect_files() -> tuple[dict[str, Path], list[dict[str, str]]]:
    """Only enumerate named trees; never traverse mechanical/, tools or H0."""
    selected: dict[str, Path] = {}
    excluded: list[dict[str, str]] = []

    def add(path: Path, archive_rel: str | None = None) -> None:
        ensure_regular_path(path)
        rel = path.relative_to(ROOT).as_posix()
        if path.suffix.lower() in DENY_SUFFIXES:
            excluded.append({"path": rel, "reason": "excluded artifact suffix"})
            return
        key = PREFIX + (archive_rel or rel)
        if key in selected and selected[key] != path:
            raise RuntimeError(f"Archive path collision: {key}")
        selected[key] = path

    def walk(rel: str, suffixes: set[str] | None, recursive: bool = True) -> None:
        base = ROOT / rel
        if not base.is_dir():
            raise FileNotFoundError(f"Required whitelist directory missing: {base}")
        ensure_regular_path(base)
        for current, directories, filenames in os.walk(base, followlinks=False):
            current_path = Path(current)
            keep = []
            for name in sorted(directories):
                child = current_path / name
                if name in SKIP_DIRS:
                    excluded.append({"path": child.relative_to(ROOT).as_posix(), "reason": "excluded directory"})
                else:
                    ensure_regular_path(child)
                    if recursive:
                        keep.append(name)
            directories[:] = keep
            for name in sorted(filenames):
                path = current_path / name
                if suffixes is None or path.suffix.lower() in suffixes or name.endswith("LICENSE"):
                    add(path)
                else:
                    excluded.append({"path": path.relative_to(ROOT).as_posix(), "reason": "not in extension whitelist"})

    # All native project file formats, with only archive/cache/render exclusions.
    walk("ecad/Jingjing-Speaker-H1", None)
    walk("exports", {".pdf"}, recursive=False)
    walk("requirements", TEXT)
    add(ROOT / "verification/H1-H2A-report.md")
    add(ROOT / "verification/H1-H2A-validation.json")
    walk("verification/h1", {".json", ".md"})
    walk("verification/cli", {".json"})
    walk("verification/cli_inputs", SCRIPT | {".json"})
    walk("scripts", SCRIPT | {".json"})
    # Source indexes, datasheets, electrical reference code and selected evidence.
    walk("sources", {".json", ".md"}, recursive=False)
    walk("sources/pdf", {".pdf"})
    walk("sources/extracted", {".txt", ".json", ".md"})
    walk("sources/h1-audio", TEXT | SOURCE_CODE | {".pdf"})
    walk("sources/h1-idc-mate", TEXT | {".pdf"})
    walk("sources/h1b-usb", TEXT | {".pdf"})
    # Preserve the repository README, whose historical H0 statements are not
    # the package's current entry point. The generated README below takes priority.
    add(ROOT / "README.md", "README.repository.md")

    required = [
        "ecad/Jingjing-Speaker-H1/Jingjing-Speaker-H1.eprj3",
        "verification/H1-H2A-report.md", "verification/h1/pdf-review.json",
        "requirements/h1-current-baseline.md", "requirements/h1-bom.json",
        "requirements/h1-power-interface.json", "requirements/h1-audio-design.json",
    ]
    for rel in required:
        if PREFIX + rel not in selected:
            raise FileNotFoundError(f"Required package input missing/excluded: {rel}")
    if not any(k.startswith(PREFIX + "exports/") and k.endswith(".pdf") for k in selected):
        raise RuntimeError("At least one exported schematic PDF is required")
    if not any(k.endswith(".epcb2") for k in selected):
        raise RuntimeError("Native PCB documents missing")
    if not any(k.endswith(".esch2") for k in selected):
        raise RuntimeError("Native schematic documents missing")
    return dict(sorted(selected.items())), excluded


def read_snapshot(path: Path) -> tuple[bytes, dict[str, object]]:
    ensure_regular_path(path)
    before = path.stat()
    data = path.read_bytes()
    after = path.stat()
    if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
        raise RuntimeError(f"Input changed while reading: {path}")
    return data, {
        "source_relative_path": path.relative_to(ROOT).as_posix(),
        "source_absolute_path": str(path),
        "bytes": len(data), "sha256": sha256(data),
        "mtime_ns": after.st_mtime_ns,
    }


README = """# 鲸鲸音箱 PCB H1 草案交付包 — 2026-12-05

**非生产包：PCB 尚未布线，不得据此直接投板或提交 SMT。**
现有 J1 C49261571 的真实定位孔与壳脚铜皮间距不足，是制造阻断；
H1B 替代件材料只是评估，不代表本包原生工程已经换料或通过制造检查。

请先读 `verification/H1-H2A-report.md`、`requirements/h1-current-baseline.md`
及 `ENGINEERING-NOTES.md`。`README.repository.md` 保留仓库历史说明，
其中旧 H0 状态不能当作本包当前状态；本包不含 H0 原生工程。

可编辑入口：`ecad/Jingjing-Speaker-H1/Jingjing-Speaker-H1.eprj3`。
整个同名目录必须一起解压保存，不能只复制工程索引。PDF 是审阅快照，
原生工程与读回/网表证据用于核查连接；它们均不等于生产放行。

`MANIFEST.sha256.json` 列出所有原始文件的打包时 SHA256、字节数、
源相对路径以及生成说明文件的 SHA256。该 manifest 不自包含自身哈希；
ZIP 旁的 `Jingjing-PCB-H1-Draft-20261205.package-verification.json` 记录 manifest/ZIP 哈希、每条目校验、
CRC、源文件前后复核及失败信息。完整性校验通过只说明包内容一致。

未收录：机械大模型/工具环境、H0 原生工程、其他压缩包、临时图片、
PDF 审阅渲染图片和缓存。来源许可、失败记录与历史要求保留供追溯。
"""

ENGINEERING_NOTES = """# 工程状态与下一步

本包为 2026-12-05 H1/H2A PCB 工程草案，fabrication_ready=false。
原理图连接与 PCB 导入/初步布局证据请阅读当前报告；PCB 未布线，
未完成最终电源热环路、连续参考地、RF/音频串扰控制及生产 DRC/CAM 审核。
文件导出、网络匹配、CRC 或 SHA 通过均不能替代这些门槛。

当前设计要求：USB-C 5 V 常电、CC 3 A-only 启动；单 Buck 3.3 V 加 FB1
供音频；功放默认两臂 150 kΩ。联网推理允许，端侧音频时钟/物理静音方案
见 current baseline 和冻结电气输入；功耗、语音延迟、AEC、噪声和 THD
属于设计估算/后续实测项目，本包不提供实物通过声明。

已知阻断：旧 J1 C49261571 的 NPTH/PTH 间距不满足制造要求，不得删孔或
豁免规则。替代 GCT C5291559 高度、原生脚号、槽孔制造适配和后壳凹口
仍须有记录的 H1B 改版。200 mm IDC 排线只是首样候选，真实宽度、折弯、
插合与外壳装配未放行；0.5 mm 测试点也尚未完成制造/可探测性审核。

下一步：完成 J1 封装、麦克风焊膏层和结构改版；核完整器件布局与线束包络；布线并复核
电源/音频/RF；完成原生 ERC/DRC、CAM、BOM/坐标一致性和制造审查。
H1 形象方向已获用户认可；具体工程结构仍待完成，本包未采购或投板。

打包器仅读取仓库内已同步的 H1 项目，不打开 EDA、不运行任何被收录脚本、
不读取用户正在运行的原生应用工程。操作者须在执行前保存、关闭并同步。
"""


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--max-archive-mib", type=float, default=50.0,
                        help="Maximum ZIP size in MiB (default50); exceeding it fails verification")
    args = parser.parse_args(argv)
    if not 0 < args.max_archive_mib < 1024:
        parser.error("--max-archive-mib must be greater than0 and below1024")
    out = ROOT / "deliverables"
    out.mkdir(exist_ok=True)
    ensure_regular_path(out)
    target = out / PACKAGE_NAME
    report_path = out / "Jingjing-PCB-H1-Draft-20261205.package-verification.json"
    if target.exists() or report_path.exists():
        raise FileExistsError("Refuse overwrite: ZIP or Jingjing-PCB-H1-Draft-20261205.package-verification.json already exists")

    selected, excluded = collect_files()
    contents: dict[str, bytes] = {}
    snapshots: list[dict[str, object]] = []
    for arc, path in selected.items():
        content, snapshot = read_snapshot(path)
        contents[arc] = content
        snapshot["archive_path"] = arc
        snapshots.append(snapshot)
    created = utc_now()
    contents[PREFIX + "README.md"] = README.encode("utf-8")
    contents[PREFIX + "ENGINEERING-NOTES.md"] = ENGINEERING_NOTES.encode("utf-8")
    entries = [{"path": name, "bytes": len(data), "sha256": sha256(data)}
               for name, data in sorted(contents.items())]
    manifest = {
        "schema_version": "1.0", "package": PACKAGE_NAME, "created_utc": created,
        "fabrication_ready": False, "pcb_routed": False,
        "manufacturing_blocker": "Existing J1 C49261571 NPTH/PTH clearance; no waiver",
        "manifest_self_hash": "Recorded externally in Jingjing-PCB-H1-Draft-20261205.package-verification.json",
        "files": entries, "original_file_hash_snapshot": snapshots,
        "excluded_within_whitelist_trees": excluded,
        "excluded_entire_trees": ["ecad/Jingjing-Speaker-H0", "mechanical", ".venv", "deliverables", "sources/previews"],
    }
    manifest_data = json_bytes(manifest)
    contents[PREFIX + "MANIFEST.sha256.json"] = manifest_data
    report: dict[str, object] = {
        "schema_version": "1.0", "package": PACKAGE_NAME, "created_utc": created,
        "status": "failed", "fabrication_ready": False, "pcb_routed": False,
        "verification_scope": "Archive integrity/source stability only; not electrical/DFM approval",
        "manifest_sha256": sha256(manifest_data),
        "original_file_hash_snapshot": snapshots,
        "included_archive_entries": len(contents),
        "uncompressed_bytes": sum(map(len, contents.values())),
    }
    try:
        with zipfile.ZipFile(target, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
            for name, data in sorted(contents.items()):
                archive.writestr(name, data)
        report["zip_bytes"] = target.stat().st_size
        report["zip_sha256"] = sha256(target.read_bytes())
        if target.stat().st_size > args.max_archive_mib * 1024 * 1024:
            raise RuntimeError(f"ZIP exceeds size ceiling {args.max_archive_mib}MiB")
        checks = []
        with zipfile.ZipFile(target, "r") as archive:
            names = archive.namelist()
            if len(names) != len(set(names)) or set(names) != set(contents):
                raise RuntimeError("ZIP entry set differs from manifest/source selection")
            bad = archive.testzip()
            if bad is not None:
                raise RuntimeError(f"ZIP CRC failed: {bad}")
            report["crc"] = "passed"
            for name, expected in sorted(contents.items()):
                data = archive.read(name)
                digest = sha256(data)
                if digest != sha256(expected) or len(data) != len(expected):
                    raise RuntimeError(f"ZIP file hash mismatch: {name}")
                checks.append({"path": name, "bytes": len(data), "sha256": digest, "status": "passed"})
        report["file_hash_checks"] = checks
        after, _ = collect_files()
        if set(after) != set(selected):
            raise RuntimeError("Source whitelist selection changed during packaging")
        for snapshot in snapshots:
            path = selected[str(snapshot["archive_path"])]
            _, current = read_snapshot(path)
            if current["sha256"] != snapshot["sha256"] or current["bytes"] != snapshot["bytes"]:
                raise RuntimeError(f"Source changed after packaging: {path}")
        report["source_files_stable_after_packaging"] = True
        report["status"] = "passed"
    except Exception as exc:
        report["error"] = f"{type(exc).__name__}: {exc}"
        report["failed_artifact_policy"] = "Preserved for investigation; never use as release"
        raise
    finally:
        report["finished_utc"] = utc_now()
        with report_path.open("x", encoding="utf-8", newline="\n") as output:
            output.write(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({k: report[k] for k in (
        "package", "status", "zip_bytes", "zip_sha256", "included_archive_entries", "fabrication_ready"
    )}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, RuntimeError, ValueError, zipfile.BadZipFile) as error:
        print(f"Packaging failed: {error}", file=sys.stderr)
        raise SystemExit(1)
