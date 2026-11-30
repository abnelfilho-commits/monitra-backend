"""Synthetic presentation fixtures; official engine remains the only comparison source."""
from datetime import date, datetime, timezone, timedelta
from types import SimpleNamespace as NS
import unittest
from test_report_mental_layout import context, report
from app.services.mental_health_engine import describe_checkins, DIMENSIONS
from app.services.report_engine.sections.mental_health import Dimensions, timestamp_text
from app.services.report_engine.renderers.mental_presentation import dimension_component
from app.services.report_engine.renderers.pdf_renderer import PDFRenderer
from reportlab.graphics.shapes import Drawing, Circle, Line
from reportlab.lib.styles import getSampleStyleSheet


def representative_context():
    c=context();c.period_start=date(2026,10,7);c.period_end=date(2026,11,8)
    c.subject['name']='Pessoa demonstrativa local — referência M1.05'
    d=c.collected_data['MENTAL_HEALTH_PROVIDER'];d['checkins']=[]
    for i in range(9):
        stamp=datetime(2026,10,7,tzinfo=timezone.utc)+timedelta(days=i*4 if i<8 else 28,hours=12+i)
        answers={key:options[min(i//2,4)][0] for key,(_,options) in DIMENSIONS.items()}
        answers.update(pedido_ajuda='SIM' if i==5 else 'NAO',evento_relevante='SIM' if i==5 else 'NAO')
        if i==5:answers['evento_descricao']='Observação demonstrativa local; nenhuma pessoa real.'
        if i==3:answers['trabalho']='NAO_SE_APLICA';answers['energia']=None
        d['checkins'].append(NS(id=i+1,data_hora=stamp,data_registro=stamp.date(),baseline=i==0,respostas=answers,
            modalidade='AUTORRELATO' if i%2 else 'ASSISTIDO',canal='WHATSAPP' if i%2 else 'PORTAL_PROFISSIONAL',
            respondente_pessoa_id=5,registrador_profissional_id=None if i%2 else 4))
    c.clinical_reading=NS(**describe_checkins(d['checkins']))
    for key,score in [('PHQ-9',8),('GAD-7',10)]:
        a=d['assessments'][key]['applications'][0];a['recorded_at']='2026-11-08T12:00:00Z';a['result']['score']=score
    for domain in d['assessments']['CBI']['applications'][0]['result']['dominios']:domain['score']=50
    d['assessments']['CBI']['applications'][0]['recorded_at']='2026-11-08T12:00:00Z'
    for key in ['diagnoses','plans','planning']:d[key][0].data_inicio=c.period_start if key!='diagnoses' else None
    d['diagnoses'][0].data_diagnostico=date(2026,10,10)
    d['interventions'][0].data_intervencao=date(2026,10,11)
    d['planning'].append(NS(**{**vars(d['planning'][0]),'id':7}))
    first=d['sessions'][0]
    d['sessions']=[NS(**{**vars(first),'id':i+7,'data_agendada':date(2026,10,12)+timedelta(days=i*6),
        'data_realizacao':date(2026,10,13)+timedelta(days=i*6) if i<3 else None,
        'status':'REALIZADA' if i<3 else 'AGENDADA','narrativa':'Sessão sintética local.' if i<3 else None}) for i in range(5)]
    return c

class PresentationTests(unittest.TestCase):
    def test_dimensions_preserve_official_categories_and_comparison(self):
        c=representative_context();s=Dimensions().build(c)
        self.assertEqual(len(s.components),9)
        for component,(key,(_,options)) in zip([x for x in s.components if x.type=='MENTAL_DIMENSION'],DIMENSIONS.items()):
            self.assertEqual(component.data['categories'],options)
            self.assertEqual(len(component.data['points']),9)
            self.assertEqual(component.data['points'][3]['answer'],c.collected_data['MENTAL_HEALTH_PROVIDER']['checkins'][3].respostas[key])
        self.assertIn('insuficientes',s.components[6].data['comparison'])
        self.assertEqual(s.components[3].data['categories'][-1][0],'NENHUMA')

    def test_gaps_never_connected_and_same_day_kept(self):
        c=representative_context();d=Dimensions().build(c).components[2].data
        d['points']=[dict(id=i,timestamp='07/10/2026 12:00 UTC',answer=a) for i,a in enumerate(['BOM',None,'NAO_SE_APLICA','BOM'])]
        styles=getSampleStyleSheet();styles={'section':styles['Heading2'],'body':styles['BodyText'],'metadata':styles['Normal']}
        flow=dimension_component(d,450,styles)[0]._content
        drawing=next(x for x in flow if isinstance(x,Drawing))
        self.assertEqual(sum(isinstance(x,Circle) for x in drawing.contents),2)
        self.assertEqual(sum(isinstance(x,Line) for x in drawing.contents),5) # only grid, no bridging

    def test_empty_and_single_official_insufficient(self):
        for n in (0,1):
            c=representative_context();c.collected_data['MENTAL_HEALTH_PROVIDER']['checkins']=c.collected_data['MENTAL_HEALTH_PROVIDER']['checkins'][:n]
            c.clinical_reading=NS(**describe_checkins(c.collected_data['MENTAL_HEALTH_PROVIDER']['checkins']))
            for x in [x for x in Dimensions().build(c).components if x.type=='MENTAL_DIMENSION']:self.assertIn('insuficientes' if n else 'indisponível',x.data['comparison'])

    def test_timezone_and_official_text_and_provenance(self):
        self.assertEqual(timestamp_text('2026-11-08T23:00:00-04:00'),'09/11/2026 03:00 UTC')
        c=representative_context();r=report(c)
        self.assertIn(c.clinical_reading.summary,str(r.get_section('MENTAL_SUMMARY')))
        self.assertIn('Observação demonstrativa local',str(r.get_section('MENTAL_WELLBEING')))
        self.assertIn('Data clínica',str(r.get_section('MENTAL_WELLBEING')))
        self.assertIn('Solicitação de apoio',str(r.get_section('MENTAL_WELLBEING')))
        self.assertIn('Alerta oficial sintético',str(r.get_section('MENTAL_ASSESSMENTS')))
