"""Build conference_paper_final.docx from main.tex (after main.tex has been compiled once).

Needs: pypandoc_binary, python-docx, pymupdf, pillow, and the build folder that holds main.aux/main.bbl/main.pdf.
    python make_docx.py <build_dir>
"""
import os
import re
import sys

import pymupdf
import pypandoc
from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Mm, Pt
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
BUILD = sys.argv[1]
TMP = os.path.join(BUILD, "docx_tmp")
os.makedirs(TMP, exist_ok=True)
OUT = os.path.join(os.path.dirname(HERE), "conference_paper_final.docx")
ROMAN = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII"]

tex = open(os.path.join(HERE, "main.tex"), encoding="utf-8").read()
aux = open(os.path.join(BUILD, "main.aux"), encoding="utf-8").read()
num = dict(re.findall(r"\\bibcite\{([^}]+)\}\{(\d+)\}", aux))


# ---------------------------------------------------------------- figures to PNG
def png(name, dpi=300):
    out = os.path.join(TMP, name + ".png")
    p = pymupdf.open(os.path.join(HERE, "figs", name + ".pdf"))[0]
    p.get_pixmap(dpi=dpi).save(out)
    return out


for n in ("fig1_geometry", "fig2_success_vs_elevation", "fig3_delay_cdf", "fig4_failure_breakdown",
          "fig5_convergence", "fig6_sensitivity", "load"):
    png(n)
a, b = (Image.open(os.path.join(TMP, f + ".png")) for f in ("fig2_success_vs_elevation", "fig3_delay_cdf"))
h = max(a.height, b.height)
pair = Image.new("RGB", (a.width + b.width + 40, h), "white")
pair.paste(a, (0, 0))
pair.paste(b, (a.width + 40, 0))
pair.save(os.path.join(TMP, "fig_pair.png"))
# Fig. 2 (TikZ): compile the picture on its own
import subprocess
pre_tex = tex[:tex.index(r"\begin{document}")]
pre_tex = pre_tex.replace(r"\documentclass[conference,a4paper]{IEEEtran}", r"\documentclass[border=2pt]{standalone}").replace(r"\IEEEoverridecommandlockouts", "")
pre_tex = re.sub(r"\\makeatletter.*?\\makeatother", "", pre_tex, flags=re.S)
pic = re.search(r"\\begin\{tikzpicture\}.*?\\end\{tikzpicture\}", tex, re.S).group(0)
open(os.path.join(TMP, "flow.tex"), "w", encoding="utf-8").write(pre_tex + r"\begin{document}" + pic + r"\end{document}")
subprocess.run(["pdflatex", "-interaction=nonstopmode", "flow.tex"], cwd=TMP, capture_output=True)
pymupdf.open(os.path.join(TMP, "flow.pdf"))[0].get_pixmap(dpi=400).save(os.path.join(TMP, "flow.png"))


# ---------------------------------------------------------------- citations -> [n]
def cites(m):
    ns = sorted(int(num[k.strip()]) for k in m.group(1).split(","))
    out, i = [], 0
    while i < len(ns):
        j = i
        while j + 1 < len(ns) and ns[j + 1] == ns[j] + 1:
            j += 1
        out.append(f"[{ns[i]}]--[{ns[j]}]" if j - i >= 2 else ", ".join(f"[{v}]" for v in ns[i:j + 1]))
        i = j + 1
    return ", ".join(out)


body = tex[tex.index(r"\begin{abstract}"):tex.index(r"\bibliographystyle")]
body = re.sub(r"~?\\cite\{([^}]+)\}", lambda m: "~" + cites(m), body)
ab = re.search(r"\\begin\{abstract\}(.*?)\\end\{abstract\}", body, re.S)
body = body.replace(ab.group(0), r"\textbf{\textit{Abstract}---" + ab.group(1).strip() + "}")
kw = re.search(r"\\begin\{IEEEkeywords\}(.*?)\\end\{IEEEkeywords\}", body, re.S)
body = body.replace(kw.group(0), r"\textbf{\textit{Index Terms}---" + kw.group(1).strip() + "}\n\nCOLUMNBREAKHERE\n")
# numbered headings as in IEEE
cnt = [0, 0]
def head(m):
    if m.group(1) == "section":
        cnt[0] += 1
        cnt[1] = 0
        return r"\section*{" + ROMAN[cnt[0] - 1] + ". " + m.group(2) + "}"
    cnt[1] += 1
    return r"\subsection*{" + "ABCDEFG"[cnt[1] - 1] + ". " + m.group(2) + "}"
