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
    modes = {
        "ilta": (
            [[1.03, 0.02, -0.05], [0.06, 0.96, -0.02], [0.025, 0.105, 0.87]],
            [
                [14, 35, 75, 151, 216, 240, 255],
                [17, 33, 66, 133, 197, 225, 249],
                [26, 47, 75, 123, 171, 205, 235],
            ],
        ),
        "satama": (
            [[0.89, 0.12, -0.01], [0.02, 0.92, 0.06], [-0.06, 0.14, 0.92]],
            [
                [6, 22, 44, 106, 187, 226, 250],
                [18, 39, 68, 132, 195, 225, 246],
                [26, 52, 84, 144, 191, 218, 237],
            ],
        ),
        "dia": (
            [[1.15, -0.12, -0.03], [-0.04, 1.10, -0.06], [-0.04, -0.13, 1.17]],
            [
                [1, 22, 55, 136, 208, 239, 255],
                [2, 24, 57, 134, 208, 236, 253],
                [5, 29, 60, 131, 204, 236, 255],
            ],
        ),
        "katu": (
            [[0.90, 0.12, -0.02], [0.08, 0.88, 0.04], [0.06, 0.20, 0.74]],
            [
                [7, 21, 52, 132, 205, 235, 253],
                [11, 29, 60, 129, 195, 225, 249],
                [18, 39, 67, 125, 179, 213, 239],
            ],
        ),
        "hopea": ([[0.295, 0.605, 0.1]] * 3, [[4, 17, 50, 136, 208, 238, 254]] * 3),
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
        ("ilta", "Evening", "Lämpimät valot ja pehmeät varjot"),
        ("satama", "Harbor", "Viileät varjot ja hillityt sävyt"),
        ("dia", "Slide", "Kylläiset värit ja selkeä kontrasti"),
        ("katu", "Street", "Hillitty paletti ja syvät varjot"),
        ("hopea", "Silver", "Kontrastikas mustavalkoinen"),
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
