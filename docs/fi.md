# R707 FILM

## [FILM v13.6 SPEED TEST](https://github.com/vonspets69/HP-R707-FILM/releases/tag/film-v13.6)

Vain HP Photosmart R707 -kameralle. Kokeellinen päivitys voi estää kameran käynnistymisen. Emulaatiotestit läpäisty, kameratesti on kesken. [Asennus ja tarkistussumma](../README.md#install).

v13.6 pyyt�� kameraa k�ynnist�m��n esikatselun uudelleen videonapilla tehdyn filminvaihdon j�lkeen. Valitse Live Preview On ja vaihda Acrosista Velviaan. Tarkista kahden sekunnin kuluttua, palaavatko v�rit. Kameratesti on kesken.

v13.5 avaa Live View'ssa videonapista HP:n tilaikkunan, jossa n�kyy nykyinen filmi. Uusi painallus kahden sekunnin sis�ll� vaihtaa filmi�. Live View palautuu kahden sekunnin kuluttua viimeisest� painalluksesta. Silm�nseuranta on erillinen emulaatiokoe.

v13.4:n kameratestin nopeimman kolmikon kuvav�lit olivat 1,86 ja 2,88 sekuntia. Seuraavaan kuvaan kului 16,59 sekuntia.

v13.4 seuraa enint��n nelj�� keskener�ist� yksitt�iskuvaa. Kamera voi hyv�ksy� nelj�nnen laukaisun jo ensimm�isen kuvan tallentuessa. Kaikki kolme n�ytt�tilaa l�p�isiv�t emulaatiotestin. Alle kolmen sekunnin kuvav�lit ja toiminnan vakaus pit�� viel� varmistaa kameralla. K�yt� yksitt�iskuvausta ilman salamaa. Pre-AF ja silm�nseuranta ovat erillisi� ARM-kokeita.

v13.3 n�ytt�� ensimm�isell� videonapin painalluksella nykyisen filmin. Seuraava painallus kahden sekunnin sis�ll� vaihtaa filmi�. Edellinen n�ytt�tila palautuu kahden sekunnin kuluttua viimeisest� painalluksesta. Toiminto on k�yt�ss� Analog Modessa kuvausvalmiina.

Odottava laukaisu saa etusijan laskurin avaamiseen n�hden. Laskurin piirt�minen keskeytyy tallennuksen ajaksi. Nopeus on viel� mitattava kamerassa. Pre-AF ja Eye AF ovat erillisi� ARM-kokeita.

## Aiemmat versiot

v13.1 jumittui laskurin�kym�ss� ensimm�isell� laukaisulla. v13.2 est�� laskurin avaamisen uudelleen laukaisusta poistumisen ja tallennuksen aikana. Korjaus on kokeellinen.

Analog Modessa kameran p��ll� oleva videonappi vaihtaa seuraavaan filmiin kuvausvalmiina. Filmin nimi n�kyy Live View -n�kym�n uudelleenpiirrossa ja laskurissa. Pime�ss� tilassa laskuri avautuu hetkeksi.

v13.1 seuraa enint��n kolmea keskener�ist� yksitt�iskuvaa. Kamera ratkaisee, milloin uusi laukaisu onnistuu. R129LOG.BIN kirjaa valitun n�ytt�tilan ja alle 250 ms sis�ll� yhdistetyt jonopainallukset. Niihin voi kuulua aitoja nopeita painalluksia. Kolmen kuvan nopeus on viel� mitattava kameralla. Eye AF on erillinen ARM-koe.

Analog Mode suojaa tallennuksen aikana kahta ensimm�ist� puolipainalluksen vapautusta HP:n tapahtumien yhdist�miselt�. Viimeisin odottava painallus s�ilyy enint��n kaksi sekuntia. Se ei en�� muuta v�litetyn laukaisun aikaleimaa. Alle kolmen sekunnin kuvav�li on kameratestin tavoite. Silm�nseuranta on erillinen tietokonekoe.

Filmilistan alussa ovat Acros ja Velvia 100. Tallennettu filmivalinta ja reseptit säilyvät.

Kameran takana oleva Print-painike vaihtaa kuvausnäkymää järjestyksessä Live View → laskuri → tyhjä näyttö → Live View. Kun Analog Mode on pois päältä, laskuri ohitetaan. Tyhjä näyttö pysyy valittuna myös tallennuksen aikana. Valikot ja kuvien katselu ovat etusijalla. Telakan siirtopainike ja Share toimivat kuten ennen.

Iso valkoinen tiimalasi näkyy Live View -näkymän ja laskurin keskellä, kun uusi laukaisu joutuu odottamaan tallennuksen aikana. Se poistuu seuraavalla näytön päivityksellä, kun jono sallii kuvauksen. Kortille kirjoittaminen voi vielä jatkua.

Versio 12.9 asettaa jokaisella käynnistyksellä näytön kirkkaudeksi High ja äänenvoimakkuudeksi Low myös silloin, kun kameraan on tallennettu muut arvot. Voit muuttaa niitä Setup-valikosta käytön aikana.

Valitse FUJIFILM Analog Mode -valikosta filmi ja halutessasi resepti. Aseta Mode päälle. Strength 50 % vastaa reseptin perusvoimakkuutta. Grid näyttää 3×3-ruudukon. Päiväysleima valitaan HP:n omasta valikosta. Jonotettu laukaisu voi tapahtua viiveellä.

Käytä yksittäiskuvausta. Kamera kaatui kerran v12.8:n Burst-tilassa. Versiossa v12.8.1 Analog Mode estää sarjakuvauksen ja vanhan AF-kehyksen suodatus kattaa kaksi uutta piirtoreittiä. Kameratesti on vielä kesken.

Yksittäiskuvauksessa voi olla kaksi kuvaa käsittelyssä ja yksi odottava pyyntö. Laukaisu voi tapahtua vielä noin kaksi sekuntia painikkeen vapauttamisen jälkeen. Menu ja Play peruuttavat odottavan pyynnön.

V12.8:n testissä kuvien 193 ja 194 valotustapahtumien väli oli 1,892 sekuntia. Muut kuvavälit ylittivät kolme sekuntia. Yhdeksän Burst-kuvan lokissa oli kerrallaan yksi seurattu kuva.

Kortin R129LOG.BIN säilyttää viimeisten 32 kuvan ajoitustiedot. [Lokuskripti](../tests/read_log129.py) tarkistaa tietueiden CRC-arvot.

## Aiempien versioiden tutkimus

[Film v8.1](film-v8-fi.md) erottaa FILM settings -säädöt Color-valikosta. Ohjeessa kuvataan myös kamerakokeen vinjetointi- ja esikatseluhavainnot. Filmirullakuvake ja Vignette Off -teksti ovat vielä kääntämättä.

[Precision AF, Low Light AF ja Smart Auto ISO](af-ae-fi.md) ovat kokeellisia ehdotuksia. Niiden emulaatiotestin voi ajaa tietokoneella v7:n tiedostolla ilman kameraa tai uutta koontia.

## Film v7

[Film v7](film-v7.md) lisää **Capture → Color** -valikkoon kuusi profiilia. ASTIA/SOFT, CLASSIC Neg., REALA ACE, ETERNA BLEACH BYPASS, PRO Neg. Hi ja PRO Neg. Std täydentävät seitsemää aiempaa profiilia. Värit ovat omia tulkintoja. Valitse profiili OK-painikkeella. Nimi tallentuu kuvan EXIF-tietoihin. RAW + JPEG valitaan edelleen erikseen Image Quality -valikosta.

V7 säilyttää [v6:n käynnistyskuvan](film-v6.md). Emulaatiotestit läpäistiin. Pitkien nimien näkyminen, valikon vieritys ja vakaus kamerassa ovat vielä varmistamatta.

## Film v5

[V5:n kameratestissä](film-v5.md#camera-test) kaikki seitsemän JPEG-kuvaa ja niiden 14 tallennettua esikatselukuvaa vastasivat EXIFiin merkittyä profiilia. Acros oli mustavalkoinen kaikissa kolmessa koossa. Kuuden yhteisen profiilin keskimääräinen RGB-ero pääkuvaan pieneni v4:stä v5:een isossa esikatselussa 16,2:sta 4,3:een ja EXIF-pikkukuvassa 17,5:stä 6,6:een asteikolla 0–255.

Color-asetus vaihtuu vasta OK-painalluksella. Etsin käyttää filmiprofiileilla tavallista värikuvaa. V5 käsittelee puuttuvan valikkorivin ja käyttää värilaskentaan HP:n varaamaa pinotilaa. V4:n kolmesti jumittunut kamera toimi koko v5-testisarjan ajan ilman ilmoitettuja jumeja. Vian tarkka syy ja pitkäaikainen vakaus ovat edelleen avoinna. Sarjassa kuvattiin salamalla, ISO 100:lla ja JPEG-tallennuksella.

## Film v4

V4 korostaa seitsemän JPEG-profiilin keskinäisiä eroja. [Vertailussa](film-v4.md) kaikki 21 profiiliparia erottuivat laskennallisesti aiempaa selvemmin. Kuusi uutta JPEG-kuvaa vastasi EXIF-merkintöjään. X-TRA 400 puuttui sarjasta. Molemmat esikatselut jäivät ilman filmivärejä.

## Film v3

Valitse JPEG-kuvan sävy kohdasta **Capture → Color**. Velvia 100, Provia 100F ja X-TRA 400 ovat [M-Filmin taulukoista sovitettuja arvioita](film-v3.md). Nostalgic Neg., Eterna Cinema, Acros ja Classic Chrome ovat omia tulkintoja. ISO valitaan erikseen. Etsin käyttää filmityyleillä tavallista värikuvaa. EXIF-kenttään ImageDescription kirjataan valittu nimi.

**Image Quality → 5MP RAW + JPEG** tallentaa kennodatan JPEG-tiedoston sisään. Tavallinen kuvakoko palauttaa JPEG-tallennuksen. Pidä ENRAW.XYZ poissa kortin juuresta, jos haluat oletukseksi JPEG:n. V3:n seitsemän filmiprofiilia ja EXIF-nimet tunnistettiin kameran testikuvista. Kameratestissä vertaa saman kohteen kuvia samalla valotuksella ja valkotasapainolla.

## Alkuperäisen ohjelmiston RAW-toiminto

Kokeiltu yhdellä HP R707 -kameralla ja ohjelmistoversiolla 2.00.24. Käytä varmuuskopioitua korttia ja vakaata virtalähdettä. Tyhjä ENRAW.XYZ kortin juuressa ottaa käyttöön dokumentoimattoman RAW-toiminnon. Käynnistä kamera uudelleen, ota yksi 5 MP kuva ja kopioi alkuperäinen JPEG tietokoneelle. Poista vain lisäämäsi tiedosto ja käynnistä kamera uudelleen, kun haluat palata tavalliseen kuvaukseen.

Asenna Python 3.12 ja suorita projektikansiossa Windowsilla

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Vedä alkuperäinen JPEG tiedoston R707-Filmi.cmd päälle. Avaa kuvan viereen syntyvän -filmi-kansion index.html. Samasta kuvasta syntyy DNG. Säilytä myös alkuperäinen tiedosto.

**Film v2 on kokeellinen.** Ensimmäinen versio käynnistyi R707:ssä. Capture → Color -valikkoon lisättiin alkuperäisten vaihtoehtojen rinnalle Evening, Harbor, Silver, Slide, Street ja RAW + JPEG. Kamera kaatui, kun Silver vahvistettiin OK-painikkeella.

Film v2 on käännetty ARMv4T-käskykannalle. Kaikki 72 vaihtoa yhdeksän vaihtoehdon välillä läpäisivät TI925T-emulaatiotestin. Film v2 käynnistyi kamerassa, mutta etsimeen saattoi jäädä mustavalkoinen kuva. [Esikatselun korjaus](menu.md#live-view-on-the-camera) on testattu emulaattorissa. Sen toiminta kamerassa ja [palautus keskeytyneen päivityksen jälkeen](palautus.md) ovat vielä varmistamatta. Katso [laitekoe ja korjaus](startup.md#first-device-test-and-color-correction).
