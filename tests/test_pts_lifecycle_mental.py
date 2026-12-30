"""Directed contextual lifecycle on the existing disposable PostgreSQL fixture."""
from sqlalchemy import text
from test_planejamento_mental import PlanningTests

class MentalLifecycleTests(PlanningTests):
    def snapshot(self):
        return [self.db.execute(text('SELECT * FROM '+table+' ORDER BY id')).all()
                for table in ('pts','pts_objetivos','agenda_cuidados','sessoes_assistenciais')]

    def test_closed_plan_commands_and_existing_sessions(self):
        saved=self.request('POST',self.suffix,self.payload)
        self.assertEqual(saved.status_code,201,saved.text);pid=saved.json()['id']
        base=self.suffix+f'/{pid}'
        r=self.request('POST',base+'/cronograma');self.assertEqual(r.status_code,200,r.text)
        sessions=self.db.execute(text('SELECT * FROM sessoes_assistenciais ORDER BY id')).all()
        self.assertGreater(len(sessions),0)
        from app.services.sessoes_mentais import SessoesMentaisService
        service = SessoesMentaisService()
        session_id = sessions[0].id
        detail_before = service.operational_detail(self.db, session_id, self.actor)
        self.assertTrue(detail_before['pode_registrar'])
        self.assertEqual(self.request('PUT',f'/{self.plan}/encerrar').status_code,200)
        before=self.snapshot()
        detail_after = service.operational_detail(self.db, session_id, self.actor)
        self.assertEqual(detail_before, detail_after)
        for method,path,payload in [('PUT',f'/{self.plan}',{'objetivo_geral':'blocked'}),('POST',f'/{self.plan}/objetivos',{'descricao':'blocked'}),('PUT',f'/{self.plan}/objetivos/{self.objective}',{'descricao':'blocked'}),('POST',self.suffix,self.payload),('PUT',base,self.payload),('POST',base+'/cronograma',None)]:
            r=self.request(method,path,payload);self.assertEqual(r.status_code,409,(path,r.text));self.assertEqual(before,self.snapshot())
        r=self.request('GET',base+'/cronograma');self.assertEqual(r.status_code,200,r.text)
        self.assertEqual(r.json()['quantidade_materializada'],len(sessions));self.assertFalse(r.json()['pode_registrar']);self.assertEqual(r.json()['proposta'],[])
        self.assertEqual(self.request('GET',self.suffix).status_code,200)
        self.assertEqual(self.request('PUT',f'/{self.plan}/reabrir').status_code,200)
        r=self.request('PUT',f'/{self.plan}/objetivos/{self.objective}',{'descricao':'authorized'});self.assertEqual(r.status_code,200,r.text)
        self.assertEqual(self.request('POST',self.suffix,self.payload).status_code,201)
        self.assertEqual(sessions,self.db.execute(text('SELECT * FROM sessoes_assistenciais ORDER BY id')).all())

    def test_closed_plan_without_sessions_has_no_new_schedule_proposal(self):
        saved=self.request('POST',self.suffix,self.payload);self.assertEqual(saved.status_code,201,saved.text)
        base=self.suffix+f"/{saved.json()['id']}"
        self.assertEqual(self.request('PUT',f'/{self.plan}/encerrar').status_code,200)
        before=self.snapshot()
        r=self.request('GET',base+'/cronograma');self.assertEqual(r.status_code,200,r.text)
        self.assertEqual(r.json()['proposta'],[]);self.assertFalse(r.json()['pode_registrar']);self.assertEqual(before,self.snapshot())
        self.assertEqual(self.request('PUT',f'/{self.plan}/reabrir').status_code,200)
        self.assertTrue(self.request('GET',base+'/cronograma').json()['proposta'])
        self.assertEqual(self.request('PUT',base,dict(self.payload,observacoes='authorized')).status_code,200)
