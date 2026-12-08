"""Fase 2: limpieza y preprocesamiento de subasta_autos.csv -> autos_limpios.csv.""" #Version final.
import json
import re

import numpy as np
import pandas as pd

MILLAS_A_KM = 1.609344

#País de origen de la marca (donde se fundó / fabrica el auto), no donde está el vendedor
PAIS_ORIGEN = {
    "Porsche": "Alemania", "Mercedes-Benz": "Alemania", "BMW": "Alemania", "Volkswagen": "Alemania",
    "Audi": "Alemania", "Opel": "Alemania", "Ferrari": "Italia", "Lamborghini": "Italia",
    "Maserati": "Italia", "Alfa Romeo": "Italia", "Fiat": "Italia", "Lancia": "Italia",
    "De Tomaso": "Italia", "Jaguar": "Reino Unido", "Aston Martin": "Reino Unido",
    "Land Rover": "Reino Unido", "Mini": "Reino Unido", "Triumph": "Reino Unido",
    "MG": "Reino Unido", "Lotus": "Reino Unido", "Bentley": "Reino Unido",
    "Rolls-Royce": "Reino Unido", "Austin-Healey": "Reino Unido", "Morgan": "Reino Unido",
    "Chevrolet": "Estados Unidos", "Ford": "Estados Unidos", "Dodge": "Estados Unidos",
    "Plymouth": "Estados Unidos", "Pontiac": "Estados Unidos", "Buick": "Estados Unidos",
    "Cadillac": "Estados Unidos", "Oldsmobile": "Estados Unidos", "Lincoln": "Estados Unidos",
    "Jeep": "Estados Unidos", "AMC": "Estados Unidos", "Shelby": "Estados Unidos",
    "Chrysler": "Estados Unidos", "Mercury": "Estados Unidos", "International": "Estados Unidos",
    "Toyota": "Japón", "Nissan": "Japón", "Datsun": "Japón", "Honda": "Japón", "Mazda": "Japón",
    "Subaru": "Japón", "Mitsubishi": "Japón", "Acura": "Japón", "Lexus": "Japón",
    "Volvo": "Suecia", "Saab": "Suecia", "Renault": "Francia", "Peugeot": "Francia",
    "Citroën": "Francia", "Alpine": "Francia",
}

#Variantes de escritura -> nombre canónico de la marca
ALIAS_MARCAS = {
    "vw": "Volkswagen", "volkswagen": "Volkswagen", "mercedes": "Mercedes-Benz",
    "mercedes benz": "Mercedes-Benz", "mercedes-benz": "Mercedes-Benz", "chevy": "Chevrolet",
    "alfa-romeo": "Alfa Romeo", "alfa romeo": "Alfa Romeo", "aston-martin": "Aston Martin",
    "rolls royce": "Rolls-Royce", "rolls-royce": "Rolls-Royce", "land-rover": "Land Rover",
    "citroen": "Citroën", "citroën": "Citroën", "amc": "AMC", "bmw": "BMW", "mg": "MG",
    "austin healey": "Austin-Healey", "austin-healey": "Austin-Healey", "de tomaso": "De Tomaso",
    "detomaso": "De Tomaso",
}

NO_INFORMADO = "No informado"


# ---------------------------------------------------------------- parseadores
def parsear_precio(texto):
    """'Sold for USD $52,000 on 5/12/25' -> (52000.0, True, Timestamp). 'Bid to ...' -> vendido=False."""
    if not isinstance(texto, str):
        return np.nan, None, pd.NaT
    m = re.search(r"(Sold for|Bid to)\s+(?:[A-Z]{3}\s+)?[$€£]?\s*([\d,]+)(?:\s+on\s+(\d{1,2}/\d{1,2}/\d{2,4}))?", texto)
    if not m:
        return np.nan, None, pd.NaT
    precio = float(m.group(2).replace(",", ""))
    vendido = m.group(1) == "Sold for"
    fecha = pd.to_datetime(m.group(3), format="mixed", errors="coerce") if m.group(3) else pd.NaT
    return precio, vendido, fecha


def parsear_km(texto):
    """'45k Miles Shown' / '12,345 Miles' / '80,000 Kilometers' -> kilómetros. 'TMU' o vacío -> NaN."""
    if not isinstance(texto, str):
        return np.nan
    m = re.search(r"(\d[\d,]*(?:\.\d+)?)\s*(k)?\s*(miles|mile|kilometers|kilometres|km)\b", texto, re.IGNORECASE)
    if not m:
        return np.nan  # 'TMU' (kilometraje desconocido) u otro texto sin cifra
    valor = float(m.group(1).replace(",", ""))
    if m.group(2):
        valor *= 1000
    if m.group(3).lower().startswith("mile"):
        valor *= MILLAS_A_KM
    return round(valor, 1)


