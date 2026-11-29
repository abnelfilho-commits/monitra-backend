from pydantic import BaseModel
from typing import List, Optional, Any, Dict
from datetime import date, datetime


class CampoResposta(BaseModel):
    campo_id: int
    valor: Optional[Any]


class RegistroLongitudinalCreate(BaseModel):
    paciente_id: int
    modulo_id: int
    formulario_id: int
    data_registro: date
    origem: str
    respostas: List[CampoResposta]


class RegistroLongitudinalUpdate(BaseModel):
    paciente_id: int
    modulo_id: int
    formulario_id: int
    data_registro: date
    origem: str
    respostas: List[CampoResposta]


class RegistroLongitudinalOut(BaseModel):
    id: int
    paciente_id: int
    modulo_id: int
    formulario_id: int
    data_registro: date
    origem: str
    respostas: Dict[str, Optional[Any]]

class RegistroLongitudinalReadOut(RegistroLongitudinalOut):
    """GET-only extension: PATCH and other consumers keep the old contract."""
    criado_por_usuario_id: Optional[int]
    criado_por_responsavel_id: Optional[int]
    contexto_assistencial_id: Optional[int]
    criado_em: Optional[datetime]
