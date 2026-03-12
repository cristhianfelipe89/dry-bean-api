import io
import joblib
import os
import pandas as pd
from fastapi import FastAPI, UploadFile, File, HTTPException, Depends
from fastapi.middleware.cors import CORSMiddleware
from .models_schema import BeanInput
from .database import get_db
from datetime import datetime

app = FastAPI()

app.add_middleware(CORSMiddleware, allow_origins=[
                   "*"], allow_methods=["*"], allow_headers=["*"])

# Cargar archivos de ML
model = joblib.load("models/modelo_red_neuronal_frijoles.pkl")
scaler = joblib.load("models/scaler.pkl")
class_names = ['BARBUNYA', 'BOMBAY', 'CALI', 'DERMASON',
               'HOROZ', 'SEKER', 'SIRA']  # Basado en tu binarizador


@app.post("/predict/manual")
async def predict_manual(data: BeanInput, db=Depends(get_db)):
    # Batch para el registro manual
    batch = await db.batches.insert_one({"filename": "Manual Entry", "source": "manual", "date": datetime.now()})

    # Procesar datos
    input_df = pd.DataFrame([data.dict()])
    X_scaled = scaler.transform(input_df)  # Aplicamos el scaler de Colab
    prediction = model.predict(X_scaled)
    result = class_names[prediction.argmax()]

    # Guardar detalle
    record = {**data.dict(), "batch_id": batch.inserted_id, "prediction": result}
    await db.records.insert_one(record)

    return {"prediction": result}


@app.post("/predict/csv")
async def predict_csv(file: UploadFile = File(...), db=Depends(get_db)):
    if not file.filename.endswith('.csv'):
        raise HTTPException(
            status_code=400, detail="El archivo es diferente a csv")

    content = await file.read()
    try:
        df = pd.read_csv(io.StringIO(content.decode('utf-8')))
        df_numeric = df.apply(pd.to_numeric, errors='raise')
    except:
        raise HTTPException(
            status_code=400, detail="El archivo contiene datos inválidos")

    batch = await db.batches.insert_one({"filename": file.filename, "source": "csv", "date": datetime.now()})

    X_scaled = scaler.transform(df_numeric)
    preds = model.predict(X_scaled)

    results = []
    for i, row in df_numeric.iterrows():
        label = class_names[preds[i].argmax()]
        record = {**row.to_dict(), "batch_id": str(batch.inserted_id), "prediction": label}
        results.append(record)

    # Guardar en base de datos
    await db.records.insert_many(results)

    # IMPORTANTE: Eliminamos el '_id' generado por MongoDB antes de enviar al frontend
    # porque FastAPI no sabe cómo convertir ese objeto a JSON automáticamente
    for r in results:
        r.pop('_id', None)

    return {"message": f"Se procesaron {len(results)} registros con éxito", "data": results}
