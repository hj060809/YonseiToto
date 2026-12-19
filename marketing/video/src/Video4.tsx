import { AbsoluteFill, spring, useCurrentFrame, useVideoConfig } from 'remotion'
import shots from '../public/video4/manifest.json'
import { BrowserBar, Logo, Scene, Screen, Steps, paced, useRise } from './Screen'
import { C, FONT } from './theme'

// 영상 4 · 후보 1안 고치기 → 마일리지 배분 (자료구조를 12점으로 낮춰 보고, 추천대로 돌려 저장)
// 레이아웃 D: 창이 위, 단계 표시와 문구가 아래. 노란 밑줄

const WIN = { x: 40, y: 40, w: 1000, h: 724, bar: 46 }
const RESULTS = { x: 150, y: 250, w: 1140 }
const EDITOR = { x: 150, y: 300, w: 1140 }
const LOADING = { x: 150, y: 0, w: 1140 }
const MILEAGE = { x: 150, y: 125, w: 1140 }

const scene: Scene = {
  dir: 'video4',
  shots,
  timeline: [[0, 'results'], [48, 'editor'], [88, 'loading'], [130, 'mileage'], [160, 'selected'], [186, 'hover'], [202, 'lowered'], [260, 'restored'], [288, 'saved']],
  pages: ['editor', 'loading', 'mileage'],
  camera: [[0, RESULTS], [47, RESULTS], [48, EDITOR], [87, EDITOR], [88, LOADING], [129, LOADING], [130, MILEAGE]],
  // 곡선 12점 자리에 마우스를 올려 두었다가(hover) 누른다
  clicks: [[40, 'results'], [80, 'editor'], [156, 'mileage'], [200, 'hover'], [256, 'lowered'], [284, 'restored']],
  moves: [[14, { x: 900, y: 700 }], [104, { x: 760, y: 420 }], [186, 'selected']],
  spin: { name: 'loading', at: { x: 720, y: 327 } },
}
export const VIDEO4_FRAMES = paced(330)

export const Video4 = () => {
  const frame = useCurrentFrame()
  const { fps } = useVideoConfig()
  const rise = useRise()
  const enter = spring({ frame, fps, config: { damping: 200 } })
  return (
    <AbsoluteFill style={{ background: '#fff', fontFamily: FONT, letterSpacing: '-0.02em', color: C.ink }}>
      <div style={{ position: 'absolute', left: 0, right: 0, top: 0, height: 520, background: C.soft }} />
      <div style={{ position: 'absolute', left: WIN.x, top: WIN.y + (1 - enter) * 40, width: WIN.w, height: WIN.h, opacity: enter, borderRadius: 18, overflow: 'hidden', background: '#fff', border: `1px solid ${C.line}`, boxShadow: '0 30px 80px rgba(0,40,90,.18)' }}>
        <BrowserBar height={WIN.bar} />
        <div style={{ position: 'absolute', top: WIN.bar, left: 0 }}>
          <Screen scene={scene} width={WIN.w} height={WIN.h - WIN.bar} />
        </div>
      </div>
      <div style={{ position: 'absolute', left: 64, right: 64, top: 808 }}>
        <div style={rise(4)}>
          <Steps changes={[[0, 5], [130, 6]]} />
        </div>
        <div style={{ marginTop: 12, fontSize: 54, fontWeight: 800, lineHeight: 1.2, letterSpacing: '-0.045em', ...rise(10) }}>
          몇 점 걸지,{' '}
          <span style={{ background: `linear-gradient(transparent 62%, ${C.yellow} 62%)` }}>합격 확률 보며</span> 정해요
        </div>
        <div style={{ marginTop: 14, fontSize: 25, color: C.muted, ...rise(14) }}>지난 6학기 마일리지 기록으로 학습한 모델이 계산해요</div>
      </div>
      <div style={{ position: 'absolute', right: 64, bottom: 44, ...rise(14) }}>
        <Logo size={26} />
      </div>
    </AbsoluteFill>
  )
}
