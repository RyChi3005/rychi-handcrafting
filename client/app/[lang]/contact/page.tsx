import type { Metadata } from "next";
import Link from "next/link";
import { Glint } from "@/components/Glint";
import { Icon } from "@/components/Icon";
import { contactChannels, policies } from "@/content/contact";
import { localePath } from "@/i18n/config";
import { getDictionary } from "@/i18n/get-dictionary";
import { fmt } from "@/lib/format";
import { channelLink } from "@/lib/inquiry";

export async function generateMetadata(): Promise<Metadata> {
  const { dict } = await getDictionary();
  return { title: dict.contact.title, description: dict.contact.lead };
}

export default async function ContactPage() {
  const { locale, dict } = await getDictionary();
  const c = dict.contact;

  return (
    <div className="mx-auto max-w-4xl px-4 pt-12 sm:px-6 lg:pt-20">
      <h1 className="font-display text-5xl sm:text-7xl">{c.title}</h1>
      <p className="mt-6 max-w-2xl text-lg text-ink-2">{c.lead}</p>

      <section aria-labelledby="channels" className="relative mt-12">
        <Glint size={16} delay={0.5} style={{ top: "-0.5rem", right: "1rem" }} />
        {contactChannels.length > 0 ? (
          <>
            <h2 id="channels" className="text-lg font-semibold">
              {c.channels}
            </h2>
            <ul className="mt-4 flex flex-col gap-3">
              {contactChannels.map((ch) => {
                const { href } = channelLink(ch, "", dict.meta.title);
                const external = /^https?:/.test(href);
                return (
                  <li key={ch.id} className="jewel-frame !shadow-none">
                    <div className="jewel-lining flex flex-col gap-4 p-5 sm:flex-row sm:items-center sm:justify-between sm:p-6">
                      <div>
                        <p className="font-display text-2xl">{ch.label}</p>
                        {ch.display && <p className="mt-1 text-ink-2 [overflow-wrap:anywhere]">{ch.display}</p>}
                      </div>
                      <a
                        href={ch.kind === "email" ? `mailto:${ch.destination}` : href}
                        target={external ? "_blank" : undefined}
                        rel={external ? "noopener noreferrer" : undefined}
                        className="btn btn-secondary"
                      >
                        <Icon name={ch.kind === "email" ? "mail" : "external"} size={18} />
                        {fmt(c.open, { channel: ch.label })}
                      </a>
                    </div>
                  </li>
                );
              })}
            </ul>
          </>
        ) : (
          <div className="rounded-3xl border border-line bg-surface p-6">
            <h2 id="channels" className="font-display text-2xl">
              {c.notConfiguredTitle}
            </h2>
            <p className="mt-2 text-ink-2">{c.notConfigured}</p>
          </div>
        )}
      </section>

      <div className="mt-10 flex flex-col gap-3 sm:flex-row">
        <Link href={localePath(locale, "/collections")} className="btn btn-primary btn-shine">
          {c.askDesign}
        </Link>
        <Link href={localePath(locale, "/customize")} className="btn btn-secondary">
          {c.startCustom}
        </Link>
      </div>

      <section aria-labelledby="how" className="mt-20 border-t border-line pt-10">
        <h2 id="how" className="font-display text-3xl">
          {dict.about.howTitle}
        </h2>
        <div className="mt-4 flex max-w-2xl flex-col gap-3 text-ink-2">
          {dict.about.howBody.map((p) => (
            <p key={p}>{p}</p>
          ))}
        </div>
      </section>

      {policies.length > 0 && (
        <section aria-labelledby="policies" className="mt-16">
          <h2 id="policies" className="font-display text-3xl">
            {c.policiesTitle}
          </h2>
          <dl className="mt-4 flex flex-col gap-4">
            {policies.map((p) => (
              <div key={p.title.en}>
                <dt className="font-semibold">{p.title[locale]}</dt>
                <dd className="text-ink-2">{p.body[locale]}</dd>
              </div>
            ))}
          </dl>
        </section>
      )}
    </div>
  );
}
