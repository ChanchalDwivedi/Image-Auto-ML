import type { MetadataRoute } from "next";

export default function manifest(): MetadataRoute.Manifest {
  return { name: "Image AutoML", short_name: "Image AutoML", description: "Image AutoML workspace", start_url: "/", display: "standalone", background_color: "#0b1020", theme_color: "#4f46e5", icons: [] };
}
