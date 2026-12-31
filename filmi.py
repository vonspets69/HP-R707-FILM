from PIL import ImageDraw, ImageFont

from r707 import Image, M, Path, base, convert, json, np, profile, rawpy, sys


def render(f):
    with rawpy.imread(str(f)) as d:
        rgb = d.postprocess(
            no_auto_bright=True,
            gamma=(1, 1),
            output_color=rawpy.ColorSpace.raw,
            output_bps=16,
            user_wb=[1, 1, 1, 1],
            highlight_mode=rawpy.HighlightMode.Ignore,
            demosaic_algorithm=rawpy.DemosaicAlgorithm.AHD,
            user_flip=0,
        )
        print(rgb.shape, rgb.mean((0, 1)), d.sizes)
    return rgb


def develop(dng):
    rgb = render(dng)[4:1956, 4:2596].astype("f") * ((4095 - profile["black"]) / 65535)
    z = (rgb @ M.astype("f")).clip(0, 1)
    return np.where(z <= 0.0031308, 12.92 * z, 1.055 * z ** (1 / 2.4) - 0.055)


def photo(z):
    return Image.fromarray(np.rint(z.clip(0, 1) * 255).astype("uint8"))


def pair(raw, normal, out):
    w = 800
    h = round(w * 1952 / 2592)
    im = Image.new("RGB", (2 * w + 42, h + 84), "#151a1a")
    draw = ImageDraw.Draw(im)
    for i, (pic, title) in enumerate(
        [(raw, "RAW   /   RGGB + DNG"), (normal, "JPEG   /   HP R707")]
    ):
        x = 14 + (w + 14) * i
        im.paste(pic.resize((w, h), Image.Resampling.LANCZOS), (x, 14))
        draw.text(
            (x + 4, h + 29),
            title,
            font=ImageFont.load_default(size=23),
            fill=("#a5e5c4" if not i else "white"),
        )
    im.save(out, quality=95, subsampling=0)


def recipe(style):
    # Three independent channel curves after an sRGB mixing matrix.
    # Derived profiles Velvia 100, Provia 100F and X-TRA 400 are CC BY-SA 4.0.
    # Source: spektrafilm by Andrea Volpato, https://github.com/andreavolpato/spektrafilm
    # Modified by M-Film and HP R707 FILM. See profiles/CHANGELOG.txt.
    modes = {
        "ilta": (
            [[1.08, 0.015, -0.095], [0.075, 0.955, -0.03], [0.035, 0.185, 0.78]],
            [
                [15, 42, 88, 170, 234, 248, 255],
                [8, 24, 58, 136, 208, 235, 250],
                [10, 23, 48, 104, 165, 204, 238],
            ],
        ),
        "satama": (
            [[0.605, 0.305, 0.09], [0.145, 0.69, 0.165], [0.1, 0.285, 0.615]],
            [
                [30, 55, 83, 136, 188, 213, 238],
                [31, 55, 86, 138, 191, 218, 244],
                [47, 78, 109, 161, 207, 227, 246],
            ],
        ),
        "hopea": (
            [[0.36, 0.6, 0.04], [0.36, 0.6, 0.04], [0.36, 0.6, 0.04]],
            [
                [2, 12, 39, 132, 219, 245, 254],
                [2, 12, 39, 132, 219, 245, 254],
                [2, 12, 39, 132, 219, 245, 254],
            ],
        ),
        "dia": (
            [[1.18, -0.135, -0.045], [-0.035, 1.11, -0.075], [-0.03, -0.152, 1.182]],
            [
                [3, 13, 48, 146, 224, 244, 253],
                [2, 11, 45, 135, 217, 240, 252],
                [5, 18, 53, 145, 226, 245, 254],
            ],
        ),
        "katu": (
            [[0.805, 0.235, -0.04], [0.11, 0.805, 0.085], [0.03, 0.26, 0.71]],
            [
                [3, 12, 32, 108, 193, 227, 249],
                [8, 28, 58, 124, 193, 225, 245],
                [14, 38, 66, 119, 174, 207, 239],
            ],
        ),
        "provia": (
            [[0.885, 0.12, -0.005], [0.045, 0.9, 0.055], [0.02, 0.12, 0.86]],
            [
                [6, 35, 75, 148, 212, 235, 252],
                [5, 35, 72, 144, 208, 233, 251],
                [6, 33, 67, 133, 197, 226, 249],
            ],
        ),
        "xtra": (
            [[0.885, 0.255, -0.14], [-0.055, 1.09, -0.035], [-0.095, -0.05, 1.145]],
            [
                [13, 19, 43, 122, 213, 242, 253],
                [21, 44, 84, 159, 230, 245, 251],
                [33, 54, 78, 132, 195, 217, 238],
            ],
        ),
        "astia": (
            [[0.965, 0.075, -0.04], [0.04, 0.946, 0.014], [-0.02, 0.065, 0.955]],
            [
                [12, 43, 82, 151, 211, 235, 251],
                [10, 39, 75, 142, 205, 232, 250],
                [18, 49, 85, 149, 211, 237, 254],
            ],
        ),
        "classic_neg": (
            [[1.085, 0.01, -0.095], [-0.06, 1.02, 0.04], [-0.05, 0.225, 0.825]],
            [
                [6, 13, 35, 131, 227, 247, 254],
                [16, 34, 62, 132, 203, 231, 247],
                [25, 45, 65, 111, 173, 212, 240],
            ],
        ),
        "reala": (
            [[1.02, -0.015, -0.005], [-0.01, 1.025, -0.015], [0, -0.03, 1.03]],
            [
                [1, 20, 52, 129, 206, 237, 255],
                [2, 22, 54, 130, 206, 236, 254],
                [4, 25, 57, 131, 205, 234, 252],
            ],
        ),
        "bleach": (
            [[0.46, 0.475, 0.065], [0.25, 0.62, 0.13], [0.21, 0.48, 0.31]],
            [
                [0, 6, 26, 111, 218, 244, 253],
                [2, 9, 32, 118, 223, 246, 254],
                [8, 16, 42, 128, 226, 247, 255],
            ],
        ),
        "pro_hi": (
            [[0.895, 0.13, -0.025], [0.08, 0.87, 0.05], [0.03, 0.155, 0.815]],
            [
                [3, 23, 56, 143, 218, 239, 252],
                [4, 23, 52, 132, 209, 234, 250],
                [9, 27, 56, 125, 198, 226, 246],
            ],
        ),
        "pro_std": (
            [[0.785, 0.165, 0.05], [0.125, 0.77, 0.105], [0.06, 0.2, 0.74]],
            [
                [17, 49, 82, 142, 198, 225, 248],
                [15, 45, 77, 136, 194, 223, 247],
                [18, 48, 78, 134, 190, 219, 245],
            ],
        ),
    }
    return modes[style]


