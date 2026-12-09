import io
import os
from PIL import Image, ImageDraw, ImageFont
from template_data import BASE_CLEAN_PNG

HERE = os.path.dirname(os.path.abspath(__file__))
FONTS = os.path.join(HERE, "fonts")

WHITE = (255, 255, 255)
GREEN = (89, 160, 123)
RED = (219, 61, 86)
CHIP_FILL = (34, 34, 34)
CHIP_BORDER = (81, 81, 81)

REG = os.path.join(FONTS, "font_regular.ttf")
MED = os.path.join(FONTS, "font_medium.ttf")
SEMI = os.path.join(FONTS, "font_semibold.ttf")

CANVAS = (828, 728)
WALLET = 100_000.0
MMR = 0.004
BADGE = dict(x0=30, y0=203, x1=61, y1=234, radius=5, size=20,
             fill=(83, 161, 119), fill_short=(200, 65, 85))
COIN_NAME = dict(left=74, bottom=229, size=30)
CHIP = dict(y0=203, y1=234, radius=4, size=21)
PERP = dict(pad_x=13, bottom=230, gap_after_name=6)
CROSS = dict(pad_x=11, bottom=226, gap_after_perp=4)

VALUES = {
    "current_pnl":  dict(anchor="left",  x=55,  bottom=133, size=29),
    "size_top":     dict(anchor="right", x=772, bottom=133, size=29),
    "pnl":          dict(anchor="left",  x=31,  bottom=336, size=37),
    "roi":          dict(anchor="right", x=796, bottom=336, size=37),
    "size":         dict(anchor="left",  x=31,  bottom=427, size=29),
    "margin":       dict(anchor="left",  x=292, bottom=427, size=29),
    "margin_ratio": dict(anchor="right", x=798, bottom=427, size=29),
    "entry":        dict(anchor="left",  x=31,  bottom=519, size=29),
    "mark":         dict(anchor="left",  x=293, bottom=519, size=29),
    "liq":          dict(anchor="right", x=793, bottom=519, size=29),
    "realized":     dict(anchor="right", x=731, bottom=581, size=24),
}


def money(v):
    return f"{abs(v):,.2f}"


def price(v):
    v = abs(v)
    return f"{v:,.2f}" if v >= 1 else f"{v:.8f}".rstrip("0")


def signed(v, suffix=""):
    return f"{'+' if v >= 0 else '-'}{abs(v):,.2f}{suffix}"


def put(draw, text, *, anchor, x, bottom, size, color=WHITE, font_path=MED):
    f = ImageFont.truetype(font_path, size)
    b = draw.textbbox((0, 0), text, font=f)
    px = x if anchor == "left" else x - b[2]
    draw.text((px, bottom - b[3]), text, font=f, fill=color)


def calc(coin, mode, leverage, side, entry, mark, margin):
    lev = float(leverage)
    entry = float(entry)
    mark = float(mark)
    margin = float(margin)
    size = margin * lev
    if side.upper() == "LONG":
        pnl = (mark - entry) / entry * size
    else:
        pnl = (entry - mark) / entry * size
    roi = (pnl / margin) * 100
    # realized pnl shows fees cut (open+close taker, USDT-M default 0.05% each side)
    realized = -(size * 0.0005 * 2)
    # cross margin against a fixed 100k wallet: liq happens when equity hits maintenance margin
    mm = size * MMR
    if side.upper() == "LONG":
        liq = entry * (1 - (WALLET - mm) / size)
    else:
        liq = entry * (1 + (WALLET - mm) / size)
    return {
        "coin": coin.strip().upper(),
        "mode": mode.strip().capitalize(),
        "leverage": lev,
        "side": side.upper(),
        "entry": entry,
        "mark": mark,
        "margin": margin,
        "size": size,
        "pnl": pnl,
        "roi": roi,
        "liq": liq if liq > 0 else 0.0,
        "margin_ratio": mm / WALLET * 100,
        "realized": realized,
    }


