/** @type {import('next').NextConfig} */
const backendUrl = process.env.BACKEND_URL || 'http://localhost:8003';

const nextConfig = {
  async rewrites() {
    return [
      {
        // 后端路由挂载在根路径（无 /api 前缀），此处去掉前缀后转发
        source: '/api/:path*',
        destination: `${backendUrl}/:path*`,
      },
    ];
  },
  typescript: {
    // 开源前关闭豁免：CI 已执行 tsc --noEmit，构建期也应显式失败
    ignoreBuildErrors: false,
  },
};

export default nextConfig;
