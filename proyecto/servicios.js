// ===== Configuración =====
const API = "http://localhost:8000/api/v1";
const KEY_TOKEN = "fornace_token";
const KEY_USER = "fornace_user";
const KEY_CARRITO = "fornace_carrito";

// ===== Utilidades =====
function leerLS(clave, defecto) {
    try {
        const v = localStorage.getItem(clave);
        return v ? JSON.parse(v) : defecto;
    } catch (e) { return defecto; }
}
function guardarLS(clave, valor) {
    try { localStorage.setItem(clave, JSON.stringify(valor)); } catch (e) { /* sin storage */ }
}
function borrarLS(clave) {
    try { localStorage.removeItem(clave); } catch (e) { /* sin storage */ }
}
function esc(texto) {
    const d = document.createElement("div");
    d.textContent = texto == null ? "" : String(texto);
    return d.innerHTML;
}
function clp(n) { return Number(n).toLocaleString("es-CL"); }
function estaLogueado() { return Boolean(leerLS(KEY_TOKEN, null)); }

let carrito = leerLS(KEY_CARRITO, []);
let catalogo = {};
let tarjetaUsuarioActual = null;

// ===== Inyectar Modal de Cuenta si la página no lo tiene =====
function asegurarModalCuenta() {
    if (document.getElementById("myModal")) return;

    const modalHtml = `
    <div class="modal fade" id="myModal" tabindex="-1" aria-labelledby="myModalLabel" aria-hidden="true">
        <div class="modal-dialog modal-dialog-centered">
            <div class="modal-content">
                <div class="modal-header bg-dark text-white">
                    <h5 class="modal-title" id="myModalLabel"><i class="fa fa-user-circle me-2"></i> Mi Cuenta</h5>
                    <button type="button" class="btn-close btn-close-white" data-bs-dismiss="modal" aria-label="Close"></button>
                </div>
                <div class="modal-body p-4">
                    <div class="d-flex justify-content-center gap-2 mb-4">
                        <button class="btn btn-warning fw-bold w-50" type="button" data-bs-toggle="collapse" data-bs-target="#formLogin" aria-expanded="true" aria-controls="formLogin">
                            Iniciar Sesión
                        </button>
                        <button class="btn btn-outline-dark fw-bold w-50" type="button" data-bs-toggle="collapse" data-bs-target="#formRegistro" aria-expanded="false" aria-controls="formRegistro">
                            Registrarse
                        </button>
                    </div>

                    <div class="collapse show" id="formLogin" data-bs-parent="#myModal">
                        <form>
                            <h5 class="fw-bold mb-3">Ingresar a tu Cuenta</h5>
                            <div class="mb-3">
                                <label for="loginEmail" class="form-label">Correo Electrónico</label>
                                <input type="email" class="form-control" id="loginEmail" name="email" placeholder="tu@email.com" required>
                            </div>
                            <div class="mb-3">
                                <label for="loginPassword" class="form-label">Contraseña</label>
                                <input type="password" class="form-control" id="loginPassword" name="password" placeholder="••••••••" required>
                            </div>
                            <button type="submit" class="btn btn-warning w-100 fw-bold">Ingresar</button>
                        </form>
                    </div>

                    <div class="collapse" id="formRegistro" data-bs-parent="#myModal">
                        <form>
                            <h5 class="fw-bold mb-3">Crear nueva cuenta</h5>
                            <div class="mb-3">
                                <label for="regNombre" class="form-label">Nombre Completo</label>
                                <input type="text" class="form-control" id="regNombre" name="nombre" placeholder="Ej: Juan Pérez" required>
                            </div>
                            <div class="mb-3">
                                <label for="regEmail" class="form-label">Correo Electrónico</label>
                                <input type="email" class="form-control" id="regEmail" name="email" placeholder="tu@email.com" required>
                            </div>
                            <div class="mb-3">
                                <label for="regPassword" class="form-label">Contraseña</label>
                                <input type="password" class="form-control" id="regPassword" name="password" placeholder="••••••••" required>
                            </div>
                            <button type="submit" class="btn btn-success w-100 fw-bold">Registrarse</button>
                        </form>
                    </div>
                </div>
            </div>
        </div>
    </div>`;

    document.body.insertAdjacentHTML("beforeend", modalHtml);
}

