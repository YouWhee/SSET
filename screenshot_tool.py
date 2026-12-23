#!/usr/bin/env python3
"""
Pixelgenaues Screenshot-Tool mit Bildeditor für Linux (Wayland und X11: Mint, Xfce, ...)

1) Auswahl: Der Bildschirm wird eingefroren, Fadenkreuz + Lupe erlauben eine
   pixelgenaue Auswahl.
2) Editor: Der Ausschnitt öffnet sich in einem Editorfenster (wie Greenshot):
   Rechteck, Ellipse, Linie, Pfeil, Text (fett/kursiv/unterstrichen, mit Rahmen
   und Füllung), Nummerierung, Textmarker, Schwärzen und Verwischen lassen sich
   hinzufügen, danach auswählen, verschieben, skalieren und ändern. Das Bild
   kann nachträglich zugeschnitten oder um eine Randfläche erweitert werden. Zum Schluss: in die
   Zwischenablage kopieren oder speichern.

Bedienung der Auswahl:
  Maus bewegen          Fadenkreuz + Lupe folgen dem Zeiger
  Ziehen (links)        Bereich aufziehen, Loslassen = fertig
  Klick, Klick          Alternativ: erster Klick = Ecke 1, zweiter = Ecke 2
  Pfeiltasten           Zeiger um 1 Pixel verschieben (Shift = 10 Pixel)
  Enter / Leertaste     Ecke setzen bzw. Auswahl bestätigen
  Rechtsklick           Auswahl zurücksetzen / abbrechen
  Esc                   Abbrechen
  + / - / Mausrad       Lupen-Zoom: 2x, 5x, 10x, 12x (wird in der Konfiguration gespeichert)

Bedienung des Editors (alle Funktionen auch per Symbolleiste, Tooltips beachten):
  V / R / E / T / H     Auswahl / Rechteck / Ellipse / Text / Textmarker
  L / A / N             Linie / Pfeil / Nummerierung
  S / B / C             Schwärzen / Verwischen (verpixeln) / Zuschneiden
  Ziehen                Form aufziehen (Shift = Quadrat bzw. Kreis)
  Klick (Textwerkzeug)  Text einfügen (Enter = OK, Shift+Enter = neue Zeile)
  Doppelklick auf Text  Text bearbeiten
  Objekt anklicken      auswählen; ziehen = verschieben, Griffe = Größe ändern
  Zuschneiden           Bereich aufziehen (Griffe/Verschieben möglich), Enter = übernehmen
  Leinwand erweitern    Symbolleiste: Ränder in Pixeln + Füllfarbe wählen
  Pfeiltasten           ausgewähltes Objekt um 1 Pixel verschieben (Shift = 10)
  Entf                  ausgewähltes Objekt löschen
  Strg+Z / Strg+Y       Rückgängig / Wiederholen (auch für Zuschnitt und Leinwand)
  Strg+C                Bild in die Zwischenablage kopieren
  Strg+S                Schnellspeichern (Bilder/Screenshots)
  Strg+Umschalt+S       Speichern unter ...
  Strg+Mausrad / +/-    Zoom
  Rechtsklick / Esc     zurück zum Auswahlwerkzeug

Aufruf:
  screenshot_tool.py              Bereichsauswahl, danach Editor
  screenshot_tool.py --full       alle Bildschirme, danach Editor
  screenshot_tool.py --window     aktives Fenster inkl. Titelleiste und Rahmen
  screenshot_tool.py DATEI        .sset-Datei oder Bild im Editor öffnen
  screenshot_tool.py --editor     Editor leer starten (Screenshot per Kamera-Symbol,
                                  Datei per Ordner-Symbol)
  screenshot_tool.py --install    Menüeintrag, Programm-Icon und .sset-Dateityp anlegen
  screenshot_tool.py --uninstall  das wieder entfernen
  Optionen: --delay SEKUNDEN, --dir ORDNER, --no-clipboard,
            --no-editor (wie früher: sofort speichern + kopieren)

Einstellungen und Dateiformat:
  Zuletzt gewählte Werkzeug-Einstellungen (Farben, Linienbreite, Füllung, Schrift,
  Verwischstärke, Werkzeug, Leinwandfarbe, letzter Ordner) liegen in
  ~/.config/screenshot_tool/settings.json. Zurücksetzen: Symbol im Editor.
  .sset = ScreenShotEditorTool-Format: ZIP mit fertigem PNG (preview.png), Ausgangsbild
  (base.png) und allen Bearbeitungen (items.json); im Editor wieder voll editierbar.

Abhängigkeiten:
  sudo apt install python3-gi python3-gi-cairo gir1.2-gtk-3.0
  optional: libnotify-bin (Benachrichtigung)
  X11:     xclip (Zwischenablage bleibt nach Programmende); xdotool + x11-utils (Rückfall --window)
  Wayland: xdg-desktop-portal + Backend Deines Desktops (Aufnahme), wl-clipboard (wl-copy/wl-paste,
           Zwischenablage bleibt nach Programmende); optional grim, spectacle oder gnome-screenshot
           als Rückfall. Unter Wayland: Tab wechselt den Monitor, --window wählt das Fenster im
           Dialog des Desktops.
"""

import argparse
import copy
import datetime
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile
from types import SimpleNamespace

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("Pango", "1.0")
gi.require_version("PangoCairo", "1.0")
gi.require_version("GdkPixbuf", "2.0")
import cairo  # noqa: E402
from gi.repository import Gdk, GdkPixbuf, Gio, GLib, GObject, Gtk, Pango, PangoCairo  # noqa: E402

ZOOM = 12  # Standard-Vergrößerung pro Pixel in der Lupe
LOUPE_ZOOMS = (2, 5, 10, 12)  # wählbare Zoomstufen der Lupe
LOUPE_PX = 180  # Kantenlänge der Lupe auf dem Bildschirm (bei allen Stufen etwa gleich)


def loupe_grid(zoom):
    """Anzahl Quellpixel pro Seite in der Lupe (ungerade, damit ein Pixel in der Mitte liegt)."""
    n = int(round(LOUPE_PX / float(zoom)))
    return n if n % 2 else n + 1


def next_loupe_zoom(zoom, step):
    """Nächste (step > 0) bzw. vorherige (step < 0) Zoomstufe; an den Enden bleibt es stehen."""
    i = LOUPE_ZOOMS.index(zoom) if zoom in LOUPE_ZOOMS else LOUPE_ZOOMS.index(ZOOM)
    return LOUPE_ZOOMS[max(0, min(len(LOUPE_ZOOMS) - 1, i + (1 if step > 0 else -1)))]


CROSS_GAP = 5  # Lücke im Fadenkreuz um den Zeiger
LOUPE_OFFSET = 26  # Abstand der Lupe zum Zeiger
HIDE_DELAY_MS = 400  # Wartezeit, bis der Editor vor einer neuen Aufnahme verschwunden ist


# --------------------------------------------------------------------------
# Aufnahme, Speichern, Zwischenablage
# --------------------------------------------------------------------------


def is_wayland():
    """True, wenn GTK in einer Wayland-Sitzung läuft (nicht nur Xwayland)."""
    display = Gdk.Display.get_default()
    return display is not None and "Wayland" in type(display).__name__ + display.__gtype__.name


class CaptureCancelled(Exception):
    """Der Nutzer hat die Aufnahme im Dialog des Desktops abgebrochen."""


def desktop_rects():
    """Logische Rechtecke (x, y, w, h) aller Monitore."""
    display = Gdk.Display.get_default()
    rects = []
    for i in range(display.get_n_monitors()):
        g = display.get_monitor(i).get_geometry()
        rects.append((g.x, g.y, g.width, g.height))
    return rects


def desktop_bounds(rects):
    """Umschließendes Rechteck (x, y, w, h) aller Monitor-Rechtecke."""
    x0 = min(r[0] for r in rects)
    y0 = min(r[1] for r in rects)
    x1 = max(r[0] + r[2] for r in rects)
    y1 = max(r[1] + r[3] for r in rects)
    return x0, y0, x1 - x0, y1 - y0


def portal_request_path(unique_name, token):
    """Objektpfad der Portal-Anfrage (Antwort-Signal wird schon vor dem Aufruf abonniert)."""
    sender = unique_name.lstrip(":").replace(".", "_")
    return "/org/freedesktop/portal/desktop/request/%s/%s" % (sender, token)


def portal_file_is_disposable(path, mtime, now, home):
    """Vom Portal angelegte Bilddatei darf gelöscht werden: frisch, Bildendung, bekannter Ort."""
    if not path.lower().endswith((".png", ".jpg", ".jpeg")):
        return False
    if now - mtime > 120:
        return False
    real = os.path.realpath(path)
    roots = (os.path.realpath(home), "/tmp", "/var/tmp", "/run/user")
    return any(real == r or real.startswith(r.rstrip("/") + "/") for r in roots)


def load_capture_file(path):
    pb = GdkPixbuf.Pixbuf.new_from_file(path)
    if pb is None or pb.get_width() < 1 or pb.get_height() < 1:
        raise RuntimeError("Aufnahmedatei ist leer")
    return pb


def portal_screenshot(interactive=False, timeout=90):
    """Screenshot über xdg-desktop-portal (org.freedesktop.portal.Screenshot)."""
    bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
    token = "sst_%d_%d" % (os.getpid(), int(time.time() * 1000) % 1000000000)
    handle = portal_request_path(bus.get_unique_name(), token)
    loop = GLib.MainLoop()
    out = {}

    def on_response(_conn, _sender, _path, _iface, _signal, params, *_rest):
        out["code"], out["results"] = params.unpack()
        loop.quit()

    def on_timeout():
        out["timeout"] = True
        loop.quit()
        return False

    sub = bus.signal_subscribe(
        "org.freedesktop.portal.Desktop",
        "org.freedesktop.portal.Request",
        "Response",
        handle,
        None,
        Gio.DBusSignalFlags.NONE,
        on_response,
    )
    timer = None
    try:
        options = {
            "handle_token": GLib.Variant("s", token),
            "interactive": GLib.Variant("b", bool(interactive)),
        }
        bus.call_sync(
            "org.freedesktop.portal.Desktop",
            "/org/freedesktop/portal/desktop",
            "org.freedesktop.portal.Screenshot",
            "Screenshot",
            GLib.Variant("(sa{sv})", ("", options)),
            GLib.VariantType("(o)"),
            Gio.DBusCallFlags.NONE,
            10000,
            None,
        )
        timer = GLib.timeout_add_seconds(timeout, on_timeout)
        loop.run()
    finally:
        if timer is not None and not out.get("timeout"):
            GLib.source_remove(timer)
        bus.signal_unsubscribe(sub)
    if "code" not in out:
        raise RuntimeError("keine Antwort vom Portal (Zeitüberschreitung)")
    if out["code"] == 1 and interactive:
        raise CaptureCancelled()
    if out["code"] != 0:
        raise RuntimeError("Portal verweigert oder bricht ab (Antwort %d)" % out["code"])
    uri = (out["results"] or {}).get("uri")
    if not isinstance(uri, str) or not uri.startswith("file://"):
        raise RuntimeError("Portal lieferte keine Datei")
    path = GLib.filename_from_uri(uri)[0]
    try:
        pb = load_capture_file(path)
    finally:  # die Datei hat nur für diese Aufnahme existiert
        try:
            if portal_file_is_disposable(
                path, os.path.getmtime(path), time.time(), os.path.expanduser("~")
            ):
                os.remove(path)
        except OSError:
            pass
    return pb


def shell_dbus_screenshot():
    """GNOME-/Cinnamon-kompatibler D-Bus-Dienst (schreibt das Bild in eine Temp-Datei)."""
    bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
    tmp = tempfile.mkdtemp(prefix="screenshot_tool_")
    path = os.path.join(tmp, "shot.png")
    errors = []
    try:
        for name, obj in (
            ("org.gnome.Shell.Screenshot", "/org/gnome/Shell/Screenshot"),
            ("org.cinnamon.Screenshot", "/org/cinnamon/Screenshot"),
        ):
            try:
                bus.call_sync(
                    name,
                    obj,
                    name,
                    "Screenshot",
                    GLib.Variant("(bbs)", (False, False, path)),
                    None,
                    Gio.DBusCallFlags.NONE,
                    10000,
                    None,
                )
                if os.path.exists(path):
                    return load_capture_file(path)
            except GLib.Error as exc:
                errors.append("%s: %s" % (name, exc.message))
        raise RuntimeError("; ".join(errors) or "kein Dienst gefunden")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def tool_screenshot(argv_for_path, name):
    """Kommandozeilenwerkzeug (grim, spectacle, gnome-screenshot) in eine Temp-Datei."""
    if not shutil.which(name):
        raise RuntimeError("%s ist nicht installiert" % name)
    tmp = tempfile.mkdtemp(prefix="screenshot_tool_")
    path = os.path.join(tmp, "shot.png")
    try:
        res = subprocess.run(
            argv_for_path(path),
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            text=True,
            timeout=30,
        )
        if res.returncode != 0 or not os.path.exists(path):
            raise RuntimeError((res.stderr or "").strip() or "Rückgabewert %d" % res.returncode)
        return load_capture_file(path)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


WAYLAND_BACKENDS = (
    ("Desktop-Portal", lambda: portal_screenshot(False)),
    ("Shell-D-Bus", shell_dbus_screenshot),
    ("grim", lambda: tool_screenshot(lambda p: ["grim", p], "grim")),
    (
        "spectacle",
        lambda: tool_screenshot(lambda p: ["spectacle", "-b", "-n", "-f", "-o", p], "spectacle"),
    ),
    (
        "gnome-screenshot",
        lambda: tool_screenshot(lambda p: ["gnome-screenshot", "-f", p], "gnome-screenshot"),
    ),
)


def capture_screen_wayland():
    """Ganzer Desktop unter Wayland: Portal, dann Rückfälle. Liefert (pixbuf, w, h, scale)."""
    pixbuf, errors = None, []
    for name, fn in WAYLAND_BACKENDS:
        try:
            pixbuf = fn()
            break
        except Exception as exc:  # jeder Weg darf scheitern, der nächste wird versucht
            errors.append("  %s: %s" % (name, exc))
            print("Aufnahme über %s fehlgeschlagen: %s" % (name, exc), file=sys.stderr)
    if pixbuf is None:
        sys.exit(
            "Bildschirmaufnahme unter Wayland fehlgeschlagen:\n%s\n"
            "Benötigt wird xdg-desktop-portal mit Backend für Deinen Desktop "
            "(z. B. xdg-desktop-portal-gnome, -kde, -wlr, -xapp) "
            "oder grim / spectacle / gnome-screenshot." % "\n".join(errors)
        )
    _x, _y, w, h = desktop_bounds(desktop_rects())
    return pixbuf, w, h, pixbuf.get_width() / float(w)


def clipboard_image_png():
    """Aktuelles Zwischenablage-Bild als PNG-Bytes (wl-paste/xclip, sonst Gtk), sonst None."""
    data = clipboard_tool_paste()
    if data:
        return data
    try:
        pb = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).wait_for_image()
        if pb is not None:
            ok, buf = pb.save_to_bufferv("png", [], [])
            if ok:
                return bytes(buf)
    except (GLib.Error, TypeError, ValueError):
        pass
    return None


def new_clipboard_image(before, wait=3.0):
    """Wartet kurz, ob nach der Auswahl ein *neues* Bild in der Zwischenablage liegt.

    Manche Desktops (z. B. ältere GNOME-Versionen wie bei Zorin OS 16) legen das gewählte Fenster
    nur in die Zwischenablage, statt dem Portal eine Datei zu melden."""
    end = time.monotonic() + wait
    while True:
        data = clipboard_image_png()
        if data and data != before:
            try:
                return pixbuf_from_bytes(data)
            except ValueError:
                return None
        if time.monotonic() >= end:
            return None
        time.sleep(0.25)


def capture_window_wayland():
    """Fenster oder Bereich im Auswahldialog des Desktops wählen (Portal, interaktiv).

    Rückgabe: (pixbuf, scale) oder None bei Abbruch.
    """
    before = clipboard_image_png()  # zum Erkennen eines neuen Bildes nach der Auswahl
    try:
        pixbuf = portal_screenshot(True, timeout=300)
    except (CaptureCancelled, Exception) as exc:
        pixbuf = new_clipboard_image(before)  # Rückfall: Desktop hat nur die Zwischenablage gefüllt
        if pixbuf is None:
            if isinstance(exc, CaptureCancelled):
                return None
            sys.exit("Auswahl über das Desktop-Portal fehlgeschlagen: %s" % exc)
    scale = float(max(1, Gdk.Display.get_default().get_monitor(0).get_scale_factor()))
    return pixbuf, scale


def capture_screen():
    """Gesamten virtuellen Bildschirm (alle Monitore) als Pixbuf aufnehmen."""
    if is_wayland():
        return capture_screen_wayland()
    root = Gdk.get_default_root_window()
    _x, _y, w, h = root.get_geometry()
    pixbuf = Gdk.pixbuf_get_from_window(root, 0, 0, w, h)
    if pixbuf is None:
        sys.exit("Bildschirmaufnahme fehlgeschlagen (läuft eine X11-Sitzung?).")
    scale = pixbuf.get_width() / float(w)
    return pixbuf, w, h, scale


def pictures_dir(custom=None):
    if custom:
        base = os.path.expanduser(custom)
    else:
        # XDG-Bilderordner (auf deutschem System meist ~/Bilder)
        pics = GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_PICTURES)
        base = os.path.join(pics or os.path.expanduser("~/Bilder"), "Screenshots")
    os.makedirs(base, exist_ok=True)
    return base


def default_filename(ext="png"):
    return datetime.datetime.now().strftime("Screenshot_%Y-%m-%d_%H-%M-%S.") + ext


def notify(title, body):
    if shutil.which("notify-send"):
        subprocess.Popen(["notify-send", "-i", "camera-photo", title, body])


def clipboard_tool(wayland=None, which=shutil.which):
    """Programm, das die Zwischenablage über das Programmende hinaus hält (sonst None)."""
    if wayland is None:
        wayland = is_wayland()
    name = "wl-copy" if wayland else "xclip"
    return name if which(name) else None


def clipboard_tool_copy(png_bytes):
    """PNG mit wl-copy (Wayland) bzw. xclip (X11) in die Zwischenablage legen. True = geklappt."""
    tool = clipboard_tool()
    if tool is None:
        return False
    if tool == "wl-copy":
        argv = ["wl-copy", "--type", "image/png"]
    else:
        argv = ["xclip", "-selection", "clipboard", "-t", "image/png"]
    try:
        p = subprocess.Popen(
            argv, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
        )
        p.stdin.write(png_bytes)
        p.stdin.close()
        try:
            p.wait(timeout=2)
        except subprocess.TimeoutExpired:
            pass  # das Programm läuft weiter und liefert die Daten aus
    except OSError:
        return False
    return True


def clipboard_tool_paste():
    """PNG aus der Zwischenablage über wl-paste (Wayland) bzw. xclip (X11) lesen, sonst None."""
    if is_wayland():
        argv = ["wl-paste", "--no-newline", "--type", "image/png"]
        exe = "wl-paste"
    else:
        argv = ["xclip", "-selection", "clipboard", "-t", "image/png", "-o"]
        exe = "xclip"
    if not shutil.which(exe):
        return None
    try:
        return (
            subprocess.run(
                argv, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=3
            ).stdout
            or None
        )
    except (OSError, subprocess.SubprocessError):
        return None


def copy_to_clipboard(path, pixbuf):
    """Bild in die Zwischenablage legen (nur für --no-editor).

    Mit wl-copy (Wayland) bzw. xclip (X11) bleibt der Inhalt nach Programmende erhalten.
    Ohne dieses Programm bleibt das Tool unsichtbar im Hintergrund, bis die Zwischenablage
    anderweitig überschrieben wird (oder nach 10 Minuten).
    Rückgabe: True, wenn das Programm sofort beendet werden kann.
    """
    ok, buf = pixbuf.save_to_bufferv("png", [], [])
    if ok and clipboard_tool_copy(buf):
        return True

    clipboard = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
    clipboard.set_image(pixbuf)
    clipboard.store()
    keep_alive_until_clipboard_changes(clipboard)
    return False


def keep_alive_until_clipboard_changes(clipboard):
    def arm():
        clipboard.connect("owner-change", lambda *a: Gtk.main_quit())
        return False

    GLib.timeout_add(700, arm)
    GLib.timeout_add_seconds(600, Gtk.main_quit)


def save_and_finish(pixbuf, args):
    """Altes Verhalten (--no-editor): speichern + kopieren."""
    path = os.path.join(pictures_dir(args.dir), default_filename())
    pixbuf.savev(path, "png", [], [])
    notify(
        "Screenshot gespeichert",
        "%s\n%d × %d Pixel" % (path, pixbuf.get_width(), pixbuf.get_height()),
    )
    print(path)
    if args.no_clipboard or copy_to_clipboard(path, pixbuf):
        Gtk.main_quit()


def crop(pixbuf, x, y, w, h, scale):
    px, py = int(round(x * scale)), int(round(y * scale))
    pw, ph = int(round(w * scale)), int(round(h * scale))
    px = max(0, min(px, pixbuf.get_width() - 1))
    py = max(0, min(py, pixbuf.get_height() - 1))
    pw = max(1, min(pw, pixbuf.get_width() - px))
    ph = max(1, min(ph, pixbuf.get_height() - py))
    return pixbuf.new_subpixbuf(px, py, pw, ph)


# --------------------------------------------------------------------------
# Overlay mit Fadenkreuz und Lupe
# --------------------------------------------------------------------------


