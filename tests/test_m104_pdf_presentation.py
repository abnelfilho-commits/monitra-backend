"""Focused presentation regressions; synthetic inputs, no database or HTTP."""
import unittest
from decimal import Decimal
from copy import deepcopy
from app.services.report_engine.renderers import neuro_presentation as p
from app.services.report_engine.renderers.pdf_renderer import PDFRenderer
from app.services.report_engine.models import CanonicalReport, ReportSection, ReportComponent
from app.services.report_engine.providers.neuro_period_provider import period_evidence
from test_m104_neuro import record
from datetime import date
from reportlab.graphics.shapes import Line


class NeuroPresentationTests(unittest.TestCase):
    def test_display_labels_and_numbers(self):
        self.assertEqual(p.label('atencao'), 'Atenção')
        self.assertEqual(p.label('CRITICO'), 'Crítico')
        self.assertEqual(p.value_text('', Decimal('4.00')), '4')
        self.assertEqual(p.value_text('', Decimal('4.25')), '4,25')
        self.assertEqual(p.value_text('consistencia_fezes', Decimal('4.00')), 'Bristol — Tipo 4')
        for raw, expected in [('1a2h','De 1 a 2 horas'),('2a4h','De 2 a 4 horas'),('1_2H','De 1 a 2 horas')]:
            self.assertEqual(p.value_text('tempo_tela',raw),expected)
        self.assertEqual(p.value_text('',None),'Não informado')
        self.assertEqual(p.value_text('',False),'Não')

    def test_variation_and_observed_change_not_clinical_inference(self):
        self.assertEqual(p.variation(0),'Sem variação')
        self.assertEqual(p.variation(-9),'Redução de 9 pontos')
        self.assertEqual(p.variation(1),'Aumento de 1 ponto')
        self.assertEqual(p.variation(None),'Não disponível')
        self.assertEqual(p.observed_change('sono_qualidade',2,5),'Aumento de 3')
        self.assertEqual(p.observed_change('tempo_tela','1a2h','2a4h'),'Mudança observada')
        self.assertEqual(p.observed_change('evacuacao',None,True),'Informação incompleta')

    def test_concordance_preserves_other_numbers(self):
        self.assertEqual(p.narrative('Foram definidos 1 objetivos terapêuticos.'),'Foi definido 1 objetivo terapêutico.')
        self.assertEqual(p.narrative('Outras 0 permanecem agendadas.'),'Não há sessões agendadas.')
        self.assertEqual(p.narrative('11 sessões planejadas'),'11 sessões planejadas')

    def test_chart_missing_values_never_joined(self):
        data=period_evidence([record(20),record(21,sono_qualidade=None),record(22)],date(2026,11,20),date(2026,11,24))
        drawing=p.chart(data['points'],450)
        # Six horizontal grid lines, no risk segments across the null point.
        self.assertEqual(len([x for x in drawing.contents if isinstance(x,Line)]),6)
        combined=p.chart(data['points'],450,True)
        self.assertEqual(len([x for x in combined.contents if isinstance(x,Line)]),10)
        labels=[x.text for x in combined.contents if hasattr(x,'text')]
        self.assertIn('Sono (1–5)',labels)
        self.assertIn('Irritabilidade (0–4)',labels)
        self.assertIn('Crises (0–3)',labels)

    def test_empty_single_null_components_render(self):
        styles=PDFRenderer._build_styles()
        for records in ([],[record(20)],[record(20,sono_qualidade=None)]):
            with self.subTest(records=len(records)):
                data=period_evidence(records,date(2026,11,20),date(2026,11,24))
                before=deepcopy(data)
                flowables=p.metrics(data,450,styles)+p.evolution(data,450,styles)
                self.assertTrue(flowables)
                self.assertEqual(data,before)
                # Rendering is exercised by the complete-report synthetic integration.

    def test_section_order_preserves_temporal_scope_and_source(self):
        r=CanonicalReport('CLN-001','Neuro','2.0',{'id':3},'2026-11-20','2026-11-24')
        period=ReportSection('NEURO_PERIOD','Period',3,[ReportComponent('NEURO_PERIOD_METRICS',{}),ReportComponent('NEURO_EVOLUTION',{})],metadata={'current_reference':date(2026,11,30)})
        for s in [period,ReportSection('CURRENT_STATUS','Current',3),ReportSection('RECOMMENDATIONS','Recomendações',10,[ReportComponent('TEXT','Original')])]:r.add_section(s)
        original=deepcopy(r)
        result=p.sections_for_pdf(r)
        self.assertEqual(r,original)
        self.assertIn('30/11/2026',result[1].title)
        self.assertEqual([s.code for s in result],['NEURO_PERIOD','CURRENT_STATUS','NEURO_EVIDENCE','NEURO_JOURNEY','RECOMMENDATIONS'])
        self.assertIn('não conclusão histórica',result[-1].title)
        self.assertEqual(result[-1].components[0].data,'Original')
