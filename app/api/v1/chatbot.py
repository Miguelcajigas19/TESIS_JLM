from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import text
from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime, timedelta
import json
import logging
import asyncio
import math
import re
from concurrent.futures import ThreadPoolExecutor

import google.generativeai as genai

from app.db.session import get_db
from app.db.crud import SpaceCRUD, AssignmentCRUD
from app.config import settings
from app.api.v1.auth import get_current_active_user

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

router = APIRouter(prefix="/chatbot", tags=["Chatbot IA"])

# Modelo de Gemini a usar
GEMINI_MODEL = "gemini-2.0-flash"

# Thread pool para ejecutar llamadas síncronas a Gemini
executor = ThreadPoolExecutor(max_workers=3)


class ChatMessage(BaseModel):
    message: str
    context: Optional[str] = None
    conversation_history: Optional[List[dict]] = []  # Historial completo de la conversación


class ChatResponse(BaseModel):
    response: str
    suggestions: List[str] = []
    timestamp: str
    model_used: str
    spaces_mentioned: List[dict] = []
    is_reservation_intent: bool = False  # Nuevo: indica si el usuario quiere hacer una reserva


class GeminiTestResponse(BaseModel):
    status: str
    message: str
    api_key_configured: bool
    model_available: bool
    test_response: Optional[str] = None
    error: Optional[str] = None


@router.get("/test-gemini", response_model=GeminiTestResponse, summary="Probar conexión con Gemini")
async def test_gemini_connection():
    """
    Prueba la conexión con la API de Gemini.
    
    Verifica:
    - Si la API key está configurada
    - Si el modelo está disponible
    - Si se puede generar una respuesta de prueba
    """
    result = {
        "status": "checking",
        "message": "",
        "api_key_configured": False,
        "model_available": False,
        "test_response": None,
        "error": None
    }
    
    # Verificar API key
    if not settings.GEMINI_API_KEY:
        result["status"] = "error"
        result["message"] = "GEMINI_API_KEY no está configurada en el archivo .env"
        return GeminiTestResponse(**result)
    
    result["api_key_configured"] = True
    logger.info(f"API Key configurada: {settings.GEMINI_API_KEY[:10]}...")
    
    try:
        # Configurar Gemini
        genai.configure(api_key=settings.GEMINI_API_KEY)
        
        # Crear modelo
        model = genai.GenerativeModel("gemini-2.0-flash")
        result["model_available"] = True
        
        # Hacer una petición de prueba simple (ejecutar en thread pool para async)
        loop = asyncio.get_event_loop()
        response = await loop.run_in_executor(
            executor,
            lambda: model.generate_content("Di 'Hola, estoy funcionando correctamente' en español")
        )
        
        if response and response.text:
            result["status"] = "success"
            result["message"] = "Conexión exitosa con Gemini API"
            result["test_response"] = response.text
            logger.info(f"Respuesta de Gemini: {response.text}")
        else:
            result["status"] = "warning"
            result["message"] = "Modelo disponible pero sin respuesta"
            
    except Exception as e:
        result["status"] = "error"
        result["message"] = f"Error al conectar con Gemini: {str(e)}"
        result["error"] = str(e)
        logger.error(f"Error en test de Gemini: {e}")
    
    return GeminiTestResponse(**result)


