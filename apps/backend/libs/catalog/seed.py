"""연세대 신촌·국제캠퍼스 단과대학과 학과, 마일리지 총량 기준.

출처
- 단과대학과 학과 이름: 2026학년도 1학기 수강편람의 대학별 졸업요건 장
- engine_code: offering_departments.code 값 (과목을 연 학과의 코드).
  그 코드로 개설된 과목 이름을 보고 어느 학과인지 맞춘 것이다.
  확실하지 않은 학과는 None 으로 두었다. None 이면 엔진에 전공 정보를 넘기지 않는다.
- 마일리지 총량: 같은 수강편람 '다. 수강신청 제도 안내 1) 수강신청(마일리지선택제)' 표

이 파일을 고친 뒤 `python -m libs.catalog.build` 로 catalog.db 를 다시 만든다.
"""

# (id, 이름)  id 는 화면과 API 에서 쓰는 고정 문자열이다
COLLEGES: list[tuple[str, str]] = [
    ("humanities", "문과대학"),
    ("commerce", "상경대학"),
    ("business", "경영대학"),
    ("science", "이과대학"),
    ("engineering", "공과대학"),
    ("life", "생명시스템대학"),
    ("ai", "인공지능융합대학"),
    ("theology", "신과대학"),
    ("social", "사회과학대학"),
    ("music", "음악대학"),
    ("human_ecology", "생활과학대학"),
    ("education", "교육과학대학"),
    ("pharmacy", "약학대학"),
    ("global_talent", "글로벌인재대학"),
    ("uic", "언더우드국제대학"),
    ("medicine", "의과대학"),
    ("dentistry", "치과대학"),
    ("nursing", "간호대학"),
    ("liberal", "진리자유학부"),
]

