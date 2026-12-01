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


## v0.8R — 2026-12-01 reconstructed from v0.5
- Restores the requested 11/30 features; not a byte-identical recovery of the missing v0.8 archive.
- Windows EXE starts a Tk launcher when double-clicked; start/stop, participant URL copy and admin launch. LAN opt-in, local admin only. Existing CLI remains available.
- Participant rank endpoint removed; admin rank and Excel preserved. Participant sees own records plus version-scoped aggregate counts; averages require at least five distinct accepted participants. Sentence speed is available only for newly timed records. Equal-weight per-user averages. No names or IDs returned.
- Editable team title persisted locally; generic default to avoid publishing organization details. Set desired team locally in admin. Offline text-free recreated SVG arena and separate HTML headings, Passion4Dream, Made by Famous, centered login/register.
- Existing SQLite records retained via additive tables for settings and sentence timings. 100 active / 500 waiting unchanged.
- Tests updated for privacy and aggregate threshold; Windows build workflow must run before downloadable EXE is verified. Actual Windows GUI and LAN load tests still required. HTTP is unencrypted; use only approved synthetic test environment. Launcher stops child process; confirm no games in progress before stopping.
- Build: Actions > Build Windows prototype > Run workflow (main), then download Typing_Championship_Windows_Prototype artifact after successful test/build.


## v0.9 — 2026-12-01
- Windows GUI rebuilt after thank-you event pattern: automatically detects local IPv4 candidates (route, Windows adapter enumeration, hostname), allows choosing IP and ports, previews share URL, copies/opens participant/admin URL, displays temporary admin code, opens admin browser after both health checks, cooperative stop-file shutdown. Default localhost; select approved LAN and a detected IP to share. Admin remains loopback only. Bind ports before database migration/reset.
- Participant signup minimum 5 characters (maximum 128); existing password hashes and accounts preserved. Admin code policy unchanged.
- Official active timing: first input/IME composition sends sentence-start; server records timestamp once per ordinal (repeat is idempotent), requires start before submit, measures until submit arrives, sums active seconds only. Within-sentence pauses and correction count; between-sentence waits do not. Browser timer is provisional; network latency affects server receipt times; browser cannot fully prevent automation. Overall speed is total matched keystroke units / active seconds * 60, not simple sentence average.
- DB migration adds timing_mode to versions and sentence_starts table; current legacy versions are cloned once to new active versions (including closed contests, state preserved), preserving previous version IDs and records. Old and new rankings/statistics remain separate. Legacy mode remains available internally for regression tests. Existing DB backup recommended before update.
- Result shows sentence-level CPM, accuracy, active duration; Excel includes measurement mode, new sentence-detail sheet. Admin ranking version selector labels old/new modes. Existing public ranking remains hidden; aggregate privacy threshold remains five distinct accepted participants.
- Added API regression test for 5-char password, missing start, duplicate start, 20-second pause exclusion, 9 units / 15 active seconds = 36 CPM, migration and separated leaderboard. Updated browser smoke for active mode; these tests have not been executed in this session. Existing Windows workflow runs pytest before packaging; actual EXE/GUI/IME/LAN testing still required.
- Build from GitHub Actions > Build Windows prototype > Run workflow > main; download Typing_Championship_Windows_Prototype after success. No actual company data in GitHub; HTTP LAN only for approved synthetic testing.


## V1.0 — 2026-12-01: Finger Warm-up
- Existing official competition and V0.9 active sentence timing remain; new independent warm-up game shares login/admission (100 active + 500 wait) and local SQLite only.
- 100 distinct independently curated traditional Korean proverbs preloaded once; all assets offline. Random one-at-a-time selection avoids immediate repeat when two or more active proverbs exist.
- Closed by default; administrator opens/closes, sets minimum accuracy (default 95%), searches/adds/edits/removes active proverbs (max 1,000). Edits create new text IDs; old records retained. Closing cancels unfinished warm-up rounds only. Reset while closed creates a new season; earlier data remains in Excel.
- First input or Hangul IME start begins server measurement; first Enter submits and shows score, second Enter displays next random proverb with autofocus; held Enter ignored; ESC returns to lobby. Result/ready wait not counted. Numeric personal/global/per-proverb best scores shown without participant names; accepted records only, speed/accuracy/time ordering. Warm-up not part of official ranking.
- Existing review rules retained (paste/drop flagged, accuracy threshold, >1,200 CPM pending); server start/submit time and idempotent submission, no client-supplied time. Browser cannot fully prevent automation. Different proverb lengths affect CPM comparisons.
- Administrator warm-up page with participation counts, paginated review, and dedicated Excel (all seasons, individual best and proverb best); original official export unchanged. Additional DB tables are additive.
- Added automated tests for seed/closed default, opening and closing, non-repeat, first-start/idempotence, accepted records and record updates, permissions, season reset and separate export. Tests have not yet run in this session; GitHub Actions runs pytest before Windows packaging. Actual PC/IME/LAN/load tests remain unverified.
- Build: Actions > Build Windows prototype > Run workflow (main), then Artifacts > Typing_Championship_Windows_Prototype after success. Backup DB before replacing executable; approved HTTP LAN synthetic test only.