class Overlay(Gtk.Window):
    """Vollbild-Auswahl mit Fadenkreuz und Lupe.

    X11: randloses Fenster über allen Monitoren mit Zeiger-Grab. Wayland: Vollbildfenster auf
    einem Monitor (Tab wechselt den Monitor); es gibt weder Grab noch Zeiger-Verschiebung,
    die Pfeiltasten bewegen daher nur das eigene Fadenkreuz.
    """

    def __init__(self, pixbuf, width, height, scale, on_done, monitor=0, on_next=None):
        wayland = is_wayland()
        super().__init__(type=Gtk.WindowType.TOPLEVEL if wayland else Gtk.WindowType.POPUP)
        self.wayland = wayland
        self.monitor_index = monitor
        self.on_next = on_next
        self.pixbuf = pixbuf
        self.scale = scale
        self.sw, self.sh = width, height
        self.on_done = on_done
        self.surface = Gdk.cairo_surface_create_from_pixbuf(pixbuf, 1, None)
        self.pixels = pixbuf.get_pixels()
        self.rowstride = pixbuf.get_rowstride()
        self.nch = pixbuf.get_n_channels()
        self.zoom = load_loupe_zoom()
        self.grid = loupe_grid(self.zoom)

        self.start = None  # (x, y) erste Ecke
        self.click_mode = False  # Klick-Klick-Modus aktiv
        self.done = False

        display = Gdk.Display.get_default()
        self.display = display
        self.seat = display.get_default_seat()
        if wayland:  # Zeigerposition ist erst nach der ersten Bewegung bekannt
            px, py = width // 2, height // 2
        else:
            _s, px, py = self.seat.get_pointer().get_position()
        self.cx = max(0, min(px, width - 1))
        self.cy = max(0, min(py, height - 1))

        self.set_app_paintable(True)
        self.set_decorated(False)
        self.set_keep_above(True)
        self.set_skip_taskbar_hint(True)
        self.set_accept_focus(True)
        if wayland:
            self.set_title("Screenshot-Tool: Bereich wählen")
            self.set_default_size(width, height)
        else:
            self.move(0, 0)
            self.set_default_size(width, height)
            self.resize(width, height)

        self.add_events(
            Gdk.EventMask.POINTER_MOTION_MASK
            | Gdk.EventMask.BUTTON_PRESS_MASK
            | Gdk.EventMask.BUTTON_RELEASE_MASK
            | Gdk.EventMask.KEY_PRESS_MASK
            | Gdk.EventMask.SCROLL_MASK
        )
        self.connect("scroll-event", self.on_scroll)
        self.connect("draw", self.on_draw)
        self.connect("motion-notify-event", self.on_motion)
        self.connect("button-press-event", self.on_press)
        self.connect("button-release-event", self.on_release)
        self.connect("key-press-event", self.on_key)
        self.connect("realize", self.on_realize)

    # -- Einrichtung ------------------------------------------------------

    def on_realize(self, _w):
        cursor = Gdk.Cursor.new_for_display(self.display, Gdk.CursorType.BLANK_CURSOR)
        self.get_window().set_cursor(cursor)

    def run(self):
        if self.wayland:  # kein Grab unter Wayland: Vollbild auf dem gewählten Monitor
            self.fullscreen_on_monitor(Gdk.Screen.get_default(), self.monitor_index)
            self.show_all()
            self.present()
            return
        self.show_all()
        self._grab_tries = 0
        GLib.timeout_add(30, self._try_grab)

    def _try_grab(self):
        cursor = Gdk.Cursor.new_for_display(self.display, Gdk.CursorType.BLANK_CURSOR)
        status = self.seat.grab(
            self.get_window(), Gdk.SeatCapabilities.ALL, False, cursor, None, None, None
        )
        if status == Gdk.GrabStatus.SUCCESS:
            self.queue_draw()
            return False
        self._grab_tries += 1
        return self._grab_tries < 40

    # -- Hilfsfunktionen --------------------------------------------------

    def rect(self):
        """Aktuelle Auswahl (x, y, w, h), pixelinklusiv, oder None."""
        if self.start is None:
            return None
        x0, y0 = self.start
        x1, y1 = self.cx, self.cy
        x, y = min(x0, x1), min(y0, y1)
        return x, y, abs(x1 - x0) + 1, abs(y1 - y0) + 1

    def pixel_rgb(self, px, py):
        if 0 <= px < self.pixbuf.get_width() and 0 <= py < self.pixbuf.get_height():
            o = py * self.rowstride + px * self.nch
            return self.pixels[o], self.pixels[o + 1], self.pixels[o + 2]
        return None

    def finish(self, rect):
        if self.done:
            return
        self.done = True
        if not self.wayland:
            self.seat.ungrab()
        self.hide()
        Gdk.flush()
        if rect is None:
            self.on_done(None)
        else:
            x, y, w, h = rect
            self.on_done(crop(self.pixbuf, x, y, w, h, self.scale))
        GLib.idle_add(self.destroy)

    def move_pointer(self, dx, dy):
        self.cx = max(0, min(self.cx + dx, self.sw - 1))
        self.cy = max(0, min(self.cy + dy, self.sh - 1))
        if not self.wayland:  # Wayland erlaubt kein Verschieben des Zeigers
            self.seat.get_pointer().warp(self.get_screen(), self.cx, self.cy)
        self.queue_draw()

    # -- Ereignisse -------------------------------------------------------

    def on_motion(self, _w, ev):
        self.cx = max(0, min(int(ev.x), self.sw - 1))
        self.cy = max(0, min(int(ev.y), self.sh - 1))
        self.queue_draw()

    def on_press(self, _w, ev):
        if ev.button == 1:
            if self.click_mode and self.start is not None:
                self.finish(self.rect())
            else:
                self.start = (self.cx, self.cy)
                self.click_mode = False
        elif ev.button == 3:
            if self.start is not None:
                self.start = None
                self.click_mode = False
                self.queue_draw()
            else:
                self.finish(None)

    def on_release(self, _w, ev):
        if ev.button != 1 or self.start is None or self.click_mode:
            return
        if (self.cx, self.cy) == self.start:
            # reiner Klick ohne Ziehen -> Klick-Klick-Modus
            self.click_mode = True
            self.queue_draw()
        else:
            self.finish(self.rect())

    def on_key(self, _w, ev):
        key = ev.keyval
        step = 10 if ev.state & Gdk.ModifierType.SHIFT_MASK else 1
        if key == Gdk.KEY_Escape:
            self.finish(None)
        elif key == Gdk.KEY_BackSpace:
            self.start = None
            self.click_mode = False
            self.queue_draw()
        elif key == Gdk.KEY_Left:
            self.move_pointer(-step, 0)
        elif key == Gdk.KEY_Right:
            self.move_pointer(step, 0)
        elif key == Gdk.KEY_Up:
            self.move_pointer(0, -step)
        elif key == Gdk.KEY_Down:
            self.move_pointer(0, step)
        elif key in (Gdk.KEY_Return, Gdk.KEY_KP_Enter, Gdk.KEY_space):
            if self.start is None:
                self.start = (self.cx, self.cy)
                self.click_mode = True
                self.queue_draw()
            else:
                self.finish(self.rect())
        elif key == Gdk.KEY_Tab and self.on_next is not None:
            self.switch_monitor()
        elif key in (Gdk.KEY_plus, Gdk.KEY_KP_Add):
            self.change_loupe_zoom(1)
        elif key in (Gdk.KEY_minus, Gdk.KEY_KP_Subtract):
            self.change_loupe_zoom(-1)

    def switch_monitor(self):
        """Tab: Auswahl auf dem nächsten Monitor neu starten (nur Wayland, mehrere Monitore)."""
        if self.done:
            return
        self.done = True
        self.hide()
        GLib.idle_add(self.destroy)
        self.on_next()

    def on_scroll(self, _w, ev):
        """Mausrad: Lupen-Zoom ändern (hoch = stärker)."""
        if ev.direction == Gdk.ScrollDirection.UP:
            self.change_loupe_zoom(1)
        elif ev.direction == Gdk.ScrollDirection.DOWN:
            self.change_loupe_zoom(-1)
        elif ev.direction == Gdk.ScrollDirection.SMOOTH and ev.delta_y:
            self.change_loupe_zoom(1 if ev.delta_y < 0 else -1)

    def change_loupe_zoom(self, step):
        """Nächste Zoomstufe (2×, 5×, 10×, 12×) wählen und in der Konfiguration merken."""
        z = next_loupe_zoom(self.zoom, step)
        if z == self.zoom:
            return
        self.zoom = z
        self.grid = loupe_grid(z)
        update_settings(loupe_zoom=z)
        self.queue_draw()

    # -- Zeichnen ---------------------------------------------------------

    def draw_base(self, cr):
        cr.save()
        cr.scale(1.0 / self.scale, 1.0 / self.scale)
        cr.set_source_surface(self.surface, 0, 0)
        cr.paint()
        cr.restore()

    def on_draw(self, _w, cr):
        # eingefrorener Bildschirm
        self.draw_base(cr)

        sel = self.rect()
        if sel is not None:
            x, y, w, h = sel
            # außerhalb abdunkeln, Auswahl hell lassen
            cr.set_source_rgba(0, 0, 0, 0.45)
            cr.rectangle(0, 0, self.sw, self.sh)
            cr.rectangle(x, y, w, h)
            cr.set_fill_rule(cairo.FILL_RULE_EVEN_ODD)
            cr.fill()
            # Rahmen knapp außerhalb der Auswahl
            cr.set_line_width(1)
            cr.set_source_rgba(0.1, 0.8, 1.0, 1.0)
            cr.rectangle(x - 0.5, y - 0.5, w + 1, h + 1)
            cr.stroke()
            self.draw_size_label(cr, x, y, w, h)

        self.draw_crosshair(cr)
        self.draw_loupe(cr)
        return False

    def draw_crosshair(self, cr):
        cx, cy = self.cx, self.cy
        g = CROSS_GAP
        cr.set_line_width(1)
        # dunkler Unterstrich + heller Strich -> auf jedem Hintergrund sichtbar
        for rgba, off in (((0, 0, 0, 0.55), 1.5), ((1.0, 1.0, 1.0, 0.95), 0.5)):
            cr.set_source_rgba(*rgba)
            cr.move_to(0, cy + off)
            cr.line_to(cx - g, cy + off)
            cr.move_to(cx + g + 1, cy + off)
            cr.line_to(self.sw, cy + off)
            cr.move_to(cx + off, 0)
            cr.line_to(cx + off, cy - g)
            cr.move_to(cx + off, cy + g + 1)
            cr.line_to(cx + off, self.sh)
            cr.stroke()

    def draw_text_box(self, cr, text, x, y, size=13):
        cr.select_font_face("monospace", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        cr.set_font_size(size)
        ext = cr.text_extents(text)
        pad = 4
        cr.set_source_rgba(0, 0, 0, 0.78)
        cr.rectangle(x, y, ext.width + 2 * pad, size + 2 * pad - 2)
        cr.fill()
        cr.set_source_rgb(1, 1, 1)
        cr.move_to(x + pad, y + size + pad - 4)
        cr.show_text(text)
        return ext.width + 2 * pad, size + 2 * pad - 2

    def draw_size_label(self, cr, x, y, w, h):
        text = "%d × %d" % (w, h)
        ly = y - 24 if y > 30 else y + h + 4
        self.draw_text_box(cr, text, x, ly)

    def draw_loupe(self, cr):
        z = self.zoom
        grid = self.grid
        size = grid * z
        info_h = 3 * 18 + 8
        total_h = size + info_h

        if self.wayland:  # Koordinaten sind relativ zum Overlay-Fenster (= ein Monitor)
            geo = SimpleNamespace(x=0, y=0, width=self.sw, height=self.sh)
        else:
            geo = self.display.get_monitor_at_point(self.cx, self.cy).get_geometry()
        mx = self.cx + LOUPE_OFFSET
        my = self.cy + LOUPE_OFFSET
        if mx + size > geo.x + geo.width:
            mx = self.cx - LOUPE_OFFSET - size
        if my + total_h > geo.y + geo.height:
            my = self.cy - LOUPE_OFFSET - total_h
        mx = max(geo.x, mx)
        my = max(geo.y, my)

        half = grid // 2
        # Quellkoordinaten in Geräte-Pixeln
        spx = int(round(self.cx * self.scale))
        spy = int(round(self.cy * self.scale))

        # Hintergrund + vergrößerter Ausschnitt (ohne Weichzeichnen)
        cr.save()
        cr.rectangle(mx, my, size, size)
        cr.clip()
        cr.set_source_rgb(0.05, 0.05, 0.05)
        cr.paint()
        cr.translate(mx, my)
        cr.scale(z, z)
        cr.translate(-(spx - half), -(spy - half))
        cr.set_source_surface(self.surface, 0, 0)
        cr.get_source().set_filter(cairo.FILTER_NEAREST)
        cr.paint()
        cr.restore()

        # Pixelraster (erst ab 5-facher Vergrößerung sinnvoll)
        cr.set_line_width(1)
        cr.set_source_rgba(0, 0, 0, 0.18)
        for i in range(1, grid if z >= 5 else 1):
            cr.move_to(mx + i * z + 0.5, my)
            cr.line_to(mx + i * z + 0.5, my + size)
            cr.move_to(mx, my + i * z + 0.5)
            cr.line_to(mx + size, my + i * z + 0.5)
        cr.stroke()

        # mittlerer Pixel hervorheben (das ist der ausgewählte Pixel)
        cx0 = mx + half * z
        cy0 = my + half * z
        cr.set_source_rgba(0, 0, 0, 0.9)
        cr.rectangle(cx0 - 0.5, cy0 - 0.5, z + 1, z + 1)
        cr.stroke()
        cr.set_source_rgba(1, 1, 1, 0.95)
        cr.rectangle(cx0 + 0.5, cy0 + 0.5, z - 1, z - 1)
        cr.stroke()

        # Fadenkreuz (1 px) durch die Mitte des ausgewählten Pixels; Differenz-Modus kehrt die
        # Farben darunter um, damit es auf jedem Hintergrund sichtbar bleibt
        mid_x = math.floor(cx0 + z / 2.0) + 0.5
        mid_y = math.floor(cy0 + z / 2.0) + 0.5
        cr.save()
        cr.rectangle(mx, my, size, size)
        cr.clip()
        cr.set_operator(cairo.OPERATOR_DIFFERENCE)
        cr.set_source_rgb(1, 1, 1)
        cr.set_line_width(1)
        cr.move_to(mid_x, my)
        cr.line_to(mid_x, my + size)
        cr.move_to(mx, mid_y)
        cr.line_to(mx + size, mid_y)
        cr.stroke()
        cr.restore()

        # Rahmen der Lupe
        cr.set_source_rgba(0.1, 0.8, 1.0, 1.0)
        cr.set_line_width(2)
        cr.rectangle(mx - 1, my - 1, size + 2, size + 2)
        cr.stroke()

        # Infozeilen
        iy = my + size + 2
        rgb = self.pixel_rgb(spx, spy)
        self.draw_text_box(cr, "X %d  Y %d   Lupe %d×" % (self.cx, self.cy, z), mx, iy)
        sel = self.rect()
        if sel is not None:
            line2 = "Auswahl %d × %d" % (sel[2], sel[3])
        else:
            line2 = "Klick/Ziehen = Start"
        self.draw_text_box(cr, line2, mx, iy + 18)
        if rgb is not None:
            hexcol = "#%02X%02X%02X" % rgb
            w, h = self.draw_text_box(cr, "  " + hexcol + "  RGB %d,%d,%d" % rgb, mx, iy + 36)
            cr.set_source_rgb(rgb[0] / 255.0, rgb[1] / 255.0, rgb[2] / 255.0)
            cr.rectangle(mx + 4, iy + 36 + 4, 10, 10)
            cr.fill_preserve()
            cr.set_source_rgb(1, 1, 1)
            cr.set_line_width(1)
            cr.stroke()


def run_overlay(pixbuf, w, h, scale, on_done):
    """Auswahl-Overlay starten (X11: ein Fenster, Wayland: Vollbild je Monitor, Tab wechselt)."""
    if not is_wayland():
        Overlay(pixbuf, w, h, scale, on_done).run()
        return
    rects = desktop_rects()
    ox, oy, _bw, _bh = desktop_bounds(rects)
    n = len(rects)
    primary = Gdk.Display.get_default().get_primary_monitor()
    start = 0
    if primary is not None:
        g = primary.get_geometry()
        start = next((i for i, r in enumerate(rects) if r == (g.x, g.y, g.width, g.height)), 0)

    def open_on(i):
        x, y, mw, mh = rects[i]
        sub = crop(pixbuf, x - ox, y - oy, mw, mh, scale)
        nxt = (lambda: open_on((i + 1) % n)) if n > 1 else None
        Overlay(sub, mw, mh, scale, on_done, monitor=i, on_next=nxt).run()

    open_on(start)


# --------------------------------------------------------------------------
# Editor: Icons (mit cairo gezeichnet, unabhängig vom Icon-Theme)
# --------------------------------------------------------------------------


def _col(cr, c, a=1.0):
    cr.set_source_rgba(c[0], c[1], c[2], a)


def ic_select(cr, c):
    _col(cr, c)
    cr.move_to(6, 3)
    cr.line_to(6, 19.5)
    cr.line_to(10.3, 15.6)
    cr.line_to(13.2, 21.5)
    cr.line_to(15.9, 20.2)
    cr.line_to(13.1, 14.4)
    cr.line_to(18.6, 14.4)
    cr.close_path()
    cr.fill()


def ic_rect(cr, c):
    _col(cr, c)
    cr.set_line_width(2)
    cr.rectangle(3.5, 6, 17, 12)
    cr.stroke()


def ic_ellipse(cr, c):
    _col(cr, c)
    cr.set_line_width(2)
    cr.save()
    cr.translate(12, 12)
    cr.scale(9, 6.5)
    cr.new_sub_path()
    cr.arc(0, 0, 1, 0, 2 * math.pi)
    cr.restore()
    cr.stroke()


def ic_text(cr, c):
    _col(cr, c)
    cr.set_line_width(2.4)
    cr.move_to(5, 5.5)
    cr.line_to(19, 5.5)
    cr.move_to(12, 5.5)
    cr.line_to(12, 20)
    cr.stroke()
    cr.set_line_width(1.6)
    cr.move_to(9, 20)
    cr.line_to(15, 20)
    cr.stroke()


def ic_highlight(cr, c):
    _col(cr, (1.0, 0.85, 0.1), 0.95)
    cr.rectangle(2.5, 19.4, 19, 3)
    cr.fill()
    _col(cr, c)
    cr.set_line_width(1.7)
    cr.move_to(14.5, 3.5)
    cr.line_to(20, 9)
    cr.line_to(11.5, 17.5)
    cr.line_to(4.6, 18.2)
    cr.line_to(6, 12)
    cr.close_path()
    cr.stroke()


def ic_redact(cr, c):
    _col(cr, c)
    cr.rectangle(2.5, 9, 19, 6.5)
    cr.fill()
    cr.rectangle(2.5, 4, 11, 1.8)
    cr.fill()
    cr.rectangle(2.5, 18.5, 15, 1.8)
    cr.fill()


def ic_blur(cr, c):
    alpha = [[0.95, 0.40, 0.75], [0.45, 0.85, 0.30], [0.80, 0.35, 0.95]]
    for j in range(3):
        for i in range(3):
            _col(cr, c, alpha[j][i])
            cr.rectangle(3 + i * 6.2, 3 + j * 6.2, 5.4, 5.4)
            cr.fill()


def ic_mark(cr, c):
    """Markieren: gestricheltes Auswahlrechteck."""
    _col(cr, c)
    cr.set_line_width(1.9)
    cr.set_dash([3.2, 2.4])
    cr.rectangle(4, 5, 16, 14)
    cr.stroke()
    cr.set_dash([])


def ic_layer_up(cr, c):
    """Ebene nach oben (Pfeil hoch)."""
    _col(cr, c)
    cr.set_line_width(2.2)
    cr.move_to(12, 19)
    cr.line_to(12, 6)
    cr.move_to(6, 11.5)
    cr.line_to(12, 5.5)
    cr.line_to(18, 11.5)
    cr.stroke()


def ic_layer_down(cr, c):
    """Ebene nach unten (Pfeil runter)."""
    _col(cr, c)
    cr.set_line_width(2.2)
    cr.move_to(12, 5)
    cr.line_to(12, 18)
    cr.move_to(6, 12.5)
    cr.line_to(12, 18.5)
    cr.line_to(18, 12.5)
    cr.stroke()


def ic_pipette(cr, c):
    """Pipette: Farbe aus dem Bild übernehmen."""
    _col(cr, c)
    cr.set_line_width(1.8)
    cr.move_to(4.5, 19.5)
    cr.line_to(5.6, 15.6)
    cr.line_to(14.2, 7.0)
    cr.line_to(17.0, 9.8)
    cr.line_to(8.4, 18.4)
    cr.close_path()
    cr.stroke()
    cr.set_line_width(3.2)
    cr.move_to(12.4, 5.4)
    cr.line_to(18.6, 11.6)
    cr.stroke()
    cr.set_line_width(2.0)
    cr.move_to(16.4, 3.6)
    cr.line_to(20.4, 7.6)
    cr.stroke()


def ic_crop(cr, c):
    _col(cr, c)
    cr.set_line_width(2.2)
    cr.move_to(7, 2.5)
    cr.line_to(7, 17)
    cr.line_to(21.5, 17)
    cr.move_to(2.5, 7)
    cr.line_to(17, 7)
    cr.line_to(17, 21.5)
    cr.stroke()


def ic_crop_ok(cr, c):
    cr.save()
    cr.scale(0.8, 0.8)
    ic_crop(cr, c)
    cr.restore()
    _col(cr, (0.1, 0.62, 0.2))
    cr.set_line_width(2.8)
    cr.move_to(12.5, 17.5)
    cr.line_to(15.8, 20.8)
    cr.line_to(21.8, 13)
    cr.stroke()


def ic_canvas(cr, c):
    _col(cr, c)
    cr.set_line_width(1.5)
    cr.set_dash([2.4, 2.2])
    cr.rectangle(2.5, 2.5, 19, 19)
    cr.stroke()
    cr.set_dash([])
    _col(cr, c, 0.3)
    cr.rectangle(7.5, 7.5, 9, 9)
    cr.fill()
    _col(cr, c)
    cr.set_line_width(2)
    cr.rectangle(7.5, 7.5, 9, 9)
    cr.stroke()


def ic_undo(cr, c):
    _col(cr, c)
    cr.set_line_width(2.2)
    cr.move_to(8.5, 8.5)
    cr.curve_to(17, 5.5, 21.5, 12.5, 14.5, 19)
    cr.stroke()
    cr.move_to(3.2, 9)
    cr.line_to(9.6, 3.4)
    cr.line_to(10.4, 12.4)
    cr.close_path()
    cr.fill()


def ic_redo(cr, c):
    cr.save()
    cr.translate(24, 0)
    cr.scale(-1, 1)
    ic_undo(cr, c)
    cr.restore()


def ic_delete(cr, c):
    _col(cr, c)
    cr.set_line_width(1.9)
    cr.move_to(4.5, 7)
    cr.line_to(19.5, 7)
    cr.move_to(9.5, 7)
    cr.line_to(9.5, 4.5)
    cr.line_to(14.5, 4.5)
    cr.line_to(14.5, 7)
    cr.stroke()
    cr.move_to(6.5, 7)
    cr.line_to(7.8, 20.5)
    cr.line_to(16.2, 20.5)
    cr.line_to(17.5, 7)
    cr.stroke()
    cr.set_line_width(1.5)
    cr.move_to(10.5, 10.5)
    cr.line_to(10.8, 17)
    cr.move_to(13.5, 10.5)
    cr.line_to(13.2, 17)
    cr.stroke()


def ic_copy(cr, c):
    _col(cr, c)
    cr.set_line_width(1.9)
    cr.move_to(8.5, 7)
    cr.line_to(8.5, 3.5)
    cr.line_to(20, 3.5)
    cr.line_to(20, 16)
    cr.line_to(16.5, 16)
    cr.stroke()
    cr.rectangle(4, 7.5, 12, 13.5)
    cr.stroke()


def ic_paste(cr, c):
    """Klemmbrett mit Bild: Einfügen aus der Zwischenablage."""
    _col(cr, c)
    cr.set_line_width(1.9)
    cr.move_to(8, 5.5)
    cr.line_to(5, 5.5)
    cr.line_to(5, 21)
    cr.line_to(10, 21)
    cr.stroke()
    cr.move_to(16, 5.5)
    cr.line_to(19, 5.5)
    cr.line_to(19, 9)
    cr.stroke()
    cr.rectangle(8, 3, 8, 5)
    cr.stroke()
    cr.rectangle(10.5, 11, 10, 9.5)
    cr.stroke()
    cr.move_to(11.5, 19.5)
    cr.line_to(14.5, 15.5)
    cr.line_to(16.5, 17.8)
    cr.line_to(18, 16.3)
    cr.line_to(19.8, 19.5)
    cr.stroke()


def ic_resize(cr, c):
    """Bild skalieren: Rahmen mit Doppelpfeil in der Diagonale."""
    _col(cr, c)
    cr.set_line_width(1.9)
    cr.rectangle(4, 4, 16, 16)
    cr.stroke()
    cr.move_to(9, 15)
    cr.line_to(15, 9)
    cr.stroke()
    for (px, py), d in (((15, 9), 1), ((9, 15), -1)):
        cr.move_to(px - d * 3.4, py)
        cr.line_to(px, py)
        cr.line_to(px, py + d * 3.4)
        cr.stroke()


def _floppy(cr, c):
    _col(cr, c)
    cr.set_line_width(1.9)
    cr.move_to(4, 3.5)
    cr.line_to(17, 3.5)
    cr.line_to(20.5, 7)
    cr.line_to(20.5, 20.5)
    cr.line_to(4, 20.5)
    cr.close_path()
    cr.stroke()
    cr.rectangle(7.5, 3.5, 7, 5.2)
    cr.stroke()
    cr.rectangle(7, 13, 10, 7.5)
    cr.stroke()


def ic_save(cr, c):
    _floppy(cr, c)


def ic_saveas(cr, c):
    cr.save()
    cr.scale(0.88, 0.88)
    _floppy(cr, c)
    cr.restore()
    _col(cr, (0.95, 0.55, 0.1))
    cr.set_line_width(3.2)
    cr.move_to(14, 21)
    cr.line_to(21, 14)
    cr.stroke()


def ic_close(cr, c):
    _col(cr, c)
    cr.set_line_width(2.4)
    cr.move_to(6, 6)
    cr.line_to(18, 18)
    cr.move_to(18, 6)
    cr.line_to(6, 18)
    cr.stroke()


def _magnifier(cr, c):
    _col(cr, c)
    cr.set_line_width(2)
    cr.new_sub_path()
    cr.arc(10, 10, 6.2, 0, 2 * math.pi)
    cr.stroke()
    cr.set_line_width(2.8)
    cr.move_to(14.6, 14.6)
    cr.line_to(21, 21)
    cr.stroke()
    cr.set_line_width(1.8)
    cr.move_to(7, 10)
    cr.line_to(13, 10)
    cr.stroke()


def ic_zoom_out(cr, c):
    _magnifier(cr, c)


def ic_zoom_in(cr, c):
    _magnifier(cr, c)
    cr.set_line_width(1.8)
    cr.move_to(10, 7)
    cr.line_to(10, 13)
    cr.stroke()


def ic_fill(cr, c):
    _col(cr, c, 0.8)
    cr.rectangle(4.5, 4.5, 15, 15)
    cr.fill()
    _col(cr, c)
    cr.set_line_width(1.8)
    cr.rectangle(4.5, 4.5, 15, 15)
    cr.stroke()


def ic_linewidth(cr, c):
    _col(cr, c)
    cr.rectangle(3, 5, 18, 1)
    cr.fill()
    cr.rectangle(3, 10.5, 18, 2.5)
    cr.fill()
    cr.rectangle(3, 17, 18, 4)
    cr.fill()


def ic_font(cr, c):
    _col(cr, c)
    cr.set_line_width(2)
    cr.move_to(2.5, 19)
    cr.line_to(7.5, 5)
    cr.line_to(12.5, 19)
    cr.move_to(4.4, 14.5)
    cr.line_to(10.6, 14.5)
    cr.stroke()
    cr.set_line_width(1.7)
    cr.new_sub_path()
    cr.arc(17, 15.2, 3.4, 0, 2 * math.pi)
    cr.stroke()
    cr.move_to(20.4, 11.8)
    cr.line_to(20.4, 18.8)
    cr.stroke()


def ic_palette(cr, c):
    for x, y, col in (
        (8, 9, (0.9, 0.2, 0.2)),
        (16, 9, (0.2, 0.45, 0.95)),
        (12, 16, (0.2, 0.75, 0.3)),
    ):
        _col(cr, col, 0.85)
        cr.new_sub_path()
        cr.arc(x, y, 4.8, 0, 2 * math.pi)
        cr.fill()


def ic_open(cr, c):
    _col(cr, c)
    cr.set_line_width(1.9)
    cr.move_to(2.5, 5.5)
    cr.line_to(9, 5.5)
    cr.line_to(11, 8)
    cr.line_to(20.5, 8)
    cr.line_to(20.5, 19.5)
    cr.line_to(2.5, 19.5)
    cr.close_path()
    cr.stroke()
    cr.move_to(2.5, 19.5)
    cr.line_to(5, 11.5)
    cr.line_to(22.5, 11.5)
    cr.line_to(20.5, 19.5)
    cr.stroke()


def ic_sset(cr, c):
    cr.save()
    cr.scale(0.88, 0.88)
    _floppy(cr, c)
    cr.restore()
    blue = (0.2, 0.5, 0.95)
    _col(cr, blue, 0.9)
    cr.move_to(17.5, 11.5)
    cr.line_to(22.5, 14.5)
    cr.line_to(17.5, 17.5)
    cr.line_to(12.5, 14.5)
    cr.close_path()
    cr.fill()
    cr.set_line_width(1.6)
    cr.move_to(12.5, 17.2)
    cr.line_to(17.5, 20.2)
    cr.line_to(22.5, 17.2)
    cr.stroke()


def ic_reset(cr, c):
    _col(cr, c)
    cr.set_line_width(2.2)
    cr.new_sub_path()
    cr.arc(12, 12, 7, math.radians(-40), math.radians(250))
    cr.stroke()
    cr.move_to(12.9, 4.2)
    cr.line_to(10.7, 8.4)
    cr.line_to(8.5, 2.4)
    cr.close_path()
    cr.fill()


def ic_camera(cr, c):
    _col(cr, c)
    cr.set_line_width(1.9)
    cr.move_to(3, 7.5)
    cr.line_to(8, 7.5)
    cr.line_to(9.6, 4.5)
    cr.line_to(14.4, 4.5)
    cr.line_to(16, 7.5)
    cr.line_to(21, 7.5)
    cr.line_to(21, 20)
    cr.line_to(3, 20)
    cr.close_path()
    cr.stroke()
    cr.new_sub_path()
    cr.arc(12, 13.6, 4, 0, 2 * math.pi)
    cr.stroke()
    cr.new_sub_path()
    cr.arc(12, 13.6, 1.2, 0, 2 * math.pi)
    cr.fill()


def ic_line(cr, c):
    _col(cr, c)
    cr.set_line_width(2.4)
    cr.move_to(4.5, 19.5)
    cr.line_to(19.5, 4.5)
    cr.stroke()


def ic_arrow(cr, c):
    _col(cr, c)
    cr.set_line_width(2.4)
    cr.move_to(4.5, 19.5)
    cr.line_to(15.5, 8.5)
    cr.stroke()
    cr.move_to(20, 4)
    cr.line_to(17.2, 11.1)
    cr.line_to(12.9, 6.8)
    cr.close_path()
    cr.fill()


def ic_number(cr, c):
    _col(cr, c)
    cr.set_line_width(1.9)
    cr.new_sub_path()
    cr.arc(12, 12, 9, 0, 2 * math.pi)
    cr.stroke()
    cr.set_line_width(1.9)
    cr.move_to(9.6, 9.6)
    cr.line_to(12.6, 7.6)
    cr.line_to(12.6, 16.4)
    cr.move_to(10, 16.4)
    cr.line_to(15.2, 16.4)
    cr.stroke()


def ic_textcolor(cr, c):
    _col(cr, c)
    cr.set_line_width(2)
    cr.move_to(5, 16.5)
    cr.line_to(10.5, 3.5)
    cr.line_to(16, 16.5)
    cr.move_to(7, 11.8)
    cr.line_to(14, 11.8)
    cr.stroke()
    _col(cr, (0.9, 0.2, 0.2))
    cr.rectangle(3, 19, 15, 3)
    cr.fill()


def _round_rect(cr, x, y, w, h, r):
    cr.new_sub_path()
    cr.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    cr.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    cr.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    cr.arc(x + r, y + r, r, math.pi, 1.5 * math.pi)
    cr.close_path()


def draw_app_icon(cr):
    """Programm-Icon im 64x64-Raster: Auswahlrahmen, Fadenkreuz und Lupe."""
    navy = (0.07, 0.17, 0.50)
    orange = (1.0, 0.62, 0.10)
    cr.set_line_cap(cairo.LINE_CAP_ROUND)
    # Hintergrund
    _round_rect(cr, 2, 2, 60, 60, 13)
    cr.set_source_rgb(0.13, 0.38, 0.88)
    cr.fill()
    # Auswahlrahmen
    cr.set_source_rgba(1, 1, 1, 0.95)
    cr.set_line_width(3)
    cr.set_dash([6, 4])
    cr.rectangle(11, 13, 38, 30)
    cr.stroke()
    cr.set_dash([])
    # Fadenkreuz
    cr.set_source_rgb(*orange)
    cr.set_line_width(2.4)
    for x0, y0, x1, y1 in ((28, 7, 28, 22), (28, 34, 28, 49), (6, 28, 21, 28), (35, 28, 54, 28)):
        cr.move_to(x0, y0)
        cr.line_to(x1, y1)
    cr.stroke()
    # Lupe
    cr.set_source_rgb(*navy)
    cr.set_line_width(7)
    cr.move_to(51.5, 51.5)
    cr.line_to(58, 58)
    cr.stroke()
    cr.new_sub_path()
    cr.arc(43, 43, 12, 0, 2 * math.pi)
    cr.set_source_rgb(0.93, 0.96, 1.0)
    cr.fill_preserve()
    cr.set_source_rgb(*navy)
    cr.set_line_width(3.2)
    cr.stroke()
    # Pixelraster in der Lupe, mittlerer Pixel orange
    for j in range(3):
        for i in range(3):
            if (i, j) == (1, 1):
                cr.set_source_rgb(*orange)
            else:
                cr.set_source_rgba(navy[0], navy[1], navy[2], 0.28 if (i + j) % 2 == 0 else 0.10)
            cr.rectangle(43 - 6.3 + i * 4.2, 43 - 6.3 + j * 4.2, 4.2, 4.2)
            cr.fill()


def app_icon_surface(size):
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, size, size)
    cr = cairo.Context(surf)
    cr.scale(size / 64.0, size / 64.0)
    draw_app_icon(cr)
    surf.flush()
    return surf


