# Typing Championship — 상세 설계서 V1.0

상태: 설계 제안 및 개발 스캐폴드. 실제 운영 기능, Windows EXE, 사내망 검증은 미완료. 확정 요구사항은 REQUIREMENTS.md 참조. 아래의 숫자 및 정책 기본값은 관리자가 변경할 수 있는 제안이며, 공식 채점 정책은 대회 시작 전에 확정한다.

## 1. 목표와 범위
- Windows x64 단일 EXE 실행 후 서버 런처가 참가 URL, 주소 선택, 포트, 서버 상태, 관리자 화면 열기, 종료 버튼을 제공한다.
- 참가자는 설치 없이 승인된 내부망의 Edge/Chrome에서 이용. 외부 인터넷/CDN/클라우드 의존 없음. 사용자 계정 및 결과는 로컬에만 보존.
- 회원 수 프로그램 제한 없음(2,000개 합성 계정 검증 목표), 활성 입장권 최대 100(모든 대회 합산). 관리자와 대기 상태 조회는 입장 인원에 포함하지 않음. 대기 요청도 제한 및 부하 테스트 대상.
- v1 제외: 공개 인터넷 서비스, 모바일 네이티브 앱, 외부 SSO, 팀전, 영상/광고. PC 물리 키보드 기준.

## 2. 실행 및 운영
- 런처(Tkinter 제안)에서 참가자용 승인된 LAN NIC/포트(기본 8080)를 선택하고 관리자 서버(127.0.0.1:8081)를 별도로 시작. 실제 IP 탐지, 복사, 접속 가능 여부 안내, 오류 메시지. 시작/종료 및 재실행 가능. 관리자 인증은 별도 필수.
- 최초 실행: 관리자 암호 설정, 저장 경로 선택/확인, 대회 생성. 자동 공개하지 않음. 기본 개발 서버는 루프백 전용. 사내 승인 후 LAN 바인딩 및 승인된 HTTPS 구성. HTTP 평문 자격 증명 문제는 운영 전 해결; 방화벽/보안 정책을 우회하거나 자동 변경하지 않음.
- 종료 시 신규 입장 중단, 진행 중 참가자 안내, 트랜잭션 종료/백업. EXE 교체 시 데이터 경로 유지. Windows 전원 관리 및 DHCP/IP 변경 안내.
- 데이터 경로 기본안 `%LOCALAPPDATA%/TypingChampionship/` (권한과 백업 정책 검토), DB/설정/비밀키/로그/백업/내보내기 파일 분리. PyInstaller 임시 폴더에 영구 데이터 저장 금지. 업그레이드 전 백업 및 버전별 마이그레이션.

## 3. 화면과 권한
### 관리자
- 대시보드: 현재 활성 인원/대기자/가입자/유효 참가자/기록/의심 이벤트, 대회별 집계, 서버 주소.
- 대회 관리: 이름, 설명, 표시 순서, 문장, 시작/종료, 공개 상태, 연습 허용, 공식 횟수, 최소 정확도, 순위 공개 설정. 대회별 독립 집계. 초안 → 공개/진행 → 종료 → 보관; 삭제보다 보관 기본.
- 문장 편집: 행 단위 편집 및 여러 줄 일괄 붙여넣기(관리자만), 추가/삭제/재정렬/미리보기. 한 줄=한 문장, 빈 줄 제거는 명시. 문장 내부 공백/문장부호 보존. 초기 안전 상한 제안 200문장/문장당 2,000자/대회 전체 50,000자, 초과 시 오류 안내. 긴 문장 줄바꿈 표시 지원.
- 회원/기록: 검색, 필터, 계정 비활성화, 암호 초기화, 중복 입장 종료, 기록 상세 및 무효/복원 사유, 검토 로그. 일반 참가자의 비밀번호/해시 조회 불가.
- 설정: 최대 입장, 유휴 만료, 대기권 만료, 대회 정책, 저장 경로, 백업/복원, 엑셀 내보내기.
### 참가자
- 접속 → 대기/입장 → 회원가입 또는 로그인 → 대회 목록 → 규칙 및 연습 → 공식 시작(카운트다운 후) → 순서대로 전체 문장 입력 → 결과 → 개인 이력/대회별 순위.
- 입력 화면: 진행률 (i/N), 제시문(정오 표시), 입력란, 누적 시간/잠정 타수/정확도, 한글 IME 처리, 글자크기, 키보드 포커스, 오류 메시지. Enter 제출, 조합 중 Enter는 무시. 참가자 순위표는 표시명 중심(개인정보 최소화).
- 제시문 전체 사전 제공 금지(현재 문장만). 연습은 별도 기록 또는 미저장, 공식 순위에 반영하지 않음.

