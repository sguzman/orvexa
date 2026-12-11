"""Native fixture workspace; all messages and drafts are local, in-memory samples."""
import sys

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import GLib, Gtk, Gio

FIXTURES = {
    "Research / Overview": "Synthetic research conversation.\n\nWhat should we investigate next?",
    "Research / Experiments": "Synthetic experiment conversation.\n\nNo external agent connected.",
    "Development / Bootstrap": "Synthetic development conversation.\n\nThe native workspace is a fixture.",
}


class Workspace:
    def __init__(self, app):
        self.window = Gtk.ApplicationWindow(application=app, title="Orvexa")
        self.window.set_default_size(1220, 740)
        self.drafts = {}
        self.current = None
        self.root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.window.set_child(self.root)
        header = Gtk.HeaderBar()
        self.window.set_titlebar(header)
        toggle = Gtk.Button(label="Projects")
        header.pack_start(toggle)
        self.split = Gtk.Paned(orientation=Gtk.Orientation.HORIZONTAL)
        self.split.set_vexpand(True)
        self.split.set_position(250)
        self.root.append(self.split)
        rail = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        rail.set_size_request(200, -1)
        self.split.set_start_child(rail)
        rail.append(Gtk.Label(label="WORKSPACE", xalign=0))
        self.rows = {}
        for name in FIXTURES:
            button = Gtk.Button(label=name)
            button.add_css_class("flat")
            button.connect("clicked", lambda _button, n=name: self.select(n))
            rail.append(button)
            self.rows[name] = button
        toggle.connect("clicked", lambda _: rail.set_visible(not rail.get_visible()))
        self.rail = rail
        center = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        for edge in ("top", "bottom", "start", "end"):
            getattr(center, "set_margin_" + edge)(16)
        self.split.set_end_child(center)
        self.title = Gtk.Label(xalign=0)
        self.title.add_css_class("title-2")
        center.append(self.title)
        center.append(Gtk.Label(label="Local fixture · No provider connected", xalign=0))
        self.reader = Gtk.TextView(editable=False, cursor_visible=False, wrap_mode=Gtk.WrapMode.WORD_CHAR)
        scroll = Gtk.ScrolledWindow(vexpand=True, child=self.reader)
        center.append(scroll)
        self.composer = Gtk.TextView(wrap_mode=Gtk.WrapMode.WORD_CHAR)
        draft_scroll = Gtk.ScrolledWindow(min_content_height=110, child=self.composer)
        center.append(draft_scroll)
        actions = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        actions.append(Gtk.Label(label="Draft (in memory)", hexpand=True, xalign=0))
        actions.append(Gtk.Button(label="Send", sensitive=False))
        center.append(actions)
        self.select(next(iter(FIXTURES)))

    def select(self, name):
        buffer = self.composer.get_buffer()
        if self.current is not None:
            self.drafts[self.current] = buffer.get_text(buffer.get_start_iter(), buffer.get_end_iter(), True)
        self.current = name
        self.title.set_text(name)
        self.reader.get_buffer().set_text(FIXTURES[name])
        buffer.set_text(self.drafts.get(name, ""))

    def check_fixture(self):
        first, second = list(FIXTURES)[:2]
        exact = "  Hola — λ\n日本語  "
        self.select(first)
        self.composer.get_buffer().set_text(exact)
        self.select(second)
        b = self.composer.get_buffer()
        assert b.get_text(b.get_start_iter(), b.get_end_iter(), True) == ""
        self.select(first)
        assert b.get_text(b.get_start_iter(), b.get_end_iter(), True) == exact
        self.rail.set_visible(False)
        self.rail.set_visible(True)
        assert b.get_text(b.get_start_iter(), b.get_end_iter(), True) == exact


def main():
    smoke = "--smoke" in sys.argv[1:]
    narrow = "--narrow" in sys.argv[1:]
    app = Gtk.Application(application_id="io.github.sguzman.Orvexa", flags=Gio.ApplicationFlags.NON_UNIQUE)
    passed = False

    def activate(application):
        workspace = Workspace(application)
        if narrow:
            workspace.window.set_default_size(930, 740)

        def on_map(_widget):
            nonlocal passed
            if smoke:
                try:
                    workspace.check_fixture()
                    passed = True
                    print("GTK4 workspace mapped; Unicode draft isolation passed", flush=True)
                finally:
                    GLib.idle_add(application.quit)

        workspace.window.connect("map", on_map)
        workspace.window.present()
        workspace.composer.grab_focus()
        if smoke:
            GLib.timeout_add_seconds(10, application.quit)

    app.connect("activate", activate)
    result = app.run([sys.argv[0]])
    if result or (smoke and not passed):
        raise SystemExit(result or 1)
