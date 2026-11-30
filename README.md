# Adult Income — MLOps con GitHub Actions y Docker

Trabajo de evaluación de la asignatura **Introducción a DevOps** (máster PontIA, FSI 0226).

**Autor:** Daniel Fernández de Velasco Colino

Partiendo del código de [pontia-mlops-tutorial](https://github.com/joseagcv/pontia-mlops-tutorial), que entrena un modelo para predecir si una persona gana más o menos de 50K al año (dataset *Adult / Census Income* de UCI), se ha automatizado el ciclo completo con prácticas DevOps: integración continua, entrenamiento automático, tests en cada pull request y publicación de una API en una imagen Docker.

## Arquitectura

```
 push / PR ──► GitHub Actions
                 ├─ Integration (en cada PR)   → entrena + pytest + comentario con resultados
                 ├─ Build Model (push a main)  → entrena + publica el modelo como artefacto
                 └─ Deploy (push a main)       → entrena + imagen Docker + push a Docker Hub + smoke test
```

- **Modelo:** RandomForestClassifier (scikit-learn), accuracy ≈ 0.85.
- **Tracking:** MLflow (en local con Docker; en las pipelines con backend `sqlite`).
- **API:** FastAPI con `/health` y `/predict`, empaquetada en Docker y publicada en Docker Hub.

## Estructura del repositorio

```
.
├── .github/workflows/
│   ├── build.yml          # Entrena el modelo y lo publica como artefacto (push a main)
│   ├── integration.yml    # Ejecuta los tests en cada pull request
│   └── deploy.yml         # Construye la imagen de la API y la sube a Docker Hub
├── deployment/
│   ├── app/main.py        # API FastAPI que carga el modelo entrenado
│   ├── Dockerfile         # Imagen ligera de la API
│   └── requirements.txt   # Dependencias de la API
├── scripts/
│   └── download_model.py  # Descarga del modelo desde MLflow en Azure (credenciales caducadas)
├── src/
│   ├── main.py            # Entrenamiento + registro en MLflow
│   ├── data_loader.py     # Carga y preprocesado de datos
│   ├── model.py           # Definición del modelo
│   └── evaluate.py        # Métricas de evaluación
├── tests/                 # Tests con pytest
├── requirements.txt       # Dependencias del entrenamiento y los tests
└── PROBLEMAS.md           # Problemas encontrados y cómo se resolvieron
```

Las carpetas `data/` y `models/` no se suben al repositorio (están en `.gitignore`): los datos se descargan y el modelo se genera en cada ejecución.

## Ejecutarlo en local

Requisitos: Python 3.12, Git y Docker Desktop.

```bash
# 1. Clonar el repo
git clone https://github.com/danielfvcolino-ops/devops-adult-income
cd devops-adult-income

# 2. Arrancar MLflow
docker run -d --name mlflow -p 5000:5000 ghcr.io/mlflow/mlflow:v3.7.0 mlflow server --host 0.0.0.0 --port 5000

# 3. Entorno de Python
python -m venv .venv
.venv\Scripts\activate          # Windows (en Linux/Mac: source .venv/bin/activate)
pip install -r requirements.txt

# 4. Descargar los datos en data/raw
#    https://archive.ics.uci.edu/static/public/20/census+income.zip  (descomprimir en data/raw)

# 5. Entrenar
python src/main.py
```

El experimento se puede ver en http://localhost:5000.

Para lanzar los tests:

```bash
mkdir -p models/model && cp models/model.pkl models/model/model.pkl
pytest tests/
```

### Variables de entorno

| Variable | Uso | Valor por defecto |
|---|---|---|
| `MLFLOW_URL` | Servidor de tracking de MLflow | `http://localhost:5000/` |
| `EXPERIMENT_NAME` | Nombre del experimento y del modelo registrado | `adult-income` |

## Pipelines (GitHub Actions)

Todas usan el environment **Staging** de GitHub.

| Workflow | Cuándo se ejecuta | Qué hace |
|---|---|---|
| **Integration** | En cada pull request | Instala dependencias, descarga datos, entrena, ejecuta `pytest` con cobertura y comenta el resultado en la PR |
| **Build Model** | Push a `main` | Descarga datos, entrena el modelo y lo publica como artefacto (`model`) |
| **Build and Push Docker Image** | Push a `main` | Entrena, copia el modelo a la imagen, la construye, la sube a Docker Hub (`latest` y SHA del commit) y hace un smoke test contra `/health` y `/predict` |

### Variables y secretos (environment `Staging`)

| Tipo | Nombre | Descripción |
|---|---|---|
| Variable | `MLFLOW_URL` | `sqlite:///mlflow.db` (MLflow local dentro de la pipeline) |
| Variable | `EXPERIMENT_NAME` | `daniel-adult-income` |
| Variable | `DOCKERHUB_REPO` | Usuario/organización de Docker Hub |
| Variable | `IMAGE_NAME` | `adult-income-api` |
| Secret | `DOCKERHUB_USERNAME` | Usuario de Docker Hub |
| Secret | `DOCKERHUB_TOKEN` | Token de acceso de Docker Hub (Read & Write) |

### Protección de la rama `main`

Ruleset `protect-main`: no se puede borrar la rama ni hacer force push, y para hacer merge el check `integrate` (tests) tiene que pasar y la rama estar actualizada.

## La API

Imagen: `danielfvc/adult-income-api` (Docker Hub, privada).

```bash
docker run -p 8080:8080 danielfvc/adult-income-api:latest
```

- `GET /health` → `{"status": "ok"}`
- `POST /predict` → predice el rango de ingresos
- Documentación interactiva: http://localhost:8080/docs

Ejemplo:

```bash
curl -X POST http://localhost:8080/predict -H "Content-Type: application/json" -d '{"age":39,"workclass":"State-gov","fnlwgt":77516,"education":"Bachelors","education_num":13,"marital_status":"Never-married","occupation":"Adm-clerical","relationship":"Not-in-family","race":"White","sex":"Male","capital_gain":2174,"capital_loss":0,"hours_per_week":40,"native_country":"United-States"}'
```

Respuesta:

```json
{"prediction": 0, "income": "<=50K"}
```

## Flujo de trabajo con Git

- Cada cambio se hace en una rama (`feature/...`, `fix/...`) y entra en `main` mediante pull request.
- Mensajes de commit con prefijo según el tipo de cambio (`feat:`, `fix:`, `ci:`, `chore:`, `docs:`).

## Estado y limitaciones

- ✅ Las 3 pipelines en verde.
- ✅ Imagen de la API publicada en Docker Hub y verificada con smoke test.
- ⚠️ No se despliega en Azure Container Apps ni se usa el MLflow de Azure: las credenciales del curso caducaron al cerrar el periodo de entrega. Se acordó con el profesor entregar con la parte de Docker Hub funcionando.