def app_icon_pixbufs():
    return [
        Gdk.pixbuf_get_from_surface(app_icon_surface(s), 0, 0, s, s)
        for s in (16, 32, 48, 64, 128, 256)
    ]


ICONS = {
    "select": ic_select,
    "rect": ic_rect,
    "ellipse": ic_ellipse,
    "text": ic_text,
    "highlight": ic_highlight,
    "redact": ic_redact,
    "blur": ic_blur,
    "crop": ic_crop,
    "mark": ic_mark,
    "pipette": ic_pipette,
    "layer_up": ic_layer_up,
    "layer_down": ic_layer_down,
    "crop_ok": ic_crop_ok,
    "canvas": ic_canvas,
    "undo": ic_undo,
    "redo": ic_redo,
    "delete": ic_delete,
    "copy": ic_copy,
    "save": ic_save,
    "saveas": ic_saveas,
    "close": ic_close,
    "zoom_in": ic_zoom_in,
    "zoom_out": ic_zoom_out,
    "fill": ic_fill,
    "linewidth": ic_linewidth,
    "font": ic_font,
    "palette": ic_palette,
    "open": ic_open,
    "sset": ic_sset,
    "reset": ic_reset,
    "camera": ic_camera,
    "paste": ic_paste,
    "resize": ic_resize,
    "line": ic_line,
    "arrow": ic_arrow,
    "number": ic_number,
    "textcolor": ic_textcolor,
}


def make_icon(name, color, size=22, sf=1):
    """Icon als cairo-Fläche (HiDPI-fähig)."""
    px = int(size * sf)
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, px, px)
    surf.set_device_scale(sf, sf)
    cr = cairo.Context(surf)
    cr.scale(size / 24.0, size / 24.0)
    cr.set_line_cap(cairo.LINE_CAP_ROUND)
    cr.set_line_join(cairo.LINE_JOIN_ROUND)
    ICONS[name](cr, color)
    return surf


def desktop_prefers_dark():
    """True, wenn der Desktop den Dunkelmodus wünscht (None: nicht ermittelbar).

    GTK3-Programme folgen dem Dunkelmodus von GNOME/Fedora nicht von selbst (nur GTK4/libadwaita).
    Quelle 1: Desktop-Portal (org.freedesktop.appearance color-scheme: 1 = dunkel, 2 = hell),
    Quelle 2: GSettings (org.gnome.desktop.interface color-scheme / org.cinnamon.desktop.interface).
    """
    try:
        bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        res = bus.call_sync(
            "org.freedesktop.portal.Desktop",
            "/org/freedesktop/portal/desktop",
            "org.freedesktop.portal.Settings",
            "Read",
            GLib.Variant("(ss)", ("org.freedesktop.appearance", "color-scheme")),
            None,
            Gio.DBusCallFlags.NONE,
            1500,
            None,
        )
        val = res.unpack()[0]
        while isinstance(val, GLib.Variant):  # je nach Version ein- oder zweifach verpackt
            val = val.unpack()
        if val in (1, 2):
            return val == 1
    except Exception:
        pass
    try:
        src = Gio.SettingsSchemaSource.get_default()
        for schema in ("org.gnome.desktop.interface", "org.cinnamon.desktop.interface"):
            sch = src.lookup(schema, True) if src else None
            if sch is not None and sch.has_key("color-scheme"):
                scheme = Gio.Settings.new(schema).get_string("color-scheme")
                if scheme in ("prefer-dark", "prefer-light"):
                    return scheme == "prefer-dark"
    except Exception:
        pass
    return None


def apply_color_scheme():
    """Dunkelmodus des Desktops auf GTK3 übertragen (muss vor dem ersten Fenster laufen)."""
    if os.environ.get("GTK_THEME"):  # ausdrücklich gewähltes Theme nicht überschreiben
        return
    settings = Gtk.Settings.get_default()
    if settings is None:
        return
    dark = desktop_prefers_dark()
    if dark is None:
        return
    # Ein Theme, das selbst dunkel ist (z. B. Mint-Y-Dark), bleibt unberührt.
    name = (settings.get_property("gtk-theme-name") or "").lower()
    if dark and "dark" not in name:
        settings.set_property("gtk-application-prefer-dark-theme", True)
    elif not dark:
        settings.set_property("gtk-application-prefer-dark-theme", False)


_TOOLBAR_CSS = None


def install_toolbar_css(fg):
    """Kontrast für die Editor-Schaltflächen (manche Themes, z. B. Adwaita hell, zeichnen sie
    fast randlos). Alle Farben leiten sich von der Textfarbe des Themes ab, passen also in
    helle und dunkle Themes."""
    r, g, b = (int(round(c * 255)) for c in fg)

    dark = (0.299 * fg[0] + 0.587 * fg[1] + 0.114 * fg[2]) > 0.5  # helle Schrift = dunkles Theme
    k = 0.5 if dark else 1.0  # im Dunkelmodus darf der Rahmen schwächer sein

    def a(alpha):
        return f"rgba({r},{g},{b},{round(alpha * k, 3)})"

    css = f"""
    .sst-editor button {{
        background-image: none;
        background-color: {a(0.07)};
        border: 1px solid {a(0.38)};
        box-shadow: none;
    }}
    .sst-editor button:hover {{ background-color: {a(0.16)}; border-color: {a(0.6)}; }}
    .sst-editor button:active, .sst-editor button:checked {{
        background-color: {a(0.28)};
        border-color: {a(0.8)};
    }}
    .sst-editor button:disabled {{ background-color: {a(0.03)}; border-color: {a(0.18)}; }}
    """
    global _TOOLBAR_CSS
    try:
        screen = Gdk.Screen.get_default()
        if _TOOLBAR_CSS is not None:
            Gtk.StyleContext.remove_provider_for_screen(screen, _TOOLBAR_CSS)
        _TOOLBAR_CSS = Gtk.CssProvider()
        _TOOLBAR_CSS.load_from_data(css.encode("utf-8"))
        Gtk.StyleContext.add_provider_for_screen(
            screen, _TOOLBAR_CSS, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
        )
    except Exception:
        pass


def theme_foreground(widget=None):
    """Textfarbe des aktuellen GTK-Themes (damit Icons auch im Dunkelmodus passen).

    Mit `widget` (dem echten Fenster) wird dessen tatsächlich dargestellte Farbe gelesen."""
    try:
        w = widget if widget is not None else Gtk.Button()
        c = w.get_style_context().get_color(Gtk.StateFlags.NORMAL)
        if c.alpha > 0:
            return (c.red, c.green, c.blue)
    except Exception:
        pass
    return (0.25, 0.25, 0.25)


# --------------------------------------------------------------------------
# Editor: Objekte (Rechteck, Ellipse, Linie, Pfeil, Text, Nummer, Textmarker, Schwärzen, Verwischen)
# --------------------------------------------------------------------------

_MEASURE_CR = cairo.Context(cairo.ImageSurface(cairo.FORMAT_ARGB32, 1, 1))

# Griffe zum Skalieren: Name, Faktor x, Faktor y innerhalb der Bounding-Box
HANDLES = [
    ("nw", 0, 0),
    ("n", 0.5, 0),
    ("ne", 1, 0),
    ("e", 1, 0.5),
    ("se", 1, 1),
    ("s", 0.5, 1),
    ("sw", 0, 1),
    ("w", 0, 0.5),
]
HANDLE_PX = 9  # Griffgröße in Bildschirmpixeln
HIT_PX = 7  # Treffertoleranz in Bildschirmpixeln
MAX_PASTE_PX = 20000  # größte Kantenlänge eines eingefügten Bildes
FLAT_KINDS = ("highlight", "redact", "blur")  # flächige Objekte ohne Rahmen


TEXT_PAD = 5  # Innenabstand von Text und Nummer zum Rahmen
LINE_KINDS = ("line", "arrow")  # Objekte mit Start- und Endpunkt


def default_styles():
    red = (0.90, 0.10, 0.10, 1.0)
    base = dict(
        stroke=red,
        fill=(0.90, 0.10, 0.10, 0.35),
        filled=False,
        width=3,
        font="Sans 18",
        tcolor=red,
        bold=False,
        italic=False,
        underline=False,
    )

    def style(**kw):
        d = dict(base)
        d.update(kw)
        return d

    return {
        "rect": style(),
        "ellipse": style(),
        "line": style(),
        "arrow": style(width=4),
        "text": style(width=0, fill=(1.0, 0.95, 0.60, 0.90)),
        "number": style(
            stroke=(1.0, 1.0, 1.0, 1.0),
            fill=(0.90, 0.10, 0.10, 1.0),
            filled=True,
            width=2,
            tcolor=(1.0, 1.0, 1.0, 1.0),
            font="Sans Bold 16",
        ),
        "highlight": style(stroke=(1.0, 0.93, 0.10, 1.0), filled=True, width=0),
        "redact": style(stroke=(0.0, 0.0, 0.0, 1.0), filled=True, width=0),
        "blur": style(width=10),  # width = Blockgröße (Stärke) beim Verwischen
    }


class Item:
    """Ein Zeichenobjekt in Bildkoordinaten.

    stroke = Linien-/Rahmenfarbe (bei Textmarker/Schwärzen deren Farbe),
    tcolor = Textfarbe (Text, Nummer), fill/filled = Füllung, width = Linien-/Rahmenbreite
    (bei 'blur' die Blockgröße). Nummer: (x0, y0) ist der Kreismittelpunkt.
    Linie/Pfeil: (x0, y0) Start, (x1, y1) Ende (Pfeilspitze).
    """

    def __init__(self, kind, x0, y0, x1, y1, style, text=""):
        self.kind = (
            kind  # rect | ellipse | line | arrow | text | number | highlight | redact | blur
        )
        self.x0, self.y0, self.x1, self.y1 = x0, y0, x1, y1
        self.stroke = tuple(style["stroke"])
        self.fill = tuple(style["fill"])
        self.filled = bool(style["filled"])
        self.width = int(style["width"])
        self.font = style["font"]
        self.tcolor = tuple(style.get("tcolor", style["stroke"]))
        self.bold = bool(style.get("bold", False))
        self.italic = bool(style.get("italic", False))
        self.underline = bool(style.get("underline", False))
        self.text = text
        self.png = None  # nur 'image': eingefügtes Bild als PNG-Bytes (für .sset)
        self.img = None  # nur 'image': Bildfläche zum Zeichnen

    def __deepcopy__(self, memo):
        # alle Attribute sind unveränderlich (Tupel, str, bytes, Bildfläche) -> flach kopieren
        n = Item.__new__(Item)
        n.__dict__.update(self.__dict__)
        return n

    def layout(self, cr):
        layout = PangoCairo.create_layout(cr)
        layout.set_font_description(Pango.FontDescription.from_string(self.font))
        markup = GLib.markup_escape_text(self.text)
        if self.underline:
            markup = "<u>%s</u>" % markup
        if self.italic:
            markup = "<i>%s</i>" % markup
        if self.bold:
            markup = "<b>%s</b>" % markup
        layout.set_markup(markup, -1)
        return layout

    def radius(self):
        """Radius des Nummernkreises (passt sich der Schriftgröße an)."""
        w, h = self.layout(_MEASURE_CR).get_pixel_size()
        return max(w, h) / 2.0 + TEXT_PAD

    def box(self):
        """Normalisierte Bounding-Box (links, oben, rechts, unten)."""
        if self.kind == "text":
            w, h = self.layout(_MEASURE_CR).get_pixel_size()
            return self.x0, self.y0, self.x0 + w + 2 * TEXT_PAD, self.y0 + h + 2 * TEXT_PAD
        if self.kind == "number":
            r = self.radius()
            return self.x0 - r, self.y0 - r, self.x0 + r, self.y0 + r
        return (
            min(self.x0, self.x1),
            min(self.y0, self.y1),
            max(self.x0, self.x1),
            max(self.y0, self.y1),
        )

    def scale(self, fx, fy):
        """Objekt mit dem Bild skalieren (Lage, Linienbreite, Schriftgröße)."""
        self.x0, self.x1 = self.x0 * fx, self.x1 * fx
        self.y0, self.y1 = self.y0 * fy, self.y1 * fy
        f = (fx + fy) / 2.0
        if self.width > 0:
            self.width = max(1, min(50, int(round(self.width * f))))
        if self.kind in ("text", "number"):
            fd = Pango.FontDescription.from_string(self.font)
            size = int(round(fd.get_size() * f))
            fd.set_size(max(Pango.SCALE, min(size, 400 * Pango.SCALE)))
            self.font = fd.to_string()

    def move(self, dx, dy):
        self.x0 += dx
        self.x1 += dx
        self.y0 += dy
        self.y1 += dy


