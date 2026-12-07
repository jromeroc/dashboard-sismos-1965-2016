# -*- coding: utf-8 -*-
"""
Dashboard interactivo: Sismos significativos en el mundo (1965–2016)
-------------------------------------------------------------------
Fuente: USGS — "Significant Earthquakes 1965–2016" (archivo database.csv,
eventos de magnitud ≥ 5,5).

Audiencia: directivos y equipos de gestión del riesgo (lenguaje no técnico).

Ejecución local:
    python -m streamlit run app.py
(El archivo database.csv debe estar en la misma carpeta que app.py;
si no está, la app permite subirlo desde el navegador.)

Versión ajustada tras la revisión con IA (ejercicio T4-B).
"""

import io
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import plotly.express as px
import seaborn as sns
import streamlit as st
from scipy import stats

# ===========================================================================
# 1. CONFIGURACIÓN Y CONSTANTES
# ===========================================================================
st.set_page_config(
    page_title="Sismos significativos 1965–2016",
    page_icon="🌎",
    layout="wide",
)
sns.set_theme(style="whitegrid", context="notebook")

ARCHIVO_DATOS = Path(__file__).parent / "database.csv"

# Solo se leen las columnas que usa el tablero (menos memoria y carga más rápida)
COLUMNAS = ["Date", "Time", "Latitude", "Longitude", "Type", "Depth", "Magnitude", "Status"]

# Orden, etiquetas y colores fijos: cada categoría tiene el mismo color en todos los gráficos
ORDEN_STATUS = ["Automatic", "Reviewed"]
ETIQUETA_STATUS = {"Automatic": "Automático", "Reviewed": "Revisado"}
COLORES_STATUS = {"Automatic": "#8E9AAF", "Reviewed": "#2E86AB"}
ORDEN_PROF = ["Superficial", "Intermedio", "Profundo"]
COLORES_PROF = {"Superficial": "#E4572E", "Intermedio": "#F3A712", "Profundo": "#29335C"}

MIN_REGISTROS_GRAFICO = 2  # mínimo de sismos para dibujar un gráfico con sentido
EPS = 1e-9                  # margen para no perder sismos justo en el borde del slider

# Recuadro APROXIMADO alrededor de Colombia (incluye zonas de países vecinos)
ZONA_COLOMBIA = {"lat": (-4.2, 12.5), "lon": (-79.0, -66.8)}


# ===========================================================================
# 2. FUNCIONES DE DATOS
# ===========================================================================
def preparar_datos(df: pd.DataFrame) -> tuple[pd.DataFrame, int]:
    """Deja el DataFrame listo: fechas, año, categoría de profundidad y
    solo sismos (excluye explosiones). Devuelve también cuántos se excluyeron."""
    # --- Fecha: unir Date + Time -------------------------------------------
    # Casi todos vienen como "01/02/1965" y "13:44:18"; tres registros vienen en
    # formato ISO completo ("1975-02-23T02:58:41.000Z") y se convierten aparte.
    es_iso = df["Date"].astype(str).str.contains("T", na=False)
    fecha = pd.Series(pd.NaT, index=df.index, dtype="datetime64[ns]")
    fecha[~es_iso] = pd.to_datetime(
        df.loc[~es_iso, "Date"].astype(str) + " " + df.loc[~es_iso, "Time"].astype(str),
        format="%m/%d/%Y %H:%M:%S", errors="coerce",
    )
    fecha[es_iso] = pd.to_datetime(df.loc[es_iso, "Date"], utc=True, errors="coerce").dt.tz_localize(None)
    df["Fecha"] = fecha

    # --- Solo sismos: se excluyen explosiones nucleares y otros eventos ------
    n_excluidos = int((df["Type"] != "Earthquake").sum())
    df = df[df["Type"] == "Earthquake"].copy()

    # --- Categoría de profundidad (criterio USGS) ----------------------------
    # Superficial: 0–70 km | Intermedio: 70–300 km | Profundo: > 300 km
    df["Categoria_Profundidad"] = pd.cut(
        df["Depth"], bins=[-np.inf, 70, 300, np.inf], labels=ORDEN_PROF
    )

    df = df.dropna(subset=["Fecha", "Magnitude", "Depth", "Status"])
    df["Año"] = df["Fecha"].dt.year.astype(int)
    return df, n_excluidos


