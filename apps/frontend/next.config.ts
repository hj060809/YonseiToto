import path from 'node:path'
import type { NextConfig } from 'next'

const nextConfig: NextConfig = {
  output: 'standalone',
  // 모노레포 루트. standalone 출력이 apps/frontend/server.js 경로가 되도록 고정
  outputFileTracingRoot: path.join(__dirname, '../../'),
}

export default nextConfig