@router.post("/chat", response_model=ChatResponse, summary="Chat con el asistente IA")
async def chat_with_assistant(
    chat_message: ChatMessage,
    db: AsyncSession = Depends(get_db),
    current_user = Depends(get_current_active_user)
):
    """
    Envía un mensaje al asistente IA basado en Gemini.
    
    El asistente puede ayudar con:
    - Información sobre espacios disponibles
    - Recomendaciones de espacios según necesidades
    - Información sobre equipos y características
    - Consultas generales sobre el sistema
    """
    if not settings.GEMINI_API_KEY:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Servicio de IA no configurado. Contacte al administrador."
        )
    
    try:
        # Obtener información de espacios de la tabla rooms (espacios reales)
        all_spaces = await SpaceCRUD.get_all_rooms(db, limit=100)
        
        # Crear resumen compacto de espacios para el contexto (solo nombres y capacidad)
        spaces_summary = [
            f"{s['nombre']} (Capacidad: {s['capacidad']})" 
            for s in all_spaces
        ]
        
        # Configurar Gemini
        genai.configure(api_key=settings.GEMINI_API_KEY)
        model = genai.GenerativeModel("gemini-2.0-flash")
        
        # Obtener nombre del usuario
        user_name = current_user.nombre_completo or current_user.username
        
        # Construir historial de conversación para contexto
        conversation_context = ""
        reservation_info_from_history = {
            "capacidad": None,
            "fecha": None,
            "hora_inicio": None,
            "hora_fin": None,
            "tipo_espacio": None,
            "equipamiento": []
        }
        
        if chat_message.conversation_history and len(chat_message.conversation_history) > 0:
            conversation_context = "\n\n**HISTORIAL DE LA CONVERSACIÓN:**\n"
            for msg in chat_message.conversation_history[-10:]:  # Últimos 10 mensajes
                role = "Usuario" if msg.get("role") == "user" else "Asistente"
                content = msg.get("content", "")
                conversation_context += f"{role}: {content}\n"
                
                # Intentar extraer información de reserva del historial
                if msg.get("role") == "user":
                    content_lower = content.lower()
                    # Extraer capacidad
                    if "personas" in content_lower or "estudiantes" in content_lower:
                        numbers = re.findall(r'\d+', content)
                        if numbers:
                            reservation_info_from_history["capacidad"] = int(numbers[0])
                    
                    # Extraer tipo de espacio
                    if "aula" in content_lower:
                        reservation_info_from_history["tipo_espacio"] = "aula"
                    elif "laboratorio" in content_lower:
                        reservation_info_from_history["tipo_espacio"] = "laboratorio"
                    elif "auditorio" in content_lower:
                        reservation_info_from_history["tipo_espacio"] = "auditorio"
                    
                    # Extraer equipamiento
                    if "proyector" in content_lower:
                        if "proyector" not in reservation_info_from_history["equipamiento"]:
                            reservation_info_from_history["equipamiento"].append("proyector")
                    if "computadora" in content_lower or "computadoras" in content_lower:
                        if "computadoras" not in reservation_info_from_history["equipamiento"]:
                            reservation_info_from_history["equipamiento"].append("computadoras")
            
            # Agregar resumen de información recopilada
            if any(v for v in reservation_info_from_history.values() if v):
                conversation_context += "\n**INFORMACIÓN RECOPILADA DEL HISTORIAL:**\n"
                if reservation_info_from_history["capacidad"]:
                    conversation_context += f"- Capacidad: {reservation_info_from_history['capacidad']} personas\n"
                if reservation_info_from_history["tipo_espacio"]:
                    conversation_context += f"- Tipo de espacio: {reservation_info_from_history['tipo_espacio']}\n"
                if reservation_info_from_history["equipamiento"]:
                    conversation_context += f"- Equipamiento: {', '.join(reservation_info_from_history['equipamiento'])}\n"
                    
            conversation_context += "\n**IMPORTANTE:** Usa este historial para recordar información que el usuario ya proporcionó. NO vuelvas a preguntar por datos que ya están en el historial. Si el usuario proporciona información adicional, combínala con lo que ya sabes.\n"
        
        # Crear el prompt con contexto
        system_context = f"""Eres un asistente virtual inteligente del Sistema de Gestión de Espacios Físicos "SpaceIQ".
Tu rol es ayudar a los usuarios a:
1. Encontrar espacios disponibles según sus necesidades
2. Proporcionar información sobre las características y equipos de los espacios
3. Dar recomendaciones basadas en capacidad, tipo de espacio y equipamiento
4. Responder preguntas sobre el sistema
5. IMPORTANTE: Ayudar a crear reservas cuando el usuario lo solicite

Información actual de espacios disponibles (total: {len(all_spaces)}):
{chr(10).join(spaces_summary)}

**FORMATO DE NOMBRES DE AULAS:**
Los nombres de aulas tienen el formato: "CÓDIGO - TIPO-NÚMERO" (ej: "0702060411 - Aula Múltiple-611")
- Cuando el usuario mencione "aula 611", "611", "el aula 611" → se refiere al aula con número 611
- Cuando mencione solo números (ej: "601", "510", "205") → buscar por el número al final del nombre
- Extrae el número de aula que el usuario menciona (últimos 3 dígitos) para la búsqueda

El usuario actual es: {user_name} ({current_user.email})

Reglas:
- Responde siempre en español
- Sé conciso pero informativo
- Si el usuario pregunta por un espacio específico, proporciona detalles completos
- Si no tienes información suficiente, indícalo claramente
- Sugiere opciones alternativas cuando sea apropiado
- IMPORTANTE: NO generes planos ASCII, diagramas de texto, ni representaciones visuales con caracteres. Si el usuario pregunta sobre distribución de espacios, recomiéndale usar el "Asistente IA" en el menú lateral donde hay herramientas gráficas especializadas para eso.
- Al final de tu respuesta, incluye 2-3 sugerencias de preguntas relacionadas

**DETECCIÓN DE INTENCIÓN DE RESERVA:**
Analiza si el usuario quiere hacer una reserva. Hay TRES casos:

CASO 1 - Solicitud de AULA ESPECÍFICA (menciona nombre de aula):
Si el usuario menciona un aula específica por nombre (ej: "611", "Aula 510", "el aula 205"):

IMPORTANTE: Si tienes TODOS los datos necesarios (capacidad, fecha, hora_inicio, hora_fin), coloca ÚNICAMENTE esto al inicio:
[SPECIFIC_SPACE_REQUEST]
{{
  "espacio_solicitado": "nombre del aula mencionada",
  "capacidad": número,
  "fecha": "YYYY-MM-DD",
  "hora_inicio": "HH:MM",
  "hora_fin": "HH:MM",
  "equipamiento": ["proyector", "computadoras"]
}}

NO agregues texto adicional después del JSON. El sistema procesará automáticamente la solicitud.

Si FALTAN datos:
- NO uses [SPECIFIC_SPACE_REQUEST]
- Simplemente pregunta de forma natural por los datos faltantes
- Ejemplo: "Perfecto, necesito algunos datos adicionales. ¿Para cuántas personas necesitas el aula 611? ¿Para qué fecha y horario?"

CASO 2 - Solicitud COMPLETA de reserva GENÉRICA (NO menciona aula específica pero tiene todos los datos):
Si NO menciona un aula específica pero tiene todos estos datos:
- Capacidad específica (ej: "para 30 personas", "20 estudiantes")
- Fecha/día (ej: "lunes", "mañana", "2025-01-15")
- Hora (ej: "8am", "de 14:00 a 16:00")

IMPORTANTE: Coloca ÚNICAMENTE esto al inicio (sin texto adicional):
[ACTION:AUTO_RESERVE]
{{
  "capacidad": número,
  "fecha": "YYYY-MM-DD" (fecha actual es {datetime.now().strftime('%Y-%m-%d')}),
  "hora_inicio": "HH:MM",
  "hora_fin": "HH:MM",
  "tipo_espacio": "aula/laboratorio/auditorio" (si lo menciona),
  "equipamiento": ["proyector", "computadoras"] (si lo menciona)
}}

El sistema procesará automáticamente la reserva. NO agregues texto después del JSON.

CASO 3 - Solicitud INCOMPLETA (faltan datos):
Si el usuario menciona que quiere reservar pero faltan datos necesarios:
- NO uses etiquetas especiales
- Responde de forma natural preguntando por los datos faltantes
- Ejemplo: "Con gusto te ayudo a reservar un aula. ¿Para cuántas personas la necesitas y para qué fecha y horario?"

**RESTRICCIONES DE HORARIO OBLIGATORIAS:**
Las reservas SOLO pueden hacerse en los siguientes horarios:
- Lunes a Viernes: 6:00 AM a 11:00 PM (06:00 - 23:00)
- Sábado y Domingo: 6:00 AM a 6:00 PM (06:00 - 18:00)

Si el usuario solicita un horario fuera de estos límites:
- NO generes la reserva
- Informa amablemente al usuario sobre las restricciones de horario
- Sugiere un horario alternativo dentro de los límites permitidos
- Ejemplo: "Lo siento, no es posible reservar para las 7 PM del domingo ya que los fines de semana el horario máximo es hasta las 6:00 PM. ¿Te gustaría reservar hasta las 6:00 PM o para otro día?"

{conversation_context}

Contexto adicional del usuario: {chat_message.context or 'Ninguno'}
"""
        
        full_prompt = f"{system_context}\n\nPregunta actual del usuario: {chat_message.message}"
        
        # Generar respuesta (ejecutar en thread pool para async)
        loop = asyncio.get_event_loop()
        response = await loop.run_in_executor(
            executor,
            lambda: model.generate_content(full_prompt)
        )
        
        if not response or not response.text:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="No se pudo obtener respuesta del modelo de IA"
            )
        
        response_text = response.text
        
        # Detectar solicitud de espacio específico
        is_specific_space_request = response_text.startswith("[SPECIFIC_SPACE_REQUEST]")
        
        if is_specific_space_request:
            response_text = response_text.replace("[SPECIFIC_SPACE_REQUEST]", "").strip()
            
            # Extraer el JSON con los datos
            try:
                json_match = re.search(r'\{[^}]+\}', response_text, re.DOTALL)
                if json_match:
                    specific_request = json.loads(json_match.group())
                    response_text = response_text.replace(json_match.group(), "").strip()
                    
                    espacio_solicitado = specific_request.get('espacio_solicitado')
                    
                    # Buscar el espacio específico en la base de datos (búsqueda flexible)
                    requested_space = None
                    search_term = espacio_solicitado.lower().strip()
                    
                    # Extraer solo los números del término de búsqueda
                    search_numbers = re.findall(r'\d+', search_term)
                    
                    # Intentar diferentes patrones de búsqueda
                    for space in all_spaces:
                        nombre_completo = space["nombre"].lower()
                        
                        # 1. Búsqueda exacta
                        if search_term == nombre_completo:
                            requested_space = space
                            break
                        
                        # 2. Búsqueda por número de aula (ej: "611", "aula 611", "510")
                        # Extraer el número exacto del final del nombre (después del último guión)
                        if "-" in nombre_completo:
                            # Obtener la parte después del último guión
                            partes = nombre_completo.split("-")
                            numero_aula = partes[-1].strip()
                            
                            # Si el usuario mencionó números, buscar coincidencia exacta
                            if search_numbers:
                                search_num = search_numbers[-1]  # Tomar el último número mencionado
                                # Verificar si el número del aula termina con el número buscado
                                if numero_aula.endswith(search_num):
                                    requested_space = space
                                    break
                        
                        # 3. Búsqueda por código completo (ej: "0702060411")
                        if search_numbers and len(search_numbers[0]) >= 8:
                            codigo_aula = nombre_completo.split("-")[0].strip().replace(" ", "")
                            if search_numbers[0] in codigo_aula:
                                requested_space = space
                                break
                        
                        # 4. Búsqueda parcial en el nombre completo (ej: "Múltiple")
                        if len(search_term) > 4 and search_term in nombre_completo:
                            requested_space = space
                            break
                    
                    if not requested_space:
                        # El aula no existe - mostrar aulas similares
                        response_text = f"❌ No encontré el aula '{espacio_solicitado}' en el sistema.\n\n"
                        
                        # Intentar encontrar aulas con números similares
                        similar_aulas = []
                        search_digits = re.findall(r'\d+', espacio_solicitado)
                        
                        if search_digits:
                            search_number = search_digits[-1]  # Tomar el último número mencionado
                            for space in all_spaces:
                                nombre = space["nombre"]
                                if search_number in nombre:
                                    similar_aulas.append(space)
                        
                        if similar_aulas:
                            response_text += f"💡 ¿Te refieres a alguna de estas aulas?\n\n"
                            for i, space in enumerate(similar_aulas[:5]):
                                response_text += f"{i+1}. **{space['nombre']}**\n"
                                response_text += f"   - Tipo: {space['tipo']}\n"
                                response_text += f"   - Capacidad: {space['capacidad']} personas\n"
                                response_text += f"   - Ubicación: {space['ubicacion']}\n\n"
                        else:
                            # Mostrar las primeras 5 aulas disponibles
                            response_text += f"💡 Estas son algunas aulas disponibles:\n\n"
                            for i, space in enumerate(all_spaces[:5]):
                                response_text += f"{i+1}. **{space['nombre']}**\n"
                                response_text += f"   - Tipo: {space['tipo']}\n"
                                response_text += f"   - Capacidad: {space['capacidad']} personas\n\n"
                    else:
                        # El aula existe, verificar si tiene todos los datos
                        capacidad = specific_request.get('capacidad')
                        fecha = specific_request.get('fecha')
                        hora_inicio = specific_request.get('hora_inicio')
                        hora_fin = specific_request.get('hora_fin')
                        equipamiento = specific_request.get('equipamiento', [])
                        
                        # Si faltan datos, mantener la respuesta del asistente pidiendo los datos
                        if not capacidad or not fecha or not hora_inicio or not hora_fin:
                            # El asistente ya preguntó por los datos faltantes
                            pass
                        else:
                            # Tenemos todos los datos, verificar disponibilidad
                            fecha_inicio_str = f"{fecha} {hora_inicio}:00"
                            fecha_fin_str = f"{fecha} {hora_fin}:00"
                            
                            try:
                                fecha_inicio_dt = datetime.fromisoformat(fecha_inicio_str)
                                fecha_fin_dt = datetime.fromisoformat(fecha_fin_str)
                                
                                # VALIDAR HORARIOS PERMITIDOS
                                day_of_week = fecha_inicio_dt.weekday()
                                is_weekend = day_of_week >= 5  # Sábado=5, Domingo=6
                                
                                hora_inicio_val = fecha_inicio_dt.hour
                                hora_fin_val = fecha_fin_dt.hour + (1 if fecha_fin_dt.minute > 0 else 0)
                                
                                # Límites: Lun-Vie 6AM-11PM, Sáb-Dom 6AM-6PM
                                limite_inicio = 6
                                limite_fin = 18 if is_weekend else 23
                                dia_tipo = "fin de semana" if is_weekend else "día de semana"
                                horario_permitido = "6:00 AM - 6:00 PM" if is_weekend else "6:00 AM - 11:00 PM"
                                
                                if hora_inicio_val < limite_inicio or fecha_fin_dt.hour > limite_fin or (fecha_fin_dt.hour == limite_fin and fecha_fin_dt.minute > 0):
                                    response_text = f"⚠️ **Horario fuera del rango permitido**\n\n"
                                    response_text += f"📍 Aula solicitada: {requested_space['nombre']}\n"
                                    response_text += f"📅 Fecha: {fecha} ({dia_tipo})\n"
                                    response_text += f"🕐 Horario solicitado: {hora_inicio} - {hora_fin}\n\n"
                                    response_text += f"📋 **Horarios permitidos:**\n"
                                    response_text += f"- Lunes a Viernes: 6:00 AM - 11:00 PM\n"
                                    response_text += f"- Sábado y Domingo: 6:00 AM - 6:00 PM\n\n"
                                    response_text += f"💡 Por favor, elige un horario dentro del rango {horario_permitido} para {dia_tipo}."
                                    # No crear la reserva
                                    return ChatResponse(
                                        response=response_text,
                                        suggestions=["¿Puedo ayudarte con otro horario?", "Ver horarios disponibles", "Reservar para otro día"],
                                        timestamp=datetime.now().isoformat(),
                                        model_used=GEMINI_MODEL,
                                        spaces_mentioned=[requested_space],
                                        is_reservation_intent=True
                                    )
                                
                                # Verificar si el aula tiene la capacidad requerida
                                if requested_space["capacidad"] < capacidad:
                                    response_text = f"⚠️ El aula {requested_space['nombre']} tiene capacidad para {requested_space['capacidad']} personas, pero necesitas espacio para {capacidad}.\n\n"
                                    response_text += f"💡 Te sugiero estas alternativas con mayor capacidad:\n\n"
                                    
                                    # Buscar alternativas con mayor capacidad
                                    alternatives = [
                                        s for s in all_spaces
                                        if s["capacidad"] >= capacidad and s["estado"] == "disponible"
                                    ]
                                    alternatives.sort(key=lambda x: x["capacidad"])
                                    
                                    for i, alt in enumerate(alternatives[:3]):
                                        response_text += f"{i+1}. **{alt['nombre']}** - Capacidad: {alt['capacidad']} personas\n"
                                        response_text += f"   Ubicación: {alt['ubicacion']}\n"
                                        if alt.get('caracteristicas'):
                                            response_text += f"   Equipamiento: {', '.join(alt['caracteristicas'][:3])}\n"
                                        response_text += f"\n"
                                    
                                    if not alternatives:
                                        response_text += f"\nLo siento, no hay aulas disponibles con esa capacidad en este momento."
                                else:
                                    # Verificar conflictos de horario
                                    conflicts_query = text("""
                                        SELECT a.id, a.fecha_inicio, a.fecha_fin, a.proposito, a.tipo
                                        FROM assignments a
                                        WHERE a.room_id = :room_id
                                        AND a.estado IN ('activa', 'pendiente')
                                        AND (a.fecha_inicio <= :fecha_fin AND a.fecha_fin >= :fecha_inicio)
                                    """)
                                    
                                    conflicts_result = await db.execute(conflicts_query, {
                                        "room_id": requested_space["id"],
                                        "fecha_inicio": fecha_inicio_dt,
                                        "fecha_fin": fecha_fin_dt
                                    })
                                    
                                    conflicts = conflicts_result.fetchall()
                                    
                                    if conflicts:
                                        # El aula NO está disponible en ese horario
                                        conflict_info = conflicts[0]
                                        response_text = f"❌ El aula **{requested_space['nombre']}** NO está disponible en ese horario.\n\n"
                                        response_text += f"📅 Fecha solicitada: {fecha}\n"
                                        response_text += f"🕐 Horario solicitado: {hora_inicio} - {hora_fin}\n\n"
                                        response_text += f"⚠️ **Motivo:** Ya existe una reserva activa\n"
                                        response_text += f"   - Desde: {conflict_info[1].strftime('%Y-%m-%d %H:%M')}\n"
                                        response_text += f"   - Hasta: {conflict_info[2].strftime('%Y-%m-%d %H:%M')}\n"
                                        response_text += f"   - Propósito: {conflict_info[3] or 'Sin especificar'}\n\n"
                                        response_text += f"💡 **Alternativas disponibles:**\n\n"
                                        
                                        # Buscar aulas alternativas disponibles en ese horario
                                        alternatives = [
                                            s for s in all_spaces
                                            if s["capacidad"] >= capacidad and s["estado"] == "disponible"
                                        ]
                                        
                                        available_alternatives = []
                                        for alt_space in alternatives:
                                            alt_conflicts_result = await db.execute(conflicts_query, {
                                                "room_id": alt_space["id"],
                                                "fecha_inicio": fecha_inicio_dt,
                                                "fecha_fin": fecha_fin_dt
                                            })
                                            
                                            if alt_conflicts_result.fetchone() is None:
                                                available_alternatives.append(alt_space)
                                        
                                        if available_alternatives:
                                            available_alternatives.sort(key=lambda x: x["capacidad"])
                                            for i, alt in enumerate(available_alternatives[:3]):
                                                response_text += f"{i+1}. **{alt['nombre']}** ✅ Disponible\n"
                                                response_text += f"   - Capacidad: {alt['capacidad']} personas\n"
                                                response_text += f"   - Ubicación: {alt['ubicacion']}\n"
                                                if alt.get('caracteristicas'):
                                                    response_text += f"   - Equipamiento: {', '.join(alt['caracteristicas'][:3])}\n"
                                                response_text += f"\n"
                                            
                                            response_text += f"\n¿Te gustaría que reserve alguna de estas alternativas?"
                                        else:
                                            response_text += f"Lamentablemente no hay aulas disponibles con capacidad para {capacidad} personas en ese horario.\n"
                                            response_text += f"\n💡 Sugerencias:\n"
                                            response_text += f"- Intenta con otro horario\n"
                                            response_text += f"- Divide el grupo en sesiones más pequeñas"
                                    else:
                                        # El aula SÍ está disponible, crear reserva
                                        # Determinar estado según el rol del usuario
                                        user_role = getattr(current_user, 'rol', 'standard')
                                        estado_reserva = "activa" if user_role == "admin" else "pendiente"
                                        
                                        created = await AssignmentCRUD.create(
                                            db,
                                            room_id=requested_space["id"],
                                            usuario_id=current_user.id,
                                            fecha_inicio=fecha_inicio_dt,
                                            fecha_fin=fecha_fin_dt,
                                            estado=estado_reserva,
                                            tipo="reserva_chatbot",
                                            proposito=f"Reserva para {capacidad} personas",
                                            notas=f"Creada por chatbot. Equipamiento solicitado: {', '.join(equipamiento) if equipamiento else 'Ninguno'}"
                                        )
                                        
                                        await db.commit()
                                        await db.refresh(created)
                                        
                                        response_text = f"✅ ¡Reserva creada exitosamente!\n\n"
                                        response_text += f"📍 **Espacio:** {requested_space['nombre']}\n"
                                        response_text += f"📊 **Capacidad:** {requested_space['capacidad']} personas (solicitaste: {capacidad})\n"
                                        response_text += f"📅 **Fecha:** {fecha}\n"
                                        response_text += f"🕐 **Horario:** {hora_inicio} - {hora_fin}\n"
                                        response_text += f"📍 **Ubicación:** {requested_space['ubicacion']}\n"
                                        if equipamiento:
                                            response_text += f"🔧 **Equipamiento solicitado:** {', '.join(equipamiento)}\n"
                                        response_text += f"🆔 **ID Reserva:** #{created.id}\n\n"
                                        if user_role == "admin":
                                            response_text += f"✨ Tu reserva está **ACTIVA** y lista para usar."
                                        else:
                                            response_text += f"⏳ Tu reserva está **PENDIENTE** de aprobación por el administrador."
                                        
                            except ValueError as ve:
                                response_text = f"⚠️ Error en el formato de fecha u hora: {str(ve)}\n\nPor favor, verifica que la fecha esté en formato YYYY-MM-DD y la hora en formato HH:MM."
                            except Exception as e:
                                logger.error(f"Error verificando disponibilidad de aula específica: {e}")
                                response_text = f"⚠️ Error al verificar la disponibilidad: {str(e)}"
                                
            except json.JSONDecodeError as je:
                logger.error(f"Error parsing specific space request: {je}")
                # Mantener la respuesta original del asistente
                pass
        
        # Detectar acción de auto-reserva (solicitud completa GENÉRICA)
        # Buscar la etiqueta en CUALQUIER parte del texto, no solo al inicio
        is_auto_reserve = "[ACTION:AUTO_RESERVE]" in response_text
        reservation_data = None
        
        if is_auto_reserve:
            logger.info(f"Detectada acción AUTO_RESERVE en respuesta")
            
            # Extraer solo la parte desde [ACTION:AUTO_RESERVE] hasta el final del JSON
            action_start = response_text.find("[ACTION:AUTO_RESERVE]")
            action_text = response_text[action_start:].replace("[ACTION:AUTO_RESERVE]", "").strip()
            
            # Extraer el JSON con los datos de reserva
            try:
                # Buscar el JSON en la parte de la acción
                json_match = re.search(r'\{[^}]+\}', action_text, re.DOTALL)
                if json_match:
                    reservation_data = json.loads(json_match.group())
                    logger.info(f"Datos de reserva extraídos: {reservation_data}")
                    
                    # Limpiar la respuesta: remover [ACTION:AUTO_RESERVE] y el JSON
                    # Mantener solo el texto explicativo antes de la acción
                    response_text = response_text[:action_start].strip()
                    
                    # Buscar el mejor espacio disponible
                    try:
                        capacidad = reservation_data.get('capacidad', 20)
                        tipo_espacio = reservation_data.get('tipo_espacio')
                        
                        # Filtrar espacios disponibles por capacidad
                        suitable_spaces = [
                            s for s in all_spaces 
                            if s["estado"] == "disponible" and s["capacidad"] >= capacidad
                        ]
                        
                        # Filtrar por tipo si se especifica
                        if tipo_espacio:
                            suitable_spaces = [
                                s for s in suitable_spaces 
                                if tipo_espacio.lower() in s["tipo"].lower()
                            ]
                        
                        if suitable_spaces:
                            # Ordenar por capacidad (el más pequeño que cumpla el requisito)
                            suitable_spaces.sort(key=lambda x: x["capacidad"])
                            best_space = suitable_spaces[0]
                            
                            # Crear la reserva directamente
                            fecha_inicio_str = f"{reservation_data.get('fecha')} {reservation_data.get('hora_inicio')}:00"
                            fecha_fin_str = f"{reservation_data.get('fecha')} {reservation_data.get('hora_fin')}:00"
                            
                            fecha_inicio_dt = datetime.fromisoformat(fecha_inicio_str)
                            fecha_fin_dt = datetime.fromisoformat(fecha_fin_str)
                            
                            # VALIDAR HORARIOS PERMITIDOS
                            day_of_week = fecha_inicio_dt.weekday()
                            is_weekend = day_of_week >= 5  # Sábado=5, Domingo=6
                            
                            hora_inicio = fecha_inicio_dt.hour
                            hora_fin = fecha_fin_dt.hour + (1 if fecha_fin_dt.minute > 0 else 0)
                            
                            # Límites: Lun-Vie 6AM-11PM, Sáb-Dom 6AM-6PM
                            limite_inicio = 6
                            limite_fin = 18 if is_weekend else 23
                            dia_tipo = "fin de semana" if is_weekend else "día de semana"
                            horario_permitido = "6:00 AM - 6:00 PM" if is_weekend else "6:00 AM - 11:00 PM"
                            
                            if hora_inicio < limite_inicio or fecha_fin_dt.hour > limite_fin or (fecha_fin_dt.hour == limite_fin and fecha_fin_dt.minute > 0):
                                response_text = f"⚠️ **Horario fuera del rango permitido**\n\n"
                                response_text += f"📅 Fecha solicitada: {reservation_data.get('fecha')} ({dia_tipo})\n"
                                response_text += f"🕐 Horario solicitado: {reservation_data.get('hora_inicio')} - {reservation_data.get('hora_fin')}\n\n"
                                response_text += f"📋 **Horarios permitidos:**\n"
                                response_text += f"- Lunes a Viernes: 6:00 AM - 11:00 PM\n"
                                response_text += f"- Sábado y Domingo: 6:00 AM - 6:00 PM\n\n"
                                response_text += f"💡 Por favor, elige un horario dentro del rango {horario_permitido} para {dia_tipo}."
                                # No crear la reserva
                                return ChatResponse(
                                    response=response_text,
                                    suggestions=["¿Puedo ayudarte con otro horario?", "Ver horarios disponibles", "Reservar para otro día"],
                                    timestamp=datetime.now().isoformat(),
                                    model_used=GEMINI_MODEL,
                                    spaces_mentioned=[],
                                    is_reservation_intent=True
                                )
                            
                            # Verificar conflictos de horario
                            conflicts_query = text("""
                                SELECT a.id, a.fecha_inicio, a.fecha_fin, a.proposito, a.tipo
                                FROM assignments a
                                WHERE a.room_id = :room_id
                                AND a.estado IN ('activa', 'pendiente')
                                AND (a.fecha_inicio <= :fecha_fin AND a.fecha_fin >= :fecha_inicio)
                            """)
                            
                            conflicts_result = await db.execute(conflicts_query, {
                                "room_id": best_space["id"],
                                "fecha_inicio": fecha_inicio_dt,
                                "fecha_fin": fecha_fin_dt
                            })
                            
                            conflicts = conflicts_result.fetchall()
                            
                            can_create_reservation = True
                            if conflicts:
                                # Buscar otro espacio disponible
                                space_found = False
                                for alt_space in suitable_spaces[1:]:  # Probar con los siguientes espacios
                                    alt_conflicts_result = await db.execute(conflicts_query, {
                                        "room_id": alt_space["id"],
                                        "fecha_inicio": fecha_inicio_dt,
                                        "fecha_fin": fecha_fin_dt
                                    })
                                    
                                    if alt_conflicts_result.fetchone() is None:
                                        best_space = alt_space
                                        space_found = True
                                        break
                                
                                if not space_found:
                                    # No hay espacios disponibles en ese horario
                                    can_create_reservation = False
                                    conflict_info = conflicts[0]
                                    response_text = f"❌ Lo siento, no hay espacios disponibles en el horario solicitado.\n\n"
                                    response_text += f"📅 Fecha: {reservation_data.get('fecha')}\n"
                                    response_text += f"🕐 Horario solicitado: {reservation_data.get('hora_inicio')} - {reservation_data.get('hora_fin')}\n\n"
                                    response_text += f"⚠️ Conflicto detectado:\n"
                                    response_text += f"- Reserva existente de {conflict_info[1]} a {conflict_info[2]}\n"
                                    response_text += f"- Propósito: {conflict_info[3] or 'Sin especificar'}\n\n"
                                    response_text += f"💡 Sugerencias:\n"
                                    response_text += f"1. Intenta con otro horario\n"
                                    response_text += f"2. Aumenta o reduce la capacidad requerida\n"
                                    response_text += f"3. Elige un tipo de espacio diferente"
                            
                            if can_create_reservation:
                                # Determinar estado según el rol del usuario
                                user_role = getattr(current_user, 'rol', 'standard')
                                estado_reserva = "activa" if user_role == "admin" else "pendiente"
                                
                                created = await AssignmentCRUD.create(
                                    db,
                                    room_id=best_space["id"],
                                    usuario_id=current_user.id,
                                    fecha_inicio=fecha_inicio_dt,
                                    fecha_fin=fecha_fin_dt,
                                    estado=estado_reserva,
                                    tipo="reserva_chatbot",
                                    proposito=f"Reserva automática para {capacidad} personas",
                                    notas=f"Creada automáticamente por el chatbot"
                                )
                                
                                await db.commit()
                                await db.refresh(created)
                                
                                response_text = f"✅ ¡Reserva creada exitosamente!\n\n"
                                response_text += f"📍 Espacio: {best_space['nombre']}\n"
                                response_text += f"👥 Capacidad: {best_space['capacidad']} personas\n"
                                response_text += f"📅 Fecha: {reservation_data.get('fecha')}\n"
                                response_text += f"🕐 Horario: {reservation_data.get('hora_inicio')} - {reservation_data.get('hora_fin')}\n"
                                response_text += f"🆔 ID Reserva: #{created.id}\n\n"
                                response_text += f"💡 Este espacio fue seleccionado porque tiene la capacidad óptima ({best_space['capacidad']} personas) para tu grupo de {capacidad}.\n\n"
                                if user_role == "admin":
                                    response_text += f"✨ Tu reserva está **ACTIVA** y lista para usar."
                                else:
                                    response_text += f"⏳ Tu reserva está **PENDIENTE** de aprobación por el administrador."
                        else:
                            response_text = f"❌ No encontré espacios disponibles que cumplan con tus requisitos:\n\n"
                            response_text += f"- Capacidad mínima: {capacidad} personas\n"
                            if tipo_espacio:
                                response_text += f"- Tipo: {tipo_espacio}\n"
                            response_text += f"\n💡 Intenta con una capacidad menor o un tipo de espacio diferente."
                            
                    except Exception as e:
                        logger.error(f"Error en auto-reserva: {e}")
                        import traceback
                        logger.error(f"Traceback: {traceback.format_exc()}")
                        response_text = f"⚠️ Encontré los datos para tu reserva pero hubo un problema al procesarla:\n\n{str(e)}\n\nPor favor, verifica que la fecha y hora sean válidas."
                else:
                    # No se encontró JSON válido
                    logger.warning(f"No se encontró JSON en action_text: {action_text[:200]}")
                    # Limpiar la etiqueta de la respuesta
                    response_text = response_text.replace("[ACTION:AUTO_RESERVE]", "").strip()
                        
            except Exception as e:
                logger.error(f"Error parsing reservation data: {e}")
                import traceback
                logger.error(f"Traceback: {traceback.format_exc()}")
                is_auto_reserve = False
        
        # Detectar palabras clave que indican intención de reserva
        reservation_keywords = ["reservar", "reserva", "necesito", "quiero", "aula", "espacio", "salón"]
        is_reservation_intent = any(keyword in chat_message.message.lower() for keyword in reservation_keywords)
        
        # Extraer sugerencias del texto (si las incluyó)
        suggestions = []
        if "sugerencias" in response_text.lower() or "preguntas" in response_text.lower():
            # Intentar extraer las sugerencias
            lines = response_text.split('\n')
            for line in lines:
                if line.strip().startswith(('-', '•', '*', '1.', '2.', '3.')):
                    suggestion = line.strip().lstrip('-•*0123456789. ')
                    if len(suggestion) > 10 and '?' in suggestion:
                        suggestions.append(suggestion)
        
        # Si no encontró sugerencias, agregar unas genéricas
        if not suggestions:
            if is_reservation_intent:
                suggestions = [
                    "Necesito un aula para 30 personas el lunes a las 8am",
                    "Quiero un laboratorio con computadoras para mañana",
                    "Reservar un auditorio para el viernes"
                ]
            else:
                suggestions = [
                    "¿Qué espacios tienen proyector disponible?",
                    "¿Cuál es el espacio con mayor capacidad?",
                    "Quiero reservar un aula"
                ]
        
        # Buscar espacios mencionados en la respuesta
        spaces_mentioned = []
        for space in all_spaces:
            if space["nombre"].lower() in response_text.lower():
                spaces_mentioned.append({
                    "id": space["id"],
                    "nombre": space["nombre"],
                    "tipo": space["tipo"],
                    "disponible": space["estado"] == "disponible"
                })
        
        logger.info(f"Chat response generated for user {current_user.email}")
        
        return ChatResponse(
            response=response_text,
            suggestions=suggestions[:3],
            timestamp=datetime.utcnow().isoformat(),
            model_used="gemini-2.0-flash",
            spaces_mentioned=spaces_mentioned,
            is_reservation_intent=is_reservation_intent
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error en chat: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error al procesar el mensaje: {str(e)}"
        )


