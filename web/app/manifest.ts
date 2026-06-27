import type { MetadataRoute } from "next";

export default function manifest(): MetadataRoute.Manifest {
  return {
    name: "Living Stories",
    short_name: "Stories",
    description: "Text fictional characters in a branching story written for you.",
    start_url: "/",
    display: "standalone",
    background_color: "#faf7f2",
    theme_color: "#6d5ae6",
    icons: [
      { src: "/icon.svg", sizes: "any", type: "image/svg+xml", purpose: "any" },
    ],
  };
}
