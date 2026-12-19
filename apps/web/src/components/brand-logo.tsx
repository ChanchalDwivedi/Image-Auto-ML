import Image from "next/image";

type BrandLogoProps = { tagline?: boolean; collapsed?: boolean; className?: string };

export function BrandLogo({ tagline = false, collapsed = false, className = "" }: BrandLogoProps) {
  if (collapsed) return <Image className={`brand-logo-symbol ${className}`} src="/brand/standalone-symbol.svg" alt="CLASVIORA AI" width={32} height={32} />;
  const base = tagline ? "horizontal-tagline" : "horizontal";
  return <span className={`brand-logo-pair ${className}`}>
    <Image className="brand-logo brand-logo-light" src={`/brand/${base}-light.svg`} alt="CLASVIORA AI" width={190} height={60} priority={!tagline} />
    <Image className="brand-logo brand-logo-dark" src={`/brand/${base}-dark.svg`} alt="CLASVIORA AI" width={190} height={60} priority={!tagline} />
  </span>;
}
