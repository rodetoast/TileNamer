# TileNamer 개발 현황

확인일 2026-11-24 · 기본 브랜치 `main` · [개발 브랜치](https://github.com/rodetoast/TileNamer/tree/codex/migration-checkpoint-20261117) · [조사 기준 소스 커밋](https://github.com/rodetoast/TileNamer/commit/71f4080994b7bb33015dd11ac23d51529514b368)

타일 아티스트가 영역을 지정하고 명명 규칙에 맞춰 PNG로 내보냅니다.

- 제품 표시명 **TileNamer** · 런처 app_id `tilenamer`
- 기술 구성 Python, PySide6, PyInstaller
- 구현 기능 격자 기반 영역 지정, 배치 미리보기, 타일 이름 규칙과 가이드, PNG 출력

## 배포 상태

**0.1.6 RC3** · `0.1.6-rc3-8ba7a1e` · `tilenamer--0.1.6-rc3-8ba7a1e.zip` (onefile) · 실행 파일 `TileNamer.exe`. [Rod 운영 카탈로그](https://github.com/rodetoast/creative-group-releases/releases/tag/rodetoast-catalog-000015)

소스 저장소의 독립 Latest Release는 확인되지 않았습니다.

## 개발과 검증

### STL V3 수동 테스트 후속 2A (2026-12-11)

- 기준 `19b48f0`, [구현 커밋](https://github.com/rodetoast/TileNamer/commit/77ab229f8674cb246e66ebc5a6b1dd64a5cc7786), 개발 브랜치 `codex/stl-v3-export-safety-20261211`. [좌표별 판정 근거와 미리보기 화면](ui-reviews/stl-v3-manual-followup-2a/README.md).
- 기존 참조 규칙에 따른 선택 역할, 허용 대체, 경고 대체와 멀티셀 점유를 확인했다. 뒤에서 배치된 멀티셀 타일이 앞선 좌표를 채운 뒤에도 그 좌표에 남아 있던 진단을 최종 점유 기준으로 제거했다. 기준 소스와 합성 후보 조합 1,400개를 비교해 실제 배치가 모두 동일하고 오래된 진단 32건만 제거됐음을 확인했다.
- 직접 등록 역할 수와 실제 배치 논리 셀을 구분하고, 상세와 툴팁에 요구 역할·실제 사용 역할·점유 또는 대체 근거를 표시한다. 선택한 위치에 보라색 테두리를 유지하고, 원본 위치 탐색과 예시·진단의 독립성을 보존한다. 개발자 명령 `load-project`, `preview-cell`로 기존 프로젝트의 좌표 판정을 조회할 수 있다.
- 관련 테스트 156개, 요약 변경 후 87개, 탐색 문구 보완 후 선별 8개를 통과했다. `compileall`과 diff 검사 통과. 합성 프로젝트의 실제 Qt 위젯을 offscreen으로 캡처했으며, 물리 입력·네이티브 화면과 별도 PC는 이번 검증 범위 밖이다.
- 운영 v0.1.6 RC3 / Rod19, 프로젝트 v9, 타일 규칙, Aseprite 연동, 출력 안전성, 사용자 설정 및 `tilenamer`를 유지했다.

### STL V3 수동 테스트 후속 1차 (2026-12-11)

- 기준 `5acd1bf`, [구현 커밋](https://github.com/rodetoast/TileNamer/commit/765ae659e338ce906073f95f0583271dfe27a275), 개발 브랜치 `codex/stl-v3-export-safety-20261211`. [Windows 화면과 재현 기록](ui-reviews/stl-v3-manual-followup/README.md) 및 [개발자 콘솔·CLI 사용법](../README.md#개발자-콘솔과-cli).
- Aseprite가 애니메이션을 번호가 붙은 여러 PNG로 내보낸 뒤 TileNamer가 고정된 이름만 찾아 실패했다. 원본을 변경하지 않고 전체 프레임의 레이어·셀 정보를 수집한 뒤 첫 프레임 PNG만 생성한다. 로컬 업무 문서 4개에서 기존 첫 프레임과 RGBA 픽셀 및 원본 해시가 일치했다.
- Aseprite 오류에 실패 단계, 대응, 상세 보기·복사를 추가했다. 로컬 개발자 콘솔, 상세 로그 옵션, 격리된 소스 CLI를 추가했다. Windows 제목 표시줄은 새 창과 실행 중 테마 변경에 맞춰 갱신한다.
- 관련 테스트 76개 통과. 마지막 임시 폴더·오류 단계 보완 후 직접 관련 21개 재검증, `compileall` 및 diff 검사 통과. 동일 개발 PC에서 실제 Aseprite, 합성 자료, 여섯 종류의 Windows 창을 검증했다.
- 출력 안전성, 타일 규칙, 프로젝트 v9, 승인 아이콘, 사용자 설정 및 `tilenamer`를 유지했다. 운영은 Rod19의 v0.1.6 RC3이며 후속 소스의 패키지와 별도 PC는 이번 검증 범위 밖이다.

### STL V3 UI Polish (2026-12-11)

- 승인 기준 `ca833b3`, 구현 [`7332a42`](https://github.com/rodetoast/TileNamer/commit/7332a42d1cb684944e62cb1fea97de192d223b3d), 개발 브랜치 `codex/stl-v3-export-safety-20261211`. [실제 Windows 화면 7장](ui-reviews/stl-v3-polish/README.md).
- 셀별 반복 선택선과 중첩 테두리를 줄이고 등록 제목과 수량을 정렬했다. 레이어 목록은 펼친 행에 맞춰 최대 다섯 행 높이로 표시하고, 추가 행은 스크롤로 확인한다. 격자·보정 입력의 범위, 스핀 조작, 기존 휠 보호를 유지했다.
- 배치 상세를 상태·역할·셀 표로 변경했다. 상태만 의미별 색상을 적용하고 긴 역할명은 툴팁에 보존한다. 기본 접힘과 제한 높이, 집계, 오버레이 독립성은 유지했다. 도움말에 합성 설명 그림을 추가하고 진단은 실제 report의 결과·수량을 정렬해 표시한다. JSON 복사와 기록 폴더 접근을 유지했다.
- 관련 테스트 98개, `main.py --check`, `--diagnostics`, diff 검사 통과. Windows 150%에서 합성 두 레이어의 표시 전환, 원본 해시 일치, PNG 4개 출력, Light/Dark 작업 공간과 배치 상세를 확인했다. 최소 창의 스핀 입력 접근과 닫힌 입력의 휠 무변경은 Qt 테스트를 포함한다. 열린 콤보는 기존 팝업 경로를 유지한다. 다른 배율·독립 PC·운영 EXE는 이번에 재검증하지 않았다.
- 출력 안전성·타일 규칙·Aseprite·v9 프로젝트·기존 설정·승인 아이콘·app_id `tilenamer`를 유지했다. 운영 기준은 Rod19의 v0.1.6 RC3다.

### STL V3 UI/UX와 승인 제품 아이콘 (2026-12-11)

- 승인 기준 `a576554`, 구현 [08f6e22](https://github.com/rodetoast/TileNamer/commit/08f6e228332202c98b858a83a96d70e6189553a7), 개발 브랜치 `codex/stl-v3-export-safety-20261211`. [Windows 실제 화면](ui-reviews/stl-v3/README.md)과 [승인 디자인](design-references/stl-v3/README.md).
- PySide6 3분할을 유지하고 파일·검수·출력 동작, 타일시트 맞춤/확대, 격자 원점·레이어 픽셀 보정을 구분했다. Southpaw Light/Dark와 Pretendard Variable(OFL)을 적용했다. 제품 PNG와 ICO(16/24/32/48/64/128/256)는 승인 RGBA 원본의 해상도별 파생본이다.
- 배치 상세 기본 접힘, 역할과 셀의 집계 단위, 누락·크기 불일치·대체/대체 경고의 구분을 적용했다. 예시·진단 표시와 저장 설정은 독립이다. 도움말을 갱신했고 진단 복사, `--version`, 읽기 전용 `--diagnostics`, 경로와 원본이 제외된 로컬 회전 작업 기록을 추가했다.
- Windows 150%에서 실제 Qt 소스 창과 제목 표시줄 아이콘, 최소 창, 합성 Aseprite 두 레이어 전환, 타일 등록과 PNG 4개 출력, Light/Dark와 배치 상세를 확인했다. `--check`, `--version`, `--diagnostics` 및 diff 검사 통과. 관련 197개 중 196개가 통과했고, 옛 레이어 열 제목 기대값을 바로잡은 뒤 해당 검증을 포함한 최종 10개가 통과했다. 최종 UI 경로 재검증에서도 해당 단일 기대값 외 실패는 없었다.
- 출력 안전성 모듈, 타일 규칙·RGBA·프로젝트 v9·Aseprite 및 `tilenamer` 계약은 유지했다. 다른 DPI, 작업표시줄/바로가기, 런처 아이콘 교체와 패키지 실행은 미검증이다. 운영 Rod19의 v0.1.6 RC3에 배포하지 않았다.

### STL V3 출력 안전성 (2026-12-11)

- 개발 브랜치 `codex/stl-v3-export-safety-20261211`, 기준 `26819e0`, 구현 [b993501](https://github.com/rodetoast/TileNamer/commit/b993501d1562788b53ff751080c28ca5661d6001). [부분 저장 조사 근거](https://github.com/rodetoast/TileNamer/blob/5b4c93c227dfa68bbb848f07215da88b865ff191/docs/ui-reviews/stl-v3-baseline/README.md).
- 전 대상의 crop·경로·충돌을 먼저 확인하고, 대상과 같은 볼륨의 고유 임시 폴더에 모든 PNG를 인코딩한 뒤 저장한다. 덮어쓰기 승인은 당시 파일에 한정한다. 기존 파일은 같은 폴더 아래의 임시 백업으로 옮겨 보존하며, 실패하면 새 파일을 제거하고 기존 파일을 복구한다. 외부 변경 또는 파일 잠금으로 복구할 수 없으면 원본 백업과 확인 대상의 상태를 안내한다. 임시 파일 정리만 실패한 경우 저장 완료와 구분해 표시한다.
- Windows/Python 3.12.14에서 exporter, 출력 UI, 비정형 셀, 프로젝트 포맷, 격자 관련 7개 파일 **71개 통과**. 실제 Windows 읽기 핸들로 두 번째 파일의 이름 변경을 막았을 때 기존 PNG를 바이트 단위로 복구함을 확인했다. 합성 실패로 인코딩 오류, 중간 쓰기 실패, 승인 후 충돌, 복구 차단과 백업 보존, 정리 실패를 검증했다. `main.py --check`, `git diff --check` 통과.
- 기존 전체 회귀 결과는 당시 기준으로 재사용했다. 강제 종료·전원 장애 후 자동 복구, 네트워크 공유·이동식 디스크, 독립 PC와 배포 EXE는 미검증이다. 소스 v0.1.6/v9와 app_id `tilenamer`를 유지한다. 운영은 조사 기준 [Rod19 RC3](https://github.com/rodetoast/creative-group-releases/releases/tag/rodetoast-catalog-000019)이며 이 변경은 개발용이다.

RC3 운영. 배포 기록에서 실행에 필요한 내장 규칙 데이터를 포함합니다.

**알려진 제약과 미검증** 후속 실행 후보와 별도 실기동 검증은 확인되지 않았습니다.

이번 확인에서는 원격 Git과 공개 서명 카탈로그를 대조했습니다. 기능 시험과 패키징은 기존 보고서의 범위를 따릅니다.

## 패키징과 다음 단계

run_app.bat, TileNamer.spec. Aseprite는 운영 ZIP에 포함되지 않습니다. [공통 배포 절차](https://github.com/rodetoast/southpaw-development-hub/blob/main/docs/RELEASE_GUIDE.md)

**다음 단계** 후속 배포 시 규칙 데이터 및 Aseprite 연동 범위를 Windows에서 확인합니다.

[README.md](https://github.com/rodetoast/TileNamer/blob/71f4080994b7bb33015dd11ac23d51529514b368/README.md) · [run_app.bat](https://github.com/rodetoast/TileNamer/blob/71f4080994b7bb33015dd11ac23d51529514b368/run_app.bat) · [TileNamer.spec](https://github.com/rodetoast/TileNamer/blob/71f4080994b7bb33015dd11ac23d51529514b368/TileNamer.spec) · [개발 허브 요약](https://github.com/rodetoast/southpaw-development-hub/blob/main/projects/tilenamer.md)
