"""Static analysis of a QNX SDP 8.0 recursive-make project tree.

QNX projects built with the recursive make system (qconfig / recurse.mk)
fail in a handful of predictable ways before the compiler ever runs:
a missing or malformed common.mk, no USEFILE, no target variants,
libraries linked without the matching -l flag, sources listed in
SRCS that do not exist, and hardcoded host paths that break on a
teammate's machine. qnx-build-doctor scans the tree on the host
(Windows/macOS/Linux, no QNX target needed) and reports each problem
with the file, line, and a concrete fix.
"""
from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from pathlib import Path

KNOWN_VARIANTS = {"aarch64", "armv7", "x86_64", "x86"}
# QNX system libraries that exist on SDP 8.0 targets; linking anything
# else with -l is suspicious unless it is built by the project itself.
KNOWN_QNX_LIBS = {
    "c", "m", "socket", "pps", "screen", "EGL", "GLESv2", "asound",
    "io-pkt", "regex", "backtrace", "disputil", "img", "ph", "mtmalloc",
    "slog2", "traceprinter", "usbdi", "camapi", "btrfs", "fs-qnx6",
}
SOURCE_EXTS = {".c", ".cc", ".cpp", ".cxx", ".s", ".S"}


@dataclass
class Finding:
    severity: str  # "error" | "warning" | "info"
    code: str
    path: str
    line: int | None
    message: str
    fix: str


@dataclass
class Report:
    root: str
    findings: list[Finding] = field(default_factory=list)
    makefiles: int = 0
    variants: set[str] = field(default_factory=set)
    libs: set[str] = field(default_factory=set)

    @property
    def errors(self) -> int:
        return sum(1 for f in self.findings if f.severity == "error")

    @property
    def warnings(self) -> int:
        return sum(1 for f in self.findings if f.severity == "warning")


_VAR_RE = re.compile(r"^\s*([A-Za-z_][A-Za-z0-9_]*)\s*(\+?=|:=)\s*(.*)$")
_LIB_RE = re.compile(r"-l([A-Za-z0-9_.\-]+)")
_HOST_PATH_RE = re.compile(r"(?<![\w$])/(?:home|Users|root)/[^\s\"']+")


def _parse_make_vars(text: str) -> dict[str, list[tuple[int, str]]]:
    """Collect simple VAR = value / VAR += value assignments (line, value)."""
    out: dict[str, list[tuple[int, str]]] = {}
    logical: list[tuple[int, str]] = []
    buf, start = "", 1
    for i, raw in enumerate(text.splitlines(), 1):
        line = raw.split("#", 1)[0].rstrip()
        if buf:
            buf += " " + line.strip()
        else:
            buf, start = line, i
        if buf.endswith("\\"):
            buf = buf[:-1]
            continue
        logical.append((start, buf))
        buf = ""
    if buf:
        logical.append((start, buf))
    for lineno, line in logical:
        m = _VAR_RE.match(line)
        if m:
            out.setdefault(m.group(1), []).append((lineno, m.group(3).strip()))
    return out


def _words(values: list[tuple[int, str]]) -> list[str]:
    words: list[str] = []
    for _, v in values:
        words.extend(v.split())
    return words


