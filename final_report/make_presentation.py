"""Build final_presentation.pptx from the mid-term deck (same template, new content)."""
import copy
import os

from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Pt

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
NAVY, BLACK, BOXC, LINE = RGBColor(0x1F, 0x38, 0x64), RGBColor(0, 0, 0), RGBColor(0xD9, 0xDF, 0xF2), RGBColor(0xE0, 0x7B, 0x2E)
F = "Times New Roman"
prs = Presentation(os.path.join(ROOT, "mid_term_presentation.pptx"))
src = list(prs.slides)
# new position -> slide of the mid-term deck used as the base
ORDER = [1, 2, 4, 5, 7, 3, 8, 9, 6, 12, 10, 11]


def runs(p, text, size, color=BLACK, bold=False):
    for i, part in enumerate(text.split("**")):
        if part:
            r = p.add_run()
            r.text = part
            r.font.size, r.font.name, r.font.bold = Pt(size), F, bold or i % 2 == 1
            r.font.color.rgb = color


def text(s, x, y, w, h, lines, size=27, align=PP_ALIGN.LEFT, color=BLACK, bold=False, gap=8, anchor=MSO_ANCHOR.TOP, name="Text"):
    b = s.shapes.add_textbox(Pt(x), Pt(y), Pt(w), Pt(h))
    b.name = name
    t = b.text_frame
    t.word_wrap, t.vertical_anchor = True, anchor
    t.margin_left = t.margin_right = t.margin_top = t.margin_bottom = 0
    for i, l in enumerate([lines] if isinstance(lines, str) else lines):
        p = t.paragraphs[0] if i == 0 else t.add_paragraph()
        p.alignment, p.space_after = align, Pt(gap)
        if l.startswith("- "):
            pr = p._p.get_or_add_pPr()
            pr.set("marL", str(int(Pt(26))))
            pr.set("indent", str(-int(Pt(26))))
            e = pr.makeelement("{http://schemas.openxmlformats.org/drawingml/2006/main}buChar", {"char": "\u2022"})
            pr.append(e)
            l = l[2:]
        runs(p, l, size, color, bold)
    return b


def box(s, x, y, w, h, lines, size=26, align=PP_ALIGN.CENTER, gap=4):
    b = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Pt(x), Pt(y), Pt(w), Pt(h))
    b.adjustments[0] = 0.08
    b.fill.solid()
    b.fill.fore_color.rgb = BOXC
    b.line.color.rgb, b.line.width = NAVY, Pt(1)
    b.shadow.inherit = False
    t = b.text_frame
    t.word_wrap, t.vertical_anchor = True, MSO_ANCHOR.MIDDLE
    for i, l in enumerate([lines] if isinstance(lines, str) else lines):
        p = t.paragraphs[0] if i == 0 else t.add_paragraph()
        p.alignment, p.space_after = align, Pt(gap)
        runs(p, l, size)
    return b


def pic(s, f, x, y, w, h, alt):
    path = os.path.join(HERE, "slides", f)
    iw, ih = Image.open(path).size
    k = min(w / iw, h / ih)
    p = s.shapes.add_picture(path, Pt(x + (w - iw * k) / 2), Pt(y + (h - ih * k) / 2), Pt(iw * k), Pt(ih * k))
    p._element.nvPicPr.cNvPr.set("descr", alt)
    p.name = alt


def line(s, x1, y1, x2, y2):
    c = s.shapes.add_connector(1, Pt(x1), Pt(y1), Pt(x2), Pt(y2))
    c.line.color.rgb, c.line.width = LINE, Pt(3)


def table(s, x, y, widths, rowh, rows, size=23, boldlast=False):
    t = s.shapes.add_table(len(rows), len(widths), Pt(x), Pt(y), Pt(sum(widths)), Pt(rowh * len(rows)))
    tb = t.table
    pr = t._element.graphic.graphicData.tbl.tblPr
    for k in ("bandRow", "firstRow"):
        pr.set(k, "0")
    pr.find("{http://schemas.openxmlformats.org/drawingml/2006/main}tableStyleId").text = "{5940675A-B579-460E-94D1-54222C63F5DA}"
    for j, w in enumerate(widths):
        tb.columns[j].width = Pt(w)
    for i, r in enumerate(rows):
        tb.rows[i].height = Pt(rowh)
        for j, v in enumerate(r):
            c = tb.cell(i, j)
            c.vertical_anchor = MSO_ANCHOR.MIDDLE
            c.margin_top = c.margin_bottom = Pt(3)
            c.margin_left = c.margin_right = Pt(9)
            if i == 0 or (boldlast and i == len(rows) - 1):
                c.fill.solid()
                c.fill.fore_color.rgb = BOXC
            else:
                c.fill.background()
            runs(c.text_frame.paragraphs[0], v, size, bold=i == 0 or (boldlast and i == len(rows) - 1))


