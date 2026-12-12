"""Native workspace backed by a single asynchronous catalog worker."""
import asyncio
import os
import threading
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import GLib, Gtk, Gio, Pango
from orvexa.worker import WorkspaceWorker
from orvexa.acp_adapter import run_mock


class Workspace:
    def __init__(self, app, worker, ready_callback=None):
        self.worker = worker
        self.ready_callback = ready_callback
        self.current = None
        self.agent_thread = None
        self.agent_loop = None
        self.agent_task = None
        self.agent_cancel = threading.Event()
        self.agent_refresh = None
        self.history_generation = 0
        self.sessions = {}
        self.loading = False
        self.mutating = False
        self.pending = None
        self.revision = 0
        self.failed = False
        self.writes = []
        self.dialog = None
        self.dialog_entry = None
        self.window = Gtk.ApplicationWindow(application=app, title="Orvexa")
        self.window.set_default_size(1220, 740)
        header = Gtk.HeaderBar()
        self.window.set_titlebar(header)
        toggle = Gtk.Button(label="Projects")
        header.pack_start(toggle)
        self.split = Gtk.Paned(orientation=Gtk.Orientation.HORIZONTAL)
        self.split.set_position(250)
        self.window.set_child(self.split)
        self.rail = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self.rail.set_size_request(200, -1)
        self.rail_scroll = Gtk.ScrolledWindow(child=self.rail, hscrollbar_policy=Gtk.PolicyType.NEVER)
        self.split.set_start_child(self.rail_scroll)
        toggle.connect("clicked", lambda _: self.rail_scroll.set_visible(not self.rail_scroll.get_visible()))
        center = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        for edge in ("top", "bottom", "start", "end"):
            getattr(center, "set_margin_" + edge)(16)
            getattr(self.rail, "set_margin_" + edge)(8)
        self.split.set_end_child(center)
        self.title = Gtk.Label(label="Loading workspace…", xalign=0)
        self.title.add_css_class("title-2")
        self.title.set_ellipsize(Pango.EllipsizeMode.END)
        center.append(self.title)
        center.append(Gtk.Label(label="Local workspace · No provider connected", xalign=0))
        tools = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.search_entry = Gtk.SearchEntry(hexpand=True)
        self.search_entry.set_placeholder_text("Search authored / legacy messages")
        self.search_entry.connect("search-changed", lambda _: self.load_history())
        tools.append(self.search_entry)
        self.export_button = Gtk.Button(label="Export messages JSONL", sensitive=False)
        self.export_button.connect("clicked", self.export_history)
        tools.append(self.export_button)
        self.search_status = Gtk.Label(xalign=0)
        center.append(tools)
        center.append(self.search_status)
        self.reader = Gtk.TextView(editable=False, cursor_visible=False, wrap_mode=Gtk.WrapMode.WORD_CHAR)
        self.reader.get_buffer().set_text("Loading conversation history…")
        self.reader.set_left_margin(14)
        self.reader.set_right_margin(14)
        self.reader.set_top_margin(14)
        self.reader.set_bottom_margin(14)
        center.append(Gtk.ScrolledWindow(vexpand=True, child=self.reader, has_frame=True))
        self.composer = Gtk.TextView(wrap_mode=Gtk.WrapMode.WORD_CHAR, sensitive=False)
        self.composer.set_left_margin(12)
        self.composer.set_right_margin(12)
        self.composer.set_top_margin(10)
        self.composer.set_bottom_margin(10)
        center.append(Gtk.ScrolledWindow(min_content_height=110, child=self.composer, has_frame=True))
        actions = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.status = Gtk.Label(label="Opening local catalog…", hexpand=True, xalign=0)
        actions.append(self.status)
        self.submit_button = Gtk.Button(label="Add locally", sensitive=False)
        self.submit_button.set_tooltip_text("Save message to local history; no provider request")
        self.submit_button.connect("clicked", self.submit_local)
        actions.append(self.submit_button)
        self.mock_button = Gtk.Button(label="Run mock", sensitive=False)
        self.mock_button.set_tooltip_text("Commit draft and run the built-in local echo agent; no provider")
        self.mock_button.connect("clicked", lambda _: self.submit_local(None, run_agent=True))
        actions.append(self.mock_button)
        self.cancel_button = Gtk.Button(label="Cancel", sensitive=False)
        self.cancel_button.connect("clicked", lambda _: self.cancel_agent())
        actions.append(self.cancel_button)
        center.append(actions)
        self.composer.get_buffer().connect("changed", self.changed)
        self.request("seed", callback=self.restore)

    def request(self, operation, *args, callback=None):
        future = self.worker.submit(operation, *args)
        if operation in ("save_draft", "select", "create_project", "create_session", "rename_project", "rename_session", "submit_draft"):
            self.writes = [f for f in self.writes if not f.done() or f.exception() is not None]
            self.writes.append(future)

        def complete():
            try:
                value = future.result()
                if callback is not None:
                    callback(value)
            except Exception as exc:
                self.failed = True
                self.status.set_text("Storage error: " + type(exc).__name__)
                self.update_submit()
            return False

        future.add_done_callback(lambda _: GLib.idle_add(complete))
        return future

    def restore(self, snapshot):
        projects, sessions, selected = snapshot
        self.projects = dict(projects)
        self.sessions = {row[0]: list(row) for row in sessions}
        self.controls = {}
        child = self.rail.get_first_child()
        while child is not None:
            next_child = child.get_next_sibling()
            self.rail.remove(child)
            child = next_child
        new_project = Gtk.Button(label="+ Project")
        new_project.connect("clicked", lambda _: self.ask_name("New project", "", self.create_project))
        new_project.set_tooltip_text("Create a project")
        self.rail.append(new_project)
        self.controls["new_project"] = new_project
        for project, name in projects:
            heading = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
            label = Gtk.Label(label=name, xalign=0, hexpand=True)
            label.set_ellipsize(Pango.EllipsizeMode.END)
            label.set_tooltip_text(name)
            label.add_css_class("heading")
            heading.set_margin_top(12)
            heading.append(label)
            rename = Gtk.Button(icon_name="document-edit-symbolic")
            rename.connect("clicked", lambda _, p=project, n=name: self.ask_name("Rename project", n, lambda value: self.mutate("rename_project", p, value)))
            rename.set_tooltip_text("Rename project")
            rename.add_css_class("flat")
            heading.append(rename)
            self.controls[("rename_project", project)] = rename
            self.rail.append(heading)
            add = Gtk.Button(label="+ Conversation")
            add.connect("clicked", lambda _, p=project: self.ask_name("New conversation", "", lambda value: self.mutate("create_session", p, value)))
            add.add_css_class("flat")
            self.rail.append(add)
            self.controls[("new_session", project)] = add
            for session, owner, title, draft in sessions:
                if owner == project:
                    button = Gtk.Button(label=title)
                    button.add_css_class("flat")
                    button.set_tooltip_text(title)
                    button.get_child().set_ellipsize(Pango.EllipsizeMode.END)
                    button.get_child().set_xalign(0)
                    button.connect("clicked", lambda _, key=session: self.select(key))
                    line = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
                    button.set_hexpand(True)
                    line.append(button)
                    rename = Gtk.Button(icon_name="document-edit-symbolic")
                    rename.connect("clicked", lambda _, p=project, k=session, n=title: self.ask_name("Rename conversation", n, lambda value: self.mutate("rename_session", p, k, value)))
                    rename.set_tooltip_text("Rename conversation")
                    rename.add_css_class("flat")
                    line.append(rename)
                    self.controls[("rename_session", session)] = rename
                    self.controls[("select", session)] = button
                    self.rail.append(line)
        self.show_session(selected)
        if not self.failed:
            self.status.set_text("Saved locally")
        if self.ready_callback is not None:
            self.ready_callback(self)

    def ask_name(self, title, initial, callback):
        if self.mutating:
            return
        dialog = Gtk.Dialog(title=title, transient_for=self.window, modal=True)
        dialog.add_button("Cancel", Gtk.ResponseType.CANCEL)
        dialog.add_button("Save", Gtk.ResponseType.OK)
        entry = Gtk.Entry(text=initial, activates_default=True)
        self.dialog, self.dialog_entry = dialog, entry
        dialog.get_content_area().append(entry)
        dialog.set_default_response(Gtk.ResponseType.OK)

        def response(_dialog, code):
            value = entry.get_text()
            self.dialog, self.dialog_entry = None, None
            dialog.destroy()
            if code == Gtk.ResponseType.OK:
                if not value.strip():
                    self.status.set_text("Name must not be empty")
                else:
                    callback(value)

        dialog.connect("response", response)
        dialog.present()
        entry.grab_focus()

    def create_project(self, name):
        self.mutate("create_project", name)

    def mutate(self, operation, *args):
        if self.mutating:
            return
        self.flush()
        self.mutating = True
        self.rail.set_sensitive(False)
        self.composer.set_sensitive(False)
        self.update_submit()
        self.status.set_text("Saving workspace…")

        def finished(snapshot):
            self.mutating = False
            self.rail.set_sensitive(True)
            self.restore(snapshot)

        def complete(_):
            self.request("snapshot", callback=finished)

        future = self.request(operation, *args, callback=complete)

        def recover():
            if future.exception() is not None:
                self.mutating = False
                self.rail.set_sensitive(True)
                self.composer.set_sensitive(self.current is not None)
            return False

        future.add_done_callback(lambda _: GLib.idle_add(recover))

    def show_session(self, session):
        self.loading = True
        self.current = session
        self.search_entry.set_text("")
        self.export_button.set_sensitive(session is not None)
        for key, button in self.controls.items():
            if isinstance(key, tuple) and key[0] == "select":
                if key[1] == session:
                    button.remove_css_class("flat")
                    button.add_css_class("suggested-action")
                else:
                    button.remove_css_class("suggested-action")
                    button.add_css_class("flat")
        row = self.sessions.get(session)
        self.title.set_text(row[2] if row else "No conversation")
        self.composer.get_buffer().set_text(row[3] if row else "")
        self.composer.set_sensitive(row is not None)
        self.loading = False
        self.update_submit()
        self.load_history()

    def load_history(self):
        self.history_generation += 1
        generation = self.history_generation
        session = self.current
        row = self.sessions.get(session)
        self.reader.get_buffer().set_text("Loading conversation history…" if row else "No conversation selected.")
        query = self.search_entry.get_text()
        self.search_status.set_text("")
        if row is None:
            return

        def received(result):
            if generation != self.history_generation or self.current != session:
                return
            messages, turns = result
            self.render_history(messages, turns)
            if query.strip():
                self.search_status.set_text(f"{len(messages)} matching messages")

        self.request("transcript", row[1], session, query, callback=received)

    def export_history(self, _button):
        session = self.current
        row = self.sessions.get(session)
        if row is None:
            return
        project = row[1]
        chooser = Gtk.FileChooserNative(title="Export conversation history", transient_for=self.window,
                                       action=Gtk.FileChooserAction.SAVE,
                                       accept_label="Export", cancel_label="Cancel")
        chooser.set_current_name(session + ".jsonl")

        def response(dialog, code):
            file = dialog.get_file() if code == Gtk.ResponseType.ACCEPT else None
            dialog.destroy()
            if file is None:
                return
            path = file.get_path()
            if path is None:
                self.search_status.set_text("Choose a local file.")
                return

            self.export_to_path(project, session, path)

        chooser.connect("response", response)
        chooser.show()

    def export_to_path(self, project, session, path, callback=None):
        """Write a user-selected destination exclusively; report only after close."""
        def finished(ok, message):
            self.search_status.set_text(message)
            if callback is not None:
                callback(ok)

        def received(data):
            target = Gio.File.new_for_path(path)
            payload = data.encode("utf-8")

            def opened(source, result):
                try:
                    stream = source.create_finish(result)
                except GLib.Error:
                    finished(False, "Export failed: destination must be a new file.")
                    return

                def written(out, write_result):
                    try:
                        ok, count = out.write_all_finish(write_result)
                        if not ok or count != len(payload):
                            raise OSError("short export")
                    except (GLib.Error, OSError):
                        def failed_close(s, close_result):
                            try:
                                s.close_finish(close_result)
                            except GLib.Error:
                                pass
                            finished(False, "Export failed; destination may contain partial data.")
                        out.close_async(GLib.PRIORITY_DEFAULT, None, failed_close)
                        return

                    def closed(s, close_result):
                        try:
                            s.close_finish(close_result)
                        except GLib.Error:
                            finished(False, "Export close failed.")
                            return
                        finished(True, "Conversation exported.")

                    out.close_async(GLib.PRIORITY_DEFAULT, None, closed)

                stream.write_all_async(payload, GLib.PRIORITY_DEFAULT, None, written)

            target.create_async(Gio.FileCreateFlags.PRIVATE, GLib.PRIORITY_DEFAULT, None, opened)

        self.request("export_history", project, session, callback=received)

    def render_history(self, messages, turns=()):
        buffer = self.reader.get_buffer()
        if not messages:
            buffer.set_text("No matching messages." if self.search_entry.get_text().strip() else "No messages yet.")
            return
        parts = []
        for message in messages:
            label = "You" if message.role == "user" else ("Local mock" if message.local_mock else "Assistant")
            parts.append(label + "\n" + message.text)
            for turn in turns:
                if turn.authored == message.id:
                    parts.append(f"ACP mock · {turn.state}\n{turn.text}")
        buffer.set_text("\n\n".join(parts))

    def changed(self, buffer):
        if self.loading or self.current is None:
            return
        row = self.sessions[self.current]
        row[3] = buffer.get_text(buffer.get_start_iter(), buffer.get_end_iter(), True)
        self.revision += 1
        self.status.set_text("Unsaved draft")
        self.update_submit()
        if self.pending is not None:
            GLib.source_remove(self.pending)
        self.pending = GLib.timeout_add(250, self.flush)

    def update_submit(self):
        row = self.sessions.get(self.current)
        enabled = bool(row and row[3].strip() and not self.mutating and not self.failed)
        self.submit_button.set_sensitive(enabled)
        self.mock_button.set_sensitive(enabled and len(row[3].encode("utf-8")) <= 256 * 1024)

    def submit_local(self, _button, run_agent=False):
        if self.mutating or self.failed or self.current is None:
            return
        session, project, _, draft = self.sessions[self.current]
        if not draft.strip() or (run_agent and len(draft.encode("utf-8")) > 256 * 1024):
            return
        self.flush()
        self.revision += 1
        self.mutating = True
        self.rail.set_sensitive(False)
        self.composer.set_sensitive(False)
        self.update_submit()
        self.status.set_text("Adding local message…")
        identity = str(uuid4())

        def restored(snapshot):
            self.mutating = False
            self.rail.set_sensitive(True)
            self.restore(snapshot)
            if run_agent:
                self.start_agent(project, session, identity)

        def accepted(_messages):
            self.request("snapshot", callback=restored)

        future = self.request("submit_draft", project, session, identity, draft, callback=accepted)

        def recover():
            if future.exception() is not None:
                self.mutating = False
                self.rail.set_sensitive(True)
                self.composer.set_sensitive(True)
                self.update_submit()
                self.status.set_text("Local submission unresolved — restart to recover")
            return False

        future.add_done_callback(lambda _: GLib.idle_add(recover))

    def start_agent(self, project, session, identity):
        self.mutating = True
        self.rail.set_sensitive(False)
        self.composer.set_sensitive(False)
        self.update_submit()
        self.cancel_button.set_sensitive(True)
        self.agent_cancel.clear()
        self.status.set_text("Running local mock…")

        def refresh():
            if self.current == session:
                self.load_history()
            return True

        def finished(outcome):
            if self.agent_refresh is not None:
                GLib.source_remove(self.agent_refresh)
                self.agent_refresh = None
            self.cancel_button.set_sensitive(False)
            self.mutating = False
            self.rail.set_sensitive(True)
            self.composer.set_sensitive(True)
            self.update_submit()
            self.load_history()
            self.status.set_text("Local mock: " + outcome)
            return False

        def run():
            async def execute():
                self.agent_loop = asyncio.get_running_loop()
                self.agent_task = asyncio.create_task(run_mock(self.worker, project, session, identity))
                if self.agent_cancel.is_set():
                    self.agent_task.cancel()
                try:
                    view = await self.agent_task
                    return view.state
                except asyncio.CancelledError:
                    return "cancel requested; see durable history"
                finally:
                    self.agent_task = None
                    self.agent_loop = None
            try:
                outcome = asyncio.run(execute())
            except Exception as exc:
                outcome = "error (" + type(exc).__name__ + ")"
            GLib.idle_add(finished, outcome)

        self.agent_refresh = GLib.timeout_add(250, refresh)
        self.agent_thread = threading.Thread(target=run, name="orvexa-mock")
        self.agent_thread.start()

    def cancel_agent(self):
        self.agent_cancel.set()
        loop, task = self.agent_loop, self.agent_task
        if loop is not None and task is not None:
            try:
                loop.call_soon_threadsafe(task.cancel)
            except RuntimeError:
                pass
        self.cancel_button.set_sensitive(False)

    def stop_agent(self):
        if self.agent_thread is not None:
            self.cancel_agent()
            self.agent_thread.join()

    def flush(self):
        if self.pending is not None:
            GLib.source_remove(self.pending)
            self.pending = None
        if self.current is None:
            return False
        session, project, _, draft = self.sessions[self.current]
        rev = self.revision
        self.status.set_text("Saving…")

        def saved(_):
            if rev == self.revision and not self.failed:
                self.status.set_text("Saved locally")

        self.request("save_draft", project, session, draft, callback=saved)
        return False

    def select(self, session):
        if self.mutating:
            return
        self.flush()
        self.revision += 1
        rev = self.revision
        self.show_session(session)

        def selected(_):
            if self.revision == rev and not self.failed:
                self.status.set_text("Saved locally")

        self.request("select", session, callback=selected)


