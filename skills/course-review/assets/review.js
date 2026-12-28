// The viewer uses the same local, embedded images as the review.
(() => {
  'use strict';
  const toggle = document.getElementById('toggle-focus');
  toggle.addEventListener('click', () => {
    const hidden = document.body.classList.toggle('hide-focus');
    toggle.setAttribute('aria-pressed', String(hidden));
    toggle.textContent = hidden ? '恢复重点' : '隐藏重点';
  });

  const slides = Array.from(document.querySelectorAll('figure.evidence img'));
  const viewer = document.getElementById('slide-viewer');
  if (!slides.length || typeof viewer.showModal !== 'function') return;
  const controls = action => viewer.querySelector('[data-action="' + action + '"]');
  const tray = viewer.querySelector('.viewer-image');
  const expand = controls('zoom');
  let current = 0;
  function zoom(active) {
    tray.classList.toggle('zoomed', active);
    expand.textContent = active ? '适应窗口' : '放大';
    expand.setAttribute('aria-pressed', String(active));
    tray.scrollTop = tray.scrollLeft = 0;
  }
  function show(index) {
    current = (index + slides.length) % slides.length;
    const source = slides[current];
    const image = new Image();
    image.alt = source.alt;
    image.src = source.src;
    tray.replaceChildren(image);
    viewer.querySelector('span').textContent = (current + 1) + ' / ' + slides.length;
    viewer.querySelector('p').textContent = source.alt;
    if (!viewer.open) viewer.showModal();
    zoom(false);
  }
  const start = document.getElementById('show-slides');
  start.hidden = false;
  start.addEventListener('click', () => show(0));
  slides.forEach((image, index) => {
    image.tabIndex = 0;
    image.setAttribute('role', 'button');
    image.title = '放大原图';
    image.addEventListener('click', () => show(index));
    image.addEventListener('keydown', event => {
      if (event.key === 'Enter' || event.key === ' ') {
        event.preventDefault();
        show(index);
      }
    });
  });
  controls('prev').addEventListener('click', () => show(current - 1));
  controls('next').addEventListener('click', () => show(current + 1));
  expand.addEventListener('click', () => zoom(!tray.classList.contains('zoomed')));
  controls('close').addEventListener('click', () => viewer.close());
  viewer.addEventListener('close', () => tray.replaceChildren());
  viewer.addEventListener('keydown', event => {
    if (tray.classList.contains('zoomed')) return;
    if (event.key === 'ArrowLeft') show(current - 1);
    if (event.key === 'ArrowRight') show(current + 1);
  });
})();