body = re.sub(r"\\(section|subsection)\{([^}]+)\}", head, body)
# figures
fign = {"fig:geom": 1, "fig:flow": 2, "fig:elev": 3, "fig:fail": 4, "fig:load": 5}
tabn = {"tab:param": "I", "tab:main": "II", "tab:diff": "III"}
body = body.replace(r"\ref{alg:ctrl}", "1")
for k, v in list(fign.items()) + list(tabn.items()):
    body = body.replace(r"\ref{" + k + "}", str(v))
body = body.replace("figure*", "figure")
body = re.sub(r"\\resizebox\{\\columnwidth\}\{!\}\{%.*?\\end\{tikzpicture\}\}", r"\\includegraphics{" + os.path.join(TMP, "flow.png").replace("\\", "/") + "}", body, flags=re.S)
body = re.sub(r"\\begin\{subfigure\}.*?\\end\{subfigure\}\\hfill\s*\\begin\{subfigure\}.*?\\end\{subfigure\}", lambda m: r"\includegraphics{" + os.path.join(TMP, "fig_pair.png").replace("\\", "/") + "}", body, flags=re.S)
body = re.sub(r"\\includegraphics\[width=0\.49\\columnwidth\]\{fig2_success_vs_elevation\.pdf\}\\hfill\s*\\includegraphics\[width=0\.49\\columnwidth\]\{fig3_delay_cdf\.pdf\}\\\\\[-1mm\]\s*\{\\footnotesize[^\n]*\}",
              r"\\includegraphics{" + os.path.join(TMP, "fig_pair.png").replace("\\", "/") + "}", body)
body = re.sub(r"\\includegraphics\[[^]]*\]\{([a-z0-9_]+)\.pdf\}", lambda m: r"\includegraphics{" + os.path.join(TMP, m.group(1) + ".png").replace("\\", "/") + "}", body)
def cap(m):
    lab = re.search(r"\\label\{([^}]+)\}", m.group(0)).group(1)
    if lab not in fign and lab not in tabn:
        return m.group(0)
    pre = f"Fig. {fign[lab]}: " if lab in fign else f"TABLE {tabn[lab]}: "
    return m.group(0).replace(r"\caption{", r"\caption{" + pre, 1)
body = re.sub(r"\\caption\{.*?\\label\{[^}]+\}", cap, body, flags=re.S)
body = re.sub(r"\\setlength\{\\tabcolsep\}\{[^}]+\}", "", body)
def plain_table(m):
    s = m.group(0)
    s = s.replace(r"$\Psd$", "P\\textsubscript{s}\\textsuperscript{≤D}").replace(r"$\Delta\Psd$", "ΔP\\textsubscript{s}\\textsuperscript{≤D}")
    s = s.replace(r"$\bar d$", "mean d").replace(r"$P_s$", "P\\textsubscript{s}").replace(r"$p$", "p").replace(r"$\Delta$Airtime", "ΔAirtime")
    for x, y in ((r"\mathcal N", "N"), (r"\mu", "μ"), (r"\alpha", "α"), (r"\gamma", "γ"), (r"\in", "∈"), (r"\times", "×"),
                 (r"^\circ", "°"), ("^2", "²"), ("L_i", "L\\textsubscript{i}"), ("_L", "\\textsubscript{L}")):
        s = s.replace(x, y)
    s = re.sub(r"\$\\mathbf\{(.*?)\}\$", lambda k: r"\textbf{" + k.group(1) + "}", s)
    s = s.replace("{\\pm}", "±").replace(r"\pm", "±")
    s = re.sub(r"\$([^$]*)\$", lambda k: k.group(1).replace("-", "−"), s)
    return s
