from orvexa.worker import WorkspaceWorker


def test_fifo_restart(tmp_path):
    path = tmp_path / "catalog.sqlite"
    w = WorkspaceWorker(path)
    try:
        projects, sessions, selected = w.submit("seed").result(timeout=5)
        p = projects[0][0]
        a = selected
        b = w.submit("create_session", p, "Second").result(timeout=5)
        text = "  λ\n日本語  "
        first = w.submit("save_draft", p, a, text)
        second = w.submit("select", a)
        first.result(timeout=5)
        second.result(timeout=5)
    finally:
        w.close()
    w = WorkspaceWorker(path)
    try:
        projects, sessions, selected = w.submit("seed").result(timeout=5)
        assert len(projects) == 1
        assert selected == a
        assert {row[0]: row[3] for row in sessions} == {a: text, b: ""}
    finally:
        w.close()
