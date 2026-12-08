"""Aplicación Flet: Subastas de Autos Clásicos (scraping, limpieza, MongoDB y gráficas)."""
import os

import flet as ft
import pandas as pd

import cleaning
import graficas
import mongo_load
import scraping

CSV_CRUDO = "subasta_autos.csv"
CSV_LIMPIO = "autos_limpios.csv"
REGLAS_JSON = "registro_reglas.json"

# Paleta (autos clásicos: azul marino + rojo carmín + dorado)
AZUL = "#1F2A44"
AZUL_CLARO = "#2C3A5E"
ROJO = "#C0392B"
DORADO = "#E3B23C"
FONDO = "#F3F5FA"

DESARROLLADORES = ["Castillo Terron Ramon", "Martínez Rodríguez Omar", "Ortiz Ceballos Jorge"]

MENU = [
    ("Scraping / Generar CSV", ft.Icons.CLOUD_DOWNLOAD, "#2E86DE"),
    ("Limpieza de datos", ft.Icons.CLEANING_SERVICES, "#27AE60"),
    ("MongoDB", ft.Icons.STORAGE, "#16A085"),
    ("Gráfica Precio Final por transmisión (Boxplot)", ft.Icons.CANDLESTICK_CHART, "#E67E22"),
    ("Histograma de precio final y kilometraje", ft.Icons.BAR_CHART, "#8E44AD"),
    ("Kilometraje vs precio final / Año vs precio final (2 subplots, scatter)", ft.Icons.SCATTER_PLOT, "#E84393"),
    ("Conteo por marca / Conteo por país de origen (2 subplots, barras)", ft.Icons.LEADERBOARD, "#F1C40F"),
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
    page.bgcolor = FONDO
    page.window.width = 1280
    page.window.height = 800
    contenido = ft.Container(expand=True, padding=25, bgcolor=ft.Colors.WHITE, border_radius=14,
                             margin=ft.Margin.all(15), shadow=ft.BoxShadow(blur_radius=12, color="#22000000"))
    selector_archivo = ft.FilePicker()  # diálogo nativo para "Guardar imagen"

    def titulo(texto, color=ROJO):
        return ft.Column([ft.Text(texto, size=24, weight=ft.FontWeight.BOLD, color=AZUL),
                          ft.Container(height=4, width=90, bgcolor=color, border_radius=2)], spacing=6)

    def crear_boton(texto, icono):
        return ft.Button(texto, icon=icono, bgcolor=ROJO, color=ft.Colors.WHITE,
                         style=ft.ButtonStyle(shape=ft.RoundedRectangleBorder(radius=8)))

    # ------------------------------------------------------------- Scraping
    def vista_scraping():
        campo_n = ft.TextField(label="Número de subastas", value="250", width=200)
        barra = ft.ProgressBar(value=0, width=500, color=ROJO, bgcolor="#E5E8EF")
        estado = ft.Text("Sin ejecutar.")
        boton = crear_boton("Generar CSV", ft.Icons.PLAY_ARROW)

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
        boton = crear_boton("Limpiar datos", ft.Icons.CLEANING_SERVICES)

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
        boton = crear_boton("Cargar a MongoDB", ft.Icons.UPLOAD)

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
        boton = crear_boton("Generar gráfica", ft.Icons.INSERT_CHART)
        boton_guardar = crear_boton("Guardar imagen", ft.Icons.SAVE_ALT)
        boton_guardar.bgcolor = AZUL
        boton_guardar.disabled = True
        png = {"bytes": None}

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
                png["bytes"] = graficas.figura_a_bytes(fig)
                imagen.src = png["bytes"]
                imagen.visible = True
                boton_guardar.disabled = False
                estado.value = f"{len(df)} registros desde {fuente}"
                estado.color = None
            except Exception as ex:
                estado.value = f"Error al graficar: {ex}"
                estado.color = ft.Colors.RED
            page.update()

        async def guardar(e):
            if not png["bytes"]:
                return
            ruta = await selector_archivo.save_file(
                dialog_title="Guardar gráfica como", file_name=f"grafica_{clave}.png",
                file_type=ft.FilePickerFileType.CUSTOM, allowed_extensions=["png"], src_bytes=png["bytes"])
            if not ruta:
                return  # el usuario canceló
            if not ruta.lower().endswith(".png"):
                ruta += ".png"
            try:
                with open(ruta, "wb") as f:
                    f.write(png["bytes"])
                estado.value = f"Imagen guardada en {ruta}"
                estado.color = ft.Colors.GREEN_700
            except Exception as ex:
                estado.value = f"No se pudo guardar la imagen: {ex}"
                estado.color = ft.Colors.RED
            page.update()

        boton.on_click = ejecutar
        boton_guardar.on_click = guardar
        return ft.Column([titulo(nombre_menu), ft.Row([boton, boton_guardar], spacing=10), estado,
                          ft.Container(imagen, expand=True)],
                         spacing=15, expand=True, scroll=ft.ScrollMode.AUTO)

    claves = [None, None, None, "boxplot", "histogramas", "scatter", "conteos"]
    constructores = [vista_scraping, vista_limpieza, vista_mongo] + [
        (lambda n=MENU[i][0], c=claves[i]: vista_grafica(n, c)) for i in range(3, 7)]

    # ------------------------------------------------------------- Menú lateral
    items = []

    def seleccionar(indice):
        for k, it in enumerate(items):
            activo = k == indice
            it.bgcolor = AZUL_CLARO if activo else None
            it.border = ft.Border.only(left=ft.BorderSide(4, MENU[k][2])) if activo else None
            it.content.controls[1].weight = ft.FontWeight.BOLD if activo else ft.FontWeight.NORMAL
        contenido.content = constructores[indice]()
        page.update()

    for k, (texto, icono, color) in enumerate(MENU):
        items.append(ft.Container(
            content=ft.Row([ft.Icon(icono, color=color, size=22),
                            ft.Text(texto, color=ft.Colors.WHITE, size=14, expand=True)], spacing=12),
            padding=ft.Padding.symmetric(horizontal=14, vertical=12), border_radius=8, ink=True,
            on_click=lambda e, k=k: seleccionar(k)))

    sidebar = ft.Container(
        width=330, bgcolor=AZUL, padding=ft.Padding.symmetric(horizontal=10, vertical=15),
        content=ft.Column([ft.Text("MENÚ", size=12, color=DORADO, weight=ft.FontWeight.BOLD)] + items, spacing=6))

    # ------------------------------------------------------------- Acerca de
    def mostrar_desarrolladores(e):
        page.show_dialog(ft.AlertDialog(
            title=ft.Row([ft.Icon(ft.Icons.GROUPS, color=ROJO), ft.Text("Desarrolladores", color=AZUL)]),
            content=ft.Column([ft.Row([ft.Icon(ft.Icons.PERSON, color=AZUL), ft.Text(n, size=16)])
                               for n in DESARROLLADORES], tight=True, spacing=10),
            actions=[ft.TextButton("Cerrar", on_click=lambda ev: page.pop_dialog())]))

    page.appbar = ft.AppBar(
        leading=ft.Icon(ft.Icons.DIRECTIONS_CAR, color=DORADO), bgcolor=AZUL, center_title=False,
        title=ft.Text("Subastas de Autos Clásicos", color=ft.Colors.WHITE, weight=ft.FontWeight.BOLD),
        actions=[ft.PopupMenuButton(
            content=ft.Container(ft.Row([ft.Text("Acerca de", color=ft.Colors.WHITE), 
                                         ft.Icon(ft.Icons.ARROW_DROP_DOWN, color=ft.Colors.WHITE)], spacing=2),
                                 padding=ft.Padding.symmetric(horizontal=14)),
            items=[ft.PopupMenuItem(content="Desarrolladores", icon=ft.Icons.GROUPS,
                                    on_click=mostrar_desarrolladores)])])

    contenido.content = constructores[0]()
    page.add(ft.Row([sidebar, contenido], expand=True, spacing=0))
    seleccionar(0)


if __name__ == "__main__":
    ft.run(main)