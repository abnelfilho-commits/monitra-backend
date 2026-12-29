"""Real ASGI/auth/SQL on disposable SQLite; no external sockets or credentials."""
import os
os.environ['DATABASE_URL'] = 'sqlite:///:memory:'
os.environ['SECRET_KEY'] = 'synthetic-local-test-only-not-a-deployment-secret'
os.environ['ALGORITHM'] = 'HS256'
import asyncio
import json
import socket
import unittest
from unittest.mock import patch
from datetime import date
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool
from fastapi import FastAPI
from app.database import get_db
from app.models import (Clinica, OcupacaoProfissional, Profissional, Usuario, Paciente,
    ModuloClinico, PacienteModulo, ProfissionalModulo, FormularioModulo, CampoFormulario,
    RegistroLongitudinal, RespostaRegistro)
from app.core.security import criar_access_token
from app.routers.cardiometabolico import router

class AlertHttpTests(unittest.TestCase):
    def setUp(self):
        self.guards = [patch.object(socket, 'create_connection', side_effect=AssertionError('network prohibited')),
                       patch.object(socket, 'getaddrinfo', side_effect=AssertionError('DNS prohibited')),
                       patch.object(socket.socket, 'connect', side_effect=AssertionError('network prohibited'))]
        for guard in self.guards: guard.start(); self.addCleanup(guard.stop)
        self.engine = create_engine('sqlite:///:memory:', poolclass=StaticPool, connect_args={'check_same_thread':False})
        self.addCleanup(self.engine.dispose)
        for model in (Clinica, OcupacaoProfissional, Profissional, Usuario, Paciente, ModuloClinico,
                      PacienteModulo, ProfissionalModulo, FormularioModulo, CampoFormulario,
                      RegistroLongitudinal, RespostaRegistro):
            model.__table__.create(self.engine)
        self.db = Session(self.engine); self.addCleanup(self.db.close)
        self.db.add_all([Clinica(id=i,nome='Synthetic') for i in (1,2)])
        self.db.add(Profissional(id=1,nome='Synthetic',clinica_id=1,ativo=True))
        self.db.add(ModuloClinico(id=2,nome='Synthetic',slug='cardiometabolico',ativo=True))
        self.db.add(ProfissionalModulo(profissional_id=1,modulo_id=2))
        self.db.add(Usuario(id=1,nome='Synthetic',email='test@example.invalid',senha_hash='unused',perfil='PROFISSIONAL',clinica_id=1,profissional_id=1,ativo=True))
        self.db.add(FormularioModulo(id=2,modulo_id=2,nome='Synthetic',tipo='REGISTRO_DIARIO',ativo=True))
        self.db.add(CampoFormulario(id=1,formulario_id=2,nome_campo='glicemia_jejum',label='Synthetic',tipo_campo='numero',ativo=True))
        for pid in range(1,6):
            self.db.add(Paciente(id=pid,nome='Synthetic '+str(pid),clinica_id=2 if pid==2 else 1,ativo=pid!=5))
            self.db.add(PacienteModulo(paciente_id=pid,modulo_id=2,ativo=pid not in (3,4)))
        for pid in range(1,6):
            self.db.add(RegistroLongitudinal(id=pid,paciente_id=pid,modulo_id=2,formulario_id=2,origem='PROFISSIONAL',data_registro=date(2026,1,1),))
            self.db.add(RespostaRegistro(registro_id=pid,campo_id=1,valor_numero=300))
        self.db.commit()
        self.app=FastAPI(); self.app.include_router(router)
        self.app.dependency_overrides[get_db]=lambda:self.db
        self.statements=[]
        event.listen(self.engine,'before_cursor_execute',lambda c,cu,s,p,co,e:self.statements.append(s))

    def request(self, token=True):
        headers=[]
        if token is not None:
            value=criar_access_token({'sub':'1','tipo':'usuario'}) if token is True else token
            headers=[(b'authorization',('Bearer '+value).encode())]
        async def run():
            messages=[]
            async def receive(): return {'type':'http.request','body':b'','more_body':False}
            async def send(message): messages.append(message)
            await self.app({'type':'http','http_version':'1.1','method':'GET','scheme':'http','path':'/cardiometabolico/alertas','query_string':b'','root_path':'','headers':headers},receive,send)
            return next(m['status'] for m in messages if m['type']=='http.response.start'),json.loads(b''.join(m.get('body',b'') for m in messages if m['type']=='http.response.body'))
        return asyncio.run(run())

    def denied(self,status,token=True):
        self.statements.clear()
        code,body=self.request(token); self.assertEqual(code,status)
        self.assertNotIn('Synthetic',json.dumps(body))
        self.assertFalse(any('respostas_registro' in s.lower() for s in self.statements))

    def test_T01_no_auth(self): self.denied(401,None)
    def test_T02_invalid_token(self): self.denied(401,'invalid')
    def test_T03_no_cardio(self):
        self.db.query(ProfissionalModulo).delete();self.db.commit();self.denied(403)
    def test_T04_T05_T06_T09_scoped_contract(self):
        code,body=self.request();self.assertEqual(code,200)
        self.assertEqual(body,{'total_alertas':1,'alertas':[{'tipo':'glicemia_critica','paciente_id':1,'paciente':'Synthetic 1','mensagem':'Glicemia criticamente elevada.','gravidade':'alta'}]})
    def test_T08_global_admin_existing_policy(self):
        for role in ('ADMIN','ADMINISTRADOR'):
            self.db.query(Usuario).update({'perfil':role,'clinica_id':None,'profissional_id':None});self.db.commit()
            code,body=self.request();self.assertEqual(code,200)
            self.assertEqual({a['paciente_id'] for a in body['alertas']},{1,2})
    def test_empty_population_no_clinical_query(self):
        self.db.query(PacienteModulo).update({'ativo':False});self.db.commit();self.statements.clear()
        self.assertEqual(self.request(),(200,{'total_alertas':0,'alertas':[]}))
        self.assertFalse(any('respostas_registro' in s.lower() for s in self.statements))
    def test_inactive_user(self):
        self.db.query(Usuario).update({'ativo':False});self.db.commit();self.denied(401)
    def test_admin_inactive_cardio_denied(self):
        self.db.query(Usuario).update({'perfil':'ADMIN'});self.db.query(ModuloClinico).update({'ativo':False});self.db.commit();self.denied(403)
    def test_restricted_admin_clinica(self):
        self.db.query(Usuario).update({'perfil':'ADMIN_CLINICA'});self.db.commit()
        code,body=self.request();self.assertEqual(code,200);self.assertEqual([a['paciente_id'] for a in body['alertas']],[1])

    def test_T07_responsible_token_cannot_impersonate_user(self):
        self.denied(401,criar_access_token({'sub':'1','tipo':'responsavel'}))
    def test_unsupported_role(self):
        self.db.query(Usuario).update({'perfil':'RESPONSAVEL'});self.db.commit();self.denied(403)
    def test_inactive_professional(self):
        self.db.query(Profissional).update({'ativo':False});self.db.commit();self.denied(403)

    def test_T10_all_alert_types_preserved(self):
        for identity,name,value in ((2,'pressao_sistolica',180),(3,'peso',160),(4,'altura',2)):
            self.db.add(CampoFormulario(id=identity,formulario_id=2,nome_campo=name,label='Synthetic',tipo_campo='numero',ativo=True))
            self.db.add(RespostaRegistro(registro_id=1,campo_id=identity,valor_numero=value))
        self.db.commit()
        code,body=self.request()
        self.assertEqual(code,200)
        self.assertEqual(body['total_alertas'],3)
        self.assertEqual([a['tipo'] for a in body['alertas']],['glicemia_critica','hipertensao_severa','obesidade_morbida'])
        self.assertEqual([a['gravidade'] for a in body['alertas']],['alta','alta','moderada'])
        self.assertTrue(all(a['paciente_id']==1 for a in body['alertas']))
        self.assertTrue(all(set(a)=={'tipo','paciente_id','paciente','mensagem','gravidade'} for a in body['alertas']))

    def test_T10_no_alert_below_existing_threshold(self):
        self.db.query(RespostaRegistro).update({'valor_numero':100});self.db.commit()
        self.assertEqual(self.request(),(200,{'total_alertas':0,'alertas':[]}))
