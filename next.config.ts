import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // وضع standalone للتشغيل المحلي فقط — Vercel يبني بطريقته الخاصة ويتجاهله
  output: process.env.VERCEL ? undefined : "standalone",
  typescript: {
    ignoreBuildErrors: true,
  },
  reactStrictMode: false,
};

export default nextConfig;