def paint_path(cr, it):
    """Aktuellen Pfad je nach Objekt füllen und/oder umranden, Pfad danach verwerfen."""
    if it.filled:
        cr.set_source_rgba(*it.fill)
        if it.width > 0:
            cr.fill_preserve()
        else:
            cr.fill()
    if it.width > 0:
        cr.set_line_width(it.width)
        cr.set_source_rgba(*it.stroke)
        cr.stroke()
    cr.new_path()


def draw_line(cr, it):
    dx, dy = it.x1 - it.x0, it.y1 - it.y0
    length = math.hypot(dx, dy)
    if length < 0.5:
        return
    w = max(1.0, float(it.width))
    ux, uy = dx / length, dy / length
    cr.set_source_rgba(*it.stroke)
    cr.set_line_width(w)
    if it.kind == "line":
        cr.set_line_cap(cairo.LINE_CAP_ROUND)
        cr.move_to(it.x0, it.y0)
        cr.line_to(it.x1, it.y1)
        cr.stroke()
        return
    # Pfeil: Schaft + gefülltes Dreieck, Spitze genau am Endpunkt
    hl = min(max(10.0, w * 3.5), length)
    hw = hl * 0.45
    bx, by = it.x1 - ux * hl, it.y1 - uy * hl
    cr.set_line_cap(cairo.LINE_CAP_BUTT)
    cr.move_to(it.x0, it.y0)
    cr.line_to(it.x1 - ux * hl * 0.5, it.y1 - uy * hl * 0.5)
    cr.stroke()
    cr.move_to(it.x1, it.y1)
    cr.line_to(bx - uy * hw, by + ux * hw)
    cr.line_to(bx + uy * hw, by - ux * hw)
    cr.close_path()
    cr.fill()


def draw_item(cr, it):
    if it.kind == "image":
        l, t, r, b = it.box()
        w, h = r - l, b - t
        if it.img is not None and w >= 1 and h >= 1:
            cr.save()
            cr.rectangle(l, t, w, h)
            cr.clip()
            cr.translate(l, t)
            cr.scale(w / float(it.img.get_width()), h / float(it.img.get_height()))
            cr.set_source_surface(it.img, 0, 0)
            src = cr.get_source()
            src.set_extend(cairo.EXTEND_PAD)
            src.set_filter(cairo.FILTER_GOOD)
            cr.paint()
            cr.restore()
        return
    if it.kind == "blur":
        return  # wird in compose() anhand des Bildes darunter berechnet
    cr.save()
    if it.kind in LINE_KINDS:
        draw_line(cr, it)
        cr.restore()
        return

    if it.kind == "text":
        l, t, r, b = it.box()
        if it.filled or it.width > 0:  # Rahmen und/oder Füllung
            off = 0.5 if it.width % 2 == 1 else 0.0
            cr.rectangle(l + off, t + off, r - l, b - t)
            paint_path(cr, it)
        cr.set_source_rgba(*it.tcolor)
        cr.move_to(l + TEXT_PAD, t + TEXT_PAD)
        PangoCairo.show_layout(cr, it.layout(cr))
        cr.restore()
        return

    if it.kind == "number":
        cr.new_sub_path()
        cr.arc(it.x0, it.y0, it.radius(), 0, 2 * math.pi)
        paint_path(cr, it)
        layout = it.layout(cr)
        w, h = layout.get_pixel_size()
        cr.set_source_rgba(*it.tcolor)
        cr.move_to(it.x0 - w / 2.0, it.y0 - h / 2.0)
        PangoCairo.show_layout(cr, layout)
        cr.restore()
        return

    l, t, r, b = it.box()
    w, h = r - l, b - t

    if it.kind == "highlight":
        # Multiplizieren wie ein echter Textmarker: dunkle Schrift bleibt lesbar
        cr.set_operator(cairo.OPERATOR_MULTIPLY)
        cr.set_source_rgba(*it.stroke)
        cr.rectangle(l, t, w, h)
        cr.fill()
        cr.restore()
        return

    if it.kind == "redact":
        # immer vollständig deckend, sonst wäre es keine Schwärzung
        cr.set_source_rgba(it.stroke[0], it.stroke[1], it.stroke[2], 1.0)
        cr.rectangle(l, t, w, h)
        cr.fill()
        cr.restore()
        return

    if it.kind == "rect":
        off = 0.5 if it.width % 2 == 1 else 0.0  # scharfe Kanten bei ungerader Breite
        cr.rectangle(l + off, t + off, w, h)
    else:
        if w < 1 or h < 1:
            cr.restore()
            return
        cr.save()
        cr.translate(l + w / 2.0, t + h / 2.0)
        cr.scale(w / 2.0, h / 2.0)
        cr.new_sub_path()
        cr.arc(0, 0, 1, 0, 2 * math.pi)
        cr.restore()  # Pfad bleibt, Linienbreite ungestreckt
    paint_path(cr, it)
    cr.restore()


def apply_blur(surf, cr, it):
    """Bereich unter dem Objekt verpixeln (Mosaik) - nicht rückrechenbar."""
    l, t, r, b = it.box()
    x0, y0 = max(0, int(math.floor(l))), max(0, int(math.floor(t)))
    x1, y1 = min(surf.get_width(), int(math.ceil(r))), min(surf.get_height(), int(math.ceil(b)))
    w, h = x1 - x0, y1 - y0
    if w < 1 or h < 1:
        return
    surf.flush()
    pb = Gdk.pixbuf_get_from_surface(surf, x0, y0, w, h)
    if pb is None:
        return
    blk = max(2, int(it.width))
    sw, sh = max(1, int(math.ceil(w / float(blk)))), max(1, int(math.ceil(h / float(blk))))
    small = pb.scale_simple(sw, sh, GdkPixbuf.InterpType.BILINEAR)  # Mittelwert je Block
    big = small.scale_simple(sw * blk, sh * blk, GdkPixbuf.InterpType.NEAREST)
    cr.save()
    cr.rectangle(x0, y0, w, h)
    cr.clip()
    Gdk.cairo_set_source_pixbuf(cr, big, x0, y0)
    cr.paint()
    cr.restore()


def compose(base, iw, ih, items):
    """Basisbild + alle Objekte (in Reihenfolge) in eine Bildfläche rendern."""
    surf = cairo.ImageSurface(cairo.FORMAT_RGB24, iw, ih)
    cr = cairo.Context(surf)
    cr.set_source_surface(base, 0, 0)
    cr.paint()
    for it in items:
        if it.kind == "blur":
            apply_blur(surf, cr, it)
        else:
            draw_item(cr, it)
    surf.flush()
    return surf


def near_rect_outline(l, t, r, b, x, y, tol):
    if x < l - tol or x > r + tol or y < t - tol or y > b + tol:
        return False
    return abs(x - l) <= tol or abs(x - r) <= tol or abs(y - t) <= tol or abs(y - b) <= tol


def dist_point_segment(px, py, x0, y0, x1, y1):
    dx, dy = x1 - x0, y1 - y0
    ll = dx * dx + dy * dy
    if ll == 0:
        return math.hypot(px - x0, py - y0)
    t = max(0.0, min(1.0, ((px - x0) * dx + (py - y0) * dy) / ll))
    return math.hypot(px - (x0 + t * dx), py - (y0 + t * dy))


def snap_angle(ox, oy, x, y):
    """Endpunkt (x, y) auf das nächste 45°-Raster um (ox, oy) legen (Umschalt)."""
    dx, dy = x - ox, y - oy
    length = math.hypot(dx, dy)
    if length == 0:
        return x, y
    step = math.pi / 4
    ang = round(math.atan2(dy, dx) / step) * step
    return int(round(ox + length * math.cos(ang))), int(round(oy + length * math.sin(ang)))


def item_hit(it, x, y, tol):
    if it.kind == "number":
        return math.hypot(x - it.x0, y - it.y0) <= it.radius() + tol
    if it.kind in LINE_KINDS:
        extra = max(1.0, it.width) / 2.0 + (3.0 if it.kind == "arrow" else 0.0)
        return dist_point_segment(x, y, it.x0, it.y0, it.x1, it.y1) <= tol + extra
    l, t, r, b = it.box()
    if it.kind == "image":
        return l <= x <= r and t <= y <= b
    if it.kind == "text":
        return l - 2 <= x <= r + 2 and t - 2 <= y <= b + 2
    if it.kind in FLAT_KINDS:
        return l <= x <= r and t <= y <= b
    if it.kind == "rect":
        if it.filled:
            return l - tol <= x <= r + tol and t - tol <= y <= b + tol
        return near_rect_outline(l, t, r, b, x, y, tol + it.width / 2.0)
    # Ellipse
    a, bb = max((r - l) / 2.0, 0.5), max((b - t) / 2.0, 0.5)
    d = math.hypot((x - (l + r) / 2.0) / a, (y - (t + b) / 2.0) / bb)
    m = min(a, bb)
    if it.filled:
        return d <= 1 + tol / m
    return abs(d - 1) * m <= tol + it.width / 2.0


def hit_line_handle(it, x, y, zoom):
    """Griff am Start ('p0') oder Ende ('p1') einer Linie/eines Pfeils."""
    rad = HANDLE_PX / zoom
    if abs(x - it.x0) <= rad and abs(y - it.y0) <= rad:
        return "p0"
    if abs(x - it.x1) <= rad and abs(y - it.y1) <= rad:
        return "p1"
    return None


def draw_line_handles(cr, it, zoom):
    cr.save()
    cr.set_line_width(1.0 / zoom)
    cr.set_dash([4.0 / zoom, 3.0 / zoom])
    cr.set_source_rgba(0.1, 0.5, 1.0, 0.8)
    cr.move_to(it.x0, it.y0)
    cr.line_to(it.x1, it.y1)
    cr.stroke()
    cr.set_dash([])
    s = HANDLE_PX / zoom
    for hx, hy in ((it.x0, it.y0), (it.x1, it.y1)):
        cr.rectangle(hx - s / 2, hy - s / 2, s, s)
        cr.set_source_rgb(1, 1, 1)
        cr.fill_preserve()
        cr.set_source_rgb(0.1, 0.5, 1.0)
        cr.stroke()
    cr.restore()


def resize_box(box, flags, x, y):
    """Box über den Griff 'flags' (z. B. 'nw') auf den Punkt (x, y) ziehen."""
    l, t, r, b = box
    if "w" in flags:
        l = x
    if "e" in flags:
        r = x
    if "n" in flags:
        t = y
    if "s" in flags:
        b = y
    return min(l, r), min(t, b), max(l, r), max(t, b)


MAX_RESIZE_SIDE = 30000
MAX_RESIZE_PIXELS = 100000000


def size_for_width(ow, oh, w):
    """Neue (Breite, Höhe) bei fester Breite; Seitenverhältnis bleibt erhalten."""
    w = max(1, min(int(w), MAX_RESIZE_SIDE))
    return w, max(1, min(MAX_RESIZE_SIDE, int(round(w * oh / float(ow)))))


def size_for_height(ow, oh, h):
    """Neue (Breite, Höhe) bei fester Höhe; Seitenverhältnis bleibt erhalten."""
    h = max(1, min(int(h), MAX_RESIZE_SIDE))
    return max(1, min(MAX_RESIZE_SIDE, int(round(h * ow / float(oh))))), h


def resize_box_ratio(box, flags, x, y):
    """Wie resize_box, aber Eckgriffe behalten das Seitenverhältnis (Bilder)."""
    l, t, r, b = box
    w0, h0 = max(r - l, 1e-6), max(b - t, 1e-6)
    if len(flags) != 2:
        return resize_box(box, flags, x, y)
    ax = r if "w" in flags else l  # gegenüberliegende, feste Ecke
    ay = b if "n" in flags else t
    sx = abs(x - ax) / w0
    sy = abs(y - ay) / h0
    sc = max(sx, sy, 1e-3)
    nx = ax - w0 * sc if "w" in flags else ax + w0 * sc
    ny = ay - h0 * sc if "n" in flags else ay + h0 * sc
    return min(ax, nx), min(ay, ny), max(ax, nx), max(ay, ny)


def hit_handle_box(box, x, y, zoom):
    l, t, r, b = box
    rad = HANDLE_PX / zoom
    for name, fx, fy in HANDLES:
        hx, hy = l + fx * (r - l), t + fy * (b - t)
        if abs(x - hx) <= rad and abs(y - hy) <= rad:
            return name
    return None


def draw_box_frame(cr, box, zoom, handles=True):
    """Gestrichelter Rahmen mit Skaliergriffen."""
    l, t, r, b = box
    cr.save()
    cr.set_line_width(1.0 / zoom)
    cr.set_dash([4.0 / zoom, 3.0 / zoom])
    cr.set_source_rgba(0.1, 0.5, 1.0, 1.0)
    cr.rectangle(l, t, r - l, b - t)
    cr.stroke()
    cr.set_dash([])
    if handles:
        s = HANDLE_PX / zoom
        for _name, fx, fy in HANDLES:
            hx, hy = l + fx * (r - l), t + fy * (b - t)
            cr.rectangle(hx - s / 2, hy - s / 2, s, s)
            cr.set_source_rgb(1, 1, 1)
            cr.fill_preserve()
            cr.set_source_rgb(0.1, 0.5, 1.0)
            cr.stroke()
    cr.restore()


# --------------------------------------------------------------------------
# Einstellungen (bleiben zwischen Programmstarts erhalten)
# --------------------------------------------------------------------------

CONFIG_DIR = os.path.join(
    os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"), "screenshot_tool"
)
CONFIG_FILE = os.path.join(CONFIG_DIR, "settings.json")


def valid_rgba(v, fallback):
    """Farbe (4 Zahlen 0..1) prüfen, sonst Rückfallwert."""
    try:
        if isinstance(v, (list, tuple)) and len(v) == 4:
            vals = tuple(float(x) for x in v)
            if all(math.isfinite(x) for x in vals):
                return tuple(min(1.0, max(0.0, x)) for x in vals)
    except (TypeError, ValueError):
        pass
    return tuple(fallback)


def merge_styles(saved):
    """Gespeicherte Werkzeug-Einstellungen über die Standardwerte legen (mit Prüfung)."""
    styles = default_styles()
    if not isinstance(saved, dict):
        return styles
    for kind, st in styles.items():
        s = saved.get(kind)
        if not isinstance(s, dict):
            continue
        st["stroke"] = valid_rgba(s.get("stroke"), st["stroke"])
        st["fill"] = valid_rgba(s.get("fill"), st["fill"])
        tc_default = st["tcolor"]
        if kind == "text" and "tcolor" not in s:  # ältere Version: Textfarbe war 'stroke'
            tc_default = valid_rgba(s.get("stroke"), tc_default)
        st["tcolor"] = valid_rgba(s.get("tcolor"), tc_default)
        for flag in ("bold", "italic", "underline"):
            if isinstance(s.get(flag), bool):
                st[flag] = s[flag]
        if isinstance(s.get("filled"), bool):
            st["filled"] = s["filled"]
        w = s.get("width")
        if isinstance(w, (int, float)) and not isinstance(w, bool) and math.isfinite(w):
            st["width"] = int(max(0, min(50, w)))
        f = s.get("font")
        if isinstance(f, str) and f.strip():
            st["font"] = f.strip()[:200]
    return styles


def load_settings():
    try:
        with open(CONFIG_FILE, encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def save_settings(data):
    try:
        os.makedirs(CONFIG_DIR, exist_ok=True)
        tmp = CONFIG_FILE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(data, fh, indent=2, ensure_ascii=False)
        os.replace(tmp, CONFIG_FILE)
    except OSError as exc:
        print("Einstellungen konnten nicht gespeichert werden: %s" % exc, file=sys.stderr)


def update_settings(**values):
    """Einzelne Einstellungen ändern, alle übrigen bleiben in der Datei erhalten."""
    data = load_settings()
    data.update(values)
    save_settings(data)


def load_loupe_zoom():
    """Gespeicherte Zoomstufe der Lupe (2, 5, 10 oder 12), sonst Standard."""
    z = load_settings().get("loupe_zoom")
    ok = isinstance(z, int) and not isinstance(z, bool) and z in LOUPE_ZOOMS
    return z if ok else ZOOM


def reset_settings_file():
    try:
        os.remove(CONFIG_FILE)
    except FileNotFoundError:
        pass
    except OSError as exc:
        print("Einstellungen konnten nicht gelöscht werden: %s" % exc, file=sys.stderr)


# --------------------------------------------------------------------------
# .sset: ScreenShotEditorTool-Format (bearbeitbar)
#
# Eine .sset-Datei ist ein ZIP-Container (zur Not einfach in .zip umbenennen):
#   manifest.json   Format, Version, Größe, Zeitstempel
#   preview.png     das fertige Bild, genau wie beim normalen PNG-Speichern
#   base.png        Ausgangsbild OHNE Bearbeitungen (nach Zuschnitt/Leinwand)
#   images/N.png    eingefügte Bilder (ab Version 3), von items.json referenziert
#   items.json      alle Objekte in Zeichenreihenfolge (Rechteck, Ellipse, Text,
#                   Textmarker, Schwärzen, Verwischen) mit allen Eigenschaften
# --------------------------------------------------------------------------

SSET_VERSION = 3  # 2: Linie, Pfeil, Nummer, Textformat/Rahmen; 3: eingefügte Bilder (images/N.png)
SSET_MAX_IMAGE = 400 * 1024 * 1024
SSET_MAX_JSON = 20 * 1024 * 1024
ITEM_KINDS = (
    "rect",
    "ellipse",
    "line",
    "arrow",
    "text",
    "number",
    "highlight",
    "redact",
    "blur",
    "image",
)
SSET_MAX_IMAGES = 200
_IMG_NAME = re.compile(r"^images/[0-9]{1,6}\.png$")


def surface_from_pixbuf(pixbuf):
    """Pixbuf als undurchsichtige Bildfläche (Transparenz wird auf Weiß gelegt)."""
    w, h = pixbuf.get_width(), pixbuf.get_height()
    surf = cairo.ImageSurface(cairo.FORMAT_RGB24, w, h)
    cr = cairo.Context(surf)
    cr.set_source_rgb(1, 1, 1)
    cr.paint()
    Gdk.cairo_set_source_pixbuf(cr, pixbuf, 0, 0)
    cr.paint()
    surf.flush()
    return surf


def pixel_rgb(surface, x, y):
    """Farbe (r, g, b als 0..1) eines Bildpunkts einer RGB24/ARGB32-Fläche, sonst None."""
    if not (0 <= x < surface.get_width() and 0 <= y < surface.get_height()):
        return None
    surface.flush()
    o = y * surface.get_stride() + x * 4
    px = bytes(surface.get_data()[o : o + 4])
    if sys.byteorder == "little":
        b, g, r = px[0], px[1], px[2]
    else:
        r, g, b = px[1], px[2], px[3]
    return r / 255.0, g / 255.0, b / 255.0


def surface_argb(pixbuf):
    """Pixbuf als Bildfläche mit Transparenz (für eingefügte Bilder)."""
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, pixbuf.get_width(), pixbuf.get_height())
    cr = cairo.Context(surf)
    Gdk.cairo_set_source_pixbuf(cr, pixbuf, 0, 0)
    cr.paint()
    surf.flush()
    return surf


def set_item_image(it, png):
    """PNG-Bytes in ein Bild-Objekt laden (prüft das Bild)."""
    pb = pixbuf_from_bytes(png)
    if not (1 <= pb.get_width() <= MAX_PASTE_PX and 1 <= pb.get_height() <= MAX_PASTE_PX):
        raise ValueError("Eingefügtes Bild hat eine ungültige Größe.")
    it.png = png
    it.img = surface_argb(pb)


def pixbuf_from_bytes(data):
    loader = GdkPixbuf.PixbufLoader()
    try:
        loader.write(data)
        loader.close()
    except GLib.Error as exc:
        raise ValueError("Bild in der Datei ist beschädigt: %s" % exc.message)
    pb = loader.get_pixbuf()
    if pb is None:
        raise ValueError("Bild in der Datei konnte nicht gelesen werden.")
    return pb


def _num(v, lo=-1e7, hi=1e7):
    f = float(v)
    if not math.isfinite(f):
        raise ValueError("ungültige Zahl")
    return max(lo, min(hi, f))


def item_to_dict(it):
    return dict(
        kind=it.kind,
        x0=it.x0,
        y0=it.y0,
        x1=it.x1,
        y1=it.y1,
        stroke=list(it.stroke),
        fill=list(it.fill),
        tcolor=list(it.tcolor),
        filled=it.filled,
        width=it.width,
        font=it.font,
        bold=it.bold,
        italic=it.italic,
        underline=it.underline,
        text=it.text,
    )


def item_from_dict(d):
    if not isinstance(d, dict) or d.get("kind") not in ITEM_KINDS:
        raise ValueError("Ungültiges Objekt in der Datei.")
    try:
        stroke = valid_rgba(d.get("stroke"), (0.9, 0.1, 0.1, 1.0))
        style = dict(
            stroke=stroke,
            fill=valid_rgba(d.get("fill"), (0.9, 0.1, 0.1, 0.35)),
            tcolor=valid_rgba(d.get("tcolor"), stroke),  # Format 1: Textfarbe = stroke
            filled=bool(d.get("filled", False)),
            width=int(_num(d.get("width", 3), 0, 200)),
            font=(str(d.get("font") or "Sans 18"))[:200],
            bold=bool(d.get("bold", False)),
            italic=bool(d.get("italic", False)),
            underline=bool(d.get("underline", False)),
        )
        return Item(
            d["kind"],
            _num(d["x0"]),
            _num(d["y0"]),
            _num(d["x1"]),
            _num(d["y1"]),
            style,
            text=str(d.get("text", ""))[:100000],
        )
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError("Ungültiges Objekt in der Datei: %s" % exc)