@st.cache_data(show_spinner="Cargando y preparando los datos...")
def cargar_desde_ruta(ruta: str, mtime: float) -> tuple[pd.DataFrame, int]:
    """Lee el CSV del disco. 'mtime' hace que la caché se renueve si el archivo cambia."""
    return preparar_datos(pd.read_csv(ruta, usecols=COLUMNAS))


@st.cache_data(show_spinner="Cargando y preparando los datos...")
def cargar_desde_bytes(contenido: bytes) -> tuple[pd.DataFrame, int]:
    """Lee el CSV subido desde el navegador."""
    return preparar_datos(pd.read_csv(io.BytesIO(contenido), usecols=COLUMNAS))


def obtener_datos():
    """Busca database.csv junto a app.py; si no existe, pide subirlo."""
    if ARCHIVO_DATOS.exists():
        return cargar_desde_ruta(str(ARCHIVO_DATOS), ARCHIVO_DATOS.stat().st_mtime)
    st.warning("No encontré el archivo **database.csv** en la carpeta de la aplicación. "
               "Puedes subirlo aquí:")
    subido = st.file_uploader("Sube el archivo database.csv", type="csv")
    return None if subido is None else cargar_desde_bytes(subido.getvalue())


@st.cache_data
def a_csv(tabla: pd.DataFrame) -> bytes:
    """Genera el CSV de descarga solo cuando cambian los datos filtrados."""
    return tabla.to_csv(index=False).encode("utf-8")


def fmt(numero, decimales: int = 2) -> str:
    """Formato numérico colombiano: 23.232 / 5,88."""
    if numero is None or (isinstance(numero, float) and np.isnan(numero)):
        return "—"
    texto = f"{numero:,.{decimales}f}"
    return texto.replace(",", "X").replace(".", ",").replace("X", ".")


# ===========================================================================
# 3. FUNCIONES DE GRÁFICOS
# ===========================================================================
def mostrar_figura(fig):
    """Muestra una figura de matplotlib y libera memoria."""
    st.pyplot(fig, width="stretch")
    plt.close(fig)


def grafico_mapa(datos: pd.DataFrame, titulo: str):
    """Mapa interactivo con continentes: color = profundidad, tamaño = magnitud.
    Permite acercar y ver los datos de cada sismo al pasar el mouse."""
    datos = datos.assign(
        Profundidad=datos["Categoria_Profundidad"].astype(str),
        # El tamaño crece rápido con la magnitud para resaltar los sismos grandes
        Tamano=(datos["Magnitude"] - 5.3) ** 2.5,
        Fecha_txt=datos["Fecha"].dt.strftime("%d/%m/%Y"),
    ).sort_values("Magnitude")  # los grandes se dibujan encima
    fig = px.scatter_geo(
        datos, lat="Latitude", lon="Longitude",
        color="Profundidad", color_discrete_map=COLORES_PROF,
        category_orders={"Profundidad": ORDEN_PROF},
        size="Tamano", size_max=16, opacity=0.6,
        projection="natural earth", title=titulo,
        hover_data={"Fecha_txt": True, "Magnitude": ":.1f", "Depth": ":.0f",
                    "Tamano": False, "Latitude": False, "Longitude": False},
        labels={"Fecha_txt": "Fecha", "Magnitude": "Magnitud", "Depth": "Profundidad (km)",
                "Profundidad": "Profundidad"},
    )
    fig.update_geos(showcountries=True, countrycolor="#BBBBBB", showland=True,
                    landcolor="#F2F2F2", showocean=True, oceancolor="#DCEBF5")
    fig.update_layout(height=560, margin=dict(l=0, r=0, t=50, b=0),
                      legend=dict(orientation="h", y=-0.02))
    st.plotly_chart(fig, width="stretch")


