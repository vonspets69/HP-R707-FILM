# R707:n käynnistyslataajan 7,50 lukeminen

Kamerasta ilmoitettu BOOT-rivi oli `7,50 :20040120`. Kameran sovelluksen versio on 2.00.24. Tarkastuksessa ei saatu käynnistyslataajan ohjelmakoodia. Film-paketin hyväksyntä ja kameran palautuminen epäonnistuneesta päivityksestä ovat avoimia.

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

## Pyyntö kamerahuollolle

> HP Photosmart R707, BOOT 7,50 / 20040120, firmware 2.00.24. Voitteko toimittaa tälle laiteversiolle valmistajan käynnistyslataajan huoltokopion tai kaksi itsenäistä, vain lukemalla tehtyä kopiota kameran sisäisestä NOR-muistista? Varmistakaa ensin piirilevyn versio, piirin tunnus, koko, tavujärjestys ja tiedoston aloituskohta. Kameran ohjelma käsittelee 2 MiB:n aluetta. Toivon täydet käsittelemättömät binääritiedostot ja tiedon mahdollisesta HP:n palautusmenetelmästä, joka toimii myös kamerasovelluksen vaurioituessa. Ei kirjoitusta, tyhjennystä, päivitystä tai tehdasasetusten palautusta.

Pidä kopiot yksityisinä. Kahden samanlaisen tiedoston alkuperä ja lukukertojen riippumattomuus täytyy dokumentoida erikseen. Tarkistus tehdään ANUBIKSELLA aiemmin tallennetuista tiedostoista. Se vertaa koko sisältöä, kokoa ja BOOT-tekstiä eikä suorita kopioiden koodia.

```powershell
python -B tests/check_boot_info.py $stock $dir --nor-copies $ensimmainen $toinen
```

## Film-tiedoston vertailu

Tämän Film-version 2 128 muuttunutta tavua ovat kaikki E-osan sisällä. REA:n molemmat vektoritaulukkotulokset vastaavat alkuperäistä. HP:n erilliset sivusilmukat käsittelivät virtuaalimuistissa 8 120 sivua ja havaitsivat tahallaan muutetun bitin takaisinluvussa. Testi olettaa päivitysohjelman jo käynnistyneen. Se ei suorita kortilta käynnistystä, koko päivitysprosessia eikä asennetun sovelluksen käynnistystä.

Toista [alkuperäisten REA-raporttien teko](startup.md#where-the-boot-line-comes-from) ja käytä samoja muuttujia sekä valmiita paikallisia Film-testitiedostoja.

```powershell
$film = (Resolve-Path build/R707-FILM-OFFLINE-UNVERIFIED.fwi).Path
node $cli inspect-firmware-vector-table $film --architecture arm-a-r --base-address 0x07ffd7c8 --vector-table-offset 10296 --no-retain --json | Set-Content -Encoding utf8 "$dir/film-camera-arm.json"
node $cli inspect-firmware-vector-table $film --architecture arm-a-r --base-address 0x07ffffd8 --vector-table-offset 40 --no-retain --json | Set-Content -Encoding utf8 "$dir/film-updater-arm.json"
node $cli inspect-file-strings $film --min-length 5 --encodings utf-8 --encodings utf-16le --encodings utf-16be --detail complete --no-retain --json | Set-Content -Encoding utf8 "$dir/film-strings-all.json"
node $cli inspect-firmware-mmio $stock --architecture arm-a32 --base-address 0x07ffd67c --scan-offset 1714272 --max-scan-bytes 23552 --mmio-only=false --detail complete --no-retain --json | Set-Content -Encoding utf8 "$dir/stock-service-arm.json"
python -B tests/check_nor.py ../HP-R707
```
