import type { MetadataRoute } from "next";

export default function manifest(): MetadataRoute.Manifest {
  return { name: "CLASVIORA AI", short_name: "CLASVIORA", description: "Build Intelligence. Not Code.", start_url: "/", display: "standalone", background_color: "#050811", theme_color: "#7c3aed", icons: [
    { src: "/brand/application-icon-192.svg", sizes: "192x192", type: "image/svg+xml" },
    { src: "/brand/maskable-icon.svg", sizes: "512x512", type: "image/svg+xml", purpose: "maskable" },
  ] };
}