body = re.sub(r"\\begin\{tabular\}.*?\\end\{tabular\}", plain_table, body, flags=re.S)
body = body.replace("r={}&", "r={}&").replace("\\\\\n&-w_d", "\\end{aligned}\n\\end{equation}\n\\begin{equation}\n\\begin{aligned}\n&-w_d")
body = body.replace("~dB$^{-1}$", " dB\\textsuperscript{-1}").replace("BI~$=", "BI $=").replace("BI $=", "$\\mathrm{BI}=")


def alg(m):
    a = m.group(0)
    cap = re.search(r"\\caption\{(.*?)\}\n", a).group(1)
    lines = re.search(r"\\begin\{algorithmic\}\[1\](.*?)\\end\{algorithmic\}", a, re.S).group(1).strip().split("\n")
    out, n, ind = ["ALGHEAD \\textbf{Algorithm 1} " + cap], 0, 0
    for L in lines:
        L = L.strip()
        if L.startswith(r"\Require"):
            out.append("ALGLINE \\textbf{Input:} " + L[8:].strip()); continue
        if L.startswith(r"\Ensure"):
            out.append("ALGLINE \\textbf{Output:} " + L[7:].strip()); continue
        n += 1
        if L.startswith(r"\EndFor") or L.startswith(r"\EndIf"):
            ind -= 1; txt = "\\textbf{end " + ("for" if "For" in L else "if") + "}"
        elif L.startswith(r"\Else"):
            txt = "\\textbf{else}"; ind -= 1
        elif L.startswith(r"\For{"):
            txt = "\\textbf{for} " + L[5:-1] + " \\textbf{do}"
        elif L.startswith(r"\If{"):
            txt = "\\textbf{if} " + L[4:-1] + " \\textbf{then}"
        else:
            txt = L.replace(r"\State ", "")
        out.append(f"ALGLINE {n}: " + "INDENT" * ind + txt)
        if L.startswith(r"\For{") or L.startswith(r"\If{") or L.startswith(r"\Else"):
            ind += 1
    return "\n\n".join(out) + "\n\nALGEND\n"
body = re.sub(r"\\begin\{algorithm\}\[t\].*?\\end\{algorithm\}", alg, body, flags=re.S)

# ---------------------------------------------------------------- references from the .bbl
bbl = open(os.path.join(BUILD, "main.bbl"), encoding="utf-8").read()
items = re.split(r"\\bibitem\{([^}]+)\}", bbl)[1:]
refs = []
for k, txt in zip(items[0::2], items[1::2]):
    txt = txt.split(r"\end{thebibliography}")[0]
    txt = re.sub(r"\\BIBentry\w+", "", txt).replace(r"\newblock", " ")
    txt = re.sub(r"\s+", " ", txt).strip()
    refs.append(f"[{num[k]}] " + txt)
body += "\n\\section*{References}\n\n" + "\n\n".join("REFITEM " + r for r in refs) + "\n"

pre = r"""\documentclass{article}
\usepackage{amsmath,amssymb,graphicx,booktabs}
\newcommand{\Psd}{P_s^{\le D}}
\begin{document}
"""
src = os.path.join(TMP, "pandoc.tex")
open(src, "w", encoding="utf-8").write(pre + body + "\n\\end{document}\n")
raw = os.path.join(TMP, "raw.docx")
pypandoc.convert_file(src, "docx", outputfile=raw, extra_args=["--resource-path", TMP])

# ---------------------------------------------------------------- IEEE-like layout
doc = Document(raw)
for s in doc.styles:
    try:
        s.font.name = "Times New Roman"
        rpr = s.element.get_or_add_rPr()
        f = rpr.find(qn("w:rFonts"))
        if f is None:
            f = OxmlElement("w:rFonts")
            rpr.append(f)
        for a in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
            f.set(qn(a), "Times New Roman")
        for a in ("w:asciiTheme", "w:hAnsiTheme", "w:cstheme", "w:eastAsiaTheme"):
            if f.get(qn(a)) is not None:
                del f.attrib[qn(a)]
        s.font.color.rgb = None
    except Exception:
        pass
