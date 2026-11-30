from .base_section import BaseSectionBuilder
from ..models import ReportSection, ReportComponent


class NeuroPeriodSection(BaseSectionBuilder):
    code = 'NEURO_PERIOD'

    def build(self, context):
        data = context.collected_data['NEURO_PERIOD_PROVIDER']
        section = ReportSection(self.code, 'Evidências Neuro no período selecionado', 3)
        section.metadata['current_reference'] = (context.clinical_reading.reference_date
                                                 if context.clinical_reading else None)
        section.add_component(ReportComponent('PLAIN_TEXT',
            f"Período: {context.period_start.strftime('%d/%m/%Y')} a {context.period_end.strftime('%d/%m/%Y')}. "
            f"{data['count']} {'registro considerado' if data['count']==1 else 'registros considerados'}."))
        section.add_component(ReportComponent('NEURO_PERIOD_METRICS', data))
        if not data['complete']:
            section.add_component(ReportComponent('PLAIN_TEXT',
                'Sem registros completos suficientes para interpretar risco e tendência neste período. Ausência de informação não indica evolução favorável.'))
        else:
            r = data['reading']
            section.add_component(ReportComponent('PLAIN_TEXT',
                'A variação da pontuação não demonstra causalidade ou eficácia terapêutica.'))
            section.add_component(ReportComponent('PLAIN_TEXT', r['status_resumido']))
            if r['alertas']:
                section.add_component(ReportComponent('PLAIN_TEXT', ' '.join(str(alert) for alert in r['alertas'])))
        section.add_component(ReportComponent('NEURO_EVOLUTION', data))
        section.add_component(ReportComponent('PLAIN_TEXT',
            'Interpretação e recomendações constituem apoio à avaliação profissional. Valores ausentes permanecem não informados.'))
        return section