def smooth_round(im, box, radius, fill, outline=None, width=1, scale=8):
    """Antialiased rounded rectangle (PIL draws hard pixel steps at 1x)."""
    x0, y0, x1, y1 = box
    w, h = x1 - x0 + 1, y1 - y0 + 1
    layer = Image.new("RGBA", (w * scale, h * scale), (0, 0, 0, 0))
    ImageDraw.Draw(layer).rounded_rectangle(
        [0, 0, w * scale - 1, h * scale - 1], radius=radius * scale,
        fill=fill + (255,), outline=(outline + (255,)) if outline else None, width=width * scale)
    layer = layer.resize((w, h), Image.LANCZOS)
    im.paste(layer, (x0, y0), layer)


def render(data):
    im = Image.open(io.BytesIO(BASE_CLEAN_PNG)).convert("RGB")
    assert im.size == CANVAS
    d = ImageDraw.Draw(im)

    # side badge: green L for long, red S for short
    fill = BADGE["fill"] if data["side"] == "LONG" else BADGE["fill_short"]
    smooth_round(im, [BADGE["x0"], BADGE["y0"], BADGE["x1"], BADGE["y1"]], BADGE["radius"], fill)
    bf = ImageFont.truetype(SEMI, BADGE["size"])
    letter = "L" if data["side"] == "LONG" else "S"
    lb = d.textbbox((0, 0), letter, font=bf)
    bx = BADGE["x0"] + (BADGE["x1"] - BADGE["x0"] - (lb[2] - lb[0])) // 2 - lb[0]
    by = BADGE["y0"] + (BADGE["y1"] - BADGE["y0"] - (lb[3] - lb[1])) // 2 - lb[1]
    d.text((bx, by), letter, font=bf, fill=WHITE)

    nf = ImageFont.truetype(SEMI, COIN_NAME["size"])
    nb = d.textbbox((0, 0), data["coin"], font=nf)
    nw = nb[2] - nb[0]
    d.text((COIN_NAME["left"], COIN_NAME["bottom"] - nb[3]), data["coin"], font=nf, fill=WHITE)

    cf = ImageFont.truetype(MED, CHIP["size"])

    def chip(x, label, pad_x, bottom):
        b = d.textbbox((0, 0), label, font=cf)
        tw = b[2] - b[0]
        w = tw + pad_x * 2
        smooth_round(im, [x, CHIP["y0"], x + w, CHIP["y1"]], CHIP["radius"],
                     CHIP_FILL, CHIP_BORDER, width=1)
        d.text((x + round((w - tw) / 2) - b[0], bottom - b[3]), label, font=cf, fill=WHITE)
        return x + w

    perp_r = chip(COIN_NAME["left"] + nw + PERP["gap_after_name"], "Perp", PERP["pad_x"], PERP["bottom"])
    lev_label = f"{data['leverage']:g}X"
    chip(perp_r + CROSS["gap_after_perp"], f"{data['mode']} {lev_label}", CROSS["pad_x"], CROSS["bottom"])

    pnl_color = GREEN if data["pnl"] >= 0 else RED
    roi_color = GREEN if data["roi"] >= 0 else RED
    realized_color = GREEN if data["realized"] >= 0 else RED

    def V(key, text, color=WHITE):
        s = VALUES[key]
        put(d, text, anchor=s["anchor"], x=s["x"], bottom=s["bottom"], size=s["size"], color=color)

    V("current_pnl",  signed(data["pnl"]), pnl_color)
    V("size_top",     money(data["size"]), WHITE)
    V("pnl",          signed(data["pnl"]), pnl_color)
    V("roi",          signed(data["roi"], "%"), roi_color)
    V("size",         money(data["size"]), WHITE)
    V("margin",       money(data["margin"]), WHITE)
    V("margin_ratio", f"{data['margin_ratio']:.2f}%", GREEN)
    V("entry",        price(data["entry"]), WHITE)
    V("mark",         price(data["mark"]), WHITE)
    V("liq",          price(data["liq"]) if data["liq"] > 0 else "--", WHITE)
    V("realized",     signed(data["realized"]), realized_color)

    out = io.BytesIO()
    im.save(out, format="PNG", optimize=True)
    out.seek(0)
    out.name = "pnl.png"
    return out
