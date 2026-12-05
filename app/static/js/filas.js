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