// ===== Inyectar Modal de Pago con Tarjeta (Solo se muestra si el usuario aún no tiene tarjeta) =====
function asegurarModalPagoTarjeta() {
    if (document.getElementById("modalPagoTarjeta")) return;

    const modalPagoHtml = `
    <div class="modal fade" id="modalPagoTarjeta" tabindex="-1" aria-hidden="true">
        <div class="modal-dialog modal-dialog-centered">
            <div class="modal-content">
                <div class="modal-header bg-dark text-white">
                    <h5 class="modal-title"><i class="fa fa-credit-card text-warning me-2"></i> Método de Pago: Tarjeta</h5>
                    <button type="button" class="btn-close btn-close-white" data-bs-dismiss="modal"></button>
                </div>
                <div class="modal-body">
                    <form id="formPagoTarjeta" onsubmit="procesarPagoTarjeta(event)">
                        <div class="mb-3">
                            <label class="form-label fw-bold">Tipo de Tarjeta</label>
                            <select id="tarjetaTipo" class="form-select">
                                <option value="TARJETA_CREDITO">Tarjeta de Crédito</option>
                                <option value="TARJETA_DEBITO">Tarjeta de Débito</option>
                            </select>
                        </div>
                        <div class="mb-3">
                            <label class="form-label fw-bold">Titular de la Tarjeta</label>
                            <input type="text" id="tarjetaTitular" class="form-control" placeholder="Ej: Juan Pérez" required>
                        </div>
                        <div class="mb-3">
                            <label class="form-label fw-bold">Número de Tarjeta</label>
                            <input type="text" id="tarjetaNumero" class="form-control" maxlength="19" placeholder="0000 0000 0000 0000" required>
                        </div>
                        <div class="row g-2 mb-3">
                            <div class="col-6">
                                <label class="form-label fw-bold">Fecha Expiración</label>
                                <input type="text" id="tarjetaExpiracion" class="form-control" maxlength="5" placeholder="MM/AA" required>
                            </div>
                            <div class="col-6">
                                <label class="form-label fw-bold">CVV</label>
                                <input type="password" id="tarjetaCvv" class="form-control" maxlength="4" placeholder="123" required>
                            </div>
                        </div>
                        <div class="alert alert-light border d-flex justify-content-between align-items-center">
                            <span class="fw-bold">Total a pagar:</span>
                            <span class="h5 mb-0 text-success fw-bold">$<span id="montoModalTarjeta">0</span> CLP</span>
                        </div>
                        <button type="submit" id="btnConfirmarPago" class="btn btn-success w-100 fw-bold">
                            <i class="fa fa-lock me-1"></i> Pagar Ahora
                        </button>
                    </form>
                </div>
            </div>
        </div>
    </div>`;

    document.body.insertAdjacentHTML("beforeend", modalPagoHtml);

    const inputNum = document.getElementById("tarjetaNumero");
    if (inputNum) {
        inputNum.addEventListener("input", (e) => {
            const digits = e.target.value.replace(/\D/g, "").slice(0, 16);
            e.target.value = digits.replace(/(.{4})/g, "$1 ").trim();
        });
    }
    const inputExp = document.getElementById("tarjetaExpiracion");
    if (inputExp) {
        inputExp.addEventListener("input", (e) => {
            const digits = e.target.value.replace(/\D/g, "").slice(0, 4);
            e.target.value = digits.length > 2 ? digits.slice(0, 2) + "/" + digits.slice(2) : digits;
        });
    }
}

