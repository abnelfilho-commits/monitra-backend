"""Factual formatting of canonical DTOs and official readings, without scoring."""
from app.services.checkin_contract import FIELDS
from app.services.mental_health_engine import DIMENSIONS, DESCRIPTIONS
from datetime import datetime, timezone
from ..models import ReportSection, ReportComponent
from .base_section import BaseSectionBuilder


def section(code, title, order, paragraphs):
    result = ReportSection(code, title, order)
    for i, paragraph in enumerate(paragraphs or ['Sem registros elegíveis no período.']):
        result.add_component(ReportComponent('MENTAL_TEXT', {
            'paragraphs': [paragraph], 'compact': code == 'MENTAL_PROVENANCE',
        }, order=i))
    return result


def record(result, title, fields=(), paragraphs=(), metrics=()):
    result.add_component(ReportComponent('MENTAL_RECORD', {
        'heading': title, 'fields': list(fields), 'paragraphs': list(paragraphs),
        'metrics': list(metrics),
    }, order=len(result.components)))


def empty(result):
    if not result.components:
        record(result, 'Sem registros elegíveis no período.')
    return result


def data(c):
    return c.collected_data['MENTAL_HEALTH_PROVIDER']


def date_text(value):
    return value.strftime('%d/%m/%Y') if value else 'Não informado'


def timestamp_text(value):
    if not value:
        return 'Não informado'
    if isinstance(value, str):
        value = datetime.fromisoformat(value.replace('Z', '+00:00'))
    if isinstance(value, datetime):
        suffix = ' UTC' if value.tzinfo else ' (fuso não informado)'
        value = value.astimezone(timezone.utc) if value.tzinfo else value
        return value.strftime('%d/%m/%Y %H:%M') + suffix
    return date_text(value)



def instrument_max(application):
    """Presentation metadata from the implemented instrument/version, never a rescore."""
    from app.services.phq9_contract import FIELDS as PHQ_FIELDS
    from app.services.gad7_contract import FIELDS as GAD_FIELDS
    from app.services.clinical_engine.assessments.phq9_engine import PHQ9Engine
    from app.services.clinical_engine.assessments.gad7_engine import GAD7Engine
    r = application['result']
    if r.get('score_max') is not None:
        return r['score_max']
    code = str(r.get('instrumento') or application['instrument']).replace('-', '').upper()
    for engine, fields in ((PHQ9Engine, PHQ_FIELDS), (GAD7Engine, GAD_FIELDS)):
        if code == engine.instrumento and r.get('versao') == engine.versao:
            return sum(max(int(value) for value, _ in options) for _, _, options in fields)
    return 'não informado'


def comparative_rows(c):
    records = sorted(data(c)['checkins'], key=lambda r: (r.data_hora, r.id))
    evidence = (getattr(c.clinical_reading, 'evidence', None) or {}).get('dimensions', {})
    rows = []
    for key, (label, options) in DIMENSIONS.items():
        values = [v for v, _ in options]
        first = records[0].respostas.get(key) if records else None
        last = records[-1].respostas.get(key) if records else None
        def category(value):
            return 'Não se aplica' if value == 'NAO_SE_APLICA' else dict(options).get(value, 'Não informado')
        direction = (values.index(last) > values.index(first)) - (values.index(last) < values.index(first)) if len(records) > 1 and first in values and last in values else None
        change = {1:'Mais favorável', -1:'Menos favorável', 0:'Sem mudança', None:'Não comparável'}[direction]
        rows.append([label, category(first), category(last), change,
                     DESCRIPTIONS.get(evidence.get(key, {}).get('state'), 'Comparação indisponível')])
    return rows


class Identification(BaseSectionBuilder):
    code = 'MENTAL_IDENTIFICATION'
    def build(self, c):
        s = c.subject
        return section(self.code, 'Identificação e contexto assistencial', 0, [
            f"Pessoa: {s['name']} (#{s['pessoa_id']}). Instituição: {s['instituicao']} (#{s['instituicao_id']}).",
            f"Contexto Assistencial #{s['contexto_assistencial_id']}. Linha: Saúde Mental."])


