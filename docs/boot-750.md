# R707:n käynnistyslataajan 7,50 lukeminen

Kamerasta ilmoitettu BOOT-rivi oli `7,50 :20040120`. Kameran sovelluksen versio on 2.00.24. Tarkastuksessa ei saatu käynnistyslataajan ohjelmakoodia. Käyttäjän mukaan ensimmäinen Film-päivitys valmistui ja kamera näytti uuden valikon. Silver-valinnan vahvistaminen aiheutti virheen. Korjatun version toiminta kamerassa ja palautuminen keskeytyneestä päivityksestä ovat avoimia.

## Havainto USB-yhteydestä

ANUBIKSEN PTP-kyselyssä kamera ilmoitti yhden tallennusalueen `0x00420001`. Kaikki kymmenen kohdetta kuuluivat siihen. Neljän kansion lisäksi kamera ilmoitti yhden JPEG-kuvan, kaksi XML-tiedostoa, yhden DAT-tiedoston ja kaksi tyhjää kohdetta. Kapasiteettikentän kaikki bitit olivat ykkösiä, joten siitä ei päätelty kokoa. Ilmoitetuissa komennoissa ei ollut NOR-lukutoimintoa. Kysely luki metatiedot. Se ei kata muita USB-tiloja.

## Mitä huoltovalikosta löytyi

HP:n ajurin aluerutiini on tavuiltaan sama päivitysohjelmassa ja kamerasovelluksessa. ARM-emulaattori suoritti alkuperäiset koon, taulukon ja rajojen kyselyt ilman kytkentää fyysiseen muistiin. Jokainen 35 aloituskohdasta tunnistettiin. Yhdellä tavulla siirretyt kohdat hylättiin.

| Ajurin alkukohta | Loppuraja, ei mukana | Jaottelu |
| --- | --- | --- |
| `0x02000000` | `0x02004000` | 1 × 16 KiB |
| `0x02004000` | `0x02008000` | 2 × 8 KiB |
| `0x02008000` | `0x02010000` | 1 × 32 KiB |
| `0x02010000` | `0x02200000` | 31 × 64 KiB |

Ajurin koko alue on 2 MiB. Ensimmäinen 16 KiB on täsmälleen BOOT-tekstin hakualue. Käynnistyslataajan koko, fyysisen piirin tyyppi ja mahdolliset muut käynnistysvaiheet ovat tuntemattomia.

REA:n ARM-skannaus kattoi tiedoston välin `[0x1A2860, 0x1A8460)`. Se tunnisti osoitevakioita. Erillisessä ARM-tarkastelussa tunnistettiin 17 latauskäskyä, jotka käyttivät muotoa `LDR Rd, [r4, #0x10]`. Tunnistetut käyttökohdat liittyivät versiotietojen näyttöön, muistitestiin ja nollaukseen. Haku ei kata kaikkia mahdollisia rekistereitä, epäsuoria kutsuja tai muuta ohjelmistoa.

**Älä käytä FLASH MEMORY- tai FLASH RESET -toimintoja kopiointiin.** Koodi sisältää kirjoittavia toimintoja. Niitä ei ajettu. Myös tiedostonimet tarkistettiin. `lcdtst.raw` avataan lukutilassa, `FMDMP%d.TXT` luettelee tiedostonhallinnan kohteita ja `0EVT.BIN`-polulla käsitellään olemassa olevan tiedoston sisältöä. Yksikään tarkastelluista poluista ei osoittanut BOOT-alueen vientiä SD-kortille.

## Voiko huoltovalikko kopioida NOR-muistin kortille?

Tutkituista 2.00.24-version huoltotoiminnoista ei löytynyt tätä mahdollisuutta. Testit 1 ja 8 käsittelevät itse muodostamaansa lukusarjaa. Testi 12 muuttaa muistin sisältöä. Älä kokeile sitä varmuuskopion saamiseksi.

| Toiminto | Havainto | Menetelmä |
| --- | --- | --- |
| Test 1, NAND FLASH MEMORY | `C:\HP_112A` sisältää 65 535 peräkkäistä 16-bittistä lukua | ARM-emulointi |
| Test 8, MEMORY CARD | `B:\HP_1127` sisältää täsmälleen saman sarjan myös ilman näyttötekstejä | ARM-emulointi |
| Test 12, FLASH MEMORY | Alue alkaa 16 KiB:n kohdalta ja päättyy ennen 64 KiB:n rajaa. Testi käsittelee 48 KiB:tä ja ohittaa BOOT-haun alueen. | Koodin tarkastelu ilman suoritusta |
| Kalibrointitiedosto | `B:\HP_CALS.DAT` muodostetaan moduuleista ja kentistä XML-muodossa | Erillisen kalibrointirutiinin ja muotoilutekstien tarkastelu |

