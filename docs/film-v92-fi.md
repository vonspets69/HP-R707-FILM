# HP R707 FILM v9.2 · Analog Moden kameratesti ja loki

## Kameratesti yhdellä HP Photosmart R707:llä

Käyttäjä vahvisti päivityksen onnistumisen, Mode On -tilan ja laskurin näkymisen. Kamera kuvasi yhden 12 ruudun rullan Velvia 100 -asetuksella. Lokissa oli 40 tapahtumaa ja kummassakin rullatiedostossa yksi ehjä 512 tavun tietue. Tiedostojen järjestysnumerot 40 ja 41 sekä tilat täsmäsivät lokin loppuun.

| Tapahtuma | Määrä | Havainto |
| --- | ---: | --- |
| MODE | 4 | Rulla käynnistyi, täysi rulla kytkettiin pois ja takaisin päälle, lopuksi tila tyhjeni. |
| SHOT | 12 | Jokainen varaus onnistui. |
| JPEG | 12 | Kaikki tallennukset kuitattiin onnistuneiksi. Laskuri eteni yhdellä kerrallaan arvoon 12/12. |
| SHOW | 12 | Käyttöliittymä vastaanotti ruudut 01–08 ja 10–12 sekä rullan loppuilmoituksen. |

SD-virheitä ei kirjautunut. Valokuvien sisältöä ei tarkastettu. SHOW kertoo näyttöpyynnön vastaanotosta. Näytön fyysistä piirtoa tai näkyvyysaikaa ei mitattu. Viimeisen SHOW-rivin arvo 13 tarkoittaa täyden rullan tilassa tekstiä **END OF ROLL**.

### Laskurin viive

Käyttäjä havaitsi, että kortille kirjoittaminen alkaa heti kuvanoton jälkeen ja kestää pitkään. V9.2 odottaa tallennusviestiä ja tiedoston tarkistusta ennen laskuripalautetta. Lokissa ei ole aikaleimoja, joten viiveen kestoa tai sen jakautumista kirjoituksen ja tarkistuksen kesken ei voi laskea.

Seuraavan version tavoite on näyttää juuri valotettu ruutu heti kuvanoton jälkeen, esimerkiksi **01/12** ja pieni tallennusmerkki. Onnistunut tallennus vaihtaisi näytön arvoon **02/12** tai viimeisellä ruudulla tekstiin **END OF ROLL**. Virhetilanteessa ruutunumero säilyisi ja kamera näyttäisi virheilmoituksen. Näyttö ei saisi viivästyttää seuraavaa laukaisua. Tämä on ehdotus tulevaan versioon.

### Miksi 09/12 jäi välistä?

Kahdeksannen tallennuskuittauksen ja yhdeksännen varauksen välissä ei ole SHOW-riviä. [Näyttökoodi](../demo/v9_lcd.c) peruu odottavan näyttöpyynnön, kun laukaisin painetaan puoliväliin tai pohjaan. [Vertailutestissä](../tests/check_v92_counter.py) normaali sarja tuotti 41 riviä. Puolipainallus heti kahdeksannen kuvan tallennuksen jälkeen tuotti tavulleen kameran 40-rivistä lokia vastaavan tuloksen. Molemmissa sarjoissa kaikki 12 kuvaa kirjautuivat. Lokista puuttuu painallusten ajoitus, joten kamerassa tapahtuneen ohituksen syy jää avoimeksi.

Seuraavassa laitetestissä kannattaa verrata rauhallista ja nopeaa kuvausta, kokeilla 24 ruudun rullaa sekä tarkistaa keskeneräisen rullan jatkuminen normaalin sammutuksen jälkeen. Anna kortin kirjoituksen aina päättyä ennen sammuttamista.

## V9.1:n SD pair -virhe

V9.1:n asennus onnistui käyttäjän mukaan. Telakan siirtopainike toimi ja kortti näkyi levyasemana. Analog Mode jäi pois päältä. Näytössä luki SD pair, laskuri puuttui ja LCD jäi päälle.