function abrirModalCuenta() {
    asegurarModalCuenta();
    const modalEl = document.getElementById("myModal");
    if (modalEl && window.bootstrap) {
        bootstrap.Modal.getOrCreateInstance(modalEl).show();
    }
}

// ===== Consultar y Renderizar Tarjeta Vinculada en el Carrito =====
function actualizarBannerTarjeta() {
    const banner = document.getElementById("bannerTarjetaVinculada");
    if (!banner) return;

    if (tarjetaUsuarioActual && tarjetaUsuarioActual.ultimos_4) {
        banner.className = "alert alert-light border d-flex justify-content-between align-items-center py-2 px-2 mb-3 small";
        banner.innerHTML = `
            <div>
                <i class="fa fa-credit-card text-success me-1"></i>
                <strong>Tarjeta:</strong> **** ${esc(tarjetaUsuarioActual.ultimos_4)}
            </div>
            <button type="button" class="btn btn-sm btn-outline-danger py-0 px-2" onclick="quitarTarjetaUsuario()">
                <i class="fa fa-trash"></i> Quitar
            </button>`;
    } else {
        banner.className = "d-none";
        banner.innerHTML = "";
    }
}

async function cargarTarjetaUsuario() {
    const token = leerLS(KEY_TOKEN, null);
    if (!token) {
        tarjetaUsuarioActual = null;
        actualizarBannerTarjeta();
        return;
    }

    try {
        const res = await fetch(`${API}/payments/payments/tarjeta-usuario`, {
            method: "GET",
            headers: { "Authorization": "Bearer " + token }
        });
        if (res.ok) {
            const data = await res.json();
            tarjetaUsuarioActual = (data.tiene_tarjeta && data.tarjeta) ? data.tarjeta : null;
        } else {
            tarjetaUsuarioActual = null;
        }
    } catch (e) {
        tarjetaUsuarioActual = null;
    }
    actualizarBannerTarjeta();
}

async function quitarTarjetaUsuario() {
    const token = leerLS(KEY_TOKEN, null);
    if (!token) {
        exigirCuenta("Debes iniciar sesión para administrar tu tarjeta.");
        return;
    }

    if (!confirm("¿Deseas quitar la tarjeta vinculada de tu cuenta?")) return;

    try {
        const res = await fetch(`${API}/payments/payments/tarjeta-usuario`, {
            method: "DELETE",
            headers: { "Authorization": "Bearer " + token }
        });

        if (res.status === 401) {
            borrarLS(KEY_TOKEN);
            borrarLS(KEY_USER);
            exigirCuenta("Tu sesión expiró. Inicia sesión nuevamente.");
            return;
        }

        if (!res.ok) {
            const err = await res.json().catch(() => ({}));
            alert("No se pudo quitar la tarjeta: " + (err.detail || res.status));
            return;
        }

        tarjetaUsuarioActual = null;
        actualizarBannerTarjeta();
        alert("Tarjeta eliminada de tu cuenta y actualizada en MongoDB. En tu próxima compra podrás ingresar una nueva.");
    } catch (e) {
        alert("No se pudo conectar con el API Gateway.");
    }
}

