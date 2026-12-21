// CLEAN-08: the shared blank-screenshot rule used by both harnesses
// (frontend/dev/audit.mjs and frontend/dev/ha/e2e.mjs).
//
// A screenshot with no content must fail both harnesses. A fixed byte floor is
// unsafe (a blank 1920x1080 page is 12,998 B, above an 8 KB floor), so the rule
// is bytes per pixel with the limit 0.015, measured over the 488 cached images
// in frontend/node_modules/.cache/audit/. The blank shots are 2,379 B (360x740)
// and 12,998 B (1920x1080, the warm-up page); the sparsest real shot is 52,438 B
// and the sparsest real audit surface 18,373 B (768x900).
//
// The images are built at run time (SOI, one APP0 segment, a frame header that
// carries the dimensions, filler up to the wanted size, EOI), so the test holds
// no binary fixture and no real screenshots.
import { test, after } from "node:test";
import assert from "node:assert/strict";
import { mkdtempSync, writeFileSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

import { assertNotBlank, MIN_BYTES_PER_PIXEL } from "../dev/blank-check.ts";

const dir = mkdtempSync(join(tmpdir(), "blank-check-"));

/** Write a file into the per-run temp directory and return its path. */
function write(name: string, bytes: Buffer): string {
  const path = join(dir, name);
  writeFileSync(path, bytes);
  return path;
}

/** A minimal JPEG: SOI, an APP0 segment, a start-of-frame segment carrying the
 *  dimensions, zero filler up to `size` bytes, then EOI. `sof` picks the frame
 *  marker (0xC0 baseline, 0xC2 progressive). */
function buildJpeg(width: number, height: number, size: number, sof = 0xc0): Buffer {
  const app0 = Buffer.alloc(16);
  app0.writeUInt16BE(16, 0);
  app0.write("JFIF\0", 2, "latin1");
  app0[7] = 0x01;
  app0[8] = 0x01;
  app0.writeUInt16BE(1, 10);
  app0.writeUInt16BE(1, 12);

  const sofSeg = Buffer.alloc(11);
  sofSeg.writeUInt16BE(11, 0);
  sofSeg[2] = 0x08; // sample precision
  sofSeg.writeUInt16BE(height, 3);
  sofSeg.writeUInt16BE(width, 5);
  sofSeg[7] = 0x01; // one component
  sofSeg[8] = 0x01;
  sofSeg[9] = 0x11;
  sofSeg[10] = 0x00;

  const head = Buffer.concat([
    Buffer.from([0xff, 0xd8]), // SOI
    Buffer.from([0xff, 0xe0]),
    app0,
    Buffer.from([0xff, sof]),
    sofSeg,
  ]);
  const tail = Buffer.from([0xff, 0xd9]); // EOI
  const filler = size - head.length - tail.length;
  assert.ok(filler >= 0, `size ${size} is smaller than the JPEG header`);
  return Buffer.concat([head, Buffer.alloc(filler, 0x00), tail]);
}

/** The exact byte size the rule accepts for a width x height image: the limit
 *  rounded up. */
function limitBytes(width: number, height: number): number {
  return Math.ceil(width * height * MIN_BYTES_PER_PIXEL);
}

after(() => {
  rmSync(dir, { recursive: true, force: true });
});

test("the limit is 0.015 bytes per pixel", () => {
  assert.equal(MIN_BYTES_PER_PIXEL, 0.015);
});

test("a blank phone-sized JPEG (2379 B, 360x740) throws and names file, size and dimensions", () => {
  const path = write("blank-narrow.jpg", buildJpeg(360, 740, 2379));
  assert.throws(
    () => assertNotBlank(path),
    (err: unknown) => {
      assert.ok(err instanceof Error);
      assert.match(err.message, /blank-narrow\.jpg/);
      assert.match(err.message, /2379 bytes/);
      assert.match(err.message, /360x740/);
      return true;
    },
  );
});

test("a blank 1920x1080 JPEG of 12998 B throws (a fixed 8 KB floor would have passed it)", () => {
  const path = write("blank-wide.jpg", buildJpeg(1920, 1080, 12998));
  assert.throws(() => assertNotBlank(path), /12998 bytes[\s\S]*1920x1080/);
});

test("a 768x900 JPEG of 18373 B passes, baseline and progressive", () => {
  assert.doesNotThrow(() => assertNotBlank(write("real-baseline.jpg", buildJpeg(768, 900, 18373, 0xc0))));
  assert.doesNotThrow(() => assertNotBlank(write("real-progressive.jpg", buildJpeg(768, 900, 18373, 0xc2))));
});

test("a file of exactly the limit passes; one byte less throws", () => {
  const limit = limitBytes(768, 900);
  assert.doesNotThrow(() => assertNotBlank(write("exact.jpg", buildJpeg(768, 900, limit))));
  assert.throws(() => assertNotBlank(write("one-less.jpg", buildJpeg(768, 900, limit - 1))), /10367 bytes/);
});

test("a missing file throws", () => {
  assert.throws(() => assertNotBlank(join(dir, "does-not-exist.jpg")), /does-not-exist\.jpg/);
});

test("a file that is not a JPEG throws", () => {
  const png = Buffer.concat([
    Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]),
    Buffer.alloc(4096, 0x00),
  ]);
  assert.throws(
    () => assertNotBlank(write("not-a-jpeg.jpg", png)),
    /not-a-jpeg\.jpg/,
  );
});
