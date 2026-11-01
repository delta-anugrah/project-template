// managed by project-template: change it upstream
import { mkdirSync, mkdtempSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { beforeEach, describe, expect, it } from "vitest";
import { mapStack } from "./map-stack";

const BASE64 = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
const SOURCE = "turbopack:///[project]/apps/web/src/app/page.tsx";

function vlq(value: number): string {
  let rest = value < 0 ? (-value << 1) | 1 : value << 1;
  let out = "";
  do {
    let digit = rest & 31;
    rest >>>= 5;
    if (rest > 0) digit |= 32;
    out += BASE64.charAt(digit);
  } while (rest > 0);
  return out;
}

/** A map with one segment: generated column 99 on line 1 points at line 42, column 7 of the source. */
function mapJson(source: string): string {
  const mappings = [99, 0, 41, 6].map(vlq).join("");
  return JSON.stringify({
    version: 3,
    sources: [source],
    sourcesContent: ["x"],
    names: [],
    mappings,
  });
}

function writeMap(mapsDir: string, name: string, source = SOURCE): void {
  mkdirSync(join(mapsDir, "chunks"), { recursive: true });
  writeFileSync(join(mapsDir, "chunks", `${name}.js.map`), mapJson(source));
}

const frame = (path: string, line = 1, column = 100) =>
  `    at run (http://localhost:3001/_next/static/${path}:${line}:${column})`;

let mapsDir = "";
beforeEach(() => {
  const base = mkdtempSync(join(tmpdir(), "maps-"));
  mapsDir = join(base, "maps");
  mkdirSync(mapsDir);
});

describe("mapStack", () => {
  it("maps a minified frame to source file and line", async () => {
    writeMap(mapsDir, "abc");
    const stack = ["TypeError: boom", frame("chunks/abc.js")].join("\n");
    const mapped = await mapStack(stack, mapsDir);
    expect(mapped.at).toBe("apps/web/src/app/page.tsx:42");
    expect(mapped.stack).toBe("TypeError: boom\n    at run (apps/web/src/app/page.tsx:42:7)");
  });

  it("uses the first frame that is not in node_modules for at", async () => {
    writeMap(mapsDir, "lib", "turbopack:///[project]/node_modules/.pnpm/react/index.js");
    writeMap(mapsDir, "abc");
    const stack = ["Error: x", frame("chunks/lib.js"), frame("chunks/abc.js")].join("\n");
    expect((await mapStack(stack, mapsDir)).at).toBe("apps/web/src/app/page.tsx:42");
  });

  it("missing map keeps the raw stack", async () => {
    const stack = [
      "Error: x",
      frame("chunks/none.js"),
      "    at other (https://cdn.test/a.js:3:4)",
    ].join("\n");
    expect(await mapStack(stack, mapsDir)).toEqual({ stack });
  });

  it("keeps the raw frame when no mapping covers the position", async () => {
    writeMap(mapsDir, "abc");
    const stack = ["Error: x", frame("chunks/abc.js", 1, 1)].join("\n");
    expect(await mapStack(stack, mapsDir)).toEqual({ stack });
  });

  it("ignores a path that climbs out of the maps directory", async () => {
    writeFileSync(join(mapsDir, "..", "outside.js.map"), mapJson(SOURCE));
    const stack = ["Error: x", frame("../outside.js"), frame("%2e%2e/outside.js")].join("\n");
    expect(await mapStack(stack, mapsDir)).toEqual({ stack });
  });

  it("keeps the raw stack when the map file is not valid", async () => {
    mkdirSync(join(mapsDir, "chunks"), { recursive: true });
    writeFileSync(join(mapsDir, "chunks", "bad.js.map"), "not json");
    const stack = ["Error: x", frame("chunks/bad.js")].join("\n");
    expect(await mapStack(stack, mapsDir)).toEqual({ stack });
  });
});
