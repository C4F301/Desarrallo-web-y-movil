from fastapi import FastAPI, HTTPException, Header, status
from motor.motor_asyncio import AsyncIOMotorClient
from contextlib import asynccontextmanager
from pydantic import BaseModel, Field
from bson import ObjectId
import logging
import os

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [ORDERS] %(message)s"
)

log = logging.getLogger("orders")

MONGODB_URL = os.getenv("MONGODB_URL", "mongodb://localhost:27017")
SHARED_SECRET = os.getenv("BACKEND_SHARED_SECRET", "mi_secreto_compartido")

client = None
db = None

PRECIOS_TAMANO = {
    "mediana": 7000,
    "familiar": 10000,
    "familiar xl": 13000
}
PRECIO_EXTRA = 1000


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
    log.info("Orders conectado a MongoDB")
    yield
    client.close()


app = FastAPI(title="Orders Service", lifespan=lifespan)


class PizzaPersonalizada(BaseModel):
    tamano: str
    salsa: str
    extras: list[str] = Field(default_factory=list)


class ItemOrden(BaseModel):
    product_id: str | None = None
    precio: float | None = None
    cantidad: int = 1
    personalizada: PizzaPersonalizada | None = None


class CrearOrdenRequest(BaseModel):
    items: list[ItemOrden]
    tipo_entrega: str = "despacho"
    direccion: str = ""


class ContactRequest(BaseModel):
    nombre: str
    email: str
    asunto: str
    mensaje: str


async def _buscar_producto_oficial(product_id: str) -> dict | None:
    if ObjectId.is_valid(product_id):
        oid = ObjectId(product_id)
        prod = await db.pizzas.find_one({"_id": oid}) or await db.combos.find_one({"_id": oid})
        if prod:
            return prod
    return await db.pizzas.find_one({"id": product_id}) or await db.combos.find_one({"id": product_id})


@app.post("/orders", status_code=status.HTTP_201_CREATED)
async def crear_orden(
    orden: CrearOrdenRequest,
    x_gateway_secret: str = Header(default=""),
    x_user_id: str = Header(default=""),
    x_username: str = Header(default="")
):
    validar_gateway(x_gateway_secret)

    if not orden.items:
        raise HTTPException(
            status_code=400,
            detail="La orden debe tener al menos un producto"
        )

    items_procesados = []
    total = 0

    for item in orden.items:
        if item.cantidad <= 0:
            raise HTTPException(status_code=400, detail="La cantidad debe ser mayor a 0")

        if item.personalizada is not None:
            tamano_norm = item.personalizada.tamano.strip().lower()
            if tamano_norm not in PRECIOS_TAMANO:
                raise HTTPException(status_code=400, detail=f"Tamaño no válido: {item.personalizada.tamano}")

            precio_unitario = PRECIOS_TAMANO[tamano_norm] + len(item.personalizada.extras) * PRECIO_EXTRA
            subtotal = precio_unitario * item.cantidad
            total += subtotal

            items_procesados.append({
                "tipo": "personalizada",
                "nombre": f"Pizza personalizada ({tamano_norm})",
                "tamano": tamano_norm,
                "salsa": item.personalizada.salsa,
                "extras": item.personalizada.extras,
                "precio_unitario": precio_unitario,
                "cantidad": item.cantidad,
                "subtotal": subtotal
            })

        elif item.product_id:
            producto = await _buscar_producto_oficial(item.product_id)
            if not producto:
                raise HTTPException(
                    status_code=404,
                    detail=f"Producto no encontrado en catálogo: {item.product_id}"
                )

            precio_unitario = float(producto["precio"])
            subtotal = precio_unitario * item.cantidad
            total += subtotal

            items_procesados.append({
                "tipo": "catalogo",
                "product_id": str(producto["_id"]),
                "nombre": producto["nombre"],
                "precio_unitario": precio_unitario,
                "cantidad": item.cantidad,
                "subtotal": subtotal
            })
        else:
            raise HTTPException(status_code=400, detail="Item inválido en la orden")

    doc = {
        "user_id": x_user_id,
        "username": x_username,
        "items": items_procesados,
        "tipo_entrega": orden.tipo_entrega,
        "direccion": orden.direccion,
        "total": total,
        "moneda": "CLP",
        "estado": "PENDIENTE_PAGO"
    }

    res = await db.orders.insert_one(doc)
    order_id = str(res.inserted_id)
    log.info("Orden creada id=%s user=%s total=%s", order_id, x_username, total)

    return {
        "id": order_id,
        "total": total,
        "moneda": "CLP",
        "estado": "PENDIENTE_PAGO"
    }


@app.patch("/orders/{order_id}/pagar")
async def marcar_orden_pagada(
    order_id: str,
    x_gateway_secret: str = Header(default="")
):
    validar_gateway(x_gateway_secret)

    if not ObjectId.is_valid(order_id):
        raise HTTPException(status_code=400, detail="ID de orden inválido")

    res = await db.orders.update_one(
        {"_id": ObjectId(order_id)},
        {"$set": {"estado": "PAGADO"}}
    )

    if res.matched_count == 0:
        raise HTTPException(status_code=404, detail="Orden no encontrada")

    log.info("Orden %s actualizada a estado=PAGADO en MongoDB", order_id)
    return {"id": order_id, "estado": "PAGADO"}


@app.get("/orders/{order_id}")
async def obtener_orden(
    order_id: str,
    x_gateway_secret: str = Header(default="")
):
    validar_gateway(x_gateway_secret)

    if not ObjectId.is_valid(order_id):
        raise HTTPException(status_code=400, detail="ID de orden inválido")

    orden = await db.orders.find_one({"_id": ObjectId(order_id)})
    if not orden:
        raise HTTPException(status_code=404, detail="Orden no encontrada")

    orden["id"] = str(orden.pop("_id"))
    return orden


@app.post("/contact", status_code=status.HTTP_201_CREATED)
async def guardar_contacto(
    datos: ContactRequest,
    x_gateway_secret: str = Header(default="")
):
    validar_gateway(x_gateway_secret)
    res = await db.contacts.insert_one(datos.model_dump())
    return {"id": str(res.inserted_id), "status": "recibido"}