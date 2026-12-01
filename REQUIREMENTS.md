# TYPING CHAMPIONSHIP — 개발 요구사항

## 목표 및 운영 환경
Windows 단일 EXE를 운영자 PC에 복사해 실행하면 로컬 웹 서버가 시작되고, 운영자가 참가자용 사내 IP 주소를 공유한다. 참가자는 브라우저로 접속하며 별도 설치가 없다. 인터넷, CDN, 외부 서비스 없이 동작해야 한다. 실제 사내 보안 승인과 네트워크 연결 가능 여부는 운영자가 확인한다.

## 필수 기능 (확정)
- 가입자 수 프로그램 제한 없음(2,000개 합성 계정 검증), 동시 활성 입장 100명 및 최대 500명 대기 시나리오 검증.
- 관리자 화면과 참가자 화면 분리. 관리자는 서버 PC의 루프백 인터페이스에서만 접속 가능한 별도 관리 포트와 인증을 사용한다. 참가자 포트에는 관리 API를 노출하지 않는다.
- 관리자는 이름을 지정하여 여러 대회를 생성, 수정, 공개, 종료할 수 있다. 대회별 문장은 3개, 10개 등 개수와 길이를 자유롭게 설정하고 순서 변경 및 추가/삭제가 가능해야 한다. 기술적 입력 상한은 명시하고 운영에 충분히 크게 설정한다.
- 참가자는 대회를 선택하고 등록된 모든 문장을 순서대로 입력한다. 전체 문장 완료 시 한 번의 공식 종합 기록으로 저장한다. 대회별 순위와 기록은 독립적이다.
- 회원가입과 로그인, 개인 ID 기반 기록 관리. 비밀번호는 적절한 해시로 저장하며 평문으로 보관하지 않는다. 이름/소속 등 개인정보는 운영에 필요한 최소한만 수집한다.
- 최대 동시 입장 참가자 100명 (전체 대회 합산). 초과 시 FIFO 대기번호 발급, 실시간 앞 대기 인원 표시, 빈자리 발생 시 자동 입장. 관리자 별도. 동일 계정 중복 입장 제한, 새로고침 시 대기번호 유지, 이탈 및 유휴 시간 만료 처리.
- 복사, 붙여넣기, 드래그 입력, 자동완성 차단 및 비정상 입력 감지. 한글 IME 조합 과정은 정상 처리한다. 서버에서 경과 시간과 시도 상태를 검증하고 의심 기록을 구분한다. 브라우저에서 매크로/개발자 도구를 완전 차단할 수 없으므로 감지 결과만으로 부정행위를 확정하지 않는다.
- 기록은 로컬 SQLite에 영구 저장. EXE 교체 또는 재실행 시 데이터 보존. 대회/회원/시도/문장별 상세/의심 이벤트/설정 저장. DB와 비밀키는 EXE 임시 추출 폴더가 아닌 지속 가능한 사용자 데이터 디렉터리에 보관한다.
- 관리자 전용 Excel(.xlsx) 내보내기: 대회별 순위, 개인 최고 기록, 전체 시도 기록, 가입 현황, 문장별 상세 및 부정행위 검토 상태. 비밀번호/해시/토큰은 절대 포함하지 않는다. 수식 주입 방지.
- 실행 시 참가자용 IP와 포트 표시 및 복사, 서버 시작/종료, 오류 표시. 복수 NIC가 있으면 주소 선택. 서버는 승인된 사내 네트워크에만 운영하고 공용 인터넷에 노출하지 않는다.

## 설계 제안 (구현 전 또는 관리자 설정으로 확정)
- 공식 타수: 정확히 일치한 입력의 한글 자모/영문 등 정의된 타자 단위를 총 경과 초로 나누고 60을 곱한다. 문장별 속도 단순 평균 금지. 띄어쓰기/구두점/삭제/오타/조합/수정 기준을 문서화하고 동일한 규칙 적용. 정확도는 전체 입력 기준. 단위 정의가 확정되기 전 공식 순위 사용 금지.
- 시도 시작부터 마지막 문장 제출까지 서버 경과 시간 측정; 문장 전환 시간 포함. 시도별 고유 ID와 중복 제출 방지. 제출은 서버 검증 후 한 트랜잭션으로 저장한다.
- 문장 변경 시 버전 생성, 진행 중 시도에는 시작 당시 버전 고정, 다른 버전 기록은 별도 순위. 이름만 수정하는 경우도 이력 기록.
- 순위: 유효한 최고 타수 우선, 동률이면 정확도, 소요시간, 제출시각 순 (제안). 시도 횟수/연습 모드/대회 기간/유휴 시간/입장 유지 시간/허용 정확도는 관리자 설정으로 제어.
- 유휴 시간 기본 5분 제안. 로그인 전 대기권은 임의 토큰으로 발급하고 로그인 후 계정에 연결. 대기권/입장권의 상태 전환은 원자적으로 처리. 100명 제한은 활성 참가자 세션에 적용하며 대기자의 상태 조회와 관리자는 별도 처리.
- 보안: CSRF 방지, 권한 검사, 비밀번호 해시, 로그인/대기 요청 속도 제한, 입력 검증, SQLite 매개변수화 쿼리, 트랜잭션, 개인정보 보존 및 삭제 정책. 승인된 HTTPS 사용 권장; 평문 HTTP에서 비밀번호 전송 위험은 실제 운영 전 해결.
- 백업/복원, 대회 초기화 확인, 데이터 마이그레이션 및 관리자 감사 로그.

## 수용 테스트
1. Windows 테스트 PC에서 Python 없는 상태로 EXE 실행, 주소 확인, 다른 허용된 PC에서 접속.
2. 3문장과 10문장 대회 생성 후 각 전체 기록 저장 및 순위 독립 확인.
3. 회원가입/로그인/중복 로그인/재시작 후 기록 유지 확인.
4. 2,000명 등록 및 2,000건 접속 시도 시나리오, 101명 이상 동시 요청 시 활성 입장 100명 이하, FIFO 및 만료/새로고침/재접속 검증. 경쟁 상태 및 100명 실제 부하 테스트.
5. 한글 IME, 오타 수정, 붙여넣기/드롭, 비정상 입력과 점수 조작 요청 검증.
6. 문장 변경 후 기존 기록 유지 및 버전 분리 확인.
7. Excel의 모든 시트, 숫자 및 한글, 개인정보 최소화, 수식 주입 방지 확인.
8. 참가자 포트의 관리 기능 차단, 세션/인증/CSRF/요청 제한 검증.
9. 외부 인터넷 차단 상태에서 모든 핵심 기능 사용 확인. 업그레이드/백업/복원 테스트.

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
