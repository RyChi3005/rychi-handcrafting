/**
 * Seller contact configuration — the only place contact details live.
 *
 * Add, remove or reorder channels here. Only channels listed here are shown.
 * `kind` decides whether a pre-written message can be passed along:
 *   - email:     opens a mail draft with subject + body (prefill supported)
 *   - whatsapp:  opens a chat with the text (prefill supported; destination = digits incl. country code)
 *   - zalo:      opens a chat (no prefill; destination = phone number)
 *   - instagram: opens DMs (no prefill; destination = handle without @)
 *   - messenger: opens Messenger (no prefill; destination = page username)
 *   - link:      any other URL (no prefill)
 */
export type ContactKind =
  | "email"
  | "whatsapp"
  | "zalo"
  | "instagram"
  | "messenger"
  | "link";

export type ContactChannel = {
  id: string;
  kind: ContactKind;
  /** Visible channel name, e.g. "Email". */
  label: string;
  /** Address, number, handle or URL — see kinds above. */
  destination: string;
  /** Shown under the channel on the Contact page, e.g. the address itself. */
  display?: string;
};

export const contactChannels: ContactChannel[] = [
  {
    id: "email",
    kind: "email",
    label: "Email",
    destination: "rychi3005@gmail.com",
    display: "rychi3005@gmail.com",
  },
];

/**
 * Confirmed shop policies (shipping, timing, care…). Leave empty until RyChi
 * confirms them — nothing is shown while this is empty.
 */
export const policies: { title: { en: string; vi: string }; body: { en: string; vi: string } }[] = [];
