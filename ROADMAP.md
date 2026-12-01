# 개발 로드맵

상태: v0.2 웹 프로토타입. HTTP 인증, 관리자/참가자 UI, 코어, 기본 XLSX 연결. 실제 운영 보안·부하·Windows 빌드 검증 미완료.

| 단계 | 내용 | 완료 기준 |
|---|---|---|
| 01 | 저장소, 명세, 실행 구조 | Private 저장소 및 첫 커밋, 로컬 헬스체크 |
| 02 | SQLite 모델, 마이그레이션, 인증 | 사용자/대회/버전/시도, 관리자 분리, 재시작 유지 |
| 03 | 관리자 UI | 대회 CRUD, 긴 문장 등록, 공개/종료, 설정 |
| 04 | 참가자 UI와 타자 엔진 | 가입/로그인/대회 선택/한글 IME/종합 기록 |
| 05 | 순위와 부정행위 | 서버 측 측정, 기록 검증, 검토/무효 및 순위 |
| 06 | 입장 대기열 | FIFO, 동시 100명 상한, 만료, 자동 입장 |
| 07 | 엑셀과 백업 | 대회별 다운로드, 백업 및 복원, 민감정보 제외 |
| 08 | 운영 UI | IP 표시, 포트 설정, 복사, 시작 및 종료 |
| 09 | 테스트 | 기능/보안/2,000명 전체 요청 및 동시 100명 활성 부하/한글 IME 테스트 |
| 10 | Windows 패키징 | GitHub Actions에서 단일 EXE 생성 및 스모크 테스트 |
| 11 | 실제 환경 확인 | 승인된 사내 PC에서 설치 없는 실행, 네트워크 연결 확인 |

각 단계별 테스트 후 작은 커밋으로 진행한다. 실제 인원 데이터는 절대 GitHub에 커밋하지 않는다. 실사용 전에 Windows 및 사내 환경 검증을 완료한다.

## v0.2 확정 및 변경 사항
- 가입자 수 제한 없음. 전체 대회 합산 활성 100명, 대기 최대 500명. 정원 충원 시 추가 대기권을 발급하지 않고 수동 재접속 안내. 관리자 제외. 테스트용 설정 범위 활성 1~100, 대기 0~500. 관리 화면에서 동적 설정은 아직 미구현.
- 이 환경에서 Flask/Waitress 설치 불가로 FastAPI/Uvicorn을 채택했다. Windows 단일 EXE 목표는 유지한다.
- v0.2는 개발용이며 실제 운영 전 보안, TLS, 사내망 승인, GUI 런처, 백업 및 부하 시험이 필요하다. 상세 현황 STATUS.md 참조.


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
