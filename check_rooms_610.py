import asyncio
from app.db.session import engine
from sqlalchemy import text

async def test():
    async with engine.begin() as conn:
        # Buscar rooms con 610
        result = await conn.execute(text("""
            SELECT id, display_name, space_code 
            FROM rooms 
            WHERE display_name LIKE '%610%' 
               OR space_code LIKE '%610%' 
            LIMIT 20
        """))
        rows610 = result.fetchall()
        print("=== Salas con 610 ===")
        for row in rows610:
            print(f"ID: {row[0]}, display_name: {row[1]}, space_code: {row[2]}")
        
        # Buscar assignments con room_id que incluyan 610 en el nombre
        result2 = await conn.execute(text("""
            SELECT a.id, a.room_id, r.display_name, a.estado
            FROM assignments a 
            LEFT JOIN rooms r ON a.room_id = r.id
            WHERE r.display_name LIKE '%610%'
            LIMIT 20
        """))
        rows_assign = result2.fetchall()
        print("\n=== Reservas con 610 en el nombre del espacio ===")
        for row in rows_assign:
            print(f"Assignment ID: {row[0]}, room_id: {row[1]}, display_name: {row[2]}, estado: {row[3]}")
        
        # Ver ejemplos de nombres de espacios
        result3 = await conn.execute(text("""
            SELECT id, display_name, space_code 
            FROM rooms 
            ORDER BY display_name 
            LIMIT 50
        """))
        rows_all = result3.fetchall()
        print("\n=== Ejemplo de nombres de espacios (primeros 50) ===")
        for row in rows_all:
            print(f"ID: {row[0]}, display_name: {row[1]}, space_code: {row[2]}")
            
        # Total de rooms
        result4 = await conn.execute(text("SELECT COUNT(*) FROM rooms"))
        total = result4.fetchone()[0]
        print(f"\n=== Total de espacios: {total} ===")

asyncio.run(test())
