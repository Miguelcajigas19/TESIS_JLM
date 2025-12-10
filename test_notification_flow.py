"""
Script para probar el flujo de notificaciones cuando un estudiante crea una reserva pendiente.
"""
import requests
import json
from datetime import datetime, timedelta

BASE_URL = "http://localhost:8000/api/v1"

def test_notification_flow():
    print("=" * 60)
    print("PRUEBA DE FLUJO DE NOTIFICACIONES")
    print("=" * 60)
    
    # 1. Login como estudiante
    print("\n1. Login como estudiante...")
    login_data = {"username": "usuario", "password": "usuario123"}
    response = requests.post(f"{BASE_URL}/auth/login", data=login_data)  # Usar data en vez de json
    
    if response.status_code != 200:
        print(f"   ERROR: No se pudo hacer login como estudiante: {response.status_code}")
        print(f"   Respuesta: {response.text}")
        return
    
    student_token = response.json().get("access_token")
    print(f"   OK - Token obtenido: {student_token[:30]}...")
    
    # 2. Crear una reserva como estudiante (debe quedar pendiente)
    print("\n2. Creando reserva como estudiante...")
    
    # Fecha para mañana a las 10:00
    tomorrow = datetime.now() + timedelta(days=1)
    fecha_inicio = tomorrow.replace(hour=10, minute=0, second=0, microsecond=0)
    fecha_fin = tomorrow.replace(hour=12, minute=0, second=0, microsecond=0)
    
    assignment_data = {
        "room_id": 1,
        "resource_id": 1,
        "fecha_inicio": fecha_inicio.isoformat(),
        "fecha_fin": fecha_fin.isoformat(),
        "estado": "activa",  # Esto será sobreescrito a "pendiente" por el backend
        "notas": "Reserva de prueba para notificaciones"
    }
    
    headers = {"Authorization": f"Bearer {student_token}"}
    response = requests.post(f"{BASE_URL}/assignments", json=assignment_data, headers=headers)
    
    print(f"   Status: {response.status_code}")
    if response.status_code == 201:
        reservation = response.json()
        print(f"   OK - Reserva creada: ID={reservation.get('id')}, Estado={reservation.get('estado')}")
        print(f"   Fechas: {reservation.get('fecha_inicio')} - {reservation.get('fecha_fin')}")
    else:
        print(f"   ERROR: {response.text}")
        return
    
    # 3. Login como admin para ver notificaciones
    print("\n3. Login como admin...")
    admin_login = {"username": "admin", "password": "admin123"}
    response = requests.post(f"{BASE_URL}/auth/login", data=admin_login)  # Usar data en vez de json
    
    if response.status_code != 200:
        print(f"   ERROR: No se pudo hacer login como admin: {response.status_code}")
        return
    
    admin_token = response.json().get("access_token")
    print(f"   OK - Token admin obtenido: {admin_token[:30]}...")
    
    # 4. Obtener notificaciones en tiempo real del admin
    print("\n4. Obteniendo notificaciones del admin...")
    headers = {"Authorization": f"Bearer {admin_token}"}
    response = requests.get(f"{BASE_URL}/notifications/realtime", headers=headers)
    
    print(f"   Status: {response.status_code}")
    if response.status_code == 200:
        notifications = response.json()
        print(f"   Notificaciones recibidas: {notifications if isinstance(notifications, int) else len(notifications)}")
        if isinstance(notifications, list):
            for notif in notifications[-5:]:  # Últimas 5
                print(f"   - [{notif.get('timestamp', 'N/A')}] {notif.get('type', 'N/A')}: {notif.get('message', notif.get('title', 'Sin mensaje'))}")
        else:
            print(f"   Respuesta: {notifications}")
    else:
        print(f"   ERROR: {response.text}")
    
    # 5. Verificar notificaciones en la base de datos
    print("\n5. Verificando notificaciones directamente (endpoint de lista)...")
    response = requests.get(f"{BASE_URL}/notifications/", headers=headers)
    
    print(f"   Status: {response.status_code}")
    if response.status_code == 200:
        db_notifications = response.json()
        # Filtrar por user_id = 0 (admin notifications)
        admin_notifs = [n for n in db_notifications if n.get('user_id') == 0]
        print(f"   Notificaciones para admin (user_id=0): {len(admin_notifs)}")
        for notif in admin_notifs[-5:]:
            print(f"   - ID={notif.get('id')}: {notif.get('title')} ({notif.get('type')})")
    else:
        print(f"   ERROR: {response.text}")
    
    print("\n" + "=" * 60)
    print("PRUEBA COMPLETADA")
    print("=" * 60)

if __name__ == "__main__":
    test_notification_flow()
