// Sélecteur de période des classements (année ou olympiade) : une seule période
// est visible à la fois. Sans JavaScript, la dernière période reste affichée.
const select = document.getElementById('f-periode');

if (select) {
  const sections = document.querySelectorAll('[data-periode]');
  const previous = document.getElementById('f-precedent');
  const next = document.getElementById('f-suivant');

  const showSelected = () => {
    for (const section of sections) {
      section.hidden = section.dataset.periode !== select.value;
    }
    // Les flèches sont désactivées aux extrémités de la liste.
    if (previous) previous.disabled = select.selectedIndex <= 0;
    if (next) next.disabled = select.selectedIndex >= select.options.length - 1;
  };

  const step = (delta) => {
    const index = select.selectedIndex + delta;
    if (index < 0 || index >= select.options.length) return;
    select.selectedIndex = index;
    showSelected();
  };

  select.addEventListener('change', showSelected);
  if (previous) previous.addEventListener('click', () => step(-1));
  if (next) next.addEventListener('click', () => step(1));
  showSelected();
}
