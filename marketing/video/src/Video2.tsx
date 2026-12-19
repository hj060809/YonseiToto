import { AbsoluteFill, spring, useCurrentFrame, useVideoConfig } from 'remotion'
import shots from '../public/video2/manifest.json'
import { BrowserBar, Logo, Scene, Screen, Steps, paced, useRise } from './Screen'
import { C, FONT } from './theme'

// 영상 2 · 3단계 시간 채우기(커서가 표를 훑는 대로 칸이 채워짐) → 4단계 우선순위
// 레이아웃 B: 남색 배경, 가운데 정렬 흰 문구, 창은 아래 끝으로 잘려 나간다

const WIN = { x: 60, y: 316, w: 960, h: 810, bar: 46 }
const TIMES = { x: 150, y: 330, w: 1140 }
const PRIORITIES = { x: 150, y: 120, w: 1140 }
const PRIORITIES_AT = 128

// 빈 표의 맨 왼쪽 위(월 9시)에서 맨 오른쪽 아래(토 17시)까지 커서가 훑는다
const cells = shots[0].cells!
const middle = (r: { x: number; y: number; w: number; h: number }) => ({ x: r.x + r.w / 2, y: r.y + r.h / 2 })
const FROM = middle(cells[0])
const TO = middle(cells[6 * 9 - 1])

const scene: Scene = {
  dir: 'video2',
  shots,
  // 우선순위: 학생 선호도를 1위로 → 공강을 두 칸 위로
  timeline: [[0, 'times'], [100, 'painted'], [PRIORITIES_AT, 'priorities'], [154, 'moved1'], [178, 'moved2'], [200, 'moved3']],
  pages: ['priorities'],
  camera: [[0, TIMES], [PRIORITIES_AT - 1, TIMES], [PRIORITIES_AT, PRIORITIES]],
  clicks: [[120, 'painted'], [150, 'priorities'], [174, 'moved1'], [196, 'moved2'], [226, 'moved3']],
  moves: [[14, { x: 900, y: 800 }], [32, FROM], [36, FROM], [96, TO]],
  reveal: { base: 'times', full: 'painted', from: [36, FROM], to: [96, TO] },
}
export const VIDEO2_FRAMES = paced(246)

export const Video2 = () => {
  const frame = useCurrentFrame()
  const { fps } = useVideoConfig()
  const rise = useRise()
  const enter = spring({ frame: frame - 4, fps, config: { damping: 200 } })
  return (
    <AbsoluteFill style={{ background: `radial-gradient(120% 80% at 50% 0%, #0b4a94 0%, ${C.navy} 60%)`, fontFamily: FONT, letterSpacing: '-0.02em', color: '#fff' }}>
      <div style={{ position: 'absolute', top: 34, left: 0, right: 0, display: 'flex', flexDirection: 'column', alignItems: 'center', textAlign: 'center' }}>
        <span style={{ padding: '7px 15px', borderRadius: 999, background: '#fff', ...rise(0) }}><Logo size={20} /></span>
        <div style={{ marginTop: 18, ...rise(0) }}>
          <Steps changes={[[0, 3], [PRIORITIES_AT, 4]]} dark />
        </div>
        <div style={{ marginTop: 20, fontSize: 58, fontWeight: 800, lineHeight: 1.24, letterSpacing: '-0.045em', ...rise(6) }}>
          일정과 취향에 맞춰
          <br />
          <span style={{ color: C.yellow }}>시간표를 만들어요</span>
        </div>
      </div>
      <div style={{ position: 'absolute', left: WIN.x, top: WIN.y + (1 - enter) * 60, width: WIN.w, height: WIN.h, opacity: enter, borderRadius: 18, overflow: 'hidden', background: '#fff', boxShadow: '0 30px 90px rgba(0,0,0,.35)' }}>
        <BrowserBar height={WIN.bar} />
        <div style={{ position: 'absolute', top: WIN.bar, left: 0 }}>
          <Screen scene={scene} width={WIN.w} height={WIN.h - WIN.bar} />
        </div>
      </div>
    </AbsoluteFill>
  )
}