for name, size in (("Normal", 10), ("Body Text", 10), ("First Paragraph", 10), ("Compact", 10), ("Image Caption", 8),
                   ("Table Caption", 8), ("Heading 1", 10), ("Heading 2", 10), ("Captioned Figure", 10), ("Figure", 10)):
    if name in [s.name for s in doc.styles]:
        st = doc.styles[name]
        st.font.size = Pt(size)
        st.paragraph_format.space_before = Pt(0)
        st.paragraph_format.space_after = Pt(2)
        st.paragraph_format.line_spacing = 1.0
for name in ("Body Text", "First Paragraph", "Compact"):
    if name in [s.name for s in doc.styles]:
        doc.styles[name].paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        doc.styles[name].paragraph_format.first_line_indent = Mm(3.5) if name != "Compact" else None
h1 = doc.styles["Heading 1"]
h1.font.small_caps, h1.font.bold = True, False
h1.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
h1.paragraph_format.space_before, h1.paragraph_format.space_after = Pt(8), Pt(4)
h2 = doc.styles["Heading 2"]
h2.font.italic, h2.font.bold = True, False
h2.paragraph_format.space_before, h2.paragraph_format.space_after = Pt(4), Pt(2)

col_w = Mm(88.4)
for sh in doc.inline_shapes:
    r = sh.height / sh.width
    sh.width = int(col_w)
    sh.height = int(col_w * r)
for p in doc.paragraphs:
    t = p.text
    if t.startswith("REFITEM "):
        for r in p.runs:
            r.text = r.text.replace("REFITEM ", "")
        p.paragraph_format.first_line_indent = None
        p.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        for r in p.runs:
            r.font.size = Pt(8)
    if t.startswith(("ALGHEAD ", "ALGLINE ")) or t.strip() == "ALGEND":
        head_ = t.startswith("ALGHEAD ")
        for r in p.runs:
            r.text = r.text.replace("ALGHEAD", "").replace("ALGLINE", "").replace("INDENT", "\u2003")
        for r in p.runs:
            if r.text.strip():
                r.text = r.text.lstrip()
                break
            r.font.size = Pt(9)
        pf = p.paragraph_format
        pf.first_line_indent = Pt(0); pf.space_before = Pt(0); pf.space_after = Pt(0)
        pf.alignment = WD_ALIGN_PARAGRAPH.LEFT
        bdr = OxmlElement("w:pBdr")
        side = "top" if head_ else ("bottom" if t.strip() == "ALGEND" else None)
        if side:
            e = OxmlElement("w:" + side); e.set(qn("w:val"), "single"); e.set(qn("w:sz"), "8"); e.set(qn("w:space"), "1"); e.set(qn("w:color"), "000000")
            bdr.append(e); p._p.get_or_add_pPr().append(bdr)
        if head_:
            b2 = OxmlElement("w:bottom"); b2.set(qn("w:val"), "single"); b2.set(qn("w:sz"), "4"); b2.set(qn("w:space"), "1"); b2.set(qn("w:color"), "000000"); bdr.append(b2)
        if t.strip() == "ALGEND":
            for r in p.runs: r.text = ""
            pf.space_after = Pt(6)
    if p.style.name in ("Image Caption", "Table Caption"):
        p.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER if t.startswith("TABLE") else WD_ALIGN_PARAGRAPH.JUSTIFY
for t in doc.tables:
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    tp = t._tbl.tblPr
    for el in tp.findall(qn("w:tblW")):
        tp.remove(el)
    w = OxmlElement("w:tblW"); w.set(qn("w:w"), str(int(88.4 / 25.4 * 1440))); w.set(qn("w:type"), "dxa"); tp.append(w)
    lay = OxmlElement("w:tblLayout"); lay.set(qn("w:type"), "fixed"); tp.append(lay)
    ncol = len(t.columns)
    share = [0.27, 0.19, 0.10, 0.10, 0.10, 0.24] if ncol == 6 else ([0.40, 0.60] if ncol == 2 else [0.30, 0.27, 0.10, 0.33])
    mar = OxmlElement('w:tblCellMar')
    for side in ('left', 'right'):
        e = OxmlElement('w:' + side); e.set(qn('w:w'), '40'); e.set(qn('w:type'), 'dxa'); mar.append(e)
    tp.append(mar)
    grid = t._tbl.tblGrid
    for gc, s in zip(grid.findall(qn("w:gridCol")), share):
        gc.set(qn("w:w"), str(int(s * 88.4 / 25.4 * 1440)))
    for row in t.rows:
        for c, s in zip(row.cells, share):
            c.width = Mm(88.4 * s)
    for row in t.rows:
        for c in row.cells:
            for p in c.paragraphs:
                p.paragraph_format.first_line_indent = Pt(0); p.paragraph_format.left_indent = Pt(0); p.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT if c is row.cells[0] else WD_ALIGN_PARAGRAPH.CENTER
                for r in p.runs:
                    r.font.size = Pt(7)

