"""Presentation only for CLN-001; no scoring or clinical classification rules."""
from dataclasses import replace
from decimal import Decimal
import re
import math
from xml.sax.saxutils import escape

from reportlab.graphics.shapes import Drawing, Line, Circle, Rect, Polygon, String
from reportlab.lib import colors
from reportlab.platypus import Paragraph, Table, TableStyle, KeepTogether, Spacer
from ..models import ReportSection, ReportComponent
from ..presentation import format_date_pt_br

LABELS = {
    'sono_qualidade': 'Qualidade do sono', 'irritabilidade': 'Irritabilidade',
    'crise_sensorial': 'Crises sensoriais', 'evacuacao': 'Evacuação',
    'consistencia_fezes': 'Consistência das fezes', 'tempo_tela': 'Tempo de tela',
    'seletividade_alimentar': 'Seletividade alimentar',
    'aceitou_alimento_novo': 'Aceitou alimento novo',
}


def number(value):
    return format(Decimal(str(value)).normalize(), 'f').replace('.', ',')


def label(value):
    return {'atencao': 'Atenção', 'critico': 'Crítico', 'baixo_risco': 'Baixo risco',
            'alto_risco': 'Alto risco', 'estavel': 'Estável', 'melhora': 'Melhora',
            'piora': 'Piora', 'sem_dados': 'Não disponível'}.get(
                str(value).lower(), str(value).replace('_', ' ').capitalize())


def value_text(field, value):
    if value is None:
        return 'Não informado'
    if isinstance(value, bool):
        return 'Sim' if value else 'Não'
    if isinstance(value, (int, float, Decimal)):
        if field == 'consistencia_fezes' and value in range(1, 8):
            return 'Bristol — Tipo ' + number(value)
        return number(value)
    return {'1a2h': 'De 1 a 2 horas', '2a4h': 'De 2 a 4 horas',
            '1_2H': 'De 1 a 2 horas', '2_4H': 'De 2 a 4 horas',
            'MENOS_1H': 'Menos de 1 hora', 'MAIS_4H': 'Mais de 4 horas',
            'LEVE': 'Leve', 'MODERADA': 'Moderada', 'GRAVE': 'Grave',
            'NENHUMA': 'Nenhuma'}.get(str(value), str(value))


def variation(delta):
    if delta is None:
        return 'Não disponível'
    if delta == 0:
        return 'Sem variação'
    return '{} de {} {}'.format('Redução' if delta < 0 else 'Aumento',
                               number(abs(delta)), 'ponto' if abs(delta) == 1 else 'pontos')


def observed_change(field, initial, final):
    # No qualitative inference: numeric direction or categorical change only.
    if initial is None or final is None:
        return 'Informação incompleta'
    if initial == final:
        return 'Sem mudança observada'
    if field in ('sono_qualidade', 'irritabilidade', 'crise_sensorial'):
        delta = final - initial
        return ('Aumento' if delta > 0 else 'Redução') + ' de ' + number(abs(delta))
    return 'Mudança observada'


def narrative(text):
    """Exact generated phrases only; never changes clinical decision logic."""
    for before, after in (
        ('leitura clínica oficial', 'leitura atual calculada pela plataforma'),
        ('Foram definidos 1 objetivos terapêuticos.', 'Foi definido 1 objetivo terapêutico.'),
        ('Outras 0 permanecem agendadas.', 'Não há sessões agendadas.'),
        ('Outras 1 permanecem agendadas.', 'Uma sessão permanece agendada.'),
        ('1 sessões planejadas', '1 sessão planejada'),
        ('1 sessões assistenciais', '1 sessão assistencial'),
        ('1 eventos longitudinais', '1 evento longitudinal'),
        ('1 eventos clínicos longitudinais', '1 evento clínico longitudinal'),
        ('1 sessões foram realizadas', '1 sessão foi realizada'),
        ('atencao', 'atenção'), ('Critico', 'Crítico'),
    ):
        text = re.sub(r'(?<!\w)' + re.escape(before), lambda match: after, text)
    return text


