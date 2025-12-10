import requests
import json

# URL del backend
BASE_URL = "http://localhost:8000"

# Obtener token de prueba (asumiendo que tienes un usuario)
def get_token():
    response = requests.post(
        f"{BASE_URL}/api/v1/auth/login",
        data={
            "username": "admin",
            "password": "admin123"
        }
    )
    if response.status_code == 200:
        return response.json()["access_token"]
    else:
        print(f"Error al obtener token: {response.status_code}")
        print(response.text)
        return None

# Probar chat
def test_chat(token):
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json"
    }
    
    payload = {
        "message": "Busco un aula para 30 personas",
        "context": None,
        "conversation_history": []
    }
    
    response = requests.post(
        f"{BASE_URL}/api/v1/chatbot/chat",
        headers=headers,
        json=payload
    )
    
    if response.status_code == 200:
        data = response.json()
        print("\n" + "="*80)
        print("RESPUESTA DEL CHATBOT")
        print("="*80)
        print(f"\nMensaje: {data.get('response', 'Sin respuesta')}")
        print(f"\nTimestamp: {data.get('timestamp')}")
        if data.get('suggestions'):
            print(f"\nSugerencias: {', '.join(data['suggestions'])}")
    else:
        print(f"\nError: {response.status_code}")
        print(response.text)

if __name__ == "__main__":
    print("Obteniendo token...")
    token = get_token()
    
    if token:
        print("Token obtenido exitosamente")
        print("\nProbando chat...")
        test_chat(token)
    else:
        print("No se pudo obtener el token")
