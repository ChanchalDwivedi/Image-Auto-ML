const videoUrl = "/media/hero-section.mp4";

export function HeroMedia() {
  return <div className="hero-video-stage">
    <video className="hero-video" autoPlay muted loop playsInline preload="auto" aria-hidden="true">
      <source src={videoUrl} />
    </video>
  </div>;
}
