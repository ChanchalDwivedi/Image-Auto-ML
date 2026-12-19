import type { MetadataRoute } from "next";

export default function sitemap(): MetadataRoute.Sitemap {
  return ["/", "/contact", "/docs", "/privacy", "/terms", "/cookies"].map((path) => ({ url: path, lastModified: new Date() }));
}
