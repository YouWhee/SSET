# SSET
## ScreenShot&EditorTool

--
<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" width="256" height="256" viewBox="0 0 64 64">
  <title>Screenshot-Tool</title>
  <!-- Hintergrund -->
  <rect x="2" y="2" width="60" height="60" rx="13" fill="#2161E0"/>
  <!-- Auswahlrahmen -->
  <rect x="11" y="13" width="38" height="30" fill="none" stroke="#FFFFFF" stroke-opacity="0.95"
        stroke-width="3" stroke-dasharray="6 4" stroke-linecap="round"/>
  <!-- Fadenkreuz -->
  <g stroke="#FF9E1A" stroke-width="2.4" stroke-linecap="round">
    <line x1="28" y1="7" x2="28" y2="22"/>
    <line x1="28" y1="34" x2="28" y2="49"/>
    <line x1="6" y1="28" x2="21" y2="28"/>
    <line x1="35" y1="28" x2="54" y2="28"/>
  </g>
  <!-- Lupe -->
  <line x1="51.5" y1="51.5" x2="58" y2="58" stroke="#122B80" stroke-width="7" stroke-linecap="round"/>
  <circle cx="43" cy="43" r="12" fill="#EDF5FF" stroke="#122B80" stroke-width="3.2"/>
  <g>
    <rect x="36.7" y="36.7" width="4.2" height="4.2" fill="#122B80" fill-opacity="0.28"/>
    <rect x="40.9" y="36.7" width="4.2" height="4.2" fill="#122B80" fill-opacity="0.1"/>
    <rect x="45.1" y="36.7" width="4.2" height="4.2" fill="#122B80" fill-opacity="0.28"/>
    <rect x="36.7" y="40.9" width="4.2" height="4.2" fill="#122B80" fill-opacity="0.1"/>
    <rect x="40.9" y="40.9" width="4.2" height="4.2" fill="#FF9E1A"/>
    <rect x="45.1" y="40.9" width="4.2" height="4.2" fill="#122B80" fill-opacity="0.1"/>
    <rect x="36.7" y="45.1" width="4.2" height="4.2" fill="#122B80" fill-opacity="0.28"/>
    <rect x="40.9" y="45.1" width="4.2" height="4.2" fill="#122B80" fill-opacity="0.1"/>
    <rect x="45.1" y="45.1" width="4.2" height="4.2" fill="#122B80" fill-opacity="0.28"/>
  </g>
</svg>

<img width="128" height="128" alt="screenshot-tool" src="https://github.com/user-attachments/assets/9ef0a274-e3e6-45ff-ba02-7c74dc639e59" />

--


Pixelgenaue Screenshots unter Linux (X11) aufnehmen und danach im eigenen Editor bearbeiten. Ein Python-Skript und eine Konfigurationsdatei. Entwickelt für Linux Mint (getestet mit Cinnamon und Xfce).

<img width="1478" height="964" alt="Screenshot_2026-10-21_15-07-42" src="https://github.com/user-attachments/assets/5f777530-2c64-421b-b715-4f0dbe71dda2" />


<img width="1153" height="672" alt="Screenshot_2026-10-22_13-58-10" src="https://github.com/user-attachments/assets/1a67d90c-12e7-46a6-b778-f355b4baef28" />


## Was kann das Programm?

**Aufnahme** 
Bildschirm wird eingefroren 
**Fadenkreuz + Lupe** 
(15×15 Pixel, 12-fach) zeigen Koordinaten, Auswahlgröße und Farbwert. Auswahl per Ziehen *oder* Klick–Klick, Feinkorrektur mit Pfeiltasten (1 px, mit Umschalt 10 px). Außerdem: alle Bildschirme (`--full`) und aktives Fenster (`--window`).
**Editor** 
Rechteck, Ellipse, Linie, Pfeil, Text (formatierbar), Nummerierung, Textmarker, Schwärzen, Verwischen, Zuschneiden, Leinwand erweitern. Alle Objekte bleiben nachträglich auswählbar, verschiebbar, skalierbar und änderbar. Rückgängig/Wiederholen (100 Schritte, auch für Zuschnitt).
**Bilder aus der Zwischenablage einfügen** 
Alle Objekte bleiben nachträglich auswählbar, verschiebbar, skalierbar und änderbar. Rückgängig/Wiederholen (100 Schritte, auch für Zuschnitt)
**Eigenes Format `.sset`:** Screenshot samt aller Bearbeitungen speichern und später weiterbearbeiten.
**Merkt sich** die zuletzt gewählten Werkzeug-Einstellungen.

