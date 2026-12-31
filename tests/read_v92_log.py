"""Read the R707 v9.2 diagnostic records. No card writes or photo access."""

import argparse
import re
from pathlib import Path

LABELS = {
    "MODE": "Tilan vaihto",
    "OPEN": "Avausvirhe",
    "WRIT": "Kirjoitusvirhe",
    "CLOS": "Sulkemisvirhe",
    "VRFY": "Takaisinluku epäonnistui",
    "PAIR": "Rullatiedostot eivät täsmää",
    "SEEK": "Tiedoston sijaintivirhe",
    "SHOT": "Ruudun varaus",
    "JPEG": "Kuvan tallennusviesti",
    "SHOW": "Laskurin näyttöpyyntö vastaanotettu",
}
STATES = ["tyhjä", "valmis", "tallennus", "rulla täynnä", "tarkistettava"]
LINE = re.compile(rb"R92 [A-Z]{4}(?: [0-9A-F]{8}){4}  \r\n")


def decode(data):
    for pos in range(0, len(data), 48):
        line = data[pos : pos + 48]
        row = pos // 48 + 1
        if not LINE.fullmatch(line):
            yield f"{row:04}  Virheellinen tai kesken jäänyt lokirivi"
            continue
        _, tag, seq, state, first, second = line.decode("ascii").split()
        status, active, frames, used = bytes.fromhex(state)
        name = STATES[status] if status < len(STATES) else "tuntematon"
        a, b = int(first, 16), int(second, 16)
        if tag == "JPEG":
            result = f"viesti={first} SD={b >> 24} virhe={(b >> 16) & 255} suljettu={(b >> 8) & 255} valmis={b & 255}"
        elif tag == "SHOT":
            result = f"varattu={a} SD={b}"
        elif tag == "SHOW":
            result = f"pyyntö={a} seuraava={b}"
        else:
            result = f"viimeisin I/O={a if a < 2**31 else a - 2**32} errno={b}"
        yield (
            f"{row:04}  {tag}  {LABELS.get(tag, 'Tuntematon')}  "
            f"nro={int(seq, 16)} {name} On={active} kuvat={used}/{frames}  {result}"
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("log", type=Path)
    path = parser.parse_args().log
    if path.name.lower() not in ("r92log.txt", "simulated-r92log.txt"):
        parser.error("Expected R92LOG.TXT")
    with path.open("rb") as f:
        data = f.read(49153)
    if not data or len(data) > 49152:
        parser.error("Unexpected log size")
    for line in decode(data):
        print(line)


if __name__ == "__main__":
    main()
