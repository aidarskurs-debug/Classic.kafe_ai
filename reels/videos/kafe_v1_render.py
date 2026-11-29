#!/usr/bin/env python3
# Vertical reel renderer: 1080x1920, 30fps. Usage: render.py timings.json font.otf audio out.mp4 [frames_dir]
import sys, json, math, subprocess
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H, FPS = 1080, 1920, 30
OX, OY = 54, 96           # bg margin (bg canvas = 1188x2112)
BW, BH = W + 2*OX, H + 2*OY
SS = 2                    # supersample for art
YEL = (255, 212, 0); WHITE = (255, 255, 255); BLACK = (0, 0, 0)
CREAM = (243, 227, 199); DARK = (43, 26, 18); CARAMEL = (200, 137, 77); ESP = (74, 44, 29)
TEAL = (47, 111, 115); BRICK = (166, 74, 46)

TJ, FONT, AUDIO, OUT = sys.argv[1:5]
FRAMES_AT = sys.argv[5] if len(sys.argv) > 5 else None
T = json.load(open(TJ))
def F(sz): return ImageFont.truetype(FONT, sz)

# ---------------- art helpers (output coords) ----------------
class Art:
    def __init__(s, top, bot):
        s.im = Image.new("RGB", (BW*SS, BH*SS)); s.d = ImageDraw.Draw(s.im)
        for y in range(BH*SS):  # gradient
            t = y/(BH*SS); c = tuple(int(top[i]*(1-t)+bot[i]*t) for i in range(3))
            s.d.line([(0, y), (BW*SS, y)], fill=c)
    def P(s, x, y): return ((x+OX)*SS, (y+OY)*SS)
    def R(s, x0, y0, x1, y1): a = s.P(x0, y0); b = s.P(x1, y1); return [a[0], a[1], b[0], b[1]]
    def glow(s, cx, cy, r, col, a=90):
        g = Image.new("L", s.im.size, 0); gd = ImageDraw.Draw(g)
        gd.ellipse(s.R(cx-r, cy-r, cx+r, cy+r), fill=a); g = g.filter(ImageFilter.GaussianBlur(r*SS/2.2))
        s.im.paste(Image.new("RGB", s.im.size, col), (0, 0), g)
    def ell(s, x0, y0, x1, y1, **k):
        if 'width' in k: k['width'] *= SS
        s.d.ellipse(s.R(x0, y0, x1, y1), **k)
    def rect(s, x0, y0, x1, y1, r=0, **k):
        if 'width' in k: k['width'] *= SS
        s.d.rounded_rectangle(s.R(x0, y0, x1, y1), radius=r*SS, **k)
    def poly(s, pts, **k): s.d.polygon([s.P(*p) for p in pts], **k)
    def line(s, pts, col, w): s.d.line([s.P(*p) for p in pts], fill=col, width=w*SS, joint="curve")
    def pie(s, x0, y0, x1, y1, a0, a1, **k): s.d.pieslice(s.R(x0, y0, x1, y1), a0, a1, **k)
    def text(s, x, y, txt, sz, col, anchor="mm"): s.d.text(s.P(x, y), txt, font=F(sz*SS), fill=col, anchor=anchor)
    def dots(s, col, step=60, r=3):
        for yy in range(-OY, H+OY, step):
            for xx in range(-OX + (step//2 if (yy//step) % 2 else 0), W+OX, step):
                s.ell(xx-r, yy-r, xx+r, yy+r, fill=col)
    def steam(s, cx, y0, h, col, w=10):
        for dx in (-50, 0, 50):
            pts = [(cx+dx+22*math.sin(i/6.0+dx), y0-i*h/40) for i in range(41)]
            s.line(pts, col, w)
    def cup(s, cx, cy, w, body=CREAM, coffee=ESP):
        h = w*0.8
        s.ell(cx-w*0.85, cy+h*0.42, cx+w*0.85, cy+h*0.72, fill=(225, 205, 170))
        s.ell(cx+w*0.32, cy-h*0.25, cx+w*0.78, cy+h*0.25, outline=body, width=int(w*0.09))
        s.poly([(cx-w/2, cy-h/2), (cx+w/2, cy-h/2), (cx+w*0.36, cy+h*0.5), (cx-w*0.36, cy+h*0.5)], fill=body)
        s.ell(cx-w*0.36, cy+h*0.38, cx+w*0.36, cy+h*0.62, fill=body)
        s.ell(cx-w/2, cy-h*0.6, cx+w/2, cy-h*0.4, fill=body)
        s.ell(cx-w*0.44, cy-h*0.57, cx+w*0.44, cy-h*0.43, fill=coffee)
    def cezve(s, cx, cy, w):
        s.poly([(cx-w*0.3, cy-w*0.45), (cx+w*0.3, cy-w*0.45), (cx+w*0.45, cy+w*0.45), (cx-w*0.45, cy+w*0.45)], fill=(196, 112, 58))
        s.rect(cx-w*0.48, cy+w*0.38, cx+w*0.48, cy+w*0.5, r=10, fill=(150, 80, 40))
        s.rect(cx-w*0.36, cy-w*0.52, cx+w*0.36, cy-w*0.42, r=8, fill=(230, 150, 80))
        s.line([(cx+w*0.32, cy-w*0.3), (cx+w*1.15, cy-w*0.62)], (120, 70, 40), int(w*0.09))
        for i in range(3): s.line([(cx-w*0.3, cy-w*0.1+i*w*0.18), (cx+w*0.3, cy-w*0.1+i*w*0.18)], (230, 150, 80), 4)
    def skyline(s, yb, col):
        s.rect(-OX, yb, W+OX, H+OY, fill=col)
        for cx, r in ((540, 190), (300, 120), (780, 120), (140, 80), (940, 80)):
            s.pie(cx-r, yb-r, cx+r, yb+r, 180, 360, fill=col)
            s.rect(cx-5, yb-r-60, cx+5, yb-r+5, fill=col); s.ell(cx-10, yb-r-75, cx+10, yb-r-55, fill=col)
        for mx in (220, 420, 660, 860):
            s.rect(mx-14, yb-420, mx+14, yb, fill=col); s.poly([(mx-14, yb-420), (mx+14, yb-420), (mx, yb-500)], fill=col)
            s.rect(mx-22, yb-330, mx+22, yb-318, fill=col)
    def ship(s, cx, cy, w):
        hull = (92, 52, 30); sail = (245, 236, 215)
        s.poly([(cx-w/2, cy), (cx+w/2, cy), (cx+w*0.38, cy+w*0.18), (cx-w*0.4, cy+w*0.18)], fill=hull)
        for mx, hh in ((cx-w*0.2, 0.75), (cx+w*0.12, 0.95)):
            s.rect(mx-5, cy-w*hh, mx+5, cy, fill=hull)
            for k in range(3):
                y0 = cy-w*hh+k*w*hh/3+10; y1 = y0+w*hh/3-16; ww = w*(0.16+0.04*k)
                s.poly([(mx-ww, y0), (mx+ww, y0), (mx+ww*1.1, y1), (mx-ww*1.1, y1)], fill=sail)
        s.poly([(cx+w*0.14, cy-w*0.9), (cx+w*0.14, cy-w*0.2), (cx+w*0.55, cy-w*0.05)], fill=(230, 220, 195))
    def waves(s, y, col, amp=14, n=4):
        for k in range(n):
            pts = [(x, y+k*46+amp*math.sin(x/55.0+k)) for x in range(-OX, W+OX, 8)]
            s.line(pts, col, 7)
    def teapot(s, cx, cy, w, col=(40, 90, 160), orn=CREAM):
        s.ell(cx-w/2, cy-w*0.4, cx+w/2, cy+w*0.4, fill=col)
        s.poly([(cx+w*0.4, cy), (cx+w*0.85, cy-w*0.4), (cx+w*0.9, cy-w*0.33), (cx+w*0.48, cy+w*0.18)], fill=col)
        s.ell(cx-w*0.78, cy-w*0.25, cx-w*0.35, cy+w*0.22, outline=col, width=int(w*0.08))
        s.rect(cx-w*0.22, cy-w*0.5, cx+w*0.22, cy-w*0.36, r=8, fill=col); s.ell(cx-w*0.07, cy-w*0.62, cx+w*0.07, cy-w*0.48, fill=col)
        for a in range(0, 360, 45):
            x = cx+math.cos(math.radians(a))*w*0.25; y = cy+math.sin(math.radians(a))*w*0.2
            s.ell(x-w*0.05, y-w*0.05, x+w*0.05, y+w*0.05, fill=orn)
        s.ell(cx-w*0.09, cy-w*0.09, cx+w*0.09, cy+w*0.09, fill=(220, 60, 50))
    def piyola(s, cx, cy, w, col=(40, 90, 160)):
        s.pie(cx-w/2, cy-w*0.45, cx+w/2, cy+w*0.45, 0, 180, fill=col)
        s.ell(cx-w/2, cy-w*0.1, cx+w/2, cy+w*0.1, fill=(150, 95, 40))
        s.rect(cx-w*0.18, cy+w*0.4, cx+w*0.18, cy+w*0.5, r=4, fill=col)
    def icon_circle(s, cx, cy, r, col): s.ell(cx-r, cy-r, cx+r, cy+r, fill=col)

def build_bg(i):
    if i == 0:
        a = Art((30, 18, 12), (70, 40, 25)); a.dots((60, 38, 26)); a.glow(540, 840, 420, (200, 120, 60), 120)
        a.steam(540, 640, 260, (240, 225, 200), 12); a.cup(540, 900, 420)
    elif i == 1:
        a = Art((60, 38, 26), (36, 22, 15))
        a.rect(150, 560, 930, 1060, r=30, fill=(120, 170, 190)); a.rect(150, 560, 930, 1060, r=30, outline=ESP, width=26)
        a.line([(540, 560), (540, 1060)], ESP, 22); a.line([(150, 810), (930, 810)], ESP, 22)
        for lx in (300, 780):
            a.line([(lx, -OY), (lx, 420)], (20, 12, 8), 6); a.pie(lx-90, 380, lx+90, 560, 180, 360, fill=CARAMEL); a.glow(lx, 520, 120, (255, 210, 120), 110)
        a.rect(-OX, 1120, W+OX, 1150, fill=(120, 75, 45)); a.cup(330, 1060, 170); a.cup(750, 1060, 170)
    elif i == 2:
        a = Art((210, 120, 70), (70, 35, 30)); a.glow(540, 700, 300, (255, 220, 150), 160)
        a.skyline(1000, (60, 30, 28)); a.cezve(430, 1000, 230); a.cup(720, 1030, 190)
    elif i == 3:
        a = Art((40, 30, 24), (25, 16, 12)); a.glow(760, 640, 260, (255, 190, 100), 120)
        a.rect(-OX, 980, W+OX, H+OY, fill=(95, 60, 38))
        a.rect(140, 640, 700, 1080, r=8, fill=(235, 228, 210))
        a.text(420, 700, "ГАЗЕТА", 60, (60, 50, 40))
        for k in range(7): a.rect(180, 760+k*42, 660 if k % 3 else 520, 778+k*42, r=4, fill=(150, 140, 125))
        a.rect(735, 760, 785, 1000, r=8, fill=(240, 230, 200)); a.ell(745, 700, 775, 765, fill=(255, 200, 80))
        a.ell(800, 1000, 960, 1060, fill=(180, 130, 40)); a.ell(800, 980, 960, 1040, fill=(225, 175, 60)); a.text(880, 1010, "1", 44, (130, 90, 20))
    elif i == 4:
        a = Art((30, 60, 80), (15, 35, 50)); a.glow(760, 560, 200, (255, 230, 170), 120)
        for k in range(-1, 12): a.line([(k*110, -OY), (k*110, H+OY)], (45, 80, 100), 2)
        for k in range(-1, 20): a.line([(-OX, k*110), (W+OX, k*110)], (45, 80, 100), 2)
        a.ship(540, 1000, 440); a.rect(-OX, 1050, W+OX, H+OY, fill=(25, 70, 85)); a.waves(1065, (90, 150, 165))
    elif i == 5:
        a = Art((34, 40, 36), (20, 24, 22))
        a.rect(150, 560, 930, 1120, r=14, fill=(238, 228, 205))
        a.text(540, 620, "НАРХЛАР  ·  1698", 40, (90, 70, 50))
        for k in range(8):
            y = 680+k*52; a.rect(190, y, 560, y+16, r=4, fill=(170, 155, 130)); a.rect(700, y, 880, y+16, r=4, fill=(200, 120, 70))
        pts = [(180, 1080), (330, 1020), (460, 1050), (600, 940), (720, 970), (880, 820)]
        a.line(pts, (40, 140, 90), 14); a.poly([(880, 790), (905, 845), (850, 830)], fill=(40, 140, 90))
    elif i == 6:
        a = Art((58, 34, 24), (30, 18, 12)); a.dots((70, 44, 30), 70, 3); a.glow(540, 880, 380, (200, 120, 60), 70)
        a.rect(-OX, 1140, W+OX, 1160, fill=(90, 58, 38))
    elif i == 7:
        a = Art((120, 60, 40), (50, 26, 18)); a.glow(540, 820, 360, (255, 200, 120), 110)
        for k in range(-1, 12):
            for j in range(4, 9):
                x = k*110 + (55 if j % 2 else 0); y = j*120
                a.poly([(x, y-26), (x+26, y), (x, y+26), (x-26, y)], fill=(140, 75, 50))
        a.rect(-OX, 1060, W+OX, 1090, fill=(110, 60, 35)); a.teapot(420, 960, 230); a.piyola(720, 1010, 170)
    else:
        a = Art((30, 18, 12), (70, 40, 25)); a.dots((60, 38, 26)); a.glow(540, 820, 380, (200, 120, 60), 110)
        a.steam(540, 600, 200, (240, 225, 200), 12); a.cup(540, 800, 300)
    return a.im.resize((BW, BH), Image.LANCZOS)

# ---------------- overlays ----------------
def rgba(w, h): return Image.new("RGBA", (w, h), (0, 0, 0, 0))
def wrap(txt, font, maxw):
    words = txt.split(); lines = [""]
    for wd in words:
        t = (lines[-1]+" "+wd).strip()
        if font.getlength(t) <= maxw or not lines[-1]: lines[-1] = t
        else: lines.append(wd)
    return lines
def card(txt, sz=78, bg=CREAM, fg=DARK):
    f = F(sz); lines = wrap(txt, f, 860); lh = int(sz*1.18)
    w = int(max(f.getlength(l) for l in lines))+90; h = lh*len(lines)+56
    im = rgba(w+20, h+20); d = ImageDraw.Draw(im)
    d.rounded_rectangle([14, 16, w+14, h+16], 30, fill=(0, 0, 0, 110))
    d.rounded_rectangle([6, 6, w+6, h+6], 30, fill=bg+(255,))
    for k, l in enumerate(lines): d.text((w/2+6, 34+k*lh+lh/2), l, font=f, fill=fg, anchor="mm")
    return im
def chip(txt, sz=52, bg=CARAMEL, fg=WHITE):
    f = F(sz); w = int(f.getlength(txt))+70; h = int(sz*1.6)
    im = rgba(w, h); d = ImageDraw.Draw(im); d.rounded_rectangle([0, 0, w-1, h-1], h//2, fill=bg+(245,))
    d.text((w/2, h/2), txt, font=f, fill=fg, anchor="mm"); return im
def icon(kind, r=110, col=CARAMEL):
    s = 2; im = rgba(2*r*s, 2*r*s); d = ImageDraw.Draw(im); c = r*s
    d.ellipse([0, 0, 2*c-1, 2*c-1], fill=col+(255,)); u = c/100.0; fg = WHITE
    if kind == "house":
        d.polygon([(c-55*u, c-5*u), (c, c-55*u), (c+55*u, c-5*u)], fill=fg); d.rectangle([c-40*u, c-8*u, c+40*u, c+48*u], fill=fg); d.rectangle([c-12*u, c+12*u, c+12*u, c+48*u], fill=col)
    elif kind == "work":
        d.rounded_rectangle([c-55*u, c-25*u, c+55*u, c+45*u], 10*u, fill=fg); d.rounded_rectangle([c-22*u, c-45*u, c+22*u, c-20*u], 8*u, outline=fg, width=int(9*u)); d.rectangle([c-55*u, c+2*u, c+55*u, c+8*u], fill=col)
    elif kind == "cup":
        d.polygon([(c-45*u, c-30*u), (c+35*u, c-30*u), (c+25*u, c+40*u), (c-35*u, c+40*u)], fill=fg); d.ellipse([c+18*u, c-20*u, c+58*u, c+20*u], outline=fg, width=int(10*u))
        for dx in (-25, -5, 15): d.line([(c+dx*u, c-40*u), (c+(dx+8)*u, c-55*u), (c+dx*u, c-70*u)], fill=fg, width=int(6*u))
    elif kind == "chat":
        d.rounded_rectangle([c-55*u, c-45*u, c+55*u, c+25*u], 22*u, fill=fg); d.polygon([(c-25*u, c+20*u), (c-35*u, c+55*u), (c+5*u, c+22*u)], fill=fg)
        for dx in (-28, 0, 28): d.ellipse([c+(dx-8)*u, c-18*u, c+(dx+8)*u, c-2*u], fill=col)
    return im.resize((2*r, 2*r), Image.LANCZOS)

# scene definitions: card text, timed extras [(rel_frac, kind, payload, (x,y))]
SC = [
    ("КАФЕДА ТУҒИЛГАН?", [(0.35, "chip", "суғурта", (300, 1110)), (0.6, "chip", "биржа", (780, 1110))]),
    ("5 ФАКТ", [(0.45, "chip", "1 · 2 · 3 · 4 · 5", (540, 1170))]),
    ("XVI аср · Истанбул", [(0.3, "chip", "Ҳалаб + Дамашқ", (540, 1180)), (0.68, "chip", "илк қаҳвахоналар", (540, 1180))]),
    ("1 пенс = университет", [(0.3, "chip", "қаҳва", (250, 1160)), (0.5, "chip", "газета", (540, 1160)), (0.7, "chip", "баҳс", (830, 1160))]),
    ("1688 · суғурта", [(0.3, "chip", "кема эгалари", (540, 1180)), (0.65, "chip", "бугун: суғурта бозори", (540, 1180))]),
    ("1698 · биржа", [(0.3, "chip", "нархлар рўйхати", (540, 1180)), (0.66, "chip", "бугун: фонд биржаси", (540, 1180))]),
    ("УЧИНЧИ ЖОЙ", [(0.12, "icon", "house", (230, 850)), (0.42, "icon", "work", (540, 850)), (0.7, "icon", "cup", (850, 850)),
                    (0.12, "lbl", "уй", (230, 1020)), (0.42, "lbl", "иш", (540, 1020)), (0.7, "lbl", "кафе", (850, 1020))]),
    ("Чойхонадан кафегача", [(0.35, "chip", "суҳбат · янгилик · маслаҳат", (540, 1180)), (0.68, "chip", "катта ғоя шу ерда", (540, 1180))]),
    ("Қайси фикр ёқди?", [(0.2, "icon", "chat", (250, 1110)), (0.45, "btn", "ОБУНА БЎЛИНГ", (630, 1110))]),
]

# timing
scenes = T["scenes"]   # list of {start,end,groups:[{start,end,words:[{w,s,e}]}]}
DUR = T["duration"]; NF = int(round(DUR*FPS))
bgs = [build_bg(i) for i in range(len(SC))]
cards = [card(c) for c, _ in SC]
extras = []
for i, (_, ex) in enumerate(SC):
    L = []
    for frac, kind, pay, pos in ex:
        if kind == "chip": im = chip(pay)
        elif kind == "icon": im = icon(pay)
        elif kind == "lbl": im = chip(pay, 46, CREAM, DARK)
        else: im = chip(pay, 60, (220, 40, 40), WHITE)
        L.append((frac, im, pos))
    extras.append(L)

SUBF = F(88); SUBLH = 108
subcache = {}
def subimg(words, act):
    key = (tuple(words), act)
    if key in subcache: return subcache[key]
    sp0 = SUBF.getlength(" "); rows = [[]]; cw = 0
    for k, wd in enumerate(words):
        wl = SUBF.getlength(wd)
        if rows[-1] and cw + sp0 + wl > 940: rows.append([]); cw = 0
        cw = cw + (sp0 if rows[-1] else 0) + wl; rows[-1].append(k)
    im = rgba(W, SUBLH*len(rows)+40); d = ImageDraw.Draw(im); sp = SUBF.getlength(" ")
    for r, ids in enumerate(rows):
        tw = sum(SUBF.getlength(words[k]) for k in ids) + sp*(len(ids)-1); x = (W-tw)/2; y = 20+r*SUBLH
        for k in ids:
            d.text((x, y), words[k], font=SUBF, fill=YEL if k == act else WHITE, stroke_width=9, stroke_fill=BLACK)
            x += SUBF.getlength(words[k]) + sp
    subcache[key] = im; return im

def fade(im, a):
    if a >= 0.999: return im
    q = round(a*10)/10.0
    k = (id(im), q)
    if k not in fadecache:
        c = im.copy(); al = c.getchannel("A").point(lambda v: int(v*q)); c.putalpha(al); fadecache[k] = c
    return fadecache[k]
fadecache = {}
def ease(x): x = max(0.0, min(1.0, x)); return x*x*(3-2*x)

def view(i, t):
    sc = scenes[i]; u = (t-sc["start"])/max(0.1, sc["end"]-sc["start"])
    z = 1.0 + 0.06*ease(u) if i % 2 == 0 else 1.06 - 0.06*ease(u)
    cw, ch = W/z, H/z; cx, cy = BW/2, BH/2
    return bgs[i].crop((int(cx-cw/2), int(cy-ch/2), int(cx+cw/2), int(cy+ch/2))).resize((W, H), Image.BILINEAR)

def frame(fi):
    t = fi/FPS
    i = max(k for k in range(len(scenes)) if scenes[k]["start"] <= t + 1e-6) if t >= scenes[0]["start"] else 0
    sc = scenes[i]
    fr = view(i, t)
    if i > 0 and t - sc["start"] < 0.3:   # crossfade from previous scene
        fr = Image.blend(view(i-1, t), fr, ease((t-sc["start"])/0.3))
    fr = fr.convert("RGBA")
    dur = sc["end"]-sc["start"]; rt = t-sc["start"]
    a = 1.0 if i == 0 else ease((rt-0.15)/0.35)
    if a > 0:
        c = cards[i]; yoff = int((1-a)*30)
        fr.alpha_composite(fade(c, a), ((W-c.width)//2, 280+yoff))
    # extras: chips that share a position replace each other
    shown = {}
    for frac, im, pos in extras[i]:
        if rt >= frac*dur: shown[pos] = (frac, im)
    for pos, (frac, im) in shown.items():
        a = ease((rt-frac*dur)/0.3)
        fr.alpha_composite(fade(im, a), (int(pos[0]-im.width/2), int(pos[1]-im.height/2 + (1-a)*20)))
    # subtitles
    for g in sc["groups"]:
        if g["start"] <= t < g["end"]:
            act = 0
            for k, w in enumerate(g["words"]):
                if w["s"] <= t: act = k
            s = subimg([w["w"] for w in g["words"]], act)
            fr.alpha_composite(s, (0, 1350 - s.height//2))
            break
    return fr.convert("RGB")

if FRAMES_AT:
    for spec in FRAMES_AT.split(","):
        name, ts = spec.split("=")
        frame(min(NF-1, int(float(ts)*FPS))).save(name)
    sys.exit(0)

cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
       "-i", AUDIO, "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
       "-c:a", "aac", "-b:a", "160k", "-af", "apad", "-t", f"{DUR:.3f}", "-movflags", "+faststart", OUT]
p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
for fi in range(NF): p.stdin.write(frame(fi).tobytes())
p.stdin.close(); p.wait(); print("done", NF, "frames", p.returncode)
