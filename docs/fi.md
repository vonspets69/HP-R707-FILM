# R707 FILM

Kokeiltu yhdellä HP R707 -kameralla ja ohjelmistoversiolla 2.00.24. Käytä varmuuskopioitua korttia ja vakaata virtalähdettä. Tyhjä ENRAW.XYZ kortin juuressa ottaa käyttöön dokumentoimattoman RAW-toiminnon. Käynnistä kamera uudelleen, ota yksi 5 MP kuva ja kopioi alkuperäinen JPEG tietokoneelle. Poista vain lisäämäsi tiedosto ja käynnistä kamera uudelleen, kun haluat palata tavalliseen kuvaukseen.

Asenna Python 3.12 ja suorita projektikansiossa Windowsilla

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Vedä alkuperäinen JPEG tiedoston R707-Filmi.cmd päälle. Avaa kuvan viereen syntyvän -filmi-kansion index.html. Samasta kuvasta syntyy DNG. Säilytä myös alkuperäinen tiedosto.

**Film v2 on kokeellinen.** Ensimmäinen versio käynnistyi R707:ssä. Capture → Color -valikkoon lisättiin alkuperäisten vaihtoehtojen rinnalle Evening, Harbor, Silver, Slide, Street ja RAW + JPEG. Kamera kaatui, kun Silver vahvistettiin OK-painikkeella.

Film v2 on käännetty ARMv4T-käskykannalle. Kaikki 72 vaihtoa yhdeksän vaihtoehdon välillä läpäisivät TI925T-emulaatiotestin. Film v2 käynnistyi kamerassa, mutta etsimeen saattoi jäädä mustavalkoinen kuva. [Esikatselun korjaus](menu.md#live-view-on-the-camera) on testattu emulaattorissa. Sen toiminta kamerassa ja [palautus keskeytyneen päivityksen jälkeen](palautus.md) ovat vielä varmistamatta. Katso [laitekoe ja korjaus](startup.md#first-device-test-and-color-correction).
