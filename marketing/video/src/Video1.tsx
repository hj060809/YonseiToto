import { AbsoluteFill, spring, useCurrentFrame, useVideoConfig } from 'remotion'
import shots from '../public/video1/manifest.json'
import { BrowserBar, Logo, Scene, Screen, Steps, paced, useRise } from './Screen'
import { C, FONT } from './theme'

// 영상 1 · 메인 → 1단계 이번 학기 정보 → 2단계 과목 고르기
// 레이아웃 A: 밝은 배경, 위에 단계 표시와 문구, 아래 브라우저 창

const WIN = { x: 48, y: 300, w: 984, h: 732, bar: 46 }
const MAIN = { x: 0, y: 0, w: 1440 }
const SEMESTER = { x: 150, y: 130, w: 1140 }
const COURSES = { x: 150, y: 330, w: 1140 }
const COURSES_DOWN = { x: 150, y: 560, w: 1140 }
const COURSES_AT = 172

const scene: Scene = {
  dir: 'video1',
  shots,
  // 학년은 프로필 학년(2)이 미리 골라져 있다. 학점·과목 이름은 한 글자씩 적힌다
  timeline: [
    [0, 'main'], [44, 'semester'], [66, 'graduate'],
    [86, 'earned0'], [92, 'earned1'], [97, 'earned2'],
    [116, 'prev0'], [122, 'prev1'], [127, 'prev2'], [146, 'allowed'],
    [COURSES_AT, 'courses'], [196, 'search0'], [201, 'search1'], [206, 'search2'], [211, 'search3'], [216, 'search4'],
    [238, 'added1'], [260, 'added2'], [280, 'added3'], [302, 'must'],
  ],
  pages: ['semester', 'courses'],
  camera: [
    [0, MAIN], [43, MAIN], [44, SEMESTER], [COURSES_AT - 1, SEMESTER], [COURSES_AT, COURSES], [300, COURSES], [312, COURSES_DOWN],
  ],
  clicks: [
    [36, 'main'], [62, 'semester'], [82, 'graduate'], [112, 'earned2'], [142, 'prev2'], [164, 'allowed'],
    [192, 'courses'], [234, 'search4'], [256, 'added1'], [276, 'added2'], [298, 'added3'], [322, 'must'],
  ],
  // 적는 동안은 커서가 그 칸에 머문다 (graduate·earned2·courses 의 누를 곳 = 적을 칸)
  moves: [[14, { x: 700, y: 650 }], [97, 'graduate'], [127, 'earned2'], [216, 'courses']],
}
export const VIDEO1_FRAMES = paced(342)

export const Video1 = () => {
  const frame = useCurrentFrame()
  const { fps } = useVideoConfig()
  const enter = spring({ frame, fps, config: { damping: 200 } })
  return (
    <AbsoluteFill style={{ background: C.soft, fontFamily: FONT, letterSpacing: '-0.02em', color: C.ink }}>
      <Copy />
      <div style={{ position: 'absolute', left: WIN.x, top: WIN.y + (1 - enter) * 50, width: WIN.w, height: WIN.h, opacity: enter, borderRadius: 18, overflow: 'hidden', background: '#fff', border: `1px solid ${C.line}`, boxShadow: '0 30px 80px rgba(0,40,90,.18)' }}>
        <BrowserBar height={WIN.bar} />
        <div style={{ position: 'absolute', top: WIN.bar, left: 0 }}>
          <Screen scene={scene} width={WIN.w} height={WIN.h - WIN.bar} />
        </div>
      </div>
    </AbsoluteFill>
  )
}

const Copy = () => {
  const rise = useRise()
  return (
    <div style={{ position: 'absolute', left: 72, top: 56, right: 72 }}>
      <div style={rise(0)}>
        <Steps changes={[[0, 1], [COURSES_AT, 2]]} />
      </div>
      <div style={{ position: 'absolute', right: 0, top: 84, ...rise(0) }}>
        <Logo />
      </div>
      <div style={{ marginTop: 30, fontSize: 56, fontWeight: 800, lineHeight: 1.25, letterSpacing: '-0.045em', ...rise(6) }}>
        학년·학점 몇 칸 채우고
        <br />
        <span style={{ color: C.blue }}>듣고 싶은 과목만 담으세요</span>
      </div>
    </div>
  )
}
