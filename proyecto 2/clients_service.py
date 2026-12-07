from fastapi import FastAPI, HTTPException, Header, status
from motor.motor_asyncio import AsyncIOMotorClient
from contextlib import asynccontextmanager
from pydantic import BaseModel
from bson import ObjectId
import logging
import os

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [CLIENTS] %(message)s"
)

log = logging.getLogger("clients")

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
    log.info("Clients conectado a MongoDB")
    yield
    client.close()

app = FastAPI(
    title="Clients Service",
    lifespan=lifespan
)

class ClienteIn(BaseModel):
    nombre: str
    email: str
    telefono: str | None = None


@app.post(
    "/clients",
    status_code=status.HTTP_201_CREATED
)
async def crear_cliente(
    datos: ClienteIn,
    x_gateway_secret: str = Header(default="")
):

    validar_gateway(x_gateway_secret)

    existente = await db.clients.find_one(
        {"email": datos.email}
    )

    if existente:

        raise HTTPException(
            status_code=400,
            detail="El cliente ya existe"
        )

    doc = datos.model_dump()

    res = await db.clients.insert_one(doc)
    return {
        "id": str(res.inserted_id),
        **doc
    }


@app.get("/clients/{client_id}")
async def obtener_cliente(
    client_id: str,
    x_gateway_secret: str = Header(default="")
):

    validar_gateway(x_gateway_secret)

    try:

        cliente = await db.clients.find_one({
            "_id": ObjectId(client_id)
        })

        if not cliente:

            raise HTTPException(
                status_code=404,
                detail="Cliente no encontrado"
            )

        return {

            "id": str(cliente["_id"]),
            "nombre": cliente.get("nombre"),
            "email": cliente.get("email"),
            "telefono": cliente.get("telefono")
        }

    except HTTPException:
        raise

    except Exception:
        raise HTTPException(
            status_code=400,
            detail="ID inválido"
        )


@app.put("/clients/{client_id}")
async def actualizar_cliente(
    client_id: str,
    datos: ClienteIn,
    x_gateway_secret: str = Header(default="")
):

    validar_gateway(x_gateway_secret)

    try:
        resultado = await db.clients.update_one(
            {"_id": ObjectId(client_id)},
            {
                "$set": datos.model_dump()
            }
        )

        if resultado.matched_count == 0:
            raise HTTPException(
                status_code=404,
                detail="Cliente no encontrado"
            )

        return {
            "mensaje": "Cliente actualizado"
        }

    except HTTPException:
        raise

    except Exception:

        raise HTTPException(
            status_code=400,
            detail="ID inválido"
        )
