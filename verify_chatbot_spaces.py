import asyncio
from app.db.session import get_db
from app.db.crud import SpaceCRUD

async def verify_spaces():
    """Verificar los espacios que el chatbot está obteniendo"""
    print("=" * 60)
    print("VERIFICACIÓN DE ESPACIOS PARA EL CHATBOT")
    print("=" * 60)
    
    db = await anext(get_db())
    
    try:
        # Obtener espacios como lo hace el chatbot
        all_spaces = await SpaceCRUD.get_all_rooms(db, limit=100)
        
        print(f"\n✅ Total de espacios obtenidos: {len(all_spaces)}")
        print("\n" + "=" * 60)
        print("PRIMEROS 10 ESPACIOS:")
        print("=" * 60)
        
        for i, space in enumerate(all_spaces[:10]):
            print(f"\n{i+1}. ESPACIO: {space.get('nombre', 'N/A')}")
            print(f"   ID: {space.get('id', 'N/A')}")
            print(f"   Tipo: {space.get('tipo', 'N/A')}")
            print(f"   Capacidad: {space.get('capacidad', 'N/A')} personas")
            print(f"   Ubicación: {space.get('ubicacion', 'N/A')}")
            print(f"   Estado: {space.get('estado', 'N/A')}")
            
            # Verificar características
            caracteristicas = space.get('caracteristicas', [])
            if caracteristicas:
                print(f"   Equipamiento: {', '.join(caracteristicas) if isinstance(caracteristicas, list) else caracteristicas}")
            else:
                print(f"   Equipamiento: Sin equipamiento")
        
        print("\n" + "=" * 60)
        print("RESUMEN POR CAPACIDAD:")
        print("=" * 60)
        
        capacidades = {}
        for space in all_spaces:
            cap = space.get('capacidad', 0)
            capacidades[cap] = capacidades.get(cap, 0) + 1
        
        for cap in sorted(capacidades.keys()):
            print(f"  {cap} personas: {capacidades[cap]} aulas")
        
        print("\n" + "=" * 60)
        print("VERIFICACIÓN DE NOMBRES DE AULAS:")
        print("=" * 60)
        
        # Mostrar algunos nombres para verificar búsqueda
        print("\nEjemplos de nombres de aulas (para búsqueda):")
        for i, space in enumerate(all_spaces[:15]):
            nombre = space.get('nombre', 'N/A')
            print(f"  - {nombre}")
        
        print("\n" + "=" * 60)
        print("PRUEBA DE BÚSQUEDA:")
        print("=" * 60)
        
        # Probar búsqueda de aula específica
        test_searches = ["B102", "B101", "A101", "201"]
        
        for search_term in test_searches:
            found = None
            for space in all_spaces:
                if search_term.lower() in space["nombre"].lower():
                    found = space
                    break
            
            if found:
                print(f"\n✅ '{search_term}' encontrado: {found['nombre']} (ID: {found['id']})")
            else:
                print(f"\n❌ '{search_term}' NO encontrado en los nombres de aulas")
        
    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()
    finally:
        await db.close()

if __name__ == "__main__":
    asyncio.run(verify_spaces())
