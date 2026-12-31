/**
 * Leaving a game for the memory hall.
 *
 * The hall is another document (it has the new site's root layout), so a
 * game's route is not unmounted on the way there: the page goes, and no
 * clean-up of React's runs. A game counts on its `destroy()` to put the
 * last of its numbers away and to let go of the sound and the graphics
 * card, so the way out asks for it here, as the page goes.
 *
 * A browser may keep the page and bring it back as it was when the visitor
 * presses Back. A game that has been taken down is no use then: the page
 * is loaded again and the game starts at its beginning, as Back always
 * made it do.
 *
 * Only the game's own exits do this. A page left any other way (Back, a
 * bookmark) keeps its game, and a browser that kept the page gives it back
 * where it was.
 */
export function leaveGame(destroy: () => void): void {
  window.addEventListener("pagehide", destroy, { once: true });
  window.addEventListener("pageshow", loadAgainIfKept);
}

function loadAgainIfKept(e: PageTransitionEvent) {
  if (e.persisted) window.location.reload();
}
