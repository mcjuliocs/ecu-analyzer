# 🚗 Calibra 3D — Analizador y Calibrador Binario Multi-ECU

Aplicación web de ingeniería automotriz desarrollada en **Python (Flask)** y **JavaScript (Plotly.js)** para inspeccionar, analizar y calibrar archivos binarios crudos (`.bin`) extraídos de computadoras automotrices (ECU).

---

## ⚙️ Capacidades Principales

* **Detección Automática de Hardware (Multi-ECU):** Escanea firmas ASCII internas y tamaños de memoria para identificar automáticamente la familia de ECU (ACDelco, Bosch, Hitachi, Denso, Continental, Magneti Marelli) conectándose en tiempo real a un catálogo dinámico en Google Sheets.
* **Soporte Multi-Arquitectura:** Decodifica matrices de 16 bits tanto en formato *Little Endian* (`uint16_le` — GM/VW) como *Big Endian* (`uint16_be` — Nissan/Toyota/Fiat).
* **Visor Hexadecimal de 3 Columnas:** Inspección directa de memoria cruda dividida en `Offset | Bytes Hexadecimales | Traducción ASCII`.
* **Calibración ECO y Visualización 3D en Tiempo Real:**
  * Ajuste interactivo de recorte de combustible en zona de crucero (`RPM` y `Carga` configurables).
  * Filtro de suavizado espacial (1 a 5 pasadas) para evitar saltos bruscos entre celdas vecinas.
  * **Doble Superficie 3D:** Visualización simultánea del *Mapa Calibrado ECO* y el *Mapa Delta (Diferencia Real en ms)*.
  * Candados de seguridad activos ante recortes excesivos (riesgo de mezcla pobre).
* **Exportación Binaria:** Reempaquetado de datos modificados, recálculo de checksum y descarga directa del nuevo archivo `.bin`.

---

## 🛠️ Stack Tecnológico

* **Backend:** Python 3, Flask, NumPy, Struct, Requests
* **Frontend:** HTML5, CSS3, JavaScript (Fetch API), Plotly.js
* **Base de Datos de Perfiles:** Google Sheets (Exportación dinámica CSV)

---

## 🚀 Instalación y Uso Local

1. Clona este repositorio:
   ```bash
   git clone https://github.com
   cd ecu-analyzer
2. Instala las dependencias necesarias:
   pip install -r requirements.txt
3. Ejecuta el servidor local:bash
python app.py
Usa el código con precaución.
4. Abre tu navegador en http://127.0.0.1:5000 y carga un archivo .bin (puedes probar con cavalier_2018_stock.bin incluido en el repositorio)

⚠️ Aviso Técnico

Esta herramienta está diseñada con fines educativos, de análisis de datos binarios y simulación de calibración. Cualquier modificación aplicada a un vehículo real debe validarse mediante telemetría en tiempo real (sonda Lambda Wideband AFR, sensor de detonación y temperatura de gases de escape).
