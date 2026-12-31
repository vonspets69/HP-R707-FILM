# HP Photosmart R707 FILM v8.1 – Film Experience

**Kehitysversio.** V8.1:n aiempi koonti on testattu ARM-emulaattorissa. Kamerakuvien tunniste ei erota v8:aa ja v8.1:tä toisistaan. Päivitys voi estää kameran käynnistymisen. Palautusta keskeytyneen päivityksen jälkeen ei ole varmistettu.

**Kääntämättömät muutokset.** Valinnainen `FILM_ICON` lisää [36 × 26 pikselin filmirullan](../tests/film_roll.py) ja vaihtaa tekstin muotoon Vignette Off → 1 → 2. Kuvake ja teksti ovat samassa kokeilussa. Näiden muutosten ARM-testaus ja laitekoe ovat kesken. [Autofokus ja Auto ISO](af-ae-fi.md) ovat erillisiä tutkimuskokeita.

## Capture → Color

Color sisältää kolme HP:n väritilaa ja 13 filmiprofiilia. Viimeisen profiilin PRO Neg. Std jälkeen on vain HP:n Help... Valittu profiili näkyy JPEG-kuvan EXIF-tiedoissa.

## Capture → FILM settings

V8.1:ssä tämä kohta on suoraan Colorin alapuolella ennen Saturation-kohtaa. Seitsemän säätöriviä näyttävät nykyiset arvot. OK vaihtaa arvoa tai suorittaa valitun reseptitoiminnon ja sulkee alavalikon. Avaa FILM settings uudelleen nähdäksesi muutoksen. Pelkkä selaaminen ei muuta kuvaa. Myös ensimmäisen rivin OK toimii heti valikon avaamisen jälkeen.

| Valinta | Vaikutus |
| --- | --- |
| Film 100% → 75% → 50% | Pehmentää filmin värimatriisia ja sävykäyrää kohti tavallista kuvaa. Täysi voimakkuus ja WB Zero vastaavat v7:n sävyjä. |
| WB Zero → Warm → Cool | Lämmittää tai viilentää filmikuvan värejä kameran oman valkotasapainon jälkeen. Asetus voi sävyttää myös Acrosia. |
| Live On → Off | Etsimen arvio filmiväreistä. Off jättää etsimen HP:n tilaan. Etsin ei simuloi sävykäyriä, raetta, päiväystä tai vinjettiä. |
| Grain Off → Fine → Bold | Lisää kirkkauteen hienoa tai vahvaa kohinaa. Samoilla asetuksilla raekuvio toistuu. |
| Vignette 0 → 1 → 2 | Tummentaa reunoja kahdella voimakkuudella. |
| HP Stamp → Orange Stamp | Käyttää HP:n oman päiväysleiman tekstiä ja sijaintia. Kytke lisäksi Date & Time Imprint → Date päälle. Tarkista kellonaika ja päiväys ensin. |
| Bracket Off → On | Ottaa käyttöön alla kuvatun värien haarukoinnin. |
| Save C1 / Recall C1 | Tallentaa asetukset ensimmäiseen muistipaikkaan tai palauttaa ne. |
| Save C2 / Recall C2 | Toisen muistipaikan vastaavat toiminnot. |

Valitse filmiprofiili ennen voimakkuuden ja WB:n säätöä. HP:n Full Color, Black & White ja Sepia ohittavat nämä säädöt. Käytä raetta, vinjettiä ja oranssia päiväystä varten 5 MP:n asetusta. Ne on kohdistettu pääkuvaan ja 320 × 240 -esikatseluun. Pienimmän 160 × 120 -kuvan värit päivitetään, mutta näitä kolmea tehostetta ei lisätä siihen erikseen. Tehosteet voivat hidastaa tallennusta. ISO ja RAW-valinta pysyvät erillään.

## Reseptit ja haarukointi

C1 ja C2 ovat käyttöistunnon muistipaikkoja. Käynnistyksen oletuksiksi on valittu C1 Velvia 100, 75 %, Warm ja C2 CLASSIC Neg., 100 %, Cool. Tallenna omat versiot Save-toiminnolla. Recall palauttaa myös tehosteet ja Bracket-asetuksen. Tarkista Bracket uudelleen palautuksen jälkeen.

**Kolme peräkkäistä valotusta kamerassa.** Valitse kolme erilaista filmiprofiilia. Tallenna kaksi ensin C1- ja C2-paikkoihin. Valitse sitten kolmas aktiiviseksi. Aseta FILM settings → Bracket On ja kytke HP:n AE Bracketing käyttöön. V8 pyytää HP:n sarjaa ilman normaalia ±EV-askelta ja käyttää järjestystä aktiivinen, C1, C2. Kohde voi liikkua kuvien välillä. Käytä tavallista JPEG-tallennusta ja pidä asetukset samoina koko sarjan ajan. Sarjassa vaihtuvat filmiprofiili, vahvuus ja WB. Muut tehosteet ovat yhteisiä. Bracket Off palauttaa HP:n AE-toiminnan.