class Period(BaseSectionBuilder):
    code = 'MENTAL_PERIOD'
    def build(self, c):
        return section(self.code, 'Escopo temporal e limitações', 10, [
            f'{date_text(c.period_start)} a {date_text(c.period_end)}, inclusive; timestamps considerados em UTC.',
            'A síntese oficial utiliza somente as evidências selecionadas neste período. Não reconstrói um prontuário histórico imutável.',
            'PTS e planejamentos: sobreposição com o período; status, objetivos e dados cadastrais são os atuais, sem reconstrução histórica. Sessões usam data de realização quando existente; caso contrário, data agendada.'])


class Summary(BaseSectionBuilder):
    code = 'MENTAL_SUMMARY'
    def build(self, c):
        d = data(c)
        result = section(self.code, '1. Visão executiva assistencial', 1,
                         [c.clinical_reading.summary or 'Síntese indisponível.'])
        latest = max((r.data_hora for r in d['checkins']), default=None)
        record(result, 'Situação Atual no recorte', [
            ('Referência da leitura no período', date_text(getattr(c.clinical_reading, 'reference_date', None))),
            ('Último check-in no período', date_text(latest)),
            ('Status atuais dos PTS selecionados', ', '.join(sorted({r.status for r in d['plans']})) or 'Sem PTS no recorte'),
        ])
        result.add_component(ReportComponent('MENTAL_METRICS', {
            'heading': 'Indicadores da Jornada',
            'metrics': [('Check-ins', len(d['checkins'])),
                        ('Aplicações', sum(len(g['applications']) for g in d['assessments'].values())),
                        ('Objetivos PTS', sum(len(r.objetivos) for r in d['plans'])),
                        ('Planejamentos', len(d['planning'])),
                        ('Sessões', len(d['sessions']))],
            'paragraphs': ['Contagens dos registros selecionados; não representam escores clínicos.'],
        }, order=len(result.components)))
        alerts = list(getattr(c.clinical_reading, 'alerts', None) or [])
        alerts.extend(alert for group in d['assessments'].values() for a in group['applications'] for alert in a['result'].get('alertas', []))
        alerts = list(dict.fromkeys(alerts))
        if alerts:
            record(result, 'Pontos de atenção assistencial', paragraphs=alerts)
            result.components[-1].data['single_heading'] = True
        result.add_component(ReportComponent('MENTAL_COMPARISON', {'rows': comparative_rows(c)}, order=len(result.components)))
        return result


class Dimensions(BaseSectionBuilder):
    code = 'MENTAL_DIMENSIONS'
    def build(self, c):
        result = section(self.code, '2. Evolução longitudinal do bem-estar', 2, [
            'Categorias ordinais, não escores. Posições superiores representam categorias mais favoráveis. '
            'Respostas ausentes e Não se aplica permanecem como lacunas; não são interpoladas. '
            'Base: somente os Check-ins selecionados para este período, segundo data/hora em UTC.'])
        evidence = (getattr(c.clinical_reading, 'evidence', None) or {}).get('dimensions', {})
        records = sorted(data(c)['checkins'], key=lambda r: (r.data_hora, r.id))
        for key, (label, options) in DIMENSIONS.items():
            observed = evidence.get(key, {})
            last = (observed.get('observations') or [{}])[-1]
            reported = last.get('reported_value', last.get('value'))
            latest = 'Não se aplica' if reported == 'NAO_SE_APLICA' else dict(options).get(reported, 'Não informado')
            result.add_component(ReportComponent('MENTAL_DIMENSION', {
                'heading': label, 'categories': options,
                'latest': latest, 'comparison': DESCRIPTIONS.get(observed.get('state'), 'Comparação indisponível'),
                'points': [{'id':r.id, 'timestamp':timestamp_text(r.data_hora),
                            'answer':r.respostas.get(key)} for r in records],
            }, order=len(result.components)))
        dimensions = [x.data for x in result.components if x.type == 'MENTAL_DIMENSION']
        result.components.insert(1, ReportComponent('MENTAL_OVERVIEW', {'dimensions': dimensions}, order=1))
        for i, component in enumerate(result.components): component.order = i
        return result


