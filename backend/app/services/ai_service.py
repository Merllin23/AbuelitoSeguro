
import json
import httpx


OLLAMA_URL = "http://localhost:11434/api/chat"
MODELO_IA = "qwen3:4b-instruct"


ESQUEMA_RESPUESTA = {
    "type": "object",
    "properties": {
        "categoria": {
            "type": "string",
            "enum": [
                "confirmacion",
                "pendiente",
                "posible_alerta",
                "alerta_prioritaria",
                "sin_clasificar"
            ]
        },
        "motivo": {
            "type": "string"
        }
    },
    "required": ["categoria", "motivo"],
    "additionalProperties": False
}


def interpretar_respuesta(
    texto: str,
    hay_recordatorio_pendiente: bool = False
):
    contexto = (
        "El adulto está respondiendo a un recordatorio de medicamento."
        if hay_recordatorio_pendiente
        else "No hay un recordatorio de medicamento pendiente identificado."
    )

    instrucciones = f"""
Eres el componente de interpretación de respuestas de AbuelitoSeguro.

Tu tarea es clasificar el mensaje de un adulto mayor en UNA categoría:

1. confirmacion:
   Indica claramente que ya tomó su medicamento.

2. pendiente:
   Indica claramente que todavía no tomó su medicamento.
   Solo utiliza esta categoría si hay un recordatorio pendiente.

3. posible_alerta:
   Comunica malestar, dolor o un problema de salud que requiere
   que un familiar verifique cómo se encuentra.

4. alerta_prioritaria:
   Solicita ayuda urgente o comunica una situación potencialmente
   grave, por ejemplo dificultad para respirar o desmayo.

5. sin_clasificar:
   El mensaje es ambiguo, no corresponde a las categorías anteriores
   o no permite determinar la intención con seguridad.

CONTEXTO:
{contexto}

REGLAS IMPORTANTES:
- Interpreta el significado completo, no solamente palabras aisladas.
- Ten en cuenta negaciones como "no me duele" o "ya no me siento mal".
- No confundas "no me siento mal" con un posible malestar.
- No clasifiques un simple "sí", "no" o "correcto" como confirmación
  si no existe información suficiente.
- No inventes que el adulto tomó un medicamento.
- No diagnostiques enfermedades.
- Ante una solicitud explícita de ayuda urgente o un síntoma
  potencialmente grave, utiliza alerta_prioritaria.
- Si existe duda, utiliza sin_clasificar.
- Devuelve exclusivamente los campos definidos en el formato JSON.
"""

    datos = {
        "model": MODELO_IA,
        "messages": [
            {
                "role": "system",
                "content": instrucciones
            },
            {
                "role": "user",
                "content": texto
            }
        ],
        "format": ESQUEMA_RESPUESTA,
        "stream": False,
        "options": {
            "temperature": 0
        },
        "keep_alive": "5m"
    }

    try:
        respuesta = httpx.post(
            OLLAMA_URL,
            json=datos,
            timeout=60
        )

        respuesta.raise_for_status()

        contenido = respuesta.json()["message"]["content"]
        resultado = json.loads(contenido)

        categorias_validas = ESQUEMA_RESPUESTA[
            "properties"
        ]["categoria"]["enum"]

        if resultado.get("categoria") not in categorias_validas:
            raise ValueError("La IA devolvió una categoría inválida.")

        if not isinstance(resultado.get("motivo"), str):
            raise ValueError("La IA devolvió un motivo inválido.")

        return resultado

    except httpx.RequestError as error:
        raise RuntimeError(
            f"No se pudo conectar con Ollama: {error}"
        ) from error

    except httpx.HTTPStatusError as error:
        raise RuntimeError(
            f"Ollama devolvió un error HTTP: {error}"
        ) from error

    except (KeyError, ValueError, json.JSONDecodeError) as error:
        raise RuntimeError(
            f"No se pudo interpretar la respuesta de la IA: {error}"
        ) from error
