# TYPING CHAMPIONSHIP — v0.2 web prototype

독립형 Windows 타자대회 개발용 프로토타입. 관리자/참가자 웹 화면 및 API를 연결했다. 실제 사내 운영 및 EXE는 아직 검증되지 않았다.

## 로컬 테스트 (Windows, Python 3.12)

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

관리자 http://127.0.0.1:8081, 참가자 http://127.0.0.1:8080. 실행 창에 나타난 임시 관리자 코드로 인증하고 이름 및 문장 여러 줄을 저장/공개한다. 다른 브라우저나 시크릿 창에서 참가자 화면을 열고 가상 계정으로 테스트한다. Ctrl+C 종료. DB는 `%LOCALAPPDATA%/TypingChampionship/`에 보관하며 `--data-dir`으로 개발 경로 변경 가능하다. `--lan`은 승인된 네트워크에서 가상 데이터로만 시험하는 옵션이다. 현재 HTTP는 암호화되지 않는다. 실제 계정 및 개인정보를 사용하지 않는다.

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

## 현재 동작
- 계정 수 프로그램 제한 없음, 동시 입장 100, 대기 500, 초과 시 수동 재접속 안내. 기존 대기권 유지 및 FIFO.
- 관리자 인증, 다중 대회 생성/수정(버전 분리)/공개/종료, 문장 일괄 입력, 기록 검토 및 XLSX.
- 참가자 회원가입/로그인, 대회 선택, 순차 문장 제출, 서버 종합 점수, 개인 기록 및 대회별 순위.
- 입력 화면 붙여넣기/드래그 제한, 브라우저에서 보고된 시도 검토 표시. 자동화 완전 방지는 아님.

## 빌드
`.github/workflows/build-windows.yml` 수동 실행 시 테스트 후 PyInstaller 단일 EXE 생성을 시도하도록 구성했다. 아직 Windows에서 실행한 적이 없다. 운영용 GUI 런처, 승인된 TLS, 백업/복원, 실제 부하 및 IME 테스트 등이 필요하다.

[요구사항](REQUIREMENTS.md) · [설계](DESIGN.md) · [로드맵](ROADMAP.md) · [상태](STATUS.md) · [Codex 지침](AGENTS.md)

## v0.3 관리자 콘솔

관리자 브라우저에서 운영 현황, 대회 관리, 회원 검색, 입장 및 대기 관리, 기록 검토와 대회 버전별 순위 메뉴를 제공합니다. 전체 엑셀은 관리자 메뉴에서 다운로드합니다. 참가자 UI는 v0.2 그대로입니다. 자세한 검증 상태와 제한은 STATUS.md 참조.

## v0.4 participant UI
Responsive TYPE / ARENA participant UI, built with local HTML/CSS/JS. Live values are estimates; final results use server scoring. Optional Chromium smoke test: install playwright and browser, then `python tools/browser_smoke.py` (or specify `CHROMIUM_PATH`). This test uses an in-process TestClient bridge, not real network traffic.

### v0.5 참가자 화면
TYPE / ARENA 디자인 유지, 명예의 전당 상위 3위 시상대, 공식 개인 최고 기록 경신 표시, 타자 입력 가독성과 장문 자동 스크롤 개선. 관리자 화면 및 100명 입장/500명 대기 정책 유지.


## V0.6 desktop launcher (development branch)
- Windows EXE without arguments opens the Tk desktop launcher; source test: python app.py --gui. Existing CLI flags and --help still work.
- Start/stop both servers, select ports and approved LAN test mode, copy participant URL and temporary admin code, open browser screens.
- Back up/restore SQLite while every server version is stopped. Restore verifies schema/integrity and creates a safety backup before replacing records. Backup files include sensitive account data and must remain protected.
- Default persistent directory and V0.5 participant/admin web UI unchanged. No production TLS or load testing included.

### Optional event poster
Place a JPEG named `event-banner.jpg` beside the Windows EXE (or app.py when running from source). The participant home screen automatically replaces its original hero with this local poster when it loads; missing/unreadable images retain the original layout. No Internet connection is required. Keep internal event artwork off public repositories. Maximum file size: 8 MiB.

### V0.6 participant statistics
Public participant rankings and the participant rank API are removed; administrator rankings and XLSX remain. Participants see their own results and anonymous per-contest/version completion counts and mean CPM/accuracy/time. Mean values use accepted completed attempts averaged per user first and require at least 5 distinct users. Sentence timings use server receipt intervals and start timestamp; historic attempts have no invented timings. Existing databases are migrated on startup; legacy backups remain supported.

### V0.7 embedded arena and team branding
The offline SVG arena background is bundled in the single EXE. It is a new vector design in the previous neon arena style, not the previous raster poster. The team title is editable in administrator > 메인 화면 설정 and is saved in SQLite. Set the actual team name locally (the public repo defaults to a generic title). The participant page uses textContent and refreshes branding on page reload. Made by Famous appears in the footer. No sidecar event-banner.jpg required. Existing records and anonymous stats remain.

### V0.8 cinematic embedded arena
The participant hero now uses the generated, text-free 1672×941 JPEG artwork bundled inside the EXE (363312 bytes). Editable team title, fixed Passion4Dream and Typing Championship, participant signup/login, anonymous statistics, personal records, and Made by Famous remain. Set the team name in administrator > 메인 화면 설정; no separate image file or Internet access needed. The build checks the exact bundled JPEG SHA-256. The public repository contains generic artwork only, not the actual team name or event records.
