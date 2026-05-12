import json
import subprocess
import sys
import time
from pathlib import Path

try:
    import pyautogui
    pyautogui.FAILSAFE = True
    pyautogui.PAUSE    = 0.06
    _PYAUTOGUI = True
except ImportError:
    _PYAUTOGUI = False

try:
    import pyperclip
    _PYPERCLIP = True
except ImportError:
    _PYPERCLIP = False

def _base_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).parent
    return Path(__file__).resolve().parent.parent

def _get_os() -> str:
    try:
        cfg = json.loads(
            (_base_dir() / "config" / "api_keys.json").read_text(encoding="utf-8")
        )
        return cfg.get("os_system", "windows").lower()
    except Exception:
        return "windows"


def _require_pyautogui():
    if not _PYAUTOGUI:
        raise RuntimeError("PyAutoGUI not installed. Run: pip install pyautogui")


def _paste_text(text: str) -> None:
    _require_pyautogui()

    os_name = _get_os()
    paste_hotkey = ("command", "v") if os_name == "mac" else ("ctrl", "v")

    if _PYPERCLIP:
        pyperclip.copy(text)
        time.sleep(0.15)
        pyautogui.hotkey(*paste_hotkey)
        time.sleep(0.1)
    else:
        pyautogui.write(text, interval=0.03)


def _clear_and_paste(text: str) -> None:
    _require_pyautogui()
    os_name = _get_os()
    select_all = ("command", "a") if os_name == "mac" else ("ctrl", "a")
    pyautogui.hotkey(*select_all)
    time.sleep(0.1)
    pyautogui.press("delete")
    time.sleep(0.1)
    _paste_text(text)

def _open_app(app_name: str) -> bool:
    _require_pyautogui()
    os_name = _get_os()

    try:
        if os_name == "windows":
            pyautogui.press("win")
            time.sleep(0.5)
            _paste_text(app_name)
            time.sleep(0.6)
            pyautogui.press("enter")
            time.sleep(2.5)
            return True

        elif os_name == "mac":
            result = subprocess.run(
                ["open", "-a", app_name],
                capture_output=True, text=True, timeout=10,
            )
            if result.returncode != 0:
                result = subprocess.run(
                    ["open", "-a", f"{app_name}.app"],
                    capture_output=True, text=True, timeout=10,
                )
            time.sleep(2.5)
            return result.returncode == 0

        else: 
            launched = False
            for launcher in [
                ["gtk-launch", app_name.lower()],
                [app_name.lower()],
            ]:
                try:
                    subprocess.Popen(
                        launcher,
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                    )
                    launched = True
                    break
                except FileNotFoundError:
                    continue
            time.sleep(2.5)
            return launched

    except Exception as e:
        print(f"[SendMessage] ⚠️ Could not open {app_name}: {e}")
        return False


def _open_browser_url(url: str) -> bool:
    import webbrowser
    try:
        webbrowser.open(url)
        time.sleep(4.0) 
        return True
    except Exception as e:
        print(f"[SendMessage] ⚠️ Could not open browser: {e}")
        return False

def _search_in_app(query: str) -> None:
    _require_pyautogui()
    os_name = _get_os()
    search_hotkey = ("command", "f") if os_name == "mac" else ("ctrl", "f")

    pyautogui.hotkey(*search_hotkey)
    time.sleep(0.5)
    _clear_and_paste(query)
    time.sleep(1.0)

def _desktop_send(app_name: str, receiver: str, message: str) -> str:
    if not _open_app(app_name):
        return f"Could not open {app_name}."

    time.sleep(1.0)
    _search_in_app(receiver)
    pyautogui.press("enter")
    time.sleep(0.8)

    _paste_text(message)
    time.sleep(0.2)
    pyautogui.press("enter")
    time.sleep(0.3)
    return f"Message sent to {receiver} via {app_name}."

def _send_whatsapp(receiver: str, message: str) -> str:
    return _desktop_send("WhatsApp", receiver, message)

def _send_telegram(receiver: str, message: str) -> str:
    return _desktop_send("Telegram", receiver, message)

def _send_signal(receiver: str, message: str) -> str:
    return _desktop_send("Signal", receiver, message)


def _send_discord(receiver: str, message: str) -> str:
    return _desktop_send("Discord", receiver, message)


def _send_instagram(receiver: str, message: str) -> str:
    _require_pyautogui()

    if not _open_browser_url("https://www.instagram.com/direct/new/"):
        return "Could not open Instagram in browser."

    _paste_text(receiver)
    time.sleep(1.5)

    pyautogui.press("down")
    time.sleep(0.3)
    pyautogui.press("enter")   
    time.sleep(0.4)

    for _ in range(4):
        pyautogui.press("tab")
        time.sleep(0.15)
    pyautogui.press("enter")
    time.sleep(2.0)

    _paste_text(message)
    time.sleep(0.2)
    pyautogui.press("enter")
    time.sleep(0.3)

    return f"Message sent to {receiver} via Instagram."


