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

@app.route('/panel')
def panel_marketpos():
    conn = sqlite3.connect('usuarios.db')
    cursor = conn.cursor()
    cursor.execute('SELECT fecha, datos_json FROM respaldos_pos ORDER BY id DESC LIMIT 1')
    fila = cursor.fetchone()
    conn.close()

    ultima_fecha = "Aún no se han subido datos desde la app"
    productos = []
    ventas = []
    fiados = []
    total_ingresos = 0.0
    total_fiados = 0.0

    if fila:
        ultima_fecha = fila[0]
        datos = json.loads(fila[1])
        productos = datos.get('productos', [])
        ventas = datos.get('ventas', [])
        fiados = datos.get('fiados', [])
        total_ingresos = sum(float(v.get('total', 0)) for v in ventas)
        total_fiados = sum(float(f.get('saldo', 0)) for f in fiados)

    html = f"""
    <!DOCTYPE html>
    <html lang="es">
    <head>
        <meta charset="utf-8">
        <meta name="viewport" content="width=device-width, initial-scale=1">
        <title>Panel Web - MarketPOS</title>
        <style>
            body {{ font-family: 'Segoe UI', sans-serif; background: #f1f5f9; margin: 0; padding: 20px; color: #1e293b; }}
            .contenedor {{ max-width: 900px; margin: auto; }}
            .header {{ background: #1e3a8a; color: white; padding: 20px; border-radius: 12px; display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 10px; }}
            .btn {{ background: #16a34a; color: white; text-decoration: none; padding: 10px 16px; border-radius: 8px; font-weight: bold; font-size: 14px; }}
            .grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(190px, 1fr)); gap: 15px; margin: 20px 0; }}
            .card-stat {{ background: white; padding: 20px; border-radius: 12px; box-shadow: 0 2px 6px rgba(0,0,0,0.06); text-align: center; }}
            .card-stat small {{ color: #64748b; display: block; margin-bottom: 5px; }}
            .card-stat strong {{ font-size: 24px; color: #1e3a8a; }}
            .seccion {{ background: white; padding: 20px; border-radius: 12px; box-shadow: 0 2px 6px rgba(0,0,0,0.06); margin-bottom: 20px; overflow-x: auto; }}
            table {{ width: 100%; border-collapse: collapse; margin-top: 10px; }}
            th, td {{ padding: 10px; border-bottom: 1px solid #e2e8f0; text-align: left; font-size: 14px; }}
            th {{ background: #f8fafc; color: #1e3a8a; }}
            .bajo {{ color: #dc2626; font-weight: bold; }}
        </style>
    </head>
    <body>
        <div class="contenedor">
            <div class="header">
                <div>
                    <h2 style="margin:0;">📊 Panel Web MarketPOS</h2>
                    <small>Última sincronización: {ultima_fecha}</small>
                </div>
                <a href="/exportar_ventas" class="btn">📥 Descargar Excel (.CSV)</a>
            </div>

            <div class="grid">
                <div class="card-stat"><small>Ingresos en Caja</small><strong style="color:#16a34a;">Bs. {total_ingresos:.2f}</strong></div>
                <div class="card-stat"><small>Por Cobrar (Fiados)</small><strong style="color:#d97706;">Bs. {total_fiados:.2f}</strong></div>
                <div class="card-stat"><small>Ventas Pagadas</small><strong>{len(ventas)}</strong></div>
                <div class="card-stat"><small>Productos en Catálogo</small><strong>{len(productos)}</strong></div>
            </div>

            <div class="seccion">
                <h3 style="margin-top:0; color:#d97706;">📒 Cuentas por Cobrar (Fiados)</h3>
                <table>
                    <tr><th>Cliente</th><th>Fecha</th><th>Detalle</th><th>Saldo Pendiente</th></tr>
                    {''.join(f"<tr><td><strong>{f.get('cliente','')}</strong></td><td>{f.get('fecha','')}</td><td>{f.get('detalle','')}</td><td style='color:#d97706; font-weight:bold;'>Bs. {float(f.get('saldo',0)):.2f}</td></tr>" for f in fiados) or "<tr><td colspan='4'>No hay cuentas pendientes por cobrar.</td></tr>"}
                </table>
            </div>

            <div class="seccion">
                <h3 style="margin-top:0; color:#1e3a8a;">🧾 Últimas Ventas Pagadas</h3>
                <table>
                    <tr><th>Fecha y Hora</th><th>Detalle</th><th>Total</th></tr>
                    {''.join(f"<tr><td>{v.get('fecha','')}</td><td>{v.get('detalle','')}</td><td><strong>Bs. {float(v.get('total',0)):.2f}</strong></td></tr>" for v in ventas) or "<tr><td colspan='3'>Sin ventas sincronizadas aún.</td></tr>"}
                </table>
            </div>

            <div class="seccion">
                <h3 style="margin-top:0; color:#1e3a8a;">📦 Inventario Actual</h3>
                <table>
                    <tr><th>Producto</th><th>Precio</th><th>Stock</th></tr>
                    {''.join(f"<tr><td>{p.get('nombre','')}</td><td>Bs. {float(p.get('precio',0)):.2f}</td><td class='{'bajo' if int(p.get('stock',0)) <= 3 else ''}'>{p.get('stock',0)}</td></tr>" for p in productos) or "<tr><td colspan='3'>Sin productos sincronizados aún.</td></tr>"}
                </table>
            </div>
        </div>
    </body>
    </html>
    """
    return html

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)

