# SSET
## ScreenShot&EditorTool

<div align=center>
<img width="128" height="128" alt="screenshot-tool" src="https://github.com/user-attachments/assets/9ef0a274-e3e6-45ff-ba02-7c74dc639e59" />  
</div>


Pixelgenaue Screenshots unter Linux (Wayland / X11) aufnehmen und danach im eigenen Editor bearbeiten. Ein Python-Skript, keine weitere Installation nötig, aber möglich um SSET im User Menü zu installieren, und das AppIcon im System zu registrieren.

**Entwickelt und getestet unter:**
- Linux Mint 22.3 (Zena - Cinnamon X11 & Xfce X11)
- Linux Mint 27 (Adrien - Cinnamon X11 / Wayland)
- Fedora 45 - Wayland
- ZorinOS 16.1 - Wayland    

<img width="1439" height="899" alt="Screenshot_2026-12-23_21-26-08" src="https://github.com/user-attachments/assets/b7f04ddc-5f3b-46f1-8dc6-c3912ff317c4" />  

<img width="1040" height="708" alt="Screenshot_2026-12-23_20-59-58" src="https://github.com/user-attachments/assets/b0f00f8d-30f9-40bf-8917-4de69e2b7680" />

<img width="1040" height="716" alt="Screenshot_2026-12-23_21-44-09" src="https://github.com/user-attachments/assets/8e0f20d8-7c71-4950-bf11-b95579fc9456" />


## Was kann das Programm?

- **Aufnahme:** Bildschirm wird eingefroren, **Fadenkreuz + Lupe** (Zoomstufen 2×, 5×, 10×, 12×; Standard = 12×, Vorschau 15×15 Pixel; Zoomstufe durch Mausscollrad oder +/- Tasten änderbar) zeigen Koordinaten, Auswahlgröße und Farbwert. Auswahl per Ziehen *oder* Klick–Klick, Feinkorrektur mit Pfeiltasten (1 px, mit Umschalt 10 px). Außerdem: alle Bildschirme (`--full`) und aktives Fenster samt Titelleiste und Rahmen (`--window`).  
<div align=center>
<img width="820" height="414" alt="output" src="https://github.com/user-attachments/assets/424c771a-c5b9-4047-9101-3f4424548027" />
</div>

- **Editor:** Rechteck, Ellipse, Linie, Pfeil, Text (formatierbar), Nummerierung, Textmarker, Schwärzen, Verwischen, Zuschneiden, **Bild skalieren**, Leinwand erweitern, **Bilder aus der Zwischenablage einfügen**. Alle Objekte bleiben nachträglich auswählbar, verschiebbar, skalierbar und änderbar. Rückgängig/Wiederholen (100 Schritte, auch für Zuschnitt).
- **Eigenes Format `.sset`:** Screenshot samt aller Bearbeitungen speichern und später weiterbearbeiten.
- **Ebenen-Übersicht** (rechts): Ebene 1 ist der Screenshot, jedes Objekt (Rahmen, Text, Nummerierung, Verwischen, eingefügtes Bild …) kommt als neue Ebene darüber, die neueste steht oben, z. B. „Ebene 3: Rechteck“. Ein Klick auf eine Ebene wählt das Objekt im Bild aus (und umgekehrt). **Reihenfolge ändern:** Ebene auswählen und mit den Pfeil-Buttons unter der Liste (↑ ↓) bzw. `Strg+Bild↑` / `Strg+Bild↓` eine Stelle verschieben. Ebene 1 (Screenshot) bleibt immer unten; alles ist rückgängig machbar und wird in der `.sset` in dieser Reihenfolge gespeichert.
- **Pipette:** Jeder Farbbutton öffnet „Wählen Sie eine Farbe“ mit einer Pipette. Klick auf die Pipette, dann ins Bild: die Farbe wird übernommen (Transparenz bleibt), Rechtsklick bricht ab. So lässt sich z. B. Text in einer Bildfarbe weiterschreiben.
- **Merkt sich** die zuletzt gewählten Werkzeug-Einstellungen, Screenshot Zoomstufe, sowie Farben und Schriftart über einen Neustart hinaus.  
  

