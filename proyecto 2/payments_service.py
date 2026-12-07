from fastapi import FastAPI, HTTPException, Header, status
from motor.motor_asyncio import AsyncIOMotorClient
from contextlib import asynccontextmanager
from pydantic import BaseModel
from bson import ObjectId
import logging
import os

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [PAYMENTS] %(message)s"
)

log = logging.getLogger("payments")

MONGODB_URL = os.getenv(
    "MONGODB_URL",
    "mongodb://localhost:27017"
)

SHARED_SECRET = os.getenv(
    "BACKEND_SHARED_SECRET",
    "mi_secreto_compartido"
)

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


app = FastAPI(
    title="Payments Service",
    lifespan=lifespan
)


class CrearPagoRequest(BaseModel):

    order_id: str

    monto: float

    moneda: str = "CLP"


@app.post(
    "/payments",
    status_code=status.HTTP_201_CREATED
)
async def crear_pago(
    datos: CrearPagoRequest,
    x_gateway_secret: str = Header(default="")
):

    validar_gateway(x_gateway_secret)

    pago = {
        "order_id": datos.order_id,
        "monto": datos.monto,
        "moneda": datos.moneda,
        "estado": "APROBADO"
    }

    try:

        res = await db.payments.insert_one(pago)

        return {
            "id": str(res.inserted_id),
            "order_id": datos.order_id,
            "monto": datos.monto,
            "moneda": datos.moneda,
            "estado": "APROBADO"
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

    pago = await db.payments.find_one(
        {"order_id": order_id}
    )

    if not pago:

        raise HTTPException(
            status_code=404,
            detail="Pago no encontrado"
        )

    return {

        "id": str(pago["_id"]),
        "order_id": pago["order_id"],
        "monto": pago["monto"],
        "moneda": pago.get(
            "moneda",
            "CLP"
        ),

        "estado": pago["estado"]
    }