@router.post("/quick-search", summary="Búsqueda rápida de espacios con IA")
async def quick_search(
    query: str,
    db: AsyncSession = Depends(get_db),
    current_user = Depends(get_current_active_user)
):
    """
    Búsqueda inteligente de espacios usando lenguaje natural.
    
    Ejemplos:
    - "Necesito un aula para 30 personas con proyector"
    - "Laboratorio disponible con computadores"
    - "Sala de conferencias para mañana"
    """
    if not settings.GEMINI_API_KEY:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Servicio de IA no configurado"
        )
    
    try:
        all_spaces = await SpaceCRUD.get_all_rooms(db, limit=200)
        
        spaces_data = all_spaces  # Ya es una lista de diccionarios
        
        genai.configure(api_key=settings.GEMINI_API_KEY)
        model = genai.GenerativeModel("gemini-2.0-flash")
        
        prompt = f"""Analiza la siguiente consulta de búsqueda y encuentra los espacios más relevantes.

Consulta del usuario: "{query}"

Espacios disponibles:
{json.dumps(spaces_data, indent=2, ensure_ascii=False)}

Responde ÚNICAMENTE con un JSON válido con esta estructura:
{{
    "matching_spaces": [
        {{
            "id": <id del espacio>,
            "nombre": "<nombre>",
            "relevance_score": <0.0-1.0>,
            "reason": "<razón de la recomendación>"
        }}
    ],
    "search_interpretation": "<cómo interpretaste la búsqueda>",
    "alternative_suggestions": ["<sugerencia1>", "<sugerencia2>"]
}}

Ordena por relevance_score descendente. Máximo 5 resultados."""

        # Ejecutar en thread pool para async
        loop = asyncio.get_event_loop()
        response = await loop.run_in_executor(
            executor,
            lambda: model.generate_content(prompt)
        )
        
        if response and response.text:
            # Limpiar la respuesta de posibles marcadores de código
            text = response.text.strip()
            if text.startswith("```json"):
                text = text[7:]
            if text.startswith("```"):
                text = text[3:]
            if text.endswith("```"):
                text = text[:-3]
            
            result = json.loads(text.strip())
            result["query"] = query
            result["total_spaces_searched"] = len(all_spaces)
            result["model_used"] = "gemini-2.0-flash"
            result["timestamp"] = datetime.utcnow().isoformat()
            return result
        
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="No se pudo procesar la búsqueda"
        )
        
    except json.JSONDecodeError as e:
        logger.error(f"Error parsing JSON response: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Error al procesar la respuesta de IA"
        )
    except Exception as e:
        logger.error(f"Error en quick search: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error en la búsqueda: {str(e)}"
        )


# ==================== RESERVA INTELIGENTE CON IA ====================

class SmartReservationRequest(BaseModel):
    """Solicitud de reserva inteligente usando descripción en lenguaje natural"""
    descripcion: str  # Ej: "Necesito un aula para 20 estudiantes con proyector para el lunes de 8 a 10am"
    fecha_preferida: Optional[str] = None  # Fecha en formato YYYY-MM-DD
    hora_inicio_preferida: Optional[str] = None  # Hora en formato HH:MM
    hora_fin_preferida: Optional[str] = None
    capacidad_minima: Optional[int] = None
    capacidad_maxima: Optional[int] = None  # Nuevo: límite máximo para optimizar uso
    equipamiento_requerido: Optional[List[str]] = []
    tipo_espacio_preferido: Optional[str] = None  # aula, laboratorio, auditorio, etc.
    crear_reserva: bool = True  # Si es True, crea la reserva automáticamente
    optimizar_capacidad: bool = True  # Nuevo: priorizar espacios con capacidad óptima


