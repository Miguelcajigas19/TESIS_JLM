"""
Test directo de emit_reservation_created
"""
import asyncio
from app.services.webhook_events import emit_reservation_created

async def test():
    print("Probando emit_reservation_created...")
    
    await emit_reservation_created(
        reservation_id=999,
        space_name="Aula Test",
        user_id=2,
        admin_created=False,  # Usuario normal - debe notificar a admins
        fecha_inicio="2025-12-06 10:00:00",
        fecha_fin="2025-12-06 12:00:00"
    )
    
    print("✅ emit_reservation_created completado")
    
    # Esperar un poco para que se guarde
    await asyncio.sleep(1)
    
    # Verificar en BD
    import pymysql
    conn = pymysql.connect(host='localhost', user='root', password='root', database='aulas_pasto')
    cursor = conn.cursor()
    cursor.execute('SELECT COUNT(*) FROM notifications WHERE user_id IS NULL')
    count = cursor.fetchone()[0]
    print(f"\nNotificaciones para admins (user_id=NULL): {count}")
    
    cursor.execute('SELECT id, titulo FROM notifications WHERE user_id IS NULL ORDER BY id DESC LIMIT 3')
    print("Últimas notificaciones para admins:")
    for row in cursor.fetchall():
        print(f"  ID: {row[0]}, Título: {row[1]}")
    
    conn.close()

if __name__ == "__main__":
    asyncio.run(test())
