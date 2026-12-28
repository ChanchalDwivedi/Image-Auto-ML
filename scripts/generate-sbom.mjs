import { readFile, writeFile } from "node:fs/promises";

const lock = JSON.parse(await readFile(new URL("../package-lock.json", import.meta.url), "utf8"));
const pyLock = await readFile(new URL("../apps/api/requirements.lock", import.meta.url), "utf8");
const components = [];

for (const [path, item] of Object.entries(lock.packages)) {
  if (!item.version || !path.includes("node_modules/")) continue;
  const name = path.slice(path.lastIndexOf("node_modules/") + "node_modules/".length);
  const component = {
    type: "library",
    name,
    version: item.version,
    purl: `pkg:npm/${name}@${item.version}`,
    "bom-ref": `npm:${name}@${item.version}`,
    ...(item.license ? { licenses: [{ license: { id: item.license } }] } : {}),
    ...(item.integrity ? { hashes: [{ alg: "SHA-512", content: item.integrity.slice("sha512-".length) }] } : {}),
    ...(item.resolved ? { externalReferences: [{ type: "distribution", url: item.resolved }] } : {}),
  };
  components.push(component);
}

for (const line of pyLock.split(/\r?\n/)) {
  const match = line.match(/^([A-Za-z0-9_.-]+)==([^\s;]+)$/);
  if (!match) continue;
  const [, name, version] = match;
  const normalized = name.toLowerCase().replace(/[-_.]+/g, "-");
  components.push({
    type: "library",
    name,
    version,
    purl: `pkg:pypi/${normalized}@${version}`,
    "bom-ref": `pypi:${normalized}@${version}`,
  });
}

const bom = {
  bomFormat: "CycloneDX",
  specVersion: "1.5",
  serialNumber: `urn:uuid:${crypto.randomUUID()}`,
  version: 1,
  metadata: {
    timestamp: new Date().toISOString(),
    component: { type: "application", name: "image-automl", version: "0.1.0" },
  },
  components,
};

await writeFile(new URL("../security-reports/dependency-sbom.cdx.json", import.meta.url), `${JSON.stringify(bom, null, 2)}\n`);
console.log(`Wrote CycloneDX SBOM with ${components.length} components.`);