// ===== UI de Sesión y Campo de Dirección en el Carrito =====
function prepararUIUsuario() {
    asegurarModalCuenta();
    asegurarModalPagoTarjeta();

    const token = leerLS(KEY_TOKEN, null);
    const user = leerLS(KEY_USER, null);
    const btnCuenta = document.getElementById("btnCuentaNavbar") || document.querySelector('[data-bs-target="#myModal"]');

    if (btnCuenta) {
        if (token && user) {
            btnCuenta.className = "btn btn-success fw-bold";
            btnCuenta.innerHTML = `<i class="fa fa-user"></i> ${esc(user)} (Salir)`;
            btnCuenta.removeAttribute("data-bs-toggle");
            btnCuenta.removeAttribute("data-bs-target");
            btnCuenta.removeAttribute("href");
            btnCuenta.onclick = (e) => {
                e.preventDefault();
                borrarLS(KEY_TOKEN);
                borrarLS(KEY_USER);
                carrito = [];
                tarjetaUsuarioActual = null;
                guardarLS(KEY_CARRITO, carrito);
                alert("Sesión cerrada.");
                window.location.reload();
            };
        } else {
            btnCuenta.className = "btn btn-outline-danger fw-bold";
            btnCuenta.innerHTML = `<i class="fa fa-user"></i> Cuenta`;
            btnCuenta.removeAttribute("href");
            btnCuenta.setAttribute("data-bs-toggle", "modal");
            btnCuenta.setAttribute("data-bs-target", "#myModal");
            btnCuenta.onclick = (e) => {
                e.preventDefault();
                abrirModalCuenta();
            };
        }
    }

    const totalEl = document.getElementById("totalCarrito");
    if (totalEl && !document.getElementById("direccionEntrega")) {
        const contenedorTotal = totalEl.closest(".border-top");
        if (contenedorTotal) {
            const divBanner = document.createElement("div");
            divBanner.id = "bannerTarjetaVinculada";
            divBanner.className = "d-none";
            contenedorTotal.insertBefore(divBanner, contenedorTotal.firstChild);

            const divDir = document.createElement("div");
            divDir.className = "mb-3";
            divDir.innerHTML = `
                <label for="direccionEntrega" class="form-label fw-bold small mb-1">
                    <i class="fa fa-map-marker text-danger"></i> Dirección de Entrega:
                </label>
                <input type="text" id="direccionEntrega" class="form-control form-control-sm"
                    placeholder="Ej: Fernández Concha 700, Las Condes" required>`;
            contenedorTotal.insertBefore(divDir, divBanner);
        }
    }
}

// ===== Carrito =====
function renderCarrito() {
    const lista = document.getElementById("listaCarrito");
    const total = document.getElementById("totalCarrito");
    const contador = document.getElementById("contadorCarrito");
    if (!lista) return;

    let suma = 0, unidades = 0;
    if (carrito.length === 0) {
        lista.innerHTML = '<p class="text-muted text-center my-4">El carrito está vacío</p>';
    } else {
        lista.innerHTML = carrito.map((it, i) => {
            suma += it.precio * it.cantidad;
            unidades += it.cantidad;
            return `<div class="d-flex justify-content-between align-items-start border-bottom py-2">
                <div>
                    <div class="fw-bold">${esc(it.nombre)} x${it.cantidad}</div>
                    ${it.detalle ? `<div class="small text-muted">${esc(it.detalle)}</div>` : ""}
                    <div class="small">$${clp(it.precio * it.cantidad)}</div>
                </div>
                <button class="btn btn-sm btn-outline-danger" onclick="quitarDelCarrito(${i})">&times;</button>
            </div>`;
        }).join("");
    }
    if (total) total.textContent = clp(suma);
    if (contador) contador.textContent = unidades;
    guardarLS(KEY_CARRITO, carrito);
}

function exigirCuenta(mensaje) {
    if (mensaje) alert(mensaje);
    abrirModalCuenta();
}

function agregarAlCarrito(id) {
    if (!estaLogueado()) {
        exigirCuenta("Solo usuarios con cuenta iniciada pueden comprar pizzas. Inicia sesión o regístrate.");
        return;
    }
    const prod = catalogo[id];
    if (!prod) return;
    const existente = carrito.find(it => it.tipo === "catalogo" && it.id === id);
    if (existente) existente.cantidad += 1;
    else carrito.push({ tipo: "catalogo", id, nombre: prod.nombre, precio: prod.precio, cantidad: 1 });
    renderCarrito();
}

function quitarDelCarrito(i) {
    carrito.splice(i, 1);
    renderCarrito();
}

