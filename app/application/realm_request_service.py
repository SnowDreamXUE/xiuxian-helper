from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from app.domain.models import PendingRealmRequest, RealmRequestStatus


@dataclass(slots=True)
class MatchResult:
    request: PendingRealmRequest | None
    reason: str


class RealmRequestManager:
    def __init__(self, timeout_seconds: int = 600, captcha_timeout_seconds: int = 600) -> None:
        self.timeout = timedelta(seconds=timeout_seconds)
        self.captcha_timeout = timedelta(seconds=captcha_timeout_seconds)
        self._requests: dict[str, PendingRealmRequest] = {}

    def create(self, group_openid: str, user_openid: str, command_message_key: str, now: datetime) -> PendingRealmRequest:
        self.expire(now)
        existing = self.active_for(group_openid, user_openid)
        if existing:
            return existing
        request = PendingRealmRequest(
            request_key=f"{group_openid}:{user_openid}:{command_message_key}",
            group_openid=group_openid,
            user_openid=user_openid,
            command_message_key=command_message_key,
            requested_at=now,
            expires_at=now + self.timeout,
            status=RealmRequestStatus.WAITING_RESULT,
        )
        self._requests[request.request_key] = request
        return request

    def active_for(self, group_openid: str, user_openid: str) -> PendingRealmRequest | None:
        for request in self._requests.values():
            if request.group_openid == group_openid and request.user_openid == user_openid and request.status in {
                RealmRequestStatus.WAITING_RESULT,
                RealmRequestStatus.CAPTCHA_DETECTED,
                RealmRequestStatus.WAITING_AFTER_CAPTCHA,
            }:
                return request
        return None

    def expire(self, now: datetime) -> None:
        for request in self._requests.values():
            if request.status in {
                RealmRequestStatus.WAITING_RESULT,
                RealmRequestStatus.CAPTCHA_DETECTED,
                RealmRequestStatus.WAITING_AFTER_CAPTCHA,
            } and request.expires_at <= now:
                request.status = RealmRequestStatus.EXPIRED
                request.failure_reason = "请求超时"

    def match_pending_request(
        self,
        group_openid: str,
        message_key: str,
        now: datetime,
        mentioned_user_openids: tuple[str, ...] = (),
    ) -> MatchResult:
        self.expire(now)
        candidates = [
            request for request in self._requests.values()
            if request.group_openid == group_openid
            and request.status in {
                RealmRequestStatus.WAITING_RESULT,
                RealmRequestStatus.CAPTCHA_DETECTED,
                RealmRequestStatus.WAITING_AFTER_CAPTCHA,
            }
        ]
        mentioned_candidates = [
            request for request in candidates
            if request.user_openid in mentioned_user_openids
        ]
        if len(mentioned_candidates) == 1:
            candidates = mentioned_candidates
        elif len(candidates) != 1:
            return MatchResult(None, "没有唯一的待处理秘域请求")
        request = candidates[0]
        request.matched_source_message_key = message_key
        request.match_confidence = "explicit_mention" if mentioned_candidates else "single_pending_request"
        return MatchResult(request, "matched")

    def mark_captcha(self, request: PendingRealmRequest, now: datetime) -> None:
        request.status = RealmRequestStatus.CAPTCHA_DETECTED
        request.captcha_detected_at = now
        request.expires_at = now + self.captcha_timeout

    def mark_waiting_after_captcha(self, request: PendingRealmRequest) -> None:
        request.status = RealmRequestStatus.WAITING_AFTER_CAPTCHA

    def mark_completed(self, request: PendingRealmRequest, partial: bool = False) -> None:
        request.status = RealmRequestStatus.PARTIAL if partial else RealmRequestStatus.COMPLETED
