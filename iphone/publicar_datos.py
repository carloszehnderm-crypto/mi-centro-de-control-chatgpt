#!/usr/bin/env python3
# Actualizado el 6 de diciembre de 2026 a las 19:30 · Actualización N° 1
"""
Publica en el portal una copia de documentos CIFRADA con una clave de documentos distinta de la del portal.

La herramienta "Documentos del vehículo" del iPhone revisa al abrir si hay una copia más nueva, la descarga,
la abre con la clave de documentos (que se escribe una sola vez en el teléfono) y agrega lo nuevo.

La clave NUNCA va en la línea de comandos: se lee de la variable de entorno CLAVE_DOCS (mínimo 16 caracteres).
El archivo de copia (el .json que baja "Guardar copia") NO se sube: solo su versión cifrada.

Uso (desde la carpeta iphone/ del repositorio):
  CLAVE_DOCS=... python3 publicar_datos.py documentos-vehiculo "Documentos del Vehículo - copia.json"
Luego subir a GitHub (git add iphone/datos; git commit; git push).
"""
import json, os, sys, time
from pathlib import Path
from publicar import cifrar, descifrar

AQUI = Path(__file__).resolve().parent
DATOS = AQUI / "datos"


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    slug, origen = sys.argv[1], Path(sys.argv[2])
    clave = os.environ.get("CLAVE_DOCS", "")
    if len(clave) < 16:
        sys.exit("Falta la clave de documentos: defina CLAVE_DOCS (mínimo 16 caracteres).")
    texto = origen.read_text("utf-8")
    d = json.loads(texto)
    if d.get("formato") != "copia-documentos-vehiculo":
        sys.exit("Ese archivo no es una copia de Documentos del vehículo.")
    DATOS.mkdir(exist_ok=True)
    sobre = cifrar(texto, clave)
    assert descifrar(sobre, clave) == texto
    (DATOS / f"{slug}.enc.json").write_text(json.dumps(sobre), "utf-8")
    hecha = int(d.get("hecha") or time.time() * 1000)
    (DATOS / f"{slug}.json").write_text(json.dumps({"hecha": hecha, "archivo": f"{slug}.enc.json"}), "utf-8")
    print("Listo: documentos cifrados en datos/", slug, "| documentos:", len(d["docs"]), "| hecha:", hecha)


if __name__ == "__main__":
    main()
