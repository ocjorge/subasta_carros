"""Fase 1: scraping de subastas finalizadas de Bring a Trailer.

Uso:  python scraping.py   (o importar ejecutar_scraping desde la app Flet)
"""
import csv
import json
import random
import re
import time

import requests
from bs4 import BeautifulSoup

URL_RESULTADOS = "https://bringatrailer.com/auctions/results/"
URL_API_PAGINACION = "https://bringatrailer.com/wp-json/bringatrailer/1.0/data/listings-filter"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/129.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
    "Referer": "https://bringatrailer.com/auctions/results/",
}


def extraer_json_desde_script(html: str, nombre_var: str) -> dict | None:
    """Localiza el bloque JSON embebido en un <script> con el nombre dado."""
    soup = BeautifulSoup(html, "lxml")
    for script in soup.find_all("script"):
        contenido = script.string or script.get_text()
        if nombre_var in contenido:
            inicio = contenido.find("{", contenido.find(nombre_var))
            if inicio == -1:
                continue
            nivel = 0
            en_comillas = False
            escape = False
            for i in range(inicio, len(contenido)):
                c = contenido[i]
                if escape:
                    escape = False
                    continue
                if c == "\\":
                    escape = True
                    continue
                if c == '"':
                    en_comillas = not en_comillas
                    continue
                if not en_comillas:
                    if c == "{":
                        nivel += 1
                    elif c == "}":
                        nivel -= 1
                        if nivel == 0:
                            try:
                                return json.loads(contenido[inicio : i + 1])
                            except json.JSONDecodeError:
                                break
    return None


def obtener_urls_subastas(session: requests.Session, paginas: int = 8) -> list[str]:
    """Recolecta las URLs de subastas pasadas."""
    urls = []

    resp = session.get(URL_RESULTADOS, timeout=30)
    resp.raise_for_status()

    data_inicial = extraer_json_desde_script(resp.text, "auctionsCompletedInitialData")
    base_filter = {}
    if data_inicial:
        base_filter = data_inicial.get("base_filter", {})
        for item in data_inicial.get("items", []):
            if item.get("url"):
                urls.append(item["url"])

    # Resto de páginas por la API JSON
    headers_ajax = {
        "X-Requested-With": "XMLHttpRequest",
        "Accept": "application/json, text/javascript, */*; q=0.01",
    }
    for pagina in range(2, paginas + 1):
        time.sleep(random.uniform(1.5, 2.5))
        params = {
            "page": pagina,
            "per_page": 36,
            "get_items": 1,
            "get_stats": 0,
            "sort": "td",
        }
        for k, v in base_filter.items():
            if isinstance(v, list):
                for idx_v, elem in enumerate(v):
                    params[f"base_filter[{k}][{idx_v}]"] = elem
            elif v is not None:
                params[f"base_filter[{k}]"] = v

        try:
            r_pag = session.get(
                URL_API_PAGINACION, params=params, headers=headers_ajax, timeout=30
            )
            if r_pag.status_code == 200:
                datos_pag = r_pag.json()
                items_pag = datos_pag.get("items", [])
                if not items_pag:
                    break
                for item in items_pag:
                    if item.get("url"):
                        urls.append(item["url"])
            else:
                print(f" En {pagina}: Código HTTP {r_pag.status_code} ")
                break
        except Exception as e:
            print(f"Aviso error en página {pagina}: {e}")
            break

    # Respaldo HTML si la paginación JSON no alcanzó el objetivo
    if len(dict.fromkeys(urls)) <= 36 and paginas > 1:
        decadas = ["1960s", "1970s", "1980s", "1990s", "2000s", "2010s", "2020s"]
        for dec in decadas[: paginas - 1]:
            time.sleep(random.uniform(1.5, 2.5))
            r_dec = session.get(f"{URL_RESULTADOS}?decade={dec}", timeout=30)
            if r_dec.status_code == 200:
                data_dec = extraer_json_desde_script(r_dec.text, "auctionsCompletedInitialData")
                if data_dec and "items" in data_dec:
                    nuevas = [it["url"] for it in data_dec["items"] if it.get("url")]
                    urls.extend(nuevas)

    return list(dict.fromkeys(urls))


