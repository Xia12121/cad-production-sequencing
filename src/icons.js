const shapes = {
  chart:'<path d="M3 4v17h18M8 8v8m5-13v13m5-6v6" stroke-width="2"/>',
  play:'<path d="M6.5 4.6Q6 3.5 8 4.5l12 7q1 .5 0 1L8 20q-1.5 1-1.5-1z" fill="currentColor"/>',
  pause:'<path d="M8 5v14M16 5v14" stroke-width="4"/>',
  help:'<circle cx="12" cy="12" r="9.5"/><path d="M9.2 9a2.85 2.85 0 1 1 4.6 2.3c-1 .6-1.8 1-1.8 2.3M12 17h.01"/>',
  box:'<path d="m12 2 9 5v10l-9 5-9-5V7l9-5ZM3 7l9 5 9-5m-9 5v10M7.5 4.5l9 5"/>',
  down:'<path d="m6 9 6 6 6-6"/>',
  left:'<path d="m15 6-6 6 6 6"/>', right:'<path d="m9 6 6 6-6 6"/>',
  arrow:'<path d="M3 12h17m-6-6 6 6-6 6"/>',
  fall:'<path d="M5 5l14 14m0-12v12H7"/>',
  rise:'<path d="M5 19 19 5M7 5h12v12"/>',
  clock:'<circle cx="12" cy="12" r="9.5"/><path d="M12 6v6l4 2.4"/>',
  cost:'<circle cx="12" cy="12" r="9.5"/><path d="M15 8.2c-1.2-1.4-6-1.5-6 1.5 0 3 6 1.6 6 4.6 0 3-4.6 3-6 1.5M12 5.6v12.8"/>',
  similar:'<path d="M16 3H5a2 2 0 0 0-2 2v11M8 8h13v13H8zM12 14l2 2 4-4"/>',
  trend:'<path d="m2 6 7 7 4-4 9 9m0-7v7h-7"/>',
  sliders:'<path d="M4 7h3m4 0h9M4 17h9m4 0h3"/><circle cx="9" cy="7" r="2.4"/><circle cx="15" cy="17" r="2.4"/>',
  upload:'<path d="M12 16V3m-5 5 5-5 5 5M4 15v4q0 2 2 2h12q2 0 2-2v-4"/>',
  download:'<path d="M12 3v12M7 10l5 5 5-5M4 15v4q0 2 2 2h12q2 0 2-2v-4"/>',
  list:'<path d="M8 5h13M8 12h13M8 19h13M3 5h.1M3 12h.1M3 19h.1"/>',
  grid:'<rect x="3" y="3" width="7" height="7" rx="1.2"/><rect x="14" y="3" width="7" height="7" rx="1.2"/><rect x="3" y="14" width="7" height="7" rx="1.2"/><rect x="14" y="14" width="7" height="7" rx="1.2"/>',
  sort:'<path d="M3 5h10M3 10h7M3 15h4m10-9v14m-4-4 4 4 4-4"/>',
  shuffle:'<path d="M3 6h3c4 0 8 12 12 12h3m-3-3 3 3-3 3M3 18h3c1 0 2.3-1.1 3.7-3M14 9c1.7-2 2.5-3 4-3h3m-3-3 3 3-3 3"/>',
  expand:'<path d="M4 9V4h5m6 0h5v5M4 15v5h5m6 0h5v-5"/>',
  reset:'<path d="M4 4v6h6M4.5 9A8 8 0 1 1 4 15"/>',
  orbit:'<ellipse cx="12" cy="12" rx="10" ry="4.5" transform="rotate(-28 12 12)"/><path d="M9 17a8 8 0 1 0-4-7"/>',
  close:'<path d="M5 5l14 14M19 5 5 19"/>',
  file:'<path d="M5 2h9l5 5v15H5zM14 2v6h5M8 13h8m-8 4h6"/>',
  braces:'<path d="M9 3H7v7l-3 2 3 2v7h2M15 3h2v7l3 2-3 2v7h-2"/>',
  lock:'<rect x="5" y="10" width="14" height="11" rx="2"/><path d="M8 10V7a4 4 0 0 1 8 0v3"/>',
  folder:'<path d="M3 20V5h7l2 3h9v12z"/>',
  check:'<path d="m4 12 5 5L20 6"/>',
  layers:'<path d="m2 7 10-5 10 5-10 5zM2 12l10 5 10-5M2 17l10 5 10-5"/>'
};
function icon(name) {
  return '<svg class="ico '+name+'" viewBox="0 0 24 24" fill="none" aria-hidden="true" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'+shapes[name]+'</svg>';
}
for(const i of document.querySelectorAll('i[data-icon]')) i.outerHTML=icon(i.dataset.icon);
