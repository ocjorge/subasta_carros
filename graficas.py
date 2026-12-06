"""Fase 4: gráficas descriptivas. Cada función recibe el DataFrame limpio y devuelve una Figure de matplotlib."""
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import seaborn as sns

sns.set_theme(style="whitegrid")
FMT_USD = matplotlib.ticker.FuncFormatter(lambda v, _: f"${v:,.0f}")


def _sin_no_informado(df, col):
    return df[df[col] != "No informado"]


def grafica_boxplot_precio(df, top_marcas=8):
    """1) Boxplot de precio final por transmisión, No Reserve y marcas frecuentes (3 subplots)."""
    fig, ejes = plt.subplots(1, 3, figsize=(17, 5.5), gridspec_kw={"width_ratios": [1, 1, 2]})
    d = _sin_no_informado(df, "transmision")
    sns.boxplot(data=d, x="transmision", y="precio_final", hue="transmision", legend=False, ax=ejes[0])
    ejes[0].set_title("Por transmisión")

    d2 = df.assign(no_reserve=df["no_reserve"].map({True: "No Reserve", False: "Con reserva"}))
    sns.boxplot(data=d2, x="no_reserve", y="precio_final", hue="no_reserve", legend=False, ax=ejes[1])
    ejes[1].set_title("No Reserve vs con reserva")

    frecuentes = _sin_no_informado(df, "marca")["marca"].value_counts().head(top_marcas).index
    d3 = df[df["marca"].isin(frecuentes)]
    orden = d3.groupby("marca")["precio_final"].median().sort_values(ascending=False).index
    sns.boxplot(data=d3, x="marca", y="precio_final", order=orden, hue="marca", legend=False, ax=ejes[2])
    ejes[2].set_title(f"Marcas más frecuentes (top {top_marcas}, ordenadas por mediana)")
    ejes[2].tick_params(axis="x", rotation=40)

    for ax in ejes:
        ax.set_yscale("log")
        ax.yaxis.set_major_formatter(FMT_USD)
        ax.set_xlabel("")
        ax.set_ylabel("Precio final (escala logarítmica)")
    fig.suptitle("Precio final de subasta: medianas, rangos y outliers", fontsize=14)
    fig.tight_layout()
    return fig


def grafica_histogramas(df):
    """2) Histograma + KDE de precio final y de kilometraje (2 subplots)."""
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(14, 5))
    sns.histplot(df["precio_final"], kde=True, bins=40, ax=a1, color="#4C72B0")
    a1.axvline(df["precio_final"].median(), color="red", ls="--", label="Mediana")
    a1.xaxis.set_major_formatter(FMT_USD)
    a1.set(title="Distribución del precio final", xlabel="Precio final (USD)", ylabel="Subastas")
    a1.legend()
    km = df["kilometraje_km"].dropna()
    sns.histplot(km, kde=True, bins=40, ax=a2, color="#55A868")
    a2.axvline(km.median(), color="red", ls="--", label="Mediana")
    a2.set(title=f"Distribución del kilometraje (n={len(km)})", xlabel="Kilometraje (km)", ylabel="Subastas")
    a2.legend()
    fig.tight_layout()
    return fig


def grafica_scatter(df):
    """3) Dispersión kilometraje vs precio final y año vs precio final (2 subplots)."""
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(14, 5.5))
    d = df.dropna(subset=["kilometraje_km"])
    a1.scatter(d["kilometraje_km"], d["precio_final"], alpha=0.55, s=22, color="#4C72B0")
    a1.set(title=f"Kilometraje vs precio final (n={len(d)})", xlabel="Kilometraje (km)", ylabel="Precio final (USD)")
    a2.scatter(df["anio"], df["precio_final"], alpha=0.55, s=22, color="#C44E52")
    a2.set(title="Año vs precio final", xlabel="Año del auto", ylabel="Precio final (USD)")
    for ax in (a1, a2):
        ax.set_yscale("log")
        ax.yaxis.set_major_formatter(FMT_USD)
    fig.tight_layout()
    return fig


def grafica_conteos(df, top_marcas=15):
    """4) Barras de conteo por marca y por país de origen (2 subplots)."""
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(15, 6))
    marcas = _sin_no_informado(df, "marca")["marca"].value_counts().head(top_marcas)
    if len(marcas):
        sns.barplot(x=marcas.values, y=marcas.index, hue=marcas.index, legend=False, ax=a1)
    else:
        a1.text(0.5, 0.5, "Sin datos de marca", ha="center", transform=a1.transAxes)
    a1.set(title=f"Subastas por marca (top {top_marcas})", xlabel="Número de subastas", ylabel="")
    paises = _sin_no_informado(df, "pais_origen")["pais_origen"].value_counts()
    if len(paises):
        sns.barplot(x=paises.values, y=paises.index, hue=paises.index, legend=False, ax=a2)
    else:
        a2.text(0.5, 0.5, "Sin datos de país de origen", ha="center", transform=a2.transAxes)
    a2.set(title="Subastas por país de origen de la marca", xlabel="Número de subastas", ylabel="")
    for ax in (a1, a2):
        for c in ax.containers:
            ax.bar_label(c, padding=3)
    fig.tight_layout()
    return fig


GRAFICAS = {
    "boxplot": grafica_boxplot_precio,
    "histogramas": grafica_histogramas,
    "scatter": grafica_scatter,
    "conteos": grafica_conteos,
}


def figura_a_bytes(fig):
    """Convierte una Figure en bytes PNG (para mostrarla en Flet)."""
    import io

    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=100)
    plt.close(fig)
    return buf.getvalue()
