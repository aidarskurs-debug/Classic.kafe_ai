#!/usr/bin/env python3
"""reel.py — vertical Reels/Shorts renderer (1080x1920, 30 fps) driven by a scene spec.

Commands:
  reel.py timings SPEC TIMES DURATION OUT_JSON
      TIMES: either a .txt of "start end" pairs, one pair per script word in order
             (tags like [excited] and lone dashes excluded), or a .json list of
             {"text","start","end"} transcript words (aligned automatically).
  reel.py render SPEC TIMINGS_JSON FONT AUDIO OUT_MP4 [frame specs name=sec,...]
      AUDIO may be "none" to render a silent video track.
Spec (JSON): {"scenes":[{"text":..., "bg":{"top":[r,g,b],"bot":[r,g,b],"dots":[r,g,b]|null,
  "glow":[[x,y,r,[r,g,b],alpha],...]}, "items":[["kazan",x,y,w], ...], "card":"...",
  "extras":[[frac,"chip"|"icon"|"lbl"|"btn",payload,[x,y]], ...]}, ...]}
Safe zone for text: y 250..1570, x 60..1020. Cards sit at y=280, subtitles centred at y=1350.
"""
import sys, json, math, re, subprocess, difflib
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H, FPS = 1080, 1920, 30
OX, OY = 54, 96
BW, BH = W + 2*OX, H + 2*OY
SS = 2
YEL = (255, 212, 0); WHITE = (255, 255, 255); BLACK = (0, 0, 0)
CREAM = (243, 227, 199); DARK = (43, 26, 18); CARAMEL = (200, 137, 77); ESP = (74, 44, 29)
FONT = None
def F(sz): return ImageFont.truetype(FONT, sz)
def tup(v): return tuple(tup(x) for x in v) if isinstance(v, list) and v and isinstance(v[0], list) else (tuple(v) if isinstance(v, list) else v)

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
    # ---- extra primitives for spec-driven scenes ----
    def kazan(s, cx, cy, w, col=(45, 40, 38), rim=(90, 85, 80), food=None):
        h = w*0.55
        s.ell(cx-w*0.62, cy-h*0.08, cx-w*0.40, cy+h*0.12, outline=rim, width=int(w*0.04))
        s.ell(cx+w*0.40, cy-h*0.08, cx+w*0.62, cy+h*0.12, outline=rim, width=int(w*0.04))
        s.pie(cx-w/2, cy-h, cx+w/2, cy+h, 0, 180, fill=col)
        s.ell(cx-w/2, cy-h*0.16, cx+w/2, cy+h*0.16, fill=rim)
        s.ell(cx-w*0.46, cy-h*0.12, cx+w*0.46, cy+h*0.12, fill=food or (215, 150, 60))
        if food is None:
            for k in range(14):
                x = cx + (k % 7 - 3)*w*0.11 + (k//7)*w*0.05; y = cy - h*0.02 + (k//7)*h*0.06
                s.ell(x-w*0.025, y-h*0.02, x+w*0.025, y+h*0.02, fill=(230, 110, 40))
    def plov_plate(s, cx, cy, w):
        s.ell(cx-w/2, cy-w*0.16, cx+w/2, cy+w*0.16, fill=(240, 240, 235))
        s.ell(cx-w*0.42, cy-w*0.12, cx+w*0.42, cy+w*0.1, fill=(30, 90, 170))
        s.pie(cx-w*0.36, cy-w*0.32, cx+w*0.36, cy+w*0.12, 180, 360, fill=(225, 170, 80))
        for k in range(12):
            x = cx + (k % 6 - 2.5)*w*0.1; y = cy - w*0.12 + (k//6)*w*0.07
            s.ell(x-w*0.02, y-w*0.015, x+w*0.02, y+w*0.015, fill=(235, 110, 40))
        s.ell(cx-w*0.12, cy-w*0.3, cx+w*0.12, cy-w*0.18, fill=(150, 80, 50))
    def house(s, cx, cy, w, col=CREAM, roof=(166, 74, 46), door=(120, 70, 40)):
        s.poly([(cx-w*0.6, cy-w*0.2), (cx, cy-w*0.65), (cx+w*0.6, cy-w*0.2)], fill=roof)
        s.rect(cx-w*0.48, cy-w*0.22, cx+w*0.48, cy+w*0.45, fill=col)
        s.rect(cx-w*0.12, cy+w*0.05, cx+w*0.12, cy+w*0.45, r=6, fill=door)
        s.rect(cx-w*0.38, cy-w*0.1, cx-w*0.2, cy+w*0.08, fill=(120, 170, 190)); s.rect(cx+w*0.2, cy-w*0.1, cx+w*0.38, cy+w*0.08, fill=(120, 170, 190))
    def columns(s, cx, cy, w, col=(225, 210, 180)):
        s.rect(cx-w/2, cy-w*0.62, cx+w/2, cy-w*0.52, fill=col); s.poly([(cx-w*0.55, cy-w*0.62), (cx, cy-w*0.85), (cx+w*0.55, cy-w*0.62)], fill=col)
        for k in range(5):
            x = cx - w*0.4 + k*w*0.2; s.rect(x-w*0.05, cy-w*0.52, x+w*0.05, cy+w*0.3, fill=col)
        s.rect(cx-w*0.55, cy+w*0.3, cx+w*0.55, cy+w*0.4, fill=col)
    def layers(s, cx, cy, w, cols=((240, 230, 200), (230, 110, 40), (140, 70, 45)), labels=None, sz=44):
        h = w*0.18
        for k, c in enumerate(cols):
            y = cy - k*h*1.15
            s.rect(cx-w/2, y-h/2, cx+w/2, y+h/2, r=int(h/3), fill=c)
            if labels: s.text(cx, y, labels[k], sz, DARK if k != 1 else WHITE)
    def bars(s, x0, yb, vals, labels, w=120, gap=60, col=CARAMEL, unit=1.0, sz=40, fg=CREAM):
        for k, (v, l) in enumerate(zip(vals, labels)):
            x = x0 + k*(w+gap); s.rect(x, yb - v*unit, x+w, yb, r=12, fill=col); s.text(x+w/2, yb+40, l, sz, fg)
    def menu_card(s, cx, cy, w, title="МЕНЮ", rows=6):
        s.rect(cx-w/2, cy-w*0.7, cx+w/2, cy+w*0.7, r=18, fill=(245, 236, 215)); s.text(cx, cy-w*0.55, title, 52, DARK)
        for k in range(rows):
            y = cy - w*0.35 + k*w*0.17; s.rect(cx-w*0.38, y, cx+w*0.1, y+14, r=5, fill=(170, 150, 120)); s.rect(cx+w*0.22, y, cx+w*0.38, y+14, r=5, fill=(200, 120, 70))
    def manti(s, cx, cy, w, col=(246, 238, 220), edge=(214, 196, 165)):
        h = w*0.62
        s.ell(cx-w/2, cy-h*0.35, cx+w/2, cy+h*0.5, fill=edge)
        s.ell(cx-w*0.47, cy-h*0.42, cx+w*0.47, cy+h*0.44, fill=col)
        s.poly([(cx-w*0.16, cy-h*0.3), (cx, cy-h*0.62), (cx+w*0.16, cy-h*0.3)], fill=col)
        for k in (-2, -1, 0, 1, 2):
            s.line([(cx+k*w*0.07, cy-h*0.42), (cx+k*w*0.12, cy-h*0.05)], edge, max(2, int(w*0.025)))
    def kaskan(s, cx, cy, w, tiers=3, col=(200, 205, 210), dark=(120, 125, 130)):
        th = w*0.26
        s.rect(cx-w*0.55, cy+th*0.2, cx+w*0.55, cy+th*1.3, r=14, fill=(70, 72, 76))
        for k in range(tiers):
            y = cy - k*th
            s.rect(cx-w/2, y-th*0.8, cx+w/2, y, r=10, fill=col)
            s.rect(cx-w/2, y-th*0.8, cx+w/2, y-th*0.68, fill=dark)
            for j in range(6):
                x = cx - w*0.38 + j*w*0.152; s.ell(x-w*0.025, y-th*0.45, x+w*0.025, y-th*0.3, fill=dark)
        yt = cy - tiers*th
        s.pie(cx-w*0.52, yt-th*0.5, cx+w*0.52, yt+th*0.5, 180, 360, fill=col)
        s.ell(cx-w*0.06, yt-th*0.66, cx+w*0.06, yt-th*0.42, fill=dark)
    def plate(s, cx, cy, w, col=(240, 240, 235), rim=(30, 90, 170)):
        s.ell(cx-w/2, cy-w*0.2, cx+w/2, cy+w*0.2, fill=col)
        s.ell(cx-w*0.42, cy-w*0.15, cx+w*0.42, cy+w*0.15, outline=rim, width=int(w*0.02))
    def onion(s, cx, cy, r, col=(235, 225, 245)):
        s.ell(cx-r, cy-r*0.6, cx+r, cy+r*0.6, outline=col, width=max(3, int(r*0.18)))
    def route(s, pts, col, w=10):
        for a, b in zip(pts, pts[1:]):
            n = 8
            for k in range(0, n, 2):
                p0 = (a[0]+(b[0]-a[0])*k/n, a[1]+(b[1]-a[1])*k/n); p1 = (a[0]+(b[0]-a[0])*(k+1)/n, a[1]+(b[1]-a[1])*(k+1)/n)
                s.line([p0, p1], col, w)
        for x, y in pts: s.ell(x-22, y-22, x+22, y+22, fill=YEL)
    def bg_rect(s, x0, y0, x1, y1, col): s.rect(x0, y0, x1, y1, fill=col)
    def bg_text(s, x, y, txt, sz, col): s.text(x, y, txt, sz, col)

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

SUBF = None; SUBLH = 108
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


def build_bg(sc):
    b = sc.get("bg", {})
    a = Art(tup(b.get("top", [30, 18, 12])), tup(b.get("bot", [70, 40, 25])))
    if b.get("dots"): a.dots(tup(b["dots"]))
    for g in b.get("glow", []): a.glow(g[0], g[1], g[2], tup(g[3]), g[4] if len(g) > 4 else 90)
    for it in sc.get("items", []):
        name, args = it[0], [tup(x) for x in it[1:]]
        kw = {}
        if args and isinstance(args[-1], dict): kw = args.pop()
        getattr(a, name)(*args, **{k: tup(v) for k, v in kw.items()})
    return a.im.resize((BW, BH), Image.LANCZOS)

def tokens(text):
    out = []
    for t in re.sub(r"\[[^\]]*\]", " ", text).split():
        if not re.search(r"\w", t) and out: out[-1] += " " + t
        else: out.append(t)
    return out
TR = dict(zip("абвгдеёжзийклмнопрстуфхцчшщъыьэюяўқғҳ", ["a","b","v","g","d","e","yo","j","z","i","y","k","l","m","n","o","p","r","s","t","u","f","x","ts","ch","sh","sh","","i","","e","yu","ya","o","q","g","h"]))
def norm(w):
    w = w.lower().replace("ʻ", "").replace("'", "").replace("’", "")
    return re.sub(r"[^a-z0-9]", "", "".join(TR.get(c, c) for c in w))

def make_timings(spec, src, dur, outp):
    words = []; sid = []
    for i, s in enumerate(spec["scenes"]):
        for t in tokens(s["text"]): words.append(t); sid.append(i)
    N = len(words)
    if src.endswith(".txt"):
        v = [float(x) for x in open(src).read().split()]; assert len(v) == 2*N, (len(v)//2, N)
        tim = [[v[2*k], v[2*k+1]] for k in range(N)]
    else:
        tw = [w for w in json.load(open(src)) if re.search(r"\w", w["text"]) and not w["text"].startswith("[")]
        A = [norm(w) for w in words]; B = [norm(w["text"]) for w in tw]; tim = [None]*N
        for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, A, B, autojunk=False).get_opcodes():
            if tag == "equal":
                for k in range(i2-i1): tim[i1+k] = [tw[j1+k]["start"], tw[j1+k]["end"]]
            elif tag == "replace":
                s0, e0 = tw[j1]["start"], tw[j2-1]["end"]; L = [len(A[k])+1 for k in range(i1, i2)]; T0 = s0
                for k, l in zip(range(i1, i2), L): d = (e0-s0)*l/sum(L); tim[k] = [T0, T0+d]; T0 += d
        miss = 0
        for k in range(N):
            if tim[k] is None:
                miss += 1
                p = next((tim[j][1] for j in range(k-1, -1, -1) if tim[j]), 0.0)
                n = next((tim[j][0] for j in range(k+1, N) if tim[j]), dur)
                tim[k] = [p, max(p+0.05, (p+n)/2)]
        print("aligned", N, "script words;", miss, "interpolated")
    scenes = []
    for i in range(len(spec["scenes"])):
        idx = [k for k in range(N) if sid[k] == i]; groups, cur = [], []
        for k in idx:
            cur.append(k)
            brk = re.search(r"[.!?:;…,—]$", words[k]) or words[k].endswith("»")
            if len(cur) >= 3 or (brk and len(cur) >= 2): groups.append(cur); cur = []
        if cur:
            if len(cur) == 1 and groups and len(groups[-1]) < 4: groups[-1] += cur
            else: groups.append(cur)
        scenes.append({"groups": [{"words": [{"w": words[k], "s": round(tim[k][0], 3), "e": round(tim[k][1], 3)} for k in g]} for g in groups]})
    for i, sc in enumerate(scenes):
        sc["start"] = 0.0 if i == 0 else round(sc["groups"][0]["words"][0]["s"] - 0.12, 3)
    for i, sc in enumerate(scenes):
        last = i+1 == len(scenes); sc["end"] = round(dur, 3) if last else scenes[i+1]["start"]; gs = sc["groups"]
        for j, g in enumerate(gs):
            g["start"] = round(g["words"][0]["s"] - 0.05, 3) if j else sc["start"]
            g["end"] = round(gs[j+1]["words"][0]["s"] - 0.05, 3) if j+1 < len(gs) else (round(dur, 3) if last else min(round(g["words"][-1]["e"] + 0.35, 3), sc["end"]))
    json.dump({"duration": round(dur, 3), "scenes": scenes}, open(outp, "w"), ensure_ascii=False, indent=0)
    for i, sc in enumerate(scenes): print(i+1, sc["start"], sc["end"], [len(g["words"]) for g in sc["groups"]])

def render(spec, T, audio, out, frames_at=None):
    global scenes, bgs, cards, extras
    SC = spec["scenes"]; scenes = T["scenes"]; DUR = T["duration"]; NF = int(round(DUR*FPS))
    bgs = [build_bg(sc) for sc in SC]; cards = [card(sc["card"]) for sc in SC]; extras = []
    for sc in SC:
        L = []
        for frac, kind, pay, pos in sc.get("extras", []):
            im = chip(pay) if kind == "chip" else icon(pay) if kind == "icon" else chip(pay, 46, CREAM, DARK) if kind == "lbl" else chip(pay, 60, (220, 40, 40), WHITE)
            L.append((frac, im, tuple(pos)))
        extras.append(L)
    if frames_at:
        for spec_ in frames_at.split(","):
            name, ts = spec_.split("="); frame(min(NF-1, int(float(ts)*FPS))).save(name)
        return
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-"]
    if audio != "none": cmd += ["-i", audio, "-map", "0:v", "-map", "1:a", "-c:a", "aac", "-b:a", "160k", "-af", "apad"]
    cmd += ["-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", "-t", f"{DUR:.3f}", "-movflags", "+faststart", out]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for fi in range(NF): p.stdin.write(frame(fi).tobytes())
    p.stdin.close(); p.wait(); print("done", NF, "frames", p.returncode)

if __name__ == "__main__":
    cmd = sys.argv[1]; spec = json.load(open(sys.argv[2]))
    if cmd == "timings": make_timings(spec, sys.argv[3], float(sys.argv[4]), sys.argv[5])
    else:
        FONT = sys.argv[4]; T = json.load(open(sys.argv[3]))
        SUBF = F(88)
        render(spec, T, sys.argv[5], sys.argv[6], sys.argv[7] if len(sys.argv) > 7 else None)