def base(pos, title):
    """Keep the two orange lines and the logo, remove the rest, add title and page number."""
    s = src[ORDER[pos - 1] - 1]
    for h in list(s.shapes):
        x, y, w, hh = (v / 12700 for v in (h.left, h.top, h.width, h.height))
        if h.shape_type == 6 and x > 1200 and y < 20:
            h.left, h.top, h.width, h.height = Pt(1281), Pt(9), Pt(102), Pt(101)
        elif hh < 10 and w > 1400 and (y < 120 or y > 780):
            h.left, h.top, h.width, h.height = Pt(-4), Pt(115 if y < 120 else 807), Pt(1447), 0
        else:
            h._element.getparent().remove(h._element)
    for t in s._element.findall("{http://schemas.openxmlformats.org/presentationml/2006/main}timing"):
        s._element.remove(t)
    text(s, 60, 32, 1200, 60, title, 48, PP_ALIGN.CENTER, NAVY, True, 0, name="Title")
    text(s, 1300, 758, 104, 34, str(pos), 27, PP_ALIGN.RIGHT, gap=0, name="Page number")
    return s


def settext(shape, new):
    """Replace text but keep the first run's formatting."""
    p = shape.text_frame.paragraphs
    for q in p[1:]:
        q._p.getparent().remove(q._p)
    for r in p[0].runs[1:]:
        r._r.getparent().remove(r._r)
    p[0].runs[0].text = new


NOTES = {}
# 1 ---------------------------------------------------------------- title
s = src[0]
for h in s.shapes:
    if h.has_text_frame and h.text_frame.text.startswith("Mid"):
        r = h.text_frame.paragraphs[0].runs
        r[0].text, r[1].text = "Final ", "Project Presentation"
        for p in h.text_frame.paragraphs:
            for r in p.runs:
                r.text = r.text.replace("Electronics and Communication", "Electronics and Communication Engineering").replace("Technology,Kota", "Technology, Kota")
    if h.has_text_frame and h.text_frame.text.startswith("Date"):
        h.text_frame.paragraphs[0].runs[0].text = "Date : December 2026"
NOTES[1] = "Introduce the team, the supervisor and the topic in one sentence: we let a small learning table choose the random-access settings of NB-IoT smart meters served by a low-orbit satellite."

# 2 ---------------------------------------------------------------- overview
s = src[1]
items = {"Introduction": "Introduction", "Problem": "Literature and Gap", "Lit": "Methodology", "Research": "Learning Procedure",
         "Proposed": "Simulation Setup", "Simulation": "Results: Nominal Load", "Expected": "Results: Energy", "Summary": "Results: Heavy Load",
         "References": "Conclusion"}
cols = []
for g in s.shapes:
    if g.shape_type == 6:
        for h in g.shapes:
            if h.has_text_frame and h.text_frame.text.strip():
                k = next(k for k in items if h.text_frame.text.strip().startswith(k))
                settext(h, items[k])
                h.text_frame.paragraphs[0].alignment, h.text_frame.word_wrap = PP_ALIGN.LEFT, False
                cols.append((g, h))
for h in s.shapes:
    if h.has_text_frame and h.text_frame.text.startswith("Overview"):
        h.text_frame.paragraphs[0].runs[0].text = "Overview of Project"
for g, h in cols:
    x = g._element.grpSpPr.xfrm
    k = x.ext.cx / x.find("{http://schemas.openxmlformats.org/drawingml/2006/main}chExt").cx
    want = Pt(104 if g.left < Pt(400) else 563)
    h.left = int(x.find("{http://schemas.openxmlformats.org/drawingml/2006/main}chOff").x + (want - g.left) / k) if k else h.left
    if h.text_frame.text == "Introduction":
        h.top += int(Pt(22) / k)
