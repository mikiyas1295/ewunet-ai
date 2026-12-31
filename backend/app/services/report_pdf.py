"""PDF report. Contains results and limitations only: the uploaded image/video is never embedded.
Note: the built-in PDF fonts cannot draw Amharic; Amharic reports need an Ethiopic font (Phase 3)."""
import io
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.graphics.barcode import qr
from reportlab.graphics.shapes import Drawing
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.inference import interpretation as I
from app.models import Analysis, AnalysisKind

TITLES = {AnalysisKind.image: "Deepfake analysis (image)", AnalysisKind.video: "Deepfake analysis (video, sampled frames)",
          AnalysisKind.receipt: "Receipt visual-tampering analysis"}
LABEL_TEXT = {I.LIKELY_AUTHENTIC: "Likely authentic", I.SUSPICIOUS: "Suspicious", I.LIKELY_MANIPULATED: "Likely manipulated",
              I.INCONCLUSIVE: "Inconclusive", I.R_INDICATORS: "Suspicious indicators detected", I.R_NONE: "No strong indicators detected"}


def build_pdf(a: Analysis, verify_url: str | None = None) -> bytes:
    ss = getSampleStyleSheet()
    small = ParagraphStyle("small", parent=ss["BodyText"], fontSize=8.5, leading=11, textColor=colors.HexColor("#444444"))
    body = ss["BodyText"]
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm, topMargin=18 * mm, bottomMargin=18 * mm,
                            title="Ewunet AI analysis report", author="Ewunet AI")
    p = a.prediction
    done = [Paragraph("Ewunet AI", ss["Title"]), Paragraph(TITLES[a.kind], ss["Heading2"]), Spacer(1, 4)]
    rows = [["Result", LABEL_TEXT.get(p.label, p.label) if p else "No result"],
            ["Meaning", I.PLAIN.get(p.label, "") if p else f"Analysis {a.status.value}"],
            ["Model", f"{a.model_key} / {a.model_version}"],
            ["Analysed", a.completed_at.strftime("%Y-%m-%d %H:%M UTC") if a.completed_at else "-"],
            ["Reference", str(a.id)],
            ["File name", a.original_name]]
    if a.provider:
        rows.insert(2, ["Provider selected", {"cbe": "Commercial Bank of Ethiopia", "telebirr": "Telebirr"}[a.provider]])
    if p and p.score is not None:
        rows.insert(2, ["Raw model score", f"{p.score:.4f} (decision threshold {p.threshold:.4f}). Not a probability."])
    t = Table([[Paragraph(f"<b>{escape(k)}</b>", body), Paragraph(escape(str(v)), body)] for k, v in rows], colWidths=[40 * mm, 130 * mm])
    t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LINEBELOW", (0, 0), (-1, -1), 0.25, colors.lightgrey)]))
    done += [t, Spacer(1, 10)]

    if a.kind == AnalysisKind.video and p:
        d = p.details
        done.append(Paragraph("Video summary", ss["Heading3"]))
        vr = [["Frames sampled / scored", f"{d.get('frames_sampled')} / {d.get('frames_scored')}"],
              ["Skipped (no face found)", str(d.get("frames_skipped_no_face"))],
              ["Share of frames over strict threshold", f"{d.get('share_flagged', 0):.0%}"],
              ["Longest run of flagged frames", str(d.get("longest_flagged_run", 0))],
              ["Suspicious timestamps (s)", ", ".join(str(x) for x in d.get("suspicious_timestamps", [])) or "none"]]
        vt = Table([[Paragraph(escape(k), body), Paragraph(escape(v), body)] for k, v in vr], colWidths=[75 * mm, 95 * mm])
        vt.setStyle(TableStyle([("LINEBELOW", (0, 0), (-1, -1), 0.25, colors.lightgrey)]))
        done += [vt, Spacer(1, 4), Paragraph(escape("Method: " + str(d.get("method", ""))), small), Spacer(1, 8)]
    if a.kind == AnalysisKind.receipt and p and p.details.get("regions"):
        done += [Paragraph(f"{len(p.details['regions'])} region(s) of the image were flagged by the model.", body), Spacer(1, 6)]

    done.append(Paragraph("Important limitations", ss["Heading3"]))
    notes = {AnalysisKind.image: [I.DEEPFAKE_NOTE], AnalysisKind.video: [I.DEEPFAKE_NOTE, I.VIDEO_NOTE], AnalysisKind.receipt: [I.RECEIPT_NOTE]}[a.kind]
    for n in notes + [I.DISCLAIMER]:
        done += [Paragraph(escape(n), body), Spacer(1, 4)]
    done.append(Paragraph("The uploaded file is not included in this report.", small))
    if verify_url:
        code = qr.QrCodeWidget(verify_url)
        x0, y0, x1, y1 = code.getBounds()
        size = 32 * mm
        box = Drawing(size, size, transform=[size / (x1 - x0), 0, 0, size / (y1 - y0), 0, 0])
        box.add(code)
        done += [Spacer(1, 6 * mm), Paragraph("Scan to verify this result. The link shows the verdict only and expires in 30 days.", getSampleStyleSheet()["Normal"]), box]
    doc.build(done)
    return buf.getvalue()