def sections_for_pdf(report):
    """Reorder presentation copies; consolidate repeated facts without changing calculations."""
    by_code = {s.code: s for s in report.sections}
    period = by_code.get('NEURO_PERIOD')
    if not period:
        return report.sections
    output = []
    for code in ('IDENTIFICATION', 'TEMPORAL_SCOPE'):
        if code in by_code:
            section = by_code[code]
            if code == 'TEMPORAL_SCOPE':
                scope = ('Eventos: ' + format_date_pt_br(report.period_start) + ' a ' +
                         format_date_pt_br(report.period_end) + ' (inclusive). Leitura atual: referência ' +
                         format_date_pt_br(period.metadata.get('current_reference'), 'indisponível') +
                         '; não representa avaliação histórica no encerramento do período. '
                         'PTS e planejamentos: sobreposição de datas; status e objetivos atuais, sem reconstrução histórica. '
                         'Sessões e avaliações: restritas ao período; status das sessões conforme registro atual. '
                         'Contextos ativos anteriores são separados. Na ausência de data clínica, usa-se a data de criação, identificada como técnica.')
                section = replace(section, components=[replace(section.components[0], data=scope)] + section.components[1:])
            output.append(section)
    output.append(replace(period, title='1. Visão executiva | período selecionado',
                          components=[c for c in period.components if c.type != 'NEURO_EVOLUTION']))
    current = by_code.get('CURRENT_STATUS')
    if current:
        card = next((c.data for c in current.components if c.type == 'STATUS_CARD'), {})
        risk, trend = card.get('risk'), card.get('trend')
        redundant = ('A leitura clínica oficial indica ' + str(risk).replace('_', ' ').lower() +
                     '. A tendência clínica atual é ' + ('estável' if str(trend).lower() == 'estavel' else str(trend).lower()) + '.')
        output.append(replace(current, title='Leitura atual | referência ' +
                              format_date_pt_br(period.metadata.get('current_reference'), 'indisponível'),
                              components=[c for c in current.components if not (c.type == 'TEXT' and c.data == redundant)]))
    output.append(ReportSection('NEURO_EVIDENCE', '2. Evidências longitudinais', 0,
                               [c for c in period.components if c.type == 'NEURO_EVOLUTION']))
    output.append(ReportSection('NEURO_JOURNEY', '3. Jornada assistencial', 0, [ReportComponent(
        'PLAIN_TEXT', 'PTS e planejamentos: contexto atual com sobreposição ao período. '
        'Sessões: ocorrências no período, com status atualmente registrado.')]))
    used = {'IDENTIFICATION', 'TEMPORAL_SCOPE', 'NEURO_PERIOD', 'CURRENT_STATUS'}
    current_text = {c.data for c in current.components if c.type == 'TEXT'} if current else set()
    for section in report.sections:
        if section.code in used:
            continue
        components = []
        for c in section.components:
            # The current reading sentence is already shown with its status card.
            if section.code == 'EXECUTIVE_SUMMARY' and c.type == 'TEXT':
                paragraphs = [p for p in c.data.split('\n\n') if p not in current_text]
                components.append(replace(c, data='\n\n'.join(paragraphs)))
            else:
                components.append(c)
        title = section.title
        if section.code in ('CLINICAL_INTERPRETATION', 'RECOMMENDATIONS'):
            title += ' | contexto atual, não conclusão histórica'
        output.append(replace(section, title=title, components=components))
    return output


def metrics(data, width, styles):
    points, reading = data['points'], data['reading']
    items = [('Risco ao fim do período', label(reading['risco_atual']) if reading else 'Não disponível'),
             ('Tendência no período', label(reading['tendencia']) if reading else 'Não disponível'),
             ('Registros considerados', str(data['count'])),
             ('Pontuação inicial', value_text('', points[0]['score']) if points else 'Não informado'),
             ('Pontuação final', value_text('', points[-1]['score']) if points else 'Não informado'),
             ('Variação da pontuação', variation(data['delta']))]
    rows = []
    for offset in (0, 3):
        rows.append([[Paragraph(escape(value), styles['status_value']),
                      Paragraph(escape(title), styles['metadata'])] for title, value in items[offset:offset+3]])
    table = Table(rows, colWidths=[width/3]*3)
    table.setStyle(TableStyle([
        ('BACKGROUND',(0,0),(-1,-1),colors.HexColor('#EFF6FF')),
        ('BOX',(0,0),(-1,-1),.7,colors.HexColor('#CBD5E1')),
        ('INNERGRID',(0,0),(-1,-1),.5,colors.white),
        ('VALIGN',(0,0),(-1,-1),'TOP'),
        ('LEFTPADDING',(0,0),(-1,-1),10), ('TOPPADDING',(0,0),(-1,-1),6),
        ('BOTTOMPADDING',(0,0),(-1,-1),6)]))
    return [table, Spacer(1, 8)]


def _marker(drawing, x, y, color, index):
    # Concentric, distinct shapes keep coincident observations visible.
    if index == 0:
        shape = Circle(x, y, 5, strokeColor=color, fillColor=None)
    elif index == 1:
        shape = Rect(x-3, y-3, 6, 6, strokeColor=color, fillColor=None)
    else:
        shape = Polygon([x,y+2,x-2,y-2,x+2,y-2], strokeColor=color, fillColor=color)
    drawing.add(shape)


