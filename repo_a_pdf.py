import os
import html
import webbrowser


def exportar_repo_a_pdf(ruta_repo, archivo_salida="reporte_codigo.html"):
    # Extensiones de archivos que deseas incluir en el PDF
    extensiones_validas = ('.py', '.md', '.json', '.html', '.css', '.sql', '.csv')

    # Carpetas que se deben ignorar por completo
    carpetas_a_ignorar = {'.git', 'venv', '.idea', '__pycache__', 'build', 'dist'}

    html_content = """<!DOCTYPE html>
<html lang="es">
<head>
    <meta charset="UTF-8">
    <title>Documentación de Código Fuente</title>
    <style>
        @page {
            size: A4;
            margin: 20mm 15mm;
        }
        body {
            font-family: 'Segoe UI', Helvetica, Arial, sans-serif;
            color: #2c3e50;
            line-height: 1.4;
            font-size: 12pt;
        }
        .portada {
            text-align: center;
            margin-top: 80mm;
            page-break-after: always;
        }
        .portada h1 {
            font-size: 28pt;
            color: #1a365d;
            margin-bottom: 10px;
        }
        .portada p {
            font-size: 14pt;
            color: #718096;
        }
        .archivo-seccion {
            page-break-before: always;
            margin-bottom: 25px;
        }
        .archivo-header {
            background-color: #f7fafc;
            padding: 10px 15px;
            border-left: 5px solid #3182ce;
            border-bottom: 1px solid #e2e8f0;
            font-family: monospace;
            font-weight: bold;
            font-size: 11pt;
            color: #2b6cb0;
            margin-bottom: 15px;
        }
        pre {
            background-color: #f8fafc;
            border: 1px solid #edf2f7;
            padding: 15px;
            border-radius: 4px;
            font-family: 'Consolas', 'Courier New', Courier, monospace;
            font-size: 9.5pt;
            white-space: pre-wrap;
            word-wrap: break-word;
            color: #2d3748;
        }
    </style>
</head>
<body>

    <div class="portada">
        <h1>Estructura y Código Fuente</h1>
        <p>Repositorio: <strong>[NOMBRE_DEL_REPO]</strong></p>
        <p>Exportación Automatizada</p>
    </div>
"""

    # SOLUCIÓN AL ERROR: Usamos replace() en lugar de format() para que no choque con el CSS
    nombre_proyecto = os.path.basename(os.path.abspath(ruta_repo))
    if nombre_proyecto == "." or nombre_proyecto == "":
        nombre_proyecto = os.path.basename(os.getcwd())

    html_content = html_content.replace("[NOMBRE_DEL_REPO]", nombre_proyecto)

    # Recorrer el directorio del repositorio
    for raiz, dirs, archivos in os.walk(ruta_repo):
        # Filtrar carpetas ignoradas sobre la marcha
        dirs[:] = [d for d in dirs if d not in carpetas_a_ignorar]

        for archivo in sorted(archivos):
            if archivo.endswith(extensiones_validas):
                ruta_completa = os.path.join(raiz, archivo)
                ruta_relativa = os.path.relpath(ruta_completa, ruta_repo)

                try:
                    with open(ruta_completa, 'r', encoding='utf-8') as f:
                        codigo = f.read()

                    # Escapar caracteres HTML especiales para evitar romper el diseño
                    codigo_escapado = html.escape(codigo)

                    # Agregar sección al documento
                    html_content += f"""
    <div class="archivo-seccion">
        <div class="archivo-header">📂 {ruta_relativa}</div>
        <pre><code>{codigo_escapado}</code></pre>
    </div>"""
                except Exception as e:
                    # Si un archivo no se puede leer, se reporta el error en el documento
                    html_content += f"""
    <div class="archivo-seccion">
        <div class="archivo-header">📂 {ruta_relativa}</div>
        <pre style="color: red;"><code>[ERROR: No se pudo leer el archivo. Detalle: {e}]</code></pre>
    </div>"""

    html_content += "\n</body>\n</html>"

    # Guardar el archivo estructurado
    with open(archivo_salida, "w", encoding="utf-8") as f:
        f.write(html_content)

    print(f"✅ Compilación completada con éxito: '{archivo_salida}'")

    # Abrir automáticamente en el navegador predeterminado
    ruta_absoluta = os.path.abspath(archivo_salida)
    webbrowser.open(f"file://{ruta_absoluta}")


# Ejecutar el script apuntando a la carpeta actual
if __name__ == "__main__":
    exportar_repo_a_pdf(ruta_repo=".")