def grafico_sismos_por_anio(datos: pd.DataFrame):
    """Serie anual total con línea de tendencia y título en lenguaje cotidiano."""
    por_anio = datos.groupby("Año").size()
    fig, ax = plt.subplots(figsize=(13, 4.5))
    ax.plot(por_anio.index, por_anio.values, color="#2E86AB", lw=2, marker="o", markersize=3)
    z = np.polyfit(por_anio.index, por_anio.values, 1)
    ax.plot(por_anio.index, np.polyval(z, por_anio.index), "--", color="grey",
            label="Tendencia general")
    ax.legend(frameon=False)
    ax.set_title("Cada año se registran más sismos, en buena parte gracias a mejores equipos de detección")
    ax.set_xlabel("Año")
    ax.set_ylabel("Sismos registrados en el año")
    ax.xaxis.set_major_locator(plt.MaxNLocator(integer=True))
    fig.tight_layout()
    mostrar_figura(fig)


# ===========================================================================
# 4. TEXTOS DE LA NARRATIVA (Hallazgos) — redacción propia del estudiante,
#    resultado del ejercicio de IA T4-C. Responden en orden las 4 preguntas.
# ===========================================================================
TEXTO_QUE_ANALICE = """
En este tablero exploré 23.232 registros de sismos fuertes (de magnitud 5,5 o superior) ocurridos
en todo el mundo entre 1965 y 2016, recopilados por el Servicio Geológico de Estados Unidos (USGS).
Más allá de ver dónde ocurren, qué tan profundos son o cómo han cambiado con el tiempo, este
análisis me resultó especialmente interesante porque me permite entender mejor el contexto sísmico
en el que está ubicada Colombia dentro del panorama global.
"""

TEXTO_QUE_ENCONTRE = """
- **No es que hoy tiemble más, es que ahora medimos mejor:** al mirar los datos año por año, se
  pasó de unos 340 sismos registrados en 1965 a cerca de 470 en 2016. Aunque a primera vista parece
  que el planeta está más activo, lo más probable es que este aumento se deba en buena parte a que
  hoy contamos con redes de sensores mucho más amplias y precisas, capaces de detectar eventos que
  antes pasaban desapercibidos. Una pista que respalda esta hipótesis es que la magnitud promedio
  bajó con los años, lo que sugiere que ahora captamos sismos más pequeños que antes no quedaban en
  el registro. Por su parte, el pico aislado de más de 700 registros en 2011 es una excepción
  puntual, explicada por la enorme cantidad de réplicas tras el terremoto de Japón.
- **La mayoría de los sismos fuertes son superficiales:** gran parte de los terremotos ocurre cerca
  de la superficie, y es justo en este grupo donde aparecen los más extremos (cercanos a magnitud
  9,0). Esto es clave porque, al liberarse la energía más cerca de nosotros, son los que más fuerte
  se sienten y los que mayor daño suelen causar en las ciudades.
- **Siempre tiembla en los mismos lugares:** los sismos no se reparten al azar por el mapa; se
  concentran de forma constante en los bordes de las placas tectónicas (los grandes bloques en los
  que se divide la corteza terrestre) y, sobre todo, en el Cinturón de Fuego (la franja de volcanes
  y zonas sísmicas que rodea el océano Pacífico).
- **Registros automáticos vs. revisados por expertos:** en promedio, los sistemas automáticos
  marcan una magnitud ligeramente más alta que los revisados por personas (6,01 frente a 5,87).
  Aunque esa diferencia de 0,14 puntos de magnitud es real, en la práctica es mínima y responde más
  a la época en que se tomaron los registros y a la evolución de los sistemas que a un mal
  funcionamiento de las máquinas.
"""

