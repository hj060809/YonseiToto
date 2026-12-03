import Image from 'next/image'
import { Footer } from '@/components/Footer'
import { MileageRuler } from '@/components/MileageRuler'
import { Navbar } from '@/components/Navbar'
import { ProbabilityCurve } from '@/components/ProbabilityCurve'
import { TimetableAnimation } from '@/components/TimetableAnimation'
import { StartLink } from '@/components/StartLink'

// 가운데 콘텐츠 폭. 네비바만 화면 끝까지 쓴다
const PAGE_X = 'px-5 md:px-10'
const WRAP = 'mx-auto w-full max-w-[1200px]'

const STEPS = [
  {
    title: '조건 입력',
    body: '학과와 학년, 꼭 들어야 하는 과목, 듣고 싶은 과목, 수업을 피하고 싶은 시간을 적어요.',
  },
  {
    title: '시간표 비교',
    body: '조건을 지키는 시간표를 여러 안으로 만들어 나란히 보여줘요. 마음에 드는 안을 골라요.',
  },
  {
    title: '마일리지 배분',
    body: '고른 안의 과목마다 몇 점을 걸지와 그때의 합격 가능성을 보여줘요. 포털 입력은 직접 해요.',
  },
]

const CRITERIA = [
  { title: '필수과목', body: '졸업과 전공에 필요한 과목을 먼저 넣어요.' },
  { title: '점심시간', body: '점심을 먹을 한 시간을 비워 둘 수 있어요.' },
  { title: '공강', body: '공강 요일과 수업 사이 빈 시간을 원하는 만큼만 남겨요.' },
  { title: '강의실 이동', body: '연달아 듣는 수업의 건물이 멀면 점수를 낮춰요.' },
  { title: '수업 시작 시각', body: '아침 수업을 피하거나 몰아서 들을 수 있어요.' },
  { title: '강의평', body: '정보가 있는 과목만 반영하고, 없어도 시간표는 만들어져요.' },
]

const RULES = [
  { value: '72 또는 76', label: '학기당 마일리지 (소속과 학년에 따라 다름)' },
  { value: '36', label: '한 과목에 걸 수 있는 최대' },
  { value: '1과목', label: '36을 걸 수 있는 과목 수' },
]

const MISSING_ROWS = [
  { name: '자료구조', mileage: 20, status: '지난 결과 8학기' },
  { name: '선형대수', mileage: 12, status: '지난 결과 5학기' },
  { name: '데이터시각화', mileage: 10, status: null },
]

const PRINCIPLES = [
  {
    title: '수강신청을 대신하지 않아요',
    body: '추천까지만 하고, 연세포탈 입력은 학생이 직접 해요.',
  },
  {
    title: '포털 비밀번호를 받지 않아요',
    body: '연세 이메일 인증만으로 쓸 수 있어요.',
  },
  {
    title: '합격을 보장하지 않아요',
    body: '지난 결과로 만든 추정이라 실제 결과와 다를 수 있어요.',
  },
]

function SectionHead({ id, title, body }: { id: string; title: string; body: string }) {
  return (
    <div id={id} className="scroll-mt-24">
      <h2 className="text-[28px] font-bold tracking-[-0.02em] text-ink md:text-[34px]">{title}</h2>
      <p className="mt-3 max-w-[34rem] text-[16px] leading-[1.7] text-muted">{body}</p>
    </div>
  )
}

