import { Easing, Img, interpolate, interpolateColors, spring, staticFile, useCurrentFrame, useVideoConfig } from 'remotion'
import { C } from './theme'

// 실제 연픽 화면(capture/*.mjs 로 찍은 페이지 세로 전체 캡처)을 카메라로 비추고,
// 마우스 커서가 누를 곳으로 움직인다. 좌표는 모두 페이지 CSS px (폭 1440)

export type Pt = { x: number; y: number }
export type Rect = { x: number; y: number; w: number; h: number }
export type Shot = {
  file: string
  name: string
  height: number
  /** 다음에 누를 곳의 가운데 */
  at: Pt | null
  /** 누를 곳의 상자와 둥근 정도 (CSS border-radius) */
  box?: Rect & { r: string }
  /** 누를 곳에 마우스를 올린 화면 */
  hover?: string
  /** 칸 위치 (영상 2 의 시간표) */
  cells?: Rect[]
  /** 시간표 후보 카드 자리 (영상 3) */
  card?: Rect
}
/** 카메라: 페이지의 (x, y) 를 왼쪽 위에 두고, 폭 w 만큼 보인다 */
export type Cam = { x: number; y: number; w: number }
/** 화면 이름(그 화면에서 누를 곳) 또는 좌표 */
type Target = string | Pt

export type Scene = {
  dir: string
  shots: Shot[]
  /** [프레임, 화면 이름]: 이 프레임부터 이 화면 */
  timeline: [number, string][]
  /** 페이지가 바뀌는 화면 (조금 길게 겹쳐 바꾼다) */
  pages: string[]
  /** [프레임, 카메라]. 1프레임 차이로 붙여 두면 컷 */
  camera: [number, Cam][]
  /** [프레임, 곳]: 누르기. 12프레임 전에 도착해 마우스를 올리고(hover), 누르고, 2프레임 뒤 떠난다 */
  clicks: [number, Target][]
  /** [프레임, 곳]: 누르지 않고 지나가는 곳 */
  moves: [number, Target][]
  /** 이 화면에서는 돌아가는 로딩 표시를 겹친다 */
  spin?: { name: string; at: Pt }
  /** 빈 화면(base) 위에, 커서가 from → to 로 훑는 대로 다 칠한 화면(full)의 칸을 드러낸다 */
  reveal?: { base: string; full: string; from: [number, Pt]; to: [number, Pt] }
  /** 이 화면들 사이는 후보 카드가 옆으로 밀려 넘어간다 */
  slides?: string[]
}

const clamp = { extrapolateLeft: 'clamp', extrapolateRight: 'clamp' } as const

// 장면 시간: 장면 설정의 프레임 수는 이 속도(0.6배)로 늘려 보인다
const PACE = 1 / 0.6
export const useSceneFrame = () => useCurrentFrame() / PACE
/** 장면 프레임 수 → 영상 프레임 수 */
export const paced = (frames: number) => Math.round(frames * PACE)
const ease = { ...clamp, easing: Easing.inOut(Easing.cubic) }

const ARRIVE = 12 // 누르기 몇 프레임 전에 도착하나
const PRESS = 8 // 눌림 표시 길이
const SLIDE = 12 // 후보 카드가 넘어가는 길이

const camAt = (scene: Scene, frame: number): Cam => {
  // 1프레임 차이로 붙은 두 키프레임은 컷: 사이(소수 프레임)를 보간하지 않고 앞 카메라를 유지한다
  const cut = scene.camera.find(([f], i) => {
    const next = scene.camera[i + 1]
    return next && next[0] - f <= 1 && frame >= f && frame < next[0]
  })
  if (cut) return cut[1]
  const fs = scene.camera.map((c) => c[0])
  const k = (key: keyof Cam) => interpolate(frame, fs, scene.camera.map((c) => c[1][key]), ease)
  return { x: k('x'), y: k('y'), w: k('w') }
}

