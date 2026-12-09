from __future__ import annotations

import logging

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.employee_registry import (
    LEGACY_TG_ID_MAP,
    TG_EMPLOYEE,
    canonical_tg_id,
    operator_display_name,
    tg_id_lookup_variants,
)

log = logging.getLogger(__name__)


async def find_user_by_telegram_variants(session: AsyncSession, telegram_id: int):
    from app.db.models import User

    for tid in sorted(tg_id_lookup_variants(telegram_id)):
        user = await session.scalar(select(User).where(User.telegram_id == tid))
        if user:
            return user
    return None


async def sync_team_users(session: AsyncSession) -> int:
    from app.constants import UserRole
    from app.db.models import User

    touched = 0
    for old_tg, new_tg in LEGACY_TG_ID_MAP.items():
        new_tg = int(new_tg)
        old_tg = int(old_tg)
        name = TG_EMPLOYEE.get(new_tg) or operator_display_name(new_tg)
        new_row = await session.scalar(select(User).where(User.telegram_id == new_tg).limit(1))
        old_row = await session.scalar(select(User).where(User.telegram_id == old_tg).limit(1))
        if old_row and not new_row:
            old_row.telegram_id = new_tg
            if name:
                old_row.full_name = name
            old_row.is_active = True
            touched += 1
        elif old_row and new_row and old_row.id != new_row.id:
            old_row.is_active = False
            touched += 1

    for raw_tid, emp_name in TG_EMPLOYEE.items():
        tid = int(canonical_tg_id(raw_tid) or raw_tid)
        user = await find_user_by_telegram_variants(session, tid)
        if user:
            if int(user.telegram_id) != tid:
                user.telegram_id = tid
                touched += 1
            if user.full_name != emp_name:
                user.full_name = emp_name
                touched += 1
        else:
            session.add(
                User(
                    telegram_id=tid,
                    full_name=emp_name,
                    role=UserRole.picker,
                    is_active=True,
                )
            )
            touched += 1

    if touched:
        await session.commit()
        log.info("kanstik sync_team_users: %s", touched)
    return touched