class Wellbeing(BaseSectionBuilder):
    code = 'MENTAL_WELLBEING'
    def build(self, c):
        result = ReportSection(self.code, 'Check-ins detalhados de bem-estar', 9)
        for r in data(c)['checkins']:
            fields = [('Data clínica', date_text(getattr(r, 'data_registro', None))),
                      ('Registrado em', timestamp_text(r.data_hora)), ('Canal', r.canal),
                      ('Modalidade', r.modalidade), ('Respondente', f'Pessoa #{r.respondente_pessoa_id}'),
                      ('Registrador', f'Profissional #{r.registrador_profissional_id}' if r.registrador_profissional_id is not None
                       else f'Pessoa respondente #{r.respondente_pessoa_id}' if r.modalidade == 'AUTORRELATO' else 'Não informado')]
            for key, label, options in FIELDS:
                if key in r.respostas:
                    label = 'Solicitação de apoio autorreferida' if key == 'pedido_ajuda' else DIMENSIONS[key][0] if key in DIMENSIONS else label
                    fields.append((label, 'Não informado' if r.respostas[key] is None else dict(options).get(r.respostas[key], r.respostas[key])))
            record(result, f'Check-in #{r.id}' + (' · Baseline inicial' if r.baseline else ' · Acompanhamento'), fields)
            result.components[-1].data['compact'] = True
            result.components[-1].data['allow_split'] = True
        return empty(result)


class Assessments(BaseSectionBuilder):
    code = 'MENTAL_ASSESSMENTS'
    def build(self, c):
        result = ReportSection(self.code, '3. Instrumentos de rastreamento', 3)
        for group in data(c)['assessments'].values():
            for application in group['applications']:
                r = application['result']
                metrics = []
                if r.get('score') is not None:
                    metrics.append(('Resultado oficial', f"{r['score']}/{instrument_max(application)}"))
                metrics.extend((domain.get('nome', domain.get('label', domain['codigo'])),
                                f"{domain['score']}/100") for domain in r.get('dominios', []))
                fields = [('Data/hora registrada', timestamp_text(application['recorded_at'])),
                          ('Aplicação', f"#{application['application_id']}"),
                          ('Versão', r.get('versao', 'não informada'))]
                if r.get('score') is not None:
                    fields.append(('Classificação do instrumento', r.get('classificacao', 'não informada')))
                paragraphs = ([r['interpretacao']] if r.get('interpretacao') else []) + r.get('alertas', [])
                record(result, r.get('instrumento_label', application['instrument']), fields, paragraphs, metrics)
        return empty(result)


class Diagnoses(BaseSectionBuilder):
    code = 'MENTAL_DIAGNOSES'
    def build(self, c):
        result = ReportSection(self.code, '4. Jornada terapêutica | diagnósticos', 4)
        for r in data(c)['diagnoses']:
            record(result, f'Diagnóstico #{r.id}', [
                ('Data', date_text(r.data_diagnostico)), ('Tipo', r.tipo), ('Status', r.status),
                ('CID', r.cid or 'Não informado'), ('Profissional informado', r.medico_nome),
            ], [r.descricao_clinica])
        return empty(result)


class Interventions(BaseSectionBuilder):
    code = 'MENTAL_INTERVENTIONS'
    def build(self, c):
        result = ReportSection(self.code, 'Intervenções', 5)
        for r in data(c)['interventions']:
            record(result, f'Intervenção #{r.id}', [('Data', date_text(r.data_intervencao)),
                   ('Tipo', r.tipo)], [r.descricao or ''])
        return empty(result)


class Plans(BaseSectionBuilder):
    code = 'MENTAL_PLANS'
    def build(self, c):
        result = ReportSection(self.code, 'PTS e planejamento assistencial', 6)
        for r in data(c)['plans']:
            record(result, f'PTS #{r.id}', [('Objetivo geral', r.objetivo_geral or 'Não informado'),
                ('Início', date_text(r.data_inicio)), ('Término', date_text(r.data_fim)),
                ('Status atual', r.status)] + [(f'Objetivo #{o.id} - {o.status}', o.descricao) for o in r.objetivos])
        for r in data(c)['planning']:
            record(result, f'Planejamento #{r.id}', [
                ('PTS / Objetivo', f'#{r.pts_id} / #{r.objetivo_id}'), ('Atividade', r.atividade_nome),
                ('Ocupação', r.ocupacao_nome), ('Profissional', r.profissional_nome),
                ('Início', date_text(r.data_inicio)), ('Término', date_text(r.data_fim)),
                ('Frequência semanal', f'{r.frequencia_semanal}/semana'),
                ('Duração', f'{r.duracao_minutos} minutos'),
                ('Sessões previstas no planejamento integral', r.quantidade_sessoes), ('Status atual', r.status)])
        return empty(result)


