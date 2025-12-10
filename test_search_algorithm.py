"""Script para probar el nuevo algoritmo de búsqueda de aulas"""
import asyncio
from app.db.session import get_db
from app.db.crud import SpaceCRUD

async def test_search_algorithm():
    """Probar el algoritmo de búsqueda de aulas"""
    print("=" * 70)
    print("PRUEBA DEL ALGORITMO DE BÚSQUEDA DE AULAS")
    print("=" * 70)
    
    db = await anext(get_db())
    
    try:
        all_spaces = await SpaceCRUD.get_all_rooms(db, limit=100)
        
        # Casos de prueba
        test_cases = [
            "611",           # Número directo
            "aula 611",      # Con palabra aula
            "510",           # Otro número
            "205",           # Aula en otro piso
            "0702060411",    # Código completo
            "601",           # Otro número
            "Múltiple",      # Por tipo
            "999",           # No existe
        ]
        
        for search_term in test_cases:
            print(f"\n{'=' * 70}")
            print(f"Buscando: '{search_term}'")
            print(f"{'=' * 70}")
            
            # Aplicar el mismo algoritmo que el chatbot (ACTUALIZADO)
            requested_space = None
            search_lower = search_term.lower().strip()
            
            # Extraer solo los números del término de búsqueda
            import re
            search_numbers = re.findall(r'\d+', search_lower)
            
            for space in all_spaces:
                nombre_completo = space["nombre"].lower()
                
                # 1. Búsqueda exacta
                if search_lower == nombre_completo:
                    requested_space = space
                    break
                
                # 2. Búsqueda por número de aula
                if "-" in nombre_completo:
                    partes = nombre_completo.split("-")
                    numero_aula = partes[-1].strip()
                    
                    if search_numbers:
                        search_num = search_numbers[-1]
                        if numero_aula.endswith(search_num):
                            requested_space = space
                            break
                
                # 3. Búsqueda por código completo
                if search_numbers and len(search_numbers[0]) >= 8:
                    codigo_aula = nombre_completo.split("-")[0].strip().replace(" ", "")
                    if search_numbers[0] in codigo_aula:
                        requested_space = space
                        break
                
                # 4. Búsqueda parcial
                if len(search_lower) > 4 and search_lower in nombre_completo:
                    requested_space = space
                    break
            
            if requested_space:
                print(f"✅ ENCONTRADO:")
                print(f"   Nombre completo: {requested_space['nombre']}")
                print(f"   ID: {requested_space['id']}")
                print(f"   Tipo: {requested_space['tipo']}")
                print(f"   Capacidad: {requested_space['capacidad']} personas")
                print(f"   Ubicación: {requested_space['ubicacion']}")
            else:
                print(f"❌ NO ENCONTRADO")
                
                # Mostrar aulas similares por número
                import re
                similar = []
                search_digits = re.findall(r'\d+', search_term)
                
                if search_digits:
                    search_number = search_digits[-1]
                    for space in all_spaces:
                        if search_number in space["nombre"]:
                            similar.append(space)
                
                if similar:
                    print(f"\n   Aulas similares encontradas:")
                    for s in similar[:3]:
                        print(f"   - {s['nombre']}")
        
        print(f"\n{'=' * 70}")
        print("PRUEBA COMPLETADA")
        print(f"{'=' * 70}")
        
    finally:
        await db.close()

if __name__ == "__main__":
    asyncio.run(test_search_algorithm())
