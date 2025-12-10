"""
Script para probar la exportación de reservas a Excel
"""
import requests
import json
from datetime import datetime, timedelta

# URL del endpoint
BASE_URL = "http://localhost:8000"
EXPORT_ENDPOINT = f"{BASE_URL}/api/v1/assignments/export"

# Primero, hacer login para obtener token
LOGIN_ENDPOINT = f"{BASE_URL}/api/v1/auth/login"

# Credenciales de prueba (ajustar según tus datos)
login_data = {
    "username": "admin",
    "password": "admin123"
}

print("1. Haciendo login...")
response = requests.post(LOGIN_ENDPOINT, data=login_data)
if response.status_code == 200:
    token = response.json()["access_token"]
    print(f"✅ Login exitoso. Token obtenido.")
else:
    print(f"❌ Error en login: {response.status_code}")
    print(response.text)
    exit(1)

# Headers con el token
headers = {
    "Authorization": f"Bearer {token}",
    "Content-Type": "application/json"
}

# Prueba 1: Exportar todas las reservas
print("\n2. Exportando TODAS las reservas...")
export_data = {}
response = requests.post(EXPORT_ENDPOINT, json=export_data, headers=headers)

if response.status_code == 200:
    filename = "reservas_todas.xlsx"
    with open(filename, "wb") as f:
        f.write(response.content)
    print(f"✅ Exportación exitosa: {filename}")
else:
    print(f"❌ Error en exportación: {response.status_code}")
    print(response.text)

# Prueba 2: Exportar solo reservas activas
print("\n3. Exportando solo reservas ACTIVAS...")
export_data = {
    "estado": "activo"
}
response = requests.post(EXPORT_ENDPOINT, json=export_data, headers=headers)

if response.status_code == 200:
    filename = "reservas_activas.xlsx"
    with open(filename, "wb") as f:
        f.write(response.content)
    print(f"✅ Exportación exitosa: {filename}")
else:
    print(f"❌ Error en exportación: {response.status_code}")
    print(response.text)

# Prueba 3: Exportar reservas de los últimos 30 días
print("\n4. Exportando reservas de los últimos 30 días...")
fecha_inicio = (datetime.now() - timedelta(days=30)).isoformat()
export_data = {
    "fecha_inicio": fecha_inicio
}
response = requests.post(EXPORT_ENDPOINT, json=export_data, headers=headers)

if response.status_code == 200:
    filename = "reservas_ultimos_30_dias.xlsx"
    with open(filename, "wb") as f:
        f.write(response.content)
    print(f"✅ Exportación exitosa: {filename}")
else:
    print(f"❌ Error en exportación: {response.status_code}")
    print(response.text)

print("\n✅ Pruebas completadas. Verifica los archivos Excel generados.")
