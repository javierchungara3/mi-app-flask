from flask import Flask, render_template, request, redirect, url_for, send_file, jsonify, Response
from flask_cors import CORS
import sqlite3
import csv
import io
import json
from datetime import datetime

app = Flask(__name__)
CORS(app)

def init_db():
    conn = sqlite3.connect('usuarios.db')
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS personas (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nombre TEXT NOT NULL
        )
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS respaldos_pos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            fecha TEXT NOT NULL,
            total_productos INTEGER,
            total_ventas INTEGER,
            monto_total REAL,
            datos_json TEXT
        )
    ''')
    conn.commit()
    conn.close()

init_db()

@app.route('/')
def hola_mundo():
    conn = sqlite3.connect('usuarios.db')
    cursor = conn.cursor()
    cursor.execute('SELECT id, nombre FROM personas ORDER BY id DESC')
    lista_usuarios = cursor.fetchall()
    conn.close()
    return render_template('index.html', usuarios=lista_usuarios)

@app.route('/saludo', methods=['POST'])
def saludo():
    nombre_ingresado = request.form.get('usuario')
    if nombre_ingresado:
        conn = sqlite3.connect('usuarios.db')
        cursor = conn.cursor()
        cursor.execute('INSERT INTO personas (nombre) VALUES (?)', (nombre_ingresado,))
        conn.commit()
        conn.close()
    return render_template('saludo.html', nombre=nombre_ingresado)

@app.route('/eliminar/<int:usuario_id>', methods=['POST'])
def eliminar_usuario(usuario_id):
    conn = sqlite3.connect('usuarios.db')
    cursor = conn.cursor()
    cursor.execute('DELETE FROM personas WHERE id = ?', (usuario_id,))
    conn.commit()
    conn.close()
    return redirect('/')
@app.route('/exportar')
def exportar_datos():
    conn = sqlite3.connect('usuarios.db')
    cursor = conn.cursor()
    cursor.execute('SELECT id, nombre FROM personas ORDER BY id ASC')
    filas = cursor.fetchall()
    conn.close()

    output = io.StringIO()
    escritor = csv.writer(output, delimiter=';')
    escritor.writerow(['ID Único', 'Nombre de Usuario'])
    for id_u, nombre_u in filas:
        escritor.writerow([id_u, nombre_u])
    output.seek(0)
    
    return Response(
        output.getvalue().encode('utf-8-sig'),
        mimetype="text/csv",
        headers={"Content-disposition": "attachment; filename=reporte_usuarios.csv"}
    )

@app.route('/sincronizar', methods=['POST'])
def sincronizar_pos():
    datos = request.get_json()
    productos = datos.get('productos', [])
    ventas = datos.get('ventas', [])
    monto_total = sum(float(v.get('total', 0)) for v in ventas)
    fecha_actual = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    conn = sqlite3.connect('usuarios.db')
    cursor = conn.cursor()
    cursor.execute('''
        INSERT INTO respaldos_pos (fecha, total_productos, total_ventas, monto_total, datos_json)
        VALUES (?, ?, ?, ?, ?)
    ''', (fecha_actual, len(productos), len(ventas), monto_total, json.dumps(datos, ensure_ascii=False)))
    conn.commit()
    conn.close()

    return jsonify({
        "ok": True,
        "mensaje": f"Sincronizado en Render: {len(productos)} productos y {len(ventas)} ventas (Bs. {monto_total:.2f})."
    })

@app.route('/exportar_ventas')
def exportar_ventas_pos():
    conn = sqlite3.connect('usuarios.db')
    cursor = conn.cursor()
    cursor.execute('SELECT datos_json FROM respaldos_pos ORDER BY id DESC LIMIT 1')
    fila = cursor.fetchone()
    conn.close()

    output = io.StringIO()
    escritor = csv.writer(output, delimiter=';')
    escritor.writerow(['Fecha y Hora', 'Detalle de Productos', 'Total (Bs.)'])

    if fila:
        datos = json.loads(fila[0])
        for v in datos.get('ventas', []):
            escritor.writerow([v.get('fecha', ''), v.get('detalle', ''), v.get('total', 0)])

    output.seek(0)
    return Response(
        output.getvalue().encode('utf-8-sig'),
        mimetype="text/csv",
        headers={"Content-disposition": "attachment; filename=ventas_marketpos.csv"}
    )

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