def write_sset(path, preview_png, base_png, items, iw, ih):
    manifest = dict(
        format="sset",
        version=SSET_VERSION,
        app="ScreenShotEditorTool",
        width=iw,
        height=ih,
        items=len(items),
        created=datetime.datetime.now().isoformat(timespec="seconds"),
    )
    tmp = path + ".tmp"
    try:
        with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("manifest.json", json.dumps(manifest, indent=2))
            z.writestr("preview.png", preview_png, compress_type=zipfile.ZIP_STORED)
            z.writestr("base.png", base_png, compress_type=zipfile.ZIP_STORED)
            dicts, n = [], 0
            for i in items:
                d = item_to_dict(i)
                if i.kind == "image" and i.png:
                    n += 1
                    d["image"] = "images/%d.png" % n
                    z.writestr(d["image"], i.png, compress_type=zipfile.ZIP_STORED)
                dicts.append(d)
            z.writestr("items.json", json.dumps(dicts, indent=1, ensure_ascii=False))
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


def read_sset(path):
    """Liefert (Pixbuf des Ausgangsbildes, Liste der Objekte)."""
    try:
        with zipfile.ZipFile(path) as z:
            names = set(z.namelist())
            for need in ("manifest.json", "base.png", "items.json"):
                if need not in names:
                    raise ValueError("Keine gültige .sset-Datei (%s fehlt)." % need)

            def get(name, limit):
                if z.getinfo(name).file_size > limit:
                    raise ValueError("Datei zu groß (%s)." % name)
                return z.read(name)

            manifest = json.loads(get("manifest.json", SSET_MAX_JSON).decode("utf-8"))
            if not isinstance(manifest, dict) or manifest.get("format") != "sset":
                raise ValueError("Keine gültige .sset-Datei.")
            ver = manifest.get("version")
            if not isinstance(ver, int) or ver > SSET_VERSION:
                raise ValueError(
                    "Die Datei stammt aus einer neueren Programmversion (Format %s)." % ver
                )
            pixbuf = pixbuf_from_bytes(get("base.png", SSET_MAX_IMAGE))
            raw = json.loads(get("items.json", SSET_MAX_JSON).decode("utf-8"))
            if not isinstance(raw, list):
                raise ValueError("Keine gültige .sset-Datei (Objektliste fehlt).")
            items = [item_from_dict(d) for d in raw]
            nimg = 0
            for it, d in zip(items, raw):
                if it.kind != "image":
                    continue
                name = d.get("image")
                nimg += 1
                if (
                    nimg > SSET_MAX_IMAGES
                    or not isinstance(name, str)
                    or not _IMG_NAME.match(name)
                    or name not in names
                ):
                    raise ValueError("Eingefügtes Bild fehlt oder ist ungültig.")
                set_item_image(it, get(name, SSET_MAX_IMAGE))
    except zipfile.BadZipFile:
        raise ValueError("Keine gültige .sset-Datei.")
    except UnicodeDecodeError:
        raise ValueError("Keine gültige .sset-Datei (Text beschädigt).")
    return pixbuf, items


def load_any(path):
    """.sset (mit Objekten) oder ein normales Bild (ohne Objekte) laden."""
    if os.path.splitext(path)[1].lower() == ".sset":
        return read_sset(path)
    try:
        return GdkPixbuf.Pixbuf.new_from_file(path), []
    except GLib.Error as exc:
        raise ValueError("Bild konnte nicht geöffnet werden: %s" % exc.message)


# --------------------------------------------------------------------------
# Editor-Fenster
# --------------------------------------------------------------------------


PIPETTE_RESPONSE = 1001
LAYER_PANEL_W = 220

LAYER_NAMES = {
    "rect": "Rechteck",
    "ellipse": "Ellipse",
    "line": "Linie",
    "arrow": "Pfeil",
    "text": "Text",
    "number": "Nummerierung",
    "highlight": "Textmarker",
    "redact": "Schwärzen",
    "blur": "Verwischen",
    "image": "Eingefügtes Bild",
}
LAYER_ICONS = {"image": "paste"}  # sonst heißt das Icon wie die Objektart


def layer_label(it):
    """Anzeigename eines Objekts in der Ebenenübersicht."""
    name = LAYER_NAMES.get(it.kind, it.kind)
    if it.kind == "number":
        return "%s %s" % (name, it.text)
    if it.kind == "text":
        lines = (it.text or "").strip().splitlines()
        line = lines[0].strip() if lines else ""
        if len(line) > 22:
            line = line[:21] + "…"
        return "%s „%s“" % (name, line) if line else name
    return name


