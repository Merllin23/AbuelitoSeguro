
from sqlalchemy.orm import Session

from app import models
from app.services.ai_service import interpretar_respuesta


def procesar_respuesta(
    texto: str,
    adulto_id: int,
    medicamento_id: int | None,
    db: Session
):
    adulto = db.query(models.AdultoMayor).filter(
        models.AdultoMayor.id == adulto_id
    ).first()

    if not adulto:
        raise ValueError("El adulto mayor no existe.")

    # Validar que el medicamento pertenezca al adulto.
    if medicamento_id is not None:
        medicamento = db.query(models.Medicamento).filter(
            models.Medicamento.id == medicamento_id,
            models.Medicamento.adulto_id == adulto_id
        ).first()

        if not medicamento:
            raise ValueError(
                "El medicamento no existe o no pertenece al adulto mayor."
            )

    # Interpretar el mensaje con Qwen3 mediante Ollama.
    try:
        resultado_ia = interpretar_respuesta(
            texto=texto,
            hay_recordatorio_pendiente=medicamento_id is not None
        )

        categoria = resultado_ia["categoria"]

    except Exception as error:
        print(f"Error al utilizar la IA: {error}")

        # Si la IA falla, no se confirma ningún medicamento.
        categoria = "sin_clasificar"

    # No aceptar confirmaciones o pendientes sin un medicamento asociado.
    if categoria in ["confirmacion", "pendiente"] and medicamento_id is None:
        categoria = "sin_clasificar"

    # 1. Confirmación del medicamento.
    if categoria == "confirmacion":
        registro = models.Confirmacion(
            mensaje=texto,
            estado="confirmado",
            adulto_id=adulto_id,
            medicamento_id=medicamento_id
        )

        db.add(registro)
        db.commit()
        db.refresh(registro)

        return {
            "categoria": "confirmacion",
            "mensaje": "Se registró la respuesta como confirmación.",
            "registro_id": registro.id
        }

    # 2. Medicamento todavía pendiente.
    if categoria == "pendiente":
        registro = models.Confirmacion(
            mensaje=texto,
            estado="pendiente",
            adulto_id=adulto_id,
            medicamento_id=medicamento_id
        )

        db.add(registro)
        db.commit()
        db.refresh(registro)

        return {
            "categoria": "pendiente",
            "mensaje": "Se registró que el medicamento aún está pendiente.",
            "registro_id": registro.id
        }

    # 3. Posible malestar.
    if categoria == "posible_alerta":
        alerta = models.Alerta(
            tipo="posible_malestar",
            mensaje=texto,
            estado="pendiente",
            adulto_id=adulto_id
        )

        db.add(alerta)
        db.commit()
        db.refresh(alerta)

        return {
            "categoria": "posible_alerta",
            "mensaje": "Se registró un posible malestar.",
            "registro_id": alerta.id
        }

    # 4. Alerta prioritaria.
    if categoria == "alerta_prioritaria":
        alerta = models.Alerta(
            tipo="prioritaria",
            mensaje=texto,
            estado="pendiente",
            adulto_id=adulto_id
        )

        db.add(alerta)
        db.commit()
        db.refresh(alerta)

        return {
            "categoria": "alerta_prioritaria",
            "mensaje": "Se registró una alerta prioritaria.",
            "registro_id": alerta.id
        }

    # 5. Respuesta no clasificada.
    registro = models.Confirmacion(
        mensaje=texto,
        estado="sin_clasificar",
        adulto_id=adulto_id,
        medicamento_id=medicamento_id
    )

    db.add(registro)
    db.commit()
    db.refresh(registro)

    return {
        "categoria": "sin_clasificar",
        "mensaje": "La respuesta se guardó, pero no pudo clasificarse.",
        "registro_id": registro.id
    }
