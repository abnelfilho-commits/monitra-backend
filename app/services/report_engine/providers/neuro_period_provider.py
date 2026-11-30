"""Period-only evidence; clinical calculations remain owned by Neuro engine."""
from datetime import date, datetime
from app.services.neuro_engine import (
    obter_registros_neuro_paciente, analisar_registros,
    calcular_pontuacao_risco_registro,
)
from ..base_provider import BaseProvider, ProviderResult

FIELDS = ('sono_qualidade', 'irritabilidade', 'crise_sensorial', 'evacuacao',
          'consistencia_fezes', 'tempo_tela', 'seletividade_alimentar', 'aceitou_alimento_novo')


def period_evidence(records, start, end):
    def civil(value):
        if isinstance(value, datetime):
            return value.date()
        return value if isinstance(value, date) else date.fromisoformat(value)
    selected = sorted((r for r in records if r.data is not None and start <= civil(r.data) <= end),
                      key=lambda r: (civil(r.data), r.id), reverse=True)
    complete = bool(selected) and all(all(getattr(r, f, None) is not None for f in FIELDS) for r in selected)
    points = []
    for r in reversed(selected):
        valid = all(getattr(r, f, None) is not None for f in FIELDS)
        points.append(dict(date=civil(r.data).isoformat(),
                           score=calcular_pontuacao_risco_registro(r) if valid else None,
                           indicators={f: getattr(r, f, None) for f in FIELDS}))
    reading = analisar_registros(selected) if complete else None
    return dict(count=len(selected), complete=complete, points=points, reading=reading,
                delta=(points[-1]['score'] - points[0]['score']) if complete else None)


class NeuroPeriodProvider(BaseProvider):
    code = 'NEURO_PERIOD_PROVIDER'
    version = '1.0'
    required = True

    def collect(self, context):
        data = period_evidence(obter_registros_neuro_paciente(context.db, context.subject_id),
                               context.period_start, context.period_end)
        return ProviderResult(provider_code=self.code, provider_version=self.version, data=data)
