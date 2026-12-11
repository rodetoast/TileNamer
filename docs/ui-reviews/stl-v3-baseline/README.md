# STL V3 — (5) TileNamer 현황 조사

2026-12-11 · [실행 소스 26819e0](https://github.com/rodetoast/TileNamer/commit/26819e061aa7c2f312c8c8be75699bbbc3d97469) · Windows 네이티브 Qt 플랫폼, 배율 150% · 소스 표시 v0.1.6.

## 소스와 운영

- 개발 PC Desktop의 실제 원본은 `main` / `8ba7a1e47d84888c06ea3913482c79db9b72eb02`, origin은 `rodetoast/TileNamer`다. 추적된 미커밋 파일은 placement_window.py, preferences.py, theme.py, ui.py, test_guide_overlay.py이며 신규 test_post_v016_ux.py도 로컬에 있다. 이 파일을 포함한 소스·테스트와 진입점·규칙·아이콘을 Git blob으로 비교했고 원격 보존본과 차이가 없다. 로컬 변경은 그대로 남아 있다.
- GitHub의 `codex/migration-checkpoint-20261117`은 조사 시작 시 `26819e0`과 일치했다. 해당 커밋의 별도 복제본으로 실행했다. 로컬 전용 Aseprite 원본, 프로젝트 JSON, 배포 산출물은 조사 자료에서 제외했다.
- 운영은 v0.1.6 RC3, app_id `tilenamer`다. [Rod19](https://github.com/rodetoast/creative-group-releases/releases/tag/rodetoast-catalog-000019)와 개발 소스의 버전 표기가 같아도 UI 구현은 다르다. 운영 RC3 기준 소스는 `8ba7a1e`다.
- 보존본은 Light/Dark 의미별 색상, 상단 배치 미리보기 버튼, 새 프로필의 예시 OFF·진단 ON, 독립 토글·투명도 저장을 포함한다. 미리보기의 진단 토글은 그리기만 제어하므로 하단 집계는 유지된다.

## 실행 화면

고유한 두 레이어를 가진 192×128 합성 Aseprite 문서로 시험했다. 아래는 실제 PySide6 위젯의 Windows 캡처다. 메인 이미지의 100%는 앱 확대율이며 Windows 배율과 별개다.

| 화면 | 관찰 |
| --- | --- |
| [01 작업 공간 · Light](01-workspace-light.png) | 타일 종류, 선택 모드, 실제 등록 결과와 출력 경로 및 기존 PNG 수 |
| [02 레이어·격자 · Light](02-aseprite-grid-light.png) | 실제 Aseprite CLI의 두 레이어, 32×32 격자, 고급 정렬과 오프셋 설정 |
| [03 Solid · Light](03-preview-empty-light.png) | 등록 0건, 예시·진단 OFF. 캔버스에는 빈 격자가 보이며 하단 누락 집계는 유지 |
| [04 Platform · Dark](04-preview-platform-dark.png) | 실제 등록 타일과 공개 저장소 내장 예시 ON, 진단 55%, 준비 3/3 |
| [05 도움말 · Dark](05-help-dark.png) | 사용법과 입력 형식·등록 동작 안내 |
| [06 제품 정보 · Dark](06-about-icon-dark.png) | 기존 제품 아이콘과 소스 표시 버전 |

## 관찰과 다음 구현 제안

| 구분 | 확인 결과 | 개선 제안 |
| --- | --- | --- |
| 기능 결함 · 재현 | 합성 출력 계획에서 유효 영역 다음에 범위를 벗어난 영역을 넘기면 첫 PNG는 저장되고 두 번째는 실패한다. UI는 예외를 일반 실패로 표시하는 코드 경로이며 부분 저장 개수는 표시하지 않는다. 정상 UI 조작만으로 이런 계획을 만드는 경로는 미확인이다. | 변경 전에 모든 crop·대상 점검. 쓰기 단계 실패 시 완료 파일과 실패 파일을 구분하고 덮어쓰기 복구 정책을 명시한다. |
| 레이어 상태 · 화면 | 고급 설정의 격자 자동 감지 불확실 문장이 패널 끝에서 잘린다. 현재 기준, 레이어별 격자 검출값, 실제 픽셀 위치 보정은 한 패널에 모여 있으며 용어가 섞여 있다. | 상태 문구 줄바꿈과 보조 텍스트 처리. 격자 기준과 픽셀 보정을 위계·단위로 구분한다. |
| Preview · 화면 | 미등록 Solid 종합에서 14개 누락 상세 줄이 하단 공간을 크게 차지한다. 예시·진단 토글에 각각 동일한 '투명도'가 붙고 '준비 0 / 20'과 '누락 82'의 집계 단위가 화면에 없다. | 하단 요약에 역할/셀 단위를 표시하고 상세는 접을 수 있게 한다. 예시와 진단 슬라이더 이름을 각각 명시한다. |
| 화면 위계 · 화면/소스 | 3분할 구조, 얇은 경계, 실제 작업 이미지와 결과 썸네일은 공통 방향과 부합한다. Dark는 무채색 표면과 파랑 조작 강조, Light는 큰 흰 패널과 파랑 선택을 사용한다. 회사 네이비 표면·절제한 보라색 선택/실행 위계와 다르며 도구막대 주요 행동이 비슷하게 보인다. | 기존 PySide6 구조와 Light 테마를 유지하며 앱 크롬에 공통 토큰을 단계적으로 적용한다. 캔버스 색, 타일 종류색, 실패/주의 의미는 별도로 보존한다. |
| 도움말 · 소스 | README에 옛 '보기 > 배치 미리보기' 경로가 남아 있다. 내장 도움말은 클릭·Hover를 설명하지만 두 오버레이와 집계 차이를 충분히 설명하지 않는다. | 진입 경로와 예시/진단/실제 타일의 차이를 현재 동작에 맞춘다. |
| 진단 · 소스/실행 | 상태줄·대화상자, Aseprite CLI 종료 코드 및 출력 파일 검사, import 확인용 `--check`가 있다. 버전만 조회하는 명령, 안전한 구조화 진단, 회전 로그, 복사/내보내기 UI는 제품 진입점에서 확인되지 않았다. `--check` 성공 자체는 타일 규칙·Guide·호스트 검사 통과를 뜻하지 않는다. | 설정 원문·전체 경로·이미지를 제외한 읽기 전용 JSON 요약과 안정적인 오류 코드를 우선 추가한다. 로컬 기록은 로드·합성·출력의 단계/결과/시간/개수를 남기고 도움말에서 접근하게 한다. |

## 검증 경계

- 실제 Windows Qt 소스 실행, `main.py --check`, 설치된 Aseprite CLI의 두 레이어·격자 로드 및 레이어 숨김/복원에 따른 픽셀 변경을 확인했다. 합성 원본 SHA-256은 실행 전후 동일했다.
- Qt 입력으로 1×1 타일 세 개를 등록했고 같은 앱 처리 경로에서 2×1을 추가했다. 실제 전체 내보내기 버튼으로 규칙 이름의 32×32 PNG 세 개 및 64×32 PNG 한 개를 생성했다. 별도의 합성 계획으로 부분 쓰기 결함을 재현했다.
- 예시 기본 OFF와 진단 기본 ON을 확인했고, OFF/OFF 상태의 준비 0 및 실제 pixmap 없음, Platform 준비 3/3과 해당 UI를 확인했다. 도움말 표시와 제품 아이콘 로드를 확인했다.
- 과거 RC3 233개, 후속 상태 240개 통과 기록을 재사용했다. 이번에는 전체 회귀, 독립 PC, 다른 DPI/최소 창, 물리 입력, 작업표시줄 렌더, 실제 업무 프로젝트, 배포 EXE·런처 업데이트 계약의 재실행을 하지 않았다. 레이어 오프셋 수동 값 변경 및 자동 맞춤 적용도 화면 확인 범위 밖이다.
- [공통 개발 지침](https://github.com/rodetoast/southpaw-development-hub/blob/main/docs/DEVELOPMENT_RULES.md) · [Southpaw Design System](https://github.com/rodetoast/southpaw-development-hub/blob/main/docs/design-system/README.md) · [공통 진단 기준](https://github.com/rodetoast/southpaw-development-hub/blob/main/docs/DIAGNOSTICS_GUIDE.md)
