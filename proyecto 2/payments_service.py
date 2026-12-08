from fastapi import FastAPI, HTTPException, Header, status
from motor.motor_asyncio import AsyncIOMotorClient
from contextlib import asynccontextmanager
from pydantic import BaseModel
from bson import ObjectId
import os
import logging

logging.basicConfig(level=logging.INFO, format="%(asctime)s [PAYMENTS] %(message)s")
log = logging.getLogger("payments")
MONGODB_URL = os.getenv("MONGODB_URL", "mongodb://localhost:27017")
SHARED_SECRET = os.getenv("BACKEND_SHARED_SECRET", "mi_secreto_compartido")

client = None
db = None

def validar_gateway(secret: str):
    if secret != SHARED_SECRET:
        raise HTTPException(status_code=403, detail="Acceso no autorizado")

@asynccontextmanager
async def lifespan(app: FastAPI):
    global client, db
    client = AsyncIOMotorClient(MONGODB_URL)
    db = client["pizzeria"]
    log.info("Payments Service conectado")
    yield
    client.close()

app = FastAPI(
    title="Payments Service",
    lifespan=lifespan
)


class TarjetaIn(BaseModel):
    titular: str
    numero: str
    vencimiento: str
    cvv: str

class CrearPagoRequest(BaseModel):
    order_id: str
    card_id: str
    monto: float
    moneda: str = "CLP"

@app.post(
    "/cards",
    status_code=status.HTTP_201_CREATED
)
async def registrar_tarjeta(
    tarjeta: TarjetaIn,
    x_gateway_secret: str = Header(default="")
):

    validar_gateway(x_gateway_secret)
    ultimos4 = tarjeta.numero[-4:]
    doc = {
        "titular": tarjeta.titular,
        "numero": tarjeta.numero,
        "ultimos4": ultimos4,
        "vencimiento": tarjeta.vencimiento
    }

    try:
        res = await db.cards.insert_one(doc)
        return {
            "id": str(res.inserted_id),
            "titular": tarjeta.titular,
            "ultimos4": ultimos4,
            "mensaje": "Tarjeta registrada correctamente"
        }

    except Exception as e:
        log.error(f"Error registrando tarjeta: {e}")
        raise HTTPException(
            status_code=503,
            detail="No fue posible registrar la tarjeta"
        )

@app.get("/cards")
async def listar_tarjetas(
    x_gateway_secret: str = Header(default="")
):

    validar_gateway(x_gateway_secret)
    tarjetas = []
    async for card in db.cards.find():

        tarjetas.append({
            "id": str(card["_id"]),
            "titular": card.get("titular"),
            "ultimos4": card.get("ultimos4"),
            "vencimiento": card.get("vencimiento")
        })

    return tarjetas

@app.post(
    "/payments",
    status_code=status.HTTP_201_CREATED
)
async def crear_pago(
    datos: CrearPagoRequest,
    x_gateway_secret: str = Header(default="")
):

    validar_gateway(x_gateway_secret)

    try:

        tarjeta = await db.cards.find_one({
            "_id": ObjectId(datos.card_id)
        })

        if not tarjeta:

            raise HTTPException(
                status_code=404,
                detail="Tarjeta no encontrada"
            )

        pedido = await db.orders.find_one({
            "_id": ObjectId(datos.order_id)
        })

        if not pedido:

            raise HTTPException(
                status_code=404,
                detail="Pedido no encontrado"
            )

        pago = {

            "order_id": datos.order_id,

            "card_id": datos.card_id,

            "monto": datos.monto,

            "moneda": datos.moneda,

            "estado": "APROBADO"
        }

        resultado = await db.payments.insert_one(
            pago
        )

        await db.orders.update_one(
            {
                "_id": ObjectId(datos.order_id)
            },
            {
                "$set": {
                    "estado": "PAGADO"
                }
            }
        )

        return {

            "id": str(resultado.inserted_id),

            "order_id": datos.order_id,

            "card_id": datos.card_id,

            "monto": datos.monto,

            "moneda": datos.moneda,

            "estado": "APROBADO"
        }

    except HTTPException:

        raise

    except Exception as e:

        log.error(
            f"Error creando pago: {e}"
        )

        raise HTTPException(
            status_code=503,
            detail="No fue posible procesar el pago"
        )

@app.get("/payments/{order_id}")
async def obtener_pago(
    order_id: str,
    x_gateway_secret: str = Header(default="")
):

    validar_gateway(x_gateway_secret)
    pago = await db.payments.find_one({
        "order_id": order_id
    })

    if not pago:
        raise HTTPException(
            status_code=404,
            detail="Pago no encontrado"
        )

    return {
        "id": str(pago["_id"]),
        "order_id": pago["order_id"],
        "card_id": pago["card_id"],
        "monto": pago["monto"],
        "moneda": pago.get("moneda", "CLP"),
        "estado": pago["estado"]
    }
