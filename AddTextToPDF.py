# ================================
# IMPORTAR LIBRERÍAS
# ================================

import os
import shutil
import time
import io
import threading

from PyPDF2 import PdfReader, PdfWriter
from reportlab.pdfgen import canvas

from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler


# ================================
# CONFIGURACIÓN DE CARPETAS
# ================================

input_folder = "Repocitorio"
archivo_folder = "Archivo"
archivo_modificado_folder = "Archivo Modificado"

contador_file = "contador.txt"

# crear carpetas si no existen
os.makedirs(input_folder, exist_ok=True)
os.makedirs(archivo_folder, exist_ok=True)
os.makedirs(archivo_modificado_folder, exist_ok=True)

# lock para evitar conflictos en el contador
contador_lock = threading.Lock()

# set para evitar procesar el mismo archivo varias veces
archivos_en_proceso = set()


# ================================
# FUNCIÓN PARA LEER CONTADOR
# ================================

def leer_contador():

    if not os.path.exists(contador_file):
        with open(contador_file, "w") as f:
            f.write("0")

    with open(contador_file, "r") as f:
        return int(f.read())


# ================================
# FUNCIÓN PARA GUARDAR CONTADOR
# ================================

def guardar_contador(valor):

    with open(contador_file, "w") as f:
        f.write(str(valor))


# ================================
# ESPERAR A QUE ARCHIVO TERMINE
# DE COPIARSE
# ================================

def esperar_archivo_estable(file_path):

    ultimo_tamano = -1

    while True:

        if not os.path.exists(file_path):
            return False

        tamano_actual = os.path.getsize(file_path)

        if tamano_actual == ultimo_tamano and tamano_actual > 0:
            return True

        ultimo_tamano = tamano_actual

        time.sleep(1)


# ================================
# PROCESAR PDF
# ================================

def procesar_pdf(file_path):

    try:

        # evitar procesar el mismo archivo varias veces
        if file_path in archivos_en_proceso:
            return

        archivos_en_proceso.add(file_path)

        print("Esperando archivo estable...")

        if not esperar_archivo_estable(file_path):
            print("Archivo desapareció antes de procesar")
            return

        print("Archivo listo para procesar:", file_path)

        reader = PdfReader(file_path)

        writer = PdfWriter()

        # leer contador SIN aumentarlo aún
        with contador_lock:
            consecutivo = leer_contador() + 1

        # procesar páginas
        for page in reader.pages:

            width = float(page.mediabox.width)
            height = float(page.mediabox.height)

            packet = io.BytesIO()

            can = canvas.Canvas(packet, pagesize=(width, height))

            can.setFont("Helvetica", 20)

            # texto en esquina superior izquierda
            can.drawString(10, height - 20, str(consecutivo))

            can.save()

            packet.seek(0)

            overlay = PdfReader(packet)

            page.merge_page(overlay.pages[0])

            writer.add_page(page)

        # nombre final del archivo
        new_filename = f"{consecutivo}.pdf"

        output_path = os.path.join(archivo_modificado_folder, new_filename)

        with open(output_path, "wb") as output_file:
            writer.write(output_file)

        # mover archivo original
        archivo_path = os.path.join(archivo_folder, new_filename)

        shutil.move(file_path, archivo_path)

        # ahora sí aumentar contador
        with contador_lock:
            guardar_contador(consecutivo)

        print("PDF procesado correctamente →", new_filename)

    except Exception as e:

        print("Error procesando archivo:", e)

    finally:

        if file_path in archivos_en_proceso:
            archivos_en_proceso.remove(file_path)


# ================================
# DETECTOR DE ARCHIVOS NUEVOS
# ================================

class PDFHandler(FileSystemEventHandler):

    def on_created(self, event):

        if event.is_directory:
            return

        file_path = event.src_path

        if file_path.lower().endswith(".pdf"):

            print("Nuevo PDF detectado:", file_path)

            thread = threading.Thread(target=procesar_pdf, args=(file_path,))
            thread.start()


# ================================
# INICIAR MONITOREO
# ================================

event_handler = PDFHandler()

observer = Observer()

observer.schedule(event_handler, input_folder, recursive=False)

observer.start()

print("Sistema de monitoreo iniciado...")


try:

    while True:
        time.sleep(1)

except KeyboardInterrupt:

    observer.stop()

observer.join()