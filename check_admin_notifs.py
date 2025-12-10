import pymysql

conn = pymysql.connect(host='localhost', user='root', password='root', database='aulas_pasto')
cursor = conn.cursor()

# Contar notificaciones con user_id=NULL
cursor.execute('SELECT COUNT(*) FROM notifications WHERE user_id IS NULL')
print(f'\n✅ Notificaciones con user_id=NULL (para admins): {cursor.fetchone()[0]}')

# Ver últimas notificaciones para admins
cursor.execute('SELECT id, user_id, titulo FROM notifications WHERE user_id IS NULL ORDER BY id DESC LIMIT 5')
print('\nÚltimas notificaciones para admins:')
for row in cursor.fetchall():
    print(f'  ID: {row[0]}, UserID: {row[1]}, Título: {row[2]}')

conn.close()
