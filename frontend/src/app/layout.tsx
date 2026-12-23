import type { Metadata } from "next";
import { Geist, Geist_Mono } from "next/font/google";
import "./globals.css";

const geistSans = Geist({
  variable: "--font-geist-sans",
  subsets: ["latin"],
});

const geistMono = Geist_Mono({
  variable: "--font-geist-mono",
  subsets: ["latin"],
});

export const metadata: Metadata = {
  title: "SafetyFirst Demo — Browser security assessment",
  description: "Browser-based checks for selected OWASP ASVS controls",
};

function DemoNotice() {
  const destination = process.env.NEXT_PUBLIC_PLATFORM_URL?.trim();
  const platform = destination && URL.canParse(destination) ? new URL(destination) : null;
  return (
    <aside aria-label="Demo limits" className="bg-[#12283e] text-white">
      <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-3 px-4 py-3 sm:px-8">
        <div className="text-sm leading-6">
          <strong className="text-[#ffb687]">Demo version · Proof of concept</strong>
          <p>Rate limits are shared by all visitors. You can start one assessment every 5 seconds, up to 120 per hour.</p>
        </div>
        {platform?.protocol === "https:" && !platform.username && !platform.password ? (
          <a href={platform.href} target="_blank" rel="noopener noreferrer"
            className="rounded-lg bg-white px-4 py-2 text-sm font-semibold text-[#12283e] hover:bg-orange-100">
            Open full platform ↗
          </a>
        ) : (
          <span className="text-sm text-slate-300">Full platform coming soon</span>
        )}
      </div>
    </aside>
  );
}

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html
      lang="en"
      className={`${geistSans.variable} ${geistMono.variable} h-full antialiased`}
    >
      <body className="min-h-full flex flex-col bg-bg text-text antialiased font-sans">
        <DemoNotice />
        {children}
      </body>
    </html>
  );
}
