from io import BytesIO
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Image as ReportImage, Paragraph, SimpleDocTemplate, Spacer, Table

LUNG_LABELS = {"Atelectasis", "Consolidation", "Infiltration", "Pneumothorax", "Edema", "Emphysema", "Fibrosis", "Effusion", "Pneumonia", "Pleural Thickening", "Nodule", "Mass", "Lung Lesion", "Lung Opacity"}
CARDIAC_LABELS = {"Cardiomegaly", "Enlarged Cardiomediastinum"}
BONE_LABELS = {"Fracture", "Musculoskeletal abnormality"}


def specialty_for(labels: list[str]) -> str:
    values = set(labels)
    if values & CARDIAC_LABELS:
        return "Cardiology"
    if values & BONE_LABELS:
        return "Orthopedics"
    if values & LUNG_LABELS:
        return "Pulmonology"
    return "Specialty recommendation unavailable. Please consult a qualified medical professional."


def observation_text(predictions) -> str:
    positives = [p for p in predictions if p.is_positive]
    if not positives:
        return "No supported finding exceeded its documented operating threshold. This does not exclude disease."
    if any(p.label == "Musculoskeletal abnormality" for p in positives):
        signal = next(p for p in positives if p.label == "Musculoskeletal abnormality")
        return (
            f"The model produced a threshold-positive musculoskeletal abnormality signal "
            f"({signal.score:.1%}). This binary signal does not identify a specific diagnosis "
            "and cannot distinguish fracture, hardware, degenerative change, lesion, or subluxation. "
            "It is not a confirmed clinical finding."
        )
    findings = ", ".join(f"{p.label} ({p.score:.1%})" for p in sorted(positives, key=lambda p: p.score, reverse=True))
    return f"The model produced threshold-positive signals for: {findings}. These are model outputs, not confirmed clinical findings."


def render_pdf(study, report, predictions, reviewer_name: str | None, visualization_path=None) -> bytes:
    buf = BytesIO()
    styles = getSampleStyleSheet()
    doc = SimpleDocTemplate(buf, pagesize=A4, title=f"Preliminary report {study.reference_number}")
    story = [Paragraph("AI-Generated Preliminary Report – Not a Confirmed Diagnosis", styles["Title"]), Spacer(1, 12)]
    is_chest = study.body_part == "chest"
    model_name = (
        "TorchXRayVision DenseNet121 / densenet121-res224-all"
        if is_chest
        else "Local MURA DenseNet169 / abnormality signal"
    )
    story.append(Table([["Study reference", study.reference_number], ["Analysis date", study.updated_at.isoformat()], ["Modality", study.modality], ["Body part", study.body_part.replace("_", " ").title()], ["Model", model_name], ["Status", study.review_status.value], ["Reviewing doctor", reviewer_name or "Not reviewed"]], colWidths=[130, 360]))
    story += [Spacer(1, 16), Paragraph("Preliminary observations", styles["Heading2"]), Paragraph(report.observations, styles["BodyText"]), Spacer(1, 12)]
    data = [["Finding", "Score", "Threshold", "Flag"]] + [[p.label, f"{p.score:.3f}", f"{p.threshold:.3f}", "Positive" if p.is_positive else "Below threshold"] for p in predictions]
    story += [Paragraph("Model outputs", styles["Heading2"]), Table(data, repeatRows=1), Spacer(1, 12), Paragraph("Suggested specialty", styles["Heading2"]), Paragraph(report.specialty, styles["BodyText"]), Spacer(1, 12)]
    if visualization_path:
        story += [Paragraph("Model-influence overlay", styles["Heading2"]), ReportImage(str(visualization_path), width=300, height=300), Spacer(1, 12)]
    story += [Paragraph("Limitations", styles["Heading2"]), Paragraph("For research and educational decision support only. This system is not a medical device, does not establish a diagnosis, and may miss or misclassify findings. Grad-CAM indicates model influence rather than exact lesion boundaries. A qualified clinician must interpret the original study in clinical context.", styles["BodyText"])]
    doc.build(story)
    return buf.getvalue()