function agregarPizzaPersonalizada() {
    if (!estaLogueado()) {
        exigirCuenta("Debes iniciar sesión o crear una cuenta para armar y comprar tu pizza.");
        return;
    }
    const selTam = document.getElementById("customTamano");
    const selSalsa = document.getElementById("customSalsa");
    if (!selTam || !selSalsa) return;

    const textoTam = selTam.options[selTam.selectedIndex].text.toLowerCase();
    const tamano = textoTam.startsWith("familiar xl") ? "familiar xl"
        : textoTam.startsWith("mediana") ? "mediana" : "familiar";
    const extras = Array.from(document.querySelectorAll(".ingredient-check:checked")).map(c => c.dataset.nombre);
    const precio = Number(selTam.value) + extras.length * 1000;

    carrito.push({
        tipo: "custom",
        nombre: "Pizza personalizada (" + tamano + ")",
        detalle: selSalsa.value + (extras.length ? " + " + extras.join(", ") : ""),
        precio,
        cantidad: 1,
        personalizada: { tamano, salsa: selSalsa.value, extras }
    });
    renderCarrito();

    const modalEl = document.getElementById("modalCustomPizza");
    if (modalEl && window.bootstrap) {
        const m = bootstrap.Modal.getInstance(modalEl);
        if (m) m.hide();
    }
}

// ===== Catálogo Público =====
function tarjetaProducto(p) {
    const id = p._id || p.id;
    const logueado = estaLogueado();
    const botonHtml = logueado
        ? `<button class="btn btn-warning fw-bold" onclick="agregarAlCarrito('${esc(id)}')">Agregar</button>`
        : `<button class="btn btn-outline-secondary btn-sm fw-bold" onclick="exigirCuenta('Crea una cuenta o inicia sesión para comprar pizzas.')"><i class="fa fa-lock"></i> Inicia sesión para comprar</button>`;

    return `<div class="col-md-6 col-lg-4">
        <div class="card h-100 shadow-sm">
            <img src="${esc(p.imagen)}" class="card-img-top" alt="${esc(p.nombre)}" style="height:200px;object-fit:cover" onerror="this.onerror=null;this.src='img/logo.webp'">
            <div class="card-body d-flex flex-column">
                <h5 class="card-title fw-bold">${esc(p.nombre)}</h5>
                <p class="card-text small text-muted">${esc(p.descripcion || (p.ingredientes || []).join(", "))}</p>
                <div class="mt-auto d-flex justify-content-between align-items-center">
                    <span class="fw-bold fs-5">$${clp(p.precio)}</span>
                    ${botonHtml}
                </div>
            </div>
        </div>
    </div>`;
}

async function cargarCatalogo() {
    const contPizzas = document.getElementById("contenedorPizzas");
    const contCombos = document.getElementById("contenedorCombos");
    if (!contPizzas && !contCombos) return;

    try {
        const [rp, rc] = await Promise.all([
            fetch(`${API}/inventory/items`),
            fetch(`${API}/inventory/combos`)
        ]);
        if (!rp.ok || !rc.ok) throw new Error("HTTP " + rp.status + "/" + rc.status);
        const pizzas = await rp.json();
        const combos = await rc.json();

        [...pizzas, ...combos].forEach(p => {
            catalogo[p._id || p.id] = { nombre: p.nombre, precio: p.precio };
        });
        if (contPizzas) contPizzas.innerHTML = pizzas.map(tarjetaProducto).join("");
        if (contCombos) contCombos.innerHTML = combos.map(tarjetaProducto).join("");
    } catch (e) {
        const msg = '<div class="alert alert-danger">No se pudo cargar el catálogo desde el API Gateway.</div>';
        if (contPizzas) contPizzas.innerHTML = msg;
    }
}