TEXTO_QUE_SIGNIFICA = """
- **El riesgo está bien ubicado:** saber que los terremotos más dañinos son superficiales y se
  repiten en las mismas franjas del planeta confirma que, aunque no podamos predecir la fecha exacta
  de un sismo, sí sabemos con bastante claridad dónde debemos concentrar nuestros esfuerzos de
  preparación.
- **Cuidado con las falsas alarmas:** entender que el aumento en las gráficas responde a mejor
  tecnología —y no a un planeta fuera de control— evita sacar conclusiones alarmistas al leer
  reportes históricos.
- **No todas las décadas se pueden comparar igual:** como los equipos, la cobertura de los sensores
  y los métodos de registro cambiaron mucho entre 1965 y 2016, las cifras de distintas épocas no son
  directamente comparables entre sí sin tener en cuenta ese contexto técnico.
"""

TEXTO_RECOMENDACIONES = """
- **Priorizar la prevención donde realmente importa:** enfocar la inversión en construcciones
  sismorresistentes, planes de evacuación y educación ciudadana en las regiones sobre el Cinturón de
  Fuego y zonas con historial de sismos superficiales.
- **Usar los datos históricos con criterio:** cuando se utilice este tipo de información para
  planear o evaluar riesgos, considerar siempre el periodo y la forma en que se midieron los
  eventos, y trabajar preferiblemente con los registros revisados por expertos para asegurar mayor
  consistencia.
- **Comunicar las tendencias con contexto:** cada vez que se compartan cifras históricas con el
  público o con tomadores de decisiones, explicar siempre el papel que ha jugado la mejora en los
  sensores para que la conversación se centre en la prevención y no en el miedo.
"""


# ===========================================================================
# 5. CARGA DE DATOS
# ===========================================================================
resultado = obtener_datos()
if resultado is None:
    st.stop()
df, n_excluidos = resultado

MAG_MIN, MAG_MAX = float(df["Magnitude"].min()), float(df["Magnitude"].max())
ANIO_MIN, ANIO_MAX = int(df["Año"].min()), int(df["Año"].max())
STATUS_DISP = [s for s in ORDEN_STATUS if s in df["Status"].unique()]
VALORES_INICIALES = {
    "f_status": STATUS_DISP,
    "f_prof": ORDEN_PROF,
    "f_mag": (MAG_MIN, MAG_MAX),
    "f_anio": (ANIO_MIN, ANIO_MAX),
}

# Los filtros se controlan con st.session_state para poder restablecerlos
for clave, valor in VALORES_INICIALES.items():
    st.session_state.setdefault(clave, valor)


def restablecer_filtros():
    """Devuelve todos los filtros a su valor inicial."""
    for clave, valor in VALORES_INICIALES.items():
        st.session_state[clave] = valor


# ===========================================================================
# 6. FILTROS (SIDEBAR)
# ===========================================================================
st.sidebar.header("🔎 Filtros")
st.sidebar.caption("Las secciones 1 a 3 se actualizan con lo que elijas aquí.")

sel_status = st.sidebar.multiselect(
    "Tipo de registro", options=STATUS_DISP, key="f_status",
    format_func=lambda s: ETIQUETA_STATUS.get(s, s),
    help="Automático: calculado por los equipos sin revisión humana. "
         "Revisado: verificado por un sismólogo.",
)
sel_prof = st.sidebar.multiselect(
    "Profundidad del sismo", options=ORDEN_PROF, key="f_prof",
    help="Superficial: 0–70 km · Intermedio: 70–300 km · Profundo: más de 300 km",
)
sel_mag = st.sidebar.slider("Rango de magnitud", min_value=MAG_MIN, max_value=MAG_MAX,
                            step=0.1, format="%.1f", key="f_mag")