**Kolme versiota yhdestä valotuksesta tietokoneella.** Pidä HP:n AE Bracketing pois päältä. Valitse FILM settings → Bracket On ja Image Quality → 5MP RAW + JPEG. Pudota alkuperäinen tiedosto R707-Bracket.cmd:n päälle. Ensimmäinen versio on kameran alkuperäinen JPEG. Ohjelma kehittää samasta kennodatasta C1- ja C2-kuvat hakemistoon `build/brackets`. Ne käyttävät kokeellista tietokoneen RAW-kehitystä. Kameran muita tehosteita ei kopioida niihin. Tiedostoja ei korvata.

**Reseptin säilytys.** Kun Bracket on Off, saman työkalun syötteeksi annettu muokkaamaton v8-JPEG tuottaa asetukset JSON-tiedostoon. Näillä arvoilla reseptin voi syöttää uudelleen kamerassa. Kamerassa ei ole automaattista JSON-lukua. Tiedostoon upotettu asetustieto voi kadota kuvaa muokattaessa.

## Mitä on testattu

V8.1:n ARM-testit kattavat Capture-valikon luonnin ja vapautuksen, selaamisen molempiin suuntiin, OK-tapahtumien kohdistuksen sekä normaalin kuvaustilan ja My Moden rivit. Jos lisärivin muistivaraus epäonnistuu, Capture säilyttää alkuperäiset 16 riviään. Emulaattori jäljittelee muun muassa muistivaraajaa, fontteja ja näytön piirtoa.

Lisäksi testattiin 240 värivalintojen välistä siirtymää, molemmat muistipaikat, 13 etsimen asetuslohkoa, 1 404 pääkuvan ja pienempien kuvien sävyasetusten vertailua, synteettiset kirkkauspuskurit ja leimamaskit sekä haarukoinnin asetus- ja EXIF-polut. Neljän RAW-testitiedoston APP7-rivit säilyivät tavulleen. Käynnistyskuva purkautui samaksi kuin v7:ssä.

Etsimen päivitystiheys ja todellinen sävy, värikanavien järjestys, 5 MP:n muistialueiden käyttö ja ajoitus, valikoiden ulkoasu ja vieritys, sarjan toteutuminen ja vakaa toiminta ovat laitteella varmistamatta. Älä oleta, että emulaation asetusvertailu vastaa valmiin kuvan katselua. Jos kamera jumiutuu, keskeytä testisarja. Älä yritä toistaa kaatumista.

## Kamerakokeen havainnot

20 JPEG-kuvasta 14 sisälsi v8-sarjan asetustunnisteen. Alla on näiden 14 kuvan pääkuvan ja APP4-esikatselun kirkkauden suhde reunoilla. Arvo 1 merkitsee yhtä kirkkaita reunoja. Pystykuvissa esikatselun kuva-alue rajattiin vertailua varten kokoon 180 × 240.

| Pääkuva | Vignette | Kuvia | Reunojen kirkkaussuhde |
|---|---:|---:|---:|
| 2592 × 1952 | 1 | 6 | 0,735–0,745 |
| 2592 × 1952 | 2 | 1 | 0,498 |
| 1952 × 2592 | 2 | 7 | 0,970–1,013 |

Vaakakuvien reunat tummenivat suhteessa esikatseluun. Pystykuvissa vastaavaa eroa ei näkynyt. [Tehostekoodi](../demo/v8.S) tarkistaa nimenomaan vaakakuvan mitat. Pelkkä kirkkaussuhde ei osoita kummankaan kuvan absoluuttista tummennusta. Useassa 160 × 120 EXIF-pienoiskuvassa näkyi lisäksi poikkeava raja noin rivillä 40. Sen syy on avoin. Etsimen kuvaa ei mitattu tässä kokeessa.

Seuraavaksi kannattaa tarkistaa puskurien mitat, rivivälit ja rajat molemmissa asennoissa sekä käsitellä APP4-esikatselu ja EXIF-pienoiskuva erikseen.

## Paikallinen toistaminen

Käytä v7:n tarkistettua paikallista koontia, v4:n vertailutiedostoa ja projektin Python-ympäristöä. Luo uudessa työtilassa hakemistot `build/film-v8` ja `build/film-v8-1`. V8.1 käyttää v8:n ARM-objektia pohjana. Zopfli pakkaa käynnistyskuvan häviöttömästi uudelleen. Anna viimeiselle komennolle neljän APP7-testikuvan polut.

```sh
zig cc -target arm-freestanding-eabi -mcpu=arm9tdmi -c demo/v8.S -o build/film-v8/v8.o
python -m pip install zopfli==0.4.3 --target build/film-v8-1/tools
zig cc -target arm-freestanding-eabi -mcpu=arm9tdmi -c demo/v81.S -o build/film-v8-1/v81.o
python -B tests/check_v81.py a.JPG b.JPG c.JPG d.JPG
```

Testien läpäisyn jälkeen paikallinen koonti on `build/film-v8-1/R707-FILM-v8.1-EXPERIMENTAL.fwi`. Asennusta tai muistikortille kirjoittamista ei tehdä. Koonti kieltäytyy korvaamasta poikkeavaa tulostiedostoa.