NOTES[2] = "One line only. Say that most of the time goes to the method and the results."

# 3 ---------------------------------------------------------------- problem
s = base(3, "Introduction and Problem")
text(s, 50, 150, 570, 600, ["**Why satellites?**", "- Remote smart meters have no cellular coverage", "- NB-IoT over LEO satellites can reach them", "",
     "**What goes wrong?**", "- Signal changes by about 15 dB in one 6\u20138 minute pass", "- Access settings stay fixed", "",
     "**Objective**", "- Adapt barring, backoff and repetitions every 320 ms, using only what the base station can observe"], 27, gap=6)
pic(s, "causes.png", 650, 150, 750, 560, "Flowchart: three causes of access failure and their remedies")
text(s, 650, 722, 750, 30, "Fig. 1: Why access attempts fail, and what each cause needs", 20, PP_ALIGN.CENTER)
NOTES[3] = "An attempt can fail for three reasons and each needs a different remedy. If the network raises barring when the real problem is a weak signal, it only delays meters. That is why the cause matters."

# 4 ---------------------------------------------------------------- literature
s = base(4, "Literature Review and Gap")
table(s, 60, 140, [330, 250, 330, 410], 58, [
    ["Study", "Channel", "Method", "What it adapts"],
    ["Tello-Oquendo et al. (2018)", "LTE-A, ground", "Analytical", "Barring"],
    ["Jiang et al. (2019)", "NB-IoT, ground", "Q-learning, deep Q", "NPRACH resources"],
    ["Daraseliya et al. (2026)", "NB-IoT, ground", "Classifier + rule", "Transmission probability"],
    ["Chougrani et al. (2022)", "NB-IoT, LEO", "Receiver design", "Nothing (detection only)"],
    ["Chen et al. (2026)", "LEO", "Analytical", "Barring, RACH period"],
    ["Wang et al. (2025)", "NB-IoT, LEO", "Adaptive scheme", "Barring, backoff"],
    ["This work", "NB-IoT, LEO", "Tabular Q-learning", "Barring, backoff, repetitions"]], 23, True)
box(s, 60, 640, 1320, 92, ["**Gap:** no reviewed work learns all three settings together for NB-IoT over LEO satellites,", "and no reviewed learning controller uses the failure cause in its reward"], 27)
NOTES[4] = "Do not read the table. Point to the last column: each work adapts one or two settings. Wang et al. is the closest. The gap refers to the papers we reviewed, not to everything ever published."

# 5 ---------------------------------------------------------------- loop
s = base(5, "Methodology: Closed Control Loop")
pic(s, "loop.png", 40, 140, 830, 590, "Flowchart: closed control loop executed every 320 ms")
text(s, 40, 740, 830, 30, "Fig. 2: Control loop, executed every 320 ms", 20, PP_ALIGN.CENTER)
line(s, 900, 117, 900, 807)
text(s, 930, 160, 460, 580, ["**Observe**", "- Only counters the base station already has", "", "**Estimate**", "- Load and likely failure cause", "",
     "**Decide**", "- Barring, backoff and repetitions together", "", "**Learn**", "- Update one table entry per step"], 27, gap=6)
NOTES[5] = "Walk round the loop once, starting top left. Stress that the controller never sees the true failure cause; it estimates it from idle, detected and collided subcarriers and Msg3 failures."

# 6 ---------------------------------------------------------------- learning
s = base(6, "Methodology: Learning Procedure")
pic(s, "learning.png", 30, 130, 600, 615, "Flowchart: learning and control flow for one satellite pass")
text(s, 30, 760, 600, 30, "Fig. 3: Learning flow for one satellite pass", 20, PP_ALIGN.CENTER)
line(s, 655, 117, 655, 807)
table(s, 685, 150, [140, 560], 92, [
    ["Part", "Design"],
    ["State", "Load, elevation, pass phase, failure cause (108 states)"],
    ["Action", "Barring (5) \u00d7 backoff (4) \u00d7 repetitions (3) = 60 actions"],
    ["Reward", "+ success; \u2212 collisions, misses, timeouts, airtime and waiting"]], 25)
