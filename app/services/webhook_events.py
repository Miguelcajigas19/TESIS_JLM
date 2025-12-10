"""
Webhook Events Service - Sistema de eventos y notificaciones en tiempo real
Este servicio maneja los eventos del sistema y las notificaciones push.
"""

from typing import Any, Dict, List, Optional, Callable
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
import asyncio
import json
import logging

logger = logging.getLogger(__name__)


class EventType(str, Enum):
    """Tipos de eventos del sistema"""
    # Eventos de reservas
    RESERVATION_CREATED = "reservation.created"
    RESERVATION_APPROVED = "reservation.approved"
    RESERVATION_REJECTED = "reservation.rejected"
    RESERVATION_CANCELLED = "reservation.cancelled"
    RESERVATION_UPDATED = "reservation.updated"
    
    # Eventos de espacios
    SPACE_CREATED = "space.created"
    SPACE_UPDATED = "space.updated"
    SPACE_DELETED = "space.deleted"
    
    # Eventos de usuarios
    USER_REGISTERED = "user.registered"
    USER_UPDATED = "user.updated"


@dataclass
class WebhookEvent:
    """Representa un evento webhook"""
    event_type: EventType
    data: Dict[str, Any]
    timestamp: datetime = field(default_factory=datetime.now)
    event_id: str = field(default_factory=lambda: f"evt_{datetime.now().timestamp()}")
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "event_id": self.event_id,
            "event_type": self.event_type.value,
            "data": self.data,
            "timestamp": self.timestamp.isoformat()
        }
    
    def to_json(self) -> str:
        return json.dumps(self.to_dict(), ensure_ascii=False)


@dataclass
class NotificationPayload:
    """Payload para notificaciones a usuarios"""
    user_id: int
    title: str
    message: str
    notification_type: str  # 'info', 'success', 'warning', 'error'
    data: Optional[Dict[str, Any]] = None
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "user_id": self.user_id,
            "title": self.title,
            "message": self.message,
            "type": self.notification_type,
            "data": self.data or {},
            "timestamp": datetime.now().isoformat()
        }


