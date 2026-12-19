import { AbsoluteFill, Img, staticFile } from 'remotion'
import { C, FONT } from './theme'

// 링크 미리보기 이미지 (1200×630). 서비스 메인 화면 첫 칸과 같은 모양:
// 왼쪽에 소개 한 줄·큰 문구·설명(apps/frontend/app/page.tsx 와 같은 글), 오른쪽에 실제 메인 화면의 시간표 그림

// 메인 화면 글자색 (apps/frontend/app/globals.css)
const INK = '#1c2433'
const MUTED = '#5b6475'
const BLUE = '#4a8fe0'

// 실제 메인 화면(video1/01_main.png, 페이지 CSS px 1440 폭)에서 시간표 그림이 있는 곳
const CROP = { x: 730, y: 140, w: 610, h: 445 }
const BOARD_W = 520

export const OgImage = () => {
  const s = BOARD_W / CROP.w
  return (
    <AbsoluteFill style={{ background: '#fff', fontFamily: FONT, letterSpacing: '-0.03em', color: INK }}>
      <div style={{ position: 'absolute', left: 80, top: 64, display: 'flex', alignItems: 'center', gap: 12 }}>
        <Img src={staticFile('logo_mark.png')} style={{ height: 34 }} />
        <span style={{ fontSize: 34, fontWeight: 900, letterSpacing: '-0.06em', color: C.navy }}>연픽</span>
      </div>

      <div style={{ position: 'absolute', left: 80, top: 170 }}>
        <div style={{ fontSize: 26, fontWeight: 600, color: C.navy }}>연세대 마일리지 수강신청 도우미</div>
        <div style={{ marginTop: 18, fontSize: 84, fontWeight: 800, lineHeight: 1.15, letterSpacing: '-0.04em' }}>
          베팅 고민,
          <br />
          이젠 <span style={{ color: BLUE }}>연픽</span>으로
        </div>
        <div style={{ marginTop: 26, fontSize: 24, lineHeight: 1.6, color: MUTED }}>
          취향에 맞춘 시간표 여러 안과,
          <br />
          안마다 마일리지를 어떻게 나눠 걸지 함께 추천해요.
        </div>
      </div>

      <div style={{ position: 'absolute', right: 64, top: (630 - CROP.h * s) / 2, width: BOARD_W, height: CROP.h * s, overflow: 'hidden' }}>
        <Img src={staticFile('video1/01_main.png')} style={{ position: 'absolute', left: -CROP.x * s, top: -CROP.y * s, width: 1440 * s }} />
      </div>
    </AbsoluteFill>
  )
}
