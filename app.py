# -*- coding: utf-8 -*-
"""
Dashboard interactivo: Sismos significativos en el mundo (1965–2016)
-------------------------------------------------------------------
Fuente: USGS — "Significant Earthquakes 1965–2016" (archivo database.csv,
23.412 registros de sismos de magnitud ≥ 5,5).

Audiencia: directivos y equipos de gestión del riesgo (lenguaje no técnico).

Ejecución:
    streamlit run app.py
(El archivo database.csv debe estar en la misma carpeta que app.py;
si no está, la app permite subirlo desde el navegador.)
"""

import io
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
import streamlit as st
from scipy import stats

# ---------------------------------------------------------------------------
# 1. CONFIGURACIÓN GENERAL
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="Sismos significativos 1965–2016",
    page_icon="🌎",
    layout="wide",
)

sns.set_theme(style="whitegrid", context="notebook")

# Orden y colores fijos para que cada categoría tenga siempre el mismo color
ORDEN_STATUS = ["Automatic", "Reviewed"]
ETIQUETA_STATUS = {"Automatic": "Automático", "Reviewed": "Revisado"}
ORDEN_PROF = ["Superficial", "Intermedio", "Profundo"]
COLORES_PROF = {"Superficial": "#E4572E", "Intermedio": "#F3A712", "Profundo": "#29335C"}
COLORES_STATUS = {"Automatic": "#8E9AAF", "Reviewed": "#2E86AB"}

ARCHIVO_DATOS = Path(__file__).parent / "database.csv"
MIN_REGISTROS_GRAFICO = 2  # mínimo de sismos para dibujar un gráfico con sentido


# ---------------------------------------------------------------------------
# 2. CARGA Y PREPARACIÓN DE DATOS
# ---------------------------------------------------------------------------
@st.cache_data(show_spinner="Cargando y preparando los datos...")
def cargar_datos(contenido: bytes) -> pd.DataFrame:
    """Lee el CSV (en bytes) y deja las columnas listas para el análisis."""
    df = pd.read_csv(io.BytesIO(contenido), low_memory=False)

    # --- 2.1 Fecha: unir Date + Time --------------------------------------
    # La mayoría viene como "01/02/1965" y "13:44:18". Tres registros vienen
    # en formato ISO completo ("1975-02-23T02:58:41.000Z") tanto en Date como
    # en Time, así que se convierten por separado.
    es_iso = df["Date"].astype(str).str.contains("T", na=False)

    fecha = pd.Series(pd.NaT, index=df.index, dtype="datetime64[ns]")
    fecha[~es_iso] = pd.to_datetime(
        df.loc[~es_iso, "Date"].astype(str) + " " + df.loc[~es_iso, "Time"].astype(str),
        format="%m/%d/%Y %H:%M:%S",
        errors="coerce",
    )
    fecha[es_iso] = (
        pd.to_datetime(df.loc[es_iso, "Date"], utc=True, errors="coerce")
        .dt.tz_localize(None)
    )
    df["Fecha"] = fecha
    df["Año"] = df["Fecha"].dt.year.astype("Int64")

    # --- 2.2 Categoría de profundidad -------------------------------------
    # Superficial: 0–70 km | Intermedio: 70–300 km | Profundo: > 300 km
    # Nota: hay unos pocos valores levemente negativos (hasta −1,1 km), que
    # corresponden a sismos muy cerca de la superficie; se dejan en "Superficial".
    df["Categoria_Profundidad"] = pd.cut(
        df["Depth"],
        bins=[-np.inf, 70, 300, np.inf],
        labels=ORDEN_PROF,
        right=True,
    )

    # --- 2.3 Limpieza mínima ----------------------------------------------
    df = df.dropna(subset=["Fecha", "Magnitude", "Depth", "Status"])
    df["Año"] = df["Año"].astype(int)
    return df


def obtener_datos() -> pd.DataFrame | None:
    """Busca database.csv junto a app.py; si no existe, pide subirlo."""
    if ARCHIVO_DATOS.exists():
        return cargar_datos(ARCHIVO_DATOS.read_bytes())

    st.warning(
        "No encontré el archivo **database.csv** en la carpeta de la aplicación. "
        "Puedes subirlo aquí:"
    )
    subido = st.file_uploader("Sube el archivo database.csv", type="csv")
    if subido is None:
        return None
    return cargar_datos(subido.getvalue())