sel_anio = st.sidebar.slider("Rango de años", min_value=ANIO_MIN, max_value=ANIO_MAX,
                             step=1, key="f_anio")
st.sidebar.button("↺ Restablecer filtros", on_click=restablecer_filtros, width="stretch")

# Aplicar filtros (con un margen mínimo en la magnitud para no perder valores del borde)
filtro = (
    df["Status"].isin(sel_status)
    & df["Categoria_Profundidad"].isin(sel_prof)
    & df["Magnitude"].between(sel_mag[0] - EPS, sel_mag[1] + EPS)
    & df["Año"].between(*sel_anio)
)
dff = df.loc[filtro]

st.sidebar.markdown("---")
st.sidebar.markdown(f"**{fmt(len(dff), 0)}** sismos seleccionados  \n"
                    f"({fmt(100 * len(dff) / len(df), 1)} % del total)")


# ===========================================================================
# 7. TÍTULO
# ===========================================================================
st.title("🌎 ¿Dónde, qué tan fuertes y qué tan profundos? Sismos fuertes en el mundo, 1965–2016")
st.markdown(
    f"""
Este tablero resume **{fmt(len(df), 0)} sismos de magnitud 5,5 o mayor** registrados en todo el
planeta entre 1965 y 2016 por el Servicio Geológico de Estados Unidos (**USGS**).
Permite ver qué tan fuertes fueron, a qué profundidad ocurrieron, dónde se concentran
y si los registros **automáticos** se diferencian de los **revisados** por expertos.
"""
)
st.caption(f"Se excluyeron {n_excluidos} eventos que no son sismos naturales "
           "(explosiones nucleares y otros). Los promedios cambian muy poco y las conclusiones se mantienen.")

if dff.empty:
    st.error("😕 Con los filtros actuales no queda ningún sismo. "
             "Amplía los rangos o pulsa **Restablecer filtros** en el panel izquierdo.")
    st.stop()

if len(dff) < 30:
    st.info(f"Solo hay **{len(dff)}** sismos con estos filtros. Los resultados pueden ser "
            "poco representativos; conviene ampliar la selección.")


# ===========================================================================
# 8. SECCIÓN 1 — EXPLORACIÓN DE DATOS
# ===========================================================================
st.header("1. Explorando los datos")

c1, c2, c3, c4, c5 = st.columns(5)
c1.metric("Número de sismos", fmt(len(dff), 0))
c2.metric("Magnitud promedio", fmt(dff["Magnitude"].mean()))
c3.metric("Variación de la magnitud (desv. est.)",
          fmt(dff["Magnitude"].std()) if len(dff) > 1 else "—",
          help="Qué tanto se alejan, en promedio, las magnitudes del valor típico.")
c4.metric("Profundidad promedio (km)", fmt(dff["Depth"].mean(), 1))
c5.metric("Variación de la profundidad (km)",
          fmt(dff["Depth"].std(), 1) if len(dff) > 1 else "—",
          help="Qué tanto se alejan, en promedio, las profundidades del valor típico.")

# --- Tabla filtrable, en español y con formato ------------------------------
st.subheader("📋 Sismos seleccionados")
st.caption("Puedes ordenar haciendo clic en el nombre de cada columna.")
tabla = (
    dff[["Fecha", "Latitude", "Longitude", "Magnitude", "Depth", "Categoria_Profundidad", "Status"]]
    .assign(Status=lambda t: t["Status"].map(ETIQUETA_STATUS))
    .rename(columns={"Latitude": "Latitud", "Longitude": "Longitud", "Magnitude": "Magnitud",
                     "Depth": "Profundidad (km)", "Categoria_Profundidad": "Profundidad",
                     "Status": "Tipo de registro"})
    .sort_values("Fecha", ascending=False)
)
st.dataframe(
    tabla, width="stretch", hide_index=True, height=320,
    column_config={
        "Fecha": st.column_config.DatetimeColumn(format="DD/MM/YYYY HH:mm"),
        "Latitud": st.column_config.NumberColumn(format="%.2f"),
        "Longitud": st.column_config.NumberColumn(format="%.2f"),
        "Magnitud": st.column_config.NumberColumn(format="%.1f"),
        "Profundidad (km)": st.column_config.NumberColumn(format="%.0f km"),
    },
)
st.download_button("⬇️ Descargar estos datos (CSV)", data=a_csv(tabla),
                   file_name="sismos_filtrados.csv", mime="text/csv")