def normalizar_transmision(texto):
    if not isinstance(texto, str):
        return NO_INFORMADO
    t = texto.lower()
    if re.search(r"\bmanual\b", t):
        return "Manual"
    if re.search(r"\b(automatic|pdk|dsg|tiptronic|cvt|dual-clutch|powerglide|torqueflite)\b", t):
        return "Automática"
    return NO_INFORMADO


def normalizar_marca(texto):
    if not isinstance(texto, str):
        return NO_INFORMADO
    m = re.sub(r"^\s*Make:\s*", "", texto, flags=re.IGNORECASE).strip()
    if not m:
        return NO_INFORMADO
    clave = re.sub(r"\s+", " ", m).lower()
    return ALIAS_MARCAS.get(clave, " ".join(w.capitalize() if w.islower() else w for w in m.split()))


def marca_desde_titulo(titulo):
    """Respaldo: si la página no trae la viñeta 'Make:', busca una marca conocida en el título."""
    if not isinstance(titulo, str):
        return NO_INFORMADO
    candidatas = {m.lower(): m for m in PAIS_ORIGEN}
    candidatas.update({k: v for k, v in ALIAS_MARCAS.items()})
    for nombre in sorted(candidatas, key=len, reverse=True):      # primero los nombres más largos
        if re.search(r"(?<![\w-])" + re.escape(nombre) + r"(?![\w-])", titulo, re.IGNORECASE):
            return candidatas[nombre]
    return NO_INFORMADO


def extraer_anio(titulo):
    if not isinstance(titulo, str):
        return np.nan
    m = re.search(r"\b(18|19|20)\d{2}\b", titulo)
    return int(m.group(0)) if m else np.nan


def primer_entero(texto):
    if not isinstance(texto, str):
        return np.nan
    m = re.search(r"\d[\d,]*", texto)
    return int(m.group(0).replace(",", "")) if m else np.nan


def marcar_outliers_iqr(serie):
    """True donde el valor cae fuera de [Q1 - 1.5·IQR, Q3 + 1.5·IQR]. No elimina nada."""
    q1, q3 = serie.quantile([0.25, 0.75])
    iqr = q3 - q1
    return (serie < q1 - 1.5 * iqr) | (serie > q3 + 1.5 * iqr), q1 - 1.5 * iqr, q3 + 1.5 * iqr