def extraer_campos(html: str, url: str) -> dict:
    soup = BeautifulSoup(html, "lxml")
    texto_pagina = soup.get_text(" ", strip=True)

    h1 = soup.find("h1")
    # Título completo (incluye 'No Reserve:', año, marca y modelo juntos)
    titulo = h1.get_text(strip=True) if h1 else None

    # Resultado de la subasta: "Sold for USD $25,000 on 5/12/25" o "Bid to $20,000 on 5/12/25"
    match_resultado = re.search(
        r"(?:Sold for|Bid to)\s+(?:USD\s+)?\$[\d,]+\s+on\s+\d{1,2}/\d{1,2}/\d{2,4}",
        texto_pagina,
    )
    resultado_subasta = match_resultado.group(0) if match_resultado else None

    # Lista de viñetas técnicas
    essentials_box = soup.find(class_=re.compile(r"essentials", re.IGNORECASE))
    items_essentials = (
        [li.get_text(" ", strip=True) for li in essentials_box.find_all("li")]
        if essentials_box
        else []
    )

    marca = None
    modelo = None
    ubicacion = None
    kilometraje = None
    transmision = None

    for item in items_essentials:
        if item.startswith("Make:"):
            marca = item
        elif item.startswith("Model:"):
            modelo = item
        elif item.startswith("Location:"):
            ubicacion = item
        elif not kilometraje and re.search(r"\b(miles|kilometers|km|tmu)\b", item, re.IGNORECASE):
            kilometraje = item
        elif not transmision and re.search(
            r"\b(manual|automatic|pdk|dsg|tiptronic|cvt|transmission|gearbox|transaxle|speed)\b",
            item,
            re.IGNORECASE,
        ):
            transmision = item

    # Estatus del título legal (ej. 'Clean California Title', 'Salvage Title', 'Bill of Sale')
    match_titulo_legal = re.search(
        r"\b(?:Clean|Salvage|Rebuilt|Reconstructed|Duplicate|Bonded)\s+(?:[A-Za-z]+\s+){0,2}Title\b|\bBill of Sale\b",
        texto_pagina,
        re.IGNORECASE,
    )
    titulo_legal = match_titulo_legal.group(0) if match_titulo_legal else None

    # NUEVA: fotos -> "View All 24 Photos", "50 Photos", "view all 3 photos"
    patron = r"(?:View\s+All\s+)?\d[\d,]*\s+Photos?\b"
    match_fotos = re.search(patron, texto_pagina, re.IGNORECASE)
    fotos = match_fotos.group(0) if match_fotos else None

    # NUEVA: comentarios -> "42 Comments", "150 comments", "0 COMMENTS"
    patron = r"\d[\d,]*\s+Comments?\b"
    match_comentarios = re.search(patron, texto_pagina, re.IGNORECASE)
    comentarios = match_comentarios.group(0) if match_comentarios else None

    return {
        "url": url,
        "titulo": titulo,
        "resultado_subasta": resultado_subasta,
        "marca": marca,
        "modelo": modelo,
        "kilometraje": kilometraje,
        "transmision": transmision,
        "titulo_legal": titulo_legal,
        "ubicacion": ubicacion,
        "fotos": fotos,
        "comentarios": comentarios,
    }


def ejecutar_scraping(paginas: int = 8, max_subastas: int = 250, archivo_salida: str = "subastas_carros.csv",
                      on_progress=None):
    """Descarga los datos y los guarda directamente en un archivo CSV.

    on_progress: función opcional f(idx, total, titulo) para que una GUI (Flet) muestre el avance.
    """
    columnas = [
        "url", "titulo", "resultado_subasta", "marca", "modelo", "kilometraje",
        "transmision", "titulo_legal", "ubicacion", "fotos", "comentarios",
    ]

    with requests.Session() as session:
        session.headers.update(HEADERS)
        # Recolectando enlaces de subastas
        enlaces = obtener_urls_subastas(session, paginas=paginas)[:max_subastas]
        print(f"URLs recolectadas: {len(enlaces)}")

        with open(archivo_salida, "w", newline="", encoding="utf-8") as f_csv:
            writer = csv.DictWriter(f_csv, fieldnames=columnas)
            writer.writeheader()

            for idx, url in enumerate(enlaces, start=1):
                try:
                    time.sleep(random.uniform(1.5, 3.0))
                    resp = session.get(url, timeout=30)
                    if resp.status_code != 200:
                        print(f"[{idx}/{len(enlaces)}] HTTP {resp.status_code} en {url}")
                        continue

                    fila = extraer_campos(resp.text, url)
                    writer.writerow(fila)
                    print(f"[{idx}/{len(enlaces)}] Guardado -> {fila['titulo']}")
                    if on_progress:
                        on_progress(idx, len(enlaces), fila["titulo"])

                except requests.RequestException as e:
                    print(f"[{idx}/{len(enlaces)}] Error de red en {url}: {e}")


if __name__ == "__main__":
    ejecutar_scraping(paginas=8, max_subastas=250)