## 4. 채점 및 문장 버전 정책(제안)
- 대회마다 1회 도전은 모든 N문장 제출로 구성. 3문장/10문장 모두 동일한 원리. 서버가 각 제출의 현재 문장 번호, 사용자, 시도 ID, 버전, 경과 시간, 중복 제출 여부를 검증. 완료된 시도만 공식 후보.
- 정규화: Unicode NFC 및 줄바꿈 통일, 임의 공백 제거/대소문자 무시 금지. 한글 완성형은 두벌식 표준 키 입력 기준 초성/중성/종성 분해 후 복합 모음/겹받침 분해, Shift는 별도 타로 세지 않음. 영문/숫자/공백/구두점 1타. 지원하지 않는 문자는 관리자에게 경고하고 규칙 명시. 단위는 코드와 테스트에 고정.
- 종합 타수 = 전체 정답과 일치하는 유효 타자 단위 수 × 60 / 서버 기준 전체 소요 초. 각 문장 단위 문자열을 정렬하여 일치 단위 계산, 누락/추가/치환은 감점. 문장 전환 시간 포함. 문장별 단순 평균 금지.
- 정확도 제안: 전체 최종 입력/정답의 편집거리 기반 `100*(1 - 총 편집거리/총 max(정답단위,입력단위))`, 0~100 제한. 오타를 수정하면 최종 정확도에는 반영되지 않으나 수정 시간은 포함. 입력 중 오타는 참고 지표로 별도 저장. 서버가 원문과 제출문 비교하여 계산. 최소 정확도 기본 95% 제안(관리자 변경, 버전에 고정).
- 예: 유효 900타 / 90초 = 600타/분. 정답 단위 1,000, 입력 단위 1,000, 편집거리 20이면 정확도 98%. 점수는 반올림 전 값으로 비교.
- 순위: 대회+버전별 유효 공식 기록 중 ID별 최고 1개, 타수 내림차순 → 정확도 내림차순 → 소요시간 오름차순 → 제출시각/ID 순. 공식 횟수 기본 제한 없음 제안. 중도 포기/만료는 별도 상태로 남기되 공식 순위 제외. 서버 재시작 시 진행 중 시도 중단 처리(완료 기록 유지).
- 문장/채점 규칙 수정 시 새 불변 버전 생성; 기존 시도는 시작 당시 버전 유지, 순위 혼합 금지. 공식 운영 중 수정하면 새 버전을 명확히 표시. 대회 이름 변경 이력 기록.

## 5. 대기열 및 동시성
- 상태: WAITING → ADMITTED → RELEASED/EXPIRED. 무작위 불투명 토큰 + FIFO 증가 순번(발급 번호)과 실시간 앞 대기 인원 구분. 관리자는 별도.
- SQLite BEGIN IMMEDIATE 또는 단일 원자적 admission 서비스로 정원 검사와 배정 함께 처리. 토큰/계정별 활성권 유일 제약; 새 대기자는 기존 대기자를 추월하지 않음. 자동 입장권 발급은 빈자리 발생 시 순서대로. 미응답 대기자는 만료 후 다음 순번으로 이동.
- 상태 polling 3~5초 + jitter, 입력 중 타이핑은 브라우저에서 처리하고 문장 제출 및 활동 heartbeat만 서버 통신. 새로고침 시 같은 브라우저 토큰 유지, 동일 ID 중복 활성 세션 차단. 대기권/입장권 유효성 모든 관련 API에서 검사.
- 기본 제안: 대기 heartbeat 5초/대기권 무응답 60초, 활성 heartbeat 15초, 연결 이탈 60초, 실제 유휴 5분. 공식 시도 최대 시간은 문장 길이 고려하여 별도 대회 설정; 장문 도전 강제 종료 금지. 장시간 유지 정책 관리자 설정. 최대 입장 정원 하향 시 기존 진행자는 종료할 때까지 유지하고 신규 입장 차단.
- 로그아웃/정상 퇴장 즉시 해제, 탭 종료는 heartbeat 만료로 해제. 재시작 시 대기/활성 세션 초기화 및 재입장 안내. 대기권 DoS/중복 탭 방지, IP만으로 이용자를 식별하지 않음.

