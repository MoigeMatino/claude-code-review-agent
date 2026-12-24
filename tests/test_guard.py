import pytest

from review_agent.guard import check_tool_call


@pytest.fixture
def root(tmp_path):
    (tmp_path / "app").mkdir()
    return tmp_path.resolve()


@pytest.mark.parametrize(
    "tool, args",
    [
        ("Read", {"file_path": "app/main.py"}),
        ("Grep", {"pattern": "password", "path": "app"}),
        ("Grep", {"pattern": "TODO"}),
        ("Glob", {"pattern": "**/*.py"}),
    ],
)
def test_allows_reading_inside_the_codebase(root, tool, args):
    assert check_tool_call(root, tool, args) is None


def test_allows_absolute_paths_inside_the_codebase(root):
    assert check_tool_call(root, "Read", {"file_path": str(root / "app" / "x.py")}) is None


@pytest.mark.parametrize("tool", ["Bash", "Write", "Edit", "WebFetch", "Task"])
def test_refuses_anything_but_reading(root, tool):
    assert "read-only" in check_tool_call(root, tool, {})


@pytest.mark.parametrize(
    "args",
    [
        {"file_path": "/etc/passwd"},
        {"file_path": "../outside.py"},
        {"file_path": "app/../../outside.py"},
    ],
)
def test_refuses_paths_outside_the_codebase(root, args):
    assert "outside" in check_tool_call(root, "Read", args)


def test_refuses_grep_outside_the_codebase(root):
    assert "outside" in check_tool_call(root, "Grep", {"pattern": "x", "path": "/home"})


@pytest.mark.parametrize("pattern", ["/etc/*", "../**/*.py", "~/.ssh/*"])
def test_refuses_globs_that_escape(root, pattern):
    assert check_tool_call(root, "Glob", {"pattern": pattern}) is not None


@pytest.mark.parametrize("name", [".env", ".env.production", "server.pem", "id_rsa", "tls.key"])
def test_never_reads_secrets(root, name):
    assert "secrets" in check_tool_call(root, "Read", {"file_path": f"app/{name}"})


def test_refuses_a_symlink_that_points_outside(root, tmp_path_factory):
    outside = tmp_path_factory.mktemp("elsewhere") / "secret.txt"
    outside.write_text("x")
    (root / "app" / "link.txt").symlink_to(outside)
    assert "outside" in check_tool_call(root, "Read", {"file_path": "app/link.txt"})