def fmt(numero: float, decimales: int = 2) -> str:
    """Formato numérico en estilo colombiano: 23.412 / 5,88."""
    if numero is None or (isinstance(numero, float) and np.isnan(numero)):
        return "—"
    texto = f"{numero:,.{decimales}f}"
    return texto.replace(",", "X").replace(".", ",").replace("X", ".")


def mostrar_figura(fig):
    """Muestra una figura de matplotlib y libera memoria."""
    st.pyplot(fig, width="stretch")
    plt.close(fig)


# ---------------------------------------------------------------------------
# 3. DATOS + FILTROS (SIDEBAR)
# ---------------------------------------------------------------------------
df = obtener_datos()
if df is None:
    st.stop()

st.sidebar.header("🔎 Filtros")
st.sidebar.caption("Todo el tablero se actualiza con lo que elijas aquí.")

status_disp = [s for s in ORDEN_STATUS if s in df["Status"].unique()]
sel_status = st.sidebar.multiselect(
    "Tipo de registro",
    options=status_disp,
    default=status_disp,
    format_func=lambda s: f"{ETIQUETA_STATUS.get(s, s)} ({s})",
    help="Automático: calculado por los equipos sin revisión humana. "
         "Revisado: verificado por un sismólogo.",
)

sel_prof = st.sidebar.multiselect(
    "Profundidad del sismo",
    options=ORDEN_PROF,
    default=ORDEN_PROF,
    help="Superficial: 0–70 km · Intermedio: 70–300 km · Profundo: más de 300 km",
)

mag_min, mag_max = float(df["Magnitude"].min()), float(df["Magnitude"].max())
sel_mag = st.sidebar.slider(
    "Rango de magnitud",
    min_value=mag_min, max_value=mag_max,
    value=(mag_min, mag_max), step=0.1, format="%.1f",
)

anio_min, anio_max = int(df["Año"].min()), int(df["Año"].max())
sel_anio = st.sidebar.slider(
    "Rango de años",
    min_value=anio_min, max_value=anio_max,
    value=(anio_min, anio_max), step=1,
)

# Aplicar filtros
filtro = (
    df["Status"].isin(sel_status)
    & df["Categoria_Profundidad"].isin(sel_prof)
    & df["Magnitude"].between(*sel_mag)
    & df["Año"].between(*sel_anio)
)
dff = df.loc[filtro].copy()

st.sidebar.markdown("---")
st.sidebar.metric("Sismos seleccionados", fmt(len(dff), 0),
                  delta=f"{fmt(100 * len(dff) / len(df), 1)} % del total",
                  delta_color="off")


# ---------------------------------------------------------------------------
# 4. SECCIÓN 1 — TÍTULO
# ---------------------------------------------------------------------------
st.title("🌎 ¿Dónde, qué tan fuertes y qué tan profundos? Sismos fuertes en el mundo, 1965–2016")
st.markdown(
    """
Este tablero resume **más de 23.000 sismos de magnitud 5,5 o mayor** registrados en todo el
planeta entre 1965 y 2016 por el Servicio Geológico de Estados Unidos (**USGS**).
Permite ver qué tan fuertes fueron, a qué profundidad ocurrieron, dónde se concentran
y si los registros **automáticos** se diferencian de los **revisados** por expertos.
"""
)

# Si los filtros no dejan datos, se avisa y se detiene la app sin errores
if dff.empty:
    st.error(
        "😕 Con los filtros actuales no queda ningún sismo. "
        "Amplía los rangos o vuelve a marcar opciones en el panel izquierdo."
    )
    st.stop()

if len(dff) < 30:
    st.info(
        f"Solo hay **{len(dff)}** sismos con estos filtros. Los resultados pueden ser "
        "poco representativos; conviene ampliar la selección."
    )


# ---------------------------------------------------------------------------
# 5. SECCIÓN 2 — EXPLORACIÓN DE DATOS
# ---------------------------------------------------------------------------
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

# Tabla visible (no en desplegable) para que el usuario vea los datos que filtra
st.subheader("📋 Sismos seleccionados")
st.caption("Puedes ordenar haciendo clic en el nombre de cada columna.")
tabla = dff[["Fecha", "Latitude", "Longitude", "Magnitude", "Depth",
             "Categoria_Profundidad", "Status", "Type"]].rename(columns={
    "Latitude": "Latitud", "Longitude": "Longitud", "Magnitude": "Magnitud",
    "Depth": "Profundidad (km)", "Categoria_Profundidad": "Categoría profundidad",
    "Status": "Tipo de registro", "Type": "Tipo de evento",
}).sort_values("Fecha", ascending=False)
st.dataframe(tabla, width="stretch", hide_index=True, height=320)
st.download_button(
    "⬇️ Descargar estos datos (CSV)",
    data=tabla.to_csv(index=False).encode("utf-8"),
    file_name="sismos_filtrados.csv",
    mime="text/csv",
)