/** width×height 크기의 화면. 바깥 틀(창, 배경)은 영상마다 다르다 */
export const Screen = ({ scene, width, height }: { scene: Scene; width: number; height: number }) => {
  const frame = useSceneFrame()
  const shot = (name: string) => scene.shots.find((s) => s.name === name) as Shot
  const src = (file: string) => staticFile(`${scene.dir}/${file}`)
  const i = Math.max(0, scene.timeline.findLastIndex(([f]) => frame >= f))
  const [since, name] = scene.timeline[i]
  const prev = i > 0 ? scene.timeline[i - 1][1] : name
  const page = scene.pages.includes(name)
  const sliding = scene.slides?.includes(name) && scene.slides.includes(prev) && prev !== name
  const fade = sliding ? 1 : interpolate(frame - since, [0, page ? 8 : 3], [0, 1], clamp)
  const cam = camAt(scene, frame)
  const s = width / cam.w
  // 페이지가 바뀔 때 앞 화면은 바뀌기 전 카메라로 둔다
  const prevCam = page ? camAt(scene, since - 1) : cam

  // 화면 n 에서 누르는 곳: 마우스를 올린 화면(hover)이 얼마나 보이나, 눌림 표시는 몇 프레임째인가.
  // 앞 화면(at = 넘어가던 순간)은 그때 hover 상태를 그대로 둔다
  const hoverOf = (n: string, at: number) => {
    const c = scene.clicks.find(([f, t]) => t === n && at >= f - ARRIVE + 2 && at < f + 6)
    return c && shot(n).hover ? interpolate(at, [c[0] - ARRIVE + 2, c[0] - ARRIVE + 5], [0, 1], clamp) : 0
  }
  const pressOf = (n: string) => scene.clicks.map(([f, t]) => [frame - f, t] as const).find(([d, t]) => t === n && d >= 0 && d < PRESS)?.[0]

  const layer = (n: string, c: Cam, at: number, extra?: React.ReactNode) => {
    const cs = width / c.w
    const h = hoverOf(n, at)
    const d = pressOf(n)
    const box = shot(n).box
    return (
      <Page src={src(shot(n).file)} cam={c} width={width} spin={scene.spin?.name === n ? scene.spin.at : undefined}>
        {h > 0 && <div style={{ position: 'absolute', inset: 0, opacity: h }}><Img src={src(shot(n).hover!)} style={{ position: 'absolute', left: -c.x * cs, top: -c.y * cs, width: 1440 * cs }} /></div>}
        {extra}
        {d !== undefined && box && <Press box={box} d={d} cam={c} s={cs} />}
      </Page>
    )
  }
  const crop = (file: string, rect: Rect, dx = 0, opacity = 1) => <Crop key={`${file}${rect.x},${rect.y}`} src={src(file)} rect={rect} cam={cam} s={s} dx={dx} opacity={opacity} />

  // 영상 2: 훑는 대로 칸 드러내기
  let reveal: React.ReactNode = null
  if (scene.reveal && name === scene.reveal.base) {
    const { full, from, to } = scene.reveal
    const p = interpolate(frame, [from[0], to[0]], [0, 1], clamp)
    const d = { x: to[1].x - from[1].x, y: to[1].y - from[1].y }
    const len = d.x * d.x + d.y * d.y
    reveal = (shot(scene.reveal.base).cells ?? []).map((cell) => {
      const at = ((cell.x + cell.w / 2 - from[1].x) * d.x + (cell.y + cell.h / 2 - from[1].y) * d.y) / len
      return crop(shot(full).file, cell, 0, interpolate(p, [at - 0.02, at + 0.03], [0, 1], clamp))
    })
  }
  // 영상 3: 앞 후보는 왼쪽으로 나가고 새 후보가 오른쪽에서 들어온다
  let slide: React.ReactNode = null
  const card = shot(name).card
  if (sliding && card) {
    const p = interpolate(frame - since, [0, SLIDE], [0, 1], ease)
    if (p < 1) slide = [
      <div key="bg" style={{ position: 'absolute', left: (card.x - cam.x) * s, top: (card.y - cam.y) * s, width: card.w * s, height: card.h * s, background: '#fff' }} />,
      crop(shot(prev).file, card, -p * card.w),
      crop(shot(name).file, card, (1 - p) * card.w),
    ]
  }

  return (
    <div style={{ position: 'absolute', inset: 0, width, height, overflow: 'hidden', background: '#fff' }}>
      {layer(prev, prevCam, since)}
      <div style={{ position: 'absolute', inset: 0, opacity: fade }}>
        {layer(name, cam, frame, (
          <>
            {reveal}
            {slide}
          </>
        ))}
      </div>
      <Cursor scene={scene} width={width} />
    </div>
  )
}

