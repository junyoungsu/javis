import json
import os
import sys
from datetime import datetime
from pathlib import Path


def _base_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).parent
    return Path(__file__).resolve().parent.parent


def _data_path() -> Path:
    d = _base_dir() / "data"
    d.mkdir(parents=True, exist_ok=True)
    return d / "attendance.json"


def _load() -> dict:
    p = _data_path()
    if not p.exists():
        return {"students": [], "records": {}}
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return {"students": [], "records": {}}


def _save(data: dict):
    _data_path().write_text(
        json.dumps(data, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )


def _today() -> str:
    return datetime.now().strftime("%Y-%m-%d")


def _korean_status(status: str) -> str:
    mapping = {
        "present":  "출석",
        "absent":   "결석",
        "late":     "지각",
        "early":    "조퇴",
        "sick":     "병가",
    }
    return mapping.get(status.lower(), status)


def attendance_manager(parameters: dict, player=None) -> str:
    action  = parameters.get("action", "").lower()
    data    = _load()

    # ── 학생 등록 ──────────────────────────────────────────
    if action == "add_student":
        name = parameters.get("name", "").strip()
        if not name:
            return "학생 이름을 알려주세요."
        if name in data["students"]:
            return f"'{name}' 학생은 이미 등록되어 있습니다."
        data["students"].append(name)
        _save(data)
        return f"'{name}' 학생을 명단에 추가했습니다. 현재 총 {len(data['students'])}명입니다."

    # ── 학생 삭제 ──────────────────────────────────────────
    elif action == "remove_student":
        name = parameters.get("name", "").strip()
        if name not in data["students"]:
            return f"'{name}' 학생을 명단에서 찾을 수 없습니다."
        data["students"].remove(name)
        _save(data)
        return f"'{name}' 학생을 명단에서 삭제했습니다."

    # ── 학생 명단 전체 등록 ────────────────────────────────
    elif action == "set_students":
        names_raw = parameters.get("names", "")
        if isinstance(names_raw, list):
            names = [n.strip() for n in names_raw if n.strip()]
        else:
            names = [n.strip() for n in str(names_raw).split(",") if n.strip()]
        if not names:
            return "학생 이름 목록을 쉼표로 구분해서 알려주세요."
        data["students"] = names
        _save(data)
        return f"학생 명단을 등록했습니다. 총 {len(names)}명: {', '.join(names)}"

    # ── 출결 기록 ──────────────────────────────────────────
    elif action == "record":
        name   = parameters.get("name", "").strip()
        status = parameters.get("status", "absent").lower()
        date   = parameters.get("date", _today())
        reason = parameters.get("reason", "")

        if not name:
            return "학생 이름을 알려주세요."

        if name not in data["students"]:
            return f"'{name}' 학생이 명단에 없습니다. 먼저 학생을 등록해주세요."

        if date not in data["records"]:
            data["records"][date] = {}

        data["records"][date][name] = {
            "status": status,
            "reason": reason,
            "time":   datetime.now().strftime("%H:%M")
        }
        _save(data)

        status_kr = _korean_status(status)
        msg = f"{date} {name} 학생 {status_kr} 처리했습니다."
        if reason:
            msg += f" 사유: {reason}"
        return msg

    # ── 전체 출석 처리 ─────────────────────────────────────
    elif action == "record_all_present":
        date = parameters.get("date", _today())
        if not data["students"]:
            return "등록된 학생이 없습니다."
        if date not in data["records"]:
            data["records"][date] = {}
        for name in data["students"]:
            if name not in data["records"][date]:
                data["records"][date][name] = {
                    "status": "present",
                    "reason": "",
                    "time":   datetime.now().strftime("%H:%M")
                }
        _save(data)
        return f"{date} 전체 {len(data['students'])}명 출석 처리했습니다."

    # ── 날짜별 현황 조회 ───────────────────────────────────
    elif action == "get_status":
        date    = parameters.get("date", _today())
        records = data["records"].get(date, {})

        if not data["students"]:
            return "등록된 학생이 없습니다."

        lines        = [f"📋 {date} 출결 현황 (총 {len(data['students'])}명)"]
        absent_list  = []
        late_list    = []
        present_count = 0

        for name in data["students"]:
            rec = records.get(name)
            if rec is None:
                absent_list.append(f"{name}(미기록)")
            else:
                s = rec["status"]
                if s == "present":
                    present_count += 1
                elif s in ("absent", "sick"):
                    reason = f" ({rec['reason']})" if rec.get("reason") else ""
                    absent_list.append(f"{name}{reason}")
                elif s == "late":
                    reason = f" ({rec['reason']})" if rec.get("reason") else ""
                    late_list.append(f"{name}{reason}")
                elif s == "early":
                    reason = f" ({rec['reason']})" if rec.get("reason") else ""
                    late_list.append(f"{name}-조퇴{reason}")

        lines.append(f"✅ 출석: {present_count}명")
        if absent_list:
            lines.append(f"❌ 결석/미기록: {', '.join(absent_list)}")
        if late_list:
            lines.append(f"⏰ 지각/조퇴: {', '.join(late_list)}")

        return "\n".join(lines)

    # ── 월간 현황 조회 ─────────────────────────────────────
    elif action == "get_monthly":
        month = parameters.get("month", datetime.now().strftime("%Y-%m"))
        if not data["students"]:
            return "등록된 학생이 없습니다."

        summary = {name: {"absent": 0, "late": 0, "early": 0, "sick": 0}
                   for name in data["students"]}

        for date, records in data["records"].items():
            if not date.startswith(month):
                continue
            for name, rec in records.items():
                if name in summary and rec["status"] != "present":
                    s = rec["status"]
                    if s in summary[name]:
                        summary[name][s] += 1

        lines = [f"📅 {month} 월간 출결 요약"]
        for name in data["students"]:
            s = summary[name]
            if any(v > 0 for v in s.values()):
                detail = []
                if s["absent"] > 0: detail.append(f"결석 {s['absent']}회")
                if s["late"]   > 0: detail.append(f"지각 {s['late']}회")
                if s["early"]  > 0: detail.append(f"조퇴 {s['early']}회")
                if s["sick"]   > 0: detail.append(f"병가 {s['sick']}회")
                lines.append(f"  {name}: {', '.join(detail)}")

        if len(lines) == 1:
            lines.append(f"  {month}에 결석/지각/조퇴 기록이 없습니다.")

        return "\n".join(lines)

    # ── 학생 명단 조회 ─────────────────────────────────────
    elif action == "list_students":
        if not data["students"]:
            return "등록된 학생이 없습니다. '학생 추가' 또는 '명단 등록'으로 먼저 학생을 등록해주세요."
        return f"📌 현재 학생 명단 ({len(data['students'])}명):\n" + ", ".join(data["students"])

    # ── 엑셀 내보내기 ──────────────────────────────────────
    elif action == "export":
        try:
            import csv
            month     = parameters.get("month", datetime.now().strftime("%Y-%m"))
            save_path = _base_dir() / "data" / f"출결_{month}.csv"

            dates = sorted([d for d in data["records"] if d.startswith(month)])
            if not dates:
                return f"{month}에 기록된 출결 데이터가 없습니다."

            with open(save_path, "w", newline="", encoding="utf-8-sig") as f:
                writer = csv.writer(f)
                header = ["이름"] + dates
                writer.writerow(header)
                for name in data["students"]:
                    row = [name]
                    for date in dates:
                        rec = data["records"].get(date, {}).get(name)
                        if rec is None:
                            row.append("-")
                        else:
                            row.append(_korean_status(rec["status"]))
                    writer.writerow(row)

            return f"출결 데이터를 저장했습니다.\n저장 위치: {save_path}"

        except Exception as e:
            return f"내보내기 실패: {e}"

    else:
        return (
            "사용 가능한 명령:\n"
            "- 학생 추가: '홍길동 학생 추가해줘'\n"
            "- 출결 기록: '홍길동 결석 처리해줘'\n"
            "- 현황 확인: '오늘 출결 현황 보여줘'\n"
            "- 월간 요약: '이번 달 출결 요약해줘'\n"
            "- 엑셀 저장: '출결 파일로 저장해줘'"
        )