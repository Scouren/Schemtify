#!/usr/bin/env python3
"""Make Schemify themes of Spicetify's. Stdlib only.

Usage: tools/port.py            write config/themes/*.lua, GALLERY.md and LICENSES.md from sources.tsv
       tools/port.py --check    exit 1 when a theme is hard to read, or a file is not what this writes

sources.tsv names every repository, at a commit, with its licence and its colour files; they are
fetched once into .cache/. A theme gives the 26 colours of Schemify's palette
(builtin/default-ui/modern.lua). Each starts as the scheme's own colour, and one that would be hard to
read is moved toward white or black just far enough, so the hue stays the scheme's.
"""
import colorsys
import concurrent.futures
import os
import re
import sys
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE = os.path.join(ROOT, ".cache")
THEMES = os.path.join(ROOT, "config", "themes")
OFFICIAL = "spicetify/spicetify-themes"
# What Spotify shows where a scheme says nothing.
SPOTIFY = {"main": "121212", "sidebar": "000000", "player": "181818", "card": "282828",
           "text": "ffffff", "subtext": "b3b3b3", "button": "1db954", "notification-error": "e22134"}

# --- colours ------------------------------------------------------------------------------------


def rgb(h):
    return [int(h[i:i + 2], 16) for i in (0, 2, 4)]


def hexs(c):
    return "".join(f"{max(0, min(255, round(v))):02x}" for v in c)


def mix(a, b, t):
    return hexs([x + (y - x) * t for x, y in zip(rgb(a), rgb(b))])


