# HP Photosmart R707 ja alkuperäisen 2.00.24-version palautus

**Älä siirrä FILM-koetiedostoa kortille.** Kylmäkäynnistyksen tarkistusta ja palautusta kesken jääneen kirjoituksen jälkeen ei ole vahvistettu kamerassa. Tiedoston uudelleennimeäminen ei todista sen toimivuutta. HP:n alkuperäisen ohjelmiston toimiessa uudelleenasennusta ei tarvita.

## Jos päivitys on käynnissä

Pidä virransyöttö vakaana. Älä paina painikkeita, irrota korttia tai katkaise virtaa kesken päivityksen. HP:n päivitysohjeessa onnistumisen merkkeinä ovat UPDATE COMPLETE -ilmoitus ja vihreä tarkennusvalo. Jos kamera näyttää virheilmoituksen, kirjaa tarkka teksti ja valojen tila. HP:n ohjeessa ei anneta aikarajaa, jonka jälkeen keskeytys olisi turvallinen.

## Jos päivitys on päättynyt ja kamera käynnistyy

1. Varmuuskopioi kameran ja kortin kuvat. HP varoittaa kuvien poistumisesta päivityksessä. Käytä erillistä tyhjää SD-korttia. Varmista virtakytkimen ja syöttöjohdon toiminta ennen päivitystä.
2. Käytä HP:n alkuperäistä tiedostoa `tahiPP1t.fwi` ja samasta jakelusta peräisin olevaa `ReadMe.html`-ohjetta. Alkuperäisen tiedoston SHA-256 on `a54d94ea13f129cb8e90cbe138e3b0208e6fd3286d03c4a8e186afbb613363b0`. Tarkista tiedosto ennen käyttöä. Älä sekoita alkuperäistä tiedostoa ja koetiedostoa.
3. HP:n ohje edellyttää kameran USB-asetusta **Disk Drive**, kamerassa alustettua SD-korttia ja alkuperäistä tiedostoa kortin juuressa. Anna kopioinnin valmistua, sammuta kamera ja irrota USB ohjeen mukaisesti. Kortille jätetty päivitystiedosto voi käynnistää uuden päivityksen.
4. Lue HP:n virransyöttöohje ennen käynnistämistä. Käytettäessä kameran omaa HP-verkkolaitetta akku poistetaan ennen verkkolaitteen kytkemistä. Vaihtoehtona on täyteen ladattu toimiva akku. Älä kytke kameraa telakkaan tai verkkolaitteeseen kertakäyttöpariston kanssa. Katso [R707:n turvallisuustiedote](https://www.cpsc.gov/Recalls/2006/hewlett-packard-company-recalls-digital-cameras-due-to-fire-hazard-offers-download-fix).
5. HP:n alkuperäinen päivitys käynnistetään pitämällä laukaisinta painettuna virtaa kytkettäessä. Noudata paketin ohjetta loppuun. Vasta valmistumisen jälkeen sammuta kamera. Poista päivityskortti ennen normaalia käyttöä.
6. HP:n ohjeessa version voi tarkistaa pitämällä salamapainiketta painettuna virtaa kytkettäessä. Tässä FILM-kokeessa versionumero säilyy 2.00.24. Tarkista myös, että tavallisessa Capture → Color -valikossa on alkuperäiset vaihtoehdot. Pelkkä versionumero ei erota näitä kahta ohjelmistoa.

## Jos kamera ei enää käynnisty

Jos päivitys on varmasti päättynyt ja kamera ei vastaa, HP:n [käyttöohjeen sivu 124](https://www.hp.com/ctg/Manual/c00093767.pdf#page=124) kuvaa Reset-kytkimen käytön. Irrota verkkolaite ja akku ennen resetointia. Reset voi palauttaa vastaamattoman kameran toimintakyvyn. Se ei kirjoita HP:n ohjelmistoa takaisin.

Jos kamera ei pääse päivitystilaan, toimivaa kotikonstia tai varmistettua USB-palautusta ei ole tiedossa. Tällöin tarvitaan laitemallille varmennettu huoltopalautus. Älä jatka sokkona uusilla kirjoitusyrityksillä. HP:n jakelupaketin varmuuskopio sisältää päivitystiedoston, asennuspaketin ja ohjeen. Se ei ole koko kameran muistin varmuuskopio.

## Mitä ANUBIKSELLA testattiin

HP:n päivitysohjelman kahta ARM-silmukkaa ajettiin simuloidulla tallennustilalla. Kolmella keinotekoisella muistiasettelulla ensimmäinen lohkopyyntö kohdistui aina nykyisen kamerasovelluksen alkuun. Mallissa oletettiin, että lohko tyhjennetään ennen sivujen kirjoittamista. Malli ei sisällä todellista laiteohjainta, huonoja lohkoja, virrankatkaisua kesken yksittäisen sivun eikä kameran omaa käynnistyslataajaa.

Simuloitu uudelleenasennus palautti alkuperäisen ohjelmiston tavut neljästä lähtötilasta, kun päivitysohjelma käynnistettiin testissä uudelleen ja muistiasettelu säilyi. Koe ei osoita, että kamera pystyy itse käynnistämään päivitysohjelman vaurioituneesta tilasta. Hyväksyntä ja palautus edellyttävät erillistä näyttöä ennen laiteasennusta.