## 6. 부정행위 및 보안
- 참가자 제시문 복사/선택/우클릭 제한, 입력란 paste/drop/beforeinput에서 붙여넣기 차단, 자동완성/맞춤법/자동교정 비활성 요청. 키보드 조합과 브라우저 접근성 고려. 차단할 수 없는 기능이 있음을 안내.
- 서버 시간, 순서/시도 nonce, 입력 단위 및 소요시간 검증, 중복/재전송 방지. 짧은 시간 대량 입력, 비정상 패턴, 화면 이탈 등을 검토 이벤트로 기록. 원본 키 입력 스트림을 과도하게 수집하지 않음. 정상 IME 조합 및 빠른 숙련자를 자동 부정으로 단정하지 않음.
- 기본 제안: 명시적 금지 입력은 차단 및 경고; 반복은 검토 또는 규칙에 따른 무효 처리, 매크로 의심은 관리자 판정. 모든 판정은 사유/시각 기록. 브라우저만으로 자동화 완전 차단 불가능.
- 암호는 솔트 기반 scrypt/Argon2id 해시, 세션 토큰 임의 생성, CSRF 보호, 세션 만료/회전, 속도 제한, 서버 입력 검증, SQL 매개변수화, XSS 방지, 관리자/참가자 API 완전 분리, 안전한 쿠키 및 승인된 HTTPS. 공개 저장소에는 회사 정보/참가자 데이터/비밀키 금지. 개인정보 보존/파기 및 조직 승인 필수.

## 7. 데이터 모델
| Table | 주요 필드 | 규칙 |
|---|---|---|
| users | id, login_id, display_name, department_optional, password_hash, active, created_at | login_id unique, 최소 정보 |
| admins | id, login_id, password_hash, active | 참가 계정과 별도 |
| contests | id, title, state, active_version_id, created_at | 대회 단위 |
| contest_versions | id, contest_id, version_no, scoring_policy, published_at | 불변, contest+version unique |
| sentences | id, version_id, ordinal, text, unit_count | version+ordinal unique |
| attempts | id, user_id, version_id, mode, state, started_at, ended_at, elapsed_ms, correct_units, accuracy, cpm, review_state | 완료 시 원자 저장 |
| attempt_sentences | attempt_id, sentence_id, ordinal, elapsed_ms, submitted_text, correct_units, edit_distance | attempt+ordinal unique; 보존정책 적용 |
| queue_tickets | id, token_hash, sequence, user_id, state, heartbeat_at, expiry_at | 정원 원자 제어 |
| integrity_events | id, attempt_id, event_type, timestamp, severity | 개인정보 최소화 |
| audit_log | id, admin_id, action, target, reason, timestamp | 판정/설정 변경 추적 |
| settings | key, value | 검증된 설정 |
- SQLite WAL, busy_timeout, foreign_keys, 사용자/버전/상태 인덱스. 문장 제출 및 결과 확정 트랜잭션. 온라인 backup API 사용(실행 중 DB 파일 단순 복사 금지).

