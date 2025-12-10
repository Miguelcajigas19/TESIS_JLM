import asyncio
from sqlalchemy import text
from app.db.session import AsyncSessionLocal

async def check_rooms():
    """Verificar datos completos de rooms"""
    async with AsyncSessionLocal() as db:
        # Consulta para obtener rooms con tipos y recursos
        query = text("""
            SELECT 
                r.id,
                r.display_name,
                r.capacity,
                st.name as tipo_espacio,
                r.space_type_id,
                GROUP_CONCAT(res.nombre SEPARATOR ', ') as recursos
            FROM rooms r
            LEFT JOIN space_types st ON r.space_type_id = st.id
            LEFT JOIN rooms_resources rr ON r.id = rr.room_id
            LEFT JOIN resources res ON rr.resource_id = res.id
            GROUP BY r.id, r.display_name, r.capacity, st.name, r.space_type_id
            ORDER BY r.id
            LIMIT 20
        """)
        
        result = await db.execute(query)
        rooms = result.fetchall()
        
        print("\n" + "="*100)
        print("ROOMS CON CAPACIDAD, TIPO Y RECURSOS")
        print("="*100 + "\n")
        
        for room in rooms:
            print(f"ID: {room[0]}")
            print(f"  Nombre: {room[1]}")
            print(f"  Capacidad: {room[2]}")
            print(f"  Tipo: {room[3] or 'Sin tipo'}")
            print(f"  Type ID: {room[4]}")
            print(f"  Recursos: {room[5] or 'Sin recursos'}")
            print("-" * 80)
        
        # Verificar space_types
        print("\n" + "="*100)
        print("SPACE TYPES DISPONIBLES")
        print("="*100 + "\n")
        
        types_query = text("SELECT id, name, description FROM space_types")
        types_result = await db.execute(types_query)
        types = types_result.fetchall()
        
        for st in types:
            print(f"ID: {st[0]} | Nombre: {st[1]} | Descripción: {st[2]}")
        
        # Verificar recursos disponibles
        print("\n" + "="*100)
        print("RECURSOS DISPONIBLES")
        print("="*100 + "\n")
        
        res_query = text("SELECT id, nombre, tipo, estado FROM resources")
        res_result = await db.execute(res_query)
        resources = res_result.fetchall()
        
        for res in resources:
            print(f"ID: {res[0]} | Nombre: {res[1]} | Tipo: {res[2]} | Estado: {res[3]}")
        
        # Verificar relaciones rooms_resources
        print("\n" + "="*100)
        print("RELACIONES ROOMS-RESOURCES")
        print("="*100 + "\n")
        
        rr_query = text("""
            SELECT 
                rr.id,
                rr.room_id,
                r.display_name,
                rr.resource_id,
                res.nombre,
                rr.cantidad
            FROM rooms_resources rr
            LEFT JOIN rooms r ON rr.room_id = r.id
            LEFT JOIN resources res ON rr.resource_id = res.id
        """)
        rr_result = await db.execute(rr_query)
        relations = rr_result.fetchall()
        
        for rel in relations:
            print(f"Relación ID: {rel[0]}")
            print(f"  Room {rel[1]}: {rel[2]}")
            print(f"  Resource {rel[3]}: {rel[4]}")
            print(f"  Cantidad: {rel[5]}")
            print("-" * 80)

if __name__ == "__main__":
    asyncio.run(check_rooms())
