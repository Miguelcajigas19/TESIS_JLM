from fastapi import APIRouter, Depends, HTTPException, status, Query, Request
from fastapi.responses import StreamingResponse, JSONResponse
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List, Optional
import asyncio
import json
from datetime import datetime
from jose import jwt, JWTError

from app.db.session import get_db
from app.db.crud import NotificationCRUD, NotificationSettingsCRUD, UserCRUD
from app.schemas.notification import (
    NotificationCreate, NotificationResponse,
    NotificationSettingsBase, NotificationSettingsUpdate, NotificationSettingsResponse
)
from app.api.v1.auth import get_current_active_user, require_role, get_current_user_optional
from app.services.webhook_events import webhook_service
from app.config import settings

router = APIRouter(prefix="/notifications", tags=["Notifications"])


# Helper function to get user from token (for SSE which can't use headers)
async def get_user_from_token(token: str, db: AsyncSession):
    """
    Extraer usuario del token JWT.
    Necesario para SSE que no puede enviar headers.
    """
    try:
        payload = jwt.decode(
            token, 
            settings.SECRET_KEY, 
            algorithms=[settings.ALGORITHM]
        )
        user_id: int = payload.get("sub")
        if user_id is None:
            return None
        
        user = await UserCRUD.get_by_id(db, int(user_id))
        return user
    except JWTError:
        return None


@router.get("", response_model=List[NotificationResponse], summary="Get user notifications")
async def get_notifications(
    skip: int = Query(0, ge=0, description="Number of records to skip"),
    limit: int = Query(50, ge=1, le=100, description="Maximum records to return"),
    unread_only: bool = Query(False, description="Return only unread notifications"),
    db: AsyncSession = Depends(get_db),
    current_user = Depends(get_current_active_user)
):
    """
    Get notifications for the current user.
    
    - **skip**: Number of records to skip (default: 0)
    - **limit**: Maximum number of records to return (default: 50, max: 100)
    - **unread_only**: Filter only unread notifications
    """
    notifications = await NotificationCRUD.get_by_user(db, current_user.id, skip, limit)
    
    if unread_only:
        notifications = [n for n in notifications if not n.leida]
    
    return notifications


@router.post("", response_model=NotificationResponse, status_code=status.HTTP_201_CREATED, summary="Create notification")
async def create_notification(
    notification_data: NotificationCreate,
    db: AsyncSession = Depends(get_db),
    current_user = Depends(require_role(["admin"]))
):
    """
    Create a new notification.
    
    Requires admin role.
    
    - **user_id**: Target user ID
    - **titulo**: Notification title
    - **mensaje**: Notification message
    - **tipo**: Notification type (info, warning, error, success)
    """
    notification = await NotificationCRUD.create(db, **notification_data.model_dump())
    return notification


@router.put("/{notification_id}/read", summary="Mark notification as read")
async def mark_as_read(
    notification_id: int,
    db: AsyncSession = Depends(get_db),
    current_user = Depends(get_current_active_user)
):
    """
    Mark a notification as read.
    
    - **notification_id**: Notification ID to mark as read
    """
    success = await NotificationCRUD.mark_as_read(db, notification_id)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Notification with id {notification_id} not found"
        )
    return {"message": "Notification marked as read"}


@router.get("/settings", response_model=NotificationSettingsResponse, summary="Get notification settings")
async def get_notification_settings(
    db: AsyncSession = Depends(get_db),
    current_user = Depends(get_current_active_user)
):
    """
    Get notification settings for the current user.
    
    Returns the user's notification preferences.
    """
    settings = await NotificationSettingsCRUD.get_by_user(db, current_user.id)
    
    if not settings:
        settings = await NotificationSettingsCRUD.create_or_update(
            db,
            current_user.id,
            email_enabled=True,
            push_enabled=True,
            assignment_alerts=True,
            usage_alerts=True,
            optimization_alerts=True
        )
    
    return settings


@router.put("/settings", response_model=NotificationSettingsResponse, summary="Update notification settings")
async def update_notification_settings(
    settings_data: NotificationSettingsUpdate,
    db: AsyncSession = Depends(get_db),
    current_user = Depends(get_current_active_user)
):
    """
    Update notification settings for the current user.
    
    - **email_enabled**: Enable/disable email notifications
    - **push_enabled**: Enable/disable push notifications
    - **assignment_alerts**: Enable/disable assignment alerts
    - **usage_alerts**: Enable/disable usage alerts
    - **optimization_alerts**: Enable/disable optimization alerts
    """
    update_data = settings_data.model_dump(exclude_unset=True)
    
    if not update_data:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No data provided for update"
        )
    
    settings = await NotificationSettingsCRUD.create_or_update(
        db,
        current_user.id,
        **update_data
    )
    
    return settings


# ============= Endpoints de Webhook/SSE para notificaciones en tiempo real =============

