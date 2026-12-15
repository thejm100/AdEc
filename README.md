# AdEc — Administración Económica Personal

Aplicación móvil en **Python + Kivy + SQLite** diseñada para controlar tus gastos diarios (incluso gastos pequeños como $500 pesos), salir de deudas prioritariamente, planificar ahorros con plazo máximo (como tu meta de matrimonio en ~2 años) y aprender cómo distribuir cada ingreso que recibes.

## Secciones de AdEc

1. **General (Registro Rápido y Tabla):**
   - Registra gastos en segundos y guárdalos automáticamente en SQLite.
   - **Alerta de Gasto Inadecuado:** Si tienes deudas activas e intentas registrar ocio o antojos, o si excedes tu presupuesto saludable, el sistema te advierte y te explica el porqué antes de guardar.
2. **Ingresos (Distribuidor Pedagógico):**
   - Ingresa el monto de tu pago y AdEc calcula cuánto destinar a **Gastos Fijos**, **Deudas**, **Ahorro**, **Variables Esenciales** y **Ocio Responsable**, explicándote la razón económica de cada porcentaje.
3. **Fijos:** Control de obligaciones mensuales recurrentes (arriendo, servicios, etc.).
4. **Deudas:** Ordena tus deudas por prioridad (método Avalancha: mayor tasa primero) y mantiene un recordatorio constante hasta saldarlas todas.
5. **Ahorros:** Calcula cuánto debes apartar al mes, quincena, semana y día según tu dinero actual, tu meta y el tiempo máximo en meses.

## Cómo ejecutarla

### En tu PC (Windows)
```bash
python main.py
```

### En tu Celular Android (Forma rápida sin compilar)
1. Instala **Pydroid 3** desde Google Play Store (ya incluye Kivy y SQLite).
2. Copia la carpeta `AdEc` a tu celular.
3. Abre `main.py` en Pydroid 3 y presiona **Play**.

### Generar APK instalable para Android (Opcional)
En Linux o WSL con Buildozer instalado, usando el archivo `buildozer.spec` incluido:
```bash
buildozer -v android debug
```

## Pruebas unitarias
```bash
python -m unittest discover -s tests -v
```
