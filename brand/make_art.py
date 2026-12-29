"""Draws every MueKwa picture: the app icon, the tray glyph, the logo, the README art and the mascot's poses.

Usage: python3 brand/make_art.py, then scripts/export-icons.sh for the PNG, ICO and ICNS files.
All of it is original MueKwa artwork. Change the numbers here, not the SVG files.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEEP, GREEN, MINT, GOLD, WHITE, INK = "#073B36", "#0E7C6B", "#BFEFE2", "#FFC53D", "#FFFFFF", "#0B2F2C"
FONT = "-apple-system, BlinkMacSystemFont, 'Segoe UI Variable Display', 'Segoe UI', Inter, Helvetica, Arial, sans-serif"

# A right hand seen from the back, so the thumb is on the left. The index finger clicks. Box: 100 x 100.
FINGERS = ((44.5, 26, 62), (58, 44, 66), (70.5, 47, 68), (82, 51.5, 70))
RAYS = ((44.5, 13.5, 44.5, 6.5), (33.2, 17.6, 28.6, 12.3), (55.8, 17.6, 60.4, 12.3))


def hand(fill: str, gap: str | None) -> str:
    """`gap` colours the lines between the fingers; None cuts them out by leaving them empty."""
    parts = [f'<path d="M{x} {top}V{bottom}" stroke="{fill}" stroke-width="12.4" stroke-linecap="round"/>'
             for x, top, bottom in FINGERS]
    parts.append(f'<path d="M45 74L27.5 58.5" stroke="{fill}" stroke-width="12.4" stroke-linecap="round"/>')
    parts.append(f'<path d="M38.3 58H88.2V71C88.2 82.500 79.500 91 68 91H60C52.500 91 47 88 43 82L38.3 74Z" fill="{fill}" '
                 f'stroke="{fill}" stroke-width="0"/>')
    if gap:
        parts += [f'<path d="M{x} {top}V66" stroke="{gap}" stroke-width="2.4" stroke-linecap="round"/>'
                  for x, top in ((51.3, 47), (64.3, 48), (76.300, 52))]
    return "".join(parts)


def rays(colour: str, width: float = 5) -> str:
    return "".join(f'<path d="M{a} {b}L{c} {d}" stroke="{colour}" stroke-width="{width}" stroke-linecap="round"/>'
                   for a, b, c, d in RAYS)


def tile(key: str = "") -> str:
    """The app icon in a 100 x 100 box."""
    return (f'<defs><linearGradient id="bg{key}" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#17A78F"/>'
            f'<stop offset=".55" stop-color="{GREEN}"/><stop offset="1" stop-color="{DEEP}"/></linearGradient></defs>'
            f'<rect width="100" height="100" rx="22.5" fill="url(#bg{key})"/>'
            f'<g fill="none" transform="translate(50 50) scale(.8) translate(-54.500 -48.500)">'
            f'<g transform="translate(1.500 3)" opacity=".22">{hand("#03211E", None)}</g>'
            f'{hand(WHITE, "#8CCFC1")}{rays(GOLD)}</g>')


def svg(box: str, body: str, width: int, height: int, label: str = "") -> str:
    aria = f' role="img" aria-label="{label}"' if label else ""
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{box}" width="{width}" height="{height}"{aria}>'
            f"{body}</svg>\n")


def text(x: float, y: float, size: float, words: str, fill: str, weight: int = 500, more: str = "") -> str:
    return f'<text x="{x}" y="{y}" font-family="{FONT}" font-size="{size}" font-weight="{weight}" fill="{fill}"{more}>{words}</text>'


# --- the mascot, in a 256 x 256 box ---------------------------------------------------------------------------------

def move(kind: str, values: str, seconds: float, once: bool = False) -> str:
    steps = values.count(";")
    ends = 'repeatCount="1" fill="freeze"' if once else 'repeatCount="indefinite"'
    return (f'<animateTransform attributeName="transform" type="{kind}" values="{values}" dur="{seconds}s" '
            f'calcMode="spline" keySplines="{";".join([".45 0 .55 1"] * steps)}" {ends}/>')


def body(fingers, wiggle: float = 0) -> str:
    """The glove. Each finger is (x, tip x, tip y); every layer is drawn whole, so no outline shows between parts."""
    palm = "M80 140Q80 118 102 118H160Q182 118 182 140V172Q182 208 146 208H116Q80 208 80 172Z"
    out = []
    for colour, grow in ((WHITE, 18), (INK, 8), ("#FFF6E3", 0)):
        for n, (x, tx, ty) in enumerate(fingers):
            sway = move("rotate", f"0 {x} 140;{-3 if n % 2 else 3} {x} 140;0 {x} 140", wiggle + n * .07) if wiggle else ""
            out.append(f'<g><path d="M{x} 145L{tx} {ty}" stroke="{colour}" stroke-width="{24 + grow}" stroke-linecap="round" '
                       f'fill="none"/>{sway}</g>')
        out.append(f'<path d="{palm}" fill="{colour}" stroke="{colour}" stroke-width="{grow}" stroke-linejoin="round"/>')
        cuff = {WHITE: WHITE, INK: INK}.get(colour, GREEN)
        out.append(f'<rect x="92" y="196" width="78" height="28" rx="11" fill="{cuff}" stroke="{cuff}" stroke-width="{grow}"/>')
    out.append(f'<circle cx="131" cy="210" r="5" fill="{GOLD}"/>')
    return "".join(out)


OPEN = ((92, 60, 118), (100, 92, 74), (120, 119, 58), (142, 146, 62), (164, 172, 80))
POINT = ((92, 62, 122), (102, 98, 50), (122, 122, 112), (143, 143, 114), (163, 163, 120))
REST = ((92, 64, 140), (101, 98, 104), (121, 120, 98), (142, 143, 100), (163, 166, 108))


def face(eyes: str, mouth: str, dx: float = 0, dy: float = 0) -> str:
    shut = {"sleep": "q9 8 18 0", "joy": "q9 -11 18 0"}
    line = f'fill="none" stroke="{INK}" stroke-width="5" stroke-linecap="round"'
    if eyes in shut:
        seen = "".join(f'<path d="M{x} 158{shut[eyes]}" {line}/>' for x in (100, 144))
    elif eyes == "dizzy":
        seen = "".join(f'<path d="M{x} 150l14 14m0 -14l-14 14" {line}/>' for x in (102, 146))
    else:
        seen = "".join(f'<g><ellipse cx="{x + dx}" cy="{156 + dy}" rx="7" ry="9" fill="{INK}"/>'
                       f'<circle cx="{x + dx + 2.5}" cy="{152 + dy}" r="2.6" fill="{WHITE}"/></g>' for x in (109, 153))
    mouths = {"smile": f'<path d="M122 170q9 9 18 0" {line}/>', "o": f'<ellipse cx="131" cy="176" rx="6" ry="7" fill="{INK}"/>',
              "grin": f'<path d="M118 168h26q-2 17 -13 17t-13 -17z" fill="{INK}"/>',
              "flat": f'<path d="M123 175h16" {line}/>', "wavy": f'<path d="M118 178q6 -8 13 0t13 0" {line}/>'}
    cheeks = "".join(f'<ellipse cx="{x}" cy="172" rx="8" ry="5" fill="#FF9E7A" opacity=".6"/>' for x in (93, 169))
    return seen + mouths[mouth] + cheeks


def pose(name: str) -> str:
    shadow = '<ellipse cx="131" cy="238" rx="46" ry="6" fill="#000" opacity=".14"/>'
    stroke = f'fill="none" stroke="{GREEN}" stroke-width="7" stroke-linecap="round"'
    if name == "sitting":  # idle: naps on a cloud
        cloud = ('<g fill="#fff" stroke="#CFE6E0" stroke-width="4"><path d="M58 232q-26 0 -26 -20t24 -19q6 -18 28 -14q20 -16 46 -4'
                 'q30 -12 44 8q26 -4 32 14q22 2 20 20q-2 15 -22 15z"/></g>')
        zs = "".join(f'<g opacity="0">{text(x, y, size, "z", GREEN, 800)}<animate attributeName="opacity" values="0;1;0" '
                     f'dur="3s" begin="{begin}s" repeatCount="indefinite"/></g>' for x, y, size, begin in
                     ((190, 98, 26, 0), (206, 74, 34, 1), (222, 44, 42, 2)))
        return f'<g>{body(REST)}{face("sleep", "smile")}{move("translate", "0 -18;0 -13;0 -18", 3.2)}</g>{cloud}{zs}'
    if name == "peek":  # listening
        waves = "".join(f'<path d="M{x} {128 - r}q{r * .7} {r} 0 {2 * r}" {stroke}><animate attributeName="opacity" '
                        f'values=".15;1;.15" dur="1.2s" begin="{n * .2}s" repeatCount="indefinite"/></path>'
                        for n, (x, r) in enumerate(((202, 16), (216, 27), (230, 38))))
        return f'{shadow}<g>{body(OPEN)}{face("open", "o", 3)}{move("rotate", "0 131 224;4 131 224;0 131 224", 1.8)}</g>{waves}'
    if name == "left":  # thinking
        dots = "".join(f'<circle cx="{x}" cy="60" r="8" fill="{GOLD}" stroke="{INK}" stroke-width="3"><animate attributeName="cy" '
                       f'values="60;48;60;60" dur="1.2s" begin="{n * .18}s" repeatCount="indefinite"/></circle>'
                       for n, x in enumerate((150, 176, 202)))
        return f'{shadow}<g>{body(POINT)}{face("open", "flat", 3, -4)}{move("rotate", "-3 131 224;3 131 224;-3 131 224", 2.4)}</g>{dots}'
    if name == "laptop":  # working
        laptop = (f'<g stroke="{INK}" stroke-width="4" stroke-linejoin="round"><path d="M76 192h110l8 46h-126z" fill="{GREEN}"/>'
                  f'<path d="M56 238h150v6q0 6 -6 6h-138q-6 0 -6 -6z" fill="{MINT}"/></g><circle cx="131" cy="215" r="8" fill="{GOLD}"/>')
        return f'<g>{body(REST, .42)}{face("open", "smile", 0, 5)}{move("translate", "0 0;0 -4;0 0", .5)}</g>{laptop}'
    if name == "hop":  # wants attention
        mark = (f'<g><path d="M216 44v34" stroke="{INK}" stroke-width="20" stroke-linecap="round"/><path d="M216 44v34" stroke="{GOLD}" '
                f'stroke-width="12" stroke-linecap="round"/><circle cx="216" cy="102" r="8" fill="{GOLD}" stroke="{INK}" stroke-width="4"/>'
                f'{move("scale", "1;1.04;1", .7)}</g>')
        return f'{shadow}<g>{body(OPEN)}{face("open", "grin")}{move("translate", "0 6;0 -14;0 6", .7)}</g>{mark}'
    if name == "happy":  # done
        star = "M0 -13L3.500 -3.500L13 0L3.500 3.500L0 13L-3.500 3.500L-13 0L-3.500 -3.500Z"
        stars = "".join(f'<g transform="translate({x} {y})"><path d="{star}" fill="{GOLD}" stroke="{INK}" stroke-width="2.5"/><animate '
                        f'attributeName="opacity" values="0;1;0" dur="1.5s" begin="{n * .3}s" repeatCount="indefinite"/></g>'
                        for n, (x, y) in enumerate(((36, 72), (222, 58), (28, 176), (228, 150))))
        return f'{shadow}<g>{body(OPEN)}{face("joy", "grin")}{move("rotate", "-9 131 224;9 131 224;-9 131 224", .9)}</g>{stars}'
    # sleepy: failed. It tips over once and stays down.
    swirl = "".join(f'<path d="M{x} {y}q10 -12 20 0t20 0" fill="none" stroke="{GOLD}" stroke-width="6" stroke-linecap="round"/>'
                    for x, y in ((26, 74), (52, 48)))
    return (f'{shadow}<g transform="rotate(-24 131 224)">{body(REST)}{face("dizzy", "wavy")}'
            f'{move("rotate", "0 131 224;-32 131 224;-24 131 224", .8, once=True)}</g>{swirl}')


def main() -> None:
    def write(name: str, content: str) -> None:
        path = ROOT / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")

    write("brand/app-icon.svg", svg("0 0 100 100", tile(), 1024, 1024))
    write("brand/logo.svg", svg("0 0 100 100", tile(), 100, 100))
    write("public/brand/logo.svg", svg("0 0 100 100", tile(), 100, 100))
    # macOS draws the tray glyph from its alpha alone: the gaps between the fingers must be holes.
    gaps = "".join(f'<path d="M{x} {top}V66" stroke="#000" stroke-width="4" stroke-linecap="round"/>'
                   for x, top in ((51.300, 47), (64.300, 48), (76.300, 52)))
    write("brand/tray-template.svg", svg("7 1 94 94", f'<defs><mask id="m" maskUnits="userSpaceOnUse" x="0" y="0" width="110" '
          f'height="100"><rect width="110" height="100" fill="#fff"/>{gaps}</mask></defs><g fill="none">'
          f'<g mask="url(#m)">{hand("#000", None)}</g>{rays("#000", 6)}</g>', 512, 512))

    slogan = "Say it. Your right hand on the desktop does it."
    card = (f'<defs><linearGradient id="card" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#F3FCF9"/>'
            f'<stop offset="1" stop-color="#CDEFE6"/></linearGradient></defs>')
    name = f'<tspan fill="{INK}">Mue</tspan><tspan fill="{GREEN}">Kwa</tspan>'
    write("brand/banner.svg", svg("0 0 1280 360", f'{card}<rect width="1280" height="360" rx="28" fill="url(#card)"/>'
          f'<g transform="translate(70 92) scale(1.76)">{tile("b")}</g>'
          f'{text(290, 178, 92, name, INK, 750, " letter-spacing=\"-2\"")}{text(296, 230, 27, slogan, "#2F5A54")}'
          f'{text(296, 268, 22, "macOS · Windows · Linux · any model, including your own server", "#5B807A")}'
          f'<g transform="translate(985 62) scale(.95)">{pose("happy")}</g>', 1280, 360, f"MueKwa. {slogan}"))
    write("brand/social-preview.svg", svg("0 0 1280 640", f'{card}<rect width="1280" height="640" fill="url(#card)"/>'
          f'<g transform="translate(90 200) scale(2.2)">{tile("s")}</g>'
          f'{text(360, 310, 112, name, INK, 750, " letter-spacing=\"-2\"")}{text(366, 370, 31, slogan, "#2F5A54")}'
          f'{text(366, 416, 25, "macOS · Windows · Linux", "#5B807A")}<g transform="translate(930 330)">{pose("laptop")}</g>',
          1280, 640, f"MueKwa. {slogan}"))
    for system, title, kind in (("macos", "macOS", "APPLE SILICON  ·  DMG"), ("windows", "Windows", "WINDOWS X64  ·  EXE"),
                                ("linux", "Linux", "LINUX X64  ·  DEB")):
        write(f"brand/download-{system}.svg", svg("0 0 288 64", f'<rect width="288" height="64" rx="32" fill="{GREEN}"/>'
              f'<path d="M36 19v20m-9 -8l9 9l9 -9M25 46h22" fill="none" stroke="{GOLD}" stroke-width="4" stroke-linecap="round" '
              f'stroke-linejoin="round"/>{text(64, 27, 10.5, kind, MINT, 600, " letter-spacing=\"1\"")}'
              f'{text(64, 47, 17, f"Download for {title}", WHITE, 650)}', 288, 64, f"Download for {title}"))
    for name in ("sitting", "peek", "left", "laptop", "hop", "happy", "sleepy"):
        write(f"public/mascot/kwa-{name}.svg", svg("-4 0 264 264", pose(name), 256, 256))


if __name__ == "__main__":
    main()
