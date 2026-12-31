"""Rend les papillons noirs en 3D, en WebP animés transparents (dossier outils/sources/).

    pip install pillow numpy
    python outils/papillons.py
"""
from concurrent.futures import ProcessPoolExecutor
from math import cos, pi, sin
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter

SRC = Path(__file__).parent / "sources"
E = 7  # pixels de texture par unité
ORIGINE = (10, 130)  # attache des ailes dans la texture, en unités
TAILLE = (120, 250)
IMAGES = 18


def courbe(depart, *segments):
    """Points d'une suite de courbes de Bézier cubiques."""
    pts, p0 = [], np.array(depart, float)
    for a, b, c in segments:
        a, b, c = (np.array(p, float) for p in (a, b, c))
        for t in np.linspace(0, 1, 24):
            pts.append((1 - t) ** 3 * p0 + 3 * (1 - t) ** 2 * t * a + 3 * (1 - t) * t ** 2 * b + t ** 3 * c)
        p0 = c
    return [((x + ORIGINE[0]) * E, (y + ORIGINE[1]) * E) for x, y in pts]


AVANT = courbe((0, -6), ((14, -44), (44, -98), (84, -119)), ((92, -123), (98, -118), (96, -108)),
               ((92, -84), (82, -58), (74, -28)), ((72, -18), (62, -12), (50, -9)), ((32, -5), (14, 0), (0, 5)))
ARRIERE = courbe((0, -4), ((22, -16), (54, -18), (68, -4)), ((76, 6), (72, 16), (67, 22)), ((69, 32), (64, 40), (58, 43)),
                 ((58, 52), (53, 58), (48, 60)), ((50, 74), (58, 88), (60, 98)), ((60, 106), (51, 106), (48, 98)),
                 ((44, 86), (41, 74), (37, 66)), ((26, 66), (14, 50), (8, 32)), ((4, 20), (1, 10), (0, 4)))
NERVURES_AVANT = [((20, -36), (52, -84), (90, -112)), ((22, -34), (56, -70), (93, -94)), ((24, -30), (60, -56), (87, -74)),
                  ((24, -24), (56, -40), (81, -54)), ((22, -16), (52, -26), (76, -36)), ((20, -8), (44, -14), (66, -16))]
NERVURES_ARRIERE = [((20, -8), (46, -10), (70, 2)), ((22, -2), (46, 4), (67, 22)), ((22, 6), (42, 20), (58, 42)),
                    ((18, 12), (36, 34), (48, 58)), ((12, 14), (26, 38), (38, 64)), ((6, 14), (14, 34), (22, 56))]


def texture(contour, nervures, portee):
    w, h = TAILLE[0] * E, TAILLE[1] * E
    masque = Image.new("L", (w, h))
    ImageDraw.Draw(masque).polygon(contour, fill=255)
    y, x = np.mgrid[0:h, 0:w]
    dx, dy = x / E - ORIGINE[0], y / E - ORIGINE[1]
    r = np.hypot(dx, dy) / portee
    # Gris soyeux près du corps, noir vers le bord, avec de fines stries qui suivent les nervures.
    gris = np.interp(r, [0, .16, .45, .72, 1], [30, 120, 172, 74, 8])
    a = np.arctan2(dy, dx + 12)
    gris = gris * (.86 + .1 * np.sin(a * 190) + .08 * np.sin(a * 83 + 1))
    bord = np.asarray(masque.filter(ImageFilter.GaussianBlur(4.5 * E)), float) / 255
    gris *= np.clip((bord - .5) * 2.4, 0, 1)
    t = Image.fromarray(np.clip(gris, 4, 255).astype("uint8"))
    d = ImageDraw.Draw(t)
    for n in nervures:
        d.line(courbe((0, 0), n), fill=6, width=round(1.3 * E), joint="curve")
    t = Image.merge("RGB", (t, t, t)).convert("RGBA")
    t.putalpha(masque)
    return t


AILES = [(texture(ARRIERE, NERVURES_ARRIERE, 80), 0.0), (texture(AVANT, NERVURES_AVANT, 128), .35)]


