import os
from pathlib import Path

import joblib
import pandas as pd
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

MODEL_DIR = Path(os.getenv("MODEL_DIR", Path(__file__).parent / "model"))

model = joblib.load(MODEL_DIR / "model.pkl")
scaler = joblib.load(MODEL_DIR / "scaler.pkl")
encoders = joblib.load(MODEL_DIR / "encoders.pkl")

# Mismo orden de columnas que en el entrenamiento (src/data_loader.py)
FEATURES = [
    "age", "workclass", "fnlwgt", "education", "education-num", "marital-status",
    "occupation", "relationship", "race", "sex", "capital-gain", "capital-loss",
    "hours-per-week", "native-country",
]


class Person(BaseModel):
    age: int
    workclass: str
    fnlwgt: int
    education: str
    education_num: int
    marital_status: str
    occupation: str
    relationship: str
    race: str
    sex: str
    capital_gain: int
    capital_loss: int
    hours_per_week: int
    native_country: str

    model_config = {
        "json_schema_extra": {
            "example": {
                "age": 39, "workclass": "State-gov", "fnlwgt": 77516,
                "education": "Bachelors", "education_num": 13,
                "marital_status": "Never-married", "occupation": "Adm-clerical",
                "relationship": "Not-in-family", "race": "White", "sex": "Male",
                "capital_gain": 2174, "capital_loss": 0, "hours_per_week": 40,
                "native_country": "United-States",
            }
        }
    }


app = FastAPI(title="Adult Income API", version="1.0.0")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/predict")
def predict(person: Person):
    row = {name.replace("_", "-"): value for name, value in person.model_dump().items()}
    df = pd.DataFrame([row])[FEATURES]

    for col, encoder in encoders.items():
        value = df.at[0, col]
        if value not in encoder.classes_:
            raise HTTPException(status_code=422, detail=f"Valor desconocido para '{col}': {value}")
        df[col] = encoder.transform(df[col])

    prediction = int(model.predict(scaler.transform(df))[0])
    return {"prediction": prediction, "income": ">50K" if prediction == 1 else "<=50K"}