# page and columns
sect = doc.sections[0]
sect.page_width, sect.page_height = Mm(210), Mm(297)
sect.top_margin, sect.bottom_margin = Mm(19), Mm(43)
sect.left_margin = sect.right_margin = Mm(14.32)
def cols(sectpr, n):
    c = sectpr.find(qn("w:cols"))
    if c is None:
        c = OxmlElement("w:cols")
        sectpr.append(c)
    c.set(qn("w:num"), str(n))
    c.set(qn("w:space"), str(int(4.22 / 25.4 * 1440)))
body_sectpr = doc.element.body.sectPr
cols(body_sectpr, 2)
typ = OxmlElement("w:type")
typ.set(qn("w:val"), "continuous")
body_sectpr.insert(0, typ)

# the paragraph marker after Index Terms ends a one-column section (title, authors, abstract)
marker = next(p for p in doc.paragraphs if p.text.strip() == "COLUMNBREAKHERE")
for r in marker.runs:
    r.text = ""
import copy
sp = copy.deepcopy(body_sectpr)
for c in sp.findall(qn("w:cols")):
    sp.remove(c)
cols(sp, 1)
marker._p.get_or_add_pPr().append(sp)

# title and authors at the start
first = doc.paragraphs[0]
title = first.insert_paragraph_before()
title.alignment = WD_ALIGN_PARAGRAPH.CENTER
r = title.add_run("Q-Learning Based RACH Parameter Optimization\nfor NB-IoT Non-Terrestrial Networks")
r.font.size, r.font.name = Pt(24), "Times New Roman"
title.paragraph_format.space_after = Pt(10)
title.paragraph_format.first_line_indent = None
people = [("Kashish Bhutia", "2023kuec2040@iiitk.ac.in"), ("Ketan Arora", "2023kuec2054@iiitk.ac.in"),
          ("Patel Purvil Pravinkumar", "2023kuec2055@iiitk.ac.in"), ("Atharva Khokale", "2023kuec2053@iiitk.ac.in"),
          ("Dr. Parikshit Kishor Singh", "parikshit@iiitkota.ac.in")]
tb = doc.add_table(rows=2, cols=6)
tb.alignment = WD_TABLE_ALIGNMENT.CENTER
slots = [tb.cell(0, 0).merge(tb.cell(0, 1)), tb.cell(0, 2).merge(tb.cell(0, 3)), tb.cell(0, 4).merge(tb.cell(0, 5)),
         tb.cell(1, 1).merge(tb.cell(1, 2)), tb.cell(1, 3).merge(tb.cell(1, 4))]
for cell, (n, e) in zip(slots, people):
    for i, (txt, it, sz) in enumerate(((n, False, 11), ("Dept. of ECE, IIIT Kota", True, 10), ("Kota, India", False, 10), (e, False, 10))):
        p = cell.paragraphs[0] if i == 0 else cell.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.first_line_indent = None
        rr = p.add_run(txt)
        rr.italic, rr.font.size, rr.font.name = it, Pt(sz), "Times New Roman"
        rr.bold = (i == 0)
    cell.paragraphs[-1].paragraph_format.space_after = Pt(8)
title._p.addnext(tb._tbl)
gap = OxmlElement("w:p")
tb._tbl.addnext(gap)
doc.core_properties.title = "Q-Learning Based RACH Parameter Optimization for NB-IoT Non-Terrestrial Networks"
doc.core_properties.author = "Kashish Bhutia; Ketan Arora; Patel Purvil Pravinkumar; Atharva Khokale; Parikshit Kishor Singh"
doc.save(OUT)
print("saved", OUT)