<img width="1361" height="851" alt="Screenshot_2026-11-18_14-33-43" src="https://github.com/user-attachments/assets/92ad2596-dc87-4876-85d6-f94af3af0406" />


## Installation und Deinstallation

```bash
sudo apt install python3-gi python3-gi-cairo gir1.2-gtk-3.0     # nötig
sudo apt install libnotify-bin                                   # optional (Benachrichtigung)
sudo apt install xclip xdotool x11-utils                         # optional, X11-Sitzung
sudo apt install wl-clipboard xdg-desktop-portal                 # Wayland-Sitzung (plus Portal-Backend Deines Desktops)
python3 screenshot_tool.py              # sofort Aufnahme, danach Editor
python3 screenshot_tool.py --install    # optional: Menüeintrag, Programm-Icon, .sset-Dateityp (nur ~/.local/share)
python3 screenshot_tool.py --uninstall  # entfernt Menüeintrag, Icons, Dateityp wieder
``` 
Tipp: In den Tastatureinstellungen `python3 /Pfad/screenshot_tool.py` auf *Druck* legen.

**Vollständiges entfernen:**  
zusätzlich zum Skript den Ordner `~/.config/screenshot_tool/` löschen (Screenshots bleiben unberührt). 

**Abhängigkeiten:** Python 3, GTK 3 + PyGObject + pycairo (Pflicht). *X11:* `xclip` (Zwischenablage bleibt nach Programmende erhalten), `xdotool` + `x11-utils` (nur Rückfall für `--window`). *Wayland:* `xdg-desktop-portal` mit dem Backend Deines Desktops (z. B. `-gnome`, `-kde`, `-wlr`, `-xapp`) für die Aufnahme, `wl-clipboard` (`wl-copy`/`wl-paste`) damit die Zwischenablage nach Programmende erhalten bleibt; als Rückfall für die Aufnahme dienen `grim`, `spectacle` oder `gnome-screenshot`. Optional `libnotify-bin`. Die Sitzungsart (Wayland oder X11) wird automatisch erkannt.

## Darkmode / Lightmode

Der Editor folgt dem Hell/Dunkel-Schalter des Desktops (auch bei GNOME/Fedora, wo GTK3-Programme das nicht von selbst tun). Das Tool fragt dafür das Desktop-Portal bzw. GSettings ab. Mit `GTK_THEME=Adwaita:dark` (oder `Adwaita`) vor dem Start lässt sich das Theme erzwingen. Die Icons werden in der Textfarbe des Themes gezeichnet und passen sich an.

<img width="957" height="460" alt="Screenshot_2026-12-23_20-02-17" src="https://github.com/user-attachments/assets/0e7c093a-9f82-46f6-bb8a-082e2c982c6f" />
</br>
*Das Aussehen ist vom Theme des Systems abhängig*  
</br>

## Wayland

Das Tool läuft in Wayland- und X11-Sitzungen (reine Wayland-Systeme ohne Xwayland eingeschlossen). Unter Wayland darf ein Programm den Bildschirm nicht selbst auslesen, deshalb gilt:
</br>


| <img width="453" height="232" alt="Screenshot_2026-12-23_20-04-44" src="https://github.com/user-attachments/assets/13a522fe-0c5c-4ff1-bb4c-b67026bd3021" /> | <img width="468" height="208" alt="Screenshot_2026-12-23_12-23-40" src="https://github.com/user-attachments/assets/2e4d657c-a6ae-4380-954e-aee9f577d860" /> |
|----------|----------|
</br>

