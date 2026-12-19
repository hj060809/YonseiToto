import { Composition, Still } from 'remotion'
import { Closing } from './Closing'
import { Cover } from './Cover'
import { OgImage } from './OgImage'
import { Video1, VIDEO1_FRAMES } from './Video1'
import { Video2, VIDEO2_FRAMES } from './Video2'
import { Video3, VIDEO3_FRAMES } from './Video3'
import { Video4, VIDEO4_FRAMES } from './Video4'

// 인스타그램용 정사각형 1080×1080, 30fps
const square = { width: 1080, height: 1080, fps: 30 }

export const Root = () => (
  <>
    {/* 게시물 표지 */}
    <Still id="cover" component={Cover} width={1080} height={1080} />
    {/* 게시물 마지막 장 */}
    <Still id="closing" component={Closing} width={1080} height={1080} />
    {/* 링크 미리보기(og:image) */}
    <Still id="og" component={OgImage} width={1200} height={630} />
    <Composition id="video1" component={Video1} durationInFrames={VIDEO1_FRAMES} {...square} />
    <Composition id="video2" component={Video2} durationInFrames={VIDEO2_FRAMES} {...square} />
    <Composition id="video3" component={Video3} durationInFrames={VIDEO3_FRAMES} {...square} />
    <Composition id="video4" component={Video4} durationInFrames={VIDEO4_FRAMES} {...square} />
  </>
)
