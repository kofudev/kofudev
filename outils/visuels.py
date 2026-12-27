"""Fabrique les images SVG du README (dossier assets/).

    pip install fonttools brotli uharfbuzz
    python outils/visuels.py

GitHub n'exécute aucun script et ne charge aucune ressource externe dans un SVG :
les photos sont donc intégrées, et les textes convertis en tracés (police Archivo).
"""
import base64
import io
import random
import re
from pathlib import Path

import uharfbuzz as hb
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

ICI = Path(__file__).parent
SRC = ICI / "sources"
SORTIE = ICI.parent / "assets"


class Police:
    def __init__(self, fichier, graisse, largeur):
        f = instantiateVariableFont(TTFont(SRC / fichier), {"wght": graisse, "wdth": largeur})
        f.flavor = None
        tampon = io.BytesIO()
        f.save(tampon)
        self.glyphes, self.noms = f.getGlyphSet(), f.getGlyphOrder()
        self.em = f["head"].unitsPerEm
        self.cmap = f.getBestCmap()
        self.hb = hb.Font(hb.Face(tampon.getvalue()))

    def tracer(self, texte, x, y, taille, couleur="#fff", ancre="debut", extra=""):
        manque = [c for c in texte if ord(c) not in self.cmap]
        if manque:
            raise ValueError(f"glyphes absents de la police : {manque}")
        b = hb.Buffer()
        b.add_str(texte)
        b.guess_segment_properties()
        hb.shape(self.hb, b)
        k = taille / self.em
        largeur = sum(p.x_advance for p in b.glyph_positions) * k
        if ancre == "milieu":
            x -= largeur / 2
        plume = SVGPathPen(self.glyphes, ntos=lambda v: f"{v:.1f}".rstrip("0").rstrip("."))
        for info, pos in zip(b.glyph_infos, b.glyph_positions):
            t = TransformPen(plume, (k, 0, 0, -k, x + pos.x_offset * k, y))
            self.glyphes[self.noms[info.codepoint]].draw(t)
            x += pos.x_advance * k
        return f'<path fill="{couleur}" {extra} d="{plume.getCommands()}"/>'


TITRE = Police("archivo-latin-wdth-italic.woff2", 850, 125)
TEXTE = Police("archivo-latin-wdth-normal.woff2", 560, 100)


def image(nom):
    return "data:image/webp;base64," + base64.b64encode((SRC / nom).read_bytes()).decode()


def fleche(x, y, couleur="#fff", t=20):
    return (f'<path d="M{x} {y}l{t}-{t}M{x + t * .2} {y - t}h{t * .8}v{t * .8}" fill="none" '
            f'stroke="{couleur}" stroke-width="{t * .17:.1f}"/>')


def svg(nom, w, h, titre, corps, style="", rayon=22, defs=""):
    # Les petites images s'empilent sur mobile : marge transparente dessous pour les séparer.
    bas = 6 if w <= 600 else 0
    # L'image reste complète et lisible sans animation.
    if style:
        style = f"<style>@media (prefers-reduced-motion:no-preference){{{style}}}</style>"
    (SORTIE / nom).write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h + bas}" width="{w}" height="{h + bas}" role="img">'
        f"<title>{titre}</title>{style}"
        f'<defs><clipPath id="cadre"><rect width="{w}" height="{h}" rx="{rayon}"/></clipPath>{defs}</defs>'
        f'<g clip-path="url(#cadre)">{corps}</g></svg>\n', encoding="utf-8", newline="\n")
    print(f"{nom:20} {(SORTIE / nom).stat().st_size / 1024:6.0f} Ko")


def voile(couleur, debut=.35):
    return (f'<linearGradient id="voile" x2="0" y2="1"><stop offset="{debut}" stop-color="{couleur}" stop-opacity="0"/>'
            f'<stop offset=".8" stop-color="{couleur}" stop-opacity=".88"/>'
            f'<stop offset="1" stop-color="{couleur}" stop-opacity=".96"/></linearGradient>')


