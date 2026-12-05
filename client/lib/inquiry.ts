/**
 * Pure helpers that turn what the visitor chose into a message, and a message
 * into a link for a configured channel. No framework imports, so they can be
 * unit-tested with `node --test` (see lib/inquiry.test.ts).
 */

export type ChannelLike = { kind: string; destination: string };

export type ProductInquiryLabels = {
  greeting: string;
  design: string;
  link: string;
  quantity: string;
  question: string;
  close: string;
};

export type ProductInquiryData = {
  name: string;
  url?: string | null;
  quantity: number;
  options?: { label: string; value: string }[];
  question?: string;
};

const line = (label: string, value: string) => `${label}: ${value}`;

export function buildProductInquiry(
  t: ProductInquiryLabels,
  d: ProductInquiryData,
): string {
  const rows = [line(t.design, d.name)];
  if (d.url) rows.push(line(t.link, d.url));
  for (const o of d.options ?? []) rows.push(line(o.label, o.value));
  rows.push(line(t.quantity, String(d.quantity)));
  const parts = [t.greeting, rows.join("\n")];
  const q = d.question?.trim();
  if (q) parts.push(`${t.question}:\n${q}`);
  parts.push(t.close);
  return parts.join("\n\n");
}

export type CustomRequestLabels = {
  greeting: string;
  type: string;
  colors: string;
  motifs: string;
  inspiration: string;
  quantity: string;
  budget: string;
  personal: string;
  notes: string;
  close: string;
};

export type CustomRequestData = {
  type?: string;
  colors: string[];
  motifs: string[];
  inspiration?: { name: string; url?: string | null } | null;
  quantity: number;
  budget?: string;
  personal?: string;
  notes?: string;
};

export function buildCustomRequest(
  t: CustomRequestLabels,
  d: CustomRequestData,
): string {
  const style: string[] = [];
  if (d.type) style.push(`- ${line(t.type, d.type)}`);
  if (d.colors.length) style.push(`- ${line(t.colors, d.colors.join(", "))}`);
  if (d.motifs.length) style.push(`- ${line(t.motifs, d.motifs.join(", "))}`);
  if (d.inspiration) {
    const insp = d.inspiration.url
      ? `${d.inspiration.name} (${d.inspiration.url})`
      : d.inspiration.name;
    style.push(`- ${line(t.inspiration, insp)}`);
  }
  const details = [`- ${line(t.quantity, String(d.quantity))}`];
  const budget = d.budget?.trim();
  if (budget) details.push(`- ${line(t.budget, budget)}`);
  const parts = [t.greeting, [...style, ...details].join("\n")];
  const personal = d.personal?.trim();
  if (personal) parts.push(`${t.personal}:\n${personal}`);
  const notes = d.notes?.trim();
  if (notes) parts.push(`${t.notes}:\n${notes}`);
  parts.push(t.close);
  return parts.join("\n\n");
}

/** Practical ceiling for mailto:/chat URLs across mail clients and browsers. */
export const MAX_PREFILL_URL = 1900;

export type ChannelLink = { href: string; prefilled: boolean };

/**
 * Build the URL that opens a channel. A message is only attached when the
 * channel supports it and the result stays within MAX_PREFILL_URL.
 */
export function channelLink(
  channel: ChannelLike,
  message: string,
  subject: string,
): ChannelLink {
  const dest = channel.destination.trim();
  const fit = (prefilled: string, plain: string): ChannelLink =>
    prefilled.length <= MAX_PREFILL_URL
      ? { href: prefilled, prefilled: true }
      : { href: plain, prefilled: false };

  switch (channel.kind) {
    case "email": {
      const plain = `mailto:${dest}`;
      const prefilled = `${plain}?subject=${encodeURIComponent(subject)}&body=${encodeURIComponent(message)}`;
      return fit(prefilled, `${plain}?subject=${encodeURIComponent(subject)}`);
    }
    case "whatsapp": {
      const digits = dest.replace(/\D/g, "");
      const plain = `https://wa.me/${digits}`;
      return fit(`${plain}?text=${encodeURIComponent(message)}`, plain);
    }
    case "zalo":
      return { href: `https://zalo.me/${dest.replace(/\D/g, "")}`, prefilled: false };
    case "instagram":
      return { href: `https://ig.me/m/${dest.replace(/^@/, "")}`, prefilled: false };
    case "messenger":
      return { href: `https://m.me/${dest}`, prefilled: false };
    default:
      return { href: dest, prefilled: false };
  }
}
