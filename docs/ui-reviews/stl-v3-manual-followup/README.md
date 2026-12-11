# TileNamer STL V3 수동 테스트 후속 1차

2026-12-11 · [검증 소스](https://github.com/rodetoast/TileNamer/commit/765ae659e338ce906073f95f0583271dfe27a275) · Windows 개발 PC, 실제 Aseprite CLI 및 PySide6 6.11.2.

## 재현과 수정

사용자가 지정한 다운로드 폴더의 Aseprite 문서 4개에서 재현했다. 기준 소스에서 Aseprite는 종료 코드 0, 빈 stdout/stderr, 유효한 레이어 JSON과 함께 파일당 프레임 PNG를 23~402개 생성했다. 첫 파일의 이름은 `first-frame1.png`였고 TileNamer는 `first-frame.png`만 확인했다. 각 문서에서 전체 레이어·셀 메타데이터를 만든 뒤 메모리의 두 번째 이후 프레임을 정리하고 첫 프레임만 저장하도록 수정했다. 수정 후 네 문서 모두 열렸고, 렌더 결과는 기준 CLI의 첫 PNG와 RGBA 바이트가 같았으며 원본 해시도 동일했다. 업무 원본과 원본 화면은 로컬에서만 사용했다.

## 실제 화면

아래 화면은 공개용 합성 192×128 Aseprite 문서와 합성 손상 문서로 만들었다.

| 화면 | 확인 내용 |
| --- | --- |
| [개발자 콘솔](01-developer-console.png) | 상세 로그 선택, 명령 목록, 실제 이미지·레이어·배치 상태 |
| [Light 오류 팝업](02-error-light.png) · [Dark 오류 팝업](03-error-dark.png) | 문서 열기 실패와 대응 안내, 상세 보기 및 오류 복사 |
| [Light Windows 창](04-native-light.jpg) · [Dark Windows 창](05-native-dark.jpg) | 메인과 오류 창의 실제 네이티브 제목 표시줄 |

## 검증 범위

- 합성 2프레임 문서에서 첫 프레임 픽셀과 두 프레임의 셀 메타데이터를 확인했다. 실제 레이어 재렌더 후 픽셀 변화, 이미지·문서·레이어 격자 선택, Solid와 Top Sequence 00 배치 계산, 원본 해시 보존을 확인했다.
- 합성 손상 문서는 실제 CLI의 `document_failed`로 분류되고 처리 단계와 대응이 팝업에 표시됐다. 두 테마에서 오류 복사를 확인했다. CLI 시작·종료·타임아웃, Lua 실패, 번호가 붙은 PNG만 생성된 경우, 손상된 JSON·PNG는 별도 자동 시험으로 검증했다.
- 새 창과 실행 중 전환 상태에서 주 창, 오류 팝업, 배치 미리보기, 도움말, 진단, 콘솔의 DWM 값을 확인했다. 주 창과 오류 팝업은 실제 Windows 화면에서도 확인했다. 구형 Windows의 DWM 대체 경로와 다른 DPI의 캡션은 별도 환경에서 확인하지 않았다.
- 변경 관련 테스트 76개, 최종 직접 관련 21개, `compileall`, `--diagnostics`, Git diff 검사 통과. CLI 사용 방법과 JSON·종료 코드 계약은 [README](../../../README.md#개발자-콘솔과-cli)에 있다. 별도 PC, 패키지 및 운영 업데이트는 이번 검증 범위 밖이다.
