"use client";

import Link from "next/link";
import { useState } from "react";
import { Menu, X, History } from "lucide-react";
import { ThemeToggle } from "./theme-toggle";

import { LogoMark } from "@/components/ui/logo-mark";

const linkBase =
  "rounded-lg text-sm font-medium text-[#5d6b7b] transition-colors hover:text-[#15202b] hover:bg-[#f3f6f9] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#ea7336]/50";

export function Navbar() {
  const [mobileOpen, setMobileOpen] = useState(false);

  return (
    <header className="theme-navbar sticky top-0 z-50 border-b border-[#dfe5ec] bg-[#ffffff]/80 backdrop-blur-xl">
      <div className="mx-auto max-w-7xl px-4 sm:px-8">
        <div className="flex h-16 items-center justify-between md:grid md:grid-cols-[1fr_auto_1fr]">
          {/* Left: logo */}
          <Link
            href="/"
            aria-label="SafetyFirst home"
            className="group flex shrink-0 items-center gap-2.5 justify-self-start rounded-lg focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#ea7336]/50"
          >
            <LogoMark />
            <span className="theme-navbar-brand text-[19px] leading-none tracking-[-0.04em] text-[#15202b]">
              <span className="font-medium">Safety</span>
              <span className="font-extrabold">First</span>
            </span>
          </Link>

          {/* Center: desktop nav */}
          <nav className="hidden items-center justify-center gap-1 md:flex">
            <Link href="/" className={`${linkBase} px-3.5 py-1.5`}>
              Home
            </Link>
            <Link href="/#features" className={`${linkBase} px-3.5 py-1.5`}>
              Features
            </Link>
            <Link
              href="/history"
              className={`${linkBase} flex items-center gap-1.5 px-3.5 py-1.5`}
            >
              <History className="h-3.5 w-3.5" />
              History
            </Link>
          </nav>

          {/* Right: theme toggle + mobile toggle */}
          <div className="flex items-center gap-2 justify-self-end">
            <ThemeToggle />
            <button
              className={`${linkBase} p-2 md:hidden`}
              onClick={() => setMobileOpen(!mobileOpen)}
              aria-label="Toggle menu"
              aria-expanded={mobileOpen}
            >
              {mobileOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
            </button>
          </div>
        </div>

        {/* Mobile menu */}
        {mobileOpen && (
          <div className="space-y-1 border-t border-[#dfe5ec] py-3 md:hidden">
            <Link
              href="/"
              className={`${linkBase} block px-3 py-2.5`}
              onClick={() => setMobileOpen(false)}
            >
              Home
            </Link>
            <Link
              href="/#features"
              className={`${linkBase} block px-3 py-2.5`}
              onClick={() => setMobileOpen(false)}
            >
              Features
            </Link>
            <Link
              href="/history"
              className={`${linkBase} flex items-center gap-1.5 px-3 py-2.5`}
              onClick={() => setMobileOpen(false)}
            >
              <History className="h-3.5 w-3.5" />
              History
            </Link>
          </div>
        )}
      </div>
    </header>
  );
}