# ---------------------------------------------------------------------------
# 6. SECCIÓN 3 — VISUALIZACIONES
# ---------------------------------------------------------------------------
st.header("2. Lo que muestran los gráficos")

status_pres = [s for s in ORDEN_STATUS if s in dff["Status"].unique()]
prof_pres = [p for p in ORDEN_PROF if p in dff["Categoria_Profundidad"].unique()]

# --- 6.1 Boxplots por Status ---------------------------------------------
st.subheader("¿Los registros automáticos y los revisados se parecen?")
st.caption("Cada caja agrupa la mitad central de los sismos; la línea del medio es el valor típico. "
           "Los puntos sueltos son casos fuera de lo común.")

if len(dff) >= MIN_REGISTROS_GRAFICO:
    datos_box = dff.assign(Registro=dff["Status"].map(ETIQUETA_STATUS))
    orden_box = [ETIQUETA_STATUS[s] for s in status_pres]
    paleta_box = {ETIQUETA_STATUS[s]: COLORES_STATUS[s] for s in status_pres}

    fig, ejes = plt.subplots(1, 2, figsize=(12, 4.5))
    sns.boxplot(data=datos_box, x="Registro", y="Depth", order=orden_box,
                hue="Registro", palette=paleta_box, legend=False, ax=ejes[0],
                flierprops={"markersize": 2, "alpha": 0.4})
    ejes[0].set_title("Profundidad según tipo de registro")
    ejes[0].set_xlabel("Tipo de registro")
    ejes[0].set_ylabel("Profundidad (km bajo la superficie)")
    ejes[0].invert_yaxis()  # más profundo = más abajo, como en la realidad

    sns.boxplot(data=datos_box, x="Registro", y="Magnitude", order=orden_box,
                hue="Registro", palette=paleta_box, legend=False, ax=ejes[1],
                flierprops={"markersize": 2, "alpha": 0.4})
    ejes[1].set_title("Magnitud según tipo de registro")
    ejes[1].set_xlabel("Tipo de registro")
    ejes[1].set_ylabel("Magnitud")
    fig.tight_layout()
    mostrar_figura(fig)
else:
    st.info("No hay suficientes sismos para dibujar este gráfico.")

col_a, col_b = st.columns(2)

# --- 6.2 Violin plot: magnitud por categoría de profundidad --------------
with col_a:
    st.subheader("¿Qué tan fuertes son según su profundidad?")
    st.caption("Entre más ancha la figura, más sismos hay con esa magnitud.")
    # El violín necesita al menos 2 datos por grupo para estimar la forma
    conteo_prof = dff["Categoria_Profundidad"].value_counts()
    prof_violin = [p for p in prof_pres if conteo_prof.get(p, 0) >= MIN_REGISTROS_GRAFICO]
    if prof_violin:
        datos_v = dff[dff["Categoria_Profundidad"].isin(prof_violin)].copy()
        datos_v["Categoria_Profundidad"] = datos_v["Categoria_Profundidad"].astype(str)
        fig, ax = plt.subplots(figsize=(6.5, 4.8))
        sns.violinplot(data=datos_v, x="Categoria_Profundidad", y="Magnitude",
                       order=prof_violin, hue="Categoria_Profundidad",
                       palette=COLORES_PROF, legend=False, cut=0, inner="quartile", ax=ax)
        ax.set_title("Magnitud de los sismos por profundidad")
        ax.set_xlabel("Profundidad del sismo")
        ax.set_ylabel("Magnitud")
        fig.tight_layout()
        mostrar_figura(fig)
    else:
        st.info("No hay suficientes sismos en ninguna categoría de profundidad.")

# --- 6.3 Evolución anual por categoría de profundidad --------------------
with col_b:
    st.subheader("¿Cuántos sismos fuertes hubo cada año?")
    st.caption("Número de sismos registrados por año, separados por profundidad.")
    anual = (
        dff.groupby(["Año", "Categoria_Profundidad"], observed=False)
        .size().unstack(fill_value=0)
        .reindex(range(sel_anio[0], sel_anio[1] + 1), fill_value=0)
    )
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

