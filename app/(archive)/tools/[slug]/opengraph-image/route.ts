import { isGameSlug } from "@/lib/clusters";
import { renderToolOG } from "@/lib/og";
import { tools } from "@/lib/tools";

/**
 * A tool's share image at the address it had before the archive.
 *
 * Next adds a suffix to an image file's address when the file is inside a
 * route group ("…/advice/opengraph-image-1haf8i"), so moving the tools
 * into app/(archive) moved their pictures. Links shared before then still
 * ask for ".../advice/opengraph-image", and get the same picture here.
 */
export const dynamic = "force-static";
export const dynamicParams = false;

export function generateStaticParams() {
  return tools
    .filter(({ slug }) => !isGameSlug(slug))
    .map(({ slug }) => ({ slug }));
}

export async function GET(
  _request: Request,
  { params }: { params: Promise<{ slug: string }> },
) {
  const { slug } = await params;
  return renderToolOG(slug);
}
