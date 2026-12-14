# qnx-build-doctor

Static health checks for QNX SDP 8.0 recursive-make projects — run on your
host (Linux/macOS/Windows), no QNX target or SDP install required.

Recursive-make projects fail in predictable ways before the compiler ever
runs: a missing `common.mk`, no `NAME`, no USEFILE, `SRCS` entries that do
not exist, libraries linked with `-l` that are not stock QNX libraries,
hardcoded host paths that break on a teammate's machine, and no target
variant directory. qnx-build-doctor scans the tree and reports each problem
with the file, line, and a concrete fix.

## Quick start

```sh
PYTHONPATH=src python3 -m qnx_doctor.cli path/to/your-qnx-project
PYTHONPATH=src python3 -m qnx_doctor.cli path/to/your-qnx-project --json
PYTHONPATH=src python3 -m qnx_doctor.cli path/to/your-qnx-project --strict
```

Exit code is non-zero when errors are found (or warnings too, with
`--strict`), so it drops straight into CI.

Try the bundled examples:

```sh
PYTHONPATH=src python3 -m qnx_doctor.cli examples/sample-app   # healthy: OK
PYTHONPATH=src python3 -m qnx_doctor.cli examples/broken-app   # seeded problems
```

## Checks

| Code | Severity | What it catches |
|------|----------|-----------------|
| QNX000 | error | project directory does not exist |
| QNX001 | error | no `common.mk` at project root |
| QNX002 | error | `common.mk` sets no `NAME` |
| QNX003 | warning | no USEFILE / `.use` usage text |
| QNX004 | error | `SRCS` lists a file that does not exist |
| QNX005 | warning | `-l<lib>` that is not a stock QNX SDP 8.0 library |
| QNX006 | warning | hardcoded host path (`/home/...`, `/Users/...`) |
| QNX007 | info | fully hardcoded `EXTRA_LIBVPATH` |
| QNX008 | warning | no target variant directory (`aarch64/`, `x86_64/`, ...) |
| QNX009 | warning | sources in tree but `SRCS` is empty |
| QNX010 | info | no LICENSE file at project root |

## QNX version, target, and toolchain

- **QNX version:** QNX SDP 8.0 project layout (recursive make:
  `common.mk` at the project root plus per-variant `Makefile`s).
- **Target:** host-side analysis of projects built for QNX 8.0 targets
  such as `aarch64` and `x86_64` (variant directories are detected and
  reported). The doctor itself runs on the development host
  (Linux/macOS/Windows), as host tools in this category are expected to.
- **Toolchain:** the projects it checks are built with the QNX SDP 8.0
  `qcc` toolchain via recursive make; qnx-build-doctor needs only
  Python 3.10+ (zero dependencies) and runs *before* `qcc` is invoked,
  catching the layout mistakes that otherwise surface as confusing
  recursive-make failures.
- **Where the QNX connection shows:** `examples/sample-app/` is a
  complete, healthy SDP 8.0 recursive-make project (`common.mk` with
  `NAME`, `SRCS`, `USEFILE`, stock `-lsocket -lm`, and an `aarch64/`
  variant Makefile) that passes with 0 errors; `examples/broken-app/`
  seeds the classic failures and the doctor reports each with a fix.
  The stock-library check (QNX005) validates `-l` flags against the
  QNX SDP 8.0 library set.

## Tests

```sh
python3 -m pytest tests/ -q
```

## License

MIT — see [LICENSE](LICENSE).