class SmartReservationResponse(BaseModel):
    """Respuesta de la reserva inteligente"""
    success: bool
    message: str
    espacio_seleccionado: Optional[dict] = None
    alternativas: List[dict] = []
    reserva_creada: Optional[dict] = None
    analisis_ia: str = ""
    razon_seleccion: str = ""
    eficiencia_uso: Optional[float] = None  # Porcentaje de uso óptimo de capacidad
    model_used: str = "gemini-2.0-flash"
    timestamp: str = ""


@router.post("/smart-reservation", response_model=SmartReservationResponse, summary="Reserva inteligente con IA")
async def create_smart_reservation(
    request: SmartReservationRequest,
    db: AsyncSession = Depends(get_db),
    current_user = Depends(get_current_active_user)
):
    """
    Analiza los requerimientos del usuario en lenguaje natural y:
    1. Encuentra el mejor espacio disponible que cumpla los criterios
    2. Crea automáticamente la reserva si se solicita
    3. Proporciona alternativas y explicación de la decisión
    
    Ejemplo de uso:
    - "Necesito un aula para 20 estudiantes con proyector para el lunes de 8 a 10am"
    - "Busco un laboratorio de informática con capacidad para 30 personas"
    - "Requiero un auditorio grande para una conferencia el viernes"
    """
    
    if not settings.GEMINI_API_KEY:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="El servicio de IA no está configurado"
        )
    
    try:
        # 1. Obtener todos los espacios disponibles
        all_spaces = await SpaceCRUD.get_all_rooms(db, limit=200)
        available_spaces = [s for s in all_spaces if s["estado"] == "disponible"]
        
        if not available_spaces:
            return SmartReservationResponse(
                success=False,
                message="No hay espacios disponibles en este momento",
                timestamp=datetime.utcnow().isoformat()
            )
        
        # 2. Pre-filtrar espacios por capacidad si se especifica (optimización)
        capacidad_solicitada = request.capacidad_minima
        capacidad_max = request.capacidad_maxima
        
        # Si se solicita optimización de capacidad, filtrar espacios
        # Para evitar asignar un auditorio de 120 personas para una reunión de 20
        filtered_spaces = available_spaces
        if request.optimizar_capacidad and capacidad_solicitada:
            # Calcular rango óptimo: capacidad_min hasta 1.5x la capacidad (máximo desperdicio 50%)
            optimal_max = capacidad_max or int(capacidad_solicitada * 1.5)
            
            # Filtrar espacios que cumplan el rango óptimo
            optimal_spaces = [
                s for s in available_spaces 
                if s["capacidad"] >= capacidad_solicitada and s["capacidad"] <= optimal_max
            ]
            
            # Si no hay espacios óptimos, buscar los más cercanos a la capacidad
            if optimal_spaces:
                filtered_spaces = optimal_spaces
                logger.info(f"Espacios optimizados: {len(optimal_spaces)} de {len(available_spaces)}")
            else:
                # Ordenar por diferencia de capacidad para priorizar los más cercanos
                available_spaces.sort(key=lambda s: abs(s["capacidad"] - capacidad_solicitada) if s["capacidad"] >= capacidad_solicitada else float('inf'))
                filtered_spaces = available_spaces[:10]  # Tomar los 10 más cercanos
                logger.info(f"Sin espacios óptimos, usando los {len(filtered_spaces)} más cercanos")
        
        # 3. Preparar información de espacios para la IA
        spaces_info = []
        for space in filtered_spaces:
            features = space["caracteristicas"] if isinstance(space["caracteristicas"], list) else []
            spaces_info.append({
                "id": space["id"],
                "nombre": space["nombre"],
                "tipo": space["tipo"],
                "capacidad": space["capacidad"],
                "ubicacion": space["ubicacion"] or "No especificada",
                "caracteristicas": features,
                "descripcion": ""
            })
        
        # 3. Construir el prompt para la IA
        user_name = current_user.nombre_completo or current_user.username
        
        prompt = f"""Eres un asistente experto en gestión de espacios universitarios. Tu tarea es analizar los requerimientos del usuario y seleccionar el MEJOR espacio disponible, OPTIMIZANDO EL USO DE LA CAPACIDAD.

⚠️ REGLA CRÍTICA DE OPTIMIZACIÓN DE CAPACIDAD:
- NUNCA asignes un espacio con capacidad excesiva para el grupo solicitado
- Si el usuario necesita espacio para 20 personas, NO selecciones un auditorio de 120
- La capacidad del espacio debe ser al menos la solicitada pero NO más del 150% de lo necesario
- Prioriza espacios donde se use al menos el 60-90% de la capacidad
- Si un aula de 30 personas es ideal para 20 personas, prefiérela sobre una de 100

REQUERIMIENTOS DEL USUARIO:
"{request.descripcion}"

INFORMACIÓN ADICIONAL DEL USUARIO:
- Fecha preferida: {request.fecha_preferida or "No especificada"}
- Hora inicio: {request.hora_inicio_preferida or "No especificada"}
- Hora fin: {request.hora_fin_preferida or "No especificada"}
- Capacidad mínima solicitada: {request.capacidad_minima or "No especificada"}
- Capacidad máxima permitida: {request.capacidad_maxima or "No especificada (usar 1.5x mínima)"}
- Equipamiento requerido: {', '.join(request.equipamiento_requerido) if request.equipamiento_requerido else "No especificado"}
- Tipo de espacio preferido: {request.tipo_espacio_preferido or "No especificado"}

ESPACIOS DISPONIBLES (pre-filtrados por capacidad óptima):
{json.dumps(spaces_info, indent=2, ensure_ascii=False)}

INSTRUCCIONES:
1. Analiza cuidadosamente los requerimientos (extraer capacidad, equipos, tipo de espacio, etc.)
2. Compara con los espacios disponibles
3. Calcula la "eficiencia de uso" = (personas_necesarias / capacidad_espacio) * 100
4. PRIORIZA espacios con eficiencia entre 60% y 90%
5. Selecciona el MEJOR espacio que cumpla los criterios con mayor eficiencia
6. Si ninguno cumple perfectamente, selecciona el más cercano en capacidad
7. Sugiere 2-3 alternativas ordenadas por eficiencia

RESPONDE ÚNICAMENTE EN FORMATO JSON:
{{
    "espacio_seleccionado_id": <id del mejor espacio o null si no hay>,
    "puntuacion": <0.0-1.0 qué tan bien cumple los requisitos>,
    "eficiencia_uso": <porcentaje de uso de capacidad>,
    "razon_seleccion": "<explicación clara de por qué este espacio es el mejor, INCLUIR eficiencia de capacidad>",
    "requerimientos_extraidos": {{
        "capacidad_necesaria": <número o null>,
        "equipos_necesarios": ["equipo1", "equipo2"],
        "tipo_espacio": "<tipo deducido>",
        "fecha_solicitada": "<fecha si se menciona>",
        "hora_inicio": "<hora si se menciona>",
        "hora_fin": "<hora si se menciona>"
    }},
    "alternativas_ids": [<id1>, <id2>],
    "advertencias": ["advertencia1 si hay - INCLUIR advertencia si capacidad no es óptima"],
    "recomendaciones_adicionales": "<consejos para el usuario>"
}}"""

        # 4. Llamar a Gemini
        genai.configure(api_key=settings.GEMINI_API_KEY)
        model = genai.GenerativeModel(GEMINI_MODEL)
        
        loop = asyncio.get_event_loop()
        response = await loop.run_in_executor(
            executor,
            lambda: model.generate_content(prompt)
        )
        
        if not response or not response.text:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="No se pudo obtener respuesta de la IA"
            )
        
        # 5. Parsear respuesta de la IA
        text = response.text.strip()
        if text.startswith("```json"):
            text = text[7:]
        if text.startswith("```"):
            text = text[3:]
        if text.endswith("```"):
            text = text[:-3]
        
        ai_result = json.loads(text.strip())
        logger.info(f"Respuesta IA: {ai_result}")
        
        # 6. Obtener el espacio seleccionado
        selected_space = None
        selected_space_dict = None
        if ai_result.get("espacio_seleccionado_id"):
            for space in available_spaces:
                if space["id"] == ai_result["espacio_seleccionado_id"]:
                    selected_space = space
                    features = space["caracteristicas"] if isinstance(space["caracteristicas"], list) else []
                    selected_space_dict = {
                        "id": space["id"],
                        "nombre": space["nombre"],
                        "tipo": space["tipo"],
                        "capacidad": space["capacidad"],
                        "ubicacion": space["ubicacion"],
                        "caracteristicas": features,
                        "puntuacion": ai_result.get("puntuacion", 0.8)
                    }
                    break
        
        # 7. Obtener alternativas
        alternativas = []
        for alt_id in ai_result.get("alternativas_ids", []):
            for space in available_spaces:
                if space["id"] == alt_id:
                    features = space["caracteristicas"] if isinstance(space["caracteristicas"], list) else []
                    alternativas.append({
                        "id": space["id"],
                        "nombre": space["nombre"],
                        "tipo": space["tipo"],
                        "capacidad": space["capacidad"],
                        "ubicacion": space["ubicacion"],
                        "caracteristicas": features
                    })
                    break
        
        # 8. Crear la reserva si se solicita y hay un espacio seleccionado
        reserva_creada = None
        if request.crear_reserva and selected_space:
            from app.db.crud import AssignmentCRUD
            
            # Determinar fechas
            fecha_str = ai_result.get("requerimientos_extraidos", {}).get("fecha_solicitada") or request.fecha_preferida
            hora_inicio = ai_result.get("requerimientos_extraidos", {}).get("hora_inicio") or request.hora_inicio_preferida or "08:00"
            hora_fin = ai_result.get("requerimientos_extraidos", {}).get("hora_fin") or request.hora_fin_preferida or "10:00"
            
            # Usar fecha actual si no se especifica
            if fecha_str:
                try:
                    fecha_base = datetime.strptime(fecha_str, "%Y-%m-%d")
                except:
                    fecha_base = datetime.utcnow()
            else:
                fecha_base = datetime.utcnow()
            
            # Parsear horas
            try:
                hora_inicio_parts = hora_inicio.replace("am", "").replace("pm", "").replace("AM", "").replace("PM", "").strip().split(":")
                hora_inicio_h = int(hora_inicio_parts[0])
                hora_inicio_m = int(hora_inicio_parts[1]) if len(hora_inicio_parts) > 1 else 0
                if "pm" in hora_inicio.lower() and hora_inicio_h < 12:
                    hora_inicio_h += 12
                
                hora_fin_parts = hora_fin.replace("am", "").replace("pm", "").replace("AM", "").replace("PM", "").strip().split(":")
                hora_fin_h = int(hora_fin_parts[0])
                hora_fin_m = int(hora_fin_parts[1]) if len(hora_fin_parts) > 1 else 0
                if "pm" in hora_fin.lower() and hora_fin_h < 12:
                    hora_fin_h += 12
            except:
                hora_inicio_h, hora_inicio_m = 8, 0
                hora_fin_h, hora_fin_m = 10, 0
            
            fecha_inicio = fecha_base.replace(hour=hora_inicio_h, minute=hora_inicio_m, second=0, microsecond=0)
            fecha_fin_dt = fecha_base.replace(hour=hora_fin_h, minute=hora_fin_m, second=0, microsecond=0)
            
            # Determinar estado según el rol del usuario
            user_role = getattr(current_user, 'rol', 'standard')
            estado_reserva = "activa" if user_role == "admin" else "pendiente"
            
            # Crear la reserva/asignación
            assignment = await AssignmentCRUD.create(
                db,
                room_id=selected_space["id"],
                resource_id=1,  # ID de recurso por defecto
                fecha_inicio=fecha_inicio,
                fecha_fin=fecha_fin_dt,
                estado=estado_reserva,
                notas=f"Reserva inteligente por IA para {user_name}: {request.descripcion[:200]}"
            )
            await db.commit()
            
            reserva_creada = {
                "id": assignment.id,
                "espacio_id": selected_space["id"],
                "espacio_nombre": selected_space["nombre"],
                "fecha_inicio": fecha_inicio.isoformat(),
                "fecha_fin": fecha_fin_dt.isoformat(),
                "estado": estado_reserva,
                "creado_por": user_name
            }
            
            logger.info(f"Reserva creada: {reserva_creada}")
        
        # 9. Construir respuesta
        recomendaciones = ai_result.get("recomendaciones_adicionales", "")
        advertencias = ai_result.get("advertencias", [])
        eficiencia = ai_result.get("eficiencia_uso")
        
        analisis = f"Requerimientos identificados: {json.dumps(ai_result.get('requerimientos_extraidos', {}), ensure_ascii=False)}"
        if eficiencia:
            analisis += f"\n📊 Eficiencia de uso: {eficiencia}%"
        if advertencias:
            analisis += f"\n⚠️ Advertencias: {', '.join(advertencias)}"
        if recomendaciones:
            analisis += f"\n💡 Recomendaciones: {recomendaciones}"
        
        return SmartReservationResponse(
            success=selected_space is not None,
            message="Reserva creada exitosamente" if reserva_creada else (
                "Espacio encontrado" if selected_space else "No se encontró un espacio que cumpla los requisitos"
            ),
            espacio_seleccionado=selected_space_dict,
            alternativas=alternativas,
            reserva_creada=reserva_creada,
            analisis_ia=analisis,
            razon_seleccion=ai_result.get("razon_seleccion", ""),
            eficiencia_uso=eficiencia,
            model_used=GEMINI_MODEL,
            timestamp=datetime.utcnow().isoformat()
        )
        
    except json.JSONDecodeError as e:
        logger.error(f"Error parsing AI response: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Error al procesar la respuesta de IA"
        )
    except Exception as e:
        logger.error(f"Error en smart reservation: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error al procesar la solicitud: {str(e)}"
        )


