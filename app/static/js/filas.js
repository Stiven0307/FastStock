// Filas dinámicas para formularios con renglones (recetas y compras).
// Uso: <div data-filas="#plantilla-id"> ... </div> + botón [data-agregar-fila="#contenedor"]
document.querySelectorAll("[data-agregar-fila]").forEach((boton) => {
  const contenedor = document.querySelector(boton.dataset.agregarFila);
  const plantilla = document.querySelector(contenedor.dataset.filas);

  const agregar = () => {
    contenedor.appendChild(plantilla.content.cloneNode(true));
  };

  boton.addEventListener("click", agregar);
  contenedor.addEventListener("click", (e) => {
    const quitar = e.target.closest("[data-quitar-fila]");
    if (quitar) quitar.closest(".fila-dinamica").remove();
  });

  if (contenedor.children.length === 0) agregar();
});

// Si el ingrediente elegido se mide en "unidad" (panes, botellas...), la cantidad
// de esa fila solo acepta números enteros: no se puede pedir 0.1 botellas.
function ajustarPaso(select) {
  const fila = select.closest(".fila-dinamica");
  const campo = fila && fila.querySelector('input[type="number"]');
  if (!campo) return;
  const enUnidades = select.selectedOptions[0]?.dataset.unidad === "unidad";
  campo.step = enUnidades ? "1" : "0.001";
  campo.min = enUnidades ? "1" : "0.001";
}
document.addEventListener("change", (e) => {
  if (e.target.matches('select[name="id_ingrediente"]')) ajustarPaso(e.target);
});
document.querySelectorAll('select[name="id_ingrediente"]').forEach(ajustarPaso);
