// Render JSDoc comments to Markdown: one page per source file plus an index.
// Usage: NODE_TOOLS=<npm folder> node jsdoc.cjs <output folder> <JSON file listing the sources>
const fs = require('node:fs');
const path = require('node:path');
const { createRequire } = require('node:module');

// The npm packages are installed in NODE_TOOLS, not next to this script.
const jsdoc2md = createRequire(path.join(process.env.NODE_TOOLS, 'package.json'))('jsdoc-to-markdown');

async function main() {
  const out = process.argv[2];
  const files = JSON.parse(fs.readFileSync(process.argv[3], 'utf8'));
  const configure = path.join(out, '..', 'jsdoc.json');
  fs.writeFileSync(configure, JSON.stringify({ source: { includePattern: '.+\\.(js|mjs|cjs|jsx)$' } }));

  const data = await jsdoc2md.getTemplateData({ files, configure, 'no-cache': true });
  const root = fs.realpathSync(process.cwd());
  const bySource = new Map();
  for (const item of data) {
    if (!item.meta) continue;
    const source = path.relative(root, path.join(item.meta.path, item.meta.filename)).split(path.sep).join('/');
    if (!bySource.has(source)) bySource.set(source, []);
    bySource.get(source).push(item);
  }

  const index = ['# JavaScript documentation', ''];
  for (const source of [...bySource.keys()].sort()) {
    const page = `${source}.md`;
    const body = await jsdoc2md.render({ data: bySource.get(source), 'no-cache': true });
    if (!body.trim()) continue;
    fs.mkdirSync(path.dirname(path.join(out, page)), { recursive: true });
    fs.writeFileSync(path.join(out, page), `# ${source}\n\n${body.trim()}\n`);
    index.push(`- [${source}](${encodeURI(page)})`);
  }
  fs.writeFileSync(path.join(out, 'index.md'), index.join('\n') + '\n');
}

main().catch((error) => {
  console.error(error);
  process.exit(1);
});
