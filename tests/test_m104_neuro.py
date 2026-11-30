import unittest
from datetime import date
from types import SimpleNamespace
from app.services.report_engine.providers.neuro_period_provider import period_evidence, FIELDS


def record(day, **changes):
    values = dict(id=day, data=date(2026, 11, day), sono_qualidade=4,
        irritabilidade=0, crise_sensorial=0, evacuacao=True, consistencia_fezes=4,
        tempo_tela='MENOS_1H', seletividade_alimentar='NENHUMA', aceitou_alimento_novo=True)
    values.update(changes)
    return SimpleNamespace(**values)


class PeriodTests(unittest.TestCase):
    def test_no_records(self):
        result = period_evidence([], date(2026,11,20), date(2026,11,24))
        self.assertIsNone(result['reading'])
        self.assertIsNone(result['delta'])

    def test_single(self):
        result = period_evidence([record(20)], date(2026,11,20), date(2026,11,24))
        self.assertEqual(result['reading']['tendencia'], 'sem_dados')
        self.assertEqual(result['reading']['pontuacao_risco'], 0)

    def test_future_excluded_and_order(self):
        result = period_evidence([record(25, irritabilidade=5),record(21),record(20)],date(2026,11,20),date(2026,11,24))
        self.assertEqual(result['count'],2)
        self.assertEqual([p['date'] for p in result['points']],['2026-11-20','2026-11-21'])
        self.assertEqual(result['reading']['pontuacao_risco'],0)

    def test_missing_never_favorable(self):
        for field in FIELDS:
            with self.subTest(field=field):
                result = period_evidence([record(20, **{field:None})],date(2026,11,20),date(2026,11,24))
                self.assertIsNone(result['reading'])
                self.assertIsNone(result['points'][0]['score'])

    def test_approved_synthetic_trajectories(self):
        trajectories = [[{'sono_qualidade': 2, 'irritabilidade': 2, 'crise_sensorial': 1, 'evacuacao': True, 'consistencia_fezes': 4, 'tempo_tela': '2_4H', 'seletividade_alimentar': 'MODERADA', 'aceitou_alimento_novo': False}, {'sono_qualidade': 3, 'irritabilidade': 2, 'crise_sensorial': 1, 'evacuacao': True, 'consistencia_fezes': 4, 'tempo_tela': '1_2H', 'seletividade_alimentar': 'MODERADA', 'aceitou_alimento_novo': False}, {'sono_qualidade': 4, 'irritabilidade': 1, 'crise_sensorial': 1, 'evacuacao': True, 'consistencia_fezes': 4, 'tempo_tela': '1_2H', 'seletividade_alimentar': 'LEVE', 'aceitou_alimento_novo': False}, {'sono_qualidade': 4, 'irritabilidade': 1, 'crise_sensorial': 0, 'evacuacao': True, 'consistencia_fezes': 4, 'tempo_tela': '1_2H', 'seletividade_alimentar': 'LEVE', 'aceitou_alimento_novo': True}, {'sono_qualidade': 5, 'irritabilidade': 0, 'crise_sensorial': 0, 'evacuacao': True, 'consistencia_fezes': 4, 'tempo_tela': 'MENOS_1H', 'seletividade_alimentar': 'NENHUMA', 'aceitou_alimento_novo': True}], [{'sono_qualidade': 4, 'irritabilidade': 1, 'crise_sensorial': 1, 'evacuacao': True, 'consistencia_fezes': 4, 'tempo_tela': '1_2H', 'seletividade_alimentar': 'LEVE', 'aceitou_alimento_novo': False}, {'sono_qualidade': 4, 'irritabilidade': 1, 'crise_sensorial': 1, 'evacuacao': True, 'consistencia_fezes': 4, 'tempo_tela': '1_2H', 'seletividade_alimentar': 'LEVE', 'aceitou_alimento_novo': False}, {'sono_qualidade': 4, 'irritabilidade': 1, 'crise_sensorial': 1, 'evacuacao': True, 'consistencia_fezes': 4, 'tempo_tela': '1_2H', 'seletividade_alimentar': 'LEVE', 'aceitou_alimento_novo': False}, {'sono_qualidade': 4, 'irritabilidade': 1, 'crise_sensorial': 1, 'evacuacao': True, 'consistencia_fezes': 4, 'tempo_tela': '1_2H', 'seletividade_alimentar': 'LEVE', 'aceitou_alimento_novo': False}, {'sono_qualidade': 4, 'irritabilidade': 1, 'crise_sensorial': 1, 'evacuacao': True, 'consistencia_fezes': 4, 'tempo_tela': '1_2H', 'seletividade_alimentar': 'LEVE', 'aceitou_alimento_novo': False}], [{'sono_qualidade': 4, 'irritabilidade': 1, 'crise_sensorial': 0, 'evacuacao': True, 'consistencia_fezes': 4, 'tempo_tela': '1_2H', 'seletividade_alimentar': 'LEVE', 'aceitou_alimento_novo': False}, {'sono_qualidade': 3, 'irritabilidade': 2, 'crise_sensorial': 1, 'evacuacao': True, 'consistencia_fezes': 4, 'tempo_tela': '1_2H', 'seletividade_alimentar': 'LEVE', 'aceitou_alimento_novo': False}, {'sono_qualidade': 3, 'irritabilidade': 2, 'crise_sensorial': 1, 'evacuacao': True, 'consistencia_fezes': 4, 'tempo_tela': '2_4H', 'seletividade_alimentar': 'MODERADA', 'aceitou_alimento_novo': False}, {'sono_qualidade': 2, 'irritabilidade': 2, 'crise_sensorial': 2, 'evacuacao': True, 'consistencia_fezes': 4, 'tempo_tela': '2_4H', 'seletividade_alimentar': 'MODERADA', 'aceitou_alimento_novo': False}, {'sono_qualidade': 2, 'irritabilidade': 3, 'crise_sensorial': 2, 'evacuacao': True, 'consistencia_fezes': 4, 'tempo_tela': 'MAIS_4H', 'seletividade_alimentar': 'MODERADA', 'aceitou_alimento_novo': False}]]
        for values, scores, trend in zip(trajectories, ([9,7,4,2,0],[4,4,4,4,4],[3,6,8,10,12]), ("melhora","estavel","piora")):
            result = period_evidence([record(20+i, **v) for i,v in enumerate(values)],date(2026,11,20),date(2026,11,24))
            self.assertEqual([p["score"] for p in result["points"]],scores)
            self.assertEqual(result["reading"]["tendencia"],trend)