# --- Indicador de la zona de Colombia ---------------------------------------
st.subheader("🇨🇴 ¿Y cerca de Colombia?")
st.caption("Recuadro aproximado alrededor de Colombia (latitud −4,2 a 12,5; longitud −79 a −66,8). "
           "Incluye también zonas fronterizas de Panamá, Venezuela, Ecuador y Perú.")
zona = dff[dff["Latitude"].between(*ZONA_COLOMBIA["lat"])
           & dff["Longitude"].between(*ZONA_COLOMBIA["lon"])]
k1, k2, k3 = st.columns(3)
k1.metric("Sismos en la zona", fmt(len(zona), 0))
k2.metric("Superficiales (los que más daño causan)",
          f"{fmt(100 * (zona['Categoria_Profundidad'] == 'Superficial').mean(), 0)} %" if len(zona) else "—")
k3.metric("Magnitud más alta", fmt(zona["Magnitude"].max(), 1) if len(zona) else "—")


# ===========================================================================
# 9. SECCIÓN 2 — VISUALIZACIONES (gráficos de la Tarea 3, con filtros)
# ===========================================================================
st.header("2. Lo que muestran los gráficos")

status_pres = [s for s in ORDEN_STATUS if s in dff["Status"].unique()]
prof_pres = [p for p in ORDEN_PROF if p in dff["Categoria_Profundidad"].unique()]

# --- 9.1 Boxplots por tipo de registro --------------------------------------
st.subheader("¿Los registros automáticos y los revisados se parecen?")
st.caption("Cada caja agrupa la mitad central de los sismos; la línea del medio es el valor típico. "
           "Los puntos sueltos son casos fuera de lo común.")
if len(dff) >= MIN_REGISTROS_GRAFICO:
    datos_box = dff.assign(Registro=dff["Status"].map(ETIQUETA_STATUS))
    orden_box = [ETIQUETA_STATUS[s] for s in status_pres]
    paleta_box = {ETIQUETA_STATUS[s]: COLORES_STATUS[s] for s in status_pres}
    fig, ejes = plt.subplots(1, 2, figsize=(12, 4.5))
    sns.boxplot(data=datos_box, x="Registro", y="Depth", order=orden_box, hue="Registro",
                palette=paleta_box, legend=False, ax=ejes[0],
                flierprops={"markersize": 2, "alpha": 0.4})
    ejes[0].set_title("Profundidad según tipo de registro")
    ejes[0].set_xlabel("Tipo de registro")
    ejes[0].set_ylabel("Profundidad (km bajo la superficie)")
    ejes[0].invert_yaxis()  # más profundo = más abajo, como en la realidad
    sns.boxplot(data=datos_box, x="Registro", y="Magnitude", order=orden_box, hue="Registro",
                palette=paleta_box, legend=False, ax=ejes[1],
                flierprops={"markersize": 2, "alpha": 0.4})
    ejes[1].set_title("Magnitud según tipo de registro")
    ejes[1].set_xlabel("Tipo de registro")
    ejes[1].set_ylabel("Magnitud")
    fig.tight_layout()
    mostrar_figura(fig)
else:
    st.info("No hay suficientes sismos para dibujar este gráfico.")

col_a, col_b = st.columns(2)

