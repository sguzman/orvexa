"""Disposable GUI control regression; exercised by the installed executable."""
from gi.repository import Gtk, GLib
from pathlib import Path
import os
from orvexa.journal import Event

EXACT = "  Hola — λ\n日本語  "
MOCK_EXACT = "  Mock — λ\n日本語  "


def reader_text(w):
    b = w.reader.get_buffer()
    return b.get_text(b.get_start_iter(), b.get_end_iter(), True)


def exercise(w, phase, done):
    def text():
        b = w.composer.get_buffer()
        return b.get_text(b.get_start_iter(), b.get_end_iter(), True)

    def respond(key, value, accept=True):
        w.controls[key].emit("clicked")
        assert w.dialog is not None
        w.dialog_entry.set_text(value)
        w.dialog.response(Gtk.ResponseType.OK if accept else Gtk.ResponseType.CANCEL)

    if phase == "read":
        assert list(w.projects.values()) == ["My project", "Renamed project"]
        assert len(w.sessions) == 2
        assert w.sessions[w.current][2] == "Renamed conversation"
        assert text() == EXACT
        session = w.current
        def verify(messages):
            assert len(messages) == 2
            assert messages[0].text == EXACT
            assert messages[1].text == MOCK_EXACT
            assert not w.failed
            def restored(turns):
                assert len(turns) == 1
                assert turns[0].authored == messages[1].id
                assert turns[0].state == "completed"
                assert turns[0].text == "[mock] " + MOCK_EXACT
                assert "ACP mock · completed\n" + turns[0].text in reader_text(w)
                print("Separate process restored workspace, draft and completed ACP response", flush=True)
                done()
            w.request("list_turns", w.sessions[session][1], session, callback=restored)
        w.request("history", w.sessions[session][1], session, callback=verify)
        return

    first = w.current
    respond("new_project", "Cancelled", False)
    assert len(w.projects) == 1
    respond("new_project", " ", True)
    assert len(w.projects) == 1
    respond("new_project", "Second project")

    def project_created(_):
        assert len(w.projects) == 2
        p = next(k for k, v in w.projects.items() if v == "Second project")
        w.ready_callback = project_renamed
        respond(("rename_project", p), "Renamed project")

    def project_renamed(_):
        p = next(k for k, v in w.projects.items() if v == "Renamed project")
        w.ready_callback = session_created
        respond(("new_session", p), "Second conversation")

    def session_created(_):
        assert w.current != first
        assert text() == ""
        w.composer.get_buffer().set_text(EXACT)
        w.ready_callback = session_renamed
        respond(("rename_session", w.current), "Renamed conversation")

    def session_renamed(_):
        w.ready_callback = None
        second = w.current
        assert w.sessions[second][2] == "Renamed conversation"
        assert text() == EXACT
        w.controls[("select", first)].emit("clicked")
        assert text() == ""
        w.controls[("select", second)].emit("clicked")
        assert text() == EXACT

        def verified(snapshot):
            assert snapshot[2] == second
            assert not w.failed
            print("Native dialog create/rename/cancel/validation and selection passed", flush=True)
            w.ready_callback = authored
            assert w.submit_button.get_sensitive()
            w.submit_button.emit("clicked")

        def authored(_):
            w.ready_callback = None
            assert w.current == second
            assert text() == ""
            assert not w.submit_button.get_sensitive()
            w.controls[("select", first)].emit("clicked")
            w.controls[("select", second)].emit("clicked")

            def history_checked(messages):
                assert len(messages) == 1
                assert messages[0].text == EXACT
                b = w.reader.get_buffer()
                assert b.get_text(b.get_start_iter(), b.get_end_iter(), True) == "You\n" + EXACT
                print("Native local authoring, draft clearing and rapid-switch transcript passed", flush=True)
                check_search_export()

            def check_search_export():
                def reader_text():
                    b = w.reader.get_buffer()
                    return b.get_text(b.get_start_iter(), b.get_end_iter(), True)

                def wait_for(expected, callback):
                    # SearchEntry debounces its signal; wait for actual rendered results.
                    attempts = 0
                    def poll():
                        nonlocal attempts
                        attempts += 1
                        if w.search_status.get_text() == expected:
                            callback()
                            return False
                        if attempts >= 100:
                            raise AssertionError("search did not reach " + expected)
                        return True
                    GLib.timeout_add(30, poll)

                def no_match():
                    assert reader_text() == "No matching messages."
                    w.search_entry.set_text("日本語")
                    wait_for("1 matching messages", matched)

                def matched():
                    assert reader_text() == "You\n" + EXACT
                    w.search_entry.set_text("")
                    p = w.sessions[second][1]
                    path = Path(os.environ["ORVEXA_TEST_ROOT"]) / "export.jsonl"

                    def exported(ok):
                        assert ok
                        original = path.read_bytes()
                        events = [Event.model_validate_json(line) for line in original.splitlines()]
                        assert len(events) == 1
                        assert events[0].text == EXACT
                        assert str(events[0].conversation) == second
                        assert path.stat().st_mode & 0o077 == 0

                        def refused(ok):
                            assert not ok
                            assert path.read_bytes() == original
                            print("Native search, private JSONL file export and overwrite refusal passed", flush=True)
                            check_mock(w, done)

                        w.export_to_path(p, second, str(path), callback=refused)

                    w.export_to_path(p, second, str(path), callback=exported)

                w.search_entry.set_text("nonexistent")
                wait_for("0 matching messages", no_match)

            w.request("history", w.sessions[second][1], second, callback=history_checked)

        w.request("snapshot", callback=verified)

    w.ready_callback = project_created


def check_mock(w, done):
    session = w.current
    project = w.sessions[session][1]
    w.composer.get_buffer().set_text(MOCK_EXACT)
    assert w.mock_button.get_sensitive()
    w.mock_button.emit("clicked")
    assert w.mutating
    assert not w.mock_button.get_sensitive()
    attempts = 0

    def poll():
        nonlocal attempts
        attempts += 1
        if not w.mutating and "ACP mock · completed\n[mock] " + MOCK_EXACT in reader_text(w):
            assert not w.cancel_button.get_sensitive()
            assert w.composer.get_sensitive()
            assert w.sessions[session][3] == ""
            def verify(turns):
                assert len(turns) == 1
                assert turns[0].state == "completed"
                assert turns[0].text == "[mock] " + MOCK_EXACT
                assert not w.failed
                w.composer.get_buffer().set_text(EXACT)
                w.flush()
                print("Native Run mock control, durable Unicode response and composer restoration passed", flush=True)
                done()
            w.request("list_turns", project, session, callback=verify)
            return False
        if attempts >= 200:
            raise AssertionError("native mock did not complete")
        return True

    GLib.timeout_add(30, poll)
