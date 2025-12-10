"""
Script para probar que el chatbot detecta espacios nuevos inmediatamente
"""
import requests
import json

BASE_URL = "http://localhost:8000/api/v1"

# 1. Login como admin
print("=" * 60)
print("PRUEBA: CHATBOT DETECTA ESPACIOS NUEVOS")
print("=" * 60)

print("\n1. Login como admin...")
login_response = requests.post(
    f"{BASE_URL}/auth/login",
    data={
        "username": "admin",
        "password": "admin123"
    }
)
admin_token = login_response.json()["access_token"]
print(f"   ✅ Token admin obtenido")

admin_headers = {"Authorization": f"Bearer {admin_token}"}

# 2. Consultar chatbot ANTES de crear espacio
print("\n2. Consultando chatbot sobre 'Aula TEST-999'...")
chat_response = requests.post(
    f"{BASE_URL}/chatbot/chat",
    headers=admin_headers,
    json={
        "message": "¿Existe el Aula TEST-999?",
        "conversation_history": []
    }
)
print(f"   Respuesta: {chat_response.json()['response'][:100]}...")

# 3. Crear nuevo espacio
print("\n3. Creando nuevo espacio 'Aula TEST-999' via API...")

# Crear el nuevo espacio usando el endpoint de spaces
create_response = requests.post(
    f"{BASE_URL}/spaces",
    headers=admin_headers,
    json={
        "nombre": "Aula TEST-999",
        "tipo": "Aula",
        "capacidad": 30,
        "ubicacion": "Edificio Principal - Piso 1",
        "estado": "disponible",
        "caracteristicas": ["Proyector", "Pizarra"]
    }
)

if create_response.status_code == 201:
    new_space = create_response.json()
    print(f"   ✅ Espacio creado: ID={new_space.get('id', '?')}")
elif create_response.status_code == 400 and "ya existe" in create_response.json().get("detail", ""):
    print(f"   ⚠️  El espacio ya existe")
else:
    print(f"   ❌ Error creando espacio: {create_response.status_code}")
    print(f"      {create_response.json()}")


# 4. Consultar chatbot DESPUÉS de crear espacio (sin reiniciar servidor)
print("\n4. Consultando chatbot nuevamente sobre 'Aula TEST-999'...")
chat_response2 = requests.post(
    f"{BASE_URL}/chatbot/chat",
    headers=admin_headers,
    json={
        "message": "¿Ahora sí existe el Aula TEST-999? Dame información sobre ella",
        "conversation_history": []
    }
)
response_text = chat_response2.json()['response']
print(f"   Respuesta: {response_text[:200]}...")

# 5. Verificar que el chatbot la detectó
if "TEST-999" in response_text:
    print("\n✅ ÉXITO: El chatbot detectó el nuevo espacio inmediatamente!")
else:
    print("\n❌ PROBLEMA: El chatbot NO detectó el nuevo espacio")
    print(f"   Respuesta completa: {response_text}")

print("\n" + "=" * 60)
