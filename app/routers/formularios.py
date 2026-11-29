from app.core.deps import get_usuario_atual
from app.services.care_lines.access import authorized_line
from app.services.daily_record.providers.common import resolve_form, resolve_fields
from app.services.daily_record.providers.neuro import FIELDS
from app.services.daily_record.exceptions import DailyRecordError
from app.models.modular import CampoFormulario
from app.schemas.daily_form import DailyFormResponse
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import text

from app.database import get_db


router = APIRouter(
    prefix="/formularios",
    tags=["Formulários"]
)


@router.get("/{formulario_id}")
def obter_formulario(
    formulario_id: int,
    db: Session = Depends(get_db)
):
    formulario = db.execute(text("""
        SELECT
            id,
            modulo_id,
            nome,
            tipo,
            ativo
        FROM formularios_modulo
        WHERE id = :formulario_id
    """), {
        "formulario_id": formulario_id
    }).fetchone()

    if not formulario:
        raise HTTPException(
            status_code=404,
            detail="Formulário não encontrado."
        )

    campos = db.execute(text("""
        SELECT
            id,
            nome_campo,
            label,
            tipo_campo,
            obrigatorio,
            ordem,
            opcoes,
            regra_exibicao,
            ativo
        FROM campos_formulario
        WHERE formulario_id = :formulario_id
          AND ativo = true
        ORDER BY ordem ASC
    """), {
        "formulario_id": formulario_id
    }).fetchall()

    return {
        "id": formulario.id,
        "modulo_id": formulario.modulo_id,
        "nome": formulario.nome,
        "tipo": formulario.tipo,
        "ativo": formulario.ativo,
        "campos": [
            {
                "id": campo.id,
                "nome_campo": campo.nome_campo,
                "label": campo.label,
                "tipo_campo": campo.tipo_campo,
                "obrigatorio": campo.obrigatorio,
                "ordem": campo.ordem,
                "opcoes": campo.opcoes,
                "regra_exibicao": campo.regra_exibicao,
                "ativo": campo.ativo
            }
            for campo in campos
        ]
    }
    
@router.get("/codigo/{codigo}")
def obter_formulario_por_codigo(
    codigo: str,
    db: Session = Depends(get_db)
):
    formulario = db.execute(text("""
        SELECT
            id,
            codigo,
            modulo_id,
            nome,
            tipo,
            ativo
        FROM formularios_modulo
        WHERE codigo = :codigo
    """), {
        "codigo": codigo.upper()
    }).fetchone()

    if not formulario:
        raise HTTPException(
            status_code=404,
            detail="Formulário não encontrado."
        )

    campos = db.execute(text("""
        SELECT
            id,
            nome_campo,
            label,
            tipo_campo,
            obrigatorio,
            ordem,
            opcoes,
            regra_exibicao,
            ativo
        FROM campos_formulario
        WHERE formulario_id = :formulario_id
          AND ativo = true
        ORDER BY ordem
    """), {
        "formulario_id": formulario.id
    }).fetchall()

    return {
        "id": formulario.id,
        "codigo": formulario.codigo,
        "modulo_id": formulario.modulo_id,
        "nome": formulario.nome,
        "tipo": formulario.tipo,
        "ativo": formulario.ativo,
        "campos": [
            {
                "id": campo.id,
                "nome_campo": campo.nome_campo,
                "label": campo.label,
                "tipo_campo": campo.tipo_campo,
                "obrigatorio": campo.obrigatorio,
                "ordem": campo.ordem,
                "opcoes": campo.opcoes,
                "regra_exibicao": campo.regra_exibicao,
                "ativo": campo.ativo,
            }
            for campo in campos
        ]
    }

@router.get("/diario/{care_line}", response_model=DailyFormResponse)
def obter_formulario_diario(care_line: str, db: Session = Depends(get_db),
                            usuario=Depends(get_usuario_atual)):
    """Read-only canonical Neuro configuration; never select an ambiguous form."""
    line = authorized_line(db, usuario, care_line, write=True)
    if line.code != "NEURO":
        raise HTTPException(400, "DAILY_LINE_NOT_SUPPORTED")
    try:
        with db.no_autoflush:
            form = resolve_form(db, line)
            identities = resolve_fields(db, form.id, dict.fromkeys(FIELDS))
            fields = db.query(CampoFormulario).filter(
                CampoFormulario.id.in_(identities.keys())).order_by(
                    CampoFormulario.ordem, CampoFormulario.id).all()
            if (len(fields) != len(FIELDS) or
                    {f.nome_campo for f in fields} != set(FIELDS) or
                    any(not f.ativo or f.formulario_id != form.id for f in fields)):
                raise HTTPException(409, "DAILY_CONFIGURATION_UNAVAILABLE")
            return dict(care_line=line.code, modulo_id=line.module_id,
                        formulario_id=form.id, tipo=form.tipo, ativo=form.ativo,
                        eligible_form_count=1, campos=[dict(
                            id=f.id, nome_campo=f.nome_campo, tipo_campo=f.tipo_campo,
                            obrigatorio=f.obrigatorio, ordem=f.ordem, opcoes=f.opcoes,
                            regra_exibicao=f.regra_exibicao, ativo=f.ativo) for f in fields])
    except DailyRecordError:
        raise HTTPException(409, "DAILY_CONFIGURATION_UNAVAILABLE") from None
