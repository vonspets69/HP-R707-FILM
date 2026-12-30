# R707 FILM

Kokeiltu yhdellä HP R707 -kameralla ja ohjelmistoversiolla 2.00.24. Käytä varmuuskopioitua korttia ja vakaata virtalähdettä. Tyhjä ENRAW.XYZ kortin juuressa ottaa käyttöön dokumentoimattoman RAW-toiminnon. Käynnistä kamera uudelleen, ota yksi 5 MP kuva ja kopioi alkuperäinen JPEG tietokoneelle. Poista vain lisäämäsi tiedosto ja käynnistä kamera uudelleen, kun haluat palata tavalliseen kuvaukseen.

Asenna Python 3.12 ja suorita projektikansiossa Windowsilla

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Vedä alkuperäinen JPEG tiedoston R707-Filmi.cmd päälle. Avaa kuvan viereen syntyvän -filmi-kansion index.html. Samasta kuvasta syntyy DNG. Säilytä myös alkuperäinen tiedosto.

ARM-testiversiossa HP:n alkuperäiseen sovellukseen on liitetty Capture → Color -valikkoon Evening, Harbor, Silver, Slide, Street ja RAW + JPEG. Toiminta on testattu osissa emulaattorissa. Kamerassa on edelleen HP:n 2.00.24. Testin ELF-tiedostoa ei voi asentaa kameraan. Katso [käynnistys ja palautus](startup.md).
