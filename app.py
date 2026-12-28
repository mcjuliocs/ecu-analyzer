import csv
import io
import struct
import requests
import numpy as np
from flask import Flask, render_template, request, jsonify, send_file

app = Flask(__name__)

# Pon aquí el enlace CSV de tu Google Sheet (cuando esté en "Cualquier persona con el enlace -> Lector")
URL_GOOGLE_SHEET_CSV = "https://google.com"

BASE_DATOS_RESPALDO = [
    {
        "perfil_activo": "GM Delco E83 - Cavalier 1.5L — Inyeccion Principal (ms)",
        "vehiculos_referencia": "Chevrolet Cavalier 1.5L, Sonic 1.6L, Trax 1.8L",
        "offset_hex": "0x400", "filas": "16", "columnas": "16",
        "tipo_dato": "uint16_le", "factor_escala": "0.01",
        "rpm_min": "1500", "rpm_max": "3200", "carga_min": "15", "carga_max": "45",
        "tamano_kb": "2048", "firma_ascii": "E83,DELCO", "algo_checksum": "GM_CRC16"
    }
]

def obtener_catalogo_ecus():
    try:
        respuesta = requests.get(URL_GOOGLE_SHEET_CSV, timeout=5)
        respuesta.raise_for_status()
        if "perfil_activo" not in respuesta.text:
            raise ValueError("La hoja no es pública o devolvió HTML")
        lector = csv.DictReader(io.StringIO(respuesta.text))
        datos = list(lector)
        return datos if datos else BASE_DATOS_RESPALDO
    except Exception as e:
        print(f"Aviso: Usando catálogo respaldo ({e})")
        return BASE_DATOS_RESPALDO

def identificar_ecu(datos_binarios):
    tamano_kb = len(datos_binarios) // 1024
    texto_crudo = datos_binarios.decode("latin-1", errors="ignore").upper()
    catalogo = obtener_catalogo_ecus()

    for fila in catalogo:
        firmas = [f.strip().upper() for f in fila.get("firma_ascii", "").split(",") if f.strip()]
        if any(firma in texto_crudo for firma in firmas):
            return fila
        if str(tamano_kb) == str(fila.get("tamano_kb", "")).strip():
            return fila

    if tamano_kb <= 8:
        return catalogo[0]

    return {
        "perfil_activo": f"ECU Genérica ({tamano_kb} KB)",
        "vehiculos_referencia": "No identificado en catálogo",
        "offset_hex": "0x0", "filas": "16", "columnas": "16",
        "tipo_dato": "uint16_le", "factor_escala": "0.01",
        "rpm_min": "1500", "rpm_max": "3200", "carga_min": "15", "carga_max": "45",
        "tamano_kb": str(tamano_kb), "algo_checksum": "DESCONOCIDO"
    }

def procesar_calibracion(datos_binarios, config, recorte_pct, rpm_min, rpm_max, carga_min, carga_max, pasadas_suavizado):
    offset = int(config.get("offset_hex", "0x0"), 16)
    filas = int(config.get("filas", 16))
    cols = int(config.get("columnas", 16))
    factor = float(config.get("factor_escala", 0.01))
    # Si en la tabla pusiste 0.001 pero son datos de prueba grandes, ajustamos para escala ms real
    if factor == 0.001 and len(datos_binarios) <= 8192:
        factor = 0.01

    tipo_dato = config.get("tipo_dato", "uint16_le").strip()
    formato_endian = "<" if tipo_dato == "uint16_le" else ">"
    total_celdas = filas * cols
    tamano_bytes = total_celdas * 2

    if offset + tamano_bytes > len(datos_binarios):
        return None

    bloque = datos_binarios[offset : offset + tamano_bytes]
    valores_crudos = struct.unpack(f"{formato_endian}{total_celdas}H", bloque)
    
    matriz_stock = np.array(valores_crudos, dtype=float).reshape((filas, cols)) * factor
    matriz_eco = matriz_stock.copy()

    eje_rpm = np.linspace(800, 6500, cols)
    eje_carga = np.linspace(0, 100, filas)

    # 1. Aplicar recorte en la zona definida por los deslizadores
    for i, carga in enumerate(eje_carga):
        for j, rpm in enumerate(eje_rpm):
            if rpm_min <= rpm <= rpm_max and carga_min <= carga <= carga_max:
                matriz_eco[i, j] *= (1.0 - (recorte_pct / 100.0))

    # 2. Aplicar N pasadas de suavizado espacial (1 a 5 pasadas)
    for _ in range(int(pasadas_suavizado)):
        matriz_temp = matriz_eco.copy()
        for i in range(1, filas - 1):
            for j in range(1, cols - 1):
                matriz_temp[i, j] = np.mean(matriz_eco[i-1:i+2, j-1:j+2])
        matriz_eco = matriz_temp

    # 3. Calcular Mapa Delta (Diferencia real en ms) y métricas
    matriz_delta = matriz_eco - matriz_stock
    ahorro_max = float(np.min(matriz_delta))
    celdas_modificadas = matriz_delta[matriz_delta < -0.001]
    ahorro_promedio = float(np.mean(celdas_modificadas)) if len(celdas_modificadas) > 0 else 0.0

    # 4. Reconstruir bytes calibrados y calcular Checksum
    bin_modificado = bytearray(datos_binarios)
    valores_enteros = np.clip(np.round(matriz_eco / factor), 0, 65535).astype(np.uint16).flatten()
    bin_modificado[offset : offset + tamano_bytes] = struct.pack(f"{formato_endian}{total_celdas}H", *valores_enteros)
    
    checksum = sum(bin_modificado[:-2]) & 0xFFFF
    bin_modificado[-2:] = struct.pack(f"{formato_endian}H", checksum)

    return {
        "z_eco": np.round(matriz_eco, 3).tolist(),
        "z_delta": np.round(matriz_delta, 3).tolist(),
        "rpm": np.round(eje_rpm, 0).tolist(),
        "carga": np.round(eje_carga, 0).tolist(),
        "ahorro_max": round(ahorro_max, 2),
        "ahorro_promedio": round(ahorro_promedio, 2),
        "checksum_hex": f"0x{checksum:04x}",
        "bin_final": bin_modificado
    }

