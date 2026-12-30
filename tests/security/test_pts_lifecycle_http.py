"""Directed lifecycle regression: real JWT/ASGI, synthetic in-memory database, no network."""
import unittest
import test_pts_access_http as foundation
from sqlalchemy import select
from app.models import PTS, PTSObjetivo, AgendaCuidado, SessaoAssistencial

class LifecycleHTTP(unittest.TestCase):
    setUp = foundation.PTSAccessHTTP.setUp
    request = foundation.PTSAccessHTTP.request
    denied = foundation.PTSAccessHTTP.denied

    def snapshot(self):
        return [self.db.execute(select(m.__table__).order_by(m.id)).all()
                for m in (PTS, PTSObjetivo, AgendaCuidado, SessaoAssistencial)]

    def test_neuro_and_cardio_closed_commands_rollback_and_reopen(self):
        for plan,line,agenda in [(101,2,501),(102,1,502)]:
            with self.subTest(line=line):
                if agenda==502:
                    self.db.add(AgendaCuidado(id=agenda,pts_id=plan,objetivo_id=plan,atividade_id=line,ocupacao_id=1,profissional_id=70,frequencia_semanal=1,duracao_minutos=30,quantidade_sessoes=1,data_inicio=foundation.DAY,status='PLANEJADO'));self.db.commit()
                payload=dict(pts_id=plan,objetivo_id=plan,atividade_id=line,ocupacao_id=1,profissional_id=70,frequencia_semanal=1,duracao_minutos=30,quantidade_sessoes=1,data_inicio=foundation.DAY.isoformat())
                self.assertEqual(self.request('POST',f'/scheduling/agenda/{agenda}/sugerir')[0],200)
                confirm={'cronograma':[{'numero':1,'data':foundation.DAY.isoformat()}]}
                self.assertEqual(self.request('POST',f'/scheduling/agenda/{agenda}/confirmar',confirm)[0],200)
                sessions=self.db.execute(select(SessaoAssistencial.__table__)).all()
                self.assertEqual(self.request('PUT',f'/pts/{plan}/encerrar')[0],200)
                self.assertEqual(self.request('GET',f'/agenda-cuidados/objetivo/{plan}')[0],200)
                self.assertEqual(self.request('GET',f'/pts/{plan}/objetivos')[0],200)
                commands=[('POST',f'/pts/{plan}/objetivos',{'descricao':'blocked'}),('PUT',f'/pts/objetivos/{plan}',{'descricao':'blocked'}),('POST','/agenda-cuidados/',payload),('PUT',f'/agenda-cuidados/{agenda}',{'observacoes':'blocked'}),('DELETE',f'/agenda-cuidados/{agenda}',None),('PATCH',f'/agenda-cuidados/{agenda}/frequencia',{'status_execucao':'REALIZADO'}),('POST',f'/scheduling/agenda/{agenda}/sugerir',None),('POST',f'/scheduling/agenda/{agenda}/confirmar',confirm)]
                for method,path,body in commands:self.denied(method,path,body,409)
                self.assertEqual(self.request('PUT',f'/pts/{plan}/reabrir')[0],200)
                self.assertEqual(self.db.get(PTSObjetivo,plan).descricao,'PROTECTED_SYNTHETIC')
                self.assertIsNotNone(self.db.get(AgendaCuidado,agenda))
                self.assertEqual(self.request('PUT',f'/pts/objetivos/{plan}',{'descricao':'authorized'})[0],200)
                self.assertEqual(self.request('POST',f'/pts/{plan}/objetivos',{'descricao':'new'})[0],200)
                self.assertEqual(self.request('PUT',f'/agenda-cuidados/{agenda}',{'observacoes':'authorized'})[0],200)
                self.assertEqual(self.request('PATCH',f'/agenda-cuidados/{agenda}/frequencia',{'status_execucao':'REALIZADO'})[0],200)
                code,new=self.request('POST','/agenda-cuidados/',payload);self.assertEqual(code,200)
                self.assertEqual(self.request('DELETE',f"/agenda-cuidados/{new['id']}")[0],200)
                self.assertEqual(sessions,self.db.execute(select(SessaoAssistencial.__table__)).all())

    def test_closed_state_does_not_bypass_authorization(self):
        self.db.get(PTS,101).status='ENCERRADO';self.db.commit()
        self.user.clinica_id=2;self.db.commit()
        self.denied('POST','/pts/101/objetivos',{'descricao':'blocked'},403)

    def test_existing_session_context_remains_available_after_close(self):
        from app.services.session_service import SessionService
        self.assertEqual(self.request('POST','/scheduling/agenda/501/confirmar',{'cronograma':[{'numero':1,'data':foundation.DAY.isoformat()}]})[0],200)
        sid=self.db.query(SessaoAssistencial.id).scalar()
        self.assertEqual(self.request('PUT','/pts/101/encerrar')[0],200)
        before=self.snapshot()
        session,plan,line=SessionService().context(self.db,sid,self.user)
        self.assertEqual((session.id,plan.status,line.module_id),(sid,'ENCERRADO',2))
        self.assertEqual(before,self.snapshot())