def check_project(root: str | Path) -> Report:
    root = Path(root)
    rep = Report(root=str(root))
    if not root.is_dir():
        rep.findings.append(Finding("error", "QNX000", str(root), None,
                                    "project directory does not exist",
                                    "pass the path to your QNX project root"))
        return rep

    common = root / "common.mk"
    if not common.is_file():
        rep.findings.append(Finding(
            "error", "QNX001", "common.mk", None,
            "no common.mk at project root; recursive make has nothing to recurse into",
            "create common.mk with NAME, SRCS and `include $(QNX_TARGET)/usr/include/mk/standard.mk`"))
    makefiles = [p for p in root.rglob("*")
                 if p.name in ("common.mk", "Makefile") and p.is_file()
                 and ".git" not in p.parts]
    rep.makefiles = len(makefiles)

    # Target variant directories, e.g. aarch64/ or x86_64/o-g/
    for p in root.rglob("*"):
        if p.is_dir() and p.name in KNOWN_VARIANTS and ".git" not in p.parts:
            rep.variants.add(p.name)

    all_srcs: list[str] = []
    for mk in makefiles:
        rel = str(mk.relative_to(root))
        text = mk.read_text(encoding="utf-8", errors="replace")
        vars_ = _parse_make_vars(text)

        for lib in _LIB_RE.findall(text):
            rep.libs.add(lib)
        for lineno, line in enumerate(text.splitlines(), 1):
            for hit in _HOST_PATH_RE.findall(line):
                rep.findings.append(Finding(
                    "warning", "QNX006", rel, lineno,
                    f"hardcoded host path {hit!r} breaks the build on other machines",
                    "use $(QNX_HOST) / $(QNX_TARGET) or a project-relative path"))

        if mk.name == "common.mk":
            if "NAME" not in vars_:
                rep.findings.append(Finding(
                    "error", "QNX002", rel, None,
                    "common.mk sets no NAME; the output binary/library is unnamed",
                    "add `NAME = myapp` (or the library name without the lib prefix)"))
            if "USEFILE" not in vars_ and "$(NAME).use" not in text:
                rep.findings.append(Finding(
                    "warning", "QNX003", rel, None,
                    "no USEFILE; `use` on the target will show no usage text",
                    "add a .use file and `USEFILE = $(NAME).use`"))
            srcs = _words(vars_.get("SRCS", []))
            all_srcs.extend(srcs)
            for src in srcs:
                if "$" in src:
                    continue
                if not (mk.parent / src).is_file() and not list(root.rglob(Path(src).name)):
                    rep.findings.append(Finding(
                        "error", "QNX004", rel, None,
                        f"SRCS lists {src!r} but no such file exists in the tree",
                        "fix the path or remove it from SRCS"))
            for lib in _words(vars_.get("LIBS", [])):
                rep.libs.add(lib)
            extra = _words(vars_.get("EXTRA_LIBVPATH", []))
            if extra and not any("$" in e for e in extra):
                rep.findings.append(Finding(
                    "info", "QNX007", rel, None,
                    "EXTRA_LIBVPATH is fully hardcoded; consider $(QNX_TARGET)-relative paths",
                    "prefer $(QNX_TARGET)/$(CPUVARDIR)/lib style paths"))

    unknown_libs = sorted(l for l in rep.libs if l not in KNOWN_QNX_LIBS)
    for lib in unknown_libs:
        rep.findings.append(Finding(
            "warning", "QNX005", "common.mk", None,
            f"links -l{lib}, which is not a stock QNX SDP 8.0 library",
            f"make sure lib{lib} is built by this project or shipped for the target variant"))

    if not rep.variants:
        rep.findings.append(Finding(
            "warning", "QNX008", ".", None,
            "no target variant directory (aarch64/, x86_64/, ...) found",
            "create one per target, e.g. `mkdir -p aarch64` with a Makefile that "
            "includes ../common.mk, or build with `make CPULIST=aarch64`"))

    sources = [p for p in root.rglob("*") if p.suffix in SOURCE_EXTS
               and ".git" not in p.parts]
    if sources and not all_srcs:
        rep.findings.append(Finding(
            "warning", "QNX009", "common.mk", None,
            f"{len(sources)} source file(s) in tree but SRCS is empty; nothing will compile",
            "list sources explicitly in SRCS (recursive make does not glob)"))

    if not any((root / n).is_file() for n in ("LICENSE", "LICENSE.md", "LICENSE.txt", "COPYING")):
        rep.findings.append(Finding(
            "info", "QNX010", ".", None,
            "no LICENSE file at project root",
            "add one so the repository license is detectable"))

    rep.findings.sort(key=lambda f: ({"error": 0, "warning": 1, "info": 2}[f.severity],
                                     f.code, f.path))
    return rep


def format_report(rep: Report) -> str:
    lines = [f"qnx-build-doctor: {rep.root}",
             f"makefiles: {rep.makefiles}  variants: {', '.join(sorted(rep.variants)) or '-'}"
             f"  libs: {', '.join(sorted(rep.libs)) or '-'}", ""]
    if not rep.findings:
        lines.append("OK: no problems found.")
    for f in rep.findings:
        loc = f.path + (f":{f.line}" if f.line else "")
        lines.append(f"[{f.severity.upper()}] {f.code} {loc}: {f.message}")
        lines.append(f"    fix: {f.fix}")
    lines += ["", f"{rep.errors} error(s), {rep.warnings} warning(s), "
                  f"{len(rep.findings) - rep.errors - rep.warnings} info"]
    return "\n".join(lines)
