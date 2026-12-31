# HP Photosmart R707 FILM v9.0

**V9.0 on viallinen kokeiluversio.** Kameralla Mode-valinnan jälkeen havaittiin SD error, Check roll ja valikon lukkiutuminen. Rullaa ei saatu käyttöön. Emulaation tallennustesti käytti simuloituja tiedostopalveluja. Alla on kuvattu tavoiteltu toiminta. Epäonnistunut päivitys voi estää kameran käynnistymisen. Palautumista keskeytyneestä päivityksestä ei ole vahvistettu.

## Analog Mode

1. Avaa vihreä **FUJIFILM Analog Mode** -välilehti. Entisen kirjekuoren tilalla on filmiruutu. Valitse **Film**, **Frames** (12 tai 24) ja filmisäädöt ennen rullan lataamista. ISO pysyy erillisenä. Color-valikossa on kolme perusvalintaa ja 13 filmiprofiilia. RAW valitaan Image Quality -valikosta.
2. Paina **Mode**-rivillä OK. Rullan aikana rivit Film–Recall C2 lukittuvat. Käytössä ovat Mode, Rewind ja EXIT. Tallennuksen aikana käytettävissä on vain EXIT. Aktiivinen rulla poistaa kuvan esikatselun ja haarukoinnin käytöstä.
3. Poistu valikosta valitsemalla **EXIT**. Ensimmäisen onnistuneen kuvan jälkeen laskurin on tarkoitus näyttää seuraavan kuvan numero, esimerkiksi **02/12**, sekä filmin nimi noin kaksi sekuntia. Viimeisen ruudun jälkeen näyttöön tulee **END OF ROLL**.
4. **Mode** keskeyttää rullan ja **Resume** jatkaa sitä. Lukitus säilyy tauolla. **Rewind** ja vahvistus päättävät rullan ja vapauttavat asetukset. Toiminto ei poista valokuvia.

Ensimmäinen kameratesti kannattaa rajata yhteen tavalliseen JPEG-kuvaan. Odota kirjoituksen loppuun. Tarkista erikseen laskuri, tallennettu tiedosto ja rullan tila normaalin uudelleenkäynnistyksen jälkeen. Jos näkyviin jää Saving, SD error tai Check roll, keskeytä testi. Vältä virrankatkaisua kirjoituksen aikana.

## Toteutus

- [Valikko](../demo/v9_menu.c) ja [kuvakkeet](../tests/v9_icons.py) korvaavat Share-välilehden. Filmiruutu piirretään neljään tilaan. Ylänuoli säilyy.
- [Rullalaskuri](../demo/v9_roll.c) seuraa JPEG-kirjoitusta, sulkemista, tiedostonimeä, kokoa ja tarkistussummaa. Kaksi vuorottelevaa 512 tavun tietuetta tallennetaan tiedostoihin `R9FILMA.DAT` ja `R9FILMB.DAT`. Koodi olettaa kortin olevan kameran asemalla `B:`. Epäselvä kuittaus voi jättää rullan tarkistustilaan. Fyysisen kortin ajoitusta tai sähkökatkosta toipumista ei ole todennettu.
- [Näyttö](../demo/v9_lcd.c) käyttää kameran omaa tilaruutua ja ajastinta. [ARM-kutsut](../demo/v9_hooks.S) ja [linkitys](../demo/v9.ld) rajaavat uuden koodin käytöstä poistettuihin alueisiin.
- [Valikkokarsinta](../tests/v9_trim.py) poistaa Playback-valikosta Remove Red Eyes-, Image Advice-, Record Audio- ja Preview Panorama -rivit sekä Setup-valikosta TV Configuration -rivin. Panoraama poistuu kuvaustiloista. Äänille jää yksi lyhyt napsahdus.
- [Toimintojen karsinta](../tests/v9_cut.py) sulkee jako-, DPOF-, suoratulostus-, video- ja Help-reittejä. Osa vanhasta koodista jää tiedostoon. Kuvansiirron PTP- ja Disk Drive -reitit, Image Info ja Rotate säilyvät.