# ---------------------------------------------------------------- pipeline
def limpiar(archivo_entrada="subasta_autos.csv", archivo_salida="autos_limpios.csv",
            archivo_reglas="registro_reglas.json"):
    """Aplica las reglas de limpieza. Devuelve (DataFrame limpio, lista con el registro de reglas)."""
    registro = []

    def log(regla, detalle, afectados=None):
        registro.append({"paso": len(registro) + 1, "regla": regla, "detalle": detalle,
                         "registros_afectados": None if afectados is None else int(afectados)})

    df = pd.read_csv(archivo_entrada)
    log("Carga", f"{len(df)} filas y {df.shape[1]} columnas leídas de {archivo_entrada}", len(df))

    # 1. Nombres de columnas
    df.columns = [re.sub(r"\W+", "_", c.strip().lower()).strip("_") for c in df.columns]
    log("Estandarizar columnas", "minúsculas, sin espacios ni símbolos (snake_case)")

    # 2. Duplicados por URL
    n = len(df)
    df = df.drop_duplicates(subset="url", keep="first")
    log("Duplicados por URL", "se conserva la primera aparición de cada URL", n - len(df))

    # 3. Precio, estado de la subasta y fecha
    parsed = df["resultado_subasta"].apply(parsear_precio)
    precio_texto = pd.to_numeric(df["precio_final"].astype("string").str.replace(r"[^\d.]", "", regex=True),
                                 errors="coerce")
    df["precio_final"] = precio_texto.fillna(parsed.str[0])
    df["vendido"] = parsed.str[1]
    fecha_texto = pd.to_datetime(df["fecha_subasta"], format="mixed", errors="coerce")
    df["fecha_subasta"] = fecha_texto.fillna(pd.to_datetime(parsed.str[2]))
    log("Parsear precio", "se quitan símbolo $, moneda (USD) y comas de precio_final; 'Sold for' = vendido, "
        "'Bid to' = puja máxima sin alcanzar reserva (vendido=False, el precio es la puja)",
        df["precio_final"].notna().sum())
    log("Parsear fecha de subasta", "formato mes/día/año -> datetime", df["fecha_subasta"].notna().sum())

    # 4. Título: No Reserve y año
    df["no_reserve"] = df["titulo"].fillna("").str.contains(r"^\s*No Reserve", case=False, regex=True)
    df["anio"] = pd.to_numeric(df["anio"], errors="coerce").fillna(df["titulo"].apply(extraer_anio))
    log("No Reserve", "True si el título empieza con 'No Reserve:'", df["no_reserve"].sum())
    log("Año a numérico", "texto -> número; si falta, primer número de 4 dígitos (18xx/19xx/20xx) del título",
        df["anio"].notna().sum())

    # 5. Marca, modelo, transmisión
    df["marca"] = df["marca"].apply(normalizar_marca)
    sin_marca = df["marca"] == NO_INFORMADO
    df.loc[sin_marca, "marca"] = df.loc[sin_marca, "titulo"].apply(marca_desde_titulo)
    log("Marca desde el título", "si no hay viñeta 'Make:', se busca una marca conocida en el título",
        (sin_marca & (df["marca"] != NO_INFORMADO)).sum())
    df["modelo"] = (df["modelo"].astype("string").str.replace(r"^\s*Model:\s*", "", regex=True, case=False)
                    .str.strip().replace("", pd.NA).fillna(NO_INFORMADO))
    df["transmision"] = df["transmision"].apply(normalizar_transmision)
    df["pais_origen"] = df["marca"].map(PAIS_ORIGEN).fillna(NO_INFORMADO)
    log("Normalizar marca", "se quita el prefijo 'Make:', alias unificados (VW -> Volkswagen, etc.) y capitalización")
    log("Normalizar transmisión", "Manual / Automática (PDK, DSG, Tiptronic, CVT...) / No informado",
        (df["transmision"] != NO_INFORMADO).sum())
    log("País de origen", "se asigna con un diccionario marca -> país de la marca; sin dato = 'No informado'",
        (df["pais_origen"] != NO_INFORMADO).sum())

    # 6. Kilometraje (a km)
    df["kilometraje_km"] = df["kilometraje"].apply(parsear_km)
    log("Parsear kilometraje", "millas -> km (x1.609344), sufijo 'k' = x1000, 'TMU' o vacío = NaN",
        df["kilometraje_km"].notna().sum())

    # 7. Ubicación, título legal, fotos y comentarios
    df["ubicacion"] = (df["ubicacion"].astype("string").str.replace(r"^\s*Location:\s*", "", regex=True, case=False)
                       .str.strip().replace("", pd.NA).fillna(NO_INFORMADO))
    df["titulo_legal"] = df["titulo_legal"].astype("string").str.strip().fillna(NO_INFORMADO)
    df["fotos"] = df["fotos"].apply(primer_entero)
    df["comentarios"] = df["comentarios"].apply(primer_entero)
    log("Fotos y comentarios", "se extrae el número del texto ('View All 24 Photos' -> 24)")

    # 8. Duplicados por marca-modelo-año (+ precio y fecha para no borrar autos distintos del mismo modelo)
    n = len(df)
    df = df.drop_duplicates(subset=["marca", "modelo", "anio", "precio_final", "fecha_subasta"], keep="first")
    log("Duplicados marca-modelo-año", "misma marca, modelo, año, precio y fecha = misma subasta publicada dos veces",
        n - len(df))

    # 9. Faltantes
    n = len(df)
    df = df.dropna(subset=["precio_final", "anio"])
    log("Eliminar incompletos", "se eliminan filas sin precio_final o sin año (variables indispensables)", n - len(df))
    df["anio"] = df["anio"].astype(int)
    log("Valores faltantes de texto", "marca, modelo, transmisión, ubicación, título legal y país de origen "
        "vacíos se marcan como 'No informado'")
    log("Kilometraje faltante", "se deja en blanco (NaN) y no se imputa; las gráficas lo omiten",
        df["kilometraje_km"].isna().sum())

    # 10. Outliers: solo se documentan
    df["outlier_precio"], lo_p, hi_p = marcar_outliers_iqr(df["precio_final"])
    km = df["kilometraje_km"].dropna()
    fuera_km, lo_k, hi_k = marcar_outliers_iqr(km)
    df["outlier_kilometraje"] = False
    df.loc[km.index, "outlier_kilometraje"] = fuera_km
    log("Outliers de precio (IQR)", f"fuera de [{lo_p:,.0f}, {hi_p:,.0f}]; NO se eliminan, solo se marcan "
        "en la columna outlier_precio", df["outlier_precio"].sum())
    log("Outliers de kilometraje (IQR)", f"fuera de [{lo_k:,.0f}, {hi_k:,.0f}] km; NO se eliminan, solo se marcan "
        "en la columna outlier_kilometraje", df["outlier_kilometraje"].sum())

    columnas = ["url", "titulo", "anio", "marca", "modelo", "pais_origen", "transmision", "kilometraje_km",
                "precio_final", "vendido", "no_reserve", "fecha_subasta", "titulo_legal", "ubicacion",
                "fotos", "comentarios", "outlier_precio", "outlier_kilometraje"]
    df = df[columnas].reset_index(drop=True)
    log("Resultado", f"{len(df)} registros limpios guardados en {archivo_salida}", len(df))

    df.to_csv(archivo_salida, index=False, encoding="utf-8")
    with open(archivo_reglas, "w", encoding="utf-8") as f:
        json.dump(registro, f, ensure_ascii=False, indent=2)
    return df, registro


if __name__ == "__main__":
    df_limpio, reglas = limpiar()
    print(pd.DataFrame(reglas).to_string(index=False))