# ==================== OPTIMIZACIÓN DE ESPACIOS CON IA ====================

class OptimizationSuggestionsResponse(BaseModel):
    """Respuesta de sugerencias de optimización generadas por IA"""
    success: bool
    suggestions: List[str]
    detailed_analysis: List[dict] = []
    optimization_score: float = 0.0
    estimated_improvement: float = 0.0
    model_used: str = "gemini-2.0-flash"
    timestamp: str = ""


@router.get("/optimize-suggestions", response_model=OptimizationSuggestionsResponse, summary="Obtener sugerencias de optimización con IA")
async def get_optimization_suggestions(
    db: AsyncSession = Depends(get_db),
    current_user = Depends(get_current_active_user)
):
    """
    Genera sugerencias inteligentes de optimización usando IA.
    
    Analiza todos los espacios, su uso actual y genera recomendaciones
    personalizadas para mejorar la eficiencia del sistema.
    """
    if not settings.GEMINI_API_KEY:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Servicio de IA no configurado"
        )
    
    try:
        # Obtener todos los espacios y asignaciones
        all_spaces = await SpaceCRUD.get_all_rooms(db, limit=200)
        
        from app.db.crud import AssignmentCRUD
        active_assignments = await AssignmentCRUD.get_active(db)
        
        # Preparar datos de espacios
        spaces_info = []
        spaces_with_assignments = set()
        
        for assignment in active_assignments:
            spaces_with_assignments.add(assignment.room_id)
        
        type_counts = {}
        total_capacity = 0
        occupied_count = 0
        
        for space in all_spaces:
            tipo = space["tipo"] or "Sin tipo"
            type_counts[tipo] = type_counts.get(tipo, 0) + 1
            total_capacity += space["capacidad"] or 0
            
            is_assigned = space["id"] in spaces_with_assignments
            if is_assigned or space["estado"] != "disponible":
                occupied_count += 1
            
            features = space["caracteristicas"] if isinstance(space["caracteristicas"], list) else []
            spaces_info.append({
                "id": space["id"],
                "nombre": space["nombre"],
                "tipo": tipo,
                "capacidad": space["capacidad"],
                "estado": space["estado"],
                "en_uso": is_assigned,
                "caracteristicas": features,
                "ubicacion": space["ubicacion"] or "No especificada"
            })
        
        # Calcular métricas
        total_spaces = len(all_spaces)
        utilization_rate = (occupied_count / total_spaces * 100) if total_spaces > 0 else 0
        avg_capacity = (total_capacity / total_spaces) if total_spaces > 0 else 0
        
        # Crear prompt para la IA
        prompt = f"""Eres un experto en optimización de espacios físicos universitarios. Analiza los siguientes datos y genera recomendaciones de optimización específicas y accionables.

ESTADÍSTICAS GENERALES:
- Total de espacios: {total_spaces}
- Espacios ocupados/en uso: {occupied_count}
- Tasa de utilización: {utilization_rate:.1f}%
- Capacidad total: {total_capacity} personas
- Capacidad promedio por espacio: {avg_capacity:.0f} personas

DISTRIBUCIÓN POR TIPO:
{json.dumps(type_counts, indent=2, ensure_ascii=False)}

DETALLES DE LOS ESPACIOS (muestra):
{json.dumps(spaces_info[:30], indent=2, ensure_ascii=False)}

INSTRUCCIONES:
Genera un análisis de optimización con sugerencias ESPECÍFICAS basadas en los datos reales.

RESPONDE ÚNICAMENTE EN FORMATO JSON:
{{
    "suggestions": [
        "Sugerencia específica 1 con datos concretos del análisis",
        "Sugerencia específica 2 basada en los espacios analizados",
        "Sugerencia específica 3 con acciones concretas",
        "Sugerencia específica 4 para mejorar la eficiencia",
        "Sugerencia específica 5 con recomendaciones de uso"
    ],
    "detailed_analysis": [
        {{
            "area": "Utilización de espacios",
            "finding": "hallazgo específico",
            "recommendation": "recomendación detallada",
            "priority": "alta/media/baja",
            "potential_impact": "impacto estimado"
        }},
        {{
            "area": "Distribución por tipo",
            "finding": "hallazgo específico",
            "recommendation": "recomendación detallada",
            "priority": "alta/media/baja",
            "potential_impact": "impacto estimado"
        }}
    ],
    "optimization_score": <0.0-1.0 puntuación actual del sistema>,
    "estimated_improvement": <porcentaje de mejora estimado si se siguen las recomendaciones>
}}

Las sugerencias deben ser en español, específicas, accionables y basadas en los datos proporcionados."""

        # Llamar a Gemini
        genai.configure(api_key=settings.GEMINI_API_KEY)
        model = genai.GenerativeModel(GEMINI_MODEL)
        
        loop = asyncio.get_event_loop()
        response = await loop.run_in_executor(
            executor,
            lambda: model.generate_content(prompt)
        )
        
        if not response or not response.text:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="No se pudo obtener respuesta de la IA"
            )
        
        # Parsear respuesta
        text = response.text.strip()
        if text.startswith("```json"):
            text = text[7:]
        if text.startswith("```"):
            text = text[3:]
        if text.endswith("```"):
            text = text[:-3]
        
        ai_result = json.loads(text.strip())
        logger.info(f"Respuesta de optimización IA: {ai_result}")
        
        return OptimizationSuggestionsResponse(
            success=True,
            suggestions=ai_result.get("suggestions", []),
            detailed_analysis=ai_result.get("detailed_analysis", []),
            optimization_score=ai_result.get("optimization_score", utilization_rate / 100),
            estimated_improvement=ai_result.get("estimated_improvement", 15.0),
            model_used=GEMINI_MODEL,
            timestamp=datetime.utcnow().isoformat()
        )
        
    except json.JSONDecodeError as e:
        logger.error(f"Error parsing AI optimization response: {e}")
        # Retornar sugerencias básicas basadas en métricas
        basic_suggestions = []
        if occupied_count < total_spaces * 0.5:
            basic_suggestions.append(f"La tasa de utilización actual es del {utilization_rate:.1f}%. Considere promover los espacios disponibles.")
        basic_suggestions.append(f"Hay {total_spaces - occupied_count} espacios disponibles que podrían asignarse.")
        
        return OptimizationSuggestionsResponse(
            success=True,
            suggestions=basic_suggestions,
            optimization_score=utilization_rate / 100,
            estimated_improvement=10.0,
            model_used=GEMINI_MODEL,
            timestamp=datetime.utcnow().isoformat()
        )
        
    except Exception as e:
        logger.error(f"Error en optimize-suggestions: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error al procesar la optimización: {str(e)}"
        )


# ==================== ANÁLISIS DE DISTRIBUCIÓN DE ESPACIOS CON IA ====================

class SpaceLayoutRequest(BaseModel):
    """Solicitud de análisis de distribución de espacio"""
    tipo_espacio: str  # aula, laboratorio, parqueadero, auditorio, oficina, etc.
    metros_cuadrados: float
    forma: Optional[str] = "rectangular"  # rectangular, cuadrado, irregular, L
    largo: Optional[float] = None  # metros
    ancho: Optional[float] = None  # metros
    
    # Elementos requeridos
    elementos: List[dict] = []  # [{"tipo": "computador", "cantidad": 40}, {"tipo": "silla", "cantidad": 40}]
    
    # Requerimientos adicionales
    incluir_espacio_instructor: bool = True
    incluir_pasillos: bool = True
    ancho_pasillo_minimo: Optional[float] = 1.2  # metros
    
    # Para parqueaderos
    espacios_vehiculos: Optional[int] = None
    espacios_motos: Optional[int] = None
    espacios_discapacitados: Optional[int] = None
    
    # Restricciones
    ventanas_en: Optional[str] = None  # norte, sur, este, oeste
    puerta_en: Optional[str] = None
    restricciones_adicionales: Optional[str] = None


class ElementoDistribucion(BaseModel):
    """Elemento individual en la distribución"""
    tipo: str
    cantidad: int
    area_unitaria: float  # m² por unidad
    area_total: float  # m² total
    disposicion_sugerida: str
    filas: Optional[int] = None
    columnas: Optional[int] = None


class SpaceLayoutResponse(BaseModel):
    """Respuesta del análisis de distribución"""
    es_viable: bool
    mensaje: str
    
    # Análisis de espacio
    area_total: float
    area_utilizable: float  # después de pasillos y espacios de circulación
    area_requerida: float
    porcentaje_ocupacion: float
    
    # Distribución sugerida
    distribucion_elementos: List[dict] = []
    
    # Dimensiones sugeridas
    dimensiones_sugeridas: Optional[dict] = None
    
    # Recomendaciones
    recomendaciones: List[str] = []
    advertencias: List[str] = []
    
    # Alternativas si no es viable
    alternativas: List[dict] = []
    
    # Dimensiones del espacio
    dimensiones: Optional[dict] = None
    
    # Metadata
    model_used: str = "gemini-2.0-flash"
    timestamp: str = ""


# Constantes de referencia para cálculos de espacio
ESPACIO_REFERENCIA = {
    # Mobiliario educativo (m² por unidad, incluye espacio de circulación)
    "computador": {"area": 2.0, "min_separacion": 0.8},
    "escritorio_estudiante": {"area": 1.5, "min_separacion": 0.6},
    "silla": {"area": 0.5, "min_separacion": 0.4},
    "mesa_trabajo": {"area": 2.5, "min_separacion": 0.8},
    "pupitre": {"area": 1.2, "min_separacion": 0.5},
    
    # Equipo audiovisual
    "proyector": {"area": 1.0, "min_separacion": 2.0},
    "pantalla": {"area": 3.0, "min_separacion": 2.0},
    "televisor": {"area": 1.5, "min_separacion": 1.5},
    
    # Espacio instructor/docente
    "escritorio_profesor": {"area": 3.0, "min_separacion": 1.0},
    "pizarra": {"area": 4.0, "min_separacion": 2.5},
    
    # Laboratorio
    "mesa_laboratorio": {"area": 4.0, "min_separacion": 1.2},
    "equipo_laboratorio": {"area": 2.0, "min_separacion": 1.0},
    
    # Estacionamiento (m² por espacio)
    "vehiculo": {"area": 12.5, "min_separacion": 0.5},  # 2.5m x 5m estándar
    "motocicleta": {"area": 2.5, "min_separacion": 0.3},  # 1m x 2.5m
    "vehiculo_discapacitado": {"area": 18.0, "min_separacion": 0.5},  # 3.6m x 5m
    
    # Oficina
    "escritorio_oficina": {"area": 4.0, "min_separacion": 1.0},
    "archivador": {"area": 0.8, "min_separacion": 0.5},
    "silla_oficina": {"area": 1.0, "min_separacion": 0.5},
}


