// CLEAN-08: the blank-screenshot rule shared by the visual audit
// (frontend/dev/audit.mjs) and the HA e2e harness (frontend/dev/ha/e2e.mjs).
// Node built-ins only; no dependency.
//
// A blank page is small for its pixel count, so a fixed byte floor is unsafe (a
// blank 1920x1080 page is 12,998 B, larger than an 8 KB floor). The rule is
// bytes per pixel. Measured over the 488 cached images in
// frontend/node_modules/.cache/audit/ (2026-12-19):
//
//   blank warm-up page       12,998 B / 1920x1080 = 0.0063 B/px
//   the two blank card shots  2,379 B /  360x740  = 0.0089 B/px
//   sparsest real shot       52,438 B / 1920x1080 = 0.0253 B/px
//   sparsest real surface    18,373 B /  768x900  = 0.0266 B/px
//
// The limit 0.015 sits above every blank and well below every real shot. A
// screenshot that is blank, missing or left over from an earlier run must never
// count as evidence, so assertNotBlank throws for all three; a harness then
// treats the throw as one failure instead of accepting the image.
import { readFileSync } from "node:fs";

export const MIN_BYTES_PER_PIXEL = 0.015;

interface Frame {
  width: number;
  height: number;
}

/** Start-of-frame markers that carry the dimensions: C0..CF except the three
 *  that are not frame headers (C4 DHT, C8 JPG, CC DAC). Baseline is C0,
 *  progressive is C2; all 488 cached images are baseline. */
function isStartOfFrame(marker: number): boolean {
  return marker >= 0xc0 && marker <= 0xcf && marker !== 0xc4 && marker !== 0xc8 && marker !== 0xcc;
}

/** width/height from the first JPEG start-of-frame segment, or null when the
 *  bytes are not a JPEG with a frame header. */
function readFrame(buf: Buffer): Frame | null {
  if (buf.length < 4 || buf[0] !== 0xff || buf[1] !== 0xd8) {
    return null;
  }
  let pos = 2;
  while (pos + 3 < buf.length) {
    if (buf[pos] !== 0xff) {
      // Padding between segments: step one byte and keep looking.
      pos += 1;
      continue;
    }
    const marker = buf[pos + 1];
    if (marker === 0xff) {
      // A fill byte before the marker proper.
      pos += 1;
      continue;
    }
    if (
      marker === 0xd8 ||
      marker === 0xd9 ||
      marker === 0x01 ||
      (marker >= 0xd0 && marker <= 0xd7)
    ) {
      // Standalone markers carry no length.
      pos += 2;
      continue;
    }
    if (marker === 0xda) {
      // Start of scan: a frame header would have appeared before this point.
      break;
    }
    const length = buf.readUInt16BE(pos + 2);
    if (length < 2) {
      return null;
    }
    if (isStartOfFrame(marker)) {
      if (pos + 8 >= buf.length) {
        return null;
      }
      return { height: buf.readUInt16BE(pos + 5), width: buf.readUInt16BE(pos + 7) };
    }
    pos += 2 + length;
  }
  return null;
}

/** Throw when the screenshot at `path` is missing, is not a JPEG, or has fewer
 *  than MIN_BYTES_PER_PIXEL bytes for its pixel count. The message names the
 *  file, its size and its dimensions. */
export function assertNotBlank(path: string): void {
  let buf: Buffer;
  try {
    buf = readFileSync(path);
  } catch (err) {
    throw new Error(`blank check: cannot read ${path}: ${(err as Error).message}`);
  }
  const frame = readFrame(buf);
  if (frame === null) {
    throw new Error(`blank check: ${path} (${buf.length} bytes) is not a JPEG with a frame header`);
  }
  const limit = Math.ceil(frame.width * frame.height * MIN_BYTES_PER_PIXEL);
  if (buf.length < limit) {
    throw new Error(
      `blank check: ${path} is ${buf.length} bytes for ${frame.width}x${frame.height} px, ` +
        `below the ${limit}-byte blank limit (${MIN_BYTES_PER_PIXEL} bytes/px)`,
    );
  }
}
