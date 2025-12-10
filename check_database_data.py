import pymysql
import sys
import getpass

# Solicitar contraseña de forma segura
print("Ingresa la contraseña de MySQL root (deja vacío si no tiene contraseña):")
mysql_password = getpass.getpass("Contraseña: ")

# Configuración de la base de datos
DB_CONFIG = {
    'host': 'localhost',
    'user': 'root',
    'password': mysql_password,
    'database': 'aulas_pasto',
    'charset': 'utf8mb4'
}

def check_database():
    """Verifica si la base de datos contiene datos"""
    print("=" * 70)
    print("VERIFICACIÓN DE DATOS EN LA BASE DE DATOS: aulas_pasto")
    print("=" * 70)
    
    try:
        # Intentar conectar
        print("\n[1] Intentando conectar a la base de datos...")
        connection = pymysql.connect(**DB_CONFIG)
        print("    ✓ Conexión exitosa")
        
        cursor = connection.cursor()
        
        # Verificar que estamos en la BD correcta
        cursor.execute("SELECT DATABASE()")
        db_name = cursor.fetchone()[0]
        print(f"    ✓ Base de datos actual: {db_name}")
        
        # Listar todas las tablas
        print("\n[2] Verificando tablas existentes...")
        cursor.execute("SHOW TABLES")
        tables = cursor.fetchall()
        print(f"    ✓ Total de tablas: {len(tables)}")
        
        if len(tables) == 0:
            print("    ✗ NO HAY TABLAS EN LA BASE DE DATOS")
            return False
        
        print("    Tablas encontradas:")
        for table in tables:
            print(f"      - {table[0]}")
        
        # Contar registros en cada tabla
        print("\n[3] Contando registros en cada tabla...")
        tables_with_data = []
        tables_empty = []
        
        table_names = [
            'campuses', 'blocks', 'floors', 'entornos', 'ambientes', 
            'space_types', 'categories', 'resources', 'rooms', 
            'rooms_resources', 'assignments', 'usuarios'
        ]
        
        for table_name in table_names:
            try:
                cursor.execute(f"SELECT COUNT(*) FROM {table_name}")
                count = cursor.fetchone()[0]
                if count > 0:
                    tables_with_data.append((table_name, count))
                    print(f"    ✓ {table_name}: {count} registros")
                else:
                    tables_empty.append(table_name)
                    print(f"    ✗ {table_name}: 0 registros (VACÍA)")
            except pymysql.err.ProgrammingError:
                print(f"    ⚠ {table_name}: tabla no existe")
        
        # Resumen
        print("\n" + "=" * 70)
        print("RESUMEN")
        print("=" * 70)
        print(f"Tablas con datos: {len(tables_with_data)}")
        print(f"Tablas vacías: {len(tables_empty)}")
        
        if len(tables_with_data) == 0:
            print("\n✗ LA BASE DE DATOS NO CONTIENE DATOS")
            print("   Ejecuta: python scripts/run_sql_file.py scripts/init_db.sql")
            return False
        
        # Mostrar datos de ejemplo de la tabla rooms
        print("\n[4] Muestra de datos en la tabla 'rooms':")
        cursor.execute("""
            SELECT 
                r.id,
                r.space_code,
                r.display_name,
                r.capacity,
                c.name as campus_name
            FROM rooms r
            LEFT JOIN campuses c ON r.campus_id = c.id
            ORDER BY r.id
            LIMIT 10
        """)
        
        rooms = cursor.fetchall()
        if len(rooms) > 0:
            print(f"    Primeras 10 aulas de {len(rooms)} total:")
            for room in rooms:
                print(f"      • ID: {room[0]}, Código: {room[1]}, Nombre: {room[2]}, Capacidad: {room[3]}, Campus: {room[4]}")
            print(f"\n    ✓ LA BASE DE DATOS CONTIENE {len(rooms)} AULAS")
        else:
            print("    ✗ NO HAY DATOS EN LA TABLA ROOMS")
            return False
        
        # Verificar recursos
        print("\n[5] Muestra de datos en la tabla 'resources':")
        cursor.execute("SELECT id, nombre, tipo, estado FROM resources LIMIT 5")
        resources = cursor.fetchall()
        
        if len(resources) > 0:
            print(f"    Primeros recursos:")
            for resource in resources:
                print(f"      • ID: {resource[0]}, Nombre: {resource[1]}, Tipo: {resource[2]}, Estado: {resource[3]}")
        else:
            print("    ⚠ No hay recursos registrados")
        
        cursor.close()
        connection.close()
        
        print("\n" + "=" * 70)
        print("✓ VERIFICACIÓN COMPLETADA: LA BASE DE DATOS CONTIENE DATOS")
        print("=" * 70)
        return True
        
    except pymysql.err.OperationalError as e:
        print(f"\n✗ ERROR DE CONEXIÓN: {e}")
        print("\nPosibles causas:")
        print("  1. MySQL no está corriendo")
        print("  2. Usuario/contraseña incorrectos")
        print("  3. La base de datos 'aulas_pasto' no existe")
        print("\nSoluciones:")
        print("  - Verifica que MySQL esté corriendo")
        print("  - Ejecuta: python scripts/run_sql_file.py scripts/init_db.sql")
        return False
        
    except Exception as e:
        print(f"\n✗ ERROR INESPERADO: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    success = check_database()
    sys.exit(0 if success else 1)