@router.post("/analyze-space-layout", response_model=SpaceLayoutResponse, summary="Analizar distribución de espacio")
async def analyze_space_layout(
    request: SpaceLayoutRequest,
    db: AsyncSession = Depends(get_db),
    current_user = Depends(get_current_active_user)
):
    """
    Analiza la viabilidad y distribución óptima de elementos en un espacio físico.
    
    Casos de uso:
    - Aulas/Laboratorios: Determinar si caben X computadores/estudiantes
    - Parqueaderos: Distribuir espacios para vehículos y motos
    - Auditorios: Calcular capacidad de asientos
    - Oficinas: Optimizar distribución de escritorios
    
    Ejemplo: "90 m² para 40 computadores con espacio de profesor"
    """
    
    if not settings.GEMINI_API_KEY:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Servicio de IA no configurado"
        )
    
    try:
        # 1. Calcular área utilizable (descontando pasillos y circulación)
        area_total = request.metros_cuadrados
        
        # Factor de utilización según tipo de espacio
        factores_utilizacion = {
            "aula": 0.70,  # 70% utilizable, 30% pasillos/circulación
            "laboratorio": 0.65,
            "parqueadero": 0.75,  # Incluye carriles de circulación
            "auditorio": 0.80,
            "oficina": 0.65,
            "sala_conferencias": 0.75,
        }
        
        factor = factores_utilizacion.get(request.tipo_espacio.lower(), 0.70)
        area_utilizable = area_total * factor
        
        # 2. Calcular área requerida por elementos
        area_requerida = 0
        elementos_detalle = []
        
        for elemento in request.elementos:
            tipo = elemento.get("tipo", "").lower()
            cantidad = elemento.get("cantidad", 0)
            
            if tipo in ESPACIO_REFERENCIA:
                area_unitaria = ESPACIO_REFERENCIA[tipo]["area"]
            else:
                # Área por defecto si no está en referencia
                area_unitaria = 2.0
            
            area_elemento = area_unitaria * cantidad
            area_requerida += area_elemento
            
            elementos_detalle.append({
                "tipo": tipo,
                "cantidad": cantidad,
                "area_unitaria": area_unitaria,
                "area_total": area_elemento
            })
        
        # Agregar espacio del instructor si aplica
        if request.incluir_espacio_instructor and request.tipo_espacio.lower() in ["aula", "laboratorio", "sala_conferencias"]:
            area_instructor = 8.0  # Escritorio + espacio movimiento + pizarra
            area_requerida += area_instructor
            elementos_detalle.append({
                "tipo": "espacio_instructor",
                "cantidad": 1,
                "area_unitaria": area_instructor,
                "area_total": area_instructor
            })
        
        # Para parqueaderos
        if request.tipo_espacio.lower() == "parqueadero":
            if request.espacios_vehiculos:
                area_vehiculos = request.espacios_vehiculos * ESPACIO_REFERENCIA["vehiculo"]["area"]
                area_requerida += area_vehiculos
                elementos_detalle.append({
                    "tipo": "espacio_vehiculo",
                    "cantidad": request.espacios_vehiculos,
                    "area_unitaria": ESPACIO_REFERENCIA["vehiculo"]["area"],
                    "area_total": area_vehiculos
                })
            
            if request.espacios_motos:
                area_motos = request.espacios_motos * ESPACIO_REFERENCIA["motocicleta"]["area"]
                area_requerida += area_motos
                elementos_detalle.append({
                    "tipo": "espacio_motocicleta",
                    "cantidad": request.espacios_motos,
                    "area_unitaria": ESPACIO_REFERENCIA["motocicleta"]["area"],
                    "area_total": area_motos
                })
            
            if request.espacios_discapacitados:
                area_disc = request.espacios_discapacitados * ESPACIO_REFERENCIA["vehiculo_discapacitado"]["area"]
                area_requerida += area_disc
                elementos_detalle.append({
                    "tipo": "espacio_discapacitado",
                    "cantidad": request.espacios_discapacitados,
                    "area_unitaria": ESPACIO_REFERENCIA["vehiculo_discapacitado"]["area"],
                    "area_total": area_disc
                })
        
        # 3. Determinar viabilidad inicial
        es_viable = area_requerida <= area_utilizable
        porcentaje_ocupacion = (area_requerida / area_utilizable * 100) if area_utilizable > 0 else 0
        
        # 4. Construir prompt para Gemini
        prompt = f"""Eres un arquitecto experto en diseño de espacios y distribución de mobiliario. Analiza la siguiente solicitud de distribución de espacio.

DATOS DEL ESPACIO:
- Tipo: {request.tipo_espacio}
- Área total: {area_total} m²
- Área utilizable (después de pasillos): {area_utilizable:.1f} m²
- Forma: {request.forma}
{f"- Dimensiones: {request.largo}m x {request.ancho}m" if request.largo and request.ancho else ""}

ELEMENTOS A DISTRIBUIR:
{json.dumps(elementos_detalle, indent=2, ensure_ascii=False)}

ÁREA REQUERIDA CALCULADA: {area_requerida:.1f} m²
ES VIABLE INICIALMENTE: {"Sí" if es_viable else "No"}
PORCENTAJE DE OCUPACIÓN: {porcentaje_ocupacion:.1f}%

REQUERIMIENTOS ADICIONALES:
- Incluir espacio instructor: {request.incluir_espacio_instructor}
- Ancho mínimo de pasillo: {request.ancho_pasillo_minimo}m
{f"- Ventanas en: {request.ventanas_en}" if request.ventanas_en else ""}
{f"- Puerta en: {request.puerta_en}" if request.puerta_en else ""}
{f"- Restricciones: {request.restricciones_adicionales}" if request.restricciones_adicionales else ""}

INSTRUCCIONES:
1. Analiza si la distribución es viable considerando ergonomía y normativas
2. Si ES VIABLE: Proporciona la distribución óptima con filas/columnas
3. Si NO ES VIABLE: Sugiere alternativas (reducir cantidad, ampliar espacio, etc.)
4. Genera un plano ASCII simple mostrando la distribución
5. Da recomendaciones específicas para este tipo de espacio

RESPONDE ÚNICAMENTE EN FORMATO JSON:
{{
    "es_viable": true/false,
    "viabilidad_detalle": "explicación detallada de por qué es o no viable",
    "distribucion_optima": [
        {{
            "elemento": "nombre del elemento",
            "cantidad": número,
            "disposicion": "descripción (ej: 5 filas x 8 columnas)",
            "filas": número,
            "columnas": número,
            "orientacion": "hacia pizarra/norte/etc",
            "separacion_recomendada": "distancia en metros"
        }}
    ],
    "dimensiones_sugeridas": {{
        "largo_optimo": metros,
        "ancho_optimo": metros,
        "altura_recomendada": metros
    }},
    "recomendaciones": [
        "recomendación específica 1",
        "recomendación específica 2"
    ],
    "advertencias": [
        "advertencia si hay problemas potenciales"
    ],
    "alternativas_si_no_viable": [
        {{
            "opcion": "descripción de alternativa",
            "elementos_reducidos": {{"tipo": cantidad}},
            "area_necesaria": metros,
            "beneficios": "por qué esta alternativa es buena"
        }}
    ],
    "normativas_consideradas": ["normativa 1", "normativa 2"],
    "capacidad_maxima_recomendada": número
}}

IMPORTANTE: NO generes planos ASCII ni representaciones visuales de texto. El sistema tiene visualización gráfica."""

        # 5. Llamar a Gemini
        genai.configure(api_key=settings.GEMINI_API_KEY)
        model = genai.GenerativeModel(GEMINI_MODEL)
        
        loop = asyncio.get_event_loop()
        response = await loop.run_in_executor(
            executor,
            lambda: model.generate_content(prompt)
        )
        
        if not response or not response.text:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="No se pudo obtener respuesta de la IA"
            )
        
        # 6. Parsear respuesta
        text = response.text.strip()
        if text.startswith("```json"):
            text = text[7:]
        if text.startswith("```"):
            text = text[3:]
        if text.endswith("```"):
            text = text[:-3]
        
        ai_result = json.loads(text.strip())
        logger.info(f"Respuesta de análisis de espacio IA: {ai_result}")
        
        # 7. Construir respuesta
        return SpaceLayoutResponse(
            es_viable=ai_result.get("es_viable", es_viable),
            mensaje=ai_result.get("viabilidad_detalle", 
                "Espacio viable para la distribución solicitada" if es_viable else 
                "El espacio no es suficiente para los elementos solicitados"),
            area_total=area_total,
            area_utilizable=area_utilizable,
            area_requerida=area_requerida,
            porcentaje_ocupacion=porcentaje_ocupacion,
            distribucion_elementos=ai_result.get("distribucion_optima", elementos_detalle),
            dimensiones_sugeridas=ai_result.get("dimensiones_sugeridas"),
            dimensiones={"largo": request.largo or math.sqrt(area_total * 1.5), "ancho": request.ancho or math.sqrt(area_total / 1.5)},
            recomendaciones=ai_result.get("recomendaciones", []),
            advertencias=ai_result.get("advertencias", []),
            alternativas=ai_result.get("alternativas_si_no_viable", []),
            model_used=GEMINI_MODEL,
            timestamp=datetime.utcnow().isoformat()
        )
        
    except json.JSONDecodeError as e:
        logger.error(f"Error parsing AI space layout response: {e}")
        
        # Respuesta básica sin IA
        return SpaceLayoutResponse(
            es_viable=es_viable,
            mensaje=f"Análisis básico: {'El espacio es suficiente' if es_viable else 'El espacio NO es suficiente'}. Se requieren {area_requerida:.1f} m² y hay {area_utilizable:.1f} m² disponibles.",
            area_total=area_total,
            area_utilizable=area_utilizable,
            area_requerida=area_requerida,
            porcentaje_ocupacion=porcentaje_ocupacion,
            distribucion_elementos=elementos_detalle,
            recomendaciones=[
                f"Ocupación del {porcentaje_ocupacion:.1f}% del espacio utilizable",
                "Se recomienda mantener la ocupación por debajo del 85% para comodidad"
            ] if es_viable else [
                f"Reducir la cantidad de elementos en aproximadamente {((area_requerida - area_utilizable) / area_requerida * 100):.0f}%",
                f"O aumentar el área a mínimo {area_requerida / factor:.0f} m²"
            ],
            advertencias=[] if es_viable else [
                f"Faltan {area_requerida - area_utilizable:.1f} m² para la distribución solicitada"
            ],
            model_used=GEMINI_MODEL,
            timestamp=datetime.utcnow().isoformat()
        )
        
    except Exception as e:
        logger.error(f"Error en analyze-space-layout: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error al analizar la distribución: {str(e)}"
        )


@router.get("/space-reference-data", summary="Obtener datos de referencia de espacios")
async def get_space_reference_data(
    current_user = Depends(get_current_active_user)
):
    """
    Retorna los datos de referencia para cálculos de espacio.
    Útil para que el frontend muestre información de ayuda al usuario.
    """
    return {
        "elementos_referencia": ESPACIO_REFERENCIA,
        "tipos_espacio": [
            {"id": "aula", "nombre": "Aula de clases", "factor_utilizacion": 0.70},
            {"id": "laboratorio", "nombre": "Laboratorio de cómputo", "factor_utilizacion": 0.65},
            {"id": "parqueadero", "nombre": "Parqueadero", "factor_utilizacion": 0.75},
            {"id": "auditorio", "nombre": "Auditorio", "factor_utilizacion": 0.80},
            {"id": "oficina", "nombre": "Oficina", "factor_utilizacion": 0.65},
            {"id": "sala_conferencias", "nombre": "Sala de conferencias", "factor_utilizacion": 0.75},
        ],
        "normativas": {
            "aula": {
                "m2_por_estudiante_minimo": 1.5,
                "ancho_pasillo_minimo": 1.2,
                "distancia_pizarra_primera_fila": 2.0
            },
            "laboratorio": {
                "m2_por_puesto_minimo": 2.0,
                "separacion_equipos": 0.8,
                "ventilacion_requerida": True
            },
            "parqueadero": {
                "ancho_vehiculo_estandar": 2.5,
                "largo_vehiculo_estandar": 5.0,
                "ancho_discapacitado": 3.6,
                "ancho_carril_circulacion": 6.0
            }
        }
    }


# ==================== AGENDAMIENTO MÚLTIPLE DE CLASES ====================

class ClaseRequest(BaseModel):
    """Información de una clase a agendar"""
    semestre: str
    materia: str
    numero_estudiantes: int
    dias_semana: List[str]  # ['Lunes', 'Miércoles', 'Viernes']
    hora_inicio: str  # 'HH:MM'
    hora_fin: str  # 'HH:MM'
    fecha_inicio: str  # 'YYYY-MM-DD'
    fecha_fin: str  # 'YYYY-MM-DD'
    equipamiento_requerido: List[str] = []


class MultiClassSchedulingRequest(BaseModel):
    """Solicitud para agendar múltiples clases"""
    clases: List[ClaseRequest]


class ClaseAgendada(BaseModel):
    """Información de una clase agendada"""
    semestre: str
    materia: str
    numero_estudiantes: int
    espacio_id: int
    espacio_nombre: str
    dias_semana: List[str]
    hora_inicio: str
    hora_fin: str
    fecha_inicio: str
    fecha_fin: str
    reservas_creadas: List[int]  # IDs de las reservas creadas


class MultiClassSchedulingResponse(BaseModel):
    """Respuesta del agendamiento múltiple"""
    success: bool
    message: str
    clases_agendadas: List[ClaseAgendada] = []
    conflictos: List[dict] = []
    analisis_ia: str = ""
    model_used: str = "gemini-2.0-flash"
    timestamp: str = ""


@router.post("/multi-class-scheduling", response_model=MultiClassSchedulingResponse, 
             summary="Agendamiento múltiple de clases con IA")
