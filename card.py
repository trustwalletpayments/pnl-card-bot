import io
import os
from PIL import Image, ImageDraw, ImageFont
from template_data import BASE_CLEAN_PNG, BARS_PNG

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


def render(data, style="full"):
    im = Image.open(io.BytesIO(BASE_CLEAN_PNG)).convert("RGB")
    assert im.size == CANVAS
    d = ImageDraw.Draw(im)

    simple = style == "simple"
    # simple panel drops the baked-in Account Overview / PnL-based Close All row
    if simple:
        d.rectangle([0, 0, 827, 168], fill=(0, 0, 0))            # account overview row
        d.rectangle([28, 555, 810, 592], fill=(0, 0, 0))          # realized row (label + value + chevron)

    # side badge: green L for long, red S for short
    fill = BADGE["fill"] if data["side"] == "LONG" else BADGE["fill_short"]
    smooth_round(im, [BADGE["x0"], BADGE["y0"], BADGE["x1"], BADGE["y1"]], BADGE["radius"], fill)
    bf = ImageFont.truetype(SEMI, BADGE["size"])
    letter = "L" if data["side"] == "LONG" else "S"
    lb = d.textbbox((0, 0), letter, font=bf)
    bx = BADGE["x0"] + (BADGE["x1"] - BADGE["x0"] - (lb[2] - lb[0])) // 2 - lb[0]
    by = BADGE["y0"] + (BADGE["y1"] - BADGE["y0"] - (lb[3] - lb[1])) // 2 - lb[1]
    d.text((bx, by), letter, font=bf, fill=WHITE)

    cf = ImageFont.truetype(MED, CHIP["size"])
    perp_label = "Perp"
    cross_label = f"{data['mode']} {data['leverage']:g}X"
    pb = d.textbbox((0, 0), perp_label, font=cf)
    cb = d.textbbox((0, 0), cross_label, font=cf)
    perp_w = (pb[2] - pb[0]) + 2 * PERP["pad_x"]
    cross_w = (cb[2] - cb[0]) + 2 * CROSS["pad_x"]

    # shrink the ticker instead of pushing the chips past the card
    size = COIN_NAME["size"]
    nf = ImageFont.truetype(SEMI, size)
    nb = d.textbbox((0, 0), data["coin"], font=nf)
    nw = nb[2] - nb[0]
    while COIN_NAME["left"] + nw + PERP["gap_after_name"] + perp_w + CROSS["gap_after_perp"] + cross_w > 782 and size > 18:
        size -= 1
        nf = ImageFont.truetype(SEMI, size)
        nb = d.textbbox((0, 0), data["coin"], font=nf)
        nw = nb[2] - nb[0]
    # draw the ticker so its ink left edge lands exactly at COIN_NAME["left"]
    # (Pillow can add a small side-bearing offset; paste cropped ink to be exact)
    tw = nb[2] - nb[0]; th = nb[3] - nb[1]
    ink = Image.new("RGBA", (tw, th), (0, 0, 0, 0))
    idr = ImageDraw.Draw(ink)
    idr.text((-nb[0], -nb[1]), data["coin"], font=nf, fill=WHITE + (255,))
    ipx = ink.load()
    lead = next(x for x in range(tw) if any(ipx[x, y][3] > 10 for y in range(th)))
    ink = ink.crop((lead, 0, tw, th))
    im.paste(ink, (COIN_NAME["left"], COIN_NAME["bottom"] - th), ink)

    def chip(x, label, pad_x, bottom):
        b = d.textbbox((0, 0), label, font=cf)
        tw = b[2] - b[0]
        w = tw + pad_x * 2
        smooth_round(im, [x, CHIP["y0"], x + w, CHIP["y1"]], CHIP["radius"],
                     CHIP_FILL, CHIP_BORDER, width=1)
        d.text((x + round((w - tw) / 2) - b[0], bottom - b[3]), label, font=cf, fill=WHITE)
        return x + w

    perp_r = chip(COIN_NAME["left"] + nw + PERP["gap_after_name"], perp_label, PERP["pad_x"], PERP["bottom"])
    cross_r = chip(perp_r + CROSS["gap_after_perp"], cross_label, CROSS["pad_x"], CROSS["bottom"])
    bars = Image.open(io.BytesIO(BARS_PNG)).convert("RGBA")
    bpx = bars.load()
    for yy in range(bars.size[1]):
        for xx in range(bars.size[0]):
            r, g, b, a = bpx[xx, yy]
            if r + g + b > 60:
                bpx[xx, yy] = (GREEN[0], GREEN[1], GREEN[2], a)
            else:
                bpx[xx, yy] = (0, 0, 0, 0)
    im.paste(bars, (cross_r + 15, 206), bars)

    pnl_color = GREEN if data["pnl"] >= 0 else RED
    roi_color = GREEN if data["roi"] >= 0 else RED
    realized_color = GREEN if data["realized"] >= 0 else RED

    def V(key, text, color=WHITE):
        s = VALUES[key]
        put(d, text, anchor=s["anchor"], x=s["x"], bottom=s["bottom"], size=s["size"], color=color)

    if not simple:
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
    if not simple:
        V("realized",     signed(data["realized"]), realized_color)

    out = io.BytesIO()
    im.save(out, format="PNG", optimize=True)
    out.seek(0)
    out.name = "pnl.png"
    return out
