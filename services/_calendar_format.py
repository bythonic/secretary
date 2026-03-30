from datetime import datetime


def format_event_line(ev: dict, kst) -> str:
    """• 13:30~14:30 | [제목](링크) · 장소"""
    if ev["all_day"]:
        time_str = "ALL-DAY"
    else:
        try:
            s = datetime.fromisoformat(ev["start"])
            e = datetime.fromisoformat(ev["end"])
            if s.tzinfo is None:
                s = kst.localize(s)
            if e.tzinfo is None:
                e = kst.localize(e)
            s = s.astimezone(kst)
            e = e.astimezone(kst)
            time_str = f"{s.strftime('%H:%M')}~{e.strftime('%H:%M')}"
        except Exception:
            time_str = ev["start"]

    title = ev["title"]
    link = ev.get("html_link", "")
    title_part = f"[{title}]({link})" if link else title
    loc = f" · {ev['location']}" if ev.get("location") else ""
    return f"• {time_str} | {title_part}{loc}"