/** 페이지 rect 자리에, 그림을 dx 만큼 옆으로 옮겨 보인다 */
const Crop = ({ src, rect, cam, s, dx, opacity }: { src: string; rect: Rect; cam: Cam; s: number; dx: number; opacity: number }) => (
  <div style={{ position: 'absolute', left: (rect.x - cam.x) * s, top: (rect.y - cam.y) * s, width: rect.w * s, height: rect.h * s, overflow: 'hidden', opacity }}>
    <Img src={src} style={{ position: 'absolute', left: (dx - rect.x) * s, top: -rect.y * s, width: 1440 * s }} />
  </div>
)

/** 누르는 순간: 버튼 모양대로 어두워졌다 돌아온다 */
const Press = ({ box, d, cam, s }: { box: Rect & { r: string }; d: number; cam: Cam; s: number }) => (
  <div
    style={{
      position: 'absolute', left: (box.x - cam.x) * s, top: (box.y - cam.y) * s, width: box.w * s, height: box.h * s,
      borderRadius: Math.min(parseFloat(box.r) || 0, box.h / 2) * s,
      background: '#000', opacity: 0.16 * (1 - d / PRESS), transform: `scale(${d < 3 ? 0.97 : 1})`,
    }}
  />
)

// 메뉴바: 위에 붙어 있고(높이 65), 확대하면 양 끝이 잘려서 왼쪽(로고·메뉴)과 오른쪽(검색·버튼)을 화면 양 끝에 붙인다
const HEADER = 65
const HEADER_LEFT = 640
const HEADER_RIGHT = 1060

const Page = ({ src, cam, width, spin, children }: { src: string; cam: Cam; width: number; spin?: Pt; children?: React.ReactNode }) => {
  const frame = useCurrentFrame()
  const s = width / cam.w
  const img = (left: number, top: number) => <Img src={src} style={{ position: 'absolute', left: left * s, top: top * s, width: 1440 * s }} />
  const strip = (side: 'left' | 'right', w: number, left: number) => (
    <div style={{ position: 'absolute', top: 0, [side]: 0, width: w * s, height: HEADER * s, overflow: 'hidden' }}>{img(left, 0)}</div>
  )
  return (
    <div style={{ position: 'absolute', inset: 0, background: '#fff' }}>
      {img(-cam.x, -cam.y)}
      {children}
      {spin && (
        // 캡처 속 로딩 표시(지름 40) 위에 같은 모양으로 돌아가는 것을 겹친다
        <div style={{ position: 'absolute', left: (spin.x - cam.x - 23) * s, top: (spin.y - cam.y - 23) * s, width: 46 * s, height: 46 * s, borderRadius: '50%', background: '#fff', display: 'grid', placeItems: 'center' }}>
          <div style={{ width: 40 * s, height: 40 * s, boxSizing: 'border-box', borderRadius: '50%', border: `${4 * s}px solid #e8eef7`, borderTopColor: C.navy, transform: `rotate(${frame * 12}deg)` }} />
        </div>
      )}
      <div style={{ position: 'absolute', left: 0, top: 0, right: 0, height: HEADER * s, background: '#fff', borderBottom: `1px solid ${C.line}` }}>
        {strip('left', HEADER_LEFT, 0)}
        {strip('right', 1440 - HEADER_RIGHT, -HEADER_RIGHT)}
      </div>
    </div>
  )
}

/** 마우스 커서: 정한 곳들을 지나고, 누를 때 물결이 퍼진다 */
const Cursor = ({ scene, width }: { scene: Scene; width: number }) => {
  const frame = useSceneFrame()
  const pt = (t: Target) => (typeof t === 'string' ? (scene.shots.find((s) => s.name === t)?.at as Pt) : t)
  // 멈추는 곳마다 그때 카메라로 화면 위치를 정하고 그 사이를 잇는다 (카메라가 컷으로 바뀌어도 커서는 튀지 않는다)
  const stops = [...scene.moves, ...scene.clicks.flatMap(([f, t]) => [[f - ARRIVE, t], [f + 2, t]] as [number, Target][])]
    .sort((a, b) => a[0] - b[0])
    .map(([f, t]) => {
      const p = pt(t)
      const c = camAt(scene, f)
      return [f, { x: (p.x - c.x) * (width / c.w), y: (p.y - c.y) * (width / c.w) }] as const
    })
  const pos = (k: 'x' | 'y') => interpolate(frame, stops.map((s) => s[0]), stops.map((s) => s[1][k]), { ...clamp, easing: Easing.inOut(Easing.quad) })
  const x = pos('x')
  const y = pos('y')
  const opacity = interpolate(frame, [stops[0][0] - 8, stops[0][0]], [0, 1], clamp)
  const tap = scene.clicks.map(([f]) => frame - f).find((d) => d >= 0 && d < 14)
  return (
    <>
      {tap !== undefined && (
        <div style={{ position: 'absolute', left: x - 14 - tap * 2.5, top: y - 14 - tap * 2.5, width: 28 + tap * 5, height: 28 + tap * 5, borderRadius: '50%', background: 'rgba(31,79,216,.18)', border: `2px solid ${C.blue}`, opacity: 1 - tap / 14 }} />
      )}
      <svg width="30" height="36" viewBox="0 0 30 36" style={{ position: 'absolute', left: x - 4, top: y - 2, opacity, transform: `scale(${tap !== undefined && tap < 4 ? 0.88 : 1})`, transformOrigin: '4px 2px', filter: 'drop-shadow(0 3px 4px rgba(0,0,0,.25))' }}>
        <path d="M4 2 L4 28 L11 22 L16 33 L21 31 L16 20 L25 20 Z" fill="#111827" stroke="#fff" strokeWidth="2" strokeLinejoin="round" />
      </svg>
    </>
  )
}

