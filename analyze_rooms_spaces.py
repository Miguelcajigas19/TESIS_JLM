"""
Script para analizar la relación entre rooms y spaces
"""
import aiomysql
import asyncio

async def analyze_tables():
    conn = await aiomysql.connect(
        host='localhost',
        port=3306,
        user='root',
        password='root',
        db='aulas_pasto'
    )
    
    async with conn.cursor() as cur:
        print("=" * 80)
        print("ANÁLISIS DE TABLAS: rooms vs spaces")
        print("=" * 80)
        
        # 1. Estructura de rooms
        print("\n1. ESTRUCTURA DE LA TABLA 'rooms':")
        print("-" * 80)
        await cur.execute('DESCRIBE rooms')
        rooms_structure = await cur.fetchall()
        for field in rooms_structure:
            print(f"  {field[0]:20} | {field[1]:30} | NULL:{field[2]:3} | Key:{field[3]:3} | Default:{field[4]}")
        
        # 2. Estructura de spaces
        print("\n2. ESTRUCTURA DE LA TABLA 'spaces':")
        print("-" * 80)
        await cur.execute('DESCRIBE spaces')
        spaces_structure = await cur.fetchall()
        for field in spaces_structure:
            print(f"  {field[0]:20} | {field[1]:30} | NULL:{field[2]:3} | Key:{field[3]:3} | Default:{field[4]}")
        
        # 3. Contar registros
        print("\n3. CANTIDAD DE REGISTROS:")
        print("-" * 80)
        await cur.execute('SELECT COUNT(*) FROM rooms')
        rooms_count = (await cur.fetchone())[0]
        print(f"  Rooms: {rooms_count}")
        
        await cur.execute('SELECT COUNT(*) FROM spaces')
        spaces_count = (await cur.fetchone())[0]
        print(f"  Spaces: {spaces_count}")
        
        # 4. Ejemplos de rooms
        print("\n4. EJEMPLOS DE ROOMS (primeros 5):")
        print("-" * 80)
        await cur.execute('SELECT id, space_code, display_name, capacity, space_type_id FROM rooms LIMIT 5')
        rooms = await cur.fetchall()
        for room in rooms:
            print(f"  ID:{room[0]} | Code:{room[1]} | Name:{room[2]} | Cap:{room[3]} | TypeID:{room[4]}")
        
        # 5. Ejemplos de spaces
        print("\n5. EJEMPLOS DE SPACES (primeros 5):")
        print("-" * 80)
        await cur.execute('SELECT id, nombre, tipo, capacidad, estado FROM spaces LIMIT 5')
        spaces = await cur.fetchall()
        if spaces:
            for space in spaces:
                print(f"  ID:{space[0]} | Name:{space[1]} | Type:{space[2]} | Cap:{space[3]} | Estado:{space[4]}")
        else:
            print("  (Tabla vacía)")
        
        # 6. Verificar tablas relacionadas
        print("\n6. TABLAS RELACIONADAS:")
        print("-" * 80)
        await cur.execute("SHOW TABLES LIKE '%room%'")
        room_tables = await cur.fetchall()
        print("  Tablas con 'room':")
        for table in room_tables:
            print(f"    - {table[0]}")
        
        await cur.execute("SHOW TABLES LIKE '%space%'")
        space_tables = await cur.fetchall()
        print("  Tablas con 'space':")
        for table in space_tables:
            print(f"    - {table[0]}")
        
        # 7. Assignments - ¿A qué tabla apunta?
        print("\n7. TABLA ASSIGNMENTS - ¿A QUÉ APUNTA?:")
        print("-" * 80)
        await cur.execute('DESCRIBE assignments')
        assignments_structure = await cur.fetchall()
        for field in assignments_structure:
            if 'room' in field[0] or 'space' in field[0]:
                print(f"  {field[0]:20} | {field[1]:30} | NULL:{field[2]:3} | Key:{field[3]:3}")
        
        # 8. Foreign keys de assignments
        print("\n8. FOREIGN KEYS DE ASSIGNMENTS:")
        print("-" * 80)
        await cur.execute("""
            SELECT 
                CONSTRAINT_NAME,
                COLUMN_NAME,
                REFERENCED_TABLE_NAME,
                REFERENCED_COLUMN_NAME
            FROM information_schema.KEY_COLUMN_USAGE
            WHERE TABLE_NAME = 'assignments'
            AND TABLE_SCHEMA = 'aulas_pasto'
            AND REFERENCED_TABLE_NAME IS NOT NULL
        """)
        fks = await cur.fetchall()
        for fk in fks:
            print(f"  {fk[0]:30} | {fk[1]:15} -> {fk[2]}.{fk[3]}")
        
    conn.close()
    print("\n" + "=" * 80)

asyncio.run(analyze_tables())
