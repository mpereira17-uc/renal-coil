// Validación en el navegador (la validación definitiva la hace el servidor).
(() => {
  const MENSAJES = {
    valueMissing: 'Este campo es obligatorio.',
    tooShort: (el) => `Escribe al menos ${el.minLength} caracteres.`,
    tooLong: (el) => `Máximo ${el.maxLength} caracteres.`,
    patternMismatch: () => 'Usa solo minúsculas y guion bajo (ej.: orina_oscura).',
  };

  function mensaje(el) {
    for (const k of Object.keys(MENSAJES)) {
      if (el.validity[k]) return typeof MENSAJES[k] === 'function' ? MENSAJES[k](el) : MENSAJES[k];
    }
    if (el.type === 'file' && el.files[0]) {
      const f = el.files[0];
      if (!['image/png', 'image/jpeg', 'image/webp'].includes(f.type)) return 'La imagen debe ser PNG, JPG o WEBP.';
      if (f.size > Number(el.dataset.max || Infinity)) return 'La imagen pesa más de 2 MB.';
    }
    return '';
  }

  function marcar(el) {
    const msg = mensaje(el);
    let p = el.parentElement.querySelector(`.error-campo[data-para="${el.name}"]`);
    if (msg) {
      if (!p) {
        p = document.createElement('p');
        p.className = 'error-campo';
        p.dataset.para = el.name;
        p.id = `js-err-${el.name}`;
        el.insertAdjacentElement('afterend', p);
      }
      p.textContent = msg;
      el.setAttribute('aria-invalid', 'true');
      el.setAttribute('aria-describedby', p.id);
    } else {
      p?.remove();
      el.removeAttribute('aria-invalid');
    }
    return !msg;
  }

  document.querySelectorAll('form[data-validar]').forEach((form) => {
    const campos = [...form.querySelectorAll('input:not([type=hidden]):not([type=checkbox]), textarea, select')];
    campos.forEach((el) => el.addEventListener('blur', () => marcar(el)));
    campos.filter((el) => el.type === 'file').forEach((el) => el.addEventListener('change', () => marcar(el)));
    form.addEventListener('submit', (e) => {
      const malos = campos.filter((el) => !marcar(el));
      if (malos.length) { e.preventDefault(); malos[0].focus(); }
    });
  });

  // Sugerir el identificador a partir del texto de la señal
  const id = document.querySelector('[data-slug-de]');
  const texto = id && document.getElementById(id.dataset.slugDe);
  texto?.addEventListener('input', () => {
    if (id.dataset.tocado) return;
    id.value = texto.value.toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g, '')
      .replace(/[^a-z]+/g, '_').replace(/^_+|_+$/g, '').slice(0, 40);
  });
  id?.addEventListener('input', () => { id.dataset.tocado = '1'; });

  // Contador de caracteres
  document.querySelectorAll('[data-contador]').forEach((el) => {
    const c = document.createElement('p');
    c.className = 'contador';
    el.insertAdjacentElement('afterend', c);
    const pintar = () => { c.textContent = `${el.value.length}/${el.maxLength}`; };
    el.addEventListener('input', pintar); pintar();
  });

  // Confirmar antes de eliminar
  document.querySelectorAll('form[data-confirmar]').forEach((f) => {
    f.addEventListener('submit', (e) => { if (!window.confirm(f.dataset.confirmar)) e.preventDefault(); });
  });

  // Menú en celular
  const btn = document.querySelector('[data-menu]');
  btn?.addEventListener('click', () => {
    const menu = document.getElementById('menu');
    const abierto = menu.classList.toggle('abierto');
    btn.setAttribute('aria-expanded', String(abierto));
  });
})();
