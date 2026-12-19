// The same STEP tessellator runs in a browser worker and in the Node command line.
(function (root) {
  const options = {
    linearUnit: 'millimeter', linearDeflectionType: 'bounding_box_ratio',
    linearDeflection: 0.001, angularDeflection: 0.22
  };
  function triangulate(occt, buffer) {
    const result = occt.ReadStepFile(new Uint8Array(buffer), options);
    if (!result.success || !result.meshes?.length) throw Error('No solid or surface could be read.');
    const count = result.meshes.reduce((n, m) => n + m.index.array.length, 0);
    if (count > 3e6) throw Error('More than one million triangles. Please simplify this part.');
    const out = new Float32Array(count * 3);
    let i = 0;
    for (const mesh of result.meshes) {
      const vertices = mesh.attributes.position.array;
      for (const v of mesh.index.array) {
        out[i++] = vertices[3 * v];
        out[i++] = vertices[3 * v + 1];
        out[i++] = vertices[3 * v + 2];
      }
    }
    return out;
  }
  // A table supplies the order and the manufacturing attributes. Geometry comes
  // from the matching CAD file when provided. Never silently drop jobs on join.
  function merge(rows, models) {
    if (!models.length) return rows;
    const lookup = new Map(models.map(p => [p.id, p]));
    if (lookup.size !== models.length) throw Error('Use unique model filenames, without extensions.');
    if (!rows) return models;
    if (lookup.size !== rows.length) throw Error('The table must include exactly one row per model.');
    return rows.map(p => {
      const model = lookup.get(p.id);
      if (!model) throw Error('No model filename matches the table ID “' + p.id + '”.');
      const merged = { ...p, dimensions: model.dimensions,
        volume: model.volume ?? p.volume, area: model.area ?? p.area };
      for (const key of ['positions', 'signature', 'source']) {
        if (model[key] !== undefined) merged[key] = model[key];
      }
      return merged;
    });
  }
  root.Cad = {triangulate, merge};
  if (typeof module !== 'undefined') module.exports = root.Cad;
})(globalThis);
