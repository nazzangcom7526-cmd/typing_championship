# v0.2 웹 프로토타입 개발 현황

- 회원 수 프로그램 제한 없음. 전 대회 합산 활성 100, 대기 500, 초과는 대기권 없이 거절 및 수동 재접속 안내.
- 구현: SQLite WAL/원자적 대기 배정, 계정 scrypt 해시, 복수 대회/불변 문장 버전, 순차 제출/서버 계산, 버전별 최고기록, 쿠키 입장권, 관리자 임시 코드 및 별도 포트, CSRF용 요청 헤더, 기본 인증 속도 제한, 정적 관리자/참가자 웹 화면, 붙여넣기/드래그 제한과 검토 표시, 최근 기록 검토/무효, 3시트 XLSX 다운로드(수식 주입 방지). Windows 자동 빌드 workflow 초안.
- 검증: pytest 10개 통과. 2,000개 합성 회원 및 2,000건 입장 요청(100 활성/500 대기/1,400 거절), 150개 경쟁 입장, FIFO, 기존 대기권 유지, 0명 대기 설정, 3/10문장, 버전 분리, 기록 영속성, 관리자 API 분리, 회원가입~기록~엑셀 API 흐름. 합성 회원은 실제 암호 해시를 생성하지 않음. JavaScript 문법 검사 완료. 로컬 서버 두 포트 실제 HTTP 헬스체크와 HTML 제공 확인. 실제 브라우저/Windows/600명 네트워크 부하는 미검증.
- 기본 제안: 정확도 95%, 1,200타 초과 검토, heartbeat 미수신 60초 만료, 시도 최대 2시간, 문장 최대 200개/문장당 2,000자/전체 50,000자. 장문 오타 채점 계산량 한계. 공식 순위는 대회 버전별 유효 최고 기록. 화면의 입력 제한은 악의적 자동화를 완전히 막지 못함.
- 남은 작업: 운영용 GUI 실행기, 동적 정원·대회 정책 설정, 입력 중 정확도/타수, 유휴 시간 처리(현재 접속 heartbeat만), 연습 모드, 검토 감사 로그, 관리자 회원 상세/백업 복원/대회별 엑셀 필터, 충분한 요청 제한, HTTPS, 운영 보안·개인정보·실제 Windows/IME/네트워크 부하 테스트. GitHub Windows 빌드 미실행, EXE 미생성. 실제 운영 금지.
- GitHub: 연결 설치가 stock_report_agent만 허용하므로 신규 저장소 커밋 권한 없음. Codex 실행 없음. 소스는 로컬 ZIP으로 전달.

# v0.3 관리자 콘솔 개선

- 관리자 전용 밝은 업무형 UI, 6개 메뉴(현황/대회/회원/입장대기/기록검토/순위), 전체 XLSX 다운로드 링크.
- 운영 지표 6개, 10초마다 현황 갱신, 대회별 문장 수와 현재 버전 완료 참가자 수, 편집 및 종료 확인, 문장 버전 유지.
- 회원 검색 및 50건 페이지, 기록의 대회·검토 상태·ID/이름 필터 및 50건 페이지, 버전별 최고 기록 순위, 입장권 조회·종료, 관리자 로그아웃 API 추가. 모든 신규 API 관리자 인증 및 참가자 포트 분리. 강제 퇴장은 입장권 종료이며 영구 차단 아님.
- 기존 100 입장/500 대기 정책 및 참가자 화면 유지. UI 문장 수 최대 200, 문장당 2,000자, 전체 50,000자 유지.
- 검증: pytest 12개 통과 (신규 관리자 API, 권한 분리, 조회·필터·기록 무효·순위 변경·세션 종료·로그아웃, 페이지 분리 포함), node --check 통과. 실제 Chromium 브라우저 테스트 시 로컬 URL 접근이 실행 환경 정책(ERR_BLOCKED_BY_ADMINISTRATOR)으로 차단되어 화면 렌더링 및 버튼 E2E 미검증.
- GitHub 설치 접근 대상은 여전히 stock_report_agent뿐이며 이 저장소에 커밋되지 않음. Codex 직접 실행 없음. 실제 EXE, 운영 GUI, 승인된 HTTPS/사내망, 네트워크 부하, 백업/복원 등은 남아 있음. 참가자 Canva 디자인 미착수.

# v0.4 참가자 UX 개선
- TYPE / ARENA 임시 브랜드, 다크 그린·라임, CSS 키캡 일러스트, 반응형 디자인. 관리자 UI 유지. 외부 이미지, 폰트, CDN 사용 없음.
- 대기/정원 초과/로그인/가입/대회 카드/플레이/완료/기록/순위/퇴장 화면 구현. 정원 초과 수동 재접속만. 접속 대기 화면은 heartbeat로 갱신. 한글 IME 조합 중 제출 방지, 복사·붙여넣기·드래그 차단 및 검토 플래그. 실시간 예상 타수(3초 이후 표시)와 정확도는 위치 비교 기반 추정치, 서버의 공식 편집거리 기반 산정과 다를 수 있음. 시작 응답에 실제 대회 버전/문장 수 제공.
- pytest 12개, Node 문법 검사, Chromium UI smoke test 통과. Chromium은 로컬 네트워크 URL이 차단된 환경에서 HTML/CSS/JS를 직접 로드하고 실제 FastAPI TestClient로 요청을 전달해 테스트. 가입, 로비, 플레이, 합성 IME 이벤트, 붙여넣기 차단, 3문장 제출, 검토 표시, 순위, 개인 기록, 모바일 390px 오버플로 검사, 퇴장 확인. 실제 OS 한글 IME, Windows EXE, TLS, 사내망, 실제 동시접속 부하 미검증. GitHub 권한 확인 전 커밋 없음. Canva 시안 생성 요청은 별도이며 웹 UI는 독립 구현.

# v0.5 참가자 UX 디테일
- v0.4 메인 배너·키캡·다크 그린/라임 유지. 1~3위 시상대(2/1/3 배치), 공식 순위 TOP 100, 첫 공식 기록/개인 최고 기록 경신 표시, 제시 문장/입력 구분, 장문 입력 시 현재 위치 자동 스크롤, 짧은 화면 전환 효과(모션 감소 설정 지원) 추가.
- 최고 기록 판정은 서버에서 동일 문장 버전의 기존 인정 기록과 비교(CPM, 정확도, 소요시간 순). 검토 중/무효 기록은 최고 기록 아님. DB 스키마 변경 없음.
- pytest 13개, node 문법 검사, Chromium UI smoke 통과(시상대 테스트 선수 3명 포함). 실제 OS IME, 네트워크 부하, Windows EXE, 사내망 검증은 아직 없음. 관리자 UI와 정원 정책 그대로 유지. GitHub/Codex 커밋 미실행.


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
