import Image from "next/image";

const WIDTH = 357;
const HEIGHT = 480;

/** The horned mask, the only emblem of the site. Decorative: the name is always next to it. */
export function Logo({ tone, height }: { tone: "light" | "dark"; height: number }) {
  return (
    <Image
      src={`/logo-${tone}.png`}
      alt=""
      width={Math.round((height * WIDTH) / HEIGHT)}
      height={height}
    />
  );
}
