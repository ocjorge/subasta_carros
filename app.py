"""Aplicación Flet: Subastas de Autos Clásicos (scraping, limpieza, MongoDB y gráficas)."""
import os

import flet as ft
import pandas as pd

import cleaning
import graficas
import mongo_load
import scraping

CSV_CRUDO = "subastas_carros.csv"
CSV_LIMPIO = "autos_limpios.csv"
REGLAS_JSON = "registro_reglas.json"

MENU = [
    ("Scraping / Generar CSV", ft.Icons.CLOUD_DOWNLOAD),
    ("Limpieza de datos", ft.Icons.CLEANING_SERVICES),
    ("MongoDB", ft.Icons.STORAGE),
    ("Precio final por transmisión (Boxplot)", ft.Icons.CANDLESTICK_CHART),
    ("Histograma precio y kilometraje", ft.Icons.BAR_CHART),
    ("Kilometraje / Año vs precio (Scatter)", ft.Icons.SCATTER_PLOT),
    ("Conteo por marca / país (Barras)", ft.Icons.LEADERBOARD),
]


def cargar_datos():
    """Lee los datos desde MongoDB; si no hay servidor, usa autos_limpios.csv. Devuelve (df, fuente)."""
    try:
        df = mongo_load.leer_dataframe()
        if len(df):
            return df, "MongoDB (proyecto_autos.subastas)"
    except Exception:
        pass
    if os.path.exists(CSV_LIMPIO):
        return pd.read_csv(CSV_LIMPIO), f"archivo {CSV_LIMPIO}"
    return None, None


