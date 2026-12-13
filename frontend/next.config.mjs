const backend = process.env.PYTHON_BACKEND_URL || "http://127.0.0.1:8000";
const desktopBuild = process.env.DESKTOP_BUILD === "1";

/** @type {import('next').NextConfig} */
const nextConfig = desktopBuild
  ? { output: "export" }
  : { async rewrites() { return [{ source: "/api/:path*", destination: `${backend}/api/:path*` }]; } };

export default nextConfig;
