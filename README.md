# 🌎 Sismos significativos en el mundo (1965–2016) — Dashboard interactivo

[![Streamlit App](https://static.streamlit.io/badges/streamlit_badge_black_white.svg)](https://dashboard-sismos-1965-2016.streamlit.app/)

## Descripción del proyecto

Este proyecto presenta, mediante un dashboard interactivo construido con Streamlit, los resultados del análisis exploratorio de datos (EDA) realizado sobre los sismos de magnitud 5,5 o mayor registrados en el mundo entre 1965 y 2016. El objetivo es que personas no especializadas en datos (directivos y equipos de gestión del riesgo) puedan explorar cómo se distribuyen los sismos fuertes según su magnitud, su profundidad, su ubicación y el año en que ocurrieron.

Se utilizó el dataset *Significant Earthquakes, 1965–2016*, publicado por el Servicio Geológico de Estados Unidos (USGS) en Kaggle. Contiene 23.412 registros y 21 variables: fecha, coordenadas, profundidad, magnitud, variables de calidad de la medición y el estado de revisión de cada evento (automático o revisado por un sismólogo). El tablero usa los 23.232 registros que corresponden a sismos naturales; se excluyen 180 explosiones nucleares y otros eventos.

Se eligió este dataset porque Colombia está ubicada en una zona de alta actividad sísmica, en el borde del Cinturón de Fuego del Pacífico. Entender dónde y cómo ocurren los sismos fuertes es básico para la gestión del riesgo, el diseño sismorresistente y la educación en prevención. El dashboard es la extensión comunicativa del EDA desarrollado en la Tarea 3 del curso: mismos datos y mismas conclusiones, presentados de forma interactiva y accesible.

## Dashboard en línea

👉 **[https://dashboard-sismos-1965-2016.streamlit.app/](https://dashboard-sismos-1965-2016.streamlit.app/)**

![Captura del dashboard](images/dashboard.png)

## Hallazgos principales del EDA

1. **La mayoría de los sismos fuertes son superficiales:** cerca del 80 % ocurre a menos de 70 km de profundidad, que son los que más se sienten y más daño causan en la superficie.
2. **Se concentran siempre en las mismas zonas**, principalmente alrededor del océano Pacífico (Cinturón de Fuego), donde también aparecen los sismos más profundos (hasta 700 km).
3. **Cada año se registran más sismos fuertes** (de unos 340 en 1965 a unos 470 en 2016), pero esto refleja sobre todo la mejora de la red mundial de detección, no que la Tierra tiemble más.
4. **Los registros automáticos tienen una magnitud promedio un poco mayor que los revisados** (6,01 frente a 5,87). La diferencia no es casual, pero es pequeña y se explica principalmente por la época: los registros automáticos son casi todos de 1965–1975, cuando se medía de otra forma.
5. **Los valores extremos son eventos reales**, como los megasismos de Sumatra 2004 y Japón 2011 (magnitud 9,1), y no errores de los datos.

## Estructura del repositorio

| Archivo | Descripción |
|---|---|
| `app.py` | Código principal del dashboard |
| `database.csv` | Dataset USGS 1965–2016 (2,4 MB) |
| `requirements.txt` | Librerías necesarias (versiones fijas) |
| `README.md` | Este documento |
| `images/dashboard.png` | Captura del dashboard |

## Instalación y ejecución local

1. Instalar Python 3.10 o superior desde [python.org](https://www.python.org/downloads/).
2. Clonar o descargar este repositorio:
   ```bash
   git clone https://github.com/jromeroc/dashboard-sismos-1965-2016.git
   cd dashboard-sismos-1965-2016
   ```
3. Crear y activar un ambiente virtual:
   ```bash
   python -m venv .venv
   # Windows
   .venv\Scripts\activate
   # macOS / Linux
   source .venv/bin/activate
   ```
4. Instalar las dependencias:
   ```bash
   python -m pip install -r requirements.txt
   ```
5. Ejecutar el dashboard:
   ```bash
   python -m streamlit run app.py
   ```
6. Abrir en el navegador: `http://localhost:8501`

## Autor

- **Estudiante:** Jeisson Camilo Romero Cendales
- **Curso:** Programación para el análisis de datos (203008069) — Grupo 36
- **Programa:** Especialización en Ciencia de Datos y Analítica
- **Universidad:** Universidad Nacional Abierta y a Distancia (UNAD)
- **Fecha:** diciembre de 2026

**Fuente de los datos:** U.S. Geological Survey (USGS). *Significant Earthquakes, 1965–2016*. Kaggle.