def main(page: ft.Page):
    page.title = "Subastas de Autos Clásicos"
    page.theme_mode = ft.ThemeMode.LIGHT
    page.padding = 0
    contenido = ft.Container(expand=True, padding=20)

    def titulo(texto):
        return ft.Text(texto, size=24, weight=ft.FontWeight.BOLD)

    # ------------------------------------------------------------- Scraping
    def vista_scraping():
        campo_n = ft.TextField(label="Número de subastas", value="250", width=200)
        barra = ft.ProgressBar(value=0, width=500)
        estado = ft.Text("Sin ejecutar.")
        boton = ft.Button("Generar CSV", icon=ft.Icons.PLAY_ARROW)

        def progreso(idx, total, tit):
            barra.value = idx / total
            estado.value = f"[{idx}/{total}] {tit}"
            page.update()

        def ejecutar(e):
            try:
                n = int(campo_n.value)
            except ValueError:
                estado.value = "Escribe un número válido."
                page.update()
                return
            boton.disabled = True
            estado.value = "Recolectando URLs de subastas..."
            barra.value = None  # barra indeterminada
            page.update()
            try:
                scraping.ejecutar_scraping(paginas=max(2, -(-n // 36)), max_subastas=n,
                                           archivo_salida=CSV_CRUDO, on_progress=progreso)
                filas = len(pd.read_csv(CSV_CRUDO))
                barra.value = 1
                estado.value = f"Listo: {filas} subastas guardadas en {CSV_CRUDO}."
            except Exception as ex:
                barra.value = 0
                estado.value = f"Error: {ex}"
            boton.disabled = False
            page.update()

        boton.on_click = ejecutar
        return ft.Column([titulo("Scraping / Generar CSV"),
                          ft.Text("Descarga subastas finalizadas de Bring a Trailer (tarda varios minutos)."),
                          campo_n, boton, barra, estado], spacing=15)

    # ------------------------------------------------------------- Limpieza
    def vista_limpieza():
        resultado = ft.Column(scroll=ft.ScrollMode.AUTO, expand=True)
        boton = ft.Button("Limpiar datos", icon=ft.Icons.CLEANING_SERVICES)

        def ejecutar(e):
            resultado.controls.clear()
            if not os.path.exists(CSV_CRUDO):
                resultado.controls.append(ft.Text(f"No existe {CSV_CRUDO}. Primero ejecuta el scraping.", color=ft.Colors.RED))
                page.update()
                return
            try:
                df, reglas = cleaning.limpiar(CSV_CRUDO, CSV_LIMPIO, REGLAS_JSON)
            except Exception as ex:
                resultado.controls.append(ft.Text(f"Error: {ex}", color=ft.Colors.RED))
                page.update()
                return
            resultado.controls.append(ft.Text(f"{len(df)} registros limpios guardados en {CSV_LIMPIO}", weight=ft.FontWeight.BOLD))
            tabla = ft.DataTable(
                columns=[ft.DataColumn(ft.Text(c)) for c in ("#", "Regla", "Detalle", "Afectados")],
                rows=[ft.DataRow(cells=[ft.DataCell(ft.Text(str(r["paso"]))),
                                        ft.DataCell(ft.Text(r["regla"])),
                                        ft.DataCell(ft.Container(ft.Text(r["detalle"]), width=650)),
                                        ft.DataCell(ft.Text("" if r["registros_afectados"] is None else str(r["registros_afectados"])))])
                      for r in reglas])
            resultado.controls.append(tabla)
            page.update()

        boton.on_click = ejecutar
        return ft.Column([titulo("Limpieza de datos"), ft.Text(f"Lee {CSV_CRUDO} y genera {CSV_LIMPIO} + {REGLAS_JSON}."),
                          boton, resultado], spacing=15, expand=True)

    # ------------------------------------------------------------- MongoDB
    def vista_mongo():
        uri = ft.TextField(label="URI de MongoDB", value=mongo_load.URI_DEFECTO, width=400)
        resultado = ft.Column(scroll=ft.ScrollMode.AUTO, expand=True)
        boton = ft.Button("Cargar a MongoDB", icon=ft.Icons.UPLOAD)

        def ejecutar(e):
            resultado.controls.clear()
            if not os.path.exists(CSV_LIMPIO):
                resultado.controls.append(ft.Text(f"No existe {CSV_LIMPIO}. Primero ejecuta la limpieza.", color=ft.Colors.RED))
                page.update()
                return
            try:
                r = mongo_load.cargar_csv(CSV_LIMPIO, uri=uri.value)
            except Exception as ex:
                resultado.controls.append(ft.Text(f"No se pudo conectar o cargar: {ex}", color=ft.Colors.RED))
                page.update()
                return
            resultado.controls += [
                ft.Text(f"Base: {r['base']}  |  Colección: {r['coleccion']}", weight=ft.FontWeight.BOLD),
                ft.Text(f"Documentos: {r['conteo']}"),
                ft.Text("Campos: " + ", ".join(r["campos"])),
                ft.Text("Documentos de ejemplo:", weight=ft.FontWeight.BOLD),
            ] + [ft.Text(str(d), selectable=True, size=12) for d in r["ejemplos"]]
            page.update()

        boton.on_click = ejecutar
        return ft.Column([titulo("MongoDB"), ft.Text("Carga autos_limpios.csv en proyecto_autos.subastas y verifica."),
                          uri, boton, resultado], spacing=15, expand=True)

    # ------------------------------------------------------------- Gráficas
    def vista_grafica(nombre_menu, clave):
        imagen = ft.Image(src=b"", visible=False, fit=ft.BoxFit.CONTAIN)
        estado = ft.Text("")
        boton = ft.Button("Generar gráfica", icon=ft.Icons.INSERT_CHART)

        def ejecutar(e):
            df, fuente = cargar_datos()
            if df is None:
                estado.value = f"No hay datos. Genera {CSV_LIMPIO} (limpieza) o carga MongoDB."
                estado.color = ft.Colors.RED
                imagen.visible = False
                page.update()
                return
            try:
                fig = graficas.GRAFICAS[clave](df)
                imagen.src = graficas.figura_a_bytes(fig)
                imagen.visible = True
                estado.value = f"{len(df)} registros desde {fuente}"
                estado.color = None
            except Exception as ex:
                estado.value = f"Error al graficar: {ex}"
                estado.color = ft.Colors.RED
            page.update()

        boton.on_click = ejecutar
        return ft.Column([titulo(nombre_menu), boton, estado, ft.Container(imagen, expand=True)],
                         spacing=15, expand=True, scroll=ft.ScrollMode.AUTO)

    claves = [None, None, None, "boxplot", "histogramas", "scatter", "conteos"]
    constructores = [vista_scraping, vista_limpieza, vista_mongo] + [
        (lambda n=MENU[i][0], c=claves[i]: vista_grafica(n, c)) for i in range(3, 7)]

    def cambiar(e):
        contenido.content = constructores[int(e.control.selected_index)]()
        page.update()

    riel = ft.NavigationRail(
        selected_index=0, label_type=ft.NavigationRailLabelType.ALL, min_width=100, min_extended_width=260,
        extended=True,
        destinations=[ft.NavigationRailDestination(icon=icono, label=texto) for texto, icono in MENU],
        on_change=cambiar)
    contenido.content = constructores[0]()
    page.add(ft.Row([riel, ft.VerticalDivider(width=1), contenido], expand=True))


if __name__ == "__main__":
    ft.run(main)