def film(z, style):
    matrix, curves = recipe(style)
    rgb = z @ np.array(matrix, "f").T
    for i, c in enumerate(curves):
        rgb[:, :, i] = np.interp(rgb[:, :, i] * 255, [0, 32, 64, 128, 192, 224, 255], c)
    return Image.fromarray(np.rint(rgb).astype("uint8"))


def main(src):
    import html

    p = Path(src).resolve()
    if p.suffix.lower() not in (".jpg", ".jpeg"):
        raise ValueError("HP APP7 JPEG required")
    dng = convert(p)
    z = develop(dng)
    normal = Image.open(p).convert("RGB")
    if normal.size != (2592, 1952):
        raise ValueError("Select 5 MP")
    folder = p.parent / (p.stem + "-filmi")
    folder.mkdir(exist_ok=True)
    raw = photo(z)
    pair(raw, normal, folder / "vertailu.jpg")
    names = [
        ("normal", "Normal", "Kameran JPEG"),
        ("raw", "RAW", "DNG-kehitys"),
        ("ilta", "Nostalgic Neg.", "Meripihkan sävyiset valot ja lämpimät keskisävyt"),
        ("satama", "Eterna Cinema", "Vaaleat varjot ja viileät pastellisävyt"),
        ("dia", "Velvia 100", "Kylläiset värit ja selkeä kontrasti"),
        ("provia", "Provia 100F", "Kirkas, tasapainoinen diafilmi"),
        ("xtra", "X-TRA 400", "Syaanit varjot ja voimakkaat vihreät"),
        ("katu", "Classic Chrome", "Tummat sinivihreät varjot ja hillityt punaiset"),
        ("hopea", "Acros", "Kontrastikas mustavalkoinen"),
    ]
    # Normal is a preview copy. The original JPEG with APP7 is left unchanged.
    for name, title, caption in names:
        pic = normal if name == "normal" else raw if name == "raw" else film(z, name)
        pic.save(folder / (name + ".jpg"), quality=96, subsampling=0)
    page = (base / "filmi.html").read_text(encoding="utf-8")
    page = page.replace("@FRAME@", html.escape(p.stem)).replace(
        "@MODES@", json.dumps(names)
    )
    (folder / "index.html").write_text(page, encoding="utf-8")
    print(folder)


if __name__ == "__main__":
    for arg in sys.argv[1:]:
        main(arg)
