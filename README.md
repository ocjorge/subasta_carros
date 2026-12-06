# Subastas de Autos Clásicos

Aplicación en **Flet** para el análisis descriptivo de precios y características de autos clásicos subastados en [Bring a Trailer](https://bringatrailer.com/auctions/results/).

## Estructura

| Archivo | Fase | Descripción |
|---|---|---|
| `scraping.py` | 1 | Scraping de 250 subastas -> `subasta_autos.csv` |
| `scraping_subasta_autos.ipynb` | 1 | Mismo código por etapas + explicación de las expresiones regulares |
| `cleaning.py` | 2 | Limpieza y preprocesamiento -> `autos_limpios.csv` y `registro_reglas.json` |
| `limpieza_datos.ipynb` | 2 | Mismo código por etapas + registro de reglas aplicadas |
| `mongo_load.py` | 3 | Carga a MongoDB (`proyecto_autos.subastas`) y verificación |
| `carga_mongodb.ipynb` | 3 | Mismo código por etapas + conteo, campos y documentos de ejemplo |
| `graficas.py` | 4 | Las 4 gráficas descriptivas (matplotlib / seaborn) |
| `graficas_descriptivas.ipynb` | 4 | Mismo código por etapas, con las 4 gráficas mostradas |
| `app.py` | todas | Aplicación Flet con el menú |
| `requirements.txt` | | Dependencias |

## Instalación

```bash
pip install -r requirements.txt
```

Se necesita Python 3.10+ y un servidor MongoDB local (`mongodb://localhost:27017`) para la Fase 3. Se probó con Flet 1.1.4.

## Ejecución

Opción A, desde la app (menú de izquierda a derecha, en orden):

```bash
python app.py
```

1. **Scraping / Generar CSV** -> `subasta_autos.csv`
2. **Limpieza de datos** -> `autos_limpios.csv` + tabla de reglas
3. **MongoDB** -> carga y verificación (conteo, campos, documentos de ejemplo)
4. **Gráfica Precio Final por transmisión (Boxplot)**
5. **Histograma de precio final y kilometraje**
6. **Kilometraje vs precio final / Año vs precio final (2 subplots, scatter)**
7. **Conteo por marca / Conteo por país de origen (2 subplots, barras)**

Opción B, sin interfaz: `python scraping.py`, luego `python cleaning.py`, luego `python mongo_load.py`.

Las gráficas leen de MongoDB; si no hay servidor, usan `autos_limpios.csv`.

## Fase 1 · Scraping

Detalle completo, con la explicación de cada expresión regular, en `scraping_subasta_autos.ipynb`.

Columnas del CSV crudo: `url, titulo, marca, modelo, anio, precio_final, kilometraje, transmision, pais_origen, fecha_subasta, resultado_subasta, titulo_legal, ubicacion, fotos, comentarios`. Son las variables que pide el proyecto (marca, modelo, año, precio final, kilometraje, transmisión, país de origen, fecha de subasta, URL) más campos de apoyo. Los valores quedan como texto tal cual aparecen (por ejemplo `$52,000`); se convierten en la Fase 2. Si la página no trae las viñetas `Make:`/`Model:`, marca y modelo se toman del título.

| Campo | Patrón | Detecta |
|---|---|---|
| Resultado (precio y fecha) | `(Sold for\|Bid to)\s+(?:USD\s+)?(\$[\d,]+)\s+on\s+(\d{1,2}/\d{1,2}/\d{2,4})` | "Sold for USD $25,000 on 5/12/25" (grupo 2 = precio, grupo 3 = fecha) |
| Año | `\b(?:18\|19\|20)\d{2}\b` | "1987" en el título |
| Fotos | `(?:View\s+All\s+)?\d[\d,]*\s+Photos?\b` | "View All 24 Photos", "50 Photos" |
| Comentarios | `\d[\d,]*\s+Comments?\b` | "42 Comments", "0 COMMENTS" |

## Fase 2 · Limpieza

Reglas principales (el registro completo con conteos se genera en `registro_reglas.json`):

- Nombres de columnas en snake_case.
- Duplicados por URL y por marca-modelo-año-precio-fecha.
- **Precio:** se quitan `$`, moneda y comas. `Sold for` = vendido; `Bid to` = puja que no alcanzó la reserva (`vendido=False`).
- **Kilometraje:** todo a km (millas x 1.609344, `k` = x1000); `TMU` o vacío = `NaN`, sin imputar.
- **Año:** primer número de 4 dígitos del título. **No Reserve:** título que empieza con "No Reserve".
- **Marca y transmisión** normalizadas (Manual / Automática / No informado).
- **País de origen:** país de la marca (diccionario), no la ubicación del vendedor.
- Se eliminan filas sin precio o sin año; el texto faltante pasa a "No informado".
- **Outliers** de precio y kilometraje (regla del IQR): solo se marcan en `outlier_precio` y `outlier_kilometraje`, no se eliminan.

Columnas de `autos_limpios.csv`: `url, titulo, anio, marca, modelo, pais_origen, transmision, kilometraje_km, precio_final, vendido, no_reserve, fecha_subasta, titulo_legal, ubicacion, fotos, comentarios, outlier_precio, outlier_kilometraje`.

## Fase 3 · MongoDB

Base `proyecto_autos`, colección `subastas`. `cargar_csv()` borra el contenido previo, inserta los documentos, crea un índice único por `url` y devuelve el conteo, los campos y documentos de ejemplo.

## Fase 4 · Gráficas

1. Boxplot de precio final por transmisión, No Reserve y marcas frecuentes (escala logarítmica).
2. Histograma + KDE de precio final y de kilometraje.
3. Scatter kilometraje vs precio y año vs precio.
4. Barras de conteo por marca y por país de origen.
