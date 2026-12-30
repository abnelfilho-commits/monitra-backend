"""Synthetic ASGI, real JWT dependency and shared authorization; no network/database outside memory."""
import os
os.environ['DATABASE_URL'] = 'sqlite:///:memory:'
os.environ['SECRET_KEY'] = 'synthetic-local-pts-test-only'
os.environ['ALGORITHM'] = 'HS256'
import asyncio
import json
import socket
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlsplit
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool
from fastapi import FastAPI
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from test_care_plan import MODELS, seed, DAY
from app.database import get_db
from app.models import PTS, PTSObjetivo, Usuario, Profissional, ProfissionalModulo, PacienteModulo, Paciente, ModuloClinico, AgendaCuidado
from app.routers import pts, agenda_cuidados, scheduling
from app.core.security import criar_access_token


class PTSAccessHTTP(unittest.TestCase):
    def setUp(self):
        for target in ('create_connection','getaddrinfo'):
            guard=patch.object(socket,target,side_effect=AssertionError('network forbidden'));guard.start();self.addCleanup(guard.stop)
        guard=patch.object(socket.socket,'connect',side_effect=AssertionError('network forbidden'));guard.start();self.addCleanup(guard.stop)
        self.engine=create_engine('sqlite:///:memory:',poolclass=StaticPool,connect_args={'check_same_thread':False})
        self.addCleanup(self.engine.dispose)
        for model in MODELS: model.__table__.create(self.engine)
        self.db=Session(self.engine);self.addCleanup(self.db.close);seed(self.db)
        self.user=self.db.get(Usuario,50);self.user.perfil='PROFISSIONAL';self.user.profissional_id=70;self.user.ativo=True
        for pid,patient,line,context in [(101,40,2,None),(102,40,1,None),(103,30,1,None),(104,40,2,777),(105,40,None,None)]:
            self.db.add(PTS(id=pid,paciente_id=patient,modulo_id=line,contexto_assistencial_id=context,data_inicio=DAY,objetivo_geral='PROTECTED_SYNTHETIC',status='ATIVO'))
            self.db.add(PTSObjetivo(id=pid,pts_id=pid,descricao='PROTECTED_SYNTHETIC',prioridade='ALTA'))
        self.db.add(AgendaCuidado(id=501,pts_id=101,objetivo_id=101,atividade_id=2,ocupacao_id=1,profissional_id=70,frequencia_semanal=1,duracao_minutos=30,quantidade_sessoes=1,data_inicio=DAY,status='PLANEJADO'))
        self.db.commit()
        self.app=FastAPI()
        for router in (pts.router,agenda_cuidados.router,scheduling.router): self.app.include_router(router)
        self.app.dependency_overrides[get_db]=lambda:self.db

    def request(self,method,path,payload=None,token=True):
        url=urlsplit(path);headers=[(b'content-type',b'application/json')]
        if token is not None:
            value=criar_access_token({'sub':'50','tipo':'usuario'}) if token is True else token
            headers.append((b'authorization',('Bearer '+value).encode()))
        async def run():
            messages=[]
            async def receive():return {'type':'http.request','body':json.dumps(payload).encode(),'more_body':False}
            async def send(m):messages.append(m)
            await self.app({'type':'http','http_version':'1.1','method':method,'scheme':'http','path':url.path,'query_string':url.query.encode(),'root_path':'','headers':headers},receive,send)
            return next(m['status'] for m in messages if m['type']=='http.response.start'),json.loads(b''.join(m.get('body',b'') for m in messages if m['type']=='http.response.body'))
        return asyncio.run(run())

    def snapshot(self):
        return [self.db.execute(select(m.__table__).order_by(m.id)).all() for m in (PTS,PTSObjetivo,AgendaCuidado)]

    def denied(self,method,path,payload=None,status=403,token=True):
        before=self.snapshot();code,body=self.request(method,path,payload,token)
        self.assertEqual(code,status,(method,path,body));self.assertNotIn('PROTECTED_SYNTHETIC',json.dumps(body));self.assertEqual(before,self.snapshot())

    def operations(self,identity=101):
        return [('GET',f'/pts/{identity}/objetivos',None),('POST',f'/pts/{identity}/objetivos',{'descricao':'new'}),('PUT',f'/pts/objetivos/{identity}',{'descricao':'changed','pts_id':102}),('PUT',f'/pts/{identity}/encerrar',None),('PUT',f'/pts/{identity}/reabrir',None)]

    def test_authentication_every_pts_operation(self):
        cases=self.operations()+[('GET','/pts/paciente/40?modulo_id=2',None),('POST','/pts',{'paciente_id':20,'modulo_id':2,'data_inicio':DAY.isoformat()})]
        for token in (None,'deliberately-invalid',criar_access_token({'sub':'50','tipo':'responsavel'})):
            for method,path,payload in cases:self.denied(method,path,payload,401,token)

    def test_authorized_cardio_neuro_and_scoped_identity(self):
        for line,identity in ((1,102),(2,101)):
            code,body=self.request('GET',f'/pts/paciente/40?modulo_id={line}')
            self.assertEqual(code,200);self.assertEqual([r['id'] for r in body],[identity]);self.assertEqual(body[0]['paciente_id'],40)
            self.assertEqual(body[0]['modulo_id'],line);self.assertEqual(body[0]['objetivos'][0]['descricao'],'PROTECTED_SYNTHETIC')

    def test_supported_writes_and_persisted_actor(self):
        for patient,line in ((10,1),(20,2)):
            code,plan=self.request('POST','/pts',{'paciente_id':patient,'modulo_id':line,'data_inicio':DAY.isoformat(),'objetivo_geral':'Synthetic'})
            self.assertEqual(code,200);self.assertEqual(self.db.get(PTS,plan['id']).criado_por_usuario_id,50)
            code,obj=self.request('POST',f"/pts/{plan['id']}/objetivos",{'descricao':'Goal'})
            self.assertEqual(code,200)
            code,changed=self.request('PUT',f"/pts/objetivos/{obj['id']}",{'descricao':'Revised','status':'CONCLUIDO','pts_id':104})
            self.assertEqual(code,200);self.assertEqual(changed['status'],'CONCLUIDO');self.assertEqual(self.db.get(PTSObjetivo,obj['id']).pts_id,plan['id'])
            self.assertEqual(self.request('PUT',f"/pts/{plan['id']}/encerrar")[1]['status'],'ENCERRADO')
            self.assertEqual(self.request('PUT',f"/pts/{plan['id']}/reabrir")[1]['status'],'ATIVO')

    def test_missing_and_invalid_creation_line_never_inferred(self):
        for line in (None,999):self.denied('POST','/pts',{'paciente_id':20,'modulo_id':line,'data_inicio':DAY.isoformat()},400)

    def test_no_actor_line_and_manipulated_requested_line(self):
        self.db.query(ProfissionalModulo).filter_by(profissional_id=70,modulo_id=2).delete();self.db.commit()
        self.denied('GET','/pts/paciente/40?modulo_id=2')
        self.assertEqual(self.request('GET','/pts/paciente/40?modulo_id=1')[0],200)
        for method,path,payload in self.operations():self.denied(method,path+'?modulo_id=1',payload)
        self.denied('POST','/pts',{'paciente_id':20,'modulo_id':2,'data_inicio':DAY.isoformat()})

    def test_other_clinic_patient_and_objectives(self):
        self.denied('GET','/pts/paciente/30?modulo_id=1',status=404)
        for method,path,payload in self.operations(103):self.denied(method,path,payload,404)

    def test_unassigned_plan_is_not_a_valid_legacy_exception(self):
        for method,path,payload in self.operations(105):self.denied(method,path,payload,400)
        self.denied('GET','/pts/paciente/40',status=400)
        self.assertIsNone(self.db.get(PTS,105).modulo_id)

    def test_contextual_plan_inaccessible_through_legacy_routes(self):
        for method,path,payload in self.operations(104):self.denied(method,path,payload,404)
        self.assertEqual([x['id'] for x in self.request('GET','/pts/paciente/40?modulo_id=2')[1]],[101])

    def test_inactive_patient_link_history_close_only(self):
        self.db.query(PacienteModulo).filter_by(paciente_id=40,modulo_id=2).update({'ativo':False});self.db.commit()
        self.assertEqual(self.request('GET','/pts/paciente/40?modulo_id=2')[0],200)
        self.assertEqual(self.request('GET','/pts/101/objetivos')[0],200)
        self.assertEqual(self.request('GET','/agenda-cuidados/objetivo/101')[0],200)
        for method,path,payload in self.operations():
            if method=='GET' or path.endswith('/encerrar'):continue
            self.denied(method,path,payload)
        self.denied('POST','/pts',{'paciente_id':40,'modulo_id':2,'data_inicio':DAY.isoformat()})
        self.assertEqual(self.request('PUT','/pts/101/encerrar')[0],200)
        self.assertEqual(self.db.get(PTS,101).status,'ENCERRADO');self.denied('PUT','/pts/101/reabrir')
        for method,path,payload in [('PUT','/agenda-cuidados/501',{'observacoes':'changed'}),('DELETE','/agenda-cuidados/501',None),('POST','/scheduling/agenda/501/sugerir',None),('POST','/scheduling/agenda/501/confirmar',{'cronograma':[{'numero':1,'data':DAY.isoformat()}]})]:self.denied(method,path,payload)

    def test_inactive_link_does_not_bypass_actor_revocation(self):
        self.db.query(PacienteModulo).filter_by(paciente_id=40,modulo_id=2).update({'ativo':False})
        self.db.query(ProfissionalModulo).filter_by(profissional_id=70,modulo_id=2).delete();self.db.commit()
        self.denied('GET','/pts/paciente/40?modulo_id=2');self.denied('PUT','/pts/101/encerrar')

    def test_contextual_only_actor_without_legacy_clinic(self):
        self.user.clinica_id=None;self.user.profissional_id=None;self.db.commit()
        self.denied('GET','/pts/paciente/40?modulo_id=2');self.denied('PUT','/pts/101/encerrar')

    def test_administrators_follow_shared_scope_without_context_bypass(self):
        for role in ('ADMIN','ADMINISTRADOR'):
            self.user.perfil=role;self.user.clinica_id=None;self.user.profissional_id=None;self.db.commit()
            self.assertEqual(self.request('GET','/pts/paciente/30?modulo_id=1')[0],200)
            self.denied('GET','/pts/104/objetivos',status=404);self.denied('PUT','/pts/105/encerrar',status=400)
        self.user.perfil='ADMIN_CLINICA';self.user.clinica_id=1;self.db.commit();self.denied('GET','/pts/103/objetivos',status=404)

    def test_support_read_only_and_disallowed_role(self):
        self.user.perfil='SUPORTE';self.db.commit()
        self.assertEqual(self.request('GET','/pts/101/objetivos')[0],200)
        for method,path,payload in self.operations():
            if method!='GET':self.denied(method,path,payload)
        self.user.perfil='GESTOR';self.db.commit();self.denied('GET','/pts/101/objetivos')

    def test_inactive_user_patient_professional_and_module(self):
        self.user.ativo=False;self.db.commit();self.denied('GET','/pts/101/objetivos',status=401)
        self.user.ativo=True;self.db.get(Profissional,70).ativo=False;self.db.commit();self.denied('GET','/pts/101/objetivos')
        self.db.get(Profissional,70).ativo=True;self.db.get(Paciente,40).ativo=False;self.db.commit();self.denied('GET','/pts/101/objetivos',status=404)
        self.db.get(Paciente,40).ativo=True;self.db.get(ModuloClinico,2).ativo=False;self.db.commit();self.denied('GET','/pts/101/objetivos',status=400)

    def test_orphan_and_unknown_resources_fail_closed(self):
        self.db.add(PTSObjetivo(id=999,pts_id=999,descricao='PROTECTED_SYNTHETIC'));self.db.commit()
        self.denied('PUT','/pts/objetivos/999',{'descricao':'changed'},404)
        self.denied('GET','/pts/999/objetivos',status=404)

    def test_unfiltered_read_cannot_return_other_line_content(self):
        self.db.delete(self.db.get(PTSObjetivo,105));self.db.delete(self.db.get(PTS,105));self.db.commit()
        self.db.query(ProfissionalModulo).filter_by(profissional_id=70,modulo_id=1).delete();self.db.commit()
        self.denied('GET','/pts/paciente/40')
        self.assertEqual(self.request('GET','/pts/paciente/40?modulo_id=2')[0],200)