// ===== Ejecutar Orden + Pago en Backend =====
async function ejecutarCompraConTarjeta(datosTarjeta, direccion) {
    const token = leerLS(KEY_TOKEN, null);
    const usuarioEmail = leerLS(KEY_USER, "");

    const items = carrito.map(it => it.tipo === "custom"
        ? { personalizada: it.personalizada, cantidad: it.cantidad }
        : { product_id: it.id, precio: it.precio, cantidad: it.cantidad });

    // 1. Crear orden en Orders Service
    const resOrden = await fetch(`${API}/orders/orders`, {
        method: "POST",
        headers: {
            "Content-Type": "application/json",
            "Authorization": "Bearer " + token
        },
        body: JSON.stringify({
            items,
            tipo_entrega: "despacho",
            direccion: direccion
        })
    });
    const dataOrden = await resOrden.json().catch(() => ({}));

    if (resOrden.status === 401) {
        borrarLS(KEY_TOKEN);
        borrarLS(KEY_USER);
        exigirCuenta("Tu sesión expiró. Inicia sesión nuevamente.");
        return;
    }
    if (!resOrden.ok) {
        alert("No se pudo crear el pedido: " + (dataOrden.detail || resOrden.status));
        return;
    }

    // 2. Registrar pago en Payments Service vinculado al usuario
    const resPago = await fetch(`${API}/payments/payments`, {
        method: "POST",
        headers: {
            "Content-Type": "application/json",
            "Authorization": "Bearer " + token
        },
        body: JSON.stringify({
            order_id: dataOrden.id,
            monto: dataOrden.total,
            moneda: dataOrden.moneda || "CLP",
            metodo: datosTarjeta.metodo,
            titular: datosTarjeta.titular,
            ultimos_4: datosTarjeta.ultimos_4,
            expiracion: datosTarjeta.expiracion,
            usuario_email: usuarioEmail
        })
    });
    const dataPago = await resPago.json().catch(() => ({}));

    if (!resPago.ok) {
        alert("Pedido creado (" + dataOrden.id + "), pero falló el pago: " + (dataPago.detail || resPago.status));
        return;
    }

    // Guardar referencia local de la tarjeta vinculada y refrescar banner
    tarjetaUsuarioActual = datosTarjeta;
    actualizarBannerTarjeta();

    // 3. Limpiar carrito y cerrar modales/offcanvas
    carrito = [];
    const inputDir = document.getElementById("direccionEntrega");
    if (inputDir) inputDir.value = "";
    renderCarrito();

    const formPago = document.getElementById("formPagoTarjeta");
    if (formPago) formPago.reset();

    const modalEl = document.getElementById("modalPagoTarjeta");
    if (modalEl && window.bootstrap) {
        const modalInst = bootstrap.Modal.getInstance(modalEl);
        if (modalInst) modalInst.hide();
    }

    const offcanvasEl = document.getElementById("carritoOffcanvas");
    if (offcanvasEl && window.bootstrap) {
        const ocInst = bootstrap.Offcanvas.getInstance(offcanvasEl);
        if (ocInst) ocInst.hide();
    }

    alert(
        "¡Pago realizado con éxito!\n" +
        "Estado en MongoDB: " + dataPago.estado + "\n" +
        "ID Pedido: " + dataOrden.id + "\n" +
        "ID Pago: " + dataPago.id + "\n" +
        "Usuario vinculado: " + (usuarioEmail || dataPago.user_id) + "\n" +
        "Tarjeta utilizada: **** " + datosTarjeta.ultimos_4 + " (" + datosTarjeta.titular + ")\n" +
        "Dirección: " + direccion + "\n" +
        "Total: $" + clp(dataPago.monto) + " " + dataPago.moneda
    );
}

