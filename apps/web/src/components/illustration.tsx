import Image from "next/image";

type IllustrationProps = {
  src: string;
  alt?: string;
  className?: string;
  width?: number;
  height?: number;
  loading?: "eager" | "lazy";
};

/** Shared optimized image wrapper for local illustrations and uploaded previews. */
export function Illustration({ src, alt = "", className, width = 640, height = 480, loading }: IllustrationProps) {
  return <Image src={src} alt={alt} width={width} height={height} className={["illustration-image", className].filter(Boolean).join(" ")} loading={loading} unoptimized={src.startsWith("blob:")} />;
}
