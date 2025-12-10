import asyncio
import aiomysql

async def check_recent():
    conn = await aiomysql.connect(
        host='localhost',
        port=3306,
        user='root',
        password='root',
        db='aulas_pasto'
    )
    
    async with conn.cursor(aiomysql.DictCursor) as cursor:
        # Ver últimas 10 reservas
        await cursor.execute("""
            SELECT a.id, a.room_id, a.estado, a.tipo, 
                   DATE(a.fecha_inicio) as fecha, 
                   TIME(a.fecha_inicio) as hora_inicio,
                   TIME(a.fecha_fin) as hora_fin,
                   a.created_at,
                   r.display_name as aula
            FROM assignments a
            LEFT JOIN rooms r ON a.room_id = r.id
            ORDER BY a.created_at DESC 
            LIMIT 10
        """)
        rows = await cursor.fetchall()
        
        print("=" * 100)
        print("ÚLTIMAS 10 RESERVAS (ordenadas por fecha de creación)")
        print("=" * 100)
        for row in rows:
            print(f"ID: {row['id']:3} | Aula: {str(row['aula'])[:30]:30} | Estado: {row['estado']:10} | Tipo: {str(row['tipo'])[:15]:15} | Fecha: {row['fecha']} | Horario: {row['hora_inicio']}-{row['hora_fin']} | Creada: {row['created_at']}")
        
        # Contar por estado
        await cursor.execute("SELECT estado, COUNT(*) as count FROM assignments GROUP BY estado")
        estados = await cursor.fetchall()
        print("\n" + "=" * 50)
        print("RESUMEN POR ESTADO:")
        print("=" * 50)
        for e in estados:
            print(f"  {e['estado']}: {e['count']} reservas")
        
        # Ver reservas tipo chatbot
        await cursor.execute("""
            SELECT COUNT(*) as count FROM assignments 
            WHERE tipo LIKE '%chatbot%'
        """)
        chatbot = await cursor.fetchone()
        print(f"\nReservas creadas por chatbot: {chatbot['count']}")
    
    conn.close()

if __name__ == "__main__":
    asyncio.run(check_recent())
