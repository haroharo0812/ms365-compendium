# -*- coding: utf-8 -*-
"""index.html -> PDF（目次ページ番号・ページ番号スタンプ・しおり付き）"""
import re, io, os, subprocess, sys, html as htmlmod

BASE = os.path.dirname(os.path.abspath(__file__))
CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
SRC = os.path.join(BASE, "index.html")
WORK = os.path.join(BASE, "_render.html")
OUT_TMP = os.path.join(BASE, "pass2.pdf")
FINAL = os.path.join(BASE, "Microsoft365_統合ナレッジ集大成.pdf")


def norm(s):
    s = re.sub(r"<[^>]+>", "", s)
    s = htmlmod.unescape(s)
    return re.sub(r"\s+", "", s)


def render(src, out):
    subprocess.run(
        [CHROME, "--headless", "--disable-gpu", "--no-sandbox",
         "--virtual-time-budget=25000", "--no-pdf-header-footer",
         "--print-to-pdf=" + out, "file:///" + src.replace("\\", "/")],
        capture_output=True)
    if not os.path.exists(out):
        raise SystemExit("render failed: " + out)


def main():
    src = open(SRC, encoding="utf-8").read()

    # 1) 見出し（id 付き h1/h2）を抽出
    heads = []  # (ref, level, text)
    for m in re.finditer(r'<h([12])\s+id="([^"]+)"[^>]*>(.*?)</h\1>', src, flags=re.S):
        heads.append((m.group(2), int(m.group(1)), norm(m.group(3))))

    # 2) 1パス目レンダリング
    render(SRC, os.path.join(BASE, "pass1.pdf"))

    import pymupdf
    doc = pymupdf.open(os.path.join(BASE, "pass1.pdf"))
    pages = [re.sub(r"\s+", "", doc[i].get_text()) for i in range(doc.page_count)]
    ntoc = 0
    for i, t in enumerate(pages[:6]):
        if "目次" in t or "第I部" in t and i < 4:
            ntoc = i
    start = ntoc + 1  # 目次の次ページから本文
    doc.close()

    pno = {}
    for ref, lv, txt in heads:
        for i in range(start, len(pages)):
            if txt and txt in pages[i]:
                pno[ref] = i + 1
                break

    # 3) 目次にページ番号を差し込んで2パス目
    def repl(m):
        ref = m.group(1)
        return '<span class="pno" data-ref="%s">%s</span>' % (ref, pno.get(ref, "—"))

    src2 = re.sub(r'<span class="pno" data-ref="([^"]+)">[^<]*</span>', repl, src)
    open(WORK, "w", encoding="utf-8").write(src2)
    render(WORK, OUT_TMP)

    # 4) ページ番号スタンプ ＋ しおり
    from pypdf import PdfReader, PdfWriter
    from reportlab.pdfgen import canvas
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont

    fontname = "Helvetica"
    for cand in [r"C:\Windows\Fonts\YuGothM.ttc", r"C:\Windows\Fonts\meiryo.ttc",
                 r"C:\Windows\Fonts\msgothic.ttc"]:
        if os.path.exists(cand):
            try:
                pdfmetrics.registerFont(TTFont("JP", cand, subfontIndex=0))
                fontname = "JP"
                break
            except Exception:
                pass

    reader = PdfReader(OUT_TMP)
    total = len(reader.pages)
    writer = PdfWriter()
    W, H = A4
    for i, page in enumerate(reader.pages):
        if i > 0:
            buf = io.BytesIO()
            c = canvas.Canvas(buf, pagesize=(W, H))
            c.setFont(fontname, 7.5)
            c.setFillColorRGB(0.35, 0.42, 0.49)
            c.drawCentredString(W / 2, 24, "%d / %d" % (i + 1, total))
            c.setFont(fontname, 6.5)
            c.drawString(42, 24, "Microsoft 365 統合ナレッジ集大成")
            c.drawRightString(W - 42, 24, "2026-09-08")
            c.setStrokeColorRGB(0.79, 0.83, 0.87)
            c.setLineWidth(0.4)
            c.line(42, 33, W - 42, 33)
            c.save()
            buf.seek(0)
            page.merge_page(PdfReader(buf).pages[0])
        writer.add_page(page)

    parent = None
    for ref, lv, txt in heads:
        p = pno.get(ref)
        if not p:
            continue
        title = next((t for r, l, t in heads if r == ref), ref)
        # 元テキスト（空白除去前）を再取得
        m = re.search(r'<h[12]\s+id="%s"[^>]*>(.*?)</h[12]>' % re.escape(ref), src, flags=re.S)
        title = re.sub(r"\s+", " ", htmlmod.unescape(re.sub(r"<[^>]+>", "", m.group(1)))).strip() if m else ref
        if lv == 1:
            parent = writer.add_outline_item(title, p - 1)
        else:
            writer.add_outline_item(title, p - 1, parent=parent)

    with open(FINAL, "wb") as f:
        writer.write(f)
    print("pages:", total)
    print("mapped:", len(pno), "/", len(heads))
    print("out:", FINAL)


if __name__ == "__main__":
    main()
