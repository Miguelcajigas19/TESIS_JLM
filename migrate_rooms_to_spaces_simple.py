import pymysql
from datetime import datetime

# Conexión a la base de datos
connection = pymysql.connect(
    host='localhost',
    user='root',
    password='root',
    database='aulas_pasto',
    charset='utf8mb4'
)

try:
    with connection.cursor() as cursor:
        # Verificar cuántas aulas hay en rooms
        cursor.execute("SELECT COUNT(*) FROM rooms")
        room_count = cursor.fetchone()[0]
        print(f"✓ Encontradas {room_count} aulas en la tabla 'rooms'")
        
        # Verificar cuántos espacios hay en spaces
        cursor.execute("SELECT COUNT(*) FROM spaces")
        space_count = cursor.fetchone()[0]
        print(f"✓ Actualmente hay {space_count} registros en la tabla 'spaces'")
        
        if space_count > 0:
            print("\n⚠️ La tabla 'spaces' no está vacía.")
            respuesta = input("¿Deseas limpiarla antes de migrar? (s/n): ")
            if respuesta.lower() == 's':
                cursor.execute("DELETE FROM spaces")
                print("✓ Tabla 'spaces' limpiada")
        
        # Migrar datos de rooms a spaces
        print("\n🔄 Migrando datos de 'rooms' a 'spaces'...")
        
        query = """
        INSERT INTO spaces (nombre, tipo, capacidad, ubicacion, descripcion, estado, created_at, updated_at)
        SELECT 
            nombre,
            'classroom' as tipo,
            capacidad,
            CONCAT('Piso ', floor_id, ' - Bloque ', block_id) as ubicacion,
            CONCAT('Aula ', codigo) as descripcion,
            'disponible' as estado,
            NOW() as created_at,
            NOW() as updated_at
        FROM rooms
        """
        
        cursor.execute(query)
        connection.commit()
        
        # Verificar migración
        cursor.execute("SELECT COUNT(*) FROM spaces")
        new_space_count = cursor.fetchone()[0]
        
        print(f"\n✅ Migración completada!")
        print(f"   • Espacios migrados: {new_space_count}")
        print(f"   • Total en 'spaces': {new_space_count}")
        
        # Mostrar primeros 5 espacios
        print("\n📋 Primeros 5 espacios migrados:")
        cursor.execute("SELECT id, nombre, tipo, capacidad, ubicacion FROM spaces LIMIT 5")
        for row in cursor.fetchall():
            print(f"   • ID: {row[0]}, Nombre: {row[1]}, Tipo: {row[2]}, Capacidad: {row[3]}, Ubicación: {row[4]}")

finally:
    connection.close()
    print("\n✓ Proceso completado")
