"""Flat vector plates. All coordinates are in a shared integer design grid."""
from html import escape

INK = "#102e38"
PAPER = "#ffffff"
GREEN = "#0f685a"
MINT = "#92d9ba"
GOLD = "#ffba62"
CORAL = "#ff916e"
LILAC = "#b3bbf1"
PALE = "#dee7e4"

MARK = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 96 96">
<title>veyrit</title>
<polygon points="10,16 30,16 50,57 68,22 84,33 58,82 41,82" fill="{INK}"/>
<polygon points="52,12 69,12 49,49 41,32" fill="{GREEN}"/>
</svg>
"""


class Plate:
    def __init__(self, background):
        self.shapes = []
        self.rect(0, 0, 960, 600, background, 0)
        for x in (40, 920):
            for y in (40, 448):
                self.line(x - 10, y, x + 10, y, 2, "#768e89")
                self.line(x, y - 10, x, y + 10, 2, "#768e89")

    def rect(self, x, y, w, h, fill=PAPER, stroke=4, radius=0):
        self.shapes.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{radius}" '
                           f'fill="{fill}" stroke="{INK}" stroke-width="{stroke}"/>')

    def circle(self, x, y, r, fill=PAPER, stroke=4):
        self.shapes.append(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{fill}" '
                           f'stroke="{INK}" stroke-width="{stroke}"/>')

    def line(self, x, y, end_x, end_y, width=4, color=INK):
        self.shapes.append(f'<line x1="{x}" y1="{y}" x2="{end_x}" y2="{end_y}" '
                           f'stroke="{color}" stroke-width="{width}" stroke-linecap="round"/>')

    def poly(self, points, fill, stroke=4):
        self.shapes.append(f'<polygon points="{points}" fill="{fill}" stroke="{INK}" '
                           f'stroke-width="{stroke}" stroke-linejoin="round"/>')

    def arrow(self, x, y, end):
        self.line(x, y, end, y)
        self.line(end - 13, y - 12, end, y)
        self.line(end - 13, y + 12, end, y)

    def tick(self, x, y, r=36):
        self.circle(x, y, r, GREEN)
        self.line(x - 16, y, x - 4, y + 12, 7, PAPER)
        self.line(x - 4, y + 12, x + 18, y - 13, 7, PAPER)

    def panel(self, x, y, w, h, color=MINT):
        self.rect(x + 9, y + 10, w, h, INK, 4, 14)
        self.rect(x, y, w, h, PAPER, 4, 14)
        self.rect(x + 16, y + 16, w - 32, 36, color, 0, 6)
        for i in range(3):
            self.circle(x + 34 + 18 * i, y + 34, 4, INK, 0)

    def rows(self, x, y, count, width, gap=38, color=PALE):
        for i in range(count):
            top = y + gap * i
            self.rect(x, top, width, 24, color, 0, 4)
            self.line(x + 12, top + 12, x + width // 3, top + 12)
            self.line(x + width - 48, top + 12, x + width - 12, top + 12)

    def bars(self, x, y, heights):
        for i, height in enumerate(heights):
            self.rect(x + i * 42, y - height, 29, height, (MINT, GREEN, GOLD)[i % 3], 3)
        self.line(x - 10, y, x + len(heights) * 42, y)

    def finish(self, labels):
        self.line(30, 486, 930, 486, 2)
        self.arrow(313, 542, 343)
        self.arrow(617, 542, 647)
        for x, label in zip((176, 480, 784), labels, strict=True):
            self.shapes.append(f'<text x="{x}" y="551" text-anchor="middle" font-family="monospace" '
                               f'font-size="25" font-weight="bold" fill="{INK}">{escape(label)}</text>')
        body = "\n".join(self.shapes)
        return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 960 600">\n{body}\n</svg>\n'


def reconciliation():
    p = Plate("#dcefe8")
    for x, color in ((122, MINT), (594, GOLD)):
        p.panel(x, 80, 244, 316, color)
        p.rows(x + 24, 158, 5, 196, 43)
    for a, b in ((170, 213), (213, 170), (342, 342)):
        p.line(342, a, 618, b)
        p.circle(342, a, 7, MINT, 3)
        p.circle(618, b, 7, GOLD, 3)
    p.tick(480, 192)
    p.rect(145, 248, 198, 60, GOLD, 3, 6)
    p.rect(617, 248, 198, 60, GOLD, 3, 6)
    for x in (162, 634):
        p.line(x, 278, x + 48, 278, 6)
        p.line(x + 118, 278, x + 163, 278, 6)
    p.line(343, 278, 617, 278)
    p.circle(480, 278, 30, PAPER)
    for y in (270, 286):
        p.line(468, y, 492, y, 5)
    p.line(465, 297, 495, 259, 5)
    return p.finish(("TWO CSVs", "USD CENTS", "XLSX"))


def invoices():
    p = Plate("#f5e8d6")
    p.poly("159,70 359,70 422,133 422,413 159,413", INK)
    p.poly("148,60 348,60 411,123 411,403 148,403", PAPER)
    p.poly("348,60 348,123 411,123", GOLD)
    p.rect(176, 93, 66, 36, GREEN, 0)
    p.line(176, 151, 279, 151)
    p.rows(176, 188, 3, 207)
    p.line(176, 315, 383, 315)
    p.rect(279, 336, 104, 34, GOLD, 3)
    p.line(411, 238, 620, 238)
    p.line(620, 141, 620, 335)
    for y in (141, 335):
        p.arrow(620, y, 693)
    p.poly("523,162 599,238 523,314 447,238", MINT)
    for y in (224, 252):
        p.line(498, y, 548, y, 8)
    p.tick(771, 141, 56)
    p.circle(771, 335, 56, GOLD)
    p.line(771, 307, 771, 339, 10)
    p.circle(771, 360, 6, INK, 0)
    return p.finish(("TEXT / PDF", "TAX CHECK", "ROUTING"))


def operations():
    p = Plate("#e1e9f7")
    for i, color in enumerate((LILAC, GOLD, MINT, CORAL)):
        y = 69 + i * 94
        p.rect(127, y, 160, 64, PAPER, 4, 10)
        p.rect(144, y + 16, 32, 32, color, 3, 3)
        p.line(194, y + 25, 265, y + 25)
        p.line(194, y + 40, 232, y + 40)
        p.line(287, y + 32, 359, y + 32)
    p.line(359, 101, 359, 383)
    p.arrow(359, 242, 422)
    p.panel(444, 81, 390, 313, LILAC)
    p.bars(494, 354, (63, 121, 88, 145, 102, 164, 183))
    p.tick(799, 365, 49)
    return p.finish(("FOUR FEEDS", "SQLite", "SNAPSHOT"))


def connector():
    p = Plate("#e1eee5")
    for y, color in ((104, MINT), (272, GOLD)):
        p.panel(112, y, 223, 114, color)
        p.line(140, y + 81, 189, y + 81)
        p.line(213, y + 81, 296, y + 81)
        p.line(344, y + 56, 490, 244)
    p.arrow(570, 244, 660)
    for y in (120, 213, 306):
        p.rect(689, y, 158, 74, PAPER, 4, 12)
        p.circle(718, y + 37, 11, MINT)
        p.line(754, y + 37, 819, y + 37, 6)
    p.poly("513,86 627,136 611,289 572,344 513,391 454,344 415,289 399,136", INK)
    p.poly("504,76 618,126 602,279 563,334 504,381 445,334 406,279 390,126", GREEN)
    p.circle(504, 196, 36, PAPER)
    p.poly("492,220 516,220 528,281 480,281", PAPER, 0)
    return p.finish(("TWO TOOLS", "POLICY", "READ ONLY"))


def cleaner():
    p = Plate("#f4e3da")
    p.panel(110, 96, 279, 283, CORAL)
    p.rows(132, 168, 5, 235)
    p.arrow(398, 238, 564)
    p.poly("432,175 526,175 493,231 493,291 466,306 466,231", GOLD)
    p.panel(583, 96, 259, 283)
    for i in range(5):
        y = 168 + i * 38
        p.rect(605, y, 215, 24, PALE, 0, 4)
        for j in range(5):
            p.circle(621 + 18 * j, y + 12, 6, GREEN, 0)
        p.line(755, y + 12, 802, y + 12)
    return p.finish(("CSV / XLSX", "RULES", "RECEIPT"))


def bridge():
    p = Plate("#dbeeea")
    p.rect(118, 164, 245, 163, INK, 4, 12)
    p.rect(108, 154, 245, 163, PAPER, 4, 12)
    p.poly("112,159 349,159 230,255", GOLD)
    p.circle(230, 245, 21, CORAL)
    p.panel(621, 109, 211, 253)
    p.rows(642, 184, 4, 169)
    p.tick(810, 338, 49)
    p.arrow(394, 205, 582)
    p.line(582, 275, 394, 275)
    p.line(407, 263, 394, 275)
    p.line(407, 287, 394, 275)
    for x, y in ((225, 95), (729, 415)):
        p.line(x, y, 487, y)
        p.circle(x, y, 11, MINT)
        p.circle(487, y, 11, GOLD)
    return p.finish(("PUSH/POLL", "QUEUE", "RETRY KEY"))


def reporting():
    p = Plate("#e8e5f4")
    for i, color in enumerate((MINT, LILAC, GOLD)):
        x, y = 117 + i * 220, 60 + i * 32
        p.panel(x, y, 273, 294, color)
        if i == 0:
            p.rows(x + 20, y + 72, 5, 190)
        elif i == 1:
            for row in range(5):
                for col in range(4):
                    p.rect(x + 22 + col * 48, y + 73 + row * 39, 40, 30,
                           LILAC if col == 0 or row == 4 else PALE, 0)
        else:
            p.bars(x + 36, y + 252, (45, 78, 134, 89, 155))
    return p.finish(("LEDGER", "VARIANCE", "BOARD PACK"))


def quality():
    p = Plate("#f2ead4")
    p.panel(124, 85, 428, 305, GOLD)
    for y in (162, 274):
        for x in (150, 349):
            p.rect(x, y, 177, 91, PALE, 0, 5)
            for i in range(4):
                p.rect(x + 10 + i * 41, y + 12, 32, 67, MINT if i == 0 else PAPER, 2)
    p.line(560, 242, 743, 242)
    p.line(735, 311, 838, 411, 44)
    p.circle(666, 222, 141, GREEN)
    p.circle(666, 222, 113)
    p.bars(606, 276, (54, 114, 82))
    return p.finish(("CSV TABLES", "BASELINE", "QA VERDICT"))


POSTERS = (reconciliation, invoices, operations, connector, cleaner, bridge, reporting, quality)
