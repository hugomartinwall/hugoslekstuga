"use client";

import { useEffect } from "react";

const AGAIN = "hugoslekstuga:again";

/** A script of this page got lost on the way, and it is not asked for again until
 *  the whole page is. So that is done, once. After that the page says so itself. */
export default function Missing() {
  useEffect(() => {
    try {
      if (Date.now() - Number(sessionStorage.getItem(AGAIN) ?? 0) < 20_000) return;
      sessionStorage.setItem(AGAIN, String(Date.now()));
    } catch {
      return; // nothing is remembered in this browser: it would go on for ever
    }
    window.location.reload();
  }, []);

  return (
    <main className="page">
      <section className="about">
        <div className="caption" data-caption="left">
          <p>
            Something got lost on the way here. <a href="">Try again</a>
          </p>
        </div>
      </section>
    </main>
  );
}
