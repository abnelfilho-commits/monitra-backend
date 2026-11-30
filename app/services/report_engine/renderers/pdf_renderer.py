from ..presentation import format_date_pt_br
from xml.sax.saxutils import escape
"""
Renderer PDF do Report Engine.
"""
from reportlab.lib.enums import TA_LEFT, TA_CENTER
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib import colors
from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    KeepTogether,
)

from ..models import CanonicalReport
from .base_renderer import BaseRenderer

from reportlab.platypus import (
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    KeepTogether,
    Table,
    TableStyle,
    CondPageBreak,
)


class PDFRenderer(BaseRenderer):
    """
    Renderiza um CanonicalReport em PDF.
    """

    code = "PDF"

    @staticmethod
    def _build_styles():

        base_styles = getSampleStyleSheet()

        return {
            "title": ParagraphStyle(
                name="IntegraCareTitle",
                parent=base_styles["Title"],
                fontName="Helvetica-Bold",
                fontSize=20,
                leading=24,
                alignment=TA_LEFT,
                spaceAfter=12,
                textColor=colors.HexColor("#0F172A"),
            ),

            "metadata": ParagraphStyle(
                name="IntegraCareMetadata",
                parent=base_styles["BodyText"],
                fontName="Helvetica",
                fontSize=9,
                leading=13,
                textColor=colors.HexColor("#64748B"),
            ),

            "section": ParagraphStyle(
                name="IntegraCareSection",
                keepWithNext=True,
                parent=base_styles["Heading2"],
                fontName="Helvetica-Bold",
                fontSize=12,
                leading=15,
                spaceBefore=10,
                spaceAfter=7,
                textColor=colors.HexColor("#1D4ED8"),
            ),

            "body": ParagraphStyle(
                name="IntegraCareBody",
                parent=base_styles["BodyText"],
                fontName="Helvetica",
                fontSize=10,
                leading=15,
                spaceAfter=6,
                textColor=colors.HexColor("#0F172A"),
            ),
            
            "status_value": ParagraphStyle(
                name="IntegraCareStatusValue",
                parent=base_styles["BodyText"],
                fontName="Helvetica-Bold",
                fontSize=11,
                leading=14,
                textColor=colors.HexColor("#0F172A"),
            ),
            
            "indicator_value": ParagraphStyle(
                name="IntegraCareIndicatorValue",
                parent=base_styles["BodyText"],
                fontName="Helvetica-Bold",
                fontSize=11,
                leading=14,
                textColor=colors.HexColor("#0F172A"),
                alignment=TA_CENTER,
            ),

            "indicator_label": ParagraphStyle(
                name="IntegraCareIndicatorLabel",
                parent=base_styles["BodyText"],
                fontName="Helvetica",
                fontSize=8,
                leading=10,
                textColor=colors.HexColor("#64748B"),
                alignment=TA_CENTER,
            ),
        }

    ASSETS_DIR = Path(__file__).resolve().parent / "assets"

    LOGO_PATH = ASSETS_DIR / "logo-integracare.png"

    @staticmethod
    def _draw_page(canvas, document):
        """
        Desenha cabeçalho e rodapé em todas as páginas.
        """

        canvas.saveState()

        width, height = A4

        # ======================================================
        # CABEÇALHO
        # ======================================================

        # Integra Care
        if PDFRenderer.LOGO_PATH.exists():
            canvas.drawImage(
                str(PDFRenderer.LOGO_PATH),
                2 * cm,
                height - 2.15 * cm,
                width=4.5 * cm,
                height=2.25 * cm,
                preserveAspectRatio=True,
                mask="auto",
                anchor="w",
            )

        # Nome do relatório
        canvas.setFillColor(
            colors.HexColor("#64748B")
        )

        canvas.setFont(
            "Helvetica",
            8,
        )

        canvas.drawRightString(
            width - 2 * cm,
            height - 1.55 * cm,
            getattr(document, "report_header", "Relatório Longitudinal Inteligente"),
        )

        # Linha do cabeçalho
        canvas.setStrokeColor(
            colors.HexColor("#2563EB")
        )

        canvas.setLineWidth(0.8)

        canvas.line(
            2 * cm,
            height - 2.05 * cm,
            width - 2 * cm,
            height - 2.05 * cm,
        )

        # ======================================================
        # RODAPÉ
        # ======================================================

        # Linha do rodapé
        canvas.setStrokeColor(
            colors.HexColor("#E2E8F0")
        )

        canvas.setLineWidth(0.5)

        canvas.line(
            2 * cm,
            1.35 * cm,
            width - 2 * cm,
            1.35 * cm,
        )

        # Textos do rodapé
        canvas.setFillColor(
            colors.HexColor("#64748B")
        )

        canvas.setFont(
            "Helvetica",
            7,
        )

        canvas.drawString(
            2 * cm,
            0.9 * cm,
            "Integra Care Health Platform",
        )

        canvas.drawRightString(
            width - 2 * cm,
            0.9 * cm,
            f"Página {document.page}",
        )

        canvas.restoreState()

    @staticmethod
    def _mental_metrics(metrics, width, styles):
        """Neuro's numeric card treatment, with explicit Mental labels and no scoring."""
        flowables = []
        value_style = ParagraphStyle('MentalIndicatorValue', parent=styles['indicator_value'],
                                     fontSize=18, leading=22, textColor=colors.HexColor('#1D4ED8'))
        for offset in range(0, len(metrics), 5):
            group = metrics[offset:offset + 5]
            column = width / len(group)
            cards = []
            for label, value in group:
                card = Table([
                    [Paragraph(escape(str(value)), value_style)],
                    [Paragraph(escape(str(label)), styles['indicator_label'])],
                ], colWidths=[column - 6])
                card.setStyle(TableStyle([
                    ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#F8FAFC')),
                    ('BOX', (0, 0), (-1, -1), .7, colors.HexColor('#E2E8F0')),
                    ('VALIGN', (0, 0), (-1, -1), 'TOP'),
                    ('TOPPADDING', (0, 0), (-1, -1), 8),
                    ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
                ]))
                cards.append(card)
            row = Table([cards], colWidths=[column] * len(group), hAlign='LEFT')
            row.setStyle(TableStyle([('VALIGN', (0, 0), (-1, -1), 'TOP'),
                                    ('LEFTPADDING', (0, 0), (-1, -1), 0),
                                    ('RIGHTPADDING', (0, 0), (-1, -1), 6)]))
            flowables.extend([row, Spacer(1, .15 * cm)])
        return flowables

    def _mental_component(self, component, width, styles, keep_compact=True):
        data = component.data
        compact = data.get('compact', False)
        body = ParagraphStyle('MentalBody', parent=styles['body'],
                              fontSize=8 if compact else 9,
                              leading=11 if compact else 12, spaceAfter=3,
                              allowWidows=0, allowOrphans=0)
        para = lambda value, style=body: Paragraph(escape(str(value)), style)
        if component.type == 'MENTAL_TEXT':
            return [para(p) for p in data['paragraphs']]
        heading = data.get('heading', '')
        output = [CondPageBreak(2 * cm)]
        if component.type == 'MENTAL_METRICS':
            output.append(para(heading, styles['section']))
            output.extend(self._mental_metrics(data['metrics'], width, styles))
            output.extend(para(p, styles['metadata']) for p in data['paragraphs'])
            return output
        # Field names stay visible; long notes and objectives split across pages.
        rows = [[para(heading, styles['status_value']), '']]
        commands = [('SPAN', (0, 0), (1, 0)),
                    ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#EFF6FF'))]
        for label, value in data.get('fields', []):
            rows.append([para(label, styles['metadata']), para(value)])
        table = Table(rows, colWidths=[width * .32, width * .68],
                      repeatRows=1, splitByRow=1, splitInRow=1, hAlign='LEFT')
        table.setStyle(TableStyle(commands + [
            ('BOX', (0, 0), (-1, -1), .7, colors.HexColor('#E2E8F0')),
            ('LINEBELOW', (0, 0), (-1, 0), .5, colors.HexColor('#CBD5E1')),
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            ('LEFTPADDING', (0, 0), (-1, -1), 9),
            ('RIGHTPADDING', (0, 0), (-1, -1), 9),
            ('TOPPADDING', (0, 0), (-1, -1), 3),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
        ]))
        # Scores/domains use the same highlighted numeric treatment as journey cards.
        if data.get('metrics'):
            output.append(para(heading, styles['status_value']))
            output.extend(self._mental_metrics(data['metrics'], width, styles))
        output.append(table)
        if data.get('paragraphs'):
            # A separate full-width table avoids ReportLab's spanned-cell split
            # measuring long narrative text at the narrow label-column width.
            notes = Table(([] if data.get('single_heading') else [[para(heading, styles['metadata'])]]) +
                          [[para(text)] for text in data['paragraphs']],
                          colWidths=[width], repeatRows=0 if data.get('single_heading') else 1, splitByRow=1, splitInRow=1, hAlign='LEFT')
            notes.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#F8FAFC')),
                ('BOX', (0, 0), (-1, -1), .5, colors.HexColor('#E2E8F0')),
                ('LEFTPADDING', (0, 0), (-1, -1), 9),
                ('RIGHTPADDING', (0, 0), (-1, -1), 9),
                ('TOPPADDING', (0, 0), (-1, -1), 3),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
            ]))
            output.append(notes)
        output.append(Spacer(1, .25 * cm))
        # Keep compact records (score, fields and official interpretation) together.
        # Long narratives retain the split-capable tables above.
        height = sum(item.wrap(width, 10000)[1] for item in output[1:])
        if keep_compact and not data.get('allow_split') and height <= 14 * cm:
            return [KeepTogether(output[1:])]
        return output

    def render(
        self,
        report: CanonicalReport,
        output_path: str,
    ) -> str:

        styles = self._build_styles()

        document = SimpleDocTemplate(
            output_path,
            pagesize=A4,
            rightMargin=2 * cm,
            leftMargin=2 * cm,
            topMargin=2.8 * cm,
            bottomMargin=2 * cm,
        )

        if report.report_code == 'CLN-MENTAL-001':
            document.report_header = "Relatório Longitudinal - Saúde Mental"

        neuro = report.report_code == 'CLN-001'
        if neuro:
            from . import neuro_presentation
            styles['section'] = ParagraphStyle('NeuroSection', parent=styles['section'], spaceBefore=6, spaceAfter=5)
            styles['body'] = ParagraphStyle('NeuroBody', parent=styles['body'],
                                           fontSize=9, leading=12, spaceAfter=3, allowWidows=0, allowOrphans=0)
        story = []

        story.append(
            Paragraph(
                report.report_name,
                ParagraphStyle('MentalTitle', parent=styles['title'], fontSize=18, leading=22)
                if report.report_code == 'CLN-MENTAL-001' else styles['title'],
            )
        )

        story.append(
            Spacer(1, (0.2 if neuro else 0.4) * cm)
        )

        subject_name = (
            report.subject.get("nome")
            or report.subject.get("name")
            or f"Paciente {report.subject.get('id', '')}"
        )

        story.append(
            Paragraph(
                f"<b>Paciente:</b> {escape(str(subject_name))}",
                styles["metadata"],
            )
        )

        story.append(
            Paragraph(
                (
                    f"<b>Data de geração:</b> "
                    f"{format_date_pt_br(report.generated_at)}"
                ),
                styles["metadata"],
            )
        )

        story.append(
            Spacer(1, (0.2 if neuro else 0.7) * cm)
        )

        if report.report_code == 'CLN-MENTAL-001':
            story.append(Paragraph(
                f"<b>Período:</b> {format_date_pt_br(report.period_start)} a {format_date_pt_br(report.period_end)}",
                styles['metadata']))

        for section in (neuro_presentation.sections_for_pdf(report) if neuro else
                        sorted(report.sections, key=lambda item: item.order) if report.report_code == 'CLN-MENTAL-001' else report.sections):

            section_story = []
            if neuro:
                section_story.append(CondPageBreak(180 if section.code == 'NEURO_EVIDENCE' else 80 if section.code in ('NEURO_JOURNEY', 'NEURO_PERIOD') else 45))
            if report.report_code == "CLN-MENTAL-001":
                # Reserve room for the heading and the beginning of its first block.
                section_story.append(CondPageBreak(4 * cm))

            if not (neuro and section.code == 'IDENTIFICATION'):
                section_story.append(
                    Paragraph(
                        section.title,
                        ParagraphStyle("MentalSection", parent=styles["section"], keepWithNext=False)
                        if report.report_code == "CLN-MENTAL-001" else styles["section"],
                    )
                )

            story.append(
                Spacer(1, (0.05 if neuro else 0.2) * cm)
            )

            for component in section.components:

                if component.type == "STATUS_CARD":

                    data = component.data or {}

                    risk = (
                        str(data.get("risk") or "sem_dados")
                        .replace("_", " ")
                        .title()
                    )

                    trend_raw = str(
                        data.get("trend") or "sem_dados"
                    ).lower()

                    trend = {
                        "estavel": "Estável",
                        "melhora": "Melhora",
                        "piora": "Piora",
                    }.get(
                        trend_raw,
                        trend_raw.replace("_", " ").title(),
                    )

                    clinical_moment_raw = str(
                        data.get("clinical_moment") or "sem_dados"
                    ).lower()

                    clinical_moment = {
                        "estavel": "Estável",
                        "melhora": "Melhora",
                        "piora": "Piora",
                    }.get(
                        clinical_moment_raw,
                        clinical_moment_raw.replace("_", " ").title(),
                    )

                    if neuro:
                        risk = neuro_presentation.label(data.get('risk') or 'sem_dados')
                        clinical_moment = neuro_presentation.label(clinical_moment_raw)

                    protocol = (
                        data.get("protocol")
                        or "Não informado"
                    )

                    card_data = [
                        [
                            Paragraph(
                                "<b>Risco atual</b>",
                                styles["metadata"],
                            ),
                            Paragraph(
                                "<b>Tendência</b>",
                                styles["metadata"],
                            ),
                            Paragraph(
                                "<b>Momento clínico</b>",
                                styles["metadata"],
                            ),
                        ],
                        [
                            Paragraph(
                                risk,
                                styles["status_value"],
                            ),
                            Paragraph(
                                trend,
                                styles["status_value"],
                            ),
                            Paragraph(
                                clinical_moment,
                                styles["status_value"],
                            ),
                        ],
                        [
                            Paragraph(
                                "<b>Protocolo assistencial</b>",
                                styles["metadata"],
                            ),
                            "",
                            "",
                        ],
                        [
                            Paragraph(
                                str(protocol),
                                styles["body"],
                            ),
                            "",
                            "",
                        ],
                    ]

                    card = Table(
                        card_data,
                        colWidths=[
                            5.2 * cm,
                            5.2 * cm,
                            5.2 * cm,
                        ],
                    )

                    card.setStyle(
                        TableStyle(
                            [
                                (
                                    "BACKGROUND",
                                    (0, 0),
                                    (-1, -1),
                                    colors.HexColor("#F8FAFC"),
                                ),
                                (
                                    "BOX",
                                    (0, 0),
                                    (-1, -1),
                                    0.7,
                                    colors.HexColor("#E2E8F0"),
                                ),
                                (
                                    "LINEABOVE",
                                    (0, 2),
                                    (-1, 2),
                                    0.4,
                                    colors.HexColor("#E2E8F0"),
                                ),
                                (
                                    "SPAN",
                                    (0, 2),
                                    (2, 2),
                                ),
                                (
                                    "SPAN",
                                    (0, 3),
                                    (2, 3),
                                ),
                                (
                                    "TOPPADDING",
                                    (0, 0),
                                    (-1, -1),
                                    8,
                                ),
                                (
                                    "BOTTOMPADDING",
                                    (0, 0),
                                    (-1, -1),
                                    8,
                                ),
                                (
                                    "LEFTPADDING",
                                    (0, 0),
                                    (-1, -1),
                                    10,
                                ),
                                (
                                    "RIGHTPADDING",
                                    (0, 0),
                                    (-1, -1),
                                    10,
                                ),
                                (
                                    "VALIGN",
                                    (0, 0),
                                    (-1, -1),
                                    "MIDDLE",
                                ),
                            ]
                        )
                    )

                    section_story.append(card)

                    section_story.append(
                        Spacer(1, (0.1 if neuro else 0.35) * cm)
                    )
                    
                if component.type == "JOURNEY_INDICATORS":

                    data = component.data or {}

                    indicators = [
                        ("Eventos", data.get("total_events", 0)),
                        ("Objetivos PTS", data.get("pts_objectives", 0)),
                        ("Sessões", data.get("planned_sessions", 0)),
                        ("Realizadas", data.get("completed_sessions", 0)),
                        ("Agendadas", data.get("scheduled_sessions", 0)),
                    ]

                    cards = []

                    for label, value in indicators:

                        card = Table(
                            [
                                [
                                    Paragraph(
                                        str(value),
                                        styles["indicator_value"],
                                    )
                                ],
                                [
                                    Paragraph(
                                        label,
                                        styles["indicator_label"],
                                    )
                                ],
                            ],
                            colWidths=[2.75 * cm],
                        )

                        card.setStyle(
                            TableStyle(
                                [
                                    (
                                        "BACKGROUND",
                                        (0, 0),
                                        (-1, -1),
                                        colors.HexColor("#F8FAFC"),
                                    ),
                                    (
                                        "BOX",
                                        (0, 0),
                                        (-1, -1),
                                        0.7,
                                        colors.HexColor("#E2E8F0"),
                                    ),
                                    (
                                        "TOPPADDING",
                                        (0, 0),
                                        (-1, -1),
                                        8,
                                    ),
                                    (
                                        "BOTTOMPADDING",
                                        (0, 0),
                                        (-1, -1),
                                        8,
                                    ),
                                    (
                                        "LEFTPADDING",
                                        (0, 0),
                                        (-1, -1),
                                        0,
                                    ),
                                    (
                                        "RIGHTPADDING",
                                        (0, 0),
                                        (-1, -1),
                                        0,
                                    ),
                                    (
                                        "ALIGN",
                                        (0, 0),
                                        (-1, -1),
                                        "CENTER",
                                    ),
                                    (
                                        "VALIGN",
                                        (0, 0),
                                        (-1, -1),
                                        "MIDDLE",
                                    ),
                                ]
                            )
                        )

                        cards.append(card)

                    indicators_table = Table(
                        [cards],
                        colWidths=[
                            3.05 * cm,
                            3.05 * cm,
                            3.05 * cm,
                            3.05 * cm,
                            3.05 * cm,
                        ],
                        hAlign="LEFT",
                    )

                    indicators_table.setStyle(
                        TableStyle(
                            [
                                (
                                    "VALIGN",
                                    (0, 0),
                                    (-1, -1),
                                    "TOP",
                                ),
                                (
                                    "LEFTPADDING",
                                    (0, 0),
                                    (-1, -1),
                                    0,
                                ),
                                (
                                    "RIGHTPADDING",
                                    (0, 0),
                                    (-1, -1),
                                    6,
                                ),
                            ]
                        )
                    )

                    section_story.append(
                        indicators_table
                    )

                    section_story.append(
                        Spacer(1, (0.1 if neuro else 0.35) * cm)
                    )
                    
                if component.type == "PTS_EXECUTION":

                    data = component.data or {}

                    status = str(
                        data.get("status") or "SEM_DADOS"
                    ).replace("_", " ").title()

                    total_objectives = data.get(
                        "total_objectives",
                        0,
                    )

                    total_plannings = data.get(
                        "total_plannings",
                        0,
                    )

                    total_sessions = data.get(
                        "total_sessions",
                        0,
                    )

                    completed_sessions = data.get(
                        "completed_sessions",
                        0,
                    )

                    scheduled_sessions = data.get(
                        "scheduled_sessions",
                        0,
                    )

                    missed_sessions = data.get(
                        "missed_sessions",
                        0,
                    )

                    cancelled_sessions = data.get(
                        "cancelled_sessions",
                        0,
                    )

                    execution_rate = data.get(
                        "execution_rate"
                    )

                    if execution_rate is not None:
                        execution_rate = float(
                            execution_rate
                        )

                    summary_table = Table(
                        [
                            [
                                Paragraph(
                                    "<b>Status do PTS</b>",
                                    styles["metadata"],
                                ),
                                Paragraph(
                                    "<b>Objetivos</b>",
                                    styles["indicator_label"],
                                ),
                                Paragraph(
                                    "<b>Planejamentos</b>",
                                    styles["indicator_label"],
                                ),
                            ],
                            [
                                Paragraph(
                                    status,
                                    styles["status_value"],
                                ),
                                Paragraph(
                                    str(total_objectives),
                                    styles["indicator_value"],
                                ),
                                Paragraph(
                                    str(total_plannings),
                                    styles["indicator_value"],
                                ),
                            ],
                        ],
                        colWidths=[
                            5.2 * cm,
                            5.2 * cm,
                            5.2 * cm,
                        ],
                    )

                    summary_table.setStyle(
                        TableStyle(
                            [
                                (
                                    "BACKGROUND",
                                    (0, 0),
                                    (-1, -1),
                                    colors.HexColor("#F8FAFC"),
                                ),
                                (
                                    "BOX",
                                    (0, 0),
                                    (-1, -1),
                                    0.7,
                                    colors.HexColor("#E2E8F0"),
                                ),
                                (
                                    "TOPPADDING",
                                    (0, 0),
                                    (-1, -1),
                                    8,
                                ),
                                (
                                    "BOTTOMPADDING",
                                    (0, 0),
                                    (-1, -1),
                                    8,
                                ),
                                (
                                    "LEFTPADDING",
                                    (0, 0),
                                    (-1, -1),
                                    10,
                                ),
                                (
                                    "RIGHTPADDING",
                                    (0, 0),
                                    (-1, -1),
                                    10,
                                ),
                                (
                                    "VALIGN",
                                    (0, 0),
                                    (-1, -1),
                                    "MIDDLE",
                                ),
                                (
                                    "ALIGN",
                                    (1, 0),
                                    (2, -1),
                                    "CENTER",
                                ),
                            ]
                        )
                    )

                    section_story.append(
                        summary_table
                    )

                    section_story.append(
                        Spacer(1, (0.1 if neuro else 0.35) * cm)
                    )

                    section_story.append(
                        Paragraph(
                            "<b>Execução assistencial</b>",
                            styles["metadata"],
                        )
                    )

                    section_story.append(
                        Spacer(1, 0.10 * cm)
                    )

                    if total_sessions > 0:

                        section_story.append(
                            Paragraph(
                                (
                                    f"{completed_sessions} de "
                                    f"{total_sessions} {'sessão realizada' if neuro and total_sessions == 1 else 'sessões realizadas'} "
                                    f"({execution_rate:.0f}%)"
                                ),
                                styles["body"],
                            )
                        )

                        section_story.append(
                            Spacer(1, (0.02 if neuro else 0.15) * cm)
                        )

                        progress_width = 15.6 * cm

                        completed_width = (
                            progress_width
                            * min(
                                max(execution_rate, 0),
                                100,
                            )
                            / 100
                        )

                        remaining_width = (
                            progress_width
                            - completed_width
                        )

                        progress_table = Table(
                            [[
                                "",
                                "",
                            ]],
                            colWidths=[
                                completed_width,
                                remaining_width,
                            ],
                            rowHeights=[
                                0.22 * cm,
                            ],
                        )

                        progress_table.setStyle(
                            TableStyle(
                                [
                                    (
                                        "BACKGROUND",
                                        (0, 0),
                                        (0, 0),
                                        colors.HexColor("#2563EB"),
                                    ),
                                    (
                                        "BACKGROUND",
                                        (1, 0),
                                        (1, 0),
                                        colors.HexColor("#E2E8F0"),
                                    ),
                                    (
                                        "LEFTPADDING",
                                        (0, 0),
                                        (-1, -1),
                                        0,
                                    ),
                                    (
                                        "RIGHTPADDING",
                                        (0, 0),
                                        (-1, -1),
                                        0,
                                    ),
                                    (
                                        "TOPPADDING",
                                        (0, 0),
                                        (-1, -1),
                                        0,
                                    ),
                                    (
                                        "BOTTOMPADDING",
                                        (0, 0),
                                        (-1, -1),
                                        0,
                                    ),
                                ]
                            )
                        )

                        section_story.append(
                            progress_table
                        )

                        section_story.append(
                            Spacer(1, 0.20 * cm)
                        )

                        section_story.append(
                            Paragraph(
                                (
                                    f"{scheduled_sessions} agendadas"
                                    f" &nbsp;&nbsp;•&nbsp;&nbsp; "
                                    f"{missed_sessions} faltas"
                                    f" &nbsp;&nbsp;•&nbsp;&nbsp; "
                                    f"{cancelled_sessions} canceladas"
                                ),
                                styles["metadata"],
                            )
                        )

                    else:

                        section_story.append(
                            Paragraph(
                                "Sem sessões assistenciais planejadas.",
                                styles["body"],
                            )
                        )

                    section_story.append(
                        Spacer(1, (0.1 if neuro else 0.35) * cm)
                    )
                    
                if component.type == "ASSESSMENT_SUMMARY":


                    data = component.data or {}

                    assessments = data.get(
                        "assessments",
                        [],
                    )

                    cards = []

                    for assessment in assessments:

                        instrument = (
                            assessment.get("instrument")
                            or "Avaliação"
                        )

                        score = assessment.get("score")

                        classification = (
                            assessment.get("classification")
                            or "Não informado"
                        )

                        raw_date = assessment.get("date")

                        formatted_date = format_date_pt_br(raw_date, "")

                        content = [
                            [
                                Paragraph(
                                    f"<b>{instrument}</b>",
                                    styles["status_value"],
                                )
                            ],
                            [
                                Paragraph(
                                    formatted_date,
                                    styles["metadata"],
                                )
                            ],
                            [
                                Paragraph(
                                    (
                                        f"Score: {score:g}"
                                        if score is not None
                                        else "Score não informado"
                                    ),
                                    styles["body"],
                                )
                            ],
                            [
                                Paragraph(
                                    classification,
                                    styles["body"],
                                )
                            ],
                        ]

                        card = Table(
                            content,
                            colWidths=[
                                3.45 * cm,
                            ],
                        )

                        card.setStyle(
                            TableStyle(
                                [
                                    (
                                        "BACKGROUND",
                                        (0, 0),
                                        (-1, -1),
                                        colors.HexColor("#F8FAFC"),
                                    ),
                                    (
                                        "BOX",
                                        (0, 0),
                                        (-1, -1),
                                        0.7,
                                        colors.HexColor("#E2E8F0"),
                                    ),
                                    (
                                        "TOPPADDING",
                                        (0, 0),
                                        (-1, -1),
                                        7,
                                    ),
                                    (
                                        "BOTTOMPADDING",
                                        (0, 0),
                                        (-1, -1),
                                        7,
                                    ),
                                    (
                                        "LEFTPADDING",
                                        (0, 0),
                                        (-1, -1),
                                        8,
                                    ),
                                    (
                                        "RIGHTPADDING",
                                        (0, 0),
                                        (-1, -1),
                                        8,
                                    ),
                                    (
                                        "VALIGN",
                                        (0, 0),
                                        (-1, -1),
                                        "TOP",
                                    ),
                                ]
                            )
                        )

                        cards.append(card)

                    if cards:

                        assessment_table = Table(
                            [cards],
                            colWidths=[
                                3.85 * cm
                                for _ in cards
                            ],
                            hAlign="LEFT",
                        )

                        assessment_table.setStyle(
                            TableStyle(
                                [
                                    (
                                        "VALIGN",
                                        (0, 0),
                                        (-1, -1),
                                        "TOP",
                                    ),
                                    (
                                        "LEFTPADDING",
                                        (0, 0),
                                        (-1, -1),
                                        0,
                                    ),
                                    (
                                        "RIGHTPADDING",
                                        (0, 0),
                                        (-1, -1),
                                        6,
                                    ),
                                ]
                            )
                        )

                        section_story.append(
                            assessment_table
                        )

                        section_story.append(
                            Spacer(1, (0.1 if neuro else 0.35) * cm)
                        )

                if component.type == "DIAGNOSIS_SUMMARY":


                    data = component.data or {}

                    cid = (
                        data.get("cid")
                        or "Não informado"
                    )

                    clinical_description = (
                        data.get("clinical_description")
                        or "Não informado"
                    )

                    raw_date = data.get(
                        "diagnosis_date"
                    )

                    formatted_date = format_date_pt_br(raw_date, "")

                    physician_name = (
                        data.get("physician_name")
                        or "Não informado"
                    )

                    physician_specialty = (
                        data.get("physician_specialty")
                        or ""
                    )

                    physician_registry = (
                        data.get("physician_registry")
                        or ""
                    )

                    diagnosis_table = Table(
                        [
                            [
                                Paragraph(
                                    "<b>CID</b>",
                                    styles["metadata"],
                                ),
                                Paragraph(
                                    "<b>Data do diagnóstico</b>",
                                    styles["metadata"],
                                ),
                            ],
                            [
                                Paragraph(
                                    cid,
                                    styles["status_value"],
                                ),
                                Paragraph(
                                    formatted_date,
                                    styles["status_value"],
                                ),
                            ],
                            [
                                Paragraph(
                                    "<b>Descrição clínica</b>",
                                    styles["metadata"],
                                ),
                                "",
                            ],
                            [
                                Paragraph(
                                    clinical_description,
                                    styles["body"],
                                ),
                                "",
                            ],
                            [
                                Paragraph(
                                    "<b>Profissional responsável</b>",
                                    styles["metadata"],
                                ),
                                "",
                            ],
                            [
                                Paragraph(
                                    physician_name,
                                    styles["body"],
                                ),
                                "",
                            ],
                            [
                                Paragraph(
                                    (
                                        f"{physician_specialty}"
                                        f"{' · ' if physician_specialty and physician_registry else ''}"
                                        f"{physician_registry}"
                                    ),
                                    styles["metadata"],
                                ),
                                "",
                            ],
                        ],
                        colWidths=[
                            7.8 * cm,
                            7.8 * cm,
                        ],
                    )

                    diagnosis_table.setStyle(
                        TableStyle(
                            [
                                (
                                    "BACKGROUND",
                                    (0, 0),
                                    (-1, -1),
                                    colors.HexColor("#F8FAFC"),
                                ),
                                (
                                    "BOX",
                                    (0, 0),
                                    (-1, -1),
                                    0.7,
                                    colors.HexColor("#E2E8F0"),
                                ),
                                (
                                    "SPAN",
                                    (0, 2),
                                    (1, 2),
                                ),
                                (
                                    "SPAN",
                                    (0, 3),
                                    (1, 3),
                                ),
                                (
                                    "SPAN",
                                    (0, 4),
                                    (1, 4),
                                ),
                                (
                                    "SPAN",
                                    (0, 5),
                                    (1, 5),
                                ),
                                (
                                    "SPAN",
                                    (0, 6),
                                    (1, 6),
                                ),
                                (
                                    "LINEABOVE",
                                    (0, 2),
                                    (-1, 2),
                                    0.4,
                                    colors.HexColor("#E2E8F0"),
                                ),
                                (
                                    "LINEABOVE",
                                    (0, 4),
                                    (-1, 4),
                                    0.4,
                                    colors.HexColor("#E2E8F0"),
                                ),
                                (
                                    "TOPPADDING",
                                    (0, 0),
                                    (-1, -1),
                                    7,
                                ),
                                (
                                    "BOTTOMPADDING",
                                    (0, 0),
                                    (-1, -1),
                                    7,
                                ),
                                (
                                    "LEFTPADDING",
                                    (0, 0),
                                    (-1, -1),
                                    10,
                                ),
                                (
                                    "RIGHTPADDING",
                                    (0, 0),
                                    (-1, -1),
                                    10,
                                ),
                                (
                                    "VALIGN",
                                    (0, 0),
                                    (-1, -1),
                                    "TOP",
                                ),
                            ]
                        )
                    )

                    section_story.append(
                        diagnosis_table
                    )

                    section_story.append(
                        Spacer(1, (0.1 if neuro else 0.35) * cm)
                    )

                if component.type in ('MENTAL_COMPARISON', 'MENTAL_OVERVIEW'):
                    from .mental_presentation import comparison_component, overview_component
                    builder = comparison_component if component.type == 'MENTAL_COMPARISON' else overview_component
                    section_story.extend(builder(component.data, document.width, styles))

                if component.type == 'MENTAL_DIMENSION':
                    from .mental_presentation import dimension_component
                    section_story.extend(dimension_component(component.data, document.width, styles))

                if component.type in ('MENTAL_TEXT', 'MENTAL_RECORD', 'MENTAL_METRICS'):
                    first_record = component is section.components[0] and component.type == 'MENTAL_RECORD'
                    blocks = self._mental_component(component, document.width, styles, keep_compact=not first_record)
                    if first_record and sum(item.wrap(document.width, 10000)[1] for item in blocks) <= 14 * cm:
                        # Use one bounded group, never nested KeepTogether objects.
                        section_story[-1:] = [KeepTogether([section_story[-1]] + blocks[1:])]
                    else:
                        section_story.extend(blocks)

                if neuro and component.type == "NEURO_PERIOD_METRICS":
                    section_story.extend(neuro_presentation.metrics(component.data, document.width, styles))

                if neuro and component.type == "NEURO_EVOLUTION":
                    section_story.extend(neuro_presentation.evolution(component.data, document.width, styles))

                if component.type == "PLAIN_TEXT":
                    for paragraph in (neuro_presentation.narrative(str(component.data or '')) if neuro else str(component.data or '')).split('\n'):
                        if paragraph.strip():
                            section_story.append(Paragraph(escape(paragraph), styles['metadata'] if neuro and section.code == 'IDENTIFICATION' else styles['body']))
                            section_story.append(Spacer(1, (0.02 if neuro else 0.15) * cm))

                if component.type == "TEXT":
                    content = str(
                        component.data or ""
                    )

                    if neuro:
                        content = neuro_presentation.narrative(content)
                    paragraphs = content.split("\n\n")

                    for paragraph in paragraphs:

                        if not paragraph.strip():
                            continue

                        section_story.append(
                            Paragraph(
                                escape(paragraph),
                                styles["body"],
                            )
                        )

                        section_story.append(
                            Spacer(1, (0.1 if neuro else 0.25) * cm)
                        )
                        
            if neuro and section.code in ('CURRENT_STATUS', 'PTS_EXECUTION'):
                story.append(KeepTogether(section_story[1:]))
            elif neuro or report.report_code == 'CLN-MENTAL-001' or any(component.type == 'PLAIN_TEXT' for component in section.components):
                story.extend(section_story)
            else:
                story.append(KeepTogether(section_story))
            story.append(
                Spacer(1, (0.12 if neuro else 0.5) * cm)
            )

        # A trailing spacer can spill onto an otherwise empty final page.
        while story and isinstance(story[-1], Spacer):
            story.pop()

        document.build(
            story,
            onFirstPage=self._draw_page,
            onLaterPages=self._draw_page,
        )

        return output_path