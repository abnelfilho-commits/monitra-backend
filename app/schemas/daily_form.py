from typing import Any, Optional, List
from pydantic import BaseModel

class DailyFieldResponse(BaseModel):
    id: int
    nome_campo: str
    tipo_campo: str
    obrigatorio: Optional[bool]
    ordem: Optional[int]
    opcoes: Optional[Any]
    regra_exibicao: Optional[Any]
    ativo: bool

class DailyFormResponse(BaseModel):
    care_line: str
    modulo_id: int
    formulario_id: int
    tipo: str
    ativo: bool
    eligible_form_count: int
    campos: List[DailyFieldResponse]