# --- 6.4 Función del mapa de dispersión geográfica -------------------------
# El mapa se muestra una sola vez, en la sección de Hallazgos, con título narrativo.

def grafico_mapa(datos: pd.DataFrame, titulo: str):
    """Mapa de dispersión: color = profundidad, tamaño = magnitud.
    Se define como función porque se reutiliza en la sección de Hallazgos."""
    fig, ax = plt.subplots(figsize=(13, 6.2))
    # Tamaño del punto proporcional a la magnitud (crece rápido para resaltar los grandes)
    tamanos = 4 + (datos["Magnitude"] - 5.4) ** 2.5 * 25
    orden_dibujo = datos["Magnitude"].argsort()  # los grandes se dibujan encima
    puntos = ax.scatter(
        datos["Longitude"].to_numpy()[orden_dibujo],
        datos["Latitude"].to_numpy()[orden_dibujo],
        c=datos["Depth"].to_numpy()[orden_dibujo],
        s=tamanos.to_numpy()[orden_dibujo],
        cmap="magma_r", vmin=0, vmax=700,
        alpha=0.6, edgecolors="none",
    )
    barra = fig.colorbar(puntos, ax=ax, pad=0.01)
    barra.set_label("Profundidad (km)")
    ax.set_xlim(-180, 180)
    ax.set_ylim(-90, 90)
    ax.set_xlabel("Longitud (oeste ← → este)")
    ax.set_ylabel("Latitud (sur ← → norte)")
    ax.set_title(titulo)
    ax.axhline(0, color="grey", lw=0.6, ls="--")  # línea del Ecuador
    # Leyenda de tamaños de referencia
    for m in [6, 7, 8, 9]:
        ax.scatter([], [], s=4 + (m - 5.4) ** 2.5 * 25, color="grey", alpha=0.5, label=f"Magnitud {m}")
    ax.legend(loc="lower left", frameon=True, fontsize=8, labelspacing=1.2)
    fig.tight_layout()
    mostrar_figura(fig)



# ---------------------------------------------------------------------------
# 7. SECCIÓN 4 — VALIDACIÓN ESTADÍSTICA (prueba t de Welch)
# ---------------------------------------------------------------------------
st.header("3. ¿La diferencia entre registros automáticos y revisados es real?")
st.markdown(
    "Comparamos la **magnitud promedio** de los sismos automáticos frente a los revisados. "
    "La prueba nos dice si la diferencia observada es lo bastante clara como para no "
    "atribuirla a la casualidad."
)

auto = dff.loc[dff["Status"] == "Automatic", "Magnitude"]
revi = dff.loc[dff["Status"] == "Reviewed", "Magnitude"]

resultado_prueba = None  # se reutiliza en los hallazgos
if len(auto) < 2 or len(revi) < 2:
    st.warning(
        "Para hacer la comparación se necesitan **al menos 2 sismos de cada tipo** "
        f"(ahora hay {len(auto)} automáticos y {len(revi)} revisados). "
        "Revisa que ambos tipos estén seleccionados en el filtro."
    )
else:
    t, p = stats.ttest_ind(auto, revi, equal_var=False)  # prueba t de Welch
    diferencia = auto.mean() - revi.mean()
    resultado_prueba = {"p": p, "dif": diferencia}

    m1, m2, m3 = st.columns(3)
    m1.metric("Magnitud promedio – Automáticos", fmt(auto.mean()), help=f"{fmt(len(auto), 0)} sismos")
    m2.metric("Magnitud promedio – Revisados", fmt(revi.mean()), help=f"{fmt(len(revi), 0)} sismos")
    m3.metric("Diferencia", fmt(diferencia, 3))

    with st.expander("Ver detalle de la prueba (para el equipo técnico)"):
        st.write(f"Prueba t de Welch (varianzas distintas): t = {fmt(t, 3)}, "
                 f"valor p = {p:.4g}. Automáticos n = {len(auto)}, revisados n = {len(revi)}.")

    if np.isnan(p):
        st.info("No fue posible calcular la prueba: todos los valores de un grupo son iguales.")
    elif p < 0.05:
        mayor = "automáticos" if diferencia > 0 else "revisados"
        if abs(diferencia) < 0.25:
            lectura = ("Aun así, la diferencia es pequeña en la práctica (menos de un cuarto de "
                       "punto de magnitud), así que ambos tipos de registro describen sismos de fuerza parecida.")
        else:
            lectura = ("Es una diferencia considerable, así que conviene no mezclar ambos tipos "
                       "de registro sin revisarlos.")
        st.success(
            f"✅ **Sí hay una diferencia real.** Los sismos {mayor} tienen, en promedio, una "
            f"magnitud mayor (diferencia de {fmt(abs(diferencia))}). Es muy poco probable "
            f"que esto se deba al azar. {lectura}"
        )
        st.caption(
            "📅 **Ojo con la época:** casi todos los registros automáticos son de 1965–1975, "
            "cuando los equipos y las formas de medir eran distintos. Por eso la diferencia "
            "se explica más por el periodo en que se midió cada sismo que por el hecho de "
            "que un experto lo haya revisado."
        )
    else:
        st.info(
            "ℹ️ **No hay una diferencia clara.** Con los datos seleccionados, la magnitud "
            "promedio de los registros automáticos y revisados es prácticamente la misma; "
            "lo poco que cambia puede explicarse por casualidad."
        )


