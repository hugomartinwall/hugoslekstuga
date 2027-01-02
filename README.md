# hugoslekstuga

A little house on the web that keeps growing, made for fun.

Live at https://hugoslekstuga.com

It is a miniature playhouse in the tall grass of a summer garden, cut open like a
doll's house. Every new thing gets a room of its own: walk up to it, and in. The first is
**Surferdude**, a game about a wave in the sitting room. Everything from before the
house was built is down in the cellar, in the **memory hall**: nine small tools
and five games, all of them still working.

No accounts, no tracking, no server. It all runs in your browser.

## Run locally

```sh
npm install
npm run dev          # http://localhost:3000
npm run test
```

## How it is made

- Next.js 16, React 19, TypeScript, three.js.
- The house and the garden are modelled in Blender by scripts, and their light is
  baked with Cycles: see [scripts/house/README.md](scripts/house/README.md), which
  also says how a new room is added.
- The wave, the meadow in the breeze, the soap bubbles, the glass and the sound are
  made in the browser: `lib/house/engine/`.
- The house is `app/(house)`, and what is in it is listed in `lib/house/rooms.ts`.
- The archive is `app/(archive)`, kept as it was. Its tools and games are listed in
  `lib/tools.ts`.

[AGENTS.md](AGENTS.md) is the longer orientation, for whoever is about to change
something. [DEPLOY.md](DEPLOY.md) is how it gets online.

## Contributing

This is a personal project, and it is for fun.
