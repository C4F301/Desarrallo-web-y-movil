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
    usuario_email: str = ""


@app.get("/payments/tarjeta-usuario")
async def obtener_tarjeta_usuario(
    x_gateway_secret: str = Header(default=""),
    x_user_id: str = Header(default="")
):
    validar_gateway(x_gateway_secret)

    if not x_user_id:
        raise HTTPException(status_code=401, detail="Usuario no autenticado")

    if ObjectId.is_valid(x_user_id):
        usuario = await db.users.find_one({"_id": ObjectId(x_user_id)})
        if usuario and usuario.get("ultima_tarjeta"):
            return {
                "tiene_tarjeta": True,
                "tarjeta": usuario["ultima_tarjeta"]
            }

    return {"tiene_tarjeta": False, "tarjeta": None}


@app.delete("/payments/tarjeta-usuario")
async def eliminar_tarjeta_usuario(
    x_gateway_secret: str = Header(default=""),
    x_user_id: str = Header(default="")
):
    validar_gateway(x_gateway_secret)

    if not x_user_id:
        raise HTTPException(status_code=401, detail="Usuario no autenticado")

    if not ObjectId.is_valid(x_user_id):
        raise HTTPException(status_code=400, detail="ID de usuario inválido")

    # 1. Eliminar la tarjeta vinculada en la colección 'users'
    res_user = await db.users.update_one(
        {"_id": ObjectId(x_user_id)},
        {
            "$unset": {"ultima_tarjeta": ""},
            "$set": {"tarjetas_vinculadas": []}
        }
    )

    # 2. Eliminar los datos de la tarjeta (titular, ultimos_4, expiracion) en 'payments' del usuario
    res_payments = await db.payments.update_many(
        {"user_id": x_user_id},
        {
            "$unset": {
                "titular": "",
                "ultimos_4": "",
                "expiracion": ""
            },
            "$set": {
                "tarjeta_eliminada": True
            }
        }
    )

    # 3. Limpiar también los últimos 4 dígitos en 'orders' del usuario
    await db.orders.update_many(
        {"user_id": x_user_id},
        {"$unset": {"tarjeta_ultimos_4": ""}}
    )

    log.info(
        f"Tarjeta eliminada para user_id={x_user_id} | "
        f"users={res_user.modified_count}, payments={res_payments.modified_count}"
    )

    return {
        "eliminada": True,
        "user_id": x_user_id,
        "pagos_actualizados": res_payments.modified_count,
        "mensaje": "Tarjeta eliminada de users y payments correctamente"
    }


@app.post("/payments", status_code=status.HTTP_201_CREATED)
async def crear_pago(
    datos: CrearPagoRequest,
    x_gateway_secret: str = Header(default=""),
    x_user_id: str = Header(default="")
):
    validar_gateway(x_gateway_secret)

    if not x_user_id:
        raise HTTPException(
            status_code=401,
            detail="Usuario no identificado para vincular el pago y la tarjeta"
        )

    ahora = datetime.now(timezone.utc).isoformat()

    tarjeta_vinculada = {
        "metodo": datos.metodo,
        "titular": datos.titular,
        "ultimos_4": datos.ultimos_4,
        "expiracion": datos.expiracion
    }

    pago = {
        "order_id": datos.order_id,
        "user_id": x_user_id,
        "usuario_email": datos.usuario_email,
        "monto": datos.monto,
        "moneda": datos.moneda,
        "metodo": datos.metodo,
        "titular": datos.titular,
        "ultimos_4": datos.ultimos_4,
        "expiracion": datos.expiracion,
        "estado": "PAGADO",
        "fecha_pago": ahora
    }

    try:
        # 1. Insertar pago en colección 'payments' vinculado al user_id
        res = await db.payments.insert_one(pago)

        # 2. Vincular la tarjeta al perfil del usuario en la colección 'users'
        filtro_usuario = {"_id": ObjectId(x_user_id)} if ObjectId.is_valid(x_user_id) else {"email": datos.usuario_email}
        await db.users.update_one(
            filtro_usuario,
            {
                "$addToSet": {"tarjetas_vinculadas": tarjeta_vinculada},
                "$set": {"ultima_tarjeta": {**tarjeta_vinculada, "actualizada_en": ahora}}
            }
        )

        # 3. Actualizar el pedido en 'orders' a PAGADO
        if ObjectId.is_valid(datos.order_id):
            await db.orders.update_one(
                {"_id": ObjectId(datos.order_id)},
                {"$set": {
                    "estado": "PAGADO",
                    "user_id": x_user_id,
                    "metodo_pago": datos.metodo,
                    "tarjeta_ultimos_4": datos.ultimos_4,
                    "payment_id": str(res.inserted_id)
                }}
            )

        log.info(
            f"Pago PAGADO _id={res.inserted_id} order_id={datos.order_id} "
            f"vinculado a user_id={x_user_id} (tarjeta ****{datos.ultimos_4})"
        )

        return {
            "id": str(res.inserted_id),
            "order_id": datos.order_id,
            "user_id": x_user_id,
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
    x_gateway_secret: str = Header(default=""),
    x_user_id: str = Header(default="")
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
        "user_id": pago.get("user_id", ""),
        "monto": pago["monto"],
        "moneda": pago.get("moneda", "CLP"),
        "metodo": pago.get("metodo", "TARJETA"),
        "titular": pago.get("titular", ""),
        "ultimos_4": pago.get("ultimos_4", ""),
        "estado": pago["estado"]
    }