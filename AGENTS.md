# AGENTS.md

Screenshot-Tool (ScreenShotEditorTool): Python/GTK3-Programm für Linux (Wayland und X11) mit Aufnahme per Fadenkreuz + Lupe und einem Editor. Alles steckt in **einer Datei**: `screenshot_tool.py`. Doku für Nutzer: `README.md` (Deutsch). App-Icon: `screenshot-tool.svg`.

## Projektüberblick
- Stack: Python 3, PyGObject (Gtk 3, Gdk, GdkPixbuf, Pango, PangoCairo), pycairo. Wayland und X11; die Sitzung wird zur Laufzeit erkannt (`is_wayland()`), der X11-Weg bleibt unverändert.
- Sprache: UI-Texte, Kommentare, Docstrings und README sind **Deutsch**. Beibehalten.
- Struktur in `screenshot_tool.py` (in dieser Reihenfolge): Aufnahme-Helfer → `Overlay` (Fadenkreuz/Lupe) → Cairo-Icons (`ICONS`, `make_icon`) → Objektmodell (`Item`, `draw_item`, `compose`, `item_hit`, Griffe) → Einstellungen → `.sset`-Format → `Editor(Gtk.Window)` → Installer (`--install`/`--uninstall`) → `--window`-Helfer → `main()`.

## Setup und Start
- Pflicht: `sudo apt install python3-gi python3-gi-cairo gir1.2-gtk-3.0`
- Optional: `sudo apt install libnotify-bin`; X11: `xclip xdotool x11-utils`; Wayland: `wl-clipboard xdg-desktop-portal` (+ Portal-Backend des Desktops)
- Start: `python3 screenshot_tool.py` (Aufnahme + Editor), `--editor` (leer), `DATEI` (`.sset`/Bild öffnen), `--window`, `--full`, `--no-editor`, `--delay S`, `--dir ORDNER`, `--no-clipboard`
- Installieren/Entfernen: `--install` / `--uninstall` (schreibt nur nach `~/.local/share`).
- Nutzereinstellungen: `~/.config/screenshot_tool/settings.json` (zum Zurücksetzen löschen).