/** 브라우저 창 위쪽 막대 */
export const BrowserBar = ({ height = 46 }: { height?: number }) => (
  <div style={{ height, display: 'flex', alignItems: 'center', gap: 8, padding: '0 18px', background: '#eef1f5', borderBottom: `1px solid ${C.line}` }}>
    {['#ff5f57', '#febc2e', '#28c840'].map((c) => (
      <span key={c} style={{ width: 13, height: 13, borderRadius: '50%', background: c }} />
    ))}
    <div style={{ marginLeft: 18, flex: 1, maxWidth: 560, height: 28, borderRadius: 8, background: '#fff', display: 'flex', alignItems: 'center', padding: '0 14px', fontSize: 15, color: C.muted }}>
      yonpick.duckdns.org
    </div>
  </div>
)

/** delay 프레임 뒤 아래에서 떠오른다 */
export const useRise = () => {
  const frame = useCurrentFrame()
  const { fps } = useVideoConfig()
  return (delay: number) => {
    const p = spring({ frame: frame - delay, fps, config: { damping: 200 } })
    return { opacity: p, transform: `translateY(${(1 - p) * 20}px)` }
  }
}

const STEPS = ['이번 학기 정보', '과목 고르기', '시간 고르기', '우선순위', '시간표', '마일리지']

/** 6단계 진행 표시. changes: [장면 프레임, 지금 단계(1~6)] */
export const Steps = ({ changes, dark = false }: { changes: [number, number][]; dark?: boolean }) => {
  const frame = useSceneFrame()
  const i = Math.max(0, changes.findLastIndex(([f]) => frame >= f))
  const now = changes[i][1]
  const before = i > 0 ? changes[i - 1][1] : now
  const t = interpolate(frame - changes[i][0], [0, 6], [0, 1], clamp)
  const on = (n: number) => (n === now ? (now === before ? 1 : t) : n === before ? 1 - t : 0)
  const accent = dark ? C.yellow : C.blue
  const idle = dark ? 'rgba(255,255,255,.42)' : '#a0a8b6'
  return (
    <div style={{ display: 'flex', alignItems: 'center', gap: 10, fontSize: 19, fontWeight: 700, whiteSpace: 'nowrap' }}>
      {STEPS.map((label, k) => {
        const p = on(k + 1)
        const color = interpolateColors(p, [0, 1], [idle, accent])
        return (
          <span key={label} style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
            {k > 0 && <span style={{ width: 16, height: 2, background: idle, opacity: 0.6 }} />}
            <span style={{ display: 'flex', alignItems: 'center', gap: 7, color }}>
              <span style={{ width: 28, height: 28, borderRadius: '50%', display: 'grid', placeItems: 'center', fontSize: 15, background: color, color: dark ? C.navy : '#fff' }}>{k + 1}</span>
              {label}
            </span>
          </span>
        )
      })}
    </div>
  )
}

export const Logo = ({ size = 26, color = C.navy }: { size?: number; color?: string }) => (
  <span style={{ display: 'flex', alignItems: 'center', gap: size * 0.38, fontSize: size, fontWeight: 800, color }}>
    <Img src={staticFile('logo_mark.png')} style={{ height: size }} />
    연픽
  </span>
)
