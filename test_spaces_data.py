import asyncio
import json
from app.db.crud import SpaceCRUD
from app.db.session import AsyncSessionLocal

async def test_spaces():
    """Verificar datos de espacios"""
    async with AsyncSessionLocal() as db:
        print("\n" + "="*80)
        print("PROBANDO: SpaceCRUD.get_all_rooms()")
        print("="*80 + "\n")
        
        rooms = await SpaceCRUD.get_all_rooms(db, limit=10)
        
        print(f"Total de espacios obtenidos: {len(rooms)}\n")
        
        for i, room in enumerate(rooms, 1):
            print(f"{i}. {room['nombre']}")
            print(f"   - ID: {room['id']}")
            print(f"   - Tipo: {room['tipo']}")
            print(f"   - Capacidad: {room['capacidad']} personas")
            print(f"   - Ubicación: {room['ubicacion']}")
            print(f"   - Recursos: {', '.join(room['caracteristicas']) if room['caracteristicas'] else 'Sin recursos'}")
            print(f"   - Estado: {room['estado']}")
            print()

if __name__ == "__main__":
    asyncio.run(test_spaces())
