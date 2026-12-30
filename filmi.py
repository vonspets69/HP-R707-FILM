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


def film(z, style):
    # Three independent channel curves after an sRGB mixing matrix.
    # Derived profiles Velvia 100, Provia 100F and X-TRA 400 are CC BY-SA 4.0.
    # Source: spektrafilm by Andrea Volpato, https://github.com/andreavolpato/spektrafilm
    # Modified by M-Film and HP R707 FILM. See profiles/CHANGELOG.txt.
    modes = {
        "ilta": (
            [[1.05, 0.005, -0.055], [0.03, 0.985, -0.015], [0.0, 0.085, 0.915]],
            [
                [6, 27, 64, 140, 213, 241, 255],
                [7, 26, 59, 131, 201, 232, 252],
                [10, 33, 64, 122, 179, 213, 241],
            ],
        ),
        "satama": (
            [[0.815, 0.155, 0.03], [0.065, 0.885, 0.05], [0.055, 0.18, 0.765]],
            [
                [14, 39, 66, 128, 189, 218, 244],
                [16, 42, 70, 130, 189, 218, 243],
                [21, 47, 75, 132, 188, 216, 240],
            ],
        ),
        "hopea": (
            [[0.31, 0.62, 0.07], [0.31, 0.62, 0.07], [0.31, 0.62, 0.07]],
            [
                [2, 19, 51, 134, 211, 239, 254],
                [2, 19, 51, 134, 211, 239, 254],
                [2, 19, 51, 134, 211, 239, 254],
            ],
        ),
        "dia": (
            [[0.675, 0.333, -0.008], [0.09, 0.846, 0.064], [0.052, 0.204, 0.744]],
            [
                [4, 4, 40, 146, 225, 244, 248],
                [1, 9, 30, 139, 223, 238, 249],
                [2, 12, 32, 130, 217, 239, 247],
            ],
        ),
        "katu": (
            [[0.87, 0.17, -0.04], [0.055, 0.895, 0.05], [0.065, 0.215, 0.72]],
            [
                [3, 15, 43, 123, 199, 232, 253],
                [5, 21, 53, 128, 197, 228, 251],
                [8, 30, 62, 129, 188, 219, 245],
            ],
        ),
        "provia": (
            [[0.704, 0.278, 0.018], [0.152, 0.748, 0.1], [0.106, 0.266, 0.628]],
            [
                [2, 6, 50, 141, 219, 241, 248],
                [1, 12, 43, 137, 215, 234, 248],
                [2, 11, 41, 127, 210, 237, 248],
            ],
        ),
        "xtra": (
            [[0.721, 0.424, -0.145], [0.009, 0.921, 0.07], [-0.115, -0.038, 1.153]],
            [
                [13, 15, 39, 151, 227, 244, 250],
                [20, 30, 34, 140, 222, 231, 246],
                [30, 30, 31, 143, 226, 232, 232],
            ],
        ),
    }
    matrix, curves = modes[style]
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
        ("ilta", "Nostalgic Neg.", "Lämpimät valot ja pehmeät varjot"),
        ("satama", "Eterna Cinema", "Viileät varjot ja hillityt sävyt"),
        ("dia", "Velvia 100", "Kylläiset värit ja selkeä kontrasti"),
        ("provia", "Provia 100F", "Hillitty diafilmi"),
        ("xtra", "X-TRA 400", "Viileät varjot ja voimakkaat värit"),
        ("katu", "Classic Chrome", "Hillitty paletti ja syvät varjot"),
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
