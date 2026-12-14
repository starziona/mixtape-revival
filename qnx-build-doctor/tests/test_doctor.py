import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from qnx_doctor.doctor import check_project  # noqa: E402


def codes(rep):
    return {f.code for f in rep.findings}


def test_missing_common_mk(tmp_path):
    assert "QNX001" in codes(check_project(tmp_path))


def test_missing_name_and_src(tmp_path):
    (tmp_path / "common.mk").write_text("SRCS = ghost.c\n")
    rep = check_project(tmp_path)
    assert {"QNX002", "QNX004"} <= codes(rep)
    assert rep.errors >= 2


def test_healthy_sample():
    sample = Path(__file__).resolve().parents[1] / "examples" / "sample-app"
    rep = check_project(sample)
    assert rep.errors == 0 and rep.warnings == 0
    assert rep.variants == {"aarch64"}
    assert {"socket", "m"} <= rep.libs


def test_hardcoded_host_path(tmp_path):
    (tmp_path / "common.mk").write_text(
        "NAME = x\nSRCS = main.c\nEXTRA_INCVPATH += /home/someone/qnx/include\n")
    (tmp_path / "main.c").write_text("int main(void){return 0;}\n")
    assert "QNX006" in codes(check_project(tmp_path))
