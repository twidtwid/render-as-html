# Deck Review Shape Reference

Load before authoring a `deck-review` artifact or changing `examples/deck-review.html`.

## Pick this shape

A reviewer comments slide by slide on a deck (Keynote, PPT or PDF plus notes, script or revision memo) and the owner gets structured feedback with no collaboration platform. The payload may need encryption in the file. A prose memo about a deck is `document` or `editorial`; making the deck itself is presentation tooling.

## Layout

Hybrid register. Status: Reading register, serif headline, bounded measure. Slides: Instrument frame around a large preview, nav, talk track and notes textarea. Send-back: Instrument controls around a readable export textarea.

Topbar: deck or project title; three view controls (Status, Slides, Send it back); notes-count badge (`no notes yet`, `1 slide noted`, `n slides noted`); view counter (`Status`, `Slide 3 / 15`, `Send it back`); the shared theme toggle (Auto → Light → Dark). The slide preview keeps the deck's own colors in dark mode.

View tabs are real buttons with `aria-pressed` or `aria-current`. ARIA tab roles need the whole tab keyboard contract.

## Required data

```js
const DATA = {
  deck: { id: "review-7f43", version: "Draft v4", title: "Client deck review",
    subtitle: "Draft v4 · 15 slides", recipient: "Lee", ownerEmail: "owner@example.com" },
  statusHtml: "<p>What changed.</p>",
  slides: [{ id: "cover-28c1", title: "Cover", time: "19s", kicker: "Proposal",
    headline: "A services agreement", body: "Decision this week.",
    accent: "#8a3a1a", lines: ["What the presenter says."] }]
};
```

- Mint an opaque deck ID once per independent review and a unique ID once per slide. Keep them across edits, moves and renames; never derive them from title, filename or position. Missing or duplicate IDs block review. Set the session key (SKEY) per deck too.
- The example draws SVG from kicker, headline, body (escaped plain text) and accent (`#rrggbb`, else `#8a3a1a`). A real deck uses an embedded PNG data URL image with descriptive alt text.
- `lines` is an array of strings. Normalize script objects to their say text first.
- `statusHtml` passes an allow-list sanitizer: `p`, `strong`, `em`, `ul`, `ol`, `li`, `br`, `b`, `i`, `h3`, `code`, `div.callout`, `a[href^="http(s)://"]`. `script`, `style` and `template` subtrees drop; other tags flatten to text. Insert only trusted, escaped content into HTML and SVG.
- For a private artifact, make an explicit sensitivity call before leaving slide data unencrypted.

## Optional encrypted payload

- AES-GCM 256 over the payload JSON; key from PBKDF2 + SHA-256 at a high iteration count (examples use 200,000). Embed only `{ salt, iv, ct, iters }`.
- Decrypt in the browser. The passphrase never goes to a server and lives in `sessionStorage` at most, never `localStorage`.
- Only the embedded payload is encrypted. The session passphrase, stored notes, preview, clipboard and email are not. Other scripts on the same origin can read browser storage.
- Show a clear locked state, a passphrase form, and an error that does not reveal which part failed.
- Encryption does not make a payload safe to publish. If the deck is unsafe with anyone who holds the passphrase, do not ship standalone HTML. Keep real encrypted payloads out of public repositories; examples are synthetic.

## Note recovery

On unlock, read `render-as-html.deck-review.notes.v2.<deck-id>` once, keyed by slide ID. Edits and clear act on the active session first. A successful write saves the whole snapshot, in this browser profile and origin only; local file storage may vary. Clearing affects current slides only. If storage is blocked or a write fails, warn the reviewer to copy before closing: changes may vanish and earlier notes may return.

Never overwrite a malformed record. The Status view exposes raw recovery text, including the old title-keyed record. Legacy `n1`, `n2` keys give the original order, not current identity. Never attach, send or erase those notes automatically. Verify deck and order with the reviewer before manual transfer; ask for a mapping when unsure.

## Required views

**Status** says what changed, where to focus and known constraints, as prose. No dashboard, no artifact-counting hero stats.

**Slides** needs: a large image or SVG preview with useful `alt`; previous/next controls of stable size; dots or list navigation with a non-color-only marker on noted slides; slide title, number and optional duration; the talk track under the slide; a per-slide textarea with save status and a session-only warning when needed; left/right arrow keys except while typing. One state transition updates title, preview, script, note, markers and counter together.

**Send it back** needs: an export textarea holding a structured, readable notes package; a mailto action when an owner email exists, with a warning when the URL is likely too long for mail clients; a copy action with clipboard guard and visible fallback; clear-notes with confirmation.

```text
<Deck title>
<Deck subtitle>
Notes on <n> of <total> slides

Slide 03 — <title>
<reviewer note>
```

The export is browser-collected review state, not copy-as-markdown. To round-trip into the HTML, add a separate copy-as-prompt control that wraps state in `BEGIN ARTIFACT STATE DATA` / `END ARTIFACT STATE DATA`.

## Visual rules

The deck name shows in the first viewport. The preview is inspectable: never blurred, cropped or shrunk to a decorative card. Controls are stable; icon-only arrows need `aria-label`. Note textareas fit real comments and never resize the page. On mobile, stack preview, script and notes, keep nav reachable, and allow no horizontal overflow.

## Avoid

Unencrypted confidential slides in shared HTML. Sending notes automatically or to a remote endpoint unless asked. Screenshot-only review with no per-slide notes. A status page that only says "please review". Mailto without copy fallback. Passphrases or decrypted payloads in `localStorage`.
