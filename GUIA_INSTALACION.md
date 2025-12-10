# 📚 Guía Completa de Instalación y Uso - SpaceIQ

## Sistema de Gestión Inteligente de Espacios Físicos

Esta guía te llevará paso a paso desde cero hasta tener el sistema funcionando completamente.

---

## 📋 Índice

1. [Requisitos Previos](#1-requisitos-previos)
2. [Descargar el Proyecto](#2-descargar-el-proyecto)
3. [Configurar Backend (Python/FastAPI)](#3-configurar-backend-pythonfastapi)
4. [Configurar Base de Datos MySQL](#4-configurar-base-de-datos-mysql)
5. [Configurar Frontend (React/Vite)](#5-configurar-frontend-reactvite)
6. [Ejecutar el Sistema Completo](#6-ejecutar-el-sistema-completo)
7. [Verificar la Instalación](#7-verificar-la-instalación)
8. [Uso del Sistema](#8-uso-del-sistema)
9. [Solución de Problemas](#9-solución-de-problemas)

---

## 1. Requisitos Previos

### Software necesario:

| Software | Versión Mínima | Descarga |
|----------|---------------|----------|
| **Python** | 3.11+ | [python.org](https://www.python.org/downloads/) |
| **Node.js** | 18+ | [nodejs.org](https://nodejs.org/) |
| **MySQL** | 8.0+ | [mysql.com](https://dev.mysql.com/downloads/installer/) |
| **Git** | 2.0+ | [git-scm.com](https://git-scm.com/downloads) |

### Verificar instalaciones:

```bash
# Verificar Python
python --version
# Debe mostrar: Python 3.11.x o superior

# Verificar Node.js
node --version
# Debe mostrar: v18.x.x o superior

# Verificar npm
npm --version
# Debe mostrar: 9.x.x o superior

# Verificar MySQL
mysql --version
# Debe mostrar: mysql Ver 8.x.x

# Verificar Git
git --version
# Debe mostrar: git version 2.x.x
```

### Obtener API Key de Google Gemini (para IA):

1. Ve a [Google AI Studio](https://makersuite.google.com/app/apikey)
2. Inicia sesión con tu cuenta de Google
3. Click en "Create API Key"
4. Copia y guarda la API Key generada

---

## 2. Descargar el Proyecto

### Opción A: Clonar desde GitHub (si hay repositorio)

```bash
# Navegar a la carpeta donde quieres el proyecto
cd C:\Users\TU_USUARIO\Desktop

# Clonar el repositorio
git clone https://github.com/TU_USUARIO/TESIS.git

# Entrar a la carpeta del proyecto
cd TESIS
```

### Opción B: Descargar ZIP

1. Ve al repositorio en GitHub
2. Click en el botón verde "Code"
3. Click en "Download ZIP"
4. Extrae el ZIP en tu escritorio
5. Renombra la carpeta a `TESIS-main`

### Opción C: Si ya tienes el proyecto

```bash
# Navegar al proyecto existente
cd C:\Users\MIGUEL\Desktop\TESIS-main
```

---

## 3. Configurar Backend (Python/FastAPI)

### Paso 3.1: Crear entorno virtual

```bash
# Asegúrate de estar en la raíz del proyecto
cd C:\Users\MIGUEL\Desktop\TESIS-main

# Crear entorno virtual
python -m venv .venv

# Activar entorno virtual (Windows CMD)
.venv\Scripts\activate

# Activar entorno virtual (Windows PowerShell)
.venv\Scripts\Activate.ps1

# Activar entorno virtual (Linux/Mac)
source .venv/bin/activate
```

> ✅ Sabrás que está activado cuando veas `(.venv)` al inicio de tu línea de comandos

### Paso 3.2: Instalar dependencias Python

```bash
# Actualizar pip
python -m pip install --upgrade pip

# Instalar todas las dependencias
pip install -r requirements.txt
```

### Paso 3.3: Crear archivo de configuración `.env`

Crea un archivo llamado `.env` en la raíz del proyecto con el siguiente contenido:

```env
# ================================
# CONFIGURACIÓN DE BASE DE DATOS
# ================================
DATABASE_URL=mysql+aiomysql://root:TU_PASSWORD_MYSQL@localhost:3306/aulas_pasto

# ================================
# SEGURIDAD JWT
# ================================
SECRET_KEY=tu-clave-secreta-super-segura-cambiala-en-produccion-12345
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30
REFRESH_TOKEN_EXPIRE_DAYS=7

# ================================
# GOOGLE GEMINI AI
# ================================
GEMINI_API_KEY=TU_API_KEY_DE_GOOGLE_GEMINI_AQUI

# ================================
# APLICACIÓN
# ================================
APP_NAME=Sistema de Gestión Inteligente de Espacios Físicos
DEBUG=True
```

> ⚠️ **IMPORTANTE**: Reemplaza:
> - `TU_PASSWORD_MYSQL` con tu contraseña de MySQL
> - `TU_API_KEY_DE_GOOGLE_GEMINI_AQUI` con tu API Key de Gemini

---

## 4. Configurar Base de Datos MySQL

### Paso 4.1: Iniciar MySQL

```bash
# Windows - Iniciar servicio MySQL
net start mysql

# O desde MySQL Workbench o XAMPP
```

### Paso 4.2: Crear la base de datos

Abre MySQL Workbench o usa la terminal:

```bash
# Conectar a MySQL
mysql -u root -p
# Ingresa tu contraseña cuando te la pida
```

Una vez dentro de MySQL:

```sql
-- Crear la base de datos
CREATE DATABASE IF NOT EXISTS aulas_pasto CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

-- Verificar que se creó
SHOW DATABASES;

-- Salir de MySQL
EXIT;
```

### Paso 4.3: Ejecutar el script de inicialización

```bash
# Asegúrate de estar en la raíz del proyecto con el entorno virtual activado
cd C:\Users\MIGUEL\Desktop\TESIS-main

# Ejecutar script de inicialización
python scripts/run_sql_file.py
```

Si el script no funciona, puedes ejecutar directamente:

```bash
mysql -u root -p aulas_pasto < scripts/init_db.sql
```

### Paso 4.4: Verificar las tablas

```bash
python scripts/check_mysql_tables.py
```

O directamente en MySQL:

```sql
USE aulas_pasto;
SHOW TABLES;
-- Deberías ver 11+ tablas
```

### Paso 4.5: Ejecutar migraciones de Alembic

```bash
python -m alembic -c alembic.ini upgrade head
```

---

## 5. Configurar Frontend (React/Vite)

### Paso 5.1: Navegar a la carpeta del frontend

```bash
cd C:\Users\MIGUEL\Desktop\TESIS-main\Front-API-main
```

### Paso 5.2: Instalar dependencias de Node.js

```bash
# Instalar todas las dependencias
npm install
```

### Paso 5.3: Configurar la URL del Backend

Verifica que el archivo `src/services/api.ts` tenga la URL correcta:

```typescript
// La URL base debe apuntar al backend
const API_BASE_URL = 'http://localhost:5000';
```

---

## 6. Ejecutar el Sistema Completo

### Método 1: Usando scripts de inicio (Recomendado)

#### Terminal 1 - Backend:

```bash
cd C:\Users\MIGUEL\Desktop\TESIS-main

# Activar entorno virtual
.venv\Scripts\activate

# Iniciar backend
python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 5000
```

#### Terminal 2 - Frontend:

```bash
cd C:\Users\MIGUEL\Desktop\TESIS-main\Front-API-main

# Iniciar frontend
npm run dev
```

### Método 2: Usando el archivo batch (Windows)

```bash
cd C:\Users\MIGUEL\Desktop\TESIS-main

# Ejecutar script de inicio
start_system.bat
```

---

## 7. Verificar la Instalación

### URLs del sistema:

| Componente | URL | Descripción |
|------------|-----|-------------|
| **Frontend** | http://localhost:5173 | Aplicación React |
| **Backend API** | http://localhost:5000 | API FastAPI |
| **Swagger Docs** | http://localhost:5000/docs | Documentación interactiva |
| **ReDoc** | http://localhost:5000/redoc | Documentación alternativa |

### Verificar Backend:

1. Abre http://localhost:5000/docs
2. Deberías ver la documentación Swagger de la API
3. Prueba el endpoint `GET /api/v1/spaces/` para verificar conexión a BD

### Verificar Frontend:

1. Abre http://localhost:5173
2. Deberías ver la pantalla de login
3. El sistema debería cargar sin errores

---

## 8. Uso del Sistema

### 8.1 Crear usuario inicial

Desde Swagger (http://localhost:5000/docs):

1. Encuentra el endpoint `POST /api/v1/auth/register`
2. Click en "Try it out"
3. Ingresa los datos:

```json
{
  "email": "admin@universidad.edu.co",
  "password": "Admin123!",
  "name": "Administrador",
  "role": "admin"
}
```

4. Click en "Execute"

### 8.2 Iniciar sesión

1. Ve a http://localhost:5173
2. Ingresa:
   - **Email**: admin@universidad.edu.co
   - **Password**: Admin123!
3. Click en "Iniciar Sesión"

### 8.3 Funcionalidades principales

| Sección | Descripción |
|---------|-------------|
| **Dashboard** | Vista general con métricas y estadísticas |
| **Espacios** | Gestión de aulas y espacios físicos |
| **Reservaciones** | Crear y gestionar reservas de espacios |
| **Asistente IA** | Reservas inteligentes y diseño de espacios |
| **Chatbot** | Consultas en lenguaje natural |
| **Configuración** | Modo oscuro e idioma |

### 8.4 Características especiales

#### Modo Oscuro:
1. Click en tu foto de perfil (esquina superior derecha)
2. Selecciona "Configuración"
3. Activa el toggle de "Modo Oscuro"

#### Reserva con IA:
1. Ve a "Asistente IA" en el menú lateral
2. Selecciona "Reserva Inteligente"
3. Describe lo que necesitas en lenguaje natural
4. La IA encontrará el mejor espacio disponible

#### Chatbot:
1. Click en el icono de chatbot en el menú lateral
2. Escribe preguntas como:
   - "¿Qué aulas tienen proyector?"
   - "Muéstrame espacios disponibles para 30 personas"
   - "¿Cuál es el aula más grande?"

---

## 9. Solución de Problemas

### Error: "No module named 'app'"

```bash
# Solución: Asegúrate de estar en la raíz del proyecto
cd C:\Users\MIGUEL\Desktop\TESIS-main
set PYTHONPATH=%PYTHONPATH%;%CD%
```

### Error: "Access denied for user 'root'@'localhost'"

```bash
# Solución: Verifica tu contraseña de MySQL en el archivo .env
# DATABASE_URL=mysql+aiomysql://root:TU_PASSWORD@localhost:3306/aulas_pasto
```

### Error: "Can't connect to MySQL server"

```bash
# Solución 1: Verificar que MySQL está corriendo
net start mysql

# Solución 2: Verificar puerto (debe ser 3306)
netstat -an | findstr 3306
```

### Error: "CORS policy" en el navegador

El backend ya tiene CORS configurado. Si aún tienes problemas:

1. Verifica que el backend corre en puerto 5000
2. Verifica que el frontend corre en puerto 5173
3. Limpia la caché del navegador

### Error: "npm install" falla

```bash
# Solución: Limpiar caché de npm
npm cache clean --force
rd /s /q node_modules
del package-lock.json
npm install
```

### Error: "Gemini API Key invalid"

1. Verifica que la API Key está correcta en `.env`
2. Asegúrate de que no hay espacios extra
3. Verifica que la API Key está activa en Google AI Studio

### El frontend no carga datos

1. Verifica que el backend está corriendo (http://localhost:5000/docs)
2. Abre la consola del navegador (F12) y revisa errores
3. Verifica la conexión a la base de datos

---

## 📞 Resumen de Comandos

```bash
# === BACKEND ===
cd C:\Users\MIGUEL\Desktop\TESIS-main
.venv\Scripts\activate
python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 5000

# === FRONTEND ===
cd C:\Users\MIGUEL\Desktop\TESIS-main\Front-API-main
npm run dev

# === BASE DE DATOS ===
mysql -u root -p
CREATE DATABASE aulas_pasto;
python scripts/run_sql_file.py
python -m alembic -c alembic.ini upgrade head

# === TESTS ===
pytest tests/ -v
```

---

## 🎉 ¡Listo!

Si seguiste todos los pasos, deberías tener:

- ✅ Backend corriendo en http://localhost:5000
- ✅ Frontend corriendo en http://localhost:5173
- ✅ Base de datos MySQL con 51 aulas
- ✅ Documentación API en http://localhost:5000/docs
- ✅ Sistema completo funcionando con IA

---

**Desarrollado para la Universidad Cooperativa de Colombia - Sede Pasto** 🎓
