#!/usr/bin/env python3
"""Generate the README visuals. One style, plain labels, no slogans.

Run: python docs/img/make_charts.py
Numbers come from the 0.6.0 conformance run (99 programs, 671 checks)
and git history (conformance program count by release).
"""
import pathlib

OUT = pathlib.Path(__file__).parent
BG = "#12161c"
PANEL = "#1a2029"
LINE = "#2b333f"
TEXT = "#ece9e2"
MUTED = "#9aa5b1"
AMBER = "#e8a33d"
GREEN = "#57b47e"
MONO = "ui-monospace,SFMono-Regular,Menlo,Consolas,monospace"
SANS = "-apple-system,Segoe UI,Helvetica,Arial,sans-serif"


def svg(w, h, body):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" '
            f'viewBox="0 0 {w} {h}" font-family="{SANS}">'
            f'<rect width="{w}" height="{h}" rx="12" fill="{BG}"/>{body}</svg>\n')


def banner():
    code = [
        ("function", " grade(score: int) -> string"),
        ("    if", " score >= 90"),
        ("        return", ' "A"'),
        ("    else", ""),
        ("        return", ' "Keep going"'),
        ("", ""),
        ("for each", " s in [95, 82, 40]"),
        ("    print", ' s + " -> " + grade(s)'),
    ]
    lines = ""
    for i, (kw, rest) in enumerate(code):
        y = 62 + i * 24
        lines += (f'<text x="512" y="{y}" font-family="{MONO}" font-size="14.5">'
                  f'<tspan fill="{AMBER}">{kw}</tspan>'
                  f'<tspan fill="{TEXT}">{rest}</tspan></text>')
    targets = "Python · JavaScript · TypeScript · Java · Rust · C · C++"
    body = f'''
<text x="44" y="86" font-size="52" font-weight="700" fill="{TEXT}" letter-spacing="-1">Unilingua</text>
<rect x="46" y="104" width="56" height="4" rx="2" fill="{AMBER}"/>
<text x="44" y="146" font-size="18" fill="{TEXT}">Write a program once, in plain English-like syntax.</text>
<text x="44" y="174" font-size="18" fill="{TEXT}">Every target has to give the same answer.</text>
<text x="44" y="224" font-size="13.5" fill="{MUTED}" font-family="{MONO}">{targets}</text>
<rect x="488" y="32" width="380" height="196" rx="10" fill="{PANEL}" stroke="{LINE}"/>
{lines}'''
    return svg(900, 260, body)


def conformance():
    rows = [("Python", 99), ("JavaScript", 94), ("TypeScript", 94),
            ("Java", 96), ("Rust", 96), ("C", 96), ("C++", 96)]
    body = f'<text x="36" y="42" font-size="19" font-weight="600" fill="{TEXT}">Conformance checks, 0.6.0</text>'
    body += f'<text x="36" y="66" font-size="13.5" fill="{MUTED}">99 small programs, run on every target, output diffed against the interpreter. 671 checks, all agreeing.</text>'
    for i, (name, n) in enumerate(rows):
        y = 92 + i * 40
        w = 500 * n / 99
        body += (f'<text x="36" y="{y + 17}" font-size="14.5" fill="{TEXT}">{name}</text>'
                 f'<rect x="150" y="{y}" width="500" height="20" rx="5" fill="{PANEL}"/>'
                 f'<rect x="150" y="{y}" width="{w:.0f}" height="20" rx="5" fill="{GREEN}"/>'
                 f'<text x="666" y="{y + 16}" font-size="14" fill="{MUTED}" font-family="{MONO}">{n}/99</text>')
    body += f'<text x="36" y="392" font-size="12.5" fill="{MUTED}">Short of 99 where a feature is interpreter/Python-only, or JS/TS refuse a 64-bit literal. Skips are declared, not silent.</text>'
    return svg(900, 410, body)


def architecture():
    def box(x, y, w, h, title, sub, accent=False):
        stroke = AMBER if accent else LINE
        return (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="{PANEL}" stroke="{stroke}"/>'
                f'<text x="{x + w/2}" y="{y + h/2 - 4}" text-anchor="middle" font-size="16" font-weight="600" fill="{TEXT}">{title}</text>'
                f'<text x="{x + w/2}" y="{y + h/2 + 20}" text-anchor="middle" font-size="12.5" fill="{MUTED}">{sub}</text>')
    targets = ["Python", "JavaScript", "TypeScript", "Java", "Rust", "C", "C++"]
    body = f'<text x="36" y="42" font-size="19" font-weight="600" fill="{TEXT}">How the targets are kept honest</text>'
    body += box(36, 120, 170, 84, "Your program", "grades.uni")
    body += box(262, 120, 190, 84, "Interpreter", "the reference answer", accent=True)
    body += box(508, 120, 150, 84, "Typer", "infers types")
    body += box(508, 262, 150, 76, "The net", "99 programs + fuzzer")
    for i, t in enumerate(targets):
        y = 76 + i * 42
        body += (f'<rect x="726" y="{y}" width="138" height="32" rx="7" fill="{PANEL}" stroke="{LINE}"/>'
                 f'<text x="795" y="{y + 21}" text-anchor="middle" font-size="13.5" fill="{TEXT}">{t}</text>'
                 f'<path d="M658 162 C 692 162, 692 {y + 16}, 726 {y + 16}" stroke="{LINE}" fill="none"/>')
    body += (f'<path d="M206 162 H262 M452 162 H508" stroke="{AMBER}" stroke-width="2.5" fill="none"/>'
             f'<path d="M583 204 V262" stroke="{AMBER}" stroke-width="2.5" fill="none"/>'
             f'<text x="36" y="376" font-size="12.5" fill="{MUTED}">A target that disagrees with the interpreter is a bug. A missing compiler fails the check instead of skipping it.</text>')
    return svg(900, 396, body)


def growth():
    data = [("early", 57), ("0.2", 81), ("0.3", 84), ("0.4", 90), ("0.5", 93), ("0.6", 99)]
    body = f'<text x="36" y="42" font-size="19" font-weight="600" fill="{TEXT}">Conformance programs by release</text>'
    body += f'<text x="36" y="66" font-size="13.5" fill="{MUTED}">Most additions are a bug somebody found, kept as a regression test.</text>'
    base, top = 320, 110
    for i, (label, n) in enumerate(data):
        x = 96 + i * 132
        h = (base - top) * n / 110
        color = AMBER if i == len(data) - 1 else "#4a5568"
        body += (f'<rect x="{x}" y="{base - h:.0f}" width="64" height="{h:.0f}" rx="6" fill="{color}"/>'
                 f'<text x="{x + 32}" y="{base - h - 10:.0f}" text-anchor="middle" font-size="16" font-weight="600" fill="{TEXT}">{n}</text>'
                 f'<text x="{x + 32}" y="{base + 26}" text-anchor="middle" font-size="13" fill="{MUTED}">{label}</text>')
    body += f'<line x1="60" y1="{base}" x2="852" y2="{base}" stroke="{LINE}"/>'
    return svg(900, 372, body)


if __name__ == "__main__":
    for name, fn in [("banner", banner), ("conformance", conformance),
                     ("architecture", architecture), ("growth", growth)]:
        (OUT / f"{name}.svg").write_text(fn())
        print("wrote", name + ".svg")