- **Aufnahme:** Das Tool holt einen Screenshot über das Desktop-Portal (beim ersten Mal kann der Desktop um Erlaubnis fragen), zeigt ihn eingefroren im Vollbild und Du wählst mit Fadenkreuz + Lupe wie gewohnt. Schlägt das Portal fehl, werden `grim`, `spectacle` und `gnome-screenshot` versucht. Die vom Portal angelegte Bilddatei wird nach dem Einlesen wieder gelöscht.
- **Mehrere Monitore:** Die Auswahl läuft auf einem Monitor; mit **Tab** springt sie zum nächsten.
- **Pfeiltasten:** Sie bewegen unter Wayland nur das eigene Fadenkreuz (der Mauszeiger lässt sich nicht verschieben); Mausbewegung übernimmt wieder.
- **`--window`:** Das aktive Fenster ist unter Wayland nicht ermittelbar. Stattdessen wählst Du Fenster oder Bereich im Auswahldialog Deines Desktops (Portal); das Ergebnis geht direkt in den Editor. Legt der Desktop das gewählte Fenster nur in die Zwischenablage statt eine Datei zu melden (so bei älteren GNOME-Versionen, z. B. Zorin OS 16), übernimmt das Tool das neue Bild von dort. Das dauert nach dem Abbruch bis zu 3 Sekunden.

| <img width="615" height="450" alt="Screenshot_2026-12-23_12-24-03" src="https://github.com/user-attachments/assets/b539a4e9-6eb6-41d6-8213-53124343f92e" /> | <img width="615" height="450" alt="Screenshot_2026-12-23_12-24-21" src="https://github.com/user-attachments/assets/6deb2b6f-be5a-44e6-a64b-65a59c3dfcbf" /> | <img width="981" height="759" alt="Screenshot_2026-12-23_12-24-26" src="https://github.com/user-attachments/assets/3d01cc7b-1564-4d2b-be41-b03746dec006" /> |
|----------|----------|----------|
| Beispiel: | Fensterauswahl unter | Fedora  |   

- **Zwischenablage:** mit `wl-clipboard` bleibt das Bild nach Programmende erhalten, sonst nur solange das Tool läuft.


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

**Werkzeugleiste:** *Zeile 1:* Kamera · Öffnen · Speichern / Speichern unter / Bearbeitbar speichern · Kopieren / Einfügen · Zurück / Vor · ganz rechts Schließen. *Zeile 2:* alle Werkzeuge bis Zuschneiden, Zuschnitt übernehmen, Skalieren, Leinwand erweitern · Löschen · Zoom (+, 100 %, −). *Zeile 3:* Eigenschaften des Werkzeugs (Farbe, Breite, Füllung, Schrift …). Rechts neben dem Bild: die Ebenen-Übersicht.

| Werkzeug (Taste) | Funktion |
|---|---|
| Kamera (Strg+N) | Neuer Screenshot: Editor verschwindet, Lupenauswahl, Editor kommt zurück |
| Einfügen (Strg+V) | Bild aus der Zwischenablage (Screenshot, kopiertes Bild, kopierte Bilddatei) wird als eigenes Objekt in die Bildmitte gesetzt und ist sofort ausgewählt: ziehen = verschieben, Eckgriffe = skalieren (Seitenverhältnis bleibt, **Umschalt** = frei verzerren), Pfeiltasten, Entf, Rückgängig. Transparenz bleibt erhalten; zu große Bilder werden auf die Leinwand eingepasst. Im leeren Editor wird das Bild zur Arbeitsfläche |
| Auswahl (V) | Objekt anklicken, ziehen = verschieben, 8 Griffe = Größe ändern |
| Markieren (M) | Rechteck im Bild aufziehen (verschiebbar, Griffe ändern die Größe, Esc hebt auf). **Strg+C** kopiert dann nur diesen Bereich (samt Zeichnungen), **Strg+V** fügt ihn als verschiebbares Bild (neue Ebene) wieder ein. Ohne Markierung kopiert Strg+C das ganze Bild |
| Rechteck (R) / Ellipse (E) | Rahmenfarbe, Linienbreite 0–50, Fläche gefüllt oder transparent (Füllfarbe mit Transparenz); **Umschalt** = Quadrat/Kreis |
| Linie (L) / Pfeil (A) | Ziehen: Start = Klick, Ende/Pfeilspitze = Loslassen; Farbe und Stärke frei; **Umschalt** = 45°-Raster; Enden nachträglich an Griffen verschiebbar |
| Text (T) | Klick, Text eingeben (Enter = OK, Umschalt+Enter = Zeilenumbruch); Doppelklick = ändern; alle Systemschriften + Größe, **fett / kursiv / unterstrichen**, Textfarbe, optional Rahmen und Füllung wie beim Rechteck |
| Nummerierung (N) | Jeder Klick setzt einen Kreis (Rahmen-, Füll- und Zahlenfarbe, Schrift frei) mit der nächsten Zahl; Startzahl im Feld wählbar (sonst 1), steigt je Klick um 1; Doppelklick ändert die Zahl |
| Textmarker (H) | Halbtransparent gelb (Multiplikation, Schrift bleibt lesbar), Farbe wählbar |
| Schwärzen (S) | Immer deckende Fläche, Farbe wählbar |
| Verwischen (B) | Verpixelt den Bereich (Mosaik, nicht rückrechenbar), Stärke = Blockgröße |
| Zuschneiden (C) | Bereich aufziehen/anpassen, **Enter** übernimmt, Esc verwirft |
| Bild skalieren (Strg+R) | Dialog mit Breite, Höhe und Maßstab in %: eine Kante oder den Prozentwert wählen, die andere passt das Tool automatisch an (Seitenverhältnis bleibt). Vergrößern und Verkleinern möglich (bis 100 Megapixel); alle Objekte werden mitskaliert, rückgängig machbar |
| Leinwand erweitern | Dialog: Rand links/oben/rechts/unten in px + Füllfarbe |