def luminance(h):
    lin = [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in (x / 255 for x in rgb(h))]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def contrast(a, b):
    hi, lo = sorted((luminance(a), luminance(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def lit(h):
    """As Schemify's `theme_rows.lit`: whether a window of this colour is a light one."""
    r, g, b = rgb(h)
    return 2126 * r * r + 7152 * g * g + 722 * b * b >= 2100 * 255 * 255


def push(c, grounds, need, end):
    """`c` moved toward `end` until it reads at `need` on every one of `grounds`."""
    for i in range(51):
        got = mix(c, end, i / 50)
        if all(contrast(got, g) >= need for g in grounds):
            return got
    return end


def tame(c, need, away):
    """A ground `c` moved toward `away` until black or white reads on it at `need`, whichever the
    window's words are."""
    word = "000000" if away == "ffffff" else "ffffff"
    return push(c, [word], need, away)


def apart(a, b):
    """How far two colours are from each other, 0 to about 3: hue, lightness and strength."""
    (h1, l1, s1), (h2, l2, s2) = (colorsys.rgb_to_hls(*(v / 255 for v in rgb(x))) for x in (a, b))
    turn = min(abs(h1 - h2), 1 - abs(h1 - h2)) * 2
    return turn * min(s1, s2) + abs(l1 - l2) + 0.5 * abs(s1 - s2)


def rotate(c, turn):
    h, l, s = colorsys.rgb_to_hls(*(v / 255 for v in rgb(c)))
    return hexs(v * 255 for v in colorsys.hls_to_rgb((h + turn) % 1, l, max(s, 0.45)))


# --- a scheme as a palette ----------------------------------------------------------------------

# Words, the grounds they stand on, and the contrast they need there.
READS = [
    (["text", "bright"], ["chrome", "chrome2", "canvas", "input", "row-on", "active", "sel"], 4.5),
    (["text-2", "dim"], ["chrome", "chrome2", "canvas", "row-on"], 4.5),
    (["faint"], ["chrome", "chrome2"], 2.6),
    (["acc", "ok", "bad", "warn"], ["chrome", "chrome2", "canvas"], 4.5),
    (["bad"], ["bad-bg"], 4.5),
    (["warn-text"], ["warn-bg"], 4.5),
    (["note"], ["canvas"], 4.5),
    (["wire", "sym", "pin", "mark"], ["canvas"], 3.2),
]
ORDER = ["chrome", "chrome2", "canvas", "input", "line", "line2", "bright", "text", "text-2", "dim",
         "faint", "acc", "sel", "acc-fill", "acc-hover", "row-on", "active", "ok", "bad", "warn",
         "bad-bg", "warn-bg", "warn-text", "wire", "sym", "pin", "note", "grid", "mark"]


def palette(own):
    c = {**SPOTIFY, **{k: v for k, v in own.items() if v}}
    if "main" not in own:
        c["main"] = own.get("background") or own.get("sidebar") or SPOTIFY["main"]
    if "sidebar" not in own:
        c["sidebar"] = c["main"]
    text = c["text"]
    # Spotify's white words over a scheme that is light without naming its own.
    if "text" not in own and lit(c["main"]):
        text, c["subtext"] = "1c1c1c", own.get("subtext", "555555")
    light = lit(c["main"])
    ends = ("000000", "ffffff") if light else ("ffffff", "000000")  # where words go, where grounds go
    canvas = tame(c["main"], 8, ends[1])
    side = c["sidebar"]
    # A panel of the other kind (a dark bar beside a light page) would need words of its own.
    chrome = tame(side, 8, ends[1]) if lit(side) == light else mix(canvas, text, 0.03)
    accent = next((c[k] for k in ("button", "accent", "button-active", "nav-active") if own.get(k)), None)
    if accent and own.get("mauve") and colorsys.rgb_to_hls(*(v / 255 for v in rgb(accent)))[2] < 0.25:
        accent = own["mauve"]  # Catppuccin's own script gives the grey buttons the accent
    if accent is None or contrast(accent, canvas) < 1.25:
        accent = max((c[k] for k in ("button-active", "accent", "tab-active", "text") if k in c),
                     key=lambda x: contrast(x, canvas))
    floats = c["card"] if "card" in own else own.get("main-elevated", "")
    if not floats or lit(floats) != light or floats in (chrome, canvas):
        floats = mix(chrome, text, 0.05)
    quiet = c["subtext"]  # as loud as the words in some schemes: then it is a step back from them
    if contrast(quiet, canvas) > 0.85 * contrast(text, canvas):
        quiet = mix(text, canvas, 0.3)
    p = {
        "chrome": chrome, "chrome2": tame(floats, 7, ends[1]), "canvas": canvas,
        "input": mix(chrome, ends[1], 0.25 if not light else 0.6),
        "line": mix(chrome, text, 0.10), "line2": mix(chrome, text, 0.17),
        "row-on": mix(chrome, text, 0.06), "active": mix(chrome, text, 0.11),
        "sel": mix(chrome, accent, 0.26),
        "bright": ends[0], "text": text, "text-2": mix(text, quiet, 0.5), "dim": quiet,
        "faint": mix(quiet, chrome, 0.4), "acc": accent,
        "ok": "23723f" if light else "6cc08b", "bad": "b3322a" if light else "e5746c",
        "warn": "85560a" if light else "dba34a", "warn-text": "6b4300" if light else "e5c07a",
        "wire": accent, "note": quiet, "mark": ends[0],
    }
    p["bad-bg"] = mix(chrome, p["bad"], 0.16)
    p["warn-bg"] = mix(chrome, p["warn"], 0.16)
    # White stands on a filled button in every theme.
    p["acc-fill"] = push(accent, ["ffffff"], 4.5, "000000")
    p["acc-hover"] = mix(p["acc-fill"], "000000", 0.14)
    # The second colour of the scheme for symbols where it has one, its words else; pins as wires.
    second = [c[k] for k in ("button-active", "tab-active", "notification", "misc", "button-secondary",
                             "accent-active", "playback-bar", "selected-row") if own.get(k)]
    far = [x for x in second if apart(x, accent) > 0.3 and apart(x, text) > 0.3 and contrast(x, canvas) >= 2]
    p["sym"] = text
    p["pin"] = far[0] if far else rotate(accent, 0.42)
    p["grid"] = mix(canvas, text, 0.09)
    for _ in range(3):  # `text` moved may move nothing else, but `sel` holds words too
        for words, grounds, need in READS:
            for w in words:
                p[w] = push(p[w], [p[g] for g in grounds], need, ends[0])
    if apart(p["wire"], p["sym"]) < 0.12:  # a grey scheme: nets still differ from symbols
        p["sym"] = push(mix(p["text"], canvas, 0.35), [canvas], 3.2, ends[0])
    return {k: p[k] for k in ORDER}


def faults(p):
    """What is hard to read in palette `p`."""
    out = [f"{w} on {g}: {contrast(p[w], p[g]):.1f}" for words, grounds, need in READS for w in words
           for g in grounds if contrast(p[w], p[g]) < need - 0.05]
    if contrast("ffffff", p["acc-fill"]) < 4.4:
        out.append("white on acc-fill")
    if not 1.02 < contrast(p["grid"], p["canvas"]) < 1.9:
        out.append(f"grid: {contrast(p['grid'], p['canvas']):.2f}")
    if lit(p["chrome"]) != lit(p["canvas"]):
        out.append("a light and a dark half")
    return out


# --- the sources --------------------------------------------------------------------------------


def fetch(repo, commit, path):
    keep = os.path.join(CACHE, repo, commit, path)
    if not os.path.exists(keep):
        url = f"https://raw.githubusercontent.com/{repo}/{commit}/{urllib.parse.quote(path)}"
        with urllib.request.urlopen(url, timeout=30) as r:
            data = r.read()
        os.makedirs(os.path.dirname(keep), exist_ok=True)
        with open(keep, "wb") as f:
            f.write(data)
    with open(keep, encoding="utf-8", errors="replace") as f:
        return f.read()


def schemes(text):
    """[(scheme, {key: rrggbb})] of a color.ini; values that are no plain colour are left out."""
    out = []
    for line in text.replace("\r", "").split("\n"):
        line = line.strip()
        head = re.match(r"\[([^\]]+)\]", line)
        pair = re.match(r"([\w.-]+)\s*=\s*([^;]*)", line)
        if head:
            out.append((head[1].strip(), {}))
        elif pair and out:
            v = pair[2].strip().strip("\"'").lstrip("#").lower()
            v = "".join(x * 2 for x in v) if re.fullmatch(r"[0-9a-f]{3}", v) else v[:6]
            if re.fullmatch(r"[0-9a-f]{6}", v):
                out[-1][1][pair[1].lower().replace("_", "-")] = v
    return out


def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", re.sub(r"(?<=[a-z])(?=[A-Z][a-z])", "-", s).lower()).strip("-")


def sources():
    with open(os.path.join(ROOT, "sources.tsv"), encoding="utf-8") as f:
        for line in f:
            if line.strip() and not line.startswith("#"):
                theme, repo, commit, licence, notice, paths = line.rstrip("\n").split("\t")
                yield theme, repo, commit, licence, notice, paths.split("|")


PLAIN = ("base", "main", "default", "dark", "light", "variables", "color", "colors", "theme")


def collect():
    """[(id, theme, scheme, repo, licence, palette)], the first of two that are the same."""
    rows, seen, ids = [], set(), set()
    all_ = list(sources())
    with concurrent.futures.ThreadPoolExecutor(8) as ex:  # into the cache
        list(ex.map(lambda a: fetch(*a), [(r, c, p) for _, r, c, _, n, ps in all_ for p in [n, *ps]]))
    for theme, repo, commit, licence, _, paths in all_:
        for path in paths:
            found = schemes(fetch(repo, commit, path))
            for name, own in found:
                bare = name == "turntable"  # it only moves Spotify's things about
                if not bare and not ({"main", "sidebar", "button", "background"} & set(own) and len(own) >= 3):
                    continue
                p = palette(own)
                if tuple(p.values()) in seen:
                    continue
                seen.add(tuple(p.values()))
                its, top = slug(name), slug(theme)
                if its in PLAIN and len(paths) > 1:  # one file a scheme: the folder has its name
                    its = slug(os.path.basename(os.path.dirname(path)) or name)
                its = "-".join(w for w in its.split("-") if w not in top.split("-"))
                id_ = top if not its or its in PLAIN and len(found) == 1 else f"{top}-{its}"
                id_, n = id_[:56].strip("-"), 2
                while id_ in ids:
                    id_, n = re.sub(r"\.\d+$", "", id_) + f".{n}", n + 1
                ids.add(id_)
                rows.append((id_, theme, name, repo, licence, p))
    return sorted(rows)


# --- the files ----------------------------------------------------------------------------------


def lua(theme, scheme, repo, licence, p):
    out = f"-- {theme}, {scheme}: from github.com/{repo} ({licence}, see LICENSES.md).\nreturn {{\n"
    line = " "
    for k in ORDER:
        word = f' {k} = "{p[k]}",' if "-" not in k else f' ["{k}"] = "{p[k]}",'
        if len(line + word) > 100:
            out, line = out + line + "\n", " "
        line += word
    return out + line + "\n}\n"


def gallery(rows):
    """Every theme as a small window: its bar, a panel, words, and a transistor with its nets."""
    w, h, across = 212, 132, 6
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{w * across}" '
           f'height="{h * -(-len(rows) // across)}" font-family="sans-serif" font-size="10">']
    for i, (id_, _, _, _, _, p) in enumerate(rows):
        def bar(x, y, wide, tall, c):
            return f'<rect x="{x}" y="{y}" width="{wide}" height="{tall}" fill="#{p[c]}"/>'

        def net(d, c):
            return f'<path d="{d}" fill="none" stroke="#{p[c]}" stroke-width="1.5"/>'

        out += [
            f'<g transform="translate({i % across * w + 6} {i // across * h + 6})">',
            f'<rect width="200" height="120" rx="6" fill="#{p["chrome"]}" stroke="#{p["line2"]}"/>',
            bar(52, 14, 148, 90, "canvas"), bar(4, 22, 44, 11, "sel"), bar(8, 26, 26, 3, "bright"),
            bar(8, 40, 30, 3, "text"), bar(8, 50, 22, 3, "text"), bar(8, 60, 32, 3, "dim"),
            bar(8, 5, 14, 3, "text"), bar(27, 5, 14, 3, "text"), bar(46, 5, 14, 3, "text"),
            bar(180, 4, 12, 5, "acc-fill"), bar(140, 48, 24, 3, "note"), bar(140, 55, 18, 3, "note"),
            net("M130 20V40M130 74V98M70 57H108M130 30H180", "wire"),
            net("M108 57H116M116 46V68M121 42V72M121 47H130V40M121 67H130V74", "sym"),
            bar(66, 54, 7, 6, "pin"), bar(178, 27, 7, 6, "pin"),
            f'<text x="8" y="115" fill="#{p["text"]}">{id_}</text></g>',
        ]
    return "\n".join(out) + "\n</svg>\n"


def files():
    rows = collect()
    out = {f"config/themes/{r[0]}.lua": lua(*r[1:]) for r in rows}
    light = sum(lit(r[5]["chrome"]) for r in rows)
    out["gallery.svg"] = gallery(rows)
    text = f"# Every theme\n\n{len(rows)} themes, {len(rows) - light} dark and {light} light.\n\n" \
           "![Every theme as a small window](gallery.svg)\n\n| Theme | Kind | From |\n|---|---|---|\n"
    for id_, _, _, repo, _, p in rows:
        kind = "light" if lit(p["chrome"]) else "dark"
        text += f"| `{id_}` | {kind} | [{repo}](https://github.com/{repo}) |\n"
    out["GALLERY.md"] = text
    used = {r[3] for r in rows}
    text = "# Where the colours come from\n\nEach theme's colours are derived from the repository its file names. Their licences:\n"
    for _, repo, commit, licence, notice, _ in sources():
        if repo in used:
            body = fetch(repo, commit, notice).replace("\r", "").strip()
            text += f"\n## {repo}\n\n{licence}, at commit `{commit}`.\n\n```text\n{body}\n```\n"
    out["LICENSES.md"] = text
    return rows, out


def main():
    rows, out = files()
    bad = [(r[0], f) for r in rows if (f := faults(r[5]))]
    for id_, f in bad:
        print(f"{id_}: " + "; ".join(f))
    old = {f"config/themes/{n}" for n in os.listdir(THEMES)}
    if "--check" in sys.argv:
        stale = [p for p, t in out.items() if not os.path.exists(os.path.join(ROOT, p))
                 or open(os.path.join(ROOT, p), encoding="utf-8").read() != t]
        stale += sorted(old - set(out))
        if stale:
            print("not what tools/port.py writes:", ", ".join(stale[:10]))
        return bool(bad or stale)
    for p in old - set(out):
        os.remove(os.path.join(ROOT, p))
    for p, t in out.items():
        with open(os.path.join(ROOT, p), "w", encoding="utf-8") as f:
            f.write(t)
    print(f"{len(rows)} themes, {len(bad)} hard to read")
    return bool(bad)


if __name__ == "__main__":
    sys.exit(main())
