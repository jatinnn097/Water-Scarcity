import io
from datetime import datetime
from reportlab.graphics.charts.barcharts import VerticalBarChart
from reportlab.graphics.shapes import Drawing, String
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from config import MONTH_NAMES


RISK_HEX = {
    "Low": colors.HexColor("#059669"),
    "Moderate": colors.HexColor("#D97706"),
    "High": colors.HexColor("#EA580C"),
    "Critical": colors.HexColor("#DC2626"),
}


def generate_prediction_pdf(payload: dict, historical_summary: list[dict]) -> bytes:
    """
    Generate a clean multi-section PDF report for a water scarcity prediction.
    """
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        rightMargin=40,
        leftMargin=40,
        topMargin=36,
        bottomMargin=36,
        title="AquaPredict Water Scarcity Prediction Report",
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "AquaTitle",
        parent=styles["Heading1"],
        fontSize=19,
        leading=23,
        textColor=colors.HexColor("#0F172A"),
        spaceAfter=4,
    )
    subtitle_style = ParagraphStyle(
        "AquaSub",
        parent=styles["Normal"],
        fontSize=10,
        textColor=colors.HexColor("#475569"),
        spaceAfter=14,
    )
    section_style = ParagraphStyle(
        "AquaSection",
        parent=styles["Heading2"],
        fontSize=12.5,
        leading=16,
        textColor=colors.HexColor("#0369A1"),
        spaceBefore=12,
        spaceAfter=6,
    )
    body_style = ParagraphStyle(
        "AquaBody",
        parent=styles["Normal"],
        fontSize=9.5,
        leading=13.5,
        textColor=colors.HexColor("#1E293B"),
    )

    state = payload.get("state", "Unknown")
    district = payload.get("district", "Unknown")
    year = int(payload.get("year", 2026))
    month = int(payload.get("month", 1))
    month_label = MONTH_NAMES[(month - 1) % 12]
    inputs = payload.get("inputs", {})
    result = payload.get("result", {})
    models = result.get("models", {})
    consensus = result.get("consensus", {})
    shap_drivers = result.get("shap_drivers", [])
    recommendations = result.get("recommendations", [])

    story = []

    # Header
    story.append(Paragraph("AquaPredict — Smart Water Scarcity Prediction Report", title_style))
    story.append(
        Paragraph(
            f"Region: <b>{district}, {state}</b> &nbsp;|&nbsp; Forecast Period: <b>{month_label} {year}</b> &nbsp;|&nbsp; Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}",
            subtitle_style,
        )
    )

    # Consensus Risk Banner Table
    risk_cat = consensus.get("risk_category", "Moderate")
    risk_color = RISK_HEX.get(risk_cat, colors.HexColor("#0369A1"))
    banner_data = [[
        Paragraph(f"<b>RISK CLASSIFICATION: {risk_cat.upper()}</b>", ParagraphStyle("Banner", fontSize=11, textColor=colors.white)),
        Paragraph(f"<b>Availability Index: {consensus.get('predicted_availability', 0)} / 100</b>", ParagraphStyle("BannerR", fontSize=10.5, textColor=colors.white)),
        Paragraph(f"<b>Scarcity Prob: {consensus.get('scarcity_probability', 0)}%</b>", ParagraphStyle("BannerR2", fontSize=10.5, textColor=colors.white)),
    ]]
    banner_tbl = Table(banner_data, colWidths=[2.4 * inch, 2.2 * inch, 2.2 * inch])
    banner_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), risk_color),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
        ("LEFTPADDING", (0, 0), (-1, -1), 10),
        ("RIGHTPADDING", (0, 0), (-1, -1), 10),
    ]))
    story.append(banner_tbl)
    story.append(Spacer(1, 10))

    # 1. Input Parameters
    story.append(Paragraph("1. Hydrological & Demographic Input Parameters", section_style))
    input_rows = [
        ["Parameter", "Value", "Parameter", "Value"],
        ["Rainfall (mm)", f"{inputs.get('rainfall_mm', '—')} mm", "Avg Temperature (°C)", f"{inputs.get('temp_c', '—')} °C"],
        ["Groundwater Depth (m)", f"{inputs.get('groundwater_level_m', '—')} m bgl", "Reservoir Storage (%)", f"{inputs.get('reservoir_storage_pct', '—')} %"],
        ["Population", f"{int(float(inputs.get('population', 0))):,}", "Daily Water Demand", f"{inputs.get('daily_consumption_mld', '—')} MLD"],
    ]
    t_in = Table(input_rows, colWidths=[1.7 * inch, 1.7 * inch, 1.7 * inch, 1.7 * inch])
    t_in.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E0F2FE")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#0C4A6E")),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
    ]))
    story.append(t_in)

    # 2. Multi-Model ML Comparison
    story.append(Paragraph("2. Multi-Model Machine Learning Predictions", section_style))
    model_rows = [["Algorithm", "Availability (0–100)", "Scarcity Prob (%)", "Risk Class", "Next Rainfall", "Expected GW Depth"]]
    for key in ["random_forest", "xgboost", "lstm"]:
        m = models.get(key, {})
        model_rows.append([
            m.get("name", key),
            f"{m.get('predicted_availability', '—')}",
            f"{m.get('scarcity_probability', '—')}%",
            m.get("risk_category", "—"),
            f"{m.get('predicted_future_rainfall_mm', '—')} mm",
            f"{m.get('expected_groundwater_level_m', '—')} m",
        ])
    model_rows.append([
        "Ensemble Consensus",
        f"{consensus.get('predicted_availability', '—')}",
        f"{consensus.get('scarcity_probability', '—')}%",
        consensus.get("risk_category", "—"),
        f"{consensus.get('predicted_future_rainfall_mm', '—')} mm",
        f"{consensus.get('expected_groundwater_level_m', '—')} m",
    ])
    t_mod = Table(model_rows, colWidths=[1.45 * inch, 1.15 * inch, 1.05 * inch, 0.9 * inch, 1.1 * inch, 1.15 * inch])
    t_mod.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F172A")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
        ("BACKGROUND", (0, -1), (-1, -1), colors.HexColor("#F1F5F9")),
        ("FONTSIZE", (0, 0), (-1, -1), 8.5),
        ("ALIGN", (1, 1), (-1, -1), "CENTER"),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))
    story.append(t_mod)

    # 3. Explainability (SHAP Drivers)
    story.append(Paragraph("3. Prediction Explanation & Key Risk Drivers (SHAP)", section_style))
    story.append(Paragraph(result.get("explanation", ""), body_style))
    story.append(Spacer(1, 6))

    if shap_drivers:
        shap_rows = [["Feature", "Observed Value", "SHAP Impact", "Effect on Water Supply"]]
        for d in shap_drivers[:6]:
            direction_txt = "Supports Supply (+)" if d["shap_impact"] >= 0 else "Increases Scarcity (-)"
            shap_rows.append([
                d["label"],
                str(d["value"]),
                f"{d['shap_impact']:+.3f}",
                direction_txt,
            ])
        t_shap = Table(shap_rows, colWidths=[2.3 * inch, 1.3 * inch, 1.2 * inch, 2.0 * inch])
        t_shap.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E2E8F0")),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 8.5),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ]))
        story.append(t_shap)

    # 4. Historical Trends Summary + Vector Chart
    story.append(Paragraph("4. Regional Historical Trends (Recent 6 Years)", section_style))
    if historical_summary:
        hist_rows = [["Year", "Avg Monthly Rain (mm)", "Avg GW Depth (m)", "Avg Reservoir (%)", "Availability Index"]]
        for h in historical_summary[-6:]:
            hist_rows.append([
                str(h["year"]),
                f"{h['avg_rainfall']:.1f}",
                f"{h['avg_gw']:.2f}",
                f"{h['avg_reservoir']:.1f}%",
                f"{h['avg_availability']:.1f}",
            ])
        t_hist = Table(hist_rows, colWidths=[0.9 * inch, 1.6 * inch, 1.45 * inch, 1.45 * inch, 1.4 * inch])
        t_hist.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0369A1")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 8.5),
            ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ]))
        story.append(t_hist)
        story.append(Spacer(1, 8))

        # Vector Chart of Historical Availability Index
        recent = historical_summary[-6:]
        drawing = Drawing(460, 125)
        drawing.add(String(10, 112, "Historical Water Availability Index (0–100)", fontSize=9, fillColor=colors.HexColor("#334155")))
        bc = VerticalBarChart()
        bc.x = 35
        bc.y = 18
        bc.height = 82
        bc.width = 400
        bc.data = [[round(float(h["avg_availability"]), 1) for h in recent]]
        bc.categoryAxis.categoryNames = [str(h["year"]) for h in recent]
        bc.valueAxis.valueMin = 0
        bc.valueAxis.valueMax = 100
        bc.valueAxis.valueStep = 25
        bc.bars[0].fillColor = colors.HexColor("#0284C7")
        drawing.add(bc)
        story.append(drawing)

    # 5. Actionable Recommendations
    story.append(Paragraph("5. Strategic Water Management Recommendations", section_style))
    for i, rec in enumerate(recommendations, 1):
        story.append(Paragraph(f"{i}. {rec}", body_style))
        story.append(Spacer(1, 4))

    doc.build(story)
    buf.seek(0)
    return buf.read()