@router.get("/stream", summary="SSE Stream for real-time notifications")
async def notification_stream(
    request: Request,
    token: Optional[str] = Query(None, description="JWT token for authentication"),
    db: AsyncSession = Depends(get_db),
    current_user = Depends(get_current_user_optional)
):
    """
    Server-Sent Events (SSE) endpoint para recibir notificaciones en tiempo real.
    
    Este endpoint mantiene una conexión abierta y envía notificaciones
    cuando ocurren eventos relevantes para el usuario.
    
    Puede autenticarse de dos formas:
    1. Header Authorization: Bearer <token>
    2. Query parameter: ?token=<token>
    
    El cliente debe conectarse usando EventSource:
    ```javascript
    const eventSource = new EventSource('/api/v1/notifications/stream?token=<token>');
    eventSource.onmessage = (event) => {
        const notification = JSON.parse(event.data);
        console.log('Nueva notificación:', notification);
    };
    ```
    """
    import logging
    logger = logging.getLogger(__name__)
    
    logger.info(f"[SSE] Stream request received. Token provided: {bool(token)}, current_user: {current_user}")
    
    # Si se proporciona token por query param, usarlo (para EventSource)
    user = current_user
    if token and not current_user:
        try:
            user = await get_user_from_token(token, db)
            logger.info(f"[SSE] User from token: {user}")
        except Exception as e:
            logger.error(f"[SSE] Error getting user from token: {e}")
            user = None
        
        if not user:
            logger.warning("[SSE] Invalid token provided")
            return JSONResponse(
                status_code=401,
                content={"detail": "Token inválido"},
                headers={"Access-Control-Allow-Origin": "*"}
            )
    
    if not user:
        logger.warning("[SSE] No authentication provided")
        return JSONResponse(
            status_code=401,
            content={"detail": "No autenticado"},
            headers={"Access-Control-Allow-Origin": "*"}
        )
    
    user_id = user.id
    user_role = getattr(user, 'rol', 'standard')
    
    logger.info(f"[SSE] Starting stream for user_id={user_id}, role={user_role}")
    
    # Si es admin, también recibe notificaciones de broadcast (user_id=0)
    is_admin = user_role == 'admin'
    
    async def event_generator():
        # Registrar cliente SSE
        queue = await webhook_service.register_sse_client(user_id)
        admin_queue = None
        
        if is_admin:
            admin_queue = await webhook_service.register_sse_client(0)
        
        try:
            # Enviar evento de conexión establecida
            yield f"data: {json.dumps({'type': 'connected', 'message': 'Conexión SSE establecida', 'user_id': user_id})}\n\n"
            
            while True:
                # Verificar si el cliente se desconectó
                if await request.is_disconnected():
                    break
                
                try:
                    # Esperar notificación del usuario (timeout de 30 segundos para mantener conexión viva)
                    try:
                        notification = await asyncio.wait_for(queue.get(), timeout=30.0)
                        yield f"data: {json.dumps(notification)}\n\n"
                    except asyncio.TimeoutError:
                        # Enviar heartbeat para mantener conexión viva
                        yield f": heartbeat\n\n"
                    
                    # Si es admin, verificar también la cola de admins
                    if admin_queue:
                        try:
                            admin_notification = admin_queue.get_nowait()
                            yield f"data: {json.dumps(admin_notification)}\n\n"
                        except asyncio.QueueEmpty:
                            pass
                            
                except Exception as e:
                    yield f"data: {json.dumps({'type': 'error', 'message': str(e)})}\n\n"
                    
        finally:
            # Limpiar al desconectar
            webhook_service.unregister_sse_client(user_id, queue)
            if admin_queue:
                webhook_service.unregister_sse_client(0, admin_queue)
    
    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
            "Access-Control-Allow-Origin": "*",
            "Access-Control-Allow-Credentials": "true"
        }
    )


