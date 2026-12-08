<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="UTF-8">
<title>Pagar Pedido - La Fornace</title>

<style>
body{
    font-family: Arial, sans-serif;
    max-width:800px;
    margin:auto;
    padding:20px;
}

input{
    width:100%;
    padding:10px;
    margin-bottom:10px;
}

button{
    padding:12px;
    background:#d62828;
    color:white;
    border:none;
    cursor:pointer;
}

button:hover{
    background:#b71c1c;
}

.card{
    border:1px solid #ccc;
    padding:20px;
    border-radius:8px;
}
</style>

</head>
<body>

<h1>Pago de Pedido</h1>

<div class="card">

<h3>Datos del Pedido</h3>

<label>Order ID</label>
<input type="text" id="order_id">

<label>Monto</label>
<input type="number" id="monto">

<hr>

<h3>Datos de la Tarjeta</h3>

<label>Titular</label>
<input type="text" id="titular">

<label>Número Tarjeta</label>
<input type="text" id="numero">

<label>Vencimiento</label>
<input type="text" id="vencimiento" placeholder="12/28">

<label>CVV</label>
<input type="text" id="cvv">

<button onclick="pagar()">
Procesar Pago
</button>

<p id="resultado"></p>

</div>

<script>

async function pagar(){

    try{

        let titular =
            document.getElementById('titular').value;

        let numero =
            document.getElementById('numero').value;

        let vencimiento =
            document.getElementById('vencimiento').value;

        let cvv =
            document.getElementById('cvv').value;

        let order_id =
            document.getElementById('order_id').value;

        let monto =
            parseFloat(
                document.getElementById('monto').value
            );

        const tarjeta = await fetch(
            "http://localhost:8005/cards",
            {
                method:"POST",
                headers:{
                    "Content-Type":"application/json",
                    "X-Gateway-Secret":"mi_secreto_compartido"
                },
                body:JSON.stringify({
                    titular,
                    numero,
                    vencimiento,
                    cvv
                })
            }
        );

        const tarjetaData =
            await tarjeta.json();

        const pago = await fetch(
            "http://localhost:8005/payments",
            {
                method:"POST",
                headers:{
                    "Content-Type":"application/json",
                    "X-Gateway-Secret":"mi_secreto_compartido"
                },
                body:JSON.stringify({
                    order_id:order_id,
                    card_id:tarjetaData.id,
                    monto:monto
                })
            }
        );

        const pagoData =
            await pago.json();

        document.getElementById("resultado")
        .innerHTML =
            "<b>Pago realizado correctamente</b><br>" +
            "Estado: " + pagoData.estado;

    }
    catch(error){

        document.getElementById("resultado")
        .innerHTML =
            "Error procesando el pago";
    }
}
</script>

</body>
</html>
