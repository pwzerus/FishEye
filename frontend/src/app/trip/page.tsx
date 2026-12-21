import type { Metadata } from "next";

import { PageTransition } from "@/components/motion/Transition";
import { TripPlanner, type TripFish } from "@/components/trip/TripPlanner";
import { getLocale, getT, pageAlternates } from "@/i18n/server";
import { localFishName } from "@/i18n/names";
import { listSpeciesGuides } from "@/lib/api/client";

export async function generateMetadata(): Promise<Metadata> {
  const t = await getT();
  return { title: `${t.pages.trip} · FishEye`, description: t.pages.tripDescription, alternates: await pageAlternates("/trip") };
}

export default async function TripPage() {
  const locale = await getLocale();
  const t = (await getT()).tripPlan;
  let fish: TripFish[] = [];
  try {
    fish = (await listSpeciesGuides())
      .filter((g) => g.role === "sport")
      .map((g) => ({ common_name: g.common_name, label: localFishName(g.slug, locale) ?? g.common_name }))
      .sort((a, b) => a.label.localeCompare(b.label));
  } catch {
    // The list only narrows the plan; without it, "Any" still works.
  }

  return (
    <PageTransition>
      <main className="page-scroll trip-page">
        <section className="page-intro page-intro-center">
          <h1 className="reveal" style={{ "--i": 0 } as React.CSSProperties}>
            {t.title}
          </h1>
          <p className="lede reveal" style={{ "--i": 1 } as React.CSSProperties}>
            {t.lede}
          </p>
        </section>
        <div className="reveal" style={{ "--i": 2 } as React.CSSProperties}>
          <TripPlanner fish={fish} pagePath="/trip" />
        </div>
      </main>
    </PageTransition>
  );
}
