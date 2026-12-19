"use client";

import { useEffect, useState } from "react";

const videoUrl = process.env.NEXT_PUBLIC_HERO_VIDEO_URL?.trim() ?? "";

export function HeroMedia({ text }: { text: string }) {
  const [charCount, setCharCount] = useState(0);

  useEffect(() => {
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
      const timer = setTimeout(() => setCharCount(text.length), 0);
      return () => clearTimeout(timer);
    }

    let count = 0;
    let deleting = false;
    let timer: ReturnType<typeof setTimeout>;
    const tick = () => {
      if (!deleting && count < text.length) count += 1;
      else if (!deleting) deleting = true;
      else if (count > 0) count -= 1;
      else deleting = false;
      setCharCount(count);
      timer = setTimeout(tick, !deleting && count === text.length ? 1800 : deleting ? 95 : 145);
    };
    timer = setTimeout(tick, 380);
    return () => clearTimeout(timer);
  }, [text]);

  return <div className="hero-video-stage">
    {videoUrl ? <video className="hero-video" autoPlay muted loop playsInline preload="auto" aria-hidden="true">
      <source src={videoUrl} />
    </video> : null}
    <div className="hero-video-shade" aria-hidden="true" />
    <div className="hero-copy-overlay"><div className="hero-type-heading" role="heading" aria-level={2} aria-label={text}><span className="hero-typewriter-text">{text.slice(0, charCount)}</span><span className="hero-type-caret" aria-hidden="true">|</span></div></div>
  </div>;
}
