"""Bundle the compiled firmware menu demo into an offline HTML file."""

import base64
import sys
from pathlib import Path

root = Path(__file__).resolve().parents[1]
out = root / "build" / "menu.html"
wasm = out.with_suffix(".wasm").read_bytes()
html = (root / "demo" / "template.html").read_text(encoding="utf-8")
image = ""
packed = ""
if len(sys.argv) == 3 and sys.argv[1] == "--h3x0":
    sys.path.insert(0, str(root))
    from h3x0 import unpack

    packed = base64.b64encode(unpack(Path(sys.argv[2]).read_bytes()).tobytes()).decode()
    out = root / "build" / "menu-h3x0.html"
elif len(sys.argv) == 2:
    image = (
        "data:image/jpeg;base64,"
        + base64.b64encode(Path(sys.argv[1]).read_bytes()).decode()
    )
out.write_text(
    html.replace("__H3X0__", packed)
    .replace("__WASM__", base64.b64encode(wasm).decode())
    .replace("__PHOTO__", image),
    encoding="utf-8",
)
print(out)