class WebhookEventService:
    """
    Servicio singleton para manejar eventos webhook y notificaciones.
    Implementa un patrón Publisher-Subscriber para eventos en tiempo real.
    """
    
    _instance: Optional['WebhookEventService'] = None
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance
    
    def __init__(self):
        if self._initialized:
            return
        
        self._initialized = True
        self._subscribers: Dict[EventType, List[Callable]] = {}
        self._notification_queue: asyncio.Queue = asyncio.Queue()
        self._admin_notifications: List[NotificationPayload] = []
        self._user_notifications: Dict[int, List[NotificationPayload]] = {}
        self._event_history: List[WebhookEvent] = []
        self._max_history = 100
        
        # SSE clients conectados (user_id -> queue)
        self._sse_clients: Dict[int, List[asyncio.Queue]] = {}
        
        logger.info("WebhookEventService inicializado")
    
    def subscribe(self, event_type: EventType, callback: Callable):
        """Suscribirse a un tipo de evento"""
        if event_type not in self._subscribers:
            self._subscribers[event_type] = []
        self._subscribers[event_type].append(callback)
        logger.debug(f"Nuevo suscriptor para {event_type.value}")
    
    def unsubscribe(self, event_type: EventType, callback: Callable):
        """Desuscribirse de un tipo de evento"""
        if event_type in self._subscribers:
            self._subscribers[event_type].remove(callback)
    
    async def emit(self, event: WebhookEvent):
        """Emitir un evento a todos los suscriptores"""
        logger.info(f"Emitiendo evento: {event.event_type.value}")
        
        # Guardar en historial
        self._event_history.append(event)
        if len(self._event_history) > self._max_history:
            self._event_history.pop(0)
        
        # Notificar suscriptores
        if event.event_type in self._subscribers:
            for callback in self._subscribers[event.event_type]:
                try:
                    if asyncio.iscoroutinefunction(callback):
                        await callback(event)
                    else:
                        callback(event)
                except Exception as e:
                    logger.error(f"Error en callback de evento: {e}")
    
    async def register_sse_client(self, user_id: int) -> asyncio.Queue:
        """Registrar un cliente SSE para recibir notificaciones en tiempo real"""
        queue: asyncio.Queue = asyncio.Queue()
        if user_id not in self._sse_clients:
            self._sse_clients[user_id] = []
        self._sse_clients[user_id].append(queue)
        logger.info(f"Cliente SSE registrado para usuario {user_id}")
        return queue
    
    def unregister_sse_client(self, user_id: int, queue: asyncio.Queue):
        """Desregistrar un cliente SSE"""
        if user_id in self._sse_clients and queue in self._sse_clients[user_id]:
            self._sse_clients[user_id].remove(queue)
            logger.info(f"Cliente SSE desregistrado para usuario {user_id}")
    
    async def _save_notification_to_db(self, user_id: int, title: str, message: str, notification_type: str = "info"):
        """Guardar notificación en la base de datos para persistencia"""
        try:
            import aiomysql
            from app.config import settings
            
            # Extraer credenciales de DATABASE_URL
            # Formato: mysql+aiomysql://user:password@host:port/database
            db_url = settings.DATABASE_URL.replace('mysql+aiomysql://', '')
            user_pass, host_port_db = db_url.split('@')
            user, password = user_pass.split(':')
            host_port, database = host_port_db.split('/')
            host, port = host_port.split(':') if ':' in host_port else (host_port, '3306')
            
            # Crear conexión directa
            conn = await aiomysql.connect(
                host=host,
                port=int(port),
                user=user,
                password=password,
                db=database
            )
            
            try:
                async with conn.cursor() as cursor:
                    await cursor.execute(
                        "INSERT INTO notifications (user_id, titulo, mensaje, tipo, leida) VALUES (%s, %s, %s, %s, %s)",
                        (user_id, title, message, notification_type, False)
                    )
                    await conn.commit()
                    logger.info(f"[DB] ✅ Notificación guardada en BD para user_id={user_id}: {title}")
            finally:
                conn.close()
        except Exception as e:
            logger.error(f"[DB] ❌ Error guardando notificación en BD: {e}", exc_info=True)
    
    async def send_notification(self, notification: NotificationPayload):
        """Enviar notificación a un usuario específico"""
        user_id = notification.user_id
        
        logger.info(f"[NOTIF] send_notification: user_id={user_id}, title='{notification.title}'")
        
        # Guardar en base de datos para persistencia
        await self._save_notification_to_db(
            user_id=user_id,
            title=notification.title,
            message=notification.message,
            notification_type=notification.notification_type
        )
        
        # También guardar en memoria para SSE en tiempo real
        if user_id not in self._user_notifications:
            self._user_notifications[user_id] = []
        self._user_notifications[user_id].append(notification)
        
        logger.info(f"[NOTIF] Notificación guardada. Total notificaciones para user_id={user_id}: {len(self._user_notifications[user_id])}")
        
        # Limitar a últimas 50 notificaciones por usuario en memoria
        if len(self._user_notifications[user_id]) > 50:
            self._user_notifications[user_id].pop(0)
        
        # Enviar a clientes SSE conectados
        if user_id in self._sse_clients:
            data = notification.to_dict()
            for queue in self._sse_clients[user_id]:
                try:
                    await queue.put(data)
                    logger.info(f"[NOTIF] Enviado via SSE a user_id={user_id}")
                except Exception as e:
                    logger.error(f"Error enviando notificación SSE: {e}")
        
        logger.info(f"[NOTIF] ✅ Notificación completada para user_id={user_id}: {notification.title}")
    
    async def send_admin_notification(self, notification: NotificationPayload):
        """Enviar notificación a todos los administradores"""
        print(f"\n[DEBUG] ===== send_admin_notification INICIO =====")
        print(f"[DEBUG] title='{notification.title}'")
        logger.info(f"[ADMIN_NOTIF] ===== send_admin_notification INICIO =====")
        logger.info(f"[ADMIN_NOTIF] title='{notification.title}', user_id={notification.user_id}")
        
        # Guardar en base de datos con user_id=NULL para indicar que es para admins
        print(f"[DEBUG] Guardando en BD con user_id=NULL...")
        logger.info(f"[ADMIN_NOTIF] Guardando en BD con user_id=NULL (notificación global para admins)")
        await self._save_notification_to_db(
            user_id=None,  # NULL = notificación para todos los admins
            title=notification.title,
            message=notification.message,
            notification_type=notification.notification_type
        )
        print(f"[DEBUG] ✅ Notificación guardada en BD")
        logger.info(f"[ADMIN_NOTIF] Notificación guardada en BD")
        
        self._admin_notifications.append(notification)
        if len(self._admin_notifications) > 100:
            self._admin_notifications.pop(0)
        
        logger.info(f"[ADMIN_NOTIF] Total notificaciones admin en memoria: {len(self._admin_notifications)}")
        
        # En un sistema real, aquí obtendríamos todos los admin IDs de la BD
        # Por ahora, enviamos al user_id 0 que representa a todos los admins
        notification.data = notification.data or {}
        notification.data["for_admins"] = True
        
        # Enviar a todos los clientes SSE con role admin (user_id = 0 es broadcast a admins)
        if 0 in self._sse_clients:
            data = notification.to_dict()
            for queue in self._sse_clients[0]:
                try:
                    await queue.put(data)
                    logger.info(f"[ADMIN_NOTIF] Enviado via SSE a admins")
                except Exception as e:
                    logger.error(f"Error enviando notificación SSE a admin: {e}")
        
        logger.info(f"[ADMIN_NOTIF] ===== send_admin_notification FIN ===== {notification.title}")

    
    def get_user_notifications(self, user_id: int, limit: int = 20) -> List[Dict]:
        """Obtener notificaciones de un usuario"""
        notifications = self._user_notifications.get(user_id, [])
        logger.info(f"[GET_NOTIF] get_user_notifications: user_id={user_id}, encontradas={len(notifications)}")
        logger.info(f"[GET_NOTIF] IDs de usuarios con notificaciones: {list(self._user_notifications.keys())}")
        return [n.to_dict() for n in notifications[-limit:]]
    
    def get_admin_notifications(self, limit: int = 20) -> List[Dict]:
        """Obtener notificaciones para administradores"""
        logger.info(f"[GET_NOTIF] get_admin_notifications: encontradas={len(self._admin_notifications)}")
        return [n.to_dict() for n in self._admin_notifications[-limit:]]
    
    def get_recent_events(self, limit: int = 20) -> List[Dict]:
        """Obtener eventos recientes"""
        return [e.to_dict() for e in self._event_history[-limit:]]
    
    def clear_user_notifications(self, user_id: int):
        """Limpiar notificaciones de un usuario"""
        self._user_notifications[user_id] = []


