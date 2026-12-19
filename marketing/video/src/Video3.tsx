import { AbsoluteFill } from 'remotion'
import shots from '../public/video3/manifest.json'
import { Logo, Scene, Screen, Steps, paced, useRise } from './Screen'
import { C, FONT } from './theme'

// 영상 3 · 시간표 만들기 → 찾는 중 → 시간표 후보 1·2안 → 2안 과목 직접 바꾸기
// 레이아웃 C: 위에 단계 표시와 문구, 아래는 화면이 좌우 끝까지 꽉 찬다 (창 틀 없음)

const TOP = 250 // 화면이 시작하는 높이
const PRIORITIES = { x: 100, y: 120, w: 1240 }
const LOADING = { x: 100, y: 0, w: 1240 }
const RESULTS = { x: 100, y: 0, w: 1240 }
const EDITOR_AT = 184

// 고치기 화면: 오른쪽 목록과 시간표가 다 보이게
const EDITOR = { x: 100, y: 100, w: 1240 }

const scene: Scene = {
  dir: 'video3',
  shots,
  timeline: [
    [0, 'priorities'], [48, 'loading'], [100, 'results1'], [144, 'results2'],
    // 2안 고치기: 과목 하나 빼고, 건강심리학을 찾아(한 글자씩) 분반을 골라 더한다
    [EDITOR_AT, 'editor'], [210, 'removed'], [232, 'adding'], [238, 'search1'], [243, 'search2'], [248, 'search3'], [253, 'search4'],
    [276, 'picked'], [304, 'added'],
  ],
  pages: ['loading', 'results1', 'editor'],
  slides: ['results1', 'results2'],
  camera: [[0, PRIORITIES], [47, PRIORITIES], [48, LOADING], [99, LOADING], [100, RESULTS], [EDITOR_AT - 1, RESULTS], [EDITOR_AT, EDITOR]],
  clicks: [[40, 'priorities'], [140, 'results1'], [176, 'results2'], [206, 'editor'], [228, 'removed'], [272, 'search4'], [300, 'picked']],
  // 찾는 말을 적는 동안 커서는 '과목 더하기'를 누른 자리에 머문다
  moves: [[14, { x: 700, y: 650 }], [70, { x: 840, y: 560 }], [253, 'removed'], [330, { x: 820, y: 700 }]],
  spin: { name: 'loading', at: { x: 720, y: 394 } },
}
export const VIDEO3_FRAMES = paced(340)

export const Video3 = () => {
  const rise = useRise()
  return (
    <AbsoluteFill style={{ background: C.soft, fontFamily: FONT, letterSpacing: '-0.02em', color: C.ink }}>
      <div style={{ position: 'absolute', left: 72, right: 72, top: 50 }}>
        <div style={rise(0)}>
          <Steps changes={[[0, 4], [48, 5]]} />
        </div>
        <div style={{ marginTop: 24, fontSize: 50, fontWeight: 800, lineHeight: 1.2, letterSpacing: '-0.045em', ...rise(6) }}>
          누르면 바로, <span style={{ color: C.blue }}>조건에 맞춘 시간표 후보</span>
        </div>
        <div style={{ marginTop: 14, display: 'flex', justifyContent: 'space-between', alignItems: 'center', ...rise(10) }}>
          <span style={{ fontSize: 25, color: C.muted }}>남는 학점은 연픽이 전공과 교양으로 채워요</span>
          <Logo size={24} />
        </div>
      </div>
      <div style={{ position: 'absolute', left: 0, top: TOP, borderTop: `1px solid ${C.line}`, boxShadow: '0 -18px 50px rgba(0,40,90,.10)' }}>
        <Screen scene={scene} width={1080} height={1080 - TOP} />
      </div>
    </AbsoluteFill>
  )
}
