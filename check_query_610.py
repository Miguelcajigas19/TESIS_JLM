import asyncio
from app.db.session import engine
from sqlalchemy import text

async def test():
    async with engine.begin() as conn:
        # Simular el query CORREGIDO del endpoint get_assignments
        # Ahora usa r.display_name directamente como space_name
        query = text("""
            SELECT a.id, a.room_id, a.resource_id, a.usuario_id, a.fecha_inicio, a.fecha_fin, 
                   a.estado, a.tipo, a.proposito, a.notas, a.created_at, a.updated_at,
                   r.display_name as room_name, r.capacity as room_capacity,
                   r.display_name as space_name,
                   COALESCE(st.name, 'Aula') as space_type
            FROM assignments a
            LEFT JOIN rooms r ON a.room_id = r.id
            LEFT JOIN space_types st ON r.space_type_id = st.id
            WHERE r.display_name LIKE '%610%'
            LIMIT 5
        """)
        
        result = await conn.execute(query)
        rows = result.fetchall()
        
        print("=== Query exacto del endpoint para 610 ===")
        for row in rows:
            print(f"""
ID: {row[0]}
room_id: {row[1]}
room_name (r.display_name): {row[12]}
space_name (COALESCE): {row[14]}
space_type: {row[15]}
estado: {row[6]}
---""")
        
        # Verificar si hay datos en la tabla spaces
        result2 = await conn.execute(text("SELECT id, nombre FROM spaces WHERE id = 2 LIMIT 5"))
        spaces_rows = result2.fetchall()
        print("\n=== Tabla spaces para id=2 (room_id de 610) ===")
        if spaces_rows:
            for sr in spaces_rows:
                print(f"Space ID: {sr[0]}, Nombre: {sr[1]}")
        else:
            print("No hay registros en spaces con id=2")
        
        # Verificar estructura de spaces
        result3 = await conn.execute(text("SELECT id, nombre FROM spaces LIMIT 10"))
        all_spaces = result3.fetchall()
        print("\n=== Primeros 10 espacios en tabla spaces ===")
        for sp in all_spaces:
            print(f"Space ID: {sp[0]}, Nombre: {sp[1]}")

asyncio.run(test())
