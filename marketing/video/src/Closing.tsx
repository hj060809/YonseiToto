import { AbsoluteFill, Img, staticFile } from 'remotion'
import { C, FONT } from './theme'

// 인스타그램 게시물 마지막 장 (1080×1080 한 장): 데모 버전 써 보라는 안내
// 위: 흰 로고와 한 줄 소개, 두 줄 문구(노란 밑줄)와 설명 / 아래: 주소창에 서비스 주소가 적힌 브라우저 창과 실제 시간표 후보 화면, 모서리에 노란 스티커

const PAD = 72

// 실제 시간표 후보 화면(video3/03_results1.png, 페이지 CSS px 1440 폭)에서 잘라 쓸 곳: 안 탭과 1안 카드
const CROP = { x: 150, y: 250, w: 1140 }
const WIN = { left: PAD, top: 530, width: 1080 - PAD * 2 }

export const Closing = () => (
  <AbsoluteFill style={{ background: C.navy, fontFamily: FONT, letterSpacing: '-0.03em', color: '#fff', overflow: 'hidden' }}>
    <Backdrop />
    {/* 로고: 남색 바탕 위라 표시를 흰색 한 빛깔로 */}
    <div style={{ position: 'absolute', left: PAD, top: PAD, display: 'flex', alignItems: 'center', gap: 14 }}>
      <Img src={staticFile('logo_mark.png')} style={{ height: 44, filter: 'brightness(0) invert(1)' }} />
      <span style={{ fontSize: 42, fontWeight: 900, letterSpacing: '-0.06em' }}>연픽</span>
    </div>
    <div style={{ position: 'absolute', right: PAD, top: PAD + 12, fontSize: 26, fontWeight: 600, color: 'rgba(255,255,255,.6)' }}>연세대 마일리지 수강신청 도우미</div>

    {/* 문구: 윗줄은 작고 옅게, 아랫줄은 크게 + 노란 붓질 밑줄 */}
    <div style={{ position: 'absolute', left: PAD, top: 165 }}>
      <div style={{ fontSize: 54, fontWeight: 700, letterSpacing: '-0.04em', color: 'rgba(255,255,255,.75)' }}>다음 학기 시간표,</div>
      <div style={{ position: 'relative', display: 'inline-block', marginTop: 6, fontSize: 98, fontWeight: 900, lineHeight: 1.1, letterSpacing: '-0.055em' }}>
        <svg viewBox="0 0 100 20" preserveAspectRatio="none" style={{ position: 'absolute', left: -6, right: -10, bottom: -18, width: 'calc(100% + 16px)', height: 34 }}>
          <path d="M2 13 C 25 6, 55 5, 98 9" fill="none" stroke={C.yellow} strokeWidth={5} strokeLinecap="round" />
        </svg>
        <span style={{ position: 'relative' }}>연픽에서 시작하세요</span>
      </div>
      {/* 메인 화면 소개 문구 */}
      <div style={{ marginTop: 34, fontSize: 28, fontWeight: 500, lineHeight: 1.5, color: 'rgba(255,255,255,.75)' }}>
        취향에 맞춘 시간표 여러 안과
        <br />
        마일리지를 어떻게 나눠 걸지 함께 추천해요
      </div>
    </div>

    <Browser />
    {/* 표지와 같은 노란 스티커: 브라우저 창 오른쪽 위 모서리에 걸친다 */}
    <div style={{ position: 'absolute', right: 52, top: 470, transform: 'rotate(7deg)', padding: '16px 28px', borderRadius: 20, background: C.yellow, border: `4px solid ${C.ink}`, boxShadow: `7px 7px 0 ${C.ink}`, color: C.ink, fontSize: 38, fontWeight: 900, letterSpacing: '-0.05em' }}>
      데모 버전 출시!
    </div>
  </AbsoluteFill>
)

/** 배경: 오른쪽 위가 밝은 파란 빛 남색 + 그보다 짙은 빛깔로 크게 깐 로고 표시. 오른쪽 가장자리에 걸쳐 잘린다 */
const Backdrop = () => (
  <AbsoluteFill style={{ background: 'radial-gradient(circle at 78% 22%, #1d4fb8 0%, #003876 55%, #002550 100%)' }}>
    <Img src={staticFile('logo_mark.png')} style={{ position: 'absolute', left: 380, top: 40, height: 760, opacity: 0.14, filter: 'brightness(0)' }} />
  </AbsoluteFill>
)

/** 주소창에 서비스 주소를 크게 적은 브라우저 창. 아래로 잘려 나간다 */
const Browser = () => {
  const s = WIN.width / CROP.w
  return (
    <div style={{ position: 'absolute', left: WIN.left, top: WIN.top, width: WIN.width, bottom: -40, borderRadius: 22, overflow: 'hidden', background: '#fff', boxShadow: '0 30px 80px rgba(0,0,0,.35)' }}>
      <div style={{ height: 84, display: 'flex', alignItems: 'center', gap: 18, padding: '0 24px', background: '#eef1f5', borderBottom: `1px solid ${C.line}` }}>
        {['#ff5f57', '#febc2e', '#28c840'].map((c) => (
          <span key={c} style={{ width: 16, height: 16, borderRadius: '50%', background: c }} />
        ))}
        <div style={{ flex: 1, marginLeft: 10, height: 54, borderRadius: 999, background: '#fff', display: 'flex', alignItems: 'center', gap: 14, padding: '0 24px' }}>
          {/* 자물쇠 */}
          <svg width={22} height={24} viewBox="0 0 22 24" fill="none" stroke={C.muted} strokeWidth={2.4}>
            <rect x="3" y="10" width="16" height="12" rx="3" />
            <path d="M7 10V7a4 4 0 0 1 8 0v3" />
          </svg>
          <span style={{ fontSize: 34, fontWeight: 800, color: C.navy }}>yonpick.duckdns.org</span>
        </div>
      </div>
      <div style={{ position: 'relative', height: '100%', overflow: 'hidden' }}>
        <Img src={staticFile('video3/03_results1.png')} style={{ position: 'absolute', left: -CROP.x * s, top: -CROP.y * s, width: 1440 * s }} />
      </div>
    </div>
  )
}