def chart(points, width, combined=False):
    height = 172 if combined else 160
    d = Drawing(width, height)
    d.add(String(0, height-13, 'Sono, irritabilidade e crises sensoriais' if combined else
                 'Evolução da pontuação de risco', fontName='Helvetica-Bold', fontSize=10))
    series = [('sono_qualidade','#22a559',0,'Sono (1–5)'),
              ('irritabilidade','#a87600',1,'Irritabilidade (0–4)'),
              ('crise_sensorial','#ef4444',2,'Crises (0–3)')] if combined else [('score','#2563eb',0,'')]
    values = [(p['indicators'].get(field) if combined else p['score']) for p in points for field,*_ in series]
    maximum = max([float(v) for v in values if v is not None]+[5 if combined else 1])
    maximum = math.ceil(maximum / 5) * 5
    left, right, bottom, top = 30, width-18, 30, height-48
    for tick in range(6):
        value = maximum*tick/5
        y = bottom+(top-bottom)*tick/5
        d.add(Line(left,y,right,y,strokeColor=colors.HexColor('#E2E8F0'),strokeWidth=.5))
        d.add(String(left-7,y-2,number(round(value,1)),textAnchor='end',fontName='Helvetica',fontSize=7))
    for i,p in enumerate(points):
        x=left+(right-left)*(i/(len(points)-1) if len(points)>1 else .5)
        d.add(String(x,14,format_date_pt_br(p['date'])[:5],textAnchor='middle',fontName='Helvetica',fontSize=8))
    for field,color,index,title in series:
        col=colors.HexColor(color)
        if combined:
            lx=9+index*width/3
            _marker(d,lx,height-29,col,index)
            d.add(String(lx+10,height-32,title,fontName='Helvetica',fontSize=8))
        previous=None
        for i,p in enumerate(points):
            value=p['indicators'].get(field) if combined else p['score']
            if value is None:
                previous=None
                continue
            x=left+(right-left)*(i/(len(points)-1) if len(points)>1 else .5)
            y=bottom+(top-bottom)*float(value)/maximum
            if previous:
                d.add(Line(*previous,x,y,strokeColor=col,strokeWidth=1.4,
                           strokeDashArray=([5,3] if index==1 else [1,3] if index==2 else None)))
            _marker(d,x,y,col,index)
            if not combined:
                d.add(String(x,y+9,number(value),textAnchor='middle',fontName='Helvetica-Bold',fontSize=9))
            previous=(x,y)
    return d


def evolution(data, width, styles):
    points=data['points'];out=[]
    if not points:
        return [Paragraph('Sem registros no período; gráficos e comparação indisponíveis.',styles['body'])]
    for offset in range(0,len(points),10):
        chunk=points[offset:offset+10]
        out.extend([chart(chunk,width), Spacer(1,6), chart(chunk,width,True), Spacer(1,4)])
    out.append(Paragraph('Valores registrados, sem normalização entre escalas. Lacunas indicam dados ausentes. '
                         'As linhas ligam apenas observações consecutivas conhecidas, sem estimar valores intermediários.',styles['metadata']))
    rows=[[Paragraph(escape(t),styles['metadata']) for t in ('Indicador','Inicial · '+format_date_pt_br(points[0]['date'])[:5],'Final · '+format_date_pt_br(points[-1]['date'])[:5],'Mudança observada')]]
    for field in LABELS:
        first,last=points[0]['indicators'][field],points[-1]['indicators'][field]
        rows.append([Paragraph(escape(t),styles['metadata']) for t in
                     (LABELS[field],value_text(field,first),value_text(field,last),observed_change(field,first,last))])
    table=Table(rows,colWidths=[width*.30,width*.22,width*.22,width*.26],repeatRows=1)
    table.setStyle(TableStyle([
        ('BACKGROUND',(0,0),(-1,0),colors.HexColor('#EFF6FF')),
        ('ROWBACKGROUNDS',(0,1),(-1,-1),[colors.white,colors.HexColor('#F8FAFC')]),
        ('LINEBELOW',(0,0),(-1,0),.7,colors.HexColor('#CBD5E1')),
        ('VALIGN',(0,0),(-1,-1),'TOP'),('TOPPADDING',(0,0),(-1,-1),6),
        ('BOTTOMPADDING',(0,0),(-1,-1),6)]))
    out.extend([Spacer(1,8),KeepTogether([table])])
    return out
