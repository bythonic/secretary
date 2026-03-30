import logging
from typing import Optional

from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

logger = logging.getLogger(__name__)

# 발신자 주소에 포함되면 무시
_SKIP_SENDER_KEYWORDS = [
    "noreply",
    "no-reply",
    "donotreply",
    "do-not-reply",
    "@github.com",
    "mailer-daemon",
    "postmaster",
    "notifications@",
    "alert@",
    "automated@",
]

# Gmail 라벨에 포함되면 무시
_SKIP_LABELS = {
    "CATEGORY_PROMOTIONS",
    "CATEGORY_SOCIAL",
    "CATEGORY_FORUMS",
    "SPAM",
}


def get_service(creds: Credentials):
    return build("gmail", "v1", credentials=creds)


def get_current_history_id(service) -> str:
    profile = service.users().getProfile(userId="me").execute()
    return str(profile["historyId"])


def fetch_new_emails(service, last_history_id: Optional[str]) -> tuple[list[dict], str]:
    """
    last_history_id 이후 INBOX에 도착한 중요 메일 반환.
    Returns: (emails, new_history_id)
    """
    current_id = get_current_history_id(service)

    if not last_history_id:
        # 최초 실행 시엔 현재 ID만 저장하고 메일은 가져오지 않음 (과거 메일 폭탄 방지)
        return [], current_id

    if last_history_id == current_id:
        return [], current_id

    try:
        results = (
            service.users()
            .history()
            .list(
                userId="me",
                startHistoryId=last_history_id,
                historyTypes=["messageAdded"],
                labelId="INBOX",
            )
            .execute()
        )
    except Exception as e:
        logger.error("Gmail history 조회 실패: %s", e)
        return [], current_id

    emails = []
    for record in results.get("history", []):
        for added in record.get("messagesAdded", []):
            msg_meta = added.get("message", {})
            label_ids = set(msg_meta.get("labelIds", []))

            if label_ids & _SKIP_LABELS:
                continue

            detail = _get_detail(service, msg_meta["id"])
            if detail and _is_important(detail):
                emails.append(detail)

    return emails, current_id


def _get_detail(service, msg_id: str) -> Optional[dict]:
    try:
        msg = (
            service.users()
            .messages()
            .get(
                userId="me",
                id=msg_id,
                format="metadata",
                metadataHeaders=["Subject", "From", "Date"],
            )
            .execute()
        )
        headers = {h["name"]: h["value"] for h in msg["payload"]["headers"]}
        return {
            "id": msg_id,
            "subject": headers.get("Subject", "(제목 없음)"),
            "sender": headers.get("From", "(발신자 없음)"),
            "date": headers.get("Date", ""),
            "snippet": msg.get("snippet", ""),
        }
    except Exception as e:
        logger.error("메시지 상세 조회 실패 (%s): %s", msg_id, e)
        return None


def _is_important(email: dict) -> bool:
    sender_lower = email["sender"].lower()
    return not any(kw in sender_lower for kw in _SKIP_SENDER_KEYWORDS)