# (id, 단과대학 id, 이름, engine_code, 메모)
DEPARTMENTS: list[tuple[str, str, str, str | None, str]] = [
    # 문과대학
    ("kor", "humanities", "국어국문학과", "0101", ""),
    ("cll", "humanities", "중어중문학과", "0102", ""),
    ("ell", "humanities", "영어영문학과", "0111", ""),
    ("ger", "humanities", "독어독문학과", "0112", ""),
    ("fre", "humanities", "불어불문학과", "0113", ""),
    ("rus", "humanities", "노어노문학과", "0114", ""),
    ("his", "humanities", "사학과", "0121", ""),
    ("phi", "humanities", "철학과", "0122", ""),
    ("lis", "humanities", "문헌정보학과", "0131", ""),
    ("psy", "humanities", "심리학과", "0142", ""),
    # 상경대학
    ("eco", "commerce", "경제학부", "0201", ""),
    ("sta", "commerce", "응용통계학과", "0203", ""),
    # 경영대학
    ("biz", "business", "경영학과", "0202", ""),
    # 이과대학
    ("mat", "science", "수학과", "0301", ""),
    ("phy", "science", "물리학과", "0302", ""),
    ("che", "science", "화학과", "0303", ""),
    ("ess", "science", "지구시스템과학과", "0321", ""),
    ("ast", "science", "천문우주학과", "03221", ""),
    ("atm", "science", "대기과학과", "03222", ""),
    # 공과대학
    ("daa", "engineering", "화공생명공학부", "04601", "과목 코드 DAA 가 화공 과목이라 맞춤"),
    ("eee", "engineering", "전기전자공학부", "04202", ""),
    ("arc_eng", "engineering", "건축공학과 건축공학전공", "04503", ""),
    (
        "arc_5yr",
        "engineering",
        "건축공학과 건축학전공(5년제)",
        "04504",
        "건축설계 과목이 이 코드에 모여 있음",
    ),
    ("crp", "engineering", "도시공학과", "04502", ""),
    ("cee", "engineering", "건설환경공학과", "04501", ""),
    ("meu", "engineering", "기계공학부", "04201", ""),
    ("mst", "engineering", "신소재공학부", "04403", ""),
    ("iie", "engineering", "산업공학과", "04603", ""),
    ("sys", "engineering", "시스템반도체공학과", "0467", ""),
    ("dit", "engineering", "디스플레이융합공학과", "0468", ""),
    # 생명시스템대학
    ("bio", "life", "시스템생물학과", "1601", ""),
    ("bch", "life", "생화학과", "1602", ""),
    ("bte", "life", "생명공학과", "1603", ""),
    # 인공지능융합대학
    ("cas", "ai", "첨단컴퓨팅학부 컴퓨터과학과", "30214", ""),
    ("aic", "ai", "첨단컴퓨팅학부 인공지능학과", "30212", ""),
    (
        "ais",
        "ai",
        "첨단컴퓨팅학부 인공지능시스템학과",
        None,
        "이 학과로 개설된 과목 코드를 찾지 못함",
    ),
    ("iit", "ai", "첨단융합공학부 IT융합공학전공", "30213", ""),
    ("sct", "ai", "첨단융합공학부 지능형반도체전공", "30215", "나노공정, 반도체 과목으로 맞춤"),
    ("mbt", "ai", "첨단융합공학부 모빌리티시스템전공", "30219", ""),
    # 신과대학
    ("the", "theology", "신학과", "0501", ""),
    # 사회과학대학
    ("pol", "social", "정치외교학과", "0601", ""),
    ("pub", "social", "행정학과", "0602", ""),
    ("sow", "social", "사회복지학과", "0604", ""),
    ("soc", "social", "사회학과", "0141", ""),
    ("ant", "social", "문화인류학과", "0605", ""),
    ("com", "social", "언론홍보영상학부", "0603", ""),
    # 음악대학 (08001 은 모든 전공 공통 과목 코드라 넣지 않음)
    ("chm", "music", "교회음악과", "08002", ""),
    ("vom", "music", "성악과", "08003", ""),
    ("pia", "music", "피아노과", "08004", ""),
    ("orc", "music", "관현악과", "08005", ""),
    ("cmp", "music", "작곡과", "08006", ""),
    # 생활과학대학
    ("cnt", "human_ecology", "의류환경학과", "0901", ""),
    ("fns", "human_ecology", "식품영양학과", "0902", ""),
    ("hid", "human_ecology", "실내건축학과", "0903", ""),
    ("cfs", "human_ecology", "아동가족학과", "0904", ""),
    ("dsn", "human_ecology", "통합디자인학과", "0905", ""),
    # 교육과학대학
    ("edu", "education", "교육학부", "1001", ""),
    ("ped", "education", "체육교육학과", "1002", ""),
    ("sls", "education", "스포츠응용산업학과", "1005", ""),
    # 약학대학
    ("phm", "pharmacy", "약학과", "1780", ""),
    # 글로벌인재대학
    ("gic", "global_talent", "국제통상전공", "1865", ""),
    ("gke", "global_talent", "한국언어문화교육전공", "1867", ""),
    ("gcm", "global_talent", "문화미디어전공", "1868", ""),
    ("gbl", "global_talent", "바이오생활공학전공", "1869", ""),
    ("gai", "global_talent", "응용정보공학전공", "1870", ""),
    # 언더우드국제대학
    ("uic_clc", "uic", "언더우드학부 비교문학과문화", "1012", ""),
    (
        "uic_eco",
        "uic",
        "언더우드학부 경제학",
        None,
        "경제학 과목이 1013, 1021 두 코드에 나뉘어 있어 정하지 못함",
    ),
    ("uic_ism", "uic", "언더우드학부 국제학", "1014", ""),
    ("uic_pol", "uic", "언더우드학부 정치외교학", "1016", ""),
    ("uic_lsb", "uic", "언더우드학부 생명과학공학", "1015", ""),
    ("uic_asp", "uic", "융합인문사회과학부 아시아학", "1819", ""),
    ("uic_cdm", "uic", "융합인문사회과학부 문화디자인경영", "1821", ""),
    ("uic_iid", "uic", "융합인문사회과학부 정보인터랙션디자인", "1818", ""),
    ("uic_ctm", "uic", "융합인문사회과학부 창의기술경영", "1820", ""),
    ("uic_jcl", "uic", "융합인문사회과학부 정의법리더십", "1020", ""),
    ("uic_qrm", "uic", "융합인문사회과학부 계량위험관리", None, "과목 코드를 찾지 못함"),
    (
        "uic_stp",
        "uic",
        "융합인문사회과학부 과학기술정책",
        None,
        "1022 일 수 있으나 과목이 4개뿐이라 정하지 못함",
    ),
    ("uic_sdc", "uic", "융합인문사회과학부 지속개발협력", None, "1023 일 수 있으나 정하지 못함"),
    ("uic_nse", "uic", "융합과학공학부 나노과학공학", "1024", ""),
    ("uic_ese", "uic", "융합과학공학부 에너지환경융합", "1025", ""),
    # 의과대학, 치과대학, 간호대학 (코드는 1학년 과목 기준)
    ("med", "medicine", "의예과", "30150", "1학년 과목 코드로 맞춤"),
    ("den", "dentistry", "치의예과", "30151", "1학년 과목 코드로 맞춤"),
    ("nur", "nursing", "간호학과", "30152", "1학년 과목 코드로 맞춤"),
    # 진리자유학부 (전공을 정하기 전 신입생)
    ("liberal", "liberal", "진리자유학부", "1491", "전공탐색 과목 코드로 맞춤"),
]