# --- Bannière : la neige tombe, le café fume, l'écran respire -----------------
def banniere():
    w, h = 1700, 568
    alea = random.Random(47)

    def flocons(n, rmin, rmax, opacite):
        pts = [(alea.randrange(w), alea.randrange(h), alea.uniform(rmin, rmax)) for _ in range(n)]
        return "".join(f'<circle cx="{x}" cy="{y + d}" r="{r:.1f}"/>' for d in (0, -h) for x, y, r in pts), opacite

    couches = ""
    for i, (c, o) in enumerate([flocons(46, 1.2, 2.4, .55), flocons(26, 2.6, 4.4, .8)]):
        couches += f'<g class="n{i}" fill="#fff" opacity="{o}">{c}</g>'
    vapeur = "".join(
        f'<path class="v v{i}" d="M{x} 462c-9-12 9-20 0-32s8-20 0-34" fill="none" stroke="#fff" '
        f'stroke-width="5" stroke-linecap="round" opacity=".35"/>' for i, x in enumerate((988, 1008)))
    svg("banniere.svg", w, h, "Kofu", f'<image href="{image("banniere.webp")}" width="{w}" height="{h}"/>'
        f'<ellipse class="k" cx="1158" cy="439" rx="80" ry="62" fill="url(#lueur)" opacity=".35"/>{vapeur}{couches}',
        style=f"@keyframes n{{to{{transform:translateY({h}px)}}}}.n0{{animation:n 26s linear infinite}}"
              ".n1{animation:n 15s linear infinite}"
              "@keyframes k{50%{opacity:.85}}.k{animation:k 5s ease-in-out infinite}"
              "@keyframes v{0%{opacity:0;transform:translateY(10px)}40%{opacity:.5}100%{opacity:0;transform:translateY(-16px)}}"
              ".v{animation:v 4s ease-in-out infinite}.v1{animation-delay:-2s}",
        rayon=34,
        defs='<radialGradient id="lueur"><stop stop-color="#06DFFF" stop-opacity=".8"/>'
             '<stop offset="1" stop-color="#06DFFF" stop-opacity="0"/></radialGradient>')


# --- Varelia RP : le V du serveur s'allume ------------------------------------
def varelia():
    svg("varelia-rp.svg", 1000, 460, "Varelia RP",
        f'<image href="{image("varelia-rp.webp")}" x="180" y="-32" width="960" height="540"/>'
        '<rect width="1000" height="460" fill="url(#cote)"/>'
        '<ellipse class="v" cx="668" cy="190" rx="250" ry="200" fill="url(#lueur)" opacity=".4"/>'
        + TITRE.tracer("Varelia", 48, 214, 84) + TITRE.tracer("RP", 48, 296, 84, "#06DFFF")
        + TEXTE.tracer("Mon serveur roleplay sur Nova-Life.", 50, 350, 25)
        + TEXTE.tracer("Jusqu’à 47 joueurs en même temps.", 50, 384, 25, "#B9C9F5")
        + fleche(932, 64, t=24),
        style="@keyframes v{50%{opacity:1}}.v{animation:v 6s ease-in-out infinite}",
        defs='<linearGradient id="cote"><stop offset=".18" stop-color="#02071C"/>'
             '<stop offset=".62" stop-color="#02071C" stop-opacity="0"/></linearGradient>'
             '<radialGradient id="lueur"><stop stop-color="#1D5CFF" stop-opacity=".6"/>'
             '<stop offset="1" stop-color="#1D5CFF" stop-opacity="0"/></radialGradient>')


# --- Cartes de projet ---------------------------------------------------------
def legende(titre, texte, encre="#fff", doux="#E3E6EE"):
    return TITRE.tracer(titre, 32, 332, 45, encre) + TEXTE.tracer(texte, 33, 369, 25, doux) + fleche(546, 52, encre)


def carte_photo(nom, source, titre, texte, fond, plus="", style="", classe=""):
    svg(nom, 600, 400, titre,
        f'<rect width="600" height="400" fill="{fond}"/>'
        f'<image class="{classe}" href="{image(source)}" width="600" height="400"/>{plus}'
        f'<rect width="600" height="400" fill="url(#voile)"/>{legende(titre, texte)}', style, defs=voile(fond))