class TimelineTests(unittest.TestCase):
    def test_clinical_date_audit_and_author_are_separate(self):
        from unittest.mock import Mock, patch
        from datetime import datetime
        from app.services.timeline_service import TimelineService
        row = SimpleNamespace(id=1,paciente_id=22,data_registro=date(2026,11,24),criado_em=datetime(2026,11,29,20),
            origem='PROFISSIONAL',criado_por_usuario_id=11,observacao='Sintético',sono_qualidade=None,
            irritabilidade=None,crise_sensorial=None,tempo_tela=None,seletividade_alimentar=None,aceitou_alimento_novo=None)
        db=Mock()
        db.execute.side_effect=[Mock(fetchall=lambda:[row]),Mock(fetchall=lambda:[]),Mock(fetchall=lambda:[])]
        with patch('app.services.timeline_service.TimelineEventService.obter_eventos_paciente',return_value=[dict(id=2, tipo_evento='SESSAO_REALIZADA', data='2026-11-23T10:00:00')]):
            events=TimelineService.get_neuro_legacy_timeline(db,22)
        self.assertEqual(events[0]['data_assistencial'],'2026-11-24')
        self.assertEqual(events[0]['lancado_em'],'2026-11-29T20:00:00+00:00')
        self.assertEqual(events[0]['autor_usuario_id'],11)
        self.assertEqual(events[0]['data'],events[0]['lancado_em'])
        self.assertEqual(events[1]['data_assistencial'],'2026-11-23')
        self.assertNotIn('lancado_em',events[1])
        sql=str(db.execute.call_args_list[0].args[0])
        self.assertIn('contexto_assistencial_id IS NULL',sql)
        self.assertIn('rl.modulo_id = 1',sql)
        self.assertEqual(db.execute.call_args_list[0].args[1],{'paciente_id':22})