# 마일리지 총량 규칙
# (단과대학 id, 학과 id, 학번 시작, 학번 끝, 학년 시작, 학년 끝, 총량, 이유)
# 학과 규칙이 단과대학 규칙보다 먼저다. 같은 단계에서는 위에 있는 규칙이 먼저다.
# None 은 '제한 없음'이다.
_ADV = ("iit", "sct", "mbt")
_UIC_SCIENCE = ("uic_lsb", "uic_nse", "uic_ese")

BUDGET_RULES: list[
    tuple[str | None, str | None, int | None, int | None, int | None, int | None, int, str]
] = [
    # 학과 단위 예외
    (
        None,
        "arc_5yr",
        None,
        None,
        None,
        None,
        76,
        "건축학전공(5년제)는 학번과 학년에 상관없이 76이에요.",
    ),
    *[
        (None, d, None, None, None, None, 76, "첨단융합공학부는 학번과 학년에 상관없이 76이에요.")
        for d in _ADV
    ],
    *[
        (
            None,
            d,
            None,
            None,
            None,
            None,
            76,
            "언더우드학부 생명과학공학과 융합과학공학부는 모든 학년이 76이에요.",
        )
        for d in _UIC_SCIENCE
    ],
    # 단과대학 단위, 학번과 학년으로 갈림
    ("engineering", None, 2022, None, 3, None, 72, "공과대학 2022 이후 학번 3~4학년은 72예요."),
    (
        "engineering",
        None,
        None,
        None,
        None,
        None,
        76,
        "공과대학 2021 이전 학번, 그리고 2022 이후 학번 1~2학년은 76이에요.",
    ),
    ("ai", None, 2022, None, 3, None, 72, "인공지능융합대학 2022 이후 학번 3~4학년은 72예요."),
    (
        "ai",
        None,
        None,
        None,
        None,
        None,
        76,
        "인공지능융합대학 첨단컴퓨팅계열 2021 이전 학번, 그리고 2022 이후 학번 1~2학년은 76이에요.",
    ),
    ("uic", None, None, None, 1, 1, 76, "언더우드국제대학 1학년은 76이에요."),
    (
        "uic",
        None,
        None,
        None,
        2,
        None,
        72,
        "언더우드학부 인문사회 계열과 융합인문사회과학부 2~4학년은 72예요.",
    ),
    # 단과대학 단위, 모두 같음
    *[
        (c, None, None, None, None, None, 72, f"{name}은 모든 학년이 72예요.")
        for c, name in [
            ("commerce", "상경대학"),
            ("business", "경영대학"),
            ("social", "사회과학대학"),
            ("human_ecology", "생활과학대학"),
            ("education", "교육과학대학"),
            ("global_talent", "글로벌인재대학"),
            ("nursing", "간호대학"),
        ]
    ],
    *[
        (c, None, None, None, None, None, 76, f"{name} 모든 학년이 76이에요.")
        for c, name in [
            ("humanities", "문과대학은"),
            ("science", "이과대학은"),
            ("life", "생명시스템대학은"),
            ("theology", "신과대학은"),
            ("music", "음악대학은"),
            ("pharmacy", "약학대학은"),
            ("medicine", "의예과는"),
            ("dentistry", "치의예과는"),
        ]
    ],
    # 진리자유학부는 표에 없어서 규칙을 두지 않는다
]

