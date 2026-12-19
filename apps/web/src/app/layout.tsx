import type { Metadata } from "next";
import { SiteChrome } from "@/components/site-chrome";
import "./globals.css";
import "@/components/robot/robot.css";


export const metadata: Metadata = {
  title: { default: "CLASVIORA AI | Build Intelligence. Not Code.", template: "%s | CLASVIORA AI" },
  description: "Build intelligent image classification models without writing machine learning code.",
  applicationName: "CLASVIORA AI",
  icons: { icon: [{ url: "/brand/favicon.svg", type: "image/svg+xml" }, { url: "/brand/favicon.png", sizes: "1024x1024", type: "image/png" }], apple: "/brand/application-icon-192.png" },
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return <html lang="en" suppressHydrationWarning><body>
    <a className="skip-link" href="#main-content">Skip to content</a>
    <SiteChrome>{children}</SiteChrome>
  </body></html>;
}