def _send_messenger(receiver: str, message: str) -> str:
    _require_pyautogui()

    if not _open_browser_url("https://www.messenger.com/"):
        return "Could not open Messenger in browser."


    _search_in_app(receiver)
    time.sleep(0.5)
    pyautogui.press("down")
    time.sleep(0.3)
    pyautogui.press("enter")
    time.sleep(1.0)

    _paste_text(message)
    time.sleep(0.2)
    pyautogui.press("enter")
    time.sleep(0.3)

    return f"Message sent to {receiver} via Messenger."


def _send_kakaotalk(receiver: str, message: str) -> str:
    _require_pyautogui()
    import pyautogui
    import time
    import os
    import subprocess
    import pygetwindow as gw

    pyautogui.FAILSAFE = False
    pyautogui.PAUSE = 0.1

    # 1단계: 카카오톡 실행
    kakao_wins = [w for w in gw.getAllWindows() if w.title == "카카오톡"]
    if not kakao_wins:
        exe = r"C:\Program Files (x86)\Kakao\KakaoTalk\KakaoTalk.exe"
        if os.path.exists(exe):
            subprocess.Popen(exe)
        else:
            _open_app("KakaoTalk")
        time.sleep(4.0)
        kakao_wins = [w for w in gw.getAllWindows() if w.title == "카카오톡"]

    if not kakao_wins:
        return "카카오톡을 열 수 없습니다."

    # 2단계: 메인창 활성화
    win = kakao_wins[0]
    win.activate()
    time.sleep(1.0)

    wx, wy, ww, wh = win.left, win.top, win.width, win.height

    # 3단계: 돋보기 버튼 클릭 (친구추가 버튼 왼쪽, 우상단에서 -70px)
    search_btn_x = wx + ww - 70
    search_btn_y = wy + 25
    pyautogui.click(search_btn_x, search_btn_y)
    time.sleep(1.0)

    # 4단계: 통합검색창에 이름 입력
    pyautogui.hotkey("ctrl", "a")
    time.sleep(0.1)
    _paste_text(receiver)
    time.sleep(1.8)

    # 5단계: 검색 결과 첫 번째 항목 클릭 (검색창 아래 첫 번째 이름)
    result_x = wx + ww // 2
    result_y = wy + 160
    pyautogui.click(result_x, result_y)
    time.sleep(2.5)

    # 6단계: 열린 채팅창 찾기
    all_wins = gw.getAllWindows()
    chat_wins = [w for w in all_wins
                 if receiver in w.title
                 and w.title != "카카오톡"
                 and w.width > 100]
    if not chat_wins:
        chat_wins = [w for w in all_wins
                     if "카카오" in w.title and w.height > wh and w.width > 100]
    if not chat_wins:
        return f"'{receiver}' 채팅창을 찾을 수 없습니다. 친구 이름을 정확히 말해주세요."

    chat_win = chat_wins[0]
    chat_win.activate()
    time.sleep(0.5)

    cw_x = chat_win.left
    cw_y = chat_win.top
    cw_w = chat_win.width
    cw_h = chat_win.height

    # 7단계: 메시지 입력창 클릭 (하단 중앙)
    input_x = cw_x + int(cw_w * 0.45)
    input_y = cw_y + int(cw_h * 0.93)
    pyautogui.click(input_x, input_y)
    time.sleep(0.5)

    # 8단계: 메시지 입력
    _paste_text(message)
    time.sleep(0.5)

    # 9단계: 엔터로 전송
    pyautogui.press("enter")
    time.sleep(0.5)

    return f"카카오톡으로 {receiver}에게 메시지를 전송했습니다."


_PLATFORM_MAP = [
    ({"whatsapp", "wp", "wapp"},                           _send_whatsapp),
    ({"telegram", "tg"},                                   _send_telegram),
    ({"instagram", "ig", "insta"},                         _send_instagram),
    ({"signal"},                                           _send_signal),
    ({"discord"},                                          _send_discord),
    ({"messenger", "facebook", "fb"},                      _send_messenger),
    ({"kakaotalk", "kakao", "카카오톡", "카카오", "카톡"},  _send_kakaotalk),
]


def _resolve_platform(platform_str: str):
    key = platform_str.lower().strip()
    for keywords, handler in _PLATFORM_MAP:
        if any(k in key for k in keywords):
            return handler
    return lambda r, m: _desktop_send(platform_str.strip().title(), r, m)


def send_message(
    parameters: dict,
    response=None,
    player=None,
    session_memory=None,
) -> str:
    params       = parameters or {}
    receiver     = params.get("receiver", "").strip()
    message_text = params.get("message_text", "").strip()
    platform     = params.get("platform", "whatsapp").strip()

    if not receiver:
        return "Please specify a recipient."
    if not message_text:
        return "Please specify the message content."
    if not _PYAUTOGUI:
        return "PyAutoGUI is not installed — cannot control the desktop."

    preview = message_text[:50] + ("…" if len(message_text) > 50 else "")
    print(f"[SendMessage] 📨 {platform} → {receiver}: {preview}")
    if player:
        player.write_log(f"[msg] {platform} → {receiver}")

    try:
        handler = _resolve_platform(platform)
        result  = handler(receiver, message_text)
    except Exception as e:
        result = f"Could not send message: {e}"

    print(f"[SendMessage] {'✅' if 'sent' in result.lower() else '❌'} {result}")
    if player:
        player.write_log(f"[msg] {result}")

    return result