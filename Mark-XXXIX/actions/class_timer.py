import sys
import threading
import time
from pathlib import Path


def _base_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).parent
    return Path(__file__).resolve().parent.parent


_active_timers: dict = {}


def _notify_windows(title: str, message: str):
    try:
        from win10toast import ToastNotifier
        toaster = ToastNotifier()
        toaster.show_toast(title, message, duration=5, threaded=True)
    except Exception:
        pass


def _play_sound():
    try:
        import winsound
        for _ in range(3):
            winsound.Beep(1000, 300)
            time.sleep(0.2)
    except Exception:
        try:
            import subprocess
            subprocess.Popen(
                ["powershell", "-c", "[console]::beep(1000,300);" * 3],
                shell=True
            )
        except Exception:
            pass


def _run_timer(timer_id: str, seconds: int, label: str):
    time.sleep(seconds)
    if timer_id in _active_timers:
        del _active_timers[timer_id]
        _notify_windows(f"타이머 종료!", f"{label} 시간이 끝났습니다!")
        _play_sound()


def class_timer(parameters: dict, player=None) -> str:
    action  = parameters.get("action", "start").lower()
    label   = parameters.get("label", "타이머").strip()
    minutes = int(parameters.get("minutes", 0) or 0)
    seconds = int(parameters.get("seconds", 0) or 0)

    if action == "start":
        total_sec = minutes * 60 + seconds
        if total_sec == 0:
            try:
                total_sec = int(str(parameters.get("minutes", "5"))) * 60
                minutes = total_sec // 60
            except ValueError:
                total_sec = 300
                minutes = 5

        if total_sec <= 0:
            return "타이머 시간을 알려주세요. 예: '5분 타이머 시작해줘'"

        timer_id = f"{label}_{int(time.time())}"
        _active_timers[timer_id] = {
            "label":    label,
            "end_time": time.time() + total_sec,
            "total":    total_sec
        }

        thread = threading.Thread(
            target=_run_timer,
            args=(timer_id, total_sec, label),
            daemon=True
        )
        thread.start()

        if minutes > 0 and seconds > 0:
            time_str = f"{minutes}분 {seconds}초"
        elif minutes > 0:
            time_str = f"{minutes}분"
        else:
            time_str = f"{seconds}초"

        return (
            f"타이머를 시작했습니다!\n"
            f"  이름: {label}\n"
            f"  시간: {time_str}\n"
            f"  시간이 끝나면 소리와 알림으로 알려드릴게요."
        )

    elif action == "status":
        if not _active_timers:
            return "현재 실행 중인 타이머가 없습니다."
        lines = ["실행 중인 타이머:"]
        now = time.time()
        for tid, info in _active_timers.items():
            remaining = max(0, int(info["end_time"] - now))
            m, s = divmod(remaining, 60)
            remain_str = f"{m}분 {s}초 남음" if m > 0 else f"{s}초 남음"
            lines.append(f"  - {info['label']}: {remain_str}")
        return "\n".join(lines)

    elif action == "cancel":
        if not _active_timers:
            return "실행 중인 타이머가 없습니다."
        if label and label != "타이머":
            to_del = [tid for tid, info in _active_timers.items()
                      if label in info["label"]]
            if to_del:
                for tid in to_del:
                    del _active_timers[tid]
                return f"[{label}] 타이머를 취소했습니다."
            return f"[{label}] 타이머를 찾을 수 없습니다."
        count = len(_active_timers)
        _active_timers.clear()
        return f"타이머 {count}개를 모두 취소했습니다."

    elif action == "preset":
        preset = parameters.get("preset", "").strip()
        presets = {
            "모둠활동": (10, "모둠 활동"),
            "발표":     (3,  "발표 시간"),
            "쉬는시간": (10, "쉬는 시간"),
            "점심":     (40, "점심 시간"),
            "퀴즈":     (5,  "퀴즈 시간"),
            "독서":     (20, "독서 시간"),
            "시험":     (40, "시험 시간"),
            "청소":     (10, "청소 시간"),
        }
        if preset in presets:
            mins, lbl = presets[preset]
            return class_timer({
                "action": "start",
                "minutes": mins,
                "label": lbl
            }, player)
        preset_list = "\n".join([f"  - {k}: {v[0]}분" for k, v in presets.items()])
        return f"사용 가능한 프리셋:\n{preset_list}"

    else:
        return (
            "타이머 사용법:\n"
            "- '5분 타이머 시작해줘'\n"
            "- '모둠활동 10분 타이머'\n"
            "- '타이머 얼마나 남았어?'\n"
            "- '타이머 취소해줘'"
        )