## 8. API/모듈 개요
- 참가 서버: GET /, POST /api/queue/join, GET /api/queue/status, POST /api/queue/heartbeat, POST /api/auth/register, POST /api/auth/login, POST /api/auth/logout, GET /api/contests, POST /api/attempts/start, POST /api/attempts/{id}/sentence, POST /api/attempts/{id}/abandon, GET /api/attempts/{id}, GET /api/me/history, GET /api/contests/{id}/leaderboard.
- 관리자 서버: /admin 및 /api/admin/* (auth, contests/versions, users, attempts/review, queue, settings, export, backup). 관리자 API는 참가 앱에 등록하지 않음. CSRF와 권한 확인.
- 프로젝트 구조: launcher.py; championship/{db.py,models.py,auth.py,scoring.py,queue.py,attempts.py,admin.py,player.py,exports.py,config.py}; templates/{admin,player}; static/{css,js}; tests/; .github/workflows/{ci.yml,build-windows.yml}. v0.2는 app.py에 HTTP API, championship/web에 정적 화면, storage.py/scoring.py에 도메인 로직을 구현했다. 위 API 경로/모듈은 목표 설계이며 실제 구현은 app.py 참조.

## 9. Excel/백업
- 대회/버전/기간 선택 내보내기. 시트: 대회별 순위, 개인 최고 기록, 전체 도전, 문장별 상세, 회원 현황, 검토 이벤트. ID/표시명/소속(옵션)/대회/버전/타수/정확도/시간/도전번호/제출시각/유효상태 포함. 비밀번호/해시/토큰 미포함. 수식 주입 방지, 시간대 명시, 수치 셀 형식. 전체 데이터 접근은 관리자만.
- 백업: 수동 및 주기적 백업(기본 하루 1회 제안), 복원 전 확인 및 현재 DB 백업. 사용자 요청/보존정책에 따른 삭제. 버전 업그레이드 검증.

## 10. 개발/검증 순서
1. v0.1: 인증/DB/대회 및 문장 버전 CRUD, 기본 관리자/참가자 UI. 3/10문장 등록과 선택, 재시작 후 유지.
2. v0.2: IME 입력, 점수 엔진과 단위 테스트, 문장별 제출 및 종합 기록/순위. 순서 위조/중복 제출/서버 시간 검증.
3. v0.3: 100명 FIFO 대기열, 새로고침/중복 ID/만료/퇴장, 금지 입력 및 검토, 관리자 운영 UI.
4. v0.4: XLSX 내보내기, 백업/복원, 보안 점검, 접근권한 테스트.
5. v0.9: Windows 런처, PyInstaller --onefile, Windows CI 테스트 후 빌드 artifact. Python 미설치 PC에서 스모크 테스트. GitHub Release 배포는 비공개 및 운영 승인 후.
6. v1.0: 등록 계정 2,000명, 100 활성+최대 1,900 대기 시나리오, 동시 101명 입장 경쟁, 100 동시 제출, 정원 조절 및 재시작, 한글 IME Edge/Chrome, 관리자 차단/부정입력/엑셀/복구, 인터넷 없는 환경 검증. 테스트 PC 사양 기록. p95 API 응답 1초 미만(대기 상태/일반 API 목표, 실제 측정 후 조정), 정원 초과 0, 완료 기록 유실/중복 0. 운영 PC 권한 및 승인된 네트워크 접근 확인 후 실사용.

## 11. 변경 관리
- GitHub private repository, main 보호, 기능별 브랜치/작은 커밋/PR, CI 통과 후 병합. 실제 조직 브랜드/문장/계정/DB는 로컬 설정에서만 주입. 공개 저장소 기간에는 일반적인 소스와 문서만 커밋.
- Codex는 AGENTS.md, REQUIREMENTS.md, DESIGN.md, ROADMAP.md를 읽고 구현한다. 기능마다 테스트/변경 파일/미완료/보안 한계 보고. 설계 변경은 문서 갱신. 초기 버전은 실제 운영 금지.

## v0.2 확정 및 변경 사항
- 가입자 수 제한 없음. 전체 대회 합산 활성 100명, 대기 최대 500명. 정원 충원 시 추가 대기권을 발급하지 않고 수동 재접속 안내. 관리자 제외. 테스트용 설정 범위 활성 1~100, 대기 0~500. 관리 화면에서 동적 설정은 아직 미구현.
- 이 환경에서 Flask/Waitress 설치 불가로 FastAPI/Uvicorn을 채택했다. Windows 단일 EXE 목표는 유지한다.
- v0.2는 개발용이며 실제 운영 전 보안, TLS, 사내망 승인, GUI 런처, 백업 및 부하 시험이 필요하다. 상세 현황 STATUS.md 참조.