REA yhdisti tiedostonimet kahteen osoitevakioon. Kummallekin löytyi neljä viittausta. Tutkitussa tiedostovälissä `[0x1A2860, 0x1A8500)` löytyi kaksi suoraa ARM-kutsua tunnistettuun kirjoitusrutiiniin. Tämä tarkistus ei sulje pois muita rajapintoja, epäsuoria kutsuja tai muiden ohjelmaversioiden toimintoja.

Testissä `tests/check_service_files.py` alkuperäiset ARM-silmukat kutsuivat emuloitua tiedostojärjestelmää. NOR-alue jätettiin kokonaan pois emulaattorin osoiteavaruudesta. Molemmat testit kirjoittivat pinossa olevasta laskurista luvut 0–65 534 vähiten merkitsevä tavu ensin. Jokainen 131 070 tavusta tarkistettiin. Rutiinit avasivat tiedoston uudelleen, vertasivat luvut ja pyysivät lopuksi siivousta. Kun kahdeksannen luvun yksi bitti muutettiin takaisinluvussa, korttitesti palautti virheen luettuaan 16 tavua. Mitään näistä huoltotesteistä ei käynnistetty kamerassa.

Toistamiseen tarvitaan [alkuperäiset REA-raportit ja PowerShell-muuttujat](startup.md#where-the-boot-line-comes-from). Komennot suoritetaan projektin juuresta.

```powershell
node $cli inspect-file-strings $stock --offset 374784 --length 1024 --min-length 3 --encodings utf-8 --detail complete --no-retain --json | Set-Content -Encoding utf8 "$dir/service-paths.json"
node $cli inspect-firmware-mmio $stock --architecture arm-a32 --base-address 0x07ffd67c --scan-offset 1714272 --max-scan-bytes 23712 --mmio-only=false --detail complete --no-retain --json | Set-Content -Encoding utf8 "$dir/service-io-arm.json"
python -B tests/check_service_files.py ../HP-R707
```

## USB-diagnostiikka ja muut huoltotoiminnot

ANUBIS näki kytketyn R707:n WPD-laitteena. Tunnus oli `03f0:6b02`, luokka `06/01/01` ja palvelu `WUDFWpdMtp`. Samalla laitetunnuksella ei näkynyt erillistä sarjaporttia. Kameran GetDeviceInfo-vastaus sisälsi 17 PTP-operaatiota. WPD ilmoitti nolla valmistajakohtaista operaatiota. Tuntemattomia komentoja ei lähetetty.

[HP:n ohjeen sivu 119](https://www.hp.com/ctg/Manual/c00093767.pdf#page=119) kuvaa Digital Camera- ja Disk Drive -tilat. Alkuperäisestä tiedostosta löytyivät kuvansiirron ja massamuistin USB-kuvaukset. Vain kuvansiirtotila tarkistettiin tässä kokeessa fyysisellä kameralla.

| Havainto | Mitä tarkistus osoitti |
| --- | --- |
| Binford Mini-Monitor | Ohjetekstit kuvaavat myös muistin näyttämistä. Emulaattorissa pelkkä tulostusrutiini lähetti synteettisen tekstin merkki kerrallaan rekisteriin ja muutti rivinvaihdon CRLF-muotoon. Toiminta viittaa sarjakonsoliin. Fyysistä liitäntää tai yhteyttä PTP:hen ei vahvistettu. |
| CUSBDBG ja USBSTILL | Koodi viittaa USB-diagnostiikan luokkaan. Kuvansiirron alustuksessa on erillinen tehdastilan haara. Tavallisen tilan tunnisteet vastasivat Windowsin havaintoa. |
| TinCup | Firmware sisältää testiprotokollan sekä kuvauksen ja kuvankäsittelyn testikomponentteja. Näistä ei varmistunut NOR-kopion vientiä. |
| MemRead | Teksti palautuu CMemoryReader-luokan nimikyselystä. Se ei yksin osoita USB-toimintoa. |

REA:n kahden rajatun skannauksen perusteella tarkistettiin 351 osoitevakion latausta USB-ohjelmaa sisältävältä alueelta ja 40 monitorin ympäristöstä. USB-alueen suorien ARM-haarojen kohteissa ei havaittu valittua monitorin pää- tai tulostusrutiinia eikä kolmea tarkastettua NOR-ajurin rutiinia. Kutsuja osoittimien, muiden toimintatilojen tai välirutiinien kautta ei voida sulkea pois. Käynnistyslataajan 7,50 oma koodi puuttuu edelleen.

Toistamiseen käytetään [aiempia REA-asetuksia](startup.md#where-the-boot-line-comes-from) ja alkuperäistä 2.00.24-tiedostoa. Paikallinen testi ei avaa kameraa tai käynnistä monitoria.

```powershell
node $cli inspect-firmware-mmio $stock --architecture arm-a32 --base-address 0x07ffd67c --scan-offset 3080192 --max-scan-bytes 143360 --mmio-only=false --detail complete --no-retain --json | Set-Content -Encoding utf8 "$dir/usb-arm.json"
node $cli inspect-firmware-mmio $stock --architecture arm-a32 --base-address 0x07ffd7c8 --scan-offset 151552 --max-scan-bytes 12288 --mmio-only=false --detail complete --no-retain --json | Set-Content -Encoding utf8 "$dir/platform-monitor.json"
python -B tests/check_usb_diagnostics.py ../HP-R707
```

## Voiko USB-yhteys välittää Mini-Monitorin liikennettä?

**Tarkistetussa versiossa 2.00.24 ei löytynyt valmista USB-yhteyttä Mini-Monitoriin.** Tämä tarkentaa aiempaa havaintoa sarjakonsolista. Ohjelman sisäinen `tty1:` tarkoittaa kameran omaa UART-laitetta. Sen nimestä ei voi päätellä, että tietokoneelle muodostuisi COM-portti tai että portti olisi tuotu telakan liittimeen.

* REA:n lisäskannaukset kattoivat UART-porttien rekisteröinnin ja TinCupin tiedonsiirtorutiinit. ARM-emulaattorissa kaksi porttinimeä yhdistyi eri rekisterialueisiin. Monitorin kehotteen tulostus ja seuraavan merkin luku käyttivät molemmat `tty1:`-aluetta. Testi käsitteli vain keinotekoista tekstiä. Monitorin komentotulkkia ei ajettu.
* TinCupin valintarutiineille annettiin kolmenlainen simuloitu vastaus. USB-diagnostiikka, UART ja USB-kuvansiirto ohjasivat kukin vastauksen omaan kanavaansa. USB-kuvansiirto testattiin valmiiksi valittuna. Laitteiden lähetys ja vastaanotto korvattiin tavumäärän palauttavilla testifunktioilla. Koe ei vastaa fyysisen yhteyden avaamista.
* Koko E-sovellusosan 3 090 392 tavusta ei löytynyt suoria ARM-haaroja tai neljän tavun rajalle kohdistettuja osoittimia monitorin alkuun tai sen kahteen merkkirutiiniin. Tämä ei kata kaikkia epäsuoria kutsuja, erillistä käynnistyslataajaa tai mahdollista ulkoista huoltolaitetta.
* Aiemmassa laitekokeessa kamera näkyi WPD-laitteena. Tämän jatkotutkimuksen Windows-tarkistuksessa R707 ei ollut laiteluettelossa. Uutta fyysistä liikennetestiä ei siksi saatu. Bootloaderin ohjelmatavuja ei luettu.

Toista [alkuperäisten REA-raporttien teko](startup.md#where-the-boot-line-comes-from) ennen seuraavia komentoja.

```powershell
node $cli inspect-firmware-mmio $stock --architecture arm-a32 --base-address 0x07ffd7c8 --scan-offset 163840 --max-scan-bytes 4096 --mmio-only=false --detail complete --no-retain --json | Set-Content -Encoding utf8 "$dir/uart-ports.json"
node $cli inspect-firmware-mmio $stock --architecture arm-a32 --base-address 0x07ffd67c --scan-offset 3406484 --max-scan-bytes 876 --mmio-only=false --detail complete --no-retain --json | Set-Content -Encoding utf8 "$dir/stream-io.json"
python -B tests/check_console_transport.py ../HP-R707
```

## Käyttääkö telakka samaa UART-porttia kuin Mini-Monitor?

**Kyllä ohjelmistotasolla.** REA:n löytämät `DockTI.cpp`-, `DockBtn`- ja `tty1:`-viitteet ovat sekä kamerasovelluksessa että RAM-muistiin ladattavassa päivitysohjelmassa. Molemmissa `DockBtn`-tehtävän ARM-kutsut johtavat telakan lähetys- ja vastaanottorutiineihin. Näitä rutiineja testattiin erikseen emulaattorissa. Avattu laite oli `tty1:` ja molemmat suunnat käyttivät samaa tiedostokahvaa. Käyttöjärjestelmän toiminnot korvattiin testifunktioilla ja käytössä oli yksi keinotekoinen tavu kumpaankin suuntaan.

Kamerasovelluksessa telakan ja TinCupin avauskohdat lukevat saman tilatavun. Testatuissa kohdissa ne valitsevat avauksen vastakkaisilla ehdoilla. Tämä sopii jaetun sarjaportin käyttöön. Kokeessa ei ajettu monitorin komentoja eikä havaittu USB-siltaa.

[HP:n R707-ohje](https://www.hp.com/ctg/Manual/c00093767.pdf#page=174) nimeää C8887A-telakan lisävarusteena. [Telakan ohje](https://manualsnet.com/hp/photosmart-r-series) kuvaa ulkoiset USB-, TV- ja virtaliitännät. Kameran ja telakan välisen liittimen johdotus, mahdollinen välielektroniikka sekä käynnistyslataajan 7,50 oma liikenne ovat avoimia. Ajurista ei voi päätellä, näkyvätkö TX ja RX suoraan liittimen koskettimilla. Huollolta tarvitaan kyseisen piirilevyversion kytkentäkaavio tai passiivisella mittauksella vahvistettu tieto liitännästä sekä erillinen vahvistus tuetusta käynnistyslataajan lukumenetelmästä.

Käytä edellä luotuja REA-raportteja `stock-strings-all`, `uart-ports` ja `usb-arm` sekä seuraavia kahta skannausta.

```powershell
node $cli inspect-firmware-mmio $stock --architecture arm-a32 --base-address 0x07ffd7c8 --scan-offset 121792 --max-scan-bytes 5952 --mmio-only=false --detail complete --no-retain --json | Set-Content -Encoding utf8 "$dir/dock-arm.json"
node $cli inspect-firmware-mmio $stock --architecture arm-a32 --base-address 0x07ffffd8 --scan-offset 4302164 --max-scan-bytes 5884 --mmio-only=false --detail complete --no-retain --json | Set-Content -Encoding utf8 "$dir/updater-dock-arm.json"
python -B tests/check_dock_uart.py ../HP-R707
```

## Pyyntö kamerahuollolle

> HP Photosmart R707, BOOT 7,50 / 20040120, firmware 2.00.24. Voitteko toimittaa tälle laiteversiolle valmistajan käynnistyslataajan huoltokopion tai kaksi itsenäistä, vain lukemalla tehtyä kopiota kameran sisäisestä NOR-muistista? Varmistakaa ensin piirilevyn versio, piirin tunnus, koko, tavujärjestys ja tiedoston aloituskohta. Kameran ohjelma käsittelee 2 MiB:n aluetta. Toivon täydet käsittelemättömät binääritiedostot ja tiedon mahdollisesta HP:n palautusmenetelmästä, joka toimii myös kamerasovelluksen vaurioituessa. Ei kirjoitusta, tyhjennystä, päivitystä tai tehdasasetusten palautusta.

Pidä kopiot yksityisinä. Kahden samanlaisen tiedoston alkuperä ja lukukertojen riippumattomuus täytyy dokumentoida erikseen. Tarkistus tehdään ANUBIKSELLA aiemmin tallennetuista tiedostoista. Se vertaa koko sisältöä, kokoa ja BOOT-tekstiä eikä suorita kopioiden koodia.

```powershell
python -B tests/check_boot_info.py $stock $dir --nor-copies $ensimmainen $toinen
```

## Film-tiedoston vertailu

Ensimmäisen Film-version 2 128 muuttunutta tavua ovat kaikki E-osan sisällä. REA:n molemmat vektoritaulukkotulokset vastaavat alkuperäistä. HP:n erilliset sivusilmukat käsittelivät virtuaalimuistissa 8 120 sivua ja havaitsivat tahallaan muutetun bitin takaisinluvussa. Testi olettaa päivitysohjelman jo käynnistyneen. Se ei suorita kortilta käynnistystä, koko päivitysprosessia eikä asennetun sovelluksen käynnistystä.

Toista [alkuperäisten REA-raporttien teko](startup.md#where-the-boot-line-comes-from) ja käytä samoja muuttujia sekä valmiita paikallisia Film-testitiedostoja.

```powershell
$film = (Resolve-Path build/R707-FILM-OFFLINE-UNVERIFIED.fwi).Path
node $cli inspect-firmware-vector-table $film --architecture arm-a-r --base-address 0x07ffd7c8 --vector-table-offset 10296 --no-retain --json | Set-Content -Encoding utf8 "$dir/film-camera-arm.json"
node $cli inspect-firmware-vector-table $film --architecture arm-a-r --base-address 0x07ffffd8 --vector-table-offset 40 --no-retain --json | Set-Content -Encoding utf8 "$dir/film-updater-arm.json"
node $cli inspect-file-strings $film --min-length 5 --encodings utf-8 --encodings utf-16le --encodings utf-16be --detail complete --no-retain --json | Set-Content -Encoding utf8 "$dir/film-strings-all.json"
node $cli inspect-firmware-mmio $stock --architecture arm-a32 --base-address 0x07ffd67c --scan-offset 1714272 --max-scan-bytes 23552 --mmio-only=false --detail complete --no-retain --json | Set-Content -Encoding utf8 "$dir/stock-service-arm.json"
python -B tests/check_nor.py ../HP-R707
```
