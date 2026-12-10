import io
import os
from PIL import Image, ImageDraw, ImageFont
from template_data import BASE_CLEAN_PNG, BARS_PNG
from compact_data import COMPACT_BASE_PNG, COMPACT_BARS_PNG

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

# compact card (828x454) has no top row and no realized row
COMPACT_VALUES = {
    "pnl":          dict(anchor="left",  x=31,  bottom=154, size=37),
    "roi":          dict(anchor="right", x=796, bottom=154, size=37),
    "size":         dict(anchor="left",  x=31,  bottom=245, size=29),
    "margin":       dict(anchor="left",  x=292, bottom=245, size=29),
    "margin_ratio": dict(anchor="right", x=798, bottom=245, size=29),
    "entry":        dict(anchor="left",  x=31,  bottom=334, size=29),
    "mark":         dict(anchor="left",  x=292, bottom=334, size=29),
    "liq":          dict(anchor="right", x=797, bottom=334, size=29),
}

GEO_FULL = dict(base=BASE_CLEAN_PNG, bars=BARS_PNG, canvas=CANVAS,
                badge=BADGE, coin=COIN_NAME, chip=CHIP, perp=PERP, cross=CROSS,
                bars_gap=15, bars_y=206, right=782, values=VALUES)

GEO_COMPACT = dict(
    base=COMPACT_BASE_PNG, bars=COMPACT_BARS_PNG, canvas=(828, 454),
    badge=dict(x0=30, y0=21, x1=61, y1=52, radius=5, size=23, dx=1, dy=1,
               fill=(83, 161, 119), fill_short=(246, 60, 84)),
    coin=dict(left=71, bottom=48, size=32, font=REG),
    chip=dict(y0=21, y1=52, radius=4, size=22, font=REG),
    perp=dict(pad_x=9.5, bottom=48, gap_after_name=7),
    cross=dict(pad_x=9.5, bottom=44, gap_after_perp=5),
    bars_gap=14, bars_y=24, right=790, values=COMPACT_VALUES)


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
    equity = WALLET + pnl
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
        "margin_ratio": (mm / equity * 100) if equity > 0 else 0.0,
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
    geo = GEO_COMPACT if style == "simple" else GEO_FULL
    B, C, CH = geo["badge"], geo["coin"], geo["chip"]
    P, X, VALS = geo["perp"], geo["cross"], geo["values"]

    im = Image.open(io.BytesIO(geo["base"])).convert("RGB")
    assert im.size == geo["canvas"]
    d = ImageDraw.Draw(im)

    # side badge: green L for long, red S for short
    fill = B["fill"] if data["side"] == "LONG" else B["fill_short"]
    smooth_round(im, [B["x0"], B["y0"], B["x1"], B["y1"]], B["radius"], fill)
    bf = ImageFont.truetype(B.get("font", SEMI), B["size"])
    letter = "L" if data["side"] == "LONG" else "S"
    lb = d.textbbox((0, 0), letter, font=bf)
    bx = B["x0"] + (B["x1"] - B["x0"] - (lb[2] - lb[0])) // 2 - lb[0] + B.get("dx", 0)
    by = B["y0"] + (B["y1"] - B["y0"] - (lb[3] - lb[1])) // 2 - lb[1] + B.get("dy", 0)
    d.text((bx, by), letter, font=bf, fill=WHITE)

    cf = ImageFont.truetype(CH.get("font", MED), CH["size"])
    perp_label = "Perp"
    cross_label = f"{data['mode']} {data['leverage']:g}X"
    pb = d.textbbox((0, 0), perp_label, font=cf)
    cb = d.textbbox((0, 0), cross_label, font=cf)
    perp_w = (pb[2] - pb[0]) + 2 * P["pad_x"]
    cross_w = (cb[2] - cb[0]) + 2 * X["pad_x"]

    # shrink the ticker instead of pushing the chips past the card
    size = C["size"]
    nf = ImageFont.truetype(C.get("font", SEMI), size)
    nb = d.textbbox((0, 0), data["coin"], font=nf)
    nw = nb[2] - nb[0]
    while C["left"] + nw + P["gap_after_name"] + perp_w + X["gap_after_perp"] + cross_w > geo["right"] and size > 18:
        size -= 1
        nf = ImageFont.truetype(C.get("font", SEMI), size)
        nb = d.textbbox((0, 0), data["coin"], font=nf)
        nw = nb[2] - nb[0]
    # draw the ticker so its ink left edge lands exactly at C["left"]
    # (Pillow can add a small side-bearing offset; paste cropped ink to be exact)
    tw = nb[2] - nb[0]; th = nb[3] - nb[1]
    ink = Image.new("RGBA", (tw, th), (0, 0, 0, 0))
    idr = ImageDraw.Draw(ink)
    idr.text((-nb[0], -nb[1]), data["coin"], font=nf, fill=WHITE + (255,))
    ipx = ink.load()
    lead = next(x for x in range(tw) if any(ipx[x, y][3] > 10 for y in range(th)))
    ink = ink.crop((lead, 0, tw, th))
    im.paste(ink, (C["left"], C["bottom"] - th), ink)

    def chip(x, label, pad_x, bottom):
        b = d.textbbox((0, 0), label, font=cf)
        tw2 = b[2] - b[0]
        w = round(tw2 + pad_x * 2)
        smooth_round(im, [x, CH["y0"], x + w, CH["y1"]], CH["radius"],
                     CHIP_FILL, CHIP_BORDER, width=1)
        d.text((x + round((w - tw2) / 2) - b[0], bottom - b[3]), label, font=cf, fill=WHITE)
        return x + w

    perp_r = chip(C["left"] + nw + P["gap_after_name"], perp_label, P["pad_x"], P["bottom"])
    cross_r = chip(perp_r + X["gap_after_perp"], cross_label, X["pad_x"], X["bottom"])
    bars = Image.open(io.BytesIO(geo["bars"])).convert("RGBA")
    bpx = bars.load()
    for yy in range(bars.size[1]):
        for xx in range(bars.size[0]):
            r, g, b, a = bpx[xx, yy]
            if r + g + b > 60:
                bpx[xx, yy] = (GREEN[0], GREEN[1], GREEN[2], a)
            else:
                bpx[xx, yy] = (0, 0, 0, 0)
    im.paste(bars, (cross_r + geo["bars_gap"], geo["bars_y"]), bars)

    pnl_color = GREEN if data["pnl"] >= 0 else RED
    roi_color = GREEN if data["roi"] >= 0 else RED
    realized_color = GREEN if data["realized"] >= 0 else RED
    # with a 100k wallet the risk ratio is < 1%, so keep 4 decimals to show real movement
    ratio = data["margin_ratio"]
    ratio_text = f"{ratio:.4f}%" if ratio < 1 else f"{ratio:.2f}%"
    items = [
        ("current_pnl",  signed(data["pnl"]), pnl_color),
        ("size_top",     money(data["size"]), WHITE),
        ("pnl",          signed(data["pnl"]), pnl_color),
        ("roi",          signed(data["roi"], "%"), roi_color),
        ("size",         money(data["size"]), WHITE),
        ("margin",       money(data["margin"]), WHITE),
        ("margin_ratio", ratio_text, GREEN),
        ("entry",        price(data["entry"]), WHITE),
        ("mark",         price(data["mark"]), WHITE),
        ("liq",          price(data["liq"]) if data["liq"] > 0 else "--", WHITE),
        ("realized",     signed(data["realized"]), realized_color),
    ]
    for key, text, color in items:
        s = VALS.get(key)
        if s:
            put(d, text, anchor=s["anchor"], x=s["x"], bottom=s["bottom"], size=s["size"], color=color)

    out = io.BytesIO()
    im.save(out, format="PNG", optimize=True)
    out.seek(0)
    out.name = "pnl.png"
    return out