def rotation(lacet, tangage, roulis):
    a, b, c = (np.radians(v) for v in (lacet, tangage, roulis))
    ry = np.array([[cos(a), 0, sin(a)], [0, 1, 0], [-sin(a), 0, cos(a)]])
    rx = np.array([[1, 0, 0], [0, cos(b), -sin(b)], [0, sin(b), cos(b)]])
    rz = np.array([[cos(c), -sin(c), 0], [sin(c), cos(c), 0], [0, 0, 1]])
    return rz @ rx @ ry


def projeter(p, cote):
    k = cote / 345 * 520 / (520 + p[2])
    return cote / 2 + p[0] * k, cote * .56 + p[1] * k


def coller(toile, t, monde, cote):
    coins = [(0, 0), (TAILLE[0], 0), TAILLE, (0, TAILLE[1])]
    lignes, cible = [], []
    for (u, v) in coins:
        x, y = projeter(monde @ np.array([u - ORIGINE[0], v - ORIGINE[1], 0]), cote)
        U, V = u * E, v * E
        lignes += [[x, y, 1, 0, 0, 0, -U * x, -U * y], [0, 0, 0, x, y, 1, -V * x, -V * y]]
        cible += [U, V]
    try:
        coef = np.linalg.solve(np.array(lignes), np.array(cible))
    except np.linalg.LinAlgError:
        return  # aile vue exactement par la tranche
    toile.alpha_composite(t.transform((cote, cote), Image.PERSPECTIVE, coef, Image.BICUBIC))


def rendre(nom, cote, pose, haut, bas, duree):
    grand, vue, frames = cote * 2, rotation(*pose), []
    for i in range(IMAGES):
        phase = 2 * pi * i / IMAGES
        toile, faces = Image.new("RGBA", (grand, grand)), []
        for t, retard in AILES:
            # Descente rapide, remontée plus lente.
            s = (1 + cos(phase - retard + .45 * sin(phase - retard))) / 2
            angle = np.radians(bas + (haut - bas) * s)
            for cote_aile in (1, -1):
                plan = np.array([[cote_aile * cos(angle), 0, 0], [0, 1, 0], [-sin(angle), 0, 1]])
                monde = vue @ plan
                faces.append(((monde @ np.array([45, 0, 0]))[2], t, monde))
        faces.sort(key=lambda f: -f[0])
        for _, t, monde in faces:
            coller(toile, t, monde, grand)
        d = ImageDraw.Draw(toile)
        for y, r in [(v, 4.6 - abs(v) * .1) for v in range(-14, 36)] + [(-18, 4)]:
            x, y = projeter(vue @ np.array([0, y, -2]), grand)
            r *= grand / 300
            d.ellipse((x - r, y - r, x + r, y + r), fill=(12, 12, 13, 255))
        for c in (-1, 1):
            d.line([projeter(vue @ np.array([c * 13 * v ** 1.6, -18 - 28 * v, -4 * v]), grand) for v in np.linspace(0, 1, 12)],
                   fill=(12, 12, 13, 255), width=max(2, grand // 260))
        toile = toile.resize((cote, cote), Image.LANCZOS)
        a = toile.getchannel("A")
        serre, large = (a.filter(ImageFilter.GaussianBlur(cote * v)) for v in (.012, .04))
        halo = ImageChops.lighter(serre.point(lambda v: min(235, v * 2)), large.point(lambda v: min(150, int(v * 1.1))))
        fond = Image.new("RGBA", (cote, cote), "white")
        fond.putalpha(halo)
        fond.alpha_composite(toile)
        frames.append(fond)
    frames[2].save(SRC / f"{nom}.webp", quality=80, method=6)
    frames[0].save(SRC / f"{nom}-anime.webp", save_all=True, append_images=frames[1:], duration=duree, loop=0, quality=60, method=2)
    print(f"{nom:14}{(SRC / f'{nom}-anime.webp').stat().st_size / 1024:5.0f} Ko")


if __name__ == "__main__":
    # nom, taille, (lacet, tangage, roulis), ailes en haut, ailes en bas, ms par image
    with ProcessPoolExecutor() as pool:
        travaux = [pool.submit(rendre, *a) for a in (
            ("papillon-pose", 280, (34, 38, 24), 74, 12, 95),
            ("papillon-vol", 170, (-30, 44, -20), 72, -28, 38),
            ("papillon-loin", 120, (22, 30, 12), 70, -30, 46))]
        for t in travaux:
            t.result()
