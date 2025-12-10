"""
Script directo para probar send_admin_notification
"""
import asyncio
from app.services.webhook_events import webhook_service, NotificationPayload

async def test():
    print("Probando send_admin_notification...")
    
    await webhook_service.send_admin_notification(NotificationPayload(
        user_id=0,
        title="🧪 Test Admin Notification",
        message="Esta es una notificación de prueba directa para admins",
        notification_type="info",
        data={"test": True}
    ))
    
    print("✅ Notificación enviada")

if __name__ == "__main__":
    asyncio.run(test())