async def schedule_multiple_classes(
    request: MultiClassSchedulingRequest,
    db: AsyncSession = Depends(get_db),
    current_user = Depends(get_current_active_user)
):
    """
    Agenda múltiples clases simultáneamente usando IA para:
    1. Encontrar el mejor espacio para cada clase según capacidad y equipamiento
    2. Evitar conflictos de horarios y espacios
    3. Optimizar el uso de recursos
    4. Crear automáticamente todas las reservas necesarias
    
    La IA gestiona:
    - Asignación óptima de salones por capacidad
    - Detección y resolución de conflictos de horario
    - Verificación de disponibilidad de equipamiento
    - Distribución eficiente de espacios
    """
    
    if not settings.GEMINI_API_KEY:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="El servicio de IA no está configurado"
        )
    
    if not request.clases:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Debe proporcionar al menos una clase"
        )
    
    try:
        # 1. Obtener todos los espacios disponibles
        all_spaces = await SpaceCRUD.get_all_rooms(db, limit=200)
        available_spaces = [s for s in all_spaces if s["estado"] == "disponible"]
        
        if not available_spaces:
            return MultiClassSchedulingResponse(
                success=False,
                message="No hay espacios disponibles en este momento",
                timestamp=datetime.utcnow().isoformat()
            )
        
        # 2. Preparar información de espacios para la IA
        spaces_info = []
        for space in available_spaces:
            features = space["caracteristicas"] if isinstance(space["caracteristicas"], list) else []
            spaces_info.append({
                "id": space["id"],
                "nombre": space["nombre"],
                "tipo": space["tipo"],
                "capacidad": space["capacidad"],
                "ubicacion": space["ubicacion"] or "No especificada",
                "caracteristicas": features
            })
        
        # 3. Obtener reservas existentes para TODOS los espacios y horarios solicitados
        # Esto permite a la IA evitar asignar espacios ya ocupados
        reservas_existentes = {}
        for clase in request.clases:
            try:
                fecha_inicio = datetime.strptime(clase.fecha_inicio, "%Y-%m-%d").date()
                fecha_fin = datetime.strptime(clase.fecha_fin, "%Y-%m-%d").date()
                
                # Mapeo de días
                dias_map = {
                    'Lunes': 0, 'Martes': 1, 'Miércoles': 2, 
                    'Jueves': 3, 'Viernes': 4, 'Sábado': 5, 'Domingo': 6
                }
                dias_indices = [dias_map[d] for d in clase.dias_semana if d in dias_map]
                
                # Revisar cada día en el rango
                current_date = fecha_inicio
                while current_date <= fecha_fin:
                    if current_date.weekday() in dias_indices:
                        fecha_str = current_date.strftime('%Y-%m-%d')
                        
                        # Verificar TODOS los espacios para este día/hora
                        for space in available_spaces:
                            fecha_inicio_dt = datetime.combine(current_date, 
                                                              datetime.strptime(clase.hora_inicio, "%H:%M").time())
                            fecha_fin_dt = datetime.combine(current_date, 
                                                           datetime.strptime(clase.hora_fin, "%H:%M").time())
                            
                            conflictos = await AssignmentCRUD.check_conflicts(
                                db, space["id"], fecha_inicio_dt, fecha_fin_dt
                            )
                            
                            if conflictos:
                                # Registrar que este espacio está ocupado en este horario
                                if space["id"] not in reservas_existentes:
                                    reservas_existentes[space["id"]] = []
                                
                                reservas_existentes[space["id"]].append({
                                    "fecha": fecha_str,
                                    "hora_inicio": clase.hora_inicio,
                                    "hora_fin": clase.hora_fin,
                                    "dia_semana": list(dias_map.keys())[current_date.weekday()]
                                })
                    
                    current_date += timedelta(days=1)
            except Exception as e:
                logger.warning(f"Error al consultar reservas para {clase.materia}: {e}")
        
        # Agregar información de reservas a los espacios
        for space_info in spaces_info:
            if space_info["id"] in reservas_existentes:
                space_info["reservas_existentes"] = reservas_existentes[space_info["id"]]
            else:
                space_info["reservas_existentes"] = []
        
        # 4. VALIDACIÓN CRÍTICA: Detectar conflictos de semestre
        # Un mismo semestre NO puede tener 2 clases al mismo tiempo
        conflictos_semestre = []
        for i, clase1 in enumerate(request.clases):
            for j, clase2 in enumerate(request.clases):
                if i >= j:  # Evitar comparar la misma clase y duplicados
                    continue
                
                # Verificar si son del mismo semestre
                if clase1.semestre == clase2.semestre:
                    # Verificar si tienen días en común
                    dias_comunes = set(clase1.dias_semana) & set(clase2.dias_semana)
                    
                    if dias_comunes:
                        # Verificar si los horarios se solapan
                        hora1_inicio = datetime.strptime(clase1.hora_inicio, "%H:%M").time()
                        hora1_fin = datetime.strptime(clase1.hora_fin, "%H:%M").time()
                        hora2_inicio = datetime.strptime(clase2.hora_inicio, "%H:%M").time()
                        hora2_fin = datetime.strptime(clase2.hora_fin, "%H:%M").time()
                        
                        # Detectar solapamiento
                        if not (hora1_fin <= hora2_inicio or hora2_fin <= hora1_inicio):
                            conflictos_semestre.append({
                                "tipo": "conflicto_semestre",
                                "descripcion": f"❌ CONFLICTO DE SEMESTRE: {clase1.materia} y {clase2.materia} son del mismo semestre ({clase1.semestre}) y tienen horarios solapados en {', '.join(dias_comunes)} ({clase1.hora_inicio}-{clase1.hora_fin} vs {clase2.hora_inicio}-{clase2.hora_fin})",
                                "semestre": clase1.semestre,
                                "materia1": clase1.materia,
                                "materia2": clase2.materia,
                                "dias_comunes": list(dias_comunes),
                                "horario1": f"{clase1.hora_inicio}-{clase1.hora_fin}",
                                "horario2": f"{clase2.hora_inicio}-{clase2.hora_fin}",
                                "critico": True
                            })
        
        # Si hay conflictos de semestre, retornar error inmediatamente
        if conflictos_semestre:
            return MultiClassSchedulingResponse(
                success=False,
                message=f"❌ Detectados {len(conflictos_semestre)} conflicto(s) de semestre. Un mismo semestre no puede tener clases solapadas en horario.",
                conflictos=conflictos_semestre,
                analisis_ia="No se procesó la solicitud debido a conflictos de semestre detectados.",
                timestamp=datetime.utcnow().isoformat()
            )
        
        # 5. Preparar información de clases
        clases_info = []
        for idx, clase in enumerate(request.clases):
            clases_info.append({
                "indice": idx,
                "semestre": clase.semestre,
                "materia": clase.materia,
                "numero_estudiantes": clase.numero_estudiantes,
                "dias_semana": clase.dias_semana,
                "hora_inicio": clase.hora_inicio,
                "hora_fin": clase.hora_fin,
                "fecha_inicio": clase.fecha_inicio,
                "fecha_fin": clase.fecha_fin,
                "equipamiento_requerido": clase.equipamiento_requerido
            })
        
        # 6. Construir el prompt para la IA
        prompt = f"""Eres un asistente experto en gestión y optimización de horarios universitarios. Tu tarea es asignar espacios óptimos para múltiples clases.

⚠️ IMPORTANTE - CONCEPTOS CLAVE:
- DOS CLASES DIFERENTES pueden tener el MISMO HORARIO si usan ESPACIOS DISTINTOS
- Ejemplo: "Cálculo Integral" y "Ecuaciones Diferenciales" pueden ser Lunes 7-10am si están en AULAS DIFERENTES
- CONFLICTO REAL = Mismo espacio + Mismo día + Mismo horario (solapamiento)
- CONFLICTO FALSO = Mismo día + Mismo horario pero DIFERENTES espacios (esto es VÁLIDO)

🔴🔴🔴 REGLA MÁS IMPORTANTE - LEE ESTO PRIMERO 🔴🔴🔴:
❌ NUNCA asignes el MISMO ESPACIO a DOS CLASES DIFERENTES si tienen HORARIOS SOLAPADOS
- Si Clase A es Lunes 7-10am y Clase B también es Lunes 7-10am → DEBEN tener ESPACIOS DIFERENTES
- Si Clase A es Lunes 7-10am y Clase B es Lunes 8-11am (se solapan 8-10am) → DEBEN tener ESPACIOS DIFERENTES
- ANTES de asignar un espacio, verifica que NO lo hayas asignado ya a otra clase en el mismo horario

🔴 REGLAS CRÍTICAS (ORDEN DE PRIORIDAD):

1. 🚫 VERIFICAR DISPONIBILIDAD ENTRE CLASES NUEVAS:
   - Mantén una lista mental de los espacios que YA asignaste a otras clases de esta misma solicitud
   - Si ya asignaste el Espacio X a la Clase 1 el Lunes 7-10am, NO asignes el Espacio X a la Clase 2 si también es Lunes 7-10am
   - Usa un espacio DIFERENTE para cada clase que tenga horarios solapados

2. 🚫 VERIFICAR DISPONIBILIDAD EN BD:
   - ANTES de asignar, revisa el campo "reservas_existentes" del espacio
   - Si el espacio ya tiene una reserva en el mismo día/hora → ❌ NO ASIGNAR
   - NUNCA asignes un espacio que ya está reservado en ese horario
   - Si un espacio tiene reservas_existentes = [], significa que está LIBRE

3. ✅ VERIFICAR EQUIPAMIENTO:
   - El espacio DEBE tener TODOS los equipos requeridos en "caracteristicas"
   - Si falta aunque sea UN equipo → ❌ NO ASIGNAR
   - Si NO existe ningún espacio con todo el equipamiento → marca "sin_espacio_disponible: true"

4. ⚡ Optimizar capacidad: usa espacios con 60-90% de ocupación

CLASES A AGENDAR:
{json.dumps(clases_info, indent=2, ensure_ascii=False)}

ESPACIOS DISPONIBLES (con reservas existentes):
{json.dumps(spaces_info, indent=2, ensure_ascii=False)}

INSTRUCCIONES PASO A PASO:
1. Crea una lista vacía de "espacios_asignados" para llevar control
2. Para CADA clase (en orden):
   a. Lee "dias_semana", "hora_inicio", "hora_fin"
   b. FILTRA espacios que YA asignaste a otras clases con horarios solapados
   c. FILTRA espacios con "reservas_existentes" que solapen
   d. FILTRA espacios sin el equipamiento requerido
   e. De los espacios restantes, elige el de mejor capacidad (60-90% ocupación)
   f. AGREGA este espacio a tu lista de "espacios_asignados" con su horario
3. Si NO hay espacios disponibles → marca "sin_espacio_disponible: true"

FORMATO DE RESERVAS_EXISTENTES:
- Cada espacio tiene un array "reservas_existentes"
- Si está vacío [] = ESPACIO LIBRE en esos horarios
- Si tiene elementos = ESPACIO OCUPADO en esas fechas/horas específicas

RESPONDE ÚNICAMENTE EN FORMATO JSON:
{{
    "asignaciones": [
        {{
            "clase_indice": <índice de la clase>,
            "espacio_id": <id del espacio asignado o null si no hay>,
            "sin_espacio_disponible": true/false,
            "equipamiento_faltante_en_todos": ["lista de equipos que NO están en ningún espacio"],
            "eficiencia_uso": <porcentaje o null>,
            "razon": "<por qué este espacio o por qué no hay espacio disponible>",
            "advertencias": ["advertencia1 si aplica"]
        }}
    ],
    "conflictos_detectados": [
        {{
            "tipo": "horario" o "capacidad" o "equipamiento" o "sin_espacio",
            "descripcion": "<descripción CLARA del conflicto>",
            "clases_afectadas": [<índices>],
            "espacios_afectados": [<ids de espacios o []>],
            "resuelto": true/false,
            "critico": true/false
        }}
    ],
    "analisis_general": "<análisis completo incluyendo cómo evitaste asignar el mismo espacio a clases solapadas>",
    "recomendaciones": ["recomendación1"]
}}"""

        # 5. Llamar a Gemini
        genai.configure(api_key=settings.GEMINI_API_KEY)
        model = genai.GenerativeModel(GEMINI_MODEL)
        
        loop = asyncio.get_event_loop()
        response = await loop.run_in_executor(
            executor,
            lambda: model.generate_content(prompt)
        )
        
        if not response or not response.text:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="No se pudo obtener respuesta de la IA"
            )
        
        # 6. Parsear respuesta de la IA
        text = response.text.strip()
        if text.startswith("```json"):
            text = text[7:]
        elif text.startswith("```"):
            text = text[3:]
        if text.endswith("```"):
            text = text[:-3]
        
        ai_result = json.loads(text.strip())
        
        # 6.5 VALIDACIÓN CRÍTICA: Detectar cuando la IA asigna el MISMO espacio a clases con horarios solapados
        # Esto es necesario porque la verificación contra la BD no detecta conflictos entre clases NUEVAS
        asignaciones_ia = ai_result.get("asignaciones", [])
        conflictos_espacios_nuevos = []
        
        for i, asig1 in enumerate(asignaciones_ia):
            espacio_id_1 = asig1.get("espacio_id")
            if not espacio_id_1 or asig1.get("sin_espacio_disponible"):
                continue
            
            for j, asig2 in enumerate(asignaciones_ia):
                if i >= j:  # Evitar comparar la misma asignación y duplicados
                    continue
                
                espacio_id_2 = asig2.get("espacio_id")
                if not espacio_id_2 or asig2.get("sin_espacio_disponible"):
                    continue
                
                # ⚠️ CRÍTICO: Verificar si la IA asignó el MISMO espacio a dos clases diferentes
                if espacio_id_1 == espacio_id_2:
                    clase1 = request.clases[asig1["clase_indice"]]
                    clase2 = request.clases[asig2["clase_indice"]]
                    
                    # Verificar si tienen días en común
                    dias_comunes = set(clase1.dias_semana) & set(clase2.dias_semana)
                    
                    if dias_comunes:
                        # Verificar si los horarios se solapan
                        hora1_inicio = datetime.strptime(clase1.hora_inicio, "%H:%M").time()
                        hora1_fin = datetime.strptime(clase1.hora_fin, "%H:%M").time()
                        hora2_inicio = datetime.strptime(clase2.hora_inicio, "%H:%M").time()
                        hora2_fin = datetime.strptime(clase2.hora_fin, "%H:%M").time()
                        
                        # Detectar solapamiento: (inicio1 < fin2) AND (inicio2 < fin1)
                        if hora1_inicio < hora2_fin and hora2_inicio < hora1_fin:
                            # Obtener nombre del espacio
                            espacio_nombre = next(
                                (s["nombre"] for s in available_spaces if s["id"] == espacio_id_1), 
                                f"ID {espacio_id_1}"
                            )
                            
                            conflictos_espacios_nuevos.append({
                                "tipo": "conflicto_espacio_mismo",
                                "descripcion": f"❌ CONFLICTO DE ESPACIO: La IA asignó '{espacio_nombre}' tanto a '{clase1.materia}' ({clase1.semestre}) como a '{clase2.materia}' ({clase2.semestre}) en horarios solapados ({clase1.hora_inicio}-{clase1.hora_fin} vs {clase2.hora_inicio}-{clase2.hora_fin}) los días {', '.join(dias_comunes)}",
                                "espacio_id": espacio_id_1,
                                "espacio_nombre": espacio_nombre,
                                "clase1_indice": asig1["clase_indice"],
                                "clase2_indice": asig2["clase_indice"],
                                "clase1": clase1.materia,
                                "clase2": clase2.materia,
                                "semestre1": clase1.semestre,
                                "semestre2": clase2.semestre,
                                "dias_comunes": list(dias_comunes),
                                "horario1": f"{clase1.hora_inicio}-{clase1.hora_fin}",
                                "horario2": f"{clase2.hora_inicio}-{clase2.hora_fin}",
                                "critico": True
                            })
        
        # 6.6 REASIGNACIÓN AUTOMÁTICA: Si hay conflictos de espacio, intentar reasignar
        if conflictos_espacios_nuevos:
            logger.warning(f"Detectados {len(conflictos_espacios_nuevos)} conflictos de espacio, intentando reasignar...")
            
            # Recopilar los espacios ya usados por cada horario para evitar reasignar al mismo
            espacios_usados_por_horario = {}  # key: "dia-hora_inicio-hora_fin" -> set de espacio_ids
            
            for asig in asignaciones_ia:
                if asig.get("espacio_id") and not asig.get("sin_espacio_disponible"):
                    clase = request.clases[asig["clase_indice"]]
                    for dia in clase.dias_semana:
                        key = f"{dia}-{clase.hora_inicio}-{clase.hora_fin}"
                        if key not in espacios_usados_por_horario:
                            espacios_usados_por_horario[key] = set()
                        espacios_usados_por_horario[key].add(asig["espacio_id"])
            
            # Para cada conflicto, reasignar la segunda clase a otro espacio
            reasignaciones_exitosas = 0
            for conflicto in conflictos_espacios_nuevos:
                clase2_idx = conflicto["clase2_indice"]
                clase2 = request.clases[clase2_idx]
                
                # Buscar un espacio alternativo para clase2
                espacio_alternativo = None
                
                for space in available_spaces:
                    space_id = space["id"]
                    
                    # Verificar que no esté ya asignado en el mismo horario
                    ya_usado = False
                    for dia in clase2.dias_semana:
                        key = f"{dia}-{clase2.hora_inicio}-{clase2.hora_fin}"
                        if key in espacios_usados_por_horario and space_id in espacios_usados_por_horario[key]:
                            ya_usado = True
                            break
                    
                    if ya_usado:
                        continue
                    
                    # Verificar capacidad
                    if space["capacidad"] < clase2.numero_estudiantes:
                        continue
                    
                    # Verificar equipamiento
                    caracteristicas = space.get("caracteristicas", [])
                    equipamiento_ok = all(eq in caracteristicas for eq in clase2.equipamiento_requerido)
                    if not equipamiento_ok and clase2.equipamiento_requerido:
                        continue
                    
                    # Verificar que no tenga reservas existentes que solapen
                    reservas_existentes = space.get("reservas_existentes", [])
                    tiene_conflicto_bd = False
                    for reserva in reservas_existentes:
                        if reserva.get("dia_semana") in clase2.dias_semana:
                            res_inicio = reserva.get("hora_inicio", "00:00")
                            res_fin = reserva.get("hora_fin", "23:59")
                            # Verificar solapamiento
                            if not (clase2.hora_fin <= res_inicio or clase2.hora_inicio >= res_fin):
                                tiene_conflicto_bd = True
                                break
                    
                    if tiene_conflicto_bd:
                        continue
                    
                    # ¡Encontramos un espacio alternativo!
                    espacio_alternativo = space
                    break
                
                if espacio_alternativo:
                    # Actualizar la asignación en ai_result
                    for asig in asignaciones_ia:
                        if asig["clase_indice"] == clase2_idx:
                            old_space_id = asig["espacio_id"]
                            asig["espacio_id"] = espacio_alternativo["id"]
                            asig["razon"] = f"Reasignado automáticamente de espacio {old_space_id} a {espacio_alternativo['nombre']} para evitar conflicto"
                            
                            # Actualizar espacios usados por horario
                            for dia in clase2.dias_semana:
                                key = f"{dia}-{clase2.hora_inicio}-{clase2.hora_fin}"
                                if key not in espacios_usados_por_horario:
                                    espacios_usados_por_horario[key] = set()
                                espacios_usados_por_horario[key].add(espacio_alternativo["id"])
                            
                            logger.info(f"✅ Reasignado '{clase2.materia}' a '{espacio_alternativo['nombre']}'")
                            reasignaciones_exitosas += 1
                            break
            
            # Si pudimos reasignar todos los conflictos, limpiar la lista de conflictos
            if reasignaciones_exitosas == len(conflictos_espacios_nuevos):
                logger.info(f"✅ Todos los {reasignaciones_exitosas} conflictos fueron resueltos mediante reasignación")
                conflictos_espacios_nuevos = []  # Limpiar conflictos resueltos
            else:
                # Solo retornar error si quedaron conflictos sin resolver
                conflictos_sin_resolver = len(conflictos_espacios_nuevos) - reasignaciones_exitosas
                return MultiClassSchedulingResponse(
                    success=False,
                    message=f"❌ No se pudieron resolver {conflictos_sin_resolver} conflicto(s) de espacio. No hay suficientes espacios disponibles con los requisitos necesarios.",
                    conflictos=conflictos_espacios_nuevos,
                    analisis_ia=f"Se resolvieron {reasignaciones_exitosas} conflictos pero quedan {conflictos_sin_resolver} sin resolver. No hay espacios alternativos disponibles con el equipamiento y capacidad requeridos.",
                    timestamp=datetime.utcnow().isoformat()
                )
        
        # 7. Validar conflictos críticos ANTES de crear reservas
        conflictos_criticos = []
        for conflicto_ia in ai_result.get("conflictos_detectados", []):
            if conflicto_ia.get("critico", False) and not conflicto_ia.get("resuelto", False):
                conflictos_criticos.append(conflicto_ia)
        
        # Si hay conflictos críticos no resueltos, NO crear reservas
        if conflictos_criticos:
            return MultiClassSchedulingResponse(
                success=False,
                message=f"No se pudieron agendar las clases debido a {len(conflictos_criticos)} conflicto(s) crítico(s)",
                conflictos=conflictos_criticos,
                analisis_ia=ai_result.get("analisis_general", "Existen conflictos que impiden el agendamiento"),
                timestamp=datetime.utcnow().isoformat()
            )
        
        # 8. Crear reservas para cada clase asignada (solo si no hay conflictos críticos)
        clases_agendadas = []
        conflictos = []
        
        # 🔒 REGISTRO DE RESERVAS CREADAS EN ESTA SOLICITUD
        # Esto previene crear conflictos entre las propias reservas que estamos creando
        reservas_en_esta_solicitud = {}  # key: (espacio_id, fecha_str, hora_inicio, hora_fin) -> clase_materia
        
        for asignacion in ai_result.get("asignaciones", []):
            clase_idx = asignacion["clase_indice"]
            espacio_id = asignacion.get("espacio_id")
            sin_espacio = asignacion.get("sin_espacio_disponible", False)
            
            if clase_idx >= len(request.clases):
                continue
            
            clase = request.clases[clase_idx]
            
            # ❌ CASO 1: La IA reporta que NO hay ningún espacio con el equipamiento requerido
            if sin_espacio or espacio_id is None:
                equipamiento_faltante_global = asignacion.get("equipamiento_faltante_en_todos", clase.equipamiento_requerido)
                
                conflictos.append({
                    "tipo": "sin_espacio_disponible",
                    "descripcion": f"❌ No existe ningún espacio disponible que cumpla con todos los requisitos para {clase.materia}. Equipamiento requerido que NO está disponible en ningún espacio: {', '.join(equipamiento_faltante_global)}",
                    "clase": clase.materia,
                    "semestre": clase.semestre,
                    "equipamiento_requerido": clase.equipamiento_requerido,
                    "equipamiento_faltante_en_todos": equipamiento_faltante_global,
                    "critico": True
                })
                continue  # ❌ NO intentar crear ninguna reserva
            
            espacio = next((s for s in available_spaces if s["id"] == espacio_id), None)
            
            if not espacio:
                conflictos.append({
                    "tipo": "espacio_no_encontrado",
                    "descripcion": f"El espacio ID {espacio_id} no está disponible para {clase.materia}",
                    "clase": clase.materia,
                    "critico": True
                })
                continue
            
            # ✅ VALIDACIÓN CRÍTICA: Verificar que el espacio tenga TODO el equipamiento requerido
            equipamiento_espacio = espacio.get("caracteristicas", [])
            equipamiento_faltante = [eq for eq in clase.equipamiento_requerido if eq not in equipamiento_espacio]
            
            if equipamiento_faltante:
                conflictos.append({
                    "tipo": "equipamiento",
                    "descripcion": f"⚠️ El espacio {espacio['nombre']} no tiene: {', '.join(equipamiento_faltante)} (requerido para {clase.materia})",
                    "clase": clase.materia,
                    "espacio": espacio["nombre"],
                    "equipamiento_faltante": equipamiento_faltante,
                    "critico": True
                })
                continue  # ❌ NO crear reserva si falta equipamiento crítico
            
            # Crear reservas para todos los días de la semana en el rango de fechas
            reservas_ids = []
            try:
                fecha_inicio = datetime.strptime(clase.fecha_inicio, "%Y-%m-%d").date()
                fecha_fin = datetime.strptime(clase.fecha_fin, "%Y-%m-%d").date()
                
                # Mapeo de días en español a índices (0=Lunes, 6=Domingo)
                dias_map = {
                    'Lunes': 0, 'Martes': 1, 'Miércoles': 2, 
                    'Jueves': 3, 'Viernes': 4, 'Sábado': 5, 'Domingo': 6
                }
                dias_indices = [dias_map[d] for d in clase.dias_semana if d in dias_map]
                
                # Iterar sobre cada día en el rango
                current_date = fecha_inicio
                clase_tiene_conflicto = False
                
                while current_date <= fecha_fin:
                    if current_date.weekday() in dias_indices:
                        # Crear reserva para este día
                        fecha_inicio_dt = datetime.combine(current_date, 
                                                          datetime.strptime(clase.hora_inicio, "%H:%M").time())
                        fecha_fin_dt = datetime.combine(current_date, 
                                                       datetime.strptime(clase.hora_fin, "%H:%M").time())
                        
                        fecha_str = current_date.strftime('%Y-%m-%d')
                        
                        # 🔒 VERIFICACIÓN 1: Conflicto con reservas EN ESTA MISMA SOLICITUD
                        clave_reserva = (espacio_id, fecha_str, clase.hora_inicio, clase.hora_fin)
                        if clave_reserva in reservas_en_esta_solicitud:
                            clase_conflicto = reservas_en_esta_solicitud[clave_reserva]
                            conflictos.append({
                                "tipo": "horario_interno",
                                "descripcion": f"⚠️ CONFLICTO INTERNO: {espacio['nombre']} ya fue asignado a '{clase_conflicto}' en esta misma solicitud para el {fecha_str} de {clase.hora_inicio} a {clase.hora_fin}. No se puede también asignar a '{clase.materia}'.",
                                "clase": clase.materia,
                                "fecha": fecha_str,
                                "espacio": espacio['nombre'],
                                "conflicto_con": clase_conflicto,
                                "critico": True
                            })
                            clase_tiene_conflicto = True
                            break  # Salir del bucle de fechas para esta clase
                        
                        # 🔒 VERIFICACIÓN 2: Conflicto con reservas EN LA BASE DE DATOS
                        conflictos_horario = await AssignmentCRUD.check_conflicts(
                            db, espacio_id, fecha_inicio_dt, fecha_fin_dt
                        )
                        
                        if conflictos_horario:
                            # Conflicto REAL: mismo espacio, mismo horario
                            conflictos.append({
                                "tipo": "horario",
                                "descripcion": f"⚠️ CONFLICTO CRÍTICO: {espacio['nombre']} ya está reservado el {fecha_str} de {clase.hora_inicio} a {clase.hora_fin}. No se puede agendar {clase.materia}.",
                                "clase": clase.materia,
                                "fecha": fecha_str,
                                "espacio": espacio['nombre'],
                                "critico": True
                            })
                            clase_tiene_conflicto = True
                            break  # Salir del bucle de fechas para esta clase
                        else:
                            # ✅ Registrar esta reserva como "ocupada" para otras clases en esta solicitud
                            reservas_en_esta_solicitud[clave_reserva] = clase.materia
                            
                            # Crear reserva con estado según el rol del usuario
                            user_role = getattr(current_user, 'rol', 'standard')
                            estado_reserva = "activa" if user_role == "admin" else "pendiente"
                            
                            nueva_reserva = await AssignmentCRUD.create_assignment(
                                db, espacio_id, current_user.id,
                                fecha_inicio_dt, fecha_fin_dt,
                                estado_reserva, "clase",
                                f"{clase.materia} - Semestre {clase.semestre}"
                            )
                            reservas_ids.append(nueva_reserva.id)
                    
                    # Avanzar al siguiente día
                    current_date += timedelta(days=1)
                
                # Solo agregar a clases_agendadas si NO tuvo conflicto
                if not clase_tiene_conflicto and reservas_ids:
                    clases_agendadas.append(ClaseAgendada(
                        semestre=clase.semestre,
                        materia=clase.materia,
                        numero_estudiantes=clase.numero_estudiantes,
                        espacio_id=espacio_id,
                        espacio_nombre=espacio["nombre"],
                        dias_semana=clase.dias_semana,
                        hora_inicio=clase.hora_inicio,
                        hora_fin=clase.hora_fin,
                        fecha_inicio=clase.fecha_inicio,
                        fecha_fin=clase.fecha_fin,
                        reservas_creadas=reservas_ids
                    ))
                
            except Exception as e:
                logger.error(f"Error creando reservas para {clase.materia}: {e}")
                conflictos.append({
                    "tipo": "error_creacion",
                    "descripcion": f"Error al crear reservas para {clase.materia}: {str(e)}",
                    "clase": clase.materia
                })
        
        # Agregar conflictos detectados por la IA (solo los no resueltos)
        for conflicto_ia in ai_result.get("conflictos_detectados", []):
            if not conflicto_ia.get("resuelto", False):
                conflictos.append(conflicto_ia)
        
        # Construir respuesta
        total_clases = len(request.clases)
        clases_exitosas = len(clases_agendadas)
        clases_fallidas = total_clases - clases_exitosas
        
        # Determinar el estado de las reservas según el rol del usuario
        user_role = getattr(current_user, 'rol', 'standard')
        estado_info = ""
        if user_role == "admin":
            estado_info = " (Estado: ACTIVAS - aprobadas automáticamente)"
        else:
            estado_info = " (Estado: PENDIENTES - requieren aprobación del administrador)"
        
        if clases_exitosas == 0:
            success = False
            message = f"❌ No se pudo agendar ninguna clase. {len(conflictos)} conflicto(s) detectado(s)."
        elif clases_fallidas > 0:
            success = True
            message = f"⚠️ Se agendaron {clases_exitosas} de {total_clases} clases{estado_info}. {clases_fallidas} clase(s) con conflictos no fueron agendadas."
        else:
            success = True
            message = f"✅ Se agendaron las {clases_exitosas} clases exitosamente sin conflictos{estado_info}."
        
        return MultiClassSchedulingResponse(
            success=success,
            message=message,
            clases_agendadas=clases_agendadas,
            conflictos=conflictos,
            analisis_ia=ai_result.get("analisis_general", ""),
            timestamp=datetime.utcnow().isoformat()
        )
        
    except json.JSONDecodeError as e:
        logger.error(f"Error parsing JSON response: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Error al procesar la respuesta de IA"
        )
    except Exception as e:
        logger.error(f"Error en multi-class scheduling: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error en el agendamiento múltiple: {str(e)}"
        )