def main():
    smoke = "--smoke" in sys.argv[1:]
    phase = next((arg.split("=", 1)[1] for arg in sys.argv[1:] if arg.startswith("--test-restart=")), None)
    if phase not in (None, "write", "read") or (phase and not os.environ.get("ORVEXA_TEST_ROOT")):
        raise SystemExit("restart test requires write/read and isolated ORVEXA_TEST_ROOT")
    narrow = "--narrow" in sys.argv[1:]
    disposable = TemporaryDirectory(prefix="orvexa-smoke-") if smoke else None
    root = Path(os.environ["ORVEXA_TEST_ROOT"]) if phase else (Path(disposable.name) if disposable else Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share")) / "orvexa")
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    if root.is_symlink() or root.stat().st_uid != os.getuid() or root.stat().st_mode & 0o077:
        raise SystemExit("Orvexa catalog directory must be private and owned by current user")
    path = root / "catalog.sqlite"
    if path.is_symlink() or (path.exists() and (path.stat().st_uid != os.getuid() or path.stat().st_mode & 0o077)):
        raise SystemExit("Orvexa catalog must be private and owned by current user")
    journal_path = root / "events.sqlite"
    if journal_path.is_symlink() or (journal_path.exists() and (journal_path.stat().st_uid != os.getuid() or journal_path.stat().st_mode & 0o077)):
        raise SystemExit("Orvexa journal must be private and owned by current user")
    os.umask(0o077)
    worker = WorkspaceWorker(path)
    app = Gtk.Application(application_id="io.github.sguzman.Orvexa", flags=Gio.ApplicationFlags.NON_UNIQUE if smoke or phase else Gio.ApplicationFlags.FLAGS_NONE)
    passed = False
    workspace = None

    def activate(application):
        nonlocal workspace
        if workspace is not None:
            workspace.window.present()
            return

        def check(w):
            if phase:
                from orvexa.desktop_qa import exercise
                def done():
                    nonlocal passed
                    passed = True
                    application.quit()
                exercise(w, phase, done)
                return
            if not smoke:
                return
            first = w.current
            project = w.sessions[first][1]
            exact = "  Hola — λ\n日本語  "
            w.composer.get_buffer().set_text(exact)
            w.flush()

            def created(second):
                def restored(snapshot):
                    w.ready_callback = None
                    w.restore(snapshot)
                    assert w.current == second
                    assert w.sessions[second][3] == ""
                    w.select(first)
                    assert w.sessions[first][3] == exact
                    w.rail_scroll.set_visible(False)
                    w.rail_scroll.set_visible(True)
                    assert w.controls[("select", first)].has_css_class("suggested-action")
                    assert not w.controls[("select", second)].has_css_class("suggested-action")

                    def verified(snapshot):
                        nonlocal passed
                        assert snapshot[2] == first
                        assert {row[0]: row[3] for row in snapshot[1]} == {first: exact, second: ""}
                        assert w.window.get_mapped()
                        assert not w.failed
                        passed = True
                        print("GTK4 workspace mapped; durable Unicode draft isolation and selection passed", flush=True)
                        application.quit()

                    w.request("snapshot", callback=verified)

                w.request("snapshot", callback=restored)

            w.request("create_session", project, "Second", callback=created)

        workspace = Workspace(application, worker, check)
        if narrow:
            workspace.window.set_default_size(930, 740)
        workspace.window.present()
        if smoke or phase:
            GLib.timeout_add_seconds(15, application.quit)

    app.connect("activate", activate)
    try:
        result = app.run([sys.argv[0]])
        if workspace is not None and workspace.pending is not None:
            workspace.flush()
    finally:
        if workspace is not None:
            workspace.stop_agent()
        worker.close()
        if disposable is not None:
            disposable.cleanup()
    if workspace is not None:
        for future in workspace.writes:
            try:
                future.result()
            except Exception as exc:
                print("Workspace write failed: " + type(exc).__name__, file=sys.stderr)
                result = 1
    if result or ((smoke or phase) and not passed):
        raise SystemExit(result or 1)
