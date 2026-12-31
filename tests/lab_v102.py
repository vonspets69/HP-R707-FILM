"""Host-only experiments. No motor commands, no camera or card access."""

from build_v102 import BUILD, digest
from probe_af_ae import IMAGES, machine, check_af, rank


def guide(w, h, a, b):
    cw = min(w, h * a // b)
    ch = min(h, w * b // a)
    return ((w - cw) // 2, (h - ch) // 2, cw, ch)


def histogram(y, w, h, stride):
    bins = [0] * 32
    assert stride >= w and len(y) >= stride * h
    for row in range(0, h, 4):
        for x in range(0, w, 4):
            bins[y[row * stride + x] >> 3] += 1
    return bins


def decide(u, previous, scores, retry=False):
    if not scores or max(scores) <= 0:
        return ("stop" if retry else "rescan", None)
    ok, peaks = rank(u, scores, 1, 1)
    p = peaks[0][0]
    if (
        not ok
        or not 0 < p < len(scores) - 1
        or scores[p] <= max(scores[p - 1], scores[p + 1])
    ):
        return ("stop" if retry else "rescan", None)
    if (
        0 <= previous < len(scores)
        and abs(p - previous) == 1
        and scores[previous] * 100 >= 98 * scores[p]
    ):
        return "hold", previous
    return "peak", p


if __name__ == "__main__":
    fw = (BUILD / "R707-FILM-v10.2-TEST.fwi").read_bytes()
    IMAGES[digest(fw)] = "10.2"
    u = machine(fw)
    check_af(u)
    for a, b in [(1, 1), (3, 2), (16, 9), (239, 100)]:
        print(a, b, guide(320, 240, a, b))
    bins = histogram((bytes([0] * 160 + [255] * 160 + [128] * 64)) * 240, 320, 240, 384)
    assert bins[0] == bins[31] == 2400 and sum(bins) == 4800
    assert decide(u, 2, [1500, 3000, 8900, 9000, 5000, 3500, 1000, 500]) == ("hold", 2)
    assert decide(u, 2, [1500, 3000, 5000, 9000, 5000, 3500, 1000, 500]) == ("peak", 3)
    assert decide(u, 2, [0] * 8) == ("rescan", None)
    assert decide(u, 2, [0] * 8, True) == ("stop", None)
    print("Host histogram, AF gate and bounded recovery models passed")
