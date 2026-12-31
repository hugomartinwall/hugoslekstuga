/**
 * What the page arrives under: white water, drawing back.
 *
 * The site's front page flies its visitor through a tube into this game, and
 * the last thing it shows is foam; so foam is the first thing here. It is in
 * the page as the server sends it and moves by stylesheet alone, on layers of
 * its own, so it runs smoothly while the game behind it is being woken.
 * Somebody who comes straight here gets it too: a wave went over the lens.
 */
import { LACE } from "./wash-shape";

export function Wash() {
  return (
    <div className="dy-wash" aria-hidden="true">
      <svg width="0" height="0" style={{ position: "absolute" }}>
        <symbol id="dy-lace" viewBox={`0 0 ${LACE.w} ${LACE.h}`} preserveAspectRatio="xMidYMax slice">
          <path d={LACE.d} fillRule="evenodd" />
        </symbol>
      </svg>
      {["film", "late", "near"].map((sheet) => (
        <div key={sheet} className="dy-wash-sheet" data-sheet={sheet}>
          <svg>
            <use href="#dy-lace" />
          </svg>
        </div>
      ))}
    </div>
  );
}