export default function Home() {
  return (
    <>
      <Navbar />

      <main>
        {/* 첫 화면 */}
        <section className={`${PAGE_X} pb-16 pt-14 lg:pb-20 lg:pt-20`}>
          <div className={WRAP}>
          <div className="grid items-center gap-14 lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)] lg:gap-16">
            <div>
              <p className="text-[15px] font-semibold text-navy md:text-[16px]">
                연세대 마일리지 수강신청 도우미
              </p>
              <h1 className="mt-4 text-[44px] font-extrabold leading-[1.15] tracking-[-0.04em] text-ink md:text-[64px]">
                베팅 고민,
                <br />
                이젠 <span className="text-blue">연픽</span>으로
              </h1>
              <p className="mt-6 max-w-[26rem] text-[16px] leading-[1.7] text-muted md:text-[17px]">
                취향에 맞춘 시간표 여러 안과, 안마다 마일리지를 어떻게 나눠 걸지 함께 추천해요.
              </p>
              <StartLink
                className="mt-10 inline-block rounded-full bg-navy px-8 py-3.5 text-[16px] font-semibold text-white transition-colors hover:bg-[#002a5a]"
              >
                Get Start
              </StartLink>
            </div>

            <TimetableAnimation />
          </div>

          <div className="mt-16 lg:mt-20">
            <MileageRuler />
          </div>
          </div>
        </section>

        {/* 사용 순서 */}
        <section className={`${PAGE_X} border-t border-line py-20 md:py-28`}>
          <div className={WRAP}>
          <SectionHead
            id="how"
            title="사용 순서"
            body="입력부터 마일리지 배분까지 한 흐름으로 이어져요."
          />
          <ol className="mt-12 grid gap-10 md:grid-cols-3 md:gap-8">
            {STEPS.map((s, i) => (
              <li key={s.title} className="border-t-2 border-navy pt-5">
                <span className="text-[15px] font-bold tabular-nums text-navy">{i + 1}</span>
                <h3 className="mt-2 text-[20px] font-bold text-ink">{s.title}</h3>
                <p className="mt-2 text-[15px] leading-[1.7] text-muted">{s.body}</p>
              </li>
            ))}
          </ol>
          </div>
        </section>

        {/* 평가 기준 */}
        <section className={`${PAGE_X} bg-[#f6f8fb] py-20 md:py-28`}>
          <div className={WRAP}>
          <SectionHead
            id="criteria"
            title="시간표 평가 기준"
            body="중요하게 여기는 순서를 정하면, 그 순서대로 점수를 매겨 안을 고릅니다."
          />
          <dl className="mt-12 grid gap-x-12 sm:grid-cols-2 lg:grid-cols-3">
            {CRITERIA.map((c) => (
              <div key={c.title} className="border-t border-[#d9dfe8] py-6">
                <dt className="text-[18px] font-bold text-ink">{c.title}</dt>
                <dd className="mt-1.5 text-[15px] leading-[1.7] text-muted">{c.body}</dd>
              </div>
            ))}
          </dl>
          </div>
        </section>

        {/* 마일리지 배분 */}
        <section className={`${PAGE_X} py-20 md:py-28`}>
          <div className={WRAP}>
          <div className="grid gap-14 lg:grid-cols-[minmax(0,0.9fr)_minmax(0,1.1fr)] lg:gap-20">
            <div>
              <SectionHead
                id="mileage"
                title="마일리지 배분"
                body="지난 학기 결과로 과목마다 몇 점을 걸면 들어갈 수 있는지 추정해요. 필수과목을 먼저 챙기고, 남은 마일리지를 듣고 싶은 과목에 나눠요."
              />
              <dl className="mt-10 border-t border-line">
                {RULES.map((r) => (
                  <div key={r.label} className="flex items-baseline gap-6 border-b border-line py-4">
                    <dt className="w-28 shrink-0 text-[22px] font-bold tabular-nums text-navy">{r.value}</dt>
                    <dd className="text-[15px] text-muted">{r.label}</dd>
                  </div>
                ))}
              </dl>
              <p className="mt-4 text-[13px] text-muted">2026학년도 1학기 수강편람 기준</p>
            </div>

            <ProbabilityCurve />
          </div>
          </div>
        </section>

        {/* 정보 부족 과목 */}
        <section className={`${PAGE_X} border-t border-line py-20 md:py-28`}>
          <div className={WRAP}>
          <div className="grid gap-14 lg:grid-cols-[minmax(0,0.9fr)_minmax(0,1.1fr)] lg:gap-20">
            <SectionHead
              id="missing"
              title="정보가 부족한 과목"
              body="지난 결과가 없는 새 과목도 시간표에는 들어가요. 대신 따로 표시하고, 직접 확인한 희망 인원을 넣으면 그 과목의 배분을 다시 계산해요."
            />

            <div className="border-t border-ink">
              {MISSING_ROWS.map((r) => (
                <div
                  key={r.name}
                  className={`flex items-center justify-between gap-4 border-b border-line px-1 py-5 ${r.status ? '' : 'bg-lime/25'}`}
                >
                  <div>
                    <p className="text-[17px] font-semibold text-ink">{r.name}</p>
                    <p className={`mt-0.5 text-[13px] ${r.status ? 'text-muted' : 'font-semibold text-ink'}`}>
                      {r.status ?? '정보 부족'}
                    </p>
                  </div>
                  <div className="flex items-center gap-4">
                    {!r.status && (
                      <span className="rounded-full border border-ink px-3 py-1.5 text-[13px] font-semibold text-ink">
                        희망 인원 입력
                      </span>
                    )}
                    <span className="w-10 text-right text-[20px] font-bold tabular-nums text-navy">
                      {r.mileage}
                    </span>
                  </div>
                </div>
              ))}
            </div>
          </div>
          </div>
        </section>

        {/* 원칙 */}
        <section className={`${PAGE_X} bg-[#f6f8fb] py-20 md:py-28`}>
          <div className={WRAP}>
          <SectionHead id="principles" title="이용 안내" body="연픽이 하는 일과 하지 않는 일이에요." />
          <ul className="mt-12 grid gap-x-12 md:grid-cols-3">
            {PRINCIPLES.map((p) => (
              <li key={p.title} className="border-t border-[#d9dfe8] py-6">
                <h3 className="text-[18px] font-bold text-ink">{p.title}</h3>
                <p className="mt-1.5 text-[15px] leading-[1.7] text-muted">{p.body}</p>
              </li>
            ))}
          </ul>
          </div>
        </section>

        {/* 마지막 */}
        <section className={`${PAGE_X} bg-navy py-20 text-white md:py-24`}>
          <div className={WRAP}>
          <div className="flex flex-col items-start justify-between gap-8 md:flex-row md:items-end">
            <div>
              <p className="flex items-center gap-4 text-[64px] font-extrabold leading-none tracking-[-0.05em] md:gap-6 md:text-[96px]">
                <Image
                  src="/logo_mark_white.png"
                  alt=""
                  width={329}
                  height={192}
                  className="h-[52px] w-auto md:h-[78px]"
                />
                연픽
              </p>
              <p className="mt-4 text-[17px] text-white/75">다음 학기 시간표, 여기서 시작해요.</p>
            </div>
            <StartLink
              className="rounded-full bg-white px-8 py-3.5 text-[16px] font-semibold text-navy transition-colors hover:bg-sky"
            >
              Get Start
            </StartLink>
          </div>
          </div>
        </section>
      </main>

      <Footer />
    </>
  )
}
