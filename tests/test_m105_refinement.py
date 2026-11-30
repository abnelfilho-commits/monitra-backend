from test_m105_mental_presentation import representative_context
from test_report_mental_layout import report
from app.services.report_engine.sections.mental_health import instrument_max, comparative_rows
from app.services.mental_health_engine import describe_checkins
from app.services.clinical_engine.assessments.phq9_engine import PHQ9Engine
from types import SimpleNamespace as NS
import unittest


def refined_fixture():
    c=representative_context();d=c.collected_data['MENTAL_HEALTH_PROVIDER']
    a=d['assessments']['PHQ-9']['applications'][0];a['instrument']='PHQ9'
    answers={f'phq9_{i}':'1' if i!=8 else '0' for i in range(1,10)}
    a['result']=PHQ9Engine().executar(NS(modulo_id=3,metadata={'contexto_assistencial_id':2},respostas=answers))
    d['diagnoses'][0].status='ATIVO'
    return c

class RefinementTests(unittest.TestCase):
    def test_real_phq_code_version_and_maximum(self):
        c=refined_fixture();a=c.collected_data['MENTAL_HEALTH_PROVIDER']['assessments']['PHQ-9']['applications'][0]
        self.assertEqual(a['result']['score'],8);self.assertEqual(instrument_max(a),27)
        self.assertIn('8/27',str(report(c).get_section('MENTAL_ASSESSMENTS')))
        a['result']['versao']='unknown';self.assertEqual(instrument_max(a),'não informado')
    def test_official_item9_in_single_executive_attention(self):
        c=refined_fixture();a=c.collected_data['MENTAL_HEALTH_PROVIDER']['assessments']['PHQ-9']['applications'][0]
        c.clinical_reading.alerts=a['result']['alertas'][:]
        components=report(c).get_section('MENTAL_SUMMARY').components
        boxes=[x for x in components if x.data.get('heading')=='Pontos de atenção assistencial']
        self.assertEqual(len(boxes),1);self.assertEqual(boxes[0].data['paragraphs'].count(a['result']['alertas'][0]),1)
        self.assertTrue(boxes[0].data['single_heading'])
    def test_extremes_not_official_trend_and_missing(self):
        c=refined_fixture();d=c.collected_data['MENTAL_HEALTH_PROVIDER'];d['checkins']=d['checkins'][:3]
        for r,v in zip(d['checkins'],['RUIM','MUITO_BOM','REGULAR']):r.respostas['humor']=v
        d['checkins'][0].respostas['trabalho']='NAO_SE_APLICA';d['checkins'][-1].respostas['energia']=None
        c.clinical_reading=NS(**describe_checkins(d['checkins']));rows=comparative_rows(c)
        self.assertEqual(rows[0][3:],[ 'Mais favorável','oscilação observada'])
        self.assertEqual(rows[6][1],'Não se aplica');self.assertEqual(rows[6][3],'Não comparável')
        self.assertEqual(rows[4][2],'Não informado');self.assertEqual(rows[4][3],'Não comparável')
    def test_overview_keeps_all_points_independent_and_no_mutation(self):
        c=refined_fixture();records=c.collected_data['MENTAL_HEALTH_PROVIDER']['checkins'];records[1].data_hora=records[0].data_hora
        s=report(c).get_section('MENTAL_DIMENSIONS');overview=next(x for x in s.components if x.type=='MENTAL_OVERVIEW')
        self.assertEqual(len(overview.data['dimensions']),7)
        for d in overview.data['dimensions']:self.assertEqual([p['id'] for p in d['points']],list(range(1,10)))
        self.assertEqual(len([x for x in s.components if x.type=='MENTAL_DIMENSION']),7)
