import hashlib
import shutil
import zipfile
from pathlib import Path

import pytest

from tools.build_pack import PackError, build_pack, main, pack_files
from tools.pack_index import render_index

REPO = Path(__file__).resolve().parents[2]
TWO = ["clinic-book-hinglish-01", "clinic-bargein-hinglish-01"]


def make_tree(tmp_path: Path) -> Path:
    root = tmp_path / "pack tree"
    (root / "scenarios" / "hinglish").mkdir(parents=True)
    (root / "seeds").mkdir()
    for sid in TWO:
        shutil.copy(
            REPO / "scenarios" / "hinglish" / f"{sid}.yaml",
            root / "scenarios" / "hinglish" / f"{sid}.yaml",
        )
    shutil.copy(REPO / "seeds" / "clinic_basic.yaml", root / "seeds" / "clinic_basic.yaml")
    shutil.copy(REPO / "LICENSE", root / "LICENSE")
    (root / "scenarios" / "README.md").write_bytes(render_index(root).encode("utf-8"))
    return root


def test_pack_index_in_sync():
    committed = (REPO / "scenarios" / "README.md").read_bytes().decode("utf-8")
    assert render_index(REPO) == committed.replace("\r\n", "\n")


def test_index_lists_every_scenario(tmp_path):
    index = render_index(make_tree(tmp_path))
    for sid in TWO:
        assert index.count(sid) == 1
    assert "2 synthetic" in index
    assert "seeds/clinic_basic.yaml" in index
    assert str(tmp_path) not in index


def test_pack_contains_only_text(tmp_path):
    root = make_tree(tmp_path)
    zpath = build_pack(root, "0.1.0", tmp_path / "out dir")
    top = "parakh-scenarios-0.1.0/"
    with zipfile.ZipFile(zpath) as z:
        names = z.namelist()
    expected = {top}
    expected |= {top + f"scenarios/hinglish/{sid}.yaml" for sid in TWO}
    expected |= {top + "scenarios/README.md", top + "seeds/clinic_basic.yaml", top + "LICENSE"}
    assert sorted(names) == sorted(expected)
    assert not any(str(tmp_path) in n for n in names)


def test_pack_refuses_audio(tmp_path, capsys):
    root = make_tree(tmp_path)
    (root / "scenarios" / "hinglish" / "x.wav").write_bytes(b"RIFF")
    with pytest.raises(PackError):
        pack_files(root)
    out = tmp_path / "out"
    assert main(["--version", "0.1.0", "--out", str(out), "--root", str(root)]) == 2
    assert "x.wav" in capsys.readouterr().err


def test_pack_is_deterministic(tmp_path):
    root = make_tree(tmp_path)
    a = build_pack(root, "0.1.0", tmp_path / "a")
    b = build_pack(root, "0.1.0", tmp_path / "b")
    assert a.read_bytes() == b.read_bytes()


@pytest.mark.parametrize("version", ["v0.1", "0.1", "1.2.3.4", "", "0.1.0\n"])
def test_pack_rejects_bad_version(tmp_path, version):
    root = make_tree(tmp_path)
    args = ["--version", version, "--out", str(tmp_path / "o"), "--root", str(root)]
    assert main(args) == 2


def test_pack_exits_2_when_index_out_of_sync(tmp_path):
    root = make_tree(tmp_path)
    (root / "scenarios" / "README.md").write_text("stale\n", encoding="utf-8")
    args = ["--version", "0.1.0", "--out", str(tmp_path / "o"), "--root", str(root)]
    assert main(args) == 2


def test_main_prints_wrote_line(tmp_path, capsys):
    root = make_tree(tmp_path)
    args = ["--version", "0.1.0", "--out", str(tmp_path / "o"), "--root", str(root)]
    assert main(args) == 0
    line = capsys.readouterr().out.strip()
    zpath = tmp_path / "o" / "parakh-scenarios-0.1.0.zip"
    assert line == f"wrote {zpath} sha256 {hashlib.sha256(zpath.read_bytes()).hexdigest()}"


def test_pack_from_repo_has_26_scenarios(tmp_path):
    zpath = build_pack(REPO, "0.1.0", tmp_path)
    with zipfile.ZipFile(zpath) as z:
        yamls = [n for n in z.namelist() if "/scenarios/" in n and n.endswith(".yaml")]
    assert len(yamls) == 26


def test_pack_bytes_do_not_depend_on_line_endings(tmp_path):
    root = make_tree(tmp_path)
    files = [root / rel for rel in pack_files(root)]
    lf = {f: f.read_bytes().replace(b"\r\n", b"\n") for f in files}
    for f, data in lf.items():
        f.write_bytes(data)
    a = build_pack(root, "0.1.0", tmp_path / "lf").read_bytes()
    for f, data in lf.items():
        f.write_bytes(data.replace(b"\n", b"\r\n"))
    assert build_pack(root, "0.1.0", tmp_path / "crlf").read_bytes() == a


def test_pack_exits_2_when_out_is_a_file(tmp_path, capsys):
    root = make_tree(tmp_path)
    out = tmp_path / "a file"
    out.write_text("x", encoding="utf-8")
    args = ["--version", "0.1.0", "--out", str(out), "--root", str(root)]
    assert main(args) == 2
    assert "cannot write the pack" in capsys.readouterr().err
