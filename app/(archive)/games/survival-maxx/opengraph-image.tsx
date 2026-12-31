// Picture df9f3ea0: the fingerprint of what lib/og.tsx draws for this page. The image's address is a hash of this file alone, so a new picture needs its new fingerprint here (test/site says which) to get a new address.
import { renderToolOG, OG_SIZE } from "@/lib/og";

export const runtime = "nodejs";
// Next prerenders an image file by itself when it knows its address for one, and in a route group it only knows those that end in six characters. It gives this one five, so it has to be told.
export const dynamic = "force-static";
export const size = OG_SIZE;
export const contentType = "image/png";
export const alt = "Survival Maxx — Hugos Lekstuga";

export default function Image() {
  return renderToolOG("survival-maxx");
}
