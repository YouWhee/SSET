## 1. MIME-Type registrieren 

Erstelle eine application-x-sset.xml in  /usr/share/mime/packages/


Inhalt der Datei:  
```
<?xml version="1.0" encoding="UTF-8"?>
<mime-info xmlns="http://www.freedesktop.org/standards/shared-mime-info">
  <mime-type type="application/x-sset">
    <comment>SSET Bilddatei</comment>
    <glob pattern="*.sset"/>
    <icon name="application-x-sset"/>
  </mime-type>
</mime-info>
```
    
Erstellte Datei Installieren:  
  
```
sudo xdg-mime install --mode system /usr/share/mime/packages/application-x-sset.xml
```  
  
  
## 2. SVG-Icon ablegen
  
Die SVG-Datei muss application-x-sset.svg heißen. Kopiere sie in beide Ordner:
  
```
sudo cp /pfad/zu/deiner/application-x-sset.svg /usr/share/icons/Yaru/scalable/mimetypes/application-x-sset.svg
sudo cp /pfad/zu/deiner/application-x-sset.svg /usr/share/icons/hicolor/scalable/mimetypes/application-x-sset.svg
```  
  
  
Yaru ist das Standard-Icon-Theme von Mint 22.3 → wird von Nemo/Cinnamon direkt verwendet.
  
hicolor dient als Fallback, falls ein anderes Theme aktiv ist.
  
  
## 3. Icon-Cache aktualisieren
  
```
sudo gtk-update-icon-cache /usr/share/icons/Yaru -f
sudo gtk-update-icon-cache /usr/share/icons/hicolor -f
```
  
  
Das Icon sollte in Nemo direkt verfügbar sein, ggf. einmal ab- und wieder anmelden (oder die Sitzung neu starten), damit Nemo das neue Icon lädt.
