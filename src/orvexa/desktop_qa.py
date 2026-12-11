"""Disposable GUI control regression; exercised by the installed executable."""
from gi.repository import Gtk, GLib

EXACT = "  Hola — λ\n日本語  "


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
            assert len(messages) == 1
            assert messages[0].text == EXACT
            assert not w.failed
            print("Separate process restored project, conversation, selection, Unicode draft and transcript", flush=True)
            done()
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
                w.composer.get_buffer().set_text(EXACT)
                w.flush()
                print("Native local authoring, draft clearing and rapid-switch transcript passed", flush=True)
                done()

            w.request("history", w.sessions[second][1], second, callback=history_checked)

        w.request("snapshot", callback=verified)

    w.ready_callback = project_created