## Paikallinen koonti ja testit

Aja komennot repon juuressa 64-bittisellä Python 3.12:lla ja Zig 0.13.0:lla. Ota käyttöön projektin virtuaaliympäristö. Käytä paikallisia, tarkistettuja syötteitä. Git ei sisällä HP:n ohjelmistoa tai muokattuja päivitystiedostoja.

| Tarvittava paikallinen tiedosto | Käyttö |
| --- | --- |
| `../HP-R707/unpacked/tahiPP1t.fwi` | HP 2.00.24, alkuperäisten väriasetusten vertailu |
| `build/film-v4/R707-FILM-OFFLINE-UNVERIFIED.fwi` | Värilaskennan vertailu |
| `build/film-v7/R707-FILM-v7-UNVERIFIED.fwi` | V8:n lähtötiedosto, SHA-256 tarkistetaan koodissa |

```sh
python -m pip install -r requirements.txt unicorn==2.1.4 pyelftools==0.32 zopfli==0.4.3 capstone==5.0.6
python -c "from pathlib import Path; [Path('build', d).mkdir(parents=True, exist_ok=True) for d in ('film-v8','film-next')]"
zig cc -target arm-freestanding-eabi -mcpu=arm9tdmi -c demo/v8.S -o build/film-v8/v8.o
zig cc -target arm-freestanding-eabi -mcpu=arm9tdmi -DFILM_ICON -c demo/v81.S -o build/film-next/menu.o
python -B tests/check_v81.py --film-icon
python -B tests/check_v81.py --film-icon --v82
python -B tests/release_v9.py build/film-next/R707-FILM-v8.2-EXPERIMENTAL.fwi
```

[Koonti](../tests/release_v9.py) tarkistaa lähtötiedoston, kokoaa v9:n kahdesti samoista ARM-objekteista ja ajaa testit levyltä luetulla ehdokkaalla. Hyväksytty FWI, `report.json`, `symbols.json`, `menu.png` ja `counter.png` syntyvät kansioon `build/film-v9`. Kohdelevyn pitää tukea kovia linkkejä. Koonti ei kirjoita muistikortille. Aiempi poikkeava FWI pysäyttää koonnin.

| Paikallinen vertailu | SHA-256 |
| --- | --- |
| FILM v8.2 | `6675540db396034174c0110cb91a5e3a0d0eee69d8e25196b730b43b2411af59` |
| FILM v9.0, 4 504 812 tavua | `7cd055c816a31eb018ca68721a800553e2a90e58c2380e8d675870e1d7fe9c4c` |

## Mitä emulaatiossa tarkistettiin

- 1 404 kuvatulosta, 240 profiilinvaihtoa, 13 esikatselukuvausta ja 448 väritaulukkotarkistusta. Testiajossa ei käytetty valokuvaajan RAW-tiedostoja.
- 12 ja 24 ruudun rullat, 36 simuloitua tallennusta, tilan palautus jokaisen ruudun jälkeen ja 13 virhetapausta. Käyttöjärjestelmä ja SD-kortti on mallinnettu.
- Neljä välilehteä, filmiruudun neljä tilaa, rullalukitus, LCD-piirto, ajastin, kuittausten järjestys, USB-luku ja valikkokarsinnat. Kaksi nopeaa painallusta voi yhdistyä kameran tapahtumajonossa.
- Päivitysmalli kirjoitti ja vertasi 8 120 sivua ja havaitsi erillisen yhden bitin testivirheen. Malli ei käynnistä koko kameraa.

Pystykuvan vinjetointi ja pienoiskuvan rajaus vaativat lisää tutkimusta. Katso myös [v8.1:n havainnot](film-v8-fi.md) ja [filmiprofiilien lähteet ja lisenssit](../README.md#other-commands).
