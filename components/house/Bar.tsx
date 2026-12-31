import Link from "next/link";
import SoundKey from "./SoundKey";

/** The top of every page of the house. `at` is the page it stands on. Where words go by under it, it gets a ground (house.css). */
export default function Bar({ at }: { at: "home" | "about" | "hall" | "lost" }) {
  return (
    <header className="bar" data-ground={at === "hall" ? "list" : at === "about" ? "words" : undefined}>
      {at === "home" ? null : (
        <Link className="home" href="/">
          Hugos Lekstuga
        </Link>
      )}
      <nav aria-label="Site">
        <Link href="/about" aria-current={at === "about" ? "page" : undefined}>
          <span>About</span>
        </Link>
        <Link href="/memory-hall" aria-current={at === "hall" ? "page" : undefined}>
          <span>Memory hall</span>
        </Link>
      </nav>
      <SoundKey />
    </header>
  );
}
