# Guía de instalación de FastStock (Windows)

Paso a paso para dejar el proyecto corriendo en un computador nuevo.
Se hace **una sola vez**; después basta con la sección 5 ("Uso diario").

---

## 1. Instalar los programas (solo la primera vez)

### 1.1 Git
1. Descargar de https://git-scm.com/download/win e instalar con las opciones por defecto.
2. Verificar en PowerShell: `git --version`

### 1.2 Python 3.11 o superior
1. Descargar de https://www.python.org/downloads/
2. En la primera pantalla del instalador **marcar "Add python.exe to PATH"**. Si no se marca, el comando `python` no funcionará.
3. Verificar: `python --version`

### 1.3 Docker Desktop
1. Descargar de https://www.docker.com/products/docker-desktop/ e instalar.
2. Si pide instalar o actualizar **WSL 2**, aceptar. En algunos equipos hay que ejecutar `wsl --update` en PowerShell como administrador y reiniciar el PC.
3. Abrir Docker Desktop y esperar a que abajo a la izquierda diga **"Engine running"** (verde).
4. Verificar: `docker --version` y `docker compose version`

> Si Docker dice que la virtualización está deshabilitada, hay que activarla en la BIOS (opción "Intel VT-x" o "AMD-V / SVM").

---

## 2. Descargar el proyecto

En PowerShell, ir a la carpeta donde quieren guardarlo (por ejemplo el Escritorio) y clonar el repositorio:

```powershell
cd $HOME\Desktop
git clone https://github.com/USUARIO/REPOSITORIO.git ProyectoBD
cd ProyectoBD
```

(Cambiar la URL por la del repositorio del grupo. Si les pasaron el proyecto en un .zip, lo descomprimen y entran a la carpeta con `cd`.)

---

## 3. Montar la base de datos (Docker)

### 3.1 Crear el archivo de configuración
```powershell
Copy-Item .env.example .env
```
El `.env` tiene las contraseñas de desarrollo. No se sube a GitHub; cada uno tiene su copia.

### 3.2 Encender MySQL
Con Docker Desktop abierto:
```powershell
docker compose up -d
```
La primera vez descarga la imagen de MySQL (unos 200 MB, tarda un par de minutos). Después crea la base y ejecuta en orden los scripts de la carpeta `sql/`.

### 3.3 Comprobar que quedó bien
```powershell
docker logs faststock-mysql
```
Hay que esperar hasta que aparezca **"MySQL init process done. Ready for start up."** y **no** debe haber ninguna línea que empiece por `ERROR`.

Prueba rápida:
```powershell
docker exec -it faststock-mysql mysql -uroot -proot_faststock faststock -e "SHOW TABLES;"
```
Debe listar 14 tablas y 6 vistas.

---

## 4. Montar la aplicación (Python)

### 4.1 Crear el entorno virtual
El entorno virtual (`.venv`) es una carpeta con un Python propio del proyecto, para no mezclar librerías con otros proyectos.
```powershell
python -m venv .venv
```

### 4.2 Instalar las librerías
```powershell
.venv\Scripts\python -m pip install -r requirements.txt
```
Instala Flask, PyMySQL, cryptography y python-dotenv.

### 4.3 Arrancar la app
```powershell
.venv\Scripts\python run.py
```
Debe decir `Running on http://127.0.0.1:5000`. Abrir esa dirección en el navegador.

### 4.4 Entrar
| Usuario | Contraseña | Rol |
|---|---|---|
| `admin` | `admin123` | Administrador |
| `cajero` | `cajero123` | Cajero |
| `auxiliar` | `auxiliar123` | Auxiliar de inventario |

Para detener la app: `Ctrl + C` en la terminal.

---

## 5. Uso diario

1. Abrir **Docker Desktop**.
2. En la carpeta del proyecto:
   ```powershell
   git pull
   docker compose up -d
   .venv\Scripts\python run.py
   ```
3. Si `git pull` trajo cambios en `sql/` → reconstruir la base (sección 6). **Obligatorio después de la actualización de cédulas, proveedores y borrado definitivo:** sin esto la app falla porque la base vieja no tiene la columna `cedula`.
4. Si trajo cambios en `requirements.txt` → repetir el paso 4.2.

---

## 6. Reconstruir la base desde cero

Los scripts de `sql/` **solo se ejecutan cuando la base está vacía**. Si alguien cambia un `.sql`, los demás deben borrar su base y crearla otra vez:

```powershell
docker compose down -v
docker compose up -d
```

El `-v` borra los datos (ventas, compras, etc. que hayan hecho probando). La base queda como recién instalada, con los datos de prueba.

---

## 7. Ver la base de datos

**Por consola:**
```powershell
docker exec -it faststock-mysql mysql -uroot -proot_faststock faststock
```
Dentro de MySQL: `SHOW TABLES;`, `SELECT * FROM inventario_ingrediente;`, `DESCRIBE venta;`… Para salir: `exit`.

**Con MySQL Workbench o DBeaver:** nueva conexión con host `127.0.0.1`, puerto **3307**, usuario `root`, contraseña `root_faststock`, base `faststock`.

---

## 8. Problemas comunes

| Síntoma | Solución |
|---|---|
| `error during connect ... dockerDesktopLinuxEngine` | Docker Desktop no está abierto. Abrirlo y esperar "Engine running". |
| `Bind for 0.0.0.0:3307 failed: port is already allocated` | Otro programa usa el puerto 3307. En `.env` cambiar **las dos** líneas `MYSQL_PORT` y `DB_PORT` a otro número (p. ej. 3308) y repetir `docker compose up -d`. |
| La página dice "No hay conexión con la base de datos" | El contenedor está apagado: `docker compose up -d`. |
| La página dice "MySQL rechazó el usuario de la aplicación" | Falta el `.env` o no coincide con `.env.example`. Volver a copiarlo (paso 3.1). |
| Error de un `.sql` en `docker logs` | Corregir el script y reconstruir (sección 6). |
| `python` no se reconoce | Reinstalar Python marcando "Add python.exe to PATH". |
| `No module named flask` | Usar `.venv\Scripts\python` (no `python` solo) o repetir el paso 4.2. |
| La página se ve sin estilos | Bootstrap se carga de internet: revisar la conexión. |
| Cambié un `.sql` y no se refleja | Los scripts no se vuelven a ejecutar solos: sección 6. |
| Puerto 5000 ocupado | Otra ventana ya tiene la app corriendo; cerrarla con `Ctrl + C`. |