class ColorPickButton(Gtk.Button):
    """Farbbutton mit Farbdialog „Wählen Sie eine Farbe“, der eine Pipette enthält.

    Die Pipette übernimmt die Farbe eines Bildpunkts per Klick ins Bild (der Dialog bleibt
    dabei geöffnet). API wie Gtk.ColorButton: set_rgba/get_rgba/set_use_alpha, Signal color-set.
    """

    __gsignals__ = {"color-set": (GObject.SignalFlags.RUN_FIRST, None, ())}

    def __init__(self, editor):
        super().__init__()
        self.editor = editor
        self._rgba = Gdk.RGBA(0, 0, 0, 1)
        self._use_alpha = True
        self._dlg = None
        self.area = Gtk.DrawingArea()
        self.area.set_size_request(24, 16)
        self.area.connect("draw", self._draw)
        self.add(self.area)
        self.set_focus_on_click(False)
        self.connect("clicked", self._open)

    def set_use_alpha(self, on):
        self._use_alpha = bool(on)

    def set_rgba(self, rgba):
        self._rgba = rgba.copy()
        self.area.queue_draw()

    def get_rgba(self):
        return self._rgba.copy()

    def _draw(self, area, cr):
        w, h = area.get_allocated_width(), area.get_allocated_height()
        c = self._rgba
        if c.alpha < 1.0:  # Schachbrett zeigt Transparenz
            for i in range(0, w, 6):
                for j in range(0, h, 6):
                    g = 0.85 if (i // 6 + j // 6) % 2 else 1.0
                    cr.set_source_rgb(g, g, g)
                    cr.rectangle(i, j, 6, 6)
                    cr.fill()
        cr.set_source_rgba(c.red, c.green, c.blue, c.alpha)
        cr.rectangle(0, 0, w, h)
        cr.fill()
        cr.set_source_rgba(0.5, 0.5, 0.5, 0.9)
        cr.set_line_width(1)
        cr.rectangle(0.5, 0.5, w - 1, h - 1)
        cr.stroke()
        return False

    def _open(self, *_a):
        if self._dlg is not None:
            self._dlg.present()
            return
        dlg = Gtk.ColorChooserDialog(title="Wählen Sie eine Farbe", transient_for=self.editor)
        dlg.set_modal(False)  # Klicks ins Bild (Pipette) müssen möglich bleiben
        dlg.set_destroy_with_parent(True)
        dlg.set_use_alpha(self._use_alpha)
        dlg.set_rgba(self._rgba)
        pip = Gtk.Button()
        pip.add(self.editor._icon("pipette", 18))
        pip.set_tooltip_text("Pipette: Farbe per Klick aus dem Bild übernehmen")
        pip.set_focus_on_click(False)
        dlg.add_action_widget(pip, PIPETTE_RESPONSE)
        pip.show_all()
        self._dlg = dlg

        def picked(rgb):
            cur = dlg.get_rgba()
            dlg.set_rgba(Gdk.RGBA(rgb[0], rgb[1], rgb[2], cur.alpha))
            dlg.present()

        def on_response(d, resp):
            if resp == PIPETTE_RESPONSE:
                self.editor.start_pick(picked, d.present)
                return
            self.editor.cancel_pick()
            if resp == Gtk.ResponseType.OK:
                self._rgba = d.get_rgba()
                self.area.queue_draw()
                self.emit("color-set")
            d.destroy()
            self._dlg = None

        dlg.connect("response", on_response)
        dlg.show()


class Editor(Gtk.Window):
    # (Name, Icon, Tooltip)
    TOOLS = [
        ("select", "select", "Auswahl: Objekte auswählen, verschieben, skalieren (V)"),
        (
            "mark",
            "mark",
            "Markieren: Bereich aus dem Bild wählen, Strg+C kopiert nur diesen Bereich (M)",
        ),
        ("rect", "rect", "Rechteck / Quadrat mit Umschalt (R)"),
        ("ellipse", "ellipse", "Ellipse / Kreis mit Umschalt (E)"),
        ("line", "line", "Linie: ziehen, Umschalt = 45°-Raster (L)"),
        ("arrow", "arrow", "Pfeil: ziehen, Spitze am Ende, Umschalt = 45°-Raster (A)"),
        ("text", "text", "Textfeld mit Format, Rahmen und Füllung (T)"),
        ("number", "number", "Nummerierung: jeder Klick setzt den nächsten Zahlenkreis (N)"),
        ("highlight", "highlight", "Textmarker (H)"),
        ("redact", "redact", "Schwärzen: Bereich vollständig abdecken (S)"),
        ("blur", "blur", "Verwischen: Bereich verpixeln, Schrift unleserlich machen (B)"),
        ("crop", "crop", "Zuschneiden: Bereich aufziehen, Enter übernimmt (C)"),
    ]
    TOOL_KEYS = {
        Gdk.KEY_v: "select",
        Gdk.KEY_r: "rect",
        Gdk.KEY_e: "ellipse",
        Gdk.KEY_t: "text",
        Gdk.KEY_h: "highlight",
        Gdk.KEY_s: "redact",
        Gdk.KEY_b: "blur",
        Gdk.KEY_c: "crop",
        Gdk.KEY_m: "mark",
        Gdk.KEY_l: "line",
        Gdk.KEY_a: "arrow",
        Gdk.KEY_n: "number",
    }

    def __init__(self, pixbuf=None, scale=1.0, args=None, items=None, path=None):
        super().__init__(title="Screenshot-Editor")
        try:
            self.set_wmclass("screenshot-tool", "ScreenshotTool")  # Zuordnung in der Taskleiste
        except Exception:
            pass
        self.args = args
        self.empty = pixbuf is None  # Editor ohne Bild (Leerstart)
        if self.empty:
            self.surface = cairo.ImageSurface(cairo.FORMAT_RGB24, 800, 500)
            self.iw, self.ih = 800, 500
        else:
            self.surface = surface_from_pixbuf(pixbuf)
            self.iw, self.ih = pixbuf.get_width(), pixbuf.get_height()
        self.zoom = 1.0 / scale if scale and scale > 0 and not self.empty else 1.0

        self.items = items or []
        self.undo_stack = []
        self.redo_stack = []
        self.selected = None
        self.drag = None
        self.crop = None  # [l, t, r, b] des geplanten Zuschnitts
        self.mark = None  # [l, t, r, b] des markierten Bereichs (Werkzeug „Markieren“)
        self.pick = None  # Pipette aktiv: (bei_farbe, bei_abbruch)
        self._layer_sig = None  # zuletzt angezeigte Ebenenliste (Neuaufbau nur bei Änderung)
        self._layer_map = []  # Zeilenindex -> Objekt (None = Ebene 1, Screenshot)
        self._layers_busy = False
        self._updating = False
        self._comp = None
        self.next_number = 1  # Nummerierung beginnt immer bei 1
        self.gtk_clip_used = False
        self.dirty = False  # ungespeicherte Änderungen?
        self.doc_path = path  # geöffnete .sset-Datei

        # zuletzt verwendete Einstellungen laden
        cfg = load_settings()
        self.styles = merge_styles(cfg.get("styles"))
        tool = cfg.get("tool")
        self.tool = tool if tool in [t[0] for t in self.TOOLS] and tool != "crop" else "rect"
        self.canvas_fill = valid_rgba(cfg.get("canvas_fill"), (1.0, 1.0, 1.0, 1.0))
        last = cfg.get("last_dir")
        self.last_dir = last if isinstance(last, str) and os.path.isdir(last) else None

        self._icon_log = []  # (Image, Name, Größe) für die Neufärbung bei Themewechsel
        self.get_style_context().add_class("sst-editor")
        self.fg = theme_foreground(self)
        install_toolbar_css(self.fg)
        self.connect("style-updated", self._on_style_updated)
        try:
            self.sf = max(1, Gdk.Display.get_default().get_monitor(0).get_scale_factor())
        except Exception:
            self.sf = 1

        self._build_ui()
        self.connect("delete-event", self.on_delete)
        self.connect("key-press-event", self.on_key)
        self._fit_window()
        self.set_zoom(self.zoom)
        self._sync_widgets()
        self._update_undo_buttons()
        self._update_crop_btn()
        self._update_title()
        self._update_empty_state()
        if self.empty:
            self.say(
                "Noch kein Bild: Kamera-Symbol = neuer Screenshot, "
                "Ordner-Symbol = .sset-Datei oder Bild öffnen."
            )

    # -- Aufbau -----------------------------------------------------------

    def _icon(self, name, size=22):
        img = Gtk.Image.new_from_surface(make_icon(name, self.fg, size, self.sf))
        self._icon_log.append((img, name, size))
        return img

    def _on_style_updated(self, *_):
        """Theme oder Hell/Dunkel gewechselt: Icons und Button-Rahmen in der neuen Farbe."""
        fg = theme_foreground(self)
        if max(abs(a - b) for a, b in zip(fg, self.fg)) < 0.02:
            return
        self.fg = fg
        install_toolbar_css(fg)
        for img, name, size in self._icon_log:
            img.set_from_surface(make_icon(name, fg, size, self.sf))
        self._ic_linewidth = make_icon("linewidth", fg, 20, self.sf)
        self._ic_strength = make_icon("blur", fg, 20, self.sf)
        blur = getattr(self, "_width_blur", False)
        self.img_width.set_from_surface(self._ic_strength if blur else self._ic_linewidth)

    def _icon_button(self, icon, tip, cb):
        b = Gtk.Button()
        b.add(self._icon(icon))
        b.set_tooltip_text(tip)
        b.set_focus_on_click(False)
        b.connect("clicked", cb)
        return b

    def _color_button(self, tip):
        b = ColorPickButton(self)
        b.set_use_alpha(True)
        b.set_tooltip_text(tip)
        b.connect("color-set", self._on_prop_changed)
        return b

    def _build_ui(self):
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.add(root)

        # Zeile 1: Werkzeuge und Aktionen
        bar1 = Gtk.Box(spacing=2)
        bar1.set_margin_start(8)
        bar1.set_margin_end(8)
        bar1.set_margin_top(6)
        bar1.set_margin_bottom(3)
        root.pack_start(bar1, False, False, 0)

        def sep():
            return Gtk.Separator(orientation=Gtk.Orientation.VERTICAL)

        target = [bar1]  # Zeile, in die add() gerade packt

        def add(*widgets):
            for w in widgets:
                target[0].pack_start(w, False, False, 0)

        # Zeile 1: Kamera | Öffnen | Speichern (3x) | Kopieren, Einfügen | Zurück, Vor | Schließen
        # Zeile 2: Werkzeuge (Crop, Resize, Leinwand) | Löschen | Zoom
        self.btn_shot = self._icon_button(
            "camera",
            "Neuer Screenshot: Editor verschwindet, Bereich mit Fadenkreuz und "
            "Lupe wählen (Strg+N)",
            self.new_screenshot,
        )
        self.btn_open = self._icon_button(
            "open", ".sset-Datei oder Bild öffnen (Strg+O)", self.open_file
        )
        self.btn_save = self._icon_button(
            "save", "Schnellspeichern in Bilder/Screenshots (Strg+S)", self.quick_save
        )
        self.btn_saveas = self._icon_button(
            "saveas", "Speichern unter … (Strg+Umschalt+S)", self.save_as
        )
        self.btn_sset = self._icon_button(
            "sset",
            "Bearbeitbar speichern als .sset: PNG + alle Bearbeitungen (Strg+E)",
            self.save_editable,
        )
        self.btn_copy = self._icon_button(
            "copy",
            "In die Zwischenablage kopieren (Strg+C): markierten Bereich, sonst das ganze Bild",
            self.copy_clipboard,
        )
        self.btn_paste = self._icon_button(
            "paste",
            "Bild aus der Zwischenablage einfügen (Strg+V), danach verschiebbar und skalierbar",
            self.paste_image,
        )
        self.btn_undo = self._icon_button("undo", "Rückgängig (Strg+Z)", self.undo)
        self.btn_redo = self._icon_button("redo", "Wiederholen (Strg+Y)", self.redo)
        add(self.btn_shot, sep(), self.btn_open, sep())
        add(self.btn_save, self.btn_saveas, self.btn_sset, sep())
        add(self.btn_copy, self.btn_paste, sep(), self.btn_undo, self.btn_redo)
        self.btn_close = self._icon_button("close", "Editor schließen (Strg+Q)", self.close_editor)
        bar1.pack_end(self.btn_close, False, False, 0)  # ganz rechts am Ende von Zeile 1

        # Zeile 2: Werkzeuge, Löschen/Schließen, Zoom
        bar_tools = Gtk.Box(spacing=2)
        bar_tools.set_margin_start(8)
        bar_tools.set_margin_end(8)
        bar_tools.set_margin_bottom(3)
        root.pack_start(bar_tools, False, False, 0)
        target[0] = bar_tools

        self.tool_buttons = {}
        group = None
        for name, icon, tip in self.TOOLS:
            btn = Gtk.RadioButton.new_from_widget(group)
            if group is None:
                group = btn
            btn.set_mode(False)
            btn.add(self._icon(icon))
            btn.set_tooltip_text(tip)
            btn.set_focus_on_click(False)
            btn.connect("toggled", self._on_tool_toggled, name)
            self.tool_buttons[name] = btn
            add(btn)
            if name == "crop":  # direkt nach dem Crop-Werkzeug
                self.btn_crop_ok = self._icon_button(
                    "crop_ok", "Zuschnitt übernehmen (Enter)", self.apply_crop
                )
                self.btn_resize = self._icon_button(
                    "resize",
                    "Bild skalieren (Strg+R): Breite oder Höhe wählen, Seitenverhältnis bleibt",
                    self.resize_image,
                )
                self.btn_canvas = self._icon_button(
                    "canvas", "Leinwand erweitern (Füllfarbe wählbar)", self.expand_canvas
                )
                add(self.btn_crop_ok, self.btn_resize, self.btn_canvas)

        self.btn_delete = self._icon_button(
            "delete", "Ausgewähltes Objekt löschen (Entf)", self.delete_selected
        )
        self.btn_zoom_in = self._icon_button(
            "zoom_in", "Vergrößern (Strg+Mausrad)", lambda *a: self.set_zoom(self.zoom * 1.25)
        )
        self.btn_zoom_reset = Gtk.Button(label="100%")
        self.btn_zoom_reset.set_tooltip_text("Zoom auf 100 % zurücksetzen (Strg+0)")
        self.btn_zoom_reset.set_focus_on_click(False)
        self.btn_zoom_reset.connect("clicked", lambda *a: self.set_zoom(1.0))
        self.btn_zoom_out = self._icon_button(
            "zoom_out", "Verkleinern", lambda *a: self.set_zoom(self.zoom / 1.25)
        )
        add(sep(), self.btn_delete, sep())
        add(self.btn_zoom_in, self.btn_zoom_reset, self.btn_zoom_out)

        # Zeile 3: Eigenschaften
        bar2 = Gtk.Box(spacing=6)
        bar2.set_margin_start(8)
        bar2.set_margin_end(8)
        bar2.set_margin_bottom(6)
        root.pack_start(bar2, False, False, 0)

        pal = self._icon("palette", 20)
        pal.set_tooltip_text("Farbe")
        bar2.pack_start(pal, False, False, 0)
        self.w_color = self._color_button(
            "Linien-/Rahmenfarbe (bei Textmarker und Schwärzen: deren Farbe)"
        )
        bar2.pack_start(self.w_color, False, False, 0)

        self._ic_linewidth = make_icon("linewidth", self.fg, 20, self.sf)
        self._ic_strength = make_icon("blur", self.fg, 20, self.sf)
        self.img_width = Gtk.Image.new_from_surface(self._ic_linewidth)
        bar2.pack_start(self.img_width, False, False, 4)
        self.w_width = Gtk.SpinButton.new_with_range(0, 50, 1)
        self.w_width.connect("value-changed", self._on_prop_changed)
        bar2.pack_start(self.w_width, False, False, 0)

        self.w_filled = Gtk.ToggleButton()
        self.w_filled.add(self._icon("fill", 20))
        self.w_filled.set_tooltip_text("Fläche füllen")
        self.w_filled.set_focus_on_click(False)
        self.w_filled.connect("toggled", self._on_prop_changed)
        bar2.pack_start(self.w_filled, False, False, 4)
        self.w_fill = self._color_button("Füllfarbe (Transparenz einstellbar)")
        bar2.pack_start(self.w_fill, False, False, 0)

        tcol = self._icon("textcolor", 20)
        tcol.set_tooltip_text("Textfarbe bzw. Farbe der Zahl")
        bar2.pack_start(tcol, False, False, 4)
        self.w_tcolor = self._color_button("Textfarbe bzw. Farbe der Zahl")
        bar2.pack_start(self.w_tcolor, False, False, 0)

        fnt = self._icon("font", 20)
        fnt.set_tooltip_text("Schrift")
        bar2.pack_start(fnt, False, False, 4)
        self.w_font = Gtk.FontButton()
        self.w_font.set_title("Schriftart wählen")
        self.w_font.set_tooltip_text("Alle auf dem System installierten Schriftarten")
        self.w_font.connect("font-set", self._on_prop_changed)
        bar2.pack_start(self.w_font, False, False, 0)
        self.w_bold = self._format_toggle("<b>B</b>", "Fett")
        self.w_italic = self._format_toggle("<i>I</i>", "Kursiv")
        self.w_underline = self._format_toggle("<u>U</u>", "Unterstrichen")
        for b in (self.w_bold, self.w_italic, self.w_underline):
            bar2.pack_start(b, False, False, 0)

        num = self._icon("number", 20)
        num.set_tooltip_text("Nächste Zahl der Nummerierung")
        bar2.pack_start(num, False, False, 8)
        self.w_number = Gtk.SpinButton.new_with_range(0, 9999, 1)
        self.w_number.set_value(1)
        self.w_number.set_tooltip_text(
            "Nächste Zahl (Startzahl frei wählbar, steigt mit jedem Klick um 1)"
        )
        self.w_number.connect("value-changed", self._on_number_changed)
        bar2.pack_start(self.w_number, False, False, 0)

        self.btn_reset = self._icon_button(
            "reset", "Gespeicherte Einstellungen auf Standard zurücksetzen", self.reset_settings
        )
        bar2.pack_end(self.btn_reset, False, False, 0)  # bündig mit „Schließen“ (Zeile 1)

        # Zeichenfläche
        self.canvas = Gtk.DrawingArea()
        self.canvas.set_can_focus(True)
        self.canvas.add_events(
            Gdk.EventMask.BUTTON_PRESS_MASK
            | Gdk.EventMask.BUTTON_RELEASE_MASK
            | Gdk.EventMask.POINTER_MOTION_MASK
            | Gdk.EventMask.SCROLL_MASK
            | Gdk.EventMask.SMOOTH_SCROLL_MASK
        )
        self.canvas.connect("draw", self.on_draw)
        self.canvas.connect("button-press-event", self.on_press)
        self.canvas.connect("button-release-event", self.on_release)
        self.canvas.connect("motion-notify-event", self.on_motion)
        self.canvas.connect("scroll-event", self.on_scroll)
        self.canvas.connect("realize", lambda *a: self._update_cursor())
        scrolled = self.scrolled = Gtk.ScrolledWindow()
        scrolled.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        scrolled.add(self.canvas)
        body = Gtk.Box(spacing=0)
        root.pack_start(body, True, True, 0)
        body.pack_start(scrolled, True, True, 0)
        body.pack_start(Gtk.Separator(orientation=Gtk.Orientation.VERTICAL), False, False, 0)

        # Ebenenübersicht rechts: oben die neueste Ebene, unten Ebene 1 (Screenshot)
        panel = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        panel.set_size_request(LAYER_PANEL_W, -1)
        title = Gtk.Label(xalign=0)
        title.set_markup("<b>Ebenen</b>")
        title.set_margin_start(10)
        title.set_margin_top(8)
        title.set_margin_bottom(6)
        panel.pack_start(title, False, False, 0)
        self.btn_layer_up = self._icon_button(
            "layer_up",
            "Ausgewählte Ebene nach oben (Strg+Bild↑)",
            lambda *a: self.move_selected_layer(1),
        )
        self.btn_layer_down = self._icon_button(
            "layer_down",
            "Ausgewählte Ebene nach unten (Strg+Bild↓)",
            lambda *a: self.move_selected_layer(-1),
        )
        hint = Gtk.Label(label="Ebenen Reihenfolge ändern: ↑ ↓", xalign=0)
        hint.set_margin_start(10)
        hint.set_margin_bottom(4)
        hint.get_style_context().add_class("dim-label")
        panel.pack_start(hint, False, False, 0)
        self.layer_list = Gtk.ListBox()
        self.layer_list.set_selection_mode(Gtk.SelectionMode.SINGLE)
        self.layer_list.set_can_focus(False)
        self.layer_list.connect("row-selected", self._on_layer_selected)
        lsw = Gtk.ScrolledWindow()
        lsw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        lsw.add(self.layer_list)
        panel.pack_start(lsw, True, True, 0)
        lbtns = Gtk.Box(spacing=4)
        lbtns.set_margin_start(6)
        lbtns.set_margin_end(6)
        lbtns.set_margin_top(4)
        lbtns.set_margin_bottom(6)
        lbtns.pack_start(self.btn_layer_up, False, False, 0)
        lbtns.pack_start(self.btn_layer_down, False, False, 0)
        panel.pack_start(lbtns, False, False, 0)
        body.pack_start(panel, False, False, 0)

        # Statuszeile
        status = Gtk.Box(spacing=12)
        status.set_margin_start(8)
        status.set_margin_end(8)
        status.set_margin_top(3)
        status.set_margin_bottom(4)
        self.msg_label = Gtk.Label(xalign=0)
        self.pos_label = Gtk.Label(xalign=1)
        status.pack_start(self.msg_label, True, True, 0)
        status.pack_end(self.pos_label, False, False, 0)
        root.pack_end(status, False, False, 0)
        self.pos_label.set_text("%d × %d px" % (self.iw, self.ih))
        self.msg_label.set_text(
            "Werkzeug wählen und im Bild ziehen. Mauszeiger über Symbole = Hilfe."
        )

        # erst jetzt, wenn alle Widgets existieren (löst _on_tool_toggled aus)
        self.tool_buttons[self.tool].set_active(True)

    def _fit_window(self):
        display = Gdk.Display.get_default()
        try:
            mon = display.get_primary_monitor() or display.get_monitor(0)
            wa = mon.get_workarea()
            mw, mh = wa.width, wa.height
        except Exception:
            mw, mh = 1280, 800
        w = int(min(max(self.iw * self.zoom + 20 + LAYER_PANEL_W, 980), mw * 0.92))
        h = int(min(max(self.ih * self.zoom + 180, 420), mh * 0.92))
        self.set_default_size(w, h)

    # -- Zustand: Werkzeug, Eigenschaften ----------------------------------

    def _on_tool_toggled(self, btn, name):
        if not btn.get_active():
            return
        self.tool = name
        self.persist_settings()
        if name != "select":
            self.selected = None
        if name != "crop":
            self.crop = None
        if name != "mark":
            self.mark = None
        self.drag = None
        self._update_cursor()
        self._sync_widgets()
        self._update_crop_btn()
        if name == "crop":
            self.say("Zuschneiden: Bereich aufziehen, mit Enter übernehmen, Esc = verwerfen.")
        elif name == "mark":
            self.say(
                "Markieren: Bereich aufziehen, Strg+C kopiert ihn, Strg+V fügt ihn ein, "
                "Esc = aufheben."
            )
        self.touch()

    def set_tool(self, name):
        self.tool_buttons[name].set_active(True)

    def _update_cursor(self):
        win = self.canvas.get_window()
        if win is None:
            return
        name = {"select": "default", "text": "text"}.get(self.tool, "crosshair")
        win.set_cursor(Gdk.Cursor.new_from_name(Gdk.Display.get_default(), name))

    def _target_kind(self):
        if self.empty:
            return None
        if self.selected is not None:
            return self.selected.kind
        return self.tool if self.tool not in ("select", "crop", "mark") else None

    def _sync_widgets(self):
        """Werkzeugleiste an das ausgewählte Objekt bzw. das Werkzeug anpassen."""
        self._refresh_layers()
        kind = self._target_kind()
        self._updating = True
        try:
            if kind:
                src = (
                    self.selected
                    if self.selected is not None
                    else SimpleNamespace(**self.styles[kind])
                )
                self.w_color.set_rgba(Gdk.RGBA(*src.stroke))
                self.w_fill.set_rgba(Gdk.RGBA(*src.fill))
                self.w_tcolor.set_rgba(Gdk.RGBA(*src.tcolor))
                self.w_filled.set_active(src.filled)
                self.w_width.set_value(src.width)
                self.w_font.set_font(src.font)
                self.w_bold.set_active(src.bold)
                self.w_italic.set_active(src.italic)
                self.w_underline.set_active(src.underline)
            shape = kind in ("rect", "ellipse")
            textlike = kind in ("text", "number")
            linelike = kind in LINE_KINDS
            blur = kind == "blur"
            self.w_color.set_sensitive(kind is not None and not blur and kind != "image")
            self.w_width.set_sensitive(shape or textlike or linelike or blur)
            self.w_filled.set_sensitive(shape or textlike)
            self.w_fill.set_sensitive(shape or textlike)
            self.w_tcolor.set_sensitive(textlike)
            self.w_font.set_sensitive(textlike)
            for w in (self.w_bold, self.w_italic, self.w_underline):
                w.set_sensitive(kind == "text")
            self.w_number.set_sensitive(self.tool == "number" and not self.empty)
            self._width_blur = blur
            self.img_width.set_from_surface(self._ic_strength if blur else self._ic_linewidth)
            tip = (
                "Stärke (Blockgröße in Pixeln)"
                if blur
                else "Linien-/Rahmenbreite in Pixeln (0 = kein Rahmen)"
            )
            self.w_width.set_tooltip_text(tip)
            self.img_width.set_tooltip_text(tip)
            self.btn_delete.set_sensitive(self.selected is not None)
        finally:
            self._updating = False

    def _on_prop_changed(self, *_a):
        if self._updating:
            return
        kind = self._target_kind()
        if kind is None:
            return
        c, f, tc = self.w_color.get_rgba(), self.w_fill.get_rgba(), self.w_tcolor.get_rgba()
        vals = dict(
            stroke=(c.red, c.green, c.blue, c.alpha),
            fill=(f.red, f.green, f.blue, f.alpha),
            tcolor=(tc.red, tc.green, tc.blue, tc.alpha),
            filled=self.w_filled.get_active(),
            width=int(self.w_width.get_value()),
            font=self.w_font.get_font(),
            bold=self.w_bold.get_active(),
            italic=self.w_italic.get_active(),
            underline=self.w_underline.get_active(),
        )
        if kind == "blur":
            vals = dict(width=vals["width"])  # nur die Stärke betrifft Verwischen
        self.styles[kind].update(vals)
        self.persist_settings()
        if self.selected is not None:
            self.push_undo()
            for k, v in vals.items():
                setattr(self.selected, k, v)
        self.touch()

    def _format_toggle(self, markup, tip):
        b = Gtk.ToggleButton()
        lab = Gtk.Label()
        lab.set_markup(markup)
        b.add(lab)
        b.set_tooltip_text(tip)
        b.set_focus_on_click(False)
        b.connect("toggled", self._on_prop_changed)
        return b

    def _on_number_changed(self, *_a):
        self.next_number = int(self.w_number.get_value())

    def place_number(self, x, y):
        """Nummerierungspunkt setzen; die Zahl für den nächsten Klick steigt um 1."""
        n = int(self.w_number.get_value())
        it = Item("number", x, y, x, y, self.styles["number"], text=str(n))
        self.push_undo()
        self.items.append(it)
        self.selected = it
        self.w_number.set_value(n + 1)
        self._sync_widgets()
        # gedrückt halten und ziehen verschiebt den eben gesetzten Punkt
        self.drag = dict(mode="move", start=(x, y), last=(x, y), pushed=True)
        self.touch()

    def _update_crop_btn(self):
        self.btn_crop_ok.set_sensitive(self.crop is not None)

    # -- Darstellung ---------------------------------------------------------

    def touch(self):
        """Inhalt hat sich geändert: Bild neu zusammensetzen und zeichnen."""
        self._comp = None
        self.canvas.queue_draw()
        self._refresh_layers()

    def _refresh_layers(self):
        """Ebenenliste neu aufbauen, aber nur wenn sich Objekte, Namen oder Auswahl ändern."""
        lst = getattr(self, "layer_list", None)
        if lst is None:
            return
        self._update_layer_buttons()
        if self._layers_busy:
            return
        rows = []
        if not self.empty:
            for i in range(len(self.items) - 1, -1, -1):
                it = self.items[i]
                rows.append((i + 2, layer_label(it), LAYER_ICONS.get(it.kind, it.kind), it))
            rows.append((1, "Screenshot", "camera", None))
        sel = self.selected
        sig = (tuple((n, lbl, id(it)) for n, lbl, _i, it in rows), id(sel) if sel else None)
        if sig == self._layer_sig:
            return
        self._layer_sig = sig
        self._layers_busy = True  # Auswahl-Signale beim Aufbau ignorieren
        try:
            for child in lst.get_children():
                lst.remove(child)
            self._layer_map = [it for _n, _l, _i, it in rows]
            for num, label, icon, it in rows:
                row = Gtk.ListBoxRow()
                row.set_can_focus(False)
                box = Gtk.Box(spacing=6)
                box.set_margin_start(8)
                box.set_margin_end(6)
                box.set_margin_top(3)
                box.set_margin_bottom(3)
                box.pack_start(self._icon(icon, 16), False, False, 0)
                lab = Gtk.Label(label="Ebene %d: %s" % (num, label), xalign=0)
                lab.set_ellipsize(Pango.EllipsizeMode.END)
                box.pack_start(lab, True, True, 0)
                row.add(box)
                lst.add(row)
                if it is not None and it is sel:
                    lst.select_row(row)
            lst.show_all()
        finally:
            self._layers_busy = False

    def _item_index(self, it):
        for i, x in enumerate(self.items):
            if x is it:
                return i
        return -1

    def _update_layer_buttons(self):
        i = self._item_index(self.selected) if self.selected is not None else -1
        self.btn_layer_up.set_sensitive(0 <= i < len(self.items) - 1)
        self.btn_layer_down.set_sensitive(i > 0)

    def move_layer(self, src, dst):
        """Objekt src (Index in items) an die Stelle dst setzen; dst < 0 = ganz nach unten.

        Höherer Index = weiter oben. Das Objekt übernimmt die Position von dst, die übrigen
        rücken nach. Rückgängig-fähig.
        """
        n = len(self.items)
        dst = 0 if dst < 0 else min(dst, n - 1)
        if not 0 <= src < n or src == dst:
            return False
        self.push_undo()
        self.items.insert(dst, self.items.pop(src))
        self.touch()
        return True

    def move_selected_layer(self, step):
        """Ausgewählte Ebene um eine Stelle nach oben (+1) oder unten (-1) schieben."""
        if self.empty or self.selected is None:
            return
        i = self._item_index(self.selected)
        if i < 0 or not 0 <= i + step < len(self.items):
            return
        self.move_layer(i, i + step)
        self.say("Ebene verschoben: jetzt Ebene %d." % (i + step + 2))

    def _focus_canvas(self):
        """Tastaturfokus auf die Zeichenfläche setzen, ohne die Ansicht zu verschieben.

        Der Viewport des ScrolledWindow scrollt beim ersten Fokus automatisch an den Anfang
        der (größeren) Zeichenfläche. Die Bildlaufposition wird deshalb gemerkt und danach
        wiederhergestellt.
        """
        ha, va = self.scrolled.get_hadjustment(), self.scrolled.get_vadjustment()
        h, v = ha.get_value(), va.get_value()
        self.canvas.grab_focus()
        if ha.get_value() != h:
            ha.set_value(h)
        if va.get_value() != v:
            va.set_value(v)

    def _on_layer_selected(self, _lb, row):
        """Klick auf eine Ebene wählt das Objekt im Bild aus."""
        if self._layers_busy or row is None or self.empty:
            return
        idx = row.get_index()
        if not 0 <= idx < len(self._layer_map):
            return
        it = self._layer_map[idx]
        self._layers_busy = True
        try:
            if it is not self.selected:
                if it is not None:
                    self.set_tool("select")  # setzt die Auswahl bei Werkzeugwechsel zurück
                self.selected = it
                self._sync_widgets()
                self.touch()
            self._focus_canvas()
        finally:
            self._layers_busy = False
        GLib.idle_add(self._refresh_layers)  # erst nach dem Signal neu aufbauen

    def get_comp(self):
        if self._comp is None:
            self._comp = compose(self.surface, self.iw, self.ih, self.items)
        return self._comp

    # -- Undo / Redo (Objekte + Bild, damit auch Zuschnitt rückgängig geht) --

    def snapshot(self):
        # die Bildfläche wird nie verändert, nur ersetzt -> keine Kopie nötig
        return dict(items=copy.deepcopy(self.items), surface=self.surface, iw=self.iw, ih=self.ih)

    def restore(self, snap):
        self.items = snap["items"]
        self.surface = snap["surface"]
        self.iw, self.ih = snap["iw"], snap["ih"]
        self.selected = None
        self.drag = None
        self.crop = None
        self.mark = None
        self._sync_widgets()
        self._update_undo_buttons()
        self._update_crop_btn()
        self.pos_label.set_text("%d × %d px" % (self.iw, self.ih))
        self.set_zoom(self.zoom)
        self.touch()

    def push_undo(self):
        self.dirty = True
        self.undo_stack.append(self.snapshot())
        del self.undo_stack[:-100]
        self.redo_stack.clear()
        self._update_undo_buttons()

    def undo(self, *_a):
        if not self.undo_stack:
            return
        self.redo_stack.append(self.snapshot())
        self.restore(self.undo_stack.pop())

    def redo(self, *_a):
        if not self.redo_stack:
            return
        self.undo_stack.append(self.snapshot())
        self.restore(self.redo_stack.pop())

    def _update_undo_buttons(self):
        self.btn_undo.set_sensitive(bool(self.undo_stack))
        self.btn_redo.set_sensitive(bool(self.redo_stack))

    def delete_selected(self, *_a):
        if self.selected is None:
            return
        self.push_undo()
        self.items = [i for i in self.items if i is not self.selected]
        self.selected = None
        self._sync_widgets()
        self.touch()

    # -- Zuschneiden und Leinwand erweitern -----------------------------------

    def apply_crop(self, *_a):
        if self.empty or not self.crop:
            return
        l, t, r, b = self.crop
        w, h = r - l, b - t
        if w < 1 or h < 1:
            return
        self.push_undo()
        new = cairo.ImageSurface(cairo.FORMAT_RGB24, w, h)
        cr = cairo.Context(new)
        cr.set_source_surface(self.surface, -l, -t)
        cr.paint()
        self.surface = new
        self.iw, self.ih = w, h
        for it in self.items:  # Objekte bleiben editierbar, nur verschoben
            it.move(-l, -t)
        self.crop = None
        self.mark = None
        self.selected = None
        self._update_crop_btn()
        self._sync_widgets()
        self.set_zoom(self.zoom)
        self.pos_label.set_text("%d × %d px" % (self.iw, self.ih))
        self.say("Zugeschnitten auf %d × %d px." % (w, h))
        self.touch()

    def expand_canvas(self, *_a):
        if self._need_image():
            return
        dlg = Gtk.Dialog(title="Leinwand erweitern", transient_for=self, modal=True)
        dlg.add_button("Abbrechen", Gtk.ResponseType.CANCEL)
        dlg.add_button("OK", Gtk.ResponseType.OK)
        dlg.set_default_response(Gtk.ResponseType.OK)
        grid = Gtk.Grid(column_spacing=10, row_spacing=8)
        grid.set_border_width(12)
        spins = {}
        for row, (key, label) in enumerate(
            (("l", "Links:"), ("t", "Oben:"), ("r", "Rechts:"), ("b", "Unten:"))
        ):
            sp = Gtk.SpinButton.new_with_range(0, 10000, 1)
            sp.set_activates_default(True)
            grid.attach(Gtk.Label(label=label, xalign=0), 0, row, 1, 1)
            grid.attach(sp, 1, row, 1, 1)
            grid.attach(Gtk.Label(label="px", xalign=0), 2, row, 1, 1)
            spins[key] = sp
        grid.attach(Gtk.Label(label="Füllfarbe:", xalign=0), 0, 4, 1, 1)
        cb = Gtk.ColorButton()
        cb.set_rgba(Gdk.RGBA(*self.canvas_fill))
        cb.set_tooltip_text("Farbe der neuen Fläche")
        grid.attach(cb, 1, 4, 2, 1)
        info = Gtk.Label(xalign=0)
        grid.attach(info, 0, 5, 3, 1)

        def vals():
            return {k: int(s.get_value()) for k, s in spins.items()}

        def update(*_a):
            v = vals()
            info.set_text(
                "Neue Größe: %d × %d px" % (self.iw + v["l"] + v["r"], self.ih + v["t"] + v["b"])
            )

        for s in spins.values():
            s.connect("value-changed", update)
        update()
        dlg.get_content_area().add(grid)
        dlg.show_all()
        resp = dlg.run()
        v = vals()
        c = cb.get_rgba()
        dlg.destroy()
        if resp != Gtk.ResponseType.OK or not any(v.values()):
            return

        self.canvas_fill = (c.red, c.green, c.blue, 1.0)
        self.persist_settings()
        nw, nh = self.iw + v["l"] + v["r"], self.ih + v["t"] + v["b"]
        if nw * nh > 100000000:
            self.error("Die neue Größe ist zu groß (maximal 100 Megapixel).")
            return
        self.push_undo()
        new = cairo.ImageSurface(cairo.FORMAT_RGB24, nw, nh)
        cr = cairo.Context(new)
        cr.set_source_rgb(*self.canvas_fill[:3])
        cr.paint()
        cr.set_source_surface(self.surface, v["l"], v["t"])
        cr.paint()
        self.surface = new
        self.iw, self.ih = nw, nh
        for it in self.items:
            it.move(v["l"], v["t"])
        self.crop = None
        self.mark = None
        self.selected = None
        self._update_crop_btn()
        self._sync_widgets()
        self.set_zoom(self.zoom)
        self.pos_label.set_text("%d × %d px" % (self.iw, self.ih))
        self.say("Leinwand erweitert auf %d × %d px." % (nw, nh))
        self.touch()

    def resize_image(self, *_a):
        """Bild samt Objekten neu skalieren (größer oder kleiner, Seitenverhältnis bleibt)."""
        if self._need_image():
            return
        ow, oh = self.iw, self.ih
        dlg = Gtk.Dialog(title="Bild skalieren", transient_for=self, modal=True)
        dlg.add_button("Abbrechen", Gtk.ResponseType.CANCEL)
        dlg.add_button("OK", Gtk.ResponseType.OK)
        dlg.set_default_response(Gtk.ResponseType.OK)
        grid = Gtk.Grid(column_spacing=10, row_spacing=8)
        grid.set_border_width(12)
        sp_w = Gtk.SpinButton.new_with_range(1, MAX_RESIZE_SIDE, 1)
        sp_h = Gtk.SpinButton.new_with_range(1, MAX_RESIZE_SIDE, 1)
        sp_p = Gtk.SpinButton.new_with_range(0.1, 1000, 1)
        sp_p.set_digits(1)
        for sp in (sp_w, sp_h, sp_p):
            sp.set_activates_default(True)
        sp_w.set_value(ow)
        sp_h.set_value(oh)
        sp_p.set_value(100)
        rows = (("Breite:", sp_w, "px"), ("Höhe:", sp_h, "px"), ("Maßstab:", sp_p, "%"))
        for row, (label, sp, unit) in enumerate(rows):
            grid.attach(Gtk.Label(label=label, xalign=0), 0, row, 1, 1)
            grid.attach(sp, 1, row, 1, 1)
            grid.attach(Gtk.Label(label=unit, xalign=0), 2, row, 1, 1)
        info = Gtk.Label(xalign=0)
        grid.attach(info, 0, 3, 3, 1)
        busy = [False]

        def show(w, h, p):
            busy[0] = True
            sp_w.set_value(w)
            sp_h.set_value(h)
            sp_p.set_value(p)
            busy[0] = False
            info.set_text("Alt: %d × %d px   Neu: %d × %d px" % (ow, oh, w, h))

        def on_w(*_a):
            if not busy[0]:
                w, h = size_for_width(ow, oh, int(sp_w.get_value()))
                show(w, h, 100.0 * w / ow)

        def on_h(*_a):
            if not busy[0]:
                w, h = size_for_height(ow, oh, int(sp_h.get_value()))
                show(w, h, 100.0 * w / ow)

        def on_p(*_a):
            if not busy[0]:
                p = sp_p.get_value()
                w, h = size_for_width(ow, oh, int(round(ow * p / 100.0)))
                show(w, h, p)

        sp_w.connect("value-changed", on_w)
        sp_h.connect("value-changed", on_h)
        sp_p.connect("value-changed", on_p)
        show(ow, oh, 100.0)
        dlg.get_content_area().add(grid)
        dlg.show_all()
        resp = dlg.run()
        nw, nh = int(sp_w.get_value()), int(sp_h.get_value())
        dlg.destroy()
        if resp != Gtk.ResponseType.OK or (nw, nh) == (ow, oh):
            return
        if nw * nh > MAX_RESIZE_PIXELS:
            self.error("Die neue Größe ist zu groß (maximal 100 Megapixel).")
            return
        pb = Gdk.pixbuf_get_from_surface(self.surface, 0, 0, ow, oh)
        if pb is None:
            self.error("Das Bild konnte nicht skaliert werden.")
            return
        interp = GdkPixbuf.InterpType.HYPER if nw < ow else GdkPixbuf.InterpType.BILINEAR
        scaled = pb.scale_simple(nw, nh, interp)
        if scaled is None:
            self.error("Nicht genug Speicher zum Skalieren.")
            return
        self.push_undo()
        self.surface = surface_from_pixbuf(scaled)
        self.iw, self.ih = nw, nh
        fx, fy = nw / float(ow), nh / float(oh)
        for it in self.items:
            it.scale(fx, fy)
        self.crop = None
        self.mark = None
        self.selected = None
        self._update_crop_btn()
        self._sync_widgets()
        self.set_zoom(self.zoom)
        self.pos_label.set_text("%d × %d px" % (self.iw, self.ih))
        self.say("Skaliert von %d × %d auf %d × %d px." % (ow, oh, nw, nh))
        self.touch()

    # -- Zoom --------------------------------------------------------------

    def set_zoom(self, z):
        self.zoom = max(0.1, min(z, 10.0))
        self.canvas.set_size_request(int(self.iw * self.zoom), int(self.ih * self.zoom))
        self.btn_zoom_reset.set_label("%d%%" % round(self.zoom * 100))
        self.canvas.queue_resize()
        self.canvas.queue_draw()

    def on_scroll(self, _w, ev):
        if not ev.state & Gdk.ModifierType.CONTROL_MASK:
            return False
        if ev.direction == Gdk.ScrollDirection.UP:
            f = 1.25
        elif ev.direction == Gdk.ScrollDirection.DOWN:
            f = 1 / 1.25
        elif ev.direction == Gdk.ScrollDirection.SMOOTH and ev.delta_y != 0:
            f = 1.25 if ev.delta_y < 0 else 1 / 1.25
        else:
            return False
        self.set_zoom(self.zoom * f)
        return True

    # -- Maus ---------------------------------------------------------------

    def _pt(self, ev):
        """Ereigniskoordinaten -> ganze Bildpixel."""
        return int(math.floor(ev.x / self.zoom)), int(math.floor(ev.y / self.zoom))

    def _clamp(self, x, y):
        return max(0, min(self.iw, x)), max(0, min(self.ih, y))

    def hit_item(self, x, y):
        tol = HIT_PX / self.zoom
        for it in reversed(self.items):
            if item_hit(it, x, y, tol):
                return it
        return None

    def on_press(self, _w, ev):
        self._focus_canvas()
        if self.empty:
            return
        x, y = self._pt(ev)

        if self.pick is not None:  # Pipette: Klick wählt die Farbe, Rechtsklick bricht ab
            if ev.type == Gdk.EventType.BUTTON_PRESS and ev.button in (1, 3):
                on_pick, on_cancel = self.pick
                rgb = pixel_rgb(self.get_comp(), x, y) if ev.button == 1 else None
                self.cancel_pick()
                if rgb is not None:
                    on_pick(rgb)
                else:
                    on_cancel()
            return

        if ev.type == Gdk.EventType._2BUTTON_PRESS and ev.button == 1:
            it = self.hit_item(x, y)
            if it is not None and it.kind in ("text", "number"):
                self.drag = None
                self.selected = it
                self._sync_widgets()
                self.edit_text(it)
            return
        if ev.type != Gdk.EventType.BUTTON_PRESS:
            return
        if ev.button == 3:
            self.set_tool("select")
            return
        if ev.button != 1:
            return

        # Zuschneiden / Markieren: Rahmen aufziehen / anpassen / verschieben
        if self.tool in ("crop", "mark"):
            attr = "crop" if self.tool == "crop" else "mark"
            x, y = self._clamp(x, y)
            cur = getattr(self, attr)
            if cur:
                box = tuple(cur)
                h = hit_handle_box(box, x, y, self.zoom)
                if h:
                    self.drag = dict(mode="boxresize", attr=attr, handle=h, box=box)
                    return
                if box[0] <= x <= box[2] and box[1] <= y <= box[3]:
                    self.drag = dict(mode="boxmove", attr=attr, start=(x, y), box=box)
                    return
            setattr(self, attr, None)
            self.drag = dict(mode="boxnew", attr=attr, start=(x, y))
            self._update_crop_btn()
            self.touch()
            return

        # Griff des ausgewählten Objekts (bei jedem Werkzeug)
        sel = self.selected
        if sel is not None and sel.kind in LINE_KINDS:
            h = hit_line_handle(sel, x, y, self.zoom)
            if h:
                self.drag = dict(mode="lineend", handle=h, pushed=False)
                return
        elif sel is not None and sel.kind not in ("text", "number"):
            h = hit_handle_box(sel.box(), x, y, self.zoom)
            if h:
                self.drag = dict(mode="resize", handle=h, box=sel.box(), pushed=False)
                return

        # Auswahlwerkzeug: auswählen / verschieben
        if self.tool == "select":
            it = self.hit_item(x, y)
            self.selected = it
            self._sync_widgets()
            if it is not None:
                self.drag = dict(mode="move", start=(x, y), last=(x, y), pushed=False)
            self.touch()
            return

        # Textwerkzeug
        if self.tool == "text":
            it = self.hit_item(x, y)
            if it is not None and it.kind == "text":
                self.selected = it
                self._sync_widgets()
                self.edit_text(it)
            else:
                self.new_text(x, y)
            return

        # Nummerierung: jeder Klick setzt einen Zahlenkreis
        if self.tool == "number":
            self.place_number(x, y)
            return

        # Formen, Linie, Pfeil, Textmarker, Schwärzen, Verwischen aufziehen
        it = Item(self.tool, x, y, x, y, self.styles[self.tool])
        self.selected = None
        self.drag = dict(mode="create", item=it, added=False)
        self.touch()

    def on_motion(self, _w, ev):
        if self.empty:
            return
        x, y = self._pt(ev)
        d = self.drag
        if d is None:
            self.pos_label.set_text("X %d  Y %d   |   %d × %d px" % (x, y, self.iw, self.ih))
            return
        shift = bool(ev.state & Gdk.ModifierType.SHIFT_MASK)
        mode = d["mode"]

        if mode == "create":
            it = d["item"]
            if not d["added"]:
                self.push_undo()
                self.items.append(it)
                d["added"] = True
            if it.kind in LINE_KINDS:
                if shift:
                    x, y = snap_angle(it.x0, it.y0, x, y)
                it.x1, it.y1 = x, y
                self.pos_label.set_text("%d px" % round(math.hypot(x - it.x0, y - it.y0)))
            else:
                dx, dy = x - it.x0, y - it.y0
                if shift:
                    s = max(abs(dx), abs(dy))
                    dx = s if dx >= 0 else -s
                    dy = s if dy >= 0 else -s
                it.x1, it.y1 = it.x0 + dx, it.y0 + dy
                self.pos_label.set_text("%d × %d px" % (abs(dx), abs(dy)))
        elif mode == "move" and self.selected is not None:
            dx, dy = x - d["last"][0], y - d["last"][1]
            if dx or dy:
                if not d["pushed"]:
                    self.push_undo()  # Zustand vor der ersten Verschiebung
                    d["pushed"] = True
                self.selected.move(dx, dy)
                d["last"] = (x, y)
        elif mode == "resize" and self.selected is not None:
            if not d["pushed"]:
                self.push_undo()
                d["pushed"] = True
            it = self.selected
            if it.kind == "image" and not shift:  # Umschalt = frei verzerren
                it.x0, it.y0, it.x1, it.y1 = resize_box_ratio(d["box"], d["handle"], x, y)
            else:
                it.x0, it.y0, it.x1, it.y1 = resize_box(d["box"], d["handle"], x, y)
        elif mode == "lineend" and self.selected is not None:
            if not d["pushed"]:
                self.push_undo()
                d["pushed"] = True
            it = self.selected
            if d["handle"] == "p0":
                if shift:
                    x, y = snap_angle(it.x1, it.y1, x, y)
                it.x0, it.y0 = x, y
            else:
                if shift:
                    x, y = snap_angle(it.x0, it.y0, x, y)
                it.x1, it.y1 = x, y
        elif mode in ("boxnew", "boxresize", "boxmove"):
            attr = d["attr"]
            if mode == "boxnew":
                x, y = self._clamp(x, y)
                sx, sy = d["start"]
                box = [min(sx, x), min(sy, y), max(sx, x), max(sy, y)]
            elif mode == "boxresize":
                x, y = self._clamp(x, y)
                box = list(resize_box(d["box"], d["handle"], x, y))
            else:
                l, t, r, b = d["box"]
                dx = max(-l, min(self.iw - r, x - d["start"][0]))
                dy = max(-t, min(self.ih - b, y - d["start"][1]))
                box = [l + dx, t + dy, r + dx, b + dy]
            setattr(self, attr, box)
            self.pos_label.set_text(
                "%s: %d × %d px"
                % ("Zuschnitt" if attr == "crop" else "Auswahl", box[2] - box[0], box[3] - box[1])
            )
        self.touch()

    def on_release(self, _w, ev):
        d = self.drag
        self.drag = None
        if d is None or ev.button != 1:
            return
        if d["mode"] == "create":
            it = d["item"]
            if not d["added"]:
                return
            l, t, r, b = it.box()
            if it.kind in LINE_KINDS:
                tiny = math.hypot(it.x1 - it.x0, it.y1 - it.y0) < 3
            else:
                tiny = (r - l) < 3 and (b - t) < 3
            if tiny:
                # versehentlicher Klick: verwerfen
                self.items.remove(it)
                if self.undo_stack:
                    self.undo_stack.pop()
                self._update_undo_buttons()
            else:
                if it.kind not in LINE_KINDS:  # Start/Ende der Linie bleiben erhalten
                    it.x0, it.y0, it.x1, it.y1 = l, t, r, b
                self.selected = it
                self._sync_widgets()
        elif d["mode"].startswith("box"):
            box = getattr(self, d["attr"])
            if box and (box[2] - box[0] < 4 or box[3] - box[1] < 4):
                setattr(self, d["attr"], None)
            self._update_crop_btn()
        self.pos_label.set_text("%d × %d px" % (self.iw, self.ih))
        self.touch()

    # -- Text ---------------------------------------------------------------

    def ask_text(self, initial=""):
        dlg = Gtk.Dialog(title="Text", transient_for=self, modal=True)
        dlg.add_button("Abbrechen", Gtk.ResponseType.CANCEL)
        dlg.add_button("OK", Gtk.ResponseType.OK)
        dlg.set_default_response(Gtk.ResponseType.OK)
        tv = Gtk.TextView()
        tv.get_buffer().set_text(initial)
        tv.set_left_margin(6)
        tv.set_right_margin(6)
        tv.set_top_margin(4)
        tv.set_bottom_margin(4)
        sw = Gtk.ScrolledWindow()
        sw.set_size_request(420, 130)
        sw.set_shadow_type(Gtk.ShadowType.IN)
        sw.add(tv)
        hint = Gtk.Label(label="Enter = OK · Umschalt+Enter = neue Zeile", xalign=0)
        area = dlg.get_content_area()
        area.set_spacing(6)
        area.set_border_width(10)
        area.pack_start(sw, True, True, 0)
        area.pack_start(hint, False, False, 0)

        def on_tv_key(_w, ev):
            if (
                ev.keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter)
                and not ev.state & Gdk.ModifierType.SHIFT_MASK
            ):
                dlg.response(Gtk.ResponseType.OK)
                return True
            return False

        tv.connect("key-press-event", on_tv_key)
        dlg.show_all()
        tv.grab_focus()
        resp = dlg.run()
        buf = tv.get_buffer()
        text = buf.get_text(buf.get_start_iter(), buf.get_end_iter(), True)
        dlg.destroy()
        if resp == Gtk.ResponseType.OK and text.strip():
            return text
        return None

    def new_text(self, x, y):
        text = self.ask_text("")
        if text is None:
            return
        self.push_undo()
        it = Item("text", x, y, x, y, self.styles["text"], text=text)
        self.items.append(it)
        self.selected = it
        self._sync_widgets()
        self.touch()

    def edit_text(self, it):
        text = self.ask_text(it.text)
        if text is None or text == it.text:
            return
        self.push_undo()
        it.text = text
        self.touch()

    # -- Zeichnen -----------------------------------------------------------

    def on_draw(self, _w, cr):
        z = self.zoom
        cr.set_source_rgb(0.20, 0.21, 0.23)
        cr.paint()

        if self.empty:
            alloc = self.canvas.get_allocation()
            layout = PangoCairo.create_layout(cr)
            layout.set_font_description(Pango.FontDescription.from_string("Sans 15"))
            layout.set_alignment(Pango.Alignment.CENTER)
            layout.set_width(alloc.width * Pango.SCALE)
            layout.set_text(
                "Noch kein Bild\n\n"
                "Kamera-Symbol (Strg+N): neuen Screenshot aufnehmen\n"
                "Ordner-Symbol (Strg+O): .sset-Datei oder Bild öffnen\n"
                "Strg+V: Bild aus der Zwischenablage einfügen",
                -1,
            )
            _tw, th = layout.get_pixel_size()
            cr.set_source_rgba(1, 1, 1, 0.75)
            cr.move_to(0, max(0, (alloc.height - th) / 2.0))
            PangoCairo.show_layout(cr, layout)
            return False

        cr.scale(z, z)
        cr.set_source_surface(self.get_comp(), 0, 0)
        cr.get_source().set_filter(cairo.FILTER_NEAREST if z > 1 else cairo.FILTER_GOOD)
        cr.paint()

        if self.selected is not None:
            it = self.selected
            l, t, r, b = it.box()
            if it.kind in ("text", "number"):
                pad = 2 / z
                draw_box_frame(cr, (l - pad, t - pad, r + pad, b + pad), z, handles=False)
            elif it.kind in LINE_KINDS:
                draw_line_handles(cr, it, z)
            else:
                draw_box_frame(cr, (l, t, r, b), z)

        for attr in ("crop", "mark"):
            box = getattr(self, attr)
            if not box:
                continue
            l, t, r, b = box
            cr.save()
            if attr == "crop":  # Zuschnitt: Rest abdunkeln
                cr.set_source_rgba(0, 0, 0, 0.55)
                cr.rectangle(0, 0, self.iw, self.ih)
                cr.rectangle(l, t, r - l, b - t)
                cr.set_fill_rule(cairo.FILL_RULE_EVEN_ODD)
            else:  # Markierung: Bereich leicht blau tönen
                cr.set_source_rgba(0.2, 0.5, 1.0, 0.15)
                cr.rectangle(l, t, r - l, b - t)
            cr.fill()
            cr.restore()
            draw_box_frame(cr, (l, t, r, b), z)
            cr.save()
            cr.select_font_face("monospace", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
            cr.set_font_size(13.0 / z)
            label = "%d × %d" % (r - l, b - t)
            ty = t + 16.0 / z if t > 20.0 / z else b - 6.0 / z
            for ox, col in ((1.0 / z, (0, 0, 0)), (0, (1, 1, 1))):
                cr.set_source_rgb(*col)
                cr.move_to(l + 6.0 / z + ox, ty + ox)
                cr.show_text(label)
            cr.restore()
        return False

    # -- Tastatur -----------------------------------------------------------

    def on_key(self, _w, ev):
        focus = self.get_focus()
        typing = isinstance(focus, Gtk.Editable)
        ctrl = bool(ev.state & Gdk.ModifierType.CONTROL_MASK)
        shift = bool(ev.state & Gdk.ModifierType.SHIFT_MASK)
        key = Gdk.keyval_to_lower(ev.keyval)

        if ctrl:
            if key == Gdk.KEY_z:
                (self.redo if shift else self.undo)()
            elif key == Gdk.KEY_y:
                self.redo()
            elif key == Gdk.KEY_c and not typing:
                self.copy_clipboard()
            elif key == Gdk.KEY_v and not typing:
                self.paste_image()
            elif key == Gdk.KEY_r and not typing:
                self.resize_image()
            elif ev.keyval == Gdk.KEY_Page_Up and not typing:
                self.move_selected_layer(1)
            elif ev.keyval == Gdk.KEY_Page_Down and not typing:
                self.move_selected_layer(-1)
            elif key == Gdk.KEY_s:
                (self.save_as if shift else self.quick_save)()
            elif key == Gdk.KEY_n:
                self.new_screenshot()
            elif key == Gdk.KEY_o:
                self.open_file()
            elif key == Gdk.KEY_e:
                self.save_editable()
            elif key in (Gdk.KEY_q, Gdk.KEY_w):
                self.close_editor()
            elif key in (Gdk.KEY_plus, Gdk.KEY_equal, Gdk.KEY_KP_Add):
                self.set_zoom(self.zoom * 1.25)
            elif key in (Gdk.KEY_minus, Gdk.KEY_KP_Subtract):
                self.set_zoom(self.zoom / 1.25)
            elif key in (Gdk.KEY_0, Gdk.KEY_KP_0):
                self.set_zoom(1.0)
            else:
                return False
            return True

        if typing:
            return False

        if ev.keyval == Gdk.KEY_Escape and self.tool == "mark" and self.mark:
            self.mark = None
            self.pos_label.set_text("%d × %d px" % (self.iw, self.ih))
            self.touch()
        elif ev.keyval == Gdk.KEY_Escape:
            self.crop = None
            self.mark = None
            self.selected = None
            self._update_crop_btn()
            self.set_tool("select")
            self._sync_widgets()
            self.touch()
        elif ev.keyval in (Gdk.KEY_Delete, Gdk.KEY_BackSpace):
            self.delete_selected()
        elif key in self.TOOL_KEYS:
            self.set_tool(self.TOOL_KEYS[key])
        elif ev.keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter):
            if self.tool == "crop" and self.crop:
                self.apply_crop()
            elif self.selected is not None and self.selected.kind in ("text", "number"):
                self.edit_text(self.selected)
        elif ev.keyval in (Gdk.KEY_Left, Gdk.KEY_Right, Gdk.KEY_Up, Gdk.KEY_Down):
            if self.selected is None:
                return False
            step = 10 if shift else 1
            dx = {Gdk.KEY_Left: -step, Gdk.KEY_Right: step}.get(ev.keyval, 0)
            dy = {Gdk.KEY_Up: -step, Gdk.KEY_Down: step}.get(ev.keyval, 0)
            self.push_undo()
            self.selected.move(dx, dy)
            self.touch()
        else:
            return False
        return True

    # -- Export: Zwischenablage / Speichern ----------------------------------

    def render(self):
        """Bild samt aller Objekte als Pixbuf (in Originalauflösung)."""
        return Gdk.pixbuf_get_from_surface(self.get_comp(), 0, 0, self.iw, self.ih)

    def say(self, text):
        self.msg_label.set_text(text)

    def _clipboard_pixbuf(self):
        """Bild aus der Zwischenablage (Gtk, sonst xclip, sonst kopierte Bilddatei)."""
        cb = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
        pb = cb.wait_for_image()
        if pb is None:
            out = clipboard_tool_paste()
            if out:
                try:
                    pb = pixbuf_from_bytes(out)
                except ValueError:
                    pb = None
        if pb is None:  # z. B. Datei im Dateimanager kopiert
            try:
                for uri in cb.wait_for_uris() or []:
                    path = GLib.filename_from_uri(uri)[0]
                    pb = GdkPixbuf.Pixbuf.new_from_file(path)
                    break
            except (GLib.Error, TypeError, ValueError, OSError):
                pb = None
        return pb

    def paste_image(self, *_a):
        """Bild aus der Zwischenablage einfügen: als Objekt, frei verschieb- und skalierbar."""
        pb = self._clipboard_pixbuf()
        if pb is None:
            self.say("In der Zwischenablage befindet sich kein Bild.")
            return
        w, h = pb.get_width(), pb.get_height()
        if not (1 <= w <= MAX_PASTE_PX and 1 <= h <= MAX_PASTE_PX):
            self.error("Das Bild in der Zwischenablage ist zu groß (%d × %d px)." % (w, h))
            return
        if self.empty:  # Leerstart: Bild wird zur Arbeitsfläche
            self.doc_path = None
            self.load_document(pb, [])
            self.dirty = True
            self._update_title()
            self.set_tool("select")
            self.say("Bild eingefügt (%d × %d px)." % (w, h))
            return
        ok, png = pb.save_to_bufferv("png", [], [])
        if not ok:
            self.error("Das Bild konnte nicht verarbeitet werden.")
            return
        it = Item("image", 0, 0, w, h, default_styles()["rect"])
        try:
            set_item_image(it, png)
        except ValueError as exc:
            self.error(str(exc))
            return
        sc = min(1.0, self.iw / float(w), self.ih / float(h))  # größer als Leinwand: einpassen
        w, h = max(1, int(round(w * sc))), max(1, int(round(h * sc)))
        z = self.zoom
        ha, va = self.scrolled.get_hadjustment(), self.scrolled.get_vadjustment()
        cx = (ha.get_value() + ha.get_page_size() / 2.0) / z  # Mitte des sichtbaren Bereichs
        cy = (va.get_value() + va.get_page_size() / 2.0) / z
        x = int(max(0, min(self.iw - w, cx - w / 2.0)))
        y = int(max(0, min(self.ih - h, cy - h / 2.0)))
        it.x0, it.y0, it.x1, it.y1 = x, y, x + w, y + h
        self.push_undo()
        self.items.append(it)
        self.set_tool("select")
        self.selected = it
        self._sync_widgets()
        self.touch()
        self.say(
            "Bild eingefügt (%d × %d px): ziehen = verschieben, Griffe = Größe "
            "(Umschalt = frei verzerren)." % (w, h)
        )

    def _mark_box(self):
        """Markierter Bereich als ganze Pixel (l, t, r, b) innerhalb des Bildes, sonst None."""
        if not self.mark:
            return None
        l, t, r, b = (int(round(v)) for v in self.mark)
        l, t = max(0, l), max(0, t)
        r, b = min(self.iw, r), min(self.ih, b)
        return (l, t, r, b) if r - l >= 1 and b - t >= 1 else None

    def start_pick(self, on_pick, on_cancel):
        """Pipette starten: der nächste Klick ins Bild liefert die Farbe."""
        if self.empty:
            self.say("Noch kein Bild vorhanden: Pipette braucht ein Bild.")
            on_cancel()
            return
        self.pick = (on_pick, on_cancel)
        win = self.canvas.get_window()
        if win is not None:
            win.set_cursor(Gdk.Cursor.new_from_name(Gdk.Display.get_default(), "crosshair"))
        self.say("Pipette: Klick ins Bild übernimmt die Farbe, Rechtsklick bricht ab.")

    def cancel_pick(self):
        if self.pick is not None:
            self.pick = None
            self._update_cursor()

    def copy_clipboard(self, *_a):
        if self._need_image():
            return
        region = self._mark_box()
        if region:  # markierter Bereich statt ganzem Bild
            l, t, r, b = region
            pb = Gdk.pixbuf_get_from_surface(self.get_comp(), l, t, r - l, b - t)
            what = "Auswahl"
        else:
            pb = self.render()
            what = "Bild"
        if pb is None:
            self.error("Kopieren fehlgeschlagen.")
            return
        ok, buf = pb.save_to_bufferv("png", [], [])
        if not (ok and clipboard_tool_copy(buf)):
            cb = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
            cb.set_image(pb)
            cb.store()
            self.gtk_clip_used = True
        self.say(
            "%s in die Zwischenablage kopiert (%d × %d px)."
            % (what, pb.get_width(), pb.get_height())
        )

    def _write(self, path):
        if self._need_image():
            return None
        ext = os.path.splitext(path)[1].lower()
        if not ext:
            path += ".png"
            ext = ".png"
        if ext == ".sset":
            return self._write_sset(path)
        fmt = {".jpg": "jpeg", ".jpeg": "jpeg", ".bmp": "bmp", ".tif": "tiff", ".tiff": "tiff"}.get(
            ext, "png"
        )
        pb = self.render()
        try:
            if fmt == "jpeg":
                pb.savev(path, "jpeg", ["quality"], ["95"])
            else:
                pb.savev(path, fmt, [], [])
        except GLib.Error as exc:
            self.error("Speichern fehlgeschlagen: %s" % exc.message)
            return None
        self.dirty = False
        self.say("Gespeichert: %s" % path)
        notify("Screenshot gespeichert", "%s\n%d × %d Pixel" % (path, self.iw, self.ih))
        print(path)
        return path

    def _write_sset(self, path):
        """Bearbeitbar speichern: fertiges PNG + Ausgangsbild + alle Objekte."""
        if self._need_image():
            return None
        try:
            _ok, preview = self.render().save_to_bufferv("png", [], [])
            base = Gdk.pixbuf_get_from_surface(self.surface, 0, 0, self.iw, self.ih)
            _ok, base_png = base.save_to_bufferv("png", [], [])
            write_sset(path, preview, base_png, self.items, self.iw, self.ih)
        except (OSError, ValueError, GLib.Error) as exc:
            self.error("Speichern fehlgeschlagen: %s" % getattr(exc, "message", exc))
            return None
        self.dirty = False
        self.doc_path = path
        self._update_title()
        self.say("Bearbeitbar gespeichert: %s" % path)
        notify(
            "Screenshot gespeichert (bearbeitbar)", "%s\n%d × %d Pixel" % (path, self.iw, self.ih)
        )
        print(path)
        return path

    def quick_save(self, *_a):
        self.last_dir = pictures_dir(self.args.dir)
        self._write(os.path.join(self.last_dir, default_filename()))

    FORMATS = (
        ("png", "PNG-Bild (*.png)", ["*.png"]),
        ("jpg", "JPEG-Bild (*.jpg)", ["*.jpg", "*.jpeg"]),
        ("bmp", "BMP-Bild (*.bmp)", ["*.bmp"]),
        ("sset", "Bearbeitbar: ScreenShotEditor (*.sset)", ["*.sset"]),
    )

    def save_as(self, *_a, ext="png"):
        dlg = Gtk.FileChooserDialog(
            title="Speichern unter", transient_for=self, action=Gtk.FileChooserAction.SAVE
        )
        dlg.add_buttons("Abbrechen", Gtk.ResponseType.CANCEL, "Speichern", Gtk.ResponseType.ACCEPT)
        dlg.set_do_overwrite_confirmation(True)
        dlg.set_current_folder(self.last_dir or pictures_dir(self.args.dir))
        by_label = {}
        filters = {}
        for key, label, pats in self.FORMATS:
            flt = Gtk.FileFilter()
            flt.set_name(label)
            for p in pats:
                flt.add_pattern(p)
            dlg.add_filter(flt)
            by_label[label] = key
            filters[key] = flt
        dlg.set_filter(filters[ext])
        dlg.set_current_name(default_filename(ext))

        def chosen_key():
            flt = dlg.get_filter()
            return by_label.get(flt.get_name() if flt else "", "png")

        def on_filter_changed(*_x):
            stem = os.path.splitext(dlg.get_current_name() or default_filename())[0]
            dlg.set_current_name("%s.%s" % (stem, chosen_key()))

        dlg.connect("notify::filter", on_filter_changed)
        if dlg.run() == Gtk.ResponseType.ACCEPT:
            path = dlg.get_filename()
            key = chosen_key()
            dlg.destroy()
            if not os.path.splitext(path)[1]:
                path += "." + key
            self.last_dir = os.path.dirname(path)
            self.persist_settings()
            self._write(path)
        else:
            dlg.destroy()

    def save_editable(self, *_a):
        """Bearbeitbar als .sset speichern (öffnet 'Speichern unter' mit .sset)."""
        self.save_as(ext="sset")

    # -- Öffnen ---------------------------------------------------------------

    def open_file(self, *_a):
        if self.dirty and not self.confirm(
            "Es gibt Änderungen, die noch nicht gespeichert sind.\n"
            "Trotzdem eine andere Datei öffnen?"
        ):
            return
        dlg = Gtk.FileChooserDialog(
            title="Öffnen", transient_for=self, action=Gtk.FileChooserAction.OPEN
        )
        dlg.add_buttons("Abbrechen", Gtk.ResponseType.CANCEL, "Öffnen", Gtk.ResponseType.ACCEPT)
        dlg.set_current_folder(self.last_dir or pictures_dir(self.args.dir))
        for label, pats in (
            ("Bearbeitbar und Bilder", ["*.sset", "*.png", "*.jpg", "*.jpeg", "*.bmp"]),
            ("ScreenShotEditor (*.sset)", ["*.sset"]),
            ("Bilder", ["*.png", "*.jpg", "*.jpeg", "*.bmp"]),
        ):
            flt = Gtk.FileFilter()
            flt.set_name(label)
            for p in pats:
                flt.add_pattern(p)
            dlg.add_filter(flt)
        path = dlg.get_filename() if dlg.run() == Gtk.ResponseType.ACCEPT else None
        dlg.destroy()
        if path:
            self.last_dir = os.path.dirname(path)
            self.open_path(path)

    def open_path(self, path):
        try:
            pixbuf, items = load_any(path)
        except (OSError, ValueError) as exc:
            self.error("Öffnen fehlgeschlagen: %s" % exc)
            return
        is_sset = os.path.splitext(path)[1].lower() == ".sset"
        self.load_document(pixbuf, items)
        self.doc_path = path if is_sset else None
        self._update_title()
        self.say("Geöffnet: %s (%d Objekte)" % (path, len(items)))

    def load_document(self, pixbuf, items, zoom=1.0):
        self.surface = surface_from_pixbuf(pixbuf)
        self.iw, self.ih = pixbuf.get_width(), pixbuf.get_height()
        self.items = items
        self.undo_stack.clear()
        self.redo_stack.clear()
        self.selected = None
        self.drag = None
        self.crop = None
        self.mark = None
        self.dirty = False
        self.empty = False
        self._update_empty_state()
        self._update_undo_buttons()
        self._update_crop_btn()
        self._sync_widgets()
        self.pos_label.set_text("%d × %d px" % (self.iw, self.ih))
        self.set_zoom(zoom)
        self.touch()

    def _update_title(self):
        name = os.path.basename(self.doc_path) if self.doc_path else ""
        self.set_title("Screenshot-Editor – %s" % name if name else "Screenshot-Editor")

    # -- Leerzustand und neuer Screenshot aus dem Editor ----------------------------

    def _need_image(self):
        if self.empty:
            self.say("Noch kein Bild vorhanden: erst Screenshot aufnehmen oder Datei öffnen.")
            return True
        return False

    def _update_empty_state(self):
        on = not self.empty
        self._refresh_layers()
        for w in [
            self.btn_save,
            self.btn_saveas,
            self.btn_sset,
            self.btn_copy,
            self.btn_canvas,
            self.btn_resize,
        ] + list(self.tool_buttons.values()):
            w.set_sensitive(on)
        self._sync_widgets()

    def new_screenshot(self, *_a):
        """Editor ausblenden, Bereich mit Fadenkreuz + Lupe wählen, Editor wieder zeigen."""
        if self.dirty and not self.confirm(
            "Es gibt Änderungen, die noch nicht gespeichert sind.\n"
            "Trotzdem einen neuen Screenshot aufnehmen?"
        ):
            return
        self._win_geom = (self.get_position(), self.get_size())
        self.hide()
        # unter Wayland braucht der Desktop etwas länger, bis das Fenster wirklich weg ist
        GLib.timeout_add(HIDE_DELAY_MS * (2 if is_wayland() else 1), self._start_capture)

    def _start_capture(self):
        try:
            pixbuf, w, h, scale = capture_screen()
        except SystemExit as exc:
            self._restore_window()
            self.error(str(exc.code or "Bildschirmaufnahme fehlgeschlagen."))
            return False
        run_overlay(pixbuf, w, h, scale, lambda res: self._capture_done(res, scale))
        return False

    def _capture_done(self, result, scale):
        self._restore_window()
        if result is not None:
            self.load_document(result, [], zoom=1.0 / scale if scale > 0 else 1.0)
            self.doc_path = None
            self._update_title()
            self.say("Neuer Screenshot: %d × %d px" % (self.iw, self.ih))

    def _restore_window(self):
        (x, y), (w, h) = self._win_geom
        self.show_all()
        self.move(x, y)
        self.resize(w, h)
        self.present()

    # -- Einstellungen ----------------------------------------------------------

    def persist_settings(self):
        update_settings(  # mischt in die Datei, damit z. B. loupe_zoom erhalten bleibt
            version=1,
            styles=self.styles,
            tool=self.tool,
            canvas_fill=list(self.canvas_fill),
            last_dir=self.last_dir,
        )

    def reset_settings(self, *_a):
        if not self.confirm(
            "Alle gespeicherten Einstellungen (Farben, Linienbreite, Füllung, "
            "Schrift, Verwischstärke …) auf die Standardwerte zurücksetzen?\n"
            "Bereits gezeichnete Objekte bleiben unverändert."
        ):
            return
        self.styles = default_styles()
        self.canvas_fill = (1.0, 1.0, 1.0, 1.0)
        self.last_dir = None
        reset_settings_file()
        self._sync_widgets()
        self.say("Einstellungen auf Standard zurückgesetzt.")

    def confirm(self, text):
        dlg = Gtk.MessageDialog(
            transient_for=self,
            modal=True,
            message_type=Gtk.MessageType.QUESTION,
            buttons=Gtk.ButtonsType.YES_NO,
            text=text,
        )
        resp = dlg.run()
        dlg.destroy()
        return resp == Gtk.ResponseType.YES

    def error(self, text):
        self.say(text)
        dlg = Gtk.MessageDialog(
            transient_for=self,
            modal=True,
            message_type=Gtk.MessageType.ERROR,
            buttons=Gtk.ButtonsType.OK,
            text=text,
        )
        dlg.run()
        dlg.destroy()

    # -- Beenden ---------------------------------------------------------------

    def close_editor(self, *_a):
        if not self.on_delete():
            self.destroy()

    def on_delete(self, *_a):
        """True = Fenster nur verstecken (Zwischenablage ohne xclip am Leben halten)."""
        self.persist_settings()
        if self.gtk_clip_used and clipboard_tool() is None:
            self.hide()
            keep_alive_until_clipboard_changes(Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD))
            return True
        Gtk.main_quit()
        return False


