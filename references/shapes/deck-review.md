# Deck Review Shape Reference

Load before authoring a `deck-review` artifact or changing `examples/deck-review.html`. The compact stub in `SKILL.md` is enough to pick the shape; this file holds the build detail. The review workflow carries the shape: status context, slide preview, per-slide notes and send-back export.

## Pick this shape

Use `deck-review` when the user needs a browser page for reviewing a slide deck or presentation package:

- A Keynote/PPT/PDF deck plus speaker notes, presenter script, or revision memo.
- A reviewer needs to leave comments slide by slide.
- A deck owner needs structured feedback sent back without a collaboration platform.
- The payload may be sensitive enough to encrypt inside the HTML file.

If the source is only a prose memo about a deck, use `document` or `editorial`. If the task is to create the actual slide deck, use the presentation tooling instead of this shape.

## Layout

Use a Hybrid register:

- Status view: Reading register, serif headline and paragraphs, bounded measure.
- Slides view: Instrument frame around a large slide preview, nav, talk track, and notes textarea.
- Send-back view: Instrument controls around a readable export textarea.

Required topbar:

- Deck/project title.
- Three view controls: Status, Slides, Send it back.
- Notes-count badge (`no notes yet`, `1 slide noted`, `n slides noted`).
- View counter on the right (`Status`, `Slide 3 / 15`, `Send it back`).

Tabs are real buttons when they switch views inside one file. Carry state with `aria-pressed` or `aria-current`; do not use ARIA tab roles unless the whole tab keyboard contract is implemented.

## Required data

Normalize the deck into this shape before rendering:

```js
const DATA = {
  deck: {
    id: "review-7f43",
    version: "Draft v4",
    title: "Client deck review",
    subtitle: "Draft v4 · 15 slides",
    recipient: "Lee",
    ownerEmail: "todd@example.com"
  },
  statusHtml: "<p>What changed and what needs review.</p>",
  slides: [
    {
      id: "cover-28c1",
      title: "Cover — A national services agreement",
      time: "19s",
      kicker: "Proposal",
      headline: "A national services agreement",
      body: "Decision requested this week.",
      accent: "#8a3a1a",
      lines: ["What the presenter says here."]
    }
  ]
};
```

Mint an opaque deck ID once per independent review and unique slide IDs once per slide. Keep them across edits, moves and renames. Never derive them from title, filename or position. Missing or duplicate IDs block review. Set the example's session key (SKEY) per deck too.

The synthetic example builds SVG from kicker, headline, body (escaped plain text) and accent (`#rrggbb` 6-hex; any other value falls back to `#8a3a1a`). For a real deck, replace that preview renderer with an image using a local embedded PNG data URL and descriptive alt text. Keep lines as an array of strings (normalize script objects to their say text before building). `statusHtml` passes through an allow-list sanitizer (`p`, `strong`, `em`, `ul`, `ol`, `li`, `br`, `b`, `i`, `h3`, `code`, `div.callout`, and `a[href^="http(s)://"]`); `script`/`style`/`template` subtrees are dropped and other tags flatten to text. Only insert trusted, escaped content into HTML and SVG. For private artifacts, make an explicit sensitivity call before deciding whether slide data can sit unencrypted in the file.

## Optional encrypted payload

Use WebCrypto for private/sensitive deck payloads:

- Encrypt the payload JSON with AES-GCM 256.
- Derive the key with PBKDF2 + SHA-256. Use a high iteration count (current examples use 200,000).
- Embed only `{ salt, iv, ct, iters }` in the HTML.
- Keep the passphrase in `sessionStorage` at most; never `localStorage`.
- Only the embedded payload is encrypted. The passphrase in tab session storage, notes in local storage, the preview, clipboard and email are not protected by that encryption. Other scripts on the same origin can read browser storage.
- Decrypt in the browser. The passphrase must not be sent to a server.
- Show a clear locked state, an explicit passphrase form, and an error that does not reveal which part failed.

Encryption does not make the payload safe to publish. If the deck cannot be shared safely with everyone who has the passphrase, do not ship it as a standalone HTML file. Keep real encrypted client payloads out of public repositories; examples must be synthetic.

## Note recovery

On unlock read `render-as-html.deck-review.notes.v2.<deck-id>` once, keyed by slide ID. Edits and clear operate on the active session first. A successful write saves the snapshot in this browser profile and origin only; local file storage may vary. Clearing affects current slides only. With blocked storage or a failed write, copy before closing or reloading: changes may disappear and earlier notes may return. A later successful edit writes the whole snapshot.

Never overwrite a malformed record. The Status view exposes raw recovery text, including the old title-keyed record when present. Legacy n1, n2, etc. describe the original order, not the current identity. Never attach, send or erase those notes automatically. Verify the deck and original order with the reviewer before manual transfer; stop and ask for a mapping when uncertain.

## Required views

### Status

The Status view explains what changed, what the reviewer should focus on, and any known constraints. Write it as prose, not as a dashboard, and avoid artifact-counting hero stats. A small callout works for "what this took", "since last review" or "known issue".

### Slides

Required components:

- Large slide image/SVG preview with useful `alt`.
- Previous/next controls with stable dimensions.
- Dots or list navigation; note-bearing slides get a non-color-only marker.
- Slide title, number, and optional spoken duration.
- Presenter script/talk track under the slide.
- Per-slide reviewer textarea with save status and a session-only warning when necessary.
- Keyboard navigation with left/right arrows except while typing.

The slide, talk track, and textarea must stay synchronized. When a reviewer navigates, update the title, preview, script, notes value, note markers, and counter in one state transition.

### Send it back

Required components:

- Export textarea containing a structured, human-readable notes package.
- Email/mailto action when an owner email exists.
- Copy action with clipboard guard and visible fallback.
- Clear-notes action with confirmation.
- Warning when a generated mailto URL is likely too long for common mail clients.

Export format:

```text
<Deck title>
<Deck subtitle>
Notes on <n> of <total> slides

Slide 03 — <title>
<reviewer note>
```

The export is not copy-as-markdown. It is the browser-collected review state. If the artifact is also meant to round-trip back into the HTML source, add a separate copy-as-prompt control that wraps state with `BEGIN ARTIFACT STATE DATA` / `END ARTIFACT STATE DATA`.

## Visual rules

- The deck/project name is visible in the first viewport.
- The slide preview should be inspectable; do not blur, crop, or shrink it into a decorative card.
- Use restrained buttons and stable controls. Icon-only arrows are fine when the label is provided with `aria-label`.
- Notes textareas need enough height for real comments and must not resize the page unpredictably.
- On mobile, stack preview, script, and notes; keep nav controls reachable and avoid horizontal page overflow.

## Avoid

- Unencrypted confidential slide data in shared/public HTML.
- Sending notes automatically or using a remote endpoint unless the user explicitly asked for that workflow.
- Screenshot-only review with no per-slide note binding.
- A status page that only says "please review"; it must name what changed and what kind of feedback is needed.
- Mailto export without copy fallback.
- Storing passphrases or decrypted payloads in `localStorage`.
