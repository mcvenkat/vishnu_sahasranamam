from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import letter

def generate_page_pdf(words, meanings, page, grid):
    filename = f"page_{page}.pdf"
    c = canvas.Canvas(filename, pagesize=letter)

    c.setFont("Helvetica-Bold", 16)
    c.drawString(30, 760, f"Vishnu Sahasranama Word Search — Page {page}")

    c.setFont("Helvetica", 10)

    y = 720
    for i, (w, m) in enumerate(zip(words, meanings)):
        c.drawString(30, y, f"{i+1}. {w} — {m}")
        y -= 12

    y = 400
    c.setFont("Courier", 12)
    for row in grid:
        c.drawString(30, y, " ".join(row))
        y -= 12

    c.save()
    return filename