## Architektur-Regeln
- Alle Zeichenobjekte sind `Item` (Bildkoordinaten, Vektor). Die Basisfläche `self.surface` wird **nie verändert, nur ersetzt**; Ergebnis entsteht in `compose()` (`RGB24`-Surface). Nach jeder Änderung `self.touch()` aufrufen (invalidiert den Cache).
- Änderungen am Dokument: erst `self.push_undo()`, dann ändern. Undo speichert Snapshots (`copy.deepcopy` der Items; `Item.__deepcopy__` kopiert flach, daher nur unveränderliche Attribute verwenden).
- Neues Objekt (`kind`) braucht: Eintrag in `ITEM_KINDS`, `default_styles()`, `draw_item`, `item_hit`, ggf. `_sync_widgets`, Werkzeug in `TOOLS`/`TOOL_KEYS`, Icon in `ICONS`, Speichern/Laden in `item_to_dict`/`item_from_dict`.
- Verwischen (`blur`) wird in `compose()` aus dem Bild darunter berechnet (Mosaik, nicht umkehrbar). Schwärzen ist immer deckend.
- Einfügen aus der Zwischenablage: Kind `image` (`Item.png` Bytes + `Item.img` Surface), Lesen über `Gtk.Clipboard`, Rückfall `wl-paste` (Wayland) bzw. `xclip` (X11), dann kopierte Bilddatei.
- Zwischenablage schreiben: `clipboard_tool_copy` (`wl-copy` unter Wayland, `xclip` unter X11; bleibt nach Programmende), sonst `Gtk.Clipboard`. Unter Wayland zählt `xclip` nicht.
- Bild skalieren (`resize_image`): skaliert `self.surface` per GdkPixbuf (HYPER beim Verkleinern, BILINEAR beim Vergrößern) und alle Items per `Item.scale(fx, fy)`; Seitenverhältnis über `size_for_width`/`size_for_height`.
- Werkzeugleiste in drei Zeilen: Zeile 1 Kamera, Öffnen, Speichern (3), Kopieren/Einfügen, Zurück/Vor, ganz rechts Schließen; Zeile 2 Werkzeuge (Resize nach Crop), Löschen, Zoom; Zeile 3 Eigenschaften. Ziel: schmales Fenster auch auf kleinen Auflösungen. Neue Buttons dort einsortieren und in `_update_empty_state` berücksichtigen.
- Markieren (`self.mark`, Werkzeug `mark`, Taste M): Rahmen wie beim Zuschnitt (`boxnew/boxresize/boxmove` mit `d["attr"]`); `copy_clipboard` kopiert `_mark_box()` statt des ganzen Bildes. `self.mark` wird bei Dokument-/Größenänderungen und Werkzeugwechsel zurückgesetzt.
- Farbwahl: `ColorPickButton` (eigener Dialog „Wählen Sie eine Farbe", nicht modal) mit Pipette; `Editor.start_pick`/`cancel_pick`, Pixel über `pixel_rgb(self.get_comp(), x, y)`. Nur der Farbbutton im Dialog „Leinwand erweitern“ ist ein normaler `Gtk.ColorButton` (modal, Pipette nicht möglich).
- Ebenen-Panel rechts (`layer_list`, `_refresh_layers`, `_on_layer_selected`, `layer_label`): Ebene 1 = Screenshot, Objekt `items[i]` = Ebene i+2, neueste oben. Neuaufbau nur bei geänderter Signatur (Objekte, Namen, Auswahl), aus `touch()`/`_sync_widgets()`. Neue Objektarten brauchen einen Eintrag in `LAYER_NAMES` (und ggf. `LAYER_ICONS`).
- Ebenen umsortieren: `items`-Reihenfolge = Zeichenreihenfolge (höherer Index = oben). `move_layer(src, dst)` (mit `push_undo`), `move_selected_layer(step)` (Drag & Drop an den Zeilen wurde ausprobiert und funktioniert nicht, nicht wieder einbauen ohne Test auf echtem Desktop), Tasten Strg+Bild↑/↓.
- Lupe bei der Aufnahme (`Overlay.draw_loupe`): Zoomstufen `LOUPE_ZOOMS = (2, 5, 10, 12)`, Standard `ZOOM`; Lupengröße bleibt ca. `LOUPE_PX`, die Zahl der Quellpixel kommt aus `loupe_grid(zoom)`. Die Stufe steht als `loupe_zoom` in `settings.json` (`load_loupe_zoom`/`update_settings`). Einstellungen immer per `update_settings(...)` schreiben (mischt), nicht `save_settings` mit einem Teil-Dict. 1-px-Fadenkreuz per `OPERATOR_DIFFERENCE`.
- Aufnahme unter Wayland: `capture_screen()` verzweigt nach `capture_screen_wayland()`; Wege in `WAYLAND_BACKENDS` (Portal per Gio/D-Bus, Shell-D-Bus, grim, spectacle, gnome-screenshot), jeder darf scheitern, der nächste wird versucht, Fehler stehen im `sys.exit`-Text. Das Portalbild ist der ganze Desktop (physische Pixel); `scale = Bildbreite / logische Desktopbreite`. `run_overlay()` startet unter Wayland je Monitor ein Vollbild-`Overlay` (TOPLEVEL, `fullscreen_on_monitor`, kein Grab, kein Zeiger-Warp, Koordinaten relativ zum Monitor, Tab = nächster Monitor). `--window` unter Wayland: interaktives Portal (`capture_window_wayland`). Nichts davon ist auf einem echten Wayland-Desktop getestet worden; Fehler zuerst im Terminal-Log (stderr) suchen.
- Der Editor blendet sich für Aufnahmen aus (`HIDE_DELAY_MS`) und kommt danach zurück.

## `.sset`-Format (ZIP)
- Inhalt: `manifest.json`, `preview.png`, `base.png`, `items.json`, `images/N.png` (ab Version 3).
- Aktuelle Version: `SSET_VERSION = 3`. Bei Formatänderungen Version erhöhen, Leser abwärtskompatibel halten (v1, v2 lesbar), neuere Versionen ablehnen.
- Beim Laden immer validieren (Größenlimits `SSET_MAX_*`, Bildnamen per Regex `_IMG_NAME`, Zahlen/Farben über `_num`/`valid_rgba`). Keine Pfade aus der Datei ungeprüft verwenden.
- Datenschutz-Hinweis im README beibehalten: `base.png` enthält das unbearbeitete Original.

## Tests und Prüfung
- In der Sandbox gibt es **kein GTK**: GUI-Code lässt sich dort nicht ausführen. Prüfen mit:
  - Syntax: `python3 -m py_compile screenshot_tool.py`
  - Logiktests mit gemocktem `gi`/`cairo` (Muster: Module in `sys.modules` durch `MagicMock` ersetzen, Datei per `importlib` laden), z. B. für `.sset`-Rundlauf, `resize_box_ratio`, `clip_rect`, `parse_xwininfo`.
  - Auf echten Desktops manuell testen (X11 und Wayland, z. B. Mint 27 Cinnamon): Aufnahme (alle Monitore, HiDPI), `--window`, Zwischenablage nach Programmende, Editor-Werkzeuge, Einfügen, `.sset` speichern/öffnen.
- Lint und Format mit `uv` + `ruff` (Konfiguration in `pyproject.toml`: Zeilenlänge 100, Regeln E/F/I/UP; bewusst ignoriert: E741 für `l/t/r/b`, UP031 für %-Formatierung):
  - Einrichten: `uv sync`
  - Prüfen: `uv run ruff check .` und `uv run ruff format --check .`
  - Formatieren: `uv run ruff format .`; vor jeder Auslieferung muss `ruff check .` fehlerfrei sein.
- Beim Patchen: Ersetzungen per Skript mit Prüfung auf genau einen Treffer; vorher Sicherung anlegen.

## Code-Stil
- Python 3 (>= 3.8), 4 Leerzeichen, Zeilenlänge 100 (von `ruff format` erzwungen), Docstrings kurz und deutsch.
- Keine neuen Pflicht-Abhängigkeiten ohne Absprache; optionale Tools immer mit `shutil.which(...)` prüfen und einen Rückfall bieten.
- Icons werden mit Cairo gezeichnet (`ic_*`, 24×24-Raster, Vordergrundfarbe aus dem Theme), keine Bilddateien.
- Fehler dem Nutzer per `self.error(...)`/`self.say(...)` melden, nicht abstürzen.

## Sicherheit
- Nur lokale Dateien lesen/schreiben (Zielordner, `~/.config/screenshot_tool`, `~/.local/share` bei `--install`). Keine Netzwerkzugriffe.
- Externe Programme (`xclip`, `wl-copy`, `wl-paste`, `grim`, `spectacle`, `gnome-screenshot`, `xdotool`, `xwininfo`, `notify-send`) nur mit Argumentlisten aufrufen, nie über die Shell.
- Daten aus `.sset`, Einstellungen und Zwischenablage gelten als nicht vertrauenswürdig (Größe, Typ und Wertebereich prüfen).

## Änderungen und Auslieferung
- Bei neuen Funktionen README.md (Funktionen, Tastenkürzel, Werkzeugtabelle, Formatversion) mitpflegen.
- Bekannt getestet auf dem Zielsystem: Aufnahme, `--window` (Rahmen-Geometrie), alle Werkzeuge, `.sset`, Einfügen aus der Zwischenablage.
- Dunkelmodus: `apply_color_scheme()` (in `main()` vor dem ersten Fenster) liest `color-scheme` aus dem Portal/GSettings und setzt `gtk-application-prefer-dark-theme`; ohne das bleibt GTK3 unter GNOME/Fedora hell. `GTK_THEME` hat Vorrang. Icons nutzen `theme_foreground()` und müssen danach erzeugt werden.
- Schaltflächen-Kontrast: `install_toolbar_css()` legt über die Klasse `sst-editor` Rand und Hintergrund aus der Theme-Textfarbe (hell wie dunkel) auf die Editor-Buttons; sonst sind sie in Adwaita hell kaum sichtbar.
- `--window` unter Wayland: Meldet das Portal keine Datei oder bricht ab, prüft `new_clipboard_image()` bis zu 3 s lang, ob ein neues Bild in der Zwischenablage liegt (Zorin OS 16 / GNOME 3.38 verhält sich so). Nur ein gegenüber vorher geändertes Bild zählt.
