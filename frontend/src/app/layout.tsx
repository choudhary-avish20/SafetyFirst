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
  return (
    <aside aria-label="Demo limits" className="bg-[#12283e] text-white">
      <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-center text-center gap-3 px-4 py-3 sm:px-8">
        <div className="text-sm leading-6">
          <strong className="text-[#ffb687]">Demo version · Proof of concept</strong>
          <p>Rate limits are shared by all visitors. You can start one assessment every 5 seconds, up to 120 per hour.</p>
        </div>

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
