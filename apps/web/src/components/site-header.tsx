"use client";

import { useState } from "react";
import Link from "next/link";
import { Menu, X } from "lucide-react";
import { homeSections } from "@/lib/site-data";
import { Button } from "@/components/ui/button";
import { ThemeSelect } from "@/components/theme-select";
import Image from "next/image";

export function SiteHeader() {
  const [menuOpen, setMenuOpen] = useState(false);
  const navigationSections = homeSections.filter(
    (item) => item.label !== "How It Works" && item.label !== "Architectures",
  );

  function closeMenu() {
    setMenuOpen(false);
  }

  return (
    <>
      <header className="site-header">
        <div className="container header-inner">
          <Link className="brand" href="/#home" onClick={closeMenu} aria-label="Image AutoML home">
            <span className="brand-mark"><Image src="/brand/standalone-symbol.svg" alt="" width={24} height={24} /></span>
            <span>Image AutoML</span>
          </Link>
          <nav className="desktop-nav" aria-label="Primary navigation">
            {navigationSections.map((item) => <Link key={item.href} href={item.href}>{item.label}</Link>)}
            <Link href="/dashboard">Projects</Link>
          </nav>
          <div className="header-actions">
            <ThemeSelect />
            <Button className="login-control" variant="outline" size="small" asChild><Link href="/login">Login</Link></Button>
            <button className="menu-toggle" type="button" aria-label={menuOpen ? "Close menu" : "Open menu"} aria-expanded={menuOpen} aria-controls="mobile-navigation" onClick={() => setMenuOpen(!menuOpen)}>
              {menuOpen ? <X size={21} aria-hidden="true" /> : <Menu size={21} aria-hidden="true" />}
            </button>
          </div>
        </div>
        {menuOpen && <nav id="mobile-navigation" className="mobile-nav" aria-label="Mobile navigation">
          {navigationSections.map((item) => <Link key={item.href} href={item.href} onClick={closeMenu}>{item.label}</Link>)}
          <Link href="/dashboard" onClick={closeMenu}>Projects</Link>
          <Link href="/login" onClick={closeMenu}>Login</Link>
        </nav>}
      </header>
    </>
  );
}
