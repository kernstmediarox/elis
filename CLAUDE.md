# Projekt: Optimierung „Produktionsplan Flechtingen“ (Elis)

Mit dem User wird Deutsch gesprochen. Der User hat **kein Excel** und **keinen Zugriff auf den
Elis-SharePoint**. Getestet wird in Excel nur vor Ort bei Elis.

## Auftrag und harte Vorgaben

- Elis hat uns die Datei gegeben, damit wir sie optimieren. Sie ist extrem langsam beim Öffnen
  und Bearbeiten.
- **Das Original bleibt unverändert:** `Produktionsplan Flechtingen 2026 (1).xlsb`
  (sha256 `c11eccea42d147380b5358db38d1be469c9793b9d15fc05a40ed2f60b098f9cc`).
- **Layout und Aufbau dürfen sich nicht ändern**, weil mehrere Personen mit der Datei arbeiten.
  Deshalb wird **nicht** über LibreOffice gespeichert und nicht in ein anderes Format
  umgewandelt. LibreOffice kann `.xlsb` nicht schreiben und verfälscht beim Export Füllmuster und
  Farben. Es taugt nur als Lesehilfe für Analysen.
- Fokus ist 2027.

## Stand (2026-12-18)

Gebaut wurde `Produktionsplan Flechtingen 2027.xlsb`: 10 statt 107 Blätter, 0,7 statt 8,6 MB,
Berechnungskette (calcChain) 47.044 statt 585.639 Einträge.

Behalten: `PJP`, `Listen`, `Besetzungsplan`, `Standard Config`, `MA-Planung unproduktiv`,
`Übersicht Urlaubsplanung`, `Mitarbeiterplanung2026`, `Kw 53 keine Spät am 31.12.`,
`KW 01 2027`, `KW02 2027`. Entscheidungen des Users dazu: von den Dezember-Wochen nur Kw 53
behalten, die Vorlagen `Gerade KW` / `Ungerade KW` löschen.

**Nächster Schritt:** Der User testet die Datei in Excel bei Elis. Zuerst nach dem Ergebnis fragen:
- Kommt die Meldung „Wir haben ein Problem mit einigen Inhalten“, die Datei nicht verwenden und
  den Fehler suchen.
- Außerdem: Stimmen die Werte und Dropdowns in den KW-Blättern? Wie lange dauern Öffnen und
  Bearbeiten jetzt?

## Wie gekürzt wurde (Binär-Umbau, `werkzeuge/build.py`)

Die `.xlsb` ist ein ZIP mit BIFF12-Records. Blatt-Parts, `styles.bin`, `sharedStrings.bin`,
Drawings, Charts und Kommentare der behaltenen Blätter sind **Byte für Byte übernommen**. Geändert
sind nur `workbook.bin`, `workbook.bin.rels`, `calcChain.bin`, `[Content_Types].xml` und
`docProps/app.xml`:

- **BrtBundleSh (156):** gelöschte Blätter entfernt, Sheet-IDs und rIds unverändert.
- **BrtExternSheet (362):** Die Länge der XTI-Tabelle bleibt gleich, damit die `ixti`-Indizes in den
  Formeln gültig bleiben. Die Blattindizes der eigenen Mappe (supbook 0) werden neu zugeordnet,
  Einträge für gelöschte Blätter werden zu `-1`. `-1` heißt „Blatt gelöscht“; die alten
  `#BEZUG!`-Formeln nutzen genau das.
- **BrtName (39):** Formeln referenzieren Namen über ihren Index (PtgName). `_xlfn.*` liegt auf
  Index 11–21 und wird in `PJP` / `Listen` per Index benutzt. Darum sind die lokalen Namen
  gelöschter Blätter vor Index 21 durch versteckte globale Platzhalter `_entfernt_1..5` (`#BEZUG!`)
  ersetzt statt gelöscht. Danach folgen nur noch Print_Area-Namen; die der gelöschten Blätter sind
  entfernt, die übrigen auf den neuen Blattindex umgestellt.
- **BrtBookView (158):** aktives und erstes Blatt neu zugeordnet.
- **Pivot-Caches (384–387):** entfernt. Beide Pivots lagen auf `Übersicht Besetzung`, das gelöscht
  wurde.
- **calcChain (Record 63):** gefiltert nach Sheet-ID (erstes Feld = iTabID, nicht Index).
- Nicht mehr erreichbare Parts sind per Relationship-Graph entfernt, Content-Types und `app.xml`
  angepasst.

Record-Offsets der Formeln (`werkzeuge/rgce.py`): BrtFmlaNum (9) bei 18, BrtFmlaString (8) nach dem
String, BrtFmlaBool und BrtFmlaError (10/11) bei 11, **BrtArrFmla (426) bei 17, BrtShrFmla (427)
bei 16**.

## Prüfungen, die gelaufen sind

- **`verify.py`:** Strukturprüfung bestanden. Alle rels-Ziele existieren, Content-Types
  vollständig, XTI verweisen auf dieselben Blattnamen, Namen 0–21 an gleicher Position, Blätter
  identisch.
- **`scanf.py`:** Alle ca. 48.600 Formeln der behaltenen Blätter binär geparst. Keine verweist auf
  ein gelöschtes Blatt.
- **`cmp2.py`:** Beide Dateien mit LibreOffice nach xlsx umgewandelt und verglichen. Werte und
  Formeln identisch, ebenso verbundene Zellen, bedingte Formatierung, Datenüberprüfung,
  Spaltenbreiten, Zeilenhöhen und Druckeinstellungen. Format-Abweichungen gibt es nur durch die
  LibreOffice-Exportnäherung; `styles.bin` ist identisch.

Aufruf: `python3 -I werkzeuge/build.py <in.xlsb> <out.xlsb> werkzeuge`. Die Analyse-Skripte nehmen
ebenfalls den Bibliotheksordner `werkzeuge` als letztes Argument.

## Offene Punkte (dem User angeboten, noch nicht beauftragt)

1. **Externer Link:** `Standard Config` hat rund 640 Formelbezüge auf die SharePoint-Datei
   `Mitarbeiterplanung_Produktivität_Bedarf.xlsb` und bremst beim Öffnen.
2. **185 kaputte Formeln je KW-Blatt:** `SVERWEIS(…;#BEZUG!;…)` in `WENNFEHLER`, schon im Original
   so.
3. **`'KW 01 2027'!A1`** enthält ca. 32.000 Tabulator- und Steuerzeichen (Müll).
4. **`Mitarbeiterplanung2027` fehlt.** Die KW-Blätter 2027 greifen auf `Mitarbeiterplanung2026` zu,
   das nur 2026 abdeckt.
5. **Wachstum über das Jahr:** Mit 52 KW werden es ca. 3 MB und ca. 190.000 Formeln. Empfehlung:
   abgeschlossene Wochen in Werte umwandeln und/oder pro Quartal archivieren.

## Warum Google Drive die Datei nicht öffnet

Google Tabellen kann `.xlsb` nicht importieren. Dazu kommen der externe SharePoint-Link und die
Pivots.
