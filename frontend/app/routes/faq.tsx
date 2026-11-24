import * as Accordion from "@radix-ui/react-accordion";
import { dehydrate, HydrationBoundary, QueryClient, useQuery } from "@tanstack/react-query";

import type { Route } from "./+types/faq";
import { faqsQuery } from "~/api/queries/content";
import { PageHero } from "~/components/layout/PageHero";
import { JsonLd } from "~/components/ui/JsonLd";
import { RichHtml } from "~/components/ui/RichHtml";
import { t } from "~/i18n/id";
import { storeNameFrom } from "~/lib/meta";

export async function loader() {
  const queryClient = new QueryClient();
  await queryClient.prefetchQuery(faqsQuery());
  return { dehydratedState: dehydrate(queryClient) };
}

export function meta({ matches }: Route.MetaArgs) {
  const store = storeNameFrom(matches);
  return [
    { title: `${t.info.faqTitle} | ${store}` },
    { name: "description", content: `${t.info.faqTitle} tentang belanja di ${store}.` },
    { tagName: "link", rel: "canonical", href: "/faq" },
  ];
}

/** Plain text for JSON-LD. The answers are already sanitised HTML (D30). */
const plain = (html: string) =>
  html
    .replace(/<[^>]*>/g, " ")
    .replace(/\s+/g, " ")
    .trim();

// The hooks live below the boundary: a useQuery beside it runs before it hydrates the
// prefetched data, so on the server it would render the page empty.
export default function Faq({ loaderData }: Route.ComponentProps) {
  return (
    <HydrationBoundary state={loaderData.dehydratedState}>
      <FaqList />
    </HydrationBoundary>
  );
}

function FaqList() {
  const { data } = useQuery(faqsQuery());
  const faqs = [...(data ?? [])].sort((a, b) => a.position - b.position);
  const groups = new Map<string, typeof faqs>();
  for (const f of faqs) {
    const key = f.group.trim() || t.info.faqGroupOther;
    groups.set(key, [...(groups.get(key) ?? []), f]);
  }

  return (
    <>
      {faqs.length > 0 ? (
        <JsonLd
          data={{
            "@context": "https://schema.org",
            "@type": "FAQPage",
            mainEntity: faqs.map((f) => ({
              "@type": "Question",
              name: f.question,
              acceptedAnswer: { "@type": "Answer", text: plain(f.answer) },
            })),
          }}
        />
      ) : null}
      <PageHero title={t.info.faqTitle} crumbs={[{ label: t.info.faqTitle }]} />
      <div className="mx-auto max-w-3xl px-4 py-10 md:py-16">
        {faqs.length === 0 ? (
          <p className="rounded-card bg-card p-8 text-center text-muted">{t.info.faqEmpty}</p>
        ) : (
          [...groups.entries()].map(([group, items]) => (
            <section key={group} className="mb-12 last:mb-0">
              {groups.size > 1 ? <h2 className="mb-4 text-2xl text-navy-900">{group}</h2> : null}
              <Accordion.Root type="multiple" className="flex flex-col gap-2">
                {items.map((f) => (
                  <Accordion.Item key={f.id} value={f.id} className="rounded-card bg-card">
                    <Accordion.Header>
                      <Accordion.Trigger className="group flex min-h-14 w-full items-center justify-between gap-4 px-5 py-3 text-left font-semibold text-navy-900 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-navy-900">
                        {f.question}
                        <span
                          aria-hidden
                          className="text-2xl leading-none transition-transform group-data-[state=open]:rotate-45"
                        >
                          +
                        </span>
                      </Accordion.Trigger>
                    </Accordion.Header>
                    <Accordion.Content className="px-5 pb-5">
                      <RichHtml className="prose-petshop text-navy-700" html={f.answer} />
                    </Accordion.Content>
                  </Accordion.Item>
                ))}
              </Accordion.Root>
            </section>
          ))
        )}
      </div>
    </>
  );
}