# --- 9.2 Violín: magnitud por categoría de profundidad ----------------------
with col_a:
    st.subheader("¿Qué tan fuertes son según su profundidad?")
    st.caption("Entre más ancha la figura, más sismos hay con esa magnitud.")
    conteo_prof = dff["Categoria_Profundidad"].value_counts()
    prof_violin = [p for p in prof_pres if conteo_prof.get(p, 0) >= MIN_REGISTROS_GRAFICO]
    if prof_violin:
        datos_v = dff[dff["Categoria_Profundidad"].isin(prof_violin)].assign(
            Categoria_Profundidad=lambda t: t["Categoria_Profundidad"].astype(str))
        fig, ax = plt.subplots(figsize=(6.5, 4.8))
        sns.violinplot(data=datos_v, x="Categoria_Profundidad", y="Magnitude", order=prof_violin,
                       hue="Categoria_Profundidad", palette=COLORES_PROF, legend=False,
                       cut=0, inner="quartile", ax=ax)
        ax.set_title("Magnitud de los sismos por profundidad")
        ax.set_xlabel("Profundidad del sismo")
        ax.set_ylabel("Magnitud")
        fig.tight_layout()
        mostrar_figura(fig)
    else:
        st.info("No hay suficientes sismos en ninguna categoría de profundidad.")

# --- 9.3 Evolución anual por categoría de profundidad -----------------------
with col_b:
    st.subheader("¿Cuántos sismos fuertes hubo cada año?")
    st.caption("Número de sismos registrados por año, separados por profundidad.")
    anual = (dff.groupby(["Año", "Categoria_Profundidad"], observed=False).size()
             .unstack(fill_value=0)
             .reindex(range(sel_anio[0], sel_anio[1] + 1), fill_value=0))
    anual = anual[[p for p in prof_pres if p in anual.columns]]
    if not anual.empty and anual.to_numpy().sum() > 0:
        fig, ax = plt.subplots(figsize=(6.5, 4.8))
        for cat in anual.columns:
            ax.plot(anual.index, anual[cat], marker="o" if len(anual) <= 15 else None,
                    lw=2, color=COLORES_PROF[cat], label=cat)
        ax.set_title("Sismos por año según profundidad")
        ax.set_xlabel("Año")
        ax.set_ylabel("Número de sismos")
        ax.legend(title="Profundidad", frameon=False)
        ax.xaxis.set_major_locator(plt.MaxNLocator(integer=True))
        fig.tight_layout()
        mostrar_figura(fig)
    else:
        st.info("No hay datos para mostrar la evolución anual.")


# ===========================================================================
# 10. SECCIÓN 3 — VALIDACIÓN ESTADÍSTICA (prueba t de Welch)
# ===========================================================================
st.header("3. ¿La diferencia entre registros automáticos y revisados es real?")
st.markdown("Comparamos la **magnitud promedio** de los sismos automáticos frente a los revisados. "
            "La prueba nos dice si la diferencia observada es lo bastante clara como para no "
            "atribuirla a la casualidad.")

auto = dff.loc[dff["Status"] == "Automatic", "Magnitude"]
revi = dff.loc[dff["Status"] == "Reviewed", "Magnitude"]

if len(auto) < 2 or len(revi) < 2:
    st.warning(
        "Para hacer la comparación se necesitan **al menos 2 sismos de cada tipo** "
        f"(ahora hay {len(auto)} automáticos y {len(revi)} revisados). Revisa el filtro de "
        "**tipo de registro** y también el **rango de años**: casi todos los registros "
        "automáticos son de 1965–1975."
    )