# Instancia singleton
webhook_service = WebhookEventService()


# ============= Funciones de utilidad para emitir eventos =============

async def emit_reservation_created(
    reservation_id: int,
    space_name: str,
    user_id: int,
    admin_created: bool,
    fecha_inicio: str,
    fecha_fin: str
):
    """Emitir evento cuando se crea una reserva"""
    logger.info(f"[EMIT] ========== emit_reservation_created INICIO ==========")
    logger.info(f"[EMIT] reservation_id={reservation_id}, user_id={user_id}, admin_created={admin_created}")
    
    event = WebhookEvent(
        event_type=EventType.RESERVATION_CREATED,
        data={
            "reservation_id": reservation_id,
            "space_name": space_name,
            "user_id": user_id,
            "admin_created": admin_created,
            "fecha_inicio": fecha_inicio,
            "fecha_fin": fecha_fin
        }
    )
    await webhook_service.emit(event)
    
    if admin_created:
        # Admin creó la reserva - notificar al usuario
        print(f"[DEBUG] Admin creó reserva, notificando al usuario {user_id}")
        logger.info(f"[EMIT] Admin creó reserva, notificando al usuario {user_id}")
        await webhook_service.send_notification(NotificationPayload(
            user_id=user_id,
            title="✅ Reserva Confirmada",
            message=f"Tu reserva en '{space_name}' ha sido creada y aprobada automáticamente.",
            notification_type="success",
            data={"reservation_id": reservation_id, "space_name": space_name, "estado": "activa"}
        ))
    else:
        # Usuario creó la reserva - notificar a admins
        print(f"\n\n[DEBUG] >>>>>>> USUARIO CREÓ RESERVA <<<<<<<")
        print(f"[DEBUG] user_id={user_id}, reservation_id={reservation_id}, space_name={space_name}")
        print(f"[DEBUG] Llamando a send_admin_notification...")
        logger.info(f"[EMIT] >>> Usuario {user_id} creó reserva, NOTIFICANDO A ADMINS <<<")
        logger.info(f"[EMIT] Llamando a send_admin_notification...")
        try:
            result = await webhook_service.send_admin_notification(NotificationPayload(
                user_id=None,  # NULL = broadcast a admins
                title="📋 Nueva Reserva Pendiente",
                message=f"Nueva solicitud de reserva para '{space_name}' requiere aprobación.",
                notification_type="info",
                data={"reservation_id": reservation_id, "space_name": space_name, "estado": "pendiente"}
            ))
            print(f"[DEBUG] ✅ send_admin_notification COMPLETADO (result={result})")
            logger.info(f"[EMIT] ✅ send_admin_notification COMPLETADO (result={result})")
        except Exception as e:
            print(f"[DEBUG] ❌ ERROR en send_admin_notification: {e}")
            logger.error(f"[EMIT] ❌ ERROR en send_admin_notification: {e}", exc_info=True)
            # Escribir a archivo también
            with open("c:/Users/MIGUEL/Desktop/TESIS-main/notif_error.txt", "a") as f:
                import traceback
                f.write(f"\n\n=== ERROR {fecha_inicio} ===\n")
                f.write(traceback.format_exc())
        
        # Notificar al usuario que su reserva está pendiente
        print(f"[DEBUG] Notificando al usuario {user_id} que su reserva está pendiente")
        logger.info(f"[EMIT] Notificando al usuario {user_id} que su reserva está pendiente")
        await webhook_service.send_notification(NotificationPayload(
            user_id=user_id,
            title="⏳ Reserva Pendiente",
            message=f"Tu solicitud de reserva para '{space_name}' está pendiente de aprobación.",
            notification_type="info",
            data={"reservation_id": reservation_id, "space_name": space_name, "estado": "pendiente"}
        ))
    
    logger.info(f"[EMIT] ========== emit_reservation_created FIN ==========")


