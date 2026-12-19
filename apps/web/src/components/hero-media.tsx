const videoUrl = process.env.NEXT_PUBLIC_HERO_VIDEO_URL?.trim() ?? "";

export function HeroMedia() {
  return <div className="hero-video-stage">
    {videoUrl ? <video className="hero-video" controls preload="metadata" playsInline>
      <source src={videoUrl} />
      Your browser does not support embedded video.
    </video> : <div className="hero-video-fallback" aria-hidden="true" />}
  </div>;
}
