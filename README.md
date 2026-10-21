# SSET
SSET - Screen Shot &amp; Editor Tool

# Screenshot-Tool (ScreenShot & EditorTool)

Pixelgenaue Screenshots unter Linux (X11) aufnehmen und danach im eigenen Editor bearbeiten – ähnlich Greenshot. Ein Python-Skript, keine weitere Installation nötig. Entwickelt für Linux Mint (getestet mit Cinemon und Xfce).

## Was kann das Programm?

- **Aufnahme:** Bildschirm wird eingefroren, **Fadenkreuz + Lupe** (15×15 Pixel, 12-fach) zeigen Koordinaten, Auswahlgröße und Farbwert. Auswahl per Ziehen *oder* Klick–Klick, Feinkorrektur mit Pfeiltasten (1 px, mit Umschalt 10 px). Außerdem: alle Bildschirme (`--full`) und aktives Fenster (`--window`).
- **Editor:** Rechteck, Ellipse, Linie, Pfeil, Text (formatierbar), Nummerierung, Textmarker, Schwärzen, Verwischen, Zuschneiden, Leinwand erweitern. Alle Objekte bleiben nachträglich auswählbar, verschiebbar, skalierbar und änderbar. Rückgängig/Wiederholen (100 Schritte, auch für Zuschnitt).
- **Eigenes Format `.sset`:** Screenshot samt aller Bearbeitungen speichern und später weiterbearbeiten.
- **Merkt sich** die zuletzt gewählten Werkzeug-Einstellungen.

## Installation und Deinstallation

```bash
sudo apt install python3-gi python3-gi-cairo gir1.2-gtk-3.0     # nötig
sudo apt install xclip xdotool libnotify-bin                    # optional
python3 screenshot_tool.py              # sofort Aufnahme, danach Editor
python3 screenshot_tool.py --install    # optional: Menüeintrag, Programm-Icon, .sset-Dateityp (nur ~/.local/share)
python3 screenshot_tool.py --uninstall  # entfernt Menüeintrag, Icons, Dateityp wieder
```
Vollständig entfernen: zusätzlich Skript und `~/.config/screenshot_tool/` löschen (Screenshots bleiben unberührt). Tipp: In den Tastatureinstellungen `python3 /Pfad/screenshot_tool.py` auf *Druck* legen.

**Abhängigkeiten:** Python 3, GTK 3 + PyGObject + pycairo (Pflicht). *Optional:* `xclip` (Zwischenablage bleibt nach Programmende erhalten; ohne xclip nur, solange das Tool läuft), `xdotool` (`--window`), `libnotify-bin` (Benachrichtigung). **Nur X11, kein Wayland.**

## Start-Optionen

`(ohne)` Aufnahme + Editor · `--editor` leerer Editor · `DATEI` `.sset`/Bild öffnen · `--no-editor` sofort speichern + kopieren · `--delay S` · `--dir ORDNER` · `--no-clipboard`

## Bedienung

| Werkzeug (Taste) | Funktion |
|---|---|
| Kamera (Strg+N) | Neuer Screenshot: Editor verschwindet, Lupenauswahl, Editor kommt zurück |
| Auswahl (V) | Objekt anklicken, ziehen = verschieben, 8 Griffe = Größe ändern |
| Rechteck (R) / Ellipse (E) | Rahmenfarbe, Linienbreite 0–50, Fläche gefüllt oder transparent (Füllfarbe mit Transparenz); **Umschalt** = Quadrat/Kreis |
| Linie (L) / Pfeil (A) | Ziehen: Start = Klick, Ende/Pfeilspitze = Loslassen; Farbe und Stärke frei; **Umschalt** = 45°-Raster; Enden nachträglich an Griffen verschiebbar |
| Text (T) | Klick, Text eingeben (Enter = OK, Umschalt+Enter = Zeilenumbruch); Doppelklick = ändern; alle Systemschriften + Größe, **fett / kursiv / unterstrichen**, Textfarbe, optional Rahmen und Füllung wie beim Rechteck |
| Nummerierung (N) | Jeder Klick setzt einen Kreis (Rahmen-, Füll- und Zahlenfarbe, Schrift frei) mit der nächsten Zahl; Startzahl im Feld wählbar (sonst 1), steigt je Klick um 1; Doppelklick ändert die Zahl |
| Textmarker (H) | Halbtransparent gelb (Multiplikation, Schrift bleibt lesbar), Farbe wählbar |
| Schwärzen (S) | Immer deckende Fläche, Farbe wählbar |
| Verwischen (B) | Verpixelt den Bereich (Mosaik, nicht rückrechenbar), Stärke = Blockgröße |
| Zuschneiden (C) | Bereich aufziehen/anpassen, **Enter** übernimmt, Esc verwirft |
| Leinwand erweitern | Dialog: Rand links/oben/rechts/unten in px + Füllfarbe |

