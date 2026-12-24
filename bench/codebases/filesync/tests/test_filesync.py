from filesync.archive import pack, restore
from filesync.cli import main
from filesync.sync import changed_files, sync


def make_tree(root):
    (root / "docs").mkdir(parents=True)
    (root / "notes.txt").write_text("hello")
    (root / "docs" / "plan.md").write_text("# plan")


def test_sync_copies_new_files_then_nothing(tmp_path):
    src, dest = tmp_path / "src", tmp_path / "dest"
    make_tree(src)
    assert len(sync(src, dest)) == 2
    assert (dest / "docs" / "plan.md").read_text() == "# plan"
    assert changed_files(src, dest) == []


def test_sync_picks_up_a_change(tmp_path):
    src, dest = tmp_path / "src", tmp_path / "dest"
    make_tree(src)
    sync(src, dest)
    (src / "notes.txt").write_text("hello again")
    assert [str(p) for p in sync(src, dest)] == ["notes.txt"]


def test_pack_and_restore_round_trip(tmp_path):
    src, out = tmp_path / "src", tmp_path / "out"
    make_tree(src)
    archive = tmp_path / "backup.tar.gz"
    assert pack(src, archive) == 2
    assert restore(archive, out) == 2
    assert (out / "notes.txt").read_text() == "hello"


def test_cli_sync(tmp_path, capsys):
    src = tmp_path / "src"
    make_tree(src)
    assert main(["sync", str(src), str(tmp_path / "dest")]) == 0
    assert "2 file(s) copied" in capsys.readouterr().out