def cartes():
    carte_photo("atelier.svg", "atelier.webp", "L’Atelier", "Peindre sa voiture en 3D, puis rouler avec.", "#08090C")
    zoom = "@keyframes z{to{transform:scale(1.08)}}.z{transform-origin:300px 130px;animation:z 14s ease-in-out infinite alternate}"
    carte_photo("ferrocube.svg", "ferrocube.webp", "Ferrocube", "Un jeu de cubes, écrit en Rust.", "#0C1408", style=zoom, classe="z")
    carte_photo("novamesh.svg", "novamesh.webp", "NovaMesh", "Relier des blocs, obtenir un plugin C#.", "#15151C")
    carte_photo("valcademy.svg", "valcademy.webp", "Valcademy", "Apprendre à coder, gratuitement.", "#0B0B0D")

    svg("duo.svg", 600, 400, "Duo",
        '<rect width="600" height="400" fill="#182019"/>'
        '<circle class="a" cx="258" cy="148" r="88" fill="#C5E4AB"/>'
        '<circle class="b" cx="342" cy="148" r="80" fill="none" stroke="#C5E4AB" stroke-width="16"/>'
        + legende("Duo", "Codex et Claude sur le même projet.", "#EEF6E8", "#C5D3BE"),
        "@keyframes a{50%{transform:translateX(-34px)}}@keyframes b{50%{transform:translateX(34px)}}"
        ".a{animation:a 7s ease-in-out infinite}.b{animation:b 7s ease-in-out infinite}")

    trace = re.search(r"<path[\s\S]*</svg>", (SRC / "trace.svg").read_text("utf-8"))[0].replace("</svg>", "")
    svg("trace.svg", 600, 400, "TRACE",
        '<rect width="600" height="400" fill="#F6F1E9"/>'
        f'<g transform="translate(196 38) scale(.332)" fill="#F47B50" fill-rule="evenodd">{trace}</g>'
        + legende("TRACE", "Ce que ton PC fait de tes journées.", "#1D1A1F", "#5A5358"))


# --- Technos ------------------------------------------------------------------
STACK = [
    ("dotnet", "C#"), ("typescript", "TypeScript"), ("javascript", "JavaScript"), ("python", "Python"),
    ("rust", "Rust"), ("cplusplus", "C++"), ("openjdk", "Java"), ("lua", "Lua"),
    ("nextdotjs", "Next.js"), ("react", "React"), ("nodedotjs", "Node.js"), ("astro", "Astro"),
    ("tailwindcss", "Tailwind"), ("threedotjs", "Three.js"), ("tauri", "Tauri"), ("electron", "Electron"),
    ("unity", "Unity"), ("unrealengine", "Unreal"), ("godotengine", "Godot"), ("blender", "Blender"),
    ("discord", "discord.js"), ("docker", "Docker"), ("debian", "Debian"), ("cloudflare", "Cloudflare"),
]


def technos():
    corps = '<rect width="1000" height="440" fill="#0A2A9B"/>'
    for i, (fichier, nom) in enumerate(STACK):
        cx, y = 90 + (i % 8) * 117.2, 48 + (i // 8) * 128
        d = re.search(r'<path d="([^"]+)"', (SRC / "logos" / f"{fichier}.svg").read_text("utf-8"))[1]
        corps += f'<path fill="#fff" transform="translate({cx - 26:.1f} {y}) scale(2.17)" d="{d}"/>'
        corps += TEXTE.tracer(nom, cx, y + 84, 20, "#C9DAFF", "milieu")
    svg("technos.svg", 1000, 440, "Technos", corps)


# --- Contact ------------------------------------------------------------------
def contacts():
    for nom, titre, texte, fond, encre in (
        ("discord.svg", "Discord", "Le plus rapide", "#06DFFF", "#04143F"),
        ("mail.svg", "Mail", "Pour un projet", "#0A68EB", "#FFFFFF"),
        ("mot.svg", "Un mot ?", "Sans compte", "#0A1F6B", "#FFFFFF"),
    ):
        svg(nom, 400, 150, titre, f'<rect width="400" height="150" fill="{fond}"/>'
            + TITRE.tracer(titre, 28, 78, 40, encre) + TEXTE.tracer(texte, 29, 114, 24, encre)
            + fleche(344, 50, encre))


if __name__ == "__main__":
    banniere()
    varelia()
    cartes()
    technos()
    contacts()