# --------------------------------------------------------------------------
# Installation: Menüeintrag, Programm-Icon, .sset-Dateityp (nur im Benutzerordner)
# --------------------------------------------------------------------------

ICON_SIZES = (16, 22, 24, 32, 48, 64, 128, 256)


def desktop_quote(s):
    """Pfad für die Exec-Zeile einer .desktop-Datei quoten."""
    if any(ch in s for ch in " \t\n\"'\\<>~|&;$*?#()`"):
        s = s.replace("\\", "\\\\\\\\").replace('"', '\\"').replace("`", "\\`").replace("$", "\\$")
        return '"%s"' % s
    return s


def desktop_entry(script):
    q = desktop_quote(script)
    return (
        "[Desktop Entry]\n"
        "Type=Application\n"
        "Name=Screenshot-Tool\n"
        "GenericName=Screenshot-Editor\n"
        "Comment=Pixelgenaue Screenshots aufnehmen und bearbeiten\n"
        "Exec=python3 %s --editor %%f\n"
        "Icon=screenshot-tool\n"
        "Terminal=false\n"
        "Categories=Graphics;Utility;\n"
        "MimeType=application/x-sset;\n"
        "StartupWMClass=ScreenshotTool\n"
        "Actions=capture;\n"
        "\n"
        "[Desktop Action capture]\n"
        "Name=Neuer Screenshot\n"
        "Exec=python3 %s\n" % (q, q)
    )


