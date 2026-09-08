from datetime import datetime
import os

path_log = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "logs", "Modifications_log.txt")

def add_entry_log(usuario, rol, operacion, archivo_afectado):

    hora_actual = datetime.now().strftime("%H:%M")
    fecha_actual = datetime.now().strftime("%d/%m")

    if usuario is None:
        usuario = "None"
    
    linea_log = f"[{fecha_actual} {hora_actual}] | Usuario: {usuario} - {rol} | Operación: {operacion} --> {archivo_afectado}\n"
    
    # Guardar en log.txt fijo
    with open(path_log, "a", encoding="utf-8") as archivo_log:
        archivo_log.write(linea_log)