SOURCE = "2026학년도 1학기 수강편람"

# 졸업학점 규칙 (2010학번 이후). 출처: 같은 수강편람의 대학별 '졸업요건' 표
# (단과대학 id, 학과 id, 학번 시작, 학번 끝, 졸업학점, 이유)
# 학과 규칙이 단과대학 규칙보다 먼저다. 같은 단계에서는 위에 있는 규칙이 먼저다.
# 졸업학점이 None 이면 '편람에 없음'이다. 그 학생은 총이수 비율을 계산하지 않는다.
_COMPUTING = ("cas", "aic", "ais")
_LIFE_135 = ("bio", "bch")

GRADUATION_RULES: list[tuple[str | None, str | None, int | None, int | None, int | None, str]] = [
    # 학과 단위
    (None, "arc_5yr", None, None, None, "건축학전공(5년제)의 졸업학점은 편람 표에 없어요."),
    *[
        (None, d, None, 2019, 140, "첨단컴퓨팅 학과 2019 이전 학번의 졸업학점은 140이에요.")
        for d in _COMPUTING
    ],
    *[
        (None, d, 2020, None, 130, "첨단컴퓨팅 학과 2020 이후 학번의 졸업학점은 130이에요.")
        for d in _COMPUTING
    ],
    *[
        (None, d, 2025, None, 126, "첨단융합공학부 2025 이후 학번의 졸업학점은 126이에요.")
        for d in _ADV
    ],
    *[
        (
            None,
            d,
            None,
            None,
            None,
            "첨단융합공학부 2024 이전 학번은 학과 홈페이지의 졸업요건을 따라요.",
        )
        for d in _ADV
    ],
    *[
        (None, d, None, None, 135, "시스템생물학과와 생화학과의 졸업학점은 135예요.")
        for d in _LIFE_135
    ],
    (None, "bte", None, None, 140, "생명공학과의 졸업학점은 140이에요."),
    # 단과대학 단위
    ("engineering", None, None, 2021, 140, "공과대학 2021 이전 학번의 졸업학점은 140이에요."),
    ("engineering", None, 2022, None, 130, "공과대학 2022 이후 학번의 졸업학점은 130이에요."),
    ("humanities", None, None, None, 135, "문과대학의 졸업학점은 135예요."),
    ("commerce", None, None, None, 126, "상경대학의 졸업학점은 126이에요."),
    ("business", None, None, None, 126, "경영대학의 졸업학점은 126이에요."),
    ("science", None, None, None, 135, "이과대학의 졸업학점은 135예요."),
    ("theology", None, None, None, 135, "신과대학의 졸업학점은 135예요."),
    ("social", None, None, None, 126, "사회과학대학의 졸업학점은 126이에요."),
    ("music", None, None, None, 140, "음악대학의 졸업학점은 140이에요."),
    ("human_ecology", None, None, None, 126, "생활과학대학의 졸업학점은 126이에요."),
    ("education", None, None, None, 126, "교육과학대학의 졸업학점은 126이에요."),
    ("pharmacy", None, None, None, 225, "약학대학의 졸업학점은 225예요."),
    ("global_talent", None, None, None, 126, "글로벌인재대학의 졸업학점은 126이에요."),
    # 언더우드국제대학, 의과대학, 치과대학, 간호대학, 진리자유학부는 이 편람에 졸업학점 표가 없다
]