MIME_XML = """<?xml version="1.0" encoding="UTF-8"?>
<mime-info xmlns="http://www.freedesktop.org/standards/shared-mime-info">
  <mime-type type="application/x-sset">
    <comment>ScreenShotEditor file</comment>
    <comment xml:lang="de">ScreenShotEditor-Datei (bearbeitbarer Screenshot)</comment>
    <glob pattern="*.sset"/>
  </mime-type>
</mime-info>
"""


def _data_home():
    return os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")


def _refresh_caches(data):
    for cmd in (
        ["update-mime-database", os.path.join(data, "mime")],
        ["update-desktop-database", os.path.join(data, "applications")],
        ["gtk-update-icon-cache", "-f", "-t", os.path.join(data, "icons", "hicolor")],
    ):
        if shutil.which(cmd[0]):
            subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def install_launcher():
    data = _data_home()
    script = os.path.abspath(__file__)
    for s in ICON_SIZES:
        surf = app_icon_surface(s)
        for sub, name in (("apps", "screenshot-tool"), ("mimetypes", "application-x-sset")):
            d = os.path.join(data, "icons", "hicolor", "%dx%d" % (s, s), sub)
            os.makedirs(d, exist_ok=True)
            surf.write_to_png(os.path.join(d, name + ".png"))
    for rel, text in (
        (os.path.join("mime", "packages", "application-x-sset.xml"), MIME_XML),
        (os.path.join("applications", "screenshot-tool.desktop"), desktop_entry(script)),
    ):
        path = os.path.join(data, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
    _refresh_caches(data)
    print(
        "Installiert unter %s:\n"
        "  Menüeintrag 'Screenshot-Tool' (Kategorie Grafik/Zubehör), Programm-Icon, "
        ".sset-Dateityp.\n  Das Skript liegt in %s - bei Verschieben bitte --install erneut "
        "ausführen." % (data, script)
    )


def uninstall_launcher():
    data = _data_home()
    paths = [
        os.path.join(data, "applications", "screenshot-tool.desktop"),
        os.path.join(data, "mime", "packages", "application-x-sset.xml"),
    ]
    for s in ICON_SIZES:
        for sub, name in (("apps", "screenshot-tool"), ("mimetypes", "application-x-sset")):
            paths.append(
                os.path.join(data, "icons", "hicolor", "%dx%d" % (s, s), sub, name + ".png")
            )
    removed = 0
    for path in paths:
        try:
            os.remove(path)
            removed += 1
        except FileNotFoundError:
            pass
        except OSError as exc:
            print("Konnte %s nicht löschen: %s" % (path, exc), file=sys.stderr)
    _refresh_caches(data)
    print("Entfernt: %d Dateien." % removed)


# --------------------------------------------------------------------------
# Nebenfunktionen: Vollbild / aktives Fenster
# --------------------------------------------------------------------------


def parse_xwininfo(text):
    """(x, y, Breite, Höhe) aus der Ausgabe von 'xwininfo -frame'."""
    vals = {}
    for key, label in (
        ("x", "Absolute upper-left X"),
        ("y", "Absolute upper-left Y"),
        ("w", "Width"),
        ("h", "Height"),
    ):
        m = re.search(r"^\s*%s:\s*(-?\d+)" % re.escape(label), text, re.M)
        if not m:
            raise ValueError("xwininfo: '%s' fehlt" % label)
        vals[key] = int(m.group(1))
    return vals["x"], vals["y"], vals["w"], vals["h"]


def active_window_rect():
    """Aktives Fenster INKLUSIVE Titelleiste und Rahmen (Bildschirmkoordinaten).

    Frühere Version: 'xdotool getwindowgeometry' lieferte nur die Client-Fläche
    mit ungenauer Position, dadurch war das Bild um die Dekorationsmaße versetzt.
    """
    # 1. GDK: aktives Fenster (_NET_ACTIVE_WINDOW) samt Rahmenmaßen des Fenstermanagers
    try:
        win = Gdk.Screen.get_default().get_active_window()
        if win is not None:
            r = win.get_frame_extents()
            if r.width > 0 and r.height > 0:
                return r.x, r.y, r.width, r.height
    except Exception:
        pass
    # 2. Rückfall: xdotool (Fenster-ID) + xwininfo -frame (Rahmen-Geometrie)
    if shutil.which("xdotool") and shutil.which("xwininfo"):
        try:
            wid = subprocess.check_output(["xdotool", "getactivewindow"], text=True).strip()
            info = subprocess.check_output(["xwininfo", "-frame", "-id", wid], text=True)
            return parse_xwininfo(info)
        except (OSError, subprocess.CalledProcessError, ValueError):
            pass
    sys.exit(
        "Aktives Fenster konnte nicht ermittelt werden.\n"
        "Benötigt: Fenstermanager mit _NET_ACTIVE_WINDOW oder "
        "'sudo apt install xdotool x11-utils'."
    )


def clip_rect(x, y, w, h, sw, sh):
    """Rechteck auf den sichtbaren Bildschirm (0,0,sw,sh) begrenzen."""
    x0, y0 = max(0, x), max(0, y)
    x1, y1 = min(sw, x + w), min(sh, y + h)
    if x1 <= x0 or y1 <= y0:
        raise ValueError("Das aktive Fenster liegt außerhalb des Bildschirms.")
    return x0, y0, x1 - x0, y1 - y0


# --------------------------------------------------------------------------
# main
# --------------------------------------------------------------------------


def main():
    ap = argparse.ArgumentParser(description="Pixelgenaues Screenshot-Tool mit Editor")
    ap.add_argument("file", nargs="?", help=".sset-Datei oder Bild im Editor öffnen")
    ap.add_argument("--editor", action="store_true", help="Editor leer starten (ohne Aufnahme)")
    ap.add_argument(
        "--install",
        action="store_true",
        help="Menüeintrag, Programm-Icon und .sset-Dateityp installieren",
    )
    ap.add_argument("--uninstall", action="store_true", help="--install rückgängig machen")
    ap.add_argument("--full", action="store_true", help="alle Bildschirme aufnehmen")
    ap.add_argument(
        "--window",
        action="store_true",
        help="aktives Fenster aufnehmen (Wayland: Fenster im Dialog des Desktops wählen)",
    )
    ap.add_argument("--delay", type=float, default=0.0, help="Wartezeit vor der Aufnahme (s)")
    ap.add_argument("--dir", default=None, help="Zielordner (Standard: ~/Bilder/Screenshots)")
    ap.add_argument(
        "--no-clipboard",
        action="store_true",
        help="nicht in die Zwischenablage kopieren (nur mit --no-editor)",
    )
    ap.add_argument(
        "--no-editor", action="store_true", help="ohne Editor: sofort speichern und kopieren"
    )
    args = ap.parse_args()

    GLib.set_prgname("screenshot-tool")
    GLib.set_application_name("Screenshot-Tool")
    if args.install:
        install_launcher()
        return
    if args.uninstall:
        uninstall_launcher()
        return
    apply_color_scheme()
    Gtk.Window.set_default_icon_list(app_icon_pixbufs())  # Fenster- und Taskleisten-Icon

    if args.editor and not args.file:  # leerer Editor mit den letzten Einstellungen
        editor = Editor(None, 1.0, args)
        editor.show_all()
        editor.present()
        Gtk.main()
        return

    if args.file:  # vorhandene Datei bearbeiten, keine Aufnahme
        try:
            pixbuf, items = load_any(args.file)
        except (OSError, ValueError) as exc:
            sys.exit("Datei konnte nicht geöffnet werden: %s" % exc)
        is_sset = os.path.splitext(args.file)[1].lower() == ".sset"
        editor = Editor(pixbuf, 1.0, args, items=items, path=args.file if is_sset else None)
        editor.show_all()
        editor.present()
        Gtk.main()
        return

    if args.delay > 0:
        time.sleep(args.delay)
    else:
        time.sleep(0.15)  # Zeit für das Schließen des Startmenüs/Tastenkürzels

    window_result = None
    if args.window and is_wayland():  # Fenster-Wahl übernimmt der Desktop (Portal)
        window_result = capture_window_wayland()
        if window_result is None:
            return
        pixbuf, w, h, scale = window_result[0], 0, 0, window_result[1]
    else:
        pixbuf, w, h, scale = capture_screen()

    def handle_result(result):
        """Ergebnis der Aufnahme: Editor öffnen oder (alt) direkt speichern."""
        if result is None:
            Gtk.main_quit()
            return
        if args.no_editor:
            save_and_finish(result, args)
            return
        try:
            editor = Editor(result, scale, args)
            editor.show_all()
            editor.present()
        except Exception as exc:  # nie hängen bleiben
            print("Editor-Fehler: %s" % exc, file=sys.stderr)
            try:
                save_and_finish(result, args)
            except Exception as exc2:
                print("Fehler beim Speichern: %s" % exc2, file=sys.stderr)
                Gtk.main_quit()

    if args.full:
        handle_result(pixbuf)
        Gtk.main()
        return

    if window_result is not None:
        handle_result(pixbuf)
        Gtk.main()
        return

    if args.window:
        try:
            x, y, ww, wh = clip_rect(*active_window_rect(), w, h)
        except ValueError as exc:
            sys.exit(str(exc))
        handle_result(crop(pixbuf, x, y, ww, wh, scale))
        Gtk.main()
        return

    run_overlay(pixbuf, w, h, scale, handle_result)
    Gtk.main()


if __name__ == "__main__":
    main()
