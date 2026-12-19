// Resolve only entries supplied by the caller. No path from a manifest is opened.
(function (root) {
  'use strict';
  const modelExt = /\.(?:step|stp|stl)$/i;
  const attempt = /^attempt_\d+$/i;
  const natural = new Intl.Collator('en', { numeric: true, sensitivity: 'base' });
  const compare = (a, b) => natural.compare(a, b) || (a < b ? -1 : a > b ? 1 : 0);

  async function readReport(entry, name) {
    try {
      const report = JSON.parse((await entry.text()).replace(/^\uFEFF/, ''));
      if (report && typeof report === 'object' && !Array.isArray(report)) return report;
    } catch { /* Do not include raw file contents in diagnostics. */ }
    throw Error('Cannot read a valid ' + name + '.');
  }

  async function resolveTask(group, warnings) {
    const { id, files, result, check } = group;
    if (group.duplicate) throw Error('Duplicate task reports.');
    const record = result && await readReport(result, 'result.json');
    if (record?.task_id != null && String(record.task_id) !== id) {
      throw Error('Task ID does not match its folder.');
    }
    if (record?.version_tampered === true || record?.version_tampered?.length) {
      throw Error('EvolveCAD flagged a modified agent version.');
    }
    // VersionRunner scores the final check, even if the agent exhausted its budget.
    if (check) {
      const report = await readReport(check, 'check.json');
      if (report.strict_success !== true) throw Error('Final check did not pass.');
    } else if (record && (record.success === false || (record.status && record.status !== 'ok'))) {
      throw Error('No successful final check for this run status.');
    }
    if (!record) {
      if (files.length !== 1) throw Error('Missing result.json and no unique model to select.');
      warnings.push('Included ' + id + ' using the only model available. Missing result.json.');
      return files[0];
    }

    // A run may have moved from a different machine. Retain only the local
    // attempt and filename, scoped to this task, never the original prefix.
    const ref = record.final?.step_file;
    if (typeof ref !== 'string' || !modelExt.test(ref)) throw Error('No final model was recorded.');
    const parts = ref.replace(/\\/g, '/').split('/');
    const tasks = parts.lastIndexOf('tasks');
    if (parts.includes('..') || (tasks >= 0 && parts[tasks + 1] !== id)) {
      throw Error('Invalid final model reference.');
    }
    const name = parts.pop(), dir = parts.pop();
    const suffix = attempt.test(dir) ? dir + '/' + name : name;
    const matches = files.filter(file => file.path === group.dir + '/' + suffix);
    if (!matches.length && parts.length === 0 && !dir) {
      // A basename-only reference is usable if exactly one attempt produced it.
      matches.push(...files.filter(file => file.path.endsWith('/' + name)));
    }
    if (matches.length !== 1) throw Error('Recorded final model is missing or ambiguous.');
    return matches[0];
  }

  async function select(entries) {
    const warnings = [], groups = new Map(), roots = new Set(), standalone = [];
    for (const entry of entries) {
      const path = entry.path.replace(/^\.\//, '');
      const parts = path.split('/');
      if (parts.some(s => !s || s === '..' || s === '.' || /[\\\x00]/.test(s)) || /^[a-z]:/i.test(path)) {
        throw Error('Select files using relative paths inside one folder.');
      }
      if (parts.some(s => s.startsWith('.'))) continue;
      const name = parts.pop(), cad = modelExt.test(name);
      if (cad) standalone.push({id: name.replace(modelExt, ''), path, entry});
      else if (name !== 'result.json' && name !== 'check.json') continue;
      const isAttempt = cad && attempt.test(parts[parts.length - 1]);
      if (isAttempt) parts.pop();
      if (!parts.length) continue;
      const dir = parts.join('/'), id = parts.pop(), parent = parts.join('/');
      // Browsers include the selected folder in paths. A CLI can instead pass
      // paths relative to tasks/ directly, in which case parent is empty.
      if (isAttempt || parts[parts.length - 1] === 'tasks') roots.add(parent);
      if (!groups.has(dir)) groups.set(dir, {id, dir, parent, files: []});
      const group = groups.get(dir);
      if (cad) group.files.push({id, path, entry});
      else {
        const key = name === 'result.json' ? 'result' : 'check';
        if (group[key]) group.duplicate = true;
        group[key] = entry;
      }
    }

    // A CLI may receive tasks/ with failed tasks only and no attempt files.
    // Still expose diagnostics instead of treating an empty batch as standalone.
    for (const group of groups.values()) {
      if (!group.parent && group.result && (!standalone.length || (group.check && group.files.length))) roots.add('');
    }
    const models = [], seen = new Set();
    if (!roots.size) {
      if (standalone.some(file => file.path.includes('/'))) {
        standalone.sort((a, b) => compare(a.path, b.path));
      }
      for (const file of standalone) {
        if (seen.has(file.id)) throw Error('Use unique model filenames, without extensions.');
        seen.add(file.id);
      }
      return { models: standalone, warnings, evolve: false };
    }
    const tasks = [...groups.values()].filter(group => roots.has(group.parent));
    tasks.sort((a, b) => compare(a.dir, b.dir));
    for (const group of tasks) {
      if (seen.has(group.id)) throw Error('Repeated task IDs. Select just one EvolveCAD stage or tasks folder.');
      seen.add(group.id);
      try { models.push(await resolveTask(group, warnings)); }
      catch (error) { warnings.push('Skipped ' + group.id + '. ' + error.message); }
    }
    return { models, warnings, evolve: true };
  }

  root.BatchFiles = {select};
  if (typeof module !== 'undefined' && module.exports) module.exports = root.BatchFiles;
})(globalThis);