text(s, 685, 560, 700, 190, ["- **Warm start:** pre-trained on 120 passes of other satellites", "- **Light:** the whole table needs only 52 kB"], 27, gap=12)
NOTES[6] = "The reward gives different weights to different failure causes. The warm start matters: one pass has only about 1,140 to 1,530 decisions, too few to learn from zero. Learning rate 0.12, discount 0.9."

# 7 ---------------------------------------------------------------- setup
s = base(7, "Simulation Setup")
text(s, 50, 138, 660, 40, "**Simulator**", 30)
table(s, 50, 190, [250, 410], 62, [
    ["Item", "Value"],
    ["Orbit", "Real Sateliot TLEs, about 577 km"],
    ["Link budget", "3GPP TR 38.821, Set-4"],
    ["Detection", "Fitted to 3GPP TS 36.104"],
    ["Meters", "1000 per pass (200\u20135000 tested)"],
    ["Traffic", "70 % periodic, 30 % alarm burst"],
    ["Test", "14 passes \u00d7 10 seeds = 140 runs"]], 24)
line(s, 745, 117, 745, 700)
text(s, 775, 138, 620, 40, "**Compared with**", 30)
text(s, 775, 190, 620, 500, ["**B1** Fixed terrestrial setting", "**B2** Static satellite-aware setting", "**B3** Q-table trained on a ground channel", "**B4** Hand-written heuristic",
     "**B5** Best of all 60 fixed settings, chosen on the test passes (reference only)", "",
     "**Measured**", "- Meters served within 10 s", "- Preamble airtime per served meter (energy)"], 27, gap=9)
line(s, -4, 700, 1443, 700)
text(s, 50, 728, 1230, 40, "**Fair test:** every scheme sees the same passes, meters and traffic. All results reproduced in a full re-run.", 26)
NOTES[7] = "B5 is tuned on the test passes themselves, so it is an upper reference for a fixed setting, not something an operator could deploy. The whole campaign was re-run and every result file matched."

# 8 ---------------------------------------------------------------- nominal
s = base(8, "Results: Nominal Load (1000 Meters)")
pic(s, "nominal.png", 30, 130, 1380, 415, "Bar charts: meters served within 10 s and preamble airtime for six schemes")
text(s, 30, 552, 1380, 30, "Fig. 4: Average of 140 runs, with 95 % confidence intervals", 20, PP_ALIGN.CENTER)
for i, (a, b) in enumerate((("+5.0 points vs B1", "more meters served in time"), ("Equal to B2", "with 9 % less airtime and 3.9 points fewer dropped meters"),
                            ("\u22126.1 and \u22127.7 vs B4, B5", "which use about 60 % more airtime"))):
    box(s, 50 + i * 450, 600, 425, 130, ["**" + a + "**", b], 25)
text(s, 50, 752, 1230, 36, "B3 is 1.3 points better than our controller at this load", 25, PP_ALIGN.CENTER)
NOTES[8] = "Say it plainly: at normal load the controller matches the static setting and saves airtime; it is not the best in success rate. The 0.5 point lead over B2 is not significant over the 14 passes (p = 0.08). B3, trained on a ground channel, is slightly better here."

# 9 ---------------------------------------------------------------- tradeoff
s = base(9, "Results: Success against Energy")
pic(s, "tradeoff.png", 30, 135, 880, 600, "Scatter chart: served within 10 s against airtime for 60 fixed settings and the main schemes")
text(s, 30, 745, 880, 30, "Fig. 5: 60 fixed settings and the main schemes (28 runs each)", 20, PP_ALIGN.CENTER)
line(s, 935, 117, 935, 807)
text(s, 965, 170, 430, 570, ["**What it shows**", "- No fixed setting beats our controller on both success and airtime", "- B4 and B5 gain success by spending more energy", "",
     "**What helped**", "- Cause-aware reward: about +1.5 points", "- Pre-training: +6.1 points"], 27, gap=12)
NOTES[9] = "Up and to the left is better. The nearest fixed setting gives 0.35 points more for 6.8 % more airtime. B3 sits slightly above and to the left of our point; admit it if asked. The cause benefit comes through the reward, not through the extra state."

