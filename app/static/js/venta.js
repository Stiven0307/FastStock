// Carrito de la pantalla de caja. Solo arma el pedido: la validación real de
// existencias la hace MySQL (trigger) cuando se registra la venta.
(function () {
  const carrito = new Map(); // id_producto -> {nombre, precio, max, cantidad}
  const pesos = (v) => "$" + Math.round(v).toLocaleString("es-CO");

  const contenedor = document.getElementById("carrito");
  const total = document.getElementById("total");
  const cobrar = document.getElementById("cobrar");
  const items = document.getElementById("items");

  function dibujar() {
    contenedor.innerHTML = "";
    let suma = 0;

    if (carrito.size === 0) {
      contenedor.innerHTML =
        '<div class="carrito-vacio"><i class="bi bi-cart"></i>Aún no hay productos</div>';
    }

    for (const [id, p] of carrito) {
      suma += p.precio * p.cantidad;
      const fila = document.createElement("div");
      fila.className = "renglon";
      fila.innerHTML = `
        <div class="renglon-nombre"></div>
        <div class="cantidad-control">
          <button type="button" data-accion="menos" aria-label="Quitar uno"><i class="bi bi-dash"></i></button>
          <span>${p.cantidad}</span>
          <button type="button" data-accion="mas" aria-label="Agregar uno"><i class="bi bi-plus"></i></button>
        </div>
        <div class="fw-bold tabular" style="min-width: 78px; text-align: right">${pesos(p.precio * p.cantidad)}</div>`;
      const nombre = fila.querySelector(".renglon-nombre");
      nombre.textContent = p.nombre;
      const sub = document.createElement("div");
      sub.className = "renglon-sub";
      sub.textContent = pesos(p.precio) + " c/u";
      nombre.appendChild(sub);

      fila.querySelector('[data-accion="menos"]').onclick = () => cambiar(id, -1);
      fila.querySelector('[data-accion="mas"]').onclick = () => cambiar(id, +1);
      contenedor.appendChild(fila);
    }

    total.textContent = pesos(suma);
    cobrar.disabled = carrito.size === 0;
    items.value = JSON.stringify(
      [...carrito].map(([id, p]) => ({ id_producto: Number(id), cantidad: p.cantidad }))
    );
  }

  function cambiar(id, delta) {
    const p = carrito.get(id);
    if (!p) return;
    p.cantidad = Math.min(p.max, p.cantidad + delta);
    if (p.cantidad <= 0) carrito.delete(id);
    dibujar();
  }

  document.querySelectorAll(".producto-card").forEach((boton) => {
    boton.addEventListener("click", () => {
      const id = boton.dataset.id;
      if (carrito.has(id)) return cambiar(id, +1);
      carrito.set(id, {
        nombre: boton.dataset.nombre,
        precio: Number(boton.dataset.precio),
        max: Number(boton.dataset.max),
        cantidad: 1,
      });
      dibujar();
    });
  });

  document.getElementById("buscar").addEventListener("input", (e) => {
    const texto = e.target.value.trim().toLowerCase();
    document.querySelectorAll(".producto-card").forEach((b) => {
      b.style.display = b.dataset.nombre.toLowerCase().includes(texto) ? "" : "none";
    });
  });

  document.getElementById("limpiar").onclick = () => { carrito.clear(); dibujar(); };
  document.getElementById("form-venta").addEventListener("submit", () => { cobrar.disabled = true; });

  dibujar();
})();
