// Sélecteur de période des classements (année ou olympiade) : une seule période
// est visible à la fois. Sans JavaScript, la dernière période reste affichée.
const select = document.getElementById('f-periode');

if (select) {
  const sections = document.querySelectorAll('[data-periode]');

  const showSelected = () => {
    for (const section of sections) {
      section.hidden = section.dataset.periode !== select.value;
    }
  };

  select.addEventListener('change', showSelected);
  showSelected();
}