**Tasten:** `V R E L A T N H S B C` Werkzeugwahl · `Strg+Z` / `Strg+Y` zurück/vor · `Entf` löschen · Pfeile bewegen Objekt (Umschalt = 10 px) · `Strg+Mausrad`, `Strg++/−`, `Strg+0` Zoom · `Esc` / Rechtsklick zurück zur Auswahl · `Strg+Q` schließen. Bei der Aufnahme: `Enter`/Leertaste Ecke setzen, `+`/`−` Lupen-Zoom, Rechtsklick Auswahl zurücksetzen, `Esc` Abbruch.

## Speichern

| Schaltfläche (Taste) | Ergebnis |
|---|---|
| Öffnen (Strg+O) | `.sset`, PNG, JPEG, BMP in den Editor laden |
| Speichern (Strg+S) | PNG nach `~/Bilder/Screenshots/Screenshot_JJJJ-MM-TT_HH-MM-SS.png` (XDG-Bilderordner, mit `--dir` änderbar) |
| Speichern unter (Strg+Umschalt+S) | Beliebiger Pfad als PNG, JPEG (Qualität 95), BMP oder `.sset` |
| Bearbeitbar speichern (Strg+E) | `.sset` – PNG + alle Bearbeitungen |
| Kopieren (Strg+C) | Fertiges Bild in die Zwischenablage |

**Persönliche Konfiguration:** `~/.config/screenshot_tool/settings.json` (bzw. `$XDG_CONFIG_HOME`), sofort bei jeder Änderung geschrieben. Gespeichert pro Werkzeug: Farbe, Linienbreite, Füllung, Füllfarbe, Schriftart/-größe, Verwischstärke; dazu zuletzt gewähltes Werkzeug, Leinwand-Füllfarbe und letzter Speicherordner. **Zurücksetzen:** Kreispfeil-Symbol in der zweiten Leiste (mit Rückfrage) oder Datei löschen. Bereits gezeichnete Objekte bleiben unverändert.

## Das Format `.sset`

Eine `.sset`-Datei ist ein **ZIP-Container** (zur Not in `.zip` umbenennen):

| Inhalt | Beschreibung |
|---|---|
| `preview.png` | Das fertige Bild, genau wie beim normalen PNG-Speichern |
| `base.png` | Ausgangsbild ohne Bearbeitungen (Zuschnitt/Leinwand sind bereits enthalten) |
| `items.json` | Alle Objekte in Zeichenreihenfolge mit allen Eigenschaften (Typ, Position, Farben, Linienbreite, Füllung, Schrift, Format, Text/Zahl, Stärke) |
| `manifest.json` | Format, Version (aktuell 2), Größe, Anzahl Objekte, Zeitstempel |

Beim Öffnen (Strg+O, `screenshot_tool.py datei.sset` oder Doppelklick nach `--install`) sind **alle Rechtecke, Texte, Schwärzungen und Verwischungen wieder frei editierbar**; Verwischen wird neu aus dem Ausgangsbild berechnet. **Achtung Datenschutz:** `base.png` enthält das *unbearbeitete* Original – geschwärzte oder verwischte Inhalte sind in der `.sset` also noch lesbar. Zum Weitergeben nur das normale PNG (oder `preview.png`) verwenden. Fehlt eine Schrift auf dem Zielrechner, nutzt das System eine Ersatzschrift. Dateien werden beim Laden geprüft; Dateien aus einer neueren Formatversion lehnt das Tool ab; ältere (Version 1) lassen sich weiterhin öffnen.
