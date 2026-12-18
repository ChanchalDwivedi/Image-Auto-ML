import Link from "next/link";
import { ArrowRight, Play } from "lucide-react";
import { Button } from "@/components/ui/button";

const videoUrl = process.env.NEXT_PUBLIC_DEMO_VIDEO_URL?.trim() ?? "";

function embedUrl(url: string) {
  try {
    const parsed = new URL(url);
    if (parsed.hostname.includes("youtu.be")) return `https://www.youtube.com/embed/${parsed.pathname.slice(1)}`;
    if (parsed.hostname.includes("youtube.com")) {
      const id = parsed.searchParams.get("v");
      return id ? `https://www.youtube.com/embed/${id}` : url;
    }
    if (parsed.hostname.includes("vimeo.com")) {
      const id = parsed.pathname.split("/").filter(Boolean).at(-1);
      return id ? `https://player.vimeo.com/video/${id}` : url;
    }
  } catch { return ""; }
  return "";
}

export function GuestDemo() {
  const iframeUrl = embedUrl(videoUrl);
  const directVideo = videoUrl && !iframeUrl ? videoUrl : "";
  return <section id="demo" className="section section-anchor demo-section"><div className="container remote-demo-layout demo-video-only">
    <div className="remote-demo-panel">
      {iframeUrl ? <iframe className="remote-demo-frame" src={iframeUrl} title="Image AutoML product demonstration" loading="lazy" allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share" allowFullScreen /> : directVideo ? <video className="remote-demo-frame" controls preload="metadata"><source src={directVideo} />Your browser does not support embedded video.</video> : <div className="remote-demo-empty demo-video-cta"><div><span className="panel-label">Product demo</span><h3>Keep watching</h3><p>Discover how Image AutoML turns your images into a trained model.</p><Button asChild variant="outline" size="small"><Link href="#demo">Watch demo <ArrowRight size={15} aria-hidden="true" /></Link></Button></div><div className="demo-video-frame-art" aria-hidden="true"><Play size={30} aria-hidden="true" /></div></div>}
    </div>
  </div></section>;
}