# 10 --------------------------------------------------------------- load
s = base(10, "Results: Heavy Load")
pic(s, "load.png", 30, 135, 880, 600, "Line chart: served within 10 s against meters per pass for five schemes")
text(s, 30, 745, 880, 30, "Fig. 6: Average over three signal-loss levels (48 runs per point)", 20, PP_ALIGN.CENTER)
line(s, 935, 117, 935, 807)
text(s, 965, 170, 430, 570, ["**At 3\u20135 times the load**", "- The order reverses: our controller leads B4 and B5 by 4.4\u20138.1 points", "- Many repetitions overload the channel for B4 and B5", "",
     "**Limit**", "- A fixed setting re-tuned for the heavy load is still better, but the load must be known in advance"], 27, gap=12)
NOTES[10] = "This is the main strength: robustness when the load is not known. Against B2 the lead is clear only at 5000 meters (+4.5 points). With outdoor meters, a fixed setting re-tuned for 3000 or 5000 meters beats us by 3.8 and 9.4 points."

# 11 --------------------------------------------------------------- conclusion
s = base(11, "Conclusion and Future Work")
for x, t, l in ((50, "Conclusion", ["- Matches the static setting with **9 % less airtime** and fewer dropped meters", "- Leads the heuristic and the best fixed setting by **4.4\u20138.1 points** at 3\u20135 times the load",
                                     "- Uses only observable counters and a **52 kB** table"]),
                (735, "Future Work", ["- Slower control loop: real networks update these settings less often than every 320 ms", "- Finer load levels to close the heavy-load gap",
                                      "- Several satellites and handover", "- Test on hardware with real meter data"])):
    box(s, x, 170, 655, 400, "")
    text(s, x + 30, 200, 595, 45, t, 34, PP_ALIGN.CENTER, bold=True)
    text(s, x + 30, 265, 595, 290, l, 29, gap=16)
box(s, 50, 640, 1340, 90, "**In short:** an energy-saving choice when the load is not known in advance, not the best setting in every case", 28)
NOTES[11] = "Simulation only: one ground site and one satellite in view. The 320 ms update is the assumption most likely to be questioned; answer that the slow part (repetitions) can follow the system-information rate while barring and backoff stay fast."

# 12 --------------------------------------------------------------- references
s = base(12, "References")
text(s, 50, 140, 1340, 500, [
    "[1] L. Tello-Oquendo et al., \u201cPerformance Analysis and Optimal Access Class Barring Parameter Configuration in LTE-A Networks With Massive M2M Traffic,\u201d IEEE Trans. Veh. Technol., 67(4), 2018.",
    "[2] N. Jiang et al., \u201cReinforcement Learning for Real-Time Optimization in NB-IoT Networks,\u201d IEEE J. Sel. Areas Commun., 37(6), 2019.",
    "[3] H. Chougrani et al., \u201cNB-IoT Random Access for Nonterrestrial Networks: Preamble Detection and Uplink Synchronization,\u201d IEEE Internet Things J., 9(16), 2022.",
    "[4] S. Wang et al., \u201cPerformance Evaluation of Dual Strategies for Enhancing NB-IoT Access in NTN,\u201d Proc. IEEE WCNC, 2025.",
    "[5] A. Daraseliya et al., \u201cPerformance of the Novel Reactive Access-Barring Scheme for NB-IoT Systems Based on the Machine Learning Inference,\u201d Sensors, 26(2), 636, 2026.",
    "[6] Y.-W. Chen et al., \u201cChannel-Aware Access and RACH Enhancement for Efficient LEO Satellite IoT,\u201d IEEE Internet Things J., 13(11), 2026.",
    "[7] 3GPP, TR 38.821, \u201cSolutions for NR to Support Non-Terrestrial Networks (NTN),\u201d V16.1.0, 2021."], 23, gap=9)
text(s, 50, 690, 1340, 80, "Thank You!!", 60, PP_ALIGN.CENTER, bold=True, gap=0)
NOTES[12] = "Thank the panel and invite questions. The full list of 33 references is in the report."

ids = prs.slides._sldIdLst
el = list(ids)
for e in el:
    ids.remove(e)
for k in ORDER:
    ids.append(el[k - 1])
for i, s in enumerate(prs.slides, 1):
    s.notes_slide.notes_text_frame.text = NOTES[i]
prs.core_properties.title = "Final Project Presentation"
prs.save(os.path.join(ROOT, "final_presentation.pptx"))
