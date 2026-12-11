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