**Tasten:** `V M R E L A T N H S B C` Werkzeugwahl · `Strg+V` Bild einfügen · `Strg+R` Bild skalieren · `Strg+Z` / `Strg+Y` zurück/vor · `Entf` löschen · Pfeile bewegen Objekt (Umschalt = 10 px) · `Strg+Mausrad`, `Strg++/−`, `Strg+0` Zoom · `Esc` / Rechtsklick zurück zur Auswahl · `Strg+Q` schließen. Bei der Aufnahme: `Enter`/Leertaste Ecke setzen, `+`/`−` Lupen-Zoom, Rechtsklick Auswahl zurücksetzen, `Esc` Abbruch.

## Speichern

| Schaltfläche (Taste) | Ergebnis |
|---|---|
| Öffnen (Strg+O) | `.sset`, PNG, JPEG, BMP in den Editor laden |
| Speichern (Strg+S) | PNG nach `~/Bilder/Screenshots/Screenshot_JJJJ-MM-TT_HH-MM-SS.png`  (XDG-Bilderordner, mit `--dir` änderbar) |
| Speichern unter (Strg+Umschalt+S) | Beliebiger Pfad als PNG, JPEG (Qualität 95), BMP oder `.sset` |
| Bearbeitbar speichern (Strg+E) | `.sset` – PNG + alle Bearbeitungen |
| Kopieren (Strg+C) | Markierten Bereich, sonst das fertige Bild in die Zwischenablage |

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

Beim Öffnen (Strg+O, `screenshot_tool.py datei.sset` oder Doppelklick nach `--install`) sind **alle Rechtecke, Texte, eingefügten Bilder, Schwärzungen und Verwischungen wieder frei editierbar**; Verwischen wird neu aus dem Ausgangsbild berechnet. **Achtung Datenschutz:** `base.png` enthält das *unbearbeitete* Original – geschwärzte oder verwischte Inhalte sind in der `.sset` also noch lesbar. Zum Weitergeben nur das normale PNG (oder `preview.png`) verwenden. Fehlt eine Schrift auf dem Zielrechner, nutzt das System eine Ersatzschrift. Dateien werden beim Laden geprüft; Dateien aus einer neueren Formatversion lehnt das Tool ab; ältere (Version 1 und 2) lassen sich weiterhin öffnen.  


# AI Disclosure

## Zusammenfassung

Dieses Repository wurde primär durch Vibe Coding mit Claude Code
(Anthropic, Sonnet 5.5) entwickelt.

## Was Claude gemacht hat
- Code-Implementierung (Backend, Frontend, Tests)
- Grundlage für Dokumentation und Konfiguration
- Bug-Fixes auf Anfrage und Hinweise

## Was ich gemacht habe
- Grundlage zum gesamten Funktionensumfang
- Anforderung an Spezifikationen der einzelnen Werkzeuge formuliert
- Alle Outputs geprüft, angepasst und freigegeben
- Releases getestet freigegeben


