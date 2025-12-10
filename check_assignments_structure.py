import pymysql

DB_CONFIG = {
    'host': 'localhost',
    'user': 'root',
    'password': 'root',
    'database': 'aulas_pasto',
    'charset': 'utf8mb4'
}

connection = pymysql.connect(**DB_CONFIG)
cursor = connection.cursor()

# Ver estructura de la tabla assignments
cursor.execute("DESCRIBE assignments")
columns = cursor.fetchall()

print("Estructura de la tabla 'assignments':")
print("-" * 60)
for col in columns:
    print(f"Columna: {col[0]:<20} Tipo: {col[1]:<20} Null: {col[2]}")

cursor.close()
connection.close()
