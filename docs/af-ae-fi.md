# R707 FILM – tarkennus ja automaattivalotus

## Kokeen toistaminen toisella tietokoneella

Precision, Low Light ja Smart Auto ISO ovat tutkimusehdotuksia.
Niitä ei ole lisätty kameran ohjelmistoon. [Film v8.1:n kehitystilanne](film-v8-fi.md)
on kuvattu erikseen.

[Koe](../tests/probe_af_ae.py) lukee olemassa olevan tiedoston ja ajaa valittuja
ARM-rutiineja Unicornissa. Se tarvitsee Pythonin ja Unicornin (testattu 2.1.4).
Syötteeksi käy [Film v7 -julkaisun](https://github.com/vonspets69/HP-R707-FILM/releases/tag/film-v7)
`tahiPP1t.fwi` tai paikallinen v8.1-tiedosto. Tarkastetut tarkennus- ja
valotusrutiinit ovat molemmissa samat. Koe tarkistaa tiedoston SHA-256:n.
Pidä tiedosto tietokoneella erillään kameran kortista. Esimerkiksi v7:n
voi tallentaa repon `build`-hakemistoon ja ajaa kokeen repon juuresta.

```powershell
python -m pip install unicorn==2.1.4
python -B tests/probe_af_ae.py build/tahiPP1t.fwi
```

Alla olevat koodiosoitteet ovat FWI-tiedostosiirtymiä. Kaikki
mittaukset ovat synteettisiä. Testi ei käytä kameraa, lue kuvia eikä tee buildia.

## Focus

* `0x2E8BF4` viittaa nimeen `Focus::m_pSemDSP_FOM`. Odotuskohdan
  `0x2EE470` polku lukee 12 tavua. Kolme 32-bittistä arvoa siirtyy
  kenttiin +0xE8, +0xEC ja +0xF0. Niiden optinen merkitys on avoin.
* `0x2ECD2C` laskee summan. Kun r6 on 1, se tallentaa osat ja summan.
  Summan paikka on Focus + 0x1634 + 96 × i, missä i on etumerkillinen
  sijainti. Sama paikka on Focus + 0x374 + 96 × (i + 50).
  Nolla voi tarkoittaa puuttuvaa mittausta. Muilla haaroilla on eri
  tallennustapa. Älä käytä negatiivisia apuarvoja tuoreina mittauksina.
* `0x2ECEDC` palauttaa kolme sijaintia ja pistelukua. Kutsu
  `0x2EA850` etsii parhaan ja sen ympäriltä kaksi muuta.
  `0x2EAD70` ja `0x2EADBC` käyttävät eri ehtoja. Paluuarvo yksin ei
  ilmaise onnistunutta tarkennusta. Myös nollakäyrä voi palauttaa ykkösen.
* `0x2EA8AC` kutsuu valinnaista arviota `0x2EF75C`. Se tarkistaa muun
  muassa kentät +0x1F, +0x24, +0x48 ja +0x6E. Koe asetti ehdot itse.
  Neljän pisteen sovitusikkunalla ja kolmen askeleen näytevälillä HP:n
  koodi arvioi paraabelin huipuksi sijainnin 10, kun paras mitattu oli 9.
  Emme tiedä milloin kamera ottaa tämän haaran normaalisti käyttöön.
* Arvion onnistuminen voi ohittaa hienohaun. Hienohaussa `0x2EABA8`
  mittaa, `0x2EABCC` vertaa ja `0x2EABE4` päivittää parhaan sijainnin.
  Askelia lasketaan kohdassa `0x2EB658`. Lopullinen päätös käsittelee
  tilan +0x104 ja rajat +0x6A ja +0x6C. Kohdassa `0x2EAF50` yksi
  haara käyttää ehdokasta pinosta +0x20. Lopussa on suunnasta riippuva
  väliliike ja siirto sekä sijainnin tallennus +0x74 ja +0x80.

### Precision

Ensimmäinen kokeiltava muutos on tarkistaa HP:n sovittama huippu, jos
todellisia lähimittauksia puuttuu. Arvion jälkeen käytetään HP:n
hienohakua rajatulla välillä. Verrataan keskustaa ja kahta naapuria
nykyisen pienimmän sallitun askeleen välein. Hyväksytään vain yksikäsitteinen
sisähuippu. Muuten pidetään HP:n päätös. Testissä tarkistettiin selvä huippu,
laskeva sarja, tasatulos ja puuttuva mittaus. Moottoria ei emuloitu.
Seuraavaksi pitää selvittää hienohaun alustus ja sovituksen jo lisäämien
arvojen erottaminen mitatuista. Pelkkä haaran vaihto ei riitä.

### Low Light

Epäilyttävän yksittäisen piikin kohdalla kokeillaan enintään kahta
lisämittausta samassa asennossa vakioidulla valotuksella. Käytetään kolmen
lukeman mediaania ja ajetaan ehdokkaiden vertailu uudestaan. Testissä
yksi tarkoituksella lisätty häiriö vaihtoi voittajan kohdasta 3 kohtaan 6.
Mediaani palautti kohdan 3. Tämä ei ole tarkennuksen osumatarkkuustesti.
Kahden vahvan eri etäisyyden, liikkeen tai matalan kontrastin tapauksessa
säilytetään HP:n epävarmuusilmoitus. Tutkimusta [kohinan vaikutuksesta
tarkennukseen](https://pubmed.ncbi.nlm.nih.gov/22164075/).

Ennen toteutusta varmista, että lisänäyte on uusi DSP-tulos ja linssi on
pysähtynyt. Säilytä HP:n keskeytykset, aikakatkaisut, apuvalo, liikerajat
ja suunnanvaihdon käsittely. Kokeile ensin vain Normal AF -tilassa.

## Smart Auto ISO

Kutsu `0x2CB4A8` johtaa rutiiniin `0x2D2F50`. Kokeessa käytettiin
haaraa r1 = 0, r2 = 0, automaattivalinnan lippua +0x2E ja käsin valittua
herkkyyttä +0x6A. `0x2D3B54` valitsee ohjelmataulukon arvot. Ehdotettu
säätö tapahtuu emulaattorin RAM-muistissa juuri ennen kutsua `0x2D33AC`.
HP:n koodi laskee sen jälkeen ajan, aikarajan ylityksen ja vahvistusarvon.
Zoomin lukeminen korvattiin seitsemällä keinotekoisella asennolla.

* Suunnitelma on tässä haarassa Exposure + 0x104C. Siinä +0 on aika
  mikrosekunteina, +4 on ylittynyt aikaraja tai nolla, +0x0E on ISO ja
  +0x10 vahvistukseen liittyvä arvo. `0x2D3E94` laskee aika-arvon
  +0x1A laskulla (+0x18) + (+0x12) − (+0x16). Yksi valotusaskel on 256.
* `0x2F1624` vertaa aikaa taulukkoon tiedoston kohdassa `0x4F460`.
  Seitsemän rajan arvot ovat 16666, 16666, 11111, 11111, 11111, 8000 ja
  8000 µs. Aikarajan käyttö tavoiteaikana on oma ehdotus.
  HP:n aikamuunnoksella `0x2D4918` ensimmäiset rajan alittavat tai sen
  täyttävät arvot ovat 1514, 1663 ja 1784. Herkkyyksiä 100, 200 ja 400
  vastaavat 1280, 1536 ja 1792.
* Jos Auto ylittäisi rajan, nosta herkkyyttä yksi askel kerrallaan
  enintään ISO 400:aan. Päivitä sekä +0x18 että +0x0E ja anna HP:n
  laskea valotus uudelleen. Säilytä pidempi aika ja varoitus jos valo
  ei riitä. Vältä erillistä EXIF-korjausta.

287 Auto-tapausta kattoivat 7 zoomiasentoa ja 41 kirkkaussyötettä.
178 valotusta lyheni. Niistä 28 pääsi tavoiteaikaan. Kaikissa 861
käsivalinnan vertailussa seuratut kentät pysyivät samoina.

| Zoomindeksi | Kirkkaussyöte / 256 | HP | Ehdotus |
|---|---:|---|---|
| 0 | 2 | ISO 200, 32,36 ms | ISO 400, 16,18 ms |
| 3 | 3,5 | ISO 200, 17,98 ms | ISO 400, 8,99 ms |
| 6 | 5 | ISO 200, 12,71 ms | ISO 400, 6,36 ms |
| 0 | −2 | ISO 100, 1035,48 ms | ISO 400, 258,87 ms |

Ennen firmwaremuutosta erota salama, erikoisohjelmat, video, haarukointi
ja valotuksen lukitus. Selvitä myös myöhemmät korjaukset ja kennolle
päätyvä vahvistus. Testaa erikseen Auto ja käsisäädöt. [HP:n ohjeen
sivu 65](https://www.hp.com/ctg/Manual/c00093767.pdf#page=65) kuvaa
ISO-herkkyyden vaikutuksen kohinaan ja valotusaikaan.

## Kameravertailu

Ota lähtöarvot nykyisellä ohjelmistolla. Pidä kohde, zoom, kuvausetäisyys
ja valaistus vakiona. Mittaa tuetulla kameralla tarkennuksen toistuvuus
ja viive sekä hyvässä että hämärässä valossa. Käytä erillistä sarjaa
käsivaralta valotusajan vaikutuksen arviointiin. Tarkista JPEG:n ISO,
aika, aukko, kirkkaus ja kohina. Pelkkä EXIF ei todista tarkennusvirhettä.
