# Problemas encontrados y cómo se resolvieron

## 1. Permisos denegados en el repositorio local

**Síntoma:** `git checkout` y `mkdir` fallaban con `Permission denied` / `Acceso denegado`.

**Causa:** el repositorio se clonó desde una PowerShell de administrador dentro de `C:\Windows\System32` y luego se movió al Escritorio. Al moverlo conservó los permisos de la carpeta del sistema, así que el usuario normal no podía escribir.

**Solución:** restablecer los permisos heredados (una vez, como administrador):

```powershell
icacls "C:\Users\<usuario>\Desktop\repos" /reset /t /q
```

Desde entonces se trabaja siempre con una PowerShell normal.

## 2. La pipeline de build fallaba al arrancar MLflow con sqlite

**Síntoma:** el paso *Train model* fallaba con:

```
ImportError: cannot import name 'FallbackAsyncAdaptedQueuePool' from 'sqlalchemy.pool'
```

**Causa:** MLflow 2.22 usa SQLAlchemy para el backend `sqlite`, y pip instalaba la última versión de SQLAlchemy, que ya no incluye esa clase. En local no pasaba porque allí MLflow corría como servidor en Docker y no se usaba sqlite.

**Solución:** fijar una versión compatible en `requirements.txt`:

```
sqlalchemy<2.1
```

## 3. Credenciales de Azure caducadas

**Síntoma:** la guía pide usar el MLflow de Azure ML y desplegar en Azure Container Apps, pero las credenciales (tenant, client id, client secret) ya no eran válidas.

**Causa:** se desactivaron al cerrar el periodo de entrega.

**Solución:**
- El tracking de MLflow en las pipelines usa `sqlite:///mlflow.db`, configurado con la variable `MLFLOW_URL` del environment `Staging`. No hubo que tocar el código, porque ya leía la URL de una variable de entorno.
- Los tests necesitaban el modelo en `models/model/model.pkl` (antes se descargaba de Azure con `scripts/download_model.py`). Ahora la pipeline de integration lo entrena y lo copia a esa ruta.
- La API ya no descarga el modelo de MLflow en Azure: la pipeline de deploy lo entrena y lo copia dentro de la imagen Docker.
- El despliegue en Azure Container Apps se omite (acordado con el profesor) y se valida la imagen con un smoke test dentro de la pipeline.

## 4. Imagen Docker demasiado pesada

**Síntoma:** el Dockerfile de partida instalaba `azure-ai-ml`, `azureml-mlflow`, `mlflow`, `pytest`, etc.

**Solución:** la API solo necesita FastAPI, uvicorn, pandas, numpy, scikit-learn y joblib, así que se dejó solo eso en `deployment/requirements.txt`, con las mismas versiones que en el entrenamiento para que el modelo cargue sin problemas. También se añadió un `.dockerignore` para que no entren `.env`, `__pycache__` ni archivos del sistema.

## 5. Secretos en el repositorio

**Riesgo:** los recursos de partida incluían un `.env` con credenciales, y el token de Docker Hub se creó al principio como *variable* en lugar de *secret*.

**Solución:** el `.env` no se copió al repo (además está en `.gitignore` y `.dockerignore`). El token se movió a *Environment secrets* y se regeneró en Docker Hub.