V9.1:n A-tiedoston koko oli 1 024 tavua. Siinä oli peräkkäin alustustietue 0 ja käyttöönottotietue 2. B-tiedostossa oli alustustietue 1. Kaikki kolme olivat saman rullan tietueita ja jokainen CRC32 täsmäsi. Tietue 2 vastasi profiilia Velvia 100, pituutta 12 ja nollaa käytettyä ruutua. V9.1 hylkäsi A:n, koska ensimmäisen 512 tavun jälkeen löytyi lisää dataa. Syytä siihen, miksi kameran tiedostoajuri jatkoi tiedoston lopusta, ei ole eristetty. V9.2 tarkistaa ja kohdistaa tiedostosijainnin erikseen ja hyväksyy myös loppuun lisätyn ehjän uusimman tietueen. Katkennut viimeinen tietue tai vioittunut tarkistussumma estää hyväksymisen.

## Käyttö ja lokin lukeminen

V9.2 käyttää tiedostoja `R92FILMA.DAT`, `R92FILMB.DAT` ja `R92LOG.TXT` kortin juuressa. Aiemman epäonnistuneen kokeen rullaa ei aktivoida uudelleen. Valitse ensin Film ja Frames, säädä muut valinnat ja hyväksy Mode painamalla OK. Kun Mode näyttää On, valitse EXIT. 12 ruudun rullalla ensimmäinen laskuri on **01/12**. Tavoitteena on, että se näkyy noin 2 sekuntia ja näyttö sammuu. Ensimmäisen onnistuneen kuvan jälkeen pitäisi näkyä **02/12**. Jos aktivointi epäonnistuu, merkitse ilmoitus muistiin. Anna kameran lopettaa kirjoitus ennen USB-siirtoa.

Loki syntyy kamerassa Mode-valinnan yhteydessä. Sitä ei luoda pelkällä päivitystiedoston kopioinnilla. Loki sisältää neljän merkin tapahtuman, järjestysnumeron, rullatilan ja kaksi tapahtumakohtaista lukua. Kaikki luvut ovat heksadesimaalisia. Rivi on 48 tavua, enimmäismäärä normaalikäytössä 1 024 riviä. Kuvia, kuvatiedostojen nimiä tai laitetunnisteita ei kirjata. Jos kortille ei voi kirjoittaa, myös loki voi puuttua. Lokin ongelma ei yksin estä rullan käyttöä.

| Tunnus | Tulkinta |
| --- | --- |
| MODE | Rullan latauksen, keskeytyksen, jatkamisen tai päättämisen tulos |
| OPEN, WRIT, CLOS | Tiedoston avaus, kirjoitus tai sulkeminen epäonnistui |
| SEEK, VRFY, PAIR | Tiedostosijainnin, takaisinluvun tai tietueparin tarkistus epäonnistui |
| SHOW | Laskurin näyttöpyyntö saavutti käyttöliittymän. Fyysinen näkyminen varmistetaan kamerasta. |
| SHOT | Ruudun varaus ja sen SD-virhekoodi |
| JPEG | Tallennusviesti ja liput SD-virheelle, kirjoitusvirheelle, sulkemiselle ja lopulliselle kuittaukselle |

MODE- ja tiedostovirheriveillä näkyvät viimeksi talletettu I/O-tulos ja virhenumero. Jälkimmäinen voi olla nolla, jos HP ei palauttanut virhenumeroa tai hylkäys johtui tiedoston sisällöstä. Lukija ei muuta lokia. Esimerkiksi kun kortti on D-asemassa, suorita repon juuressa

```powershell
python -B tests/read_v92_log.py D:\R92LOG.TXT
```

## Koonti ja testit

Käytä [v9.1:n koontiohjeen](film-v9-fi.md) lähtötiedostoja. Komento `python -B tests/release_v9.py build/film-next/R707-FILM-v8.2-EXPERIMENTAL.fwi` luo paikallisen koonnin hakemistoon `build/film-v9-2`. V9.2:n SHA-256 on `b2e98e7f1acb295c2c547232e3374a298e57269ca35c876566ae6b90404f271e`.

ARM-emulaatiossa testattiin tiedoston alusta kirjoittaminen, loppuun avautuva tiedosto ja pakotettu lisäys loppuun, tilan palautus, katkennut ja vioittunut tietue, lokin avausvirhe, kokoraja ja vieraan tiedoston säilyminen. Testeihin kuuluivat myös 36 simuloitua JPEG-tallennusta, 13 kuvausvirhettä ja viisi käyttöönoton virhetapausta. Kuvasarjan 1 404 tapausta, 240 profiilinvaihtoa sekä päivitysmallin 8 120 sivua läpäisivät tarkistukset.