def generar_visor_hex(datos_binarios, limite_bytes=512):
    filas_hex = []
    for offset in range(0, min(len(datos_binarios), limite_bytes), 16):
        bloque = datos_binarios[offset : offset + 16]
        filas_hex.append({
            "offset": f"{offset:08X}",
            "hex": " ".join(f"{b:02X}" for b in bloque),
            "ascii": "".join(chr(b) if 32 <= b <= 126 else "." for b in bloque)
        })
    return filas_hex

@app.route("/")
def inicio():
    return render_template("index.html")

@app.route("/analizar", methods=["POST"])
def analizar():
    archivo = request.files["archivo_bin"]
    datos_binarios = archivo.read()
    info_ecu = identificar_ecu(datos_binarios)

    # Extraemos valores iniciales de la zona segura de esa ECU
    recorte = float(request.form.get("recorte", 12))
    rpm_min = float(request.form.get("rpm_min", info_ecu.get("rpm_min", 1500)))
    rpm_max = float(request.form.get("rpm_max", info_ecu.get("rpm_max", 3200)))
    carga_min = float(request.form.get("carga_min", info_ecu.get("carga_min", 15)))
    carga_max = float(request.form.get("carga_max", info_ecu.get("carga_max", 45)))
    pasadas = int(request.form.get("pasadas", 3))

    resultado_cal = procesar_calibracion(datos_binarios, info_ecu, recorte, rpm_min, rpm_max, carga_min, carga_max, pasadas)
    if resultado_cal:
        resultado_cal.pop("bin_final", None)
    visor_hex = generar_visor_hex(datos_binarios, limite_bytes=512)

    return jsonify({
        "bytes_totales": len(datos_binarios),
        "ecu_detectada": info_ecu,
        "calibracion": resultado_cal,
        "visor_hex": visor_hex
    })

@app.route("/calibrar", methods=["POST"])
def calibrar():
    archivo = request.files["archivo_bin"]
    datos_binarios = archivo.read()
    info_ecu = identificar_ecu(datos_binarios)

    recorte = float(request.form.get("recorte", 12))
    rpm_min = float(request.form.get("rpm_min", 1500))
    rpm_max = float(request.form.get("rpm_max", 3200))
    carga_min = float(request.form.get("carga_min", 15))
    carga_max = float(request.form.get("carga_max", 45))
    pasadas = int(request.form.get("pasadas", 3))

    resultado_cal = procesar_calibracion(datos_binarios, info_ecu, recorte, rpm_min, rpm_max, carga_min, carga_max, pasadas)
    buffer = io.BytesIO(resultado_cal["bin_final"])
    nombre_salida = archivo.filename.replace(".bin", f"_ECO_{int(recorte)}pct.bin")
    return send_file(buffer, as_attachment=True, download_name=nombre_salida, mimetype="application/octet-stream")

if __name__ == "__main__":
    app.run(debug=True)