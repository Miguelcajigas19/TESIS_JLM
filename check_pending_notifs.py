import pymysql

conn = pymysql.connect(host='localhost', user='root', password='root', database='aulas_pasto')
cursor = conn.cursor()

# Contar notificaciones con user_id=0
cursor.execute('SELECT COUNT(*) FROM notifications WHERE user_id = 0')
print(f'\nNotificaciones con user_id=0 (para admins): {cursor.fetchone()[0]}')

# Contar notificaciones de Reserva Pendiente
cursor.execute('SELECT COUNT(*) FROM notifications WHERE titulo LIKE "%Pendiente%"')
total_pendientes = cursor.fetchone()[0]
print(f'Notificaciones de Reserva Pendiente (total): {total_pendientes}')

# Ver user_ids de notificaciones pendientes
cursor.execute('SELECT id, user_id, titulo FROM notifications WHERE titulo LIKE "%Pendiente%" ORDER BY id DESC')
print(f'\nÚltimas notificaciones de Reserva Pendiente:')
for row in cursor.fetchall():
    print(f'  ID: {row[0]}, UserID: {row[1]}, Título: {row[2]}')

conn.close()