// ===== Botón "Finalizar Compra": Solo pide tarjeta la primera vez =====
async function finalizarCompra() {
    const token = leerLS(KEY_TOKEN, null);
    if (!token) {
        await fetch(`${API}/orders/orders`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ items: [] })
        }).catch(() => {});
        exigirCuenta("Debes iniciar sesión o crear una cuenta para finalizar la compra.");
        return;
    }

    if (carrito.length === 0) {
        alert("El carrito está vacío");
        return;
    }

    const inputDir = document.getElementById("direccionEntrega");
    const direccion = inputDir ? inputDir.value.trim() : "";
    if (!direccion) {
        alert("Por favor ingresa tu dirección de entrega antes de finalizar la compra.");
        if (inputDir) inputDir.focus();
        return;
    }

    try {
        const resTarjeta = await fetch(`${API}/payments/payments/tarjeta-usuario`, {
            method: "GET",
            headers: {
                "Authorization": "Bearer " + token
            }
        });

        if (resTarjeta.status === 401) {
            borrarLS(KEY_TOKEN);
            borrarLS(KEY_USER);
            exigirCuenta("Tu sesión expiró. Inicia sesión nuevamente.");
            return;
        }

        const dataTarjeta = await resTarjeta.json().catch(() => ({ tiene_tarjeta: false }));

        if (resTarjeta.ok && dataTarjeta.tiene_tarjeta && dataTarjeta.tarjeta) {
            tarjetaUsuarioActual = dataTarjeta.tarjeta;
            actualizarBannerTarjeta();
            await ejecutarCompraConTarjeta(dataTarjeta.tarjeta, direccion);
            return;
        }
    } catch (e) {
        // Si falla la consulta previa, abre el modal normalmente
    }

    const suma = carrito.reduce((acc, it) => acc + (it.precio * it.cantidad), 0);
    asegurarModalPagoTarjeta();

    const montoEl = document.getElementById("montoModalTarjeta");
    if (montoEl) montoEl.textContent = clp(suma);

    const offcanvasEl = document.getElementById("carritoOffcanvas");
    if (offcanvasEl && window.bootstrap) {
        const ocInst = bootstrap.Offcanvas.getInstance(offcanvasEl);
        if (ocInst) ocInst.hide();
    }

    const modalEl = document.getElementById("modalPagoTarjeta");
    if (modalEl && window.bootstrap) {
        bootstrap.Modal.getOrCreateInstance(modalEl).show();
    }
}

// ===== Submit del Modal de Tarjeta (Primera compra) =====
async function procesarPagoTarjeta(ev) {
    ev.preventDefault();

    const token = leerLS(KEY_TOKEN, null);
    if (!token) {
        exigirCuenta("Tu sesión expiró. Inicia sesión nuevamente.");
        return;
    }

    const inputDir = document.getElementById("direccionEntrega");
    const direccion = inputDir ? inputDir.value.trim() : "";
    if (!direccion) {
        alert("Por favor ingresa tu dirección de entrega.");
        if (inputDir) inputDir.focus();
        return;
    }

    const tipoTarjeta = document.getElementById("tarjetaTipo")?.value || "TARJETA";
    const titular = (document.getElementById("tarjetaTitular")?.value || "").trim();
    const numTarjeta = (document.getElementById("tarjetaNumero")?.value || "").replace(/\s+/g, "");
    const expiracion = (document.getElementById("tarjetaExpiracion")?.value || "").trim();
    const cvv = (document.getElementById("tarjetaCvv")?.value || "").trim();

    if (numTarjeta.length < 13) {
        alert("Ingresa un número de tarjeta válido.");
        return;
    }
    if (cvv.length < 3) {
        alert("Ingresa un CVV válido.");
        return;
    }

    const btn = document.getElementById("btnConfirmarPago");
    if (btn) {
        btn.disabled = true;
        btn.innerHTML = '<i class="fa fa-spinner fa-spin me-1"></i> Procesando pago...';
    }

    try {
        await ejecutarCompraConTarjeta({
            metodo: tipoTarjeta,
            titular: titular,
            ultimos_4: numTarjeta.slice(-4),
            expiracion: expiracion
        }, direccion);
    } catch (e) {
        alert("No se pudo conectar con el API Gateway.");
    } finally {
        if (btn) {
            btn.disabled = false;
            btn.innerHTML = '<i class="fa fa-lock me-1"></i> Pagar Ahora';
        }
    }
}

