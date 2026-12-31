import { notFound } from "next/navigation";

/** The same for /games: see app/(archive)/tools/[[...lost]]/page.tsx. */
export const dynamic = "force-static";
export { metadata } from "@/app/(archive)/not-found";

export default function Lost() {
  notFound();
}