class Sessions(BaseSectionBuilder):
    code = 'MENTAL_SESSIONS'
    def build(self, c):
        result = ReportSection(self.code, 'Sessões e acompanhamento', 7)
        for r in data(c)['sessions']:
            record(result, f'Sessão #{r.id}', [('Agenda', f'#{r.agenda_cuidado_id}'), ('Status', r.status),
                ('Agendada', date_text(r.data_agendada)), ('Realizada', date_text(r.data_realizacao)),
                ('Profissional', r.profissional_nome or 'Não informado'),
                ('Registrado em', timestamp_text(getattr(r, 'registrado_em', None)))],
                ['Registro de atendimento: ' + r.narrativa] if r.narrativa else [])
        return empty(result)


class Narrative(BaseSectionBuilder):
    code = 'MENTAL_NARRATIVE'
    def build(self, c):
        d = data(c)
        events = [((getattr(r, 'data_registro', None) or r.data_hora).isoformat()[:10], f'Check-in de Bem-Estar #{r.id}' + (' (data técnica; data clínica ausente)' if not getattr(r,'data_registro',None) else '')) for r in d['checkins']]
        events += [(r.data_diagnostico.isoformat(), f'{r.tipo} #{r.id}: {r.descricao_clinica}') for r in d['diagnoses']]
        events += [(r.data_intervencao.isoformat()[:10], f'Intervenção #{r.id}: {r.tipo}') for r in d['interventions']]
        events += [(r['recorded_at'][:10], f"{r['instrument']} — aplicação #{r['application_id']}") for g in d['assessments'].values() for r in g['applications']]
        events += [((r.data_realizacao or r.data_agendada).isoformat(), f'Sessão #{r.id}: {r.status}') for r in d['sessions']]
        return section(self.code, '5. Timeline e evidências assistenciais', 8, [f'{date_text(datetime.fromisoformat(day))}: {text}.' for day, text in sorted(events)])


class Considerations(BaseSectionBuilder):
    code = 'MENTAL_CONSIDERATIONS'
    def build(self, c):
        return section(self.code, 'Considerações assistenciais', 11, [
            'Check-ins são descritivos. Instrumentos de rastreamento não constituem diagnóstico. Ausência de registros não significa ausência de sintomas.',
            'Solicitação de apoio autorreferida descreve a resposta da Pessoa; não estabelece risco, urgência, encaminhamento ou atendimento solicitado. Nenhuma recomendação adicional é produzida por este relatório.'])


class Provenance(BaseSectionBuilder):
    code = 'MENTAL_PROVENANCE'
    def build(self, c):
        d = data(c)
        paragraphs = []
        for r in d['checkins']:
            recorder = (f'Pessoa respondente #{r.respondente_pessoa_id}' if r.modalidade == 'AUTORRELATO' else
                        f'Profissional #{r.registrador_profissional_id}')
            paragraphs.append(f'Check-in #{r.id}: canal {r.canal}; modalidade {r.modalidade}; respondente Pessoa #{r.respondente_pessoa_id}; registrador: {recorder}.')
        for key in ('diagnoses', 'interventions'):
            for r in d[key]:
                paragraphs.append(f'{"Diagnóstico" if key == "diagnoses" else "Intervenção"} #{r.id}: usuário registrador #{r.registrador_usuario_id}; profissional #{r.registrador_profissional_id}.')
        for group in d['assessments'].values():
            for r in group['applications']:
                paragraphs.append(f"{r['instrument']} #{r['application_id']}: registro #{r['record_id']}; usuário #{r['author']['usuario_id']}; profissional #{r['author']['profissional_id']}.")
        for r in d['sessions']:
            if r.autor_usuario_id is not None: paragraphs.append(f'Sessão #{r.id}: autor usuário #{r.autor_usuario_id}; {r.autor_nome or "nome não informado"}.')
        return section(self.code, 'Proveniência', 12, paragraphs)


MENTAL_SECTIONS = [Identification, Period, Summary, Dimensions, Wellbeing, Assessments, Diagnoses,
                   Interventions, Plans, Sessions, Narrative, Considerations, Provenance]