<img width="1251" height="835" alt="Screenshot-Tool_Funktionen" src="https://github.com/user-attachments/assets/84e4eae6-47b4-4115-8bb9-92fb62b270ed" />


## Installation und Deinstallation

```bash
sudo apt install python3-gi python3-gi-cairo gir1.2-gtk-3.0     # nötig
sudo apt install xclip xdotool libnotify-bin                    # optional
python3 screenshot_tool.py              # sofort Aufnahme, danach Editor
python3 screenshot_tool.py --install    # optional: Menüeintrag, Programm-Icon, .sset-Dateityp (nur ~/.local/share)
python3 screenshot_tool.py --uninstall  # entfernt Menüeintrag, Icons, Dateityp wieder
```
**Vollständig entfernen:** zusätzlich zum Skript `~/.config/screenshot_tool/` löschen (Screenshots bleiben unberührt). 

**Abhängigkeiten:** Python 3, GTK 3 + PyGObject + pycairo (Pflicht). *Optional:* `xclip` (Zwischenablage bleibt nach Programmende erhalten; ohne xclip nur, solange das Tool läuft), `xdotool` (`--window`), `libnotify-bin` (Benachrichtigung). **Nur X11, kein Wayland.**

## Start-Optionen
Tipp: In den Tastatureinstellungen `python3 /Pfad/screenshot_tool.py` auf *Druck* legen.

<img width="754" height="653" alt="Screenshot_Tastenbelegung" src="https://github.com/user-attachments/assets/26a68e78-95c4-4d75-b3f8-8cc813eac65b" />


```bash
screenshot_tool.py 
  # Aufnahmewerkzeug und anschließende Bearbeitung im Editor 

--editor 
  # Öffnet den leeren Editor
  # Gleiches verhalten wie das Öffnen aus dem Startmenü heraus
 
--full
  # Erstellt einen Screenshot des / der verfügbaren Monitore (Gesamte Ansicht) 
 
--window
  # Erstellt einen Screenshot des aktiven Fenster

--no-editor 
  # Startet das Screenshot-Tool, lässt den User die Auswahl ziehen und speichert sofort die Auswahl im angegebenen Ordner.
  # Gleichzeitig verbleibt der Screenshot in der Zwischenablage zum Einfügen an gewünschter Stelle. 

--delay 5
  # Verzögert das Aktivieren des Tools um 5 Sekunden.
  # Wert kann beliebig geändert werden.
  
--dir ORDNER 
  # Nutzt im Homeverzeichnis des Programms einen alternativen Unternordner für die Bilder, z.B. ORDNER = Projekte, somit wird dieser Screenshot im Ordner Projekte gespeichert
  
 --no-clipboard
  # Screenshot-Tool verzichtet auf die Nutzung der Zwischenablage, Bild wird nur im Editor bearbeitet und kann dort gespeichert werden. 
```

## Bedienung



| Werkzeug / Taste(n) | Funktion / Beschreibung |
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
| `images/N.png` | Eingefügte Bilder (ab Version 3), in `items.json` referenziert |
| `manifest.json` | Format, Version (aktuell 3), Größe, Anzahl Objekte, Zeitstempel |

Beim Öffnen (Strg+O, `screenshot_tool.py datei.sset` oder Doppelklick nach `--install`) sind **alle Rechtecke, Texte, Schwärzungen und Verwischungen wieder frei editierbar**; Verwischen wird neu aus dem Ausgangsbild berechnet. 

### Achtung Datenschutz: 
`base.png` enthält das *unbearbeitete* Original – geschwärzte oder verwischte Inhalte sind in der `.sset` also noch lesbar. Zum Weitergeben nur das normale PNG (oder `preview.png`) verwenden. Fehlt eine Schrift auf dem Zielrechner, nutzt das System eine Ersatzschrift. Dateien werden beim Laden geprüft; Dateien aus einer neueren Formatversion lehnt das Tool ab; ältere (Version 1 und 2) lassen sich weiterhin öffnen.