else:
    t, p = stats.ttest_ind(auto, revi, equal_var=False)  # prueba t de Welch
    diferencia = auto.mean() - revi.mean()
    # Tamaño del efecto (d de Cohen): qué tan grande es la diferencia en la práctica
    d_cohen = diferencia / np.sqrt((auto.var() + revi.var()) / 2)

    m1, m2, m3 = st.columns(3)
    m1.metric("Magnitud promedio – Automáticos", fmt(auto.mean()), help=f"{fmt(len(auto), 0)} sismos")
    m2.metric("Magnitud promedio – Revisados", fmt(revi.mean()), help=f"{fmt(len(revi), 0)} sismos")
    m3.metric("Diferencia", fmt(abs(diferencia), 2) + " puntos de magnitud")

    with st.expander("Ver detalle de la prueba (para el equipo técnico)"):
        st.write(f"Prueba t de Welch (varianzas distintas): t = {fmt(t, 3)}, valor p = {p:.4g}. "
                 f"Tamaño del efecto (d de Cohen) = {fmt(d_cohen, 2)}. "
                 f"Automáticos n = {len(auto)}, revisados n = {len(revi)}.")

    if np.isnan(p):
        st.info("No fue posible calcular la prueba: todos los valores de un grupo son iguales.")
    elif p < 0.05 and abs(diferencia) < 0.25:
        mayor = "automáticos" if diferencia > 0 else "revisados"
        st.info(f"ℹ️ **Hay una diferencia, pero es pequeña.** Los registros {mayor} marcan, en "
                f"promedio, {fmt(abs(diferencia))} puntos de magnitud más. No parece casualidad, "
                "pero en la práctica ambos tipos de registro describen sismos de fuerza parecida.")
    elif p < 0.05:
        st.info(f"ℹ️ **Hay una diferencia considerable** de {fmt(abs(diferencia))} puntos de "
                "magnitud entre ambos tipos de registro; conviene no mezclarlos sin revisarlos.")
    else:
        st.info("ℹ️ **No hay una diferencia clara.** Con los datos seleccionados, la magnitud "
                "promedio de ambos tipos de registro es prácticamente la misma.")

    # Evidencia de la época, calculada con los datos seleccionados
    anios_auto = dff.loc[dff["Status"] == "Automatic", "Año"]
    pct_epoca = 100 * anios_auto.between(1965, 1975).mean()
    st.caption(
        f"📅 **Ojo con la época:** con los filtros actuales, el {fmt(pct_epoca, 0)} % de los "
        "registros automáticos es de 1965–1975, cuando los equipos y las formas de medir eran "
        "distintos. Por eso la diferencia se explica más por el periodo en que se midió cada "
        "sismo que por el hecho de que un experto lo haya revisado."
    )


# ===========================================================================
# 11. SECCIÓN 4 — HALLAZGOS (narrativa para audiencia no técnica)
# ===========================================================================
st.header("4. Hallazgos: lo que dicen los datos")
st.caption("Esta sección cuenta la historia completa (1965–2016), así que sus textos y "
           "gráficos usan todos los datos y no cambian con los filtros.")

st.markdown("#### 🔍 ¿Qué analicé?")
st.markdown(TEXTO_QUE_ANALICE)

st.markdown("#### 📌 ¿Qué encontré?")
st.markdown(TEXTO_QUE_ENCONTRE)

# Visualizaciones de apoyo a la narrativa (títulos y ejes en lenguaje no técnico)
st.caption("Cada punto es un sismo. El color indica la profundidad y el tamaño indica la fuerza: "
           "entre más grande, más fuerte. Puedes acercar el mapa y pasar el mouse por cada punto.")
grafico_mapa(df, "Los sismos fuertes se repiten siempre en las mismas zonas del planeta")
grafico_sismos_por_anio(df)

st.markdown("#### 💡 ¿Qué significa?")
st.markdown(TEXTO_QUE_SIGNIFICA)

st.markdown("#### ✅ ¿Qué se recomendaría?")
st.markdown(TEXTO_RECOMENDACIONES)

st.markdown("---")
st.caption("Fuente: U.S. Geological Survey (USGS) — Significant Earthquakes, 1965–2016. "
           "Dashboard elaborado con Python, Streamlit, matplotlib, seaborn, Plotly y SciPy.")
