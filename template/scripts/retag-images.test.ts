import { describe, expect, it } from "vitest";
import { retagCommands, retagImages } from "./retag-images.mjs";

const IMAGE = "ghcr.io/acme/shop";
const API = `sha256:${"1".repeat(64)}`;
const WEB = `sha256:${"2".repeat(64)}`;
const DIGESTS = { api: API, web: WEB };

/** A docker that answers imagetools inspect with the digest in `tagged` and logs each call. */
function dockerWith(tagged: Record<string, string>) {
  const calls: string[][] = [];
  const docker = (args: string[]) => {
    calls.push(args);
    if (args[2] !== "inspect") return Promise.resolve({ code: 0, stdout: "", stderr: "" });
    const target = (args[3] ?? "").split("/").at(-1)?.split(":")[0] ?? "";
    const manifest = {
      mediaType: "application/vnd.oci.image.index.v1+json",
      digest: tagged[target],
    };
    return Promise.resolve({ code: 0, stdout: `${JSON.stringify(manifest)}\n`, stderr: "" });
  };
  return { docker, calls };
}

describe("retag", () => {
  it("retag uses the digest and never a tag", () => {
    expect(retagCommands(DIGESTS, IMAGE, "1.2.0")).toEqual([
      ["buildx", "imagetools", "create", "--tag", `${IMAGE}/api:v1.2.0`, `${IMAGE}/api@${API}`],
      ["buildx", "imagetools", "create", "--tag", `${IMAGE}/web:v1.2.0`, `${IMAGE}/web@${WEB}`],
    ]);
  });

  it("checks every new tag against its digest", async () => {
    const { docker, calls } = dockerWith(DIGESTS);
    expect(await retagImages(DIGESTS, { image: IMAGE, version: "1.2.0" }, { docker })).toEqual([]);
    expect(calls.slice(2)).toEqual([
      ["buildx", "imagetools", "inspect", `${IMAGE}/api:v1.2.0`, "--format", "{{json .Manifest}}"],
      ["buildx", "imagetools", "inspect", `${IMAGE}/web:v1.2.0`, "--format", "{{json .Manifest}}"],
    ]);
  });

  it("retag fails when the new tag has another digest", async () => {
    const other = `sha256:${"3".repeat(64)}`;
    const { docker } = dockerWith({ api: API, web: other });
    const failures = await retagImages(DIGESTS, { image: IMAGE, version: "1.2.0" }, { docker });
    expect(failures).toEqual([`${IMAGE}/web:v1.2.0 has digest ${other}, not ${WEB}`]);
  });

  it("a failed imagetools create stops the retag", async () => {
    const docker = () => Promise.resolve({ code: 1, stdout: "", stderr: "denied" });
    await expect(
      retagImages(DIGESTS, { image: IMAGE, version: "1.2.0" }, { docker }),
    ).rejects.toThrow("denied");
  });
});
