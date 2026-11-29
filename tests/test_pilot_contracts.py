"""HTTP authentication and real ACL against isolated synthetic SQLite, no network."""
import os
os.environ['DATABASE_URL']='sqlite:///:memory:'
import asyncio
import json
import unittest
from datetime import date,datetime
from fastapi import FastAPI
from sqlalchemy import create_engine,event
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool
from app.database import get_db
from app.core.security import criar_access_token
from app.models import Clinica,Profissional,Usuario,Paciente,PacienteModulo,ProfissionalModulo
from app.models.modular import ModuloClinico,FormularioModulo,CampoFormulario,RegistroLongitudinal,RespostaRegistro
from app.routers import formularios,registros_longitudinais
from app.services.daily_record.providers.neuro import FIELDS
from app.schemas.registros_longitudinais import RegistroLongitudinalOut

class PilotContracts(unittest.TestCase):
 def setUp(self):
  self.engine=create_engine('sqlite://',poolclass=StaticPool,connect_args={'check_same_thread':False})
  for model in (Clinica,Profissional,Usuario,Paciente,ModuloClinico,PacienteModulo,ProfissionalModulo,FormularioModulo,CampoFormulario,RegistroLongitudinal,RespostaRegistro):model.__table__.create(self.engine)
  self.db=Session(self.engine,expire_on_commit=False);self.addCleanup(self.engine.dispose);self.addCleanup(self.db.close)
  self.db.add_all([Clinica(id=1,nome='Synthetic'),Clinica(id=2,nome='Other'),ModuloClinico(id=1,nome='Neuro',slug='neurodesenvolvimento',ativo=True),ModuloClinico(id=2,nome='Cardio',slug='cardiometabolico',ativo=True)])
  self.db.add(Profissional(id=1,nome='Synthetic',clinica_id=1,ativo=True));self.db.flush()
  self.db.add(Usuario(id=1,nome='Synthetic',email='synthetic@example.invalid',senha_hash='unused',perfil='PROFISSIONAL',clinica_id=1,profissional_id=1,ativo=True))
  self.db.add_all([Paciente(id=1,nome='PRIVATE',clinica_id=1,ativo=True),Paciente(id=2,nome='PRIVATE',clinica_id=2,ativo=True),ProfissionalModulo(profissional_id=1,modulo_id=1)])
  self.db.flush();self.db.add_all([PacienteModulo(paciente_id=p,modulo_id=1,ativo=True) for p in (1,2)])
  self.db.add(FormularioModulo(id=100,modulo_id=1,nome='Synthetic',tipo='REGISTRO_DIARIO',ativo=True));self.db.flush()
  self.db.add_all([CampoFormulario(id=i+1,formulario_id=100,nome_campo=k,label=k,tipo_campo='texto',ativo=True) for i,k in enumerate(FIELDS)])
  self.db.add_all([RegistroLongitudinal(id=i,paciente_id=p,modulo_id=1,formulario_id=100,data_registro=date(2026,11,1),origem='PROFISSIONAL',criado_por_usuario_id=author,criado_em=datetime(2026,11,2,10,0),contexto_assistencial_id=ctx) for i,p,author,ctx in [(1,1,1,None),(2,2,1,None),(3,1,None,None),(4,1,1,99)]])
  self.db.commit();self.app=FastAPI();self.app.include_router(formularios.router);self.app.include_router(registros_longitudinais.router)
  def db():
   with Session(self.engine) as session:yield session
  self.app.dependency_overrides[get_db]=db
 def request(self,path,token=True):
  headers=[]
  if token:headers=[(b'authorization',('Bearer '+(criar_access_token({'sub':'1','tipo':'usuario'}) if token is True else token)).encode())]
  messages=[]
  async def go():
   async def receive():return {'type':'http.request','body':b'','more_body':False}
   async def send(m):messages.append(m)
   await self.app(dict(type='http',asgi={'version':'3.0'},http_version='1.1',method='GET',scheme='http',path=path,raw_path=path.encode(),query_string=b'',headers=headers,client=('test',1),server=('test',80),root_path=''),receive,send)
  asyncio.run(go());return next(m['status'] for m in messages if m['type']=='http.response.start'),json.loads(b''.join(m.get('body',b'') for m in messages))
 def role(self,r):self.db.get(Usuario,1).perfil=r;self.db.commit()
 def test_form_success_no_mutations(self):
  writes=[]
  def capture(c,cu,s,p,ctx,m):
   if s.strip().split()[0].upper() in ('INSERT','UPDATE','DELETE'):writes.append(s)
  event.listen(self.engine,'before_cursor_execute',capture)
  status,body=self.request('/formularios/diario/NEURO');self.assertEqual(status,200);self.assertEqual(len(body['campos']),9);self.assertEqual(body['eligible_form_count'],1);self.assertEqual(writes,[])
 def test_authentication(self):
  for path in ['/formularios/diario/NEURO','/registros-longitudinais/1']:
   for token in (False,'invalid'):self.assertEqual(self.request(path,token)[0],401)
 def test_inactive_user(self):
  self.db.get(Usuario,1).ativo=False;self.db.commit();self.assertEqual(self.request('/formularios/diario/NEURO')[0],401)
 def test_support_read_only(self):
  self.role('SUPORTE');self.assertEqual(self.request('/formularios/diario/NEURO')[0],403);self.assertEqual(self.request('/registros-longitudinais/1')[0],200)
 def test_unauthorized_role(self):
  self.role('GESTOR');self.assertEqual(self.request('/formularios/diario/NEURO')[0],403)
 def test_wrong_clinic(self):self.assertEqual(self.request('/registros-longitudinais/2')[0],404)
 def test_no_clinic(self):
  self.db.get(Usuario,1).clinica_id=None;self.db.commit();self.assertEqual(self.request('/formularios/diario/NEURO')[0],403)
 def test_professional_inactive(self):
  self.db.get(Profissional,1).ativo=False;self.db.commit();self.assertEqual(self.request('/formularios/diario/NEURO')[0],403)
 def test_no_module(self):
  self.db.query(ProfissionalModulo).delete();self.db.commit();self.assertEqual(self.request('/formularios/diario/NEURO')[0],403)
 def test_patient_module_revoked(self):
  self.db.query(PacienteModulo).filter_by(paciente_id=1).update({'ativo':False});self.db.commit();self.assertEqual(self.request('/registros-longitudinais/1')[0],403)
 def test_other_line(self):self.assertEqual(self.request('/formularios/diario/CARDIO')[0],403)
 def test_admin_not_enable_other_lines(self):
  self.role('ADMIN');self.assertEqual(self.request('/formularios/diario/CARDIO')[0],400)
 def test_missing_form(self):
  self.db.get(FormularioModulo,100).ativo=False;self.db.commit();self.assertEqual(self.request('/formularios/diario/NEURO'),(409,{'detail':'DAILY_CONFIGURATION_UNAVAILABLE'}))
 def test_ambiguous_form(self):
  self.db.add(FormularioModulo(id=101,modulo_id=1,nome='PRIVATE',tipo='REGISTRO_DIARIO',ativo=True));self.db.commit();self.assertEqual(self.request('/formularios/diario/NEURO'),(409,{'detail':'DAILY_CONFIGURATION_UNAVAILABLE'}))
 def test_inactive_field(self):
  self.db.get(CampoFormulario,1).ativo=False;self.db.commit();self.assertEqual(self.request('/formularios/diario/NEURO')[0],409)
 def test_missing_field(self):
  self.db.delete(self.db.get(CampoFormulario,1));self.db.commit();self.assertEqual(self.request('/formularios/diario/NEURO')[0],409)
 def test_duplicate_field(self):
  self.db.add(CampoFormulario(formulario_id=100,nome_campo=FIELDS[0],label='PRIVATE',tipo_campo='texto',ativo=True));self.db.commit();self.assertEqual(self.request('/formularios/diario/NEURO')[0],409)
 def test_authorship_exact_and_null(self):
  s,r=self.request('/registros-longitudinais/1');self.assertEqual(s,200);self.assertEqual(r['criado_por_usuario_id'],1);self.assertIsNone(r['criado_por_responsavel_id']);self.assertIsNone(r['contexto_assistencial_id']);self.assertEqual(r['criado_em'],'2026-11-02T10:00:00');self.assertNotIn('nome',r)
  self.assertIsNone(self.request('/registros-longitudinais/3')[1]['criado_por_usuario_id'])
 def test_contextual_hidden(self):self.assertEqual(self.request('/registros-longitudinais/4')[0],404)
 def test_shared_schema_preserved(self):
  self.assertEqual(set(RegistroLongitudinalOut.model_fields),{'id','paciente_id','modulo_id','formulario_id','data_registro','origem','respostas'})
  schema=self.app.openapi();self.assertEqual(schema['paths']['/registros-longitudinais/{registro_id}']['patch']['responses']['200']['content']['application/json']['schema']['$ref'],'#/components/schemas/RegistroLongitudinalOut')
 def test_old_form_endpoint(self):self.assertEqual(self.request('/formularios/100',False)[0],200)

 def test_nullable_creation_time_and_responsible_author(self):
  from sqlalchemy import update
  self.db.execute(update(RegistroLongitudinal).where(RegistroLongitudinal.id==3).values(criado_em=None,criado_por_responsavel_id=99));self.db.commit()
  status,r=self.request('/registros-longitudinais/3');self.assertEqual(status,200);self.assertIsNone(r['criado_em']);self.assertIsNone(r['criado_por_usuario_id']);self.assertEqual(r['criado_por_responsavel_id'],99)
 def test_authorized_read_no_writes(self):
  writes=[]
  def capture(c,cu,s,p,ctx,m):
   if s.strip().split()[0].upper() in ('INSERT','UPDATE','DELETE'):writes.append(s)
  event.listen(self.engine,'before_cursor_execute',capture)
  self.assertEqual(self.request('/registros-longitudinais/1')[0],200);self.assertEqual(writes,[])
 def test_denial_does_not_expose_contents_or_authorship(self):
  for path in ('/registros-longitudinais/2','/registros-longitudinais/4','/registros-longitudinais/99999'):
   status,r=self.request(path);self.assertEqual(status,404);self.assertEqual(set(r),{'detail'});self.assertNotIn('PRIVATE',json.dumps(r))

if __name__=='__main__':unittest.main()
