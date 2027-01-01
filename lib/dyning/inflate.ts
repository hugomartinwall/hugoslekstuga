/**
 * Unpacks what scripts/dyning has packed: the sea, the island, its houses,
 * the light of its lamps.
 *
 * The browser does it by itself where it knows how: Chrome since 103, Firefox
 * since 113, Safari since 16.4. For the older ones there is the unpacker that
 * comes with three. The page waits while that one works, but what comes out
 * is the same, and nobody else has to fetch it.
 */
export async function inflateHere(b: Uint8Array): Promise<Uint8Array> {
  let own: DecompressionStream;
  try {
    own = new DecompressionStream("deflate-raw");
  } catch {
    // It has none, or one that does not know this kind.
    const { inflateSync } = await import("three/examples/jsm/libs/fflate.module.js");
    return inflateSync(b);
  }
  return new Uint8Array(await new Response(new Blob([b as BlobPart]).stream().pipeThrough(own)).arrayBuffer());
}
