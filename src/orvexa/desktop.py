"""Native GTK dependency and window pilot; no provider or private data."""
import sys

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import GLib, Gtk


def main() -> None:
    smoke = "--smoke" in sys.argv[1:]
    app = Gtk.Application(application_id="io.github.sguzman.Orvexa")
    mapped = False

    def activate(application):
        window = Gtk.ApplicationWindow(application=application, title="Orvexa")
        window.set_default_size(960, 640)
        window.set_child(Gtk.Label(label="Orvexa — native workspace pilot"))

        def on_map(widget):
            nonlocal mapped
            mapped = True
            if smoke:
                print("GTK4 window mapped", flush=True)
                GLib.idle_add(application.quit)

        window.connect("map", on_map)
        window.present()
        if smoke:
            GLib.timeout_add_seconds(10, application.quit)

    app.connect("activate", activate)
    result = app.run([sys.argv[0]])
    if result or (smoke and not mapped):
        raise SystemExit(result or 1)
