from fastapi import FastAPI, HTTPException, Header, status
from motor.motor_asyncio import AsyncIOMotorClient
from contextlib import asynccontextmanager
from pydantic import BaseModel
from bson import ObjectId
from datetime import datetime, timezone
import logging
import os

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [PAYMENTS] %(message)s"
)

log = logging.getLogger("payments")

MONGODB_URL = os.getenv("MONGODB_URL", "mongodb://localhost:27017")
SHARED_SECRET = os.getenv("BACKEND_SHARED_SECRET", "mi_secreto_compartido")

client = None
db = None


def validar_gateway(x_gateway_secret: str):
    if x_gateway_secret != SHARED_SECRET:
        raise HTTPException(
            status_code=403,
            detail="Acceso no autorizado"
        )


@asynccontextmanager
async def lifespan(app: FastAPI):
    global client, db
    client = AsyncIOMotorClient(MONGODB_URL)
    db = client["pizzeria"]
    log.info("Payments conectado a MongoDB")
    yield
    client.close()


app = FastAPI(title="Payments Service", lifespan=lifespan)


class CrearPagoRequest(BaseModel):
    order_id: str
    monto: float
    moneda: str = "CLP"
    metodo: str = "TARJETA"
    titular: str = ""
    ultimos_4: str = ""
    expiracion: str = ""


@app.post("/payments", status_code=status.HTTP_201_CREATED)
async def crear_pago(
    datos: CrearPagoRequest,
    x_gateway_secret: str = Header(default="")
):
    validar_gateway(x_gateway_secret)

    pago = {
        "order_id": datos.order_id,
        "monto": datos.monto,
        "moneda": datos.moneda,
        "metodo": datos.metodo,
        "titular": datos.titular,
        "ultimos_4": datos.ultimos_4,
        "expiracion": datos.expiracion,
        "estado": "PAGADO",
        "fecha_pago": datetime.now(timezone.utc).isoformat()
    }

    try:
        res = await db.payments.insert_one(pago)

        # Actualizar también el estado del pedido en la colección 'orders' a PAGADO
        if ObjectId.is_valid(datos.order_id):
            await db.orders.update_one(
                {"_id": ObjectId(datos.order_id)},
                {"$set": {
                    "estado": "PAGADO",
                    "metodo_pago": datos.metodo,
                    "tarjeta_ultimos_4": datos.ultimos_4,
                    "payment_id": str(res.inserted_id)
                }}
            )

        log.info(f"Pago PAGADO en MongoDB _id={res.inserted_id} order_id={datos.order_id}")

        return {
            "id": str(res.inserted_id),
            "order_id": datos.order_id,
            "monto": datos.monto,
            "moneda": datos.moneda,
            "metodo": datos.metodo,
            "titular": datos.titular,
            "ultimos_4": datos.ultimos_4,
            "estado": "PAGADO"
        }

    except Exception as e:
        log.error(f"Error guardando pago: {e}")
        raise HTTPException(
            status_code=503,
            detail="Error guardando el pago"
        )


@app.get("/payments/{order_id}")
async def obtener_pago(
    order_id: str,
    x_gateway_secret: str = Header(default="")
):
    validar_gateway(x_gateway_secret)

    pago = await db.payments.find_one({"order_id": order_id})

    if not pago:
        raise HTTPException(
            status_code=404,
            detail="Pago no encontrado"
        )

    return {
        "id": str(pago["_id"]),
        "order_id": pago["order_id"],
        "monto": pago["monto"],
        "moneda": pago.get("moneda", "CLP"),
        "metodo": pago.get("metodo", "TARJETA"),
        "titular": pago.get("titular", ""),
        "ultimos_4": pago.get("ultimos_4", ""),
        "estado": pago["estado"]
    }