async def emit_reservation_approved(
    reservation_id: int,
    space_name: str,
    user_id: int,
    fecha_inicio: str,
    fecha_fin: str
):
    """Emitir evento cuando se aprueba una reserva"""
    event = WebhookEvent(
        event_type=EventType.RESERVATION_APPROVED,
        data={
            "reservation_id": reservation_id,
            "space_name": space_name,
            "user_id": user_id,
            "fecha_inicio": fecha_inicio,
            "fecha_fin": fecha_fin
        }
    )
    await webhook_service.emit(event)
    
    # Notificar al usuario que su reserva fue aprobada
    await webhook_service.send_notification(NotificationPayload(
        user_id=user_id,
        title="✅ Reserva Aprobada",
        message=f"¡Excelente! Tu reserva en '{space_name}' ha sido aprobada.",
        notification_type="success",
        data={"reservation_id": reservation_id, "space_name": space_name, "estado": "activa"}
    ))


async def emit_reservation_rejected(
    reservation_id: int,
    space_name: str,
    user_id: int,
    reason: Optional[str] = None
):
    """Emitir evento cuando se rechaza una reserva"""
    event = WebhookEvent(
        event_type=EventType.RESERVATION_REJECTED,
        data={
            "reservation_id": reservation_id,
            "space_name": space_name,
            "user_id": user_id,
            "reason": reason
        }
    )
    await webhook_service.emit(event)
    
    # Notificar al usuario que su reserva fue rechazada
    message = f"Tu reserva en '{space_name}' ha sido rechazada."
    if reason:
        message += f" Motivo: {reason}"
    
    await webhook_service.send_notification(NotificationPayload(
        user_id=user_id,
        title="❌ Reserva Rechazada",
        message=message,
        notification_type="warning",
        data={"reservation_id": reservation_id, "space_name": space_name, "estado": "rechazado"}
    ))


async def emit_reservation_cancelled(
    reservation_id: int,
    space_name: str,
    user_id: int,
    cancelled_by_admin: bool = False
):
    """Emitir evento cuando se cancela una reserva"""
    event = WebhookEvent(
        event_type=EventType.RESERVATION_CANCELLED,
        data={
            "reservation_id": reservation_id,
            "space_name": space_name,
            "user_id": user_id,
            "cancelled_by_admin": cancelled_by_admin
        }
    )
    await webhook_service.emit(event)
    
    if cancelled_by_admin:
        await webhook_service.send_notification(NotificationPayload(
            user_id=user_id,
            title="🚫 Reserva Cancelada",
            message=f"Tu reserva en '{space_name}' ha sido cancelada por un administrador.",
            notification_type="warning",
            data={"reservation_id": reservation_id, "space_name": space_name, "estado": "cancelado"}
        ))
    else:
        # El propio usuario canceló - notificar a admins solo si estaba activa
        await webhook_service.send_admin_notification(NotificationPayload(
            user_id=0,
            title="📝 Reserva Cancelada",
            message=f"El usuario canceló su reserva en '{space_name}'.",
            notification_type="info",
            data={"reservation_id": reservation_id, "space_name": space_name, "estado": "cancelado"}
        ))
