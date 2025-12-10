import asyncio
from app.db.session import get_db
from app.db.crud import SpaceCRUD

async def test():
    db = await anext(get_db())
    spaces = await SpaceCRUD.get_all_rooms(db, limit=100)
    
    # Buscar aulas con 301
    aulas_301 = [s for s in spaces if '301' in s['nombre']]
    
    print(f"Total aulas encontradas con '301': {len(aulas_301)}")
    for s in aulas_301:
        print(f"\nID: {s['id']}")
        print(f"Nombre completo: [{s['nombre']}]")
        print(f"Nombre en minúsculas: [{s['nombre'].lower()}]")
        
        # Simular el algoritmo de búsqueda
        nombre_completo = s["nombre"].lower()
        search_term = "aula 301"
        search_numbers = ['301']
        
        print(f"\nBuscando: '{search_term}'")
        
        if "-" in nombre_completo:
            partes = nombre_completo.split("-")
            print(f"Partes del nombre: {partes}")
            numero_aula = partes[-1].strip()
            print(f"Número extraído: [{numero_aula}]")
            print(f"Número buscado: [{search_numbers[-1]}]")
            print(f"¿Termina con? {numero_aula.endswith(search_numbers[-1])}")
    
    await db.close()

asyncio.run(test())
