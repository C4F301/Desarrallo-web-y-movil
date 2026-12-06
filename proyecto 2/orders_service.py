from typing import List, Optional
from fastapi import FastAPI, HTTPException, Header, status
from pydantic import BaseModel
from motor.motor_asyncio import AsyncIOMotorClient
from contextlib import asynccontextmanager
from bson import ObjectId
import logging
import os

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] [orders_service] %(message)s"
)
logger = logging.getLogger(__name__)

MONGODB_URL = os.getenv("MONGODB_URL", "mongodb://localhost:27017")
SHARED_SECRET = os.getenv("BACKEND_SHARED_SECRET", "mi_secreto_compartido")

client: AsyncIOMotorClient = None
db = None

def validar_secreto_gateway(x_gateway_secret: str, ruta: str) -> None:
    if not x_gateway_secret or x_gateway_secret != SHARED_SECRET:
        logger.warning(f"403 Forbidden en {ruta}: X-Gateway-Secret invalido o ausente")
        raise HTTPException(status_code=403, detail="Acceso no autorizado al backend")
    logger.info(f"Secreto OK en {ruta}: X-Gateway-Secret validado")

@asynccontextmanager
async def lifespan(app: FastAPI):
    global client, db
    client = AsyncIOMotorClient(MONGODB_URL)
    db = client["pizzeria"]
    logger.info("Conectado a MongoDB (base de datos: pizzeria)")
    yield
    client.close()
    logger.info("Conexion a MongoDB cerrada")

app = FastAPI(title="Orders Service - La Fornace", lifespan=lifespan)

class PizzaPersonalizadaIn(BaseModel):
    tamano: Optional[str] = "familiar"
    salsa: Optional[str] = "bbq"
    extras: Optional[List[str]] = []

class ItemPedidoIn(BaseModel):
    product_id: Optional[str] = None
    id: Optional[str] = None
    precio: Optional[float] = None
    personalizada: Optional[PizzaPersonalizadaIn] = None
    cantidad: int = 1

class CrearPedidoIn(BaseModel):
    items: List[ItemPedidoIn]
    tipo_entrega: Optional[str] = "despacho"
    direccion: Optional[str] = "Av. Siempre Viva 742"
    local_id: Optional[str] = "casona"

@app.post("/orders", status_code=status.HTTP_201_CREATED)
async def crear_orden(
    pedido: CrearPedidoIn,
    x_gateway_secret: str = Header(default=""),
    x_user_id: str = Header(default=""),
):
    validar_secreto_gateway(x_gateway_secret, "/orders")
    logger.info(f"Crear orden: {len(pedido.items)} item(s), usuario={x_user_id or 'desconocido'}")

    PRECIOS_BASE_CUSTOM = {"mediana": 7000, "familiar": 10000, "familiar xl": 13000}
    PRECIO_EXTRA = 1000

    ################
    total_calculado = 0.0

    for item in pedido.items:

        p_id = item.product_id or item.id
        precio_item = 0.0

        if p_id and db is not None:

            try:

                prod = await db.pizzas.find_one({
                    "_id": ObjectId(p_id)
                })

                if not prod:

                    prod = await db.combos.find_one({
                        "_id": ObjectId(p_id)
                    })

                if prod and "precio" in prod:

                    precio_item = float(prod["precio"])

                else:

                    raise HTTPException(
                        status_code=404,
                        detail=f"Producto {p_id} no encontrado"
                    )

            except HTTPException:

                raise

            except Exception as e:

                logger.error(
                    f"Error consultando producto {p_id}: {e}"
                )

                raise HTTPException(
                    status_code=503,
                    detail="No fue posible consultar el catálogo"
                )

        if precio_item == 0.0 and item.personalizada:

            tamano_key = (
                item.personalizada.tamano or "familiar"
            ).lower()

            base = PRECIOS_BASE_CUSTOM.get(
                tamano_key,
                10000
            )

            extras_costo = (
                len(item.personalizada.extras or [])
                * PRECIO_EXTRA
            )

            precio_item = base + extras_costo

        if precio_item == 0.0:

            raise HTTPException(
                status_code=400,
                detail=f"No se encontró el precio oficial del producto {p_id}"
            )

        total_calculado += (
            precio_item * item.cantidad
        )

    items_guardados = []

    for item in pedido.items:

    ##############

        items_guardados.append({

            "product_id": item.product_id or item.id,

            "cantidad": item.cantidad,

            "personalizada": (
                item.personalizada.model_dump()
                if item.personalizada
                else None
            )

        })

    #################

    doc_orden = {

        "items": items_guardados,

        "tipo_entrega": pedido.tipo_entrega,

        "direccion": pedido.direccion,

        "local_id": pedido.local_id,

        "cliente_id": x_user_id or None,

        "total": total_calculado,

        "estado": "PENDIENTE_PAGO"

    }

    try:

        logger.info(
            f"MongoDB insert_one en 'orders' (total={total_calculado}, cliente={x_user_id})"
        )

        res = await db.orders.insert_one(
            doc_orden
        )

        nuevo_id = str(res.inserted_id)

        logger.info(
            f"MongoDB insert_one en 'orders' exitoso: _id={nuevo_id}"
        )

    except Exception as e:

        logger.error(
            f"MongoDB ERROR al insertar la orden: {e}"
        )

        raise HTTPException(
            status_code=503,
            detail="No se pudo guardar el pedido en la base de datos"
        )

    return {

        "id": nuevo_id,

        "estado": "PENDIENTE_PAGO",

        "total": total_calculado,

        "moneda": "CLP"

    }
##################
@app.post("/contact", status_code=status.HTTP_201_CREATED)
async def registrar_contacto(datos: dict, x_gateway_secret: str = Header(default="")):
    validar_secreto_gateway(x_gateway_secret, "/contact")

    if db is not None:
        res = await db.contactos.insert_one(datos)
        logger.info(f"MongoDB insert_one en 'contactos' exitoso: _id={res.inserted_id}")
    return {
        "id": str(res.inserted_id) if db is not None else "msg_01",
        "estado": "RECIBIDO"
    }

# VER SI FUNCIONA O SE QUITA 

@app.get("/orders/{order_id}")
async def obtener_orden(
    order_id: str,
    x_gateway_secret: str = Header(default="")
):

    validar_secreto_gateway(
        x_gateway_secret,
        f"/orders/{order_id}"
    )

    try:

        orden = await db.orders.find_one(
            {"_id": ObjectId(order_id)}
        )

        if not orden:
            raise HTTPException(
                status_code=404,
                detail="Pedido no encontrado"
            )

        orden["_id"] = str(orden["_id"])

        return orden

    except HTTPException:
        raise

    except Exception as e:

        logger.error(
            f"Error obteniendo pedido {order_id}: {e}"
        )

        raise HTTPException(
            status_code=500,
            detail="Error obteniendo pedido"
        )

# VER SI FUNCIONA O SE QUITA 

