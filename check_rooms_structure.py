import aiomysql
import asyncio

async def check_rooms_structure():
    conn = await aiomysql.connect(
        host='localhost',
        port=3306,
        user='root',
        password='',
        db='aulas_pasto'
    )
    
    async with conn.cursor() as cur:
        await cur.execute('DESCRIBE rooms')
        rows = await cur.fetchall()
        
        print("Estructura de la tabla rooms:")
        print("=" * 80)
        for r in rows:
            print(f"Campo: {r[0]:20} | Tipo: {r[1]:20} | NULL: {r[2]:5} | Default: {r[4]}")
    
    conn.close()

asyncio.run(check_rooms_structure())