# ---------------------------------------------------------------------------
# 8. SECCIÓN 5 — HALLAZGOS (narrativa para audiencia no técnica)
# ---------------------------------------------------------------------------
# IMPORTANTE: los textos de esta sección son PROPIOS del estudiante y salen
# del ejercicio de IA T4-C (texto corregido). Se escriben en las constantes
# de abajo para editarlos sin tocar el resto del código.
# Deben responder EN ORDEN las 4 preguntas y sumar mínimo 150 palabras.

TEXTO_QUE_ANALICE = """
En este tablero exploré 23.412 registros de sismos fuertes (de magnitud 5,5 o superior) ocurridos
en todo el mundo entre 1965 y 2016, recopilados por el Servicio Geológico de Estados Unidos (USGS).
Más allá de ver dónde ocurren, qué tan profundos son o cómo han cambiado con el tiempo, este
análisis me resultó especialmente interesante porque me permite entender mejor el contexto sísmico
en el que está ubicada Colombia dentro del panorama global.
"""

TEXTO_QUE_ENCONTRE = """
- **No es que hoy tiemble más, es que ahora medimos mejor:** al mirar los datos año por año, se
  pasó de unos 340 sismos registrados en 1965 a cerca de 470 en 2016. Aunque a primera vista parece
  que el planeta está más activo, esto no significa que haya más terremotos, sino que hoy contamos
  con redes de sensores mucho más amplias y precisas, capaces de detectar eventos que antes pasaban
  desapercibidos. El pico aislado de más de 700 registros en 2011 es una excepción puntual,
  explicada por la enorme cantidad de réplicas tras el terremoto de Japón.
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


def grafico_sismos_por_anio(datos: pd.DataFrame):
    """Serie anual total con título en lenguaje cotidiano (apoya el hallazgo
    de que hoy se registran más sismos porque hay mejores equipos de detección)."""
    por_anio = datos.groupby("Año").size()
    fig, ax = plt.subplots(figsize=(13, 4.5))
    ax.plot(por_anio.index, por_anio.values, color="#2E86AB", lw=2, marker="o", markersize=3)
    if len(por_anio) >= 2:
        # Línea de tendencia para que la dirección general se vea a simple vista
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


st.header("4. Hallazgos: lo que dicen los datos")
st.caption("Los textos de esta sección describen el conjunto completo de datos (1965–2016). "
           "Los dos gráficos sí cambian con los filtros del panel izquierdo.")

st.markdown("#### 🔍 ¿Qué analicé?")
st.markdown(TEXTO_QUE_ANALICE)

st.markdown("#### 📌 ¿Qué encontré?")
st.markdown(TEXTO_QUE_ENCONTRE)

# Visualizaciones de apoyo a la narrativa (títulos y ejes en lenguaje no técnico)
st.caption("Cada punto es un sismo. El color indica la profundidad (claro = superficial, "
           "oscuro = profundo) y el tamaño indica la fuerza: entre más grande, más fuerte.")
grafico_mapa(dff, "Los sismos fuertes se repiten siempre en las mismas zonas del planeta")
grafico_sismos_por_anio(dff)

st.markdown("#### 💡 ¿Qué significa?")
st.markdown(TEXTO_QUE_SIGNIFICA)

st.markdown("#### ✅ ¿Qué se recomendaría?")
st.markdown(TEXTO_RECOMENDACIONES)

st.markdown("---")
st.caption("Fuente: U.S. Geological Survey (USGS) — Significant Earthquakes, 1965–2016. "
           "Dashboard elaborado con Python, Streamlit, matplotlib, seaborn y SciPy.")