// ===== Login y Registro con Auto-Login en la misma página =====
function iniciarCuenta() {
    asegurarModalCuenta();

    const formLogin = document.querySelector("#formLogin form");
    if (formLogin) {
        formLogin.addEventListener("submit", async (ev) => {
            ev.preventDefault();
            let aviso = formLogin.querySelector(".aviso-login");
            if (!aviso) {
                aviso = document.createElement("div");
                aviso.className = "aviso-login small mt-2";
                formLogin.appendChild(aviso);
            }
            const email = document.getElementById("loginEmail").value;
            const password = document.getElementById("loginPassword").value;

            try {
                const res = await fetch(`${API}/auth/login`, {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ username: email, password })
                });
                const data = await res.json().catch(() => ({}));
                if (!res.ok) {
                    aviso.className = "aviso-login small mt-2 text-danger";
                    aviso.textContent = data.detail || "Credenciales inválidas";
                    return;
                }
                guardarLS(KEY_TOKEN, data.access_token);
                guardarLS(KEY_USER, email);
                aviso.className = "aviso-login small mt-2 text-success";
                aviso.textContent = "Sesión iniciada como " + email + ".";
                setTimeout(() => { window.location.reload(); }, 400);
            } catch (e) {
                aviso.className = "aviso-login small mt-2 text-danger";
                aviso.textContent = "No se pudo conectar con el API Gateway.";
            }
        });
    }

    const formRegistro = document.querySelector("#formRegistro form");
    if (formRegistro) {
        formRegistro.addEventListener("submit", async (ev) => {
            ev.preventDefault();
            let aviso = formRegistro.querySelector(".aviso-reg");
            if (!aviso) {
                aviso = document.createElement("div");
                aviso.className = "aviso-reg small mt-2";
                formRegistro.appendChild(aviso);
            }
            const nombre = document.getElementById("regNombre").value;
            const email = document.getElementById("regEmail").value;
            const password = document.getElementById("regPassword").value;

            try {
                const res = await fetch(`${API}/auth/register`, {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ nombre, email, password })
                });
                const data = await res.json().catch(() => ({}));
                if (!res.ok) {
                    aviso.className = "aviso-reg small mt-2 text-danger";
                    aviso.textContent = data.detail || "No se pudo registrar la cuenta";
                    return;
                }
                guardarLS(KEY_TOKEN, data.access_token);
                guardarLS(KEY_USER, email);
                aviso.className = "aviso-reg small mt-2 text-success";
                aviso.textContent = "¡Cuenta creada y sesión iniciada como " + email + "!";
                setTimeout(() => { window.location.reload(); }, 400);
            } catch (e) {
                aviso.className = "aviso-reg small mt-2 text-danger";
                aviso.textContent = "No se pudo conectar con el API Gateway.";
            }
        });
    }

    if (new URLSearchParams(window.location.search).get("login") === "1") {
        abrirModalCuenta();
    }
}

// ===== Contacto =====
async function enviarContacto(ev, form) {
    ev.preventDefault();
    const campos = form.querySelectorAll("input, textarea");
    const datos = {
        nombre: campos[0].value,
        email: campos[1].value,
        asunto: campos[2].value,
        mensaje: campos[3].value
    };
    try {
        const res = await fetch(`${API}/orders/contact`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(datos)
        });
        if (!res.ok) throw new Error(res.status);
        alert("¡Gracias por contactarnos! Te responderemos pronto.");
        form.reset();
    } catch (e) {
        alert("No se pudo enviar el mensaje. Intenta nuevamente.");
    }
}

// ===== Inicio =====
document.addEventListener("DOMContentLoaded", () => {
    prepararUIUsuario();
    renderCarrito();
    cargarTarjetaUsuario();
    cargarCatalogo();
    iniciarCuenta();
});