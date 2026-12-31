import { isGameSlug } from "@/lib/clusters";
import { renderToolOG } from "@/lib/og";
import { tools } from "@/lib/tools";

/** The same for the games: see app/(archive)/tools/[slug]/opengraph-image. */
export const dynamic = "force-static";
export const dynamicParams = false;

export function generateStaticParams() {
  return tools
    .filter(({ slug }) => isGameSlug(slug))
    .map(({ slug }) => ({ slug }));
}

export async function GET(
  _request: Request,
  { params }: { params: Promise<{ slug: string }> },
) {
  const { slug } = await params;
  return renderToolOG(slug);
}
