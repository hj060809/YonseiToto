"""계정 API: 메일 인증, 가입, 로그인, 로그아웃, 프로필 수정, 탈퇴."""

import strawberry
from strawberry.types import Info

from apps.client.account.service import (
    ProfileInput,
    SignUp,
    code_bounced,
    delete_account,
    log_in,
    reload_user,
    request_code,
    sign_up,
    update_profile,
)
from apps.client.account.types import Me, ProfileInputType, SignUpInput, to_me
from libs.auth import rate_limit, require_user
from libs.auth.session import current_user, end_session, start_session
from libs.graphql import Context, http


@strawberry.type
class AccountQuery:
    @strawberry.field(description="로그인한 학생. 로그인하지 않았으면 null")
    async def me(self, info: Info[Context, None]) -> Me | None:
        request, _ = http(info)
        user = await current_user(info.context.session, request)
        return await to_me(info, user) if user else None

    @strawberry.field(
        description="방금 보낸 인증 코드 메일이 '없는 주소' 로 되돌아왔는가."
        " 보낸 뒤 최대 20초 기다렸다가 답한다"
    )
    async def email_code_bounced(self, info: Info[Context, None], email_id: str) -> bool:
        request, _ = http(info)
        rate_limit.check(request, "email_code_bounced", limit=10, window_seconds=600)
        return await code_bounced(info.context.session, email_id)


@strawberry.type
class AccountMutation:
    @strawberry.mutation(
        description="연세 메일로 6자리 인증 코드를 보낸다. purpose: sign_up(가입), log_in(로그인)"
    )
    async def request_email_code(
        self, info: Info[Context, None], email_id: str, purpose: str
    ) -> bool:
        request, _ = http(info)
        rate_limit.check(request, "request_email_code", limit=5, window_seconds=600)
        db = info.context.session
        await request_code(db, email_id, purpose)
        await db.commit()
        return True

    @strawberry.mutation(description="메일로 받은 인증 코드를 확인하고 계정을 만든 뒤 로그인한다")
    async def sign_up(self, info: Info[Context, None], input: SignUpInput, code: str) -> Me:
        request, response = http(info)
        rate_limit.check(request, "sign_up", limit=10, window_seconds=600)
        db = info.context.session
        user = await sign_up(
            db,
            SignUp(
                email_id=input.email_id,
                department_id=input.department_id,
                admission_year=input.admission_year,
                grade=input.grade,
                mileage_budget=input.mileage_budget,
                double_major_ids=list(input.double_major_ids),
                minor_ids=list(input.minor_ids),
                is_graduate=input.is_graduate,
            ),
            code,
        )
        await start_session(db, user.id, response)
        await db.commit()
        user = await reload_user(info.context.session, user.id)
        return await to_me(info, user)

    @strawberry.mutation(
        description="이메일로 로그인한다. 메일 인증 전에 만든 계정만 처음 한 번 code 가 필요하다"
        " (없으면 EMAIL_NOT_VERIFIED 오류)"
    )
    async def log_in(self, info: Info[Context, None], email_id: str, code: str | None = None) -> Me:
        request, response = http(info)
        rate_limit.check(request, "log_in", limit=10, window_seconds=600)
        db = info.context.session
        user = await log_in(db, email_id, code)
        await start_session(db, user.id, response)
        await db.commit()
        user = await reload_user(info.context.session, user.id)
        return await to_me(info, user)

    @strawberry.mutation(
        description="내 정보 (학과, 학번, 학년, 마일리지 총량, 이중전공, 부전공) 를 고친다."
        " 이메일은 고칠 수 없다"
    )
    async def update_profile(self, info: Info[Context, None], input: ProfileInputType) -> Me:
        user = await require_user(info)
        db = info.context.session
        await update_profile(
            db,
            user,
            ProfileInput(
                department_id=input.department_id,
                admission_year=input.admission_year,
                grade=input.grade,
                mileage_budget=input.mileage_budget,
                double_major_ids=list(input.double_major_ids),
                minor_ids=list(input.minor_ids),
                is_graduate=input.is_graduate,
            ),
        )
        await db.commit()
        user = await reload_user(info.context.session, user.id)
        return await to_me(info, user)

    @strawberry.mutation(
        description="계정과 그 계정의 모든 기록을 지우고 로그아웃한다."
        " email_id 는 확인용으로 다시 적은 이메일 아이디 (@yonsei.ac.kr 앞)"
    )
    async def delete_account(self, info: Info[Context, None], email_id: str) -> bool:
        user = await require_user(info)
        request, response = http(info)
        db = info.context.session
        await delete_account(db, user, email_id)
        await end_session(db, request, response)
        await db.commit()
        return True

    @strawberry.mutation(description="로그아웃한다")
    async def log_out(self, info: Info[Context, None]) -> bool:
        request, response = http(info)
        db = info.context.session
        await end_session(db, request, response)
        await db.commit()
        return True
