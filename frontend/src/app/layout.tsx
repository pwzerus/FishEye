import type { Metadata, Viewport } from "next";

import { InstallTip } from "@/components/InstallTip";
import { LanguageSuggestion } from "@/components/LanguageMenu";
import { TermsNotice } from "@/components/legal/TermsNotice";
import { SiteFooter } from "@/components/SiteFooter";
import { SiteHeader } from "@/components/SiteHeader";
import { VisitCounter } from "@/components/VisitCounter";
import { AuthProvider } from "@/components/auth/AuthProvider";
import { ToastProvider } from "@/components/ui/Toast";
import { I18nProvider } from "@/i18n/client";
import { LOCALE_TAGS } from "@/i18n/config";
import { LEGAL } from "@/lib/legal";
import { getLocale, getT } from "@/i18n/server";
import { siteOrigin } from "@/lib/siteOrigin";
import "./base.css";
import "./globals.css";
import "./community.css";
import "./preview.css";
import "./refinements.css";
import "./start.css";
import "./lang.css";
import "./catches.css";
import "./analysis.css";
import "./trip.css";

export async function generateMetadata(): Promise<Metadata> {
  const t = await getT();
  return {
    // Link previews need absolute addresses (app/opengraph-image.tsx).
    metadataBase: new URL(await siteOrigin()),
    title: "FishEye",
    description: t.meta.description,
    openGraph: { siteName: "FishEye", type: "website" },
    twitter: { card: "summary_large_image" },
    // Added to an iPhone's home screen, FishEye opens in its own window
    // under its own name (app/manifest.ts does this for Android).
    applicationName: "FishEye",
    appleWebApp: { capable: true, title: "FishEye", statusBarStyle: "default" },
  };
}

// The site is light in either system mode (preview.css sets color-scheme:
// light), so the phone's browser bar takes the header's colour in both; a
// dark-mode navy here sat above a cream page.
export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  themeColor: "#f7f8f2",
  // Lets env(safe-area-inset-*) report the iPhone's home bar and notch.
  // Without it they are 0, and in the home-screen app the bottom bar's
  // labels sat on the home indicator (2026-11-17). The bars pad themselves
  // by the insets (refinements.css); html pads the sides in landscape.
  viewportFit: "cover",
};

export default async function RootLayout({ children }: LayoutProps<"/">) {
  // The visitor's language (a cookie the language menu sets): the page is
  // rendered in it on the server, so it arrives already in that language.
  const locale = await getLocale();
  return (
    <html lang={LOCALE_TAGS[locale]} data-scroll-behavior="smooth">
      <body>
        <I18nProvider locale={locale}>
          <AuthProvider>
            <ToastProvider>
              <SiteHeader />
              {children}
              <SiteFooter />
              <LanguageSuggestion />
              {LEGAL.changeNotices && <TermsNotice />}
              <InstallTip />
              <VisitCounter />
            </ToastProvider>
          </AuthProvider>
        </I18nProvider>
      </body>
    </html>
  );
}
