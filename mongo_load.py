"""Fase 3: carga de autos_limpios.csv a MongoDB (base proyecto_autos, colección subastas).""" #Version final
import pandas as pd
from pymongo import MongoClient

URI_DEFECTO = "mongodb://localhost:27017"
BASE = "proyecto_autos"
COLECCION = "subastas"


def conectar(uri=URI_DEFECTO, timeout_ms=3000):
    """Devuelve el cliente; lanza excepción si no hay servidor MongoDB disponible."""
    cliente = MongoClient(uri, serverSelectionTimeoutMS=timeout_ms)
    cliente.admin.command("ping")
    return cliente


def csv_a_documentos(archivo_csv="autos_limpios.csv"):
    """Lee el CSV limpio y lo convierte en lista de diccionarios (NaN -> None, fechas -> datetime)."""
    df = pd.read_csv(archivo_csv, parse_dates=["fecha_subasta"])
    df = df.astype(object).where(df.notna(), None)
    docs = df.to_dict("records")
    for d in docs:
        if d.get("fecha_subasta") is not None:
            d["fecha_subasta"] = d["fecha_subasta"].to_pydatetime()
    return docs


def cargar_csv(archivo_csv="autos_limpios.csv", uri=URI_DEFECTO, cliente=None):
    """Reemplaza el contenido de proyecto_autos.subastas con los documentos del CSV."""
    cliente = cliente or conectar(uri)
    col = cliente[BASE][COLECCION]
    docs = csv_a_documentos(archivo_csv)
    col.delete_many({})                      #Evita duplicados si se carga más de una vez
    col.insert_many(docs)
    col.create_index("url", unique=True)
    return verificar(cliente=cliente)


def verificar(uri=URI_DEFECTO, cliente=None, ejemplos=3):
    """Cuenta documentos, lista campos y devuelve documentos de ejemplo."""
    cliente = cliente or conectar(uri)
    col = cliente[BASE][COLECCION]
    primero = col.find_one() or {}
    return {
        "base": BASE,
        "coleccion": COLECCION,
        "conteo": col.count_documents({}),
        "campos": [c for c in primero.keys() if c != "_id"],
        "ejemplos": list(col.find({}, {"_id": 0}).limit(ejemplos)),
    }


def leer_dataframe(uri=URI_DEFECTO, cliente=None):
    """Devuelve la colección completa como DataFrame (la usan las gráficas)."""
    cliente = cliente or conectar(uri)
    return pd.DataFrame(list(cliente[BASE][COLECCION].find({}, {"_id": 0})))


if __name__ == "__main__":
    r = cargar_csv()
    print(f"{r['base']}.{r['coleccion']}: {r['conteo']} documentos")
    print("Campos:", r["campos"])
    for d in r["ejemplos"]:
        print(d)
