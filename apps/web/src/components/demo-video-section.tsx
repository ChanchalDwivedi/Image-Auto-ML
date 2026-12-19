const videoUrl = process.env.NEXT_PUBLIC_DEMO_VIDEO_URL?.trim() ?? "";

export function DemoVideoSection() {
  return <section id="demo" className="section section-anchor demo-video-section">
    <div className="container remote-demo-layout">
      <div className="remote-demo-panel">
        {videoUrl ? <video className="remote-demo-frame" controls preload="metadata" playsInline>
          <source src={videoUrl} />
          Your browser does not support embedded video.
        </video> : <div className="remote-demo-empty" aria-hidden="true" />}
      </div>
    </div>
  </section>;
}
