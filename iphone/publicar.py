#!/usr/bin/env python3
# Actualizado el 6 de diciembre de 2026 a las 12:30 · Actualización N° 1
"""
Herramienta de traspaso al iPhone (portal "Mis Temas").

Cifra una pagina HTML con una clave y la agrega al portal, para publicarla gratis
en GitHub Pages sin que nadie pueda leerla sin la clave.

La clave NUNCA va en la linea de comandos: se lee de la variable de entorno PORTAL_CLAVE.

Uso (desde la carpeta iphone/ del repositorio):
  PORTAL_CLAVE=... python3 publicar.py agregar mi_pagina.html --nombre "Perfumes" --icono "🧴" --desc "Catálogo y precios"
  PORTAL_CLAVE=... python3 publicar.py agregar mi_pagina.html --slug perfumes --nombre "Perfumes"   (reemplaza la existente)
  PORTAL_CLAVE=... python3 publicar.py quitar perfumes
  PORTAL_CLAVE=... python3 publicar.py listar
  PORTAL_CLAVE=... PORTAL_CLAVE_NUEVA=... python3 publicar.py cambiar-clave
Agregar --subir para hacer git add/commit/push al terminar.

La pagina debe ser autocontenida (todo en un solo .html: estilos, scripts, imagenes en base64).
"""
import argparse, base64, json, os, re, subprocess, sys, unicodedata
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from cryptography.hazmat.primitives import hashes

AQUI = Path(__file__).resolve().parent
CAT = AQUI / "catalogo.enc.json"
APPS = AQUI / "apps"
INDEX = AQUI / "index.html"
ITER = 250000
MESES = ["enero","febrero","marzo","abril","mayo","junio","julio","agosto","septiembre","octubre","noviembre","diciembre"]


def b64(x): return base64.b64encode(x).decode()


def llave(clave, sal, n=ITER):
    return PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=sal, iterations=n).derive(clave.encode("utf-8"))


def cifrar(texto, clave):
    sal, iv = os.urandom(16), os.urandom(12)
    ct = AESGCM(llave(clave, sal)).encrypt(iv, texto.encode("utf-8"), None)
    return {"v": 1, "n": ITER, "s": b64(sal), "i": b64(iv), "d": b64(ct)}


def descifrar(sobre, clave):
    k = llave(clave, base64.b64decode(sobre["s"]), sobre.get("n", ITER))
    return AESGCM(k).decrypt(base64.b64decode(sobre["i"]), base64.b64decode(sobre["d"]), None).decode("utf-8")


def pedir_clave(nombre="PORTAL_CLAVE"):
    c = os.environ.get(nombre, "")
    if len(c) < 8:
        sys.exit(f"Falta la clave: defina {nombre} (minimo 8 caracteres).")
    return c


def slugify(t):
    t = unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-") or "app"


def sello(n):
    a = datetime.now(ZoneInfo("America/Santiago"))
    return f"Actualizado el {a.day} de {MESES[a.month-1]} de {a.year} a las {a:%H:%M} · Actualización N° {n}"


def leer_catalogo(clave):
    if not CAT.exists():
        return {"apps": [], "n": 0, "sello": ""}
    try:
        return json.loads(descifrar(json.loads(CAT.read_text("utf-8")), clave))
    except Exception:
        sys.exit("La clave no abre el catalogo existente. Si quiere partir de cero, borre catalogo.enc.json y apps/.")


def guardar_catalogo(cat, clave):
    cat["n"] = cat.get("n", 0) + 1
    cat["sello"] = sello(cat["n"])
    CAT.write_text(json.dumps(cifrar(json.dumps(cat, ensure_ascii=False), clave)), "utf-8")
    # sello visible al inicio del index.html
    h = INDEX.read_text("utf-8")
    h = re.sub(r"<!--SELLO:.*?-->", f"<!--SELLO: {cat['sello']}-->", h, count=1)
    # numero de la propia pagina: si el telefono tiene una pagina mas vieja, se recarga sola
    h = re.sub(r"var PAGINA_N=\d+;", f"var PAGINA_N={cat['n']};", h, count=1)
    INDEX.write_text(h, "utf-8")
    return cat["sello"]


def avisos(html):
    ext = re.findall(r'(?:src|href)\s*=\s*["\'](?!data:|#|https?://(?:fonts\.googleapis|cdn))([^"\']+)', html, flags=re.I)
    ext = [e for e in ext if not e.startswith(("javascript:", "mailto:", "tel:", "blob:"))]
    if ext:
        print("AVISO: la pagina referencia archivos externos que NO se publicaran:", ", ".join(sorted(set(ext))[:6]))
    if re.search(r'(?:src|href)\s*=\s*["\']https?://', html, flags=re.I):
        print("AVISO: la pagina usa recursos de internet (librerias/fuentes). Funcionara solo con conexion.")


def subir(msg):
    raiz = subprocess.check_output(["git", "-C", str(AQUI), "rev-parse", "--show-toplevel"], text=True).strip()
    subprocess.check_call(["git", "-C", raiz, "add", "iphone"])
    subprocess.check_call(["git", "-C", raiz, "commit", "-m", msg])
    subprocess.check_call(["git", "-C", raiz, "push"])


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("accion", choices=["agregar", "quitar", "listar", "cambiar-clave"])
    p.add_argument("objetivo", nargs="?", help="archivo .html (agregar) o slug (quitar)")
    p.add_argument("--nombre"); p.add_argument("--icono", default="📱"); p.add_argument("--desc", default="")
    p.add_argument("--slug"); p.add_argument("--subir", action="store_true")
    a = p.parse_args()
    clave = pedir_clave()
    cat = leer_catalogo(clave)
    APPS.mkdir(exist_ok=True)

    if a.accion == "listar":
        print(cat.get("sello") or "(catalogo vacio)")
        for x in cat["apps"]: print(f"  {x['icono']} {x['slug']:20} {x['nombre']}  — {x.get('desc','')}")
        return

    if a.accion == "agregar":
        if not a.objetivo or not a.nombre: sys.exit("Falta el archivo .html y --nombre.")
        html = Path(a.objetivo).read_text("utf-8")
        avisos(html)
        slug = a.slug or slugify(a.nombre)
        (APPS / f"{slug}.enc.json").write_text(json.dumps(cifrar(html, clave)), "utf-8")
        cat["apps"] = [x for x in cat["apps"] if x["slug"] != slug]
        cat["apps"].append({"slug": slug, "nombre": a.nombre, "icono": a.icono, "desc": a.desc})
        msg = f"Portal iPhone: agregar/actualizar {a.nombre}"

    elif a.accion == "quitar":
        if not a.objetivo: sys.exit("Falta el slug.")
        f = APPS / f"{a.objetivo}.enc.json"
        if f.exists(): f.unlink()
        cat["apps"] = [x for x in cat["apps"] if x["slug"] != a.objetivo]
        msg = f"Portal iPhone: quitar {a.objetivo}"

    elif a.accion == "cambiar-clave":
        nueva = pedir_clave("PORTAL_CLAVE_NUEVA")
        for x in cat["apps"]:
            f = APPS / f"{x['slug']}.enc.json"
            html = descifrar(json.loads(f.read_text("utf-8")), clave)
            f.write_text(json.dumps(cifrar(html, nueva)), "utf-8")
        clave = nueva
        msg = "Portal iPhone: cambio de clave"

    s = guardar_catalogo(cat, clave)
    print("Listo.", s)
    if a.subir: subir(msg)


if __name__ == "__main__":
    main()
