import type { Metadata } from "next";
import { Geist, Inter } from "next/font/google";
import { SiteHeader } from "@/components/site-header";
import { SiteFooter } from "@/components/site-footer";
import "./globals.css";

const geist = Geist({ subsets: ["latin"], variable: "--font-geist", display: "swap" });
const inter = Inter({ subsets: ["latin"], variable: "--font-inter", display: "swap" });

export const metadata: Metadata = {
  title: { default: "Image AutoML | Public preview", template: "%s | Image AutoML" },
  description: "Explore the planned image classification workflow and a browser-only guest demo. Training is not available yet.",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return <html lang="en" className={`${geist.variable} ${inter.variable}`} suppressHydrationWarning><body>
    <a className="skip-link" href="#main-content">Skip to content</a>
    <SiteHeader />{children}<SiteFooter />
  </body></html>;
}
