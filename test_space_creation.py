"""
Test: Crear espacio y verificar que aparece en la lista y en el chatbot
"""
import requests
import time

BASE_URL = "http://localhost:8000/api/v1"

print("=" * 70)
print("TEST: CREAR ESPACIO Y VERIFICAR SINCRONIZACIÓN")
print("=" * 70)

# 1. Login como admin
print("\n1. Login como admin...")
login_response = requests.post(
    f"{BASE_URL}/auth/login",
    data={"username": "admin", "password": "admin123"}
)
token = login_response.json()["access_token"]
headers = {"Authorization": f"Bearer {token}"}
print("   ✅ Token obtenido")

# 2. Contar espacios ANTES
print("\n2. Contando espacios antes de crear...")
spaces_before = requests.get(f"{BASE_URL}/spaces?limit=500", headers=headers).json()
count_before = len(spaces_before)
print(f"   📊 Espacios actuales: {count_before}")

# 3. Crear nuevo espacio único
timestamp = int(time.time())
space_name = f"Laboratorio IA-{timestamp}"
print(f"\n3. Creando nuevo espacio: '{space_name}'...")

create_response = requests.post(
    f"{BASE_URL}/spaces",
    headers=headers,
    json={
        "nombre": space_name,
        "tipo": "Laboratorio",
        "capacidad": 35,
        "ubicacion": "Edificio Innovación - Piso 2",
        "caracteristicas": ["Computadoras", "Proyector", "Internet"]
    }
)

if create_response.status_code == 201:
    new_space = create_response.json()
    print(f"   ✅ Espacio creado exitosamente!")
    print(f"      ID: {new_space.get('id')}")
    print(f"      Nombre: {new_space.get('nombre')}")
    print(f"      Capacidad: {new_space.get('capacidad')}")
else:
    print(f"   ❌ Error: {create_response.status_code}")
    print(f"      {create_response.json()}")
    exit(1)

# 4. Verificar que aparece en GET /spaces
print("\n4. Verificando que aparece en la lista de espacios...")
spaces_after = requests.get(f"{BASE_URL}/spaces?limit=500", headers=headers).json()
count_after = len(spaces_after)

found_in_list = any(s['nombre'] == space_name for s in spaces_after)
print(f"   📊 Espacios después: {count_after} (incremento: +{count_after - count_before})")

if found_in_list:
    print(f"   ✅ El espacio '{space_name}' SÍ aparece en /spaces")
else:
    print(f"   ❌ El espacio '{space_name}' NO aparece en /spaces")

# 5. Verificar que el chatbot lo detecta
print(f"\n5. Preguntando al chatbot sobre '{space_name}'...")
chat_response = requests.post(
    f"{BASE_URL}/chatbot/chat",
    headers=headers,
    json={
        "message": f"¿Existe el espacio {space_name}? Dame información sobre él",
        "conversation_history": []
    }
)

if chat_response.status_code == 200:
    response_text = chat_response.json()['response']
    if space_name in response_text or f"IA-{timestamp}" in response_text:
        print(f"   ✅ El chatbot DETECTÓ el nuevo espacio!")
        print(f"      Respuesta: {response_text[:150]}...")
    else:
        print(f"   ⚠️  El chatbot NO menciona el espacio específicamente")
        print(f"      Respuesta: {response_text[:200]}...")
else:
    print(f"   ❌ Error consultando chatbot: {chat_response.status_code}")

print("\n" + "=" * 70)
print("RESUMEN:")
print(f"  • Espacio creado: {space_name}")
print(f"  • Aparece en /spaces: {'SÍ' if found_in_list else 'NO'}")
print(f"  • Total espacios: {count_before} → {count_after}")
print("=" * 70)
