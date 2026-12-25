from io import BytesIO
from urllib.parse import urlsplit
import qrcode
from flask import current_app
from reportlab.lib.pagesizes import landscape, A4
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen.canvas import Canvas

def verification_url(identifier):
    return f'{current_app.config["FRONTEND_URL"]}/verify?id={identifier}'

def qr_image(url):
    data = BytesIO()
    qrcode.make(url).save(data, format="PNG")
    data.seek(0)
    return data

def render(cert, institution, student, date, demo=False):
    data = BytesIO()
    width, height = landscape(A4)
    pdf = Canvas(data, pagesize=(width, height))
    pdf.setTitle("CertiChain credential")
    pdf.setSubject(f"CertiChain ID {cert.id}")
    url = verification_url(cert.id)
    pdf.setFillColor("#f8fbfa")
    pdf.rect(0, 0, width, height, fill=1, stroke=0)
    pdf.setStrokeColor("#17816b")
    pdf.setLineWidth(3)
    pdf.rect(24, 24, width-48, height-48)
    pdf.setLineWidth(0.8)
    pdf.rect(33, 33, width-66, height-66)
    pdf.setFillColor("#143047")
    pdf.circle(width/2, height-92, 25, fill=1, stroke=0)
    pdf.setFillColor("#ffffff")
    pdf.setFont("Helvetica-Bold", 14)
    pdf.drawCentredString(width/2, height-97, "CC")
    def centered(value, y, size, color="#143047", font="Helvetica"):
        size = min(size, size * (width-130) / max(1, pdf.stringWidth(value, font, size)))
        pdf.setFillColor(color)
        pdf.setFont(font, size)
        pdf.drawCentredString(width/2, y, value)
    centered(institution.name, 452, 19, font="Helvetica-Bold")
    centered(institution.university, 425, 13)
    centered("DEMO CERTIFICATE" if demo else "CERTIFICATE OF COMPLETION", 372, 29, "#17816b", "Times-Bold")
    centered("This credential is awarded to", 332, 13)
    centered(student.user.name, 290, 35, font="Times-Bold")
    centered(f"{cert.course}  |  {cert.branch}", 253, 17)
    centered(f"Roll {student.roll}   /   CGPA {cert.cgpa}   /   Class of {cert.year}", 225, 13)
    centered(f"Document date {date:%d %B %Y}  |  Authorized issuer {institution.name}", 175, 11)
    centered(f"Issuer wallet {cert.issuer}", 151, 10)
    pdf.drawImage(ImageReader(qr_image(url)), width-139, 63, 88, 88)
    pdf.linkURL(url, (width-139, 63, width-51, 151), relative=0)
    pdf.setFont("Helvetica", 9)
    pdf.drawString(55, 105, f"Verify at {urlsplit(url).netloc}/verify")
    pdf.drawString(55, 83, cert.id)
    pdf.showPage()
    pdf.save()
    return data.getvalue()
