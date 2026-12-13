"use client";

import { useState } from "react";
import Link from "next/link";
import { ArrowUpRight, Layers3, Menu, X } from "lucide-react";
import { homeSections } from "@/lib/site-data";
import { Button } from "@/components/ui/button";
import { ThemeSelect } from "@/components/theme-select";

export function SiteHeader() {
  const [menuOpen, setMenuOpen] = useState(false);
  const [loginNotice, setLoginNotice] = useState(false);

  function closeMenu() {
    setMenuOpen(false);
  }

  return (
    <>
      <header className="site-header">
        <div className="container header-inner">
          <Link className="brand" href="/#home" onClick={closeMenu} aria-label="Image AutoML home">
            <span className="brand-mark"><Layers3 size={21} strokeWidth={2.2} aria-hidden="true" /></span>
            <span>Image AutoML</span>
          </Link>
          <nav className="desktop-nav" aria-label="Primary navigation">
            {homeSections.map((item) => <Link key={item.href} href={item.href}>{item.label}</Link>)}
            <Link href="/about">About</Link>
            <Link href="/contact">Contact</Link>
          </nav>
          <div className="header-actions">
            <ThemeSelect />
            <Button className="login-control" variant="outline" size="small" onClick={() => setLoginNotice(true)}>Login</Button>
            <Button className="get-started-control" size="small" asChild><Link href="/#demo">Get Started <ArrowUpRight size={15} aria-hidden="true" /></Link></Button>
            <button className="menu-toggle" type="button" aria-label={menuOpen ? "Close menu" : "Open menu"} aria-expanded={menuOpen} aria-controls="mobile-navigation" onClick={() => setMenuOpen(!menuOpen)}>
              {menuOpen ? <X size={21} aria-hidden="true" /> : <Menu size={21} aria-hidden="true" />}
            </button>
          </div>
        </div>
        {menuOpen && <nav id="mobile-navigation" className="mobile-nav" aria-label="Mobile navigation">
          {homeSections.map((item) => <Link key={item.href} href={item.href} onClick={closeMenu}>{item.label}</Link>)}
          <Link href="/about" onClick={closeMenu}>About</Link>
          <Link href="/contact" onClick={closeMenu}>Contact</Link>
          <Link href="/#demo" onClick={closeMenu}>Get Started</Link>
          <button type="button" onClick={() => { setLoginNotice(true); closeMenu(); }}>Login</button>
        </nav>}
      </header>
      {loginNotice && <div className="site-notice" role="status">
        <span>Login is not available yet. Explore the guest demo while authentication is being built.</span>
        <button type="button" aria-label="Dismiss login notice" onClick={() => setLoginNotice(false)}><X size={17} aria-hidden="true" /></button>
      </div>}
    </>
  );
}