@router.get("/realtime", summary="Get real-time notifications (polling)")
async def get_realtime_notifications(
    limit: int = Query(20, ge=1, le=50, description="Maximum notifications to return"),
    db: AsyncSession = Depends(get_db),
    current_user = Depends(get_current_active_user)
):
    """
    Obtener notificaciones en tiempo real mediante polling.
    
    Este endpoint devuelve las notificaciones más recientes de la base de datos.
    Las notificaciones persisten incluso después de reiniciar el servidor.
    
    Para administradores, también incluye notificaciones de sistema (user_id=NULL).
    
    - **limit**: Número máximo de notificaciones a devolver
    """
    from sqlalchemy import select, or_
    from app.db.models import Notification
    
    user_id = current_user.id
    user_role = getattr(current_user, 'rol', 'standard')
    is_admin = user_role == 'admin'
    
    # Query para obtener notificaciones del usuario
    if is_admin:
        # Admins ven sus notificaciones + las de broadcast (user_id=NULL)
        query = select(Notification).where(
            or_(Notification.user_id == user_id, Notification.user_id == None)
        ).order_by(Notification.created_at.desc()).limit(limit)
    else:
        # Usuarios normales solo ven sus propias notificaciones
        query = select(Notification).where(
            Notification.user_id == user_id
        ).order_by(Notification.created_at.desc()).limit(limit)
    
    result = await db.execute(query)
    notifications = result.scalars().all()
    
    # Formatear notificaciones para el frontend
    formatted_notifications = []
    for n in notifications:
        formatted_notifications.append({
            "id": n.id,
            "user_id": n.user_id,
            "title": n.titulo,
            "message": n.mensaje,
            "type": n.tipo,
            "read": n.leida,
            "timestamp": n.created_at.isoformat() if n.created_at else "",
            "data": {
                "for_admins": n.user_id is None
            }
        })
    
    return {
        "notifications": formatted_notifications,
        "count": len(formatted_notifications),
        "is_admin": is_admin
    }


@router.get("/events", summary="Get recent webhook events (admin only)")
async def get_recent_events(
    limit: int = Query(20, ge=1, le=100, description="Maximum events to return"),
    current_user = Depends(require_role(["admin"]))
):
    """
    Obtener eventos webhook recientes del sistema.
    
    Solo disponible para administradores.
    Útil para debug y monitoreo del sistema de notificaciones.
    
    - **limit**: Número máximo de eventos a devolver
    """
    events = webhook_service.get_recent_events(limit)
    return {
        "events": events,
        "count": len(events)
    }


@router.delete("/realtime/clear", summary="Clear user's realtime notifications")
async def clear_realtime_notifications(
    db: AsyncSession = Depends(get_db),
    current_user = Depends(get_current_active_user)
):
    """
    Marcar todas las notificaciones del usuario como leídas.
    
    Esto marca las notificaciones como leídas en la base de datos
    y limpia las notificaciones en memoria.
    """
    from sqlalchemy import update
    from app.db.models import Notification
    
    # Marcar como leídas en la BD
    await db.execute(
        update(Notification)
        .where(Notification.user_id == current_user.id)
        .values(leida=True)
    )
    await db.commit()
    
    # También limpiar en memoria
    webhook_service.clear_user_notifications(current_user.id)
    return {"message": "Notificaciones marcadas como leídas"}


@router.post("/realtime/test", summary="Create test notification (debug)")
async def create_test_notification(
    current_user = Depends(get_current_active_user)
):
    """
    Crear una notificación de prueba para verificar que el sistema funciona.
    
    Esta es una función de debug que crea una notificación directamente
    en el servicio webhook para el usuario actual.
    """
    from app.services.webhook_events import NotificationPayload
    import logging
    
    logger = logging.getLogger(__name__)
    user_id = current_user.id
    user_role = getattr(current_user, 'rol', 'standard')
    
    logger.info(f"[TEST] Creando notificación de prueba para user_id={user_id}, rol={user_role}")
    
    # Crear notificación de prueba para el usuario
    await webhook_service.send_notification(NotificationPayload(
        user_id=user_id,
        title="🧪 Notificación de Prueba",
        message=f"Esta es una notificación de prueba para verificar el sistema. Usuario: {current_user.email}",
        notification_type="info",
        data={"test": True, "timestamp": str(datetime.now())}
    ))
    
    # Si es admin, también crear notificación de admin
    if user_role == 'admin':
        await webhook_service.send_admin_notification(NotificationPayload(
            user_id=0,
            title="🧪 Notificación Admin de Prueba",
            message="Esta es una notificación de admin de prueba.",
            notification_type="info",
            data={"test": True, "for_admins": True}
        ))
    
    return {
        "message": "Notificación de prueba creada",
        "user_id": user_id,
        "user_role": user_role
    }


@router.get("/realtime/debug", summary="Debug notification state")
async def debug_notifications(
    current_user = Depends(get_current_active_user)
):
    """
    Debug: Ver el estado interno del servicio de notificaciones.
    
    Muestra información sobre las notificaciones almacenadas en memoria.
    """
    user_id = current_user.id
    user_role = getattr(current_user, 'rol', 'standard')
    
    user_notifs = webhook_service.get_user_notifications(user_id, limit=50)
    admin_notifs = webhook_service.get_admin_notifications(limit=50) if user_role == 'admin' else []
    
    return {
        "user_id": user_id,
        "user_role": user_role,
        "user_notifications_count": len(user_notifs),
        "admin_notifications_count": len(admin_notifs),
        "user_notifications": user_notifs,
        "admin_notifications": admin_notifs if user_role == 'admin' else "Not admin",
        "all_user_ids_with_notifications": list(webhook_service._user_notifications.keys()),
        "total_admin_notifications": len(webhook_service._admin_notifications)
    }
