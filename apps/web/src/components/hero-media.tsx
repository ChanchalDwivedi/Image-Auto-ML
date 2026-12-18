"use client";

import { useEffect, useState } from "react";

const videoUrl = process.env.NEXT_PUBLIC_DEMO_VIDEO_URL?.trim() ?? "";

function embedUrl(url: string) {
  try {
    const parsed = new URL(url);
    if (parsed.hostname.includes("youtu.be")) { const id = parsed.pathname.slice(1); return id ? `https://www.youtube.com/embed/${id}?autoplay=1&mute=1&loop=1&playlist=${id}&controls=0&rel=0` : ""; }
    if (parsed.hostname.includes("youtube.com")) { const id = parsed.searchParams.get("v"); return id ? `https://www.youtube.com/embed/${id}?autoplay=1&mute=1&loop=1&playlist=${id}&controls=0&rel=0` : ""; }
    if (parsed.hostname.includes("vimeo.com")) { const id = parsed.pathname.split("/").filter(Boolean).at(-1); return id ? `https://player.vimeo.com/video/${id}?autoplay=1&muted=1&loop=1&background=1` : ""; }
  } catch { return ""; }
  return "";
}

export function HeroMedia({ text }: { text: string }) {
  const [charCount, setCharCount] = useState(0);
  const iframeUrl = embedUrl(videoUrl);
  const directVideo = videoUrl && !iframeUrl ? videoUrl : "";
  useEffect(() => {
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
      const reducedMotionTimer = setTimeout(() => setCharCount(text.length), 0);
      return () => clearTimeout(reducedMotionTimer);
    }
    let count = 0; let deleting = false; let timer: ReturnType<typeof setTimeout>;
    const tick = () => { if (!deleting && count < text.length) count += 1; else if (!deleting) deleting = true; else if (count > 0) count -= 1; else deleting = false; setCharCount(count); timer = setTimeout(tick, !deleting && count === text.length ? 1800 : deleting ? 95 : 145); };
    timer = setTimeout(tick, 380);
    return () => clearTimeout(timer);
  }, [text]);
  return <div className="hero-video-stage">
    {iframeUrl ? <iframe className="hero-video" src={iframeUrl} title="Image AutoML product video" allow="autoplay; encrypted-media; picture-in-picture" /> : directVideo ? <video className="hero-video" autoPlay muted loop playsInline preload="metadata"><source src={directVideo} />Your browser does not support embedded video.</video> : <div className="hero-video-fallback" aria-hidden="true" />}
    <div className="hero-video-shade" aria-hidden="true" />
    <div className="hero-copy-overlay"><h1 aria-label={text}><span className="hero-typewriter-text">{text.slice(0, charCount)}</span><span className="hero-type-caret" aria-hidden="true">|</span></h1></div>
  </div>;
}
